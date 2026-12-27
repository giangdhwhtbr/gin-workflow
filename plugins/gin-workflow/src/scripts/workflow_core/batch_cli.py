"""`gin batch prepare`: the epics of one batch discuss run, each with its step, and the input of the `batch-draft`
workflow. Exit 0 ok, 1 refused or failed, 2 usage.

`--suggest` lists the epics ready to discuss and writes nothing. With ids, `prepare` takes the batch lock, gives each
epic to draft, or at a question or review step, its worktree `.planning/worktrees/<epic>` on `feat/<topic>`, and
labels each epic to draft `batch:drafting`. An error of one epic fails that epic only; it gets no comment."""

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
from typing import Any, Iterator, Mapping, Sequence

from . import (batch, checkout, execute, lifecycle_cli, locking, milestone, orchestrate, roadmap_file, schedule,
               schedule_cli, tasks, team_beads, workspace, worktrees)
from .catalog import catalog_for
from .configuration import ConfigValidationError, resolve_effective_config
from .events import WorkflowEvent
from .project import project_settings
from .project_detect import detect_project
from .specs import SpecsError, plugin_templates_dir, template_text
from .team import load_team

LOCK = ".agent-workflow/runtime/batch.lock"
RUNTIME = ".agent-workflow/runtime/batch"
POINTS_GUIDE = "roadmap/references/story-points.md"
TEMPLATES = ("design-spec.md", "user-story.md")
PENDING_STEPS = frozenset({"spec_questions", "spec_review"})
_OPEN = ("open", "in_progress")
_KINDS = {"spec": (".planning/specs/", re.compile(r"\d{4}-\d{2}-\d{2}-(.+)-design\.md")),
          "plan": (".planning/plans/", re.compile(r"\d{4}-\d{2}-\d{2}-(.+)\.md"))}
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
    if stage != batch.SPEC:
        raise BatchError("--stage plan comes with part 2", 2)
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
    if load_team(cfg) is not None:
        raise BatchError("batch discuss in team mode comes with part 2")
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
    return (ctx.beads.get(bead) or {}).get("status") == "closed" or schedule._recorded_gates(ctx.snapshot, bead)[0]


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
    """The `feat/*` and `spec/*` branches that exist locally or on `origin`, named without `origin/`: a topic must
    not reuse one, because `epic_worktree` checks out an `origin` branch as well."""
    listed = _git(main, "for-each-ref", "--format=%(refname)", "refs/heads/feat", "refs/heads/spec",
                  "refs/remotes/origin/feat", "refs/remotes/origin/spec").split()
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


def epic_worktree(main: Path, epic: str, branch: str) -> Path:
    """`.planning/worktrees/<epic>` on `branch`: reused when it exists on that branch, else checked out from the
    existing branch, else created from the default branch. Nothing is pushed. Raises ValueError for a worktree on
    another branch and as `worktrees` does, RuntimeError when git fails."""
    held = _worktree_branch(main, epic)
    if held is not None:
        if held != branch:
            raise ValueError(f"worktree .planning/worktrees/{epic} is on {held or 'a detached HEAD'}, not {branch}")
        return (main / ".planning/worktrees" / epic).resolve()
    local = _git(main, "branch", "--list", branch).strip()
    if local or _git(main, "branch", "-r", "--list", f"origin/{branch}").strip():
        return worktrees.checkout(main, epic, branch)
    return worktrees.create(main, epic, branch, base_ref=team_beads.default_branch(main, None))


@dataclass(frozen=True)
class _Spec:
    path: str | None
    time: str | None
    topic: str


def _spec(ctx: _Context, view: batch.EpicView, branches: frozenset[str]) -> _Spec:
    """The epic's spec, its draft time, and the topic. Raises ValueError for two specs, and as `find_files` does."""
    files = find_files(ctx.main, view.id, batch.SPEC)
    if len(files) > 1:
        raise ValueError(f"two specs name {view.id}: {', '.join(path for path, _ in files)}")
    if files:
        path, ref = files[0]
        time = _git(ctx.main, "log", "-1", "--format=%cI", ref, "--", path).strip() or None
        return _Spec(path, time, _KINDS[batch.SPEC][1].fullmatch(Path(path).name).group(1))
    mine = _worktree_branch(ctx.main, view.id)

    # No local branch holds a spec of this epic, so a branch with the topic is taken unless this epic's worktree
    # holds it. simplified: an `origin` branch is not searched for a spec, so it is taken even when it holds one.
    def taken(topic: str) -> bool:
        return any(branch in branches and branch != mine for branch in (f"feat/{topic}", f"spec/{topic}"))

    return _Spec(None, None, batch.derive_topic(view.title, taken))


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


def _skipped(view: batch.EpicView) -> dict[str, str] | None:
    held = batch.hold(view, batch.SPEC)
    if held is not None:
        reason, after = _split(held[1]) if held[0] == "held" else held
        return {"epic": view.id, "reason": reason, "next": after}
    refused = batch.refusal(view, batch.SPEC)
    if refused is not None:
        reason, after = _split(refused.removeprefix(f"{view.id}: "))
        return {"epic": view.id, "reason": reason, "next": after}
    return None


