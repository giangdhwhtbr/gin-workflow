"""`gin orchestrate`: an approved plan becomes the epic, its track beads and their dependencies, the assignment
manifest, the track worktrees, and the `orchestration_ready` gate, in one call.

Phase 1 reads and checks, collects every finding, and writes nothing. Phase 2 creates what is missing; each step reads
what exists first, so a run that failed halfway resumes. Phase 3 records the gate. Exit 0 done (or `--check` found
nothing), 1 findings or a failed step, 2 usage, configuration, an unknown team member, an unavailable tracker, or a
shipped workflow.

In team mode the track beads carry `track:<N>` and their owner, a dependency on another lane goes through an
`external:` bead, a declared lane without tracks gets a lane bead, and no worktree is made. Without
`team.beads_sync` a run creates only the beads of the member who runs it. A lane plan run plans one lane, closes
its lane bead, and records no gate.

In a workspace a track's `Repo:` names its child repository. Outside team mode each child track gets a worktree
from the child's `feat/<topic>`; in team mode the parent's `feat/<topic>` is pushed. With the SDD layout the plan is
the change's `04-plan.md`, the epic is reused, and the track beads get `--spec-id` and `req:` labels."""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import dataclass
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable, Mapping, Sequence

from . import epic_kind, task_markdown, tasks, workspace, worktrees
from .assignments import _SAFE_WORKFLOW_ID, validate_plan_assignments
from .catalog import catalog_for, tier_of
from .checkout import main_checkout
from .configuration import ConfigValidationError, resolve_effective_config
from .events import EventPersistenceError, WorkflowEvent, WorkflowEventStore
from .executables import tool
from .lifecycle_cli import _record_refusal, _recorded_epic, record_gate, state_payload
from .locking import file_lock
from .models import EffectiveConfig
from .plan_reader import PlanDoc, TrackSpec, read_plan
from .prep import tracks_of
from .project import project_settings
from .project_detect import detect_project
from .routes import resolve
from .specs import (CHANGE_FILES, SpecsError, design_doc, find_change, line_value, render, sdd_config, shown,
                    template_text)
from .team import (_LANE_HEADING, _LANES_HEADING, _fence_line, Lane, TeamConfig, TeamError, check_lane_plan, check_plan,
                   check_plan_repos, current_member, git_email, lead_plan, plan_lane, plan_lanes, require_member,
                   team_for_repo)
from .team_pending import lane_bead, topic_of, track_lane

DEFAULT_WORKFLOW = "default-workflow"
NO_WORKTREES = "worktrees skipped: needs the approval recorded in the bead notes"
_SPEC_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-(.+)-design\.md")
_HEADING = re.compile(r"^# (.+)$", re.MULTILINE)
_POINTS = re.compile(r"(\d+)\s*(?:\((.*)\))?$")
_LEADING_COMMENT = re.compile(r"\A\s*<!--.*?-->\s*\n", re.DOTALL)
_SCOPE = re.compile(r"^-\s*(?:\*\*)?Scope(?:\*\*)?:(?:\*\*)?\s*(.*?)\s*$")
_QA_TIMEOUT = 60  # seconds, as for the `bd` call of `_tracker`


