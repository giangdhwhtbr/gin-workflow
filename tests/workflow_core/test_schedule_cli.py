"""`gin schedule`: the six subcommands over a repository that `gin orchestrate` set up. The markdown test needs no
`bd`; the others run on Beads and carry the skip guard."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_execute_prepare import SPEC_PATH, WORKFLOW, plan_text  # noqa: E402
from test_orchestrate import PLAN_PATH, git, make_template  # noqa: E402
from workflow_core import execute, lifecycle_cli, orchestrate, schedule_cli, tasks  # noqa: E402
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

    def test_selection_error_lands_in_needs_you(self):
        error = execute.PrepareError("no lane could be chosen", 1)
        with mock.patch.object(execute, "selection", side_effect=error):
            code, out, _ = run(self.root, "list", "--format", "json")
        self.assertEqual(code, 0)
        found = [item for item in json.loads(out)["needs_you"] if item["id"] == self.epic]
        self.assertEqual([item["reason"] for item in found], ["no lane could be chosen"])


if __name__ == "__main__":
    unittest.main()
