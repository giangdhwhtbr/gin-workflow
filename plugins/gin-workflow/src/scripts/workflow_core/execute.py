"""`gin execute prepare`: select and claim the epic's tracks that need no person, and print the input of one
workflow run on Claude Code.

`prepare` decides first whether the run stays in the session (another harness, the review ledger, workflows
disabled, or a standalone bead) and then writes nothing. Otherwise it selects the ready and `in_progress` tracks in
dependency order, leaves out each track that waits on a person or on another track, resolves each track's route,
review mode, reviewer route, and worktree, claims the open ones, and writes the run file. In team mode it takes only
the tracks of the lane the member claimed, in the lane worktree.

`close` checks the summary of that run against the run file, git, and the review events, then closes each approved
track on evidence, posts questions and learnings on the epic, and records each held track. It reads every input before
it writes anything."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Iterator, Mapping, Sequence

from . import close_guard, orchestrate, routes, tasks, team_beads, team_host, workspace, worktrees
from .assignments import _SAFE_WORKFLOW_ID
from .atomic import atomic_write_many
from .catalog import catalog_for
from .checkout import main_checkout
from .configuration import ConfigValidationError, resolve_effective_config
from .events import EventPersistenceError, WorkflowEvent, WorkflowEventStore
from .execute_schemas import validate_summary
from .goal import _EXTERNAL, HUMAN_GATE, unattended
from .lifecycle_cli import _epic_record, _recorded_epic
from .plan_reader import PlanDoc, read_plan, track_text
from .prep import tracks_of
from .project import project_settings
from .project_detect import detect_project
from .provider_config import PROVIDER_DEFAULT
from .reviewer import is_docs, review_route
from .team import Member, TeamConfig, TeamError, load_team, require_member
from .team_pending import lane_bead, track_lane

RUNTIME = ".agent-workflow/runtime/execute"
HARNESS = "claude"
REVIEW_COMPLETED = "review.completed"
HELD = "execute.held"
STARTED = "execute.started"
HELD_STATES = ("failed", "blocked", "changes_requested")
_OUTSIDE_PLAN = "outside-the-plan"  # a non-docs path: the reviewer route for a diff that leaves the plan's files


class PrepareError(Exception):
    """A run that stops: `code` 1 for the tracker, the epic, a claim, or the branch; 2 for usage or configuration."""

    def __init__(self, message: str, code: int):
        super().__init__(message)
        self.code = code


def _tracker(root: Path, argv: Sequence[str]) -> Any:
    try:
        return orchestrate._tracker(root, argv)
    except orchestrate.OrchestrateError as error:
        raise PrepareError(str(error), 1) from error


def claude_settings(checkout: Path) -> Iterator[tuple[Path, Mapping[str, Any]]]:
    """Each readable Claude Code settings file gin looks at, with its mapping: user, project, project local."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for path in (home / "settings.json", checkout / ".claude/settings.json", checkout / ".claude/settings.local.json"):
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # simplified: a missing or unreadable settings file is skipped
        if isinstance(settings, Mapping):
            yield path, settings


def _workflows_off(checkout: Path) -> str | None:
    """Why Claude Code workflows are disabled, from the environment and the settings files gin can read."""
    if os.environ.get("CLAUDE_CODE_DISABLE_WORKFLOWS", "") not in ("", "0"):
        return "CLAUDE_CODE_DISABLE_WORKFLOWS is set"
    for path, settings in claude_settings(checkout):
        if settings.get("disableWorkflows") is True:
            return f"disableWorkflows is true in {path}"
    return None


def _in_session(checkout: Path, harness: str, ledger: bool) -> str | None:
    if harness != HARNESS:
        return f"the main harness is {harness or 'unknown'}, not {HARNESS}"
    if ledger:
        return "project.review_ledger is true"
    return _workflows_off(checkout)


def _cycles_used(events: Sequence[WorkflowEvent], task_id: str) -> int:
    """Reviews of the track since its last approved one."""
    # simplified: the rule of reviewer.cycles_used (gin-workflow-review-by-risk), which this branch does not have yet
    used = 0
    for event in events:
        if event.event_type == REVIEW_COMPLETED and event.task_id == task_id:
            payload = event.payload or {}
            used = 0 if payload.get("spec") == "approved" and payload.get("code") == "approved" else used + 1
    return used


def _held(events: Sequence[WorkflowEvent], workflow_id: str, task_id: str) -> str | None:
    """The state of the track's latest `execute.held` event when it holds the track."""
    state = None
    for event in events:
        if event.event_type == HELD and event.workflow_id == workflow_id and event.task_id == task_id:
            state = (event.payload or {}).get("state")
    return state if state in HELD_STATES else None


def _started_base(events: Sequence[WorkflowEvent], workflow_id: str, task_id: str) -> str | None:
    """The `base` of the track's earliest `execute.started` event in the workflow."""
    for event in events:
        if event.event_type == STARTED and event.workflow_id == workflow_id and event.task_id == task_id:
            return (event.payload or {}).get("base")
    return None


def _thread(comments: Sequence[Any], task_id: str) -> tuple[list[dict[str, str]], str | None]:
    """The track's answered questions from the epic comments, and its latest question when unanswered."""
    asked, answered = f"[gin question] {task_id}:", f"[gin answer] {task_id}:"
    pending: str | None = None
    found: list[dict[str, str]] = []
    for comment in comments:
        text = str(comment.get("text") or "").strip() if isinstance(comment, Mapping) else ""
        if text.startswith(asked):
            pending = text[len(asked):].strip()
        elif text.startswith(answered):
            found.append({"question": pending or "", "answer": text[len(answered):].strip()})
            pending = None
    return found, pending


