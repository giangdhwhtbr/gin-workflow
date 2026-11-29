"""Epic comments (workflow epic-comments): the skill text, and the `[gin ship]` comments of `gin ship merge`."""

from __future__ import annotations

from pathlib import Path
import unittest

from tests.workflow_core.test_ship_cli import EPIC, BeadsCloseOutCase, git

SRC = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src"


def skill(name: str) -> str:
    return (SRC / f"skills/{name}/SKILL.md").read_text(encoding="utf-8")


def line_with(text: str, needle: str) -> str:
    return next(line for line in text.splitlines() if needle in line)


class TestDiscussReadsComments(unittest.TestCase):
    def test_roadmap_epic_reads_comments_in_time_order(self):
        line = line_with(skill("discuss"), "**Roadmap epic:**")
        for needle in (
            "`gin task comments <id> --json`",
            "`created_at` order",
            "confirm or correct",
            "`project.max_questions`",
            "which comments to keep",
            "markdown task backend",
        ):
            self.assertIn(needle, line)

    def test_spec_records_comments_considered(self):
        line = line_with(skill("discuss"), "**Write the spec**")
        self.assertIn("Comments considered: <count>, latest <created_at", line)


class TestPlanReadsNewerComments(unittest.TestCase):
    def test_step_one_reads_comments_newer_than_the_spec(self):
        step = line_with(skill("plan"), "1. Require `requirement_confirmed`")
        for needle in (
            "`gin task comments <epic> --json`",
            "Comments considered:",
            "return to `/discuss <epic>`",
            "markdown",
        ):
            self.assertIn(needle, step)


class TestShipCommentsDependents(unittest.TestCase):
    def test_close_out_comments_open_dependent_epics(self):
        step = line_with(skill("ship"), "7. Close out:")
        for needle in (
            "`gin task show <epic> --json --include-dependents`",
            "`issue_type: epic`",
            "`open` or `in_progress`",
            "[gin ship]",
            "`requirement.confirmed`",
            "never blocks",
            "markdown",
        ):
            self.assertIn(needle, step)

    def test_handoff_lists_commented_epics(self):
        self.assertIn("[gin ship]", line_with(skill("ship"), "9. Handoff:"))


class TestShipCloseOutComments(BeadsCloseOutCase):
    def test_close_out_comments_only_open_dependent_epics(self):
        dependents = [{"id": "d-open", "issue_type": "epic", "status": "open"},
                      {"id": "d-busy", "issue_type": "epic", "status": "in_progress"},
                      {"id": "d-done", "issue_type": "epic", "status": "closed"},
                      {"id": "d-said", "issue_type": "epic", "status": "open"},
                      {"id": f"{EPIC}.1", "issue_type": "task", "status": "open"}]
        rules = [{"argv": ["comments"], "stdout": []},
                 {"argv": ["comments", "d-said"], "stdout": [{"text": f"[gin ship] {EPIC} Login shipped (merge x)."}]},
                 {"argv": ["comments", "add"], "stdout": {"id": "c1"}}]
        code, payload = self.merge_with_bd(dependents, rules)
        self.assertEqual(0, code, payload)
        merged = git(self.root, "rev-parse", "main")
        added = self.bd_calls("comments", "add")
        self.assertEqual(["d-open", "d-busy"], [call[2] for call in added])
        self.assertEqual(f"[gin ship] {EPIC} Login shipped (merge {merged}). Spec: "
                         ".planning/specs/2026-11-29-login-design.md. Its outcome may change what this epic needs; "
                         "the next /discuss d-open reads this comment.", added[0][3])
        detail = self.step(payload, "close out")["detail"]
        self.assertIn("commented [gin ship] on d-open, d-busy", detail)
        self.assertIn("d-said already has its [gin ship] comment", detail)

    def test_failed_comment_is_a_warning(self):
        rules = [{"argv": ["comments"], "stdout": []},
                 {"argv": ["comments", "add"], "stderr": "dolt is locked\n", "exit": 1}]
        code, payload = self.merge_with_bd([{"id": "d-open", "issue_type": "epic", "status": "open"}], rules)
        self.assertEqual(0, code, payload)
        step = self.step(payload, "close out")
        self.assertEqual("warn", step["status"])
        self.assertIn("warning: [gin ship] comment on d-open failed: bd exited 1: dolt is locked", step["detail"])
        self.assertIn(["close", EPIC], [call[:2] for call in self.bd_calls("close")])


class TestRoadmapCommentsChangedEpics(unittest.TestCase):
    def test_unchanged_epic_gets_a_comment_once(self):
        bullet = line_with(skill("roadmap"), "warn and leave its title, description, and dependencies unchanged")
        for needle in (
            "[gin roadmap]",
            "`Depends on:`",
            "most recent `[gin roadmap]` comment",
            "closed epic gets no comment",
            "sync continues",
            "markdown",
        ):
            self.assertIn(needle, bullet)

    def test_report_lists_commented_epics(self):
        self.assertIn("[gin roadmap]", line_with(skill("roadmap"), "7. **Report**"))


if __name__ == "__main__":
    unittest.main()
