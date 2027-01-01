"""Packaging rules of the gin-ba add-on: manifests, skill budgets and links, no code, and a core that never names it."""

import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
BA = ROOT / "plugins/gin-ba"
CORE = ROOT / "plugins/gin-workflow/src"
sys.path.insert(0, str(CORE / "scripts"))

from workflow_core.budget import description_chars  # noqa: E402


class BaPackagingTests(unittest.TestCase):
    def test_manifests_agree(self):
        meta = json.loads((BA / "plugin.meta.json").read_text(encoding="utf-8"))
        claude = json.loads((BA / "src/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((BA / "src/.codex-plugin/plugin.json").read_text(encoding="utf-8"))
        release_version = json.loads((ROOT / "plugins/gin-workflow/plugin.meta.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(("gin-ba", release_version), (meta["name"], meta["version"]))
        for key in ("name", "version", "description", "author", "repository"):
            with self.subTest(key=key):
                self.assertEqual(meta[key], claude[key])
                self.assertEqual(meta[key], codex[key])
        self.assertEqual("./skills/", codex["skills"])
        self.assertNotIn("hooks", codex)
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        names = [p["name"] for p in marketplace["plugins"]]
        self.assertEqual(names.index("gin-qa") + 1, names.index("gin-ba"))
        entry = marketplace["plugins"][names.index("gin-ba")]
        self.assertEqual("plugins/gin-ba/src", entry["source"]["path"])

    def test_skill_budget_and_links(self):
        expected = {
            "mockup": ["../capture/SKILL.md", "../capture/SKILL.md", "references/mockup-html.md",
                       "references/mockup-html.md", "../capture/SKILL.md"],
            "capture": ["references/legacy-description.md"],
            "deliver": ["../capture/SKILL.md"],
        }
        self.assertEqual(sorted(expected), sorted(p.name for p in (BA / "src/skills").iterdir()))
        self.assertLessEqual(description_chars(BA / "src"), 1_000)
        for skill, links in expected.items():
            path = BA / "src/skills" / skill / "SKILL.md"
            text = path.read_text(encoding="utf-8")
            with self.subTest(skill=skill):
                self.assertLessEqual(len(text), 6_000)
                self.assertIn(f"name: {skill}\n", text)
                found = re.findall(r"\]\(([^)]+)\)", text)
                self.assertEqual(links, found)
                for link in found:
                    self.assertTrue((path.parent / link).is_file(), link)

    def test_skills_hold_the_spec_rules(self):
        mockup = (BA / "src/skills/mockup/SKILL.md").read_text(encoding="utf-8")
        capture = (BA / "src/skills/capture/SKILL.md").read_text(encoding="utf-8")
        look = (BA / "src/skills/mockup/references/mockup-html.md").read_text(encoding="utf-8")
        shape = (BA / "src/skills/capture/references/legacy-description.md").read_text(encoding="utf-8")
        for text in (mockup, capture):
            for needle in ("gin specs assets add", "gin specs assets confirm", "[a-z][a-z0-9-]*", "Do not commit",
                           "Only when the BA explicitly confirms"):
                with self.subTest(needle=needle):
                    self.assertIn(needle, text)
        for needle in ("mockup/index.html", "`frontend-design`", "`new`", "`change`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, mockup)
        for needle in ('<section class="screen" id="<screen-id>"', "no network request",
                       "empty, error, or loading", "never real customer data"):
            with self.subTest(needle=needle):
                self.assertIn(needle, look)
        for needle in ("legacy/", "Kind: legacy", "--legacy", "layout is not `sdd`", "frozen", "--new-capability"):
            with self.subTest(needle=needle):
                self.assertIn(needle, capture)
        for needle in ("Kind: legacy", "| Field | Type | Required | Rule |", "## As-is behaviour", "## Rules",
                       "## Open questions", "none (as-is)"):
            with self.subTest(needle=needle):
                self.assertIn(needle, shape)

    def test_capture_hints_an_uncloned_frozen_legacy(self):
        capture = (BA / "src/skills/capture/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("gin workspace status --json", capture)
        self.assertIn("gin workspace clone <path>", capture)

    def test_deliver_names_only_existing_delivery_commands(self):
        from workflow_core import specs_cli

        specs = next(a for a in specs_cli._parser()._actions if getattr(a, "choices", None))
        delivery = specs.choices["delivery"]._subparsers._group_actions[0].choices
        items = delivery["items"]._subparsers._group_actions[0].choices
        text = (BA / "src/skills/deliver/SKILL.md").read_text(encoding="utf-8")
        for word in re.findall(r"gin specs delivery items ([a-z-]+)", text):
            with self.subTest(items=word):
                self.assertIn(word, items)
        for word in re.findall(r"gin specs delivery (?!items )([a-z-]+)", text):
            with self.subTest(delivery=word):
                self.assertIn(word, delivery)
        self.assertGreaterEqual(len(set(re.findall(r"gin specs delivery (?:items )?[a-z-]+", text))), 7)

    def test_deliver_holds_the_approval_rule(self):
        text = (BA / "src/skills/deliver/SKILL.md").read_text(encoding="utf-8")
        for needle in ("items approve", "--by", "explicitly approves", "Do not commit"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_no_code_or_agents(self):
        self.assertFalse((BA / "src/scripts").exists())
        self.assertFalse((BA / "src/agents").exists())

    def test_core_never_refers_to_gin_ba(self):
        hits = [p.relative_to(ROOT).as_posix() for p in CORE.rglob("*")
                if p.is_file() and p.suffix in {".md", ".py", ".yaml", ".json"}
                and "gin-ba" in p.read_text(encoding="utf-8")]
        self.assertEqual([], hits)


if __name__ == "__main__":
    unittest.main()
