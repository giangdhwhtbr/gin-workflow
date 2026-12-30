"""`gin batch prepare`, `close`, `page`, `answers`, and `report`: the epics of one batch discuss or plan run, each
with its step, and the input of the `batch-draft` workflow; the close of a run; the answers page of its question list
and the reply lines read back from it; and the sums of the measurement comments. Exit 0 ok, 1 refused or failed, 2
usage.

`--suggest` lists the epics ready for the stage and writes nothing. With ids, `prepare` takes the batch lock, gives
each epic to draft, or at a question, review, or pull request step, its worktree `.planning/worktrees/<epic>` on
`feat/<topic>`, and writes the input file of each epic to draft, then labels it `batch:drafting`. In team mode a
gate with a policy puts the spec on `spec/<topic>` and the plan on `plan/<topic>`, from `origin/<default>`. An error
of one epic fails that epic only; it gets no comment. Stage `plan` takes only epics with a confirmed spec and reads
the spec's open technical questions.

`close` checks each reported commit and file (spec lint, or `gin orchestrate --check` for a plan), writes the
question, measurement, and failure comments, removes the label, and prints the question list or the review table."""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
from dataclasses import dataclass
from datetime import date
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any, Iterator, Mapping, Sequence

from . import (batch, batch_page, batch_schemas, checkout, epic_kind, execute, lifecycle_cli, locking, milestone, orchestrate, roadmap_file,
               schedule, schedule_cli, tasks, team_beads, workspace, worktrees)
from .atomic import atomic_write_text
from .catalog import catalog_for
from .configuration import ConfigValidationError, resolve_effective_config
from .events import WorkflowEvent
from .project import project_settings
from .project_detect import detect_project
from .specs import SpecsError, lint_design_spec, plugin_templates_dir, technical_questions, template_text
from .team import TeamConfig, TeamError, has_policy, require_member, team_for_repo

LOCK = ".agent-workflow/runtime/batch.lock"
RUNTIME = ".agent-workflow/runtime/batch"
POINTS_GUIDE = "roadmap/references/story-points.md"
PLAN_SCHEMA = "plan/plan-schema.md"
TEMPLATES = ("design-spec.md", "user-story.md")
PENDING_STEPS = frozenset({"spec_questions", "spec_review", "spec_pr", "plan_questions", "plan_review", "plan_pr",
                           "orchestrate_pending"})
_OPEN = ("open", "in_progress")
_KINDS = {"spec": (".planning/specs/", re.compile(r"\d{4}-\d{2}-\d{2}-(.+)-design\.md")),
          "plan": (".planning/plans/", re.compile(r"\d{4}-\d{2}-\d{2}-(.+)\.md"))}
_TQ_TEXT = re.compile(r"^- TQ-\d+(?: \(lane [^)]*\))?: ")
_ERE_SPECIAL = re.compile(r"[.\[\]()*+?{}|^$\\]")
# The comments a drafter does not read as requirement changes: the batch tags and the learn records.
_LEFT_OUT = re.compile(r"\[gin (?:batch|correction|learn)\]|\[gin (?:question|answer)\] (?:spec|plan)-\d+:")


