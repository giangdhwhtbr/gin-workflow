"""The plan lines `gin orchestrate` needs: for each track its dependencies, routing fields, Human gate, acceptance
criteria, and REQ ids, plus the plan's lanes and `workers.mode`. `team.plan_tracks` and `team.plan_lanes` read the
fields they own; this module reads the rest. A line it cannot read is a diagnostic, never a guess."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

from .specs import REQ_ID
from .team import Lane, Track, _FENCE, _TRACK, plan_lanes, plan_tracks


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


@dataclass(frozen=True)
class PlanDoc:
    tracks: tuple[TrackSpec, ...]
    lanes: tuple[Lane, ...]
    workers_mode: str                  # "sequential" | "parallel" | "" when the block is missing
    diagnostics: tuple[str, ...]       # "Track <N>: <cause>"


_LABELS = ("Dependencies", "Provider role", "Model", "Effort", "Why", "Human gate", "Acceptance criteria",
           "Requirements")
# `- **Model:** x`, `- **Model**: x`, `- Model: x`
_LABEL = re.compile(r"^-\s*(?:\*\*)?(" + "|".join(_LABELS) + r")(?::\*\*|\*\*:|:)\s*(.*)$")
_QUOTED = re.compile(r"`([^`]*)`")
_NOTE = re.compile(r"\s*\([^()]*\)\s*$")
_TRACK_REFERENCE = re.compile(r"Track (\d+)")
_ID_REFERENCE = re.compile(r"track-(\d+)")
_OTHER_FIELD = re.compile(r"\*\*[A-Z][^*]*(?:\*\*:|:\*\*)")  # `**Provider role**:` or `**Provider role:**`
_MULTILINE = ("Why", "Human gate", "Acceptance criteria")  # a value may continue on later lines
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
        items, reference = text[1:-1].split(","), _ID_REFERENCE
    else:
        items, reference = text.split(","), _TRACK_REFERENCE
    found = [reference.fullmatch(_unquoted(item.strip())) for item in items]
    if not all(found):
        return (), f"Track {number}: cannot read Dependencies '{value}'"
    return tuple(int(match.group(1)) for match in found), None


def _track_fields(text: str) -> list[dict[str, str]]:
    """The first value of each label in each `### Track N:` section; fenced code is skipped as `plan_tracks` does.
    The value of a multi-line label also holds the nested list items and continuation lines indented under it:
    each item on its own line, a continuation joined to the line before it."""
    sections: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    fence = ""
    open_label: tuple[str, int] | None = None  # label and indent of the value being continued
    for line in text.splitlines():
        opener = _FENCE.match(line)
        if fence:
            fence = "" if line.strip() == fence else fence
            continue
        if opener:
            fence, open_label = opener.group(1), None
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
    return sections


def _workers_mode(text: str) -> tuple[str, str | None]:
    """`workers.mode` of the first top-level fenced `yaml` block that contains `execution_strategy:`, and the
    diagnostic when it is neither `sequential` nor `parallel`; `""` and no diagnostic when there is no such value."""
    block: list[str] | None = None
    fence = ""
    for line in text.splitlines():
        opener = _FENCE.match(line)
        if fence:
            if line.strip() != fence:
                if block is not None:
                    block.append(line)
                continue
            fence = ""
            if block is not None and any(item.strip() == "execution_strategy:" for item in block):
                mode = _mode_in(block)
                return (mode, None) if mode in _MODES else ("", None if not mode else f"Plan: cannot read workers.mode '{mode}'")
            block = None
            continue
        if opener:
            fence = opener.group(1)
            block = [] if line.strip()[len(fence):].strip() == "yaml" else None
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
            tuple(dict.fromkeys(found.group(0) for found in REQ_ID.finditer(values.get("Requirements", "")))), base))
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
