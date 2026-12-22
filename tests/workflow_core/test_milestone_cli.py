import contextlib
from datetime import date, timedelta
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

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import TEAM, init_beads, make_team_repo  # noqa: E402
from workflow_core import milestone, milestone_cli, points_cli, team_beads  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

CLI = SCRIPTS / "gin"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}


TEAM_TEXT = TEAM.format(host="github") + "  permissions:\n    milestone: [ba]\n"


def gw(cwd, *argv):
    return subprocess.run([sys.executable, str(CLI), *argv], cwd=cwd, env=ENV, text=True, capture_output=True)


def make_template(directory, *assignments):
    root = Path(directory)
    (root / ".claude").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "init"], cwd=root, env=ENV, check=True)
    sets = [arg for value in assignments for arg in ("--set", value)]
    done = gw(root, "setup", "init", "--harness", "claude", "--non-interactive", "--approve", *sets)
    assert done.returncode == 0, done.stdout + done.stderr
    return root


def beads_store(root):
    """The bytes of the Dolt store files (`.beads/embeddeddolt/<db>/.dolt/noms`). bd reads leave them as they are and
    any write changes the manifest and journal, so equal snapshots mean nothing was written; a snapshot costs a few ms
    where `bd list` costs 0.3 s."""
    store = {path.relative_to(root).as_posix(): path.read_bytes()
             for path in sorted((root / ".beads/embeddeddolt").glob("*/.dolt/noms/**/*")) if path.is_file()}
    if not store:
        raise AssertionError(f"no Dolt store under {root / '.beads/embeddeddolt'}")
    return store