class BatchError(Exception):
    """A refused or failed run: `code` 1, or 2 for usage and configuration."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class _Context:
    """What every subcommand reads after the checks: the main checkout, its configuration, every bead, and the
    event log. `snapshot` holds the gates of each open epic, as `gin schedule` reads them."""
    main: Path
    config: Mapping[str, Any]
    harness: str
    layout: str
    beads: Mapping[str, Mapping[str, Any]]
    events: Sequence[WorkflowEvent]
    snapshot: schedule.Snapshot


def _tracker(main: Path, argv: Sequence[str]) -> Any:
    try:
        return orchestrate._tracker(main, argv)
    except orchestrate.OrchestrateError as error:
        raise BatchError(str(error)) from error


def _git(repo: Path, *argv: str, ok: tuple[int, ...] = (0,)) -> str:
    try:
        done = subprocess.run(["git", *argv], cwd=repo, text=True, capture_output=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError(f"git {argv[0]}: {error}") from error
    if done.returncode not in ok:
        raise RuntimeError(done.stderr.strip() or f"git {argv[0]} failed")
    return done.stdout


def _context(root: Path, stage: str) -> _Context:
    """The checks before anything else, in order, then the reads they allow."""
    main = checkout.main_checkout(Path(root))
    try:
        config = resolve_effective_config(main, write=False).config
        cfg = config.to_dict()
        layout = project_settings(cfg).layout
        if layout != "legacy":
            raise BatchError("batch discuss supports the legacy layout only")
        if tasks.backend(main) != "beads":
            raise BatchError("batch discuss needs Beads")
    except ConfigValidationError as error:
        raise BatchError(f"invalid configuration: {error}", 2) from error
    rows = _tracker(main, ["list", "--all", "--limit", "0"])
    if not isinstance(rows, list):
        raise BatchError("the task backend is unavailable")
    beads = {str(row["id"]): row for row in rows if isinstance(row, Mapping) and row.get("id")}
    try:
        events = orchestrate._events(main)
    except orchestrate.OrchestrateError as error:
        raise BatchError(str(error)) from error
    gates = {}
    for bead, row in beads.items():
        if row.get("issue_type") == "epic" and row.get("status") in _OPEN:
            state = lifecycle_cli._process_gate_state(events, bead)
            gates[bead] = schedule.Gates(bead, bool(state["requirement_confirmed"]), bool(state["plan_approved"]),
                                         bool(state["orchestration_ready"]))
    harness = config.harness or str(detect_project(main).get("harness") or "")
    return _Context(main, cfg, harness, layout, beads, events,
                    schedule.Snapshot(beads, gates, {}, {}, frozenset(), None))


def _entry(ctx: _Context, epic: str) -> str | None:
    try:
        return roadmap_file.epic_entry(ctx.main, ctx.layout, epic)
    except (OSError, UnicodeDecodeError) as error:
        raise BatchError(f"roadmap file unreadable: {error}") from error


def _settled(ctx: _Context, bead: str) -> bool:
    """Closed, or with `requirement_confirmed` in the event log or the `gates` metadata."""
    return _closed(ctx, bead) or schedule._recorded_gates(ctx.snapshot, bead)[0]


def _closed(ctx: _Context, bead: str) -> bool:
    return (ctx.beads.get(bead) or {}).get("status") == "closed"


def _view(ctx: _Context, epic: str, record: Mapping[str, Any] | None = None) -> batch.EpicView:
    """The epic as `batch` reads it; the labels and comments come from `record`, a fresh `show` of the epic, when
    given. The spec is filled in later."""
    row = ctx.beads[epic]
    parent = milestone._milestone_of(row, ctx.beads)
    blockers = milestone._blocks(row) + roadmap_file.depends_on(_entry(ctx, epic))
    confirmed, approved, ready = schedule._recorded_gates(ctx.snapshot, epic)
    labels = (record or row).get("labels") or []
    return batch.EpicView(
        id=epic, title=str(row.get("title") or ""), status=str(row.get("status") or ""),
        priority=int(row.get("priority", 2)), labels=frozenset(str(label) for label in labels),
        in_active_milestone=parent is not None and _active(ctx.beads[parent]),
        container=schedule._is_container(ctx.snapshot, epic), blockers=tuple(dict.fromkeys(blockers)),
        comments=tuple((record or {}).get("comments") or ()), requirement_confirmed=confirmed,
        plan_approved=approved, orchestration_ready=ready, spec=None, spec_time=None)


def _active(row: Mapping[str, Any]) -> bool:
    try:
        return milestone.status(row, date.today()) == "active"
    except ValueError:  # a malformed `kickoff` date: the milestone has not started
        return False


def _records(main: Path, ids: Sequence[str]) -> dict[str, Mapping[str, Any]]:
    """The `show` record of each id, with its labels and comments, read in batches as `schedule_cli._comments`
    does."""
    found: dict[str, Mapping[str, Any]] = {}
    size = schedule_cli._COMMENT_BATCH
    for start in range(0, len(ids), size):
        shown = _tracker(main, ["show", *ids[start:start + size], "--include-comments"])
        for record in shown if isinstance(shown, list) else [shown]:
            found[str(record["id"])] = record
    return found


def _branches(main: Path) -> list[str]:
    return _git(main, "for-each-ref", "--format=%(refname:short)", "refs/heads/feat", "refs/heads/spec",
                "refs/heads/plan").split()


def _taken_branches(main: Path) -> frozenset[str]:
    """The `feat/*`, `spec/*`, and `plan/*` branches that exist locally or on `origin`, named without `origin/`: a
    topic must not reuse one, because `epic_worktree` and `plan_worktree` check out an `origin` branch as well."""
    listed = _git(main, "for-each-ref", "--format=%(refname)", "refs/heads/feat", "refs/heads/spec", "refs/heads/plan",
                  "refs/remotes/origin/feat", "refs/remotes/origin/spec", "refs/remotes/origin/plan").split()
    return frozenset(name.removeprefix("refs/heads/").removeprefix("refs/remotes/origin/") for name in listed)


def find_files(main: Path, epic: str, kind: str) -> list[tuple[str, str]]:
    """Each `kind` file (`spec` or `plan`) with the line `Epic: <epic>`, as `(path, ref)`, sorted by path: first in
    the main checkout's working tree (ref `HEAD`), then on the tip of each local `feat/*`, `spec/*`, and `plan/*`
    branch. The same path on several refs is one file, with the epic's own branch (`<prefix>/<topic of the file>`)
    preferred, then `HEAD`. Raises RuntimeError when git fails, OSError or UnicodeDecodeError for an unreadable
    file."""
    folder, name = _KINDS[kind]
    line = f"Epic: {epic}"
    found = [(f"{folder}{path.name}", "HEAD") for path in sorted((main / folder).glob("*.md"))
             if name.fullmatch(path.name) and line in path.read_text(encoding="utf-8").splitlines()]
    refs = _branches(main)
    if refs:
        pattern = "^" + _ERE_SPECIAL.sub(r"\\\g<0>", line) + "$"
        for hit in _git(main, "grep", "-l", "-E", "-e", pattern, *refs, "--", folder, ok=(0, 1)).splitlines():
            ref, _, path = hit.partition(":")  # a ref name never holds ":"
            if name.fullmatch(Path(path).name):
                found.append((path, ref))

    def rank(path: str, ref: str) -> int:
        topic = name.fullmatch(Path(path).name).group(1)
        return 0 if ref in (f"feat/{topic}", f"spec/{topic}", f"plan/{topic}") else 1 if ref == "HEAD" else 2

    best: dict[str, str] = {}
    for path, ref in found:
        if path not in best or rank(path, ref) < rank(path, best[path]):
            best[path] = ref
    return sorted(best.items())


def _worktree_branch(main: Path, epic: str) -> str | None:
    """The branch of `.planning/worktrees/<epic>` ("" when detached); None when it is no worktree."""
    target = Path(os.path.realpath(main / ".planning/worktrees" / epic))
    return next((tree.branch for tree in checkout.worktrees(main) if tree.path == target), None)


def _exists(main: Path, branch: str) -> bool:
    """True when `branch` exists locally or on `origin`."""
    return bool(_git(main, "branch", "--list", branch).strip()
                or _git(main, "branch", "-r", "--list", f"origin/{branch}").strip())


def epic_worktree(main: Path, epic: str, branch: str) -> Path:
    """`.planning/worktrees/<epic>` on `branch`: reused when it exists on that branch, else checked out from the
    existing branch, else created from the default branch. Nothing is pushed. Raises ValueError for a worktree on
    another branch and as `worktrees` does, RuntimeError when git fails."""
    held = _worktree_branch(main, epic)
    if held is not None:
        if held != branch:
            raise ValueError(f"worktree .planning/worktrees/{epic} is on {held or 'a detached HEAD'}, not {branch}")
        return (main / ".planning/worktrees" / epic).resolve()
    if _exists(main, branch):
        return worktrees.checkout(main, epic, branch)
    return worktrees.create(main, epic, branch, base_ref=team_beads.default_branch(main, None))


def plan_worktree(main: Path, epic: str, branch: str) -> Path:
    """`.planning/worktrees/<epic>` on the team plan branch `branch` (`plan/<topic>`). A worktree on `spec/<topic>`,
    left by the spec stage, is removed first when `git status --porcelain` there is empty. Then the existing branch
    is checked out, or the branch is created from `origin/<default>` after `git fetch origin <default>`. Any other
    worktree is handled as `epic_worktree` does. Nothing is pushed. Raises ValueError for a spec worktree with
    uncommitted changes and as `epic_worktree` does, RuntimeError when git fails (a fetch failure first, before
    anything is removed)."""
    held = _worktree_branch(main, epic)
    spec_tree = held == f"spec/{branch.removeprefix('plan/')}"
    if held is not None and not spec_tree:
        return epic_worktree(main, epic, branch)
    if spec_tree and _git(main / ".planning/worktrees" / epic, "status", "--porcelain").strip():
        raise ValueError(f"spec worktree .planning/worktrees/{epic} has uncommitted changes")
    existing = _exists(main, branch)
    default = team_beads.default_branch(main, None)
    if not existing:
        try:
            _git(main, "fetch", "origin", default)
        except RuntimeError as error:
            raise RuntimeError(f"git fetch origin {default}: {error}") from error
    if spec_tree:
        worktrees.cleanup(main, epic)
    if existing:
        return worktrees.checkout(main, epic, branch)
    return worktrees.create(main, epic, branch, base_ref=f"origin/{default}")


def _branch(main: Path, team: TeamConfig | None, stage: str, epic: str, topic: str,
            record: Mapping[str, Any]) -> str:
    """The epic's branch: in team mode `spec/<topic>` when `requirement_confirmed` has a policy for the epic's kind,
    and at the plan stage `plan/<topic>` when the spec went through `spec/<topic>` and `plan_approved` has a policy;
    else `feat/<topic>`. A spec confirmed on `feat/<topic>` keeps its plan there, so the plan pull request carries
    the spec as well."""
    if team is not None and stage in (batch.SPEC, batch.PLAN):
        # A kind that cannot be read comes back as capability, the default policy.
        if has_policy("requirement_confirmed", team, epic_kind.lookup(main, epic, None, record)[0]):
            if stage == batch.SPEC:
                return f"spec/{topic}"
            if has_policy("plan_approved", team):
                return f"plan/{topic}"
    return f"feat/{topic}"


@dataclass(frozen=True)
class _Spec:
    path: str | None
    time: str | None
    topic: str
    ref: str | None = None


def _found(main: Path, epic: str, kind: str) -> tuple[str | None, str | None, str | None]:
    """The path, draft time, and ref of the epic's `kind` file, or three `None`. Raises ValueError for two files,
    and as `find_files` does."""
    files = find_files(main, epic, kind)
    if len(files) > 1:
        raise ValueError(f"two {kind}s name {epic}: {', '.join(path for path, _ in files)}")
    if not files:
        return None, None, None
    path, ref = files[0]
    return path, _git(main, "log", "-1", "--format=%cI", ref, "--", path).strip() or None, ref


def _spec(ctx: _Context, view: batch.EpicView, branches: frozenset[str]) -> _Spec:
    """The epic's spec, its draft time, and the topic. Raises ValueError for two specs, and as `find_files` does."""
    path, time, ref = _found(ctx.main, view.id, batch.SPEC)
    if path:
        return _Spec(path, time, _KINDS[batch.SPEC][1].fullmatch(Path(path).name).group(1), ref)
    mine = _worktree_branch(ctx.main, view.id)

    # No local branch holds a spec of this epic, so a branch with the topic is taken unless this epic's worktree
    # holds it. simplified: an `origin` branch is not searched for a spec, so it is taken even when it holds one.
    def taken(topic: str) -> bool:
        return any(branch in branches and branch != mine
                   for branch in (f"feat/{topic}", f"spec/{topic}", f"plan/{topic}"))

    return _Spec(None, None, batch.derive_topic(view.title, taken))


