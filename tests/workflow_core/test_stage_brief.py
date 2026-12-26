"""`gin stage <name>`: the brief a stage skill inlines, through the CLI on temporary repositories."""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from workflow_core import stage_brief
from workflow_core.budget import STAGES
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEvent, WorkflowEventStore
from workflow_core.session_binding import SESSION_VARIABLE
from tests.workflow_core.team_fixtures import calls, fake_cli, path_with

SRC = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src"
CONTRACT = SRC / "references/stage-contract.md"


def headings(text: str, level: str) -> list[str]:
    return re.findall(rf"^{level} (.+)$", text, re.MULTILINE)


def payload(*, team=False, workspace=None, layout="legacy", ledger=False, harness=None) -> dict:
    return {"project": {"team": {"enabled": team}, "layout": layout, "review_ledger": ledger},
            "workspace": workspace, "harness": harness}


class StageCase(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        env = {key: value for key, value in os.environ.items() if key != SESSION_VARIABLE}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.log = self.root / ".agent-workflow/runtime/events.jsonl"

    def git_repo(self):
        for argv in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.com"],
                     ["config", "user.name", "T"], ["commit", "-q", "--allow-empty", "-m", "base"]):
            subprocess.run(["git", *argv], cwd=self.root, check=True, capture_output=True)

    def init(self, harness="claude"):
        self.git_repo()
        with contextlib.redirect_stdout(io.StringIO()):
            code = cli_main(["setup", "init", "--approve", "--non-interactive", "--harness", harness,
                             "--repository", str(self.root)])
        self.assertEqual(0, code)

    def stage(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["stage", *argv])
        return code, out.getvalue(), err.getvalue()

    def brief(self, name, *argv):
        code, out, _ = self.stage(name, "--repository", str(self.root), *argv)
        self.assertEqual(0, code)
        return out

    def add(self, event_type, workflow_id, payload=None, stamp=None):
        stamp = stamp or datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        WorkflowEventStore(self.log).append(WorkflowEvent.create(
            event_type=event_type, workflow_id=workflow_id, payload=payload or {}, timestamp=stamp,
            idempotency_key=f"{event_type}:{workflow_id}:{stamp}"))

    def fake_bd(self, rules):
        bin_dir = self.root / "fakebin"
        fake_cli(bin_dir, "bd", rules)
        (self.root / ".agent-workflow/executables.local.yaml").unlink()  # init pinned the real bd
        patchers = [mock.patch.dict(os.environ, path_with(bin_dir)),
                    mock.patch("workflow_core.lifecycle_cli.tasks_backend", return_value="beads"),
                    mock.patch("workflow_core.tasks.backend", return_value="beads")]
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        return bin_dir