def cached_beads(cache, name, root, build):
    """Give `root` the `.beads` that `build()` writes there: built by the first test that asks, then copied (bd writes
    take about a second each, a copy a few ms)."""
    saved = Path(cache) / name
    if saved.is_dir():
        shutil.rmtree(root / ".beads")
        shutil.copytree(saved, root / ".beads")
        return
    build()
    shutil.copytree(root / ".beads", saved)


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class MilestoneCliTests(unittest.TestCase):
    today = date(2026, 10, 29)

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        base = Path(cls._templates.name)
        cls.beads_template = make_template(base / "beads", "providers.task_tracking=beads")
        cls.markdown_template = make_template(base / "markdown")

    @classmethod
    def tearDownClass(cls):
        cls._templates.cleanup()

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = self.copy_template(self.beads_template, "repo")
        init_beads(self.root)

    def copy_template(self, template, name):
        root = Path(self._directory.name) / name
        shutil.copytree(template, root)
        return root

    def bd(self, *args):
        done = subprocess.run(["bd", *args], cwd=self.root, text=True, capture_output=True, check=True,
                              stdin=subprocess.DEVNULL, timeout=60)
        return done.stdout

    def run_cli(self, *argv, root=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(milestone_cli, "_today", return_value=self.today), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = milestone_cli.main([*argv, "--repository", str(root or self.root)])
        return code, out.getvalue(), err.getvalue()

    def run_points(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = points_cli.main([*argv, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def history(self, bead_id):
        stored = self.metadata(bead_id)["points_history"]
        stored = json.loads(stored) if isinstance(stored, str) else stored
        return [[entry["from"], entry["to"], entry["stage"]] for entry in stored]

    def epic(self, bead_id, title, parent, *extra):
        # bd 1.0.5 rejects `create --id` together with `--parent`, so attach the parent afterwards.
        self.bd("create", title, "--id", bead_id, "--type", "epic", *extra)
        self.bd("update", bead_id, "--parent", parent)

    def seed(self):
        cached_beads(self._templates.name, "seed", self.root, self.write_seed)

    def write_seed(self):
        self.bd("create", "M1", "--id", "t-m1", "--type", "milestone",
                "--metadata", '{"start":"2026-11-02","end":"2026-11-04"}')
        self.epic("t-a", "A", "t-m1", "--estimate", "1440")
        self.epic("t-b", "B", "t-m1", "--estimate", "960")
        self.bd("dep", "add", "t-b", "t-a")

    def test_show_json_carries_the_totals(self):
        self.seed()
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        payload = json.loads(out)
        self.assertEqual(0, payload["completion_percent"])
        self.assertIsNone(payload["estimate_accuracy"])
        self.assertIsNone(payload["capacity_used"])
        self.assertEqual({"days": 3, "estimate_days": 5}, payload["capacity"])

    def test_req_011_show_exact_payload(self):
        self.seed()
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        self.assertEqual({
            "schema": 1, "id": "t-m1", "title": "M1", "description": "", "status": "planned",
            "start": "2026-11-02", "end": "2026-11-04", "kickoff": None, "schedule_start": "2026-11-02",
            "preview": False, "today": "2026-10-29", "lanes": 1, "away": {}, "integration": None, "deadline": None,
            "finish": "2026-11-06", "overflow_days": 2,
            "days_per_point": {"value": 1.0, "measured_epics": 0, "assumed": True},
            "velocity": {"committed_points": None, "completed_points": 0, "added_points": 0, "spilled_points": 0,
                         "spilled_epics": [], "say_do": None, "days_per_point": None,
                         "planned_days_per_point": None, "accuracy": None},
            "completion_percent": 0, "estimate_accuracy": None, "capacity_used": None,
            "capacity": {"days": 3, "estimate_days": 5},
            "moved_out": [],
            "epics": [
                {"id": "t-a", "title": "A", "status": "open", "estimate_days": 3, "remaining_days": 3,
                 "assumed_days": None, "points": None, "points_reason": None, "estimate_source": "days",
                 "actual_days": None, "actual_days_per_point": None,
                 "spec_confirmed": False, "planned_start": "2026-11-02",
                 "planned_end": "2026-11-04", "depends_on": [], "external_depends_on": [], "warnings": [{"code": "spec_due"}]},
                {"id": "t-b", "title": "B", "status": "open", "estimate_days": 2, "remaining_days": 2,
                 "assumed_days": None, "points": None, "points_reason": None, "estimate_source": "days",
                 "actual_days": None, "actual_days_per_point": None,
                 "spec_confirmed": False, "planned_start": "2026-11-05",
                 "planned_end": "2026-11-06", "depends_on": ["t-a"], "external_depends_on": [],
                 "warnings": [{"code": "overflow", "days": 2}, {"code": "spec_due"}]}]}, json.loads(out))

    def test_malformed_away_and_integration_are_ignored_with_a_warning(self):
        self.seed()
        self.bd("update", "t-m1", "--set-metadata", "away=not json", "--set-metadata", "integration=soon")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        self.assertIn("warning: t-m1: malformed away metadata ignored", err)
        self.assertEqual({}, json.loads(out)["away"])
        self.assertIn("warning: t-m1: malformed integration metadata ignored", err)
        self.assertIsNone(json.loads(out)["integration"])

    def test_show_prints_the_roadmap_deadline(self):
        self.seed()
        self.write_roadmap("- Deadline: 2026-11-13\n")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual("2026-11-13", json.loads(out)["deadline"])
        code, out, err = self.run_cli("show", "t-m1")
        self.assertIn("deadline: 2026-11-13", out)

    def events_path(self):
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def confirm_spec(self, epic):
        WorkflowEventStore(self.events_path()).append(WorkflowEvent.create(
            event_type="requirement.confirmed", workflow_id=epic, timestamp="2026-10-20T00:00:00Z",
            payload={"evidence": f".planning/specs/{epic}.md"}, actor="t"))

    def test_spec_not_ready_after_kickoff_unless_confirmed(self):
        self.seed()
        self.confirm_spec("t-a")
        self.bd("update", "t-m1", "--set-metadata", "kickoff=2026-11-02")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        rows = {row["id"]: row for row in json.loads(out)["epics"]}
        self.assertEqual((True, False), (rows["t-a"]["spec_confirmed"], rows["t-b"]["spec_confirmed"]))
        self.assertNotIn({"code": "spec_not_ready"}, rows["t-a"]["warnings"])
        self.assertIn({"code": "spec_not_ready"}, rows["t-b"]["warnings"])
        code, out, _ = self.run_cli("list", "--json")
        self.assertEqual(2, json.loads(out)["milestones"][0]["warnings"])

    def test_shared_gate_confirms_the_spec(self):
        self.seed()
        self.bd("update", "t-a", "--set-metadata",
                'gates={"requirement_confirmed": {"actor": "ba@corp.com", "at": "2026-10-20T00:00:00Z"}}')
        self.bd("update", "t-m1", "--set-metadata", "kickoff=2026-11-02")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        rows = {row["id"]: row for row in json.loads(out)["epics"]}
        self.assertEqual((True, False), (rows["t-a"]["spec_confirmed"], rows["t-b"]["spec_confirmed"]))
        self.assertNotIn({"code": "spec_not_ready"}, rows["t-a"]["warnings"])

    def test_shared_waiver_does_not_confirm_the_spec(self):
        self.seed()
        self.bd("update", "t-a", "--set-metadata", 'gates={"requirement_confirmed": {"waived": true, "reason": "r", '
                '"waived_by": "binh@corp.com", "at": "2026-10-20T00:00:00Z"}}')
        self.bd("update", "t-m1", "--set-metadata", "kickoff=2026-11-02")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        rows = {row["id"]: row for row in json.loads(out)["epics"]}
        self.assertEqual((False, False), (rows["t-a"]["spec_confirmed"], rows["t-b"]["spec_confirmed"]))
        self.assertIn({"code": "spec_not_ready"}, rows["t-a"]["warnings"])

    def test_unreadable_log_still_uses_shared_gates(self):
        self.seed()
        self.bd("update", "t-a", "--set-metadata", 'gates={"requirement_confirmed": {"actor": "x", "at": "y"}}')
        self.events_path().write_text("{not json\n", encoding="utf-8")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertIn("warning: event log unreadable:", err)
        rows = {row["id"]: row for row in json.loads(out)["epics"]}
        self.assertEqual((True, False), (rows["t-a"]["spec_confirmed"], rows["t-b"]["spec_confirmed"]))

    def test_unreadable_event_log_degrades_with_a_warning(self):
        self.seed()
        self.events_path().write_text("{not json\n", encoding="utf-8")
        code, out, err = self.run_cli("show", "t-m1", "--json")
        self.assertEqual(0, code, err)
        self.assertIn("warning: event log unreadable:", err)
        self.assertIn("spec readiness unknown", err)
        self.assertTrue(all(row["spec_confirmed"] is None for row in json.loads(out)["epics"]))

    def test_req_011_list_exact_payload(self):
        self.seed()
        code, out, err = self.run_cli("list", "--json")
        self.assertEqual(0, code, err)
        self.assertEqual({
            "schema": 1, "today": "2026-10-29", "unassigned_epics": 0, "forecast": None,
            "days_per_point": {"value": 1.0, "measured_epics": 0, "assumed": True},
            "milestones": [{"id": "t-m1", "title": "M1", "status": "planned", "start": "2026-11-02",
                            "end": "2026-11-04", "kickoff": None, "lanes": 1, "finish": "2026-11-06",
                            "epics": {"total": 2, "closed": 0, "moved_out": 0}, "warnings": 3, "error": None,
                            "velocity": {"committed_points": None, "completed_points": 0, "added_points": 0,
                                         "spilled_points": 0, "spilled_epics": [], "say_do": None,
                         "days_per_point": None, "planned_days_per_point": None, "accuracy": None}}]}, json.loads(out))

    def test_req_009_preview_does_not_write(self):
        self.seed()
        before = beads_store(self.root)
        code, out, err = self.run_cli("show", "t-m1", "--start", "2026-11-16", "--json")
        self.assertEqual(0, code, err)
        payload = json.loads(out)
        self.assertEqual(("2026-11-16", True), (payload["schedule_start"], payload["preview"]))
        self.assertEqual(before, beads_store(self.root))

    def test_req_011_cycle_fails_show_but_not_list(self):
        self.seed()
        self.bd("create", "M2", "--id", "t-m2", "--type", "milestone",
                "--metadata", '{"start":"2026-12-01","end":"2026-12-31"}')
        for name in ("x", "y"):
            self.epic(f"t-{name}", name.upper(), "t-m2")
        self.bd("dep", "add", "t-x", "t-y")
        # bd 1.0.5 refuses to store a cycle (even with --no-cycle-check or via import), so add the
        # second edge to the rows the CLI reads; a cycle can still arrive from a hand-edited shared database.
        real = milestone_cli._beads(self.root)
        real["t-y"]["dependencies"] = [{"issue_id": "t-y", "depends_on_id": "t-x", "type": "blocks"}]
        patch = mock.patch.object(milestone_cli, "_beads", return_value=real)
        patch.start()
        self.addCleanup(patch.stop)
        code, _, err = self.run_cli("show", "t-m2", "--json")
        self.assertEqual(1, code)
        self.assertIn("dependency cycle", err)
        code, out, err = self.run_cli("list", "--json")
        self.assertEqual(0, code, err)
        errors = {entry["id"]: entry["error"] for entry in json.loads(out)["milestones"]}
        self.assertIsNone(errors["t-m1"])
        self.assertIn("dependency cycle", errors["t-m2"])

    def test_show_unknown_id_or_epic_exits_1_naming_the_id(self):
        self.seed()
        for bead_id in ("t-nope", "t-a"):
            code, _, err = self.run_cli("show", bead_id, "--json")
            self.assertEqual(1, code)
            self.assertIn(bead_id, err)

    def test_show_rejects_a_bad_start_date(self):
        self.seed()
        code, _, err = self.run_cli("show", "t-m1", "--start", "soon", "--json")
        self.assertEqual(1, code)
        self.assertIn("not an ISO date", err)

    def test_req_011_list_text_with_bad_kickoff(self):
        self.bd("create", "Bad", "--id", "t-bad", "--type", "milestone",
                "--metadata", '{"start":"2026-11-02","end":"2026-11-04","kickoff":"garbage"}')
        self.bd("create", "Good", "--id", "t-good", "--type", "milestone",
                "--metadata", '{"start":"2026-12-01","end":"2026-12-31"}')
        code, out, err = self.run_cli("list")
        self.assertEqual(0, code, err)
        self.assertIn("t-bad", out)
        self.assertIn("t-good", out)
        self.assertIn("error:", out)
        self.assertIn("unassigned roadmap epics: 0", out)

    def show(self, bead_id):
        return json.loads(self.bd("show", bead_id, "--json"))[0]

    def seed_writes(self):
        cached_beads(self._templates.name, "seed_writes", self.root, self.write_seed_writes)

    def write_seed_writes(self):
        self.bd("create", "M1", "--id", "t-m1", "--type", "milestone",
                "--metadata", '{"start":"2026-11-02","end":"2026-11-30"}')
        self.bd("create", "M2", "--id", "t-m2", "--type", "milestone",
                "--metadata", '{"start":"2026-12-01","end":"2026-12-31"}')
        self.bd("create", "MC", "--id", "t-mc", "--type", "milestone",
                "--metadata", '{"start":"2026-01-01","end":"2026-01-31"}')
        self.epic("t-a", "A", "t-m1")
        self.epic("t-ac", "AC", "t-mc")
        self.bd("create", "task", "--id", "t-task", "--type", "task")
        self.bd("create", "E0", "--id", "t-e0", "--type", "epic")
        self.epic("t-x", "X", "t-e0")

    def refused(self, *argv):
        before = beads_store(self.root)
        code, _, err = self.run_cli(*argv)
        self.assertEqual(1, code, err)
        self.assertEqual(before, beads_store(self.root))
        return err

    def write_roadmap(self, body):
        path = self.root / ".planning/roadmap.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Roadmap: T\n\n## Constraints\n\n" + body, encoding="utf-8")

    def test_lanes_on_create_and_update(self):
        code, out, err = self.run_cli("create", "M1", "--start", "2026-11-02", "--end", "2026-12-18", "--lanes", "2")
        self.assertEqual(0, code, err)
        self.assertEqual({"start": "2026-11-02", "end": "2026-12-18", "lanes": 2}, self.show(out.strip())["metadata"])
        self.assertEqual(2, json.loads(self.run_cli("show", out.strip(), "--json")[1])["lanes"])
        self.assertEqual(0, self.run_cli("update", out.strip(), "--lanes", "3")[0])
        self.assertEqual("3", str(self.show(out.strip())["metadata"]["lanes"]))
        self.assertEqual(3, json.loads(self.run_cli("show", out.strip(), "--json")[1])["lanes"])

    def test_bad_lanes_is_refused_before_any_write(self):
        for value in ("0", "-1", "two", ""):
            err = self.refused("create", "M1", "--start", "2026-11-02", "--end", "2026-12-18", "--lanes", value)
            self.assertIn("lanes must be a positive whole number", err)

    def test_list_forecast_line_uses_roadmap_lanes_and_deadline(self):
        self.seed()
        self.bd("create", "R1", "--id", "t-r1", "--type", "epic", "--labels", "roadmap", "--estimate", "480")
        self.bd("update", "t-a", "--add-label", "roadmap")
        self.bd("update", "t-b", "--add-label", "roadmap")
        self.write_roadmap("- AI capacity: 2 accounts\n- Deadline: 2026-11-13\n")
        code, out, err = self.run_cli("list")
        self.assertEqual(0, code, err)
        self.assertIn("forecast: finish 2026-11-09, deadline 2026-11-13, 4 working days spare, lanes 2, 3 open epics", out)
        payload = json.loads(self.run_cli("list", "--json")[1])
        self.assertEqual(2, payload["milestones"][0]["lanes"])
        self.assertEqual("2026-11-09", payload["forecast"]["finish"])
        self.assertEqual([{"id": "t-m1", "start": "2026-11-02", "finish": "2026-11-06", "overflow_days": 2}],
                         payload["forecast"]["milestones"])
        chained = {row["id"]: row for row in payload["forecast"]["epics"]}
        self.assertEqual({"t-a": ("t-m1", 1, "2026-11-02", "2026-11-04"),
                          "t-b": ("t-m1", 2, "2026-11-05", "2026-11-06"),
                          "t-r1": (None, 1, "2026-11-09", "2026-11-09")},
                         {key: (row["milestone"], row["lane"], row["planned_start"], row["planned_end"])
                          for key, row in chained.items()})
        self.assertIn({"code": "overflow", "days": 2}, chained["t-b"]["warnings"])

    def test_list_forecast_without_deadline_and_with_a_bad_one(self):
        self.bd("create", "R1", "--id", "t-r1", "--type", "epic", "--labels", "roadmap")
        code, out, _ = self.run_cli("list")
        self.assertEqual(0, code)
        self.assertIn("forecast: finish 2026-10-29, no deadline, lanes 1, 1 open epics, 1 unestimated", out)
        self.write_roadmap("- Deadline: soon\n")
        code, out, _ = self.run_cli("list")
        self.assertEqual(0, code)
        self.assertIn("forecast: error: Deadline: soon is not a date (YYYY-MM-DD), lanes 1, 1 open epics, 1 unestimated", out)

    def test_default_lanes_chain(self):
        from workflow_core.milestone import Roadmap
        team = {"team": {"members": {"a@x.io": {"roles": ["dev"], "login": "a"}, "b@x.io": {"roles": ["dev"], "login": "b"},
                                     "pm@x.io": {"roles": ["pm"], "login": "p"}}}}
        self.assertEqual(4, milestone_cli._default_lanes(team, Roadmap(lanes=4)))
        self.assertEqual(2, milestone_cli._default_lanes(team, Roadmap()))
        self.assertEqual(("a@x.io", "b@x.io"), milestone_cli._builders(team))
        self.assertEqual(1, milestone_cli._default_lanes({}, Roadmap()))

    def test_req_001_create(self):
        code, out, err = self.run_cli("create", "M1", "--start", "2026-11-02", "--end", "2026-12-18")
        self.assertEqual(0, code, err)
        bead = self.show(out.strip())
        self.assertEqual("milestone", bead["issue_type"])
        self.assertEqual({"start": "2026-11-02", "end": "2026-12-18"}, bead["metadata"])
        self.assertFalse(bead.get("labels"))
        code, shown, _ = self.run_cli("show", bead["id"], "--json")
        self.assertEqual("planned", json.loads(shown)["status"])

    def test_req_001_create_refusals(self):
        err = self.refused("create", "M1", "--start", "2026-12-18", "--end", "2026-11-02")
        self.assertIn("2026-12-18", err)
        self.assertIn("2026-11-02", err)
        self.refused("create", "M1", "--start", "2026-13-01", "--end", "2026-12-18")

    def test_req_002_update(self):
        self.seed_writes()
        code, _, err = self.run_cli("update", "t-m1", "--end", "2027-01-15")
        self.assertEqual(0, code, err)
        self.assertEqual({"start": "2026-11-02", "end": "2027-01-15"}, self.show("t-m1")["metadata"])
        self.refused("update", "t-m1", "--start", "2027-02-01")
        self.bd("close", "t-ac")
        self.bd("close", "t-mc")
        self.refused("update", "t-mc", "--title", "Y")
        self.refused("update", "t-a", "--title", "X")

    def metadata(self, bead_id):
        return self.show(bead_id).get("metadata") or {}

    def seed_roadmap(self):
        self.seed_writes()
        self.bd("update", "t-a", "--add-label", "roadmap")

    def test_us1_points_write_reason_and_history(self):
        self.seed_roadmap()
        code, out, err = self.run_cli("points", "t-a", "5", "--reason", "12 screens, high: payments")
        self.assertEqual(0, code, err)
        self.assertIn("points of t-a set to 5", out)
        meta = self.metadata("t-a")
        self.assertEqual("5", str(meta["points"]))
        self.assertEqual("12 screens, high: payments", meta["points_reason"])
        history = meta["points_history"]
        history = json.loads(history) if isinstance(history, str) else history
        self.assertEqual([None, 5, "roadmap"], [history[0]["from"], history[0]["to"], history[0]["stage"]])
        self.assertEqual(0, self.run_cli("points", "t-a", "8", "--reason", "x", "--stage", "discuss")[0])
        history = self.metadata("t-a")["points_history"]
        history = json.loads(history) if isinstance(history, str) else history
        self.assertEqual([5, 8, "discuss"], [history[1]["from"], history[1]["to"], history[1]["stage"]])

    def test_us1_points_refusals_write_nothing(self):
        self.seed_roadmap()
        for bad in ("4", "0", "34", "x", "\u00b2"):
            with self.subTest(bad=bad):
                self.assertIn("1, 2, 3, 5, 8, 13, 21", self.refused("points", "t-a", bad, "--reason", "x"))
        self.assertIn("--reason must not be empty", self.refused("points", "t-a", "5", "--reason", " "))
        self.refused("points", "t-m1", "5", "--reason", "x")
        self.refused("points", "t-missing", "5", "--reason", "x")
        self.bd("close", "t-a")
        self.refused("points", "t-a", "5", "--reason", "x")
        self.assertNotIn("points", self.metadata("t-a"))

    def test_us3_points_locked_after_kick_start(self):
        self.seed_roadmap()
        self.assertEqual(0, self.run_cli("points", "t-a", "5", "--reason", "x")[0])
        self.assertEqual(0, self.run_cli("kickstart", "t-m1", "--date", "2026-11-02")[0])
        meta = self.metadata("t-m1")
        self.assertEqual("5", str(meta["committed_points"]))
        self.assertEqual("1.0", str(float(meta["planned_days_per_point"])))
        self.assertIn("/milestone-close", self.refused("points", "t-a", "8", "--reason", "x"))
        code, _, err = self.run_cli("points", "t-a", "8", "--reason", "slipped", "--stage", "close")
        self.assertEqual(0, code, err)
        code, _, err = self.run_cli("kickstart", "t-m1", "--date", "2026-11-03")
        self.assertEqual(0, code)
        self.assertIn("commitment changed from 5 to 8 points", err)
        self.assertEqual("8", str(self.metadata("t-m1")["committed_points"]))
        code, _, err = self.run_cli("kickstart", "t-m1", "--date", "2026-11-04")
        self.assertEqual(0, code)
        self.assertNotIn("commitment changed", err)

    def test_us2_estimate_refused_once_points_exist(self):
        self.seed_roadmap()
        self.assertEqual(0, self.run_cli("points", "t-a", "3", "--reason", "x")[0])
        self.assertIn("gin points", self.refused("estimate", "t-a", "5"))

    def test_show_and_list_report_points_and_pace(self):
        self.seed_roadmap()
        self.assertEqual(0, self.run_cli("points", "t-a", "3", "--reason", "x")[0])
        shown = json.loads(self.run_cli("show", "t-m1", "--json")[1])
        row = next(row for row in shown["epics"] if row["id"] == "t-a")
        self.assertEqual((3, 3, "points"), (row["points"], row["estimate_days"], row["estimate_source"]))
        self.assertEqual({"value": 1.0, "measured_epics": 0, "assumed": True}, shown["days_per_point"])
        self.assertIn("velocity", shown)
        self.assertIn("3pt/3d", self.run_cli("show", "t-m1")[1])
        self.assertIn("days per point: 1.0 (assumed)", self.run_cli("list")[1])

    def test_points_accept_any_open_epic(self):
        self.seed_writes()
        code, out, err = self.run_points("t-e0", "5", "--reason", "3 stories")
        self.assertEqual(0, code, err)
        self.assertIn("points of t-e0 set to 5", out)
        meta = self.metadata("t-e0")
        self.assertEqual(("5", "3 stories"), (str(meta["points"]), meta["points_reason"]))
        self.assertEqual(0, self.run_points("t-e0", "8", "--reason", "x", "--stage", "discuss")[0])
        self.assertEqual([[None, 5, "roadmap"], [5, 8, "discuss"]], self.history("t-e0"))
        self.assertEqual(0, self.run_points("t-ac", "3", "--reason", "x")[0])

    def test_points_refuse_a_bead_that_is_not_an_epic(self):
        self.seed_writes()
        before = beads_store(self.root)
        code, _, err = self.run_points("t-task", "5", "--reason", "x")
        self.assertEqual(1, code)
        self.assertIn("points error: t-task is not an epic", err)
        self.assertEqual(before, beads_store(self.root))

    def test_milestone_points_is_an_alias_of_gin_points(self):
        self.seed_writes()
        self.assertEqual((0, "points of t-e0 set to 5\n"),
                         self.run_points("t-e0", "5", "--reason", "x", "--stage", "discuss")[:2])
        self.assertEqual((0, "points of t-x set to 5\n"),
                         self.run_cli("points", "t-x", "5", "--reason", "x", "--stage", "discuss")[:2])
        for epic in ("t-e0", "t-x"):
            meta = self.metadata(epic)
            self.assertEqual(("5", "x", [[None, 5, "discuss"]]),
                             (str(meta["points"]), meta["points_reason"], self.history(epic)))
        self.assertIn("points error: t-task is not an epic", self.refused("points", "t-task", "5", "--reason", "x"))

    def test_gin_points_is_a_top_command(self):
        self.seed_writes()
        done = gw(self.root, "points", "t-e0", "3", "--reason", "x")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("points of t-e0 set to 3", done.stdout)

    def test_req_003_kickstart(self):
        self.seed_writes()
        self.assertEqual(0, self.run_cli("kickstart", "t-m1", "--date", "2026-11-16")[0])
        self.assertEqual("2026-11-16", self.show("t-m1")["metadata"]["kickoff"])
        status = lambda: json.loads(self.run_cli("show", "t-m1", "--json")[1])["status"]
        self.assertEqual("scheduled", status())
        self.assertEqual(0, self.run_cli("kickstart", "t-m1", "--date", "2026-10-26")[0])
        self.assertEqual("active", status())
        self.assertEqual(0, self.run_cli("kickstart", "t-m1")[0])
        meta = self.show("t-m1")["metadata"]
        self.assertEqual(("2026-11-02", "2026-11-30", "2026-10-29"), (meta["start"], meta["end"], meta["kickoff"]))
        self.assertEqual("0", str(meta["committed_points"]))
        self.bd("close", "t-ac")
        self.bd("close", "t-mc")
        self.refused("kickstart", "t-mc")

    def spill_seed(self):
        self.seed_writes()
        for n in (1, 2, 3):
            self.epic(f"t-e{n}", f"E{n}", "t-m1")
        for epic in ("t-a", "t-e1", "t-e2", "t-e3"):
            self.bd("update", epic, "--add-label", "roadmap")

    def test_closed_milestone_keeps_its_spillover_and_recommits(self):  # gin-workflow-59tb
        self.spill_seed()
        code, _, err = self.run_cli("kickstart", "t-m1", "--date", "2026-10-20")
        self.assertEqual(0, code, err)
        self.assertIn("no points on t-a, t-e1, t-e2, t-e3", err)
        for epic in ("t-a", "t-e1", "t-e2", "t-e3"):
            self.assertEqual(0, (r := self.run_points(epic, "5", "--reason", "x", "--stage", "close"))[0], r)
        self.bd("close", "t-a")
        self.bd("close", "t-e1")
        self.assertEqual(0, self.run_cli("move", "t-e2", "t-e3", "--to", "t-m2")[0])
        self.assertEqual(0, self.run_cli("close", "t-m1", "--reason", "x")[0])
        listed = {e["id"]: e for e in json.loads(self.run_cli("list", "--all", "--json")[1])["milestones"]}
        self.assertEqual({"total": 4, "closed": 2, "moved_out": 2}, listed["t-m1"]["epics"])
        shown = json.loads(self.run_cli("show", "t-m1", "--json")[1])
        self.assertEqual([("t-e2", "t-m2"), ("t-e3", "t-m2")], [(r["id"], r["moved_out_to"]) for r in shown["moved_out"]])
        self.assertEqual((0, 10, ["t-e2", "t-e3"]), (shown["velocity"]["committed_points"],
                         shown["velocity"]["spilled_points"], shown["velocity"]["spilled_epics"]))
        code, out, err = self.run_cli("kickstart", "t-m1", "--recommit")
        self.assertEqual(0, code, err)
        self.assertEqual("20", str(self.metadata("t-m1")["committed_points"]))
        self.assertIn("0 -> 20", self.bd("comments", "t-m1"))
        shown = json.loads(self.run_cli("show", "t-m1", "--json")[1])
        self.assertEqual(0.5, shown["velocity"]["say_do"])

    def test_recommit_refuses_a_milestone_without_kickoff_and_a_date(self):
        self.spill_seed()
        self.assertIn("no kickoff", self.refused("kickstart", "t-m1", "--recommit"))
        self.run_cli("kickstart", "t-m1", "--date", "2026-10-20")
        self.assertIn("drop --date", self.refused("kickstart", "t-m1", "--recommit", "--date", "2026-10-21"))

    def test_kickstart_without_date_counts_an_epic_reparented_without_a_trace(self):
        self.spill_seed()
        self.run_points("t-e1", "5", "--reason", "x")
        self.bd("update", "t-e1", "--parent", "t-m2")  # no milestone_moves entry
        self.assertEqual(0, self.run_cli("kickstart", "t-m2")[0])
        self.assertEqual("5", str(self.metadata("t-m2")["committed_points"]))
        self.assertEqual(0, self.run_cli("kickstart", "t-m1")[0])
        self.assertEqual("0", str(self.metadata("t-m1")["committed_points"]))

    def test_past_date_kickstart_includes_epics_closed_after_it(self):
        self.spill_seed()
        for epic in ("t-a", "t-e1"):
            self.run_points(epic, "5", "--reason", "x")
        self.bd("close", "t-e1")
        self.assertEqual(0, self.run_cli("kickstart", "t-m1", "--date", "2026-10-20")[0])
        self.assertEqual("10", str(self.metadata("t-m1")["committed_points"]))
        self.today = date.today() + timedelta(days=1)  # after the real closed_at of t-e1
        self.assertEqual(0, self.run_cli("kickstart", "t-m1")[0])
        self.assertEqual("5", str(self.metadata("t-m1")["committed_points"]))

    def test_req_005_move(self):
        self.seed_writes()
        self.assertEqual(0, self.run_cli("move", "t-a", "--to", "t-m2")[0])
        self.assertEqual("t-m2", self.show("t-a")["parent"])
        moves = self.moves("t-a")
        self.assertEqual("t-m1", moves[-1]["from"])
        self.assertEqual("t-m2", moves[-1]["to"])
        self.assertEqual("unknown", moves[-1]["actor"])
        self.assertRegex(moves[-1]["at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(0, self.run_cli("move", "t-a", "--to", "none")[0])
        self.assertIsNone(self.show("t-a").get("parent"))
        moves = self.moves("t-a")
        self.assertEqual(2, len(moves))
        self.assertEqual("t-m2", moves[-1]["from"])
        self.assertIsNone(moves[-1]["to"])
        self.refused("move", "t-a", "t-task", "--to", "t-m1")
        self.refused("move", "t-a", "--to", "t-task")
        self.assertIn("t-e0", self.refused("move", "t-x", "--to", "t-m1"))
        self.bd("close", "t-ac")
        self.bd("close", "t-mc")
        self.refused("move", "t-ac", "--to", "t-m2")
        self.refused("move", "t-ac", "--to", "none")
        self.refused("move", "t-a", "--to", "t-mc")
        self.epic("t-b", "B", "t-m1")
        self.bd("close", "t-b")
        self.assertEqual(0, self.run_cli("move", "t-b", "--to", "t-m2")[0])

    def moves(self, epic):
        stored = self.show(epic)["metadata"]["milestone_moves"]
        return json.loads(stored) if isinstance(stored, str) else stored

    def test_move_traces_each_epic_separately(self):
        self.seed_writes()
        self.bd("create", "B", "--id", "t-b", "--type", "epic")
        self.assertEqual(0, self.run_cli("move", "t-a", "--to", "t-m2")[0])
        self.assertEqual(0, self.run_cli("move", "t-a", "t-b", "--to", "t-m1")[0])
        self.assertEqual(["t-m1", "t-m2"], [m["from"] for m in self.moves("t-a")])
        self.assertEqual([None], [m["from"] for m in self.moves("t-b")])

    def test_move_with_unreadable_trace_warns(self):
        self.seed_writes()
        self.bd("update", "t-a", "--set-metadata", "milestone_moves=not json")
        code, _, err = self.run_cli("move", "t-a", "--to", "t-m2")
        self.assertEqual(0, code)
        self.assertIn("warning:", err)
        self.assertEqual("t-m2", self.show("t-a")["parent"])

    def test_move_trace_failure_warns_and_keeps_move(self):
        self.seed_writes()
        real = milestone_cli._bd

        def flaky(root, argv, actor=""):
            if "--set-metadata" in argv and argv[-1].startswith("milestone_moves="):
                raise milestone_cli.MilestoneError("boom")
            return real(root, argv, actor)

        with mock.patch.object(milestone_cli, "_bd", flaky):
            code, _, err = self.run_cli("move", "t-a", "--to", "t-m2")
        self.assertEqual(0, code)
        self.assertIn("warning: t-a moved but milestone_moves not recorded: boom", err)
        self.assertEqual("t-m2", self.show("t-a")["parent"])

    def test_req_005_partial_move_names_moved_and_failed(self):
        self.seed_writes()
        self.epic("t-b", "B", "t-m1")
        real, calls = milestone_cli._bd, []

        def flaky(root, argv, actor=""):
            if argv[0] == "update" and "--parent" in argv:
                calls.append(argv)
                if len(calls) == 2:
                    raise milestone_cli.MilestoneError("boom")
            return real(root, argv, actor)

        with mock.patch.object(milestone_cli, "_bd", flaky):
            code, _, err = self.run_cli("move", "t-a", "t-b", "--to", "t-m2")
        self.assertEqual(1, code)
        self.assertIn("moved t-a", err)
        self.assertIn("t-b failed", err)

    def test_req_006_estimate(self):
        self.seed_writes()
        self.assertEqual(0, self.run_cli("estimate", "t-a", "5")[0])
        self.assertEqual(2400, self.show("t-a")["estimated_minutes"])
        for bad in ("0", "-1", "1.5", "x"):
            self.assertEqual(1, self.run_cli("estimate", "t-a", bad)[0])
            self.assertEqual(2400, self.show("t-a")["estimated_minutes"])
        self.refused("estimate", "t-m1", "3")

    def test_req_010_close(self):
        self.seed_writes()
        self.assertEqual(2, self.run_cli("close", "t-m1")[0])
        self.assertIn("t-a", self.refused("close", "t-m1", "--reason", "x"))
        self.assertEqual("open", self.show("t-m1")["status"])
        self.bd("close", "t-a")
        self.assertEqual(0, self.run_cli("close", "t-m1", "--reason", "catalog shipped")[0])
        self.assertEqual("closed", self.show("t-m1")["status"])
        self.assertEqual("catalog shipped", self.show("t-m1")["close_reason"])

    def test_usage_error_exits_2(self):
        code, _, _ = self.run_cli("show")
        self.assertEqual(2, code)

    def test_req_014_markdown_tracking_exits_1(self):
        root = self.copy_template(self.markdown_template, "markdown-repo")
        code, out, err = self.run_cli("list", "--json", root=root)
        self.assertEqual(1, code)
        self.assertEqual("", out)
        self.assertIn("providers.task_tracking: beads", err)

    def test_list_without_setup_names_setup(self):
        root = Path(self._directory.name) / "bare"
        root.mkdir()
        code, out, err = self.run_cli("list", "--json", root=root)
        self.assertEqual(1, code)
        self.assertEqual("", out)
        self.assertIn("gin setup is required", err)


class MalformedPointsWarningTests(unittest.TestCase):
    def test_open_epic_without_the_roadmap_label_is_warned(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            milestone_cli._warn_malformed_metadata([
                {"id": "e1", "issue_type": "epic", "status": "open", "labels": [], "metadata": {"points": "4"}},
                {"id": "e2", "issue_type": "epic", "status": "closed", "labels": [], "metadata": {"points": "4"}}])
        self.assertEqual("warning: e1: malformed points metadata ignored\n", err.getvalue())


class ShowTextTests(unittest.TestCase):
    def text(self, *beads, deadline=None):
        items = {item["id"]: item for item in beads}
        payload = milestone.show_payload(items["m1"], items, None, date(2026, 10, 29), deadline=deadline)
        return milestone_cli._show_text(payload)

    @staticmethod
    def item(bead_id, **fields):
        return {"id": bead_id, "title": bead_id, "status": "open", "issue_type": "epic", "parent": "m1", **fields}

    def milestone(self):
        return {"id": "m1", "title": "M", "status": "open", "issue_type": "milestone",
                "metadata": {"start": "2026-11-02", "end": "2026-11-30"}}

    def test_assumed_days_print_with_a_question_mark(self):
        out = self.text(self.milestone(), self.item("a", estimated_minutes=960), self.item("u"))
        self.assertIn("a 2026-11-02..2026-11-03 2d", out)
        self.assertIn("u 2026-11-04..2026-11-05 2d? unestimated", out)

    def test_closed_unestimated_epic_prints_a_dash(self):
        out = self.text(self.milestone(), self.item("u", status="closed"))
        self.assertIn("u 2026-11-02..2026-11-02 -d unestimated", out)

    def test_points_print_with_days(self):
        out = self.text(self.milestone(), self.item("p", metadata={"points": 5}))
        self.assertIn("p 2026-11-02..2026-11-06 5pt/5d", out)

    def test_integration_line_only_when_set(self):
        items = (self.milestone(), self.item("a", estimated_minutes=960))
        self.assertNotIn("integration:", self.text(*items))
        with_date = {**self.milestone(), "metadata": {"start": "2026-11-02", "end": "2026-11-30",
                                                      "integration": "2026-11-03"}}
        self.assertIn("integration: 2026-11-03", self.text(with_date, items[1]))

    def test_deadline_line_only_when_set(self):
        self.assertNotIn("deadline:", self.text(self.milestone()))
        self.assertIn("deadline: 2026-11-13", self.text(self.milestone(), deadline=date(2026, 11, 13)))


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class MilestoneTeamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._cache = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._cache.cleanup)

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)

    def repo(self, name, email, team=TEAM_TEXT):
        root = make_team_repo(Path(self._directory.name) / name, email=email, team=team)
        init_beads(root)
        cached_beads(self._cache.name, "m1", root, lambda: self.bd(
            root, "create", "M1", "--id", "t-m1", "--type", "milestone",
            "--metadata", '{"start":"2026-11-02","end":"2026-11-04"}'))
        return root

    def bd(self, root, *args):
        return subprocess.run(["bd", *args], cwd=root, text=True, capture_output=True, check=True,
                              stdin=subprocess.DEVNULL, timeout=60).stdout

    def metadata(self, root, bead_id):
        return json.JSONDecoder().raw_decode(self.bd(root, "show", bead_id, "--json").lstrip())[0][0].get("metadata")

    def run_cli(self, root, *argv):
        err = io.StringIO()
        with mock.patch.object(milestone_cli, "_today", return_value=date(2026, 10, 29)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = milestone_cli.main([*argv, "--repository", str(root)])
        return code, err.getvalue()

    def test_integration_writes_shows_and_clears(self):
        root = self.repo("ba", "an@corp.com")
        self.assertEqual(0, self.run_cli(root, "update", "t-m1", "--integration", "2026-11-03")[0])
        self.assertEqual("2026-11-03", self.metadata(root, "t-m1")["integration"])
        self.assertEqual(1, self.run_cli(root, "update", "t-m1", "--integration", "soon")[0])
        self.assertEqual("2026-11-03", self.metadata(root, "t-m1")["integration"])
        self.assertEqual(0, self.run_cli(root, "update", "t-m1", "--integration", "none")[0])
        self.assertNotIn("integration", self.metadata(root, "t-m1") or {})

    def test_req_012_milestone_writes_need_a_permitted_role(self):
        root = self.repo("dev", "em@corp.com")
        code, err = self.run_cli(root, "kickstart", "t-m1")
        self.assertEqual(2, code)
        self.assertIn("ba", err)
        self.assertNotIn("kickoff", self.metadata(root, "t-m1") or {})
        self.assertEqual(0, self.run_cli(self.repo("ba", "an@corp.com"), "kickstart", "t-m1")[0])
        open_team = self.repo("open", "em@corp.com", TEAM.format(host="github"))
        self.assertEqual(0, self.run_cli(open_team, "kickstart", "t-m1")[0])

    def test_points_need_a_permitted_role(self):
        root = self.repo("dev", "em@corp.com")
        self.bd(root, "create", "E", "--id", "t-e", "--type", "epic")
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = points_cli.main(["t-e", "5", "--reason", "x", "--repository", str(root)])
        self.assertEqual(2, code)
        self.assertIn("ba", err.getvalue())
        self.assertNotIn("points", self.metadata(root, "t-e") or {})

    def test_req_016_rejected_or_timed_out_push_keeps_the_local_write(self):
        root = self.repo("ba", "an@corp.com", TEAM_TEXT + "  beads_sync: {remote: x}\n")
        for error, day in ((team_beads.SyncConflict("rejected"), "2026-11-16"),
                           (subprocess.TimeoutExpired("bd", 120), "2026-11-17")):
            with self.subTest(error=type(error).__name__):
                with mock.patch.object(team_beads, "sync", return_value={"status": "synced"}), \
                        mock.patch.object(team_beads, "push", side_effect=error):
                    code, err = self.run_cli(root, "kickstart", "t-m1", "--date", day)
                self.assertEqual(1, code)
                self.assertIn("kickoff written locally but not pushed", err)
                self.assertEqual(day, self.metadata(root, "t-m1")["kickoff"])

    def test_away_writes_validates_and_removes(self):
        root = self.repo("ba", "an@corp.com")
        code, err = self.run_cli(root, "update", "t-m1", "--away", "binh@corp.com:2026-11-03..2026-11-04",
                                 "--away", "chi@corp.com:2026-11-02")
        self.assertEqual(0, code, err)
        stored = lambda: (lambda v: v if isinstance(v, dict) else json.loads(v))(self.metadata(root, "t-m1")["away"])
        away = stored()
        self.assertEqual({"binh@corp.com": ["2026-11-03..2026-11-04"], "chi@corp.com": ["2026-11-02..2026-11-02"]}, away)
        for bad in ("nobody@corp.com:2026-11-03", "binh@corp.com:2026-11-05..2026-11-03", "binh@corp.com:soon"):
            code, err = self.run_cli(root, "update", "t-m1", "--away", bad)
            self.assertEqual(1, code, bad)
        self.assertEqual(away, stored())
        self.assertEqual(0, self.run_cli(root, "update", "t-m1", "--away", "chi@corp.com:none")[0])
        self.assertEqual({"binh@corp.com": ["2026-11-03..2026-11-04"]}, stored())
        self.bd(root, "update", "t-m1", "--set-metadata",
                'away={"binh@corp.com": ["2026-11-03..2026-11-04"], "gone@corp.com": ["2026-11-02"]}')
        self.assertEqual(1, self.run_cli(root, "update", "t-m1", "--away", "gone@corp.com:2026-11-05")[0])
        self.assertEqual(0, self.run_cli(root, "update", "t-m1", "--away", "gone@corp.com:none")[0])
        self.assertEqual({"binh@corp.com": ["2026-11-03..2026-11-04"]}, stored())

    def test_team_write_records_the_member_as_actor(self):
        root = self.repo("ba", "an@corp.com")
        code, err = self.run_cli(root, "create", "M2", "--start", "2026-11-02", "--end", "2026-12-18")
        self.assertEqual(0, code, err)
        rows = json.JSONDecoder().raw_decode(self.bd(root, "list", "--all", "--json").lstrip())[0]
        (new,) = [row["id"] for row in rows if row["id"] != "t-m1"]
        bead = json.JSONDecoder().raw_decode(self.bd(root, "show", new, "--json").lstrip())[0][0]
        self.assertEqual("an@corp.com", bead["created_by"])

    def test_req_016_failed_pull_writes_nothing(self):
        root = self.repo("ba", "an@corp.com", TEAM_TEXT + "  beads_sync: {remote: x}\n")
        with mock.patch.object(team_beads, "sync", side_effect=team_beads.SyncConflict("conflict")), \
                mock.patch.object(team_beads, "push") as push:
            code, err = self.run_cli(root, "create", "M2", "--start", "2026-12-01", "--end", "2026-12-31")
        self.assertEqual(1, code)
        self.assertIn("nothing written", err)
        push.assert_not_called()
        rows = json.JSONDecoder().raw_decode(self.bd(root, "list", "--all", "--json").lstrip())[0]
        self.assertEqual(["t-m1"], [row["id"] for row in rows])

if __name__ == "__main__":
    unittest.main()