def _open_tqs(ctx: _Context, epic: str, spec: _Spec) -> list[tuple[str, str]]:
    """Each technical question of the spec without a `Decision:` line, as `(id, text)`. The epic's worktree holds
    the newest spec; else the main checkout, or the branch tip it was found on. Raises ValueError for a malformed
    section, OSError or RuntimeError when the spec cannot be read."""
    with tempfile.TemporaryDirectory() as folder:
        path = ctx.main / ".planning/worktrees" / epic / str(spec.path)
        if not path.is_file():
            path = ctx.main / str(spec.path)
            if spec.ref != "HEAD":
                path = Path(folder) / "spec.md"
                path.write_text(_git(ctx.main, "show", f"{spec.ref}:{spec.path}"), encoding="utf-8")
        questions, errors = technical_questions(path, spec.path)
        lines = path.read_text(encoding="utf-8").splitlines()
    if errors:
        raise ValueError(errors[0])
    return [(question.id, _TQ_TEXT.sub("", lines[question.line - 1], 1)) for question in questions
            if not question.decision]


def _inspect(ctx: _Context, view: batch.EpicView, branches: frozenset[str],
             stage: str) -> tuple[batch.EpicView, _Spec, str, list[tuple[str, str]]]:
    """The view with its spec (and plan), the topic, the step, and the open technical questions. Raises as `_spec`
    and `_open_tqs` do, and ValueError for a plan stage epic without a spec."""
    spec = _spec(ctx, view, branches)
    view = dataclasses.replace(view, spec=spec.path, spec_time=spec.time)
    if stage == batch.SPEC:
        return view, spec, batch.spec_step(view), []
    if spec.path is None:
        raise ValueError(f"no spec names {view.id}")
    plan, plan_time, _ = _found(ctx.main, view.id, batch.PLAN)
    tqs = _open_tqs(ctx, view.id, spec)
    view = dataclasses.replace(view, plan=plan, plan_time=plan_time, open_tqs=tuple(name for name, _ in tqs))
    return view, spec, batch.plan_step(view, lambda bead: _closed(ctx, bead)), tqs


