from datetime import date
import json
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))

from workflow_core import milestone  # noqa: E402

TODAY = date(2026, 10, 29)
D = date.fromisoformat


def bead(id, *, type="epic", status="open", parent=None, minutes=None, blocks=(), labels=(), meta=None, title="",
         started_at=None, deps=(), closed_at=None):
    item = {"id": id, "title": title or id, "description": "", "status": status, "issue_type": type,
            "parent": parent, "labels": list(labels), "estimated_minutes": minutes, "metadata": meta or {},
            "dependencies": [{"issue_id": id, "depends_on_id": d, "type": "blocks"} for d in blocks]}
    item["dependencies"] += [{"issue_id": id, "depends_on_id": target, "type": kind} for kind, target in deps]
    if started_at:
        item["started_at"] = started_at
    if closed_at:
        item["closed_at"] = closed_at
    return item


def milestone_bead(id="m1", *, start="2026-11-02", end="2026-12-18", status="open", **meta):
    return bead(id, type="milestone", status=status, meta={"start": start, "end": end, **meta})


def world(*beads):
    return {item["id"]: item for item in beads}


def days(count):
    return count * milestone.WORKDAY_MINUTES


def plan(beads, start="2026-11-02", today=TODAY, milestone_id="m1", lanes=1):
    return milestone.schedule(beads[milestone_id], beads, D(start), today, lanes)


def rows(result):
    return {row["id"]: row for row in result["epics"]}


def span(row):
    return row["planned_start"], row["planned_end"]


class ScheduleTests(unittest.TestCase):
    def test_req_007_chain_and_parallel(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(3)),
                      bead("B", parent="m1", minutes=days(2), blocks=["A"]), bead("C", parent="m1", minutes=days(4)))
        found = rows(plan(beads, lanes=2))
        self.assertEqual(("2026-11-02", "2026-11-04"), span(found["A"]))
        self.assertEqual(("2026-11-05", "2026-11-06"), span(found["B"]))
        self.assertEqual(("2026-11-02", "2026-11-05"), span(found["C"]))

    def test_req_007_weekend_skipped(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(3)))
        self.assertEqual(("2026-11-05", "2026-11-09"), span(rows(plan(beads, "2026-11-05"))["A"]))

    def test_req_007_schedule_start_on_saturday(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)))
        self.assertEqual(("2026-11-09", "2026-11-09"), span(rows(plan(beads, "2026-11-07"))["A"]))

    def test_req_007_unestimated_dependency(self):
        beads = world(milestone_bead(), bead("U", parent="m1"), bead("A", parent="m1", minutes=days(2)),
                      bead("B", parent="m1", minutes=days(1), blocks=["U", "A"]))
        found = rows(plan(beads))
        self.assertEqual(("2026-11-04", "2026-11-05"), span(found["U"]))  # assumed 2 days: median of 2 and 1, rounded up
        self.assertEqual(("2026-11-02", "2026-11-03"), span(found["A"]))
        self.assertEqual(("2026-11-06", "2026-11-06"), span(found["B"]))

    def test_req_007_dependency_outside_the_milestone_is_ignored_for_dates(self):
        beads = world(milestone_bead(), milestone_bead("m2"), bead("X", parent="m2", minutes=days(5)),
                      bead("A", parent="m1", minutes=days(1), blocks=["X"]))
        self.assertEqual(("2026-11-02", "2026-11-02"), span(rows(plan(beads))["A"]))

    def test_req_007_closed_epics_are_scheduled_too(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1), status="closed"))
        self.assertEqual(("2026-11-02", "2026-11-02"), span(rows(plan(beads))["A"]))

    def test_req_007_cycle_names_the_loop(self):
        beads = world(milestone_bead(), bead("A", parent="m1", blocks=["B"]), bead("B", parent="m1", blocks=["A"]))
        with self.assertRaises(milestone.CycleError) as caught:
            plan(beads)
        self.assertTrue("A -> B -> A" in str(caught.exception) or "B -> A -> B" in str(caught.exception))

    def test_req_008_overflow(self):
        beads = world(milestone_bead(end="2026-11-04"), bead("A", parent="m1", minutes=days(5)))
        result = plan(beads)
        self.assertIn({"code": "overflow", "days": 2}, rows(result)["A"]["warnings"])
        self.assertEqual(2, result["overflow_days"])

    def test_req_008_overflow_counts_working_days_when_end_is_a_weekend(self):
        beads = world(milestone_bead(end="2026-11-07"), bead("A", parent="m1", minutes=days(6)))
        self.assertEqual(1, plan(beads)["overflow_days"])

    def test_req_008_no_overflow_when_finish_is_on_or_before_end(self):
        beads = world(milestone_bead(end="2026-11-04"), bead("A", parent="m1", minutes=days(3)))
        result = plan(beads)
        self.assertEqual(0, result["overflow_days"])
        self.assertEqual([], rows(result)["A"]["warnings"])

    def test_req_008_late_needs_kickoff_open_epic_and_a_past_end(self):
        open_epic = bead("A", parent="m1", minutes=days(1))
        closed_epic = bead("B", parent="m1", minutes=days(1), status="closed")
        active = world(milestone_bead(start="2026-10-01", kickoff="2026-10-01"), open_epic, closed_epic)
        found = rows(plan(active, "2026-10-01"))
        self.assertIn({"code": "late"}, found["A"]["warnings"])
        self.assertNotIn({"code": "late"}, found["B"]["warnings"])

    def test_req_008_no_late_before_kick_start(self):
        beads = world(milestone_bead(start="2026-10-01"), bead("A", parent="m1", minutes=days(3)))
        self.assertNotIn({"code": "late"}, rows(plan(beads, "2026-10-01"))["A"]["warnings"])

    def test_req_008_unestimated(self):
        beads = world(milestone_bead(), bead("A", parent="m1"), bead("B", parent="m1", minutes=0))
        found = rows(plan(beads))
        self.assertIn({"code": "unestimated"}, found["A"]["warnings"])
        self.assertIn({"code": "unestimated"}, found["B"]["warnings"])

    def test_req_008_external_blocker(self):
        beads = world(milestone_bead(), milestone_bead("m2"), bead("E9", parent="m2", minutes=days(1)),
                      bead("E1", parent="m1", minutes=days(1), blocks=["E9"]))
        row = rows(plan(beads))["E1"]
        self.assertIn({"code": "external_blocker"}, row["warnings"])
        self.assertEqual([{"id": "E9", "milestone": "m2"}], row["external_depends_on"])

    def test_req_008_closed_external_dependency_is_listed_without_warning(self):
        beads = world(milestone_bead(), milestone_bead("m2"), bead("E9", parent="m2", status="closed"),
                      bead("E1", parent="m1", minutes=days(1), blocks=["E9"]))
        row = rows(plan(beads))["E1"]
        self.assertEqual([], row["warnings"])
        self.assertEqual([{"id": "E9", "milestone": "m2"}], row["external_depends_on"])

    def test_req_008_external_dependency_without_milestone_and_external_reference(self):
        beads = world(milestone_bead(), bead("E9"),
                      bead("E1", parent="m1", minutes=days(1), blocks=["E9", "external:proj:cap"]))
        self.assertEqual([{"id": "E9", "milestone": None}], rows(plan(beads))["E1"]["external_depends_on"])


