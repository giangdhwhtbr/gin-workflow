"""`gin reviewer` (agent-facing): the review route and ordered reviewer routes; exit 2 when none."""

from __future__ import annotations

import argparse
from collections.abc import Iterable, Mapping, Sequence
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import uuid
from typing import Any

from .catalog import Catalog, DEFAULT_CATALOGS, catalog_for, map_route, route_diagnostics, tier_of
from .checkout import main_checkout
from .configuration import ConfigValidationError, load_effective_config
from .events import WorkflowEvent, WorkflowEventStore
from .models import EffectiveConfig, WorkflowCoreError
from .project import project_settings
from .team import load_team
from . import close_guard, feature_branch, lifecycle_cli, tasks, workspace


MODES = ("self_check", "independent")
VERDICTS = ("approved", "changes_requested")
REVIEW_COMPLETED = "review.completed"


class ReviewerError(Exception):
    """The reviewer routes cannot be determined (exit 2)."""


def is_docs(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return "skills" not in parts and (path.endswith(".md") or parts[:1] == ("docs",))


def review_route(
    catalog: Catalog,
    model: str,
    effort: str | None,
    changed: Sequence[str],
) -> tuple[str, str | None, str | None]:
    """Raise a low model to the next model when the diff changes anything but documentation."""
    code = [path for path in changed if not is_docs(path)]
    if tier_of(catalog, model) == "low" and code and len(catalog.models) > 1:
        return (catalog.models[1], effort, "non-docs files changed")
    return (model, effort, None)


def review_mode(
    catalog: Catalog,
    model: str,
    effort: str | None,
    changed: Sequence[str],
    *,
    team: bool,
    ledger: bool,
) -> str:
    """`self_check` for a docs-only diff or the weakest model at low effort; never in team mode or with the ledger."""
    if team or ledger:
        return "independent"
    if changed and all(is_docs(path) for path in changed):
        return "self_check"
    if tier_of(catalog, model) == "low" and effort == "low":
        return "self_check"
    return "independent"


def is_approved(event: WorkflowEvent) -> bool:
    payload = event.payload or {}
    return payload.get("spec") == "approved" and payload.get("code") == "approved"


def reviews(events: Iterable[WorkflowEvent], task_id: str | None, workflow_id: str | None = None) -> list[WorkflowEvent]:
    """The `review.completed` events of one track in log order, or the branch-scope events of one workflow."""
    found = [event for event in events if event.event_type == REVIEW_COMPLETED]
    if task_id is not None:
        return [event for event in found if event.task_id == task_id]
    return [event for event in found if (event.payload or {}).get("scope") == "branch" and event.workflow_id == workflow_id]


def cycles_used(events: Iterable[WorkflowEvent], task_id: str | None, workflow_id: str | None = None) -> int:
    """Reviews since the last approved one; an approved review ends a run of cycles."""
    used = 0
    for event in reviews(events, task_id, workflow_id):
        used = 0 if is_approved(event) else used + 1
    return used


def _events_path(root: Path) -> Path:
    return main_checkout(root) / ".agent-workflow" / "runtime" / "events.jsonl"


def _read_events(root: Path) -> list[WorkflowEvent]:
    """The log of the main checkout; a missing log holds no event and is not created."""
    path = _events_path(root)
    try:
        return WorkflowEventStore(path).read_all() if path.exists() else []
    except (WorkflowCoreError, OSError) as error:
        raise ReviewerError(f"cannot read {path}: {error}") from error


def route(
    root: Path,
    base: str,
    *,
    model: str,
    effort: str | None = None,
    implementer: str,
    config: EffectiveConfig,
    worktree: Path | None = None,
    task_id: str | None = None,
    head: str | None = None,
) -> dict[str, Any]:
    """`head` is the tip of a branch review: the diff ends there, and the mode is `independent`."""
    if worktree is not None and not worktree.is_dir():
        raise ReviewerError(f"--worktree {worktree} is not a directory")
    diff = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...{head or 'HEAD'}"],
        cwd=worktree or root,
        capture_output=True,
        text=True,
        check=False,
    )
    if diff.returncode != 0:
        raise ReviewerError(f"git diff {base}...{head or 'HEAD'} failed: {diff.stderr.strip()}")

    warnings: list[str] = []
    config_dict = config.to_dict() if hasattr(config, "to_dict") else dict(config)
    harness = config.harness or implementer
    for name in (harness, implementer):
        if name not in DEFAULT_CATALOGS:
            raise ReviewerError(f"unknown harness: {name}")
    # --model/--effort are the implementer's route, in the implementer's catalog.
    catalog = catalog_for(config_dict, implementer)
    diagnostics = route_diagnostics(catalog, model, effort)
    if diagnostics:
        raise ReviewerError("; ".join(diagnostics))

    cycle = None
    if task_id is not None:
        used = cycles_used(_read_events(root), task_id)
        limit = project_settings(config_dict).max_cycles
        if used >= limit:
            raise ReviewerError(
                f"{task_id} has used {used} of {limit} review cycles (routing.review.max_cycles); "
                "ask the user how to continue"
            )
        cycle = used + 1

    changed = diff.stdout.splitlines()
    mode = "independent" if head is not None else review_mode(
        catalog,
        model,
        effort,
        changed,
        team=load_team(config_dict) is not None,
        ledger=project_settings(config_dict).review_ledger,
    )
    model, effort, reason = review_route(catalog, model, effort, changed)

    actor_id = (
        f"reviewer:{harness}:session-{uuid.uuid4().hex[:8]}"
        if implementer == harness
        else f"reviewer:{harness}"
    )
    route_model, route_effort = (
        (model, effort)
        if harness == implementer
        else map_route(catalog, catalog_for(config_dict, harness), model, effort)
    )
    routes = [
        {
            "provider": harness,
            "model": route_model,
            "effort": route_effort,
            "actor_id": actor_id,
        }
    ]
    document = {
        "model": model,
        "effort": effort,
        "reason": reason,
        "mode": mode,
        "warnings": warnings,
        "routes": routes,
    }
    if cycle is not None:
        document["cycle"] = cycle
    return document


