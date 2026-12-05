"""`gin execute prepare`: select and claim the epic's tracks that need no person, and print the input of one
workflow run on Claude Code.

`prepare` decides first whether the run stays in the session (another harness, the review ledger, team mode,
workflows disabled, or a standalone bead) and then writes nothing. Otherwise it selects the ready and `in_progress` tracks in dependency
order, leaves out each track that waits on a person or on another track, resolves each track's route, review mode,
reviewer route, and worktree, claims the open ones, and writes the run file."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import uuid
from typing import Any, Mapping, Sequence

from . import orchestrate, routes, tasks, workspace, worktrees
from .assignments import _SAFE_WORKFLOW_ID
from .atomic import atomic_write_text
from .catalog import catalog_for
from .checkout import main_checkout
from .configuration import ConfigValidationError, resolve_effective_config
from .events import WorkflowEvent
from .executables import tool
from .goal import HUMAN_GATE, unattended
from .lifecycle_cli import _epic_record, _recorded_epic
from .plan_reader import PlanDoc, read_plan, track_text
from .prep import tracks_of
from .project import project_settings
from .project_detect import detect_project
from .provider_config import PROVIDER_DEFAULT
from .reviewer import is_docs, review_route
from .team import load_team
from .team_pending import lane_bead, track_lane

RUNTIME = ".agent-workflow/runtime/execute"
HARNESS = "claude"
REVIEW_COMPLETED = "review.completed"
HELD = "execute.held"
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


def _workflows_off(checkout: Path) -> str | None:
    """Why Claude Code workflows are disabled, from the environment and the settings files gin can read."""
    if os.environ.get("CLAUDE_CODE_DISABLE_WORKFLOWS", "") not in ("", "0"):
        return "CLAUDE_CODE_DISABLE_WORKFLOWS is set"
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for path in (home / "settings.json", checkout / ".claude/settings.json", checkout / ".claude/settings.local.json"):
        try:
            settings = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # simplified: a missing or unreadable settings file disables nothing
        if isinstance(settings, Mapping) and settings.get("disableWorkflows") is True:
            return f"disableWorkflows is true in {path}"
    return None


def _in_session(checkout: Path, harness: str, ledger: bool, team: bool) -> str | None:
    if harness != HARNESS:
        return f"the main harness is {harness or 'unknown'}, not {HARNESS}"
    if ledger:
        return "project.review_ledger is true"
    if team:
        # simplified: lane runs in team mode come later; until then a team member runs the in-session loop
        return "team mode runs the in-session loop"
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


def _answers(comments: Sequence[Any], task_id: str) -> tuple[list[dict[str, str]], bool]:
    """The track's answered questions from the epic comments, and whether its latest question is unanswered."""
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
            files: Sequence[str]) -> dict[str, Any]:
    """Review mode and reviewer route before the diff exists, from the plan's files."""
    catalog = catalog_for(cfg, HARNESS)
    if review == "self_check":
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


def _closed(root: Path, bead: str, status: dict[str, Any]) -> bool:
    """Whether a blocker is closed, by the rule `orchestrate._ready` uses: a bead outside the epic is read with one
    `show`, and `external:<project>:<capability>` is closed once that project has shipped the capability."""
    if bead not in status and bead.startswith("external:"):
        executable = tool("bd", root)
        status[bead] = "closed" if executable and tasks._shipped(root, executable, bead) else None
    if bead not in status:
        try:
            shown = orchestrate._tracker(root, ["show", bead])
        except orchestrate.OrchestrateError:
            shown = None  # a blocker that cannot be read is open
        record = shown[0] if isinstance(shown, list) and shown else shown
        status[bead] = record.get("status") if isinstance(record, Mapping) else None
    return status[bead] == "closed"


