"""`workflow_core.batch`: comment grammar, spec steps, holds, suggestion, topic, measurement."""

from __future__ import annotations

import unittest

from workflow_core import batch
from workflow_core.batch import DRAFTING, PLAN, SPEC, TOO_LARGE, EpicView


def comment(text: str, at: str) -> dict:
    return {"text": text, "created_at": at}


def view(epic_id: str = "e1", **over) -> EpicView:
    fields = dict(id=epic_id, title="Epic", status="open", priority=2, labels=frozenset(),
                  in_active_milestone=False, container=False, blockers=(), comments=(),
                  requirement_confirmed=False, plan_approved=False, orchestration_ready=False,
                  spec=None, spec_time=None)
    fields.update(over)
    return EpicView(**fields)


class ParseTests(unittest.TestCase):
    def test_question_comment_round_trips_pipes_and_backslashes(self):
        options = ["Accept with /gin:report-issue and gin issue search|check|create", "a\\b", "end\\"]
        text = "Use a|b?" + batch.REJECTED
        q = batch.parse_question(batch.question_comment("spec", 1, text, options))
        self.assertEqual((q.text, q.options), (text, tuple(options)))
        self.assertTrue(q.rejected)
        self.assertEqual(batch.question_list([("e", q)]).count("search|check|create"), 1)

    def test_parse_question_reads_key_and_options(self):
        q = batch.parse_question("[gin question] spec-2: Which store? | sqlite | postgres | files")
        self.assertEqual((q.stage, q.n, q.key, q.text), ("spec", 2, "spec-2", "Which store?"))
        self.assertEqual(q.options, ("sqlite", "postgres", "files"))
        self.assertFalse(q.rejected)
        plain = batch.parse_question("[gin question] plan-1: Why?")
        self.assertEqual(plain.options, ())
        self.assertIsNone(batch.parse_question("[gin answer] spec-1: yes"))
        self.assertIsNone(batch.parse_question("just a note"))
        rejected = batch.parse_question("[gin question] spec-3: Why?" + batch.REJECTED)
        self.assertTrue(rejected.rejected)

    def test_open_questions_drop_answered_keys(self):
        comments = [
            comment("[gin question] spec-1: a | x", "2026-01-01T00:00:00Z"),
            comment("[gin question] spec-2: b | y", "2026-01-01T00:01:00Z"),
            comment("[gin question] plan-1: c | z", "2026-01-01T00:02:00Z"),
            comment("[gin answer] spec-1: x", "2026-01-01T00:03:00Z"),
        ]
        self.assertEqual([q.key for q in batch.open_questions(comments, SPEC)], ["spec-2"])

    def test_next_number_keeps_increasing_across_redrafts(self):
        comments = []
        for n in (1, 2, 3):
            comments.append(comment(f"[gin question] spec-{n}: q", f"2026-01-01T00:0{n}:00Z"))
            comments.append(comment(f"[gin answer] spec-{n}: a", f"2026-01-01T00:1{n}:00Z"))
        self.assertEqual(batch.next_number(comments, SPEC), 4)
        self.assertEqual(batch.next_number(comments, PLAN), 1)

    def test_answers_and_corrections(self):
        comments = [
            comment("[gin question] spec-1: Which? | x", "2026-01-01T00:00:00Z"),
            comment("[gin answer] spec-1: x", "2026-01-01T00:01:00Z"),
            comment("[gin correction] spec: use y", "2026-01-01T00:02:00Z"),
            comment("[gin correction] plan: other", "2026-01-01T00:03:00Z"),
        ]
        self.assertEqual(batch.answers(comments, SPEC), [{"key": "spec-1", "question": "Which?", "answer": "x"}])
        self.assertEqual(batch.corrections(comments, SPEC), ["use y"])


