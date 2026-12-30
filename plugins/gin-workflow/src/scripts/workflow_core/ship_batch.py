"""`gin ship batch`: list, check, or merge several finished workflows."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Callable, Collection, Mapping, Sequence
import contextlib
from dataclasses import dataclass, field, replace
import io
import json
import os
from pathlib import Path
import shutil
import sys
from typing import Any

from . import ship, specs, tasks, workspace
from .checkout import main_checkout
from .configuration import ConfigValidationError
from .feature_branch import approved_plan, integration, of_workflow
from .hooks import verify
from .lifecycle_cli import _recorded_epic, delivery_gates
from .prep import tracks_of
from .team import team_for_repo


@dataclass(frozen=True)
class Finished:
    workflow_id: str
    epic: str
    title: str
    branch: str
    checkout: Path | None
    base: str


def _scan(root: Path, wanted: Collection[str] | None = None) -> list[tuple[Finished, Mapping[str, bool]]]:
    """(row, delivery gates) of each workflow with an `orchestration.ready` event, oldest first: the finished ones,
    or with `wanted` the workflows it names, finished or not. One tracker query serves them all."""
    main_root = main_checkout(root)
    events = ship._events(main_root)
    ready: dict[str, str] = {}
    for event in events:
        if event.event_type == "orchestration.ready":
            ready[event.workflow_id] = event.timestamp
    if wanted is not None:
        ready = {workflow_id: stamp for workflow_id, stamp in ready.items() if workflow_id in wanted}
    if not ready:
        return []
    rows, cause = tasks.query_result(main_root, ["list", "--all", "--limit", "0"])
    if cause or not isinstance(rows, list):
        raise ship.ShipError(f"tracker unavailable: {cause or 'no list'}", ship.TRACKER_NEXT)
    beads = {str(row["id"]): row for row in rows if isinstance(row, Mapping) and row.get("id")}
    children: dict[str, list[Mapping]] = defaultdict(list)
    for row in beads.values():
        if row.get("parent"):
            children[str(row["parent"])].append(row)
    found: list[tuple[Finished, Mapping[str, bool]]] = []
    for workflow_id in sorted(ready, key=lambda wid: ready[wid]):
        epic = _recorded_epic(events, workflow_id)
        record = beads.get(epic)
        if record is None:
            continue
        tracks = tracks_of(children.get(epic, []))
        gates = delivery_gates(tracks, record, events, workflow_id)
        if wanted is None and (not gates["implementation_complete"] or gates["shipped"]):
            continue
        branch = of_workflow(main_root, events, workflow_id, standalone_bead="" if tracks else epic)
        checkout = ship.checkout_of(main_root, branch) if branch else None
        planned = integration(approved_plan(events, (main_root,), workflow_id)).get("base")
        try:
            base = ship._base(checkout or main_root, None, planned)
        except ship.ShipError:
            base = "unknown"
        found.append((Finished(workflow_id, epic, str(record.get("title") or ""), branch, checkout, base), gates))
    return found


def finished(root: Path) -> list[Finished]:
    """The workflows whose implementation is complete and that are not shipped, oldest `orchestration.ready` first.
    One tracker query serves them all."""
    return [row for row, _ in _scan(root)]


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=("text", "json"), default="text")
    common.add_argument("--repository", type=Path, default=None)
    parser = argparse.ArgumentParser(prog="gin ship batch")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list", parents=[common], help="list the finished workflows; writes nothing")
    for name, help_text in (("check", "check several finished workflows together; writes nothing"),
                            ("merge", "merge several finished workflows into the base, in order")):
        sub = commands.add_parser(name, parents=[common], help=help_text)
        sub.add_argument("--workflow-id", action="append", default=[])
        sub.add_argument("--base", help="the branch to integrate into")
        if name == "merge":
            sub.add_argument("--actor", help="who records shipped for a standalone bead")
    return parser


def _fail(as_json: bool, action: str, cause: str, next_step: str) -> int:
    if as_json:
        print(json.dumps({"status": "error", "subcommand": f"batch {action}", "cause": cause, "next": next_step},
                         indent=2, sort_keys=True))
    else:
        print(f"error: {cause}", file=sys.stderr)
        if next_step:
            print(f"next: {next_step}", file=sys.stderr)
    return 2


TRIAL_PREFIX = "ship-batch-trial-"
MODE_NEXT = "/gin:ship <id> for each workflow"
AGAIN = "run the same gin ship batch command again"
ALREADY_DONE = "already done"


@dataclass
class Item:
    """One workflow of a batch, in the given order. `steps` holds its check steps, then its merge steps."""
    workflow_id: str
    branch: str
    checkout: Path | None
    status: str                # "checked" | "merged" | "already done" | "failed" | "not checked" | "not merged"
    merge_commit: str = ""
    steps: list[ship.StepResult] = field(default_factory=list)
    context: ship.Context | None = None

    def failure(self) -> ship.StepResult | None:
        return next((step for step in reversed(self.steps) if step.status == "failed"), None)

    def as_json(self) -> dict[str, Any]:
        return {"workflow_id": self.workflow_id, "branch": self.branch or None,
                "checkout": str(self.checkout) if self.checkout else None, "status": self.status,
                "merge_commit": self.merge_commit or None, "steps": [ship._step_json(step) for step in self.steps]}


@dataclass
class _Batch:
    action: str                # "check" | "merge"
    args: argparse.Namespace
    steps: list[ship.StepResult] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    merging: bool = False      # the merges started: the text report follows an exit 2 too

    @property
    def as_json(self) -> bool:
        return self.args.format == "json"

    @property
    def active(self) -> list[Item]:
        return [item for item in self.items if item.status != ALREADY_DONE]

    def emit(self, result: ship.StepResult) -> None:
        """A batch step, printed as `gin ship` prints a step, with its own `cause:` and `next:` lines."""
        self.steps.append(result)
        if self.as_json:
            return
        first, *rest = result.detail.splitlines() or [""]
        print(f"{result.status} {result.name}" + (f": {first}" if first else ""))
        for line in rest:
            print(f"  {line}")
        if result.status == "failed":
            print(f"cause: {result.cause}")
            print(f"next: {result.next}")
        sys.stdout.flush()

    def item_emitter(self, item: Item) -> Callable[[ship.StepResult], None]:
        """An item's step lines as `gin ship` prints them, indented by two spaces."""
        inner = ship._text_emitter()

        def emit(result: ship.StepResult) -> None:
            item.steps.append(result)
            if self.as_json:
                return
            printed = io.StringIO()
            with contextlib.redirect_stdout(printed):
                inner(result)
            for line in printed.getvalue().splitlines():
                print(f"  {line}")
            sys.stdout.flush()

        return emit

    def header(self, item: Item) -> None:
        if not self.as_json:
            print(f"item {item.workflow_id}: {item.branch} in {item.checkout}")
            sys.stdout.flush()

    def context(self, item: Item) -> ship.Context:
        namespace = argparse.Namespace(subcommand=self.action, workflow_id=item.workflow_id, base=self.args.base,
                                       lane=None, repository=item.checkout, format=self.args.format)
        if self.action == "merge":
            namespace.actor = self.args.actor
        return ship.resolve_context(item.checkout, namespace)

    def run(self) -> int:
        start = Path(self.args.repository) if self.args.repository is not None else Path.cwd()
        if not start.is_dir():
            raise ship.ShipError(f"{start} is not a directory")
        if team_for_repo(workspace.repository_root(self.args.repository)) is not None:
            raise ship.ShipError(f"gin ship batch {self.action} does not handle team mode", MODE_NEXT)
        if workspace.locate(start).workspace is not None:
            raise ship.ShipError(f"gin ship batch {self.action} does not handle a workspace", MODE_NEXT)
        main_root = main_checkout(start.resolve())
        self.collect(main_root)
        if not self.active:
            return 0
        base = self.base()
        if self.checks():
            return 1
        tree, ran = self.trial(main_root, base)
        if not tree:
            return 1
        if self.action == "check":
            return 0
        return self.merge(tree if ran else "")

    def collect(self, main_root: Path) -> None:
        """`items`: each id once, two or more, each finished or shipped, with a branch that a checkout holds."""
        ids = list(self.args.workflow_id)
        if len(ids) < 2:
            raise ship.ShipError("a batch needs two or more --workflow-id values", "gin ship check --workflow-id <id>")
        repeated = sorted({workflow_id for workflow_id in ids if ids.count(workflow_id) > 1})
        if repeated:
            raise ship.ShipError(f"--workflow-id {', '.join(repeated)} is given more than once",
                                 "pass each workflow once")
        rows = {row.workflow_id: (row, gates) for row, gates in _scan(main_root, set(ids))}
        waiting = "not checked" if self.action == "check" else "not merged"
        for workflow_id in ids:
            row, gates = rows.get(workflow_id, (None, {}))
            if row is not None and gates.get("shipped"):
                self.items.append(Item(workflow_id, row.branch, row.checkout, ALREADY_DONE))
                continue
            if row is None or not gates.get("implementation_complete"):
                raise ship.ShipError(f"{workflow_id} is not finished",
                                     "gin ship batch list names the finished workflows")
            if not row.branch:
                raise ship.ShipError(f"the feature branch of {workflow_id} is unknown", f"/gin:ship {workflow_id}")
            if not ship._exists(main_root, row.branch):
                raise ship.ShipError(f"{row.branch} does not exist", f"gin ship close --workflow-id {workflow_id} "
                                                                     "--evidence <merge commit> when it was merged")
            if row.checkout is None:
                raise ship.ShipError(f"{row.branch} of {workflow_id} is checked out nowhere",
                                     f"git worktree add .planning/worktrees/{workflow_id} {row.branch}")
            if row.checkout.resolve() == main_root.resolve() and self.active:
                # The `base` step of the first merge checks out the base in the main checkout.
                raise ship.ShipError(
                    f"{row.branch} of {workflow_id} is checked out in the main checkout {main_root}, where only the "
                    "first item to merge may be",
                    f"list {workflow_id} first, or git -C {main_root} checkout {row.base} and git worktree add "
                    f".planning/worktrees/{workflow_id} {row.branch}")
            self.items.append(Item(workflow_id, row.branch, row.checkout, waiting))
        for item in self.active:
            item.context = self.context(item)
            if self.action == "merge":
                ship.refuse(item.context, "merge")
        self.emit(ship.StepResult("items", "ok", "\n".join(
            f"{item.workflow_id}: " + (ALREADY_DONE if item.status == ALREADY_DONE else
                                       f"{item.branch} in {item.checkout}") for item in self.items)))

    def base(self) -> str:
        bases = {item.workflow_id: item.context.base for item in self.active}
        if len(set(bases.values())) > 1:
            raise ship.ShipError("the items have different bases: " + ", ".join(
                f"{workflow_id} {base}" for workflow_id, base in bases.items()),
                "pass --base <branch>, or ship the items of each base in their own batch")
        base = next(iter(bases.values()))
        self.emit(ship.StepResult("base", "ok", base))
        return base

    def checks(self) -> int:
        """`checks`: `gin ship check` of each item in its checkout, in order; the first failure stops the batch."""
        for item in self.active:
            self.header(item)
            results, code = ship.run_steps(item.context, ship.steps_for(item.context, "check", False),
                                           self.item_emitter(item))
            failed = results[-1] if code else None
            if failed is None and not any(row["option"] == "merge" for row in ship.options_for(item.context)):
                failed = ship.StepResult("merge option", "failed", "no merge option",
                                         cause="gin ship check offers no merge option",
                                         next=f"/gin:ship {item.workflow_id}")
                item.steps.append(failed)
            if failed is not None:
                item.status = "failed"
                self.emit(ship.StepResult(
                    "checks", "failed", f"{item.workflow_id} failed",
                    cause=f"{item.workflow_id}: {failed.cause}" if failed.name == "merge option" else
                    f"{item.workflow_id}: {failed.name}: {failed.cause}", next=failed.next))
                return 1
            if self.action == "check":
                item.status = "checked"
        self.emit(ship.StepResult("checks", "ok", f"checked {', '.join(i.workflow_id for i in self.active)}"))
        return 0

    def trial(self, main_root: Path, base: str) -> tuple[str, bool]:
        """`trial` and `trial checks` in a detached worktree at the base, removed before anything else runs:
        (the trial tree, whether the verify commands ran on it); ("", False) after a failure."""
        _remove_trials(main_root)
        tree_root = main_root / ".planning/worktrees" / f"{TRIAL_PREFIX}{os.getpid()}"
        try:
            added = ship._git(main_root, "worktree", "add", "--detach", str(tree_root), base)
            if added.returncode:
                self.emit(ship.StepResult("trial", "failed", f"no trial worktree at {base}",
                                          cause=(added.stderr or added.stdout).strip(),
                                          next=f"fix the cause, then {AGAIN}"))
                return "", False
            result, tree = self.trial_merges(tree_root, base)
            self.emit(result)
            if result.status == "failed":
                return "", False
            result = self.trial_checks(tree_root, tree)
            self.emit(result)
            if result.status == "failed":
                return "", False
            return tree, result.status == "ok"
        finally:
            _remove_trials(main_root)

    def trial_merges(self, trial: Path, base: str) -> tuple[ship.StepResult, str]:
        """Each item's feature branch, then its unmerged track branches, in order, under a fixed identity: the
        trial's commits are discarded."""
        merged: list[str] = []
        done: list[str] = []
        for item in self.active:
            for name in (item.branch, *ship.track_branches(item.context)):
                merging = ship._git(trial, "-c", "user.name=gin", "-c", "user.email=gin@localhost", "merge",
                                    "--no-edit", name)
                if merging.returncode:
                    files = ship._conflicts(trial)
                    ship._git(trial, "merge", "--abort")
                    cause = (f"{item.workflow_id}: merging {name} conflicts in {files}; merged before it: "
                             f"{', '.join(done) or 'none'}") if files else \
                        f"{item.workflow_id}: merging {name} failed: {(merging.stderr or merging.stdout).strip()}"
                    return ship.StepResult(
                        "trial", "failed", f"{name} does not merge", cause=cause,
                        next=f"make {name} merge with {', '.join(merged) or base} on its feature branch, or ship "
                             f"{item.workflow_id} alone; then {AGAIN}"), ""
                merged.append(name)
            done.append(item.workflow_id)
        tree = ship._git(trial, "rev-parse", "HEAD^{tree}").stdout.strip()
        return ship.StepResult("trial", "ok", f"merged {', '.join(merged)} into {base}; tree {tree}"), tree

    def trial_checks(self, trial: Path, tree: str) -> ship.StepResult:
        run_at = self.active[0].context.run_at
        if run_at == "host":
            return ship.StepResult("trial checks", "skipped", f"verify.run_at is {run_at}")
        # Nothing is recorded: `batch check` writes no event.
        with ship._stdout_to_stderr():
            code = verify(trial, "pre-push", record=False)
        if code:
            return ship.StepResult("trial checks", "failed", "the verify commands failed",
                                   cause=f"the verify commands exited {code} on the trial tree {tree}; their output "
                                         "is on stderr",
                                   next=f"fix the failure on the feature branch it comes from, then {AGAIN}")
        return ship.StepResult("trial checks", "ok", f"the verify commands passed on the trial tree {tree[:12]}")

    def merge(self, tree: str) -> int:
        """`gin ship merge` of each item in its checkout, in order, with a fresh context; the first failure stops."""
        self.merging = True
        for item in self.active:
            context = self.context(item)
            item.context = context = replace(context, batch_trial=tree) if tree else context
            self.header(item)
            results, code = ship.run_steps(context, ship.steps_for(context, "merge", False), self.item_emitter(item))
            if code:
                item.status = "failed"
                return 1
            merged = next((result for result in results if result.name == "merge"), None)
            item.status = ALREADY_DONE if merged is not None and merged.detail.startswith(ALREADY_DONE) else "merged"
            item.merge_commit = context.found.get("merge commit") or ship.merge_commit(context)
        return 0

    def report(self) -> None:
        for item in self.items:
            if item.status == "merged":
                print(f"{item.workflow_id}: merged {item.merge_commit}")
                continue
            print(f"{item.workflow_id}: {item.status}")
            failure = item.failure() if item.status == "failed" else None
            if failure is not None:
                print(f"  cause: {failure.cause}")
                print(f"  next: {failure.next}")

    def finish(self, code: int) -> int:
        if self.as_json:
            print(json.dumps({"status": "failed" if code else "ok", "subcommand": f"batch {self.action}",
                              "steps": [ship._step_json(step) for step in self.steps],
                              "items": [item.as_json() for item in self.items],
                              "done": [item.workflow_id for item in self.items
                                       if item.status in ("merged", ALREADY_DONE)]}, indent=2, sort_keys=True))
        else:
            self.report()
        return code

    def error(self, cause: str, next_step: str) -> int:
        """Exit 2, as `gin ship` prints it; once the merges started, the text report comes first."""
        if self.as_json:
            print(json.dumps({"status": "error", "subcommand": f"batch {self.action}", "cause": cause,
                              "next": next_step, "steps": [ship._step_json(step) for step in self.steps],
                              "items": [item.as_json() for item in self.items]}, indent=2, sort_keys=True))
            return 2
        if self.merging:
            self.report()
        return _fail(False, self.action, cause, next_step)


