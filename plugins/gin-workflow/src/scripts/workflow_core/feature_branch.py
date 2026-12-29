"""The feature branch of a workflow: one lookup for `gin ship check` and `gin reviewer --branch`."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
import re
import subprocess

from .checkout import main_checkout
from .events import WorkflowEvent
from .prep import tracks_of
from .prime import artifact_paths
from .team import _fence_line
from . import tasks, workspace

_INTEGRATION = re.compile(r"^\s*-\s*\*\*(Branch|Base)\*\*:\s*`?([^`\s]+)`?")


class FeatureBranchError(Exception):
    """The feature branch cannot be determined."""


def _git(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=cwd, text=True, capture_output=True, check=False)


def recorded_branch(root: Path, events: Sequence[WorkflowEvent], workflow_id: str) -> str:
    """The branch the workflow's latest `orchestration.ready` evidence (`<beads>; <worktree>; <branch>`) names; "" when
    it names none or no valid branch."""
    ready = [event for event in events if event.workflow_id == workflow_id and event.event_type == "orchestration.ready"]
    parts = str((ready[-1].payload or {}).get("evidence", "")).split(";") if ready else []
    name = parts[2].strip() if len(parts) == 3 else ""
    checked = _git(root, "check-ref-format", "--branch", name) if name not in ("", "none") else None
    # `--branch` also expands `@{-1}`; a name it changes is not a plain branch name.
    plain = checked is not None and checked.returncode == 0 and checked.stdout.strip() == name
    return name if plain else ""


def approved_plan(events: Sequence[WorkflowEvent], roots: Sequence[Path], workflow_id: str) -> Path | None:
    """The plan file of the workflow's latest plan approval, read from the first of `roots` that holds it."""
    _, plan = artifact_paths(events, workflow_id)
    return next((root / plan for root in roots if plan and (root / plan).is_file()), None)


def integration(plan: Path | None) -> dict[str, str]:
    """`Branch` and `Base` of the plan's `## Integration` section; fenced code is skipped."""
    found: dict[str, str] = {}
    inside = False
    fences: list[tuple[str, str]] = []
    for line in (plan.read_text(encoding="utf-8").splitlines() if plan is not None else ()):
        if _fence_line(fences, line):
            continue
        if line.startswith("## "):
            inside = line.strip() == "## Integration"
        elif inside and (match := _INTEGRATION.match(line)):
            found[match.group(1).lower()] = match.group(2)
    return found


def choose(*, recorded: str, topic_branch: str, current: str, base: str, standalone: str) -> str:
    """The recorded branch, else the topic branch; on the base, a standalone bead's `feat/<bead>`; else the current
    branch. `standalone` is the bead id, or "" for a workflow that is not a standalone bead."""
    if recorded:
        return recorded
    if topic_branch:
        return topic_branch
    return f"feat/{standalone}" if standalone and current == base else current


def _standalone(root: Path, events: Sequence[WorkflowEvent], workflow_id: str) -> str:
    """The bead id when the workflow's epic has no track beads; "" otherwise."""
    ready = [event for event in events if event.workflow_id == workflow_id and event.event_type == "orchestration.ready"]
    epic = str((ready[-1].payload or {}).get("epic") or "") if ready else ""
    if not epic:
        return ""
    children, cause = tasks.query_result(root, ["list", "--parent", epic, "--all", "--limit", "0"])
    if cause:
        raise FeatureBranchError(f"tracker unavailable: {cause}")
    found = [child for child in children or () if isinstance(child, Mapping)]
    return "" if tracks_of(found) else epic


def resolve(root: Path, checkout: Path, workflow_id: str, events: Sequence[WorkflowEvent]) -> str:
    """The feature branch of the workflow, read in `checkout`, in the order `gin ship check` uses it."""
    plan = integration(approved_plan(events, (checkout, main_checkout(root)), workflow_id))
    planned = plan.get("branch", "")
    current = workspace.branch(checkout) or ""
    topic_branch = next((name for name in (planned, current) if name.startswith("feat/")), "")
    base = plan.get("base") or next((name for name in ("main", "master") if _git(
        checkout, "show-ref", "--verify", "--quiet", f"refs/heads/{name}").returncode == 0), "")
    recorded = recorded_branch(root, events, workflow_id)
    asks_tracker = not recorded and not topic_branch and current == base
    return choose(recorded=recorded, topic_branch=topic_branch, current=current, base=base,
                  standalone=_standalone(root, events, workflow_id) if asks_tracker else "")


def of_workflow(root: Path, events: Sequence[WorkflowEvent], workflow_id: str, *, standalone_bead: str) -> str:
    """The feature branch of a workflow, read from the main checkout alone: the recorded branch, else the approved
    plan's `feat/` branch, else a standalone bead's `feat/<bead>`; "" when none. It never reads the current branch."""
    recorded = recorded_branch(root, events, workflow_id)
    if recorded:
        return recorded
    planned = integration(approved_plan(events, (main_checkout(root),), workflow_id)).get("branch", "")
    if planned.startswith("feat/"):
        return planned
    return f"feat/{standalone_bead}" if standalone_bead else ""