def _answers(comments: Sequence[Any], task_id: str) -> tuple[list[dict[str, str]], bool]:
    """The track's answered questions, and whether its latest question is unanswered."""
    found, pending = _thread(comments, task_id)
    return found, pending is not None


def _blocks(track: Mapping[str, Any]) -> list[str]:
    return [str(dep.get("depends_on_id")) for dep in track.get("dependencies") or []
            if dep.get("type", "blocks") == "blocks"]


def _plan(root: Path, checkout: Path, plan: str, cache: dict[str, tuple[PlanDoc, str]]) -> tuple[PlanDoc, str]:
    """The plan a bead's `Plan:` line names, read from the checkout `prepare` runs in, else the main checkout."""
    if plan not in cache:
        path = root / plan if (root / plan).is_file() else checkout / plan
        try:
            body = path.read_text(encoding="utf-8")
        except OSError as error:
            raise PrepareError(f"cannot read plan {plan}: {error}", 1) from error
        cache[plan] = read_plan(path, body), body
    return cache[plan]


def _defaults(root: Path) -> set[str]:
    branches = {"main", "master"}
    try:
        entry = workspace.locate(root).entry
    except workspace.WorkspaceError:
        entry = None  # a broken workspace config leaves only main and master as default branches
    if entry is not None and entry.default_branch:
        branches.add(entry.default_branch)
    return branches


def _worktree(root: Path, task_id: str) -> tuple[Path, str, bool]:
    """The worktree the agents work in, its branch, and whether it is the track's own."""
    try:
        target = worktrees._target(root, task_id)
    except (ValueError, RuntimeError) as error:
        raise PrepareError(f"no worktree for {task_id}: {error}", 1) from error
    branch = orchestrate._worktree_branch(target) if target.is_dir() else None
    if branch:
        return target, branch, True
    branch = workspace.branch(root)
    if not branch or branch == "HEAD" or branch in _defaults(root):
        raise PrepareError(f"no branch for {task_id}: check out feat/<topic> first", 1)
    return root, branch, False


def _review(cfg: Mapping[str, Any], review: str, model: str | None, effort: str | None,
            files: Sequence[str], team: bool) -> dict[str, Any]:
    """Review mode and reviewer route before the diff exists, from the plan's files; every track of a lane run is
    reviewed by an agent."""
    catalog = catalog_for(cfg, HARNESS)
    if team:
        mode, reason = "independent", None
    elif review == "self_check":
        mode, reason = "self_check", "project"
    elif model == catalog.models[0] and effort == "low":
        mode, reason = "self_check", "route"
    elif files and all(is_docs(path) for path in files):
        mode, reason = "self_check", "docs_only"
    else:
        mode, reason = "independent", None
    reviewer_model, reviewer_effort = model, effort
    if model is not None:
        # a self check is replaced by this route only when the track changed a file outside its plan
        changed = [*files, _OUTSIDE_PLAN] if mode == "self_check" else list(files)
        try:
            reviewer_model, reviewer_effort, _ = review_route(catalog, model, effort, changed)
        except ValueError as error:
            raise PrepareError(f"invalid configuration: model {model} is not in the {HARNESS} catalog", 2) from error
    return {"mode": mode, "reason": reason, "model": reviewer_model, "effort": reviewer_effort,
            "actor": f"reviewer:{HARNESS}:session-{uuid.uuid4().hex[:8]}"}


def _left(bead: str, track: Mapping[str, Any], reason: str, epic: str, after: Sequence[str] = ()) -> dict[str, str]:
    if reason == "open_dependency":
        step = f"runs after {', '.join(after)}" if after else f"/gin:execute {bead}"
    elif reason == "question":
        step = f'answer with gin task comment {epic} "[gin answer] {bead}: ..."'
    else:
        step = f"/gin:execute {bead}"
    return {"id": bead, "title": str(track.get("title") or ""), "reason": reason, "next": step}


@dataclass(frozen=True)
class Selection:
    """What `prepare` would select, read without a write: `open` every open track in dependency order, `tracks` the
    selected ones, `left` the tracks it leaves out; `in_session` why the run would stay in the session, `lane` and
    `lane_problem` the team lane, or why none could be chosen."""
    workflow_id: str
    epic: str
    open: tuple[str, ...]
    tracks: tuple[str, ...]
    left: tuple[dict[str, str], ...]
    in_session: str | None
    lane: str | None
    lane_problem: str | None