class StepTests(unittest.TestCase):
    def test_spec_steps_in_order(self):
        q = comment("[gin question] spec-1: q | a | b", "2026-01-02T00:00:00Z")
        newer_answer = comment("[gin answer] spec-1: b", "2026-01-04T00:00:00Z")
        newer_fix = comment("[gin correction] spec: fix", "2026-01-04T00:00:00Z")
        old_answer = comment("[gin answer] spec-1: a", "2026-01-02T12:00:00Z")
        base = dict(spec="s", spec_time="2026-01-03T00:00:00Z")
        self.assertEqual(batch.spec_step(view(requirement_confirmed=True, comments=(q,), **base)), "confirmed")
        self.assertEqual(batch.spec_step(view(comments=(q,), **base)), "spec_questions")
        self.assertEqual(batch.spec_step(view(comments=(q, newer_answer), **base)), "spec_redraft")
        self.assertEqual(batch.spec_step(view(comments=(newer_fix,), **base)), "spec_redraft")
        self.assertEqual(batch.spec_step(view(comments=(q, old_answer), **base)), "spec_review")
        self.assertEqual(batch.spec_step(view()), "no_spec")

    def test_answer_equal_to_the_drafters_option_needs_no_redraft(self):
        # gin-workflow-17rn: an answer that picks the first option, the drafter's own answer already drafted,
        # leaves the draft as it is, so the batch converges instead of redrafting and re-asking.
        closed = {"done"}.__contains__
        for stage, step, draft in ((SPEC, batch.spec_step, dict(spec="s", spec_time="2026-01-03T00:00:00Z")),
                                   (PLAN, lambda v: batch.plan_step(v, closed),
                                    dict(requirement_confirmed=True, plan="p", plan_time="2026-01-03T00:00:00Z"))):
            q = comment(f"[gin question] {stage}-1: Which store? | sqlite | postgres", "2026-01-02T00:00:00Z")
            same = comment(f"[gin answer] {stage}-1:  sqlite ", "2026-01-04T00:00:00Z")
            other = comment(f"[gin answer] {stage}-1: postgres", "2026-01-04T00:00:00Z")
            free = comment(f"[gin answer] {stage}-1: files", "2026-01-04T00:00:00Z")
            with self.subTest(stage=stage):
                self.assertEqual(step(view(comments=(q, same), **draft)), f"{stage}_review")
                self.assertEqual(step(view(comments=(same, q), **draft)), f"{stage}_review")
                self.assertEqual(step(view(comments=(q, other), **draft)), f"{stage}_redraft")
                self.assertEqual(step(view(comments=(q, free), **draft)), f"{stage}_redraft")

    def test_redraft_without_draft_time(self):
        ans = comment("[gin answer] spec-1: a", "2026-01-01T00:00:00Z")
        self.assertEqual(batch.spec_step(view(comments=(ans,), spec="s", spec_time=None)), "spec_redraft")

    def test_draft_steps(self):
        self.assertEqual(batch.DRAFT_STEPS, frozenset({"no_spec", "spec_redraft", "plan_draft", "plan_redraft"}))

    def test_plan_steps_in_order(self):
        q = comment("[gin question] plan-1: q | a | b", "2026-01-02T00:00:00Z")
        newer_answer = comment("[gin answer] plan-1: b", "2026-01-04T00:00:00Z")
        newer_fix = comment("[gin correction] plan: fix", "2026-01-04T00:00:00Z")
        spec_answer = comment("[gin answer] spec-1: a", "2026-01-04T00:00:00Z")
        old_answer = comment("[gin answer] plan-1: a", "2026-01-02T12:00:00Z")
        closed = {"done"}.__contains__
        base = dict(requirement_confirmed=True, plan="p", plan_time="2026-01-03T00:00:00Z")

        def step(**over) -> str:
            return batch.plan_step(view(**{**base, **over}), closed)

        self.assertEqual(step(orchestration_ready=True, plan_approved=True, comments=(q,)), "orchestrated")
        self.assertEqual(step(plan_approved=True, comments=(q,), open_tqs=("TQ-1",)), "orchestrate_pending")
        self.assertEqual(step(comments=(q,)), "plan_questions")
        self.assertEqual(step(open_tqs=("TQ-1",)), "plan_questions")
        self.assertEqual(step(comments=(q, newer_answer), open_tqs=("TQ-1",)), "plan_questions")
        self.assertEqual(step(comments=(q, newer_answer)), "plan_redraft")
        self.assertEqual(step(comments=(newer_fix,)), "plan_redraft")
        self.assertEqual(step(comments=(spec_answer,)), "plan_review")
        self.assertEqual(step(comments=(q, old_answer)), "plan_review")
        self.assertEqual(step(plan=None, plan_time=None, blockers=("done",)), "plan_draft")
        self.assertEqual(step(plan=None, plan_time=None), "plan_draft")
        self.assertEqual(step(plan=None, plan_time=None, blockers=("done", "open1")), "plan_waiting")
        self.assertEqual(step(blockers=("open1",)), "plan_review")
        self.assertEqual(batch.waiting_on(view(blockers=("done", "open1", "open2")), closed), ["open1", "open2"])

    def test_spec_pr_and_plan_pr_steps(self):
        q = comment("[gin question] spec-1: q | a", "2026-01-02T00:00:00Z")
        spec_pr = comment("[gin batch] spec: pr https://github.com/org/app/pull/7", "2026-01-03T00:00:00Z")
        newer_pr = comment("[gin batch] spec: pr https://github.com/org/app/pull/9", "2026-01-05T00:00:00Z")
        plan_pr = comment("[gin batch] plan: pr https://github.com/org/app/pull/8", "2026-01-04T00:00:00Z")
        measured = comment("[gin batch] spec: evidence=1 assumed=0 asked=0 citations_rejected=0", "2026-01-06T00:00:00Z")
        spec = dict(spec="s", spec_time="2026-01-01T00:00:00Z")
        self.assertEqual(batch.spec_step(view(requirement_confirmed=True, comments=(spec_pr,), **spec)), "confirmed")
        self.assertEqual(batch.spec_step(view(comments=(q, spec_pr), **spec)), "spec_pr")
        self.assertEqual(batch.spec_step(view(comments=(plan_pr,), **spec)), "spec_review")
        self.assertEqual(batch.pr_url((newer_pr, spec_pr, measured, plan_pr), SPEC), "https://github.com/org/app/pull/9")
        self.assertEqual(batch.pr_url((spec_pr, plan_pr), PLAN), "https://github.com/org/app/pull/8")
        self.assertIsNone(batch.pr_url((measured,), SPEC))

        closed = {"done"}.__contains__
        plan = dict(requirement_confirmed=True, plan="p", plan_time="2026-01-01T00:00:00Z")
        plan_q = comment("[gin question] plan-1: q | a", "2026-01-02T00:00:00Z")
        self.assertEqual(batch.plan_step(view(orchestration_ready=True, comments=(plan_pr,), **plan), closed),
                         "orchestrated")
        self.assertEqual(batch.plan_step(view(plan_approved=True, comments=(plan_pr,), **plan), closed),
                         "orchestrate_pending")
        self.assertEqual(batch.plan_step(view(comments=(plan_q, plan_pr), open_tqs=("TQ-1",), **plan), closed),
                         "plan_pr")
        self.assertEqual(batch.plan_step(view(comments=(spec_pr,), **plan), closed), "plan_review")


