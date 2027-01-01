"""Read the roadmap lines `gin milestone` uses: `- Deadline:`, the number that starts `- AI capacity:`, and `- Days per point:`;
and the `### ` block of one epic with its `Depends on:` ids, which `gin batch` uses."""

from __future__ import annotations

from pathlib import Path
import re

from .milestone import Roadmap, parse_date
from .team import ROADMAP

_DEADLINE = re.compile(r"^- Deadline:[ \t]*(\S+)", re.MULTILINE)
_CAPACITY = re.compile(r"^- AI capacity:[ \t]*(\d+)", re.MULTILINE)
_PACE = re.compile(r"^- Days per point:[ \t]*(\d+(?:\.\d+)?)", re.MULTILINE)
_HEADING = re.compile(r"^(?=#{2,3} )", re.MULTILINE)
_DEPENDS = re.compile(r"^Depends on:[ \t]*(.*)$", re.MULTILINE)


def read_roadmap(root: Path, layout: str) -> Roadmap:
    """Never raises: a missing file or line gives None; a malformed deadline fills `error`."""
    path = Path(root) / ROADMAP.get(layout, ROADMAP["legacy"])
    if not path.is_file():
        return Roadmap()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return Roadmap(error=f"roadmap file unreadable: {error}")
    capacity = _CAPACITY.search(text)
    lanes = int(capacity.group(1)) if capacity and int(capacity.group(1)) > 0 else None
    pace_match = _PACE.search(text)
    days_per_point = float(pace_match.group(1)) if pace_match and float(pace_match.group(1)) > 0 else None
    deadline = _DEADLINE.search(text)
    if deadline is None:
        return Roadmap(None, lanes, None, days_per_point)
    try:
        return Roadmap(parse_date(deadline.group(1)), lanes, None, days_per_point)
    except ValueError:
        return Roadmap(None, lanes, f"Deadline: {deadline.group(1)} is not a date (YYYY-MM-DD)", days_per_point)


def epic_entry(root: Path, layout: str, epic: str) -> str | None:
    """The `### ` block of the roadmap that holds the line `Epic: <epic>`, up to the next `##` or `###` heading; None
    without a roadmap file or such a block. An unreadable file raises OSError or UnicodeDecodeError."""
    path = Path(root) / ROADMAP.get(layout, ROADMAP["legacy"])
    if not path.is_file():
        return None
    for block in _HEADING.split(path.read_text(encoding="utf-8")):
        if block.startswith("### ") and f"Epic: {epic}" in block.splitlines():
            return block.strip()
    return None


def depends_on(entry: str | None) -> list[str]:
    """The ids after `Depends on:` in a roadmap block, split on commas and whitespace."""
    found = _DEPENDS.search(entry or "")
    return [part for part in re.split(r"[,\s]+", found.group(1)) if part] if found else []
