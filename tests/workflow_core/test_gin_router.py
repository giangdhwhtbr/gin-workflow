"""The `gin` router skill and its plan hand-over, read from the source files."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

from workflow_core.budget import stage_chain

SRC = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src"
ROUTER = SRC / "skills/gin/SKILL.md"
HANDOVER = SRC / "skills/gin/plan-handover.md"
TEAM = SRC / "templates/stage/gin.team.md"
RECORD = "gin record plan-approved --evidence <plan-path> --actor <user-id> --workflow-id <id>"
ORCHESTRATE = "gin orchestrate --plan <path> --workflow-id <id> --actor <id>"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class RouterSkillTests(unittest.TestCase):
    def assert_holds(self, text: str, needles: tuple[str, ...]) -> None:
        for needle in needles:
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_router_names_the_stage_skills_and_the_handover(self):
        # requirement 6: the router invokes each stage's skill and reads the hand-over at `plan`
        self.assert_holds(read(ROUTER), ("`quick`", "`discuss`", "`orchestrate`", "`execute`", "`ship`",
                                         "`plan-handover.md`"))

    def test_router_sizes_a_new_request(self):
        # requirement 2
        self.assert_holds(read(ROUTER), ("gin:agent-researcher",
                                         "gin quick-check --changed-files N --modules M --format json",
                                         "`allowed`", "`escalate`", "`refused`"))

    def test_router_passes_the_workflow_id_to_state(self):
        # requirement 1: without the id, `gin state` does not follow the session's binding
        text = read(ROUTER)
        self.assertIn("gin state --format json --workflow-id <id>", text)
        commands = re.findall(r"gin state\b[^`\n]*", text)
        self.assertEqual([], [command for command in commands if "--workflow-id" not in command])

    def test_router_reads_a_one_word_id_before_binding_it(self):
        # requirements 3 and 4: `gin stage --workflow-id` binds the session, so an unknown id or a refused
        # track would become the workflow of the next bare `/gin`
        text = read(ROUTER)
        bind = text.index("gin stage gin --workflow-id <id>")
        for read_only in ("gin task show <id> --json", "gin prime --workflow-id <id>"):
            with self.subTest(command=read_only):
                self.assertIn(read_only, text)
                self.assertLess(text.index(read_only), bind)

    def test_router_stops_and_hands_off(self):
        # requirements 3, 7, and 11
        self.assert_holds(read(ROUTER), ("`Next: /clear, then /gin`", "`Next: /clear`", "auto_execute=false",
                                         "/gin:execute <id>", "gin:run-tracks"))

    def test_handover_runs_the_plan_skill_to_step_9(self):
        # requirement 8
        self.assert_holds(read(HANDOVER), ("gin:plan", "steps 1 to 9", "general-purpose", "open questions"))

    def test_handover_repeats_step_10_of_the_plan_skill(self):
        # requirement 10: fails when the plan skill's commands change
        for path in (HANDOVER, SRC / "skills/plan/SKILL.md"):
            with self.subTest(path=path.relative_to(SRC).as_posix()):
                self.assert_holds(read(path), (RECORD, ORCHESTRATE))

    def test_router_files_stay_small(self):
        self.assertLessEqual(len(read(ROUTER)), 6_000)
        self.assertLessEqual(len(read(HANDOVER)), 3_000)
        self.assertNotIn(HANDOVER.resolve(), stage_chain(SRC, "gin"))

    def test_team_rules_name_the_gate_commands(self):
        # requirements 13, 14
        RouterSkillTests.assert_holds(self, read(TEAM), (
            "gin team pending --workflow-id <id> --format json",
            "gin team check --gate <gate> <url> --workflow-id <id>", "/gin <url>", "`team` skill"))

    def test_team_rules_name_the_member_steps(self):
        # requirement 15
        RouterSkillTests.assert_holds(self, read(TEAM), (
            "gin team claim <bead>", "/gin:plan", "/gin:ship", "gin team check-plan <path>"))

    def test_team_rules_stay_small(self):
        self.assertLessEqual(len(read(TEAM)), 2_200)


if __name__ == "__main__":
    unittest.main()