def _select(open_tracks: Mapping[str, Mapping[str, Any]], held: set[str], late: set[str], ready: set[str],
            comments: Sequence[Any], events: Sequence[WorkflowEvent], workflow_id: str, epic: str, max_cycles: int,
            team: bool, blocker_closed: Callable[[str], bool]
            ) -> tuple[list[tuple[str, Mapping[str, Any], list[dict[str, str]], int]], list[dict[str, str]]]:
    """Each open track in order: selected, or left out with its reason. Reads no tracker and writes nothing."""
    selected: list[tuple[str, Mapping[str, Any], list[dict[str, str]], int]] = []
    left: list[dict[str, str]] = []
    for bead, track in open_tracks.items():
        answers, asked = _answers(comments, bead)
        cycle = _cycles_used(events, bead) + 1
        description = str(track.get("description") or "")
        if track_lane(description) is None and lane_bead(description) is None:
            left.append(_left(bead, track, "not_in_plan", epic))
        elif bead in held:
            gate = "human_gate" if HUMAN_GATE in (track.get("labels") or []) else "depends_on_human_gate"
            left.append(_left(bead, track, gate, epic))
        elif bead in late or (bead not in ready and (team or track.get("status") != "in_progress")):
            after = [dep for dep in _blocks(track) if not blocker_closed(dep)]
            left.append(_left(bead, track, "open_dependency", epic, after))
        elif asked:
            left.append(_left(bead, track, "question", epic))
        elif cycle > max_cycles:
            left.append(_left(bead, track, "review_cap", epic))
        elif state := _held(events, workflow_id, bead):
            left.append(_left(bead, track, state, epic))
        else:
            selected.append((bead, track, answers, cycle))
    return selected, left


def _claimed_lane(children: Sequence[Mapping[str, Any]], member: Member, epic: str, lane: str | None) -> str:
    """`lane`, else the one lane of the epic with an open track the member holds an unexpired claim on."""
    now = team_beads.utc_now()
    open_lanes = {name for child in tracks_of(list(children)) if child.get("status") != "closed"
                  and lane_bead(str(child.get("description") or "")) is None
                  and (name := team_beads.lane_of(child)) is not None}
    if lane is not None:
        if lane not in open_lanes:
            raise PrepareError(f"lane {lane} has no open track in epic {epic}", 2)
        return lane
    claimed = sorted({team_beads.lane_of(child) for child in children if child.get("status") != "closed"
                      and team_beads.lane_of(child) in open_lanes
                      and (child.get("assignee") or "").lower() == member.email
                      and team_beads.claim_of(child) and not team_beads.claim_expired(child, now)})
    if not claimed:
        raise PrepareError(f"no claimed lane in epic {epic}: run gin team ready, then gin team claim <bead>", 1)
    if len(claimed) > 1:
        raise PrepareError(f"{member.email} holds lanes {', '.join(claimed)} in epic {epic}; "
                           "pick one with --lane NAME", 2)
    return claimed[0]


def _lane_candidates(root: Path, team: TeamConfig, member: Member, lane: str,
                     open_tracks: Mapping[str, Mapping[str, Any]]) -> set[str]:
    """The lane's tracks `gin team ready` lists for the member, and its `in_progress` tracks the member holds."""
    try:
        rows = team_beads.ready(root, team, member, exclude=("prep",))
    except TeamError as error:
        raise PrepareError(f"tracker unavailable: {error}", 1) from error
    found = {str(row["id"]) for row in rows if row.get("lane") == lane}
    return found | {bead for bead, track in open_tracks.items() if track.get("status") == "in_progress"
                    and (track.get("assignee") or "").lower() == member.email}


def _external_waiting(root: Path) -> frozenset[str]:
    """The open `external:` placeholders: the tracks of other lanes that have not merged."""
    rows = _tracker(root, ["list", "--status", "open", "--limit", "0"])
    return frozenset(str(row["id"]) for row in rows or [] if _EXTERNAL.match(str(row.get("title") or "")))


def _claim_lane(root: Path, team: TeamConfig, member: Member,
                bead: str) -> tuple[Path, str, list[dict[str, Any]], str | None]:
    """Claim the track, which renews the lane's lease; its lane worktree, branch, missing `external:` merges, and the
    claim's note about the lane branch."""
    try:
        made = team_beads.claim(root, team, member, bead)
        if not made.get("worktree"):
            raise PrepareError(f"no lane worktree for {bead}", 1)
        worktree = Path(made["worktree"])
        missing = team_beads.deps_for(root, bead, cwd=worktree)["missing"]
    except (team_beads.SyncConflict, TeamError) as error:
        raise PrepareError(str(error), 1) from error
    return worktree, str(made["branch"]), missing, made.get("note")


