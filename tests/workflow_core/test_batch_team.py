"""`gin batch prepare` in team mode: the runner's `technical`, the `spec/<topic>` and `plan/<topic>` branches of a gate
with a policy, the plan branch from `origin/<default>` after the spec pull request merged, and the `spec_pr` and
`plan_pr` steps read from the `[gin batch] <stage>: pr <url>` comments. The fragment test needs no `bd`."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import TEAM, fake_cli, gh_pr, init_beads, run_cli_in_process  # noqa: E402
from test_batch_prepare import SKILLS, SPEC_PATH, PLAN_PATH, TQ_SECTION, commit_on, plan_file, run, spec_text  # noqa: E402
from test_orchestrate import git, make_template  # noqa: E402
from workflow_core import batch, checkout, orchestrate, worktrees  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/templates/stage"
PR = "https://github.com/org/app/pull/7"
SPEC = SPEC_PATH  # the spec of topic `x`
CONFIRMED_SPEC = "{spec}" + TQ_SECTION.format(decision="  Decision: flock\n")


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class TeamPrepare(unittest.TestCase):
    """One team repository per test, copied from a template built once, with a bare `origin` holding `main`."""

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        root = make_template(Path(cls._templates.name) / "repo", "providers.task_tracking=beads")
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("clarify:\n  max_questions: 5\n" + TEAM.format(host="github"))
        git(root, "commit", "-q", "-am", "team")
        init_beads(root)
        cls.template = root

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        self.root = base / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        (self.root / ".agent-workflow/executables.local.yaml").unlink(missing_ok=True)  # gh from PATH: the fake
        origin = base / "origin.git"
        git(base, "init", "-q", "--bare", "-b", "main", str(origin))
        git(self.root, "remote", "add", "origin", str(origin))
        git(self.root, "push", "-q", "origin", "main")
        self.member("binh@corp.com")
        self.bin = base / "bin"
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CODE_DISABLE_WORKFLOWS"}
        environment["PATH"] = f"{self.bin}{os.pathsep}{environment.get('PATH', '')}"
        patcher = mock.patch.dict(os.environ, {**environment, "CLAUDE_CONFIG_DIR": directory.name}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    # helpers

    def member(self, email: str) -> None:
        git(self.root, "config", "user.email", email)

    def tracker(self, *argv: str):
        return orchestrate._tracker(self.root, list(argv))

    def epic(self, title: str) -> str:
        made = self.tracker("create", title, "-t", "epic", "-d", "Do the thing.", "-p", "2",
                            "--labels", "kind:capability")
        return (made[0] if isinstance(made, list) else made)["id"]

    def comment(self, bead: str, text: str) -> None:
        self.tracker("comments", "add", bead, text)

    def labels(self, bead: str) -> list[str]:
        shown = self.tracker("show", bead)
        return sorted((shown[0] if isinstance(shown, list) else shown).get("labels") or [])

    def confirm(self, bead: str) -> None:
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
                event_type="requirement.confirmed", workflow_id=bead, payload={"evidence": PR}))

    def prepare(self, stage: str, *ids: str) -> dict:
        code, out, err = run(self.root, "--stage", stage, *ids, "--skills", str(SKILLS), "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def policy(self, old: str, new: str) -> None:
        config = self.root / ".agent-workflow/config.yaml"
        text = config.read_text(encoding="utf-8")
        self.assertIn(old, text)
        config.write_text(text.replace(old, new), encoding="utf-8")

    def branch_of(self, worktree: Path) -> str:
        return git(worktree, "rev-parse", "--abbrev-ref", "HEAD")

    def merged_spec(self, title: str) -> tuple[str, Path]:
        """A confirmed epic whose spec is on `spec/x`, checked out at its worktree, and merged into `origin/main`
        on the host only: this clone's `origin/main` still points at the old `main`."""
        epic = self.epic(title)
        commit_on(self.root, "spec/x", SPEC, CONFIRMED_SPEC.format(spec=spec_text(epic)))
        spec_tree = worktrees.checkout(self.root, epic, "spec/x")
        old = git(self.root, "rev-parse", "main")
        git(self.root, "push", "-q", "origin", "spec/x:main")
        git(self.root, "update-ref", "refs/remotes/origin/main", old)
        self.confirm(epic)
        return epic, spec_tree

    # tests

    def test_non_technical_runner_gets_technical_false(self):
        analyst = self.epic("Analyst epic")
        developer = self.epic("Developer epic")
        self.member("an@corp.com")
        [entry] = self.prepare("spec", analyst)["draft"]
        self.assertIs(entry["technical"], False)
        self.member("binh@corp.com")
        [entry] = self.prepare("spec", developer)["draft"]
        self.assertIs(entry["technical"], True)
        self.member("nobody@corp.com")
        code, out, err = run(self.root, "--stage", "spec", self.epic("Stranger"), "--skills", str(SKILLS))
        self.assertEqual((code, out, err), (2, "", "error: git user.email nobody@corp.com is not in team.members\n"))

    def test_spec_branch_with_policy_and_feat_without(self):
        with_policy = self.epic("With policy")
        [entry] = self.prepare("spec", with_policy)["draft"]
        self.assertEqual(entry["branch"], "spec/with-policy")
        self.assertEqual(self.branch_of(Path(entry["worktree"])), "spec/with-policy")
        git(self.root, "branch", "plan/taken-topic")  # another epic's plan branch takes the topic
        [entry] = self.prepare("spec", self.epic("Taken topic"))["draft"]
        self.assertEqual(entry["branch"], "spec/taken-topic-2")
        # US-5: a team without a requirement_confirmed policy gets the solo flow for specs
        self.policy("requirement_confirmed: [ba, be_lead, fe_lead]", "requirement_confirmed: []")
        without = self.epic("Without policy")
        [entry] = self.prepare("spec", without)["draft"]
        self.assertEqual(entry["branch"], "feat/without-policy")
        self.assertEqual(self.branch_of(Path(entry["worktree"])), "feat/without-policy")

    def test_plan_branch_from_default_after_spec_merge(self):
        epic, spec_tree = self.merged_spec("Merged spec")
        local_main = git(self.root, "rev-parse", "main")
        payload = self.prepare("plan", epic)
        self.assertEqual(payload["failed"], [])
        [entry] = payload["draft"]
        worktree = Path(entry["worktree"])
        self.assertEqual((entry["step"], entry["branch"], worktree), ("plan_draft", "plan/x", spec_tree.resolve()))
        self.assertEqual(self.branch_of(worktree), "plan/x")
        merged = git(self.root, "rev-parse", "origin/main")
        self.assertNotEqual(merged, local_main)
        self.assertEqual(git(worktree, "rev-parse", "HEAD"), merged)
        self.assertTrue((worktree / SPEC).is_file())
        self.assertNotIn("spec/x", [tree.branch for tree in checkout.worktrees(self.root)])
        self.assertIn(batch.DRAFTING, self.labels(epic))
        # without a plan_approved policy the plan stays on the solo branch
        self.policy("plan_approved: area_lead", "plan_approved: []")
        solo = self.epic("Solo plan")
        commit_on(self.root, "feat/solo", ".planning/specs/2026-01-01-solo-design.md",
                  CONFIRMED_SPEC.format(spec=spec_text(solo)))
        self.confirm(solo)
        [entry] = self.prepare("plan", solo)["draft"]
        self.assertEqual(entry["branch"], "feat/solo")

    def test_plan_stays_on_feat_when_spec_had_no_policy(self):
        # the spec went through the solo flow on feat/<topic>; plan_approved keeps its default policy
        self.policy("requirement_confirmed: [ba, be_lead, fe_lead]", "requirement_confirmed: []")
        epic = self.epic("Solo spec")
        [entry] = self.prepare("spec", epic)["draft"]
        self.assertEqual(entry["branch"], "feat/solo-spec")
        spec_tree = Path(entry["worktree"])
        path = ".planning/specs/2026-01-01-solo-spec-design.md"
        (spec_tree / path).parent.mkdir(parents=True, exist_ok=True)
        (spec_tree / path).write_text(CONFIRMED_SPEC.format(spec=spec_text(epic)), encoding="utf-8")
        git(spec_tree, "add", path)
        git(spec_tree, "commit", "-q", "-m", "spec")
        self.tracker("update", epic, "--remove-label", batch.DRAFTING)  # the spec run closed
        self.confirm(epic)
        payload = self.prepare("plan", epic)
        self.assertEqual(payload["failed"], [])
        [entry] = payload["draft"]
        self.assertEqual((entry["step"], entry["branch"], Path(entry["worktree"])),
                         ("plan_draft", "feat/solo-spec", spec_tree.resolve()))
        self.assertEqual(self.branch_of(spec_tree), "feat/solo-spec")
        self.assertTrue((spec_tree / path).is_file())
        self.assertNotIn("plan/solo-spec", git(self.root, "branch", "--list", "plan/*"))

    def test_dirty_spec_worktree_fails_the_epic(self):
        epic, spec_tree = self.merged_spec("Dirty spec")
        (spec_tree / "notes.txt").write_text("unsaved work\n", encoding="utf-8")
        payload = self.prepare("plan", epic)
        self.assertEqual(payload["failed"],
                         [{"epic": epic, "cause": f"spec worktree .planning/worktrees/{epic} has uncommitted changes"}])
        self.assertEqual((payload["draft"], payload["pending"]), ([], []))
        self.assertEqual(self.branch_of(spec_tree), "spec/x")
        self.assertTrue((spec_tree / "notes.txt").is_file())
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_fetch_failure_fails_the_epic(self):
        epic, spec_tree = self.merged_spec("No origin")
        git(self.root, "remote", "set-url", "origin", str(self.root.parent / "missing.git"))
        [failed] = self.prepare("plan", epic)["failed"]
        self.assertEqual(failed["epic"], epic)
        self.assertTrue(failed["cause"].startswith("git fetch origin main: "), failed["cause"])
        self.assertEqual(self.branch_of(spec_tree), "spec/x")
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_spec_pr_step_from_comment(self):
        epic = self.epic("Sent spec")
        commit_on(self.root, "spec/x", SPEC, spec_text(epic))
        self.comment(epic, f"[gin batch] spec: pr {PR}")
        payload = self.prepare("spec", epic)
        [entry] = payload["pending"]
        self.assertEqual((entry["step"], entry["branch"], entry["file"], entry["pr"]), ("spec_pr", "spec/x", SPEC, PR))
        self.assertEqual(payload["draft"], [])
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        code, out, _ = run(self.root, "--stage", "spec", "--suggest", "--json")
        self.assertEqual([(item["epic"], item["step"]) for item in json.loads(out)["suggestions"]], [(epic, "spec_pr")])

    def test_plan_pr_step_from_comment(self):
        epic = self.epic("Sent plan")
        commit_on(self.root, "plan/x", SPEC, CONFIRMED_SPEC.format(spec=spec_text(epic)))
        commit_on(self.root, "plan/x", PLAN_PATH, plan_file(epic))
        self.confirm(epic)
        self.comment(epic, f"[gin batch] plan: pr {PR}")
        payload = self.prepare("plan", epic)
        [entry] = payload["pending"]
        self.assertEqual((entry["step"], entry["branch"], entry["file"], entry["pr"]),
                         ("plan_pr", "plan/x", PLAN_PATH, PR))
        self.assertEqual(self.branch_of(Path(entry["worktree"])), "plan/x")
        self.assertEqual((payload["draft"], payload["failed"]), ([], []))

    def test_unmerged_spec_pr_stays_with_missing_approvals(self):
        epic = self.epic("Open spec pr")
        commit_on(self.root, "spec/x", SPEC, spec_text(epic))
        [entry] = self.prepare("spec", epic)["pending"]
        self.assertEqual(entry["step"], "spec_review")
        worktree = Path(entry["worktree"])
        self.comment(epic, f"[gin batch] spec: pr {PR}")
        fake_cli(self.bin, "gh", [{"argv": ["pr", "view", PR],
                                   "stdout": gh_pr(PR, state="OPEN", author="an-ba", files=[SPEC])}])
        recorded = run_cli_in_process(worktree, "record", "requirement-confirmed", "--evidence", PR,
                                      "--workflow-id", epic)
        self.assertEqual(recorded.returncode, 1, recorded.stdout + recorded.stderr)
        self.assertIn("PR is open, not merged", recorded.stderr)
        self.assertIn("missing approval from one of ba, be_lead, fe_lead", recorded.stderr)
        [entry] = self.prepare("spec", epic)["pending"]
        self.assertEqual((entry["step"], entry["pr"]), ("spec_pr", PR))
        code, out, _ = run(self.root, "--stage", "spec", epic)
        self.assertEqual((code, out), (0, f"{epic}: spec_pr\n"))


class Fragments(unittest.TestCase):
    def test_team_fragments_name_the_team_skill(self):
        discuss = (TEMPLATES / "batch-discuss.team.md").read_text(encoding="utf-8")
        plan = (TEMPLATES / "batch-plan.team.md").read_text(encoding="utf-8")
        for name, text in (("batch-discuss", discuss), ("batch-plan", plan)):
            with self.subTest(fragment=name):
                self.assertIn("`team` skill", text)
                self.assertIn("gin record", text)
        self.assertIn('"[gin batch] spec: pr <url>"', discuss)
        self.assertIn("gin record requirement-confirmed --evidence <url>", discuss)
        self.assertIn('"[gin batch] plan: pr <url>"', plan)
        self.assertIn("gin record plan-approved --evidence <url>", plan)
        self.assertIn("/gin:orchestrate <epic>", plan)
        self.assertIn("/gin:schedule", plan)


if __name__ == "__main__":
    unittest.main()
