"""`gin schedule tick`: the stream parser on the fixtures of the spike, and each tick decision against a scripted
queue and a fake `claude` executable."""

from __future__ import annotations

import contextlib
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from typing import NamedTuple
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "plugins/gin-workflow/src/scripts"))

from workflow_core import execute, executable_resolver, schedule, schedule_cli, schedule_runner, tasks  # noqa: E402

FIXTURES = ROOT / "tests/fixtures/schedule_runner"
SESSION = "11111111-2222-3333-4444-555555555555"
RESETS = datetime.fromtimestamp(1798601400, timezone.utc)

# The fake reads its steps from FAKE_CLAUDE_PLAN: the n-th call takes the n-th step, the last one repeats. A step
# prints the fixture it names, writes one stderr line, may start a sleeping child and sleep, and exits with `exit`.
FAKE_CLAUDE = """#!{python}
import json, os, subprocess, sys, time
plan = json.load(open(os.environ["FAKE_CLAUDE_PLAN"]))
record = os.environ["FAKE_CLAUDE_RECORD"]
calls = sum(1 for _ in open(record)) if os.path.exists(record) else 0
with open(record, "a") as stream:
    stream.write(json.dumps({{"argv": sys.argv[1:], "env": sorted(os.environ), "cwd": os.getcwd(),
                             "pid": os.getpid(), "pgid": os.getpgid(0)}}) + "\\n")
step = plan[min(calls, len(plan) - 1)]
if step.get("fixture"):
    sys.stdout.write(open(os.path.join(os.environ["FAKE_CLAUDE_FIXTURES"], step["fixture"])).read())
    sys.stdout.flush()
sys.stderr.write("fake stderr\\n")
if step.get("sleep"):
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    open(step["child_pid_file"], "w").write(str(child.pid))
    time.sleep(step["sleep"])
sys.exit(step.get("exit", 0))
"""


class FakeClaude:
    def __init__(self, directory: Path):
        self.bin = directory / "bin"
        self.bin.mkdir(parents=True)
        executable = self.bin / "claude"
        executable.write_text(FAKE_CLAUDE.format(python=sys.executable), encoding="utf-8")
        executable.chmod(0o755)
        self.plan = directory / "fake-plan.json"
        self.record = directory / "fake-calls.jsonl"
        self.script({"fixture": "finished.jsonl"})

    def script(self, *steps: dict) -> None:
        self.plan.write_text(json.dumps(list(steps)), encoding="utf-8")

    def env(self) -> dict[str, str]:
        return {"PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}", "FAKE_CLAUDE_PLAN": str(self.plan),
                "FAKE_CLAUDE_RECORD": str(self.record), "FAKE_CLAUDE_FIXTURES": str(FIXTURES)}

    def calls(self) -> list[dict]:
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text(encoding="utf-8").splitlines()]


def item(bead: str, workflow_id: str | None = None) -> schedule.Item:
    return schedule.Item(bead, f"Title {bead}", "epic" if workflow_id else "bead", workflow_id, 2, "queued", None, ())


class Shot(NamedTuple):
    order: list
    finished: list
    beads: dict = {}
    selections: dict = {}