def prepare(root: Path, workflow_id: str, *, lane: str | None = None) -> tuple[dict[str, Any], int]:
    if not _SAFE_WORKFLOW_ID.fullmatch(workflow_id):
        raise PrepareError(f"unsafe path characters in workflow id '{workflow_id}'", 2)
    checkout = main_checkout(root)
    try:
        config = resolve_effective_config(checkout, write=False).config
    except ConfigValidationError as error:
        raise PrepareError(f"invalid configuration: {error}", 2) from error
    cfg = config.to_dict()
    settings = project_settings(cfg)
    team = load_team(cfg)
    if lane is not None and team is None:
        raise PrepareError("--lane needs team mode", 2)
    try:
        events = orchestrate._events(root)
    except orchestrate.OrchestrateError as error:
        raise PrepareError(str(error), 1) from error
    # the epic comes only from an orchestration.ready event, so a recorded epic means orchestration_ready holds
    epic = _recorded_epic(events, workflow_id)
    if not epic:
        raise PrepareError(f"no epic recorded for {workflow_id}; run /gin:orchestrate first", 1)
    result: dict[str, Any] = {
        "status": "ready", "reason": None, "workflow_id": workflow_id, "epic": epic, "parallel": False, "team": None,
        "run_file": f"{RUNTIME}/{workflow_id}.run.json", "results_file": f"{RUNTIME}/{workflow_id}.results.json",
        "tracks": [], "left": [], "args": None}
    harness = config.harness or str(detect_project(root).get("harness") or "")
    reason = _in_session(checkout, harness, settings.review_ledger)
    if reason:
        return {**result, "status": "in_session", "reason": reason}, 0

    children = list(_tracker(root, ["list", "--parent", epic, "--all", "--limit", "0"]))
    beads = tracks_of(children)
    if not beads:  # a standalone bead has no plan track and no route in a manifest
        return {**result, "status": "in_session", "reason": "a standalone bead runs in the session"}, 0
    open_tracks, held, _ = unattended(beads)
    if not open_tracks:
        return {**result, "status": "nothing_ready", "reason": f"every track of epic {epic} is closed"}, 0
    late: set[str] = set()
    warnings: list[str] = []  # team mode: what the host or the lane branch could not settle
    if team is None:
        try:
            ready = set(orchestrate._ready(root, epic))
        except orchestrate.OrchestrateError as error:
            raise PrepareError(str(error), 1) from error
    else:
        try:
            member = require_member(root, team)
        except TeamError as error:
            raise PrepareError(str(error), 1) from error
        lane = _claimed_lane(children, member, epic, lane)
        try:
            team_beads.deps(root, team)  # closes the placeholders of other lanes that merged
        except team_host.HostUnavailable as error:
            warnings.append(f"cannot ask the host whether other lanes merged: {error}")
        except TeamError as error:
            raise PrepareError(f"tracker unavailable: {error}", 1) from error
        open_tracks, held, late = unattended(beads, waiting=_external_waiting(root))
        open_tracks = {bead: track for bead, track in open_tracks.items() if team_beads.lane_of(track) == lane}
        ready = _lane_candidates(root, team, member, lane, open_tracks)
    record, cause = _epic_record(root, epic, comments=True)
    if cause:
        raise PrepareError(f"tracker unavailable: {cause}", 1)
    comments = (record or {}).get("comments") or []
    status = {str(child["id"]): child.get("status") for child in children}

    selected, left = _select(open_tracks, held, late, ready, comments, events, workflow_id, epic, settings.max_cycles,
                             team is not None, lambda dep: orchestrate._blocker_closed(root, dep, status))
    result["left"].extend(left)
    places: dict[str, tuple[Path, str]] = {}
    if team is not None:
        # the claim runs before the read-only steps below, because the lane worktree and deps_for come from it
        for item in list(selected):
            worktree, branch, missing, note = _claim_lane(root, team, member, item[0])
            if note and note not in warnings:
                warnings.append(note)
            if missing:  # a merge of another lane is not in the lane worktree yet
                selected.remove(item)
                left = _left(item[0], item[1], "open_dependency", epic)
                result["left"].append({**left, "next": missing[0]["reason"]})
            else:
                places[item[0]] = (worktree, branch)
                result["team"] = {"member": member.email, "lane": lane, "branch": branch, "worktree": str(worktree)}
    warning = "; ".join(f"warning: {text}" for text in warnings) or None
    if not selected:
        waits = any(item["reason"] == "open_dependency" for item in result["left"])
        why = "open tracks wait on dependencies" if waits else "only tracks that need a person are left"
        return {**result, "status": "nothing_ready", "reason": f"{why}; {warning}" if warning else why}, 0
    result["reason"] = warning

    located = workspace.locate(root)
    cache: dict[str, tuple[PlanDoc, str]] = {}
    modes: set[str] = set()
    own: list[bool] = []
    heads: dict[str, str] = {}  # the HEAD of the path each track works in
    for bead, track, answers, cycle in selected:  # read-only steps first: a refusal here changes nothing
        description = str(track.get("description") or "")
        found = track_lane(description) if lane_bead(description) is None else None
        plan, number, text, files, reads, role = "", 0, description, [], [], ""
        if found is not None:
            plan, number = found[0], found[1]
            doc, body = _plan(root, checkout, plan, cache)
            spec = next((spec for spec in doc.tracks if spec.number == number), None)
            if spec is None:
                raise PrepareError(f"{bead}: plan {plan} has no Track {number}", 1)
            modes.add(doc.workers_mode)
            text, files, role = track_text(body, number), list(spec.base.files), spec.provider_role
            reads = list(spec.base.reads) if located.workspace is not None else []
        # the tracks of a lane share its worktree, so a lane run is never parallel
        path, branch, mine = (*places[bead], False) if team is not None else _worktree(root, bead)
        own.append(mine)
        head = orchestrate._git(path, "rev-parse", "HEAD")
        if head.returncode:
            raise PrepareError(f"cannot read HEAD of {path} for {bead}: {head.stderr.strip()}", 1)
        heads[bead] = head.stdout.strip()
        result["tracks"].append({
            "id": bead, "number": number, "title": str(track.get("title") or ""), "plan": plan, "text": text,
            "files": files, "reads": reads, "provider_role": role, "worktree": str(path), "branch": branch,
            "developer": None, "review": None, "max_cycles": settings.max_cycles,
            "validation": list(settings.verify_commands.values()) if settings.run_at == "track" else [],
            "run_at": settings.run_at, "answers": answers, "_cycle": cycle})
    bases = {bead: _started_base(events, workflow_id, bead) for bead in heads}
    # simplified: a later track without a route exits 2 after the earlier tracks' route.dispatched events were appended
    for entry in result["tracks"]:
        route, code = routes.dispatch(root, workflow_id, entry["id"])
        if code:
            raise PrepareError(str(route.get("message") or route), 2)
        model = None if route["model"] == PROVIDER_DEFAULT else route["model"]
        entry["developer"] = {"model": model, "effort": route["effort"], "actor": f"developer:{HARNESS}:{entry['id']}"}
        entry["review"] = {**_review(cfg, settings.review, model, route["effort"], entry["files"], team is not None),
                           "cycle": entry.pop("_cycle"), "base": bases[entry["id"]]}
    for bead, base in bases.items():
        if base is None:
            _start(root, workflow_id, bead, heads[bead])
    for bead, track, _, _ in selected:
        if team is None and track.get("status") == "open":
            try:
                orchestrate._tracker(root, ["update", bead, "--claim"])
            except orchestrate.OrchestrateError as error:
                raise PrepareError(f"cannot claim {bead}: {error}", 1) from error
    result["parallel"] = modes == {"parallel"} and all(own)
    run_file = checkout / result["run_file"]
    files: dict[Path, bytes] = {}
    args_tracks = []  # each track without its text, which the agents read from `text_file`
    for entry in result["tracks"]:
        path = checkout / RUNTIME / f"{entry['id']}.md"
        files[path] = entry["text"].encode("utf-8")
        args_tracks.append({**{key: value for key, value in entry.items() if key != "text"}, "text_file": str(path)})
    result["args"] = {"workflow_id": workflow_id, "epic": epic, "parallel": result["parallel"], "tracks": args_tracks}
    files[run_file] = (json.dumps(result, indent=2) + "\n").encode("utf-8")
    try:
        run_file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_many(files)
        (checkout / result["results_file"]).unlink(missing_ok=True)
    except OSError as error:
        raise PrepareError(f"cannot write the run files in {run_file.parent}: {error}", 1) from error
    return result, 0


