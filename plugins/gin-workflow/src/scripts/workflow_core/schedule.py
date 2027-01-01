"""The schedule: pure functions over a `Snapshot` of the tracker. They sort the open work of a repository into
what an agent can finish alone, what needs the user, and what waits; check what `gin schedule add` may queue; order
the queue; and write the `/goal` line. Nothing here runs a process or reads a file."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from typing import Any, Mapping, Sequence

from . import execute, team_beads, team_pending
from .goal import HUMAN_GATE
from .prep import tracks_of

QUEUED = "schedule:queued"
BLOCKED = "schedule:blocked"
GROUPS = ("unattended", "needs_you", "waiting", "queued", "blocked")
_OPEN = ("open", "in_progress")


@dataclass(frozen=True)
class Gates:
    workflow_id: str | None
    requirement_confirmed: bool
    plan_approved: bool
    orchestration_ready: bool


@dataclass(frozen=True)
class Snapshot:
    """`gates` and `selections` are keyed by epic id, `comments` by standalone bead id. `beads` holds every bead the
    schedule reads: items, their blockers, and the track beads of each selection. The other maps and `runnable_beads`
    cover only the items the subcommand needs; for `show` and `goal` those are the queued epics."""
    beads: Mapping[str, Mapping[str, Any]]
    gates: Mapping[str, Gates]
    selections: Mapping[str, execute.Selection]
    comments: Mapping[str, Sequence[Any]]
    runnable_beads: frozenset[str]
    member: str | None

    @cached_property
    def track_parents(self) -> frozenset[str]:
        """The parents that have a track among their children, open or closed."""
        return frozenset(str(row["parent"]) for row in self.beads.values() if row.get("parent") and _is_track(row))


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    kind: str
    workflow_id: str | None
    priority: int
    reason: str
    next: str | None
    tracks: tuple[str, ...]

    def to_json(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "kind": self.kind, "workflow_id": self.workflow_id,
                "priority": self.priority, "reason": self.reason, "next": self.next, "tracks": list(self.tracks)}


@dataclass(frozen=True)
class Show:
    order: list[Item]
    finished: list[Item]
    waiting: list[Item]
    stale: list[Item]

    def to_json(self) -> dict[str, Any]:
        return {name: [item.to_json() for item in getattr(self, name)]
                for name in ("order", "finished", "waiting", "stale")}


def _labels(row: Mapping[str, Any]) -> list[str]:
    return [str(label) for label in row.get("labels") or []]


def _is_epic(row: Mapping[str, Any]) -> bool:
    return row.get("issue_type") == "epic"


def _gates(snapshot: Snapshot, bead: str) -> Gates:
    return snapshot.gates.get(bead) or Gates(None, False, False, False)


def _other_member(snapshot: Snapshot, row: Mapping[str, Any]) -> str | None:
    """The assignee of a bead held by someone else in team mode."""
    assignee = str(row.get("assignee") or "")
    if snapshot.member and assignee and assignee.lower() != snapshot.member.lower():
        return assignee
    return None


def _depends_on(snapshot: Snapshot, bead: str) -> list[str]:
    """The blockers of a bead and, for a child that is not an epic, those of its parent."""
    row = snapshot.beads[bead]
    found = list(execute._blocks(row))
    parent = str(row.get("parent") or "")
    if not _is_epic(row) and parent in snapshot.beads:
        found += [dep for dep in execute._blocks(snapshot.beads[parent]) if dep not in found]
    return found


def _open_blockers(snapshot: Snapshot, bead: str) -> list[str]:
    return [dep for dep in _depends_on(snapshot, bead)
            if dep in snapshot.beads and snapshot.beads[dep].get("status") != "closed"]


def _unanswered(snapshot: Snapshot, bead: str) -> bool:
    return execute._thread(snapshot.comments.get(bead, ()), bead)[1] is not None


def _is_track(row: Mapping[str, Any]) -> bool:
    return any(label.startswith(("track:", "lane:")) for label in _labels(row)) \
        or team_pending.track_lane(str(row.get("description") or "")) is not None


def _recorded_gates(snapshot: Snapshot, epic: str) -> tuple[bool, bool, bool]:
    """Requirement confirmed, plan approved, orchestration ready: in the event log or the `gates` metadata."""
    gates = _gates(snapshot, epic)
    shared = team_beads.gates_of(snapshot.beads[epic]) if epic in snapshot.beads else {}
    return (gates.requirement_confirmed or "requirement_confirmed" in shared,
            gates.plan_approved or "plan_approved" in shared,
            gates.orchestration_ready or "orchestration_ready" in shared)


def _is_container(snapshot: Snapshot, epic: str) -> bool:
    """An epic that only groups beads: it has a child, no roadmap, `kind:` or `workflow:` label, no recorded gate, no
    track child. An epic with no child groups nothing."""
    row = snapshot.beads.get(epic)
    if row is None or not _is_epic(row):
        return False
    labels = _labels(row)
    return "roadmap" not in labels and not any(label.startswith(("kind:", "workflow:")) for label in labels) \
        and not any(_recorded_gates(snapshot, epic)) and epic not in snapshot.track_parents \
        and any(other.get("parent") == epic for other in snapshot.beads.values())


_GATE_STEPS = ("/gin:discuss {epic}", "/gin:plan", "/gin:orchestrate")


def _not_an_item(snapshot: Snapshot, bead: str) -> str | None:
    """Why a bead that is not an epic is no item of the schedule; None when it is one."""
    row = snapshot.beads[bead]
    labels = _labels(row)
    for label in ("prep", "roadmap"):
        if label in labels:
            return f"labelled {label}"
    parent = str(row.get("parent") or "")
    if parent:
        epic = snapshot.beads.get(parent)
        if epic is None or not _is_epic(epic):
            return f"child of {parent}, which is not an epic"
        if not _is_container(snapshot, parent):
            if epic.get("status") == "closed":
                return f"child of {parent}, which is closed; run /gin:execute {bead}"
            recorded = _recorded_gates(snapshot, parent)
            if recorded[2] or parent in snapshot.track_parents:
                if _is_track(row):
                    return f"child of {parent}: queue the epic"
                return f"child of {parent}, but not in its plan; run /gin:execute {bead}"
            for done, step in zip(recorded, _GATE_STEPS):
                if not done:
                    return f"child of {parent}, which needs {step.format(epic=parent)}"
    if not (row.get("description") or row.get("acceptance_criteria")):
        return "has no description or acceptance criteria"
    return None


def _is_item(snapshot: Snapshot, bead: str) -> bool:
    """An epic, or a standalone bead: see `_not_an_item`."""
    return _is_epic(snapshot.beads[bead]) or _not_an_item(snapshot, bead) is None


def _runnable(snapshot: Snapshot, bead: str) -> bool:
    row = snapshot.beads[bead]
    if _is_epic(row):
        selection = snapshot.selections.get(bead)
        return bool(selection and selection.tracks)
    return bead in snapshot.runnable_beads and HUMAN_GATE not in _labels(row) and not _unanswered(snapshot, bead)


def _item(snapshot: Snapshot, bead: str, reason: str, next_step: str | None = None) -> Item:
    row = snapshot.beads[bead]
    epic = _is_epic(row)
    selection = snapshot.selections.get(bead) if epic else None
    return Item(id=bead, title=str(row.get("title") or ""), kind="epic" if epic else "bead",
                workflow_id=_gates(snapshot, bead).workflow_id if epic else bead,
                priority=int(row.get("priority", 2)), reason=reason, next=next_step,
                tracks=tuple(selection.tracks) if selection else ())


def _epic_group(snapshot: Snapshot, bead: str) -> tuple[str, str, str | None]:
    if _is_container(snapshot, bead):
        open_children = sum(1 for row in snapshot.beads.values() if row.get("parent") == bead
                            and row.get("status") in _OPEN and "prep" not in _labels(row))
        if open_children:
            return "waiting", f"groups {open_children} open bead(s): queue them, not the epic", None
    gates = _gates(snapshot, bead)
    labelled = "roadmap" in _labels(snapshot.beads[bead])
    if labelled or gates.workflow_id is not None or gates.requirement_confirmed or gates.plan_approved \
            or gates.orchestration_ready:
        for done, step, why in ((gates.requirement_confirmed, "discuss", "needs a spec"),
                                (gates.plan_approved, "plan", "needs a plan"),
                                (gates.orchestration_ready, "orchestrate", "needs orchestration")):
            if not done:
                return "needs_you", why, f"/gin:{step} {bead}" if step == "discuss" else f"/gin:{step}"
    else:
        return "waiting", "no spec and no workflow yet", None
    selection = snapshot.selections.get(bead)
    if selection is None:
        return "waiting", "no track selection", None
    if selection.lane_problem:
        return "needs_you", selection.lane_problem, selection.lane_problem
    if not selection.open:
        return "needs_you", "all tracks are closed", "/gin:ship"
    if selection.tracks:
        return "unattended", f"{len(selection.tracks)} track(s) ready", None
    for entry in selection.left:
        if entry["reason"] != "open_dependency":
            return "needs_you", f"track {entry['id']}: {entry['reason']}", entry["next"]
    return "waiting", f"tracks wait on {', '.join(_left_blockers(selection))}", None


def _left_blockers(selection: execute.Selection) -> list[str]:
    return [dep.strip() for entry in selection.left for dep in entry["next"].removeprefix("runs after ").split(",")]


def _bead_group(snapshot: Snapshot, bead: str) -> tuple[str, str, str | None]:
    if _unanswered(snapshot, bead):
        return "needs_you", "has an unanswered question", f'gin task comment {bead} "[gin answer] {bead}: <answer>"'
    if HUMAN_GATE in _labels(snapshot.beads[bead]):
        return "needs_you", "human_gate", f"/gin:execute {bead}"
    if bead in snapshot.runnable_beads:
        return "unattended", "ready", None
    blockers = _open_blockers(snapshot, bead)
    return "waiting", f"waits on {', '.join(blockers)}" if blockers else "not ready", None


def _sorted(items: list[Item]) -> list[Item]:
    return sorted(items, key=lambda item: (item.priority, item.id))


def classify(snapshot: Snapshot) -> dict[str, list[Item]]:
    """Each open item in exactly one group; an item held by another member is in none."""
    groups: dict[str, list[Item]] = {name: [] for name in GROUPS}
    for bead, row in snapshot.beads.items():
        if row.get("status") not in _OPEN or not _is_item(snapshot, bead) or _other_member(snapshot, row):
            continue
        labels = _labels(row)
        if BLOCKED in labels:
            groups["blocked"].append(_item(snapshot, bead, "labelled schedule:blocked"))
        elif QUEUED in labels:
            groups["queued"].append(_item(snapshot, bead, "queued"))
        else:
            group, reason, next_step = (_epic_group if _is_epic(row) else _bead_group)(snapshot, bead)
            groups[group].append(_item(snapshot, bead, reason, next_step))
    return {name: _sorted(items) for name, items in groups.items()}


def check_add(snapshot: Snapshot, ids: Sequence[str]) -> tuple[list[str], dict[str, str]]:
    """The ids `gin schedule add` may queue, and each refused id with its reason."""
    groups = classify(snapshot)
    placed = {item.id: (name, item) for name, items in groups.items() for item in items}
    accepted: list[str] = []
    refused: dict[str, str] = {}
    for bead in ids:
        row = snapshot.beads.get(bead)
        if row is None:
            refused[bead] = "unknown id"
        elif other := _other_member(snapshot, row):
            refused[bead] = f"assigned to {other}"
        elif bead not in placed:
            refused[bead] = "closed" if row.get("status") not in _OPEN else str(_not_an_item(snapshot, bead))
        elif (name := placed[bead][0]) == "unattended" or (name == "blocked" and _runnable(snapshot, bead)):
            accepted.append(bead)
        elif name == "blocked":
            refused[bead] = "still blocked: its reason is not resolved"
        elif name == "queued":
            refused[bead] = "already queued"
        else:
            refused[bead] = placed[bead][1].reason
    return accepted, refused


def _started(snapshot: Snapshot, item: Item) -> bool:
    if item.kind == "bead":
        return snapshot.beads[item.id].get("status") == "in_progress"
    return any(snapshot.beads.get(track, {}).get("status") == "in_progress" for track in item.tracks)


def _stale_reason(snapshot: Snapshot, bead: str) -> str | None:
    row = snapshot.beads[bead]
    if other := _other_member(snapshot, row):
        return f"assigned to {other}"
    if HUMAN_GATE in _labels(row):
        return "given human-gate"
    if not _is_epic(row):
        return _not_an_item(snapshot, bead)
    if not _gates(snapshot, bead).orchestration_ready:
        return "no orchestration_ready"
    selection = snapshot.selections.get(bead)
    if selection is None:
        return "no track selection"
    if selection.lane_problem:
        return selection.lane_problem
    if not selection.tracks:
        for entry in selection.left:
            if entry["reason"] != "open_dependency":
                return f"track {entry['id']}: {entry['reason']}"
    return None


def is_finished(snapshot: Snapshot, bead: str) -> bool:
    """A closed bead, or an epic whose track selection has nothing open, queued or not. A selection with an error
    names no open track, so then every child that is not prep must be closed."""
    row = snapshot.beads.get(bead, {})
    if row.get("status") == "closed":
        return True
    selection = snapshot.selections.get(bead) if _is_epic(row) else None
    if selection is None or selection.open:
        return False
    children = [child for child in snapshot.beads.values() if child.get("parent") == bead]
    return not selection.lane_problem or all(child.get("status") == "closed" for child in tracks_of(children))


def show(snapshot: Snapshot) -> Show:
    finished: list[Item] = []
    stale: list[Item] = []
    candidates: dict[str, Item] = {}
    for bead, row in snapshot.beads.items():
        if QUEUED not in _labels(row):
            continue
        if is_finished(snapshot, bead):
            finished.append(_item(snapshot, bead, "finished"))
        elif reason := _stale_reason(snapshot, bead):
            stale.append(_item(snapshot, bead, reason))
        else:
            candidates[bead] = _item(snapshot, bead, "queued")
    # an item waits on an open bead that will not run before it; dropping it can make others wait, so repeat
    waiting: list[Item] = []
    changed = True
    while changed:
        changed = False
        for bead in list(candidates):
            held = [dep for dep in _depends_on(snapshot, bead) if dep not in candidates and dep in snapshot.beads
                    and snapshot.beads[dep].get("status") != "closed"]
            if not held and _is_epic(snapshot.beads[bead]) and not candidates[bead].tracks:
                held = _left_blockers(snapshot.selections[bead])
            if held:
                waiting.append(_item(snapshot, bead, f"waits on {', '.join(held)}"))
                del candidates[bead]
                changed = True
    return Show(_run_order(snapshot, candidates), _sorted(finished), _sorted(waiting), _sorted(stale))


def _run_order(snapshot: Snapshot, candidates: Mapping[str, Item]) -> list[Item]:
    """Dependencies first; among the items free at the same step, started ones, then priority, then id."""
    pending = {bead: {dep for dep in _depends_on(snapshot, bead) if dep in candidates} for bead in candidates}
    ordered: list[Item] = []
    while pending:
        free = [bead for bead, deps in pending.items() if not deps] or list(pending)  # a cycle runs in sort order
        first = min(free, key=lambda bead: (not _started(snapshot, candidates[bead]), candidates[bead].priority, bead))
        ordered.append(candidates[first])
        del pending[first]
        for deps in pending.values():
            deps.discard(first)
    return ordered


def goal_line(snapshot: Snapshot, shown: Show) -> str:
    if shown.order:
        names = ", ".join(f"`{item.workflow_id}` ({item.id})" for item in shown.order)
        return ("/goal `gin schedule show --format json` shows an empty `order`. Work through that order first to "
                "last, one item at a time, each with `/gin:execute --scheduled <workflow_id>`: " + names + ". "
                "An item blocked with `gin schedule block` leaves `order` and counts as handled: the goal is met once "
                "`order` is empty, without asking anyone.")
    if not shown.waiting and not shown.stale:
        return "No goal: the schedule is empty."
    parts = [f"{item.id} ({item.reason})" for item in [*shown.waiting, *shown.stale]]
    parts += [f"{item.id} (blocked)" for item in classify(snapshot)["blocked"]]
    return "No goal: nothing in the schedule can run: " + ", ".join(parts)