class LaneTests(unittest.TestCase):
    def test_one_lane_runs_estimated_epics_in_sequence(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(3)),
                      bead("B", parent="m1", minutes=days(2), blocks=["A"]), bead("C", parent="m1", minutes=days(4)))
        result = plan(beads)
        found = rows(result)
        self.assertEqual(("2026-11-02", "2026-11-04"), span(found["A"]))
        self.assertEqual(("2026-11-05", "2026-11-10"), span(found["C"]))
        self.assertEqual(("2026-11-11", "2026-11-12"), span(found["B"]))
        self.assertEqual("2026-11-12", result["finish"])

    def test_two_lanes_split_three_equal_epics(self):
        beads = world(milestone_bead(), *(bead(name, parent="m1", minutes=days(2)) for name in "ABC"))
        found = rows(plan(beads, lanes=2))
        self.assertEqual(("2026-11-02", "2026-11-03"), span(found["A"]))
        self.assertEqual(("2026-11-02", "2026-11-03"), span(found["B"]))
        self.assertEqual(("2026-11-04", "2026-11-05"), span(found["C"]))

    def test_more_lanes_than_epics_equals_one_lane_per_epic(self):
        beads = world(milestone_bead(lanes="999999999999"), bead("A", parent="m1", minutes=days(3)),
                      bead("B", parent="m1", minutes=days(2), blocks=["A"]), bead("C", parent="m1", minutes=days(4)))
        huge = rows(plan(beads))
        exact = rows(plan(world(milestone_bead(lanes=3), *(beads[k] for k in "ABC"))))
        self.assertEqual({k: span(v) for k, v in exact.items()}, {k: span(v) for k, v in huge.items()})
        self.assertEqual(("2026-11-02", "2026-11-05"), span(huge["C"]))

    def test_blocker_wins_over_a_free_lane(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(3)),
                      bead("B", parent="m1", minutes=days(1), blocks=["A"]))
        self.assertEqual(("2026-11-05", "2026-11-05"), span(rows(plan(beads, lanes=2))["B"]))

    def test_unestimated_epic_takes_the_assumed_days(self):
        beads = world(milestone_bead(), bead("U", parent="m1"), bead("A", parent="m1", minutes=days(1)),
                      bead("B", parent="m1", minutes=days(1)))
        found = rows(plan(beads))
        self.assertEqual(("2026-11-02", "2026-11-02"), span(found["A"]))
        self.assertEqual(("2026-11-03", "2026-11-03"), span(found["B"]))
        self.assertEqual(("2026-11-04", "2026-11-04"), span(found["U"]))  # assumed 1 day, after A and B

    def test_closed_unestimated_epic_takes_no_lane(self):
        beads = world(milestone_bead(), bead("U", parent="m1", status="closed"), bead("A", parent="m1", minutes=days(1)),
                      bead("B", parent="m1", minutes=days(1)))
        found = rows(plan(beads))
        self.assertEqual(("2026-11-02", "2026-11-02"), span(found["U"]))
        self.assertEqual(("2026-11-02", "2026-11-02"), span(found["A"]))
        self.assertEqual(("2026-11-03", "2026-11-03"), span(found["B"]))
        self.assertIsNone(found["U"]["assumed_days"])

    def test_lanes_of_metadata_then_default(self):
        self.assertEqual(2, milestone.lanes_of(milestone_bead(lanes=2), 1))
        self.assertEqual(2, milestone.lanes_of(milestone_bead(lanes="2"), 1))
        self.assertEqual(3, milestone.lanes_of(milestone_bead(), 3))
        self.assertEqual(3, milestone.lanes_of(milestone_bead(lanes="0"), 3))
        beads = world(milestone_bead())
        self.assertEqual(1, milestone.show_payload(beads["m1"], beads, None, TODAY)["lanes"])


class StatusTests(unittest.TestCase):
    def test_req_004_status(self):
        self.assertEqual("planned", milestone.status(milestone_bead(), TODAY))
        self.assertEqual("scheduled", milestone.status(milestone_bead(kickoff="2026-10-30"), TODAY))
        self.assertEqual("active", milestone.status(milestone_bead(kickoff="2026-10-29"), TODAY))
        self.assertEqual("closed", milestone.status(milestone_bead(status="closed", kickoff="2026-10-01"), TODAY))

    def test_req_006_estimate_days_rounds_up(self):
        self.assertEqual(5, milestone.estimate_days(2400))
        self.assertEqual(6, milestone.estimate_days(2401))
        for minutes in (None, 0, -5):
            self.assertIsNone(milestone.estimate_days(minutes))

    def test_period_requires_start_and_end(self):
        with self.assertRaisesRegex(ValueError, "m1 has no start/end metadata"):
            milestone.period(bead("m1", type="milestone"))

    def test_parse_date_rejects_garbage(self):
        with self.assertRaisesRegex(ValueError, "not an ISO date"):
            milestone.parse_date("11/02/2026")
        for text in ("20261102", "2026-W45-1"):
            with self.assertRaisesRegex(ValueError, "not an ISO date"):
                milestone.parse_date(text)


class PayloadTests(unittest.TestCase):
    def test_req_009_preview_start(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)))
        payload = milestone.show_payload(beads["m1"], beads, D("2026-11-16"), TODAY)
        self.assertEqual("2026-11-16", payload["schedule_start"])
        self.assertTrue(payload["preview"])

    def test_req_009_schedule_start_defaults_to_kickoff_then_start(self):
        beads = world(milestone_bead(kickoff="2026-11-09"))
        payload = milestone.show_payload(beads["m1"], beads, None, TODAY)
        self.assertEqual(("2026-11-09", False), (payload["schedule_start"], payload["preview"]))
        beads = world(milestone_bead())
        self.assertEqual("2026-11-02", milestone.show_payload(beads["m1"], beads, None, TODAY)["schedule_start"])

    def test_req_011_show_payload_shape(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(5), title="Alpha"))
        payload = milestone.show_payload(beads["m1"], beads, None, TODAY)
        self.assertEqual({
            "schema": 1, "id": "m1", "title": "m1", "description": "", "status": "planned",
            "start": "2026-11-02", "end": "2026-12-18", "kickoff": None, "schedule_start": "2026-11-02",
            "preview": False, "today": "2026-10-29", "lanes": 1, "away": {}, "integration": None, "deadline": None, "finish": "2026-11-06", "overflow_days": 0,
            "days_per_point": {"value": 1.0, "measured_epics": 0, "assumed": True},
            "velocity": {"committed_points": None, "completed_points": 0, "added_points": 0, "spilled_points": 0,
                         "spilled_epics": [], "say_do": None, "days_per_point": None,
                         "planned_days_per_point": None, "accuracy": None},
            "completion_percent": 0, "estimate_accuracy": None, "capacity_used": None,
            "capacity": {"days": 35, "estimate_days": 5},
            "moved_out": [],
            "epics": [{"id": "A", "title": "Alpha", "status": "open", "estimate_days": 5, "remaining_days": 5, "assumed_days": None,
                       "points": None, "points_reason": None, "estimate_source": "days", "actual_days": None,
                       "actual_days_per_point": None,
                       "spec_confirmed": None,
                       "planned_start": "2026-11-02", "planned_end": "2026-11-06", "depends_on": [],
                       "external_depends_on": [], "warnings": []}]}, payload)

    def test_req_011_show_payload_without_epics(self):
        beads = world(milestone_bead())
        payload = milestone.show_payload(beads["m1"], beads, None, TODAY)
        self.assertIsNone(payload["finish"])
        self.assertEqual(0, payload["overflow_days"])
        self.assertEqual([], payload["epics"])

    def test_req_011_list_payload_counts(self):
        items = [milestone_bead()]
        items += [bead(f"e{n}", parent="m1", minutes=days(1)) for n in range(1, 7)]
        items += [bead(f"r{n}", labels=["roadmap"]) for n in range(3)]
        items += [bead("rc", labels=["roadmap"], status="closed"),
                  bead("t1", type="task", labels=["roadmap"], parent="e1")]
        payload = milestone.list_payload(world(*items), TODAY, False)
        self.assertEqual(1, payload["schema"])
        self.assertEqual(1, len(payload["milestones"]))
        self.assertEqual({"total": 6, "closed": 0, "moved_out": 0}, payload["milestones"][0]["epics"])
        self.assertEqual(3, payload["unassigned_epics"])
        self.assertEqual("2026-10-29", payload["today"])
        self.assertEqual(1, payload["milestones"][0]["lanes"])
        self.assertEqual(3, payload["forecast"]["open_epics"])

    def test_req_011_list_omits_closed_unless_all(self):
        beads = world(milestone_bead(), milestone_bead("m0", status="closed", start="2026-09-01", end="2026-09-30"))
        self.assertEqual(["m1"], [m["id"] for m in milestone.list_payload(beads, TODAY, False)["milestones"]])
        self.assertEqual(["m0", "m1"], [m["id"] for m in milestone.list_payload(beads, TODAY, True)["milestones"]])

    def test_req_011_list_reports_a_cycle_on_that_milestone_only(self):
        beads = world(milestone_bead(), milestone_bead("m2", start="2026-12-01", end="2026-12-31"),
                      bead("A", parent="m2", blocks=["B"]), bead("B", parent="m2", blocks=["A"]),
                      bead("C", parent="m1", minutes=days(1)))
        first, second = milestone.list_payload(beads, TODAY, False)["milestones"]
        self.assertIsNone(first["error"])
        self.assertEqual(("2026-11-02", 0), (first["finish"], first["warnings"]))
        self.assertIn("dependency cycle", second["error"])
        self.assertIsNone(second["finish"])
        self.assertIsNone(second["warnings"])

    def test_req_011_list_reports_bad_kickoff_per_entry(self):
        beads = world(milestone_bead(kickoff="garbage"), milestone_bead("m2", start="2026-12-01", end="2026-12-31"),
                       bead("C", parent="m2", minutes=days(1)))
        bad, good = milestone.list_payload(beads, TODAY, False)["milestones"]
        self.assertIn("not an ISO date", bad["error"])
        self.assertEqual(("planned", None, None), (bad["status"], bad["finish"], bad["warnings"]))
        self.assertIsNone(good["error"])
        self.assertIsNotNone(good["status"])
        self.assertIsNotNone(good["finish"])

    def test_req_011_list_reports_missing_period(self):
        beads = world(bead("m1", type="milestone"))
        self.assertIn("no start/end metadata", milestone.list_payload(beads, TODAY, False)["milestones"][0]["error"])