class OrchestrateError(Exception):
    """A run that stops: `code` 2 for usage, configuration, or an unavailable tracker, 1 for a failed step."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def _tracker(root: Path, argv: Sequence[str]) -> Any:
    """Run one `gin task` command as `tasks.main` does, on Beads with the team actor environment, and return its JSON
    result. Raises OrchestrateError: code 2 when the tracker is unavailable, 1 when the command fails. A markdown
    store that does not exist yet reads as empty and is not created."""
    try:
        name = tasks.backend(root)
    except ConfigValidationError as error:
        raise OrchestrateError(f"tracker unavailable: {error}", 2) from error
    if name == "markdown":
        if argv[0] in ("list", "show") and not task_markdown.tasks_root(root).is_dir():
            # a read creates the store's .gitignore and lock file, so a store never written to is read as empty
            if argv[0] == "show":
                raise OrchestrateError(f"gin task show failed: no such task: {argv[1]}")
            return []
        try:
            return task_markdown._run(root, argv)[1]
        except (argparse.ArgumentError, task_markdown.TaskFileError) as error:
            raise OrchestrateError(f"gin task {argv[0]} failed: {error}") from error
    executable = tool("bd", root)
    if executable is None:
        raise OrchestrateError("tracker unavailable: bd is not installed", 2)
    try:
        done = subprocess.run([executable, *argv, "--json"], cwd=root, env=tasks._bd_env(root, argv), text=True,
                              capture_output=True, check=False, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        raise OrchestrateError(f"tracker unavailable: bd {argv[0]}: {error}", 2) from error
    if done.returncode != 0:
        first = next((line.strip() for line in (done.stderr or done.stdout).splitlines() if line.strip()), "")
        raise OrchestrateError(f"bd {argv[0]} failed: {first or f'exit {done.returncode}'}")
    try:
        return json.JSONDecoder().raw_decode(done.stdout.lstrip())[0]
    except json.JSONDecodeError as error:
        raise OrchestrateError(f"bd {argv[0]} printed no JSON") from error


@dataclass(frozen=True)
class _Checked:
    """What phase 1 read and phases 2 and 3 act on."""

    plan: PlanDoc
    plan_path: str          # as the beads' `Plan:` line names it
    spec_text: str
    topic: str
    config: EffectiveConfig
    harness: str
    worktrees: Mapping[int, str]             # each track that gets a worktree, with its workspace child ("" parent)
    team: TeamConfig | None
    member: str                              # the member's email in team mode, else ""
    lane: Lane | None                        # a lane plan's lane, as the lead plan declares it
    unplanned: tuple[tuple[Lane, str], ...]  # team mode: each declared lane without tracks, with its Scope
    space: workspace.Workspace | None
    spec_id: str                             # the SDD change folder name, else ""


def _events(root: Path) -> list[WorkflowEvent]:
    """The event log, read without creating the runtime directory."""
    store = WorkflowEventStore(main_checkout(root) / ".agent-workflow/runtime/events.jsonl")
    try:
        return store.read_all() if store.path.is_file() else []
    except (EventPersistenceError, OSError, ValueError) as error:
        raise OrchestrateError(f"event log unreadable: {error}", 2) from error


def _find_epic(root: Path, spec_text: str, events: Sequence[WorkflowEvent], workflow_id: str) -> str:
    """The spec's `Epic:` bead, else the epic of the workflow's `orchestration.ready` event, else the epic labelled
    `workflow:<id>`; "" when there is none yet."""
    named = line_value(spec_text, "Epic") or _recorded_epic(events, workflow_id)
    if named:
        return named
    rows = _tracker(root, ["list", "--label", f"workflow:{workflow_id}", "--type", "epic", "--all", "--limit", "0"])
    return str(rows[0]["id"]) if rows else ""


def _children(root: Path, epic: str) -> list[Mapping[str, Any]]:
    return list(_tracker(root, ["list", "--parent", epic, "--all", "--limit", "0"])) if epic else []


def _match(children: Sequence[Mapping[str, Any]], plan_path: str,
           tracks: Sequence[TrackSpec]) -> tuple[dict[int, Mapping[str, Any]], list[str]]:
    """The child bead of each plan track, keyed by the `Plan: <plan path>, Track <N>` line of its description, and a
    warning for each child whose title differs from the plan or that names a track the plan no longer has."""
    titles = {track.number: track.title for track in tracks}
    matched: dict[int, Mapping[str, Any]] = {}
    warnings: list[str] = []
    for child in children:
        found = track_lane(str(child.get("description") or ""))
        if found is None or found[0] != plan_path or found[1] in matched:
            continue
        number = found[1]
        if number not in titles:
            warnings.append(f"{child['id']}: names Track {number}, which the plan no longer has")
            continue
        matched[number] = child
        if child.get("title") not in (titles[number], f"Track {number}: {titles[number]}"):  # 3.5.x prefixed the title
            warnings.append(f"Track {number}: {child['id']} is titled '{child.get('title')}'; "
                            f"the plan says '{titles[number]}'")
    return matched, warnings


def _git(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=cwd, text=True, capture_output=True, check=False)


def _worktree_branch(path: Path) -> str | None:
    """The branch checked out at `path` when `path` is the top of a git worktree, else None."""
    top = _git(path, "rev-parse", "--show-toplevel")
    if top.returncode or Path(top.stdout.strip()).resolve() != path.resolve():
        return None
    return _git(path, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def _route(track: TrackSpec, task_id: str, repo: str = "") -> dict[str, Any]:
    return {"task_id": task_id, "provider_role": track.provider_role, "model": track.model, "effort": track.effort,
            **({"repo": repo} if repo else {})}


def _child(space: workspace.Workspace | None, track: TrackSpec) -> str:
    """The workspace child the track's `Repo:` names; "" for a parent track (`Repo: .` or none) or outside a
    workspace."""
    return track.base.repo if space is not None else ""


def _checkout(root: Path, space: workspace.Workspace | None, child: str) -> Path:
    """The repository of a track: the clone of its workspace child, else `root`."""
    return space.checkout(space.repo(child)) if child else root


def _route_findings(tracks: Sequence[TrackSpec], config: EffectiveConfig, harness: str) -> list[str]:
    """`validate_plan_assignments` for each track, plus a missing effort when the catalog lists efforts."""
    try:
        efforts = catalog_for(config.to_dict(), harness).efforts
    except KeyError:
        efforts = ()
    found: list[str] = []
    for track in tracks:
        for message in validate_plan_assignments([_route(track, str(track.number))], config, harness):
            found.append(f"Track {track.number}: {message.removeprefix(f'track {track.number}: ')}")
        if track.effort is None and efforts:
            found.append(f"Track {track.number}: no Effort line; the catalog lists {', '.join(efforts)}")
    return found


def _steps_warnings(tracks: Sequence[TrackSpec], config: EffectiveConfig, harness: str) -> list[str]:
    """One warning per track on the weakest model of the catalog that has no Steps block."""
    try:
        catalog = catalog_for(config.to_dict(), harness)
    except KeyError:
        return []
    return [f"Track {track.number}: Model {track.model} is the weakest of the catalog and the track has no Steps "
            "block; add exact steps or raise the model"
            for track in tracks
            if not track.steps and track.model in catalog.models and tier_of(catalog, track.model) == "low"]


def _plan_findings(path: Path, plan_path: str, lanes: bool) -> tuple[PlanDoc, list[str]]:
    """The plan as `read_plan` reads it, and the findings of a missing, unreadable, or empty plan. With `lanes`
    (team mode) a declared lane is enough."""
    if not path.is_file():
        return PlanDoc((), (), "", ()), [f"Plan: {plan_path} not found"]
    try:
        doc = read_plan(path)
    except (OSError, UnicodeDecodeError) as error:
        return PlanDoc((), (), "", ()), [f"Plan: cannot read {plan_path}: {error}"]
    empty = not doc.tracks and not (lanes and doc.lanes)
    return doc, ([f"Plan: {plan_path} has no ### Track <N>: section"] if empty else []) + list(doc.diagnostics)


def _spec_findings(root: Path, cfg: Mapping[str, Any], workflow_id: str,
                   topic_from_name: bool) -> tuple[Path | None, str, str, list[str]]:
    """The workflow's spec (the change's design file with the SDD layout), its text, the `<topic>` of its file
    name, and the findings of a missing spec or, when the topic comes from its name, a misnamed one."""
    try:
        spec = design_doc(root, cfg, workflow_id)
    except SpecsError as error:
        return None, "", "", [f"Spec: {error}"]
    if spec is None and cfg["layout"] == "sdd":
        return None, "", "", [f"Spec: no change folder of {workflow_id} under {cfg['changes']} holds "
                              f"{CHANGE_FILES['design']}"]
    if spec is None:
        return None, "", "", [f"Spec: no spec in .planning/specs names Epic: {workflow_id} or Workflow: {workflow_id}"]
    name = _SPEC_NAME.fullmatch(spec.name)
    text = spec.read_text(encoding="utf-8", errors="replace")
    return spec, text, name.group(1) if name else "", [] if name or not topic_from_name else [
        f"Spec: {shown(root, spec)} is not named <date>-<topic>-design.md"]


def _member(root: Path, team: TeamConfig, actor: str | None) -> str:
    """The email of the member behind git user.email. An unknown member, or an `--actor` that is someone else,
    raises OrchestrateError with exit 2."""
    if current_member(root, team) is None:
        raise OrchestrateError(f"git user.email {git_email(root) or '<unset>'} is not in team.members; "
                               "run /gin:team-setup", 2)
    try:
        return require_member(root, team, actor).email
    except TeamError as error:
        raise OrchestrateError(str(error), 2) from error


def _declared_lane(path: Path) -> Lane | None:
    """The lead plan's declaration of a lane plan's lane; None for any other plan, or a lane the lead plan does not
    declare (a finding of `check_lane_plan`)."""
    found = plan_lane(path)
    if found is None or not Path(found[0]).is_file():
        return None
    return next((lane for lane in plan_lanes(Path(found[0])) if lane.name == found[1]), None)


def _lane_scopes(text: str) -> dict[str, str]:
    """The `Scope:` line of each `### Lane <name>` under `## Lanes`, which `plan_lanes` does not read; fenced code
    is skipped as `plan_lanes` skips it."""
    scopes: dict[str, str] = {}
    name, inside, fences = None, False, []
    for line in text.splitlines():
        if _fence_line(fences, line):
            continue
        if line.startswith("## "):
            name, inside = None, line.strip() == _LANES_HEADING
        elif inside and line.startswith("### "):
            heading = _LANE_HEADING.match(line)
            name = heading.group(1) if heading else None
        elif name and (found := _SCOPE.match(line.strip())):
            scopes.setdefault(name, found.group(1))
    return scopes


def _unplanned(path: Path, doc: PlanDoc) -> tuple[tuple[Lane, str], ...]:
    """Each lane the plan declares and no track of it names, with its Scope ("" without one)."""
    planned = {track.base.lane for track in doc.tracks}
    scopes = _lane_scopes(path.read_text(encoding="utf-8"))
    return tuple((lane, scopes.get(lane.name, "")) for lane in doc.lanes if lane.name not in planned)


def _epic_findings(root: Path, spec: Path, spec_text: str, events: Sequence[WorkflowEvent], workflow_id: str,
                   reuse: bool) -> tuple[str, list[str]]:
    """The epic that exists for the workflow ("" when phase 2 creates it), and the findings that stop either: an
    `Epic:` bead that cannot be read, a spec that cannot name and label a new epic, or, with `reuse` (the SDD
    layout), a spec without an `Epic:` line."""
    named = line_value(spec_text, "Epic")
    if not named and reuse:
        return "", [f"Spec: {shown(root, spec)} has no Epic: line; the SDD layout reuses the epic"]
    if named:
        try:
            _tracker(root, ["show", named])
        except OrchestrateError as error:
            if error.code == 2:
                raise
            return "", [f"Spec: epic {named} cannot be read: {error}"]
        return named, []
    epic = _find_epic(root, spec_text, events, workflow_id)
    findings = [] if epic or _HEADING.search(spec_text) else [
        f"Spec: {shown(root, spec)} has no '# <title>' heading to name the epic"]
    if not epic and (problem := epic_kind.invalid(epic_kind.spec_kind(spec_text))):
        findings.append(f"Spec: {problem}")
    return epic, findings


def _branch_exists(root: Path, branch: str) -> bool:
    return _git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def _wrong_worktree(root: Path, number: int, target: Path, branch: str) -> str | None:
    """The finding for a worktree path that holds something other than the track's branch, else None."""
    found = _worktree_branch(target)
    return None if found == branch else (
        f"Track {number}: {shown(root, target)} is {f'on {found}' if found else 'not a worktree'}, not {branch}")


