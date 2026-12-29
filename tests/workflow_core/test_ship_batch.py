"""gin ship batch list and the feature branch of a workflow (gin-workflow-98du)."""

from __future__ import annotations

import contextlib
import io
import json
from unittest import mock

from workflow_core import feature_branch, ship, ship_batch, tasks
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEventStore
from tests.workflow_core.test_ship_cli import EPIC, PLAN, ShipMergeCase, git


class TestBatchList(ShipMergeCase):
    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["ship", "batch", "list", "--repository", str(self.root), *argv])
        return code, out.getvalue(), err.getvalue()

    def solo(self, name: str = "solo", timestamp: str | None = None) -> None:
        self.task("create", "--id", name, "--title", f"Fix {name}")
        self.task("close", name, "--reason", "done")
        self.event("orchestration.ready", {"epic": name, "evidence": name}, name, timestamp=timestamp)

    def test_lists_an_epic_with_closed_tracks_and_an_open_epic(self):
        code, out, _ = self.run_cli()
        self.assertEqual(0, code)
        self.assertEqual(f"wf ep feat/login {self.root} main: Login\n", out)

    def test_lists_a_closed_standalone_bead_without_shipped(self):
        self.solo()
        code, out, _ = self.run_cli()
        self.assertIn("solo solo feat/solo none main: Fix solo", out)
        self.event("delivery.shipped", {"evidence": "abc"}, "solo")
        code, out, _ = self.run_cli()
        self.assertNotIn("solo solo", out)

    def test_leaves_out_an_open_track_and_a_closed_epic(self):
        self.task("create", "--id", "e2", "--title", "Open", "--type", "epic")
        self.task("create", "--parent", "e2", "--title", "T")
        self.event("orchestration.ready", {"epic": "e2", "evidence": "e2.1; none; feat/e2"}, "w2")
        self.task("create", "--id", "e3", "--title", "Done", "--type", "epic")
        self.task("create", "--parent", "e3", "--title", "T")
        self.task("close", "e3.1", "--reason", "done")
        self.task("close", "e3", "--reason", "shipped")
        self.event("orchestration.ready", {"epic": "e3", "evidence": "e3.1; none; feat/e3"}, "w3")
        code, out, _ = self.run_cli()
        self.assertEqual(["wf"], [line.split()[0] for line in out.splitlines()])

    def test_checkout_none_and_oldest_first(self):
        self.solo("early", timestamp="2020-01-01T00:00:00+00:00")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, "wf",
                   timestamp="2030-01-01T00:00:00+00:00")
        code, out, _ = self.run_cli()
        lines = out.splitlines()
        self.assertEqual(["early", "wf"], [line.split()[0] for line in lines])
        self.assertIn("feat/early none main", lines[0])

    def test_json_shape(self):
        self.solo()
        code, out, _ = self.run_cli("--format", "json")
        payload = json.loads(out)
        self.assertEqual(("ok", "batch list"), (payload["status"], payload["subcommand"]))
        by_id = {item["workflow_id"]: item for item in payload["workflows"]}
        self.assertEqual({"workflow_id", "epic", "title", "branch", "checkout", "base"}, set(by_id["solo"]))
        self.assertIsNone(by_id["solo"]["checkout"])
        self.assertEqual(str(self.root), by_id["wf"]["checkout"])

    def test_one_tracker_query(self):
        self.solo("a")
        self.solo("b")
        real = tasks.query_result
        with mock.patch.object(tasks, "query_result", side_effect=real) as spy:
            self.assertEqual(3, len(ship_batch.finished(self.root)))
        self.assertEqual(1, spy.call_count)

    def test_unavailable_tracker_exits_2(self):
        with mock.patch.object(tasks, "query_result", return_value=(None, "bd not found")):
            code, _, err = self.run_cli()
        self.assertEqual(2, code)
        self.assertIn("next: fix the tracker", err)

    def test_of_workflow_ignores_the_current_branch(self):
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertEqual("feat/solo", feature_branch.of_workflow(self.root, events, "none", standalone_bead="solo"))
        self.assertEqual("feat/login", feature_branch.of_workflow(self.root, events, "wf", standalone_bead="solo"))
        self.write(PLAN, "# Plan\n\n## Integration\n\n- **Branch**: feat/planned\n")
        self.commit("docs: plan")
        planned = [e for e in events if e.event_type != "orchestration.ready"]
        self.assertEqual("feat/planned", feature_branch.of_workflow(self.root, planned, "wf", standalone_bead="solo"))

    def test_ship_help_lists_batch(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            ship._parser().parse_args(["--help"])
        self.assertIn("batch", out.getvalue())
        self.assertIn("list, check, or merge several finished workflows", out.getvalue())