def _remove_trials(main_root: Path) -> None:
    """Remove every `.planning/worktrees/ship-batch-trial-*`, a leftover of a killed run included, then prune."""
    holder = main_root / ".planning/worktrees"
    listed = ship._git(main_root, "worktree", "list", "--porcelain").stdout.splitlines()
    paths = {Path(line.removeprefix("worktree ")) for line in listed if line.startswith("worktree ")}
    paths = {path for path in paths if path.parent == holder and path.name.startswith(TRIAL_PREFIX)}
    paths |= set(holder.glob(f"{TRIAL_PREFIX}*")) if holder.is_dir() else set()
    for path in sorted(paths):
        ship._git(main_root, "worktree", "remove", "--force", str(path))
        if path.exists():  # a directory git does not list
            shutil.rmtree(path, ignore_errors=True)
    ship._git(main_root, "worktree", "prune")


def main(argv: Sequence[str]) -> int:
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    as_json = args.format == "json"
    if args.action != "list":
        batch = _Batch(args.action, args)
        try:
            code = batch.run()
        except (ship.ShipError, ConfigValidationError, workspace.WorkspaceError, specs.SpecsError, OSError) as error:
            cause, next_step = (error.cause, error.next) if isinstance(error, ship.ShipError) else (str(error), "")
            return batch.error(cause, next_step)
        return batch.finish(code)
    try:
        items = finished(Path(args.repository) if args.repository is not None else Path.cwd())
    except ship.ShipError as error:
        return _fail(as_json, "list", error.cause, error.next)
    if as_json:
        print(json.dumps({"status": "ok", "subcommand": "batch list", "workflows": [
            {"workflow_id": item.workflow_id, "epic": item.epic, "title": item.title,
             "branch": item.branch or None, "checkout": str(item.checkout) if item.checkout else None,
             "base": item.base} for item in items]}, indent=2, sort_keys=True))
    elif not items:
        print("no finished workflow")
    else:
        for item in items:
            print(f"{item.workflow_id} {item.epic} {item.branch or 'unknown'} "
                  f"{item.checkout or 'none'} {item.base}: {item.title}")
    return 0