class HoldTests(unittest.TestCase):
    def test_holds(self):
        self.assertEqual(batch.hold(view(labels=frozenset({DRAFTING})), SPEC),
                         ("held", "held by another run; gin batch close --abandon e1 if that run stopped"))
        self.assertEqual(batch.hold(view(labels=frozenset({TOO_LARGE})), SPEC), ("too_large", "/gin:discuss e1"))
        fail = "[gin batch] spec: failed boom"
        two = (comment(fail, "2026-01-01T00:00:00Z"), comment(fail, "2026-01-01T00:01:00Z"))
        self.assertEqual(batch.hold(view(comments=two), SPEC), ("failed_twice", "/gin:discuss e1"))
        self.assertEqual(batch.hold(view(comments=two), PLAN), None)
        mid = (two[0], comment("[gin batch] spec: evidence=1 assumed=0 asked=0 citations_rejected=0",
                               "2026-01-01T00:00:30Z"), two[1])
        self.assertIsNone(batch.hold(view(comments=mid), SPEC))
        self.assertIsNone(batch.hold(view(), SPEC))

    def test_plan_hold_names_plan_command(self):
        self.assertEqual(batch.hold(view(labels=frozenset({TOO_LARGE})), PLAN), ("too_large", "/gin:plan e1"))


