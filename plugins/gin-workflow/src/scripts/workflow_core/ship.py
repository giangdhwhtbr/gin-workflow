"""`gin ship`: the ship checks in one read-only call, and the merge, pr, keep, discard, and close options, solo, in team
mode (one lane), and in a workspace (one item per child repository, then the parent). A subcommand is an ordered tuple
of steps over one Context; each step returns a StepResult, and the run stops at the first failed step. Each step that
changes something reports `already done` when a former run applied it, so a second run resumes."""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime
import functools
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable, Mapping, Sequence

from . import epic_kind, feature_branch, specs, tasks, team_beads, team_host, team_pending, verification, workspace
from .catalog import catalog_for
from .checkout import Worktree, main_checkout, worktrees
from .configuration import ConfigValidationError
from .events import EventPersistenceError, WorkflowEventStore
from .executables import tool
from .hooks import status_report
from .hosts import adapter
from .prep import is_prep, tracks_of
from .prime import artifact_paths
from .reviewer import REVIEW_COMPLETED, is_approved, reviews
from .team import (TeamConfig, TeamError, check_lane_plan, check_plan_repos, has_policy, plan_lane,
                   plan_tracks, team_for_repo, valid_lane)
from .workspace import Workspace
from .worktrees import cleanup as remove_track_worktree

REVIEW_LEDGER = Path(__file__).resolve().parents[1] / "review-ledger.py"
AFTER_APPROVAL = (".planning/specs/", ".planning/reviews/", ".planning/knowledge/")
_APPROVED = re.compile(r"approved source matches commit ([0-9a-f]{40})")
_HEAD = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")  # a full SHA-1 or SHA-256 commit name, as a waiver records it
LEDGER_CLEANUP = "chore(reviews): remove the review ledgers of {epic}"


class ShipError(Exception):
    """A usage, tracker, or setup problem to fix before ship can run: exit 2."""

    def __init__(self, cause: str, next_step: str = ""):
        super().__init__(cause)
        self.cause = cause
        self.next = next_step


@dataclass(frozen=True)
class Context:
    main_root: Path            # the main checkout
    worktree: Path             # the checkout the command runs in
    branch: str                # "" on a detached HEAD
    base: str
    workflow_id: str
    epic: str                  # "" when the workflow has none
    standalone: bool           # the workflow is a bead that is its own epic
    children: tuple[Mapping[str, Any], ...]  # the epic's child beads, prep beads included
    topic: str                 # "" when neither the plan's Branch nor the current branch is feat/<topic>
    state: Mapping[str, Any]   # the payload of gin state
    team: TeamConfig | None
    space: Workspace | None
    sdd: bool
    ledger: bool
    run_at: str
    backend: str               # "beads" | "markdown"
    actor: str = ""            # --actor, else git config user.email
    subcommand: str = "merge"  # the gin ship subcommand that runs, named in each `next:` that reruns it
    evidence: str | None = None    # close: --evidence, a merge commit or a pull request URL
    new_branch: str | None = None  # pr: --branch, the branch a detached HEAD is pushed as
    title: str | None = None       # pr: --title
    body_file: str | None = None   # pr: --body-file
    planned_branch: str = ""   # the plan's `Branch` line when it is feat/<topic>; "" otherwise
    lane: str = ""             # team mode: the lane this ship delivers; "" outside team mode and for a standalone bead
    lane_branch: str = ""      # team mode: feat/<topic>-<lane>, the branch `gin team claim` made from the track beads
    lane_repository: str = ""  # team mode in a workspace: the child path of the lane's `Repo:`; "" for the parent
    base_given: bool = False   # --base was passed
    repository_evidence: tuple[str, ...] = ()  # workspace close: each --evidence `<repo>:<commit>` or `parent:<commit>`
    repositories: tuple[str, ...] = ()  # workspace, outside team mode: the child paths the plan's tracks name, in order
    parent: Path | None = None  # a child's context: the workspace parent, which holds the events and track worktrees
    batch_trial: str = ""      # gin ship batch merge: the trial tree the verify commands passed on; "" outside a batch
    # The one mutable part: what a step finds for later steps of the same run ("merge commit"); not hashed or compared.
    found: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)


@dataclass(frozen=True)
class StepResult:
    name: str
    status: str                # "ok" | "warn" | "skipped" | "failed"
    detail: str = ""
    cause: str = ""
    next: str = ""
    applied: tuple[str, ...] = ()  # a failed step: the parts it applied before it stopped, such as repositories


def _step_json(result: StepResult) -> dict[str, Any]:
    return {key: value for key, value in asdict(result).items() if key != "applied"}


Step = Callable[[Context], StepResult]


def _git(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=cwd, text=True, capture_output=True, check=False)


def _home(context: Context) -> Path:
    """The checkout that holds the workflow's events and `.planning/worktrees/`: the workspace parent for a child."""
    return context.parent or context.main_root


def _events(main_root: Path) -> list:
    path = main_root / ".agent-workflow/runtime/events.jsonl"
    try:
        return WorkflowEventStore(path).read_all() if path.is_file() else []
    except (EventPersistenceError, OSError, ValueError):
        return []  # gin state reports the unreadable log as the gate's cause


def _base(worktree: Path, given: str | None, named: str | None) -> str:
    for branch in (given, named):
        if not branch:
            continue
        if _git(worktree, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}").returncode:
            raise ShipError(f"base branch {branch} is not a local branch", "pass --base <branch>")
        return branch
    for branch in ("main", "master"):
        if _git(worktree, "merge-base", "HEAD", branch).returncode == 0:
            return branch
    raise ShipError("no base branch: the plan names none, and HEAD shares no history with main or master",
                    "pass --base <branch>")


def resolve_context(start: Path, args: argparse.Namespace) -> Context:
    from .lifecycle_cli import state_payload

    if not start.is_dir():
        raise ShipError(f"{start} is not a directory")
    top = _git(start, "rev-parse", "--show-toplevel")
    if top.returncode:
        raise ShipError(f"{start} is not inside a git checkout", "run gin ship from the feature branch checkout")
    if args.lane is not None and not valid_lane(args.lane):
        raise ShipError(f"--lane {args.lane}: not a lane name")
    worktree = Path(top.stdout.strip()).resolve()
    main_root = main_checkout(worktree)
    head = _git(worktree, "symbolic-ref", "--short", "-q", "HEAD")
    branch = head.stdout.strip() if head.returncode == 0 else ""
    root = workspace.repository_root(args.repository)
    try:
        state, _ = state_payload(root, args.workflow_id, start=start, bind=False)
        backend = tasks.backend(root)
        team = team_for_repo(root)
        space = workspace.locate(start).workspace
    except (ConfigValidationError, workspace.WorkspaceError) as error:
        raise ShipError(str(error)) from error
    epic = state.get("epic") or ""
    children = _children(worktree, epic) if epic else ()
    standalone = bool(epic) and not tracks_of(children)
    approved = feature_branch.approved_plan(_events(main_root), (worktree, main_root), args.workflow_id)
    plan = feature_branch.integration(approved)
    planned = plan.get("branch", "") if plan.get("branch", "").startswith("feat/") else ""
    lane, lane_branch = _resolve_lane(team, epic, standalone, children, branch, args.lane)
    # check and keep act on no child repository, so a missing clone or plan does not stop them
    repositories = _plan_repositories(space, main_root, args.workflow_id, approved) \
        if space and not team and args.subcommand in ("merge", "pr", "close") else ()
    project = state["project"]
    return Context(
        main_root=main_root, worktree=worktree, branch=branch, base=_base(worktree, args.base, plan.get("base")),
        workflow_id=args.workflow_id, epic=epic, standalone=standalone, children=children,
        topic=(planned.removeprefix("feat/") or epic) if standalone else
        next((name.removeprefix("feat/") for name in (planned, branch) if name.startswith("feat/")), ""),
        state=state, team=team, space=space, sdd=project.get("layout") == "sdd",
        ledger=bool(project.get("review_ledger")), run_at=str(project.get("run_at", "push")), backend=backend,
        actor=getattr(args, "actor", None) or _git(worktree, "config", "user.email").stdout.strip(),
        subcommand=args.subcommand, evidence=_evidence(args, bool(repositories)),
        repository_evidence=tuple(getattr(args, "evidence", None) or ()) if repositories else (),
        new_branch=getattr(args, "branch", None), title=getattr(args, "title", None),
        body_file=getattr(args, "body_file", None), planned_branch=planned, lane=lane, lane_branch=lane_branch,
        lane_repository=_lane_repository(children, lane) if space else "", repositories=repositories,
        base_given=args.base is not None)


def _evidence(args: argparse.Namespace, per_repository: bool) -> str | None:
    """The one `--evidence` of `close`; in a workspace outside team mode the commit of `parent:<commit>`."""
    values = getattr(args, "evidence", None) or []
    if per_repository:
        return next((value.partition(":")[2] for value in values if value.startswith("parent:")), None)
    if len(values) > 1:
        raise ShipError("--evidence takes one value outside a workspace", "pass the merge commit or the pull request URL")
    return values[0] if values else None


def _lane_repository(children: Sequence[Mapping[str, Any]], lane: str) -> str:
    """The child path the `Repo:` line of the lane's first track names; "" for the parent (`Repo: .` or none)."""
    for child in tracks_of(children):
        track = team_pending.track_lane(str(child.get("description") or ""))
        if track is not None and track[2] == lane:
            repo = (team_beads.track_of(child) or ("", 0, None))[2]
            return "" if repo in (None, ".") else repo
    return ""


