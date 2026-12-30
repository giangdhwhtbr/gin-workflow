"""`gin schedule`: the queue of unattended work. Exit 0 ok, 1 refused or failed, 2 usage."""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path
import sys
import threading
from typing import Any, Callable, Mapping, Sequence

from . import execute, lifecycle_cli, orchestrate, schedule, tasks, team as team_core, workspace
from .checkout import main_checkout
from .events import WorkflowEvent

_HEADINGS = {"unattended": "Unattended", "needs_you": "Needs you", "waiting": "Waiting", "queued": "Queued",
             "blocked": "Blocked"}
_SHOW_HEADINGS = {"order": "Order", "finished": "Finished", "waiting": "Waiting", "stale": "Stale"}
_COMMENT_BATCH = 10  # beads per `bd show`, so a slow tracker answers within the 60 s limit of one call
_SLOW_READ_SECONDS = 5


class ScheduleError(Exception):
    """Refused or failed request: exit 1."""


def _tracker(root: Path, argv: Sequence[str]) -> Any:
    try:
        return orchestrate._tracker(root, argv)
    except orchestrate.OrchestrateError as error:
        raise ScheduleError(str(error)) from error


def _workflow_id(events: Sequence[WorkflowEvent], epic: str) -> str:
    """The workflow of the latest `orchestration.ready` event that names the epic, else the epic id."""
    found = epic
    for event in events:
        payload = event.payload if isinstance(event.payload, Mapping) else {}
        if event.event_type == "orchestration.ready" and payload.get("epic") == epic:
            found = event.workflow_id
    return found


def _member(root: Path) -> str | None:
    checkout = main_checkout(root)
    try:
        team = team_core.team_for_repo(checkout)
        return team_core.require_member(checkout, team).email if team is not None else None
    except team_core.TeamError as error:
        raise ScheduleError(str(error)) from error


def _comments(root: Path, rows: Sequence[Mapping[str, Any]]) -> dict[str, Sequence[Any]]:
    """The comments of each bead that has some; a row without `comment_count` is read too."""
    ids = [str(row["id"]) for row in rows if row.get("comment_count") != 0]
    found: dict[str, Sequence[Any]] = {}
    for start in range(0, len(ids), _COMMENT_BATCH):
        shown = _tracker(root, ["show", *ids[start:start + _COMMENT_BATCH], "--include-comments"])
        for record in shown if isinstance(shown, list) else [shown]:
            found[str(record["id"])] = record.get("comments") or []
    return found


def _needs_detail(args: argparse.Namespace, row: Mapping[str, Any]) -> bool:
    """Whether the subcommand uses more of this bead than its `bd list` row."""
    if args.command == "list":
        return True
    if args.command == "add":
        return row["id"] in args.ids
    if args.command in ("show", "goal"):  # they place a queued standalone bead by its row alone
        return row.get("issue_type") == "epic" and schedule.QUEUED in schedule._labels(row)
    return False