class SuggestTests(unittest.TestCase):
    def test_suggest_filters_and_orders(self):
        epics = [
            view("c", container=True),
            view("blocked", blockers=("open1",)),
            view("ok-blocker", blockers=("conf",), priority=1),
            view("done", requirement_confirmed=True),
            view("closed", status="closed"),
            view("rest-p1", priority=1),
            view("rest-p0", priority=0),
            view("road", labels=frozenset({"roadmap"}), priority=3),
            view("mile", in_active_milestone=True, priority=4),
            view("mile-a", in_active_milestone=True, priority=4),
        ]
        settled = lambda dep: dep == "conf"  # noqa: E731
        got = [e.id for e in batch.suggest(epics, SPEC, settled)]
        self.assertEqual(got, ["mile", "mile-a", "road", "rest-p0", "ok-blocker", "rest-p1"])


    def test_suggest_plan_lists_waiting_as_unselectable(self):
        epics = [
            view("unconfirmed"),
            view("ready", requirement_confirmed=True, priority=3),
            view("waiting", requirement_confirmed=True, blockers=("done", "open1"), priority=1),
            view("reviewing", requirement_confirmed=True, plan="p", plan_time="2026-01-01T00:00:00Z", priority=2),
            view("orchestrated", requirement_confirmed=True, orchestration_ready=True),
            view("closed", requirement_confirmed=True, status="closed"),
            view("mile", requirement_confirmed=True, in_active_milestone=True, priority=4),
        ]
        closed = {"done"}.__contains__
        got = batch.suggest(epics, PLAN, closed)
        self.assertEqual([e.id for e in got], ["mile", "waiting", "reviewing", "ready"])
        self.assertEqual([(e.id, batch.plan_step(e, closed)) for e in got],
                         [("mile", "plan_draft"), ("waiting", "plan_waiting"), ("reviewing", "plan_review"),
                          ("ready", "plan_draft")])
        self.assertEqual(batch.waiting_on(got[1], closed), ["open1"])


class RefusalTests(unittest.TestCase):
    def test_refusals_name_the_other_command(self):
        self.assertEqual(batch.refusal(view(requirement_confirmed=True), SPEC),
                         "e1: spec confirmed; /gin:batch-plan e1")
        self.assertIsNone(batch.refusal(view(), SPEC))
        self.assertEqual(batch.refusal(view(), PLAN), "e1: spec not confirmed; /gin:batch-discuss e1")
        self.assertIsNone(batch.refusal(view(requirement_confirmed=True), PLAN))


    def test_refusal_of_unconfirmed_epic_for_plan(self):
        self.assertEqual(batch.refusal(view("e7"), PLAN), "e7: spec not confirmed; /gin:batch-discuss e7")
        self.assertIsNone(batch.refusal(view("e7", requirement_confirmed=True, orchestration_ready=True), PLAN))


class TopicTests(unittest.TestCase):
    def test_derive_topic_truncates_and_suffixes(self):
        title = "Milestone specs drafted in one run!"
        self.assertEqual(batch.derive_topic(title, lambda t: False), "milestone-specs-drafted-in-one")
        taken = {"milestone-specs-drafted-in-one"}
        self.assertEqual(batch.derive_topic(title, taken.__contains__), "milestone-specs-drafted-in-one-2")


class MeasurementTests(unittest.TestCase):
    def test_measurement_comment(self):
        counts = {"evidence": 3, "assumed": 2, "asked": 1, "citations_rejected": 0}
        self.assertEqual(batch.measurement_comment(SPEC, counts),
                         "[gin batch] spec: evidence=3 assumed=2 asked=1 citations_rejected=0")

    def test_report_sums_per_epic_stage_and_total(self):
        m = batch.measurement_comment
        by_epic = {
            "a": [comment(m(SPEC, {"evidence": 2, "assumed": 1, "asked": 1, "citations_rejected": 0}), "t1"),
                  comment("[gin batch] spec review: corrected=1 answers_changed=2", "t2"),
                  comment(m(PLAN, {"evidence": 4, "assumed": 0, "asked": 0, "citations_rejected": 1}), "t3")],
            "b": [comment(m(SPEC, {"evidence": 1, "assumed": 1, "asked": 0, "citations_rejected": 0}), "t1"),
                  comment("unrelated", "t2")],
        }
        rep = batch.report(by_epic)
        self.assertEqual(rep["epics"]["a"]["spec"]["evidence"], 2)
        self.assertEqual(rep["epics"]["a"]["spec"]["corrected"], 1)
        self.assertEqual(rep["epics"]["a"]["spec"]["runs"], 2)
        self.assertEqual(rep["epics"]["a"]["plan"]["citations_rejected"], 1)
        self.assertEqual(rep["epics"]["b"]["spec"]["evidence"], 1)
        self.assertEqual(rep["stages"]["spec"]["evidence"], 3)
        self.assertEqual(rep["stages"]["spec"]["answers_changed"], 2)
        self.assertEqual(rep["stages"]["plan"]["evidence"], 4)
        self.assertEqual(rep["total"]["evidence"], 7)
        self.assertEqual(rep["total"]["assumed"], 2)
        self.assertEqual(rep["total"]["runs"], 4)