class ForecastTests(unittest.TestCase):
    def forecast(self, beads, roadmap=None, lanes=1):
        return milestone.forecast(beads, TODAY, roadmap or milestone.Roadmap(), lanes)

    def test_pool_only_with_spare_days(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(2)), bead("r2", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads, milestone.Roadmap(deadline=D("2026-11-06")))
        self.assertEqual({"deadline": "2026-11-06", "lanes": 1, "start": "2026-10-29", "finish": "2026-11-02",
                          "overflow_days": 0, "open_epics": 2, "unestimated": 0, "error": None},
                         {key: value for key, value in found.items() if key not in ("milestones", "epics")})
        self.assertEqual({"deadline", "lanes", "start", "finish", "overflow_days", "open_epics", "unestimated",
                          "error", "milestones", "epics"}, set(found))

    def test_overflow_counts_working_days_after_the_deadline(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(2)), bead("r2", labels=["roadmap"], minutes=days(1)))
        self.assertEqual(1, self.forecast(beads, milestone.Roadmap(deadline=D("2026-10-30")))["overflow_days"])

    def test_without_deadline(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads)
        self.assertEqual((None, 0, "2026-10-29"), (found["deadline"], found["overflow_days"], found["finish"]))

    def test_milestones_in_end_order_with_their_own_lanes_then_the_pool(self):
        beads = world(milestone_bead("m2", start="2026-11-09", end="2026-11-13", lanes=2),
                      milestone_bead("m1", start="2026-11-02", end="2026-11-06", lanes=1),
                      bead("A", parent="m1", minutes=days(2), labels=["roadmap"]),
                      bead("B", parent="m1", minutes=days(2), labels=["roadmap"]),
                      bead("C", parent="m2", minutes=days(3), labels=["roadmap"]),
                      bead("D", parent="m2", minutes=days(1), labels=["roadmap"]),
                      bead("r1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads, milestone.Roadmap(deadline=D("2026-11-13")))
        self.assertEqual(("2026-11-12", 0, 5), (found["finish"], found["overflow_days"], found["open_epics"]))

    def test_closed_epics_and_closed_milestones_are_left_out(self):
        beads = world(milestone_bead("m0", status="closed", start="2026-09-01", end="2026-09-30"),
                      bead("done", labels=["roadmap"], minutes=days(5), status="closed"),
                      bead("r1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads)
        self.assertEqual(("2026-10-29", 1), (found["finish"], found["open_epics"]))

    def test_pool_epic_blocked_by_a_sprint_epic_starts_after_it(self):
        beads = world(milestone_bead(lanes=1), bead("A", parent="m1", minutes=days(2), labels=["roadmap"]),
                      bead("r1", labels=["roadmap"], minutes=days(1), blocks=["A"]),
                      bead("r2", labels=["roadmap"], minutes=days(1)))
        self.assertEqual("2026-11-05", self.forecast(beads)["finish"])

    def test_cycle_sets_error(self):
        beads = world(bead("r1", labels=["roadmap"], blocks=["r2"]), bead("r2", labels=["roadmap"], blocks=["r1"]))
        found = self.forecast(beads)
        self.assertIn("dependency cycle", found["error"])
        self.assertIsNone(found["finish"])

    def test_reader_error_is_passed_through_with_the_dates(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads, milestone.Roadmap(error="Deadline: soon is not a date (YYYY-MM-DD)"))
        self.assertEqual(("Deadline: soon is not a date (YYYY-MM-DD)", "2026-10-29"), (found["error"], found["finish"]))

    def test_no_open_epic_gives_none(self):
        self.assertIsNone(self.forecast(world(bead("done", labels=["roadmap"], status="closed"))))
        self.assertIsNone(self.forecast(world(bead("t", type="task", labels=["roadmap"]))))

    def test_all_unestimated(self):
        beads = world(bead("r1", labels=["roadmap"]), bead("r2", labels=["roadmap"]))
        found = self.forecast(beads)
        self.assertEqual(("2026-10-30", 2, 2), (found["finish"], found["unestimated"], found["open_epics"]))  # 1 day each

    def test_empty_milestone_without_dates_does_not_break_the_forecast(self):
        beads = world(bead("m1", type="milestone"), bead("r1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads)
        self.assertEqual((None, "2026-10-29"), (found["error"], found["finish"]))

    def test_milestone_with_epics_and_no_dates_is_an_error(self):
        beads = world(bead("m1", type="milestone"), bead("A", parent="m1", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads)
        self.assertEqual("m1 has no start/end metadata", found["error"])
        self.assertIsNone(found["finish"])

    def test_error_keeps_the_finish_of_the_groups_placed_before_it(self):
        beads = world(milestone_bead("m1", start="2026-11-02", end="2026-11-06", lanes=1),
                      milestone_bead("m2", start="2026-11-09", end="2026-11-13"),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(2)),
                      bead("C", parent="m2", labels=["roadmap"], blocks=["D"]),
                      bead("D", parent="m2", labels=["roadmap"], blocks=["C"]))
        found = self.forecast(beads)
        self.assertIn("dependency cycle", found["error"])
        self.assertEqual("2026-11-03", found["finish"])

    def test_epic_under_a_closed_milestone_joins_the_pool(self):
        beads = world(milestone_bead("m0", status="closed", start="2026-09-01", end="2026-09-30"),
                      bead("A", parent="m0", labels=["roadmap"], minutes=days(1)))
        found = self.forecast(beads)
        self.assertEqual(("2026-10-29", 1), (found["finish"], found["open_epics"]))

    def test_weekend_today_schedules_from_monday(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(1)))
        found = milestone.forecast(beads, D("2026-10-31"), milestone.Roadmap(), 1)
        self.assertEqual(("2026-10-31", "2026-11-02"), (found["start"], found["finish"]))

    def test_kickoff_after_the_cursor_delays_the_milestone(self):
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-13", kickoff="2026-11-09"),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(1)))
        self.assertEqual("2026-11-09", self.forecast(beads)["finish"])

    def test_list_payload_carries_lanes_and_forecast(self):
        beads = world(milestone_bead(lanes=2), bead("A", parent="m1", minutes=days(1), labels=["roadmap"]))
        payload = milestone.list_payload(beads, TODAY, False, milestone.Roadmap(deadline=D("2026-11-30")), 1)
        self.assertEqual(2, payload["milestones"][0]["lanes"])
        self.assertEqual("2026-11-02", payload["forecast"]["finish"])
        self.assertIsNone(milestone.list_payload(world(milestone_bead()), TODAY, False)["forecast"])


def chained(beads, roadmap=None, lanes=1, confirmed=None):
    return milestone.forecast(beads, TODAY, roadmap or milestone.Roadmap(), lanes, confirmed=confirmed)


class ChainedForecastTests(unittest.TestCase):
    def test_us2_late_milestone_pushes_the_next(self):
        beads = world(milestone_bead("m1", start="2026-11-02", end="2026-11-04", lanes=1),
                      milestone_bead("m2", start="2026-11-05", end="2026-11-20", lanes=1),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(5)),
                      bead("C", parent="m2", labels=["roadmap"], minutes=days(1)))
        found = chained(beads)
        self.assertEqual([{"id": "m1", "start": "2026-11-02", "finish": "2026-11-06", "overflow_days": 2},
                          {"id": "m2", "start": "2026-11-09", "finish": "2026-11-09", "overflow_days": 0}],
                         found["milestones"])
        epics = rows(found)
        self.assertIn({"code": "overflow", "days": 2}, epics["A"]["warnings"])
        self.assertEqual(("2026-11-09", "2026-11-09"), span(epics["C"]))

    def test_us1_epics_outside_milestones_follow_the_last_milestone(self):
        beads = world(milestone_bead("m0", status="closed", start="2026-09-01", end="2026-09-30"),
                      milestone_bead("m1", start="2026-11-02", end="2026-11-20", lanes=1),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(1)),
                      bead("P", labels=["roadmap"], minutes=days(2)),
                      bead("Q", parent="m0", labels=["roadmap"], minutes=days(1)))
        result = chained(beads)
        found = rows(result)
        self.assertEqual(["m1"], [entry["id"] for entry in result["milestones"]])
        self.assertEqual(("m1", 1, "2026-11-02", "2026-11-02"),
                         (found["A"]["milestone"], found["A"]["lane"], *span(found["A"])))
        self.assertEqual((None, 1, "2026-11-03", "2026-11-04"),
                         (found["P"]["milestone"], found["P"]["lane"], *span(found["P"])))
        self.assertEqual((None, 1, "2026-11-05", "2026-11-05"),
                         (found["Q"]["milestone"], found["Q"]["lane"], *span(found["Q"])))

    def test_us1_independent_epics_take_separate_lanes(self):
        beads = world(milestone_bead("m1", lanes=2),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(1)),
                      bead("B", parent="m1", labels=["roadmap"], minutes=days(1)))
        found = rows(chained(beads))
        self.assertEqual({"A": (1, "2026-11-02"), "B": (2, "2026-11-02")},
                         {key: (row["lane"], row["planned_start"]) for key, row in found.items()})

    def test_us3_rows_match_the_totals_and_carry_every_key(self):
        beads = world(milestone_bead("m1", lanes=1),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(2)),
                      bead("U", parent="m1", labels=["roadmap"]),
                      bead("P", labels=["roadmap"], meta={"points": 3}))
        found = chained(beads)
        self.assertEqual("2026-11-10", found["finish"])
        self.assertEqual(found["finish"], max(row["planned_end"] for row in found["epics"]))
        self.assertEqual(found["open_epics"], len(found["epics"]))
        self.assertEqual(["A", "U", "P"], [row["id"] for row in found["epics"]])
        self.assertEqual({"id", "title", "status", "milestone", "lane", "planned_start", "planned_end",
                          "remaining_days", "estimate_source", "warnings"}, set(found["epics"][0]))
        self.assertEqual({"A": "days", "U": "assumed", "P": "points"},
                         {row["id"]: row["estimate_source"] for row in found["epics"]})

    def test_us3_list_payload_keeps_its_keys(self):
        beads = world(milestone_bead(lanes=1), bead("A", parent="m1", labels=["roadmap"], minutes=days(1)))
        payload = milestone.list_payload(beads, TODAY, False, milestone.Roadmap(), 1)
        self.assertEqual({"schema", "milestones", "unassigned_epics", "today", "days_per_point", "forecast"},
                         set(payload))
        self.assertEqual({"id", "title", "status", "start", "end", "kickoff", "lanes", "finish", "epics",
                          "warnings", "error", "velocity"}, set(payload["milestones"][0]))
        self.assertEqual(["A"], [row["id"] for row in payload["forecast"]["epics"]])

    def test_error_mid_chain_keeps_the_groups_placed_before_it(self):
        beads = world(milestone_bead("m1", start="2026-11-02", end="2026-11-06", lanes=1),
                      milestone_bead("m2", start="2026-11-09", end="2026-11-13"),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(2)),
                      bead("C", parent="m2", labels=["roadmap"], blocks=["D"]),
                      bead("D", parent="m2", labels=["roadmap"], blocks=["C"]))
        found = chained(beads)
        self.assertIn("dependency cycle", found["error"])
        self.assertEqual([{"id": "m1", "start": "2026-11-02", "finish": "2026-11-03", "overflow_days": 0},
                          {"id": "m2", "start": None, "finish": None, "overflow_days": 0}], found["milestones"])
        self.assertEqual(["A"], [row["id"] for row in found["epics"]])

    def test_milestone_without_open_roadmap_epics_has_no_dates(self):
        beads = world(milestone_bead("m1"), bead("m2", type="milestone"),
                      bead("r1", labels=["roadmap"], minutes=days(1)))
        found = chained(beads)
        self.assertEqual([{"id": "m2", "start": None, "finish": None, "overflow_days": 0},
                          {"id": "m1", "start": None, "finish": None, "overflow_days": 0}], found["milestones"])
        self.assertEqual(("2026-10-29", "2026-10-29"), span(rows(found)["r1"]))

    def test_warnings_follow_show_rules_on_chained_dates(self):
        beads = world(milestone_bead("m1", start="2026-11-02", end="2026-11-20", lanes=1),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(1), blocks=["P"]),
                      bead("P", labels=["roadmap"], minutes=days(30)))
        found = rows(chained(beads, confirmed=frozenset()))
        self.assertIn({"code": "external_blocker"}, found["A"]["warnings"])
        self.assertEqual([], found["P"]["warnings"])

    def test_spec_not_ready_in_an_active_milestone(self):
        beads = world(milestone_bead("m1", start="2026-10-01", end="2026-11-30", kickoff="2026-10-01"),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(1)))
        self.assertIn({"code": "spec_not_ready"}, rows(chained(beads, confirmed=frozenset()))["A"]["warnings"])
        self.assertNotIn({"code": "spec_not_ready"},
                         rows(chained(beads, confirmed=frozenset({"A"})))["A"]["warnings"])
        payload = milestone.list_payload(beads, TODAY, False, None, 1, frozenset())
        self.assertIn({"code": "spec_not_ready"}, payload["forecast"]["epics"][0]["warnings"])