def snapshot(root: Path, detailed: Callable[[Mapping[str, Any]], bool] = lambda row: True) -> schedule.Snapshot:
    """Every bead, and for the open items `detailed` accepts: the gates and track selection of an epic, the comments
    of a standalone bead, and whether it is ready."""
    rows = _tracker(root, ["list", "--all", "--limit", "0"])
    if not isinstance(rows, list):
        raise ScheduleError("the task backend is unavailable")
    beads = {str(row["id"]): row for row in rows if isinstance(row, Mapping) and row.get("id")}
    try:
        events = orchestrate._events(root)
    except orchestrate.OrchestrateError as error:
        raise ScheduleError(str(error)) from error
    gates: dict[str, schedule.Gates] = {}
    selections: dict[str, execute.Selection] = {}
    open_rows = {bead: row for bead, row in beads.items() if row.get("status") in ("open", "in_progress")}
    wanted = {bead for bead, row in open_rows.items() if row.get("issue_type") == "epic" and detailed(row)}
    wanted |= {str(row["parent"]) for row in open_rows.values()
               if row.get("issue_type") != "epic" and str(row.get("parent") or "") in beads}
    for bead in wanted:
        workflow_id = _workflow_id(events, bead)
        state = lifecycle_cli._process_gate_state(events, workflow_id)
        has_event = any(event.workflow_id == workflow_id for event in events)
        gates[bead] = schedule.Gates(workflow_id if has_event else None, bool(state["requirement_confirmed"]),
                                     bool(state["plan_approved"]), bool(state["orchestration_ready"]))
    shot = schedule.Snapshot(beads, gates, {}, {}, frozenset(), None)
    items = {bead: row for bead, row in open_rows.items() if schedule._is_item(shot, bead) and detailed(row)}
    standalone = [row for row in items.values() if row.get("issue_type") != "epic"]
    comments = _comments(root, standalone)
    ready = tasks.query(root, ["ready", "--limit", "0"]) if standalone else []
    runnable = {str(row["id"]) for row in ready if isinstance(row, Mapping) and row.get("id")} \
        if isinstance(ready, list) else set()
    status: dict[str, Any] = {bead: row.get("status") for bead, row in beads.items()}
    for bead, row in items.items():
        if row.get("issue_type") == "epic":
            if gates[bead].orchestration_ready:
                workflow_id = _workflow_id(events, bead)
                try:
                    selections[bead] = execute.selection(root, workflow_id)
                except execute.PrepareError as error:
                    selections[bead] = execute.Selection(workflow_id, bead, (), (), (), None, None,
                                                         str(error))
        elif row.get("status") == "in_progress" and all(
                orchestrate._blocker_closed(root, dep, status) for dep in schedule._depends_on(shot, bead)):
            runnable.add(bead)
    return dataclasses.replace(shot, selections=selections, comments=comments, runnable_beads=frozenset(runnable),
                               member=_member(root))


def _line(item: schedule.Item) -> str:
    return f"{item.id} {item.kind} {item.title} — {item.reason}" + (f" → {item.next}" if item.next else "")


def _print_groups(groups: Mapping[str, Sequence[schedule.Item]], headings: Mapping[str, str]) -> None:
    for name, heading in headings.items():
        if groups[name]:
            print(heading)
            for item in groups[name]:
                print(f"  {_line(item)}")