class Queue:
    """A scripted `gin schedule show`: each snapshot takes the next `(order, finished)` state, the last repeats."""

    def __init__(self, *states: tuple[list, list]):
        self.states = list(states)
        self.reads = 0
        self.removed: list[str] = []
        self.blocked: list[tuple[str, str]] = []

    def snapshot(self, root, *args, **options):
        state = self.states[min(self.reads, len(self.states) - 1)]
        self.reads += 1
        return Shot(*state)

    def show(self, shot) -> schedule.Show:
        order, finished = shot.order, shot.finished
        as_item = lambda entry: entry if isinstance(entry, schedule.Item) else item(entry)  # noqa: E731
        return schedule.Show([as_item(e) for e in order], [as_item(e) for e in finished], [], [])

    def is_finished(self, shot, bead):
        return bead in [entry.id if isinstance(entry, schedule.Item) else entry for entry in shot.finished]

    def remove(self, root, shot, ids):
        self.removed += list(ids)
        for bead in ids:
            print(f"removed {bead}")
        return 0

    def block(self, root, shot, bead, cause):
        self.blocked.append((bead, cause))
        print(f"blocked {bead}")
        return 0

    @contextlib.contextmanager
    def patched(self):
        with mock.patch.object(schedule_cli, "snapshot", self.snapshot), \
                mock.patch.object(schedule, "show", self.show), \
                mock.patch.object(schedule, "is_finished", self.is_finished), \
                mock.patch.object(schedule_cli, "_remove", self.remove), \
                mock.patch.object(schedule_cli, "_block", self.block):
            yield


def init_repo(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


class ParseStream(unittest.TestCase):
    def parse(self, name: str) -> schedule_runner.StreamResult:
        return schedule_runner.parse_stream((FIXTURES / name).read_text(encoding="utf-8").splitlines())

    def test_parse_rate_limit_rejected(self):
        self.assertEqual(self.parse("rate_limit_rejected.jsonl"),
                         schedule_runner.StreamResult(SESSION, 1, True, RESETS))

    def test_parse_retry_wait(self):
        self.assertEqual(self.parse("retry_wait.jsonl"), schedule_runner.StreamResult(SESSION, 1, True, RESETS))

    def test_parse_limit_without_reset(self):
        self.assertEqual(self.parse("limit_without_reset.jsonl"),
                         schedule_runner.StreamResult(SESSION, 1, True, None))

    def test_parse_unknown_shape_is_not_a_limit(self):
        self.assertEqual(self.parse("unknown_shape.jsonl"), schedule_runner.StreamResult(SESSION, 1, False, None))

    def test_parse_finished_reads_session_and_turns(self):
        self.assertEqual(self.parse("finished.jsonl"),
                         schedule_runner.StreamResult("3409ce56-5d91-47e6-8f6c-9cd0d2c29292", 1, False, None))

    def test_parse_skips_malformed_lines(self):
        lines = (FIXTURES / "rate_limit_rejected.jsonl").read_text(encoding="utf-8").splitlines()
        noisy = ["{not json", "", "[1, 2]", "# stderr", *lines, '{"type": "assistant"']
        self.assertEqual(schedule_runner.parse_stream(noisy), schedule_runner.StreamResult(SESSION, 1, True, RESETS))

    def test_an_allowed_rate_limit_event_is_not_a_limit(self):
        allowed = json.dumps({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed",
                                                                              "resetsAt": 1798601400}})
        self.assertFalse(schedule_runner.parse_stream([allowed]).usage_limit)


class StepCommand(unittest.TestCase):
    def test_step_command_auto_and_allowlist(self):
        settings = '{"autoContinueAtUsageLimit": false}'
        base = ["/bin/claude", "-p", "go", "--output-format", "stream-json", "--verbose", "--settings", settings]
        self.assertEqual(schedule_runner.step_command("/bin/claude", "auto", "go"),
                         [*base, "--permission-mode", "auto", "--permission-prompts", "none"])
        self.assertEqual(schedule_runner.step_command("/bin/claude", "allowlist", "go", "s-1"),
                         [*base, "--permission-mode", "dontAsk", "--permission-prompts", "none", "--resume", "s-1"])
        for permissions in ("auto", "allowlist"):
            command = schedule_runner.step_command("/bin/claude", permissions, "go")
            self.assertFalse({"bypassPermissions", "--dangerously-skip-permissions"} & set(command))
            self.assertFalse([part for part in command if "bypass" in part.lower() or "dangerous" in part.lower()])
            self.assertNotIn("--model", command)
            self.assertNotIn("--effort", command)
            self.assertFalse(json.loads(command[command.index("--settings") + 1])["autoContinueAtUsageLimit"])