def _stale_dependencies(ctx: _Context, view: batch.EpicView) -> list[str]:
    """One warning per blocker whose spec was committed after the epic's latest `requirement.confirmed` event."""
    confirmed = [event.timestamp for event in ctx.events
                 if event.event_type == "requirement.confirmed" and event.workflow_id == view.id]
    if not view.requirement_confirmed or not confirmed:
        return []
    at = confirmed[-1]  # the log is in order of writing
    warnings = []
    for blocker in view.blockers:
        try:
            _, time, _ = _found(ctx.main, blocker, batch.SPEC)
        except (ValueError, RuntimeError, OSError) as error:
            warnings.append(f"{view.id}: cannot read the spec of {blocker}: {error}")
            continue
        if time and batch.later(time, at):
            warnings.append(f"{view.id}: the spec of {blocker} changed after {view.id} was confirmed")
    return warnings


@contextlib.contextmanager
def _lock(main: Path) -> Iterator[None]:
    with contextlib.ExitStack() as stack:
        try:
            stack.enter_context(locking.file_lock(main / LOCK))
        except TimeoutError as error:
            raise BatchError("another batch prepare or close is running") from error
        yield


def _split(message: str) -> tuple[str, str]:
    """`<reason>; <next>` as the two parts."""
    reason, _, after = message.partition("; ")
    return reason, after


def _skipped(view: batch.EpicView, stage: str) -> dict[str, str] | None:
    held = batch.hold(view, stage)
    if held is not None:
        reason, after = _split(held[1]) if held[0] == "held" else held
        return {"epic": view.id, "reason": reason, "next": after}
    refused = batch.refusal(view, stage)
    if refused is not None:
        reason, after = _split(refused.removeprefix(f"{view.id}: "))
        return {"epic": view.id, "reason": reason, "next": after}
    return None


