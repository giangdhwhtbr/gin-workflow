"""`workflow_core.schedule`: groups, add checks, run order, and goal text, over snapshots built here (no `bd`)."""

from __future__ import annotations

import unittest

from workflow_core import execute, schedule
from workflow_core.schedule import BLOCKED, QUEUED, Gates, Snapshot

READY = Gates("wf", True, True, True)
ANSWER = '[gin answer] {0}: ...'


def row(name, *, epic=False, status="open", labels=(), blocks=(), priority=2, description="work", parent=None,
        assignee=None):
    return {"id": name, "title": name.upper(), "status": status, "issue_type": "epic" if epic else "task",
            "labels": list(labels), "priority": priority, "description": description, "parent": parent,
            "assignee": assignee,
            "dependencies": [{"depends_on_id": dep, "type": "blocks"} for dep in blocks]}


def sel(epic, *, open=(), tracks=(), left=(), lane_problem=None):
    return execute.Selection("wf-" + epic, epic, tuple(open), tuple(tracks), tuple(left), None, None, lane_problem)


def left(bead, reason, step=None):
    return {"id": bead, "title": bead, "reason": reason, "next": step or f"/gin:execute {bead}"}


def snap(rows, *, gates=None, selections=None, comments=None, runnable=(), member=None):
    return Snapshot({r["id"]: r for r in rows}, gates or {}, selections or {}, comments or {}, frozenset(runnable),
                    member)


def ids(items):
    return [item.id for item in items]


def fixture():
    rows = [row("ready", epic=True), row("prog", epic=True), row("gate", epic=True), row("road", epic=True,
            labels=("roadmap",)), row("done", epic=True), row("plain", epic=True), row("bead"),
            row("blocker"), row("waits", blocks=("blocker",)), row("asked"), row("q", labels=(QUEUED,)),
            row("b", labels=(BLOCKED,)), row("t-ready", parent="ready", description="")]
    gates = {name: READY for name in ("ready", "prog", "gate", "done")}
    gates["road"] = Gates(None, False, False, False)
    selections = {"ready": sel("ready", open=("t1",), tracks=("t1",)),
                  "prog": sel("prog", open=("t2",), tracks=("t2",)),
                  "gate": sel("gate", open=("t3",), left=(left("t3", "human_gate"),)),
                  "done": sel("done")}
    comments = {"asked": [{"text": "[gin question] asked: which one?"}]}
    return snap(rows, gates=gates, selections=selections, comments=comments, runnable={"bead", "blocker", "asked"})


class ClassifyTests(unittest.TestCase):
    def test_epic_with_a_ready_track_is_unattended(self):
        self.assertIn("ready", ids(schedule.classify(fixture())["unattended"]))

    def test_epic_with_in_progress_tracks_is_unattended(self):
        self.assertIn("prog", ids(schedule.classify(fixture())["unattended"]))

    def test_bead_with_description_and_no_blocker_is_unattended(self):
        self.assertIn("bead", ids(schedule.classify(fixture())["unattended"]))

    def test_bead_with_an_open_blocker_is_waiting_and_names_it(self):
        waiting = {item.id: item for item in schedule.classify(fixture())["waiting"]}
        self.assertIn("blocker", waiting["waits"].reason)

    def test_epic_with_only_a_human_gate_track_needs_you_with_execute(self):
        needs = {item.id: item for item in schedule.classify(fixture())["needs_you"]}
        self.assertEqual("/gin:execute t3", needs["gate"].next)

    def test_roadmap_epic_without_spec_needs_discuss(self):
        needs = {item.id: item for item in schedule.classify(fixture())["needs_you"]}
        self.assertEqual("/gin:discuss road", needs["road"].next)

    def test_epic_with_all_tracks_closed_needs_ship(self):
        needs = {item.id: item for item in schedule.classify(fixture())["needs_you"]}
        self.assertEqual("/gin:ship", needs["done"].next)

    def test_epic_without_roadmap_label_or_events_is_waiting(self):
        self.assertIn("plain", ids(schedule.classify(fixture())["waiting"]))

    def test_bead_with_unanswered_question_needs_an_answer(self):
        needs = {item.id: item for item in schedule.classify(fixture())["needs_you"]}
        self.assertEqual('gin task comment asked "[gin answer] asked: <answer>"', needs["asked"].next)

    def test_bead_with_human_gate_needs_you_with_execute(self):
        groups = schedule.classify(snap([row("hg", labels=("human-gate",))], runnable={"hg"}))
        self.assertEqual([], groups["unattended"])
        item = groups["needs_you"][0]
        self.assertEqual(("hg", "human_gate", "/gin:execute hg"), (item.id, item.reason, item.next))

    def test_every_open_item_is_in_exactly_one_group(self):
        groups = schedule.classify(fixture())
        placed = [bead for items in groups.values() for bead in ids(items)]
        self.assertEqual(len(placed), len(set(placed)))
        # the child track and every non-item bead are left out; every item is placed
        self.assertEqual({"ready", "prog", "gate", "road", "done", "plain", "bead", "blocker", "waits", "asked",
                          "q", "b"}, set(placed))

    def test_queued_and_blocked_items_are_only_in_their_groups(self):
        groups = schedule.classify(fixture())
        self.assertEqual(["q"], ids(groups["queued"]))
        self.assertEqual(["b"], ids(groups["blocked"]))
        self.assertNotIn("q", ids(groups["unattended"]))

    def test_blocked_wins_over_queued(self):
        groups = schedule.classify(snap([row("x", labels=(QUEUED, BLOCKED))]))
        self.assertEqual(["x"], ids(groups["blocked"]))
        self.assertEqual([], groups["queued"])