def _read(path: Path, what: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise BatchError(f"cannot read {what}: {error}") from error


def _points_guide(skills: Path) -> str:
    path = Path(skills) / POINTS_GUIDE
    if not path.is_file():
        raise BatchError(f"--skills {skills} has no {POINTS_GUIDE}", 2)
    return _read(path, str(path))


def _rules() -> dict[str, str]:
    try:
        folder = plugin_templates_dir() / "batch"
    except SpecsError as error:
        raise BatchError(str(error)) from error
    return {"drafter": _read(folder / "spec-drafter.md", "the drafter rules"),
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


def _questions(view: batch.EpicView) -> list[dict[str, Any]]:
    return [{"key": question.key, "text": question.text, "options": list(question.options),
             "rejected": question.rejected} for question in batch.open_questions(view.comments, batch.SPEC)]


def prepare(root: Path, stage: str, ids: Sequence[str], skills: Path | None) -> dict[str, Any]:
    """The run's epics in `draft`, `pending`, `skipped`, and `failed`, each epic in exactly one. Raises BatchError
    before anything is written, or when the batch lock is held."""
    ctx = _context(root, stage)
    ids = list(dict.fromkeys(ids))
    for bead in ids:
        row = ctx.beads.get(bead) or {}
        if row.get("issue_type") != "epic" or row.get("status") not in _OPEN:
            raise BatchError(f"{bead} is not an open epic")
    guide = _points_guide(skills) if skills is not None else None
    result: dict[str, Any] = {
        "stage": stage, "results_file": f"{RUNTIME}/{stage}.results.json",
        "in_session": execute._in_session(ctx.main, ctx.harness, False), "rules": _rules(),
        "draft": [], "pending": [], "skipped": [], "failed": [], "warnings": []}
    templates = _templates(ctx.main)
    drafter, checker = _routes(ctx)
    max_questions = project_settings(ctx.config).max_questions
    today = date.today().isoformat()
    chosen: list[tuple[batch.EpicView, str, _Spec, Mapping[str, Any]]] = []
    with _lock(ctx.main):
        records = _records(ctx.main, ids)
        try:
            branches = _taken_branches(ctx.main)
        except RuntimeError as error:
            raise BatchError(str(error)) from error
        for bead in ids:
            view = _view(ctx, bead, records[bead])
            skipped = _skipped(view)
            if skipped is not None:
                result["skipped"].append(skipped)
                continue
            try:
                spec = _spec(ctx, view, branches)
            except (ValueError, RuntimeError, OSError) as error:
                result["failed"].append({"epic": bead, "cause": str(error)})
                continue
            view = dataclasses.replace(view, spec=spec.path, spec_time=spec.time)
            chosen.append((view, batch.spec_step(view), spec, records[bead]))
        if guide is None and any(step in batch.DRAFT_STEPS for _, step, _, _ in chosen):
            raise BatchError("drafting needs --skills DIR", 2)
        for view, step, spec, record in chosen:
            branch = f"feat/{spec.topic}"
            try:
                worktree = epic_worktree(ctx.main, view.id, branch)
                if step in batch.DRAFT_STEPS:
                    _tracker(ctx.main, ["update", view.id, "--add-label", batch.DRAFTING])
            except (ValueError, RuntimeError, BatchError) as error:
                result["failed"].append({"epic": view.id, "cause": str(error)})
                continue
            if step in PENDING_STEPS:
                result["pending"].append({"epic": view.id, "title": view.title, "step": step, "branch": branch,
                                          "worktree": str(worktree), "file": spec.path,
                                          "questions": _questions(view)})
                continue
            output = f".planning/specs/{today}-{spec.topic}-design.md"
            result["draft"].append({
                "epic": view.id, "title": view.title, "text": str(record.get("description") or ""),
                "roadmap_entry": _entry(ctx, view.id),
                "comments": [item for item in view.comments
                             if not _LEFT_OUT.match(str(item.get("text") or "").strip())],
                "answers": batch.answers(view.comments, batch.SPEC),
                "corrections": batch.corrections(view.comments, batch.SPEC),
                "step": step, "topic": spec.topic, "branch": branch, "worktree": str(worktree), "file": spec.path,
                "output": output, "templates": templates, "points_guide": guide,
                "next_question": batch.next_number(view.comments, batch.SPEC), "max_questions": max_questions,
                "technical": True, "check": f"gin specs lint --spec {spec.path or output}",
                "drafter": drafter, "checker": checker})
    result["failed"].sort(key=lambda item: ids.index(item["epic"]))
    return result


def _group(view: batch.EpicView) -> str:
    return "active" if view.in_active_milestone else "roadmap" if "roadmap" in view.labels else "other"


def suggestions(root: Path, stage: str) -> list[dict[str, str]]:
    """The epics ready to discuss, in `batch.suggest` order, each with its step and group. Writes nothing."""
    ctx = _context(root, stage)
    epics = [_view(ctx, bead) for bead, row in ctx.beads.items()
             if row.get("issue_type") == "epic" and row.get("status") in _OPEN]
    chosen = batch.suggest(epics, batch.SPEC, lambda bead: _settled(ctx, bead))
    records = _records(ctx.main, [view.id for view in chosen])
    try:
        branches = _taken_branches(ctx.main)
    except RuntimeError as error:
        raise BatchError(str(error)) from error
    found = []
    for listed in chosen:
        view = _view(ctx, listed.id, records[listed.id])
        try:
            spec = _spec(ctx, view, branches)
            step = batch.spec_step(dataclasses.replace(view, spec=spec.path, spec_time=spec.time))
        except (ValueError, RuntimeError, OSError):
            step = "failed"  # prepare reports the cause
        found.append({"epic": view.id, "title": view.title, "step": step, "group": _group(view)})
    return found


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


def main(argv: Sequence[str]) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.suggest == bool(args.ids):
        parser.error("give --suggest or epic ids")
    root = workspace.repository_root(args.repository)
    try:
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
