"""`execute._select` and `execute.selection`: the read-only choice of the tracks `prepare` would run."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_execute_prepare import WORKFLOW, Base  # noqa: E402
from test_execute_team import TeamBase  # noqa: E402
from workflow_core import execute  # noqa: E402
from workflow_core.events import WorkflowEvent  # noqa: E402


def bead(name: str, status: str = "open", labels: tuple[str, ...] = (), blocks: tuple[str, ...] = ()) -> dict:
    return {"id": name, "title": name.upper(), "status": status, "labels": list(labels),
            "description": "Plan: plan.md, Track 1",
            "dependencies": [{"depends_on_id": dep, "type": "blocks"} for dep in blocks]}


def event(event_type: str, task_id: str, payload: dict) -> WorkflowEvent:
    return WorkflowEvent.create(event_type=event_type, workflow_id=WORKFLOW, task_id=task_id,
                                payload={"task_id": task_id, **payload}, idempotency_key=f"{task_id}:{event_type}")


def select(tracks: dict, *, ready=(), comments=(), events=(), team=False, closed=lambda dep: False):
    return execute._select(tracks, {name for name, track in tracks.items() if track["held"]}, set(), set(ready),
                           list(comments), list(events), WORKFLOW, "epic", 2, team, closed)


class SelectTests(unittest.TestCase):
    def test_select_resumes_an_in_progress_track(self):
        tracks = {"a": {**bead("a", "in_progress", blocks=("done",)), "held": False}}
        selected, left = select(tracks, closed=lambda dep: dep == "done")
        self.assertEqual(["a"], [item[0] for item in selected])
        self.assertEqual([], left)
        self.assertEqual(([], 1), (selected[0][2], selected[0][3]))

    def test_select_reasons_match_prepare(self):
        tracks = {name: {**bead(name, **fields), "held": name in ("gate", "after")} for name, fields in {
            "gate": {"labels": ("human-gate",)}, "after": {"blocks": ("gate",)}, "asked": {}, "capped": {},
            "held": {}, "free": {}, "waits": {"blocks": ("free",)}}.items()}
        events = [WorkflowEvent.create(event_type="review.completed", workflow_id=WORKFLOW, task_id="capped",
                                       payload={"task_id": "capped", "spec": "changes_requested"},
                                       idempotency_key=f"capped:{n}") for n in range(2)]
        events.append(event("execute.held", "held", {"state": "blocked"}))
        selected, left = select(tracks, ready=("asked", "capped", "held", "free"), events=events,
                                comments=[{"text": "[gin question] asked: which?"}])
        self.assertEqual(["free"], [item[0] for item in selected])
        self.assertEqual([("gate", "human_gate"), ("after", "depends_on_human_gate"), ("asked", "question"),
                          ("capped", "review_cap"), ("held", "blocked"), ("waits", "open_dependency")],
                         [(item["id"], item["reason"]) for item in left])
        self.assertEqual("runs after free", left[-1]["next"])

    def test_a_child_outside_the_plan_is_left_whatever_its_state(self):
        outside = {"description": "Found while working."}
        tracks = {name: {**bead(name, **fields), **outside, "held": False} for name, fields in {
            "plain": {}, "doing": {"status": "in_progress"}, "gate": {"labels": ("human-gate",)}}.items()}
        selected, left = select(tracks, ready=("plain", "doing", "gate"))
        self.assertEqual([], selected)
        self.assertEqual([("plain", "not_in_plan"), ("doing", "not_in_plan"), ("gate", "not_in_plan")],
                         [(item["id"], item["reason"]) for item in left])
        self.assertEqual("/gin:execute plain", left[0]["next"])

    def test_a_lane_bead_is_not_left_as_outside_the_plan(self):
        tracks = {"lane": {**bead("lane"), "description": "Plan: plan.md, Lane api", "held": False}}
        selected, left = select(tracks, ready=("lane",))
        self.assertEqual((["lane"], []), ([item[0] for item in selected], left))


class SelectionTests(Base):
    backend = "markdown"

    def runtime(self) -> dict[str, bytes]:
        base = self.root / ".agent-workflow/runtime"
        return {str(path): path.read_bytes() for path in sorted(base.rglob("*")) if path.is_file()}

    def test_selection_writes_nothing(self):
        def state():
            rows = self.tracker("list", "--all", "--limit", "0")
            return (sorted((row["id"], row["status"], row.get("assignee")) for row in rows), self.runtime())
        before = state()
        chosen = execute.selection(self.root, WORKFLOW)
        self.assertTrue(chosen.tracks)
        self.assertEqual(before, state())
        self.assertFalse((self.root / ".agent-workflow/runtime/execute").exists())

    def test_selection_and_prepare_select_the_same_tracks(self):
        chosen = execute.selection(self.root, WORKFLOW)
        payload = self.ready()
        self.assertEqual([entry["id"] for entry in payload["tracks"]], list(chosen.tracks))
        self.assertEqual(payload["left"], list(chosen.left))
        self.assertEqual(self.epic, chosen.epic)
        self.assertIsNone(chosen.in_session)
        self.assertLessEqual(set(chosen.tracks), set(chosen.open))

    def test_selection_reports_in_session(self):
        self.config("  review_ledger: true\n")
        chosen = execute.selection(self.root, WORKFLOW)
        self.assertTrue(chosen.tracks)
        self.assertEqual("project.review_ledger is true", chosen.in_session)

    def test_selection_without_an_epic_raises(self):
        with self.assertRaises(execute.PrepareError) as raised:
            execute.selection(self.root, "other")
        self.assertEqual(1, raised.exception.code)


class LaneTests(TeamBase):
    def test_selection_reports_lane_problem(self):
        none = execute.selection(self.root, WORKFLOW)
        self.assertEqual(((), None), (none.tracks, none.lane))
        self.assertIn("gin team claim", none.lane_problem)
        self.claim(1)
        self.claim(6)
        two = execute.selection(self.root, WORKFLOW)
        self.assertEqual(((), None), (two.tracks, two.lane))
        self.assertIn("api, ops", two.lane_problem)

    def test_selection_takes_the_claimed_lane(self):
        self.claim(1)
        before = self.snapshot()
        chosen = execute.selection(self.root, WORKFLOW)
        self.assertEqual("api", chosen.lane)
        self.assertIsNone(chosen.lane_problem)
        self.assertEqual(before, self.snapshot())
        self.assertIn(self.ids[1], chosen.tracks)


if __name__ == "__main__":
    unittest.main()