class RendererTests(unittest.TestCase):
    def test_question_list_groups_by_epic_and_marks_recommended(self):
        q = batch.parse_question
        text = batch.question_list([
            ("e1", q("[gin question] spec-1: Which store? | sqlite | files")),
            ("e2", q("[gin question] spec-3: Name it? (citation rejected) | a | b | c")),
            ("e1", q("[gin question] spec-2: Retry?  | yes | no"))])
        self.assertEqual(text, "e1\ne1-1: Which store?\n  1. sqlite (recommended)\n  2. files\n"
                               "e1-2: Retry?\n  1. yes (recommended)\n  2. no\n\n"
                               "e2\ne2-3: Name it? (citation rejected)\n  1. a (recommended)\n  2. b\n  3. c")
        self.assertEqual(batch.question_list([]), "")

    def test_review_table_columns(self):
        table = batch.review_table([
            {"epic": "e1", "step": "spec_review", "file": ".planning/specs/x-design.md", "summary": "A | B",
             "assumptions": 2, "citations": 5},
            {"epic": "e2", "step": "spec_review", "file": None, "summary": "", "assumptions": None,
             "citations": None}])
        self.assertEqual(table.splitlines(), [
            "| Epic | Step | File | Summary | Assumptions | Citations |", "|---|---|---|---|---|---|",
            "| e1 | spec_review | .planning/specs/x-design.md | A / B | 2 | 5 |",
            "| e2 | spec_review | - | - | - | - |"])

    def test_question_list_names_technical_questions(self):
        text = batch.question_list([("e1", batch.Question("TQ", 2, "Which lock?", ())),
                                    ("e1", batch.Question("plan", 1, "Order?", ("a", "b")))])
        self.assertEqual(text, "e1\ne1-TQ2: Which lock?\ne1-1: Order?\n  1. a (recommended)\n  2. b")

    def test_plan_review_table_adds_approvals_and_reads_plan_notes(self):
        plan = ("# Plan: X\n\n## Notes\n- Approval needed: skip worktrees\n- Approval needed: made up\n"
                "- Approval needed: change of execution strategy\n- Approval needed: skip worktrees\n\n"
                "## Other\n- Approval needed: production-impacting parallel work\n")
        self.assertEqual(batch.approvals(plan), ["skip worktrees", "change of execution strategy"])
        table = batch.review_table([
            {"epic": "e1", "step": "plan_review", "file": "p.md", "summary": "S", "assumptions": 1, "citations": 2,
             "approvals": batch.approvals(plan)},
            {"epic": "e2", "step": "plan_review", "file": "q.md", "summary": "", "assumptions": None,
             "citations": None, "approvals": []}], PLAN)
        self.assertEqual(table.splitlines(), [
            "| Epic | Step | File | Summary | Assumptions | Citations | Approvals |", "|---|---|---|---|---|---|---|",
            "| e1 | plan_review | p.md | S | 1 | 2 | skip worktrees, change of execution strategy |",
            "| e2 | plan_review | q.md | - | - | - | - |"])

    def test_latest_measurement_ignores_review_and_other_stage(self):
        m = batch.measurement_comment
        comments = [comment(m(SPEC, {"evidence": 1, "assumed": 0, "asked": 0, "citations_rejected": 0}),
                            "2026-01-01T00:00:00Z"),
                    comment(m(SPEC, {"evidence": 3, "assumed": 2, "asked": 1, "citations_rejected": 1}),
                            "2026-01-02T00:00:00Z"),
                    comment("[gin batch] spec review: corrected=1 answers_changed=0", "2026-01-03T00:00:00Z"),
                    comment(m(PLAN, {"evidence": 9, "assumed": 9, "asked": 9, "citations_rejected": 9}),
                            "2026-01-04T00:00:00Z")]
        self.assertEqual(batch.latest_measurement(comments, SPEC),
                         {"evidence": 3, "assumed": 2, "asked": 1, "citations_rejected": 1})
        self.assertIsNone(batch.latest_measurement([], SPEC))


if __name__ == "__main__":
    unittest.main()
