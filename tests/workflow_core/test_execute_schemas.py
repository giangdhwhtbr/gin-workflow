"""Schemas of the execute workflow results."""

from __future__ import annotations

import copy
import json
import unittest
from unittest import mock

from workflow_core import execute_schemas as es

SHA = "bbba2fd"


def developer(**changes):
    value = {"status": "done", "task_id": "t.1", "summary": "ok", "base": SHA, "changed_files": ["a.py"],
             "commits": [SHA], "tests": [{"command": "pytest", "status": "passed"}],
             "evidence": [{"command": "pytest", "output": "1 passed"}], "question": None, "blockers": [],
             "self_check": "skipped"}
    value.update(changes)
    return value


def reviewer(**changes):
    value = {"task_id": "t.1", "spec": "approved", "code": "approved", "findings": [], "notes": [],
             "recorded": True, "head": SHA}
    value.update(changes)
    return value


def track(state="approved"):
    return {"id": "t.1", "state": state, "commits": [SHA], "tests": [{"command": "pytest", "status": "passed"}],
            "review": {"mode": "independent", "spec": "approved", "code": "approved", "cycles": 1, "actor": "r1"},
            "question": None, "blocker": None, "cause": None, "open_findings": [], "learn": []}


class DeveloperResultTests(unittest.TestCase):
    def test_developer_result_accepts_each_status(self):
        for status in ("done", "needs_clarification", "failed", "blocked"):
            with self.subTest(status=status):
                es.validate_developer(developer(status=status))

    def test_developer_result_rejects_completed_and_cancelled(self):
        for status in ("completed", "cancelled"):
            with self.subTest(status=status), self.assertRaises(ValueError):
                es.validate_developer(developer(status=status))

    def test_developer_result_rejects_a_missing_question_key(self):
        value = developer()
        del value["question"]
        with self.assertRaisesRegex(ValueError, "question"):
            es.validate_developer(value)

    def test_developer_result_rejects_an_extra_key(self):
        with self.assertRaises(ValueError):
            es.validate_developer(developer(model="opus"))

    def test_developer_result_rejects_a_commit_that_is_no_sha(self):
        with self.assertRaises(ValueError):
            es.validate_developer(developer(commits=["not-a-sha"]))


class DeveloperLimitTests(unittest.TestCase):
    """maxLength holds with jsonschema and on the schema_check fallback (jsonschema forced off)."""

    def _modes(self):
        yield "jsonschema", mock.patch.dict("sys.modules")
        yield "fallback", mock.patch.dict("sys.modules", {"jsonschema": None})

    def test_summary_and_evidence_output_limits_are_enforced(self):
        cases = (("summary", lambda n: developer(summary="x" * n), 600),
                 ("output", lambda n: developer(evidence=[{"command": "c", "output": "x" * n}]), 400))
        for mode, patch in self._modes():
            if mode == "jsonschema":
                try:
                    import jsonschema  # noqa: F401
                except ImportError:
                    continue
            for name, build, limit in cases:
                with self.subTest(mode=mode, field=name), patch:
                    es.validate_developer(build(limit))
                    with self.assertRaisesRegex(ValueError, "too long"):
                        es.validate_developer(build(limit + 1))


class ReviewerResultTests(unittest.TestCase):
    def test_reviewer_result_accepts_two_approved(self):
        es.validate_reviewer(reviewer())

    def test_reviewer_result_rejects_changes_requested_with_a_space(self):
        with self.assertRaises(ValueError):
            es.validate_reviewer(reviewer(spec="changes requested"))

    def test_reviewer_result_rejects_a_minor_finding(self):
        finding = {"id": "f1", "severity": "MINOR", "summary": "s", "location": "a.py:1", "fix": "x"}
        with self.assertRaises(ValueError):
            es.validate_reviewer(reviewer(code="changes_requested", findings=[finding]))


class SummaryTests(unittest.TestCase):
    def test_summary_accepts_each_end_state(self):
        for state in es.STATES:
            with self.subTest(state=state):
                es.validate_summary({"workflow_id": "w", "epic": "e", "tracks": [track(state)]})

    def test_summary_rejects_an_unknown_state(self):
        with self.assertRaises(ValueError):
            es.validate_summary({"workflow_id": "w", "epic": "e", "tracks": [track("completed")]})


class ValidatorTests(unittest.TestCase):
    def test_validators_name_the_failing_path(self):
        value = developer()
        value["tests"] = [{"command": "pytest", "status": "green"}]
        with self.assertRaisesRegex(ValueError, r"tests\.0\.status"):
            es.validate_developer(value)
        with self.assertRaisesRegex(ValueError, r"tracks\.0\.state"):
            es.validate_summary({"workflow_id": "w", "epic": "e", "tracks": [track("x")]})

    def test_schemas_are_json_serialisable(self):
        for schema in (es.DEVELOPER_RESULT, es.REVIEWER_RESULT, es.SUMMARY):
            with self.subTest(schema=schema["required"][0]):
                self.assertEqual(json.loads(json.dumps(schema)), schema)
                copy.deepcopy(schema)


if __name__ == "__main__":
    unittest.main()
