"""The plan lines `gin orchestrate` needs: for each track its dependencies, routing fields, Human gate, acceptance
criteria, and REQ ids, plus the plan's lanes and `workers.mode`. `team.plan_tracks` and `team.plan_lanes` read the
fields they own; this module reads the rest. A line it cannot read is a diagnostic, never a guess."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from .specs import REQ_ID
from .team import Lane, Track, _TRACK, _fence_line, plan_lanes, plan_tracks


@dataclass(frozen=True)
class TrackSpec:
    number: int
    title: str
    dependencies: tuple[int, ...]      # track numbers; () for none
    provider_role: str
    model: str
    effort: str | None
    why: str
    human_gate: str                    # "" when the track has no Human gate line
    acceptance: str
    requirements: tuple[str, ...]      # REQ ids of an SDD plan
    base: Track                        # the record plan_tracks returns: area, owner, files, repo, reads, lane
    steps: bool = False                # the track section has a Steps block


@dataclass(frozen=True)
class PlanDoc:
    tracks: tuple[TrackSpec, ...]
    lanes: tuple[Lane, ...]
    workers_mode: str                  # "sequential" | "parallel" | "" when the block is missing
    diagnostics: tuple[str, ...]       # "Track <N>: <cause>"


_LABELS = ("Dependencies", "Provider role", "Model", "Effort", "Why", "Human gate", "Acceptance criteria",
           "Requirements", "Decisions", "Interfaces", "Tests", "Steps")
# `- **Model:** x`, `- **Model**: x`, `- Model: x`
_LABEL = re.compile(r"^-\s*(?:\*\*)?(" + "|".join(_LABELS) + r")(?::\*\*|\*\*:|:)\s*(.*)$")
_QUOTED = re.compile(r"`([^`]*)`")
_NOTE = re.compile(r"\s*\([^()]*\)\s*$")
_TRACK_REFERENCE = re.compile(r"Track (\d+)")
_ID_REFERENCE = re.compile(r"track-(\d+)")
_LISTED = re.compile(r"(Tracks?\s+)?(\d+)", re.IGNORECASE)  # `Track 1`, `Tracks 1`, or a bare `2` after a first item
_EXTERNAL = re.compile(r"external\s+`?[^`\s]*#lane-\S+?`?", re.IGNORECASE)
_PARENTHESIZED = re.compile(r"\([^()]*\)")
_OTHER_FIELD = re.compile(r"\*\*[A-Z][^*]*(?:\*\*:|:\*\*)")  # `**Provider role**:` or `**Provider role:**`
_MULTILINE = ("Why", "Human gate", "Acceptance criteria", "Decisions", "Interfaces", "Tests", "Steps")  # a value may continue on later lines
# a Steps block that is not a list label: `**Steps**`, `**Steps:**`, `Steps:`, `#### Steps`, a checkbox step
_STEPS = re.compile(r"^(?:\*\*Steps(?::\*\*|\*\*)|Steps:|#{4,6}\s+Steps|- \[[ x]\] \*\*Step \d)")
_MODES = ("sequential", "parallel")


def _unquoted(value: str) -> str:
    found = _QUOTED.fullmatch(value)
    return found.group(1).strip() if found else value


def _plain(value: str) -> str:
    """A value without its trailing period, its trailing note in parentheses, and the backticks around it."""
    return _unquoted(_NOTE.sub("", value.strip().rstrip(".")).strip().rstrip(".").strip())


def _dependencies(value: str, number: int) -> tuple[tuple[int, ...], str | None]:
    """The track numbers a Dependencies value names, and the diagnostic when it cannot be read."""
    if _OTHER_FIELD.search(value):
        return (), f"Track {number}: Dependencies and other fields on one line"
    text = _plain(value)
    if text.lower() in ("none", "[]"):
        return (), None
    if text.startswith("[") and text.endswith("]"):
        found = [_ID_REFERENCE.fullmatch(_unquoted(item.strip())) for item in text[1:-1].split(",")]
        if not all(found):
            return (), f"Track {number}: cannot read Dependencies '{value}'"
        return tuple(int(match.group(1)) for match in found), None
    numbers: list[int] = []
    # a note in parentheses may follow any item and may hold commas; `,` and `;` separate items
    for position, item in enumerate(re.split(r"[,;]", _unquoted(_PARENTHESIZED.sub("", value.strip().rstrip(".")).strip()))):
        item = _unquoted(item.strip())
        if _EXTERNAL.fullmatch(item):
            return (), (f"Track {number}: Dependencies names a lane of another plan ('{item}'); "
                        "declare it in the lead plan's `Depends on lanes:` instead")
        found = _LISTED.fullmatch(item)
        if not found or (position == 0 and not found.group(1)):
            return (), f"Track {number}: cannot read Dependencies '{value}'"
        numbers.append(int(found.group(2)))
    return tuple(numbers), None


def _track_fields(text: str) -> list[dict[str, str]]:
    """The first value of each label in each `### Track N:` section; fenced code is skipped as `plan_tracks` does.
    The value of a multi-line label also holds the nested list items and continuation lines indented under it:
    each item on its own line, a continuation joined to the line before it."""
    sections: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    fences: list[tuple[str, str]] = []
    open_label: tuple[str, int] | None = None  # label and indent of the value being continued
    for line in text.splitlines():
        if _fence_line(fences, line):
            open_label = None
            continue
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if open_label and current is not None and stripped and indent > open_label[1]:
            name = open_label[0]
            if stripped.startswith("- ") or not current[name]:
                current[name] = (current[name] + "\n" if current[name] else "") + stripped.removeprefix("- ")
            else:
                current[name] += " " + stripped
            continue
        if stripped:
            open_label = None
        if _TRACK.match(line) or (current is not None and line.startswith("## ")):
            current = {} if _TRACK.match(line) else None
            if current is not None:
                sections.append(current)
            continue
        label = _LABEL.match(stripped) if current is not None else None
        if label and label.group(1) not in current:
            current[label.group(1)] = label.group(2).strip()
            open_label = (label.group(1), indent) if label.group(1) in _MULTILINE else None
        elif current is not None and _STEPS.match(stripped):
            current.setdefault("Steps", "")
    return sections


def track_text(body: str, number: int) -> str:
    """The `### Track <number>:` section of a plan, heading included, up to the next track or `## ` heading; "" when
    absent. Headings inside fenced code belong to the section."""
    lines: list[str] = []
    capturing = False
    fences: list[tuple[str, str]] = []
    for line in body.splitlines():
        heading = _TRACK.match(line)
        if not _fence_line(fences, line) and (heading or line.startswith("## ")):
            if capturing:
                break
            capturing = heading is not None and int(heading.group(1)) == number
        if capturing:
            lines.append(line)
    return "\n".join(lines).rstrip()


def _workers_mode(text: str) -> tuple[str, str | None]:
    """`workers.mode` of the first top-level fenced `yaml` block that contains `execution_strategy:`, and the
    diagnostic when it is neither `sequential` nor `parallel`; `""` and no diagnostic when there is no such value."""
    block: list[str] | None = None
    fences: list[tuple[str, str]] = []
    for line in text.splitlines():
        step = _fence_line(fences, line)
        if step == "open" and len(fences) == 1:
            block = [] if fences[0][1] == "yaml" else None
        elif step == "close" and not fences:
            if block is not None and any(item.strip() == "execution_strategy:" for item in block):
                mode = _mode_in(block)
                return (mode, None) if mode in _MODES else ("", None if not mode else f"Plan: cannot read workers.mode '{mode}'")
            block = None
        elif step and block is not None:
            block.append(line)
    return "", None


def _mode_in(block: list[str]) -> str:
    """The `mode:` value under the `workers:` key of a YAML block, `""` when there is none; keys are matched by
    indent, not parsed as YAML."""
    workers_indent: int | None = None
    for line in block:
        stripped = line.strip()
        indent = len(line) - len(line.lstrip())
        if not stripped or stripped.startswith("#"):
            continue
        if workers_indent is not None and indent <= workers_indent:
            workers_indent = None
        if stripped == "workers:":
            workers_indent = indent
        elif workers_indent is not None and stripped.startswith("mode:"):
            return stripped.removeprefix("mode:").split("#")[0].strip().strip("'\"")
    return ""


def _cycles(graph: dict[int, tuple[int, ...]]) -> list[list[int]]:
    """Each dependency cycle once, as the track numbers from its lowest back to it, found depth first."""
    found: list[list[int]] = []
    done: set[int] = set()

    def visit(node: int, path: list[int]) -> None:
        if node in path:
            cycle = path[path.index(node):]
            start = cycle.index(min(cycle))
            cycle = cycle[start:] + cycle[:start]
            if cycle not in found:
                found.append(cycle)
            return
        if node in done:
            return
        for dependency in graph[node]:
            if dependency in graph:
                visit(dependency, path + [node])
        done.add(node)

    for node in sorted(graph):
        visit(node, [])
    return [cycle + [cycle[0]] for cycle in found]


def read_plan(path: Path, text: str | None = None) -> PlanDoc:
    """`text` is the plan's content when it is not read from `path`."""
    body = Path(path).read_text(encoding="utf-8") if text is None else text
    bases = plan_tracks(path, body)
    fields = _track_fields(body)
    diagnostics: list[str] = []
    specs: list[TrackSpec] = []
    for base, values in zip(bases, fields, strict=True):
        dependencies, problem = _dependencies(values["Dependencies"], base.number) if "Dependencies" in values else ((), None)
        if problem:
            diagnostics.append(problem)
        specs.append(TrackSpec(
            base.number, base.title, dependencies, _plain(values.get("Provider role", "")),
            _plain(values.get("Model", "")), _plain(values["Effort"]) if "Effort" in values else None,
            values.get("Why", ""), values.get("Human gate", ""), values.get("Acceptance criteria", ""),
            tuple(dict.fromkeys(found.group(0) for found in REQ_ID.finditer(values.get("Requirements", "")))), base,
            "Steps" in values))
    numbers = {spec.number for spec in specs}
    diagnostics += [f"Track {number}: declared twice"
                    for number in sorted(numbers) if [spec.number for spec in specs].count(number) > 1]
    for spec in specs:
        diagnostics += [f"Track {spec.number}: depends on Track {dependency}, which the plan does not have"
                        for dependency in spec.dependencies if dependency not in numbers]
    diagnostics += [f"Track {cycle[0]}: dependency cycle " + " -> ".join(f"Track {number}" for number in cycle)
                    for cycle in _cycles({spec.number: spec.dependencies for spec in specs})]
    workers_mode, problem = _workers_mode(body)
    return PlanDoc(tuple(specs), tuple(plan_lanes(path, body)), workers_mode, tuple(diagnostics + ([problem] if problem else [])))