def _worktree_findings(root: Path, space: workspace.Workspace | None, topic: str, tracks: Sequence[TrackSpec],
                       matched: Mapping[int, Mapping[str, Any]], due: Mapping[int, str]) -> list[str]:
    """For the tracks `due` a worktree: a missing base branch `feat/<topic>` of the parent, which phase 2 does not
    create; for each track, a worktree path that holds another branch, or a track branch that exists in its
    repository where `worktrees.create` would make it. A child that is not cloned is a finding of its own."""
    base = f"feat/{topic}"
    findings = []
    if "" in due.values() and not _branch_exists(root, base):
        findings.append(f"Worktrees: base branch {base} does not exist; create it with git branch {base}")
    for track in (track for track in tracks if track.number in due):
        child = due[track.number]
        repo = _checkout(root, space, child)
        if child and not space.present(space.repo(child)):
            continue
        branch, where = f"{base}-t{track.number}", f" in {child}" if child else ""
        if track.number not in matched:
            if _branch_exists(repo, branch):
                findings.append(f"Track {track.number}: branch {branch} exists{where}, but the track has no bead "
                                "yet; rename or delete the branch")
            continue
        bead = str(matched[track.number]["id"])
        try:
            target = worktrees._target(root, bead)
        except (ValueError, RuntimeError) as error:
            raise OrchestrateError(f"Track {track.number}: no worktree path for {bead}: {error}", 2) from error
        if target.exists():
            findings += [problem] if (problem := _wrong_worktree(root, track.number, target, branch)) else []
        elif _branch_exists(repo, branch):
            option = f"--repository {child} " if child else ""
            findings.append(f"Track {track.number}: branch {branch} exists without its worktree; check it out with "
                            f"gin worktree checkout {option}{bead} {branch}")
    return findings