def _lane_branches(children: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Lane -> `feat/<topic>-<lane>` of the epic's track beads, in bead order. The topic is the plan file name of each
    bead's `Plan:` line (`team_pending.topic_of`), because `gin team claim` names the lane branch from it."""
    found: dict[str, str] = {}
    for child in tracks_of(children):
        description = str(child.get("description") or "")
        track = team_pending.track_lane(description)
        if track is not None:
            found.setdefault(track[2], team_pending.lane_branch(description) or "")
    return found


def _resolve_lane(team: TeamConfig | None, epic: str, standalone: bool, children: Sequence[Mapping[str, Any]],
                  branch: str, given: str | None) -> tuple[str, str]:
    """(lane, lane branch) in team mode: `--lane`, else the lane whose branch is checked out. ("", "") outside team
    mode, without an epic, and for a standalone bead or an epic whose tracks name no `Plan: <path>, Track <N>`: they
    have no lanes, so the whole epic ships as outside team mode, and only the close-out keeps the team rule."""
    if team is None:
        if given is not None:
            raise ShipError("--lane applies in team mode only", "run gin ship without --lane")
        return "", ""
    lanes = _lane_branches(children) if epic and not standalone else {}
    if not lanes:
        if given is not None:
            raise ShipError(f"--lane {given}: {epic or 'the workflow'} has no lanes", "run gin ship without --lane")
        return "", ""
    if given is not None:
        if given not in lanes:
            raise ShipError(f"--lane {given}: no track of {epic} is in that lane", f"pass one of: {', '.join(lanes)}")
        return given, lanes[given]
    lane = next((name for name, lane_branch in lanes.items() if lane_branch == branch), "")
    if not lane:
        raise ShipError(f"{branch or 'a detached HEAD'} is not the branch of a lane of {epic}",
                        f"run gin ship from a lane branch ({', '.join(lanes.values())}), or pass --lane <name>")
    return lane, lanes[lane]


def _plan_repositories(space: Workspace, main_root: Path, workflow_id: str, plan: Path | None) -> tuple[str, ...]:
    """The child repositories the approved plan's tracks name in `Repo:`, by track number; each must be workable and
    cloned. () without a plan approval, which a standalone bead may lack."""
    recorded = artifact_paths(_events(main_root), workflow_id)[1]
    if not recorded:
        return ()
    if plan is None:
        raise ShipError(f"the approved plan {recorded} is not in this checkout; a workspace ship reads its Repo: lines",
                        "run gin ship from the feature branch checkout that holds the plan")
    found = tuple(dict.fromkeys(track.repo for track in sorted(plan_tracks(plan), key=lambda track: track.number)
                                if track.repo))
    for path in found:
        try:
            team_beads.track_repo(space.root, path)
        except team_beads.SyncConflict as error:
            raise ShipError(str(error), f"gin workspace clone {path}, then run gin ship again") from error
    return found


def _children(worktree: Path, epic: str) -> tuple[Mapping[str, Any], ...]:
    """The epic's child beads, prep beads included."""
    found, cause = tasks.query_result(worktree, ["list", "--parent", epic, "--all", "--limit", "0"])
    if cause:
        raise ShipError(f"tracker unavailable: {cause}", "fix the tracker, then run gin ship check again")
    return tuple(child for child in found or () if isinstance(child, Mapping))


def _lane_tracks(context: Context) -> list[Mapping[str, Any]]:
    """The track beads of the lane, with their `Plan: <path>, Track <N>` line; prep and lane beads left out."""
    return [child for child in tracks_of(context.children)
            if (track := team_pending.track_lane(str(child.get("description") or ""))) and track[2] == context.lane]


def _deliverable(context: Context) -> list[tuple[int, str, str, str]]:
    """(track number, bead, plan path, title) of each closed track of the lane that no merged pull request lists on
    its `Plan:` and `Tracks:` lines, by number. A host that cannot be asked exits 2: the gate is unknown."""
    if "deliverable" not in context.found:
        closed = [(team_pending.track_lane(str(bead.get("description") or "")), bead) for bead in _lane_tracks(context)
                  if bead.get("status") == "closed"]
        merged: dict[str, list[team_host.PrInfo]] = {}
        try:
            for track, _ in closed:
                if track[0] not in merged:
                    merged[track[0]] = team_host.merged_with_text(_host(context), track[0], _lane_checkout(context))
        except (team_host.HostUnavailable, ValueError) as error:
            raise ShipError(f"the lane gate is unknown: the host was not asked: {error}",
                            "sign in to the host CLI, then run the same gin ship command again") from error
        context.found["deliverable"] = sorted(
            (track[1], str(bead.get("id")), track[0], str(bead.get("title") or "")) for track, bead in closed
            if not any(team_beads.delivers(pr.body, track[0], track[1]) for pr in merged[track[0]]))
    return context.found["deliverable"]


def _lane_checkout(context: Context) -> Path:
    """Where the lane's pull requests live: the child checkout its `Repo:` names, else the current checkout."""
    if not context.lane_repository:
        return context.worktree
    try:
        return team_beads.track_repo(context.space.root, context.lane_repository)[0]
    except team_beads.SyncConflict as error:
        raise ShipError(str(error), f"gin workspace clone {context.lane_repository}, then run gin ship again") from error


def _lane_context(context: Context) -> Context:
    """Team mode in a workspace: the lane's repository, the parent or a child, with the lane worktree under the
    parent's `.planning/worktrees/` as its checkout when it exists, the lane branch, and that repository's default
    branch as the base (`--base` for a lane of the parent). `--title` and `--body-file` stay with the lane."""
    space = context.space
    checkout, entry = (context.main_root, None) if not context.lane_repository else (
        _lane_checkout(context), space.repo(context.lane_repository))
    checkout = checkout.resolve()
    tree = (space.root / ".planning/worktrees" / _lane_key(context)).resolve()
    given = context.base_given and not context.lane_repository
    return replace(context, main_root=checkout, worktree=tree if tree.is_dir() else checkout,
                   branch=context.lane_branch, base=context.base if given else team_beads.default_branch(checkout, entry),
                   parent=space.root, repositories=(), new_branch=None,
                   found={key: context.found[key] for key in ("body",) if key in context.found})


def _lane_gate(context: Context) -> StepResult:
    """Team mode: the lane delivers its closed tracks that no merged pull request lists; open ones stay for later.
    `close` runs after that pull request merged, so there it needs closed tracks of the lane only."""
    tracks = _lane_tracks(context)
    still_open = [str(bead.get("id")) for bead in tracks if bead.get("status") != "closed"]
    stays = f"; open tracks stay for a later pull request: {', '.join(still_open)}" if still_open else ""
    if context.subcommand == "close":
        closed = [str(bead.get("id")) for bead in tracks if bead.get("status") == "closed"]
        if closed:
            return StepResult("gate", "ok", f"lane {context.lane}: closed tracks {', '.join(closed)}{stays}")
        return StepResult("gate", "failed", f"lane {context.lane}: no closed track",
                          cause=f"lane {context.lane} of {context.epic} has no closed track to close out",
                          next="ship the lane's closed tracks first, then run gin ship close again")
    deliver = _deliverable(context)
    if not deliver:
        return StepResult("gate", "failed", f"lane {context.lane}: nothing to deliver",
                          cause=f"lane {context.lane} of {context.epic} has no closed track that no merged pull "
                                f"request lists{stays}",
                          next="finish and close a track of the lane, then run gin ship check again")
    return StepResult("gate", "ok", f"lane {context.lane} delivers "
                                    f"{', '.join(f'track {number} ({bead})' for number, bead, _, _ in deliver)}{stays}")


def gate(context: Context) -> StepResult:
    if context.lane:
        return _lane_gate(context)
    status = str(context.state.get("gates", {}).get("implementation_complete", "unknown"))
    if status == "unknown":
        causes = [warning for warning in context.state.get("warnings", []) if "unavailable" in warning
                  or "unreadable" in warning]
        raise ShipError(f"implementation_complete is unknown: {'; '.join(causes) or 'the tracker did not answer'}",
                        "fix the tracker, then run gin ship check again")
    if status == "satisfied" or status.startswith("waived"):
        return StepResult("gate", "ok", f"implementation_complete {status}")
    if not context.epic:
        return StepResult("gate", "failed", "implementation_complete unmet",
                          cause=f"no epic is recorded for {context.workflow_id}",
                          next="pass the --workflow-id of the work to ship")
    if context.standalone:
        return StepResult("gate", "failed", "implementation_complete unmet", cause=f"{context.epic} is not closed",
                          next=f"close {context.epic} after its review, then run gin ship check again")
    unfinished = [str(child.get("id")) for child in tracks_of(context.children) if child.get("status") != "closed"]
    return StepResult("gate", "failed", "implementation_complete unmet",
                      cause=f"open tracks of {context.epic}: {', '.join(unfinished)}",
                      next="finish and close each open track, then run gin ship check again")


def hooks(context: Context) -> StepResult:
    """Warn for each hook not installed, and for no verify command; in a workspace for the parent and each cloned
    child that has `verify.checks`, as `gin hooks status --all-repos` reads them."""
    space = context.space
    reports = {"": status_report(context.worktree), **(
        {repo.path: status_report(space.checkout(repo)) for repo in space.repos
         if workspace.skip_reason(space, repo) is None and repo.checks} if space is not None else {})}
    problems = [f"{path + ': ' if path else ''}{hook} {state}" for path, report in reports.items()
                for hook, state in report["hooks"].items() if state != "ok"]
    remedies = [f"gin hooks install{' --all-repos' if space is not None else ''}"] if problems else []
    if not reports[""]["verify_commands"] and reports[""]["run_at"] != "host":
        problems.append("verify_commands is empty")
        remedies.append("set verify.checks (gin setup configure)")
    if not problems:
        return StepResult("hooks", "ok", "every hook installed")
    return StepResult("hooks", "warn", f"{', '.join(problems)}; checks did not run before integration",
                      next="; ".join(remedies))


def review_waivers(context: Context) -> StepResult:
    entries = context.state.get("review_waivers") or []
    if not entries:
        return StepResult("review waivers", "ok", "none")
    return StepResult("review waivers", "warn", "; ".join(
        f"{entry.get('task_id')} closed without review ({entry.get('reason')}, by {entry.get('actor')})"
        for entry in entries))


def acceptance(context: Context) -> StepResult:
    if context.backend != "beads":
        return StepResult("acceptance", "skipped", "the markdown task backend has no comments")
    if context.team is None or not any("ba" in member.roles for member in context.team.members.values()):
        return StepResult("acceptance", "skipped", "no team member has the role ba")
    if not context.epic:
        return StepResult("acceptance", "skipped", "no epic")
    comments, cause = tasks.query_result(context.worktree, ["comments", context.epic])
    if cause:
        return StepResult("acceptance", "warn", f"comments of {context.epic} unreadable: {cause}")
    if any(isinstance(item, Mapping) and str(item.get("text") or "").lstrip().startswith("[gin accept]")
           for item in comments or ()):
        return StepResult("acceptance", "ok", f"[gin accept] on {context.epic}")
    return StepResult("acceptance", "warn", f"no BA acceptance ([gin accept]) on {context.epic}")


def prep(context: Context) -> StepResult:
    if not context.epic:
        return StepResult("prep", "skipped", "no epic")
    beads = [child for child in context.children if is_prep(child)]
    if not beads:
        return StepResult("prep", "ok", "none")
    later = "stays open for gin team complete" if context.team is not None else "closes at close-out"
    return StepResult("prep", "warn", "; ".join(
        f"{bead.get('id')} {bead.get('title', '')} closed without review ({bead.get('close_reason') or 'no reason'})"
        if bead.get("status") == "closed" else f"{bead.get('id')} {bead.get('title', '')} {later}"
        for bead in beads))


def _review_ledger(cwd: Path, argv: Sequence[str]) -> subprocess.CompletedProcess:
    if not REVIEW_LEDGER.is_file():
        raise ShipError(f"review-ledger.py is missing at {REVIEW_LEDGER}", "reinstall gin")
    return subprocess.run([sys.executable, str(REVIEW_LEDGER), *argv], cwd=cwd, text=True, capture_output=True,
                          check=False)


def _sdd_folders(context: Context) -> tuple[str, ...]:
    if not context.sdd:
        return ()
    cfg = specs.sdd_config(specs.load_config(context.worktree))
    return tuple(f"{str(cfg[key]).strip('/')}/" for key in ("specs", "changes"))


def _closed_tracks(context: Context) -> list[str]:
    """Closed tracks that are not prep; a standalone bead is its own track; in team mode, those of the lane only."""
    tracks = [{"id": context.epic, "status": "closed"}] if context.standalone else (
        _lane_tracks(context) if context.lane else tracks_of(context.children))
    return [str(track["id"]) for track in tracks if track.get("status") == "closed" and not is_prep(track)]


def _waived(context: Context) -> set[str]:
    return {str(entry.get("task_id")) for entry in context.state.get("review_waivers") or ()}


def _reviewed_beads(context: Context) -> list[str]:
    """Closed tracks that are neither waived nor prep."""
    waived = _waived(context)
    return [bead for bead in _closed_tracks(context) if bead not in waived]


def _ledger_cleanup_commit(context: Context) -> str:
    """The commit of `ledger cleanup` while the ledgers are gone at HEAD: the newest commit since the base that touches
    `.planning/reviews/` has its subject. "" before the cleanup, and after a commit such as its revert."""
    found = _git(context.worktree, "log", "-n", "1", "--format=%H %s", f"{context.base}..HEAD", "--",
                 ".planning/reviews/")
    commit, _, subject = found.stdout.strip().partition(" ")
    return commit if found.returncode == 0 and subject == LEDGER_CLEANUP.format(epic=context.epic) else ""


def _changed_outside(context: Context, *revisions: str) -> list[str]:
    """Paths the commits of `revisions` change outside the spec, review, knowledge, and SDD folders. -c lists a merge
    only for paths that differ from every parent: a clean track merge lists nothing, and an edit inside one is seen."""
    log = _git(context.worktree, "log", "-c", "--name-only", "--format=", *revisions)
    if log.returncode:
        raise ShipError(f"git log failed: {log.stderr.strip()}")
    allowed = AFTER_APPROVAL + _sdd_folders(context)
    return sorted({path for path in log.stdout.splitlines() if path.strip() and not path.startswith(allowed)})


def ledger(context: Context) -> StepResult:
    if not context.ledger:
        return StepResult("ledger", "skipped", "the review ledger is off")
    if not context.epic:
        return StepResult("ledger", "skipped", "no epic")
    beads = _reviewed_beads(context)
    if removed := _ledger_cleanup_commit(context):
        # The ledgers are gone; this run's checks passed before `ledger cleanup` committed, so only later commits count.
        if outside := _changed_outside(context, f"{removed}..HEAD"):
            return StepResult("ledger", "failed", "a change after the ledger cleanup",
                              cause=f"changed after approval: {', '.join(outside)}",
                              next=f"git revert {removed}, gin task reopen {beads[-1] if beads else context.epic}, "
                                   "then review again")
        return StepResult("ledger", "ok", f"review ledgers removed in {removed[:12]}; only spec, review, and "
                                          "knowledge paths changed since")
    approved: dict[str, str] = {}
    # Until `integrate` merges a track branch, the track's ledger is only in its worktree.
    pending = track_branches(context)
    homes = {tree.path.name: tree for _, tree in _track_worktrees(context) if tree.branch in pending}
    for bead in beads:
        for argv in (["validate", "--bead-id", bead, "--in-history"], ["render", "--bead-id", bead, "--check"]):
            done = _review_ledger(homes[bead].path if bead in homes else context.worktree, argv)
            if done.returncode:
                return StepResult("ledger", "failed", f"{bead}: review-ledger.py {argv[0]} failed",
                                  cause=(done.stderr or done.stdout).strip(),
                                  next=f"fix the review of {bead}, then run gin ship check again")
            approved.update((sha, bead) for sha in _APPROVED.findall(done.stdout))
    if not beads:
        return StepResult("ledger", "ok", "no closed track to validate")
    if not approved:
        return StepResult("ledger", "warn", f"validated {', '.join(beads)}; no approved commit was found, so the path "
                                            "rule was not applied")
    # Only commits no approved commit contains are judged, on HEAD and on the track branches still to merge. The
    # branch of a waived or prep bead has no approved commit; its tip is left out instead. A waiver's recorded commit
    # counts as approved; one this repository does not hold, or a waiver without one, leaves its commits judged. In
    # team mode only the waivers of the lane's tracks count, and a `head` that is no full commit hash is ignored.
    unreviewed = _waived(context) | {str(child.get("id")) for child in context.children if is_prep(child)}
    exempt = [tree.branch for bead, tree in homes.items() if bead in unreviewed]
    lane = {str(track.get("id")) for track in _lane_tracks(context)} if context.lane else None
    waived = [head for entry in context.state.get("review_waivers") or ()
              if (lane is None or str(entry.get("task_id")) in lane)
              and _HEAD.fullmatch(head := str(entry.get("head") or ""))
              and _git(context.worktree, "cat-file", "-e", f"{head}^{{commit}}").returncode == 0]
    if outside := _changed_outside(context, "HEAD", *pending, "--not", *approved, *exempt, *waived):
        newest = _git(context.worktree, "rev-list", "--topo-order", "-n", "1", *approved).stdout.strip()
        return StepResult("ledger", "failed", "a change after the last approval",
                          cause=f"changed after approval: {', '.join(outside)}",
                          next=f"gin task reopen {approved.get(newest, beads[-1])}, then review again")
    return StepResult("ledger", "ok", f"validated {', '.join(beads)}; only spec, review, and knowledge paths "
                                      "changed after approval")


def _specs(context: Context, *argv: str) -> tuple[int, Any, str]:
    """Run one `gin specs` command in process: (exit code, its JSON or None, stderr)."""
    from .specs_cli import main as specs_main

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = specs_main([*argv, "--format", "json", "--repository", str(context.worktree)])
    try:
        payload = json.loads(out.getvalue()) if out.getvalue().strip() else None
    except json.JSONDecodeError:
        payload = None
    if code == 2:
        raise ShipError(err.getvalue().strip() or f"gin specs {argv[0]} failed")
    return code, payload, err.getvalue()


def sdd(context: Context) -> StepResult:
    if not context.sdd:
        return StepResult("sdd", "skipped", "not the SDD layout")
    if _change(context) is None and (archived := _archived(context)):
        return StepResult("sdd", "ok", f"{context.epic} is archived as {archived}")
    if context.standalone and _change(context) is None:
        return StepResult("sdd", "skipped", "standalone bead without a change folder")
    code, payload, _ = _specs(context, "lint", "--change", context.epic, "--against", context.base)
    if code:
        findings = [str(item) for item in (payload or {}).get("findings", [])]
        taken = [item for item in findings if f" is already used on {context.base}" in item]
        return StepResult("sdd", "failed", f"specs lint --change {context.epic}", cause="; ".join(taken or findings),
                          next="gin specs renumber, then run the check again" if taken
                          else "fix the findings, then run gin ship check again")
    refs = [argument for ref in _lane_refs(context) for argument in ("--ref", ref)]
    code, payload, _ = _specs(context, "trace", "--change", context.epic, *refs)
    found = [str(item) for item in (payload or {}).get("missing", [])] if code else []
    elsewhere = _other_lanes_requirements(context)
    left = [item for item in found if item in elsewhere]
    context.found["left to other lanes"] = left
    others = f"; left to other lanes: {', '.join(left)}" if left else ""
    if not code or (left and len(left) == len(found)):
        scope = f"every requirement of lane {context.lane}" if elsewhere else "every requirement"
        return StepResult("sdd", "ok", f"lint passed; {scope} is traced{others}")
    missing = ", ".join(item for item in found if item not in left)
    if context.state.get("project", {}).get("rigor") == "easy":
        return StepResult("sdd", "warn", f"no test or code names {missing}{others}")
    return StepResult("sdd", "failed", f"specs trace --change {context.epic}{others}",
                      cause=f"no test or code names {missing}",
                      next="add a test that names each REQ-ID, then run gin ship check again")


def _other_lanes_requirements(context: Context) -> set[str]:
    """Team mode with a lane: the REQ-IDs that `req:` labels of other lanes' tracks name and the lane's tracks do
    not. Empty without a lane, or when no track of the lane names a REQ-ID, so the whole change counts.
    simplified: a lane planned without tracks has no labels yet, so its REQ-IDs still count for every lane."""
    if not context.lane:
        return set()

    def named(tracks: Sequence[Mapping[str, Any]]) -> set[str]:
        return {label.removeprefix("req:") for track in tracks for label in track.get("labels") or ()
                if isinstance(label, str) and label.startswith("req:")}

    owned = named(_lane_tracks(context))
    if not owned:
        return set()
    others = [child for child in tracks_of(context.children)
              if (track := team_pending.track_lane(str(child.get("description") or ""))) and track[2] != context.lane]
    return named(others) - owned


def _lane_refs(context: Context) -> list[str]:
    """Team mode in a workspace: `<repo>=<lane branch>` for each lane of the epic in a child repository whose branch
    the child's default branch does not contain yet, local or on origin. `specs trace` then reads that lane's tests.
    simplified: two unmerged lanes in one child give one ref, the later lane's; trace takes one ref per child."""
    if context.team is None or context.space is None:
        return []
    refs: dict[str, str] = {}
    for child in tracks_of(context.children):
        description = str(child.get("description") or "")
        found, lane_branch = team_beads.track_of(child), team_pending.lane_branch(description)
        if found is None or found[2] in (None, ".") or not lane_branch:
            continue
        try:
            checkout, entry = team_beads.track_repo(context.space.root, found[2])
        except team_beads.SyncConflict:
            continue  # trace reports the child it cannot list
        default = team_beads.default_branch(checkout, entry)
        ref = next((name for name in (lane_branch, f"origin/{lane_branch}")
                    if _git(checkout, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}").returncode == 0), "")
        into = next((name for name in (f"origin/{default}", default)
                     if _git(checkout, "rev-parse", "--verify", "--quiet", f"{name}^{{commit}}").returncode == 0), "")
        if ref and (not into or _git(checkout, "merge-base", "--is-ancestor", ref, into).returncode):
            refs[found[2]] = ref
    return [f"{repo}={ref}" for repo, ref in refs.items()]


def qa(context: Context) -> StepResult:
    mode = str(context.state.get("project", {}).get("qa_check", "block"))
    if not context.sdd:
        return StepResult("qa", "skipped", "QA check (not the SDD layout)")
    if mode == "off":
        return StepResult("qa", "skipped", "QA check (project.qa_check is off)")
    executable = tool("gin-qa", context.worktree)
    if executable is None:
        return StepResult("qa", "skipped", "QA check (gin-qa is not on PATH)")
    try:
        done = subprocess.run([executable, "cases", "check", "--change", context.epic, "--format", "json"],
                              cwd=context.worktree, text=True, capture_output=True, check=False)
    except OSError as error:
        return StepResult("qa", "skipped", f"QA check (gin-qa failed: {error})")
    if done.returncode == 0:
        return StepResult("qa", "ok", "acceptance cases are current")
    if done.returncode == 2:
        return StepResult("qa", "skipped", f"QA check (gin-qa exited 2: {(done.stderr or done.stdout).strip()})")
    findings = (done.stdout or done.stderr).strip()
    if mode == "warn":
        return StepResult("qa", "warn", "gin-qa cases check", cause=findings)
    return StepResult("qa", "failed", "gin-qa cases check", cause=findings,
                      next="fix the missing or stale cases, then run gin ship check again")


def _parity_proposal(context: Context) -> str:
    """The text of the epic's proposal, open or archived; "" when there is none."""
    folder = _change(context)
    if folder is None and (archived := _archived(context)):
        cfg = specs.sdd_config(specs.load_config(context.worktree))
        folder = specs.changes_dir(context.worktree, cfg) / "archive" / archived
    if folder is None:
        return ""
    proposal = specs.change_file(folder, "proposal")
    return proposal.read_text(encoding="utf-8", errors="replace") if proposal.is_file() else ""


def _parity_groups(sources: Sequence[str]) -> tuple[dict[str, list[str]], list[str]]:
    """The `Parity with:` folders by capability, in order, and the folders that are not `<capability>/assets/<date>`."""
    groups: dict[str, list[str]] = {}
    malformed: list[str] = []
    for source in sources:
        parts = Path(source).parts
        if len(parts) >= 3 and parts[-2] == "assets":
            groups.setdefault(parts[-3], []).append(source)
        else:
            malformed.append(source)
    return groups, malformed


def _parity_verdict(executable: str, context: Context, capability: str, folders: Sequence[str]
                    ) -> tuple[str, list[tuple[str, str, str]]] | str:
    """`(verdict, [(state, check, reason)])` of one capability, or why the whole step is skipped."""
    argv = [executable, "parity", "verdict", capability,
            *(arg for folder in folders for arg in ("--source", f"{folder}/description.md")), "--format", "json"]
    try:
        done = subprocess.run(argv, cwd=context.worktree, text=True, capture_output=True, check=False)
    except OSError as error:
        return f"gin-qa failed: {error}"
    if done.returncode == 2 and done.stderr.startswith("usage:") and "gin-qa parity" not in done.stderr:
        return "this gin-qa has no parity command"
    if done.returncode == 2 and "no '## Parity' section" in done.stderr:
        return "the guidelines have no ## Parity section"
    if done.returncode in (0, 1):
        try:
            found = json.loads(done.stdout)
            checks = [(str(row["state"]), str(row["check"]), str(row.get("reason", ""))) for row in found["checks"]]
            return str(found["verdict"]), checks
        except (ValueError, KeyError, TypeError):
            pass
    return "not proven", [("fail", "gin-qa parity verdict", (done.stderr or done.stdout).strip()
                           or f"exit {done.returncode}")]


def parity(context: Context) -> StepResult:
    """The parity proof of an epic of kind parity: `gin-qa parity verdict` for each capability it names."""
    def skipped(why: str) -> StepResult:
        return StepResult("parity", "skipped", f"parity proof ({why})")

    mode = str(context.state.get("project", {}).get("parity_proof", "off"))
    if not context.sdd:
        return skipped("not the SDD layout")
    text = _parity_proposal(context)
    if epic_kind.spec_kind(text) != "parity":
        return skipped("the epic's kind is not parity")
    if mode == "off":
        return skipped("project.parity_proof is off")
    executable = tool("gin-qa", context.worktree)
    if executable is None:
        return skipped("gin-qa is not on PATH")
    groups, malformed = _parity_groups(epic_kind.parity_sources(text))
    results: dict[str, tuple[str, list[tuple[str, str, str]]]] = {}
    for capability, folders in groups.items():
        found = _parity_verdict(executable, context, capability, folders)
        if isinstance(found, str):
            return skipped(found)
        results[capability] = found
    for source in malformed:
        results[source] = ("not proven", [("fail", "Parity with", f"{source} is not <capability>/assets/<date>")])
    if not results:
        results["Parity with"] = ("not proven", [("fail", "Parity with", "the proposal names no folder")])
    if all(state == "proven" for state, _ in results.values()):
        return StepResult("parity", "ok", f"parity proven: {', '.join(results)}")
    lines: list[str] = []
    for name, (state, checks) in results.items():
        if state == "proven":
            continue
        wanted = "fail" if state == "not proven" else "gap"
        lines += [f"{name}: {state}", *(f"  {check}: {reason}" for found, check, reason in checks if found == wanted)]
    broken = [name for name, (state, _) in results.items() if state == "not proven"]
    cause = "\n".join(lines)
    if broken and mode == "block":
        return StepResult("parity", "failed", "parity proof is not proven", cause=cause,
                          next=f"run /gin-qa:parity {broken[0]}, then gin ship check again")
    return StepResult("parity", "warn", "parity proof is not complete", cause=cause)


def lane_plan(context: Context) -> StepResult:
    """Team mode with a lane plan: the findings of `gin team check-plan <lane plan>` must be none."""
    if not context.lane:
        return StepResult("lane plan", "skipped", "outside team mode" if context.team is None else "no lane")
    plans = sorted({track[0] for bead in _lane_tracks(context)
                    if (track := team_pending.track_lane(str(bead.get("description") or ""))) and plan_lane(track[0])})
    if not plans:
        return StepResult("lane plan", "skipped", f"lane {context.lane} has no lane plan")
    findings: list[str] = []
    for plan in plans:
        path = context.worktree / plan
        if not path.is_file():
            findings.append(f"{plan} is not in this checkout")
            continue
        findings += check_lane_plan(context.team, path, context.worktree)
        findings += check_plan_repos(context.space, path) if context.space is not None else []
    if findings:
        return StepResult("lane plan", "failed", f"gin team check-plan {', '.join(plans)}", cause="; ".join(findings),
                          next="fix the lane plan (a question marked for the lane needs its Decision:), then run "
                               "gin ship check again")
    return StepResult("lane plan", "ok", f"gin team check-plan {', '.join(plans)} found nothing")


def branch_review(context: Context) -> StepResult:
    """Closed tracks that were only self-checked need one approved branch review at the tip of the feature branch."""
    if context.team is not None:
        return StepResult("branch review", "ok", "team mode: a person reviews the pull request of the lane")
    events = _events(_home(context))
    tracks = [track for track in _closed_tracks(context)
              if any((event.payload or {}).get("mode") == "self_check" for event in reviews(events, track))]
    if not tracks:
        return StepResult("branch review", "ok", "not needed: no track was self-checked")
    feature = _feature(context)
    detail = f"needed: {', '.join(tracks)} self-checked"
    parsed = _git(context.worktree, "rev-parse", "--verify", "--quiet", f"{feature}^{{commit}}")
    if parsed.returncode:
        return StepResult("branch review", "failed", detail, cause=f"feature branch {feature} does not exist",
                          next="check out the feature branch, then run gin ship check again")
    tip = parsed.stdout.strip()
    if unmerged := track_branches(context):
        return StepResult("branch review", "failed", detail,
                          cause=f"track branches are not merged into {feature}: {', '.join(unmerged)}",
                          next=f"merge each into {feature} (git merge --no-edit <branch>), then run gin ship check "
                               "again")
    # Matched by commit, not by workflow id: the commit names the reviewed content.
    held = [event for event in events if event.event_type == REVIEW_COMPLETED
            and (event.payload or {}).get("scope") == "branch"]
    at_tip = [event for event in held if (event.payload or {}).get("head") == tip]
    if approved := next((event for event in at_tip if is_approved(event)), None):
        return StepResult("branch review", "ok", f"approved at {tip} by {(approved.payload or {}).get('actor')}")
    if at_tip:
        cause = f"the branch review at {tip} requested changes"
    elif held:
        cause = f"the last branch review is at {(held[-1].payload or {}).get('head')}, and the branch has moved"
    else:
        cause = f"no branch review at {tip}"
    config = specs.load_config(context.worktree)
    harness = str(config.get("harness") or "")
    catalog = catalog_for(config, harness) if harness else None
    start = _review_start(context, tip)
    route = (f"gin reviewer --branch --base {start} --workflow-id {context.workflow_id} --implementer "
             f"{harness or '<provider>'} --model {catalog.models[0] if catalog else '<model>'}" + (" --effort low" if catalog and catalog.efforts else "")
             + " --json")
    return StepResult("branch review", "failed", detail, cause=cause,
                      next=f'review {start}...{feature} with gin:code-reviewer at the route of "{route}", then '
                           f"gin reviewer record --branch --mode independent --spec <verdict> --code <verdict> "
                           f"--actor <actor_id> --workflow-id {context.workflow_id}, then run gin ship check again")


def _track_worktrees(context: Context, feature: str = "") -> list[tuple[int, Worktree]]:
    """Worktrees inside the main checkout on a `<feature>-t<N>` branch, harness-owned ones too, with N, by N. The
    feature branch is `feat/<topic>` unless given. None in team mode: a lane is one branch, and the other lanes'
    `feat/<topic>-<lane>` branches are never merged into it."""
    if context.lane:
        return []
    named = feature or (f"feat/{context.topic}" if context.topic else "")
    pattern = re.compile(rf"{re.escape(named)}-t(\d+)")
    return sorted(((int(match.group(1)), tree) for tree in _listed_worktrees(context) if named
                   and (match := pattern.fullmatch(tree.branch))), key=lambda item: item[0])


def _listed_worktrees(context: Context) -> list[Worktree]:
    """The worktrees of the repository: inside the main checkout, or for a child repository of a workspace those
    under the parent's `.planning/worktrees/`, which `checkout.worktrees` leaves out as outside the child's folder."""
    if context.parent is None:
        return worktrees(context.main_root)
    home = (context.parent / ".planning/worktrees").resolve()
    found: list[Worktree] = []
    path: Path | None = None
    for line in _git(context.main_root, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = Path(os.path.realpath(line.removeprefix("worktree ")))
        elif line.startswith("branch ") and path is not None and path.parent == home:
            found.append(Worktree(path, line.removeprefix("branch ").removeprefix("refs/heads/")))
    return found


def _owned(context: Context, tree: Worktree) -> bool:
    """The worktree is one `gin worktree` manages: directly under `.planning/worktrees/` of the main checkout, or of
    the workspace parent for a child repository."""
    return tree.path.parent == (_home(context) / ".planning/worktrees").resolve()


def track_branches(context: Context) -> list[str]:
    """`feat/<topic>-t<N>` branches with a worktree under `.planning/worktrees/` not yet merged into the current
    branch, by N."""
    into = context.branch or "HEAD"
    return [tree.branch for _, tree in _track_worktrees(context) if _owned(context, tree)
            and _git(context.worktree, "merge-base", "--is-ancestor", tree.branch, into).returncode]


def _archived(context: Context) -> str:
    """The archive folder of the epic's SDD change (`<date>-<change>`); "" when there is none."""
    archive = specs.changes_dir(context.worktree, specs.sdd_config(specs.load_config(context.worktree))) / "archive"
    names = sorted(path.name for pattern in (f"*-{context.epic}", f"*-{context.epic}-*")
                   for path in (archive.glob(pattern) if archive.is_dir() else ()) if path.is_dir())
    return names[-1] if names else ""


def _change(context: Context) -> Path | None:
    """The SDD change folder of the epic, when it is not archived yet."""
    if not context.sdd or not context.epic:
        return None
    try:
        return specs.find_change(context.worktree, specs.sdd_config(specs.load_config(context.worktree)), context.epic)
    except specs.SpecsError:
        return None


def pending(context: Context) -> StepResult:
    items = [f"merge {branch} into {context.branch or 'HEAD'}" for branch in track_branches(context)]
    if (change := _change(context)) is not None:
        left = context.found.get("left to other lanes")
        items.append(f"archive {change.name}" + (" deferred: requirements left to other lanes" if left else ""))
    if context.space is not None and context.team is None:
        try:
            paths = context.repositories or _plan_repositories(
                context.space, context.main_root, context.workflow_id,
                feature_branch.approved_plan(_events(context.main_root), (context.worktree, context.main_root),
                                             context.workflow_id))
        except ShipError as error:
            return StepResult("pending", "warn", "; ".join([f"the repositories are unknown: {error.cause}", *items]),
                              next=error.next)
        items.insert(0, f"repositories {', '.join(paths)}, then the parent" if paths else "no child repository")
    if not context.topic:
        return StepResult("pending", "warn", "; ".join(["track branches not listed: the topic is unknown, because "
                                                         "neither the plan's Branch nor the current branch is "
                                                         "feat/<topic>", *items]))
    return StepResult("pending", "ok", "; ".join(items) or "nothing to merge or archive")


def _host(context: Context) -> str:
    return context.team.host if context.team is not None else "github"


def _head_branch(context: Context) -> str:
    """The branch HEAD is on; "" on a detached HEAD, until `pr` creates the branch it was given."""
    return context.branch or context.found.get("branch", "")


def pull_request(context: Context) -> StepResult:
    branch = _feature(context)
    if not branch:
        return StepResult("pull request", "skipped", "detached HEAD")
    if branch == context.base:
        return StepResult("pull request", "skipped", f"on the base branch {branch}, no feature branch to ask for")
    if _git(context.worktree, "remote", "get-url", "origin").returncode:
        return StepResult("pull request", "skipped", "no origin remote")
    try:
        found = team_host.pr_for_branch(_host(context), branch, context.worktree)
    except (team_host.HostUnavailable, ValueError) as error:
        return StepResult("pull request", "skipped", f"the host was not asked: {error}")
    if found is None:
        return StepResult("pull request", "ok", f"none for {branch}")
    if found.state == "merged":
        tip = _git(context.worktree, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").stdout.strip()
        if not tip:
            return StepResult("pull request", "skipped", f"{found.url} (merged): the head of {branch} is unknown")
        if not found.merge_commit or _git(context.worktree, "merge-base", "--is-ancestor", tip,
                                          found.merge_commit).returncode:
            try:  # as `close`: the merge commit holds the tip, else (squash, rebase) the pull request head is the tip
                head = team_host.fetch_pr(found.url, _host(context), context.worktree).head_sha
            except (team_host.HostUnavailable, ValueError) as error:
                return StepResult("pull request", "skipped", f"the head of {found.url} was not read: {error}")
            if head != tip:
                return StepResult("pull request", "ok", f"none for {branch} with its current head; {found.url} "
                                  f"(merged) has {'an older head ' + head[:12] if head else 'no head commit'}")
    return StepResult("pull request", "ok", f"{found.url} ({found.state})",
                      next=f"gin ship close --evidence {found.url}" if found.state == "merged" else "")


def modes(context: Context) -> dict[str, Any]:
    return {"team": context.team is not None, "workspace": context.space is not None, "sdd": context.sdd,
            "review_ledger": context.ledger, "run_at": context.run_at, "task_backend": context.backend,
            "lane": context.lane or None}


def options_for(context: Context) -> list[dict[str, str]]:
    """The options ship offers, worded as the skill presents them."""
    if context.branch:
        rows = [("merge", f"Merge back to {context.base} locally"), ("pr", "Push and create a Pull Request"),
                ("keep", "Keep the branch as-is"), ("discard", "Discard this work")]
    else:
        rows = [("pr", "Push as new branch and create a PR"), ("keep", "Keep as-is"), ("discard", "Discard")]
    if context.team is not None and has_policy("ship", context.team):
        rows = [row for row in rows if row[0] in ("pr", "keep")]
    return [{"option": name, "line": f"{number}. {text}"} for number, (name, text) in enumerate(rows, 1)]


def options(context: Context) -> StepResult:
    shown = ", ".join(f"{key} {value}" for key, value in modes(context).items())
    return StepResult("options", "ok", "\n".join([
        f"workflow {context.workflow_id}, epic {context.epic or 'none'}, "
        f"branch {context.branch or 'detached HEAD'}, base {context.base}",
        f"worktree {context.worktree}", f"modes: {shown}", *(item["line"] for item in options_for(context))]))


TRACKER_NEXT = "fix the tracker, then run the same gin ship command again"


def _dirty(root: Path) -> list[str]:
    """`git status --porcelain` lines of the checkout: its uncommitted and untracked files."""
    status = _git(root, "status", "--porcelain")
    if status.returncode:
        raise ShipError(f"git status failed in {root}: {status.stderr.strip()}")
    return [line for line in status.stdout.splitlines() if line.strip()]


def _uncommitted(roots: Sequence[Path]) -> StepResult:
    dirty = [f"{root}: {', '.join(line[3:] for line in lines)}" for root in dict.fromkeys(roots)
             if (lines := _dirty(root))]
    if dirty:
        return StepResult("clean tree", "failed", "uncommitted changes", cause="; ".join(dirty),
                          next="commit or remove them, then run the same gin ship command again")
    return StepResult("clean tree", "ok", "nothing uncommitted")


def clean_tree(context: Context) -> StepResult:
    """`merge`, `pr`, `close`: nothing uncommitted in the worktree, the main checkout, or a child repository."""
    children = [team_beads.track_repo(context.space.root, path)[0] for path in context.repositories]
    if context.lane and context.space is not None:
        lane = _lane_context(context)
        children += [lane.worktree, lane.main_root]
    return _uncommitted((context.worktree, context.main_root, *children))


def clean_main_checkout(context: Context) -> StepResult:
    """`discard`: nothing uncommitted in the main checkout; the worktree's own changes are what discard deletes."""
    if context.main_root == context.worktree:
        return StepResult("clean tree", "ok", "the worktree is the main checkout")
    return _uncommitted((context.main_root,))


def _recorded_branch(context: Context) -> str:
    """The branch the workflow recorded (`feature_branch.recorded_branch`), found once per run."""
    if "recorded branch" not in context.found:
        context.found["recorded branch"] = feature_branch.recorded_branch(
            context.main_root, _events(_home(context)), context.workflow_id)
    return context.found["recorded branch"]


def _feature(context: Context) -> str:
    """In team mode the lane branch; else the feature branch the workflow recorded; else `feat/<topic>`, else the
    current branch; on the base, a standalone bead's `feat/<bead>`."""
    if context.lane_branch:
        return context.lane_branch
    return feature_branch.choose(recorded=_recorded_branch(context),
                                 topic_branch=f"feat/{context.topic}" if context.topic else "",
                                 current=context.branch, base=context.base,
                                 standalone=context.epic if context.standalone else "")


def _exists(root: Path, branch: str) -> bool:
    return bool(branch) and _git(root, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def _since_start(context: Context, commit: str) -> bool:
    """The commit was made no earlier than the second the workflow started, counted in whole seconds as the reflog
    counts them; True when the workflow has no start."""
    start = _workflow_start(context)
    when = _git(context.main_root, "show", "-s", "--format=%ct", commit).stdout.strip()
    return start is None or when.isdigit() and int(when) >= int(start)


def _merging_commit(root: Path, tip: str, base: str) -> str:
    """The first commit on the base's first-parent line that contains the tip; "" after a fast-forward, and when the
    base does not contain the tip."""
    line = _git(root, "rev-list", "--first-parent", "--ancestry-path", "--reverse", f"{tip}..{base}").stdout.split()
    oldest = line[0] if line else ""
    return "" if not oldest or _git(root, "rev-parse", f"{oldest}^").stdout.strip() == tip else oldest


def _merged_by_history(context: Context, feature: str) -> str:
    """The first commit on the base's first-parent line that contains the feature tip, the tip itself after a
    fast-forward, when it was made since the workflow started. A tip the base held before is no merge of this one."""
    tip = _git(context.main_root, "rev-parse", feature).stdout.strip()
    commit = _merging_commit(context.main_root, tip, context.base) or tip
    return commit if _since_start(context, commit) else ""


def _review_start(context: Context, tip: str) -> str:
    """Where the range of a branch review starts: the base while it lacks the tip, else the first parent of the merge
    commit, else a placeholder after a fast-forward."""
    root = context.main_root
    if _git(root, "merge-base", "--is-ancestor", tip, context.base).returncode:
        return context.base
    merge = _merging_commit(root, tip, context.base)
    return _git(root, "rev-parse", f"{merge}^1").stdout.strip() if merge else "<commit before the feature>"


def _workflow_start(context: Context) -> float | None:
    """When the workflow's latest plan approval or orchestration was recorded, in seconds; None without either."""
    times = [datetime.fromisoformat(event.timestamp.replace("Z", "+00:00")).timestamp()
             for event in _events(_home(context)) if event.workflow_id == context.workflow_id and (
                 event.event_type == "orchestration.ready" or event.event_type == "approval.recorded"
                 and (event.payload or {}).get("action") == "plan_approved")]
    return max(times) if times else None


def _reflog_merge(context: Context, feature: str) -> tuple[str, tuple[str, ...]]:
    """(the commit, the track branches it lacks) of the newest reflog entry of the base that records the merge of the
    deleted feature branch, made after the workflow started, so an older merge of a branch with the same name never
    counts; ("", ()) without one. The track branches are the `<feature>-t<N>` branches that still exist and are not
    in the commit, () when there is none: a fast-forward of the plan merged no track."""
    entries = (f"merge {feature}:", f"commit (merge): Merge branch '{feature}'")
    start = _workflow_start(context)
    log = _git(context.main_root, "log", "-g", "--date=unix", "--format=%H %gd %gs", f"refs/heads/{context.base}")
    for line in log.stdout.splitlines():
        commit, selector, subject = (line.split(" ", 2) + ["", ""])[:3]
        when = selector.rpartition("@{")[2].rstrip("}")
        # The reflog counts whole seconds: an entry in the second the workflow started counts.
        if subject.startswith(entries) and when.isdigit() and (start is None or int(when) >= int(start)):
            tracks = _git(context.main_root, "for-each-ref", "--format=%(refname:short)", f"--no-merged={commit}",
                          f"refs/heads/{feature}-t*")
            if tracks.returncode:
                raise ShipError(f"git for-each-ref failed in {context.main_root}: {tracks.stderr.strip()}")
            pattern = re.compile(rf"{re.escape(feature)}-t\d+")
            return commit, tuple(track for track in tracks.stdout.split() if pattern.fullmatch(track))
    return "", ()


def _merged_by_reflog(context: Context, feature: str) -> str:
    """The commit of `_reflog_merge`; "" while it lacks a track branch."""
    commit, lacks = _reflog_merge(context, feature)
    return "" if lacks else commit


def _lacks_track(context: Context, name: str, detail: str, feature: str, evidence: str = "") -> StepResult | None:
    """The failure of step `name` when the reflog records the merge of the deleted feature branch, as the commit
    `evidence` when given, and that commit lacks track branches that still exist, each named; None otherwise. An
    owned worktree of such a branch is named for `gin worktree cleanup` first, as git deletes no checked-out branch."""
    commit, lacks = _reflog_merge(context, feature)
    if not lacks or evidence not in ("", commit):
        return None
    one, names = len(lacks) == 1, ", ".join(lacks)
    child = f"--repository {context.main_root} " if context.parent else ""
    cleanups = [f"gin worktree cleanup {child}{tree.path.name}" for _, tree in _track_worktrees(context, feature)
                if _owned(context, tree) and tree.branch in lacks]
    remove = f"remove each stale track worktree with {', then '.join(cleanups)}, then " if cleanups else ""
    return StepResult(name, "failed", detail,
                      cause=f"{names} {'holds' if one else 'hold'} commits {commit[:12]} does not contain",
                      next=f"when {names} {'is' if one else 'are'} abandoned, {remove}git branch -D {' '.join(lacks)}, "
                           f"then run gin ship {context.subcommand} again; when {'its' if one else 'their'} work is "
                           f"needed, merge {names} into {context.base}, then {_by_hand(context)}")


def merge_commit(context: Context) -> str:
    """The base commit that merged the feature branch; "" while anything is left to merge: a commit of the feature
    branch, or a track branch with a worktree under `.planning/worktrees/`, that the base lacks. The history shows
    the merge while the branch exists, and only once it is deleted the reflog of the base; either counts only since
    the workflow started. The first one found holds for the rest of the run."""
    feature, root = _feature(context), context.main_root
    if "merge commit" in context.found or not feature or feature == context.base:
        return context.found.get("merge commit", "")
    exists = _exists(root, feature)
    if exists and _git(root, "merge-base", "--is-ancestor", feature, context.base).returncode or any(
            _owned(context, tree) and _git(root, "merge-base", "--is-ancestor", tree.branch, context.base).returncode
            for _, tree in _track_worktrees(context)):
        return ""
    if commit := _merged_by_history(context, feature) if exists else _merged_by_reflog(context, feature):
        context.found["merge commit"] = commit
    return commit


def before_merge(step: Step) -> Step:
    """A step `merge` runs before its own merge: once the base holds the feature branch, it is already done."""
    @functools.wraps(step)
    def run(context: Context) -> StepResult:
        if merge_commit(context):
            return StepResult(step.__name__.replace("_", " "), "ok",
                              f"already done: {_feature(context)} is merged into {context.base}")
        return step(context)

    return run


def _on_feature(context: Context, subcommand: str) -> StepResult:
    feature = _feature(context)
    if context.branch == feature and feature != context.base:
        return StepResult("branch", "ok", feature)
    if subcommand == "merge" and feature != context.base and not _exists(context.main_root, feature):
        # The feature branch is gone: a run of merge removed it, or it never existed. Only close can finish the work.
        return _lacks_track(context, "branch", f"HEAD is on {context.branch}", feature) or StepResult(
            "branch", "failed", f"HEAD is on {context.branch}", cause=f"{feature} does not exist",
            next="gin ship close --evidence <merge commit>")
    if feature == context.base:
        return StepResult("branch", "failed", f"HEAD is on the base {context.base}",
                          cause="the feature branch is unknown",
                          next=f"run gin ship {subcommand} from the feature branch checkout")
    return StepResult("branch", "failed", f"HEAD is on {context.branch}", cause=f"{subcommand} runs on {feature}",
                      next=f"run gin ship {subcommand} from the {feature} checkout")


def checkout_of(main_root: Path, branch: str) -> Path | None:
    """The worktree that has `branch` checked out, or None."""
    holder = _git(main_root, "branch", "--list", "--format=%(worktreepath)", branch).stdout.strip()
    return Path(holder) if holder else None


def _standalone_elsewhere(context: Context) -> StepResult | None:
    """A standalone bead that recorded no branch ships `feat/<bead>`: refuse any other named checkout."""
    if not context.standalone or context.lane_branch or _recorded_branch(context) or context.planned_branch:
        return None
    feature = f"feat/{context.epic}"
    if context.branch in ("", feature, context.base):
        return None
    subcommand = context.subcommand
    holder = checkout_of(context.main_root, feature)
    again = f"run gin ship {subcommand} from {holder}" if holder else \
        f"git checkout {feature}, then run gin ship {subcommand} again"
    return StepResult("branch", "failed", f"HEAD is on {context.branch}", cause=f"{subcommand} runs on {feature}",
                      next=again)


def check_branch(context: Context) -> StepResult:
    """`check`: the branch refusal of the subcommands, for a standalone bead on another checkout."""
    return _standalone_elsewhere(context) or StepResult("branch", "ok", context.branch)


def branch(context: Context) -> StepResult:
    """`merge`: HEAD is the feature branch, or a branch of a run that already merged it."""
    if not context.branch:
        return StepResult("branch", "failed", "detached HEAD", cause="merge needs a named branch",
                          next="choose the pr, keep, or discard option")
    if (elsewhere := _standalone_elsewhere(context)) is not None:
        return elsewhere
    if context.branch != _feature(context) and merge_commit(context):
        return StepResult("branch", "ok", f"{_feature(context)} is merged into {context.base}")
    return _on_feature(context, "merge")


def discard_branch(context: Context) -> StepResult:
    """`discard`: HEAD is the feature branch, or detached, and then only the tree is reset."""
    if not context.branch:
        return StepResult("branch", "ok", "detached HEAD: only the tree is reset")
    if (elsewhere := _standalone_elsewhere(context)) is not None:
        return elsewhere
    return _on_feature(context, "discard")


def _conflicts(root: Path) -> str:
    return ", ".join(_git(root, "diff", "--name-only", "--diff-filter=U").stdout.split())


def integrate(context: Context) -> StepResult:
    """Merge each track branch with a worktree under `.planning/worktrees/` into the feature branch, by track number."""
    feature, merged = _feature(context), []
    for track in track_branches(context):
        done = _git(context.worktree, "merge", "--no-edit", track)
        if done.returncode:
            files = _conflicts(context.worktree)
            _git(context.worktree, "merge", "--abort")  # fails only when the merge never started; the tree is clean
            return StepResult("integrate", "failed", "; ".join([*(f"merged {name}" for name in merged),
                                                                f"{track} does not merge"]),
                              cause=f"merging {track} into {feature} conflicts in {files}" if files
                              else (done.stderr or done.stdout).strip(),
                              next=f"merge {track} into {feature} by hand, then run gin ship {context.subcommand} "
                                   "again")
        merged.append(track)
    return StepResult("integrate", "ok", "; ".join(f"merged {name}" for name in merged)
                      or "already done: no track branch left to merge")


def _commit(root: Path, message: str, paths: Sequence[str]) -> tuple[str, str]:
    """Commit the changes under `paths`: (the commit, ""), ("", "") when they hold none, or ("", the git error)."""
    added = _git(root, "add", "-A", "--", *paths)
    if added.returncode:
        return "", added.stderr.strip()
    if _git(root, "diff", "--cached", "--quiet").returncode == 0:
        return "", ""
    done = _git(root, "commit", "-q", "-m", message)
    if done.returncode:
        return "", (done.stderr or done.stdout).strip()
    return _git(root, "rev-parse", "HEAD").stdout.strip(), ""


def archive(context: Context) -> StepResult:
    """SDD layout: archive the epic's change into the living specs, in one commit on the feature branch."""
    if not context.sdd:
        return StepResult("archive", "skipped", "not the SDD layout")
    if _change(context) is None:
        return StepResult("archive", "ok", f"already done: {context.epic} has no open change")
    if left := context.found.get("left to other lanes"):
        return StepResult("archive", "skipped", f"deferred: requirements left to other lanes: {', '.join(left)}",
                          next=f"once their tests are on the branch, gin ship {context.subcommand} of the lane that "
                               f"ships with none left archives the change; else gin specs archive --change "
                               f"{context.epic} and commit it")
    code, payload, _ = _specs(context, "archive", "--change", context.epic)
    if code:
        return StepResult("archive", "failed", f"specs archive --change {context.epic}",
                          cause="; ".join(str(item) for item in (payload or {}).get("findings", [])),
                          next=f"fix the findings, then run gin ship {context.subcommand} again")
    commit, cause = _commit(context.worktree, f"docs(specs): archive {context.epic}", _sdd_folders(context))
    if cause:
        return StepResult("archive", "failed", "the archive is not committed", cause=cause,
                          next=f"commit the archive of {context.epic}, then run gin ship {context.subcommand} again")
    return StepResult("archive", "ok", f"archived to {(payload or {}).get('archived_to')}; committed {commit[:12]}")


def ledger_cleanup(context: Context) -> StepResult:
    """Review ledger on: delete the ledger of each closed track but prep ones, in one commit on the feature branch."""
    if not context.ledger:
        return StepResult("ledger cleanup", "skipped", "the review ledger is off")
    cleaned, left, remote = [], [], []
    for bead in _closed_tracks(context):
        done = _review_ledger(context.worktree, ["cleanup", "--bead-id", bead])
        try:
            result = json.loads(done.stdout) if done.returncode == 0 else None
        except json.JSONDecodeError:
            result = None
        if not isinstance(result, Mapping):
            return StepResult("ledger cleanup", "failed", f"{bead}: review-ledger.py cleanup failed",
                              cause=(done.stderr or done.stdout).strip(),
                              next=f"fix the ledger of {bead}, then run gin ship merge again")
        cleaned += [item for item in result.get("cleaned") or () if isinstance(item, Mapping)]
        left += [f"left the ledger of {bead}: {item.get('reason')}" for item in result.get("skipped") or ()
                 if isinstance(item, Mapping) and item.get("reason") != "No review directory found"]
        if result.get("remote_error"):
            remote.append(f"{bead}: {result['remote_error']}")
    paths = [str(item["path"]) for item in cleaned if item.get("path")]
    commit, cause = _commit(context.worktree, LEDGER_CLEANUP.format(epic=context.epic), paths) if paths else ("", "")
    if cause:
        return StepResult("ledger cleanup", "failed", "the ledger deletion is not committed", cause=cause,
                          next="commit the deleted ledgers, then run gin ship merge again")
    if cleaned:
        detail = f"removed the ledgers of {', '.join(str(item.get('bead_id')) for item in cleaned)}" + (
            f"; committed {commit[:12]}" if commit else "")
    else:
        detail = "no ledger removed" if left else "already done: no ledger left"
    if left or remote:
        return StepResult("ledger cleanup", "warn", "; ".join([detail, *left, *(f"remote_error: {error}"
                                                                                for error in remote)]))
    return StepResult("ledger cleanup", "ok", detail)


@contextlib.contextmanager
def _stdout_to_stderr():
    """Send what the verify commands write to file descriptor 1 to stderr, so stdout holds only the steps."""
    sys.stdout.flush()
    saved = os.dup(1)
    os.dup2(2, 1)
    try:
        with contextlib.redirect_stdout(sys.stderr):
            yield
    finally:
        os.dup2(saved, 1)
        os.close(saved)


def evidence(context: Context) -> StepResult:
    """`verify.run_at: push`: `gin evidence run` on the feature branch; in a batch, the trial's run covers it."""
    if context.batch_trial and context.run_at == "push":
        return StepResult("evidence", "ok", f"covered by the batch trial {context.batch_trial[:12]}")
    if context.run_at != "push":
        return StepResult("evidence", "skipped", f"verify.run_at is {context.run_at}")
    try:
        # simplified: a record for this tree counts as done even when verify.checks changed since it was written;
        # `gin evidence run` itself compares the command names.
        found, _ = verification.check(context.worktree, "HEAD")
    except (EventPersistenceError, OSError, ValueError):
        found = None  # an unreadable record never blocks: the checks run
    if found:
        return StepResult("evidence", "ok", f"already done: {', '.join(found['commands'])} passed on tree "
                                            f"{found['tree'][:12]}")
    with _stdout_to_stderr():
        code = verification.run(context.worktree)
    if code == 0:
        return StepResult("evidence", "ok", f"gin evidence run passed on {_head_branch(context) or _feature(context)}")
    removed = _ledger_cleanup_commit(context)
    revert = f"; to abandon the merge, git revert {removed} restores the review ledgers" if removed else ""
    return StepResult("evidence", "failed", "gin evidence run failed",
                      cause=f"the pre-push checks exited {code} on {_head_branch(context) or _feature(context)}; "
                            "their output is on stderr",
                      next=f"fix the failure, then run gin ship {context.subcommand} again{revert}")


def base(context: Context) -> StepResult:
    """In the main checkout, check out the base and fast-forward it to its upstream; never a rebase."""
    root, target = context.main_root, context.base
    before = (_git(root, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip(),
              _git(root, "rev-parse", target).stdout.strip())
    switched = _git(root, "checkout", "-q", target)
    if switched.returncode:
        return StepResult("base", "failed", f"git checkout {target} failed in {root}", cause=switched.stderr.strip(),
                          next=f"check out {target} in {root}, then run gin ship {context.subcommand} again")
    upstream = _git(root, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{target}@{{upstream}}")
    if upstream.returncode:
        pulled = "no upstream, pull skipped"
    else:
        pull = subprocess.run(["git", "pull", "--ff-only", "--no-rebase"], cwd=root, text=True, capture_output=True,
                              check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if pull.returncode:
            back = f", then git checkout {_feature(context)} and" if root == context.worktree else ", then"
            return StepResult("base", "failed", f"{target} cannot fast-forward to {upstream.stdout.strip()}",
                              cause=(pull.stderr or pull.stdout).strip(),
                              next=f"decide how to update {target}{back} run gin ship {context.subcommand} again")
        moved = _git(root, "rev-parse", target).stdout.strip() != before[1]
        pulled = f"{'fast-forwarded to' if moved else 'up to date with'} {upstream.stdout.strip()}"
    if before == (target, _git(root, "rev-parse", target).stdout.strip()):
        return StepResult("base", "ok", f"already done: {root} is on {target}; {pulled}")
    return StepResult("base", "ok", f"checked out {target} in {root}; {pulled}")


def merge(context: Context) -> StepResult:
    """In the main checkout, merge the feature branch into the base; a conflict stays for the user."""
    feature = _feature(context)
    done = _git(context.main_root, "merge", "--no-edit", feature)
    if done.returncode:
        files = _conflicts(context.main_root)
        return StepResult("merge", "failed", f"{feature} does not merge into {context.base}",
                          cause=f"conflicts in {files}" if files else (done.stderr or done.stdout).strip(),
                          next=f"resolve the conflicts in {context.main_root} and commit, or git merge --abort; "
                               "then run gin ship merge again")
    commit = merge_commit(context) or _git(context.main_root, "rev-parse", "HEAD").stdout.strip()
    context.found["merge commit"] = commit
    return StepResult("merge", "ok", f"merged {feature} into {context.base} at {commit}")


def _remove_worktrees(context: Context, name: str) -> tuple[list[str], list[str], StepResult | None]:
    """Remove each track worktree under `.planning/worktrees/` from the main checkout, then prune: (removed, left,
    the failure). A harness-owned one, elsewhere, is left."""
    removed, left = [], []
    for _, tree in _track_worktrees(context):
        if not _owned(context, tree):
            left.append(f"left {tree.path} ({tree.branch}): not under .planning/worktrees")
            continue
        try:
            remove_track_worktree(context.main_root, tree.path.name, root=context.parent)
        except (RuntimeError, ValueError) as error:
            return removed, left, StepResult(name, "failed", f"worktree {tree.path} not removed", cause=str(error),
                                             next=f"commit or remove the changes in {tree.path}, then run the same "
                                                  "gin ship command again")
        removed.append(f"removed {tree.path}")
    pruned = _git(context.main_root, "worktree", "prune")
    if pruned.returncode:
        return removed, left, StepResult(name, "failed", "git worktree prune failed", cause=pruned.stderr.strip(),
                                         next="run git worktree prune, then run the same gin ship command again")
    return removed, left, None


def _delete_branch(context: Context, flag: str) -> tuple[list[str], list[str], str]:
    """Delete the feature branch from the main checkout: (deleted, left, the command for a branch left)."""
    feature = _feature(context)
    if not _exists(context.main_root, feature):
        return [], [], ""
    holder = _git(context.main_root, "branch", "--list", "--format=%(worktreepath)", feature).stdout.strip()
    if holder:
        return [], [f"left {feature}: checked out at {holder}"], f"git branch {flag} {feature} once {holder} is removed"
    deleted = _git(context.main_root, "branch", flag, feature)
    if deleted.returncode:
        return [], [f"left {feature}: {deleted.stderr.strip()}"], f"git branch -D {feature}"
    return [f"deleted {feature}"], [], ""


def _removal(name: str, changed: Sequence[str], left: Sequence[str], remedy: str, *notes: str) -> StepResult:
    """`already done` when nothing changed; a warning when something is left."""
    return StepResult(name, "warn" if left else "ok",
                      "; ".join([*(changed or ["already done: nothing to remove"]), *left, *notes]), next=remedy)


def _remove_lane_worktree(context: Context) -> tuple[list[str], list[str], str, StepResult | None]:
    """Team mode: remove `.planning/worktrees/<epic>-<lane>` of the main checkout, as `gin worktree cleanup` does,
    only when the lane has no open track: (removed, left, the command for a worktree left, the failure)."""
    key = _lane_key(context)
    path = (_home(context) / ".planning/worktrees" / key).resolve()
    still_open = _open_lane_tracks(context)
    if not path.exists():
        return [], [], "", None
    if still_open:
        return [], [f"left {path}: lane {context.lane} has open tracks {', '.join(still_open)}"], "", None
    if context.parent is None and path == context.worktree:
        return [], [f"left {path}: gin ship runs in it"], _lane_cleanup_command(context, key), None
    try:
        removed = remove_track_worktree(context.main_root, key, root=context.parent)
    except (RuntimeError, ValueError) as error:
        return [], [], "", StepResult("cleanup", "failed", f"worktree {path} not removed", cause=str(error),
                                      next=f"commit or remove the changes in {path}, then run the same gin ship "
                                           "command again")
    pruned = _git(context.main_root, "worktree", "prune")
    if pruned.returncode:
        return [], [], "", StepResult("cleanup", "failed", "git worktree prune failed", cause=pruned.stderr.strip(),
                                      next="run git worktree prune, then run the same gin ship command again")
    return ([f"removed {removed}"] if removed else []), [], "", None


def _lane_key(context: Context) -> str:
    """The worktree id of the lane: `<epic>-<lane>`, or the bead id for a lane without a `Lane:` line."""
    track = _lane_tracks(context)[0]
    return team_beads.lane_key({**track, "parent": context.epic}, str(track.get("id")))


def _open_lane_tracks(context: Context) -> list[str]:
    return [str(bead.get("id")) for bead in _lane_tracks(context) if bead.get("status") != "closed"]


def _lane_cleanup_command(context: Context, key: str) -> str:
    """`gin worktree cleanup` of the lane worktree, run from the checkout that holds it."""
    child = f"--repository {context.lane_repository} " if context.lane_repository else ""
    return f"gin worktree cleanup {child}{key}, from {_home(context)}"


def cleanup(context: Context) -> StepResult:
    """Remove the track worktrees, in team mode the lane worktree, then delete the merged feature branch with `git
    branch -d`. Without a known merge commit the branch stays, so a later run can still find the merge. In team
    mode a lane with an open track keeps its branch: the next track is committed on it."""
    remedy = ""
    if context.lane:
        removed, left, remedy, failure = _remove_lane_worktree(context)
    else:
        removed, left, failure = _remove_worktrees(context, "cleanup")
    if failure is not None:
        return failure
    if context.lane and (still_open := _open_lane_tracks(context)):
        return _removal("cleanup", removed, left, remedy,
                        f"kept {_feature(context)}: lane {context.lane} has open tracks {', '.join(still_open)}")
    if not merge_commit(context) and _exists(context.main_root, _feature(context)):
        return _removal("cleanup", removed, [*left, f"left {_feature(context)}: no merge commit is known"], "")
    deleted, held, branch_remedy = _delete_branch(context, "-d")
    return _removal("cleanup", [*removed, *deleted], [*left, *held], "; ".join(filter(None, (remedy, branch_remedy))))


def _close(context: Context, bead: str, reason: str) -> str:
    """Close one bead with the checks of `gin task close`; the cause when it fails, else ""."""
    from .close_guard import check

    argv, refused = check(context.worktree, ["close", bead, "--reason", reason], context.worktree)
    if refused:
        return refused
    return tasks.query_result(context.worktree, argv)[1] or ""


def _record_shipped(context: Context, evidence: Sequence[str]) -> tuple[str, str]:
    """`gin record shipped` in process, one `--evidence` per value, its output captured: (what it recorded, "") or
    ("", why it failed)."""
    from .lifecycle_cli import main as lifecycle_main

    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = lifecycle_main(["record", "shipped", "--workflow-id", context.workflow_id,
                               *(argument for value in evidence for argument in ("--evidence", value)),
                               "--actor", context.actor, "--repository", str(context.worktree), "--format", "json"])
    try:
        payload = json.loads(out.getvalue())
    except json.JSONDecodeError:
        payload = {}
    if code:
        return "", str(payload.get("message") or err.getvalue().strip() or f"record shipped exited {code}")
    return ("" if payload.get("status") == "already_recorded" else f"recorded shipped for {context.workflow_id}"), ""


def _comment_dependents(context: Context, epic: Mapping[str, Any], evidence: str) -> tuple[list[str], list[str], bool]:
    """The `[gin ship]` comment on each open dependent epic: (report lines, warnings, whether one was written)."""
    if context.backend != "beads":
        return ["no [gin ship] comments: the markdown task backend has no comments"], [], False
    spec = artifact_paths(_events(_home(context)), context.workflow_id)[0] or "none"
    marker = f"[gin ship] {context.epic} "
    written, present, warnings = [], [], []
    for dependent in epic.get("dependents") or ():
        if not isinstance(dependent, Mapping) or dependent.get("issue_type") != "epic" \
                or dependent.get("status") not in ("open", "in_progress"):
            continue
        target = str(dependent.get("id"))
        found, cause = tasks.query_result(context.worktree, ["comments", target])
        if cause:
            warnings.append(f"[gin ship] comment on {target} not checked: {cause}")
            continue
        if any(isinstance(item, Mapping) and str(item.get("text") or "").startswith(marker) for item in found or ()):
            present.append(target)
            continue
        text = (f"{marker}{epic.get('title', '')} shipped (merge {evidence}). Spec: {spec}. Its outcome may change "
                f"what this epic needs; the next /discuss {target} reads this comment.")
        _, cause = tasks.query_result(context.worktree, ["comments", "add", target, text])
        if cause:
            warnings.append(f"[gin ship] comment on {target} failed: {cause}")
        else:
            written.append(target)
    lines = [f"commented [gin ship] on {', '.join(written)}"] if written else []
    lines += [f"{target} already has its [gin ship] comment" for target in present]
    return lines if lines or warnings else ["no open dependent epic"], warnings, bool(written)


def _team_close_out(context: Context, evidence: Sequence[str]) -> StepResult:
    """Team mode: close no bead and write no comment, because an area lead closes the epic with `gin team complete`;
    record `shipped` for a standalone bead; list the workflow's warnings."""
    recorded, failure = _record_shipped(context, evidence) if context.standalone else ("", "")
    if failure:
        return StepResult("close out", "failed", "closed nothing", cause=f"record shipped: {failure}",
                          next="fix the cause, then run the same gin ship command again")
    stays = [] if context.standalone else [
        f"closed nothing: in team mode {context.epic} stays open for gin team complete {context.epic}"]
    return StepResult("close out", "ok", "\n".join([
        f"evidence {', '.join(evidence)}", *stays, *([recorded] if recorded else []),
        *(f"workflow warning: {warning}" for warning in context.state.get("warnings") or ())]))


def close_out_with(context: Context, evidence: Sequence[str]) -> StepResult:
    """Close the open prep beads, the other open beads, then the epic; record `shipped` for a standalone bead; comment
    on the open dependent epics; list the workflow's warnings. Each part skips what a former run did."""
    if context.team is not None:
        return _team_close_out(context, evidence)
    shipped = ", ".join(evidence)
    shown, cause = tasks.query_result(context.worktree, ["show", context.epic, *(
        ["--include-dependents"] if context.backend == "beads" else [])])
    epic = shown[0] if isinstance(shown, list) and shown else shown
    if cause or not isinstance(epic, Mapping):
        return StepResult("close out", "failed", f"{context.epic} not read", cause=cause or "no record",
                          next=TRACKER_NEXT)
    plan = [(str(bead.get("id")), f"not needed: {context.epic} shipped") for bead in context.children
            if is_prep(bead) and bead.get("status") != "closed"]
    plan += [(str(bead.get("id")), f"shipped: {shipped}") for bead in tracks_of(context.children)
             if bead.get("status") != "closed"]
    plan += [(context.epic, f"shipped: {shipped}")] if epic.get("status") != "closed" else []
    closed: list[str] = []
    for bead, reason in plan:
        if failure := _close(context, bead, reason):
            return StepResult("close out", "failed", f"closed {', '.join(closed) or 'nothing'}",
                              cause=f"{bead}: {failure}", next=TRACKER_NEXT)
        closed.append(bead)
    recorded, failure = _record_shipped(context, evidence) if context.standalone else ("", "")
    if failure:
        return StepResult("close out", "failed", f"closed {', '.join(closed) or 'nothing'}",
                          cause=f"record shipped: {failure}",
                          next="fix the cause, then run the same gin ship command again")
    commented, warnings, written = _comment_dependents(context, epic, shipped)
    changed = bool(closed or recorded or written)
    lines = [f"{'' if changed else 'already done: '}merge commit {shipped}",
             *([f"closed {', '.join(closed)}"] if closed else []), *([recorded] if recorded else []), *commented,
             *(f"warning: {warning}" for warning in warnings),
             *(f"workflow warning: {warning}" for warning in context.state.get("warnings") or ())]
    return StepResult("close out", "warn" if warnings else "ok", "\n".join(lines))


def _by_hand(context: Context) -> str:
    """The commands that finish a ship by hand when no merge commit can be proved."""
    return (f"gin record shipped --workflow-id {context.workflow_id} --evidence <merge commit> --actor <id>"
            if context.standalone else f'gin task close {context.epic} --reason "shipped: <merge commit>"')


def close_out(context: Context) -> StepResult:
    if not (commit := merge_commit(context)):
        return StepResult("close out", "failed", "no merge commit",
                          cause=f"neither the history nor the reflog of {context.base} shows a merge of "
                                f"{_feature(context)}", next=_by_hand(context))
    if not context.repositories:
        return close_out_with(context, [context.found.get("evidence", commit)])
    evidence = []
    for path in context.repositories:
        child = _child(context, path)
        if not (merged_at := context.found.get("repository commits", {}).get(path) or merge_commit(child)):
            return StepResult("close out", "failed", f"no merge commit in {path}",
                              cause=f"neither the history nor the reflog of {child.base} in {path} shows a merge of "
                                    f"{_feature(child)}", next="gin ship merge, which merges each repository")
        evidence.append(f"{path}:{merged_at}")
    return close_out_with(context, [*evidence, f"parent:{commit}"])


def keep(context: Context) -> StepResult:
    return StepResult("keep", "ok", f"{context.branch or 'detached HEAD'} at {context.worktree}; nothing changed")


def discard(context: Context) -> StepResult:
    """Without `--confirm discard`: list what discard deletes, and change nothing."""
    items = []
    if context.branch:
        only = _git(context.worktree, "log", "--format=%h %s", f"refs/heads/{context.branch}", "--not",
                    f"--exclude={context.branch}", "--branches").stdout.splitlines()
        items.append(f"branch {context.branch}" + (f", with the commits on no other branch: {'; '.join(only)}"
                                                    if only else ""))
        items += [f"worktree {tree.path}" for _, tree in _track_worktrees(context) if _owned(context, tree)]
    items += _dirty(context.worktree)
    return StepResult("discard", "failed", "\n".join(["nothing changed; --confirm discard deletes:", *items]),
                      cause="discard needs --confirm discard", next="the user types discard")


def reset(context: Context) -> StepResult:
    """`git reset --hard HEAD` and `git clean -fd` in the worktree."""
    dirty = _dirty(context.worktree)
    if not dirty:
        return StepResult("reset", "ok", "already done: nothing uncommitted")
    for argv in (("reset", "-q", "--hard", "HEAD"), ("clean", "-fd")):
        done = _git(context.worktree, *argv)
        if done.returncode:
            return StepResult("reset", "failed", f"git {argv[0]} failed in {context.worktree}",
                              cause=done.stderr.strip(), next="run gin ship discard --confirm discard again")
    return StepResult("reset", "ok", f"deleted {', '.join(line[3:] for line in dirty)}")


def remove(context: Context) -> StepResult:
    """A named branch: remove the track worktrees, check out the base in the main checkout, and delete the branch."""
    stays = f"no bead changed; {context.epic or context.workflow_id} stays open"
    if not context.branch:
        return StepResult("remove", "skipped", f"detached HEAD: the harness removes this checkout; {stays}")
    removed, left, failure = _remove_worktrees(context, "remove")
    if failure is not None:
        return failure
    switched = _git(context.main_root, "checkout", "-q", context.base)
    if switched.returncode:
        return StepResult("remove", "failed", f"git checkout {context.base} failed in {context.main_root}",
                          cause=switched.stderr.strip(),
                          next=f"check out {context.base} in {context.main_root}, then run gin ship discard "
                               "--confirm discard again")
    deleted, held, remedy = _delete_branch(context, "-D")
    return _removal("remove", [*removed, *deleted], [*left, *held], remedy, stays)


STEWARD_LINE = "Optional: type /steward to have Claude watch this pull request's checks and comments."
_COMMIT = re.compile(r"[0-9a-fA-F]{7,64}")


def pr_branch(context: Context) -> StepResult:
    """`pr`: HEAD is a named branch other than the base, or a detached HEAD that `--branch` names and creates."""
    wanted = context.new_branch
    if context.branch:
        if (elsewhere := _standalone_elsewhere(context)) is not None:
            return elsewhere
        if wanted and wanted != context.branch:
            return StepResult("branch", "failed", f"HEAD is on {context.branch}",
                              cause=f"--branch {wanted} names the branch of a detached HEAD only",
                              next="run gin ship pr without --branch")
        if context.branch == context.base:
            return StepResult("branch", "failed", f"HEAD is on the base {context.base}",
                              cause="pr pushes the feature branch",
                              next="run gin ship pr from the feature branch checkout")
        if context.lane_branch and context.branch != context.lane_branch:
            return StepResult("branch", "failed", f"HEAD is on {context.branch}",
                              cause=f"pr pushes the branch of lane {context.lane}, {context.lane_branch}",
                              next=f"run gin ship pr from the {context.lane_branch} checkout")
        return StepResult("branch", "ok", context.branch)
    if context.lane_branch:
        return StepResult("branch", "failed", "detached HEAD", cause=f"pr pushes {context.lane_branch}",
                          next=f"run gin ship pr from the {context.lane_branch} checkout")
    if not wanted:
        return StepResult("branch", "failed", "detached HEAD", cause="pr pushes a named branch",
                          next="run gin ship pr --branch <name>")
    made = _git(context.worktree, "checkout", "-q", "-b", wanted)
    if made.returncode:
        return StepResult("branch", "failed", f"git checkout -b {wanted} failed", cause=made.stderr.strip(),
                          next="pass a branch name that does not exist yet, then run gin ship pr again")
    context.found["branch"] = wanted
    return StepResult("branch", "ok", f"created {wanted} at HEAD")


def host_cli(context: Context) -> StepResult:
    """The host CLI is on PATH and signed in, and `origin` exists; else exit 2 before anything is pushed."""
    spec = adapter(_host(context))
    if _git(context.worktree, "remote", "get-url", "origin").returncode:
        raise ShipError("no origin remote to push to", "git remote add origin <url>, then run gin ship pr again")
    executable = tool(spec.executable, context.worktree)
    if executable is None:
        raise ShipError(f"{spec.executable} is not installed", f"install it, then run {spec.login_fix}")
    try:
        # The output of the sign-in check is dropped: it can name the account or the token.
        signed_in = subprocess.run([executable, *spec.auth_check_argv(context.worktree)[1:]], cwd=context.worktree,
                                   capture_output=True, stdin=subprocess.DEVNULL, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError) as error:
        raise ShipError(f"{spec.executable} failed: {error}", f"run {spec.login_fix}") from error
    if signed_in.returncode:
        raise ShipError(f"{spec.executable} is not signed in", f"run {spec.login_fix}")
    return StepResult("host", "ok", f"{spec.executable} is signed in")


def push(context: Context) -> StepResult:
    """`git push -u origin <branch>`; never forced."""
    branch = _head_branch(context)
    done = subprocess.run(["git", "push", "-u", "origin", branch], cwd=context.worktree, text=True, check=False,
                          capture_output=True, stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if done.returncode:
        return StepResult("push", "failed", f"git push -u origin {branch} failed",
                          cause=(done.stderr or done.stdout).strip(),
                          next="reconcile the branch with origin yourself, since gin never forces a push, "
                               "then run gin ship pr again")
    return StepResult("push", "ok", f"pushed {branch} to origin")


def _team_body(context: Context) -> tuple[str | None, str]:
    """Team mode: the text of the pull request, `--body-file` when given, else for a lane the fields of the generated
    template that `gin team deps` and `gin team complete` read; None without a lane, so the host fills it. ("", the
    cause) when the delivered tracks name several plans."""
    if "body" in context.found:
        return context.found["body"], ""
    if not context.lane:
        return None, ""
    tracks = _deliverable(context)
    plans = sorted({plan for _, _, plan, _ in tracks})
    if len(plans) != 1:
        return "", f"the delivered tracks name {len(plans)} plans ({', '.join(plans)}); a Plan: line holds one"
    return "\n".join([f"Plan: {plans[0]}", f"Tracks: {', '.join(str(number) for number, _, _, _ in tracks)}",
                      f"Beads: {', '.join(bead for _, bead, _, _ in tracks)}", "", "## Tracks", "",
                      *(f"{number}. {title} ({bead})" for number, bead, _, title in tracks), ""]), ""


def _team_create(context: Context, branch: str, title: str | None, body: str | None
                 ) -> tuple[list[str], Callable[[str], str]]:
    """The `team.host` command that opens a pull request of `branch`, and the reader of the URL it prints. The host
    fills a missing `title` or `body` (`--fill`). simplified: the gitlab, gitea, and codecommit commands follow the
    official docs (docs.gitlab.com/cli, gitea.com/gitea/cli, the AWS CLI reference) and run only against fake CLIs in
    the tests, never a real CLI. Unverified: whether `gt pr create` prints the URL on stdout (the reader takes the
    last http line there), `gt pr create --fill` together with `--title`, and `gt auth status --host`
    (`hosts/gitea.py` `auth_check_argv`). Upgrade path: run each command once against a real gt, glab, and aws."""
    host = context.team.host
    if host == "codecommit":
        from .hosts.codecommit import console_url

        region, repo = adapter(host).origin(context.worktree)

        def console(out: str) -> str:
            number = (json.loads(out or "{}").get("pullRequest") or {}).get("pullRequestId")
            return console_url(region, repo, str(number)) if number else ""

        return (["codecommit", "create-pull-request", "--output", "json", "--region", region,
                 "--title", title or _team_title(context),
                 *(["--description", body] if body else []),
                 "--targets", f"repositoryName={repo},sourceReference={branch},destinationReference={context.base}"],
                console)
    command, text = {"github": (["pr", "create"], "--body"), "gitlab": (["mr", "create"], "--description"),
                     "gitea": (["pr", "create"], "--body")}[host]
    # gitlab: --yes skips the confirmation; gitea: --no-input fails instead of prompting.
    after = {"github": [f"--base={context.base}"], "gitlab": [f"--target-branch={context.base}", "--yes"],
             "gitea": [f"--base={context.base}", "--no-input"]}.get(host, [])
    return [*command, *([] if title is not None and body is not None else ["--fill"]),
            *([f"--title={title}"] if title is not None else []), *([f"{text}={body}"] if body is not None else []),
            *after], _url_line


def _url_line(out: str) -> str:
    return next((line.strip() for line in reversed(out.splitlines()) if line.strip().startswith("http")), "")


def _create_argv(context: Context) -> list[str]:
    """`--title` and `--body-file` replace `--fill` when both are given; one of them keeps `--fill` for the other.
    `--base` targets the base instead of the repository's default branch."""
    both = context.title is not None and context.body_file is not None
    return ["pr", "create", *([] if both else ["--fill"]),
            *([f"--title={context.title}"] if context.title is not None else []),
            *([f"--body-file={Path(context.body_file).resolve()}"] if context.body_file is not None else []),
            f"--base={context.base}"]


def open_pull_request(context: Context) -> StepResult:
    """Reuse the branch's pull request while it is open; a merged or closed one is reported and a new one opened."""
    branch = _head_branch(context)
    try:
        found = team_host.pr_for_branch(_host(context), branch, context.worktree)
    except (team_host.HostUnavailable, ValueError) as error:
        return StepResult("open", "failed", f"the host was not asked about {branch}", cause=str(error),
                          next="fix the host CLI, then run gin ship pr again")
    if found is not None and found.state == "open":
        context.found["pull request"] = found.url
        return StepResult("open", "ok", f"reused {found.url}")
    spec = adapter(_host(context))
    executable = tool(spec.executable, context.worktree)
    if executable is None:
        raise ShipError(f"{spec.executable} is not installed", f"install it, then run {spec.login_fix}")
    argv, read_url = _create_argv(context), _url_line
    if context.team is not None:
        body, cause = _team_body(context)
        if cause:
            return StepResult("open", "failed", "no pull request text", cause=cause,
                              next="pass --body-file with the text, then run gin ship pr again")
        try:
            title = context.title or (_team_title(context) if context.lane else None)
            argv, read_url = _team_create(context, branch, title, body)
        except team_host.HostUnavailable as error:
            raise ShipError(str(error), "fix the origin remote, then run gin ship pr again") from error
    try:
        done = subprocess.run([executable, *argv], cwd=context.worktree, text=True, check=False,
                              capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
        url = read_url(done.stdout) if done.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, AttributeError) as error:
        return StepResult("open", "failed", f"{spec.executable} {' '.join(argv[:2])} failed", cause=str(error),
                          next="run gin ship pr again")
    if done.returncode or not url:
        return StepResult("open", "failed", f"{spec.executable} {' '.join(argv[:2])} failed",
                          cause=(done.stderr or done.stdout).strip() or "it printed no pull request URL",
                          next="fix the cause, then run gin ship pr again; the branch is already pushed")
    old = [f"{found.url} is {found.state}; it is not reused"] if found is not None else []
    context.found["pull request"] = url
    return StepResult("open", "ok", "\n".join([*old, f"opened {url}"]))


def _team_title(context: Context) -> str:
    """The title of a team pull request without `--title`: the epic's title, and the lane when there is one."""
    shown, _ = tasks.query_result(_home(context), ["show", context.epic])  # the tracker of the workflow's checkout
    epic = shown[0] if isinstance(shown, list) and shown else shown
    title = str(epic.get("title") or "") if isinstance(epic, Mapping) else ""
    return f"{title or context.epic} (lane {context.lane})" if context.lane else title or context.epic


def _origin_on_github(context: Context) -> bool:
    origin = _git(context.worktree, "remote", "get-url", "origin")
    return origin.returncode == 0 and adapter("github").repo_id(origin.stdout.strip()).startswith("github.com/")


def handoff(context: Context) -> StepResult:
    """Team mode: the ship approval `gin team check --gate ship` checks before the merge. Otherwise the `/steward`
    line, only on GitHub (the host and `origin`), outside team mode, with the review ledger off."""
    if context.team is not None:
        urls = [context.found.get("pull request") or "<pr-url>",
                *filter(None, [context.found.get("parent pull request")])]
        return StepResult("handoff", "ok", "\n".join(f"Needs ship approval: run gin team check --gate ship {url} "
                                                     "before merging." for url in urls))
    if _host(context) == "github" and context.team is None and not context.ledger and _origin_on_github(context):
        return StepResult("handoff", "ok", STEWARD_LINE)
    return StepResult("handoff", "skipped", "no further suggestion")


def _resolved_commit(context: Context, text: str) -> str:
    """The commit a hash names, in full; "" for anything else, a branch name or `HEAD` included."""
    if not _COMMIT.fullmatch(text):
        return ""
    done = _git(context.main_root, "rev-parse", "--verify", "--quiet", f"{text}^{{commit}}")
    return done.stdout.strip() if done.returncode == 0 else ""


def _known_feature(context: Context) -> str:
    """The feature branch of `close`, or "" when only the current branch could name it: the lane branch, the
    workflow's record, the plan's `feat/<topic>`, or a standalone bead's `feat/<bead>`. HEAD alone proves nothing
    about the workflow, so a topic taken from the current branch does not count."""
    feature = _feature(context)
    known = context.lane_branch or _recorded_branch(context) or context.planned_branch
    return feature if known or context.standalone and feature == f"feat/{context.epic}" else ""


def close_branch(context: Context) -> StepResult:
    """`close`: HEAD is the feature branch, or the base when the feature branch is gone; never another branch."""
    feature = _known_feature(context)
    head = f"HEAD is on {context.branch or 'a detached HEAD'}"
    if not feature or feature == context.base:
        return StepResult("branch", "failed", f"HEAD is on the base {context.base}"
                          if context.branch == context.base else head, cause="the feature branch is unknown",
                          next="run gin ship close from the feature branch checkout")
    if context.branch in (feature, context.base):
        return StepResult("branch", "ok", context.branch)
    return StepResult("branch", "failed", head, cause=f"close runs on {feature} or on {context.base}",
                      next=f"run gin ship close from the {feature} checkout")


def _unproven(detail: str, cause: str, next_step: str) -> StepResult:
    return StepResult("merged", "failed", detail, cause=cause, next=next_step)


def _base_holder(context: Context) -> Path | None:
    """The worktree that has the base checked out, the main checkout included; None when none has."""
    held = _git(context.main_root, "branch", "--list", "--format=%(worktreepath)", context.base).stdout.strip()
    return Path(os.path.realpath(held)) if held else None


def _advance_base(context: Context, holder: Path | None) -> StepResult:
    """Bring the base up to its upstream without moving any checkout. In the main checkout on the base, `git pull
    --ff-only` as `merge` does; in another worktree that holds the base, the same pull there. Otherwise a fetch into
    the base ref, which git refuses unless it fast-forwards. Without an upstream nothing is fetched."""
    root, target = context.main_root, context.base
    if holder == root:
        return base(context)
    remote = _git(root, "config", "--get", f"branch.{target}.remote").stdout.strip()
    ref = _git(root, "config", "--get", f"branch.{target}.merge").stdout.strip()
    if not remote or not ref:
        return StepResult("merged", "ok", f"no upstream for {target}, fetch skipped")
    argv = ["pull", "--ff-only", "--no-rebase"] if holder else ["fetch", "-q", remote, f"{ref}:refs/heads/{target}"]
    done = subprocess.run(["git", *argv], cwd=holder or root, text=True, check=False, capture_output=True,
                          stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if done.returncode:
        return _unproven(f"{target} cannot fast-forward to {remote}", (done.stderr or done.stdout).strip(),
                         f"decide how to update {target}, then run gin ship close again")
    return StepResult("merged", "ok", f"fast-forwarded {target} from {remote}")


def _hosted(context: Context, feature: str) -> tuple[team_host.PrInfo | None, StepResult | None]:
    """The pull request of the feature branch, read in full: the chosen one of the branch (open, else the one whose
    head is the branch tip, else the newest), or another pull request of the branch that `--evidence <url>` names.
    (None, failure) when the host knows none or the URL names none of them."""
    host, url = _host(context), context.evidence or ""
    try:
        newest = team_host.pr_for_branch(host, feature, context.worktree)
        if newest is None:
            return None, _unproven(f"no pull request for {feature}", "close runs after the merge on the host",
                                   "merge the pull request on the host, then run gin ship close again; after a "
                                   "local merge pass --evidence <merge commit>")
        if url and newest.url.rstrip("/") != url.rstrip("/"):
            named = next((pull for pull in team_host.prs_for_branch(host, feature, context.worktree)
                          if pull.url.rstrip("/") == url.rstrip("/")), None)
            if named is not None:
                return team_host.fetch_pr(named.url, host, context.worktree), None
            return None, _unproven(f"{url} is not the pull request of {feature}",
                                   f"the pull request of {feature} is {newest.url}",
                                   f"pass --evidence {newest.url}, or the merge commit")
        return team_host.fetch_pr(newest.url, host, context.worktree), None
    except (team_host.HostUnavailable, ValueError) as error:
        raise ShipError(f"the host was not asked: {error}",
                        "sign in to the host CLI, then run gin ship close again") from error


def _gone_branch_merge(context: Context, feature: str, commit: str) -> bool:
    """With the feature branch gone: `commit` is the merge the reflog of the base records for it, or the merge commit
    of its merged pull request."""
    if _merged_by_reflog(context, feature) == commit:
        return True
    try:
        newest = team_host.pr_for_branch(_host(context), feature, context.worktree)
    except (team_host.HostUnavailable, ValueError):
        return False
    return newest is not None and newest.merged and newest.merge_commit == commit


def _outside_the_merge(context: Context, feature: str, commit: str, hosted: team_host.PrInfo | None
                       ) -> StepResult | None:
    """The failure when `commit` is not shown to merge the feature branch; None when it is."""
    root = context.main_root
    tip = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{feature}").stdout.strip()
    if hosted is not None and not hosted.head_sha:
        return _unproven(f"{hosted.url} reports no head commit", f"the host gave no commit to compare with {feature}",
                         "wait until the host reports it, then run gin ship close again")
    if not tip:
        if hosted is None and not _gone_branch_merge(context, feature, commit):
            detail = f"{commit[:12]} is not shown to merge {feature}"
            return _lacks_track(context, "merged", detail, feature, commit) or _unproven(
                detail, f"{feature} is gone, and neither the reflog of {context.base} nor its merged pull request "
                        "names that commit", _by_hand(context))
        return None
    if _git(root, "merge-base", "--is-ancestor", tip, commit).returncode and not (hosted and hosted.head_sha == tip):
        return _unproven(f"{feature} holds commits the merge does not contain",
                         f"{feature} is at {tip[:12]}, and {commit[:12]} does not contain it; the pull request "
                         "head is not that tip either" if hosted else
                         f"{feature} is at {tip[:12]}, and {commit[:12]} does not contain it",
                         "push or discard those commits, then run gin ship close again; after a squash merge run "
                         "gin ship close --evidence <pr-url>")
    return None


def _unmerged_track(context: Context, feature: str, commit: str, hosted: team_host.PrInfo | None
                    ) -> StepResult | None:
    """The failure for a track branch with a worktree under `.planning/worktrees/` that the merge lacks: its tip must
    be in the merge commit, or, for a pull request whose head is the feature tip, in that tip. A track whose
    worktree is gone is not looked at."""
    root = context.main_root
    tip = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{feature}").stdout.strip()
    squashed = bool(tip) and hosted is not None and hosted.head_sha == tip
    for _, tree in _track_worktrees(context, feature):
        track = _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{tree.branch}").stdout.strip()
        if not _owned(context, tree) or not track:
            continue
        if any(_git(root, "merge-base", "--is-ancestor", track, into).returncode == 0
               for into in (commit, *([tip] if squashed else []))):
            continue
        detail = f"{tree.branch} holds commits the merge does not contain"
        if not tip:
            child = f"--repository {root} " if context.parent else ""
            return _unproven(detail, f"{tree.branch} is at {track[:12]}, {feature} is gone, and {commit[:12]} does "
                                     "not contain it",
                             f"when {commit[:12]} holds the work of {tree.branch}, remove its stale worktree with "
                             f"gin worktree cleanup {child}{tree.path.name}, then run gin ship close again")
        return _unproven(detail,
                         f"{tree.branch} is at {track[:12]}, and neither {commit[:12]} nor {feature} contains it",
                         f"merge {tree.branch} into {feature} and update the pull request (gin ship pr does it), "
                         "then run gin ship close again")
    return None


def merged(context: Context) -> StepResult:
    """`close`: prove the merge, then check out the base in the main checkout when no worktree has it."""
    proved, holder = _prove_merge(context)
    if proved.status == "failed":
        return proved
    if holder is None and (switched := base(context)).status == "failed":
        return switched  # the proof held; cleanup needs the base checked out in the main checkout
    return proved


def _prove_merge(context: Context) -> tuple[StepResult, Path | None]:
    """Prove that the workflow's feature branch was merged before anything changes: (the result, the worktree that
    has the base checked out). The proof is a merge
    commit of the base that contains the branch tip, or, once the branch is gone, the one its reflog or merged pull
    request names; or the merged pull request of the branch, `--evidence` or the host's newest, whose head is the
    tip. A merge commit must be on the base after the fast-forward and no older than the workflow."""
    feature, evidence = _feature(context), context.evidence or ""
    commit = "" if "://" in evidence else _resolved_commit(context, evidence)
    hosted = None
    if not commit:
        hosted, failure = _hosted(context, feature)
        if failure is not None:
            return failure, None
        if not hosted.merged:
            return _unproven(f"{hosted.url} is {hosted.state}", "close runs after the merge on the host",
                             f"merge {hosted.url} on the host, then run gin ship close again"), None
        commit = hosted.merge_commit
        if not commit:
            return _unproven(f"{hosted.url} reports no merge commit",
                             f"the host gave no commit to look for on {context.base}",
                             "wait until the host reports it, then run gin ship close again"), None
    holder = _base_holder(context)
    updated = _advance_base(context, holder)
    if updated.status == "failed":
        return updated, holder
    if _git(context.main_root, "merge-base", "--is-ancestor", commit, context.base).returncode:
        return _unproven(f"{commit[:12]} is not on {context.base}", f"{context.base} does not hold that commit",
                         f"pull the merge into {context.base}, or pass the merge commit that {context.base} holds"
                         ), holder
    if not _since_start(context, commit):
        return _unproven(f"{commit[:12]} was made before the workflow started",
                         "an older merge is no evidence of this work", "pass the merge commit of this work"), holder
    if (failure := _outside_the_merge(context, feature, commit, hosted) or
                   _unmerged_track(context, feature, commit, hosted)) is not None:
        return failure, holder
    context.found["merge commit"] = commit
    context.found["evidence"] = (hosted.url if hosted is not None else "") or (evidence if "://" in evidence else "") \
        or commit
    return StepResult("merged", "ok", f"{commit} is on {context.base}" + (f" ({hosted.url})" if hosted else "")), holder


def _child(context: Context, path: str) -> Context:
    """The context of one child repository of a workspace: its checkout, its `feat/<topic>`, and its default branch;
    the events and the track worktrees stay with the parent."""
    checkout, entry = team_beads.track_repo(context.space.root, path)
    checkout = checkout.resolve()
    return replace(context, main_root=checkout, worktree=checkout, branch=_feature(context),
                   base=team_beads.default_branch(checkout, entry), space=None, sdd=False, ledger=False,
                   repositories=(), parent=context.space.root, new_branch=None, title=None, body_file=None, found={})


def child_branch(context: Context) -> StepResult:
    """A child repository: check out its `feat/<topic>`, which orchestrate created from its default branch."""
    feature = _feature(context)
    if not _exists(context.main_root, feature):
        return StepResult("branch", "failed", f"{feature} does not exist in {context.main_root}",
                          cause="the tracks of this repository merge into its feature branch",
                          next=f"git -C {context.main_root} branch {feature} origin/{context.base}, then run gin ship "
                               f"{context.subcommand} again")
    switched = _git(context.main_root, "checkout", "-q", feature)
    if switched.returncode:
        return StepResult("branch", "failed", f"git checkout {feature} failed in {context.main_root}",
                          cause=switched.stderr.strip(),
                          next=f"check out {feature} in {context.main_root}, then run gin ship {context.subcommand} "
                               "again")
    return StepResult("branch", "ok", f"{feature} in {context.main_root}")


CHILD_MERGE_STEPS: tuple[Step, ...] = (child_branch, integrate, evidence, base, merge, cleanup)
CHILD_PR_STEPS: tuple[Step, ...] = (child_branch, integrate, host_cli, evidence, push, open_pull_request)


def _each_repository(context: Context, name: str, steps: Sequence[Step], outcome: str,
                     done_already: Callable[[str, Context], str] | None = None, after: Sequence[Step] = ()
                     ) -> StepResult:
    """Run `steps` in each child repository, in plan order. The first failure stops the run and lists the
    repositories already done; nothing is rolled back. A repository that `done_already` proves done runs only the
    steps `after`, which finish what a stopped run left."""
    finished: list[str] = []
    lines: list[str] = []
    remedies: list[str] = []
    warned = False
    for path in context.repositories:
        child = _child(context, path)
        commit = done_already(path, child) if done_already is not None else ""
        if commit:
            child.found["merge commit"] = commit
        results, code = run_steps(child, after if commit else steps, lambda result: None)
        last = results[-1] if results else StepResult(name, "ok")
        if code:
            return StepResult(name, "failed", f"{outcome}: {', '.join(finished) or 'none'}; {path} stopped at "
                                              f"{last.name}: {last.detail}", cause=last.cause, next=last.next,
                              applied=tuple(finished))
        finished.append(path)
        if done_already is not None:  # the close-out of this run names it after cleanup deleted the branch
            context.found.setdefault("repository commits", {})[path] = commit or child.found["merge commit"]
        warned = warned or any(result.status == "warn" for result in results)
        lines += [f"{path}: already done: {_feature(child)} is merged into {child.base} at {commit}"] if commit else []
        lines += [f"{path}: {result.name}: {result.detail}" for result in results
                  if result.name in ("merge", "open", "cleanup") or result.status == "warn"]
        remedies += [f"{path}: {result.next}" for result in results if result.next]
    return StepResult(name, "warn" if warned else "ok", "\n".join(lines) or "no child repository has tracks",
                      next="; ".join(remedies))


def repositories(context: Context) -> StepResult:
    """Workspace `merge`: per child, the track branches into its `feat/<topic>`, `gin evidence run` there, then
    `feat/<topic>` into its default branch, and its track worktrees removed from the parent; the parent comes after."""
    return _each_repository(context, "repositories", CHILD_MERGE_STEPS, "merged",
                            lambda path, child: merge_commit(child), (cleanup,))


def pull_requests(context: Context) -> StepResult:
    """Workspace `pr`: per child, the track branches into its `feat/<topic>`, then push and open its pull request."""
    return _each_repository(context, "pull requests", CHILD_PR_STEPS, "opened")


def _evidence_of(context: Context, path: str) -> str | None:
    """The commit `--evidence <path>:<commit>` gives for one repository of a workspace; None without one."""
    return next((value.partition(":")[2] for value in context.repository_evidence if value.partition(":")[0] == path),
                None)


def repositories_merged(context: Context) -> StepResult:
    """Workspace `close`: prove the merge of each child's `feat/<topic>` as `merged` proves it in one repository, from
    its `--evidence <repo>:<commit>` or its merged pull request, before anything changes."""
    lines: list[str] = []
    for path in context.repositories:
        child = replace(_child(context, path), evidence=_evidence_of(context, path))
        proved, _ = _prove_merge(child)
        if proved.status == "failed":
            return replace(proved, name="repositories merged", detail=f"{path}: {proved.detail}")
        context.found.setdefault("repository commits", {})[path] = child.found["merge commit"]
        lines.append(f"{path}: {proved.detail}")
    return StepResult("repositories merged", "ok", "\n".join(lines) or "no child repository has tracks")


def repositories_cleanup(context: Context) -> StepResult:
    """Workspace `close`, once every merge is proved: per child, check out its default branch, then `cleanup`."""
    commits = context.found.get("repository commits", {})
    return _each_repository(context, "repositories cleanup", (), "cleaned up",
                            lambda path, child: commits.get(path, ""), (base, cleanup))


def workspace_branch(context: Context) -> StepResult:
    """Team mode in a workspace: run from the parent on its `feat/<topic>` (`close`: or on the base); the lane branch
    is in the lane's repository."""
    feature = _recorded_branch(context) or context.planned_branch
    allowed = (feature, context.base) if context.subcommand == "close" else (feature,)
    where = context.lane_repository or "the parent"
    if not feature or context.branch not in allowed:
        return StepResult("branch", "failed", f"HEAD is on {context.branch or 'a detached HEAD'}",
                          cause=f"in a workspace {context.subcommand} runs in the parent on {feature or 'feat/<topic>'}",
                          next=f"run gin ship {context.subcommand} --lane {context.lane} from the parent checkout of "
                               f"{feature or 'feat/<topic>'}")
    return StepResult("branch", "ok", f"{context.branch}; lane {context.lane} ships {context.lane_branch} in {where}")


def lane_worktree(context: Context) -> StepResult:
    """The lane's checkout: its worktree under the parent's `.planning/worktrees/`, on the lane branch."""
    head = _git(context.worktree, "symbolic-ref", "--short", "-q", "HEAD").stdout.strip()
    if context.worktree == context.main_root or head != context.lane_branch:
        return StepResult("lane", "failed", f"no worktree of {context.lane_branch}",
                          cause=f"the lane worktree {_lane_key(context)} under {context.parent}/.planning/worktrees "
                                f"is missing or not on {context.lane_branch}",
                          next=f"gin team claim {_lane_tracks(context)[0].get('id')} from {context.parent}, then run "
                               "gin ship pr again")
    return StepResult("lane", "ok", f"{context.lane_branch} at {context.worktree}")


def _run_in(context: Context, name: str, steps: Sequence[Step]) -> tuple[StepResult, Context | None]:
    """Run `steps` in another repository's context: (a failure named `name`, None), or (ok, that context) with the
    `next:` of each step."""
    results, code = run_steps(context, steps, lambda result: None)
    if code:
        last = results[-1]
        return StepResult(name, "failed", f"{context.main_root}: {last.name}: {last.detail}", cause=last.cause,
                          next=last.next, applied=tuple(applied(results[:-1]))), None
    return StepResult(name, "warn" if any(result.status == "warn" for result in results) else "ok", "\n".join(
        f"{result.name}: {result.detail}" for result in results if result.status != "skipped"),
        next="; ".join(result.next for result in results if result.next)), context


def lane_pull_request(context: Context) -> StepResult:
    """Team mode in a workspace: in the lane worktree, the host check, `gin evidence run`, the push of the lane
    branch, and its pull request with the team text, in the lane's repository."""
    lane = _lane_context(context)
    lane.found["deliverable"] = _deliverable(context)
    result, done = _run_in(lane, "lane pull request", (lane_worktree, host_cli, evidence, push, open_pull_request))
    if done is not None:
        context.found["pull request"] = done.found.get("pull request", "")
    return result


def parent_pull_request(context: Context) -> StepResult:
    """Team mode in a workspace: push the parent's `feat/<topic>` and open or reuse its pull request with the
    `team.host` command. Its text names the plan and the beads, never a `Tracks:` line, so the parent's pull request
    never counts as the delivery of a track."""
    tracks = _deliverable(context)
    plans = sorted({plan for _, _, plan, _ in tracks})
    text = "\n".join([*(f"Plan: {plan}" for plan in plans[:1]), f"Beads: {', '.join(bead for _, bead, _, _ in tracks)}",
                      ""])
    parent = replace(context, lane="", lane_branch="", lane_repository="", title=_team_title(
        replace(context, lane="")), body_file=None, found={"body": text})
    result, done = _run_in(parent, "parent pull request", (host_cli, evidence, push, open_pull_request))
    if done is not None:
        context.found["parent pull request"] = done.found.get("pull request", "")
    return result


def lane_merged(context: Context) -> StepResult:
    """`merged` without the checkout of the base: a lane of the parent keeps the parent on its `feat/<topic>`."""
    return _prove_merge(context)[0]


def lane_close(context: Context) -> StepResult:
    """Team mode in a workspace: prove the merge of the lane branch in the lane's repository, then its cleanup. A
    child's main checkout switches to its default branch as `merged` does; the parent's stays where it is."""
    proof = lane_merged if not context.lane_repository else merged
    result, done = _run_in(_lane_context(context), "lane close", (proof, cleanup))
    if done is not None:
        context.found.update({key: done.found[key] for key in ("merge commit", "evidence")})
    return result


def beads_sync(context: Context) -> StepResult:
    """Team mode with `team.beads_sync`: `gin team sync`, a pull then a push of the shared Beads data."""
    if not context.team.beads_remote:
        return StepResult("team sync", "skipped", "team.beads_sync.remote is not set")
    try:
        team_beads.sync(context.worktree)
    except team_beads.SyncConflict as error:
        return StepResult("team sync", "failed", "gin team sync found a conflict", cause=str(error),
                          next="resolve the conflict, then run gin team sync")
    except TeamError as error:
        return StepResult("team sync", "failed", "gin team sync failed", cause=str(error), next="run gin team sync")
    return StepResult("team sync", "ok", "synced the shared beads")


def ship_policy(context: Context) -> StepResult:
    """`merge` and `discard` under a `team.approvals.ship` policy: refused, because the pull request carries the
    approval."""
    return StepResult("ship policy", "failed", f"{context.subcommand} is not offered",
                      cause="team.approvals.ship has a policy, so the change ships through an approved pull request",
                      next="choose the pr or keep option")


CHECK_STEPS: tuple[Step, ...] = (gate, hooks, review_waivers, acceptance, prep, ledger, sdd, qa, parity, lane_plan,
                                 branch_review, pending, pull_request, options)
# A merge runs the checks first, so it never acts on a stale check; `options` is for `check` only. `gate` always
# runs: open tracks stop a merge even when the base already holds the feature branch.
MERGE_STEPS: tuple[Step, ...] = (clean_tree, branch, gate, *map(before_merge, (
    *(step for step in CHECK_STEPS if step not in (gate, options)), integrate, archive, ledger_cleanup, evidence,
    base, merge)), cleanup, close_out)
PR_STEPS: tuple[Step, ...] = (clean_tree, pr_branch, gate, *(step for step in CHECK_STEPS
                                                             if step not in (gate, options)),
                              integrate, archive, host_cli, evidence, push, open_pull_request, handoff)
# `gate` runs first, so open tracks stop `close` before anything changes; `merged` then proves the merge.
CLOSE_STEPS: tuple[Step, ...] = (clean_tree, close_branch, gate, merged, cleanup, close_out)
TEAM_CLOSE_STEPS: tuple[Step, ...] = (*CLOSE_STEPS, beads_sync)
# Team mode in a workspace runs in the parent: the lane's steps run in the lane's repository, then the parent's.
TEAM_WORKSPACE_PR_STEPS: tuple[Step, ...] = (clean_tree, workspace_branch, gate, *(
    step for step in CHECK_STEPS if step not in (gate, options)), lane_pull_request, archive, parent_pull_request,
                                             handoff)
TEAM_WORKSPACE_CLOSE_STEPS: tuple[Step, ...] = (clean_tree, workspace_branch, gate, lane_close, close_out, beads_sync)
# A workspace merges and opens a pull request in each child repository before the parent's own steps.
WORKSPACE_MERGE_STEPS: tuple[Step, ...] = (*MERGE_STEPS[:MERGE_STEPS.index(gate) + 1], *map(before_merge, (
    *(step for step in CHECK_STEPS if step not in (gate, options)), repositories, integrate, archive, ledger_cleanup,
    evidence, base, merge)), cleanup, close_out)
WORKSPACE_PR_STEPS: tuple[Step, ...] = (*PR_STEPS[:PR_STEPS.index(integrate)], pull_requests,
                                        *PR_STEPS[PR_STEPS.index(integrate):])
# Every merge is proved before anything changes, then each child is cleaned up before the parent.
WORKSPACE_CLOSE_STEPS: tuple[Step, ...] = (clean_tree, close_branch, gate, repositories_merged, merged,
                                           repositories_cleanup, cleanup, close_out)
DISCARD_STEPS: tuple[Step, ...] = (discard_branch, clean_main_checkout, discard)
CONFIRMED_DISCARD_STEPS: tuple[Step, ...] = (discard_branch, clean_main_checkout, reset, remove)
SUBCOMMANDS: dict[str, tuple[Step, ...]] = {"check": CHECK_STEPS, "merge": MERGE_STEPS, "pr": PR_STEPS,
                                            "keep": (keep,), "discard": DISCARD_STEPS, "close": CLOSE_STEPS}
# Steps that change nothing.
CHECK_NAMES = frozenset(("gate", "hooks", "review waivers", "acceptance", "prep", "ledger", "sdd", "qa", "parity",
                         "lane plan", "branch review", "pending", "pull request", "options", "clean tree", "branch",
                         "keep", "discard", "host", "handoff", "ship policy", "repositories merged", "lane"))


def applied(results: Sequence[StepResult], parts: bool = False) -> list[str]:
    """Names of the steps that changed something, or found it already done; a check step changes nothing. A failed
    step that applied some parts first, such as the repositories merged, is listed too; with `parts`, as the text
    `done:` line shows it, with those parts."""
    return [f"{result.name} ({', '.join(result.applied)})" if parts and result.status == "failed" else result.name
            for result in results if result.status in ("ok", "warn") and (
                result.name not in CHECK_NAMES or result.detail.startswith("created "))
            or result.status == "failed" and result.applied]


def run_steps(context: Context, steps: Sequence[Step], emit: Callable[[StepResult], None]
              ) -> tuple[list[StepResult], int]:
    results: list[StepResult] = []
    for step in steps:
        result = step(context)
        results.append(result)
        emit(result)
        if result.status == "failed":
            return results, 1
    return results, 0


def _text_emitter() -> Callable[[StepResult], None]:
    seen: list[StepResult] = []

    def emit(result: StepResult) -> None:
        seen.append(result)
        first, *rest = result.detail.splitlines() or [""]
        print(f"{result.status} {result.name}" + (f": {first}" if first else ""))
        for line in rest:
            print(f"  {line}")
        if result.status == "failed":
            print(f"cause: {result.cause}")
            print(f"done: {', '.join(applied(seen, parts=True)) or 'none'}")
            print(f"next: {result.next}")
        elif result.next:
            print(f"  next: {result.next}")
        sys.stdout.flush()

    return emit


def _check_pull_request_input(context: Context) -> None:
    """`pr`: `--branch` is a branch name, `--title` is not blank, and `--body-file` is a file."""
    if context.new_branch is not None:
        named = _git(context.worktree, "check-ref-format", "--branch", context.new_branch)
        if named.returncode or named.stdout.strip() != context.new_branch:
            raise ShipError("--branch is not a branch name", "pass a name such as feat/<topic>")
    if context.title is not None and not context.title.strip():
        raise ShipError("--title is empty", "pass the title of the pull request")
    if context.body_file is not None and not Path(context.body_file).is_file():
        raise ShipError(f"--body-file {context.body_file} is not a file", "pass the path of the text file")
    if context.body_file is not None:
        try:
            context.found["body"] = Path(context.body_file).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise ShipError(f"--body-file {context.body_file} is not readable UTF-8 text: {error}",
                            "pass a UTF-8 text file") from error


def _check_repository_evidence(context: Context) -> None:
    """Workspace `close`: each `--evidence` is `<repo>:<commit>` for a repository of the plan, or `parent:<commit>`,
    once per repository, with a hash that resolves in that repository."""
    seen: set[str] = set()
    for value in context.repository_evidence:
        path, _, commit = value.partition(":")
        if path not in (*context.repositories, "parent") or path in seen or "://" in commit:
            raise ShipError(f"--evidence {value}: in a workspace each value is <repo>:<merge commit> for one of "
                            f"{', '.join(context.repositories) or 'no repository'}, or parent:<merge commit>, once",
                            "pass one --evidence per repository, or none to look up each merged pull request")
        seen.add(path)
        _check_evidence(replace(context, evidence=commit) if path == "parent" else
                        replace(_child(context, path), evidence=commit))


def _check_evidence(context: Context) -> None:
    """`close`: `--evidence` is a commit hash that resolves, or a pull request URL of this repository's host."""
    text = context.evidence
    if text is None:
        return
    if "://" not in text:
        if not _resolved_commit(context, text):
            raise ShipError("--evidence is neither a commit hash that resolves nor a pull request URL",
                            "git fetch the base, then pass the merge commit hash or the pull request URL")
        return
    origin = _git(context.worktree, "remote", "get-url", "origin")
    if origin.returncode:
        raise ShipError("--evidence names a pull request, and there is no origin remote to compare it with",
                        "pass the merge commit hash instead")
    spec = adapter(_host(context))
    if spec.repo_id(text, pr=True) != spec.repo_id(origin.stdout.strip()):
        raise ShipError("--evidence is not a pull request of this repository's host",
                        "pass the URL of the pull request that merged this work, or the merge commit hash")


def _check_policy_evidence(context: Context) -> None:
    """`close` of a standalone bead under a `team.approvals.ship` policy: `record shipped` needs the pull request URL."""
    if context.evidence is not None and "://" not in context.evidence and context.standalone \
            and context.team is not None and has_policy("ship", context.team):
        raise ShipError("with a team.approvals.ship policy, shipped is recorded with the pull request URL",
                        "pass --evidence <pr-url>, or no --evidence")


def _workspace_refusal(context: Context, subcommand: str) -> ShipError | None:
    """What the spec does not define in a workspace, with the commands that do it by hand: `discard`, and in team mode
    `merge` and a ship without a lane."""
    feature = _feature(context)
    if context.team is None:
        return ShipError("gin ship discard does not handle a workspace", (
            f"for each track: gin worktree cleanup --repository <repo> <track-id> from {context.main_root}; in each "
            f"repository: git -C <repo> checkout <default branch>, then git -C <repo> branch -D {feature}; then git "
            f"checkout {context.base} and git branch -D {feature} here")) if subcommand == "discard" else None
    if subcommand in ("pr", "close") and not context.lane:
        return ShipError(f"gin ship {subcommand} in team mode in a workspace ships one lane, and "
                         f"{context.epic or 'the workflow'} has no lane",
                         "gin team claim <bead> to work in a lane, then gin ship pr --lane <name>")
    if subcommand == "merge":
        return ShipError("gin ship merge does not handle team mode in a workspace: each lane and the parent's "
                         "feat/<topic> merge through pull requests", "gin ship pr --lane <name>")
    if subcommand == "discard":
        return ShipError("gin ship discard does not handle team mode in a workspace", (
            "in the lane worktree: git reset --hard HEAD and git clean -fd; then gin worktree cleanup --repository "
            "<repo> <epic>-<lane> from the parent"))
    return None


def refuse(context: Context, subcommand: str) -> None:
    """What `merge`, `pr`, `discard`, or `close` cannot run, refused with exit 2 before any step changes anything:
    the workspace cases the spec does not define (`_workspace_refusal`), a standalone bead without an actor, and
    invalid `pr` or `close` input."""
    if subcommand not in ("merge", "pr", "discard", "close"):
        return
    if context.space is not None and (refusal := _workspace_refusal(context, subcommand)) is not None:
        raise refusal
    if subcommand in ("merge", "close") and context.standalone and not context.actor:
        raise ShipError("recording shipped for a standalone bead needs an actor, and git config user.email is empty",
                        "pass --actor <id>")
    if subcommand == "pr":
        _check_pull_request_input(context)
    elif subcommand == "close" and context.repositories:
        _check_repository_evidence(context)
    elif subcommand == "close":
        _check_evidence(_lane_context(context) if context.lane and context.space is not None else context)
        _check_policy_evidence(context)


def steps_for(context: Context, subcommand: str, confirmed: bool) -> tuple[Step, ...]:
    """The steps of the subcommand in the context's mode."""
    if subcommand in ("merge", "discard") and context.team is not None and has_policy("ship", context.team):
        return (ship_policy,)
    if subcommand == "check" and _standalone_elsewhere(context) is not None:
        return (check_branch, *CHECK_STEPS)
    if confirmed:
        return CONFIRMED_DISCARD_STEPS
    if context.repositories and subcommand in ("merge", "pr", "close"):
        return {"merge": WORKSPACE_MERGE_STEPS, "pr": WORKSPACE_PR_STEPS, "close": WORKSPACE_CLOSE_STEPS}[subcommand]
    if context.team is not None and context.space is not None and subcommand in ("pr", "close"):
        return TEAM_WORKSPACE_PR_STEPS if subcommand == "pr" else TEAM_WORKSPACE_CLOSE_STEPS
    if context.team is not None and subcommand == "close":
        return TEAM_CLOSE_STEPS
    return SUBCOMMANDS[subcommand]


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--workflow-id", default="default-workflow")
    common.add_argument("--base", help="the branch to integrate into; default: the plan's, else main or master")
    common.add_argument("--lane", help="team mode: the lane to deliver")
    common.add_argument("--format", choices=("text", "json"), default="text")
    common.add_argument("--repository", type=Path, default=None)
    parser = argparse.ArgumentParser(prog="gin ship")
    commands = parser.add_subparsers(dest="subcommand", required=True)
    commands.add_parser("batch", add_help=False, help="list, check, or merge several finished workflows")
    commands.add_parser("check", parents=[common], help="run every ship check; writes nothing")
    merging = commands.add_parser("merge", parents=[common],
                                  help="integrate, merge into the base locally, clean up, and close out")
    merging.add_argument("--actor", help="who records shipped for a standalone bead; default: git config user.email")
    pushing = commands.add_parser("pr", parents=[common], help="integrate, push, and open a pull request")
    pushing.add_argument("--branch", help="the name a detached HEAD is pushed as")
    pushing.add_argument("--title", help="the pull request title; with --body-file it replaces --fill")
    pushing.add_argument("--body-file", help="a text file with the pull request description")
    commands.add_parser("keep", parents=[common], help="print the branch and the worktree; changes nothing")
    discarding = commands.add_parser("discard", parents=[common], help="list what discard deletes")
    discarding.add_argument("--confirm", choices=("discard",), help="delete it: the branch, worktrees, and changes")
    closing = commands.add_parser("close", parents=[common], help="clean up and close out after a merge on the host")
    closing.add_argument("--actor", help="who records shipped for a standalone bead; default: git config user.email")
    closing.add_argument("--evidence", action="append",
                         help="the merge commit hash, or the URL of the merged pull request; in a workspace "
                              "<repo>:<commit> per repository and parent:<commit>")
    return parser


def main(argv: Sequence[str]) -> int:
    if list(argv)[:1] == ["batch"]:
        from . import ship_batch  # imports ship

        return ship_batch.main(list(argv)[1:])
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    as_json = args.format == "json"
    results: list[StepResult] = []
    try:
        context = resolve_context(Path(args.repository) if args.repository is not None else Path.cwd(), args)
        refuse(context, args.subcommand)
        steps = steps_for(context, args.subcommand, bool(getattr(args, "confirm", None)))
        results, code = run_steps(context, steps, results.append if as_json else _text_emitter())
    except (ShipError, ConfigValidationError, specs.SpecsError, OSError) as error:
        cause, next_step = (error.cause, error.next) if isinstance(error, ShipError) else (str(error), "")
        if as_json:
            print(json.dumps({"status": "error", "subcommand": args.subcommand, "cause": cause, "next": next_step,
                              "steps": [_step_json(result) for result in results]}, indent=2, sort_keys=True))
        else:
            print(f"error: {cause}", file=sys.stderr)
            if next_step:
                print(f"next: {next_step}", file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps({
            "status": "failed" if code else "ok", "subcommand": args.subcommand,
            "context": {"workflow_id": context.workflow_id, "epic": context.epic, "branch": context.branch,
                        "base": context.base, "worktree": str(context.worktree), "modes": modes(context)},
            "steps": [_step_json(result) for result in results], "done": applied(results),
            "options": options_for(context) if any(result.name == "options" for result in results) else [],
        }, indent=2, sort_keys=True))
    return code