def selection(root: Path, workflow_id: str) -> Selection:
    """The read path of `prepare` without a write: no claim, event, run file, route, or `team_beads.deps`."""
    if not _SAFE_WORKFLOW_ID.fullmatch(workflow_id):
        raise PrepareError(f"unsafe path characters in workflow id '{workflow_id}'", 2)
    checkout = main_checkout(root)
    try:
        config = resolve_effective_config(checkout, write=False).config
    except ConfigValidationError as error:
        raise PrepareError(f"invalid configuration: {error}", 2) from error
    cfg = config.to_dict()
    settings = project_settings(cfg)
    team = load_team(cfg)
    try:
        events = orchestrate._events(root)
    except orchestrate.OrchestrateError as error:
        raise PrepareError(str(error), 1) from error
    epic = _recorded_epic(events, workflow_id)
    if not epic:
        raise PrepareError(f"no epic recorded for {workflow_id}; run /gin:orchestrate first", 1)
    harness = config.harness or str(detect_project(root).get("harness") or "")
    in_session = _in_session(checkout, harness, settings.review_ledger)
    children = list(_tracker(root, ["list", "--parent", epic, "--all", "--limit", "0"]))
    beads = tracks_of(children)
    if not beads:
        return Selection(workflow_id, epic, (), (), (), in_session or "a standalone bead runs in the session",
                         None, None)
    open_tracks, held, _ = unattended(beads)
    late: set[str] = set()
    lane: str | None = None
    if team is None:
        try:
            ready = set(orchestrate._ready(root, epic))
        except orchestrate.OrchestrateError as error:
            raise PrepareError(str(error), 1) from error
    else:
        try:
            member = require_member(root, team)
        except TeamError as error:
            raise PrepareError(str(error), 1) from error
        try:
            lane = _claimed_lane(children, member, epic, None)
        except PrepareError as error:
            return Selection(workflow_id, epic, tuple(open_tracks), (), (), in_session, None, str(error))
        open_tracks, held, late = unattended(beads, waiting=_external_waiting(root))
        open_tracks = {bead: track for bead, track in open_tracks.items() if team_beads.lane_of(track) == lane}
        ready = _lane_candidates(root, team, member, lane, open_tracks)
    record, cause = _epic_record(root, epic, comments=True)
    if cause:
        raise PrepareError(f"tracker unavailable: {cause}", 1)
    comments = (record or {}).get("comments") or []
    status = {str(child["id"]): child.get("status") for child in children}
    chosen, left = _select(open_tracks, held, late, ready, comments, events, workflow_id, epic, settings.max_cycles,
                           team is not None, lambda dep: orchestrate._blocker_closed(root, dep, status))
    return Selection(workflow_id, epic, tuple(open_tracks), tuple(item[0] for item in chosen), tuple(left),
                     in_session, lane, None)


def _is_ancestor(path: Path, commit: str, tip: str) -> bool:
    return orchestrate._git(path, "merge-base", "--is-ancestor", commit, tip).returncode == 0


def _review_event(events: Sequence[WorkflowEvent], workflow_id: str, task_id: str) -> Mapping[str, Any] | None:
    """The payload of the workflow's latest track-scope `review.completed` event of the track."""
    # simplified: reads the events as _cycles_used does; the upgrade path is reviewer.py of gin-workflow-review-by-risk
    found = None
    for event in events:
        payload = event.payload or {}
        if (event.event_type == REVIEW_COMPLETED and event.workflow_id == workflow_id
                and (event.task_id or payload.get("task_id")) == task_id and payload.get("scope") == "track"):
            found = payload
    return found


