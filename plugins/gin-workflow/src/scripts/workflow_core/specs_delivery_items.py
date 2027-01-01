"""The delivery item store: reviewed content per unit, one JSON file each under `<artifacts.delivery>/items/`.

An item is `draft` until a person approves it with a name and a date, and `stale` once its `source_hash` differs from
its unit's. Items are read from the working tree, never from the commit the units come from."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date
import json
import math
from pathlib import Path
import re
from typing import Any, Callable, Iterable, Mapping

from . import specs
from .specs_delivery import Unit

KINDS = ("translation", "annotation", "link", "diagram")
STATES = ("draft", "approved", "stale")
# The unit kinds each item kind applies to.
APPLIES = {
    "translation": ("purpose", "requirement", "use-case", "screen"),
    "annotation": ("screen",),
    "link": ("screen",),
    "diagram": ("diagram",),
}
_KEYS = ("id", "unit", "kind", "lang", "source_hash", "status", "body", "approved_by", "approved_at")


@dataclass(frozen=True)
class Item:
    id: str
    unit: str
    kind: str
    lang: str | None
    source_hash: str
    status: str
    body: Any
    approved_by: str | None = None
    approved_at: str | None = None


def item_id(unit: str, kind: str, lang: str | None) -> str:
    return f"{unit}#{kind}" + (f"@{lang}" if lang else "")


def _items_dir(root: Path, cfg: Mapping[str, Any]) -> Path:
    folder = (Path(root) / str(cfg["delivery"]) / "items").resolve()
    if not folder.is_relative_to(Path(root).resolve()):
        raise specs.SpecsError(f"artifacts.delivery must stay inside the repository: {cfg['delivery']}")
    return folder


def _file(root: Path, cfg: Mapping[str, Any], unit: str, kind: str, lang: str | None) -> Path:
    folder = _items_dir(root, cfg)
    path = (folder / unit / (f"{kind}.{lang}.json" if lang else f"{kind}.json")).resolve()
    if not path.is_relative_to(folder):
        raise specs.SpecsError(f"item {item_id(unit, kind, lang)} is outside the item folder")
    return path


def item_path(root: Path, cfg: Mapping[str, Any], item: str) -> Path:
    """The file of an item id `<unit>#<kind>[@<lang>]`."""
    unit, hash_, rest = item.partition("#")
    kind, _, lang = rest.partition("@")
    if not (unit and hash_ and kind in KINDS):
        raise specs.SpecsError(f"invalid item id: {item}")
    return _file(root, cfg, unit, kind, lang or None)


def _data(item: Item) -> dict[str, Any]:
    return {key: getattr(item, key) for key in _KEYS}


def _write(root: Path, cfg: Mapping[str, Any], item: Item) -> None:
    path = item_path(root, cfg, item.id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_data(item), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    except OSError as error:
        raise specs.SpecsError(f"cannot write {path}: {error}") from error


def _parse(data: Any) -> Item:
    """The item a decoded file holds; a ValueError names what is wrong."""
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    missing = [key for key in _KEYS if key not in data]
    if missing:
        raise ValueError(f"missing key {missing[0]!r}")
    extra = sorted(set(data) - set(_KEYS))
    if extra:
        raise ValueError(f"unknown key {extra[0]!r}")
    for key in ("id", "unit", "kind", "source_hash", "status"):
        if not isinstance(data[key], str) or not data[key]:
            raise ValueError(f"{key} must be a non-empty string")
    for key in ("lang", "approved_by", "approved_at"):
        if data[key] is not None and not (isinstance(data[key], str) and data[key]):
            raise ValueError(f"{key} must be a non-empty string or null")
    if data["kind"] not in KINDS:
        raise ValueError(f"unknown kind {data['kind']!r}")
    if data["status"] not in ("draft", "approved"):
        raise ValueError(f"status must be draft or approved, not {data['status']!r}")
    item = Item(*(data[key] for key in _KEYS))
    if item.id != item_id(item.unit, item.kind, item.lang):
        raise ValueError(f"id {item.id!r} does not match its unit, kind, and language")
    return item


def load_items(root: Path, cfg: Mapping[str, Any]) -> tuple[list[Item], list[str]]:
    """Every item file, sorted by path, and one `invalid: <path>: <reason>` line per file that cannot be used."""
    root = Path(root).resolve()
    folder = _items_dir(root, cfg)
    found: list[Item] = []
    lines: list[str] = []
    for path in sorted(folder.rglob("*.json")) if folder.is_dir() else []:
        shown = path.relative_to(root).as_posix()
        try:
            item = _parse(json.loads(path.read_text(encoding="utf-8")))
            if _file(root, cfg, item.unit, item.kind, item.lang) != path.resolve():
                raise ValueError("file is not where its id puts it")
        except (OSError, ValueError, specs.SpecsError) as error:
            lines.append(f"invalid: {shown}: {' '.join(str(error).split()) or type(error).__name__}")
        else:
            found.append(item)
    return found, lines


def _language_problem(kind: str, lang: str | None, languages: list[str]) -> str | None:
    if kind == "link":
        return "a link takes no language" if lang else None
    if not lang:
        return f"kind {kind} needs a language"
    if lang not in languages:
        return f"language {lang!r} is not in delivery.languages"
    if kind in ("translation", "diagram") and lang == languages[0]:
        return f"{lang!r} is the source language; kind {kind} takes a target language"
    return None


def set_item(root: Path, cfg: Mapping[str, Any], unit: Unit, kind: str, lang: str | None, body: Any,
             languages: list[str]) -> Item:
    """Write a `draft` item with the unit's current `source_hash`, replacing any item of that id. The body is not
    validated here: `check` reports an invalid one."""
    if kind not in KINDS:
        raise specs.SpecsError(f"unknown kind {kind!r}; use one of {', '.join(KINDS)}")
    if unit.kind not in APPLIES[kind]:
        raise specs.SpecsError(f"kind {kind} does not apply to the {unit.kind} unit {unit.id}")
    problem = _language_problem(kind, lang, languages)
    if problem:
        raise specs.SpecsError(problem)
    item = Item(item_id(unit.id, kind, lang), unit.id, kind, lang, unit.source_hash, "draft", body)
    _write(root, cfg, item)
    return item


def state(item: Item, units: Mapping[str, Unit]) -> str:
    """`stale` when the unit is gone or its hash differs, else the item's status."""
    unit = units.get(item.unit)
    return "stale" if unit is None or unit.source_hash != item.source_hash else item.status


