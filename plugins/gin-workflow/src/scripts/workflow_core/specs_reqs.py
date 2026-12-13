"""Requirement blocks as data (`gin specs reqs`) for tools that build on the specs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from .signoff import SIGNOFF_FILE
from .specs import (_DATED_CHANGE, _EPIC_LINE, Block, SpecsError, block_hash, change_file, changes_dir, delta_blocks, find_change,
                    is_retired, line_value, living_blocks, living_files, parse_blocks, retired_blocks, shown)

_STEPS = ("GIVEN", "WHEN", "THEN")


def scenarios(block: Block) -> list[dict[str, Any]]:
    """`#### Scenario:` sections; an `AND` bullet continues the step before it."""
    found: list[dict[str, Any]] = []
    step = ""
    for line in block.text.splitlines()[1:]:
        if line.startswith("#### Scenario:"):
            found.append({"title": line[len("#### Scenario:"):].strip(), "given": [], "when": [], "then": []})
            step = ""
        elif found and line.startswith("- "):
            word, _, rest = line[2:].partition(" ")
            if word in _STEPS:
                step = word.lower()
            if step and (word in _STEPS or word == "AND"):
                found[-1][step].append(rest.strip())
    return found


def _row(root: Path, path: Path, block: Block, change: str | None, epic: str | None = None) -> dict[str, Any]:
    section = "RETIRED" if is_retired(block) or block.section == "RETIRED" else "LIVING" if change is None else block.section
    return {"id": block.id, "title": block.title, "capability": block.cap,
            "section": section, "change": change, "epic": epic,
            "type": block.type, "category": block.category,
            "hash": block_hash(block.text), "source": f"{shown(root, path)}:{block.start + 1}",
            "reason": line_value(block.text, "Reason") if section in ("RETIRED", "REMOVED") else None,
            "scenarios": scenarios(block)}


def open_changes(root: Path, cfg: Mapping[str, Any]) -> list[Path]:
    base = changes_dir(root, cfg)
    if not base.is_dir():
        return []
    return [path for path in sorted(base.iterdir())
            if path.is_dir() and path.name != "archive" and change_file(path, "spec-delta").is_file()]


def find_changes(root: Path, cfg: Mapping[str, Any], change_id: str) -> list[Path]:
    """The open change folder of `change_id`, else its archived folders `<YYYY-MM-DD>-<id>[-*]`, oldest first."""
    try:
        return [find_change(root, cfg, change_id)]
    except SpecsError as error:
        if not str(error).startswith("unknown change"):
            raise
    archive = changes_dir(root, cfg) / "archive"
    found = (sorted({path for pattern in (f"????-??-??-{change_id}", f"????-??-??-{change_id}-*")
                    for path in archive.glob(pattern) if path.is_dir() and _DATED_CHANGE.match(path.name)})
             if archive.is_dir() else [])
    if not found:
        raise SpecsError(f"unknown change {change_id!r} under {cfg['changes']} or {cfg['changes']}/archive")
    return found


def _epic(change: Path) -> str | None:
    """The `Epic:` line of the proposal, else of the sign-off an archived change keeps."""
    for path in (change_file(change, "proposal"), change / SIGNOFF_FILE):
        found = _EPIC_LINE.search(path.read_text(encoding="utf-8")) if path.is_file() else None
        if found:
            return found.group(1)
    return None


def _delta_rows(root: Path, cfg: Mapping[str, Any], change: Path) -> list[dict[str, Any]]:
    """An open change's delta blocks; for an archived change, the current living block of each delta REQ, with the
    delta's section unless the REQ has been retired since."""
    blocks, errors = delta_blocks(root, change)
    if errors:
        raise SpecsError("; ".join(errors))
    epic, delta = _epic(change), change_file(change, "spec-delta")
    if change.parent != changes_dir(root, cfg) / "archive":
        return [_row(root, delta, block, change.name, epic) for block in blocks]
    current = {**retired_blocks(root, cfg), **living_blocks(root, cfg)}
    rows = []
    for block in blocks:
        row = _row(root, *current.get(block.id, (delta, block)), change.name, epic)
        if row["section"] != "RETIRED" or block.section == "REMOVED":
            row["section"] = block.section
        rows.append(row)
    return rows


def requirements(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any],
                 changes: list[Path] | None = None) -> dict[str, Any]:
    """Living blocks then every open change's delta blocks, or only the delta blocks of `changes` (`find_changes`)."""
    rows: list[dict[str, Any]] = []
    if cfg["layout"] == "sdd":
        if changes is not None:
            for change in changes:
                rows += _delta_rows(root, cfg, change)
        else:
            for path in living_files(root, cfg).values():
                rows += [_row(root, path, block, None) for block in parse_blocks(path.read_text(encoding="utf-8"))[0]]
            for item in open_changes(root, cfg):
                rows += _delta_rows(root, cfg, item)
    qa = config.get("qa") if isinstance(config.get("qa"), Mapping) else {}
    return {"layout": cfg["layout"], "qa": dict(qa), "test_globs": list(cfg["test_globs"]), "requirements": rows}