def _marks(events: Sequence[WorkflowEvent], workflow_id: str, bead: str, listed: Sequence[str]) -> list[str]:
    """The commits of other tracks: the head of each of their track reviews recorded before the latest review of this
    track, since a track reviewed earlier made its commits before this track's run, and the commits `listed` in the
    summary."""
    heads: list[str] = []
    before: list[str] = []
    for event in events:
        payload = event.payload or {}
        if event.event_type != REVIEW_COMPLETED or payload.get("scope") != "track":
            continue
        if (event.task_id or payload.get("task_id")) != bead:
            heads.append(str(payload.get("head") or ""))
        elif event.workflow_id == workflow_id:
            before = list(heads)
    return [mark for mark in (*before, *listed) if mark]


def _owns_worktree(root: Path, bead: str, path: Path) -> bool:
    """Whether `path` is the track's own worktree, not one that other tracks share."""
    try:
        return worktrees._target(root, bead) == path.resolve()
    except (ValueError, RuntimeError):
        return False


def _since(path: Path, base: str, head: str, marks: Sequence[str]) -> list[str] | str:
    """The commits after `base` up to `head`, oldest first, as `<sha>`; or why git could not list them. A mark is a
    commit of another track (its review head or a commit it listed) and starts the range after the latest one that
    lies between `base` and `head`."""
    for mark in marks:
        if _is_ancestor(path, base, mark) and _is_ancestor(path, mark, head):
            base = mark
    listed = orchestrate._git(path, "log", "--reverse", "--format=%H %h", f"{base}..{head}")
    if listed.returncode:
        return f"cannot list the commits since {base[:7]}: {listed.stderr.strip()}"
    return listed.stdout.splitlines()


def _commits(path: Path, review: Mapping[str, Any], base: str | None, marks: Sequence[str],
             listed: Sequence[str]) -> tuple[list[str], str | None]:
    """The commits of the track, the listed ones first and then those since its start that the list leaves out; or
    why they cannot be read."""
    found = list(listed)
    head, shown = str(review.get("head") or ""), None
    if base and head:
        # simplified: another track's commit that no review head, listed commit, or summary entry marks is taken as the
        # track's own; the upgrade path is a commit trailer or a per-track branch
        shown = _since(path, base, head, marks)
        if isinstance(shown, str):
            return found, shown
        found += [short for full, short in map(str.split, shown) if not any(full.startswith(item) for item in listed)]
    if not found:
        return found, "no commit since its review base" + (f" {base[:7]}" if base else "")
    return found, None


def _refusal(path: Path, branch: str, commits: Sequence[str], review: Mapping[str, Any] | None,
             docs_only: bool, base: str | None = None, marks: Sequence[str] = (), own: bool = False
             ) -> tuple[list[str], str | None]:
    """The commits of an `approved` track, and why it may not close: a commit missing from its branch, no approving
    review of them, or no commit at all since the track started. `base` is where the track started and `marks` are
    the commits of other tracks; `own` is a worktree of the track alone, where a commit after the review is refused."""
    for commit in commits:
        if not _is_ancestor(path, commit, branch):
            return list(commits), f"commit {commit} is not on {branch}"
    if review is None or review.get("spec") != "approved" or review.get("code") != "approved":
        return list(commits), "no approved review recorded"
    head = str(review.get("head") or "")
    for commit in commits:
        if not head or not _is_ancestor(path, commit, head):
            return list(commits), f"commit {commit} is newer than the approved review"
    found, why = _commits(path, review, base, marks, commits)
    if why:
        return found, why
    if head and not _is_ancestor(path, head, branch):
        return found, f"commit {head[:7]} of the approved review is not on {branch}"
    if own:
        later = orchestrate._git(path, "log", "--reverse", "--format=%h", f"{head}..{branch}")
        if later.returncode:
            return found, f"cannot list the commits after the review: {later.stderr.strip()}"
        if later.stdout.strip():
            return found, f"commit {later.stdout.split()[0]} is newer than the approved review"
    if review.get("mode") == "self_check" and docs_only:
        for commit in found:
            shown = orchestrate._git(path, "show", "--name-only", "--format=", commit)
            if shown.returncode or not all(is_docs(name) for name in shown.stdout.splitlines()):
                return found, "self check recorded on a diff with non-docs files"
    return found, None


def _reason(entry: Mapping[str, Any], review: Mapping[str, Any], commits: Sequence[str]) -> str:
    passed = [test["command"] for test in entry["tests"] if test.get("status") == "passed"]
    actor = "self_check" if review.get("mode") == "self_check" else review.get("actor")
    tests = f"tests {len(passed)} passed" + (f": {', '.join(passed)}" if passed else "")
    return (f"commits {', '.join(commits)}; {tests}; spec approved, code approved; "
            f"cycle {review.get('cycle')}; reviewer {actor}")


def _close_bead(root: Path, bead: str, reason: str) -> str | None:
    """Close the bead through the close guard of `gin task close`; why it did not close, else None."""
    try:
        argv, error = close_guard.check(root, ["close", bead, "--reason", reason], workspace.ledger_root(root))
        if error:
            return error
        _tracker(root, argv)
    except (ConfigValidationError, PrepareError) as error:
        return f"cannot close {bead}: {error}"
    return None