def _workspace_findings(space: workspace.Workspace, path: Path, tracks: Sequence[TrackSpec],
                        team: bool) -> list[str]:
    """`check_plan_repos` for the plan, and each track whose `Repo:`, or outside team mode whose `Reads:`
    repository, is not cloned."""
    findings = check_plan_repos(space, path)
    for track in tracks:
        for item in (track.base.repo, *(() if team else track.base.reads)):
            entry = space.repo(item) if item else None
            if entry is not None and entry.shape != "beads" and not space.present(entry):
                findings.append(f"Track {track.number}: {item} is not cloned; run gin workspace clone {item}")
    return findings


def _sdd_findings(root: Path, cfg: Mapping[str, Any], workflow_id: str, path: Path, plan_path: str,
                  team: bool) -> tuple[str, list[str]]:
    """The change folder name, which is each track bead's `--spec-id`, and the finding of a plan that is not the
    change's `04-plan.md`; in team mode a lane plan's lead plan is compared instead. A change that cannot be found
    is a finding of the spec."""
    try:
        change = find_change(root, cfg, workflow_id)
    except SpecsError:
        return "", []
    expected = change / CHANGE_FILES["plan"]
    if (Path(lead_plan(path)) if team else path).resolve() != expected.resolve():
        return change.name, [f"Plan: the SDD layout reads {shown(root, expected)}, not {plan_path}"]
    return change.name, []


