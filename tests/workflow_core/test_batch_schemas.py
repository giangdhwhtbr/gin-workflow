"""The schemas of the batch-draft workflow."""

from __future__ import annotations

import unittest

from workflow_core import batch_schemas as bs


def question(**changes):
    value = {"id": "q1", "text": "Which store?", "class": "evidence", "answer": "sqlite", "citation": "a.py:3",
             "options": ["sqlite", "files"], "tq": None}
    value.update(changes)
    return value


def draft(**changes):
    value = {"status": "done", "epic": "e-1", "file": ".planning/specs/s.md", "commits": ["abc1234"],
             "points": "Points: 5", "check": {"command": "gin spec check s.md", "passed": True},
             "questions": [question()], "cause": None}
    value.update(changes)
    return value


class SchemaTests(unittest.TestCase):
    def test_valid_draft_passes(self):
        bs.validate_draft(draft())
        bs.validate_draft(draft(status="failed", file=None, points=None, questions=[], cause="no code"))

    def test_draft_with_one_option_fails(self):
        with self.assertRaisesRegex(ValueError, "options"):
            bs.validate_draft(draft(questions=[question(options=["sqlite"])]))

    def test_check_rejects_free_text_field(self):
        bs.validate_check({"epic": "e-1", "verdicts": [{"id": "q1", "supported": True}]})
        with self.assertRaises(ValueError):
            bs.validate_check({"epic": "e-1", "verdicts": [{"id": "q1", "supported": True, "why": "x"}]})
        with self.assertRaises(ValueError):
            bs.validate_check({"epic": "e-1", "verdicts": [], "notes": "x"})

    def test_summary_requires_pending(self):
        epic = {"epic": "e-1", "state": "drafted", "cause": None, "file": "s.md", "commits": [], "points": None,
                "questions": [{**question(), "rejected": False}]}
        bs.validate_summary({"stage": "spec", "epics": [epic], "pending": ["e-2"]})
        with self.assertRaisesRegex(ValueError, "pending"):
            bs.validate_summary({"stage": "spec", "epics": [epic]})


if __name__ == "__main__":
    unittest.main()