def _post(root: Path, epic: str, text: str, seen: set[str], markdown: bool) -> str | None:
    """Comment on the epic unless the same text is there; the warning when it cannot, else None."""
    if markdown:
        return f"markdown backend has no comments: {text}"
    if text in seen:
        return None
    try:
        _tracker(root, ["comments", "add", epic, text])
    except PrepareError as error:
        return f"not posted: {error}"
    seen.add(text)
    return None


def _learn(root: Path, epic: str, bead: str, entries: Sequence[Mapping[str, Any]], seen: set[str],
           markdown: bool) -> list[str]:
    warnings = []
    for entry in entries:
        fact = str(entry.get("fact") or "").strip()
        if not fact:
            warnings.append("learn entry without fact is not posted")
            continue
        text = f"[gin learn] execute {bead}: {fact.rstrip('.')}. Evidence: {str(entry.get('evidence') or '').strip()}"
        warning = _post(root, epic, text, seen, markdown)
        if warning:
            warnings.append(warning)
    return warnings


def _hold(root: Path, workflow_id: str, bead: str, state: str, cause: str) -> None:
    store = WorkflowEventStore(main_checkout(root) / ".agent-workflow/runtime/events.jsonl")
    try:
        store.append(WorkflowEvent.create(
            event_type=HELD, workflow_id=workflow_id, task_id=bead,
            payload={"task_id": bead, "state": state, "cause": cause}, idempotency_key=f"{bead}:{state}:{cause}"))
    except (EventPersistenceError, OSError) as error:
        raise PrepareError(f"cannot write the event log: {error}", 1) from error


def _start(root: Path, workflow_id: str, bead: str, base: str) -> None:
    store = WorkflowEventStore(main_checkout(root) / ".agent-workflow/runtime/events.jsonl")
    try:
        store.append(WorkflowEvent.create(
            event_type=STARTED, workflow_id=workflow_id, task_id=bead,
            payload={"task_id": bead, "base": base}, idempotency_key=f"{bead}:{STARTED}"))
    except (EventPersistenceError, OSError) as error:
        raise PrepareError(f"cannot write the event log: {error}", 1) from error


def _cause(entry: Mapping[str, Any]) -> str:
    if entry["state"] == "changes_requested":
        return f"review cycle cap reached: {', '.join(finding['id'] for finding in entry['open_findings'])}"
    return str((entry["cause"] if entry["state"] == "failed" else entry["blocker"]) or "no cause given")


