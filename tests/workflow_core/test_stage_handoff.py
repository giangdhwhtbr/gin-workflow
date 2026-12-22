"""Every stage ends with one handoff line; setup offers the Claude Code compaction point."""

from __future__ import annotations

from pathlib import Path
import unittest

from workflow_core import stage_brief

SRC = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src"


def read(relative: str) -> str:
    return (SRC / relative).read_text(encoding="utf-8")


class StageHandoffTests(unittest.TestCase):
    def test_the_contract_holds_the_handoff_rule(self):
        text = read("references/stage-contract.md")
        self.assertIn("## Handoff", text)
        self.assertIn("`Next: /clear, then <command>`", text)
        self.assertIn("`Next: /clear` if none", text)

    def test_the_handoff_line_waits_for_the_gate(self):
        # gh-48: before the gate is recorded the card still shows the current
        # stage, so a review message that ended with Next: pointed back to it.
        text = read("references/stage-contract.md")
        self.assertIn("once the stage has recorded its gate, if it records one", text)
        self.assertIn("waits for the user's review, confirmation, or answer is not the last message and ends without it", text)

    def test_the_contract_sends_a_stage_back_to_the_router(self):
        # requirement 7: a stage invoked by `/gin` returns to the router instead of ending with its handoff line
        self.assertIn("Invoked by the `gin` skill, a stage prints no `Next:` line and returns to it.",
                      read("references/stage-contract.md"))

    def test_every_stage_brief_carries_the_handoff_rule(self):
        for stage, headings in stage_brief.SECTIONS.items():
            with self.subTest(stage=stage):
                text = stage_brief.contract_sections(read("references/stage-contract.md"), headings)
                self.assertIn("Next: /clear, then <command>", text)

    def test_orchestrate_and_ship_end_with_the_handoff_line(self):
        for skill in ("orchestrate", "ship"):
            with self.subTest(skill=skill):
                text = read(f"skills/{skill}/SKILL.md")
                self.assertIn("`Next: /clear, then /gin:execute <id-1> <id-2>`", text)
                self.assertNotIn("Next commands:", text)

    def test_a_stage_leaves_the_next_line_to_the_router(self):
        # the stage contract wins: a stage shows its `Next:` line unless the `gin` skill invoked it
        for skill in ("orchestrate", "ship", "plan"):
            with self.subTest(skill=skill):
                line = next(line for line in read(f"skills/{skill}/SKILL.md").splitlines() if "`Next:" in line)
                self.assertIn("unless the `gin` skill invoked this stage", line)

    def test_orchestrate_keeps_the_goal_text(self):
        self.assertIn("`gin goal --workflow-id <workflow>`", read("skills/orchestrate/SKILL.md"))

    def test_setup_offers_the_compaction_point_only_when_unset(self):
        text = read("skills/setup/SKILL.md")
        self.assertIn("`autoCompactWindow`", text)
        self.assertIn("`200000`", text)
        self.assertIn("never change an existing value", text)
        self.assertIn("never write project settings", text)


if __name__ == "__main__":
    unittest.main()
