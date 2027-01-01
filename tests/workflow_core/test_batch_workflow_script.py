"""The batch-draft workflow script: static checks, and its behaviour under node with stubbed agents."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_workflow_script import NODE, RUNNER, literal  # noqa: E402
from workflow_core import batch_schemas as bs  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins/gin-workflow/src/workflows/batch-draft.js"
META_PREFIX = "export const meta = "


def source() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def entry(epic, **changes):
    value = {"epic": epic, "worktree": f"/w/{epic}", "input_file": f"/r/.agent-workflow/runtime/batch/{epic}.spec.json",
             "drafter": {"model": "sonnet", "effort": "medium"},
             "checker": {"model": "haiku", "effort": "low"}}
    value.update(changes)
    return value


def question(qid="q1", cls="evidence", **changes):
    value = {"id": qid, "text": f"Question {qid}?", "class": cls, "answer": "a", "citation": "a.py:3",
             "options": ["a", "b"], "tq": None}
    value.update(changes)
    return value


def draft(epic, questions=(), **changes):
    value = {"status": "done", "epic": epic, "file": f"specs/{epic}.md", "commits": ["abc1234"],
             "points": "Points: 3", "check": {"command": "gin spec check", "passed": True},
             "questions": list(questions), "cause": None}
    value.update(changes)
    return value


def check(epic, **supported):
    return {"epic": epic, "verdicts": [{"id": qid, "supported": ok} for qid, ok in supported.items()]}


def run(draft_entries, responses, *, pending=(), stage="spec"):
    return run_raw({"stage": stage, "draft": draft_entries, "pending": list(pending)}, responses)


def run_raw(args, responses):
    with tempfile.TemporaryDirectory() as tmp:
        runner = Path(tmp) / "runner.cjs"
        runner.write_text(RUNNER, encoding="utf-8")
        done = subprocess.run([NODE, str(runner)], input=json.dumps(
            {"script": str(SCRIPT), "args": json.dumps(args), "responses": responses}),
            text=True, capture_output=True, check=False, timeout=60)
    if done.returncode:
        raise AssertionError(done.stderr)
    return json.loads(done.stdout)


def by_epic(out, epic):
    return next(item for item in out["result"]["epics"] if item["epic"] == epic)


class StaticTests(unittest.TestCase):
    def test_meta_is_a_json_literal(self):
        self.assertTrue(source().startswith(META_PREFIX))
        meta = literal(source(), META_PREFIX)
        self.assertEqual("batch-draft", meta["name"])
        self.assertEqual(["Draft", "Check"], [phase["title"] for phase in meta["phases"]])

    def test_phase_titles_match_meta(self):
        titles = {phase["title"] for phase in literal(source(), META_PREFIX)["phases"]}
        used = set()
        for expression in re.findall(r"\bphase: ([^,}\n]+)", source()):
            used.update(re.findall(r"'([^']*)'", expression))
        self.assertEqual(titles, used)

    def test_schemas_equal_the_python_schemas(self):
        text = source()
        for name, schema in (("DRAFT_SCHEMA", bs.DRAFT_RESULT), ("CHECK_SCHEMA", bs.CHECK_RESULT)):
            with self.subTest(name=name):
                line = next(line for line in text.splitlines() if line.startswith(f"const {name} = "))
                self.assertEqual(json.loads(json.dumps(schema)), json.loads(line[len(f"const {name} = "):]))


@unittest.skipUnless(NODE, "node is not installed")
class BehaviourTests(unittest.TestCase):
    def assert_valid(self, out):
        bs.validate_summary(out["result"])
        self.assertEqual([], out["missing"])

    def test_drafted_epic_with_supported_citation(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1", [question()])], "e-1 check": [check("e-1", q1=True)]})
        self.assert_valid(out)
        item = by_epic(out, "e-1")
        self.assertEqual(("drafted", None, "specs/e-1.md"), (item["state"], item["cause"], item["file"]))
        self.assertEqual(("evidence", False), (item["questions"][0]["class"], item["questions"][0]["rejected"]))
        self.assertEqual("spec", out["result"]["stage"])
        drafter, checker = out["calls"]
        self.assertEqual("Read the JSON file /r/.agent-workflow/runtime/batch/e-1.spec.json. Follow its "
                         "`rules.drafter` with its `input` as the input.", drafter["prompt"])
        self.assertEqual(("sonnet", "medium"), (drafter["opts"]["model"], drafter["opts"]["effort"]))
        self.assertTrue(checker["prompt"].startswith("Read the JSON file /r/.agent-workflow/runtime/batch/e-1.spec.json"
                                                     " and follow its `rules.checker`.\n\nInput:\n"))
        self.assertEqual({"epic": "e-1", "worktree": "/w/e-1", "questions": [question()]},
                         json.loads(checker["prompt"].split("Input:\n", 1)[1]))
        self.assertEqual("haiku", checker["opts"]["model"])

    def test_rejected_citation_moves_to_asked(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1", [question()])], "e-1 check": [check("e-1", q1=False)]})
        self.assert_valid(out)
        shown = by_epic(out, "e-1")["questions"][0]
        self.assertEqual(("asked", True), (shown["class"], shown["rejected"]))

    def test_missing_verdict_moves_to_asked(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1", [question("q1"), question("q2")])],
                                   "e-1 check": [check("e-1", q1=True)]})
        self.assert_valid(out)
        shown = {q["id"]: q for q in by_epic(out, "e-1")["questions"]}
        self.assertEqual(("evidence", False), (shown["q1"]["class"], shown["q1"]["rejected"]))
        self.assertEqual(("asked", True), (shown["q2"]["class"], shown["q2"]["rejected"]))

    def test_failed_drafter_does_not_stop_the_other_epic(self):
        out = run([entry("e-1"), entry("e-2")],
                  {"e-1 draft": [{"__throw": "boom"}], "e-2 draft": [draft("e-2", [question()])],
                   "e-2 check": [check("e-2", q1=True)]})
        self.assert_valid(out)
        self.assertEqual("failed", by_epic(out, "e-1")["state"])
        self.assertIn("boom", by_epic(out, "e-1")["cause"])
        self.assertEqual("drafted", by_epic(out, "e-2")["state"])
        self.assertEqual(["e-1", "e-2"], [item["epic"] for item in out["result"]["epics"]])
        self.assertEqual([2], out["parallels"])

    def test_stopped_and_mismatched_drafts_fail(self):
        out = run([entry("e-1"), entry("e-2"), entry("e-3")],
                  {"e-1 draft": [None], "e-2 draft": [draft("other")],
                   "e-3 draft": [draft("e-3", status="failed", cause="no code")]})
        self.assert_valid(out)
        self.assertEqual("agent stopped", by_epic(out, "e-1")["cause"])
        self.assertEqual("result names other", by_epic(out, "e-2")["cause"])
        self.assertEqual("no code", by_epic(out, "e-3")["cause"])

    def test_failed_check_command_fails_the_epic(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1", check={"command": "gin spec check s.md",
                                                                      "passed": False})]})
        self.assert_valid(out)
        self.assertEqual(("failed", "check failed: gin spec check s.md"),
                         (by_epic(out, "e-1")["state"], by_epic(out, "e-1")["cause"]))
        self.assertEqual(1, len(out["calls"]))

    def test_checker_failure_fails_the_epic(self):
        for answer in ({"__throw": "bad"}, None):
            with self.subTest(answer=answer):
                out = run([entry("e-1")], {"e-1 draft": [draft("e-1", [question()])], "e-1 check": [answer]})
                self.assert_valid(out)
                item = by_epic(out, "e-1")
                self.assertEqual("failed", item["state"])
                self.assertTrue(item["cause"].startswith("checker: "))

    def test_no_checker_without_evidence_questions(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1", [question(cls="assumed"),
                                                                question("q2", cls="asked")])]})
        self.assert_valid(out)
        self.assertEqual(1, len(out["calls"]))
        self.assertEqual([False, False], [q["rejected"] for q in by_epic(out, "e-1")["questions"]])

    def test_null_route_omits_model_and_effort(self):
        out = run([entry("e-1", drafter={"model": None, "effort": None})], {"e-1 draft": [draft("e-1")]})
        self.assertNotIn("model", out["calls"][0]["opts"])
        self.assertNotIn("effort", out["calls"][0]["opts"])

    def test_pending_ids_pass_through(self):
        out = run([entry("e-1")], {"e-1 draft": [draft("e-1")]}, pending=["e-8", "e-9"], stage="plan")
        self.assert_valid(out)
        self.assertEqual(["e-8", "e-9"], out["result"]["pending"])
        self.assertEqual("plan", out["result"]["stage"])

    def test_bad_input_throws(self):
        whole = {"stage": "spec", "draft": [{"epic": "e-1", "worktree": "/w/e-1"}], "pending": [{"epic": "e-2"}],
                 "rules": {"drafter": "x", "checker": "y"}}  # the whole prepare JSON, not its args
        for args in (whole, {"stage": "spec", "draft": {}, "pending": []},
                     {"stage": "spec", "draft": [entry("e-1")], "pending": [{"epic": "e-2"}]},
                     {"stage": "spec", "draft": [entry("e-1", input_file=None)], "pending": []},
                     {"draft": [], "pending": []}, None):
            with self.subTest(args=args):
                with self.assertRaisesRegex(AssertionError, "batch-draft needs the args of gin batch prepare"):
                    run_raw(args, {})


if __name__ == "__main__":
    unittest.main()