def _read_json(path: Path, what: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise PrepareError(f"cannot read {what} {path}: {error}", 2) from error
    except ValueError as error:
        raise PrepareError(f"{what} {path} is not JSON: {error}", 2) from error


def _preflight(root: Path, workflow_id: str, results: Path
               ) -> tuple[Mapping[str, Any], dict[str, Mapping[str, Any]], dict[str, bool], Mapping[str, Any] | None]:
    """Read and check every input without writing: the summary, the run file's tracks, which beads are closed, and
    the run file's lane in team mode."""
    checkout = main_checkout(root)
    # `prepare` prints `results_file` relative to the main checkout
    summary = _read_json(results if results.is_absolute() or results.exists() else checkout / results, "results file")
    try:
        validate_summary(summary)
    except ValueError as error:
        raise PrepareError(f"invalid summary: {error}", 2) from error
    run = _read_json(checkout / f"{RUNTIME}/{workflow_id}.run.json", "run file")
    if not isinstance(run, Mapping):
        raise PrepareError("run file is not an object", 2)
    tracks = {str(item.get("id")): item for item in run.get("tracks") or [] if isinstance(item, Mapping)}
    if summary["workflow_id"] != workflow_id:
        raise PrepareError(f"summary is for workflow {summary['workflow_id']}, not {workflow_id}", 2)
    if summary["epic"] != run.get("epic"):
        raise PrepareError(f"summary epic {summary['epic']} is not the epic of the run file", 2)
    ids = [entry["id"] for entry in summary["tracks"]]
    if len(set(ids)) != len(ids):
        raise PrepareError("summary names a track twice", 2)
    for bead in ids:
        if bead not in tracks:
            raise PrepareError(f"summary names {bead}, which the run file does not hold", 2)
    closed = {}
    for bead in ids:
        try:
            shown = orchestrate._tracker(root, ["show", bead])
        except orchestrate.OrchestrateError as error:
            raise PrepareError(f"tracker unavailable: {error}", 2) from error
        record = shown[0] if isinstance(shown, list) and shown else shown
        closed[bead] = isinstance(record, Mapping) and record.get("status") == "closed"
    lane = run.get("team")
    return summary, tracks, closed, lane if isinstance(lane, Mapping) else None


def _handle(root: Path, workflow_id: str, epic: str, entry: Mapping[str, Any], track: Mapping[str, Any],
            events: Sequence[WorkflowEvent], comments: Sequence[Any], seen: set[str],
            markdown: bool, others: Sequence[str]) -> tuple[str, str]:
    """The action taken on one open track of the summary, and its detail."""
    bead, state = entry["id"], entry["state"]
    action, detail = "left_in_progress", ""
    if state == "approved":
        review = _review_event(events, workflow_id, bead)
        docs_only = (track.get("review") or {}).get("reason") == "docs_only"
        path = Path(track["worktree"])
        commits, why = _refusal(path, str(track["branch"]), entry["commits"], review, docs_only,
                                _started_base(events, workflow_id, bead) or (track.get("review") or {}).get("base"),
                                _marks(events, workflow_id, bead, others), _owns_worktree(root, bead, path))
        if why is None:
            detail = _reason(entry, review or {}, commits)
            why = _close_bead(root, bead, detail)
        action, detail = ("closed", detail) if why is None else ("refused", why)
    elif state == "needs_clarification":
        question = str(entry["question"] or "").strip()
        if not question:
            detail = "needs_clarification without a question"
        elif markdown:
            detail = f"question: {question}"
        elif _thread(comments, bead)[1] == question:
            detail = "the question is already open"
        else:
            warning = _post(root, epic, f"[gin question] {bead}: {question}", set(), markdown)
            action, detail = ("left_in_progress", warning) if warning else ("question_posted", question)
    else:
        detail = _cause(entry)
        _hold(root, workflow_id, bead, state, detail)
    warnings = _learn(root, epic, bead, entry["learn"], seen, markdown)
    return action, "; ".join(filter(None, [detail, *(f"warning: {text}" for text in warnings)]))


def _sync_lane(root: Path) -> str | None:
    """Share the closes through `bd dolt` when `team.beads_sync` is set; why they are not shared, else None."""
    try:
        team = load_team(resolve_effective_config(main_checkout(root), write=False).config.to_dict())
        if team is not None and team.beads_remote:
            team_beads.sync(root)
    except (ConfigValidationError, team_beads.SyncConflict, TeamError) as error:
        return f"the beads are closed but not shared: {error}; run gin team sync"
    return None


def close(root: Path, workflow_id: str, results: Path) -> tuple[dict[str, Any], int]:
    """Handle each track of the summary as its state requires. Every input is read before anything is written."""
    if not _SAFE_WORKFLOW_ID.fullmatch(workflow_id):
        raise PrepareError(f"unsafe path characters in workflow id '{workflow_id}'", 2)
    summary, tracks, closed, lane = _preflight(root, workflow_id, results)
    epic = summary["epic"]
    try:
        markdown = tasks.backend(root) == "markdown"
        events = orchestrate._events(root)
    except (ConfigValidationError, orchestrate.OrchestrateError) as error:
        raise PrepareError(f"tracker unavailable: {error}", 2) from error
    comments: Sequence[Any] = []
    if not markdown:
        record, cause = _epic_record(root, epic, comments=True)
        if cause:
            raise PrepareError(f"tracker unavailable: {cause}", 2)
        comments = (record or {}).get("comments") or []
    seen = {str(comment.get("text") or "").strip() for comment in comments if isinstance(comment, Mapping)}

    out: list[dict[str, str]] = []
    for entry in summary["tracks"]:
        if closed[entry["id"]]:
            action, detail = "already_closed", "the bead is already closed"
        else:
            others = [commit for item in summary["tracks"] if item is not entry for commit in item["commits"]]
            action, detail = _handle(root, workflow_id, epic, entry, tracks[entry["id"]], events, comments, seen,
                                     markdown, others)
        out.append({"id": entry["id"], "state": entry["state"], "action": action, "detail": detail})
    refused = any(item["action"] == "refused" for item in out)
    opened = any(item["action"] == "closed" for item in out)
    push, warning = None, None
    if lane is not None:
        warning = _sync_lane(root)
        if opened:  # the skill runs the push; nothing here asks the host or opens a pull request
            push = {"worktree": lane["worktree"], "branch": lane["branch"],
                    "command": f"git -C {lane['worktree']} push -u origin {lane['branch']}"}
    result = {"status": "refused" if refused else "ok", "workflow_id": workflow_id, "epic": epic, "tracks": out,
              "push": push, "warning": warning,
              "next": f"gin execute prepare --workflow-id {workflow_id} --json" if opened else "none"}
    return result, 1 if refused or warning else 0


def _lines(result: Mapping[str, Any]) -> list[str]:
    if result["status"] != "ready":
        found = [f"{result['status']}: {result['reason']}"]
    else:
        found = [f"{track['id']}: selected, Track {track['number']}, review {track['review']['mode']}, "
                 f"{track['worktree']}" for track in result["tracks"]]
        found += [result["reason"]] if result["reason"] else []
    return found + [f"{item['id']}: left, {item['reason']}; next: {item['next']}" for item in result["left"]]


def _close_lines(result: Mapping[str, Any]) -> list[str]:
    found = [f"{item['id']}: {item['action']} ({item['detail']})" for item in result["tracks"]]
    return found + ([f"warning: {result['warning']}"] if result["warning"] else [])


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="gin execute")
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--workflow-id", required=True)
    prepare_parser.add_argument("--json", action="store_true")
    prepare_parser.add_argument("--lane")
    prepare_parser.add_argument("--repository", type=Path, default=None)
    close_parser = commands.add_parser("close")
    close_parser.add_argument("--workflow-id", required=True)
    close_parser.add_argument("--results", type=Path, required=True)
    close_parser.add_argument("--json", action="store_true")
    close_parser.add_argument("--repository", type=Path, default=None)
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    try:
        root = workspace.repository_root(args.repository)
        if args.command == "close":
            result, code = close(root, args.workflow_id, args.results)
            print(json.dumps(result, indent=2) if args.json else "\n".join(_close_lines(result)))
            return code
        result, code = prepare(root, args.workflow_id, lane=args.lane)
    except workspace.WorkspaceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except PrepareError as error:
        print(f"error: {error}", file=sys.stderr)
        return error.code
    print(json.dumps(result, indent=2) if args.json else "\n".join(_lines(result)))
    return code
