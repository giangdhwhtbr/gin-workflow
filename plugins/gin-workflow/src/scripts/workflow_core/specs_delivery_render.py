"""`gin specs delivery render`: the customer document, one self-contained HTML file with a language switch.

Every output file is built in memory first. Any finding (a leak, a text or an annotation with no approved item in a
language, an image that cannot be embedded) leaves nothing written, and a leak leaves nothing built. A draft, stale,
or invalid item is never shown."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from html import escape
import os
from pathlib import Path
import re
from typing import Any, Callable, Mapping

from . import executables, specs
from .atomic import atomic_write_many
from .specs_delivery import (
    Unit, delivery_config, item_entries, leak_patterns, leak_text, leaks as find_leaks, shown, snapshot,
    units as collect_units)
from .specs_delivery_items import Item, invalid, load_items, state
from .specs_delivery_release import diff, manifests
from .specs_export import (
    Embed, _title_of, _FIELD, _REQUIREMENT_FIELD, _header_fields, _template, _title, fill, markdown_html, mermaid_script)

DEFAULT_OUT = ".agent-workflow/runtime/delivery"
PAGE = "delivery.html"
_HEADING_END = re.compile(r"(</h[1-6]>)")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_HEADER_LINE = re.compile(r"^(?:Type|Category|Measure|Status|Source|Epic|Actor|Requirements):", re.IGNORECASE)
_MERMAID = re.compile(r"```mermaid[ \t]*\n(.*?)```", re.DOTALL)


@dataclass
class Build:
    """The output files in memory and the findings that keep them from being written. A finding is
    `<unit id> (<lang>)` for `untranslated` (`<screen id>#annotation (<lang>)` for an annotation), `<origin>: <path>`
    for `missing`, and `<id>: <pattern>: <excerpt>` for `leaks`; `left_out` lists what a deck could not hold."""

    files: dict[Path, bytes] = field(default_factory=dict)
    untranslated: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    leaks: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)

    @property
    def clean(self) -> bool:
        return not (self.untranslated or self.missing or self.leaks)


def _after_heading(html: str, extra: str) -> str:
    """`extra` right after the first heading of `html`, or before it without one."""
    if not extra:
        return html
    if "</h" not in html:
        return extra + html
    return _HEADING_END.sub(lambda found: found.group(1) + extra, html, count=1)


def _anchor(unit_id: str) -> str:
    return unit_id.replace("/", "-")


class _Writer:
    """The HTML of each unit, once per language, over the approved items."""

    def __init__(self, dcfg: Mapping[str, Any], languages: list[str],
                 approved: Mapping[tuple[str, str, str | None], Item], embed: Embed, tree: Path,
                 units: Mapping[str, Unit]) -> None:
        self.dcfg, self.languages, self.approved, self.embed, self.tree = dcfg, languages, approved, embed, tree
        self.units = units
        self.untranslated: list[str] = []

    def _html(self, unit: Unit, text: str) -> str:
        text = shown(text, self.dcfg)
        extra = ""
        fields = {"requirement": (_REQUIREMENT_FIELD, "requirement-fields"), "use-case": (_FIELD, "use-case-fields")}
        if unit.kind in fields:
            extra, text = _header_fields(text, *fields[unit.kind])
        if unit.status == "proposed":
            extra = '<p><span class="proposed">proposed</span></p>' + extra
        return _after_heading(markdown_html(text, unit.path.parent, unit.id, self.embed), extra)

    def _blocks(self, unit: Unit, tail: Callable[[str], str] = lambda lang: "") -> str:
        """One `l10n` block per language: the source text, or a translation, or the source marked as not translated."""
        source = self._html(unit, unit.text)
        blocks = []
        for index, lang in enumerate(self.languages):
            body = source
            if index:
                item = self.approved.get((unit.id, "translation", lang))
                if item is not None:
                    body = self._html(unit, item.body)
                else:
                    self.untranslated.append(f"{unit.id} ({lang})")
                    body = f'<div class="untranslated"><p class="untranslated-label">not translated</p>{source}</div>'
            blocks.append(f'<div class="l10n" lang="{escape(lang)}">{body}{tail(lang)}</div>')
        return "".join(blocks)

    def text(self, unit: Unit, css: str) -> str:
        return f'<section class="{css}" id="{escape(_anchor(unit.id))}">{self._blocks(unit)}</section>'

    def screen(self, unit: Unit) -> str:
        src = None
        if unit.image is not None:
            src = self.embed.src(Path(os.path.relpath(unit.image, self.tree)).as_posix(), self.tree, unit.id)

        def figure(lang: str) -> str:
            item = self.approved.get((unit.id, "annotation", lang))
            picture = f'<img src="{escape(src)}" alt="{escape(unit.title)}">' if src else (
                f'<span class="missing-image">{escape(unit.title)}</span>' if unit.image is not None else "")
            if item is None:
                self.untranslated.append(f"{unit.id}#annotation ({lang})")
                return (f'<div class="shot">{picture}</div>' if picture else "") + \
                    '<p class="untranslated-label">not translated</p>'
            boxes = item.body
            drawn = "".join(f'<span class="box" style="left:{b["x"]:g}%;top:{b["y"]:g}%;width:{b["w"]:g}%;'
                            f'height:{b["h"]:g}%"><span class="n">{b["n"]}</span></span>' for b in boxes) if src else ""
            legend = "".join(f'<li value="{b["n"]}">{escape(shown(b["label"], self.dcfg))}</li>' for b in boxes)
            shot = f'<div class="shot">{picture}{drawn}</div>' if picture else ""
            return shot + f'<ol class="legend">{legend}</ol>'

        def tail(lang: str) -> str:
            return figure(lang) + self._link(unit, lang)

        return (f'<section class="screen" id="{escape(_anchor(unit.id))}">'
                f'{self._blocks(unit, tail)}</section>')

    def link_target(self, screen: Unit, lang: str) -> tuple[Unit, str] | None:
        """The use case a screen links to and its title in `lang` (the translation's heading, else the source's)."""
        item = self.approved.get((screen.id, "link", None))
        target = self.units.get(item.body) if item is not None else None
        if target is None:
            return None
        title = target.title
        translated = self.approved.get((target.id, "translation", lang)) if lang != self.languages[0] else None
        if translated is not None:
            title = _title_of(translated.body, title)
        return target, title

    def _link(self, screen: Unit, lang: str) -> str:
        """The link of a screen to its use case."""
        found = self.link_target(screen, lang)
        if found is None:
            return ""
        target, title = found
        return f'<p class="use-case-link"><a href="#{escape(_anchor(target.id))}">{escape(title)}</a></p>'

    def deck_text(self, unit: Unit, lang: str) -> str:
        """The text of a unit in `lang` for a slide: the approved translation, else the source, with the strip
        expressions applied and no heading, comment, or `Key: value` header line."""
        text = unit.text
        if lang != self.languages[0]:
            item = self.approved.get((unit.id, "translation", lang))
            text = item.body if item is not None else text
        text = _COMMENT.sub("", shown(text, self.dcfg))
        lines = [line.strip() for line in text.splitlines()]
        return "\n".join(line for line in lines if line and not line.startswith("#") and not _HEADER_LINE.match(line))

    def deck_title(self, unit: Unit, lang: str) -> str:
        item = self.approved.get((unit.id, "translation", lang)) if lang != self.languages[0] else None
        return _title_of(item.body, unit.title) if item is not None else unit.title

    def deck_diagram(self, unit: Unit, lang: str) -> str:
        """The Mermaid source of a diagram in `lang`: the approved item, else the source file."""
        item = self.approved.get((unit.id, "diagram", lang)) if lang != self.languages[0] else None
        found = _MERMAID.search(shown(item.body if item is not None else unit.text, self.dcfg))
        return found.group(1) if found else ""

    def deck_chapter(self, title: str, members: list[Unit], lang: str) -> dict[str, Any]:
        """One capability for `specs_delivery_deck.deck`, over the same approved items as the page."""
        chapter: dict[str, Any] = {"title": title, "purpose": "", "screens": [], "diagrams": [], "requirements": []}
        for unit in members:
            if unit.kind == "purpose":
                chapter["purpose"] = self.deck_text(unit, lang)
            elif unit.kind == "requirement":
                body = self.deck_text(unit, lang).splitlines()
                shall = next((line for line in body if "SHALL" in line), body[0] if body else "")
                chapter["requirements"].append(f"{unit.id}: {shall}" if shall else unit.id)
            elif unit.kind == "diagram":
                chapter["diagrams"].append({"id": f"{unit.id} ({lang})", "source": self.deck_diagram(unit, lang)})
            elif unit.kind == "screen":
                item = self.approved.get((unit.id, "annotation", lang))
                found = self.link_target(unit, lang)
                image = unit.image
                inside = image is not None and image.is_file() and image.resolve().is_relative_to(self.tree.resolve())
                chapter["screens"].append({
                    "title": self.deck_title(unit, lang), "image": image.read_bytes() if inside else None,
                    "boxes": [{**box, "label": shown(box["label"], self.dcfg)} for box in item.body] if item else [],
                    "use_case": found[1] if found else ""})
        return chapter

    def diagram(self, unit: Unit) -> str:
        """One `l10n` block per language: the source file, the approved diagram item, or the source marked as not
        translated."""
        def draw(text: str) -> str:
            return markdown_html(shown(text, self.dcfg), unit.path.parent, unit.id, self.embed)

        source = draw(unit.text)
        blocks = []
        for index, lang in enumerate(self.languages):
            body = source
            item = self.approved.get((unit.id, "diagram", lang)) if index else None
            if item is not None:
                body = draw(item.body)
            elif index:
                self.untranslated.append(f"{unit.id}#diagram ({lang})")
                body = f'<div class="untranslated"><p class="untranslated-label">not translated</p>{source}</div>'
            blocks.append(f'<div class="l10n" lang="{escape(lang)}">{body}</div>')
        return f'<section class="diagram" id="{escape(_anchor(unit.id))}">{"".join(blocks)}</section>'


def _usable(stored: list[Item], by_id: Mapping[str, Unit],
            languages: list[str]) -> dict[tuple[str, str, str | None], Item]:
    """The items a customer may read: approved, source unchanged, and valid."""
    return {(item.unit, item.kind, item.lang): item for item in stored
            if state(item, by_id) == "approved" and not invalid(item, by_id.get(item.unit), by_id, languages)}


def _history(rows: list[Mapping[str, Any]]) -> str:
    """The revision table of the page: each manifest, oldest first, with the unit ids added, changed, and removed
    against the manifest before it. Empty without a revision."""
    if not rows:
        return ""
    body = []
    previous: Mapping[str, Any] | None = None
    for row in rows:
        changes = diff(previous, row["units"])
        cells = "".join(f"<td>{escape(', '.join(changes[key]))}</td>" for key in ("added", "changed", "removed"))
        body.append(f"<tr><td>{escape(str(row['revision']))}</td><td>{escape(str(row.get('date') or ''))}</td>"
                    f"<td>{escape(str(row.get('note') or ''))}</td>{cells}</tr>")
        previous = row
    head = "".join(f"<th>{name}</th>" for name in ("Revision", "Date", "Note", "Added", "Changed", "Removed"))
    return f'<table class="revisions"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def _unique(lines: list[str]) -> list[str]:
    return list(dict.fromkeys(lines))


def build(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], out: str | None, *, ref: str | None = None,
          decks: bool = False, pending: Mapping[str, Any] | None = None, today: date | None = None) -> Build:
    """The files `render` would write into `out` (default `DEFAULT_OUT`), with every finding. `pending` is the
    revision a release is about to write (`revision`, `date`, `note`), shown last in the history of the page after the
    existing manifests."""
    root = Path(root).resolve()
    folder = (root / (out or DEFAULT_OUT)).resolve()
    if not folder.is_relative_to(root):
        raise specs.SpecsError(f"--out must stay inside the repository: {out}")
    if decks:
        from .specs_delivery_deck import require_pptx

        require_pptx()
    dcfg = delivery_config(config)
    languages = list(dcfg["languages"])
    patterns = leak_patterns(root, dcfg)
    stored, _ = load_items(root, cfg)
    released = manifests(root, cfg)
    with snapshot(root, cfg, ref) as snap:
        kept, _ = collect_units(snap, cfg, dcfg)
        by_id = {unit.id: unit for unit in kept}
        history = list(released)
        if pending is not None:
            history.append({**pending, "units": [{"id": unit.id, "status": unit.status,
                                                  "source_hash": unit.source_hash} for unit in kept]})
        notes = [(f"release {row['revision']} note", str(row["note"])) for row in history if row.get("note")]
        found = find_leaks([(unit.id, leak_text(unit, dcfg)) for unit in kept] + item_entries(root, cfg, kept, dcfg)
                           + notes, patterns)
        if found:
            return Build(leaks=found)
        embed = Embed(snap.tree)
        writer = _Writer(dcfg, languages, _usable(stored, by_id, languages), embed, snap.tree, by_id)
        titles = {cap: _title(path.read_text(encoding="utf-8"), cap)
                  for cap, path in specs.living_files(snap.tree, cfg).items()}
        caps: dict[str, list[Unit]] = {}
        for unit in kept:
            caps.setdefault(unit.cap, []).append(unit)
        page_embed = Embed(root)
        chapter_template = _template(root, "delivery-capability.html", page_embed)
        document = _template(root, PAGE, page_embed)
        chapters, toc = [], []
        mmdc = executables.tool("mmdc", root) if decks else None
        for cap, members in caps.items():
            title = titles.get(cap, cap)
            parts = {"purpose": [], "screen": [], "use-case": [], "diagram": [], "requirement": []}
            for unit in members:
                parts[unit.kind].append(
                    writer.screen(unit) if unit.kind == "screen" else writer.diagram(unit) if unit.kind == "diagram"
                    else writer.text(unit, "purpose" if unit.kind == "purpose" else unit.kind))
            chapters.append(fill(chapter_template, {
                "cap": escape(cap), "capability": escape(title), "purpose": "".join(parts["purpose"]),
                "screens": "".join(parts["screen"]), "use_cases": "".join(parts["use-case"]),
                "diagrams": "".join(parts["diagram"]), "requirements": "".join(parts["requirement"])}))
            links = "".join(f'<li><a href="#{escape(unit.id)}">{escape(unit.id)}: {escape(unit.title)}</a></li>'
                            for unit in members if unit.kind == "requirement")
            toc.append(f'<li><a href="#{escape(cap)}">{escape(title)}</a>' + (f"<ul>{links}</ul>" if links else "")
                       + "</li>")
        heading, today_text = root.name, (today or date.today()).isoformat()
        deck_files: dict[Path, bytes] = {}
        left_out: list[str] = []
        if decks:
            from .specs_delivery_deck import deck

            for lang in languages:
                data, gone = deck(lang, heading, today_text, [writer.deck_chapter(titles.get(cap, cap), members, lang)
                                                              for cap, members in caps.items()], mmdc)
                deck_files[folder / f"deck-{lang}.pptx"] = data
                left_out += gone
    buttons = "".join(f'<button type="button" data-lang="{escape(lang)}">{escape(lang.upper())}</button>'
                      for lang in languages)
    values = {"title": escape(root.name), "date": (today or date.today()).isoformat(),
              "switch": f'<nav class="switch" aria-label="Language">{buttons}</nav>' if len(languages) > 1 else "",
              "toc": f'<ul>{"".join(toc)}</ul>', "chapters": "\n".join(chapters),
              "history": _history(history)}
    values["mermaid"] = mermaid_script("".join(values.values()))
    return Build({folder / PAGE: fill(document, values).encode("utf-8"), **deck_files}, _unique(writer.untranslated),
                 _unique(embed.missing + page_embed.missing), [], left_out)


def write(build: Build) -> None:
    """Write every file of a build, none when one cannot be written."""
    try:
        atomic_write_many(build.files, mode=0o644)
    except OSError as error:
        raise specs.SpecsError(f"cannot write the delivery: {error}") from error


def render(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], out: str | None, *, ref: str | None = None,
           decks: bool = False) -> dict[str, Any]:
    """Build and, with no finding, write the delivery. `path` is the page relative to the repository, null when a
    finding kept it from being written; with `decks`, `left_out` lists the diagrams a deck could not draw."""
    root = Path(root).resolve()
    built = build(root, config, cfg, out, ref=ref, decks=decks)
    path = None
    if built.clean:
        write(built)
        path = next(iter(built.files)).relative_to(root).as_posix()
    result = {"path": path, "untranslated": built.untranslated, "missing": built.missing, "leaks": built.leaks}
    if decks:
        result["left_out"] = built.left_out
    return result