class BriefTests(StageCase):
    def test_every_stage_prints_a_brief_with_its_contract_sections(self):
        self.init()
        for name in STAGES:
            with self.subTest(stage=name):
                out = self.brief(name)
                self.assertTrue(out.startswith(f"Stage brief: {name}\n"), out[:80])
                self.assertEqual(list(stage_brief.SECTIONS[name]), headings(out, "###"))

    def test_the_contract_headings_the_brief_cuts_by_exist(self):
        contract = headings(CONTRACT.read_text(encoding="utf-8"), "##")
        self.assertEqual(set(STAGES), set(stage_brief.SECTIONS))
        for name, wanted in stage_brief.SECTIONS.items():
            with self.subTest(stage=name):
                self.assertEqual([h for h in contract if h in wanted], list(wanted))

    def test_a_solo_config_adds_no_mode_rules(self):
        self.init("claude")
        src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        (src / "references").mkdir()
        shutil.copy(CONTRACT, src / "references/stage-contract.md")
        (src / "templates/stage").mkdir(parents=True)
        for mode in stage_brief.MODES:
            (src / f"templates/stage/execute.{mode}.md").write_text(f"{mode} rule\n", encoding="utf-8")
        out = stage_brief.render(self.root, "execute", None, src=src)
        self.assertEqual(["Mode rules: native"], headings(out, "##")[-1:])
        self.assertEqual(1, len([h for h in headings(out, "##") if h.startswith("Mode rules")]))
        self.assertIn("native rule", out)
        for mode in ("team", "workspace", "sdd", "ledger", "in-session"):
            self.assertNotIn(f"{mode} rule", out)
        plain = self.brief("execute")  # the shipped templates: no mode heading for a mode that is off
        self.assertNotRegex(plain, r"## Mode rules: (team|workspace|sdd|ledger|in-session)")

    def test_modes_of_reads_each_mode_from_the_payload(self):
        cases = [
            (payload(), []),
            (payload(team=True), ["team"]),
            (payload(workspace={"current": None}), ["workspace"]),
            (payload(layout="sdd"), ["sdd"]),
            (payload(ledger=True), ["ledger"]),
            (payload(harness="claude"), ["native"]),
            (payload(harness="antigravity"), ["native"]),
            (payload(harness="codex"), ["in-session"]),
            (payload(harness="opencode"), ["in-session"]),
            (payload(harness="copilot"), ["in-session"]),
            (payload(team=True, workspace={}, layout="sdd", ledger=True, harness="codex"),
             ["team", "workspace", "sdd", "ledger", "in-session"]),
        ]
        for given, expected in cases:
            with self.subTest(expected=expected, harness=given["harness"]):
                self.assertEqual(expected, stage_brief.modes_of(given))

    def test_contract_sections_keeps_the_preamble_and_demotes_headings(self):
        text = "# Title\n\nRule.\n\n## A\nalpha\n\n## B\nbeta\n\n## C\ngamma\n"
        self.assertEqual("# Title\n\nRule.\n\n### C\ngamma\n\n### A\nalpha",
                         stage_brief.contract_sections(text, ["C", "A"]))

    def test_project_line_lists_the_stage_keys(self):
        self.init()
        out = self.brief("plan")
        self.assertRegex(out, r"(?m)^Project: layout=legacy, worktree=\w+, team=off$")
        self.assertNotIn("\nProject:", self.brief("workflow"))

    def test_the_router_brief_shows_team_and_auto_execute(self):
        # US-5: the router stops after orchestration when `project.auto_execute` is false
        self.init()
        out = self.brief("gin")
        self.assertRegex(out, r"(?m)^Project: team=off, auto_execute=true$")
        self.assertEqual(["Handoff"], headings(out, "###"))
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8") + "project:\n  auto_execute: false\n", encoding="utf-8")
        self.assertRegex(self.brief("gin"), r"(?m)^Project: team=off, auto_execute=false$")

    def test_the_router_brief_names_the_bound_workflow(self):
        # US-3: `/gin` alone continues the workflow its brief shows
        self.init()
        self.assertIn("Workflow: wf-1 (flag)\n", self.brief("gin", "--workflow-id", "wf-1"))

    def test_the_state_lines_name_workflow_gates_and_harness(self):
        self.init()
        out = self.brief("execute", "--workflow-id", "wf-1")
        self.assertIn("Workflow: wf-1 (flag)\n", out)
        self.assertRegex(out, r"(?m)^Stage: \S+; decision: \S+$")
        self.assertRegex(out, r"(?m)^Gates: requirement_confirmed=unmet, plan_approved=unmet, "
                              r"orchestration_ready=unmet, implementation_complete=unmet, shipped=unmet$")
        self.assertIn("\nEpic: none\n", out)
        self.assertIn("\nHarness: claude\n", out)

    def test_missing_effective_config_prints_one_line_and_exits_0(self):
        self.git_repo()
        code, out, _ = self.stage("ship", "--repository", str(self.root))
        self.assertEqual(0, code)
        self.assertEqual("Stage brief: ship: no effective config. Tell the user to run /gin:setup once, and stop.\n", out)

    def test_no_bound_workflow_prints_the_hint_and_makes_no_bd_call(self):
        self.init()
        bin_dir = self.fake_bd([{"argv": []}])
        out = self.brief("execute")
        self.assertIn("Workflow: none bound; pass --workflow-id <id>\n", out)
        for prefix in ("\nStage:", "\nGates:", "\nEpic:"):
            self.assertNotIn(prefix, out)
        self.assertIn("\nHarness: claude\n", out)
        self.assertEqual([], calls(bin_dir))

    def test_after_clear_the_folder_binding_is_used(self):
        self.init()
        from workflow_core.session_binding import folder_key
        self.add("session.bound", "wf-old", {"session_id": "other-session", "cwd": folder_key(self.root)},
                 stamp="2026-11-29T10:00:00Z")
        bin_dir = self.fake_bd([{"argv": []}])
        with mock.patch.dict(os.environ, {SESSION_VARIABLE: "new-session"}):
            out = self.brief("execute")
        self.assertIn("Workflow: wf-old (last session in this folder, 2026-11-29T10:00:00Z)\n", out)
        self.assertEqual([], calls(bin_dir))

    def test_a_shipped_folder_workflow_is_skipped(self):
        self.init()
        from workflow_core.session_binding import folder_key
        self.add("session.bound", "wf-old", {"session_id": "other-session", "cwd": folder_key(self.root)})
        self.add("delivery.shipped", "wf-old")
        self.assertIn("Workflow: none bound", self.brief("execute"))

    def test_this_session_binding_wins_over_the_folder(self):
        self.init()
        from workflow_core.session_binding import folder_key
        self.add("session.bound", "wf-folder", {"session_id": "other", "cwd": folder_key(self.root)})
        self.add("session.bound", "wf-mine", {"session_id": "mine", "cwd": "/elsewhere"})
        with mock.patch.dict(os.environ, {SESSION_VARIABLE: "mine"}):
            self.assertIn("Workflow: wf-mine (this session)\n", self.brief("execute"))

    def test_a_tracker_failure_still_prints_the_brief_and_exits_0(self):
        self.init()
        self.add("orchestration.ready", "wf-1", {"epic": "ep-1"})
        self.fake_bd([{"argv": [], "exit": 1, "stderr": "boom"}])
        out = self.brief("execute", "--workflow-id", "wf-1")
        self.assertIn("boom", out)
        self.assertIn("### Handoff", out)

    def test_remedies_are_listed_when_the_state_has_some(self):
        self.init()
        self.add("orchestration.ready", "wf-1", {"epic": "ep-1"})
        self.fake_bd([{"argv": [], "exit": 1, "stderr": "boom"}])
        held = self.brief("execute", "--workflow-id", "wf-1")
        self.assertRegex(held, r"(?m)^Remedies: \S")
        self.assertLess(held.index("\nWarnings:"), held.index("\nRemedies:"))
        self.assertNotIn("\nRemedies:", self.brief("plan", "--workflow-id", "wf-solo"))

    def test_an_unreadable_config_still_prints_the_shared_rules(self):
        self.init()
        (self.root / ".agent-workflow/config.yaml").write_text("a: [unclosed\n", encoding="utf-8")
        out = self.brief("plan", "--workflow-id", "wf-1")
        self.assertRegex(out, r"(?m)^State unavailable: \S")
        self.assertEqual(list(stage_brief.SECTIONS["plan"]), headings(out, "###"))

    def test_a_missing_contract_still_prints_the_brief_and_exits_0(self):
        self.init()
        src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        (src / "templates").mkdir()  # a lib dir with templates/ but no references/
        out = stage_brief.render(self.root, "plan", None, src=src)
        self.assertTrue(out.startswith("Stage brief: plan"))
        self.assertIn("## Shared rules", out)
        self.assertRegex(out, r"Shared rules unavailable: \S")
        with mock.patch.object(stage_brief, "_src", return_value=src):
            code, printed, _ = self.stage("plan", "--repository", str(self.root))
        self.assertEqual(0, code)
        self.assertIn("Stage brief: plan", printed)
        self.assertIn("Shared rules unavailable", printed)

    def test_a_contract_that_is_not_utf8_is_reported_in_the_brief(self):
        self.init()
        src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        (src / "references").mkdir()
        (src / "references/stage-contract.md").write_bytes(b"\xff\xfe\x00bad")
        out = stage_brief.render(self.root, "plan", None, src=src)
        self.assertIn("Shared rules unavailable", out)
        with mock.patch.object(stage_brief, "_src", return_value=src):
            code, printed, _ = self.stage("plan", "--repository", str(self.root))
        self.assertEqual(0, code)
        self.assertIn("Shared rules unavailable", printed)

    def test_a_mode_fragment_that_is_not_utf8_is_reported_and_the_brief_goes_on(self):
        self.init("claude")
        src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        (src / "references").mkdir()
        shutil.copy(CONTRACT, src / "references/stage-contract.md")
        (src / "templates/stage").mkdir(parents=True)
        (src / "templates/stage/execute.native.md").write_bytes(b"\xff\xfe\x00bad")
        out = stage_brief.render(self.root, "execute", None, src=src)
        self.assertIn("## Mode rules: native\n\nMode rules unavailable: ", out)

    def test_unknown_stage_exits_2(self):
        code, out, err = self.stage("bogus")
        self.assertEqual((2, ""), (code, out))
        self.assertIn("error: unknown stage bogus; one of discuss, plan,", err)
        self.assertEqual(2, self.stage()[0])

    def test_a_version_pin_mismatch_is_a_warning_and_exits_0(self):
        self.init()
        (self.root / ".ginrc").write_text("99.0.0\n", encoding="utf-8")
        out = self.brief("plan")
        warnings = next(line for line in out.splitlines() if line.startswith("Warnings: "))
        self.assertIn("older than this project needs (99.0.0", warnings)

    def test_a_mode_fragment_is_read_as_it_is(self):
        self.init("codex")
        src = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, src, ignore_errors=True)
        (src / "references").mkdir()
        shutil.copy(CONTRACT, src / "references/stage-contract.md")
        (src / "templates/stage").mkdir(parents=True)
        (src / "templates/stage/plan.in-session.md").write_text("Run {nothing} here.\n", encoding="utf-8")
        out = stage_brief.render(self.root, "plan", None, src=src)
        self.assertTrue(out.endswith("## Mode rules: in-session\n\nRun {nothing} here."), out[-80:])