@unittest.skipIf(sys.platform == "win32", "the fake claude is a POSIX script")
class Tick(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.root = init_repo(self.directory / "repo")
        self.fake = FakeClaude(self.directory)
        for patcher in (mock.patch.dict(os.environ, {**self.fake.env(), "CLAUDECODE": "1"}),
                        mock.patch.object(tasks, "backend", lambda root: "beads")):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.folder = self.root / ".agent-workflow/runtime/schedule"

    def tick(self, queue: Queue, permissions: str = "auto") -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with queue.patched(), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = schedule_runner.tick(self.root, permissions)
        return code, out.getvalue(), err.getvalue()

    def state(self) -> dict:
        return json.loads((self.folder / "state.json").read_text(encoding="utf-8"))

    def logs(self) -> list[Path]:
        return sorted((self.folder / "logs").glob("*.log"))

    def set_state(self, **values) -> None:
        state = schedule_runner.load_state(self.root)
        state.update(values)
        schedule_runner.save_state(self.root, state)

    def test_waiting_reads_no_tracker_and_starts_nothing(self):
        later = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.set_state(resets_at=later, resets_source="stream")
        queue = Queue(([item("a")], []))
        code, out, _ = self.tick(queue)
        self.assertEqual((code, out), (0, f"waiting: usage limit until {later}\n"))
        self.assertEqual((queue.reads, self.fake.calls()), (0, []))

    def test_idle_starts_no_process(self):
        self.assertEqual(self.tick(Queue(([], [])))[:2], (0, "idle: nothing to run\n"))
        self.assertEqual(self.fake.calls(), [])

    def test_finished_items_are_removed_and_printed(self):
        queue = Queue(([], ["a", "b"]))
        self.assertEqual(self.tick(queue)[:2], (0, "removed a\nremoved b\nidle: nothing to run\n"))
        self.assertEqual((queue.removed, self.fake.calls()), (["a", "b"], []))

    def outcome_after_step(self, kind: str, *, status="open", labels=(), open_tracks=(), lane_problem=None,
                           children=()) -> tuple[str, str, list]:
        """One tick over real snapshots: `x` is queued before the step, and has `status` and `labels` after it. As in
        `schedule_cli.snapshot`, an epic has gates and a selection only when it is open and `detailed` accepts it.
        After the step the selection may carry `lane_problem`, and `x` has one child per status in `children`."""
        detail: list[bool] = []

        def snapshot(root, detailed):
            after = bool(detail)
            row = {"id": "x", "title": "X", "issue_type": kind, "description": "work",
                   "status": status if after else "open", "labels": list(labels if after else [schedule.QUEUED])}
            detail.append(detailed(row))
            gates, selections = {}, {}
            if kind == "epic" and row["status"] != "closed" and detail[-1]:
                tracks = tuple(open_tracks) if after else ("t",)
                problem = lane_problem if after else None
                gates["x"] = schedule.Gates("wf-x", True, True, True)
                selections["x"] = execute.Selection("wf-x", "x", tracks, tracks, (), None, None, problem)
            beads = {"x": row}
            for number, child in enumerate(children if after else ()):
                beads[f"x.{number}"] = {"id": f"x.{number}", "parent": "x", "status": child, "labels": ["track:a"]}
            return schedule.Snapshot(beads, gates, selections, {}, frozenset() if kind == "epic" else
                                     frozenset({"x"}), None)

        out = io.StringIO()
        with mock.patch.object(schedule_cli, "snapshot", snapshot), contextlib.redirect_stdout(out):
            self.assertEqual(schedule_runner.tick(self.root), 0)
        return self.state()["last_step"]["outcome"], out.getvalue(), detail

    def test_a_step_that_removed_its_epic_with_no_open_track_is_finished(self):
        outcome, out, detail = self.outcome_after_step("epic")
        self.assertEqual(outcome, "finished")
        self.assertRegex(out, r"^step x: finished \(log .*-x\.log\)\n$")
        self.assertEqual(detail, [True, True])  # the unqueued epic is still read in detail after its step

    def test_a_step_that_removed_its_closed_bead_is_finished(self):
        outcome, out, _ = self.outcome_after_step("task", status="closed")
        self.assertEqual(outcome, "finished")
        self.assertRegex(out, r"^step x: finished ")

    def test_an_item_labelled_blocked_is_blocked_even_with_nothing_open(self):
        for kind, status in (("epic", "open"), ("task", "closed")):
            with self.subTest(kind):
                outcome, out, _ = self.outcome_after_step(kind, status=status, labels=(schedule.BLOCKED,))
                self.assertEqual(outcome, "blocked")
                self.assertRegex(out, r"^step x: blocked ")

    def test_an_item_removed_with_work_still_open_is_blocked(self):
        for kind, open_tracks in (("epic", ("t",)), ("task", ())):
            with self.subTest(kind):
                self.assertEqual(self.outcome_after_step(kind, open_tracks=open_tracks)[0], "blocked")

    def test_an_epic_whose_track_read_failed_with_an_open_track_is_blocked(self):
        for child in ("open", "in_progress"):
            with self.subTest(child):
                outcome = self.outcome_after_step("epic", lane_problem="unreadable", children=("closed", child))[0]
                self.assertEqual(outcome, "blocked")

    def test_an_epic_with_a_selection_error_and_every_child_closed_is_finished(self):
        outcome = self.outcome_after_step("epic", lane_problem="no lane left", children=("closed", "closed"))[0]
        self.assertEqual(outcome, "finished")

    def test_a_standalone_bead_that_left_the_queue_is_not_read_in_detail(self):
        self.assertEqual(self.outcome_after_step("task")[2], [False, False])

    def test_one_step_per_tick_for_the_first_item(self):
        queue = Queue(([item("a", "wf-a"), "b"], []), (["b"], ["a"]), (["b"], ["a"]), ([], ["a", "b"]))
        code, out, _ = self.tick(queue)
        self.assertEqual(code, 0)
        self.assertRegex(out, r"^step a: finished \(log .*-a\.log\)\n$")
        self.assertEqual(len(self.fake.calls()), 1)
        code, out, _ = self.tick(queue)
        self.assertRegex(out, r"^removed a\nstep b: finished \(log .*-b\.log\)\n$")
        prompts = [call["argv"][1] for call in self.fake.calls()]
        self.assertEqual(prompts, ["/gin:execute --scheduled wf-a", "/gin:execute --scheduled b"])
        self.assertEqual({call["cwd"] for call in self.fake.calls()}, {str(self.root.resolve())})
        last = self.state()["last_step"]
        self.assertEqual((last["item"], last["outcome"], last["exit_code"]), ("b", "finished", 0))
        self.assertEqual(self.state()["failures"], {})

    def test_step_command_auto_and_allowlist(self):
        for permissions, mode in (("auto", "auto"), ("allowlist", "dontAsk")):
            self.tick(Queue((["a"], []), ([], ["a"])), permissions)
            argv = self.fake.calls()[-1]["argv"]
            self.assertEqual(argv, ["-p", "/gin:execute --scheduled a", "--output-format", "stream-json", "--verbose",
                                    "--settings", '{"autoContinueAtUsageLimit": false}', "--permission-mode", mode,
                                    "--permission-prompts", "none"])

    def test_step_env_drops_claudecode(self):
        self.tick(Queue((["a"], []), ([], ["a"])))
        env = self.fake.calls()[0]["env"]
        self.assertNotIn("CLAUDECODE", env)
        self.assertIn("FAKE_CLAUDE_PLAN", env)

    def test_usage_limit_records_resets_at_and_session(self):
        self.fake.script({"fixture": "rate_limit_rejected.jsonl", "exit": 1})
        code, out, _ = self.tick(Queue((["a"], [])))
        self.assertEqual(code, 0)
        self.assertRegex(out, r"^step a: usage_limit \(log .*\)\n$")
        state = self.state()
        self.assertEqual((state["resets_at"], state["resets_source"]), ("2026-12-30T03:30:00Z", "stream"))
        self.assertEqual(state["resume"], {"item": "a", "workflow_id": None, "session_id": SESSION})
        self.assertEqual(state["failures"], {})

    def test_limit_without_reset_waits_60_minutes(self):
        self.fake.script({"fixture": "limit_without_reset.jsonl", "exit": 1})
        before = datetime.now(timezone.utc).replace(microsecond=0)
        self.tick(Queue((["a"], [])))
        state = self.state()
        self.assertEqual(state["resets_source"], "fallback")
        resets = datetime.fromisoformat(state["resets_at"].replace("Z", "+00:00"))
        self.assertTrue(before + timedelta(minutes=60) <= resets <= before + timedelta(minutes=62))
        code, out, _ = self.tick(Queue((["a"], [])))
        self.assertEqual((code, out), (0, f"waiting: usage limit until {state['resets_at']}\n"))

    def test_a_limit_does_not_hide_an_item_that_left_the_order(self):
        self.fake.script({"fixture": "rate_limit_rejected.jsonl"})
        code, out, _ = self.tick(Queue((["a"], []), ([], ["a"])))
        self.assertRegex(out, r"^step a: finished ")
        state = self.state()
        self.assertEqual((state["resets_at"], state["resume"]), ("2026-12-30T03:30:00Z", None))

    def past(self) -> str:
        return (datetime.now(timezone.utc) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    def test_after_reset_resumes_the_session(self):
        self.set_state(resets_at=self.past(), resets_source="fallback",
                       resume={"item": "a", "workflow_id": "wf-a", "session_id": SESSION})
        code, out, _ = self.tick(Queue(([item("a", "wf-a")], []), ([], ["a"])))
        self.assertRegex(out, r"^step a: finished ")
        (call,) = self.fake.calls()
        self.assertEqual(call["argv"][1], "Continue /gin:execute --scheduled wf-a from where it stopped.")
        self.assertEqual(call["argv"][-2:], ["--resume", SESSION])
        state = self.state()
        self.assertEqual((state["resets_at"], state["resets_source"], state["resume"]), (None, None, None))

    def test_resume_falls_back_to_a_fresh_step(self):
        cases = {
            "no session id": ({"item": "a", "workflow_id": None, "session_id": None}, [{}]),
            "the item no longer first": ({"item": "b", "workflow_id": None, "session_id": SESSION}, [{}]),
            "no assistant line": ({"item": "a", "workflow_id": None, "session_id": SESSION},
                                  [{"exit": 1}, {"fixture": "finished.jsonl"}]),
        }
        for name, (resume, steps) in cases.items():
            with self.subTest(name):
                self.fake.record.unlink(missing_ok=True)
                for log in self.logs():
                    log.unlink()
                self.fake.script(*steps)
                self.set_state(resets_at=self.past(), resume=resume)
                code, out, _ = self.tick(Queue((["a", "b"], []), (["b"], ["a"])))
                calls = self.fake.calls()
                self.assertEqual(calls[-1]["argv"][1], "/gin:execute --scheduled a")
                self.assertNotIn("--resume", calls[-1]["argv"])
                self.assertEqual(len(calls), len(steps))
                if len(steps) == 2:
                    self.assertIn("--resume", calls[0]["argv"])
                self.assertEqual(len(self.logs()), len(steps))
                self.assertEqual(out, f"step a: finished (log {self.logs()[-1]})\n")
                self.assertEqual(self.state()["last_step"]["log"], str(self.logs()[-1]))
                self.assertIsNone(self.state()["resume"])

    def test_two_failures_block_the_item(self):
        failing = {"fixture": "finished.jsonl", "exit": 1}
        self.fake.script(failing)
        still = Queue((["a"], []))
        code, out, _ = self.tick(still)
        self.assertRegex(out, r"^step a: failed \(log .*\)\n$")
        self.assertEqual((self.state()["failures"], still.blocked), ({"a": 1}, []))
        code, out, _ = self.tick(still)
        log = self.state()["last_step"]["log"]
        self.assertEqual((code, out), (0, f"blocked a\nstep a: failed (log {log})\n"))
        self.assertEqual(still.blocked, [("a", f"runner: exit 1; see {log}")])
        self.assertEqual(self.state()["failures"], {})
        self.assertEqual(self.state()["last_step"]["detail"], "exit 1")
        # a success in between resets the count
        self.tick(Queue((["a"], [])))
        self.fake.script({"fixture": "finished.jsonl"})
        self.tick(Queue((["a"], []), ([], ["a"])))
        self.assertEqual(self.state()["failures"], {})
        self.fake.script(failing)
        quiet = Queue((["a"], []))
        self.tick(quiet)
        self.assertEqual((self.state()["failures"], quiet.blocked), ({"a": 1}, []))
        # a usage limit leaves it
        self.fake.script({"fixture": "rate_limit_rejected.jsonl", "exit": 1})
        self.tick(quiet)
        self.assertEqual(self.state()["failures"], {"a": 1})
        self.set_state(resets_at=self.past())
        self.fake.script(failing)
        self.tick(quiet)
        self.assertEqual([bead for bead, _ in quiet.blocked], ["a"])

    def test_unknown_limit_shape_counts_as_failed(self):
        self.fake.script({"fixture": "unknown_shape.jsonl", "exit": 1})
        code, out, _ = self.tick(Queue((["a"], [])))
        self.assertRegex(out, r"^step a: failed ")
        state = self.state()
        self.assertEqual((state["resets_at"], state["resume"], state["failures"]), (None, None, {"a": 1}))

    def test_timeout_kills_the_step(self):
        pid_file = self.directory / "child.pid"
        self.fake.script({"fixture": "finished.jsonl", "sleep": 60, "child_pid_file": str(pid_file)})
        started = time.monotonic()
        with mock.patch.object(schedule_runner, "STEP_TIMEOUT_SECONDS", 1):
            code, out, _ = self.tick(Queue((["a"], [])))
        self.assertLess(time.monotonic() - started, 20)
        self.assertRegex(out, r"^step a: failed ")
        last = self.state()["last_step"]
        self.assertEqual((last["outcome"], last["detail"]), ("failed", "timeout"))
        (call,) = self.fake.calls()
        self.assertEqual(call["pgid"], call["pid"])  # the step leads its own process group
        child = int(pid_file.read_text(encoding="utf-8"))
        deadline = time.monotonic() + 5
        while alive(child) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertFalse(alive(child))
        self.assertFalse(alive(call["pid"]))

    def test_log_holds_command_stream_and_stderr(self):
        self.tick(Queue((["a"], []), ([], ["a"])))
        (log,) = self.logs()
        self.assertRegex(log.name, r"^\d{8}T\d{6}Z-a\.log$")
        lines = log.read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines[0].startswith("# "))
        self.assertIn("<prompt>", lines[0])
        self.assertIn("--permission-mode auto", lines[0])
        self.assertNotIn("/gin:execute", lines[0])
        stream = (FIXTURES / "finished.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[1:1 + len(stream)], stream)
        self.assertEqual(lines[1 + len(stream):], ["# stderr", "fake stderr"])

    def test_51_steps_leave_50_logs(self):
        queue = Queue((["a"], []))
        for _ in range(51):
            self.tick(queue)
        logs = self.logs()
        self.assertEqual(len(logs), 50)
        self.assertEqual(str(logs[-1]), self.state()["last_step"]["log"])

    def test_unreadable_state_is_replaced(self):
        self.folder.mkdir(parents=True)
        (self.folder / "state.json").write_text("{not json", encoding="utf-8")
        code, out, err = self.tick(Queue(([], [])))
        self.assertEqual((code, out), (0, "idle: nothing to run\n"))
        self.assertEqual(err, f"warning: runner state unreadable, starting empty: {self.folder / 'state.json'}\n")
        self.assertEqual(self.state(), {"resets_at": None, "resets_source": None, "resume": None, "failures": {},
                                        "last_step": None})

    def test_claude_not_found_exits_1_and_records_nothing(self):
        empty = self.directory / "empty-bin"
        empty.mkdir()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": str(empty)}), \
                mock.patch.object(executable_resolver, "COMMON_INSTALL_DIRS", ()), Queue((["a"], [])).patched(), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = schedule_cli.main(["tick", "--repository", str(self.root)])
        self.assertEqual((code, out.getvalue(), err.getvalue()), (1, "", "error: claude not found\n"))
        self.assertFalse((self.folder / "state.json").exists())
        self.assertFalse((self.folder / "logs").exists())

    def test_second_tick_skips_at_once(self):
        lock = self.folder / "run.lock"
        holder = subprocess.Popen(
            [sys.executable, "-c", "import sys, time\nfrom workflow_core.locking import file_lock\n"
             "with file_lock(sys.argv[1]):\n    print('held', flush=True)\n    time.sleep(30)", str(lock)],
            stdout=subprocess.PIPE, text=True,
            env={**os.environ, "PYTHONPATH": str(ROOT / "plugins/gin-workflow/src/scripts")})
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        self.assertEqual(holder.stdout.readline(), "held\n")
        queue = Queue((["a"], []))
        started = time.monotonic()
        code, out, _ = self.tick(queue)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual((code, out), (0, "skipped: a run is in progress\n"))
        self.assertEqual((queue.reads, self.fake.calls()), (0, []))
        self.assertTrue(schedule_runner.is_running(self.root))
        holder.kill()
        holder.wait()
        self.assertFalse(schedule_runner.is_running(self.root))

    def test_two_repositories_tick_together(self):
        other = init_repo(self.directory / "other")
        inside, go = threading.Event(), threading.Event()
        queue = Queue(([], []))

        def slow_snapshot(root, *args, **options):
            if Path(root) == self.root:
                inside.set()
                go.wait(10)
            return Shot([], [])

        out = io.StringIO()
        results: list[int] = []
        with queue.patched(), mock.patch.object(schedule_cli, "snapshot", slow_snapshot), \
                contextlib.redirect_stdout(out):
            first = threading.Thread(target=lambda: results.append(schedule_runner.tick(self.root)))
            first.start()
            try:
                self.assertTrue(inside.wait(10))
                self.assertTrue(schedule_runner.is_running(self.root))
                results.append(schedule_runner.tick(other))
            finally:
                go.set()
                first.join(10)
        self.assertEqual((results, out.getvalue()), ([0, 0], "idle: nothing to run\nidle: nothing to run\n"))

    def test_runtime_dir_is_in_the_main_checkout(self):
        worktree = self.directory / "linked"
        subprocess.run(["git", "-C", str(self.root), "commit", "-q", "--allow-empty", "-m", "init"], check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        subprocess.run(["git", "-C", str(self.root), "worktree", "add", "-q", str(worktree)], check=True)
        self.assertEqual(schedule_runner.runtime_dir(worktree), self.root.resolve() / ".agent-workflow/runtime/schedule")


def alive(pid: int) -> bool:
    """Whether `pid` runs: a zombie waiting for its reaper counts as gone."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = Path(f"/proc/{pid}/stat")
    try:
        return stat.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


if __name__ == "__main__":
    unittest.main()
