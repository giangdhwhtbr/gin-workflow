"""`gin specs delivery review`: one read-only HTML page of every unit and item for a person to approve from.

The page holds no form, input, button, or script; each draft item shows the `items approve` command to run."""

from __future__ import annotations

from html import escape
import json
import os
from pathlib import Path
from typing import Any, Mapping

from . import specs
from .specs_delivery import Unit, delivery_config, shown, snapshot, units as collect_units
from .specs_delivery_items import Item, check, invalid, load_items, state
from .specs_export import Embed

DEFAULT_OUT = ".agent-workflow/runtime/delivery/review.html"
_STYLE = """body{font:15px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#222}
h2{margin-top:2.5rem;border-bottom:1px solid #ccc}h3{margin:0 0 .5rem}code,pre{background:#f4f4f4}
pre{padding:.5rem;white-space:pre-wrap;overflow-x:auto}.meta{color:#666}
.item{border:1px solid #ccc;border-left-width:6px;border-radius:4px;padding:.75rem;margin:1rem 0}
.state-approved{border-left-color:#2a7d3f}.state-draft{border-left-color:#b7791f}
.state-stale,.state-invalid{border-left-color:#b42318}.tag{font-size:.8em;padding:0 .4em;background:#eee}
.shot{position:relative;display:inline-block;max-width:100%}.shot img{display:block;max-width:100%}
.box{position:absolute;border:2px solid #e11d48;box-sizing:border-box}
.box b{position:absolute;top:-1px;left:-1px;background:#e11d48;color:#fff;font-size:.75em;padding:0 .3em}
.finding{color:#b42318}.pair{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
.pair h4{margin:0 0 .25rem}"""


def _reason(item: Item, unit: Unit | None) -> str | None:
    if unit is None:
        return "the unit is no longer collected"
    if unit.source_hash != item.source_hash:
        return f"the source changed: the item holds {item.source_hash[:8]}, the unit is now {unit.source_hash[:8]}"
    return None


def _preview(item: Item, unit: Unit | None, image: str | None, dcfg: Mapping[str, Any],
             units: Mapping[str, Unit]) -> str:
    if item.kind == "annotation":
        boxes = item.body
        picture = f'<img src="{escape(image)}" alt="">' if image else '<p class="meta">no screenshot to show</p>'
        drawn = "".join(f'<span class="box" style="left:{b["x"]:g}%;top:{b["y"]:g}%;width:{b["w"]:g}%;'
                        f'height:{b["h"]:g}%"><b>{b["n"]}</b></span>' for b in boxes)
        legend = "".join(f'<li value="{b["n"]}">{escape(b["label"])}</li>' for b in boxes)
        return f'<div class="shot">{picture}{drawn}</div><ol class="legend">{legend}</ol>'
    body = item.body if isinstance(item.body, str) else json.dumps(item.body, ensure_ascii=False)
    if item.kind == "diagram" and unit is not None:
        return (f'<div class="pair"><div><h4>Source</h4><pre>{escape(shown(unit.text, dcfg))}</pre></div>'
                f'<div><h4>Diagram ({escape(item.lang or "?")})</h4><pre>{escape(body)}</pre></div></div>')
    if item.kind == "link":
        target = units.get(body)
        return f"<p>Links to <code>{escape(body)}</code>" + (f": {escape(target.title)}" if target else "") + "</p>"
    if item.kind == "translation" and unit is not None:
        return (f'<div class="pair"><div><h4>Source</h4><pre>{escape(shown(unit.text, dcfg))}</pre></div>'
                f'<div><h4>Translation ({escape(item.lang or "?")})</h4><pre>{escape(body)}</pre></div></div>')
    return f"<pre>{escape(body)}</pre>"