MOVED = json.loads((Path(__file__).resolve().parents[1] / "fixtures/stage_brief/moved.json").read_text(encoding="utf-8"))
ONLY = {"team": payload(team=True), "workspace": payload(workspace={"current": None}), "sdd": payload(layout="sdd"),
        "ledger": payload(ledger=True), "native": payload(harness="claude"), "in-session": payload(harness="codex")}


class InventoryTests(StageCase):
    """Every mode rule that left a stage skill is in the brief of a config with that mode on, and only there."""

    def brief_with(self, stage, mode):
        with mock.patch("workflow_core.lifecycle_cli.state_payload", return_value=(ONLY[mode], 0)):
            return stage_brief.render(self.root, stage, None)

    def test_moved_rules_are_gone_from_the_skills(self):
        for entry in MOVED:
            with self.subTest(stage=entry["stage"], text=entry["text"][:60]):
                self.assertNotIn(entry["text"], (SRC / "skills" / entry["stage"] / "SKILL.md").read_text(encoding="utf-8"))

    def test_no_harness_or_workspace_wording_is_left_in_the_skills(self):
        for name in STAGES:
            text = (SRC / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for phrase in ("In a workspace", "natively", "in this session", "auto mode", "In team mode", "project.team",
                           "project.layout: sdd", "with the ledger"):
                with self.subTest(stage=name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_harness_rules_are_not_in_the_brief_of_the_other_harness_group(self):
        self.init()
        other = {"native": "in-session", "in-session": "native"}
        for entry in MOVED:
            if entry["mode"] in other:
                with self.subTest(stage=entry["stage"], mode=entry["mode"], text=entry["text"][:60]):
                    self.assertNotIn(entry["text"], self.brief_with(entry["stage"], other[entry["mode"]]))

    def test_moved_rules_are_in_the_brief_of_their_mode(self):
        self.init()
        for entry in MOVED:
            with self.subTest(stage=entry["stage"], mode=entry["mode"], text=entry["text"][:60]):
                self.assertIn(entry["text"], self.brief_with(entry["stage"], entry["mode"]))

    def test_moved_rules_are_not_in_a_solo_brief(self):
        self.init("claude")
        solo = {name: self.brief(name) for name in {entry["stage"] for entry in MOVED}}
        for entry in MOVED:
            if entry["mode"] in ("team", "workspace", "sdd", "ledger"):
                with self.subTest(stage=entry["stage"], mode=entry["mode"], text=entry["text"][:60]):
                    self.assertNotIn(entry["text"], solo[entry["stage"]])

    def test_team_brief_names_the_team_skill(self):
        self.init()
        for name in ("discuss", "plan", "orchestrate", "execute", "ship", "quick"):
            with self.subTest(stage=name):
                self.assertIn("`team` skill", self.brief_with(name, "team"))

    def test_the_router_brief_adds_team_rules_only_in_team_mode(self):
        # US-6
        self.init()
        team = self.brief_with("gin", "team")
        self.assertIn("## Mode rules: team", team)
        self.assertIn("gin team pending", team)
        solo = self.brief("gin")
        self.assertNotIn("## Mode rules: team", solo)
        self.assertNotIn("gin team pending", solo)


class CallCountTests(StageCase):
    EPIC = "ep-1"

    def children(self, *statuses):
        return {"argv": ["list", "--parent", self.EPIC],
                "stdout": [{"id": f"{self.EPIC}.{i}", "status": status} for i, status in enumerate(statuses, 1)]}

    def run_stage(self, rules):
        self.init()
        self.add("orchestration.ready", "wf-1", {"epic": self.EPIC})
        bin_dir = self.fake_bd(rules)
        self.brief("execute", "--workflow-id", "wf-1")
        return calls(bin_dir)

    def test_stage_brief_calls_bd_no_more_than_state(self):
        made = self.run_stage([self.children("open", "closed")])
        self.assertEqual(["list"], [call[1] for call in made])

    def test_stage_brief_calls_bd_twice_when_every_track_is_closed(self):
        made = self.run_stage([self.children("closed", "closed"),
                               {"argv": ["show"], "stdout": [{"id": self.EPIC, "status": "open", "comments": []}]}])
        self.assertEqual(["list", "show"], [call[1] for call in made])


if __name__ == "__main__":
    unittest.main()
