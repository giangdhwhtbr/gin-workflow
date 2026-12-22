"""Which skills appear in the slash menu and which the model may call (one-entry requirements 16, 18)."""

from __future__ import annotations

from pathlib import Path
import re
import unittest

import yaml

from workflow_core.budget import STAGES

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "plugins/gin-workflow/src/skills"

HELPERS = ("debugging", "worktrees", "review-response", "sdd", "team", "qa-track")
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

    def test_slash_names_carry_the_plugin_prefix(self):
        """A skill name a user types is `/<plugin>:<skill>`; a bare one is ambiguous across plugins."""
        plugins = {"gin-workflow": "gin", "gin-qa": "gin-qa", "gin-ba": "gin-ba"}
        names = {
            prefix: {p.parent.name for p in (ROOT / "plugins" / plugin / "src/skills").glob("*/SKILL.md")}
            for plugin, prefix in plugins.items()
        }
        # `/gin` itself is the entry command; the CLI prints it without a prefix.
        every = sorted(set().union(*names.values()) - {"gin"}, key=len, reverse=True)
        bare = re.compile(r"(?<![\w/.:~$-])/(%s)(?![\w/:-])(?!\.\w)" % "|".join(map(re.escape, every)))
        prefixed = re.compile(r"(?<![\w/.:~$-])/(gin-qa|gin-ba|gin):([\w-]+)")
        # A CLI message that `lanes.md` quotes verbatim.
        quoted = ("plugins/gin-workflow/src/skills/team/references/lanes.md", "run /plan for it")
        bare_hits, missing = [], []
        for plugin in plugins:
            for part in ("skills", "agents", "references"):
                base = ROOT / "plugins" / plugin / "src" / part
                for path in sorted(base.rglob("*.md")) if base.is_dir() else []:
                    rel = path.relative_to(ROOT).as_posix()
                    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                        for m in bare.finditer(line):
                            if rel == quoted[0] and quoted[1] in line:
                                continue
                            bare_hits.append(f"{rel}:{number}: {m.group(0)}")
                        for m in prefixed.finditer(line):
                            if m.group(2) not in names[m.group(1)]:
                                missing.append(f"{rel}:{number}: {m.group(0)}")
        self.assertEqual([], bare_hits)
        self.assertEqual([], missing)


if __name__ == "__main__":
    unittest.main()