def _item(item: Item, unit: Unit | None, units: Mapping[str, Unit], languages: list[str], embed: Embed,
          tree: Path | None, ref: str | None, dcfg: Mapping[str, Any]) -> str:
    found = state(item, units)
    problems = invalid(item, unit, units, languages)
    tag = "invalid" if problems else found
    parts = [f'<article class="item state-{tag}"><h3>{escape(item.id)} <span class="tag">{escape(found)}</span></h3>']
    stale = _reason(item, unit) if found == "stale" else None
    if stale:
        parts.append(f'<p class="finding">stale: {escape(stale)}</p>')
    parts += [f'<p class="finding">invalid: {escape(reason)}</p>' for reason in problems]
    if not problems:
        image = None
        if item.kind == "annotation" and unit is not None and unit.image is not None and tree is not None:
            image = embed.src(Path(os.path.relpath(unit.image, tree)).as_posix(), tree, unit.id)
        parts.append(_preview(item, unit, image, dcfg, units))
    if found == "approved":
        parts.append(f'<p class="meta">Approved by {escape(item.approved_by or "?")} on '
                     f'{escape(item.approved_at or "?")}.</p>')
    elif found == "draft" and not problems:
        command = f"gin specs delivery items approve {item.id} --by NAME" + (f" --ref {ref}" if ref else "")
        parts.append(f"<p>To approve, run <code>{escape(command)}</code></p>")
    elif found == "draft":
        parts.append('<p class="meta">Fix the item with <code>items set</code> before it can be approved.</p>')
    else:
        parts.append('<p class="meta">Write the item again with <code>items set</code> for the current source.</p>')
    parts.append("</article>")
    return "".join(parts)


def review(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], out: str | None,
           ref: str | None) -> dict[str, Any]:
    """Write the review page (default `DEFAULT_OUT`, overwritten) and return its `path`, the item and unit counts,
    the `findings` of `items check`, and the screenshots it could not embed under `missing`."""
    root = Path(root).resolve()
    path = (root / (out or DEFAULT_OUT)).resolve()
    if not path.is_relative_to(root):
        raise specs.SpecsError(f"--out must stay inside the repository: {out}")
    dcfg = delivery_config(config)
    languages = list(dcfg["languages"])
    stored, file_lines = load_items(root, cfg)
    with snapshot(root, cfg, ref) as snap:
        kept, _ = collect_units(snap, cfg, dcfg)
        by_id = {unit.id: unit for unit in kept}
        embed = Embed(snap.tree)
        findings = file_lines + check(stored, by_id, languages)
        sections = []
        for unit in kept:
            mine = [item for item in stored if item.unit == unit.id]
            sections.append(
                f'<section><h2>{escape(unit.id)} <span class="tag">{escape(unit.kind)}, {escape(unit.status)}'
                f'</span></h2><details><summary>Source text, as a customer sees it</summary>'
                f'<pre>{escape(shown(unit.text, dcfg))}</pre></details>'
                + "".join(_item(item, unit, by_id, languages, embed, snap.tree, ref, dcfg) for item in mine)
                + "</section>")
        orphans = [item for item in stored if item.unit not in by_id]
        if orphans:
            sections.append("<section><h2>Items without a unit</h2>" + "".join(
                _item(item, None, by_id, languages, embed, None, ref, dcfg) for item in orphans) + "</section>")
        commit = snap.commit
    lines = "".join(f'<li class="finding">{escape(line)}</li>' for line in findings)
    html = (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Delivery review</title>'
            f"<style>{_STYLE}</style></head><body><h1>Delivery review</h1>"
            f'<p class="meta">Source commit {escape(commit[:12])}. This page changes nothing: run the command '
            f"under a draft item in a terminal to approve it.</p>"
            f"<h2>Findings</h2>{'<ul>' + lines + '</ul>' if lines else '<p>None.</p>'}"
            f"{''.join(sections)}</body></html>\n")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
    except OSError as error:
        raise specs.SpecsError(f"cannot write {out or path}: {error}") from error
    return {"path": path.relative_to(root).as_posix(), "units": len(kept), "items": len(stored),
            "findings": findings, "missing": embed.missing}