def _case_work(root: Path, executable: str, epic: str) -> dict[str, list[str]] | str:
    """The REQ-IDs of `gin-qa cases plan --change <epic>` by state (`missing`, `stale`, `obsolete`), or the cause
    of a gin-qa that failed: it cannot start, timed out, exited non-zero, or printed unreadable output."""
    try:
        done = subprocess.run([executable, "cases", "plan", "--change", epic, "--format", "json"], cwd=root,
                              stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                              capture_output=True, check=False, timeout=_QA_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as error:
        return str(error)
    if done.returncode != 0:
        first = next((line.strip() for line in (done.stderr or done.stdout).splitlines() if line.strip()), "")
        return first or f"exit {done.returncode}"
    try:
        found = json.loads(done.stdout)
        return {state: [str(row["req"]) for row in found[state]] for state in ("missing", "stale", "obsolete")}
    except (ValueError, TypeError, KeyError):
        return "it printed no readable JSON"


def _qa_findings(root: Path, epic: str, tracks: Sequence[TrackSpec]) -> tuple[list[str], list[str]]:
    """One line per REQ-ID that `gin-qa cases plan` lists and no track with `Provider role: qa` names, in gin-qa's
    order with its states, and the warning of a gin-qa that failed. Both are empty without gin-qa on PATH."""
    executable = tool("gin-qa", root)
    if executable is None:
        return [], []
    found = _case_work(root, executable, epic)
    if isinstance(found, str):
        return [], [f"QA: gin-qa cases plan failed: {found}; the case check was skipped"]
    owned = {req for track in tracks if track.provider_role == "qa" for req in track.requirements}
    states: dict[str, list[str]] = {}
    for state, reqs in found.items():
        for req in reqs:
            if req not in owned and state not in states.setdefault(req, []):
                states[req].append(state)
    return [f"QA: {req} has {', '.join(listed)} test cases and no qa track; name it on the Requirements: line of a track "
            "with Provider role: qa" for req, listed in states.items()], []


def _check(root: Path, plan: Path, workflow_id: str, no_worktrees: bool, team: TeamConfig | None,
           member: str, check: bool = False) -> tuple[_Checked, list[str], list[str]]:
    """Phase 1: what the later phases act on, every finding, and the warnings. Writes nothing. A shipped workflow,
    a configuration that cannot be read, and an unavailable tracker raise OrchestrateError."""
    events = _events(root)
    refusal = _record_refusal(root, events, argparse.Namespace(gate="orchestration-ready", workflow_id=workflow_id))
    if refusal is not None:
        raise OrchestrateError(refusal[0]["message"], refusal[1])
    config = resolve_effective_config(root, write=False).config
    harness = config.harness or detect_project(root).get("harness")
    if not harness:
        raise OrchestrateError("main harness unknown; run gin setup configure --harness <harness> --approve", 2)

    path = plan if plan.is_absolute() else root / plan
    plan_path = shown(root, path)
    findings: list[str] = []
    gate = state_payload(root, workflow_id, bind=False, warnings=False)[0]["gates"]["plan_approved"]
    # `--check` runs before approval (the plan stage), so an unmet gate is not a finding there
    if not check and gate != "satisfied" and not gate.startswith("waived"):
        record = (f"--evidence <plan-pr-url> --workflow-id {workflow_id}" if team is not None
                  else f"--evidence {plan_path} --workflow-id {workflow_id} --actor <id>")
        findings.append(f"Plan: plan_approved is {gate}; record it with gin record plan-approved {record}")
    doc, found = _plan_findings(path, plan_path, lanes=team is not None)
    findings += found + _route_findings(doc.tracks, config, harness)
    space = workspace.locate(root).workspace
    if space is not None and doc.tracks:
        findings += _workspace_findings(space, path, doc.tracks, team is not None)
    cfg = sdd_config(config.to_dict())
    sdd = cfg["layout"] == "sdd"
    spec_id, found = _sdd_findings(root, cfg, workflow_id, path, plan_path, team is not None) if sdd else ("", [])
    findings += found
    lane, unplanned = None, ()
    if team is not None and (doc.tracks or doc.lanes):
        if plan_lane(path):
            # check_lane_plan reads the lead plan beside the lane plan relative to the working directory, as
            # `gin team check-plan` does, so its findings name the paths relative to the repository
            with contextlib.chdir(root):
                # includes: the lead plan declares the lane, and the plan diagnostics `_plan_findings` listed already
                findings += [item for item in check_lane_plan(team, plan_path, root) if item not in findings]
            lane = _declared_lane(path)
            if lane is not None and not team.beads_remote and lane.owner.lower() != member:
                findings.append(f"Plan: lane {lane.name} is owned by {lane.owner}; without team.beads_sync only the "
                                "lane owner runs its lane plan")
        else:
            findings += [item for item in check_plan(team, path) if item not in findings]  # same, no repeats
            unplanned = _unplanned(path, doc)
            findings += [f"lane {item.name}: no Scope: line to title its lane bead" for item, scope in unplanned
                         if not scope]
    spec, spec_text, topic, found = _spec_findings(root, cfg, workflow_id, topic_from_name=team is None and not sdd)
    findings += found
    if team is not None or sdd:
        topic = topic_of(plan_path)
    epic, found = _epic_findings(root, spec, spec_text, events, workflow_id, sdd) if spec is not None else ("", [])
    findings += found
    if team is not None and plan_lane(path) and spec is not None and not epic:
        findings.append(f"Plan: no epic for {workflow_id} yet; run gin orchestrate --plan {lead_plan(plan_path)} "
                        "first")
    matched, warnings = _match(_children(root, epic), plan_path, doc.tracks)
    if check:
        warnings += _steps_warnings(doc.tracks, config, harness)

    settings = project_settings(config.to_dict())
    if sdd and spec_id and epic and settings.qa_check != "off":
        unowned, failed = _qa_findings(root, epic, doc.tracks)
        # another lane's plan can hold the qa track, unless the team plan declares no lanes
        elsewhere = team is not None and bool(doc.lanes or plan_lane(path))
        if settings.qa_check == "warn" or elsewhere:
            warnings += unowned
        else:
            findings += unowned
        warnings += failed

    setting = settings.worktree
    due = team is None and (setting == "always" or (setting == "parallel" and doc.workers_mode == "parallel"))
    if due and no_worktrees:
        warnings.append(NO_WORKTREES)
    due = due and not no_worktrees
    # outside team mode a child track gets a worktree whatever project.worktree says; a `Repo:` that is not in
    # workspace.repos is a finding of check_plan_repos
    places: dict[int, str] = {}
    for track in doc.tracks if team is None else ():
        child = _child(space, track)
        if (child and space.repo(child) is not None) or (not child and due):
            places[track.number] = child
    if places and topic:
        findings += _worktree_findings(root, space, topic, doc.tracks, matched, places)
    return (_Checked(doc, plan_path, spec_text, topic, config, harness, places, team, member, lane, unplanned,
                     space, spec_id), findings, warnings)


def _description(root: Path, plan_path: str, track: TrackSpec, space: workspace.Workspace | None) -> str:
    """The `task.md` template rendered for the track, with the `Plan:` line whatever the template holds, so a
    re-run finds the bead, the `Lane:` line for a track with a lane, and in a workspace the `Repo:` line of a child
    track and the `Reads:` line of a track that reads other repositories."""
    template = _LEADING_COMMENT.sub("", template_text(root, "task.md"), count=1)
    text = render(template, {
        "summary": f"{track.title}. {track.why}" if track.why else track.title,
        "plan_path": plan_path, "track": str(track.number),
        "files": ", ".join(f"`{path}`" for path in track.base.files) or "none",
        "provider_role": track.provider_role, "model": track.model, "effort": track.effort or "none",
        "acceptance": track.acceptance or "none", "notes": "none"}).strip()
    key = f"Plan: {plan_path}, Track {track.number}"
    if key not in text.splitlines():
        text += f"\n\n{key}"
    if track.base.lane:
        text += f"\nLane: {track.base.lane}"
    if child := _child(space, track):
        text += f"\nRepo: {child}"
    if space is not None and track.base.reads:
        text += f"\nReads: {', '.join(track.base.reads)}"
    return text


def _labels(track: TrackSpec, team: bool, sdd: bool) -> list[str]:
    return [*([f"track:{track.number}"] if team else []), *(["human-gate"] if track.human_gate else []),
            *([f"area:{track.base.area}"] if track.base.area else []),
            *([f"lane:{track.base.lane}"] if track.base.lane else []),
            *(f"req:{requirement}" for requirement in (track.requirements if sdd else ()))]


def _mine(checked: _Checked, owner: str) -> bool:
    """Whether this run creates a bead that `owner` holds: every bead outside team mode and with `team.beads_sync`,
    else only the beads of the member who runs it."""
    return checked.team is None or bool(checked.team.beads_remote) or owner.lower() == checked.member


class _Placeholders:
    """The `external:` beads: each found by its exact title, else created without a parent. Every bead is listed
    once, at the first lookup; each placeholder gets one step line."""

    def __init__(self, root: Path, emit: Callable[[str], None]):
        self.root, self.emit, self.ids, self.reported = root, emit, None, set()

    def __call__(self, title: str) -> str:
        if self.ids is None:
            self.ids = {}
            for row in _tracker(self.root, ["list", "--all", "--limit", "0"]):
                self.ids.setdefault(str(row.get("title")), str(row["id"]))
        state = "existing"
        if title not in self.ids:
            self.ids[title], state = str(_tracker(self.root, ["create", "--title", title])["id"]), "created"
        if title not in self.reported:
            self.reported.add(title)
            self.emit(f"{title}: {self.ids[title]} ({state})")
        return self.ids[title]


def _lane_bead(root: Path, checked: _Checked, epic: str, children: Sequence[Mapping[str, Any]], lane: Lane,
               scope: str, emit: Callable[[str], None]) -> None:
    """The lane bead of a declared lane without tracks: the child of the epic whose description holds
    `Plan: <plan path>, Lane <name>`, else a new one. It gets no `track:` label and no route."""
    found = next((child for child in children
                  if lane_bead(str(child.get("description") or "")) == (checked.plan_path, lane.name)), None)
    if found is not None:
        bead, state = str(found["id"]), "existing"
    else:
        labels = [f"lane:{lane.name}", *(f"area:{area}" for area in lane.areas)]
        bead = str(_tracker(root, [
            "create", "--title", f"Lane {lane.name}: {scope}", "--parent", epic, "--no-inherit-labels",
            "--description", f"Plan: {checked.plan_path}, Lane {lane.name}\nLane: {lane.name}",
            "--labels", ",".join(labels), "--assignee", lane.owner])["id"])
        state = "created"
    emit(f"lane {lane.name}: {bead} ({state})")


def _close_lane(root: Path, checked: _Checked, children: Sequence[Mapping[str, Any]], beads: Sequence[str],
                result: dict[str, Any], emit: Callable[[str], None]) -> None:
    """Close the lane bead of a lane plan's lane, which the lead plan's run created; a warning when there is none."""
    name = checked.lane.name
    key = (lead_plan(checked.plan_path), name)
    found = next((child for child in children if lane_bead(str(child.get("description") or "")) == key), None)
    if found is None:
        result["warnings"].append(warning := f"lane {name}: the epic has no lane bead to close")
        emit(f"warning: {warning}")
    elif found.get("status") != "closed":
        _tracker(root, ["close", str(found["id"]), "--reason", f"planned in {checked.plan_path}: {', '.join(beads)}"])
        emit(f"lane {name}: {found['id']} (closed)")


def _points(root: Path, spec_text: str, epic: str) -> str | None:
    """Write the spec's `Points:` line to a new epic with `gin points`; a warning when that does not happen."""
    from . import points_cli

    value = line_value(spec_text, "Points")
    found = _POINTS.fullmatch(value)
    if not found:
        return f"the spec has no 'Points: <n> (<reason>)' line; {epic} has no points"
    points, reason = found.group(1), (found.group(2) or "").strip() or "the spec's Points: line"
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = points_cli.main([epic, points, "--reason", reason, "--stage", "discuss", "--repository", str(root)])
    return None if code == 0 else f"gin points {epic} {points} --stage discuss refused: {out.getvalue().strip()}"


def _create(root: Path, checked: _Checked, workflow_id: str, result: dict[str, Any],
            emit: Callable[[str], None]) -> tuple[str, list[str], list[str]]:
    """Phase 2: the epic, the track beads, the lane and `external:` beads of team mode, the dependencies, the
    routes, and the worktrees that are missing; a lane plan run then closes its lane bead. Returns the epic, the
    track bead ids in plan order, and the worktree paths."""
    epic = _find_epic(root, checked.spec_text, _events(root), workflow_id)
    state = "existing"
    if not epic:
        kind = epic_kind.spec_kind(checked.spec_text)
        labels = [f"workflow:{workflow_id}", *([f"kind:{kind}"] if kind else [])]
        title = _HEADING.search(checked.spec_text).group(1).strip()
        epic, state = str(_tracker(root, ["create", "--title", title, "--type", "epic",
                                          "--labels", ",".join(labels)])["id"]), "created"
    result["epic"] = epic
    emit(f"epic: {epic} ({state})")
    if state == "created" and tasks.backend(root) == "beads" and (warning := _points(root, checked.spec_text, epic)):
        result["warnings"].append(warning)
        emit(f"warning: {warning}")

    children = _children(root, epic)
    matched, _ = _match(children, checked.plan_path, checked.plan.tracks)
    team = checked.team is not None
    ids: dict[int, str] = {}
    for track in checked.plan.tracks:
        if track.number in matched:
            ids[track.number], state = str(matched[track.number]["id"]), "existing"
        elif _mine(checked, track.base.owner):
            argv = ["create", "--title", track.title, "--parent", epic, "--no-inherit-labels",
                    "--description", _description(root, checked.plan_path, track, checked.space),
                    "--acceptance", track.acceptance]
            if labels := _labels(track, team, bool(checked.spec_id)):
                argv += ["--labels", ",".join(labels)]
            if checked.spec_id:
                argv += ["--spec-id", checked.spec_id]
            if team and track.base.owner:
                argv += ["--assignee", track.base.owner]
            ids[track.number], state = str(_tracker(root, argv)["id"]), "created"
        else:
            continue
        result["tracks"].append({"number": track.number, "id": ids[track.number], "state": state})
        emit(f"Track {track.number}: {ids[track.number]} ({state})")

    external = _Placeholders(root, emit)
    for lane, scope in checked.unplanned:
        if _mine(checked, lane.owner):
            _lane_bead(root, checked, epic, children, lane, scope, emit)
            for name in lane.depends:
                external(f"external: {checked.plan_path}#lane-{name}")

    lanes = {track.number: track.base.lane for track in checked.plan.tracks}
    declared = {} if not team else {checked.lane.name: checked.lane} if checked.lane is not None else {
        lane.name: lane for lane in checked.plan.lanes}
    for track in (track for track in checked.plan.tracks if track.number in ids):
        bead = ids[track.number]
        held = {dep.get("depends_on_id") for dep in (matched.get(track.number) or {}).get("dependencies") or []
                if dep.get("type", "blocks") == "blocks"}
        blockers = [external(f"external: {checked.plan_path}#{number}") if team and lanes[number] != track.base.lane
                    else ids[number] for number in track.dependencies]
        if (lane := declared.get(track.base.lane)) is not None:  # the lane's Depends on lanes:
            blockers += [external(f"external: {lead_plan(checked.plan_path)}#lane-{name}") for name in lane.depends]
        for blocker in (blocker for blocker in dict.fromkeys(blockers) if blocker not in held):
            _tracker(root, ["dep", "add", bead, blocker])
            result["dependencies_added"].append({"bead": bead, "depends_on": blocker})
            emit(f"dependency: {bead} on {blocker} (added)")

    tracks = [_route(track, ids[track.number], _child(checked.space, track)) for track in checked.plan.tracks
              if track.number in ids]
    routes = resolve(root, workflow_id, tracks, checked.config, checked.harness) if tracks else None
    if routes is not None and routes["diagnostics"]:
        raise OrchestrateError("routes not resolved: " + "; ".join(routes["diagnostics"]))
    if routes is not None:
        result["manifest"] = routes["manifest"]
        emit(f"manifest: {routes['manifest']}")
        for warning in routes["warnings"]:
            result["warnings"].append(warning)
            emit(f"warning: {warning}")
    if checked.lane is not None and len(ids) == len(checked.plan.tracks):
        _close_lane(root, checked, children, [ids[track.number] for track in checked.plan.tracks], result, emit)

    paths: list[str] = []
    base = f"feat/{checked.topic}"
    if checked.team is not None and checked.space is not None:
        _push_parent_branch(root, base, emit)
    branched: set[str] = set()
    for track in (track for track in checked.plan.tracks if track.number in checked.worktrees):
        bead, branch, child = ids[track.number], f"{base}-t{track.number}", checked.worktrees[track.number]
        repo = _checkout(root, checked.space, child)
        try:
            if child and child not in branched:
                branched.add(child)
                _child_branch(repo, child, base, checked.space.repo(child).default_branch, emit)
            target = worktrees._target(root, bead)
            if target.exists():
                if problem := _wrong_worktree(root, track.number, target, branch):
                    raise OrchestrateError(problem)
                state = "existing"
            else:  # a child's worktree goes under .planning/worktrees of this checkout too: target.parents[2]
                worktrees.create(repo, bead, branch, base, root=target.parents[2] if child else None)
                state = "created"
        except (ValueError, RuntimeError, OSError) as error:
            raise OrchestrateError(f"Track {track.number}: worktree not created: {error}") from error
        paths.append(shown(root, target))
        result["worktrees"].append({"track": track.number, "path": paths[-1], "branch": branch, "state": state})
        emit(f"worktree: Track {track.number} {paths[-1]} on {branch} ({state})")
    return epic, [ids[track.number] for track in checked.plan.tracks if track.number in ids], paths


def _child_branch(repo: Path, child: str, base: str, default: str, emit: Callable[[str], None]) -> None:
    """The child's `feat/<topic>`, created from its `origin/<default branch>` after a fetch; one that exists is
    kept. Raises RuntimeError when git fails."""
    state = "existing"
    if not _branch_exists(repo, base):
        worktrees._git(repo, "fetch", "origin")
        worktrees._git(repo, "branch", base, f"origin/{default}")
        state = "created"
    emit(f"branch: {child} {base} ({state})")


def _origin_default(root: Path) -> str:
    """The default branch of a fetched origin: the branch `origin/HEAD` names, else `main`, else `master`. Raises
    RuntimeError when origin has none of them."""
    head = _git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if head.returncode == 0 and head.stdout.strip().startswith("origin/"):
        return head.stdout.strip().removeprefix("origin/")
    for name in ("main", "master"):
        if _git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}").returncode == 0:
            return name
    raise RuntimeError("origin has no HEAD, main, or master; run git remote set-head origin -a")