class SpecReadinessTests(unittest.TestCase):
    def rows_with(self, beads, confirmed, **kwargs):
        milestone_id = kwargs.pop("milestone_id", "m1")
        return rows(milestone.schedule(beads[milestone_id], beads, D("2026-11-02"), TODAY, 1, confirmed))

    def test_spec_confirmed_true_false_and_unknown(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)), bead("B", parent="m1", minutes=days(1)))
        found = self.rows_with(beads, frozenset({"A"}))
        self.assertEqual((True, False), (found["A"]["spec_confirmed"], found["B"]["spec_confirmed"]))
        self.assertIsNone(self.rows_with(beads, None)["A"]["spec_confirmed"])

    def test_spec_not_ready_only_after_kickoff(self):
        planned = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)))
        self.assertNotIn({"code": "spec_not_ready"}, self.rows_with(planned, frozenset())["A"]["warnings"])
        scheduled = world(milestone_bead(kickoff="2026-11-09"), bead("A", parent="m1", minutes=days(1)))
        self.assertIn({"code": "spec_not_ready"}, self.rows_with(scheduled, frozenset())["A"]["warnings"])
        active = world(milestone_bead(start="2026-10-01", kickoff="2026-10-01"), bead("A", parent="m1", minutes=days(1)))
        self.assertIn({"code": "spec_not_ready"}, self.rows_with(active, frozenset())["A"]["warnings"])
        self.assertNotIn({"code": "spec_not_ready"}, self.rows_with(active, frozenset({"A"}))["A"]["warnings"])

    def test_closed_epic_and_unknown_log_never_warn(self):
        beads = world(milestone_bead(kickoff="2026-11-09"), bead("A", parent="m1", minutes=days(1), status="closed"),
                      bead("B", parent="m1", minutes=days(1)))
        found = self.rows_with(beads, frozenset())
        self.assertNotIn({"code": "spec_not_ready"}, found["A"]["warnings"])
        self.assertIn({"code": "spec_not_ready"}, found["B"]["warnings"])
        self.assertNotIn({"code": "spec_not_ready"}, self.rows_with(beads, None)["B"]["warnings"])

    def test_list_counts_spec_not_ready(self):
        beads = world(milestone_bead(kickoff="2026-11-09"), bead("A", parent="m1", minutes=days(1)))
        payload = milestone.list_payload(beads, TODAY, False, None, 1, frozenset())
        self.assertEqual(1, payload["milestones"][0]["warnings"])
        self.assertEqual(0, milestone.list_payload(beads, TODAY, False)["milestones"][0]["warnings"])


