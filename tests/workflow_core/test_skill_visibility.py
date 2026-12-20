"""Which skills appear in the slash menu and which the model may call (one-entry requirements 16, 18)."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml

from workflow_core.budget import STAGES

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins/gin-workflow/src/skills"

HELPERS = ("debugging", "parallel-agents", "worktrees", "review-response", "sdd", "team", "qa-track")
TYPED_ONLY = (
    "setup",
    "team-setup",
    "beads-migration",
    "migrate-specs",
    "roadmap",
    "allocate",
    "milestone-close",
    "retro",
    "schedule",
    "tech-doc",
    "explain",
)


def frontmatter(name: str) -> dict:
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    return yaml.safe_load(text.split("---", 2)[1])


class SkillVisibilityTests(unittest.TestCase):
    def test_helper_skills_are_hidden_from_the_menu(self):
        for name in HELPERS:
            with self.subTest(skill=name):
                front = frontmatter(name)
                self.assertIs(False, front.get("user-invocable"))
                self.assertNotIn("disable-model-invocation", front)

    def test_setup_and_one_off_skills_are_typed_only(self):
        for name in TYPED_ONLY:
            with self.subTest(skill=name):
                front = frontmatter(name)
                self.assertIs(True, front.get("disable-model-invocation"))
                self.assertNotIn("user-invocable", front)

    def test_stage_and_context_skills_keep_both_defaults(self):
        others = set()
        for path in SKILLS.glob("*/SKILL.md"):
            name = path.parent.name
            if name in HELPERS or name in TYPED_ONLY:
                continue
            others.add(name)
            front = frontmatter(name)
            self.assertNotIn("user-invocable", front, name)
            self.assertNotIn("disable-model-invocation", front, name)
        self.assertEqual(set(STAGES) | {"learn", "write-doc"}, others)

    def test_no_file_tells_the_model_to_run_a_typed_only_skill(self):
        pattern = re.compile(r"the `(%s)` skill" % "|".join(TYPED_ONLY))
        hits = []
        for plugin in ("gin-workflow", "gin-qa", "gin-ba"):
            for part in ("skills", "templates", "references", "agents", "workflows"):
                base = ROOT / "plugins" / plugin / "src" / part
                for path in sorted(base.rglob("*")) if base.is_dir() else []:
                    if path.suffix not in (".md", ".js") or not path.is_file():
                        continue
                    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                        if pattern.search(line):
                            hits.append(f"{path.relative_to(ROOT)}:{number}")
        self.assertEqual([], hits)


if __name__ == "__main__":
    unittest.main()
