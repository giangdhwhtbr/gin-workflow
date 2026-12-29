"""`gin ship batch`: list, check, or merge several finished workflows."""

from __future__ import annotations

import argparse
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from . import ship, tasks
from .checkout import main_checkout
from .feature_branch import approved_plan, integration, of_workflow
from .lifecycle_cli import _recorded_epic, delivery_gates
from .prep import tracks_of


@dataclass(frozen=True)
class Finished:
    workflow_id: str
    epic: str
    title: str
    branch: str
    checkout: Path | None
    base: str


def finished(root: Path) -> list[Finished]:
    """The workflows whose implementation is complete and that are not shipped, oldest `orchestration.ready` first.
    One tracker query serves them all."""
    main_root = main_checkout(root)
    events = ship._events(main_root)
    ready: dict[str, str] = {}
    for event in events:
        if event.event_type == "orchestration.ready":
            ready[event.workflow_id] = event.timestamp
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
    found: list[Finished] = []
    for workflow_id in sorted(ready, key=lambda wid: ready[wid]):
        epic = _recorded_epic(events, workflow_id)
        record = beads.get(epic)
        if record is None:
            continue
        tracks = tracks_of(children.get(epic, []))
        gates = delivery_gates(tracks, record, events, workflow_id)
        if not gates["implementation_complete"] or gates["shipped"]:
            continue
        branch = of_workflow(main_root, events, workflow_id, standalone_bead="" if tracks else epic)
        checkout = ship.checkout_of(main_root, branch) if branch else None
        planned = integration(approved_plan(events, (main_root,), workflow_id)).get("base")
        try:
            base = ship._base(checkout or main_root, None, planned)
        except ship.ShipError:
            base = "unknown"
        found.append(Finished(workflow_id, epic, str(record.get("title") or ""), branch, checkout, base))
    return found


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


def main(argv: Sequence[str]) -> int:
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    as_json = args.format == "json"
    if args.action != "list":
        return _fail(as_json, args.action, "not implemented yet", "")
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