class SpecDueTests(unittest.TestCase):
    def codes(self, result, epic_id):
        return [w["code"] for w in rows(result)[epic_id]["warnings"]]

    def test_spec_due_for_planned_milestone_starting_within_five_working_days(self):
        beads = world(milestone_bead(start="2026-11-04", end="2026-11-20"), bead("A", parent="m1", minutes=days(1)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-04"), TODAY, 1, frozenset())
        self.assertIn("spec_due", self.codes(result, "A"))
        self.assertNotIn("spec_not_ready", self.codes(result, "A"))

    def test_no_spec_due_when_the_planned_milestone_starts_later(self):
        beads = world(milestone_bead(start="2026-11-09", end="2026-11-20"), bead("A", parent="m1", minutes=days(1)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-09"), TODAY, 1, frozenset())
        self.assertNotIn("spec_due", self.codes(result, "A"))

    def test_no_spec_due_when_confirmed_or_closed(self):
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-20"), bead("A", parent="m1", minutes=days(1)),
                      bead("B", parent="m1", minutes=days(1), status="closed"))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, frozenset({"A"}))
        self.assertNotIn("spec_due", self.codes(result, "A"))
        self.assertNotIn("spec_due", self.codes(result, "B"))

    def spec_codes(self, start, confirmed=frozenset()):
        beads = world(milestone_bead(start=start, end="2026-11-30"), bead("A", parent="m1", minutes=days(1)))
        return self.codes(milestone.schedule(beads["m1"], beads, D(start), TODAY, 1, confirmed), "A")

    def test_spec_due_when_the_planned_start_is_already_past(self):
        self.assertIn("spec_due", self.spec_codes("2026-10-26"))

    def test_spec_due_boundary_is_the_fifth_working_day(self):
        self.assertIn("spec_due", self.spec_codes("2026-11-04"))
        self.assertNotIn("spec_due", self.spec_codes("2026-11-05"))

    def test_no_spec_due_when_readiness_is_unknown(self):
        self.assertNotIn("spec_due", self.spec_codes("2026-11-02", None))

    def test_kicked_off_milestone_warns_spec_not_ready_never_spec_due(self):
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-20", kickoff="2026-10-28"),
                      bead("A", parent="m1", minutes=days(1)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, frozenset())
        self.assertEqual(["spec_not_ready"], [c for c in self.codes(result, "A") if c.startswith("spec_")])


class PlannedDaysTests(unittest.TestCase):
    def test_in_progress_with_tracks_uses_the_open_share(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(4), status="in_progress"),
            *[bead(f"A.{n}", type="task", parent="A", status="closed" if n == 1 else "open") for n in (1, 2, 3, 4)])
        row = rows(plan(beads))["A"]
        self.assertEqual((3, 4), (row["remaining_days"], row["estimate_days"]))
        self.assertEqual(("2026-11-02", "2026-11-04"), span(row))

    def test_in_progress_with_tracks_and_prep_tasks_counts_only_tracks(self):
        epic = bead("A", parent="m1", minutes=days(4), status="in_progress")
        tracks = [
            bead("A.1", type="task", parent="A", status="open", labels=["track:1"]),
            bead("A.2", type="task", parent="A", status="closed", labels=["track:2"]),
        ]
        preps = [
            bead("A.p1", type="task", parent="A", status="closed", labels=["prep", "prep:capture"]),
            bead("A.p2", type="task", parent="A", status="closed", labels=["prep", "prep:mockup"]),
            bead("A.p3", type="task", parent="A", status="closed", labels=["prep", "prep:spike"]),
        ]
        b_world = world(milestone_bead(), epic, *tracks, *preps)
        row = rows(plan(b_world))["A"]
        # 2 tracks (1 open), 3 closed prep tasks => ceil(4 * 1 / 2) = 2
        self.assertEqual(2, row["remaining_days"])
        self.assertEqual(2, milestone.remaining_days(epic, b_world, TODAY))

    def test_milestone_remaining_days_uses_tracks_of(self):
        from unittest.mock import patch
        from workflow_core import prep
        epic = bead("A", parent="m1", minutes=days(4), status="in_progress")
        track1 = bead("A.1", type="task", parent="A", status="open", labels=["track:1"])
        b_world = world(milestone_bead(), epic, track1)
        with patch("workflow_core.milestone.tracks_of", wraps=prep.tracks_of) as mock_tracks_of:
            milestone.remaining_days(epic, b_world, TODAY)
            mock_tracks_of.assert_called()

    def test_in_progress_without_tracks_subtracts_elapsed_working_days(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(3), status="in_progress",
                                             started_at="2026-10-27T09:00:00Z"))
        self.assertEqual(1, rows(plan(beads))["A"]["remaining_days"])  # Tue 27 and Wed 28 elapsed

    def test_open_epic_keeps_its_estimate(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(2)))
        self.assertEqual(2, rows(plan(beads))["A"]["remaining_days"])

    def test_unestimated_epic_takes_the_median(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)), bead("B", parent="m1", minutes=days(2)),
                      bead("C", parent="m1", minutes=days(4)), bead("U", parent="m1"))
        row = rows(plan(beads))["U"]
        self.assertEqual((None, 2, None), (row["estimate_days"], row["assumed_days"], row["remaining_days"]))
        self.assertIn({"code": "unestimated"}, row["warnings"])
        self.assertEqual("2026-11-12", plan(beads)["finish"])  # 1+2+4+2 = 9 working days from Mon 2 Nov

    def test_all_unestimated_assume_one_day(self):
        beads = world(milestone_bead(), bead("U", parent="m1"))
        self.assertEqual(1, rows(plan(beads))["U"]["assumed_days"])

    def test_forecast_finish_counts_unestimated_epics(self):
        beads = world(bead("r1", labels=["roadmap"], minutes=days(2)), bead("r2", labels=["roadmap"]))
        found = milestone.forecast(beads, TODAY, milestone.Roadmap(), 1)
        self.assertEqual(("2026-11-03", 1), (found["finish"], found["unestimated"]))  # Thu 29 .. Tue 3: 2 + 2 days

    def test_median_ignores_closed_epics_in_show_and_forecast(self):
        beads = world(milestone_bead(), bead("C", parent="m1", minutes=days(10), status="closed"),
                      bead("A", parent="m1", minutes=days(2)), bead("U", parent="m1"))
        self.assertEqual(2, rows(plan(beads))["U"]["assumed_days"])
        pool = world(bead("C", labels=["roadmap"], minutes=days(10), status="closed"),
                     bead("A", labels=["roadmap"], minutes=days(2)), bead("U", labels=["roadmap"]))
        found = milestone.forecast(pool, TODAY, milestone.Roadmap(), 1)
        self.assertEqual("2026-11-03", found["finish"])  # Thu 29 .. Tue 3: A 2 days + U 2 assumed days

    def test_remaining_days_without_tracks_edge_cases(self):
        def left(started_at):
            epic = bead("A", minutes=days(5), status="in_progress", started_at=started_at)
            return milestone.remaining_days(epic, world(epic), TODAY)  # TODAY is Thu 29 Oct

        self.assertEqual(5, left("2026-11-02T09:00:00Z"))  # starts in the future: the full estimate
        self.assertEqual(5, left("2026-10-29T09:00:00Z"))  # started today: nothing elapsed
        self.assertEqual(2, left("2026-10-24T09:00:00Z"))  # Saturday start: Mon 26, Tue 27, Wed 28 elapsed
        self.assertEqual(5, left("not-a-date"))
        self.assertEqual(5, left(None))

    def test_in_progress_unestimated_epic_takes_assumed_days(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(4)),
                      bead("U", parent="m1", status="in_progress", started_at="2026-10-27T09:00:00Z"))
        row = rows(plan(beads))["U"]
        self.assertEqual((None, None, 4), (row["estimate_days"], row["remaining_days"], row["assumed_days"]))

    def test_in_progress_with_every_track_closed_has_one_day_left(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(4), status="in_progress"),
                      *[bead(f"A.{n}", type="task", parent="A", status="closed") for n in (1, 2)])
        self.assertEqual(1, rows(plan(beads))["A"]["remaining_days"])

    def test_forecast_milestone_group_and_pool_each_take_their_own_median(self):
        beads = world(milestone_bead(start="2026-10-29", end="2026-11-30"),
                      bead("a", parent="m1", labels=["roadmap"], minutes=days(4)),
                      bead("u", parent="m1", labels=["roadmap"]),
                      bead("p", labels=["roadmap"], minutes=days(1)), bead("q", labels=["roadmap"]))
        found = milestone.forecast(beads, TODAY, milestone.Roadmap(), 1)
        # group: 4 + 4 assumed = 8 days, Thu 29 .. Mon 9 Nov; pool: 1 + 1 assumed = 2 days, Tue 10 .. Wed 11
        self.assertEqual("2026-11-11", found["finish"])