def _left(bead: str, track: Mapping[str, Any], reason: str, epic: str, after: Sequence[str] = ()) -> dict[str, str]:
    if reason == "open_dependency":
        step = f"runs after {', '.join(after)}" if after else f"/gin:execute {bead}"
    elif reason == "question":
        step = f'answer with gin task comment {epic} "[gin answer] {bead}: ..."'
    else:
        step = f"/gin:execute {bead}"
    return {"id": bead, "title": str(track.get("title") or ""), "reason": reason, "next": step}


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
    team = load_team(cfg) is not None
    if lane is not None and not team:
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
        "tracks": [], "left": []}
    harness = config.harness or str(detect_project(root).get("harness") or "")
    reason = _in_session(checkout, harness, settings.review_ledger, team)
    if reason:
        return {**result, "status": "in_session", "reason": reason}, 0

    children = list(_tracker(root, ["list", "--parent", epic, "--all", "--limit", "0"]))
    beads = tracks_of(children)
    if not beads:  # a standalone bead has no plan track and no route in a manifest
        return {**result, "status": "in_session", "reason": "a standalone bead runs in the session"}, 0
    open_tracks, held, _ = unattended(beads)
    if not open_tracks:
        return {**result, "status": "nothing_ready", "reason": f"every track of epic {epic} is closed"}, 0
    try:
        ready = set(orchestrate._ready(root, epic))
    except orchestrate.OrchestrateError as error:
        raise PrepareError(str(error), 1) from error
    record, cause = _epic_record(root, epic, comments=True)
    if cause:
        raise PrepareError(f"tracker unavailable: {cause}", 1)
    comments = (record or {}).get("comments") or []
    status = {str(child["id"]): child.get("status") for child in children}

    selected: list[tuple[str, Mapping[str, Any], list[dict[str, str]], int]] = []
    for bead, track in open_tracks.items():
        answers, asked = _answers(comments, bead)
        cycle = _cycles_used(events, bead) + 1
        if bead in held:
            gate = "human_gate" if HUMAN_GATE in (track.get("labels") or []) else "depends_on_human_gate"
            result["left"].append(_left(bead, track, gate, epic))
        elif track.get("status") != "in_progress" and bead not in ready:
            after = [dep for dep in _blocks(track) if not _closed(root, dep, status)]
            result["left"].append(_left(bead, track, "open_dependency", epic, after))
        elif asked:
            result["left"].append(_left(bead, track, "question", epic))
        elif cycle > settings.max_cycles:
            result["left"].append(_left(bead, track, "review_cap", epic))
        elif state := _held(events, workflow_id, bead):
            result["left"].append(_left(bead, track, state, epic))
        else:
            selected.append((bead, track, answers, cycle))
    if not selected:
        waits = any(item["reason"] == "open_dependency" for item in result["left"])
        why = "open tracks wait on dependencies" if waits else "only tracks that need a person are left"
        return {**result, "status": "nothing_ready", "reason": why}, 0

    located = workspace.locate(root)
    cache: dict[str, tuple[PlanDoc, str]] = {}
    modes: set[str] = set()
    own: list[bool] = []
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
        path, branch, mine = _worktree(root, bead)
        own.append(mine)
        result["tracks"].append({
            "id": bead, "number": number, "title": str(track.get("title") or ""), "plan": plan, "text": text,
            "files": files, "reads": reads, "provider_role": role, "worktree": str(path), "branch": branch,
            "developer": None, "review": None, "max_cycles": settings.max_cycles,
            "validation": list(settings.verify_commands.values()) if settings.run_at == "track" else [],
            "run_at": settings.run_at, "answers": answers, "_cycle": cycle})
    # simplified: a later track without a route exits 2 after the earlier tracks' route.dispatched events were appended
    for entry in result["tracks"]:
        route, code = routes.dispatch(root, workflow_id, entry["id"])
        if code:
            raise PrepareError(str(route.get("message") or route), 2)
        model = None if route["model"] == PROVIDER_DEFAULT else route["model"]
        entry["developer"] = {"model": model, "effort": route["effort"], "actor": f"developer:{HARNESS}:{entry['id']}"}
        entry["review"] = {**_review(cfg, settings.review, model, route["effort"], entry["files"]),
                           "cycle": entry.pop("_cycle")}
    for bead, track, _, _ in selected:
        if track.get("status") == "open":
            try:
                orchestrate._tracker(root, ["update", bead, "--claim"])
            except orchestrate.OrchestrateError as error:
                raise PrepareError(f"cannot claim {bead}: {error}", 1) from error
    result["parallel"] = modes == {"parallel"} and all(own)
    run_file = checkout / result["run_file"]
    try:
        run_file.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(run_file, json.dumps(result, indent=2) + "\n")
        (checkout / result["results_file"]).unlink(missing_ok=True)
    except OSError as error:
        raise PrepareError(f"cannot write {run_file}: {error}", 1) from error
    return result, 0


def _lines(result: Mapping[str, Any]) -> list[str]:
    if result["status"] != "ready":
        found = [f"{result['status']}: {result['reason']}"]
    else:
        found = [f"{track['id']}: selected, Track {track['number']}, review {track['review']['mode']}, "
                 f"{track['worktree']}" for track in result["tracks"]]
    return found + [f"{item['id']}: left, {item['reason']}; next: {item['next']}" for item in result["left"]]


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="gin execute")
    commands = parser.add_subparsers(dest="command", required=True)
    prepare_parser = commands.add_parser("prepare")
    prepare_parser.add_argument("--workflow-id", required=True)
    prepare_parser.add_argument("--json", action="store_true")
    prepare_parser.add_argument("--lane")
    prepare_parser.add_argument("--repository", type=Path, default=None)
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    try:
        root = workspace.repository_root(args.repository)
        result, code = prepare(root, args.workflow_id, lane=args.lane)
    except workspace.WorkspaceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except PrepareError as error:
        print(f"error: {error}", file=sys.stderr)
        return error.code
    print(json.dumps(result, indent=2) if args.json else "\n".join(_lines(result)))
    return code