def _minutes(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid integer: {text!r}") from None
    if value < 5:
        raise argparse.ArgumentTypeError("must be 5 or more")
    return value


def _status(root: Path, fmt: str) -> int:
    """Read-only: it never creates the runtime folder or replaces an unreadable state file."""
    from . import schedule_install, schedule_runner  # they import this module

    folder = schedule_runner.runtime_dir(root)
    try:
        state = schedule_runner._checked(json.loads((folder / "state.json").read_text(encoding="utf-8")))
    except (OSError, ValueError):
        state = schedule_runner._empty_state()
    report = {"timer": schedule_install.installed_timer(root),
              "running": (folder / "run.lock").exists() and schedule_runner.is_running(root),
              "resets_at": state["resets_at"], "resets_source": state["resets_source"],
              "last_step": state["last_step"]}
    if fmt == "json":
        print(json.dumps(report, indent=2))
        return 0
    timer, last = report["timer"], report["last_step"]
    print(f"timer: {timer['unit']} every {timer['every_minutes']} minutes" if timer else "timer: none")
    print(f"running: {'yes' if report['running'] else 'no'}")
    print(f"usage limit: until {report['resets_at']} ({report['resets_source']})" if report["resets_at"]
          else "usage limit: none")
    print(f"last step: {last.get('item')} {last.get('outcome')} ({last.get('started')}, log {last.get('log')})"
          if last else "last step: none")
    return 0


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    parser = argparse.ArgumentParser(prog="gin schedule")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("list", "show"):
        item = sub.add_parser(name, parents=[common])
        item.add_argument("--format", choices=("text", "json"), default="text")
    for name in ("add", "remove"):
        sub.add_parser(name, parents=[common]).add_argument("ids", nargs="+", metavar="ID")
    item = sub.add_parser("block", parents=[common])
    item.add_argument("id")
    item.add_argument("--cause", required=True)
    sub.add_parser("goal", parents=[common])
    sub.add_parser("tick", parents=[common]).add_argument("--permissions", choices=("auto", "allowlist"),
                                                          default="auto")
    item = sub.add_parser("install", parents=[common])
    item.add_argument("--every", type=_minutes, default=15, metavar="MINUTES")
    item.add_argument("--permissions", choices=("auto", "allowlist"), default="auto")
    item.add_argument("--remove", action="store_true")
    sub.add_parser("status", parents=[common]).add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _update(root: Path, bead: str, *flags: str) -> None:
    _tracker(root, ["update", bead, *flags])


def _add(root: Path, shot: schedule.Snapshot, ids: Sequence[str]) -> int:
    accepted, refused = schedule.check_add(shot, ids)
    for bead in ids:
        if bead in refused:
            print(f"refused {bead}: {refused[bead]}")
            continue
        row = shot.beads[bead]
        flags = ["--add-label", schedule.QUEUED, "--remove-label", schedule.BLOCKED]
        if shot.member and row.get("issue_type") != "epic" and not row.get("assignee"):
            flags.append("--claim")
        _update(root, bead, *flags)
        print(f"queued {bead}")
    return 1 if refused else 0


def _block(root: Path, shot: schedule.Snapshot, bead: str, cause: str) -> int:
    if schedule.QUEUED not in schedule._labels(shot.beads.get(bead, {})):
        raise ScheduleError(f"{bead} is not queued")
    _update(root, bead, "--remove-label", schedule.QUEUED, "--add-label", schedule.BLOCKED,
            "--append-notes", f"schedule blocked: {cause}")
    print(f"blocked {bead}")
    return 0


def _remove(root: Path, shot: schedule.Snapshot, ids: Sequence[str]) -> int:
    for bead in ids:
        if bead not in shot.beads:
            raise ScheduleError(f"unknown id {bead}")
    for bead in ids:
        _update(root, bead, "--remove-label", schedule.QUEUED, "--remove-label", schedule.BLOCKED)
        print(f"removed {bead}")
    return 0


def _run(args: argparse.Namespace, root: Path) -> int:
    if args.command == "tick":
        from . import schedule_runner  # it imports this module

        return schedule_runner.tick(root, args.permissions)
    if tasks.backend(root) != "beads":
        raise ScheduleError("the schedule needs Beads")
    if args.command == "install":
        from . import schedule_install  # it imports this module

        return schedule_install.install(root, args.every, args.permissions, args.remove)
    if args.command == "status":
        return _status(root, args.format)
    slow = threading.Timer(_SLOW_READ_SECONDS, print, ["gin schedule: still reading the tracker"],
                           {"file": sys.stderr, "flush": True})
    slow.daemon = True
    slow.start()
    try:
        shot = snapshot(root, lambda row: _needs_detail(args, row))
    finally:
        slow.cancel()
    if args.command == "add":
        return _add(root, shot, args.ids)
    if args.command == "remove":
        return _remove(root, shot, args.ids)
    if args.command == "block":
        return _block(root, shot, args.id, args.cause)
    if args.command == "list":
        groups = schedule.classify(shot)
        if args.format == "json":
            print(json.dumps({name: [item.to_json() for item in items] for name, items in groups.items()}, indent=2))
        else:
            _print_groups(groups, _HEADINGS)
        return 0
    shown = schedule.show(shot)
    if args.command == "goal":
        print(schedule.goal_line(shot, shown))
        return 0
    for item in shown.stale:
        print(f"warning: {item.id} no longer qualifies: {item.reason}", file=sys.stderr)
    if args.format == "json":
        print(json.dumps(shown.to_json(), indent=2))
    else:
        _print_groups({name: getattr(shown, name) for name in _SHOW_HEADINGS}, _SHOW_HEADINGS)
    return 0


def main(argv: Sequence[str]) -> int:
    args = _parser().parse_args(argv)
    root = workspace.repository_root(args.repository)
    try:
        return _run(args, root)
    except (ScheduleError, tasks.ConfigValidationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