def _git_head(cwd: Path) -> str:
    try:
        done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, check=False)
    except OSError as error:
        raise ReviewerError(f"git rev-parse HEAD failed: {error}") from error
    if done.returncode != 0:
        raise ReviewerError(f"git rev-parse HEAD failed: {done.stderr.strip()}")
    return done.stdout.strip()


def _track_epic(root: Path, task_id: str) -> str:
    """The epic of a track: the bead's parent, the bead itself when it has none."""
    shown, cause = tasks.query_result(root, ["show", task_id])
    if cause and ("not found" not in cause or cause == "bd not found"):
        raise ReviewerError(f"tracker unavailable: {cause}")
    record = shown[0] if isinstance(shown, list) and len(shown) == 1 else shown
    if cause or not isinstance(record, Mapping):
        raise ReviewerError(f"unknown task {task_id}")
    return str(record.get("parent") or task_id)


def _ready_workflow(events: Iterable[WorkflowEvent], matches) -> str | None:
    """The workflow of the latest `orchestration.ready` event whose payload `matches`."""
    return next((event.workflow_id for event in reversed(list(events))
                 if event.event_type == "orchestration.ready" and isinstance(event.payload, Mapping)
                 and matches(event.payload)), None)


def _evidence_branch(payload: Mapping[str, Any]) -> str:
    parts = str(payload.get("evidence", "")).split(";")
    return parts[2].strip() if len(parts) == 3 else ""


def _branch_workflow(known: Sequence[WorkflowEvent], checkout: Path, workflow_id: str | None) -> str:
    """The workflow of a branch review: `--workflow-id`, else the one whose evidence names the checked-out branch."""
    branch = workspace.branch(checkout)
    workflow = workflow_id or (branch and _ready_workflow(known, lambda payload: _evidence_branch(payload) == branch))
    if not workflow:
        raise ReviewerError("cannot find the workflow of this branch; pass --workflow-id <id>")
    return workflow


def _branch_target(root: Path, checkout: Path, workflow_id: str | None, *, team: bool) -> tuple[str, str]:
    """The workflow id and the commit of a branch review: the tip of the workflow's feature branch, read in `checkout`;
    in team mode the HEAD of `checkout`."""
    known = _read_events(root)
    workflow = _branch_workflow(known, checkout, workflow_id)
    if team:
        return workflow, _git_head(checkout)
    try:
        branch = feature_branch.resolve(root, checkout, workflow, known)
    except feature_branch.FeatureBranchError as error:
        raise ReviewerError(str(error)) from error
    parsed = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{branch}^{{commit}}"], cwd=checkout,
                            capture_output=True, text=True, check=False)
    if parsed.returncode:
        raise ReviewerError(f"feature branch {branch} does not exist in {checkout}")
    return workflow, parsed.stdout.strip()