class AddTests(unittest.TestCase):
    def test_add_refuses_an_epic_without_runnable_track_and_accepts_the_rest(self):
        accepted, refused = schedule.check_add(fixture(), ["ready", "gate", "bead", "waits", "nope", "q"])
        self.assertEqual(["ready", "bead"], accepted)
        self.assertEqual({"gate", "waits", "nope", "q"}, set(refused))
        self.assertEqual("unknown id", refused["nope"])
        self.assertIn("blocker", refused["waits"])

    def test_add_refuses_a_bead_with_human_gate(self):
        accepted, refused = schedule.check_add(snap([row("hg", labels=("human-gate",))], runnable={"hg"}), ["hg"])
        self.assertEqual([], accepted)
        self.assertEqual("human_gate", refused["hg"])

    def test_add_refuses_a_blocked_bead_with_human_gate(self):
        rows = [row("hg", labels=(BLOCKED, "human-gate"))]
        accepted, refused = schedule.check_add(snap(rows, runnable={"hg"}), ["hg"])
        self.assertEqual([], accepted)
        self.assertIn("hg", refused)

    def test_add_takes_back_a_blocked_bead_after_its_answer(self):
        rows = [row("a", labels=(BLOCKED,)), row("e", epic=True, labels=(BLOCKED,))]
        asked = [{"text": "[gin question] a: why?"}]
        answered = asked + [{"text": ANSWER.format("a")}]
        gates = {"e": READY}
        still = snap(rows, comments={"a": asked}, runnable={"a"}, gates=gates,
                     selections={"e": sel("e", open=("t",), left=(left("t", "question"),))})
        self.assertEqual([], schedule.check_add(still, ["a", "e"])[0])
        back = snap(rows, comments={"a": answered}, runnable={"a"}, gates=gates,
                    selections={"e": sel("e", open=("t",), tracks=("t",))})
        self.assertEqual(["a", "e"], schedule.check_add(back, ["a", "e"])[0])


class ShowTests(unittest.TestCase):
    def test_show_puts_a_dependency_before_its_dependent(self):
        rows = [row("a", labels=(QUEUED,), blocks=("b",), priority=0), row("b", labels=(QUEUED,), priority=3)]
        self.assertEqual(["b", "a"], ids(schedule.show(snap(rows, runnable={"a", "b"})).order))

    def test_show_puts_a_started_item_first_when_free(self):
        rows = [row("a", labels=(QUEUED,), priority=0), row("b", labels=(QUEUED,), priority=3, status="in_progress"),
                row("c", labels=(QUEUED,), priority=1)]
        self.assertEqual(["b", "a", "c"], ids(schedule.show(snap(rows)).order))

    def test_show_puts_an_epic_with_a_started_track_first(self):
        rows = [row("a", labels=(QUEUED,), priority=0), row("e", epic=True, labels=(QUEUED,), priority=3),
                row("t", status="in_progress", parent="e")]
        shown = schedule.show(snap(rows, gates={"e": READY}, selections={"e": sel("e", open=("t",), tracks=("t",))}))
        self.assertEqual(["e", "a"], ids(shown.order))

    def test_show_lists_a_closed_bead_as_finished(self):
        shown = schedule.show(snap([row("a", labels=(QUEUED,), status="closed"), row("b", labels=(QUEUED,))]))
        self.assertEqual(["a"], ids(shown.finished))
        self.assertEqual(["b"], ids(shown.order))

    def test_show_lists_a_dependent_of_a_blocked_item_as_waiting(self):
        rows = [row("a", labels=(BLOCKED,)), row("b", labels=(QUEUED,), blocks=("a",)),
                row("c", labels=(QUEUED,), blocks=("b",)), row("d", labels=(QUEUED,))]
        shown = schedule.show(snap(rows))
        self.assertEqual(["d"], ids(shown.order))
        self.assertEqual(["b", "c"], ids(shown.waiting))
        self.assertIn("a", shown.waiting[0].reason)

    def test_show_lists_an_item_given_human_gate_as_stale(self):
        shown = schedule.show(snap([row("a", labels=(QUEUED, "human-gate"))]))
        self.assertEqual(["a"], ids(shown.stale))
        self.assertEqual([], shown.order)

    def test_show_lists_an_epic_with_a_new_question_as_stale(self):
        rows = [row("e", epic=True, labels=(QUEUED,))]
        shown = schedule.show(snap(rows, gates={"e": READY},
                                   selections={"e": sel("e", open=("t",), left=(left("t", "question"),))}))
        self.assertEqual(["e"], ids(shown.stale))

    def test_show_lists_an_epic_with_no_open_track_as_finished(self):
        rows = [row("e", epic=True, labels=(QUEUED,))]
        shown = schedule.show(snap(rows, gates={"e": READY}, selections={"e": sel("e")}))
        self.assertEqual(["e"], ids(shown.finished))


