"""`gin ship`: the ship checks in one read-only call. A subcommand is an ordered tuple of steps over one Context;
each step returns a StepResult, and the run stops at the first failed step."""

from __future__ import annotations

import argparse
import contextlib
from dataclasses import asdict, dataclass
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Callable, Mapping, Sequence

from . import specs, tasks, team_host, workspace
from .checkout import main_checkout, worktrees
from .configuration import ConfigValidationError
from .events import EventPersistenceError, WorkflowEventStore
from .executables import tool
from .hooks import status_report
from .prep import is_prep, tracks_of
from .prime import artifact_paths
from .team import _FENCE, TeamConfig, has_policy, team_for_repo, valid_lane
from .workspace import Workspace

REVIEW_LEDGER = Path(__file__).resolve().parents[1] / "review-ledger.py"
AFTER_APPROVAL = (".planning/specs/", ".planning/reviews/", ".planning/knowledge/")
_INTEGRATION = re.compile(r"^\s*-\s*\*\*(Branch|Base)\*\*:\s*`?([^`\s]+)`?")
_APPROVED = re.compile(r"approved source matches commit ([0-9a-f]{40})")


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


@dataclass(frozen=True)
class StepResult:
    name: str
    status: str                # "ok" | "warn" | "skipped" | "failed"
    detail: str = ""
    cause: str = ""
    next: str = ""


Step = Callable[[Context], StepResult]


def _git(cwd: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *argv], cwd=cwd, text=True, capture_output=True, check=False)


def _approved_plan(main_root: Path, worktree: Path, workflow_id: str) -> Path | None:
    """The plan file of the workflow's latest plan approval, read from the checkout first."""
    path = main_root / ".agent-workflow/runtime/events.jsonl"
    try:
        events = WorkflowEventStore(path).read_all() if path.is_file() else []
    except (EventPersistenceError, OSError, ValueError):
        return None  # gin state reports the unreadable log as the gate's cause
    _, plan = artifact_paths(events, workflow_id)
    return next((root / plan for root in (worktree, main_root) if plan and (root / plan).is_file()), None)


def _integration(plan: Path | None) -> dict[str, str]:
    """`Branch` and `Base` of the plan's `## Integration` section; fenced code is skipped."""
    found: dict[str, str] = {}
    inside = False
    fence = ""
    for line in (plan.read_text(encoding="utf-8").splitlines() if plan is not None else ()):
        opener = _FENCE.match(line)
        if fence:
            fence = "" if line.strip() == fence else fence
        elif opener:
            fence = opener.group(1)
        elif line.startswith("## "):
            inside = line.strip() == "## Integration"
        elif inside and (match := _INTEGRATION.match(line)):
            found[match.group(1).lower()] = match.group(2)
    return found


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
    plan = _integration(_approved_plan(main_root, worktree, args.workflow_id))
    project = state["project"]
    return Context(
        main_root=main_root, worktree=worktree, branch=branch, base=_base(worktree, args.base, plan.get("base")),
        workflow_id=args.workflow_id, epic=epic, standalone=bool(epic) and not tracks_of(children), children=children,
        topic=next((name.removeprefix("feat/") for name in (plan.get("branch", ""), branch)
                    if name.startswith("feat/")), ""), state=state, team=team,
        space=space, sdd=project.get("layout") == "sdd", ledger=bool(project.get("review_ledger")),
        run_at=str(project.get("run_at", "push")), backend=backend)


def _children(worktree: Path, epic: str) -> tuple[Mapping[str, Any], ...]:
    """The epic's child beads, prep beads included."""
    found, cause = tasks.query_result(worktree, ["list", "--parent", epic, "--all", "--limit", "0"])
    if cause:
        raise ShipError(f"tracker unavailable: {cause}", "fix the tracker, then run gin ship check again")
    return tuple(child for child in found or () if isinstance(child, Mapping))