def record(
    root: Path,
    *,
    task_id: str | None,
    mode: str,
    spec: str,
    code: str,
    actor: str,
    workflow_id: str | None = None,
    worktree: Path | None = None,
    checkout: Path | None = None,
) -> dict[str, Any]:
    """Append one `review.completed` event with the next cycle of the track (`task_id`) or of the branch. A branch
    review records the tip of the feature branch, read in `checkout`; an explicit `worktree` records its own HEAD."""
    if mode not in MODES or spec not in VERDICTS or code not in VERDICTS:
        raise ReviewerError("mode, spec, or code is not a known value")
    if worktree is not None and not worktree.is_dir():
        raise ReviewerError(f"--worktree {worktree} is not a directory")
    try:
        config = load_effective_config(root).to_dict()
    except (OSError, ConfigValidationError) as error:
        raise ReviewerError(str(error)) from error
    if mode == "self_check":
        if task_id is None:
            raise ReviewerError("a branch review is done by an agent; self_check is not allowed")
        if load_team(config) is not None:
            raise ReviewerError("self_check is not allowed in team mode")
        if project_settings(config).review_ledger:
            raise ReviewerError("self_check is not allowed with the review ledger")
    if task_id is not None:
        head = _git_head(worktree or checkout or close_guard.bead_worktree(root, task_id) or root)
        epic = _track_epic(root, task_id)
        workflow = workflow_id or _ready_workflow(_read_events(root), lambda payload: payload.get("epic") == epic) or epic
    elif worktree is not None:  # resolved before the store is opened, so a refusal creates nothing
        head = _git_head(worktree)
        workflow = _branch_workflow(_read_events(root), worktree, workflow_id)
    else:
        workflow, head = _branch_target(root, checkout or root, workflow_id, team=load_team(config) is not None)
    try:
        store = lifecycle_cli._get_event_store(root)
        with store.transaction() as tx:
            cycle = cycles_used(tx.events, task_id, workflow) + 1
            event = WorkflowEvent.create(
                event_type=REVIEW_COMPLETED, workflow_id=workflow, task_id=task_id, actor=actor,
                payload={"task_id": task_id, "scope": "track" if task_id else "branch", "mode": mode,
                         "spec": spec, "code": code, "cycle": cycle, "actor": actor, "head": head},
                idempotency_key=f"{task_id or 'branch'}:{REVIEW_COMPLETED}:{cycle}:{head}")
            tx.append(event)
    except (WorkflowCoreError, OSError, ValueError) as error:
        raise ReviewerError(f"cannot write {_events_path(root)}: {error}") from error
    return {"status": "recorded", "event_id": event.event_id, "workflow_id": workflow, "task_id": task_id,
            "scope": "track" if task_id else "branch", "mode": mode, "spec": spec, "code": code,
            "cycle": cycle, "head": head}


def _record_main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="gin reviewer record")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--task-id")
    target.add_argument("--branch", action="store_true")
    parser.add_argument("--mode", required=True, choices=MODES)
    parser.add_argument("--spec", required=True, choices=VERDICTS)
    parser.add_argument("--code", required=True, choices=VERDICTS)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--workflow-id", default=None)
    parser.add_argument("--repository", type=Path, default=None)
    parser.add_argument("--worktree", type=Path, default=None)
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    root = workspace.repository_root(args.repository).resolve()
    worktree = args.worktree.resolve() if args.worktree else None
    # The root of a workspace child's checkout is the workspace root; read the branch where the command runs.
    checkout = workspace.current(Path.cwd()).checkout if args.repository is None else None
    try:
        result = record(root, task_id=args.task_id, mode=args.mode, spec=args.spec, code=args.code,
                        actor=args.actor, workflow_id=args.workflow_id, worktree=worktree, checkout=checkout)
    except ReviewerError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(argv) if argv is not None else sys.argv[1:]
    if arguments[:1] == ["record"]:
        return _record_main(arguments[1:])
    parser = argparse.ArgumentParser(prog="gin reviewer")
    parser.add_argument("--base", required=True)
    parser.add_argument("--implementer", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--effort", default=None)
    parser.add_argument("--repository", type=Path, default=None)
    parser.add_argument("--worktree", type=Path, default=None)
    parser.add_argument("--task-id", default=None)
    parser.add_argument("--branch", action="store_true")
    parser.add_argument("--workflow-id", default=None)
    parser.add_argument("--json", action="store_true")

    try:
        args = parser.parse_args(arguments)
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    if args.branch and (args.task_id or args.worktree):
        print("error: --branch cannot be combined with --task-id or --worktree", file=sys.stderr)
        return 2
    if args.workflow_id and not args.branch:
        print("error: --workflow-id applies only to --branch", file=sys.stderr)
        return 2
    given = args.repository
    args.repository = workspace.repository_root(args.repository)
    root = args.repository.resolve()
    try:
        config = load_effective_config(root)
    except (OSError, ConfigValidationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    try:
        worktree = args.worktree.resolve() if args.worktree else None
        head = None
        if args.branch:
            worktree = (workspace.current(Path.cwd()).checkout if given is None else None) or root
            _, head = _branch_target(root, worktree, args.workflow_id, team=load_team(config.to_dict()) is not None)
        payload = route(
            root,
            args.base,
            model=args.model,
            effort=args.effort,
            implementer=args.implementer,
            config=config,
            worktree=worktree,
            task_id=args.task_id,
            head=head,
        )
    except ReviewerError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