def _number(box: Mapping[str, Any], key: str) -> float | None:
    value = box.get(key)
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(value) else None


def _annotation_problems(body: Any) -> list[str]:
    """The numbered boxes of a screen: `n` counts 1, 2, ... in order, the box sits inside 0 to 100 percent of the
    image, and the label is not empty."""
    if not isinstance(body, list) or not body:
        return ["body must be a non-empty list of boxes"]
    problems: list[str] = []
    for position, box in enumerate(body, 1):
        where = f"box {position}"
        if not isinstance(box, dict):
            problems.append(f"{where}: not an object")
            continue
        if box.get("n") != position or isinstance(box.get("n"), bool):
            problems.append(f"{where}: n is {box.get('n')!r}, expected {position}")
        numbers = {key: _number(box, key) for key in ("x", "y", "w", "h")}
        for key, value in numbers.items():
            if value is None:
                problems.append(f"{where}: {key} must be a number")
        for key, value in numbers.items():
            if value is not None and not (0 <= value <= 100 and (value > 0 or key in "xy")):
                problems.append(f"{where}: {key} {value:g} is outside 0 to 100 percent")
        for start, size in (("x", "w"), ("y", "h")):
            if None not in (numbers[start], numbers[size]) and numbers[start] + numbers[size] > 100:
                problems.append(f"{where}: {start} + {size} is {numbers[start] + numbers[size]:g}, over 100 percent")
        label = box.get("label")
        if not isinstance(label, str) or not label.strip():
            problems.append(f"{where}: label is empty")
    return problems


def _translation_problems(body: Any) -> list[str]:
    return [] if isinstance(body, str) and body.strip() else ["body must be a non-empty text"]


_MERMAID = re.compile(r"^```mermaid[^\n]*\n(.*?)^```", re.MULTILINE | re.DOTALL)


def mermaid_type(text: str) -> str | None:
    """The diagram type (first word after comments) of the first Mermaid block of `text`, or of `text` itself when it
    holds no fence; none when there is no such word."""
    found = _MERMAID.search(text)
    for line in (found.group(1) if found else text).splitlines():
        if line.strip() and not line.strip().startswith("%%"):
            return line.split()[0]
    return None


def _link_problems(item: Item, units: Mapping[str, Unit]) -> list[str]:
    target = units.get(item.body) if isinstance(item.body, str) else None
    if target is None or target.kind != "use-case":
        return [f"body must name a use case unit; {item.body!r} is not one"
                if isinstance(item.body, str) and item.body.strip() else "body must name a use case unit"]
    return []


def _diagram_problems(item: Item, unit: Unit | None) -> list[str]:
    if not isinstance(item.body, str) or not item.body.strip():
        return ["body must be a non-empty text"]
    if unit is None:
        return []
    wanted, found = mermaid_type(unit.text), mermaid_type(item.body)
    if wanted != found:
        return [f"Mermaid type is {found!r}, the source diagram is {wanted!r}"]
    return []


# Body checks per kind; each returns reasons, none when the body is usable.
_BODY: dict[str, Callable[[Item, Unit | None, Mapping[str, Unit]], list[str]]] = {
    "annotation": lambda item, unit, units: _annotation_problems(item.body),
    "translation": lambda item, unit, units: _translation_problems(item.body),
    "link": lambda item, unit, units: _link_problems(item, units),
    "diagram": lambda item, unit, units: _diagram_problems(item, unit),
}