def gate(context: Context) -> StepResult:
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
    report = status_report(context.worktree)
    problems = [f"{hook} {state}" for hook, state in report["hooks"].items() if state != "ok"]
    remedies = ["gin hooks install"] if problems else []
    if not report["verify_commands"] and report["run_at"] != "host":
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
    return StepResult("prep", "warn", "; ".join(
        f"{bead.get('id')} {bead.get('title', '')} closed without review ({bead.get('close_reason') or 'no reason'})"
        if bead.get("status") == "closed" else f"{bead.get('id')} {bead.get('title', '')} closes at close-out"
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


def _reviewed_beads(context: Context) -> list[str]:
    """Closed tracks (a standalone bead is its own track) that are neither waived nor prep."""
    waived = {entry.get("task_id") for entry in context.state.get("review_waivers") or ()}
    tracks = [{"id": context.epic, "status": "closed"}] if context.standalone else tracks_of(context.children)
    return [str(track["id"]) for track in tracks
            if track.get("status") == "closed" and track.get("id") not in waived and not is_prep(track)]


def ledger(context: Context) -> StepResult:
    if not context.ledger:
        return StepResult("ledger", "skipped", "the review ledger is off")
    if not context.epic:
        return StepResult("ledger", "skipped", "no epic")
    beads = _reviewed_beads(context)
    approved: dict[str, str] = {}
    for bead in beads:
        for argv in (["validate", "--bead-id", bead, "--in-history"], ["render", "--bead-id", bead, "--check"]):
            done = _review_ledger(context.worktree, argv)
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
    # Only commits no approved commit contains are judged; -c lists a merge only for paths that differ from every
    # parent, so a clean track merge lists nothing and an edit inside a merge is still seen.
    log = _git(context.worktree, "log", "-c", "--name-only", "--format=", "HEAD", "--not", *approved)
    if log.returncode:
        raise ShipError(f"git log failed: {log.stderr.strip()}")
    allowed = AFTER_APPROVAL + _sdd_folders(context)
    outside = sorted({path for path in log.stdout.splitlines() if path.strip() and not path.startswith(allowed)})
    if outside:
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
    code, payload, _ = _specs(context, "lint", "--change", context.epic, "--against", context.base)
    if code:
        findings = [str(item) for item in (payload or {}).get("findings", [])]
        taken = [item for item in findings if f" is already used on {context.base}" in item]
        return StepResult("sdd", "failed", f"specs lint --change {context.epic}", cause="; ".join(taken or findings),
                          next="gin specs renumber, then run the check again" if taken
                          else "fix the findings, then run gin ship check again")
    code, payload, _ = _specs(context, "trace", "--change", context.epic)
    if not code:
        return StepResult("sdd", "ok", "lint passed; every requirement is traced")
    missing = ", ".join(str(item) for item in (payload or {}).get("missing", []))
    if context.state.get("project", {}).get("rigor") == "easy":
        return StepResult("sdd", "warn", f"no test or code names {missing}")
    return StepResult("sdd", "failed", f"specs trace --change {context.epic}", cause=f"no test or code names {missing}",
                      next="add a test that names each REQ-ID, then run gin ship check again")


def qa(context: Context) -> StepResult:
    executable = tool("gin-qa", context.worktree)
    if not context.sdd or executable is None:
        why = "not the SDD layout" if not context.sdd else "gin-qa is not on PATH"
        return StepResult("qa", "skipped", f"QA check ({why})")
    try:
        done = subprocess.run([executable, "cases", "check", "--change", context.epic, "--format", "json"],
                              cwd=context.worktree, text=True, capture_output=True, check=False)
    except OSError as error:
        return StepResult("qa", "skipped", f"QA check (gin-qa failed: {error})")
    if done.returncode == 0:
        return StepResult("qa", "ok", "acceptance cases are current")
    if done.returncode == 2:
        return StepResult("qa", "skipped", f"QA check (gin-qa exited 2: {(done.stderr or done.stdout).strip()})")
    return StepResult("qa", "failed", "gin-qa cases check", cause=(done.stdout or done.stderr).strip(),
                      next="fix the missing or stale cases, then run gin ship check again")


def lane_plan(context: Context) -> StepResult:
    # simplified: the lane plan is checked once team mode is supported; outside it there is none.
    return StepResult("lane plan", "skipped", "outside team mode")


def track_branches(context: Context) -> list[str]:
    """`feat/<topic>-t<N>` branches with a worktree under `.planning/worktrees/` not yet merged into HEAD, by N."""
    if not context.topic:
        return []
    home = (context.main_root / ".planning/worktrees").resolve()
    pattern = re.compile(rf"feat/{re.escape(context.topic)}-t(\d+)")
    found = []
    for tree in worktrees(context.main_root):
        match = pattern.fullmatch(tree.branch)
        if match and tree.path.parent == home and \
                _git(context.worktree, "merge-base", "--is-ancestor", tree.branch, "HEAD").returncode:
            found.append((int(match.group(1)), tree.branch))
    return [branch for _, branch in sorted(found)]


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
        items.append(f"archive {change.name}")
    if not context.topic:
        return StepResult("pending", "warn", "; ".join(["track branches not listed: the topic is unknown, because "
                                                         "neither the plan's Branch nor the current branch is "
                                                         "feat/<topic>", *items]))
    return StepResult("pending", "ok", "; ".join(items) or "nothing to merge or archive")


def pull_request(context: Context) -> StepResult:
    if not context.branch:
        return StepResult("pull request", "skipped", "detached HEAD")
    if _git(context.worktree, "remote", "get-url", "origin").returncode:
        return StepResult("pull request", "skipped", "no origin remote")
    host = context.team.host if context.team is not None else "github"
    try:
        found = team_host.pr_for_branch(host, context.branch, context.worktree)
    except (team_host.HostUnavailable, ValueError) as error:
        return StepResult("pull request", "skipped", f"the host was not asked: {error}")
    if found is None:
        return StepResult("pull request", "ok", f"none for {context.branch}")
    return StepResult("pull request", "ok", f"{found.url} ({found.state})",
                      next=f"gin ship close --evidence {found.url}" if found.state == "merged" else "")


def modes(context: Context) -> dict[str, Any]:
    return {"team": context.team is not None, "workspace": context.space is not None, "sdd": context.sdd,
            "review_ledger": context.ledger, "run_at": context.run_at, "task_backend": context.backend}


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


CHECK_STEPS: tuple[Step, ...] = (gate, hooks, review_waivers, acceptance, prep, ledger, sdd, qa, lane_plan, pending,
                                 pull_request, options)
CHECK_NAMES = frozenset(("gate", "hooks", "review waivers", "acceptance", "prep", "ledger", "sdd", "qa", "lane plan",
                         "pending", "pull request", "options"))
SUBCOMMANDS: dict[str, tuple[Step, ...]] = {"check": CHECK_STEPS}


def applied(results: Sequence[StepResult]) -> list[str]:
    """Names of the steps that changed something; a check step changes nothing."""
    return [result.name for result in results if result.status == "ok" and result.name not in CHECK_NAMES]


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
            print(f"done: {', '.join(applied(seen)) or 'none'}")
            print(f"next: {result.next}")
        elif result.next:
            print(f"  next: {result.next}")
        sys.stdout.flush()

    return emit


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--workflow-id", default="default-workflow")
    common.add_argument("--base", help="the branch to integrate into; default: the plan's, else main or master")
    common.add_argument("--lane", help="team mode: the lane to deliver")
    common.add_argument("--format", choices=("text", "json"), default="text")
    common.add_argument("--repository", type=Path, default=None)
    parser = argparse.ArgumentParser(prog="gin ship")
    commands = parser.add_subparsers(dest="subcommand", required=True)
    commands.add_parser("check", parents=[common], help="run every ship check; writes nothing")
    return parser


def main(argv: Sequence[str]) -> int:
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    as_json = args.format == "json"
    results: list[StepResult] = []
    try:
        context = resolve_context(Path(args.repository) if args.repository is not None else Path.cwd(), args)
        results, code = run_steps(context, SUBCOMMANDS[args.subcommand],
                                  results.append if as_json else _text_emitter())
    except (ShipError, ConfigValidationError, specs.SpecsError, OSError) as error:
        cause, next_step = (error.cause, error.next) if isinstance(error, ShipError) else (str(error), "")
        if as_json:
            print(json.dumps({"status": "error", "subcommand": args.subcommand, "cause": cause, "next": next_step,
                              "steps": [asdict(result) for result in results]}, indent=2, sort_keys=True))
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
            "steps": [asdict(result) for result in results], "done": applied(results),
            "options": options_for(context) if any(result.name == "options" for result in results) else [],
        }, indent=2, sort_keys=True))
    return code
