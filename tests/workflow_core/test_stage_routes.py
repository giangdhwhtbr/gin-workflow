"""Stage skills set their effort; the researcher runs on the weakest Claude model."""

from pathlib import Path
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "plugins/gin-workflow/src"
sys.path.insert(0, str(SRC / "scripts"))

from workflow_core.catalog import DEFAULT_CATALOGS  # noqa: E402

EFFORTS = {
    "orchestrate": "low", "ship": "low", "progress": "low",
    "execute": "medium", "quick": "medium", "workflow": "medium", "gin": "medium",
    "discuss": "high", "plan": "high", "review": "high",
}
# Model aliases Claude Code accepts: https://code.claude.com/docs/en/model-config
CLAUDE_CODE_ALIASES = {"default", "best", "sonnet", "opus", "haiku", "sonnet[1m]", "opus[1m]", "opusplan"}


def frontmatter(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])


class StageRoutesTests(unittest.TestCase):
    def test_each_stage_skill_declares_its_effort(self):
        for stage, effort in EFFORTS.items():
            with self.subTest(stage=stage):
                self.assertEqual(effort, frontmatter(SRC / f"skills/{stage}/SKILL.md").get("effort"))

    def test_no_skill_declares_a_model(self):
        for path in sorted(ROOT.glob("plugins/*/src/skills/*/SKILL.md")):
            with self.subTest(skill=path.relative_to(ROOT).as_posix()):
                self.assertNotIn("model", frontmatter(path))

    def test_researcher_runs_on_the_weakest_model_at_low(self):
        meta = frontmatter(SRC / "agents/agent-researcher.md")
        self.assertEqual(("haiku", "low"), (meta.get("model"), meta.get("effort")))

    def test_claude_catalog_names_are_claude_code_aliases(self):
        self.assertLessEqual(set(DEFAULT_CATALOGS["claude"].models), CLAUDE_CODE_ALIASES)


if __name__ == "__main__":
    unittest.main()