def invalid(item: Item, unit: Unit | None, units: Mapping[str, Unit], languages: list[str]) -> list[str]:
    """Why an item cannot be approved or shown, one reason each; none when it is usable."""
    reasons: list[str] = []
    problem = _language_problem(item.kind, item.lang, languages)
    if problem:
        reasons.append(problem)
    if unit is not None and unit.kind not in APPLIES[item.kind]:
        reasons.append(f"kind {item.kind} does not apply to the {unit.kind} unit")
    check_body = _BODY.get(item.kind)
    if check_body:
        reasons += check_body(item, unit, units)
    return [" ".join(reason.split()) for reason in reasons]


def required(unit: Unit, languages: list[str]) -> list[tuple[str, str | None]]:
    """The `(kind, lang)` items a unit is owed: a translation per target language of a text unit, and an annotation
    per configured language of a screen, a link per screen, and a diagram per target language of a diagram."""
    owed: list[tuple[str, str | None]] = []
    if unit.kind in APPLIES["translation"]:
        owed += [("translation", lang) for lang in languages[1:]]
    if unit.kind == "screen":
        owed += [("annotation", lang) for lang in languages] + [("link", None)]
    if unit.kind == "diagram":
        owed += [("diagram", lang) for lang in languages[1:]]
    return owed


def sort_key(units: Mapping[str, Unit], languages: list[str]) -> Callable[[str, str, str | None], tuple[int, int, int]]:
    """The order of items: by unit order (items of no unit last), then kind, then language."""
    order = {unit_id: index for index, unit_id in enumerate(units)}

    def key(unit_id: str, kind: str, lang: str | None) -> tuple[int, int, int]:
        return (order.get(unit_id, len(order)), KINDS.index(kind),
                languages.index(lang) if lang in languages else len(languages))

    return key


def check(items: Iterable[Item], units: Mapping[str, Unit], languages: list[str]) -> list[str]:
    """`invalid: <id>: <reason>`, `stale: <id>`, or `draft: <id>` per item that is not ready, and `missing: <unit
    id>#<kind>[@<lang>]` per owed item that does not exist, by unit order, then kind, then language."""
    key = sort_key(units, languages)
    rows: list[tuple[tuple[int, int, int], str]] = []

    present: set[str] = set()
    for item in items:
        present.add(item.id)
        reasons = invalid(item, units.get(item.unit), units, languages)
        found = state(item, units)
        if reasons:
            lines = [f"invalid: {item.id}: {reason}" for reason in reasons]
        elif found != "approved":
            lines = [f"{found}: {item.id}"]
        else:
            continue
        rows += [(key(item.unit, item.kind, item.lang), line) for line in lines]
    for unit in units.values():
        for kind, lang in required(unit, languages):
            if item_id(unit.id, kind, lang) not in present:
                rows.append((key(unit.id, kind, lang), f"missing: {item_id(unit.id, kind, lang)}"))
    return [line for _, line in sorted(rows, key=lambda row: row[0])]


def approve(root: Path, cfg: Mapping[str, Any], ids: Iterable[str], by: str, units: Mapping[str, Unit],
            languages: list[str], today: date | None = None) -> tuple[list[Item], list[str]]:
    """Approve the given items under `by` with today's date. A stale or invalid item is refused with a line
    `stale: <id>` or `invalid: <id>: <reason>`, and then none of the items is approved. An unknown id raises
    `SpecsError`; an approved item stays as it is."""
    if not by.strip():
        raise specs.SpecsError("--by needs a name")
    stored = {item.id: item for item in load_items(root, cfg)[0]}
    wanted: list[Item] = []
    for requested in ids:
        if requested not in stored:
            raise specs.SpecsError(f"unknown item: {requested}")
        if stored[requested] not in wanted:
            wanted.append(stored[requested])
    refused: list[str] = []
    for item in wanted:
        reasons = invalid(item, units.get(item.unit), units, languages)
        if state(item, units) == "stale":
            refused.append(f"stale: {item.id}")
        refused += [f"invalid: {item.id}: {reason}" for reason in reasons]
    if refused:
        return [], refused
    approved = []
    for item in wanted:
        if item.status != "approved":
            item = replace(item, status="approved", approved_by=by.strip(),
                           approved_at=(today or date.today()).isoformat())
            _write(root, cfg, item)
        approved.append(item)
    return approved, []


def texts(item: Item) -> list[str]:
    """The strings of an item a customer would read: a translation or a diagram body, each label of an annotation."""
    if item.kind == "annotation":
        boxes = item.body if isinstance(item.body, list) else []
        return [box["label"] for box in boxes if isinstance(box, dict) and isinstance(box.get("label"), str)]
    return [item.body] if item.kind in ("translation", "diagram") and isinstance(item.body, str) else []


def as_dict(item: Item, units: Mapping[str, Unit]) -> dict[str, Any]:
    return {**_data(item), "state": state(item, units)}