class CapacityTests(unittest.TestCase):
    def test_building_roles(self):
        self.assertEqual([True, True, True, True, True, False, False, False, False],
                         [milestone.is_building_role(r) for r in
                          ("dev", "be_dev", "fe_lead", "be_lead", "mobile_dev", "pm", "ba", "qe", "devops")])

    def test_away_skips_days_on_the_builders_lane(self):
        beads = world(milestone_bead(away='{"an@x.io": ["2026-11-03..2026-11-04"]}'),
                      bead("A", parent="m1", minutes=days(3)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, None, ("an@x.io",))
        self.assertEqual(("2026-11-02", "2026-11-06"), span(rows(result)["A"]))  # Mon, then Thu, Fri

    def test_away_is_ignored_with_lanes_metadata(self):
        beads = world(milestone_bead(lanes="1", away='{"an@x.io": ["2026-11-03..2026-11-04"]}'),
                      bead("A", parent="m1", minutes=days(3)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, None, ("an@x.io",))
        self.assertEqual(("2026-11-02", "2026-11-04"), span(rows(result)["A"]))

    def test_away_without_builders_is_ignored(self):
        beads = world(milestone_bead(away='{"an@x.io": ["2026-11-03"]}'), bead("A", parent="m1", minutes=days(2)))
        self.assertEqual(("2026-11-02", "2026-11-03"), span(rows(plan(beads))["A"]))

    def test_second_lane_belongs_to_the_second_builder(self):
        beads = world(milestone_bead(away='{"b@x.io": ["2026-11-02..2026-11-03"]}'),
                      bead("A", parent="m1", minutes=days(2)), bead("B", parent="m1", minutes=days(2)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 2, None, ("a@x.io", "b@x.io"))
        self.assertEqual(("2026-11-02", "2026-11-03"), span(rows(result)["A"]))
        self.assertEqual(("2026-11-04", "2026-11-05"), span(rows(result)["B"]))

    def test_away_of_reads_json_and_rejects_garbage(self):
        self.assertEqual({}, milestone.away_of(milestone_bead()))
        self.assertEqual({"a@x.io": ["2026-11-03"]}, milestone.away_of(milestone_bead(away='{"a@x.io": ["2026-11-03"]}')))
        self.assertIsNone(milestone.away_of(milestone_bead(away="not json")))
        self.assertIsNone(milestone.away_of(milestone_bead(away='{"a@x.io": ["2026-13-40"]}')))

    def test_show_payload_lists_away(self):
        beads = world(milestone_bead(away='{"a@x.io": ["2026-11-03"]}'))
        payload = milestone.show_payload(beads["m1"], beads, None, TODAY)
        self.assertEqual({"a@x.io": ["2026-11-03"]}, payload["away"])

    def test_lane_choice_honours_days_off(self):
        beads = world(milestone_bead(away='{"a@x.io": ["2026-11-02..2026-11-06"]}'),
                      bead("A", parent="m1", minutes=days(2)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 2, None, ("a@x.io", "b@x.io"))
        self.assertEqual(("2026-11-02", "2026-11-03"), span(rows(result)["A"]))  # lane b, not lane a on 9 Nov

    def test_invalid_lanes_text_keeps_builder_lanes_and_away(self):
        beads = world(milestone_bead(lanes="abc", away='{"an@x.io": ["2026-11-03..2026-11-04"]}'),
                      bead("A", parent="m1", minutes=days(3)))
        result = milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, None, ("an@x.io",))
        self.assertEqual(("2026-11-02", "2026-11-06"), span(rows(result)["A"]))

    def test_forecast_applies_away_to_a_milestone_group(self):
        beads = world(milestone_bead(away='{"a@x.io": ["2026-11-02..2026-11-03"]}'),
                      bead("A", parent="m1", labels=["roadmap"], minutes=days(2)))
        self.assertEqual("2026-11-03", milestone.forecast(beads, TODAY, milestone.Roadmap(), 1)["finish"])
        found = milestone.forecast(beads, TODAY, milestone.Roadmap(), 1, ("a@x.io",))
        self.assertEqual("2026-11-05", found["finish"])
        listed = milestone.list_payload(beads, TODAY, False, None, 1, None, ("a@x.io",))
        self.assertEqual("2026-11-05", listed["forecast"]["finish"])


class ExitWarningTests(unittest.TestCase):
    def codes(self, beads, epic_id="A"):
        return rows(plan(beads))[epic_id]["warnings"]

    def test_after_integration(self):
        beads = world(milestone_bead(integration="2026-11-03"), bead("A", parent="m1", minutes=days(3)))
        self.assertIn({"code": "after_integration"}, self.codes(beads))
        beads = world(milestone_bead(integration="2026-11-04"), bead("A", parent="m1", minutes=days(3)))
        self.assertNotIn({"code": "after_integration"}, self.codes(beads))

    def test_open_bugs_counts_open_discovered_bugs(self):
        beads = world(milestone_bead(), bead("A", parent="m1", minutes=days(1)),
                      bead("b1", type="bug", deps=[("discovered-from", "A")]),
                      bead("b2", type="bug", deps=[("discovered-from", "A")]),
                      bead("b3", type="bug", status="closed", deps=[("discovered-from", "A")]))
        self.assertIn({"code": "open_bugs", "count": 2}, self.codes(beads))

    def test_oversized(self):
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-06"), bead("A", parent="m1", minutes=days(7)))
        self.assertIn({"code": "oversized", "days": 2}, self.codes(beads))
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-06"), bead("A", parent="m1", minutes=days(5)))
        self.assertNotIn("oversized", [w["code"] for w in self.codes(beads)])

    def test_closed_epic_gets_no_oversized_or_after_integration(self):
        beads = world(milestone_bead(start="2026-11-02", end="2026-11-06", integration="2026-11-03"),
                      bead("A", parent="m1", minutes=days(7), status="closed"))
        found = [w["code"] for w in self.codes(beads)]
        self.assertNotIn("oversized", found)
        self.assertNotIn("after_integration", found)

    def test_malformed_integration_is_ignored_and_reported(self):
        beads = world(milestone_bead(integration="soon"), bead("A", parent="m1", minutes=days(3)))
        self.assertNotIn({"code": "after_integration"}, self.codes(beads))
        self.assertEqual(["integration"], milestone.metadata_problems(beads["m1"]))
        self.assertIsNone(milestone.show_payload(beads["m1"], beads, None, TODAY)["integration"])



def done(id, points, started, closed, parent=None):
    return bead(id, status="closed", parent=parent, labels=["roadmap"], meta={"points": points},
                started_at=f"{started}T09:00:00Z", closed_at=f"{closed}T17:00:00Z")


class PointsTests(unittest.TestCase):
    def test_points_of_accepts_the_scale_only(self):
        for value, expected in ((5, 5), ("8", 8), (4, None), ("x", None), (True, None), (None, None), (34, None), ("²", None)):
            with self.subTest(value=value):
                self.assertEqual(expected, milestone.points_of(bead("E", meta={"points": value})))
        self.assertTrue(milestone.points_problem(bead("E", meta={"points": "4"})))
        self.assertFalse(milestone.points_problem(bead("E")))

    def test_actual_days_counts_working_days_both_ends(self):
        # Mon 2026-11-02 .. Fri 2026-11-13 = 10 working days
        self.assertEqual(10, milestone.actual_days(done("A", 5, "2026-11-02", "2026-11-13"), TODAY))
        self.assertEqual(1, milestone.actual_days(done("A", 5, "2026-11-07", "2026-11-07"), TODAY))
        self.assertIsNone(milestone.actual_days(bead("A"), TODAY))
        running = bead("A", status="in_progress", started_at="2026-10-26T09:00:00Z")
        self.assertEqual(4, milestone.actual_days(running, TODAY))  # Mon 10-26 .. Thu 10-29

    def test_us2_pace_measured_from_closed_epics(self):
        beads = world(done("A", 5, "2026-11-02", "2026-11-13"), done("B", 5, "2026-11-16", "2026-11-20"),
                      bead("C", labels=["roadmap"], meta={"points": 8}))
        pace = milestone.measure_pace(beads, None, TODAY)
        self.assertEqual(milestone.Pace(1.5, 2, False), pace)
        self.assertEqual(12, milestone.epic_days(beads["C"], pace))

    def test_pace_uses_the_ten_latest_closed_epics(self):
        old = [done(f"O{n}", 1, "2026-01-05", "2026-01-16") for n in range(5)]  # 10 days per point
        new = [done(f"N{n}", 1, "2026-10-05", "2026-10-05") for n in range(10)]  # 1 day per point
        self.assertEqual(milestone.Pace(1.0, 10, False), milestone.measure_pace(world(*old, *new), None, TODAY))

    def test_us2_pace_assumed_from_the_roadmap_then_one(self):
        beads = world(bead("C", labels=["roadmap"], meta={"points": 8}))
        self.assertEqual(milestone.Pace(2.0, 0, True), milestone.measure_pace(beads, 2.0, TODAY))
        self.assertEqual(milestone.DEFAULT_PACE, milestone.measure_pace(beads, None, TODAY))
        self.assertEqual({"value": 2.0, "measured_epics": 0, "assumed": True},
                         milestone.Pace(2.0, 0, True).as_json())

    def test_pace_counts_epics_without_the_roadmap_label(self):
        plain = bead("A", status="closed", meta={"points": 5}, started_at="2026-11-02T09:00:00Z",
                     closed_at="2026-11-13T17:00:00Z")
        beads = world(plain, done("B", 5, "2026-11-16", "2026-11-20"))
        self.assertEqual(milestone.Pace(1.5, 2, False), milestone.measure_pace(beads, None, TODAY))

    def test_forecast_leaves_out_open_epics_without_the_roadmap_label(self):
        beads = world(bead("X", meta={"points": 3}))
        self.assertIsNone(milestone.forecast(beads, TODAY, milestone.Roadmap(), 1))
        self.assertEqual(0, milestone.list_payload(beads, TODAY, False, milestone.Roadmap(), 1)["unassigned_epics"])

    def test_forecast_and_unassigned_count_leave_out_deferred_roadmap_epics(self):
        active = bead("A", labels=["roadmap"], minutes=days(2))
        deferred = bead("D", status="deferred", labels=["roadmap"], minutes=days(5))
        found = milestone.forecast(world(active, deferred), TODAY, milestone.Roadmap(), 1)
        alone = milestone.forecast(world(active), TODAY, milestone.Roadmap(), 1)
        self.assertEqual((1, alone["finish"], ["A"]), (found["open_epics"], found["finish"], list(rows(found))))
        payload = milestone.list_payload(world(active, deferred), TODAY, False, milestone.Roadmap(), 1)
        self.assertEqual(1, payload["unassigned_epics"])
        self.assertIsNone(milestone.forecast(world(deferred), TODAY, milestone.Roadmap(), 1))

    def test_epic_days_rounds_up_and_falls_back_to_minutes(self):
        self.assertEqual(4, milestone.epic_days(bead("E", meta={"points": 3}), milestone.Pace(1.33, 3, False)))
        self.assertEqual(1, milestone.epic_days(bead("E", meta={"points": 1}), milestone.Pace(0.2, 3, False)))
        self.assertEqual(2, milestone.epic_days(bead("E", minutes=days(2)), milestone.Pace(5.0, 3, False)))
        self.assertIsNone(milestone.epic_days(bead("E")))

    def test_us2_schedule_uses_derived_days_and_reports_the_source(self):
        pace = milestone.Pace(1.5, 2, False)
        beads = world(milestone_bead(), bead("P", parent="m1", meta={"points": 8, "points_reason": "12 screens"}),
                      bead("D", parent="m1", minutes=days(2)), bead("U", parent="m1"))
        found = rows(milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, pace=pace))
        self.assertEqual((12, "points", 8, "12 screens"), (found["P"]["estimate_days"], found["P"]["estimate_source"],
                                                         found["P"]["points"], found["P"]["points_reason"]))
        self.assertEqual(("days", None), (found["D"]["estimate_source"], found["D"]["points"]))
        self.assertEqual("assumed", found["U"]["estimate_source"])
        self.assertEqual(12, found["P"]["remaining_days"])

    def test_derived_days_drive_oversized_and_the_forecast(self):
        pace = milestone.Pace(3.0, 1, False)
        beads = world(milestone_bead(end="2026-11-13"), bead("P", parent="m1", labels=["roadmap"], meta={"points": 5}))
        row = rows(milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1, pace=pace))["P"]
        self.assertIn({"code": "oversized", "days": 5}, row["warnings"])
        result = milestone.forecast(beads, TODAY, milestone.Roadmap(), 1, pace=pace)
        self.assertEqual(0, result["unestimated"])
        self.assertEqual("2026-11-20", result["finish"])  # 15 working days from Mon 11-02

    def test_actual_days_per_point_on_rows(self):
        beads = world(milestone_bead(), done("A", 5, "2026-11-02", "2026-11-13", parent="m1"),
                      bead("B", parent="m1", minutes=days(1)))
        found = rows(milestone.schedule(beads["m1"], beads, D("2026-11-02"), TODAY, 1))
        self.assertEqual((10, 2.0), (found["A"]["actual_days"], found["A"]["actual_days_per_point"]))
        self.assertEqual((None, None), (found["B"]["actual_days"], found["B"]["actual_days_per_point"]))


class VelocityTests(unittest.TestCase):
    def moved(self, at):
        return json.dumps([{"from": None, "to": "m1", "at": at, "actor": "a"}])

    def test_us4_committed_completed_added_and_say_do(self):
        m1 = milestone_bead(kickoff="2026-11-02", committed_points="20", planned_days_per_point="1.5")
        beads = world(m1, done("A", 8, "2026-11-02", "2026-11-11", parent="m1"),
                      done("B", 5, "2026-11-02", "2026-11-06", parent="m1"),
                      bead("C", status="closed", parent="m1", meta={"points": 2, "milestone_moves": self.moved("2026-11-01T10:00:00Z")}),
                      bead("D", parent="m1", meta={"points": 3, "milestone_moves": self.moved("2026-11-05T10:00:00Z")}),
                      bead("E", parent="m1", meta={"points": 5}))
        v = milestone.velocity(beads["m1"], beads, TODAY)
        self.assertEqual({"committed_points": 20, "completed_points": 15, "added_points": 3, "spilled_points": 0,
                          "spilled_epics": [], "say_do": 0.75, "days_per_point": 1.0, "planned_days_per_point": 1.5, "accuracy": 1.5}, v)

    def test_us4_nulls_before_kick_start(self):
        beads = world(milestone_bead(), bead("E", parent="m1", meta={"points": 5}))
        self.assertEqual({"committed_points": None, "completed_points": 0, "added_points": 0, "spilled_points": 0,
                          "spilled_epics": [], "say_do": None, "days_per_point": None,
                          "planned_days_per_point": None, "accuracy": None},
                         milestone.velocity(beads["m1"], beads, TODAY))

    def test_zero_commitment_gives_no_say_do(self):
        beads = world(milestone_bead(kickoff="2026-11-02", committed_points=0))
        self.assertIsNone(milestone.velocity(beads["m1"], beads, TODAY)["say_do"])

    def test_us4_show_and_list_carry_velocity_and_pace(self):
        pace = milestone.Pace(1.5, 2, False)
        beads = world(milestone_bead(), milestone_bead("m0", start="2026-10-01", end="2026-10-30", status="closed"),
                      bead("E", parent="m1", meta={"points": 5}))
        shown = milestone.show_payload(beads["m1"], beads, None, TODAY, pace=pace)
        self.assertEqual(pace.as_json(), shown["days_per_point"])
        self.assertEqual(0, shown["velocity"]["completed_points"])
        listed = milestone.list_payload(beads, TODAY, True, pace=pace)
        self.assertEqual(pace.as_json(), listed["days_per_point"])
        self.assertEqual({"m0", "m1"}, {entry["id"] for entry in listed["milestones"] if "velocity" in entry})

    def test_malformed_snapshot_is_a_metadata_problem(self):
        m1 = milestone_bead(committed_points="many", planned_days_per_point="1.5")
        self.assertEqual(["committed_points"], milestone.metadata_problems(m1))
        superscript = milestone_bead(committed_points="²")
        self.assertEqual(["committed_points"], milestone.metadata_problems(superscript))
        self.assertIsNone(milestone.velocity(superscript, world(superscript), TODAY)["committed_points"])


def trace(*moves):
    return {"milestone_moves": json.dumps([{"from": a, "to": b, "at": f"{at}T10:00:00Z"} for a, b, at in moves])}


class SpilloverTests(unittest.TestCase):
    """gin-workflow-59tb: epics moved out after the kickoff stay in the figures of their milestone."""

    def beads(self, status="closed"):
        return world(
            milestone_bead(status=status, kickoff="2026-11-02", committed_points="15"),
            milestone_bead("m2", start="2026-12-01"),
            bead("A", status="closed", parent="m1", meta={"points": 5}),
            bead("B", parent="m2", meta={"points": 5, **trace((None, "m1", "2026-10-01"), ("m1", "m2", "2026-11-10"))}),
            bead("C", parent="m2", meta={"points": 5, **trace(("m1", "m2", "2026-11-10"))}),
            bead("D", parent="m2", meta={"points": 8, **trace((None, "m1", "2026-10-01"), ("m1", "m2", "2026-10-20"))}),
            bead("E", parent=None, meta={"points": 3, **trace((None, "m1", "2026-11-05"), ("m1", None, "2026-11-06"))}))

    def test_velocity_counts_epics_moved_out_after_kickoff(self):
        beads = self.beads()
        velocity = milestone.velocity(beads["m1"], beads, TODAY)
        self.assertEqual((13, ["B", "C", "E"]), (velocity["spilled_points"], velocity["spilled_epics"]))

    def test_a_closed_milestone_counts_moved_out_epics_in_its_total(self):
        beads = self.beads()
        listed = milestone.list_payload(beads, TODAY, True)
        entry = {e["id"]: e for e in listed["milestones"]}["m1"]
        self.assertEqual({"total": 4, "closed": 1, "moved_out": 3}, entry["epics"])

    def test_an_open_milestone_keeps_its_total(self):
        beads = self.beads(status="open")
        entry = {e["id"]: e for e in milestone.list_payload(beads, TODAY, True)["milestones"]}["m1"]
        self.assertEqual({"total": 1, "closed": 1, "moved_out": 3}, entry["epics"])

    def test_show_lists_moved_out_epics_with_their_target(self):
        beads = self.beads()
        shown = milestone.show_payload(beads["m1"], beads, None, TODAY)
        self.assertEqual([("B", "m2"), ("C", "m2"), ("E", None)],
                         [(row["id"], row["moved_out_to"]) for row in shown["moved_out"]])

    def test_scope_on_a_past_day_reads_the_moves(self):
        beads = self.beads()
        beads["A"]["closed_at"] = "2026-11-20T10:00:00Z"
        later = date(2026, 12, 1)
        ids = lambda day: sorted(e["id"] for e in milestone.scope_on("m1", beads, D(day), later))
        self.assertEqual(["A", "B", "C"], ids("2026-11-02"))  # D left on 10-20, E is not in yet; A closes later
        self.assertEqual(["A", "B", "C", "E"], ids("2026-11-05"))
        self.assertEqual([], ids("2026-11-21"))  # A closed before this day, the rest moved out
        self.assertEqual([], sorted(e["id"] for e in milestone.scope_on("m1", beads, later, later)))  # today: open children

    def test_a_milestone_without_kickoff_has_spillover_only_once_closed(self):
        for status, expected in (("open", []), ("closed", ["B"])):
            beads = world(milestone_bead(status=status), milestone_bead("m2"),
                          bead("B", parent="m2", meta={"points": 5, **trace(("m1", "m2", "2026-11-10"))}))
            self.assertEqual(expected, milestone.velocity(beads["m1"], beads, TODAY)["spilled_epics"], status)

    def test_an_epic_closed_on_the_scope_day_counts_on_any_run_day(self):
        beads = world(milestone_bead(), bead("A", status="closed", parent="m1", closed_at="2026-11-02T10:00:00Z"))
        for run_day in (D("2026-11-02"), D("2026-11-09")):
            self.assertEqual(["A"], [e["id"] for e in milestone.scope_on("m1", beads, D("2026-11-02"), run_day)])
        self.assertEqual([], milestone.scope_on("m1", beads, D("2026-11-03"), D("2026-11-09")))

    def test_an_epic_that_left_and_came_back_is_not_added(self):
        moves = trace((None, "m1", "2026-10-01"), ("m1", "m2", "2026-11-05"), ("m2", "m1", "2026-11-06"))
        beads = world(milestone_bead(kickoff="2026-11-02"), bead("A", parent="m1", meta={"points": 5, **moves}))
        self.assertEqual(0, milestone.velocity(beads["m1"], beads, TODAY)["added_points"])

    def test_scope_up_to_today_is_the_current_children_whatever_the_moves_say(self):
        beads = world(milestone_bead(), milestone_bead("m2"), bead("A", parent="m2"))  # re-parented, no trace
        today = D("2026-11-02")
        self.assertEqual(["A"], [e["id"] for e in milestone.scope_on("m2", beads, today, today)])
        self.assertEqual([], milestone.scope_on("m1", beads, today, today))


class TotalsTests(unittest.TestCase):
    def totals(self, *epics, **meta):
        beads = world(milestone_bead(**meta), *epics)
        return milestone.totals(beads["m1"], beads, TODAY)

    def done(self, id, minutes, started, closed, **extra):
        return bead(id, status="closed", parent="m1", minutes=minutes, started_at=started, closed_at=closed, **extra)

    def test_capacity_counts_monday_to_friday_with_both_ends(self):
        result = self.totals(start="2026-11-02", end="2026-11-13", lanes=2)
        self.assertEqual(20, result["capacity"]["days"])

    def test_capacity_ignores_away_days(self):
        result = self.totals(start="2026-11-02", end="2026-11-06", away={"a@x.io": ["2026-11-03"]})
        self.assertEqual(5, result["capacity"]["days"])

    def test_estimate_accuracy_leaves_out_epics_with_points(self):
        pointed = self.done("p", None, "2026-11-02", "2026-11-02")
        pointed["metadata"] = {"points": 5}
        plain = self.done("e", days(2), "2026-11-02", "2026-11-04")
        self.assertEqual(0.67, self.totals(pointed, plain)["estimate_accuracy"])

    def test_estimate_accuracy_is_null_without_a_measured_epic(self):
        open_epic = bead("o", parent="m1", minutes=days(2))
        self.assertIsNone(self.totals(open_epic)["estimate_accuracy"])

    def test_capacity_used_counts_closed_epics_only(self):
        closed = self.done("c", days(2), "2026-11-02", "2026-11-03")
        open_epic = bead("o", parent="m1", minutes=days(3))
        result = self.totals(closed, open_epic, start="2026-11-02", end="2026-11-06")
        self.assertEqual(0.4, result["capacity_used"])
        self.assertEqual(5, result["capacity"]["estimate_days"])

    def test_capacity_used_is_null_without_estimates_or_working_days(self):
        self.assertIsNone(self.totals(bead("o", parent="m1", minutes=days(1)))["capacity_used"])
        closed = self.done("c", days(1), "2026-11-02", "2026-11-02")
        self.assertIsNone(self.totals(closed, start="2026-11-07", end="2026-11-08")["capacity_used"])
        self.assertEqual(0, self.totals(start="2026-11-07", end="2026-11-08")["capacity"]["days"])
        self.assertEqual(0, self.totals()["capacity"]["estimate_days"])

    def test_completion_percent(self):
        epics = [self.done("c", None, "2026-11-02", "2026-11-02"), bead("a", parent="m1"), bead("b", parent="m1")]
        self.assertEqual(33, self.totals(*epics)["completion_percent"])
        self.assertIsNone(self.totals()["completion_percent"])


if __name__ == "__main__":
    unittest.main()
