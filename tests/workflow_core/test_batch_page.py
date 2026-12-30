"""`gin batch page` and `gin batch answers`: the answers page rendered from the close JSON, and the page's answers
read back as the reply lines of the question list."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest

from workflow_core.cli import main as cli_main

CLOSE = {
    "stage": "plan", "view": "questions", "review": [], "failed": [], "too_large": [],
    "questions": [
        {"epic": "gin-a", "key": "plan-1", "text": "Which store?", "options": ["Beads, the default", "a file"],
         "rejected": False},
        {"epic": "gin-a", "key": "plan-2", "text": "Keep <b>the</b> lock? (citation rejected)",
         "options": ["yes", "no"], "rejected": True},
        {"epic": "gin-b", "key": "TQ-3", "text": "Which hash?", "options": [], "rejected": False},
    ],
}


def shown(ident: str, text: str, klass: str = "asked", answer=None, citation=None, tq=None, rejected=False) -> dict:
    return {"id": ident, "text": text, "class": klass, "answer": answer, "citation": citation,
            "options": ["alpha", "beta"], "tq": tq, "rejected": rejected}


SUMMARY = {"stage": "plan", "pending": [], "epics": [
    {"epic": "gin-a", "state": "drafted", "cause": None, "file": "p.md", "commits": ["abc"], "points": None,
     "questions": [shown("q1", "Store is Beads", "evidence", "Beads", "a.py:1"),
                   shown("q2", "Which store?", answer="Beads, the default", citation="docs/state.md:3"),
                   shown("q3", "Lock timeout", "assumed", "60 s", "locking.py:9"),
                   shown("q4", "Keep the lock?", answer="yes", citation="batch_cli.py:380", rejected=True),
                   shown("q5", "Retry count", "assumed")]},
    {"epic": "gin-b", "state": "drafted", "cause": None, "file": "p.md", "commits": ["def"], "points": None,
     "questions": [shown("q1", "Which hash?", answer="sha256", citation="hash.py:2", tq="TQ-3"),
                   shown("q2", "Old point", answer="x", citation="y", tq="TQ-1")]}]}


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(["batch", *argv])
    return code, out.getvalue(), err.getvalue()


class PageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.close = self.write("close.json", CLOSE)
        self.out = self.tmp / "page" / "answers.html"

    def write(self, name: str, value) -> Path:
        path = self.tmp / name
        path.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")
        return path

    def render(self, *extra: str) -> str:
        code, out, err = run("page", "--close", str(self.close), "--out", str(self.out), *extra)
        self.assertEqual(code, 0, err)
        self.assertIn(str(self.out), out)
        return self.out.read_text(encoding="utf-8")

    def test_sticky_block_stays_within_the_viewport_and_chips_scroll_sideways(self):
        html = self.render()
        self.assertRegex(html, r"\.sticky \{[^}]*max-height: 40vh; overflow-y: auto")
        self.assertRegex(html, r"nav, #strip \{[^}]*flex-wrap: nowrap; overflow-x: auto")
        self.assertRegex(html, r"nav, #strip \{[^}]*padding: 5px")
        self.assertRegex(html, r"nav a, #strip a \{[^}]*flex: none; white-space: nowrap")
        self.assertRegex(html, r"nav a, #strip a \{[^}]*min-height: 44px")

    def test_every_question_with_its_options_and_the_recommendation_checked(self):
        html = self.render()
        for ident in ("gin-a-1", "gin-a-2", "gin-b-TQ3"):
            self.assertIn(f'data-id="{ident}"', html)
        self.assertIn("Which store?", html)
        self.assertIn("Beads, the default", html)
        self.assertRegex(html, r'<input type="radio" name="gin-a-1" value="0" checked disabled>')
        self.assertRegex(html, r'<input type="radio" name="gin-a-1" value="1" disabled>')
        self.assertNotRegex(html, r'name="gin-b-TQ3" value="0"')
        self.assertIn('id="epic-gin-a"', html)
        self.assertIn('id="epic-gin-b"', html)

    def test_rejected_question_is_marked_and_values_are_escaped(self):
        html = self.render()
        card = re.search(r'<article class="card rejected"[^>]*data-id="gin-a-2".*?</article>', html, re.DOTALL)
        self.assertIsNotNone(card)
        self.assertIn("Keep &lt;b&gt;the&lt;/b&gt; lock?", card.group(0))
        self.assertNotIn("(citation rejected)", card.group(0))
        self.assertNotIn("<b>the</b>", html)

    def test_translations_are_embedded_escaped(self):
        translations = self.write("vi.json", {"questions": {
            "gin-a-1": {"text": "Kho nào? </script><b>", "options": ["Beads, mặc định", "một tệp"]},
            "gin-b-TQ3": {"text": "Hàm băm nào?"}}})
        html = self.render("--translations", str(translations))
        data = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', html, re.DOTALL).group(1)
        self.assertNotIn("<", data)
        self.assertIn("\\u003c/script>", data)
        parsed = json.loads(data)["translations"]
        self.assertEqual(parsed["q/gin-a-1/text"], "Kho nào? </script><b>")
        self.assertEqual([parsed["q/gin-a-1/option/0"], parsed["q/gin-a-1/option/1"]], ["Beads, mặc định", "một tệp"])
        self.assertEqual(parsed["q/gin-b-TQ3/text"], "Hàm băm nào?")
        for key in parsed:
            self.assertIn(f'data-tr="{key}"', html)
        self.assertIn('id="language"', html)

    def summary_page(self, *extra: str) -> str:
        return self.render("--summary", str(self.write("summary.json", SUMMARY)), *extra)

    def test_summary_shows_the_drafter_answers_and_the_assumed_items(self):
        html = self.summary_page()
        cards = {ident: re.search(rf'<article [^>]*data-id="{ident}".*?</article>', html, re.DOTALL).group(0)
                 for ident in ("gin-a-1", "gin-a-2", "gin-b-TQ3")}
        # The asked questions without tq map in order onto plan-1 and plan-2; the evidence one is not asked.
        self.assertIn("Beads, the default", cards["gin-a-1"])
        self.assertIn("<code>docs/state.md:3</code>", cards["gin-a-1"])
        self.assertIn("<code>batch_cli.py:380</code>", cards["gin-a-2"])
        self.assertNotIn("a.py:1", html)
        # A tq question maps onto its TQ-<n> card; a TQ without a card is left out.
        self.assertIn("sha256", cards["gin-b-TQ3"])
        self.assertIn("<code>hash.py:2</code>", cards["gin-b-TQ3"])
        self.assertNotIn("Old point", html)
        assumed = re.search(r'<section id="epic-gin-a">.*?<details class="assumed">(.*?)</details>', html,
                            re.DOTALL).group(1)
        self.assertIn("(2)", assumed)
        for needle in ("Lock timeout", "60 s", "<code>locking.py:9</code>", "Retry count"):
            self.assertIn(needle, assumed)
        self.assertNotIn('class="assumed"', html.split('<section id="epic-gin-b">')[1])

    def test_translations_of_the_drafter_notes(self):
        translations = self.write("vi.json", {
            "questions": {"gin-a-1": {"answer": "Beads, <mặc định>"}, "gin-b-TQ3": {"answer": "sha256 như cũ"}},
            "assumed": {"gin-a": [{"text": "Thời gian chờ khóa", "answer": "60 giây"}, {"text": "Số lần thử"}]}})
        html = self.summary_page("--translations", str(translations))
        data = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', html, re.DOTALL).group(1)
        self.assertNotIn("<", data)
        parsed = json.loads(data)["translations"]
        self.assertEqual(parsed["q/gin-a-1/answer"], "Beads, <mặc định>")
        self.assertEqual(parsed["a/gin-a/0/answer"], "60 giây")
        self.assertEqual(parsed["a/gin-a/1/text"], "Số lần thử")
        for key in parsed:
            self.assertIn(f'data-tr="{key}"', html)

    def test_invalid_summary_or_note_translation_exits_2(self):
        wrong_count = json.loads(json.dumps(SUMMARY))
        wrong_count["epics"][0]["questions"].append(shown("q6", "Extra"))
        cases = {"schema": {"stage": "plan"}, "stage": {**SUMMARY, "stage": "spec"}, "count": wrong_count}
        for name, value in cases.items():
            with self.subTest(case=name):
                code, _, err = run("page", "--close", str(self.close), "--summary", str(self.write("s.json", value)),
                                   "--out", str(self.out))
                self.assertEqual(code, 2, err)
                self.assertIn("error:", err)
        summary = self.write("summary.json", SUMMARY)
        for name, value in {"answer not shown": {"questions": {"gin-a-2": {}, "gin-b-TQ3": {}},
                                                 "assumed": {"gin-a": [{"answer": "x"}, {"answer": "y"}]}},
                            "assumed count": {"questions": {}, "assumed": {"gin-a": [{"text": "x"}]}},
                            "assumed of unknown epic": {"questions": {}, "assumed": {"gin-b": []}}}.items():
            with self.subTest(case=name):
                code, _, err = run("page", "--close", str(self.close), "--summary", str(summary), "--translations",
                                   str(self.write("t.json", value)), "--out", str(self.out))
                self.assertEqual(code, 2, err)
        code, _, err = run("page", "--close", str(self.close), "--translations",
                           str(self.write("t.json", {"questions": {"gin-a-1": {"answer": "x"}}})), "--out", str(self.out))
        self.assertEqual(code, 2, err)
        self.assertFalse(self.out.exists())

    def test_without_translations_the_page_has_no_switch(self):
        html = self.render()
        data = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', html, re.DOTALL).group(1)
        self.assertIsNone(json.loads(data)["translations"])
        self.assertNotIn('id="language"', html)

    def test_invalid_inputs_exit_2(self):
        cases = {
            "unknown question": {"questions": {"gin-z-1": {"text": "x"}}},
            "option count": {"questions": {"gin-a-1": {"options": ["only one"]}}},
            "not text": {"questions": {"gin-a-1": {"text": 3}}},
        }
        for name, value in cases.items():
            with self.subTest(case=name):
                path = self.write("bad.json", value)
                code, _, err = run("page", "--close", str(self.close), "--translations", str(path),
                                   "--out", str(self.out))
                self.assertEqual(code, 2, err)
                self.assertIn("error:", err)
        for name, value in {"no questions": {**CLOSE, "questions": []}, "not json": "{",
                            "bad key": {**CLOSE, "questions": [{**CLOSE["questions"][0], "key": "x"}]}}.items():
            with self.subTest(case=name):
                code, _, err = run("page", "--close", str(self.write("c.json", value)), "--out", str(self.out))
                self.assertEqual(code, 2, err)
        self.assertFalse(self.out.exists())


class AnswersTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.close = self.tmp / "close.json"
        self.close.write_text(json.dumps(CLOSE), encoding="utf-8")

    def answers(self, db) -> tuple[int, str, str]:
        path = self.tmp / "db.json"
        path.write_text(json.dumps(db), encoding="utf-8")
        return run("answers", "--close", str(self.close), "--db", str(path))

    def test_full_option_text_by_index_and_free_text(self):
        code, out, err = self.answers({
            "answers": [{"id": "gin-b-TQ3", "data": {"choice": -1, "text": "sha256,\n  as today", "at": "t"}},
                        {"id": "gin-a-1", "data": {"choice": 0, "text": "", "at": "t"}},
                        {"id": "gin-a-2", "data": {"choice": 1, "text": "", "at": "t"}}],
            "asks": [{"id": "gin-a-1", "data": {"text": "could it affect gin:ship?", "at": "t"}}],
            "meta": [{"id": "status", "data": {"done": True}}]})
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["gin-a-1: Beads, the default", "gin-a-2: no", "gin-b-TQ3: sha256, as today"])
        self.assertNotIn("gin:ship", out)

    def test_an_empty_answers_list_is_valid(self):
        self.assertEqual(self.answers({"answers": []})[:2], (0, ""))

    def test_empty_free_text_is_left_out(self):
        code, out, err = self.answers({"answers": [{"id": "gin-a-1", "data": {"choice": -1, "text": "  "}}]})
        self.assertEqual((code, out), (0, ""), err)

    def test_validation_errors_exit_2(self):
        cases = {
            "unknown id": {"answers": [{"id": "gin-z-1", "data": {"choice": 0}}]},
            "index out of range": {"answers": [{"id": "gin-a-1", "data": {"choice": 2}}]},
            "option of a question without options": {"answers": [{"id": "gin-b-TQ3", "data": {"choice": 0}}]},
            "choice not a number": {"answers": [{"id": "gin-a-1", "data": {"choice": "1"}}]},
            "duplicate id": {"answers": [{"id": "gin-a-1", "data": {"choice": 0}},
                                         {"id": "gin-a-1", "data": {"choice": 1}}]},
            "no answers list": {"answers": {"gin-a-1": 0}},
            "no answers key": {"asks": []},
        }
        for name, db in cases.items():
            with self.subTest(case=name):
                code, out, err = self.answers(db)
                self.assertEqual(code, 2, err)
                self.assertEqual(out, "")
                self.assertIn("error:", err)


class SkillTextTests(unittest.TestCase):
    SRC = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src"

    def test_both_skills_name_the_shared_page_procedure_on_demand(self):
        from workflow_core.budget import stage_chain
        page = (self.SRC / "skills/batch-discuss/answers-page.md").resolve()
        for stage in ("batch-discuss", "batch-plan"):
            with self.subTest(stage=stage):
                text = (self.SRC / "skills" / stage / "SKILL.md").read_text(encoding="utf-8")
                line = next(line for line in text.splitlines() if "`answers-page.md`" in line)
                self.assertIn("claude-artifacts", line)
                self.assertIn("leaves out takes its recommended option", line)
                self.assertNotIn("](answers-page.md)", text)
                self.assertNotIn(page, stage_chain(self.SRC, stage))
        self.assertLessEqual(len(page.read_text(encoding="utf-8")), 3_000)

    def test_page_procedure_keeps_asks_apart_and_reads_back(self):
        text = (self.SRC / "skills/batch-discuss/answers-page.md").read_text(encoding="utf-8")
        for needle in ("gin batch page --close", "--translations", "gin batch answers --close", "`asks`",
                       "write no `[gin answer]`", "declare_capabilities", "review table stays in the chat",
                       "--summary <results_file>", "On exit 1 or 2", "nextCursor"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
