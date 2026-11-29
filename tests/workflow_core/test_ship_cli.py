"""`gin ship check`: every ship check in one read-only call, through the CLI on temporary repositories."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from workflow_core import hooks, task_markdown, team_host, worktrees
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEvent, WorkflowEventStore
from tests.workflow_core.specs_fixtures import ADDED_BLOCK, AUTH_SPEC, delta, write_activity
from tests.workflow_core.team_fixtures import LAUNCHER, SCRIPTS, fake_cli, path_with

LEDGER = SCRIPTS / "review-ledger.py"
WORKFLOW = "wf"
EPIC = "ep"
PLAN = ".planning/plans/2026-11-29-login.md"
PLAN_TEXT = "# Plan: Login\n\n## Integration\n\n- **Branch**: feat/login\n- **Merge strategy**: sequential\n"
REVIEWER = "reviewer:other:model"
HOOKED = "verify:\n  checks:\n    test: 'true'\n"
BA_TEAM = """team:
  host: github
  members:
    an@corp.com: {roles: [ba], login: an-ba}
    t@example.com: {roles: [be_dev], login: t-dev}
"""


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


class ShipCheckCase(unittest.TestCase):
    """A repository on `feat/login` whose workflow `wf` has the epic `ep` with two closed tracks."""

    config = ""

    def setUp(self):
        self.tmp = Path(os.path.realpath(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "app"
        self.root.mkdir()
        self.bin = self.tmp / "bin"  # fake CLIs ahead of any installed gin-qa or bd
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stdout": '{"findings": []}'}])
        path = mock.patch.dict(os.environ, path_with(self.bin))
        path.start()
        self.addCleanup(path.stop)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "T")
        self.write_config(self.config)
        self.write(".gitignore", ".agent-workflow/runtime/\n.planning/worktrees/\n")
        self.write("src/app.py", "print('v1')\n")
        self.commit("base")
        git(self.root, "checkout", "-q", "-b", "feat/login")
        self.write(PLAN, PLAN_TEXT)
        self.commit("docs: plan")
        self.task("create", "--id", EPIC, "--title", "Login", "--type", "epic")
        for number, title in enumerate(("API", "Form"), 1):
            self.task("create", "--parent", EPIC, "--title", title)
            self.task("close", f"{EPIC}.{number}", "--reason", "done")
        self.record(WORKFLOW)

    # helpers

    def write(self, relative: str, text: str, root: Path | None = None) -> Path:
        path = (root or self.root) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_config(self, extra: str) -> None:
        self.write(".agent-workflow/config.yaml", f"schema_version: '2.11'\n{extra}")

    def commit(self, message: str, root: Path | None = None) -> str:
        git(root or self.root, "add", "-A")
        git(root or self.root, "commit", "-q", "-m", message)
        return git(root or self.root, "rev-parse", "HEAD")

    def task(self, *argv: str):
        result = task_markdown.query(self.root, list(argv))
        self.assertIsNotNone(result, argv)
        return result

    def event(self, event_type: str, payload: dict, workflow: str = WORKFLOW, task_id: str | None = None,
              actor: str = "user") -> None:
        store = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl")
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.append(WorkflowEvent.create(event_type=event_type, workflow_id=workflow, payload=payload,
                                          task_id=task_id, actor=actor))

    def record(self, workflow: str) -> None:
        self.event("requirement.confirmed", {"evidence": ".planning/specs/2026-11-29-login-design.md"}, workflow)
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": PLAN}, workflow)
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, workflow)

    def check(self, *args: str, workflow: str | None = WORKFLOW, cwd: Path | None = None) -> tuple[int, str, str]:
        argv = ["ship", "check", "--repository", str(cwd or self.root), *args]
        if workflow:
            argv += ["--workflow-id", workflow]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv)
        return code, out.getvalue(), err.getvalue()

    def check_json(self, *args: str, **kwargs) -> tuple[int, dict]:
        code, out, err = self.check("--format", "json", *args, **kwargs)
        return code, json.loads(out)

    def step(self, payload: dict, name: str) -> dict:
        return next(step for step in payload["steps"] if step["name"] == name)

    def ledger(self, *args: str, cwd: Path | None = None) -> str:
        done = subprocess.run([sys.executable, str(LEDGER), *args], cwd=cwd or self.root, capture_output=True,
                              text=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        return done.stdout

    def approve(self, bead: str, relative: str, cwd: Path | None = None) -> str:
        """Commit one source change for `bead` and approve its review ledger; returns the approved commit."""
        cwd = cwd or self.root
        base = git(cwd, "rev-parse", "HEAD")
        self.ledger("init", "--bead-id", bead, "--repo-id", "r", "--repo-path", ".", "--review-ref",
                    f"refs/gin/review/{bead}", "--base-sha", base, "--actor-id", "w1", cwd=cwd)
        self.write(relative, f"# {bead}\n", cwd)
        git(cwd, "add", relative)
        git(cwd, "commit", "-q", "-m", f"feat: {bead}")
        approved = git(cwd, "rev-parse", "HEAD")
        self.ledger("checkpoint", "--bead-id", bead, "--repo-id", "r", "--commit-msg", "cp", "--actor-id", "w1",
                    cwd=cwd)
        self.ledger("transition-requested", "--bead-id", bead, "--to", "review-requested", "--actor-id", "w1",
                    cwd=cwd)
        started = self.ledger("start-review", "--bead-id", bead, "--actor-role", "reviewer", "--actor-id", REVIEWER,
                              cwd=cwd)
        lease = started.strip().split()[-1].rstrip(".")
        self.ledger("approve", "--bead-id", bead, "--actor-role", "reviewer", "--actor-id", REVIEWER,
                    "--lease-id", lease, cwd=cwd)
        self.ledger("render", "--bead-id", bead, cwd=cwd)
        git(cwd, "add", ".planning/reviews")
        git(cwd, "commit", "-q", "-m", f"docs(review): {bead} approved")
        return approved

    def track_worktree(self, number: int, topic: str = "login") -> Path:
        path = worktrees.create(self.root, f"{EPIC}.{number}", f"feat/{topic}-t{number}", "feat/login")
        self.write(f"src/t{number}.py", f"# track {number}\n", path)
        self.commit(f"feat: track {number}", path)
        return path

    def sdd_change(self, covered: bool) -> None:
        self.write("docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)
        self.write("docs/changes/ep-lockout/01-proposal.md", f"# Lockout\n\nEpic: {EPIC}\n")
        self.write("docs/changes/ep-lockout/02-spec-delta.md", delta(added=ADDED_BLOCK))
        self.write("docs/changes/ep-lockout/05-tests.md", "| TC | REQ | type | evidence |\n|---|---|---|---|\n")
        write_activity(self.root, name="lockout")
        if covered:
            self.write("tests/test_lockout.py", "def test_lock():  # REQ-AUTH-003\n    pass\n")
        self.commit("docs: lockout change")


class TestCheckSteps(ShipCheckCase):
    config = HOOKED

    def test_check_all_ok(self):
        hooks.install(self.root)
        code, out, err = self.check()
        self.assertEqual(0, code, out + err)
        names = [line.split(":")[0].split(" ", 1)[1] for line in out.splitlines() if line.split(" ")[0] in
                 ("ok", "warn", "skipped", "failed")]
        self.assertEqual(["gate", "hooks", "review waivers", "acceptance", "prep", "ledger", "sdd", "qa",
                          "lane plan", "pending", "pull request", "options"], names)
        self.assertNotIn("warn ", out)
        self.assertNotIn("failed ", out)
        self.assertIn("ok gate: implementation_complete satisfied", out)

    def test_check_fails_on_unmet_gate(self):
        self.task("reopen", f"{EPIC}.2")
        code, out, _ = self.check()
        self.assertEqual(1, code)
        self.assertIn("failed gate", out)
        self.assertIn(f"cause: open tracks of {EPIC}: {EPIC}.2", out)
        self.assertIn("done: none", out)
        self.assertIn("next: ", out)
        self.assertNotIn("hooks", out)

    def test_check_unknown_gate_exits_2(self):
        with mock.patch("workflow_core.lifecycle_cli._beads_json", lambda repo, argv: (None, "bd not found")):
            code, out, err = self.check()
        self.assertEqual(2, code)
        self.assertIn("bd not found", err)
        self.assertNotIn("ok gate", out)

    def test_check_hooks_only_warn(self):
        self.write_config("")
        code, out, _ = self.check()
        self.assertEqual(0, code)
        line = next(line for line in out.splitlines() if line.startswith("warn hooks"))
        self.assertIn("pre-push missing", line)
        self.assertIn("verify_commands is empty", line)
        self.assertIn("next: gin hooks install", out)
        self.assertIn("ok options", out)

    def test_check_lists_review_waivers(self):
        self.event("review.waived", {"reason": "docs only"}, task_id=f"{EPIC}.2", actor="lead@corp.com")
        code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "review waivers")
        self.assertEqual("warn", step["status"])
        for needle in (f"{EPIC}.2", "docs only", "lead@corp.com"):
            self.assertIn(needle, step["detail"])

    def test_check_lists_prep_beads(self):
        self.task("create", "--parent", EPIC, "--title", "Mockup", "--labels", "prep")
        self.task("close", f"{EPIC}.3", "--reason", "mockup agreed")
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "prep")
        self.assertEqual("warn", step["status"])
        self.assertIn(f"{EPIC}.3 Mockup closed without review (mockup agreed)", step["detail"])
        self.assertIn(f"{EPIC}.4 Spike closes at close-out", step["detail"])

    def test_check_writes_nothing(self):
        self.write_config(HOOKED + "artifacts:\n  layout: sdd\nproject:\n  rigor: easy\n")
        self.commit("chore: sdd layout")
        self.sdd_change(covered=True)
        tracks = [self.track_worktree(1), self.track_worktree(2)]

        def snapshot():
            trees = [self.root, *tracks]
            return {
                "heads": [git(path, "rev-parse", "HEAD") for path in trees],
                "index": [git(path, "ls-files", "-s") for path in trees],
                "status": [git(path, "status", "--porcelain", "--untracked-files=all") for path in trees],
                "refs": git(self.root, "for-each-ref"),
                "worktrees": git(self.root, "worktree", "list", "--porcelain"),
                "files": sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*")
                                if ".git" not in p.relative_to(self.root).parts[:1]),
                "tracker": {str(p): p.read_text(encoding="utf-8")
                            for p in sorted((self.root / ".planning/tasks").rglob("*.md"))},
                "events": (self.root / ".agent-workflow/runtime/events.jsonl").read_text(encoding="utf-8"),
            }

        before = snapshot()
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        detail = self.step(payload, "pending")["detail"]
        self.assertIn("feat/login-t1", detail)
        self.assertIn("archive ep-lockout", detail)
        self.assertEqual(before, snapshot())

    def test_base_not_found_exits_2(self):
        git(self.root, "branch", "-m", "main", "trunk")
        code, _, err = self.check()
        self.assertEqual(2, code)
        self.assertIn("pass --base <branch>", err)
        code, _, err = self.check("--base", "nope")
        self.assertEqual(2, code)
        self.assertIn("nope", err)
        code, payload = self.check_json("--base", "trunk")
        self.assertEqual((0, "trunk"), (code, payload["context"]["base"]))

    def test_base_from_the_plan(self):
        git(self.root, "branch", "release")
        self.write(PLAN, PLAN_TEXT + "- **Base**: release\n")
        self.commit("docs: plan names its base")
        code, payload = self.check_json()
        self.assertEqual((0, "release"), (code, payload["context"]["base"]))

    def test_base_from_the_plan_skips_fenced_code(self):
        git(self.root, "branch", "release")
        self.write(PLAN, PLAN_TEXT + "- **Base**: release\n\n```markdown\n- **Base**: nope\n## Other\n```\n")
        self.commit("docs: plan quotes an example")
        code, payload = self.check_json()
        self.assertEqual((0, "release"), (code, payload["context"]["base"]), payload)

    def test_check_from_a_linked_worktree(self):
        code, main = self.check_json()
        self.assertEqual(0, code, main)
        git(self.root, "checkout", "-q", "main")
        linked = self.tmp / "linked"
        git(self.root, "worktree", "add", "-q", str(linked), "feat/login")
        code, payload = self.check_json(cwd=linked)
        self.assertEqual(0, code, payload)
        self.assertEqual(str(linked), payload["context"].pop("worktree"))
        main["context"].pop("worktree")
        self.assertEqual(main["context"], payload["context"])
        self.assertEqual([(step["name"], step["status"]) for step in main["steps"]],
                         [(step["name"], step["status"]) for step in payload["steps"]])

    def test_default_workflow_id(self):
        self.record("default-workflow")
        code, payload = self.check_json(workflow=None)
        self.assertEqual(0, code)
        self.assertEqual(("default-workflow", EPIC), (payload["context"]["workflow_id"], payload["context"]["epic"]))
        self.assertEqual("ok", self.step(payload, "gate")["status"])

    def test_json_output_keys(self):
        done = subprocess.run([sys.executable, str(LAUNCHER), "ship", "check", "--repository", str(self.root),
                               "--workflow-id", WORKFLOW, "--format", "json"], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        payload = json.loads(done.stdout)
        self.assertEqual({"status", "subcommand", "context", "steps", "done", "options"}, set(payload))
        self.assertEqual(("ok", "check", []), (payload["status"], payload["subcommand"], payload["done"]))
        self.assertEqual({"workflow_id", "epic", "branch", "base", "worktree", "modes"}, set(payload["context"]))
        self.assertEqual(("feat/login", "main", str(self.root)),
                         (payload["context"]["branch"], payload["context"]["base"], payload["context"]["worktree"]))
        for step in payload["steps"]:
            self.assertEqual({"name", "status", "detail", "cause", "next"}, set(step))

    def test_usage_error_exits_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, cli_main(["ship", "check", "--format", "yaml"]))
            self.assertEqual(2, cli_main(["ship"]))


class TestAcceptance(ShipCheckCase):
    config = HOOKED + BA_TEAM

    def run_with_bd(self, comments: list) -> dict:
        tracks = [{"id": f"{EPIC}.1", "status": "closed", "labels": []},
                  {"id": f"{EPIC}.2", "status": "closed", "labels": []}]
        fake_cli(self.bin, "bd", [
            {"argv": ["list", "--parent", EPIC], "stdout": tracks},
            {"argv": ["show", EPIC], "stdout": [{"id": EPIC, "status": "in_progress", "issue_type": "epic"}]},
            {"argv": ["comments", EPIC], "stdout": comments},
        ])
        with mock.patch("workflow_core.tasks.backend", return_value="beads"), \
                mock.patch("workflow_core.lifecycle_cli.tasks_backend", return_value="beads"):
            code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        return self.step(payload, "acceptance")

    def test_check_warns_without_ba_acceptance(self):
        step = self.run_with_bd([{"text": "[gin learn] keep the form short"}])
        self.assertEqual("warn", step["status"])
        self.assertEqual(f"no BA acceptance ([gin accept]) on {EPIC}", step["detail"])
        step = self.run_with_bd([{"text": "[gin accept] matches the spec"}])
        self.assertEqual("ok", step["status"])

    def test_markdown_backend_skips_acceptance(self):
        code, payload = self.check_json()
        self.assertEqual(0, code)
        self.assertEqual("skipped", self.step(payload, "acceptance")["status"])


class TestLedger(ShipCheckCase):
    config = HOOKED + "project:\n  review_ledger: true\n"

    def setUp(self):
        super().setUp()
        for bead in (f"{EPIC}.1", f"{EPIC}.2"):
            self.task("reopen", bead)

    def close(self, *beads: str) -> None:
        for bead in beads:
            self.task("close", bead, "--reason", "done")

    def test_ledger_validates_every_closed_track_in_history(self):
        self.approve(f"{EPIC}.1", "src/api.py")
        self.approve(f"{EPIC}.2", "src/form.py")
        self.close(f"{EPIC}.1", f"{EPIC}.2")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "ledger")
        self.assertEqual("ok", step["status"])
        self.assertIn(f"{EPIC}.1, {EPIC}.2", step["detail"])
        (self.root / f".planning/reviews/{EPIC}.2/review.md").unlink()
        code, payload = self.check_json()
        self.assertEqual(1, code)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertIn(f"{EPIC}.2", step["detail"])
        self.assertIn("review.md is missing", step["cause"])

    def test_ledger_skips_prep_and_waived_tracks(self):
        self.write("src/docs.py", "# waived\n")
        self.commit("docs: waived track")
        self.event("review.waived", {"reason": "docs only"}, task_id=f"{EPIC}.1")
        self.approve(f"{EPIC}.2", "src/form.py")
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        self.close(f"{EPIC}.1", f"{EPIC}.2", f"{EPIC}.3")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        detail = self.step(payload, "ledger")["detail"]
        self.assertIn(f"{EPIC}.2", detail)
        self.assertNotIn(f"{EPIC}.1", detail)
        self.assertNotIn(f"{EPIC}.3", detail)

    def test_ledger_path_rule_before_integration(self):
        self.approve(f"{EPIC}.1", "src/api.py")
        self.approve(f"{EPIC}.2", "src/form.py")
        self.close(f"{EPIC}.1", f"{EPIC}.2")
        self.write(".planning/knowledge/login.md", "# Login\n")
        self.write(".planning/specs/2026-11-29-login-design.md", "# Login\n")
        self.commit("docs: knowledge")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.write("src/app.py", "print('after approval')\n")
        self.commit("fix: after approval")
        code, payload = self.check_json()
        self.assertEqual(1, code)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertIn("src/app.py", step["cause"])
        self.assertNotIn("knowledge", step["cause"])
        self.assertEqual(f"gin task reopen {EPIC}.2, then review again", step["next"])

    def merged_tracks(self, edit: bool) -> None:
        for number in (1, 2):
            path = worktrees.create(self.root, f"{EPIC}.{number}", f"feat/login-t{number}", "feat/login")
            self.approve(f"{EPIC}.{number}", f"src/t{number}.py", cwd=path)
        self.close(f"{EPIC}.1", f"{EPIC}.2")
        git(self.root, "merge", "-q", "--no-ff", "feat/login-t1", "-m", "merge track 1")
        if not edit:
            git(self.root, "merge", "-q", "--no-ff", "feat/login-t2", "-m", "merge track 2")
            return
        git(self.root, "merge", "-q", "--no-ff", "--no-commit", "feat/login-t2")
        self.write("src/app.py", "print('edited in the merge')\n")
        git(self.root, "add", "src/app.py")
        git(self.root, "commit", "-q", "-m", "merge track 2")

    def test_ledger_path_rule_after_a_clean_track_merge(self):
        self.merged_tracks(edit=False)
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("ok", self.step(payload, "ledger")["status"])

    def test_ledger_path_rule_sees_an_edit_inside_a_merge(self):
        self.merged_tracks(edit=True)
        code, payload = self.check_json()
        self.assertEqual(1, code)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertIn("src/app.py", step["cause"])
        self.assertNotIn("src/t1.py", step["cause"])


    def test_ledger_warns_without_an_approved_commit(self):
        self.close(f"{EPIC}.1", f"{EPIC}.2")
        passed = subprocess.CompletedProcess([], 0, "validated\n", "")
        with mock.patch("workflow_core.ship._review_ledger", return_value=passed):
            code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "ledger")
        self.assertEqual("warn", step["status"])
        self.assertIn(f"{EPIC}.1, {EPIC}.2", step["detail"])
        self.assertIn("path rule was not applied", step["detail"])


class TestLedgerOff(ShipCheckCase):
    def test_ledger_off_is_skipped(self):
        code, payload = self.check_json()
        self.assertEqual(0, code)
        self.assertEqual("skipped", self.step(payload, "ledger")["status"])


class TestSddAndQa(ShipCheckCase):
    def sdd(self, rigor: str) -> None:
        self.write_config(f"artifacts:\n  layout: sdd\nproject:\n  rigor: {rigor}\n  review_ledger: false\n")

    def test_sdd_missing_req_by_rigor(self):
        self.sdd_change(covered=False)
        for rigor, code, status in (("easy", 0, "warn"), ("standard", 1, "failed"), ("strict", 1, "failed")):
            with self.subTest(rigor=rigor):
                self.sdd(rigor)
                found, payload = self.check_json()
                self.assertEqual(code, found, payload)
                step = self.step(payload, "sdd")
                self.assertEqual(status, step["status"])
                self.assertIn("REQ-AUTH-003", step["detail"] + step["cause"])

    def test_sdd_duplicate_base_id_names_renumber(self):
        self.sdd_change(covered=True)
        git(self.root, "checkout", "-q", "main")
        self.write("docs/specs/auth/spec.md", AUTH_SPEC + "\n" + ADDED_BLOCK)
        self.commit("feat: another lockout on main")
        git(self.root, "checkout", "-q", "feat/login")
        self.sdd("easy")
        code, payload = self.check_json()
        self.assertEqual(1, code)
        step = self.step(payload, "sdd")
        self.assertEqual("gin specs renumber, then run the check again", step["next"])

    def test_qa_exit_2_is_skipped(self):
        self.sdd_change(covered=True)
        self.sdd("standard")
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stderr": "no QA home\n", "exit": 2}])
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "qa")
        self.assertEqual("skipped", step["status"])
        self.assertIn("no QA home", step["detail"])

    def test_qa_exit_1_fails(self):
        self.sdd_change(covered=True)
        self.sdd("standard")
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stdout": '{"findings": ["TC-1 stale"]}',
                                       "exit": 1}])
        code, payload = self.check_json()
        self.assertEqual(1, code)
        self.assertIn("TC-1 stale", self.step(payload, "qa")["cause"])

    def test_qa_without_the_sdd_layout_is_skipped(self):
        code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "qa")
        self.assertEqual("skipped", step["status"])
        self.assertIn("QA check", step["detail"])


class TestPendingAndOptions(ShipCheckCase):
    def test_pending_lists_track_branches_in_plan_order(self):
        for number in (10, 2, 1):
            self.track_worktree(number)
        worktrees.create(self.root, "other.1", "feat/other-t1", "feat/login")
        git(self.root, "merge", "-q", "--no-ff", "feat/login-t1", "-m", "merge track 1")
        code, payload = self.check_json()
        self.assertEqual(0, code)
        detail = self.step(payload, "pending")["detail"]
        self.assertEqual("merge feat/login-t2 into feat/login; merge feat/login-t10 into feat/login", detail)

    def test_pending_topic_from_the_current_branch(self):
        self.write(PLAN, PLAN_TEXT.replace("feat/login", "login"))
        self.commit("docs: plan names a bare branch")
        self.track_worktree(1)
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("merge feat/login-t1 into feat/login", self.step(payload, "pending")["detail"])

    def test_pending_topic_unknown(self):
        self.write(PLAN, PLAN_TEXT.replace("feat/login", "login"))
        self.commit("docs: plan names a bare branch")
        self.track_worktree(1)
        git(self.root, "branch", "-m", "feat/login", "login")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "pending")
        self.assertEqual("warn", step["status"])
        self.assertIn("topic is unknown", step["detail"])

    def test_options_named_branch(self):
        code, out, _ = self.check()
        self.assertEqual(0, code)
        for line in ("1. Merge back to main locally", "2. Push and create a Pull Request", "3. Keep the branch as-is",
                     "4. Discard this work"):
            self.assertIn(f"  {line}", out)
        _, payload = self.check_json()
        self.assertEqual(["merge", "pr", "keep", "discard"], [item["option"] for item in payload["options"]])
        self.assertIn(f"worktree {self.root}", self.step(payload, "options")["detail"])

    def test_options_detached_head(self):
        git(self.root, "checkout", "-q", "--detach")
        code, payload = self.check_json()
        self.assertEqual(0, code)
        self.assertEqual("", payload["context"]["branch"])
        self.assertEqual(["1. Push as new branch and create a PR", "2. Keep as-is", "3. Discard"],
                         [item["line"] for item in payload["options"]])
        self.assertEqual("skipped", self.step(payload, "pull request")["status"])

    def test_pull_request_merged_names_close(self):
        git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")
        url = "https://github.com/org/app/pull/7"
        found = team_host.PrInfo(url, "merged", True, "m" * 40, "", "", (), ())
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found) as asked:
            code, payload = self.check_json()
        self.assertEqual(0, code)
        asked.assert_called_once_with("github", "feat/login", self.root)
        step = self.step(payload, "pull request")
        self.assertEqual((f"{url} (merged)", f"gin ship close --evidence {url}"), (step["detail"], step["next"]))

    def test_pull_request_host_unavailable_is_skipped(self):
        git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")
        with mock.patch("workflow_core.team_host.pr_for_branch",
                        side_effect=team_host.HostCliMissing("gh is not installed")):
            code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "pull request")
        self.assertEqual("skipped", step["status"])
        self.assertIn("gh is not installed", step["detail"])


if __name__ == "__main__":
    unittest.main()