class GoalTests(unittest.TestCase):
    def test_goal_line_names_each_item_with_its_workflow_id(self):
        rows = [row("e", epic=True, labels=(QUEUED,), priority=0), row("b", labels=(QUEUED,))]
        snapshot = snap(rows, gates={"e": Gates("wf-e", True, True, True)},
                        selections={"e": sel("e", open=("t",), tracks=("t",))})
        line = schedule.goal_line(snapshot, schedule.show(snapshot))
        self.assertEqual(
            "/goal `gin schedule show --format json` shows an empty `order`. Work through that order first to last, "
            "one item at a time, each with `/gin:execute --scheduled <workflow_id>`: `wf-e` (e), `b` (b). "
            "An item blocked with `gin schedule block` leaves `order` and counts as handled: the goal is met once "
            "`order` is empty, without asking anyone.", line)

    def test_goal_line_empty_queue(self):
        snapshot = snap([row("a")], runnable={"a"})
        self.assertEqual("No goal: the schedule is empty.", schedule.goal_line(snapshot, schedule.show(snapshot)))

    def test_goal_line_nothing_can_run(self):
        rows = [row("a", labels=(BLOCKED,)), row("b", labels=(QUEUED, "human-gate")),
                row("c", labels=(QUEUED,), blocks=("a",))]
        snapshot = snap(rows)
        line = schedule.goal_line(snapshot, schedule.show(snapshot))
        self.assertTrue(line.startswith("No goal: nothing in the schedule can run: "))
        for text in ("c (waits on a)", "b (given human-gate)", "a (blocked)"):
            self.assertIn(text, line)


class TeamTests(unittest.TestCase):
    def test_team_lists_only_my_beads_and_unassigned_ones(self):
        rows = [row("mine", assignee="Me@x.io"), row("free"), row("theirs", assignee="you@x.io")]
        groups = schedule.classify(snap(rows, runnable={"mine", "free", "theirs"}, member="me@x.io"))
        self.assertEqual(["free", "mine"], sorted(ids(groups["unattended"])))
        self.assertEqual(2, sum(len(items) for items in groups.values()))

    def test_team_add_refuses_a_bead_of_another_member(self):
        snapshot = snap([row("theirs", assignee="you@x.io")], runnable={"theirs"}, member="me@x.io")
        self.assertEqual(([], {"theirs": "assigned to you@x.io"}), schedule.check_add(snapshot, ["theirs"]))

    def test_team_queued_bead_taken_by_another_member_is_stale(self):
        snapshot = snap([row("theirs", labels=(QUEUED,), assignee="you@x.io")], member="me@x.io")
        self.assertEqual(["theirs"], ids(schedule.show(snapshot).stale))

    def test_team_epic_with_lane_problem_needs_you(self):
        problem = "no claimed lane: run gin team claim"
        snapshot = snap([row("e", epic=True)], gates={"e": READY},
                        selections={"e": sel("e", open=("t",), lane_problem=problem)}, member="me@x.io")
        needs = schedule.classify(snapshot)["needs_you"]
        self.assertEqual([problem], [item.reason for item in needs])


class JsonTests(unittest.TestCase):
    def test_item_json_keys(self):
        item = schedule.Item("a", "A", "bead", "a", 2, "ready", None, ("t",))
        self.assertEqual(["id", "title", "kind", "workflow_id", "priority", "reason", "next", "tracks"],
                         list(item.to_json()))
        self.assertEqual(["order", "finished", "waiting", "stale"],
                         list(schedule.Show([item], [], [], []).to_json()))


if __name__ == "__main__":
    unittest.main()
