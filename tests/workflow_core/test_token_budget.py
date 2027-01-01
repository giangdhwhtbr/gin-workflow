"""Token budget measurement and limits for packaged gin-workflow instructions."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from workflow_core.budget import STAGES, description_chars, stage_chain, stage_chars

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "plugins/gin-workflow/src"
SHARED_SKILLS = ("learn", "sdd", "team", "worktrees", "debugging", "review-response", "qa-track")
BANNED = ("ContextManifest", "ArtifactRegistry", "ApprovalDecision", "load_effective_config")


def _write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestBudgetMeasurement(unittest.TestCase):
    def test_chain_includes_command_skill_and_linked_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            _write(src, "commands/execute.md", "---\ndescription: x\n---\nUse the `execute` skill.\n")
            _write(src, "skills/execute/SKILL.md", "Follow references/stage-contract.md.\nSee [w](references/worker-lifecycle.md).\n")
            _write(src, "references/stage-contract.md", "contract")
            _write(src, "skills/execute/references/worker-lifecycle.md", "lifecycle")
            _write(src, "references/unrelated.md", "unused")
            names = sorted(p.relative_to(src.resolve()).as_posix() for p in stage_chain(src, "execute"))
            self.assertEqual(
                [
                    "commands/execute.md",
                    "references/stage-contract.md",
                    "skills/execute/SKILL.md",
                    "skills/execute/references/worker-lifecycle.md",
                ],
                names,
            )
            self.assertEqual(sum(len(p.read_text()) for p in stage_chain(src, "execute")), stage_chars(src, "execute"))

    def test_chain_follows_named_methodology_skill_and_its_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            _write(src, "commands/plan.md", "Use the `writing-plans` methodology skill.\n")
            _write(src, "skills/writing-plans/SKILL.md", "See [s](plan-schema.md).\n")
            _write(src, "skills/writing-plans/plan-schema.md", "schema")
            _write(src, "skills/other/SKILL.md", "not named")
            names = sorted(p.relative_to(src.resolve()).as_posix() for p in stage_chain(src, "plan"))
            self.assertEqual(
                ["commands/plan.md", "skills/writing-plans/SKILL.md", "skills/writing-plans/plan-schema.md"],
                names,
            )

    def test_conditionally_named_skill_in_stage_skill_is_not_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            _write(src, "commands/execute.md", "Use the `execute` skill.\n")
            _write(src, "skills/execute/SKILL.md", "Failures route to the `debugging` skill.\n")
            _write(src, "skills/debugging/SKILL.md", "debug")
            names = sorted(p.relative_to(src.resolve()).as_posix() for p in stage_chain(src, "execute"))
            self.assertEqual(["commands/execute.md", "skills/execute/SKILL.md"], names)

    def test_description_chars_sums_frontmatter_descriptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)
            _write(src, "skills/a/SKILL.md", "---\nname: a\ndescription: abcd\n---\n")
            _write(src, "agents/b.md", "---\nname: b\ndescription: ef\n---\n")
            _write(src, "commands/c.md", "---\ndescription: g\n---\n")
            self.assertEqual(7, description_chars(src))


class TestBudgetLimits(unittest.TestCase):
    def test_each_stage_chain_within_budget(self):
        for stage in STAGES:
            with self.subTest(stage=stage):
                self.assertLessEqual(stage_chars(SRC, stage), 12_000)

    def test_roadmap_skill_within_12000(self):
        skill = SRC / "skills/roadmap/SKILL.md"
        self.assertLessEqual(len(skill.read_text(encoding="utf-8")), 12_000)
        reference = SRC / "skills/roadmap/references/way-of-working.md"
        self.assertLessEqual(len(reference.read_text(encoding="utf-8")), 6_000)
        for name in ("manager-view.md", "milestone-plan.md", "story-points.md"):
            with self.subTest(reference=name):
                text = (SRC / "skills/roadmap/references" / name).read_text(encoding="utf-8")
                self.assertLessEqual(len(text), 4_000)

    def test_allocate_skill_within_6000(self):
        skill = SRC / "skills/allocate/SKILL.md"
        self.assertLessEqual(len(skill.read_text(encoding="utf-8")), 6_000)

    def test_quick_chain_within_8000(self):
        self.assertLessEqual(stage_chars(SRC, "quick"), 8_000)

    def test_rule_pack_bodies_within_budget(self):
        from workflow_core.rules import load_plugin_packs

        packs = load_plugin_packs(SRC / "rules")
        self.assertEqual({"core", "lean", "docs", "typescript", "python", "react", "nextjs", "fastapi", "node-api", "glossary", "java", "spring", "jvm-templates"}, set(packs))
        for pack in packs.values():
            with self.subTest(pack=pack.id):
                self.assertLessEqual(pack.body_chars, pack.body_limit)

    def test_rules_injected_only_into_implement_and_review_paths(self):
        injected = ("skills/execute/SKILL.md", "skills/quick/SKILL.md", "skills/review/SKILL.md",
                    "agents/developer.md", "agents/code-reviewer.md")
        for relative in injected:
            with self.subTest(path=relative):
                self.assertIn("gin rules --files", (SRC / relative).read_text(encoding="utf-8"))
        for stage in ("discuss", "plan", "orchestrate", "ship"):
            with self.subTest(stage=stage):
                self.assertNotIn("gin rules", (SRC / "skills" / stage / "SKILL.md").read_text(encoding="utf-8"))

    def test_greenfield_tooling_task_uses_rule_tool_check_snippets(self):
        for relative in ("skills/execute/SKILL.md", "agents/developer.md"):
            text = (SRC / relative).read_text(encoding="utf-8")
            with self.subTest(path=relative):
                self.assertIn("greenfield", text)
                self.assertIn("checks_details.rules.tool_checks", text)
                self.assertIn("gin setup doctor --format json", text)

    def test_beads_migration_targets_the_harness(self):
        text = (SRC / "skills/beads-migration/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("/home/coder/workspace/brain", text)
        for needle in ("~/gin-beads/<name>", "cp -a", "git rm -r --cached .beads",
                       "core.hooksPath", "bd count", "bd context", "external_projects"):
            self.assertIn(needle, text)
        self.assertNotIn(": ~/gin-harness", text)

    def test_sdd_guidance_loads_on_demand(self):
        sdd_skill = (SRC / "skills/sdd/SKILL.md").resolve()
        for stage in ("discuss", "plan", "orchestrate", "execute", "review", "ship", "quick"):  # the brief's sdd mode rules name the skill
            with self.subTest(fragment=stage):
                self.assertIn("`sdd` skill", (SRC / f"templates/stage/{stage}.sdd.md").read_text(encoding="utf-8"))
        for stage in STAGES:
            with self.subTest(skill=stage):
                self.assertNotIn("project.layout: sdd", (SRC / "skills" / stage / "SKILL.md").read_text(encoding="utf-8"))
        for stage in STAGES:
            with self.subTest(chain=stage):
                self.assertNotIn(sdd_skill, stage_chain(SRC, stage))
        guide = sdd_skill.read_text(encoding="utf-8")
        for heading in ("## discuss", "## plan", "## orchestrate", "## execute and review", "## ship", "## quick"):
            with self.subTest(heading=heading):
                self.assertIn(heading, guide)

    def test_on_demand_skills_do_not_cite_the_stage_contract(self):
        # these skills do not print the contract, so each states the approval rule it needs
        for skill in ("migrate-specs", "worktrees", "sdd", "team"):
            text = (SRC / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=skill):
                self.assertNotIn("stage-contract", text)
                if skill != "worktrees":
                    self.assertIn("explicit approval", text)

    def test_team_guidance_loads_on_demand(self):
        team_skill = (SRC / "skills/team/SKILL.md").resolve()
        lanes = (SRC / "skills/team/references/lanes.md").resolve()
        for stage in ("discuss", "plan", "orchestrate", "execute", "ship", "quick"):  # the brief's team mode rules name the skill
            with self.subTest(fragment=stage):
                self.assertIn("`team` skill", (SRC / f"templates/stage/{stage}.team.md").read_text(encoding="utf-8"))
        for stage in STAGES:
            with self.subTest(skill=stage):
                self.assertNotIn("project.team", (SRC / "skills" / stage / "SKILL.md").read_text(encoding="utf-8"))
        for stage in STAGES:
            with self.subTest(chain=stage):
                self.assertNotIn(team_skill, stage_chain(SRC, stage))
                self.assertNotIn(lanes, stage_chain(SRC, stage))
        guide = team_skill.read_text(encoding="utf-8")
        for heading in ("## Gates", "## discuss", "## plan", "## orchestrate", "## execute", "## ship"):
            with self.subTest(heading=heading):
                self.assertIn(heading, guide)

    def test_review_ledger_loads_on_demand(self):
        ledger = (SRC / "skills/review/ledger.md").resolve()
        self.assertIn("`ledger.md`", (SRC / "skills/review/SKILL.md").read_text(encoding="utf-8"))
        for stage in STAGES:
            with self.subTest(stage=stage):
                self.assertNotIn(ledger, stage_chain(SRC, stage))
        self.assertLessEqual(len(ledger.read_text(encoding="utf-8")), 6_000)

    def test_workflow_path_loads_on_demand(self):
        path = (SRC / "skills/execute/workflow.md").resolve()
        self.assertNotIn(path, stage_chain(SRC, "execute"))
        self.assertLessEqual(len(path.read_text(encoding="utf-8")), 3_000)

    def test_batch_in_session_loads_on_demand(self):
        path = (SRC / "skills/batch-discuss/in-session.md").resolve()
        for stage in ("batch-discuss", "batch-plan"):
            self.assertNotIn(path, stage_chain(SRC, stage))
        self.assertLessEqual(len(path.read_text(encoding="utf-8")), 3_000)

    def test_execute_names_qa_track_on_demand(self):
        qa_skill = (SRC / "skills/qa-track/SKILL.md").resolve()
        text = (SRC / "skills/execute/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`qa-track`", text)
        self.assertNotIn(qa_skill, stage_chain(SRC, "execute"))

    def test_commands_agents_and_shared_skills_within_budget(self):
        limits = [("agents/*.md", 4_000), *((f"skills/{name}/SKILL.md", 6_000) for name in SHARED_SKILLS),
                  ("references/shape-*.md", 1_500)]
        for pattern, limit in limits:
            paths = sorted(SRC.glob(pattern))
            self.assertTrue(paths, pattern)
            for path in paths:
                with self.subTest(path=path.name):
                    self.assertLessEqual(len(path.read_text(encoding="utf-8")), limit)

    def test_no_command_shadows_a_same_name_skill(self):
        # Claude Code resolves /gin:<name> to a same-name command, so the skill never loads.
        for path in SRC.glob("commands/*.md"):
            with self.subTest(command=path.name):
                self.assertFalse((SRC / "skills" / path.stem / "SKILL.md").is_file())

    def test_stage_skills_inline_the_brief_and_the_fallback(self):
        # A one-line pointer is not followed by models (gin-workflow-hei); the fallback is a numbered first step.
        for stage in STAGES:
            text = (SRC / "skills" / stage / "SKILL.md").read_text(encoding="utf-8")
            head = text[: text.index("\n# ")]
            with self.subTest(stage=stage):
                self.assertIn(f"!`gin stage {stage}", head)
                self.assertIn("First: if the text above does not start with `Stage brief:`", head)
                self.assertIn(f"run `gin stage {stage}`", head)
                self.assertNotIn("## Before you start", text)
                self.assertNotIn("effective-config.yaml` does not exist", text)
                self.assertNotIn("Read [references/stage-contract.md]", text)
                self.assertIn("allowed-tools: Bash(gin stage *)", text[: text.index("\n---\n", 4)])

    def test_descriptions_within_budget(self):
        self.assertLessEqual(description_chars(SRC), 4_500)

    def test_no_abstract_contract_tokens(self):
        for path in [*SRC.glob("commands/*.md"), *SRC.glob("skills/**/SKILL.md")]:
            text = path.read_text(encoding="utf-8")
            for token in BANNED:
                with self.subTest(path=str(path.relative_to(SRC)), token=token):
                    self.assertNotIn(token, text)

    def test_ship_runs_the_gin_qa_check(self):
        qa_skill = (SRC / "skills/qa-track/SKILL.md").resolve()
        text = (SRC / "skills/ship/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`qa-track`", text)
        self.assertIn("skipped", text)
        self.assertNotIn(qa_skill, stage_chain(SRC, "ship"))
        session = (SRC / "skills/qa-track/session.md").resolve()
        self.assertNotIn(session, stage_chain(SRC, "ship"))
        self.assertIn("gin-qa cases check --change <epic> --format json", session.read_text(encoding="utf-8"))

    def test_sdd_reviewer_reads_gin_qa_plan(self):
        session = SRC / "skills/qa-track/session.md"
        text = (SRC / "skills/sdd/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`qa-track`", text)
        self.assertIn("gin-qa cases plan --change <epic>", session.read_text(encoding="utf-8"))


def _brief_chars(**modes) -> dict[str, int]:
    """Characters of each stage's brief for a state with `modes` on, without the repository-dependent `Warnings:`
    and `Remedies:` lines."""
    from unittest import mock

    from workflow_core import stage_brief
    from tests.workflow_core.test_stage_brief import payload

    state = {**payload(**modes), "stage": "execute", "decision": "continue", "epic": "gin-workflow-stage-brief"}
    sizes = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root, ".agent-workflow/generated/effective-config.yaml", "")
        with mock.patch("workflow_core.lifecycle_cli.state_payload", return_value=(state, 0)):
            for stage in STAGES:
                lines = stage_brief.render(root, stage, "gin-workflow-stage-brief").splitlines()
                sizes[stage] = len("\n".join(l for l in lines if not l.startswith(("Warnings: ", "Remedies: "))))
    return sizes


class TestBriefCaps(unittest.TestCase):
    """Caps of the brief `gin stage <name>` prints, set on 2026-12-01 from the measured text: the largest brief rounded
    up to the next 500 characters, plus 500. Measured on 2026-12-20:

    Solo (harness `claude`): largest 4,430 characters (execute), cap 4,500.
    Every mode on (team, workspace, SDD, review ledger, harness `claude`): largest 5,663 characters (quick), cap 6,000."""

    SOLO_CAP = 4_500
    ALL_MODES_CAP = 6_000

    def test_solo_brief_within_cap(self):
        for stage, chars in _brief_chars(harness="claude").items():
            with self.subTest(stage=stage):
                self.assertLessEqual(chars, self.SOLO_CAP)

    def test_all_modes_brief_within_cap(self):
        everything = _brief_chars(team=True, workspace={"current": None}, layout="sdd", ledger=True, harness="claude")
        for stage, chars in everything.items():
            with self.subTest(stage=stage):
                self.assertLessEqual(chars, self.ALL_MODES_CAP)


if __name__ == "__main__":
    unittest.main()
