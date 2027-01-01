"""`gin schedule`: the six subcommands over a repository that `gin orchestrate` set up. The markdown test needs no
`bd`; the others run on Beads and carry the skip guard."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_schedule_runner import FakeClaude  # noqa: E402
from test_execute_prepare import SPEC_PATH, WORKFLOW, plan_text  # noqa: E402
from test_orchestrate import PLAN_PATH, git, make_template  # noqa: E402
from workflow_core import execute, lifecycle_cli, orchestrate, schedule_cli, schedule_install, tasks  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

KEYS = ["unattended", "needs_you", "waiting", "queued", "blocked"]


def run(root: Path, *argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(["schedule", *argv, "--repository", str(root)])
    return code, out.getvalue(), err.getvalue()


def labels(root: Path) -> dict[str, tuple[list[str], str]]:
    rows = orchestrate._tracker(root, ["list", "--all", "--limit", "0"])
    return {row["id"]: (sorted(row.get("labels") or []), row["status"]) for row in rows}


class MarkdownBackend(unittest.TestCase):
    def test_markdown_backend_exits_1(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_template(Path(directory) / "repo")
            code, out, err = run(root, "list")
        self.assertEqual((code, out, err), (1, "", "error: the schedule needs Beads\n"))

    def test_tick_exits_1(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_template(Path(directory) / "repo")
            code, out, err = run(root, "tick")
        self.assertEqual((code, out, err), (1, "", "error: the schedule needs Beads\n"))

    def test_install_and_status_exit_1(self):
        for argv in (["install"], ["install", "--remove"], ["status"], ["status", "--format", "json"]):
            with tempfile.TemporaryDirectory() as directory:
                root = make_template(Path(directory) / "repo")
                code, out, err = run(root, *argv)
            self.assertEqual((code, out, err), (1, "", "error: the schedule needs Beads\n"), argv)


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class OnBeads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        root = make_template(Path(cls._templates.name) / "repo", "providers.task_tracking=beads")
        init_beads(root)
        (root / PLAN_PATH).parent.mkdir(parents=True, exist_ok=True)
        (root / PLAN_PATH).write_text(plan_text(), encoding="utf-8")
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("project:\n  worktree: never\n")
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            WorkflowEventStore(root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
                event_type="requirement.confirmed", workflow_id=WORKFLOW, payload={"evidence": SPEC_PATH}))
            assert 0 == lifecycle_cli.main(["record", "plan-approved", "--evidence", PLAN_PATH, "--workflow-id",
                                            WORKFLOW, "--actor", "t@t", "--repository", str(root)])
            assert 0 == cli_main(["orchestrate", "--plan", PLAN_PATH, "--workflow-id", WORKFLOW, "--actor", "t@t",
                                  "--repository", str(root)])
        cls.template = root

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        git(self.root, "checkout", "-q", "feat/demo")
        patcher = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(Path(directory.name))})
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(schedule_cli, "_SLOW_READ_SECONDS", 600)  # no extra stderr line on a busy machine
        patcher.start()
        self.addCleanup(patcher.stop)
        rows = orchestrate._tracker(self.root, ["list", "--all", "--limit", "0"])
        self.epic = next(row["id"] for row in rows if row["issue_type"] == "epic")

    def standalone(self, title: str) -> str:
        made = orchestrate._tracker(self.root, ["create", title, "-d", "Do the thing.", "-t", "task"])
        return (made[0] if isinstance(made, list) else made)["id"]

    def test_list_json_keys(self):
        code, out, _ = run(self.root, "list", "--format", "json")
        self.assertEqual(code, 0)
        groups = json.loads(out)
        self.assertEqual(list(groups), KEYS)
        epics = [item for item in groups["unattended"] if item["id"] == self.epic]
        self.assertEqual([item["workflow_id"] for item in epics], [WORKFLOW])

    def test_list_ignores_a_child_outside_the_plan(self):
        def epic_row() -> dict:
            code, out, _ = run(self.root, "list", "--format", "json")
            self.assertEqual(code, 0)
            return next(item for items in json.loads(out).values() for item in items if item["id"] == self.epic)

        before = epic_row()
        orchestrate._tracker(self.root, ["create", "Logged bug", "-d", "Found while working.", "-t", "task",
                                         "--parent", self.epic])
        after = epic_row()
        self.assertEqual((before["tracks"], before["reason"]), (after["tracks"], after["reason"]))

    def test_add_labels_and_refuses_with_exit_1(self):
        ready = self.standalone("Ready bead")
        code, out, _ = run(self.root, "add", ready, "nosuch-id")
        self.assertEqual(code, 1)
        self.assertIn(f"queued {ready}", out)
        self.assertIn("refused nosuch-id: unknown id", out)
        self.assertIn(schedule_cli.schedule.QUEUED, labels(self.root)[ready][0])
        # an epic without runnable tracks is refused
        shot = schedule_cli.snapshot(self.root)
        stuck = execute.Selection(WORKFLOW, self.epic, (), (), (), None, None, None)
        shot = schedule_cli.schedule.Snapshot(shot.beads, shot.gates, {self.epic: stuck}, shot.comments,
                                              shot.runnable_beads, shot.member)
        with mock.patch.object(schedule_cli, "snapshot", return_value=shot):
            code, out, _ = run(self.root, "add", self.epic)
        self.assertEqual(code, 1)
        self.assertIn(f"refused {self.epic}:", out)
        self.assertNotIn(schedule_cli.schedule.QUEUED, labels(self.root)[self.epic][0])

    def test_block_replaces_the_label_and_appends_a_note(self):
        bead = self.standalone("Blockable")
        run(self.root, "add", bead)
        code, _, _ = run(self.root, "block", bead, "--cause", "needs the key")
        self.assertEqual(code, 0)
        self.assertEqual(labels(self.root)[bead][0], [schedule_cli.schedule.BLOCKED])
        shown = orchestrate._tracker(self.root, ["show", bead, "--include-comments"])
        record = shown[0] if isinstance(shown, list) else shown
        self.assertIn("schedule blocked: needs the key", record.get("notes", ""))
        self.assertEqual(record.get("comments") or [], [])

    def test_block_of_an_unqueued_id_exits_1(self):
        bead = self.standalone("Never queued")
        code, _, err = run(self.root, "block", bead, "--cause", "x")
        self.assertEqual((code, err), (1, f"error: {bead} is not queued\n"))

    def test_show_changes_no_label(self):
        bead = self.standalone("Queued bead")
        run(self.root, "add", bead)
        before = labels(self.root)
        code, out, _ = run(self.root, "show", "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(list(json.loads(out)), ["order", "finished", "waiting", "stale"])
        self.assertEqual(labels(self.root), before)

    def test_remove_clears_both_labels(self):
        bead = self.standalone("Removable")
        run(self.root, "add", bead)
        run(self.root, "block", bead, "--cause", "x")
        self.assertEqual(run(self.root, "remove", bead)[0], 0)
        self.assertEqual(labels(self.root)[bead][0], [])

    def test_goal_prints_the_empty_queue_line(self):
        code, out, _ = run(self.root, "goal")
        self.assertEqual((code, out), (0, "No goal: the schedule is empty.\n"))

    def reads(self, *argv: str) -> tuple[list[list[str]], str]:
        """The tracker reads one subcommand makes, and its standard output."""
        calls: list[list[str]] = []

        def record(function):
            def call(root, args, *rest, **options):
                calls.append(list(args))
                return function(root, args, *rest, **options)
            return call

        with mock.patch.object(orchestrate, "_tracker", record(orchestrate._tracker)), \
                mock.patch.object(tasks, "query_result", record(tasks.query_result)):
            code, out, _ = run(self.root, *argv)
        self.assertEqual(code, 0)
        return [call for call in calls if call[0] != "update"], out

    def ask(self, bead: str) -> None:
        orchestrate._tracker(self.root, ["comments", "add", bead, f"[gin question] {bead}: which key?"])

    def test_list_reads_comments_in_one_call_and_only_where_there_are_some(self):
        self.standalone("No comment")
        asked = [self.standalone("First question"), self.standalone("Second question")]
        for bead in asked:
            self.ask(bead)
        calls, out = self.reads("list", "--format", "json")
        shown = [call for call in calls if call[0] == "show" and self.epic not in call]
        self.assertEqual([(sorted(call[1:-1]), call[-1]) for call in shown], [(sorted(asked), "--include-comments")])
        reasons = {item["id"]: item["reason"] for item in json.loads(out)["needs_you"]}
        self.assertEqual({bead: reasons.get(bead) for bead in asked},
                         {bead: "has an unanswered question" for bead in asked})

    def test_each_subcommand_reads_only_what_it_needs(self):
        beads = ["list", "--all", "--limit", "0"]
        self.assertEqual(self.reads("show")[0], [beads])
        self.assertEqual(self.reads("goal")[0], [beads])
        bead = self.standalone("Queued bead")
        self.assertEqual(self.reads("add", bead)[0], [beads, ["ready", "--limit", "0"]])
        self.assertEqual(self.reads("show")[0], [beads])
        self.assertEqual(self.reads("block", bead, "--cause", "x")[0], [beads])
        self.assertEqual(self.reads("remove", bead)[0], [beads])

    def create(self, title: str, *flags: str) -> str:
        made = orchestrate._tracker(self.root, ["create", title, "-d", "Do the thing.", *flags])
        return (made[0] if isinstance(made, list) else made)["id"]

    def container(self, count: int = 2) -> tuple[str, list[str]]:
        epic = self.create("Group", "-t", "epic")
        return epic, [self.create(f"Child {n}", "-t", "task", "--parent", epic) for n in range(count)]

    def gin(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main([*argv, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def test_children_of_a_container_are_listed_queued_and_named_in_the_goal(self):
        epic, children = self.container()
        groups = json.loads(run(self.root, "list", "--format", "json")[1])
        self.assertTrue(set(children) <= {item["id"] for item in groups["unattended"]})
        waiting = {item["id"]: item["reason"] for item in groups["waiting"]}
        self.assertEqual("groups 2 open bead(s): queue them, not the epic", waiting[epic])
        code, out, _ = run(self.root, "add", *children)
        self.assertEqual((code, out), (0, "".join(f"queued {child}\n" for child in children)))
        order = [item["id"] for item in json.loads(run(self.root, "show", "--format", "json")[1])["order"]]
        self.assertEqual(sorted(children), sorted(order))
        goal = run(self.root, "goal")[1]
        for child in children:
            self.assertIn(f"`{child}` ({child})", goal)

    def test_a_container_still_waits_after_gin_state(self):
        epic, _ = self.container()
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "schedule-session"}):
            self.assertEqual(0, self.gin("state", "--workflow-id", epic)[0])
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertTrue([e for e in events if e.event_type == "session.bound" and e.workflow_id == epic])
        waiting = {item["id"]: item["reason"] for item in json.loads(run(self.root, "list", "--format", "json")[1])["waiting"]}
        self.assertEqual("groups 2 open bead(s): queue them, not the epic", waiting[epic])

    def test_add_refuses_a_track_and_a_bug_of_an_orchestrated_epic(self):
        ready = self.standalone("Ready bead")
        rows = orchestrate._tracker(self.root, ["list", "--all", "--limit", "0"])
        track = next(row["id"] for row in rows if row.get("parent") == self.epic)
        bug = self.create("Bug", "-t", "bug", "--parent", self.epic)
        code, out, _ = run(self.root, "add", track, bug, ready)
        self.assertEqual(code, 1)
        self.assertIn(f"refused {track}: child of {self.epic}: queue the epic", out)
        self.assertIn(f"refused {bug}: child of {self.epic}, but not in its plan; run /gin:execute {bug}", out)
        self.assertIn(f"queued {ready}", out)
        self.assertIn(schedule_cli.schedule.QUEUED, labels(self.root)[ready][0])

    def test_a_queued_child_is_stale_after_its_epic_gets_a_spec(self):
        epic, children = self.container(1)
        self.assertEqual(0, run(self.root, "add", children[0])[0])
        self.assertEqual(0, self.gin("record", "requirement-confirmed", "--evidence", SPEC_PATH, "--workflow-id",
                                     epic, "--actor", "t@t")[0])
        code, _, err = run(self.root, "show")
        self.assertEqual(code, 0)
        self.assertIn(f"warning: {children[0]} no longer qualifies: child of {epic}, which needs /gin:plan", err)

    def test_a_child_of_a_blocked_container_waits(self):
        epic, children = self.container(1)
        blocker = self.standalone("Blocker")
        orchestrate._tracker(self.root, ["dep", "add", epic, blocker])
        waiting = {item["id"]: item["reason"]
                   for item in json.loads(run(self.root, "list", "--format", "json")[1])["waiting"]}
        self.assertIn(blocker, waiting[children[0]])
        orchestrate._tracker(self.root, ["update", children[0], "--status", "in_progress"])
        waiting = {item["id"]: item["reason"]
                   for item in json.loads(run(self.root, "list", "--format", "json")[1])["waiting"]}
        self.assertIn(blocker, waiting[children[0]])

    def test_tracker_reads_do_not_grow_with_the_parents(self):
        one = self.reads("add", *self.container()[1])[0]  # two children of one container
        two = self.reads("add", self.container(1)[1][0], self.container(1)[1][0])[0]  # one of each of two containers
        self.assertEqual(one, two)

    def test_a_queued_epic_is_shown_with_its_tracks(self):
        self.assertEqual(run(self.root, "add", self.epic)[0], 0)
        code, out, _ = run(self.root, "show", "--format", "json")
        self.assertEqual(code, 0)
        order = json.loads(out)["order"]
        self.assertEqual([(item["id"], item["workflow_id"]) for item in order], [(self.epic, WORKFLOW)])
        self.assertTrue(order[0]["tracks"])

    def test_a_failed_comment_read_is_an_error(self):
        bead = self.standalone("Asked")
        self.ask(bead)
        tracker = orchestrate._tracker

        def fail(root, argv):
            if argv[0] == "show" and bead in argv:
                raise orchestrate.OrchestrateError("bd show failed: boom")
            return tracker(root, argv)

        with mock.patch.object(orchestrate, "_tracker", fail):
            self.assertEqual(run(self.root, "add", bead), (1, "", "error: bd show failed: boom\n"))

    def test_slow_reads_print_a_line_on_stderr(self):
        with mock.patch.object(schedule_cli, "_SLOW_READ_SECONDS", 0):
            code, out, err = run(self.root, "goal")
        self.assertEqual((code, out), (0, "No goal: the schedule is empty.\n"))
        self.assertEqual(err, "gin schedule: still reading the tracker\n")

    def fake_claude(self) -> FakeClaude:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        fake = FakeClaude(Path(directory.name))
        patcher = mock.patch.dict(os.environ, fake.env())
        patcher.start()
        self.addCleanup(patcher.stop)
        return fake

    def test_tick_removes_and_idles(self):
        fake = self.fake_claude()
        bead = self.standalone("Done bead")
        self.assertEqual(run(self.root, "add", bead)[0], 0)
        orchestrate._tracker(self.root, ["close", bead])
        code, out, _ = run(self.root, "tick")
        self.assertEqual((code, out), (0, f"removed {bead}\nidle: nothing to run\n"))
        self.assertEqual(labels(self.root)[bead][0], [])
        self.assertEqual(fake.calls(), [])

    @unittest.skipIf(sys.platform == "win32", "the fake claude is a POSIX script")
    def test_tick_runs_one_step_and_blocks_after_two_failures(self):
        fake = self.fake_claude()
        fake.script({"fixture": "finished.jsonl", "exit": 1})
        bead = self.standalone("Failing bead")
        self.assertEqual(run(self.root, "add", bead)[0], 0)
        code, out, _ = run(self.root, "tick")
        self.assertEqual(code, 0)
        self.assertRegex(out, rf"^step {bead}: failed \(log .*\.log\)\n$")
        self.assertIn(schedule_cli.schedule.QUEUED, labels(self.root)[bead][0])
        code, out, _ = run(self.root, "tick")
        log = out.rsplit("(log ", 1)[1].rstrip(")\n")
        self.assertEqual((code, out), (0, f"blocked {bead}\nstep {bead}: failed (log {log})\n"))
        self.assertEqual(len(fake.calls()), 2)
        self.assertEqual(labels(self.root)[bead][0], [schedule_cli.schedule.BLOCKED])
        shown = orchestrate._tracker(self.root, ["show", bead])
        record = shown[0] if isinstance(shown, list) else shown
        self.assertIn(f"schedule blocked: runner: exit 1; see {log}", record.get("notes", ""))
        self.assertEqual(run(self.root, "tick")[:2], (0, "idle: nothing to run\n"))

    def test_selection_error_lands_in_needs_you(self):
        error = execute.PrepareError("no lane could be chosen", 1)
        with mock.patch.object(execute, "selection", side_effect=error):
            code, out, _ = run(self.root, "list", "--format", "json")
        self.assertEqual(code, 0)
        found = [item for item in json.loads(out)["needs_you"] if item["id"] == self.epic]
        self.assertEqual([item["reason"] for item in found], ["no lane could be chosen"])

    def test_show_keeps_a_queued_epic_stale_when_its_selection_read_fails(self):
        self.assertEqual(run(self.root, "add", self.epic)[0], 0)
        error = execute.PrepareError("tracker read failed", 1)
        with mock.patch.object(execute, "selection", side_effect=error):
            code, out, _ = run(self.root, "show", "--format", "json")
        self.assertEqual(code, 0)
        shown = json.loads(out)
        self.assertEqual([(item["id"], item["reason"]) for item in shown["stale"]],
                         [(self.epic, "tracker read failed")])
        self.assertEqual(shown["finished"], [])

    def folder(self) -> Path:
        return self.root / ".agent-workflow/runtime/schedule"

    def write_state(self, **values) -> None:
        self.folder().mkdir(parents=True, exist_ok=True)
        state = {"resets_at": None, "resets_source": None, "resume": None, "failures": {}, "last_step": None}
        (self.folder() / "state.json").write_text(json.dumps({**state, **values}), encoding="utf-8")

    def install_timer(self, every: int = 30) -> str:
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        patcher = mock.patch.dict(os.environ, {"HOME": str(home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        name = schedule_install.unit_name(self.root.resolve())
        (home / ".config/systemd/user").mkdir(parents=True)
        (home / ".config/systemd/user" / f"{name}.timer").write_text(
            schedule_install.timer_text(name, self.root, every), encoding="utf-8")
        return f"{name}.timer"

    LAST = {"item": "x-1", "started": "2026-01-01T00:00:00Z", "ended": "2026-01-01T00:05:00Z", "exit_code": 0,
            "outcome": "finished", "detail": "", "log": "/tmp/x.log"}

    def test_status_json_keys(self):  # US-5
        code, out, _ = run(self.root, "status", "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"timer": None, "running": False, "resets_at": None,
                                           "resets_source": None, "last_step": None})
        unit = self.install_timer(30)
        self.write_state(resets_at="2026-01-01T05:00:00Z", resets_source="stream", last_step=self.LAST)
        code, out, _ = run(self.root, "status", "--format", "json")
        self.assertEqual(list(json.loads(out)), ["timer", "running", "resets_at", "resets_source", "last_step"])
        self.assertEqual(json.loads(out), {"timer": {"unit": unit, "every_minutes": 30}, "running": False,
                                           "resets_at": "2026-01-01T05:00:00Z", "resets_source": "stream",
                                           "last_step": self.LAST})

    def test_status_text_lines(self):  # US-5
        self.assertEqual(run(self.root, "status")[1], "timer: none\nrunning: no\nusage limit: none\n"
                                                     "last step: none\n")
        unit = self.install_timer(30)
        self.write_state(resets_at="2026-01-01T05:00:00Z", resets_source="fallback", last_step=self.LAST)
        self.assertEqual(run(self.root, "status")[1],
                         f"timer: {unit} every 30 minutes\nrunning: no\n"
                         "usage limit: until 2026-01-01T05:00:00Z (fallback)\n"
                         "last step: x-1 finished (2026-01-01T00:00:00Z, log /tmp/x.log)\n")

    def snapshot_of_folder(self) -> dict[str, bytes | None]:
        return {str(path.relative_to(self.folder())): path.read_bytes() if path.is_file() else None
                for path in self.folder().rglob("*")} if self.folder().exists() else {}

    def test_status_changes_nothing(self):
        before = self.snapshot_of_folder()
        run(self.root, "status")
        self.assertEqual(self.snapshot_of_folder(), before)
        self.assertFalse(self.folder().exists())
        self.folder().mkdir(parents=True)
        (self.folder() / "state.json").write_text("{not json", encoding="utf-8")
        before = self.snapshot_of_folder()
        code, out, _ = run(self.root, "status")
        self.assertEqual((code, out.splitlines()[0]), (0, "timer: none"))
        self.assertEqual(self.snapshot_of_folder(), before)

    def test_status_reports_a_held_lock(self):
        self.folder().mkdir(parents=True)
        holder = subprocess.Popen(
            [sys.executable, "-c", "import sys, time\nfrom workflow_core.locking import file_lock\n"
             "with file_lock(sys.argv[1]):\n    print('held', flush=True)\n    time.sleep(30)",
             str(self.folder() / "run.lock")], stdout=subprocess.PIPE, text=True,
            env={**os.environ, "PYTHONPATH": str(Path(schedule_cli.__file__).parent.parent)})
        self.addCleanup(holder.wait)
        self.addCleanup(holder.kill)
        self.assertEqual(holder.stdout.readline(), "held\n")
        out = run(self.root, "status", "--format", "json")[1]
        self.assertTrue(json.loads(out)["running"])


if __name__ == "__main__":
    unittest.main()