def _push_parent_branch(root: Path, base: str, emit: Callable[[str], None]) -> None:
    """Team mode in a workspace: the parent's `feat/<topic>` on origin, which holds the knowledge records and the
    review ledgers. A branch that origin has after a fetch counts as done. Else the local branch is pushed: created
    from `origin/<default branch>` when missing, refused when it does not contain that branch. Raises
    OrchestrateError when git fails or the branch is refused."""
    try:
        worktrees._git(root, "fetch", "origin")
        state = "existing"
        if _git(root, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{base}").returncode:
            default = f"origin/{_origin_default(root)}"
            if not _branch_exists(root, base):
                worktrees._git(root, "branch", base, default)
            elif _git(root, "merge-base", "--is-ancestor", default, base).returncode:
                tip = worktrees._git(root, "rev-parse", "--short=12", default)
                raise OrchestrateError(f"branch {base} is not on origin and does not contain {default} ({tip}); "
                                       f"rename or delete it, or rebase it onto {default}")
            worktrees._git(root, "push", "-u", "origin", base)
            state = "pushed"
    except RuntimeError as error:
        raise OrchestrateError(f"branch {base} not pushed: {error}") from error
    emit(f"branch: {base} ({state})")


def _ready(root: Path, epic: str) -> list[str]:
    """The open tracks of the epic, prep and lane beads left out, whose every blocker is closed, in the epic or
    outside it. A blocker outside the epic is read with one `show` each; an `external:<project>:<capability>`
    blocker is closed when that project has a closed `provides:<capability>` bead."""
    children = _children(root, epic)
    status = {str(child["id"]): child.get("status") for child in children}
    return [str(child["id"]) for child in tracks_of(children) if child.get("status") == "open"
            and lane_bead(str(child.get("description") or "")) is None and all(
                _blocker_closed(root, str(dep.get("depends_on_id")), status) for dep in child.get("dependencies") or []
                if dep.get("type", "blocks") == "blocks")]


def _blocker_closed(root: Path, bead: str, status: dict[str, Any]) -> bool:
    """Whether a blocker is closed; `status` maps the epic's children to their status and caches each blocker read."""
    if bead not in status and bead.startswith("external:"):  # external:<project>:<capability>, as task ready
        executable = tool("bd", root)
        status[bead] = "closed" if executable and tasks._shipped(root, executable, bead) else None
    if bead not in status:
        try:
            shown = _tracker(root, ["show", bead])
        except OrchestrateError:
            shown = None  # a blocker that cannot be read is open
        record = shown[0] if isinstance(shown, list) and shown else shown
        status[bead] = record.get("status") if isinstance(record, Mapping) else None
    return status[bead] == "closed"


def _goal(root: Path, workflow_id: str) -> str:
    """What `gin goal --workflow-id <id>` prints."""
    from . import goal

    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        goal.main(["--workflow-id", workflow_id, "--repository", str(root)])
    return out.getvalue().strip()


def _empty(workflow_id: str) -> dict[str, Any]:
    """The JSON result before any step: every key, nothing done."""
    return {"status": "error", "workflow_id": workflow_id, "epic": None, "tracks": [], "dependencies_added": [],
            "manifest": None, "worktrees": [], "branch": None, "gate": None, "diagnostics": [], "warnings": [],
            "goal": None, "next": None}


def run(root: Path, plan: Path, workflow_id: str, *, actor: str | None, check: bool, no_worktrees: bool,
        start: Path, emit: Callable[[str], None]) -> tuple[dict[str, Any], int]:
    """One orchestrate run: the JSON result and the exit code. `start` is the folder the gate binds the session
    to, as `gin record` binds it. `emit` gets each step line as the step ends."""
    result = _empty(workflow_id)
    try:
        if not _SAFE_WORKFLOW_ID.fullmatch(workflow_id):
            raise OrchestrateError(f"unsafe path characters in workflow id '{workflow_id}'", 2)
        team = team_for_repo(root)
        if team is None and not check and not actor:
            raise OrchestrateError("--actor is required", 2)
        member = _member(root, team, actor) if team is not None else ""
        checked, findings, warnings = _check(root, plan, workflow_id, no_worktrees, team, member, check)
        result["warnings"] += warnings
        for warning in warnings:
            emit(f"warning: {warning}")
        if checked.topic:
            result["branch"] = f"feat/{checked.topic}"
        if findings:
            for finding in findings:
                emit(finding)
            return {**result, "status": "findings", "diagnostics": findings}, 1
        if check:
            emit("check: no findings")
            return {**result, "status": "checked"}, 0
        lock = main_checkout(root) / ".agent-workflow/runtime" / f"orchestrate-{workflow_id}.lock"
        try:
            with file_lock(lock):
                epic, beads, paths = _create(root, checked, workflow_id, result, emit)
                evidence = f"{', '.join(beads) or 'none'}; {', '.join(paths) or 'none'}; {result['branch']}"
                recorded, code = ({}, 0) if checked.lane is not None else record_gate(  # a lane plan records no gate
                    root, "orchestration-ready", evidence, workflow_id=workflow_id, actor=actor or "", epic=epic,
                    start=start)
        except TimeoutError as error:
            raise OrchestrateError(f"another gin orchestrate run holds the lock: {error}") from error
        except OSError as error:  # the lock file, or a write of phase 2 that raised it
            raise OrchestrateError(f"orchestration stopped: {error}") from error
        if code:
            raise OrchestrateError(recorded["message"], code)
        if recorded:
            result["gate"] = recorded["status"]
            emit(f"gate: orchestration-ready {recorded['status'].replace('_', ' ')}")
        if recorded.get("warning"):
            result["warnings"].append(recorded["warning"])
            emit(f"warning: {recorded['warning']}")
        result["goal"] = _goal(root, workflow_id)
        result["next"] = f"Next: /clear, then /gin:execute {' '.join(_ready(root, epic))}".rstrip()
    except OrchestrateError as error:
        return {**result, "status": "error", "diagnostics": [str(error)]}, error.code
    except (ConfigValidationError, SpecsError, workspace.WorkspaceError) as error:
        return {**result, "status": "error", "diagnostics": [str(error)]}, 2
    emit(result["goal"])
    emit(result["next"])
    return {**result, "status": "ready"}, 0


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="gin orchestrate")
    parser.add_argument("--plan", type=Path, required=True, help="the approved plan, relative to the repository")
    parser.add_argument("--workflow-id", default=DEFAULT_WORKFLOW)
    parser.add_argument("--actor", default="", help="required outside team mode, except with --check")
    parser.add_argument("--check", action="store_true", help="run the checks only; write nothing")
    parser.add_argument("--no-worktrees", action="store_true",
                        help="create no track worktree; needs the approval recorded in the bead notes")
    parser.add_argument("--repository", type=Path, default=None)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    text = args.format == "text"
    try:
        root = workspace.repository_root(args.repository)
    except workspace.WorkspaceError as error:
        payload, code = {**_empty(args.workflow_id), "diagnostics": [str(error)]}, 2
    else:
        payload, code = run(root, args.plan, args.workflow_id, actor=args.actor,
                            check=args.check, no_worktrees=args.no_worktrees,
                            start=args.repository if args.repository is not None else Path.cwd(),
                            emit=(lambda line: print(line, flush=True)) if text else (lambda line: None))
    if not text:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif payload["status"] == "error":
        for line in payload["diagnostics"]:
            print(f"error: {line}", file=sys.stderr)
    return code
