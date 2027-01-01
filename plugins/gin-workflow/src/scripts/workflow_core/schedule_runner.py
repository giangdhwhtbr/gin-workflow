"""`gin schedule tick`: one decision and at most one headless `claude -p` step per call, for a timer to run with no
session open. The runner state, the run lock, and the step logs live under `.agent-workflow/runtime/schedule/` of the
main checkout. The stream shapes it reads are undocumented; `.planning/knowledge/schedule-runner.md` records them."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
from types import SimpleNamespace
from typing import Any, Iterable, Mapping

from . import executable_resolver, schedule, schedule_cli, tasks
from .checkout import main_checkout
from .locking import file_lock

STEP_TIMEOUT_SECONDS = 4 * 3600
FALLBACK_WAIT = timedelta(minutes=60)
KEEP_LOGS = 50
FAILURES_TO_BLOCK = 2
KILL_GRACE_SECONDS = 10
PERMISSIONS = {"auto": ("--permission-mode", "auto", "--permission-prompts", "none"),
               "allowlist": ("--permission-mode", "dontAsk", "--permission-prompts", "none")}
_SETTINGS = '{"autoContinueAtUsageLimit": false}'
# CLAUDECODE marks a nested session; the other three belong to the parent session, which a timer never has.
_DROPPED_ENV = ("CLAUDECODE", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
                "CLAUDE_CODE_BRIDGE_SESSION_ID")
_PROMPT = "<prompt>"
_RUNTIME = Path(".agent-workflow/runtime/schedule")
_SOURCES = (None, "stream", "fallback")


@dataclass(frozen=True)
class StreamResult:
    session_id: str | None
    assistant_turns: int
    usage_limit: bool
    resets_at: datetime | None


@dataclass(frozen=True)
class _Step:
    started: datetime
    ended: datetime
    exit_code: int | None
    detail: str
    stream: StreamResult
    log: Path


def runtime_dir(root: Path) -> Path:
    return main_checkout(root) / _RUNTIME


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_time(text: str) -> datetime:
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError(f"no time zone in {text}")
    return moment


def _epoch(value: Any) -> datetime | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value, timezone.utc)
    return None


def parse_stream(lines: Iterable[str]) -> StreamResult:
    """The session, the assistant turns, and a usage-limit stop of a `--output-format stream-json` run.

    A stop is a `rate_limit_event` whose `rate_limit_info.status` is `rejected` (reset in `resetsAt`), or a `system`
    retry wait carrying `resets_at` (with `rate_limit_type` when the API names the limit). Both are unix seconds.
    Any other line is no stop; a line that is not a JSON object is skipped."""
    session_id: str | None = None
    turns = 0
    limit = False
    resets: datetime | None = None
    for line in lines:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        kind = message.get("type")
        found = message.get("session_id")
        if isinstance(found, str) and found and (
                session_id is None or (kind == "system" and message.get("subtype") == "init")):
            session_id = found
        if kind == "assistant":
            turns += 1
        elif kind == "rate_limit_event":
            info = message.get("rate_limit_info")
            if isinstance(info, dict) and info.get("status") == "rejected":
                limit = True
                resets = _epoch(info.get("resetsAt")) or resets
        elif kind == "system" and _epoch(message.get("resets_at")) is not None:
            limit = True
            resets = _epoch(message.get("resets_at"))
    return StreamResult(session_id, turns, limit, resets)


def step_command(claude: str, permissions: str, prompt: str, resume: str | None = None) -> list[str]:
    command = [claude, "-p", prompt, "--output-format", "stream-json", "--verbose", "--settings", _SETTINGS,
               *PERMISSIONS[permissions]]
    return command + ["--resume", resume] if resume else command


def _empty_state() -> dict[str, Any]:
    return {"resets_at": None, "resets_source": None, "resume": None, "failures": {}, "last_step": None}


def _checked(data: Any) -> dict[str, Any]:
    """The state in `data`, or ValueError when a key holds the wrong kind of value."""
    if not isinstance(data, dict):
        raise ValueError("not an object")
    state = {**_empty_state(), **data}
    if state["resets_at"] is not None:
        if not isinstance(state["resets_at"], str):
            raise ValueError("resets_at")
        _parse_time(state["resets_at"])
    if state["resets_source"] not in _SOURCES:
        raise ValueError("resets_source")
    for key in ("resume", "last_step"):
        if state[key] is not None and not isinstance(state[key], dict):
            raise ValueError(key)
    failures = state["failures"]
    if not isinstance(failures, dict) or not all(
            isinstance(count, int) and not isinstance(count, bool) for count in failures.values()):
        raise ValueError("failures")
    return state


def load_state(root: Path) -> dict[str, Any]:
    path = runtime_dir(root) / "state.json"
    try:
        return _checked(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return _empty_state()
    except (OSError, ValueError):  # a bad file must not stop the queue for good: report it and start over
        print(f"warning: runner state unreadable, starting empty: {path}", file=sys.stderr)
        state = _empty_state()
        save_state(root, state)
        return state


def save_state(root: Path, state: Mapping[str, Any]) -> None:
    folder = runtime_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder, prefix=".state-", suffix=".json",
                                     delete=False) as stream:
        json.dump(dict(state), stream, indent=2)
        stream.write("\n")
    os.replace(stream.name, folder / "state.json")


def is_running(root: Path) -> bool:
    try:
        with file_lock(runtime_dir(root) / "run.lock", timeout=0):
            return False
    except TimeoutError:
        return True


def tick(root: Path, permissions: str = "auto") -> int:
    if tasks.backend(root) != "beads":
        raise schedule_cli.ScheduleError("the schedule needs Beads")
    with contextlib.ExitStack() as held:
        try:
            held.enter_context(file_lock(runtime_dir(root) / "run.lock", timeout=0))
        except TimeoutError:
            print("skipped: a run is in progress")
            return 0
        return _locked_tick(root, permissions)


def _show(root: Path, stepped: str | None = None) -> tuple[schedule.Snapshot, schedule.Show]:
    # the reads of `gin schedule show`: detail only for the queued epics, and for the epic a step just ran
    shot = schedule_cli.snapshot(root, lambda row: (row["id"] == stepped and schedule._is_epic(row))
                                 or schedule_cli._needs_detail(SimpleNamespace(command="show"), row))
    return shot, schedule.show(shot)


def _is_finished(shot: schedule.Snapshot, bead: str) -> bool:
    """`schedule.is_finished`, except that after a failed track read an open child means unfinished."""
    selection = shot.selections.get(bead)
    if selection and selection.lane_problem and any(
            row.get("parent") == bead and row.get("status") != "closed" and "prep" not in schedule._labels(row)
            for row in shot.beads.values()):
        return False
    return schedule.is_finished(shot, bead)


def _locked_tick(root: Path, permissions: str) -> int:
    state = load_state(root)
    reset_passed = state["resets_at"] is not None
    if reset_passed:
        if _parse_time(state["resets_at"]) > _now():
            print(f"waiting: usage limit until {state['resets_at']}")
            return 0
        state.update(resets_at=None, resets_source=None)
    shot, shown = _show(root)
    finished: list[str] = []
    for item in shown.finished:
        if _is_finished(shot, item.id):
            finished.append(item.id)
        else:
            print(f"warning: {item.id} stays queued: {shot.selections[item.id].lane_problem}", file=sys.stderr)
    if finished:
        schedule_cli._remove(root, shot, finished)
    if not shown.order:
        if reset_passed:
            save_state(root, state)
        print("idle: nothing to run")
        return 0
    item = shown.order[0]
    claude = executable_resolver.resolve_harness_executable("claude", "claude")
    if claude is None:
        raise schedule_cli.ScheduleError("claude not found")
    target = item.workflow_id or item.id
    main = main_checkout(root)
    resume = state.get("resume") or {}
    step: _Step | None = None
    if resume.get("item") == item.id and resume.get("session_id"):
        step = _run_step(main, claude, permissions, item.id,
                         f"Continue /gin:execute --scheduled {target} from where it stopped.",
                         str(resume["session_id"]))
        if step.stream.assistant_turns == 0:
            step = None
    if step is None:
        step = _run_step(main, claude, permissions, item.id, f"/gin:execute --scheduled {target}")
    state["resume"] = None
    shot, shown = _show(root, item.id)
    if item.id not in {entry.id for entry in shown.order}:
        # the step removes a finished item from the queue itself, so `shown.finished` no longer has it
        blocked = schedule.BLOCKED in schedule._labels(shot.beads.get(item.id, {}))
        outcome = "finished" if not blocked and _is_finished(shot, item.id) else "blocked"
    else:
        outcome = "usage_limit" if step.stream.usage_limit else "failed"
    if step.stream.usage_limit:
        if step.stream.resets_at is not None:
            state.update(resets_at=_iso(step.stream.resets_at), resets_source="stream")
        else:
            state.update(resets_at=_iso(step.ended + FALLBACK_WAIT), resets_source="fallback")
    if outcome == "usage_limit":
        state["resume"] = {"item": item.id, "workflow_id": item.workflow_id, "session_id": step.stream.session_id}
    failures = dict(state["failures"])
    if outcome == "failed":
        failures[item.id] = failures.get(item.id, 0) + 1
        if failures[item.id] >= FAILURES_TO_BLOCK:
            schedule_cli._block(root, shot, item.id, f"runner: {step.detail}; see {step.log}")
            del failures[item.id]
    elif outcome != "usage_limit":
        failures.pop(item.id, None)
    state["failures"] = failures
    state["last_step"] = {"item": item.id, "started": _iso(step.started), "ended": _iso(step.ended),
                          "exit_code": step.exit_code, "outcome": outcome, "detail": step.detail,
                          "log": str(step.log)}
    save_state(root, state)
    print(f"step {item.id}: {outcome} (log {step.log})")
    return 0


def _log_path(logs: Path, started: datetime, item: str) -> Path:
    """`<UTC yyyymmddTHHMMSSZ>-<item>.log`; a name already taken (two steps in one second) moves a second on."""
    moment = started
    while (path := logs / f"{moment:%Y%m%dT%H%M%SZ}-{item}.log").exists():
        moment += timedelta(seconds=1)
    return path


def _step_env() -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if name not in _DROPPED_ENV}


class _Interrupts:
    """SIGINT, SIGTERM, and SIGHUP while a step runs. One that arrives is held until `allow`, and from then on is raised
    at once: KeyboardInterrupt for SIGINT, else SystemExit(128 + number). The first raise, and `hold`, hold every later
    one, so that the step can be stopped without a break. One still held at the end is raised there. Nothing is
    installed outside the main thread or over an ignored signal."""

    def __init__(self) -> None:
        self.number: int | None = None
        self.allowed = False
        self.previous: dict[int, Any] = {}

    def __enter__(self) -> _Interrupts:
        if threading.current_thread() is threading.main_thread():
            for name in ("SIGINT", "SIGTERM", "SIGHUP"):  # Windows has no SIGHUP
                number = getattr(signal, name, None)
                if number is not None and signal.getsignal(number) not in (signal.SIG_IGN, None):
                    self.previous[number] = signal.signal(number, self._receive)
        return self

    def __exit__(self, kind, error, trace) -> None:
        self.hold()
        for number, handler in self.previous.items():
            signal.signal(number, handler)
        if kind is None and self.number is not None:
            self._raise()

    def allow(self) -> None:
        self.allowed = True
        if self.number is not None:
            self._raise()

    def hold(self) -> None:
        self.allowed = False

    def _receive(self, number: int, frame: Any) -> None:
        if self.number is None:
            self.number = number
        if self.allowed:
            self._raise()

    def _raise(self) -> None:
        self.hold()
        raise KeyboardInterrupt if self.number == signal.SIGINT else SystemExit(128 + self.number)


def _stop(process: subprocess.Popen) -> None:
    """End a step that may not go on: its whole process group on POSIX, SIGTERM and then SIGKILL."""
    if os.name == "nt":
        process.kill()
        process.wait()
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=KILL_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        pass
    with contextlib.suppress(ProcessLookupError):  # also ends children that outlived the leader
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def _run_step(main: Path, claude: str, permissions: str, item: str, prompt: str, resume: str | None = None) -> _Step:
    """Run one step from the main checkout and write its log: the command without the prompt, the stream, and
    stderr under a `# stderr` line. Then keep the `KEEP_LOGS` newest logs."""
    command = step_command(claude, permissions, prompt, resume)
    logs = main / _RUNTIME / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    started = _now()
    log = _log_path(logs, started, item)
    shown = " ".join(_PROMPT if index == 2 else shlex.quote(part) for index, part in enumerate(command))
    with log.open("a+b") as out, tempfile.TemporaryFile() as err:
        out.write(f"# {shown}\n".encode("utf-8"))
        out.flush()
        header = out.tell()
        exit_code: int | None = None
        # a signal during Popen is held: raised there, it would leave a started step that nothing can stop
        with _Interrupts() as interrupts:
            try:
                process = subprocess.Popen(command, cwd=main, stdin=subprocess.DEVNULL, stdout=out,
                                           stderr=err, env=_step_env(), start_new_session=os.name != "nt")
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                detail = f"crash: {type(error).__name__}"
            else:
                try:
                    try:
                        interrupts.allow()
                        exit_code = process.wait(timeout=STEP_TIMEOUT_SECONDS)
                        detail = f"exit {exit_code}"
                    except subprocess.TimeoutExpired:
                        interrupts.hold()
                        _stop(process)
                        exit_code = process.returncode
                        detail = "timeout"
                except BaseException:
                    interrupts.hold()
                    _stop(process)
                    raise
        ended = _now()
        out.seek(header)
        stream = out.read()
        result = parse_stream(stream.decode("utf-8", errors="replace").splitlines())
        err.seek(0)
        out.write((b"" if stream.endswith(b"\n") or not stream else b"\n") + b"# stderr\n" + err.read())
    for old in sorted(logs.glob("*.log"))[:-KEEP_LOGS]:
        old.unlink()
    return _Step(started, ended, exit_code, detail, result, log)
