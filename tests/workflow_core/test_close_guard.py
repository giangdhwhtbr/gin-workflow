import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))

from workflow_core import close_guard  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from tests.workflow_core.test_tasks import ENV, gw  # noqa: E402


class CloseGuardTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name) / "repo"
        (self.root / ".claude").mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "init"], cwd=self.root, env=ENV, check=True)

    def init(self, ledger):
        done = gw(self.root, "setup", "init", "--harness", "claude", "--non-interactive", "--approve",
                  "--set", "providers.task_tracking=markdown",
                  "--set", f"project.review_ledger={'true' if ledger else 'false'}")
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        for argv in (("--id", "ep-1", "--type", "epic", "Epic"), ("--id", "ep-1.1", "--parent", "ep-1", "Track"),
                     ("--id", "loose", "Loose")):
            created = gw(self.root, "task", "create", *argv, "--json")
            self.assertEqual(0, created.returncode, created.stderr)

    def status(self, bead):
        return json.loads(gw(self.root, "task", "show", bead, "--json").stdout)[0]["status"]

    def test_us7_unreviewed_track_is_refused(self):
        self.init(ledger=True)
        closed = gw(self.root, "task", "close", "ep-1.1", "--reason", "done")
        self.assertEqual(2, closed.returncode, closed.stderr)
        self.assertIn("ep-1.1: review ledger not approved (no review ledger)", closed.stderr)
        self.assertEqual("open", self.status("ep-1.1"))

    def test_us7_waiver_is_recorded_and_the_track_closes(self):
        self.init(ledger=True)
        closed = gw(self.root, "task", "close", "ep-1.1", "--waive-review", "spike, no code", "--actor", "u")
        self.assertEqual(0, closed.returncode, closed.stderr)
        self.assertEqual("closed", self.status("ep-1.1"))
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual([("ep-1.1", "ep-1", "spike, no code", "u")],
                         [(e.task_id, e.workflow_id, e.payload["reason"], e.actor)
                          for e in events if e.event_type == "review.waived"])

    def waived_workflow(self, workflow, epic):
        WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
            event_type="orchestration.ready", workflow_id=workflow, actor="a", payload={"epic": epic}))
        closed = gw(self.root, "task", "close", "ep-1.1", "--waive-review", "spike", "--actor", "u")
        self.assertEqual(0, closed.returncode, closed.stderr)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        return [e.workflow_id for e in events if e.event_type == "review.waived"]

    def test_the_waiver_of_a_child_recorded_as_its_own_epic_goes_to_the_child(self):
        self.init(ledger=True)
        self.assertEqual(["ep-1.1"], self.waived_workflow("ep-1.1", "ep-1.1"))

    def test_the_waiver_of_a_track_goes_to_the_workflow_of_its_epic(self):
        self.init(ledger=True)
        self.assertEqual(["wf"], self.waived_workflow("wf", "ep-1"))

    def git(self, *argv, cwd=None):
        return subprocess.run(["git", *argv], cwd=cwd or self.root, env=ENV, check=True, capture_output=True,
                              text=True).stdout.strip()

    def waive(self, note=False):
        """Waive the review of ep-1.1 after a new commit on HEAD; the `head` each review.waived event records. The
        stderr note that no commit was recorded appears exactly when `note` is set."""
        self.git("commit", "-q", "--allow-empty", "-m", "later on HEAD")
        closed = gw(self.root, "task", "close", "ep-1.1", "--waive-review", "spike", "--actor", "u")
        self.assertEqual(0, closed.returncode, closed.stderr)
        self.assertEqual(note, "the waiver of ep-1.1 records no commit" in closed.stderr, closed.stderr)
        if note:
            self.assertIn("the ship ledger path rule still judges its commits", closed.stderr)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        return [e.payload.get("head") for e in events if e.event_type == "review.waived"]

    def test_waiver_records_the_tip_of_the_track_branch(self):
        self.init(ledger=True)
        updated = gw(self.root, "task", "update", "ep-1.1", "--description",
                     "Plan: .planning/plans/2026-12-14-login.md, Track 1")
        self.assertEqual(0, updated.returncode, updated.stderr)
        self.git("branch", "feat/login-t1")
        tip = self.git("rev-parse", "feat/login-t1")
        self.assertEqual([tip], self.waive())

    def test_waiver_records_the_head_of_the_track_worktree(self):
        self.init(ledger=True)
        tree = self.root / ".planning/worktrees/ep-1.1"
        self.git("worktree", "add", "-q", "-b", "other-name", str(tree))
        self.git("commit", "-q", "--allow-empty", "-m", "in the track", cwd=tree)
        self.assertEqual([self.git("rev-parse", "HEAD", cwd=tree)], self.waive())

    def test_waiver_without_a_track_branch_or_worktree_records_no_commit(self):
        self.init(ledger=True)
        self.assertEqual([None], self.waive(note=True))

    def test_waiver_ignores_a_plain_folder_where_the_worktree_would_be(self):
        self.init(ledger=True)
        (self.root / ".planning/worktrees/ep-1.1").mkdir(parents=True)
        self.assertEqual([None], self.waive(note=True))

    def test_us7_waiver_needs_a_reason_and_an_actor(self):
        self.init(ledger=True)
        self.assertIn("--waive-review needs", close_guard.check(self.root, ["close", "ep-1.1", "--waive-review", " "])[1])

    def test_us7_every_id_is_checked_even_after_a_flag_value(self):
        self.init(ledger=True)
        error = close_guard.check(self.root, ["close", "loose", "--reason", "x", "ep-1.1"])[1]
        self.assertIn("ep-1.1: review ledger not approved", error)

    def test_us7_dash_value_is_not_an_error(self):
        self.init(ledger=True)
        argv = ["close", "loose", "--reason", "-done"]
        self.assertEqual((argv, None), close_guard.check(self.root, argv))

    def test_us7_flag_without_value_is_left_to_the_backend(self):
        self.init(ledger=True)
        argv = ["close", "loose", "--reason"]
        self.assertEqual((argv, None), close_guard.check(self.root, argv))

    def test_us7_abbreviated_flag_is_not_waive_review(self):
        self.init(ledger=True)
        error = close_guard.check(self.root, ["close", "ep-1.1", "--wa=x"])[1]
        self.assertIn("ep-1.1: review ledger not approved", error)

    def test_us7_waiver_forwards_the_rest_untouched(self):
        self.init(ledger=True)
        with mock.patch.object(close_guard, "_record_waiver") as record:
            result = close_guard.check(self.root, ["close", "ep-1.1", "--session", "S", "--waive-review=why",
                                                   "--actor", "u", "--reason", "-d"])
        self.assertEqual((["close", "ep-1.1", "--session", "S", "--reason", "-d"], None), result)
        record.assert_called_once_with(self.root, "ep-1.1", "ep-1", "why", "u", "")

    def test_us7_standalone_bead_closes_as_today(self):
        self.init(ledger=True)
        self.assertEqual((["close", "loose"], None), close_guard.check(self.root, ["close", "loose"]))

    def test_us7_ledger_off_closes_as_today(self):
        self.init(ledger=False)
        self.assertEqual((["close", "ep-1.1", "--reason", "done"], None),
                         close_guard.check(self.root, ["close", "ep-1.1", "--reason", "done"]))
        argv = ["close", "ep-1.1", "--session", "S", "--reason", "-done", "--actor=me"]
        self.assertEqual((argv, None), close_guard.check(self.root, argv))

    def test_us7_approved_ledger_closes(self):
        self.init(ledger=True)
        with mock.patch.object(close_guard, "_review_state", return_value=None):
            self.assertEqual((["close", "ep-1.1"], None), close_guard.check(self.root, ["close", "ep-1.1"]))

    def test_prep_task_without_ledger_closes_without_waiver(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-1", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        closed = gw(self.root, "task", "close", "prep-1", "--reason", "captured")
        self.assertEqual(0, closed.returncode, closed.stderr)
        self.assertEqual("closed", self.status("prep-1"))
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual([], [e for e in events if e.event_type == "review.waived"])

    def test_prep_task_with_ledger_in_worktree_unapproved_is_refused(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-2", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep 2", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        wt_dir = self.root / ".planning/worktrees/wt"
        subprocess.run(["git", "worktree", "add", "-q", "-b", "wt-branch", str(wt_dir)], cwd=self.root, check=True)
        ledger_path = wt_dir / ".planning/reviews/prep-2/review.json"
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps({"events": []}), encoding="utf-8")
        closed = gw(self.root, "task", "close", "prep-2", "--reason", "done")
        self.assertEqual(2, closed.returncode, closed.stderr)
        self.assertIn("prep-2: review ledger not approved", closed.stderr)
        self.assertEqual("open", self.status("prep-2"))

    def _child_track_worktree(self, bead):
        """A workspace child's track worktree `<P>/.planning/worktrees/<bead>` under a parent worktree `<P>`."""
        child = self.root / "apps/web"
        child.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=child, check=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "init"], cwd=child, env=ENV, check=True)
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8") + "workspace:\n  repos:\n"
                          "    - path: apps/web\n      url: file:///unused\n      shape: frontend\n",
                          encoding="utf-8")
        parent = self.root / ".planning/worktrees/p"
        subprocess.run(["git", "worktree", "add", "-q", "-b", "p-branch", str(parent)], cwd=self.root, check=True)
        track = parent / f".planning/worktrees/{bead}"
        subprocess.run(["git", "worktree", "add", "-q", "-b", "track-branch", str(track)], cwd=child, check=True)
        return parent, track

    def test_workspace_child_track_worktree_reads_ledger_from_parent_worktree(self):
        self.init(ledger=True)
        parent, track = self._child_track_worktree("ep-1.1")
        ledger_path = parent / ".planning/reviews/ep-1.1/review.json"
        ledger_path.parent.mkdir(parents=True)
        ledger_path.write_text(json.dumps({"events": []}), encoding="utf-8")
        closed = gw(track, "task", "close", "ep-1.1", "--reason", "done")
        self.assertEqual(2, closed.returncode, closed.stderr)
        self.assertIn("ep-1.1: review ledger not approved", closed.stderr)
        self.assertNotIn("no review ledger", closed.stderr)

    def test_prep_task_with_ledger_in_parent_worktree_is_guarded_from_child_track(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-3", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep 3", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        parent, track = self._child_track_worktree("prep-3")
        ledger_path = parent / ".planning/reviews/prep-3/review.json"
        ledger_path.parent.mkdir(parents=True)
        ledger_path.write_text(json.dumps({"events": []}), encoding="utf-8")
        closed = gw(track, "task", "close", "prep-3", "--reason", "done")
        self.assertEqual(2, closed.returncode, closed.stderr)
        self.assertIn("prep-3: review ledger not approved", closed.stderr)

    def test_prep_task_tracker_failure_is_refused(self):
        self.init(ledger=True)
        with mock.patch("workflow_core.tasks.query_result", return_value=(None, "bd crashed")):
            forward, error = close_guard.check(self.root, ["close", "prep-1"])
        self.assertIn("tracker unavailable: bd crashed", error)

    def test_prep_task_with_ledger_in_main_closed_from_worktree_is_refused(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-wt", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep WT", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        ledger_path = self.root / ".planning/reviews/prep-wt/review.json"
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps({"events": []}), encoding="utf-8")
        wt_dir = self.root / ".planning/worktrees/wt"
        subprocess.run(["git", "worktree", "add", "-q", "-b", "wt-branch", str(wt_dir)], cwd=self.root, check=True)
        forward, error = close_guard.check(wt_dir, ["close", "prep-wt"])
        self.assertIsNotNone(error)
        self.assertIn("prep-wt: review ledger not approved", error)

    def test_prep_task_with_ledger_in_main_closed_from_subdirectory_is_refused(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-sub", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep Sub", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        ledger_path = self.root / ".planning/reviews/prep-sub/review.json"
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps({"events": []}), encoding="utf-8")
        sub_dir = self.root / "sub"
        sub_dir.mkdir(parents=True, exist_ok=True)
        forward, error = close_guard.check(sub_dir, ["close", "prep-sub"])
        self.assertIsNotNone(error)
        self.assertIn("prep-sub: review ledger not approved", error)

    def test_prep_task_with_broken_ledger_is_refused(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-broken", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep Broken", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        ledger_path = self.root / ".planning/reviews/prep-broken/review.json"
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text("not valid json", encoding="utf-8")
        forward, error = close_guard.check(self.root, ["close", "prep-broken"])
        self.assertIsNotNone(error)
        self.assertIn("prep-broken: review ledger not approved", error)

    def test_prep_task_without_ledger_allowed_through_check(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-clean", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep Clean", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        forward, error = close_guard.check(self.root, ["close", "prep-clean"])
        self.assertIsNone(error)
        self.assertEqual(["close", "prep-clean"], forward)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual([], [e for e in events if e.event_type == "review.waived"])

    def test_prep_task_with_unreadable_ledger_path_is_refused(self):
        self.init(ledger=True)
        created = gw(self.root, "task", "create", "--id", "prep-unreadable", "--parent", "ep-1",
                     "--labels", "prep,prep:capture", "Prep Unreadable", "--json")
        self.assertEqual(0, created.returncode, created.stderr)
        ledger_path = self.root / ".planning/reviews/prep-unreadable/review.json"
        orig_is_file = Path.is_file

        def fake_is_file(path_obj):
            if path_obj == ledger_path or str(path_obj).endswith(".planning/reviews/prep-unreadable/review.json"):
                raise PermissionError(f"Permission denied: {path_obj}")
            return orig_is_file(path_obj)

        with mock.patch("pathlib.Path.is_file", autospec=True, side_effect=fake_is_file):
            forward, error = close_guard.check(self.root, ["close", "prep-unreadable"])
        self.assertIsNotNone(error)
        self.assertIn("prep-unreadable: review ledger not approved", error)