def _read(path: Path, what: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BatchError(f"cannot read {what}: {error}") from error


def _skill_file(skills: Path, name: str) -> str:
    path = Path(skills) / name
    if not path.is_file():
        raise BatchError(f"--skills {skills} has no {name}", 2)
    return _read(path, str(path))


def _rules(stage: str) -> dict[str, str]:
    try:
        folder = plugin_templates_dir() / "batch"
    except SpecsError as error:
        raise BatchError(str(error)) from error
    return {"drafter": _read(folder / f"{stage}-drafter.md", "the drafter rules"),
            "checker": _read(folder / "checker.md", "the checker rules")}


def _templates(main: Path) -> dict[str, str]:
    try:
        return {name: template_text(main, name) for name in TEMPLATES}
    except (SpecsError, OSError, UnicodeDecodeError) as error:
        raise BatchError(f"cannot read the spec templates: {error}") from error


def _routes(ctx: _Context) -> tuple[dict[str, str | None], dict[str, str | None]]:
    """The drafter on the strongest model at `high` effort, for its broad context and design judgement; the checker
    on the weakest at `low`, because it only reads citations."""
    try:
        catalog = catalog_for(ctx.config, ctx.harness)
    except KeyError:  # simplified: a harness without a catalog leaves both agents on their default route
        return {"model": None, "effort": None}, {"model": None, "effort": None}
    return ({"model": catalog.models[-1], "effort": "high" if "high" in catalog.efforts else None},
            {"model": catalog.models[0], "effort": "low" if "low" in catalog.efforts else None})


def _catalog(ctx: _Context) -> dict[str, list[str]]:
    try:
        catalog = catalog_for(ctx.config, ctx.harness)
    except KeyError:  # simplified: a harness without a catalog gives the plan drafter no route to choose from
        return {"models": [], "efforts": []}
    return {"models": list(catalog.models), "efforts": list(catalog.efforts)}


def _questions(view: batch.EpicView, stage: str, tqs: Sequence[tuple[str, str]] = ()) -> list[dict[str, Any]]:
    """The open questions of the epic: those of the stage, then each open technical question of the spec."""
    return [{"key": question.key, "text": question.text, "options": list(question.options),
             "rejected": question.rejected} for question in batch.open_questions(view.comments, stage)] + [
            {"key": name, "text": text, "options": [], "rejected": False} for name, text in tqs]


def _entry_of(ctx: _Context, stage: str, view: batch.EpicView, step: str, spec: _Spec, branch: str, worktree: Path,
              record: Mapping[str, Any], templates: Mapping[str, str | None], guide: str | None, today: str,
              technical: bool) -> dict[str, Any]:
    """The input of the drafter of one epic; `technical` tells whether the runner has a technical role."""
    drafter, checker = _routes(ctx)
    entry: dict[str, Any] = {
        "epic": view.id, "title": view.title, "text": str(record.get("description") or ""),
        "roadmap_entry": _entry(ctx, view.id),
        "comments": [item for item in view.comments if not _LEFT_OUT.match(str(item.get("text") or "").strip())],
        "answers": batch.answers(view.comments, stage), "corrections": batch.corrections(view.comments, stage),
        "step": step, "topic": spec.topic, "branch": branch, "worktree": str(worktree),
        "next_question": batch.next_number(view.comments, stage),
        "max_questions": project_settings(ctx.config).max_questions, "drafter": drafter, "checker": checker}
    if stage == batch.SPEC:
        output = f".planning/specs/{today}-{spec.topic}-design.md"
        entry.update({"file": spec.path, "output": output, "templates": templates, "points_guide": guide,
                      "technical": technical, "check": f"gin specs lint --spec {spec.path or output}"})
        return entry
    output = f".planning/plans/{today}-{spec.topic}.md"
    entry.update({"file": view.plan, "spec": spec.path, "output": output, "templates": templates,
                  "catalog": _catalog(ctx),
                  "check": f"gin orchestrate --plan {view.plan or output} --workflow-id {view.id} --check "
                           f"--repository {worktree}"})
    return entry


def _write_input(main: Path, stage: str, rules: Mapping[str, str], entry: Mapping[str, Any]) -> str:
    """Write the rules and the draft entry of one epic to its input file, which only the run holding the epic's
    label writes; return the absolute path."""
    path = main / RUNTIME / f"{entry['epic']}.{stage}.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, json.dumps({"rules": rules, "input": entry}, indent=2) + "\n")
    except OSError as error:
        raise BatchError(f"cannot write {path}: {error}") from error
    return str(path)


def _plan_skip(ctx: _Context, view: batch.EpicView, step: str) -> dict[str, str] | None:
    """Why an epic at a plan step is not drafted or shown: its plan is orchestrated, or a dependency is open."""
    if step == "orchestrated":
        return {"epic": view.id, "reason": "plan orchestrated", "next": f"/gin:execute {view.id}"}
    if step == "plan_waiting":
        waiting = ", ".join(batch.waiting_on(view, lambda bead: _closed(ctx, bead)))
        return {"epic": view.id, "reason": f"waiting on {waiting}", "next": f"/gin:batch-plan {view.id}"}
    return None


def prepare(root: Path, stage: str, ids: Sequence[str], skills: Path | None) -> dict[str, Any]:
    """The run's epics in `draft`, `pending`, `skipped`, and `failed`, each epic in exactly one, and `args`, the
    input of the `batch-draft` workflow. Raises BatchError before anything is written, or when the batch lock is
    held."""
    ctx = _context(root, stage)
    ids = list(dict.fromkeys(ids))
    for bead in ids:
        row = ctx.beads.get(bead) or {}
        if row.get("issue_type") != "epic" or row.get("status") not in _OPEN:
            raise BatchError(f"{bead} is not an open epic")
    team = team_for_repo(ctx.main)
    technical = True
    if team is not None:
        try:
            technical = team.technical(require_member(ctx.main, team))
        except TeamError as error:
            raise BatchError(str(error), 2) from error
    reference = POINTS_GUIDE if stage == batch.SPEC else PLAN_SCHEMA
    guide = _skill_file(skills, reference) if skills is not None else None
    try:
        (ctx.main / RUNTIME).mkdir(parents=True, exist_ok=True)  # the skill writes results_file here
    except OSError as error:
        raise BatchError(f"cannot create {RUNTIME}: {error}", 2) from error
    result: dict[str, Any] = {
        "stage": stage, "results_file": f"{RUNTIME}/{stage}.results.json",
        "in_session": execute._in_session(ctx.main, ctx.harness, False), "rules": _rules(stage),
        "draft": [], "pending": [], "skipped": [], "failed": [], "warnings": []}
    templates = _templates(ctx.main) if stage == batch.SPEC else {"plan-schema.md": guide}
    today = date.today().isoformat()
    chosen: list[tuple[batch.EpicView, str, _Spec, Mapping[str, Any], list[tuple[str, str]]]] = []
    with _lock(ctx.main):
        records = _records(ctx.main, ids)
        try:
            branches = _taken_branches(ctx.main)
        except RuntimeError as error:
            raise BatchError(str(error)) from error
        for bead in ids:
            view = _view(ctx, bead, records[bead])
            result["warnings"] += _stale_dependencies(ctx, view)
            skipped = _skipped(view, stage)
            if skipped is not None:
                result["skipped"].append(skipped)
                continue
            try:
                view, spec, step, tqs = _inspect(ctx, view, branches, stage)
            except (ValueError, RuntimeError, OSError) as error:
                result["failed"].append({"epic": bead, "cause": str(error)})
                continue
            skipped = _plan_skip(ctx, view, step)
            if skipped is not None:
                result["skipped"].append(skipped)
                continue
            chosen.append((view, step, spec, records[bead], tqs))
        if guide is None and any(step in batch.DRAFT_STEPS for _, step, _, _, _ in chosen):
            raise BatchError("drafting needs --skills DIR", 2)
        drafts: list[dict[str, Any]] = []  # the workflow's view of each `draft` entry
        for view, step, spec, record, tqs in chosen:
            try:
                branch = _branch(ctx.main, team, stage, view.id, spec.topic, record)
                make = plan_worktree if branch.startswith("plan/") else epic_worktree
                worktree = make(ctx.main, view.id, branch)
            except (ValueError, RuntimeError, BatchError) as error:
                result["failed"].append({"epic": view.id, "cause": str(error)})
                continue
            if step in PENDING_STEPS:
                result["pending"].append({"epic": view.id, "title": view.title, "step": step, "branch": branch,
                                          "worktree": str(worktree),
                                          "file": view.plan if stage == batch.PLAN else spec.path,
                                          "pr": batch.pr_url(view.comments, stage),
                                          "questions": _questions(view, stage, tqs)})
                continue
            entry = _entry_of(ctx, stage, view, step, spec, branch, worktree, record, templates, guide, today,
                              technical)
            try:  # the input file first, so an epic whose file cannot be written gets no label
                path = _write_input(ctx.main, stage, result["rules"], entry)
                _tracker(ctx.main, ["update", view.id, "--add-label", batch.DRAFTING])
            except (ValueError, RuntimeError, BatchError) as error:
                result["failed"].append({"epic": view.id, "cause": str(error)})
                continue
            result["draft"].append(entry)
            drafts.append({"epic": view.id, "worktree": entry["worktree"], "input_file": path,
                           "drafter": entry["drafter"], "checker": entry["checker"]})
    result["failed"].sort(key=lambda item: ids.index(item["epic"]))
    result["args"] = {"stage": stage, "draft": drafts, "pending": [item["epic"] for item in result["pending"]]}
    return result


def _group(view: batch.EpicView) -> str:
    return "active" if view.in_active_milestone else "roadmap" if "roadmap" in view.labels else "other"


def suggestions(root: Path, stage: str) -> list[dict[str, Any]]:
    """The epics ready for the stage, in `batch.suggest` order, each with its step and group; at the plan stage also
    `waiting_on` and `selectable`. Writes nothing."""
    ctx = _context(root, stage)
    epics = [_view(ctx, bead) for bead, row in ctx.beads.items()
             if row.get("issue_type") == "epic" and row.get("status") in _OPEN]
    ready = _settled if stage == batch.SPEC else _closed
    chosen = batch.suggest(epics, stage, lambda bead: ready(ctx, bead))
    records = _records(ctx.main, [view.id for view in chosen])
    try:
        branches = _taken_branches(ctx.main)
    except RuntimeError as error:
        raise BatchError(str(error)) from error
    found = []
    for listed in chosen:
        view = _view(ctx, listed.id, records[listed.id])
        try:
            view, _, step, _ = _inspect(ctx, view, branches, stage)
        except (ValueError, RuntimeError, OSError):
            step = "failed"  # prepare reports the cause
        item: dict[str, Any] = {"epic": view.id, "title": view.title, "step": step, "group": _group(view)}
        if stage == batch.PLAN:
            item["waiting_on"] = (batch.waiting_on(view, lambda bead: _closed(ctx, bead))
                                  if step == "plan_waiting" else [])
            item["selectable"] = step != "plan_waiting"
        found.append(item)
    return found


def _ancestor(main: Path, sha: str, branch: str) -> bool:
    """True when `sha` is reachable from `branch`; an unknown commit is not."""
    try:
        done = subprocess.run(["git", "merge-base", "--is-ancestor", sha, branch], cwd=main, capture_output=True,
                              check=False, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        raise BatchError(f"git merge-base: {error}") from error
    return done.returncode == 0


def _refusal(ctx: _Context, stage: str, item: Mapping[str, Any]) -> str | None:
    """Why a drafted epic fails: a commit off its branch, or a file outside its worktree or failing its check (spec
    lint, or `gin orchestrate --check` for a plan)."""
    epic = item["epic"]
    worktree = ctx.main / ".planning/worktrees" / epic
    branch = _worktree_branch(ctx.main, epic)
    if branch is None:
        return f"worktree .planning/worktrees/{epic} is missing"
    for sha in item["commits"]:
        # A drafter may report `<sha> <subject>`; the sha is the first token.
        if not _ancestor(ctx.main, (sha.split() or [""])[0], branch):
            return f"commit {sha} is not on {branch}"
    check = "orchestrate --check" if stage == batch.PLAN else "spec lint"
    if not item["file"]:
        return f"{check}: no file reported"
    path = (worktree / item["file"]).resolve()
    if not path.is_relative_to(worktree.resolve()):
        return f"{check}: {item['file']} is outside the worktree"
    try:
        if stage == batch.PLAN:
            checked, code = orchestrate.run(worktree.resolve(), path, epic, actor=None, check=True, no_worktrees=False,
                                            start=worktree.resolve(), emit=lambda line: None)
            return f"{check}: {(checked.get('diagnostics') or [f'exit {code}'])[0]}" if code else None
        errors = lint_design_spec(path, worktree.resolve())
    except (OSError, UnicodeDecodeError) as error:
        return f"{check}: cannot read {item['file']}: {error}"
    return f"spec lint: {errors[0]}" if errors else None


def _counts(questions: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """The measurement of a draft: `evidence` counts the claims the drafter made, so a rejected citation is in
    `evidence` and `citations_rejected`, and the checker's move to `asked` puts it in `asked` as well."""
    rejected = sum(1 for item in questions if item["rejected"])
    return {"evidence": sum(1 for item in questions if item["class"] == "evidence") + rejected,
            "assumed": sum(1 for item in questions if item["class"] == "assumed"),
            "asked": sum(1 for item in questions if item["class"] == "asked"), "citations_rejected": rejected}


def _record(ctx: _Context, stage: str, item: Mapping[str, Any],
            record: Mapping[str, Any]) -> tuple[str | None, str | None]:
    """Write the comments of one reported epic. Returns `("failed", cause)`, `("too_large", None)`, or
    `(None, None)`."""
    epic = item["epic"]
    cause = (item["cause"] or "no cause reported") if item["state"] == "failed" else _refusal(ctx, stage, item)
    if cause is not None:
        _tracker(ctx.main, ["comments", "add", epic, f"[gin batch] {stage}: failed {cause}"])
        return "failed", cause
    asked = [entry for entry in item["questions"] if entry["class"] == "asked"]
    if len(asked) > project_settings(ctx.config).max_questions:
        _tracker(ctx.main, ["update", epic, "--add-label", batch.TOO_LARGE])
        _tracker(ctx.main, ["comments", "add", epic, f"[gin batch] {stage}: too large, split"])
        return "too_large", None
    comments = tuple(record.get("comments") or ())
    number = batch.next_number(comments, stage)
    answered = {answer["question"].removesuffix(batch.REJECTED).strip() for answer in batch.answers(comments, stage)}
    for entry in asked:
        if entry["tq"] is not None or entry["text"].strip() in answered:
            continue
        text = entry["text"] + (batch.REJECTED if entry["rejected"] else "")
        _tracker(ctx.main, ["comments", "add", epic, batch.question_comment(stage, number, text, entry["options"])])
        number += 1
    _tracker(ctx.main, ["comments", "add", epic, batch.measurement_comment(stage, _counts(item["questions"]))])
    return None, None


def _summary(path: Path, heading: str) -> str:
    """The first three non-empty lines of the section `heading`, each cut at 160 characters, on one line."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    found: list[str] = []
    inside = False
    for line in lines:
        if line.startswith("## "):
            inside = line.strip() == heading
        elif inside and line.strip():
            found.append(line.strip()[:160])
    return " ".join(found[:3])


def _show(ctx: _Context, stage: str, ids: Sequence[str]) -> tuple[list[dict[str, Any]], list[dict[str, Any]],
                                                                   list[dict[str, str]]]:
    """The open questions and the review rows of `ids`, derived from fresh reads, and the epics whose spec search
    failed."""
    records = _records(ctx.main, list(ids))
    branches = _taken_branches(ctx.main)
    questions: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    failed: list[dict[str, str]] = []
    plan = stage == batch.PLAN
    for epic in ids:
        view = _view(ctx, epic, records[epic])
        try:
            view, spec, step, tqs = _inspect(ctx, view, branches, stage)
        except (ValueError, RuntimeError, OSError) as error:
            failed.append({"epic": epic, "cause": str(error)})
            continue
        if step == f"{stage}_questions":
            questions.extend({"epic": epic, **question} for question in _questions(view, stage, tqs))
        elif step == f"{stage}_review":
            counts = batch.latest_measurement(view.comments, stage)
            file = view.plan if plan else spec.path
            worktree = ctx.main / ".planning/worktrees" / epic
            row = {"epic": epic, "step": step, "file": file,
                   "summary": _summary(worktree / file, "## Objective" if plan else "## Goal and scope"),
                   "assumptions": counts["assumed"] if counts else None,
                   "citations": counts["evidence"] - counts["citations_rejected"] if counts else None}
            if plan:
                row["approvals"] = _approvals(worktree / file)
            rows.append(row)
    return questions, rows, failed


def _approvals(path: Path) -> list[str]:
    try:
        return batch.approvals(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return []


def _open_epics(ctx: _Context, ids: Sequence[str]) -> list[str]:
    ids = list(dict.fromkeys(ids))
    for bead in ids:
        row = ctx.beads.get(bead) or {}
        if row.get("issue_type") != "epic" or row.get("status") not in _OPEN:
            raise BatchError(f"{bead} is not an open epic")
    return ids


def close(root: Path, stage: str, summary: Mapping[str, Any] | None, epics: Sequence[str]) -> dict[str, Any]:
    """Close a run, or with no `summary` only show the epics `epics`. Raises BatchError (code 2 for an invalid
    summary) before anything is written, or when the batch lock is held. The result holds `stage`, `view`
    (`questions` or `review`), `questions`, `review`, `failed`, and `too_large`."""
    if summary is not None:
        try:
            batch_schemas.validate_summary(summary)
        except ValueError as error:
            raise BatchError(str(error), 2) from error
        if summary["stage"] != stage:
            raise BatchError(f"the summary is for stage {summary['stage']}, not {stage}", 2)
    ctx = _context(root, stage)
    reported = list(summary["epics"]) if summary else []
    ids = _open_epics(ctx, [*epics, *(item["epic"] for item in reported), *(summary["pending"] if summary else [])])
    failed: list[dict[str, str]] = []
    too_large: list[str] = []
    if summary is not None:
        with _lock(ctx.main):
            records = _records(ctx.main, ids)
            for item in reported:
                outcome, cause = _record(ctx, stage, item, records[item["epic"]])
                if outcome == "failed":
                    failed.append({"epic": item["epic"], "cause": str(cause)})
                elif outcome == "too_large":
                    too_large.append(item["epic"])
                _tracker(ctx.main, ["update", item["epic"], "--remove-label", batch.DRAFTING])
    out_of_view = {item["epic"] for item in failed} | set(too_large)
    questions, rows, unreadable = _show(ctx, stage, [bead for bead in ids if bead not in out_of_view])
    return {"stage": stage, "view": "questions" if questions else "review", "questions": questions,
            "review": rows, "failed": failed + unreadable, "too_large": too_large}


def abandon(root: Path, ids: Sequence[str]) -> list[str]:
    """Remove `batch:drafting` from each epic that has it, and nothing else; returns those it was removed from.
    Raises BatchError for an id that is no bead."""
    ctx = _context(root, batch.SPEC)
    ids = list(dict.fromkeys(ids))
    for bead in ids:
        if bead not in ctx.beads:
            raise BatchError(f"{bead} is not a bead")
    with _lock(ctx.main):
        removed = [bead for bead, record in _records(ctx.main, ids).items()
                   if batch.DRAFTING in (record.get("labels") or [])]
        for bead in removed:
            _tracker(ctx.main, ["update", bead, "--remove-label", batch.DRAFTING])
    return removed


def batch_report(root: Path, ids: Sequence[str]) -> dict[str, Any]:
    """`batch.report` of the given beads, or of every epic, open or closed, with a `[gin batch]` comment when none are
    given: `close` and the batch skills write these comments on epics only, so only the epics with comments (or a row
    without `comment_count`) are read."""
    ctx = _context(root, batch.SPEC)
    ids = list(dict.fromkeys(ids))
    for bead in ids:
        if bead not in ctx.beads:
            raise BatchError(f"{bead} is not a bead")
    records = _records(ctx.main, ids or [bead for bead, row in ctx.beads.items()
                                         if row.get("issue_type") == "epic" and row.get("comment_count") != 0])
    return batch.report({bead: record.get("comments") or [] for bead, record in records.items()
                         if ids or any("[gin batch]" in str(item.get("text")) for item in record.get("comments") or [])})


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gin batch")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("prepare")
    item.add_argument("--stage", required=True, choices=(batch.SPEC, batch.PLAN))
    item.add_argument("--suggest", action="store_true")
    item.add_argument("ids", nargs="*", metavar="ID")
    item.add_argument("--skills", type=Path, default=None, metavar="DIR")
    item.add_argument("--json", action="store_true")
    item.add_argument("--repository", type=Path, default=None)
    done = sub.add_parser("close")
    done.add_argument("--stage", choices=(batch.SPEC, batch.PLAN))
    what = done.add_mutually_exclusive_group(required=True)
    what.add_argument("--results", type=Path, metavar="FILE")
    what.add_argument("--epics", nargs="+", metavar="ID")
    what.add_argument("--abandon", nargs="+", metavar="ID")
    done.add_argument("--json", action="store_true")
    done.add_argument("--repository", type=Path, default=None)
    page = sub.add_parser("page")
    page.add_argument("--close", required=True, type=Path, metavar="FILE")
    page.add_argument("--summary", type=Path, default=None, metavar="FILE")
    page.add_argument("--translations", type=Path, default=None, metavar="FILE")
    page.add_argument("--out", required=True, type=Path, metavar="FILE")
    read_back = sub.add_parser("answers")
    read_back.add_argument("--close", required=True, type=Path, metavar="FILE")
    read_back.add_argument("--db", required=True, type=Path, metavar="FILE")
    summed = sub.add_parser("report")
    summed.add_argument("ids", nargs="*", metavar="ID")
    summed.add_argument("--json", action="store_true")
    summed.add_argument("--repository", type=Path, default=None)
    return parser


def _print(result: Mapping[str, Any]) -> None:
    for name in ("draft", "pending"):
        for entry in result[name]:
            print(f"{entry['epic']}: {entry['step']}")
    for entry in result["skipped"]:
        print(f"{entry['epic']}: {entry['reason']}; {entry['next']}")
    for entry in result["failed"]:
        print(f"{entry['epic']}: failed {entry['cause']}")
    for warning in result["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)


def _print_close(result: Mapping[str, Any]) -> None:
    stage = result["stage"]
    if result["view"] == "questions":
        print(batch.question_list([(item["epic"], batch.Question(item["key"].rpartition("-")[0],
                                                                  int(item["key"].rpartition("-")[2]),
                                                                  item["text"], tuple(item["options"])))
                                   for item in result["questions"]]))
    elif result["review"]:
        print(batch.review_table(result["review"], stage))
    for epic in result["too_large"]:
        print(f"{epic}: too large, split")
    for item in result["failed"]:
        print(f"{item['epic']}: failed {item['cause']}")


def _print_report(result: Mapping[str, Any]) -> None:
    columns = ("runs", "evidence", "assumed", "asked", "citations_rejected", "corrected", "answers_changed")
    rows = [(f"{epic} {stage}", counts) for epic, stages in result["epics"].items() for stage, counts in stages.items()]
    rows += [(f"stage {stage}", counts) for stage, counts in result["stages"].items()]
    rows.append(("Total", result["total"]))
    print("| Scope | " + " | ".join(columns) + " |")
    print("|" + "---|" * (len(columns) + 1))
    for name, counts in rows:
        print(f"| {name} | " + " | ".join(str(counts[column]) for column in columns) + " |")


def _results(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise BatchError(f"cannot read {path}: {error}", 2) from error


def _close_main(args: argparse.Namespace, root: Path) -> int:
    if args.abandon:
        removed = abandon(root, args.abandon)
        for epic in args.abandon:
            print(f"{epic}: {'abandoned' if epic in removed else 'not held'}")
        return 0
    if args.stage is None:
        raise BatchError("close needs --stage", 2)
    summary = _results(args.results) if args.results else None
    result = close(root, args.stage, summary, args.epics or [])
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_close(result)
    return 0


def _page_main(args: argparse.Namespace) -> int:
    """Render the answers page of a close result, with the drafter's notes of `--summary`, to `--out`; reads no
    repository."""
    close = _results(args.close)
    try:
        listed = batch_page.questions(close)
        drafted = (batch_page.drafts(_results(args.summary), close["stage"], listed) if args.summary
                   else batch_page.NO_DRAFTS)
        vietnamese = (batch_page.translations(_results(args.translations), listed, drafted)
                      if args.translations else None)
    except ValueError as error:
        raise BatchError(str(error), 2) from error
    try:
        template = plugin_templates_dir() / "batch" / "answers-page.html"
    except SpecsError as error:
        raise BatchError(str(error)) from error
    html = batch_page.render(_read(template, "the answers page template"), listed, close["stage"], drafted,
                             vietnamese)
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html, encoding="utf-8")
    except OSError as error:
        raise BatchError(f"cannot write {args.out}: {error}") from error
    print(args.out)
    return 0


def _answers_main(args: argparse.Namespace) -> int:
    """Print the reply lines of the answers the page saved; reads no repository."""
    try:
        lines = batch_page.reply_lines(batch_page.questions(_results(args.close)), _results(args.db))
    except ValueError as error:
        raise BatchError(str(error), 2) from error
    for line in lines:
        print(line)
    return 0


def main(argv: Sequence[str]) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command in ("page", "answers"):
        try:
            return _page_main(args) if args.command == "page" else _answers_main(args)
        except BatchError as error:
            print(f"error: {error}", file=sys.stderr)
            return error.code
    if args.command == "prepare" and args.suggest == bool(args.ids):
        parser.error("give --suggest or epic ids")
    root = workspace.repository_root(args.repository)
    try:
        if args.command == "close":
            return _close_main(args, root)
        if args.command == "report":
            result = batch_report(root, args.ids)
            print(json.dumps(result, indent=2)) if args.json else _print_report(result)
            return 0
        if args.suggest:
            found = suggestions(root, args.stage)
            if args.json:
                print(json.dumps({"stage": args.stage, "suggestions": found}, indent=2))
            for item in [] if args.json else found:
                print(f"{item['epic']}: {item['step']} ({item['group']}) {item['title']}")
            return 0
        result = prepare(root, args.stage, args.ids, args.skills)
    except BatchError as error:
        print(f"error: {error}", file=sys.stderr)
        return error.code
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print(result)
    return 0
