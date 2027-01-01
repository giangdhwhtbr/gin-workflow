"""`gin ship`: the checks, and the merge, keep, and discard options, through the CLI on temporary repositories."""

from __future__ import annotations

import contextlib
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from workflow_core import hooks, reviewer, ship, task_markdown, team_host, worktrees
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEvent, WorkflowEventStore
from workflow_core.models import EffectiveConfig
from tests.workflow_core.specs_fixtures import ADDED_BLOCK, AUTH_SPEC, delta, write_activity
from tests.workflow_core.team_fixtures import LAUNCHER, SCRIPTS, calls, fake_cli, path_with

LEDGER = SCRIPTS / "review-ledger.py"
WORKFLOW = "wf"
EPIC = "ep"
PLAN = ".planning/plans/2026-11-29-login.md"
PLAN_TEXT = "# Plan: Login\n\n## Integration\n\n- **Branch**: feat/login\n- **Merge strategy**: sequential\n"
REVIEWER = "reviewer:other:model"
HOOKED = "verify:\n  checks:\n    test: 'true'\n"
# The suite writes to stdout, which `gin ship merge --format json` keeps for the JSON object.
SUITE = "verify:\n  checks:\n    test: 'echo suite-output'\n"
APPLYING = ("integrate", "archive", "ledger cleanup", "evidence", "base", "merge", "cleanup", "close out")
LEDGER_CLEANUP = f"chore(reviews): remove the review ledgers of {EPIC}"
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
        for host in ("gh", "glab", "gt", "aws", "tea"):  # a test without its own fake never reaches a real host
            fake_cli(self.bin, host, [])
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
              actor: str = "user", timestamp: str | None = None) -> None:
        store = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl")
        store.path.parent.mkdir(parents=True, exist_ok=True)
        store.append(WorkflowEvent.create(event_type=event_type, workflow_id=workflow, payload=payload,
                                          task_id=task_id, actor=actor, timestamp=timestamp))

    def record(self, workflow: str) -> None:
        self.event("requirement.confirmed", {"evidence": ".planning/specs/2026-11-29-login-design.md"}, workflow)
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": PLAN}, workflow)
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, workflow)

    def ship(self, subcommand: str, *args: str, workflow: str | None = WORKFLOW, cwd: Path | None = None
             ) -> tuple[int, str, str]:
        argv = ["ship", subcommand, "--repository", str(cwd or self.root), *args]
        if workflow:
            argv += ["--workflow-id", workflow]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv)
        return code, out.getvalue(), err.getvalue()

    def ship_json(self, subcommand: str, *args: str, **kwargs) -> tuple[int, dict]:
        code, out, err = self.ship(subcommand, "--format", "json", *args, **kwargs)
        return code, json.loads(out)

    def check(self, *args: str, **kwargs) -> tuple[int, str, str]:
        return self.ship("check", *args, **kwargs)

    def check_json(self, *args: str, **kwargs) -> tuple[int, dict]:
        return self.ship_json("check", *args, **kwargs)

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


class TestBranchReview(ShipCheckCase):
    def self_checked(self, track: str = f"{EPIC}.1", mode: str = "self_check") -> None:
        self.event("review.completed", {"task_id": track, "scope": "track", "mode": mode, "spec": "approved",
                                        "code": "approved", "cycle": 1, "actor": "w1", "head": "0" * 40},
                   task_id=track)

    def branch_event(self, head: str | None = None, code: str = "approved") -> None:
        self.event("review.completed", {"task_id": None, "scope": "branch", "mode": "independent", "spec": "approved",
                                        "code": code, "cycle": 1, "actor": "rev", "head": head or git(
                                            self.root, "rev-parse", "feat/login")})

    def test_branch_review_not_needed_without_a_self_check(self):
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn("ok branch review: not needed", out)
        self.self_checked(mode="independent")
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn("ok branch review: not needed", out)

    def test_branch_review_fails_without_a_branch_event(self):
        self.self_checked()
        code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertIn("failed branch review: needed: ep.1 self-checked", out)
        self.assertIn("no branch review at", out)
        self.assertIn("gin reviewer record --branch", out)
        self.assertIn(f"--workflow-id {WORKFLOW}", out)

    def test_branch_review_passes_at_the_current_head(self):
        self.self_checked()
        self.branch_event()
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn("ok branch review: approved at", out)

    def test_branch_review_fails_after_a_new_commit(self):
        self.self_checked()
        self.branch_event()
        self.write("src/app.py", "print('v2')\n")
        self.commit("feat: later")
        code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertIn("the branch has moved", out)

    def test_branch_review_fails_on_changes_requested(self):
        self.self_checked()
        self.branch_event(code="changes_requested")
        code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertIn("requested changes", out)

    def test_branch_review_ignores_a_self_check_of_another_epic(self):
        self.self_checked("other.1")
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn("ok branch review: not needed", out)

    def test_branch_review_wants_pending_track_branches_merged(self):
        self.self_checked()
        self.track_worktree(1)
        code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertIn("track branches are not merged into feat/login: feat/login-t1", out)

    def test_branch_review_writes_nothing(self):
        self.self_checked()
        log = self.root / ".agent-workflow/runtime/events.jsonl"

        def snapshot():
            return (git(self.root, "rev-parse", "HEAD"), git(self.root, "status", "--porcelain"),
                    git(self.root, "for-each-ref"), log.read_bytes())

        before = snapshot()
        code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertEqual(before, snapshot())

    def test_branch_review_matches_by_commit_not_workflow(self):
        self.self_checked()
        self.event("review.completed", {"task_id": None, "scope": "branch", "mode": "independent", "spec": "approved",
                                        "code": "approved", "cycle": 1, "actor": "rev",
                                        "head": git(self.root, "rev-parse", "feat/login")}, workflow="other-wf")
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn("ok branch review: approved at", out)

    def test_branch_review_fails_when_the_feature_branch_is_missing(self):
        self.self_checked()
        with mock.patch.object(ship, "_feature", return_value="feat/gone"):
            code, out, _ = self.check()
        self.assertEqual(1, code, out)
        self.assertIn("feature branch feat/gone does not exist", out)

    def test_branch_review_route_follows_the_harness(self):
        self.self_checked()
        for config, expected, absent in (
                ("# unset\n", "--implementer <provider> --model <model> --json", "--effort"),
                ("harness: claude\n", "--implementer claude --model haiku --effort low --json", None),
                ("harness: antigravity\n", "--implementer antigravity --model provider_default --json", "--effort")):
            expected = f"gin reviewer --branch --base main --workflow-id {WORKFLOW} {expected}"
            with self.subTest(config=config):
                self.write_config(config)
                self.commit("chore: config")
                self.branch_event(head="1" * 40)
                code, payload = self.check_json()
                self.assertEqual(1, code, payload)
                step = self.step(payload, "branch review")
                self.assertIn(expected, step["next"])
                if absent:
                    self.assertNotIn(absent, step["next"])

    def test_next_can_be_followed_after_the_merge(self):
        """Issue #69: the commands of `next:` end in a passing step once the feature is merged and HEAD is elsewhere."""
        self.write_config("harness: claude\n")
        self.write("src/app.py", "print('v2')\n")
        self.commit("feat: change the code")
        feature_tip = git(self.root, "rev-parse", "feat/login")
        self.self_checked()
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--no-ff", "-m", "Merge feat/login", "feat/login")
        before_merge = git(self.root, "rev-parse", "main^1")
        git(self.root, "checkout", "-q", "-b", "chore/x")
        self.write("docs/note.md", "note\n")
        self.commit("chore: note")
        code, payload = self.check_json()
        self.assertEqual(1, code, payload)
        step = self.step(payload, "branch review")
        self.assertIn(f"review {before_merge}...feat/login", step["next"])
        route = re.search(r'"gin reviewer ([^"]*)"', step["next"]).group(1)
        record = re.search(r"then gin reviewer record ([^,]*),", step["next"]).group(1)

        def run(*argv: str) -> tuple[int, str]:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cli_main(["reviewer", *argv, "--repository", str(self.root)])
            return code, out.getvalue() + err.getvalue()

        generated = EffectiveConfig({"schema_version": "2.9", "harness": "claude", "routing": {"review": {}}}, self.root)
        with mock.patch.object(reviewer, "load_effective_config", return_value=generated):
            code, out = run(*shlex.split(route))
        self.assertEqual(0, code, out)
        routed = json.loads(out)
        self.assertEqual("independent", routed["mode"])
        self.assertEqual("non-docs files changed", routed["reason"])
        words = shlex.split(record)
        for placeholder, value in (("<verdict>", "approved"), ("<actor_id>", routed["routes"][0]["actor_id"])):
            words = [value if word == placeholder else word for word in words]
        with mock.patch.object(reviewer, "load_effective_config", return_value=generated):
            code, out = run("record", *words)
        self.assertEqual(0, code, out)
        code, out, _ = self.check()
        self.assertEqual(0, code, out)
        self.assertIn(f"ok branch review: approved at {feature_tip}", out)

    def next_of(self) -> str:
        code, payload = self.check_json()
        self.assertEqual(1, code, payload)
        return self.step(payload, "branch review")["next"]

    def test_next_names_the_base_for_an_unmerged_and_a_squash_merged_branch(self):
        self.self_checked()
        self.assertIn("review main...feat/login with", self.next_of())
        self.assertIn("--base main --workflow-id", self.next_of())
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--squash", "feat/login")
        git(self.root, "commit", "-q", "-m", "feat: login")
        next_step = self.next_of()
        self.assertIn("review main...feat/login with", next_step)
        self.assertIn("--base main --workflow-id", next_step)

    def test_next_has_a_placeholder_after_a_fast_forward(self):
        self.self_checked()
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--ff-only", "feat/login")
        self.assertIn("review <commit before the feature>...feat/login with", self.next_of())
        self.write("src/later.py", "x = 1\n")
        self.commit("feat: later")
        self.assertIn("review <commit before the feature>...feat/login with", self.next_of())

    def test_branch_review_in_the_json_output(self):
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual({"name", "status", "detail", "cause", "next"}, set(self.step(payload, "branch review")))


class TestCheckSteps(ShipCheckCase):
    config = HOOKED

    def test_check_all_ok(self):
        hooks.install(self.root)
        code, out, err = self.check()
        self.assertEqual(0, code, out + err)
        names = [line.split(":")[0].split(" ", 1)[1] for line in out.splitlines() if line.split(" ")[0] in
                 ("ok", "warn", "skipped", "failed")]
        self.assertEqual(["gate", "hooks", "review waivers", "acceptance", "prep", "ledger", "sdd", "qa",
                          "parity", "lane plan", "branch review", "pending", "pull request", "options"], names)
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

    def test_base_from_the_plan_after_a_nested_fence(self):
        git(self.root, "branch", "release")
        nested = "# Plan: Login\n\n```\n```bash\ngin ship\n```\n```\n\n"
        self.write(PLAN, PLAN_TEXT.replace("# Plan: Login\n\n", nested) + "- **Base**: release\n")
        self.commit("docs: plan quotes a nested example")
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


    def test_ledger_excludes_a_waived_track_in_a_worktree(self):
        waived = worktrees.create(self.root, f"{EPIC}.1", "feat/login-t1", "feat/login")
        self.write("src/t1.py", "# waived\n", waived)
        self.commit("feat: waived track", waived)
        self.event("review.waived", {"reason": "docs only"}, task_id=f"{EPIC}.1")
        approved = worktrees.create(self.root, f"{EPIC}.2", "feat/login-t2", "feat/login")
        self.approve(f"{EPIC}.2", "src/t2.py", cwd=approved)
        self.close(f"{EPIC}.1", f"{EPIC}.2")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("ok", self.step(payload, "ledger")["status"])

    def waived_after_the_approval(self, head: bool | str) -> None:
        """ep.2 approved; then ep.1, a waived track, commits straight on feat/login and is waived at that commit
        (`head` True), with no commit (False), or with the text `head`."""
        self.approve(f"{EPIC}.2", "src/form.py")
        self.write("src/t1.py", "# waived\n")
        self.commit("feat: waived track")
        head = git(self.root, "rev-parse", "HEAD") if head is True else head
        self.event("review.waived", {"reason": "spike", **({"head": head} if head else {})}, task_id=f"{EPIC}.1")
        self.close(f"{EPIC}.1", f"{EPIC}.2")

    def test_ledger_counts_the_waiver_commit_as_approved(self):
        self.waived_after_the_approval(head=True)
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("ok", self.step(payload, "ledger")["status"])
        self.write("src/app.py", "print('after the waiver')\n")
        self.commit("fix: after the waiver")
        code, payload = self.check_json()
        self.assertEqual(1, code)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertEqual("changed after approval: src/app.py", step["cause"])

    def test_ledger_judges_a_waived_track_whose_waiver_names_no_commit(self):
        self.waived_after_the_approval(head=False)
        code, payload = self.check_json()
        self.assertEqual(1, code)
        self.assertEqual("changed after approval: src/t1.py", self.step(payload, "ledger")["cause"])

    def test_ledger_judges_a_waived_track_whose_commit_this_repository_lacks(self):
        self.waived_after_the_approval(head="b" * 40)
        code, payload = self.check_json()
        self.assertEqual(1, code)
        self.assertEqual("changed after approval: src/t1.py", self.step(payload, "ledger")["cause"])

    def test_ledger_ignores_a_waiver_head_that_is_no_commit_hash(self):
        self.waived_after_the_approval(head="HEAD")
        code, payload = self.check_json()
        self.assertEqual(1, code)
        self.assertEqual("changed after approval: src/t1.py", self.step(payload, "ledger")["cause"])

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
    def sdd(self, rigor: str, qa_check: str = "") -> None:
        self.write_config(f"artifacts:\n  layout: sdd\nproject:\n  rigor: {rigor}\n  review_ledger: false\n"
                          f"{'  qa_check: ' + qa_check + chr(10) if qa_check else ''}")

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

    def test_sdd_standalone_bead_without_a_change_folder_is_skipped(self):
        self.write("docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)
        self.commit("docs: auth spec")
        self.sdd("standard")
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/login"}, "solo")
        code, payload = self.check_json(workflow="solo")
        self.assertEqual(0, code, payload)
        step = self.step(payload, "sdd")
        self.assertEqual(("skipped", "standalone bead without a change folder"), (step["status"], step["detail"]))

    def test_qa_exit_2_is_skipped(self):
        self.sdd_change(covered=True)
        self.sdd("standard")
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stderr": "no QA home\n", "exit": 2}])
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "qa")
        self.assertEqual("skipped", step["status"])
        self.assertIn("no QA home", step["detail"])

    def stale_cases(self, exit_code: int = 1) -> None:
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stdout": '{"findings": ["TC-1 stale"]}',
                                       "exit": exit_code}])

    def test_qa_exit_1_fails(self):
        for mode in ("", "block"):
            with self.subTest(mode=mode):
                self.sdd_change(covered=True)
                self.sdd("standard", mode)
                self.stale_cases()
                code, payload = self.check_json()
                self.assertEqual(1, code)
                step = self.step(payload, "qa")
                self.assertEqual("failed", step["status"])
                self.assertIn("TC-1 stale", step["cause"])
                self.assertEqual("fix the missing or stale cases, then run gin ship check again", step["next"])

    def test_qa_off_skips_without_running_gin_qa(self):
        for value in ("off", '"off"'):
            with self.subTest(value=value):
                self.sdd_change(covered=True)
                self.sdd("standard", value)
                self.stale_cases()
                code, payload = self.check_json()
                self.assertEqual(0, code, payload)
                step = self.step(payload, "qa")
                self.assertEqual(("skipped", "QA check (project.qa_check is off)"), (step["status"], step["detail"]))
                self.assertEqual([], [c for c in calls(self.bin) if c[:2] == ["gin-qa", "cases"]])

    def test_qa_warn_turns_exit_1_into_warn(self):
        self.sdd_change(covered=True)
        self.sdd("standard", "warn")
        self.stale_cases()
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "qa")
        self.assertEqual(("warn", "gin-qa cases check"), (step["status"], step["detail"]))
        self.assertIn("TC-1 stale", step["cause"])

    def test_qa_warn_exit_0_is_ok(self):
        self.sdd_change(covered=True)
        self.sdd("standard", "warn")
        self.stale_cases(0)
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("ok", self.step(payload, "qa")["status"])

    def test_qa_without_the_sdd_layout_is_skipped(self):
        code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "qa")
        self.assertEqual("skipped", step["status"])
        self.assertIn("QA check", step["detail"])


CAPS = ("docs/specs/catalog/assets/2026-10-01", "docs/specs/catalog/assets/2026-11-01",
        "docs/specs/billing/assets/2026-10-05")
NO_SECTION = "gin-qa error: guidelines.md: no '## Parity' section; write it with /gin-qa:parity catalog\n"
VERDICT = ["parity", "verdict"]


def verdict(name: str, state: str, checks: tuple[tuple[str, str, str], ...] = ()) -> str:
    return json.dumps({"capability": name, "verdict": state, "does_not_prove": [],
                       "checks": [{"check": c, "state": s, "reason": r} for c, s, r in checks]})


class TestParityStep(ShipCheckCase):
    def parity_change(self, kind: str = "parity", sources: tuple[str, ...] = CAPS, mode: str = "block",
                      archived: bool = False) -> None:
        self.write_config(f"artifacts:\n  layout: sdd\nproject:\n  rigor: easy\n  review_ledger: false\n"
                          f"{'  parity_proof: ' + mode + chr(10) if mode else ''}")
        for source in sources:
            self.write(f"{source}/description.md", "# Legacy\n\nKind: legacy\nConfirmed: 2026-10-01\n")
        links = ", ".join(f"`{source}`" for source in sources)
        folder = f"docs/changes/{'archive/2026-12-01-' if archived else ''}ep-catalog"
        self.write(f"{folder}/01-proposal.md",
                   f"# Catalog\n\nEpic: {EPIC}\nKind: {kind}\nParity with: {links}\n")
        if not archived:
            self.write("docs/specs/auth/spec.md", AUTH_SPEC)
            write_activity(self.root)
            self.write(f"{folder}/02-spec-delta.md", delta(added=ADDED_BLOCK))
            self.write(f"{folder}/05-tests.md", "| TC | REQ | type | evidence |\n|---|---|---|---|\n")
            self.write("tests/test_lockout.py", "def test_lock():  # REQ-AUTH-003\n    pass\n")
            write_activity(self.root, name="catalog")
        self.commit("docs: parity change")

    def fake(self, *rules: dict) -> None:
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "check"], "stdout": '{"findings": []}'}, *rules])

    def proven(self, name: str) -> dict:
        return {"argv": VERDICT + [name], "stdout": verdict(name, "proven")}

    def run_step(self) -> tuple[int, dict]:
        code, payload = self.check_json()
        return code, self.step(payload, "parity")

    def test_skipped_and_names_the_key_when_it_is_off(self):
        self.parity_change(mode="off")
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (project.parity_proof is off)", step["detail"])

    def test_skipped_when_the_key_is_unset(self):
        self.parity_change(mode="")
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertIn("project.parity_proof is off", step["detail"])
        self.assertEqual([], [c for c in calls(self.bin) if c[:2] == ["gin-qa", "parity"]])

    def test_skipped_for_an_epic_of_another_kind(self):
        self.parity_change(kind="capability")
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (the epic's kind is not parity)", step["detail"])

    def test_skipped_without_the_sdd_layout(self):
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (not the SDD layout)", step["detail"])

    def test_skipped_without_gin_qa(self):
        self.parity_change()
        with mock.patch.object(ship, "tool", lambda name, cwd=None: None):
            code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (gin-qa is not on PATH)", step["detail"])

    def test_skipped_when_gin_qa_has_no_parity_command(self):
        self.parity_change()
        self.fake({"argv": ["parity"], "stderr": "usage: gin-qa [-h] {cases,tests} ...\n", "exit": 2})
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (this gin-qa has no parity command)", step["detail"])

    def test_skipped_without_a_parity_section(self):
        self.parity_change()
        self.fake({"argv": ["parity"], "stderr": NO_SECTION, "exit": 2})
        code, step = self.run_step()
        self.assertEqual((0, "skipped"), (code, step["status"]))
        self.assertEqual("parity proof (the guidelines have no ## Parity section)", step["detail"])

    def test_ok_under_block_when_every_capability_is_proven(self):
        self.parity_change()
        self.fake(self.proven("catalog"), self.proven("billing"))
        code, step = self.run_step()
        self.assertEqual((0, "ok"), (code, step["status"]))
        self.assertEqual("parity proven: catalog, billing", step["detail"])

    def test_partly_proven_warns_under_block_and_does_not_fail(self):
        self.parity_change()
        gap = (("Fresh inputs", "gap", "7 of 10 counted"),)
        self.fake({"argv": VERDICT + ["catalog"], "stdout": verdict("catalog", "partly proven", gap)},
                  self.proven("billing"))
        code, step = self.run_step()
        self.assertEqual((0, "warn"), (code, step["status"]))
        self.assertIn("Fresh inputs: 7 of 10 counted", step["detail"] + step["cause"])

    def not_proven(self) -> None:
        fail = (("Same behaviour", "fail", "C01 differs"), ("Ran", "pass", "ok"))
        self.fake({"argv": VERDICT + ["catalog"], "stdout": verdict("catalog", "not proven", fail), "exit": 1},
                  self.proven("billing"))

    def test_not_proven_warns_under_warn_and_does_not_fail(self):
        self.parity_change(mode="warn")
        self.not_proven()
        code, step = self.run_step()
        self.assertEqual((0, "warn"), (code, step["status"]))
        self.assertIn("catalog: not proven", step["detail"] + step["cause"])

    def test_not_proven_fails_under_block_with_the_reasons(self):
        self.parity_change()
        self.not_proven()
        code, step = self.run_step()
        self.assertEqual((1, "failed"), (code, step["status"]))
        self.assertIn("catalog: not proven\n  Same behaviour: C01 differs", step["cause"])
        self.assertNotIn("Ran:", step["cause"])
        self.assertEqual("run /gin-qa:parity catalog, then gin ship check again", step["next"])

    def test_each_folder_is_passed_as_source_grouped_by_capability(self):
        self.parity_change()
        self.fake(self.proven("catalog"), self.proven("billing"))
        self.check_json()
        found = [c[1:] for c in calls(self.bin) if c[:3] == ["gin-qa", *VERDICT]]
        self.assertEqual([
            VERDICT + ["catalog", "--source", f"{CAPS[0]}/description.md", "--source", f"{CAPS[1]}/description.md",
                       "--format", "json"],
            VERDICT + ["billing", "--source", f"{CAPS[2]}/description.md", "--format", "json"]], found)

    def test_another_exit_2_counts_as_not_proven(self):
        self.parity_change()
        self.fake({"argv": VERDICT + ["catalog"], "stderr": "gin-qa error: bad Legacy command\n", "exit": 2},
                  self.proven("billing"))
        code, step = self.run_step()
        self.assertEqual((1, "failed"), (code, step["status"]))
        self.assertIn("catalog: not proven", step["cause"])
        self.assertIn("bad Legacy command", step["cause"])

    def test_reads_the_proposal_of_an_archived_change(self):
        self.parity_change(archived=True)
        self.fake(self.proven("catalog"), self.proven("billing"))
        code, step = self.run_step()
        self.assertEqual((0, "ok"), (code, step["status"]))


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

    URL = "https://github.com/org/app/pull/7"

    def _merged_pr(self, head=None, *, merge=None, fetch_error=None):
        """The step of `ship check` for a merged pull request of `feat/login`: its merge commit, and the head the
        host reports (`head`, or an error). The branch is one commit past the head of an older, merged pull request."""
        if not git(self.root, "remote").strip():
            git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")
        older = git(self.root, "rev-parse", "HEAD").strip()
        git(self.root, "commit", "--allow-empty", "-q", "-m", "later work")
        tip = git(self.root, "rev-parse", "HEAD").strip()
        found = team_host.PrInfo(self.URL, "merged", True, (merge or "m" * 40).replace("TIP", tip), "", "", (), ())
        head = {"OLDER": older, "TIP": tip}.get(head, head)
        fetch = {"side_effect": fetch_error} if fetch_error else {"return_value": replace(found, head_sha=head)}
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found) as asked, \
                mock.patch("workflow_core.team_host.fetch_pr", **fetch):
            _, payload = self.check_json()
        asked.assert_called_once_with("github", "feat/login", self.root)
        return older, self.step(payload, "pull request")

    def test_pull_request_merged_with_older_head_is_stale(self):
        older, step = self._merged_pr("OLDER")
        self.assertEqual("", step["next"])
        self.assertEqual(f"none for feat/login with its current head; {self.URL} (merged) has an older head "
                         f"{older[:12]}", step["detail"])

    def test_pull_request_merged_without_head_is_stale(self):
        _, step = self._merged_pr("")
        self.assertEqual("", step["next"])
        self.assertEqual(f"none for feat/login with its current head; {self.URL} (merged) has no head commit",
                         step["detail"])

    def test_pull_request_merged_with_the_branch_head_names_close(self):
        _, step = self._merged_pr("TIP")
        self.assertEqual((f"{self.URL} (merged)", f"gin ship close --evidence {self.URL}"),
                         (step["detail"], step["next"]))

    def test_pull_request_merge_commit_with_the_tip_names_close(self):
        _, step = self._merged_pr("OLDER", merge="TIP")
        self.assertEqual((f"{self.URL} (merged)", f"gin ship close --evidence {self.URL}"),
                         (step["detail"], step["next"]))

    def test_pull_request_head_unreadable_is_skipped(self):
        for error in (team_host.HostUnavailable("boom"), ValueError("boom")):
            with self.subTest(error=type(error).__name__):
                _, step = self._merged_pr(fetch_error=error)
                self.assertEqual(("skipped", ""), (step["status"], step["next"]))
                self.assertIn("boom", step["detail"])

    def test_pull_request_asks_by_the_feature_branch_from_the_base_checkout(self):
        git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")
        git(self.root, "checkout", "-q", "main")
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None) as asked:
            _, payload = self.check_json()
        asked.assert_called_once_with("github", "feat/login", self.root)
        self.assertEqual("none for feat/login", self.step(payload, "pull request")["detail"])

    def test_pull_request_host_unavailable_is_skipped(self):
        git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")
        with mock.patch("workflow_core.team_host.pr_for_branch",
                        side_effect=team_host.HostCliMissing("gh is not installed")):
            code, payload = self.check_json()
        self.assertEqual(0, code)
        step = self.step(payload, "pull request")
        self.assertEqual("skipped", step["status"])
        self.assertIn("gh is not installed", step["detail"])


class ShipMergeCase(ShipCheckCase):
    """`feat/login` in the main checkout; `main` has no remote."""

    config = SUITE

    def bead(self, bead_id: str) -> dict:
        return self.task("show", bead_id)[0]

    def merge(self, *args: str, **kwargs) -> tuple[int, str, str]:
        return self.ship("merge", *args, **kwargs)

    def merge_json(self, *args: str, **kwargs) -> tuple[int, dict]:
        return self.ship_json("merge", *args, **kwargs)

    def linked(self) -> Path:
        """Move `feat/login` into a linked worktree outside the repository; the main checkout goes to `main`."""
        git(self.root, "checkout", "-q", "main")
        path = self.tmp / "linked"
        git(self.root, "worktree", "add", "-q", str(path), "feat/login")
        return path

    def has(self, revision: str, relative: str) -> bool:
        return subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=self.root).returncode == 0

    def merging(self) -> bool:
        return subprocess.run(["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"], cwd=self.root,
                              capture_output=True).returncode == 0

    def line(self, out: str, prefix: str) -> str:
        return next(line for line in out.splitlines() if line.startswith(prefix))

    def origin(self) -> Path:
        """A bare `origin` that `main` tracks."""
        remote = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(remote))
        git(self.root, "remote", "add", "origin", str(remote))
        git(self.root, "push", "-q", "-u", "origin", "main")
        return remote

    def upstream_commit(self, remote: Path, relative: str) -> str:
        other = self.tmp / "other"
        if not other.exists():
            git(self.tmp, "clone", "-q", str(remote), str(other))
            git(other, "config", "user.email", "o@example.com")
            git(other, "config", "user.name", "O")
        self.write(relative, "upstream\n", other)
        commit = self.commit(f"docs: {relative} upstream", other)
        git(other, "push", "-q", "origin", "main")
        return commit


class TestMerge(ShipMergeCase):
    def test_merge_step_order(self):
        checks = [step.__name__ for step in ship.CHECK_STEPS if step is not ship.options]
        self.assertEqual(["clean_tree", "branch", *checks, "integrate", "archive", "ledger_cleanup", "evidence", "base",
                          "merge", "cleanup", "close_out"], [step.__name__ for step in ship.MERGE_STEPS])

    def test_merge_happy_path(self):
        tracks = [self.track_worktree(1), self.track_worktree(2)]
        done = subprocess.run([sys.executable, str(LAUNCHER), "ship", "merge", "--repository", str(self.root),
                               "--workflow-id", WORKFLOW, "--format", "json"], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        payload = json.loads(done.stdout)
        self.assertIn("suite-output", done.stderr)
        names = [step["name"] for step in payload["steps"]]
        self.assertEqual(["clean tree", "branch", "gate"], names[:3])
        self.assertEqual(list(APPLYING), names[-8:])
        self.assertNotIn("options", names)
        self.assertEqual(["integrate", "evidence", "base", "merge", "cleanup", "close out"], payload["done"])
        merged = git(self.root, "rev-parse", "main")
        self.assertEqual("main", git(self.root, "branch", "--show-current"))
        for relative in ("src/t1.py", "src/t2.py", PLAN):
            self.assertTrue(self.has("main", relative), relative)
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertFalse(any(path.exists() for path in tracks))
        epic = self.bead(EPIC)
        self.assertEqual(("closed", f"shipped: {merged}"), (epic["status"], epic["close_reason"]))
        self.assertIn(f"merge commit {merged}", self.step(payload, "close out")["detail"])

    def test_merge_refuses_dirty_tree(self):
        linked = self.linked()
        main = git(self.root, "rev-parse", "main")
        self.write("notes.txt", "draft\n", linked)
        code, out, _ = self.merge(cwd=linked)
        self.assertEqual(1, code, out)
        self.assertIn(f"cause: {linked}: notes.txt", out)
        (linked / "notes.txt").unlink()
        self.write("src/app.py", "print('local edit')\n")
        code, out, _ = self.merge(cwd=linked)
        self.assertEqual(1, code, out)
        self.assertIn("failed clean tree", out)
        self.assertIn(f"cause: {self.root}: src/app.py", out)
        self.assertNotIn("gate", out)
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_merge_refuses_detached_head(self):
        git(self.root, "checkout", "-q", "--detach")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: detached HEAD", out)
        self.assertIn("next: choose the pr, keep, or discard option", out)
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_integrate_conflict_aborts_and_stops(self):
        for number, text in ((1, "one"), (2, "two")):
            path = self.track_worktree(number)
            self.write("src/shared.py", f"# {text}\n", path)
            self.commit("feat: shared", path)
        main = git(self.root, "rev-parse", "main")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("merged feat/login-t1", self.line(out, "failed integrate"))
        cause = self.line(out, "cause:")
        for needle in ("feat/login-t2", "feat/login ", "src/shared.py"):
            self.assertIn(needle, cause)
        self.assertFalse(self.merging())
        self.assertEqual("", git(self.root, "status", "--porcelain"))
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertNotIn("evidence", out)

    def test_failing_suite_leaves_the_base_untouched(self):
        self.write_config("verify:\n  checks:\n    test: 'false'\n")
        self.commit("chore: a failing suite")
        main = git(self.root, "rev-parse", "main")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed evidence", out)
        self.assertIn("next: fix the failure, then run gin ship merge again", out)
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertNotIn(" base", out)

    def test_base_is_never_rebased(self):
        remote = self.origin()
        self.upstream_commit(remote, "README.md")
        git(self.root, "checkout", "-q", "main")
        self.write("NOTES.md", "local\n")
        local = self.commit("docs: local")
        git(self.root, "checkout", "-q", "feat/login")
        git(self.root, "config", "pull.rebase", "true")
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed base", out)
        self.assertIn("next: decide how to update main, then git checkout feat/login and run gin ship merge again",
                      out)
        self.assertEqual(local, git(self.root, "rev-parse", "main"))
        self.assertFalse((self.root / ".git/rebase-merge").exists() or (self.root / ".git/rebase-apply").exists())
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_base_fast_forwards_from_its_upstream(self):
        upstream = self.upstream_commit(self.origin(), "README.md")
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertIn("fast-forwarded", self.step(payload, "base")["detail"])
        self.assertEqual(0, subprocess.run(["git", "merge-base", "--is-ancestor", upstream, "main"],
                                           cwd=self.root).returncode)

    def test_base_without_upstream_skips_the_pull(self):
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertIn("no upstream, pull skipped", self.step(payload, "base")["detail"])

    def test_merge_conflict_stops(self):
        git(self.root, "checkout", "-q", "main")
        self.write("src/app.py", "print('main')\n")
        self.commit("fix: on main")
        git(self.root, "checkout", "-q", "feat/login")
        self.write("src/app.py", "print('feature')\n")
        self.commit("feat: on the feature")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed merge", out)
        self.assertIn("src/app.py", self.line(out, "cause:"))
        self.assertIn("git merge --abort", self.line(out, "next:"))
        self.assertTrue(self.merging())
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_cleanup_leaves_harness_worktrees(self):
        self.write(".gitignore", ".agent-workflow/runtime/\n.planning/worktrees/\n.claude/\n")
        self.commit("chore: ignore harness worktrees")
        track = self.track_worktree(1)
        harness = self.root / ".claude/worktrees/t2"
        git(self.root, "worktree", "add", "-q", "-b", "feat/login-t2", str(harness), "feat/login")
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "cleanup")
        self.assertEqual("warn", step["status"])
        self.assertIn(f"left {harness} (feat/login-t2): not under .planning/worktrees", step["detail"])
        self.assertTrue(harness.is_dir())
        self.assertFalse(track.exists())
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_cleanup_leaves_a_branch_another_worktree_holds(self):
        linked = self.linked()
        code, payload = self.merge_json(cwd=linked)
        self.assertEqual(0, code, payload)
        step = self.step(payload, "cleanup")
        self.assertEqual("warn", step["status"])
        self.assertIn(f"left feat/login: checked out at {linked.as_posix()}", step["detail"])  # git names it with /
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertEqual("closed", self.bead(EPIC)["status"])


    def resolved_conflict(self) -> str:
        """A merge stopped by a conflict and committed by hand with a message of its own; HEAD back on the feature."""
        git(self.root, "checkout", "-q", "main")
        self.write("src/app.py", "print('main')\n")
        self.commit("fix: on main")
        git(self.root, "checkout", "-q", "feat/login")
        self.write("src/app.py", "print('feature')\n")
        self.commit("feat: on the feature")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.write("src/app.py", "print('resolved')\n")
        resolved = self.commit("Resolve the login merge")
        git(self.root, "checkout", "-q", "feat/login")
        return resolved

    def test_merge_resumes_after_a_conflict_committed_by_hand(self):
        resolved = self.resolved_conflict()
        for _ in range(2):
            code, payload = self.merge_json()
            self.assertEqual(0, code, payload)
            self.assertEqual(("closed", f"shipped: {resolved}"),
                             tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))

    def test_merge_resumes_without_reflogs(self):
        git(self.root, "config", "core.logAllRefUpdates", "false")
        shutil.rmtree(self.root / ".git/logs")
        resolved = self.resolved_conflict()
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertEqual(("closed", f"shipped: {resolved}"),
                         tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))

    def test_cleanup_and_close_out_without_a_merge_commit(self):
        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": (ship.cleanup, ship.close_out)}):
            code, payload = self.merge_json()
        self.assertEqual(1, code, payload)
        cleanup = self.step(payload, "cleanup")
        self.assertEqual("warn", cleanup["status"])
        self.assertIn("left feat/login: no merge commit is known", cleanup["detail"])
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))
        close = self.step(payload, "close out")
        self.assertEqual("failed", close["status"])
        self.assertEqual(f'gin task close {EPIC} --reason "shipped: <merge commit>"', close["next"])
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_a_feature_tip_on_the_base_still_merges_its_tracks(self):
        tracks = [self.track_worktree(1), self.track_worktree(2)]
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--ff-only", "feat/login")  # the plan reached the base on its own
        git(self.root, "checkout", "-q", "feat/login")
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertEqual("implementation_complete satisfied", self.step(payload, "gate")["detail"])
        self.assertEqual("merged feat/login-t1; merged feat/login-t2", self.step(payload, "integrate")["detail"])
        self.assertFalse(self.step(payload, "evidence")["detail"].startswith("already done"))
        for relative in ("src/t1.py", "src/t2.py"):
            self.assertTrue(self.has("main", relative), relative)
        self.assertFalse(any(path.exists() for path in tracks))
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_open_tracks_stop_merge_after_the_plan_reached_the_base(self):
        for number in (1, 2):
            self.task("reopen", f"{EPIC}.{number}")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--ff-only", "feat/login")  # the plan was shared after orchestration
        git(self.root, "checkout", "-q", "feat/login")
        tracker = {str(p): p.read_text(encoding="utf-8") for p in sorted((self.root / ".planning/tasks").rglob("*.md"))}
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed gate", out)
        self.assertNotIn("already done", out)
        self.assertEqual(tracker, {str(p): p.read_text(encoding="utf-8")
                                   for p in sorted((self.root / ".planning/tasks").rglob("*.md"))})
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_a_feature_branch_without_commits_is_not_merged_already(self):
        git(self.root, "checkout", "-q", "main")
        git(self.root, "branch", "-D", "feat/login")
        git(self.root, "checkout", "-q", "-b", "feat/login", "main")
        later = (datetime.now(timezone.utc) + timedelta(seconds=2)).isoformat().replace("+00:00", "Z")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, "wf2",
                   timestamp=later)
        code, payload = self.merge_json(workflow="wf2")
        self.assertEqual(0, code, payload)
        steps = payload["steps"]
        before = steps[:[step["name"] for step in steps].index("merge")]
        self.assertFalse([step["name"] for step in before if "is merged into" in step["detail"]], payload)
        self.assertEqual("implementation_complete satisfied", self.step(payload, "gate")["detail"])

    def test_an_older_merge_of_the_same_branch_closes_no_new_epic(self):
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.task("create", "--id", "ep2", "--title", "Login again", "--type", "epic")
        self.task("create", "--parent", "ep2", "--title", "Form")
        self.task("close", "ep2.1", "--reason", "done")
        later = (datetime.now(timezone.utc) + timedelta(seconds=2)).isoformat().replace("+00:00", "Z")
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": PLAN}, "wf2", timestamp=later)
        self.event("orchestration.ready", {"epic": "ep2", "evidence": "ep2.1; none; feat/login"}, "wf2",
                   timestamp=later)
        code, out, _ = self.merge(workflow="wf2")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on main", out)
        self.assertEqual("open", self.bead("ep2")["status"])

    def test_a_fast_forward_of_the_plan_ships_no_discarded_tracks(self):
        for number in (1, 2):
            self.track_worktree(number)
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "-q", "--ff-only", "feat/login")  # the reflog of main records a merge of feat/login
        git(self.root, "checkout", "-q", "feat/login")
        code, out, _ = self.ship("discard", "--confirm", "discard")
        self.assertEqual(0, code, out)
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on main", out)
        self.assertIn("cause: feat/login-t1, feat/login-t2 hold commits", out)
        self.assertNotIn("gin ship close", self.line(out, "next:"))
        self.assertFalse(self.has("main", "src/t1.py"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        code, out, _ = self.ship("close", "--evidence", git(self.root, "rev-parse", "main"))
        self.assertEqual(1, code, out)
        self.assertIn("failed merged", out)
        self.assertEqual("open", self.bead(EPIC)["status"])


class TestCloseOut(ShipMergeCase):
    def standalone(self) -> None:
        """The standalone bead `solo` of the workflow `solo`, closed, on `feat/solo` with one commit."""
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        git(self.root, "checkout", "-q", "-b", "feat/solo", "main")
        self.write("src/typo.py", "# fixed\n")
        self.commit("fix: the typo")

    def test_standalone_merge_without_an_actor_exits_2(self):
        self.standalone()
        main = git(self.root, "rev-parse", "main")
        git(self.root, "config", "--unset", "user.email")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}):
            code, out, err = self.merge(workflow="solo")
        self.assertEqual(2, code, out + err)
        self.assertEqual("", out)
        self.assertIn("next: pass --actor <id>", err)
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("feat/solo", git(self.root, "branch", "--show-current"))

    def test_close_out_prep_reason(self):
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        self.task("create", "--parent", EPIC, "--title", "Mockup", "--labels", "prep")
        self.task("close", f"{EPIC}.4", "--reason", "mockup agreed")
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertEqual(("closed", f"not needed: {EPIC} shipped"),
                         tuple(self.bead(f"{EPIC}.3")[key] for key in ("status", "close_reason")))
        self.assertEqual("mockup agreed", self.bead(f"{EPIC}.4")["close_reason"])
        self.assertIn(f"closed {EPIC}.3, {EPIC}", self.step(payload, "close out")["detail"])

    def test_close_out_markdown_backend(self):
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "close out")
        self.assertEqual("ok", step["status"])
        self.assertIn("no [gin ship] comments: the markdown task backend has no comments", step["detail"])
        self.assertEqual("closed", self.bead(EPIC)["status"])
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        self.assertTrue(self.step(payload, "close out")["detail"].startswith("already done"), payload)

    def test_close_out_records_shipped_for_a_standalone_bead(self):
        self.standalone()
        code, payload = self.merge_json("--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(0, code, payload)
        merged = git(self.root, "rev-parse", "main")
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        shipped = [event for event in events if (event.workflow_id, event.event_type) == ("solo", "delivery.shipped")]
        self.assertEqual(1, len(shipped))
        self.assertEqual("lead@corp.com", shipped[0].actor)
        self.assertIn(merged, str(dict(shipped[0].payload)))
        self.assertIn("recorded shipped for solo", self.step(payload, "close out")["detail"])
        code, payload = self.merge_json(workflow="solo")
        self.assertEqual(0, code, payload)
        self.assertIn("already done", self.step(payload, "close out")["detail"])


class BeadsCloseOutCase(ShipCheckCase):
    """The Beads backend answered by a fake `bd` that logs each call; no track worktree."""

    config = SUITE
    tracks = [{"id": f"{EPIC}.1", "status": "closed", "labels": []},
              {"id": f"{EPIC}.2", "status": "closed", "labels": []}]

    def merge_with_bd(self, dependents=(), rules=(), children=None) -> tuple[int, dict]:
        fake_cli(self.bin, "bd", [
            {"argv": ["list", "--parent", EPIC], "stdout": self.tracks if children is None else children},
            {"argv": ["show", EPIC], "stdout": [{"id": EPIC, "title": "Login", "status": "in_progress",
                                                 "issue_type": "epic", "dependents": list(dependents)}]},
            {"argv": ["close"], "stdout": [{"status": "closed"}]},
            *rules,
        ])
        with mock.patch("workflow_core.tasks.backend", return_value="beads"), \
                mock.patch("workflow_core.lifecycle_cli.tasks_backend", return_value="beads"):
            return self.ship_json("merge")

    def bd_calls(self, *prefix: str) -> list[list[str]]:
        return [call[1:] for call in calls(self.bin) if call[0] == "bd" and call[1:1 + len(prefix)] == list(prefix)]


class TestCloseOutBeads(BeadsCloseOutCase):
    def test_close_out_closes_the_epic_last(self):
        prep = {"id": f"{EPIC}.3", "status": "open", "labels": ["prep"]}
        code, payload = self.merge_with_bd(children=[*self.tracks, prep])
        self.assertEqual(0, code, payload)
        merged = git(self.root, "rev-parse", "main")
        self.assertEqual([["close", f"{EPIC}.3", "--reason", f"not needed: {EPIC} shipped", "--json"],
                          ["close", EPIC, "--reason", f"shipped: {merged}", "--json"]], self.bd_calls("close"))

    def test_close_out_stops_when_a_close_fails(self):
        refused = {"argv": ["close", EPIC], "stderr": "database is locked\n", "exit": 1}
        code, payload = self.merge_with_bd(rules=[refused])
        self.assertEqual(1, code, payload)
        step = self.step(payload, "close out")
        self.assertEqual("failed", step["status"])
        self.assertIn("database is locked", step["cause"])
        self.assertEqual("fix the tracker, then run the same gin ship command again", step["next"])


class LedgerMergeCase(ShipMergeCase):
    """SDD layout and the review ledger on; two approved tracks in worktrees; `feat/login` in a linked worktree."""

    config = SUITE + "artifacts:\n  layout: sdd\nproject:\n  rigor: easy\n  review_ledger: true\n"

    def setUp(self):
        super().setUp()
        # review-ledger.py cleanup removes a ledger only when bd reports its bead closed
        fake_cli(self.bin, "bd", [{"argv": ["show"], "stdout": [{"status": "closed"}]}])
        self.sdd_change(covered=True)
        for number in (1, 2):
            self.task("reopen", f"{EPIC}.{number}")
            path = worktrees.create(self.root, f"{EPIC}.{number}", f"feat/login-t{number}", "feat/login")
            self.approve(f"{EPIC}.{number}", f"src/t{number}.py", cwd=path)
            self.task("close", f"{EPIC}.{number}", "--reason", "done")
        self.feature = self.linked()


class TestResume(LedgerMergeCase):
    def resume_after(self, name: str) -> None:
        """Stop a merge right after the step `name` applied its change, then run it again."""
        steps = ship.MERGE_STEPS
        index = [step.__name__.replace("_", " ") for step in steps].index(name)

        def stopped(context):
            result = steps[index](context)
            return ship.StepResult(result.name, "failed", result.detail, cause="stopped by the test", next="run again")

        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": (*steps[:index], stopped, *steps[index + 1:])}):
            code, out, _ = self.merge(cwd=self.feature)
        self.assertEqual(1, code, out)
        self.assertIn(f"failed {name}", out)
        code, payload = self.merge_json(cwd=self.feature)
        self.assertEqual(0, code, payload)
        for applied in APPLYING[:APPLYING.index(name) + 1]:
            self.assertTrue(self.step(payload, applied)["detail"].startswith("already done"), (applied, payload))
        for relative in ("src/t1.py", "src/t2.py", "docs/specs/auth/spec.md"):
            self.assertTrue(self.has("main", relative), relative)
        self.assertFalse(self.has("main", f".planning/reviews/{EPIC}.1/review.json"))
        subjects = git(self.root, "log", "--format=%s", "main").splitlines()
        self.assertEqual(1, subjects.count(f"docs(specs): archive {EPIC}"))
        self.assertEqual(1, subjects.count(LEDGER_CLEANUP))
        self.assertFalse((self.root / f".planning/worktrees/{EPIC}.1").exists())
        self.assertEqual("closed", self.bead(EPIC)["status"])


for _name in APPLYING:
    setattr(TestResume, f"test_resume_after_each_failure_point_{_name.replace(' ', '_')}",
            lambda self, name=_name: self.resume_after(name))


class TestLedgerMergeSuiteFails(LedgerMergeCase):
    config = LedgerMergeCase.config.replace("echo suite-output", "false")

    def test_failing_suite_names_the_revert_of_the_ledger_cleanup(self):
        code, out, _ = self.merge(cwd=self.feature)
        self.assertEqual(1, code, out)
        self.assertIn("failed evidence", out)
        removed = git(self.feature, "log", "-n", "1", "--format=%H", "-F", f"--grep={LEDGER_CLEANUP}")
        self.assertTrue(removed)
        self.assertIn(f"git revert {removed}", self.line(out, "next:"))
        self.assertEqual(["integrate", "archive", "ledger cleanup"],
                         [name for name in self.line(out, "done:")[len("done: "):].split(", ")])


    def review_again(self, bead: str) -> None:
        """Reopen `bead` and approve its ledger again on the feature branch."""
        self.task("reopen", bead)
        ledger = (self.feature / f".planning/reviews/{bead}/review.json").read_text(encoding="utf-8")
        self.ledger("release-lease", "--bead-id", bead, "--lease-id", re.findall(r'"lease_id": "(\w+)"', ledger)[-1],
                    "--actor-id", REVIEWER, cwd=self.feature)
        self.ledger("checkpoint", "--bead-id", bead, "--repo-id", "r", "--commit-msg", "cp", "--actor-id", "w1",
                    cwd=self.feature)
        started = self.ledger("start-review", "--bead-id", bead, "--actor-role", "reviewer", "--actor-id", REVIEWER,
                              cwd=self.feature)
        lease = started.strip().split()[-1].rstrip(".")
        self.ledger("approve", "--bead-id", bead, "--actor-role", "reviewer", "--actor-id", REVIEWER,
                    "--lease-id", lease, cwd=self.feature)
        self.ledger("render", "--bead-id", bead, cwd=self.feature)
        self.commit(f"docs(review): {bead} approved again", self.feature)
        self.task("close", bead, "--reason", "done")

    def test_a_revert_of_the_ledger_cleanup_validates_again(self):
        self.merge(cwd=self.feature)
        removed = git(self.feature, "log", "-n", "1", "--format=%H", "-F", f"--grep={LEDGER_CLEANUP}")
        self.write("src/fix.py", "# unreviewed fix\n", self.feature)
        self.commit("fix: unreviewed", self.feature)
        git(self.feature, "revert", "--no-edit", removed)
        code, payload = self.check_json(cwd=self.feature)
        self.assertEqual(1, code, payload)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertIn("src/fix.py", step["cause"])
        self.review_again(f"{EPIC}.2")
        code, payload = self.check_json(cwd=self.feature)
        self.assertEqual(0, code, payload)
        self.assertEqual("ok", self.step(payload, "ledger")["status"])


class TestKeep(ShipMergeCase):
    def test_keep_changes_nothing(self):
        self.track_worktree(1)
        self.write("notes.txt", "draft\n")

        def snapshot():
            return [git(self.root, *argv) for argv in (("for-each-ref",), ("status", "--porcelain"),
                                                         ("worktree", "list", "--porcelain"))]

        before = snapshot()
        done = subprocess.run([sys.executable, str(LAUNCHER), "ship", "keep", "--repository", str(self.root),
                               "--workflow-id", WORKFLOW], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn(f"ok keep: feat/login at {self.root}", done.stdout)
        self.assertEqual(before, snapshot())


class TestDiscard(ShipMergeCase):
    def snapshot(self, root: Path | None = None) -> dict:
        root = root or self.root
        return {"refs": git(self.root, "for-each-ref"), "worktrees": git(self.root, "worktree", "list", "--porcelain"),
                "status": git(root, "status", "--porcelain"), "head": git(root, "rev-parse", "HEAD"),
                "tracker": {str(p): p.read_text(encoding="utf-8")
                            for p in sorted((self.root / ".planning/tasks").rglob("*.md"))}}

    def test_discard_without_flag_lists_and_exits_1(self):
        track = self.track_worktree(1)
        self.write("src/later.py", "# after the track branched\n")
        self.commit("feat: only on the feature")
        self.write("notes.txt", "draft\n")
        before = self.snapshot()
        done = subprocess.run([sys.executable, str(LAUNCHER), "ship", "discard", "--repository", str(self.root),
                               "--workflow-id", WORKFLOW], capture_output=True, text=True)
        self.assertEqual(1, done.returncode, done.stdout + done.stderr)
        for needle in ("branch feat/login", "feat: only on the feature", f"worktree {track}", "?? notes.txt",
                       "next: the user types discard"):
            self.assertIn(needle, done.stdout)
        self.assertNotIn("docs: plan", done.stdout)  # also on the track branch
        self.assertEqual(before, self.snapshot())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, self.ship("discard", "--confirm", "yes")[0])

    def test_discard_with_flag_removes_branch_and_worktrees(self):
        track = self.track_worktree(1)
        self.write("notes.txt", "draft\n")
        code, out, _ = self.ship("discard", "--confirm", "discard")
        self.assertEqual(0, code, out)
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertFalse(track.exists())
        self.assertFalse((self.root / "notes.txt").exists())
        self.assertEqual("main", git(self.root, "branch", "--show-current"))
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login-t1"))

    def test_discard_changes_no_bead(self):
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        before = self.snapshot()["tracker"]
        code, out, _ = self.ship("discard", "--confirm", "discard")
        self.assertEqual(0, code, out)
        self.assertEqual(before, self.snapshot()["tracker"])
        self.assertIn(f"no bead changed; {EPIC} stays open", out)

    def test_discard_detached_head_only_resets(self):
        track = self.track_worktree(1)
        git(self.root, "checkout", "-q", "--detach")
        self.write("src/app.py", "print('edited')\n")
        self.write("notes.txt", "draft\n")
        refs = git(self.root, "for-each-ref")
        code, out, _ = self.ship("discard", "--confirm", "discard")
        self.assertEqual(0, code, out)
        self.assertEqual("print('v1')\n", (self.root / "src/app.py").read_text(encoding="utf-8"))
        self.assertFalse((self.root / "notes.txt").exists())
        self.assertEqual(refs, git(self.root, "for-each-ref"))
        self.assertTrue(track.is_dir())
        self.assertNotEqual(0, subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=self.root).returncode)
        self.assertIn("skipped remove: detached HEAD", out)

    def test_discard_refuses_dirty_main_checkout(self):
        linked = self.linked()
        self.write("src/app.py", "print('main edit')\n")
        self.write("notes.txt", "draft\n", linked)
        code, out, _ = self.ship("discard", "--confirm", "discard", cwd=linked)
        self.assertEqual(1, code, out)
        self.assertIn("failed clean tree", out)
        self.assertIn(f"cause: {self.root}: src/app.py", out)
        self.assertTrue((linked / "notes.txt").exists())
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))


URL = "https://github.com/org/app/pull/9"
GITHUB_ORIGIN = "git@github.com:org/app.git"
STEWARD = "Optional: type /steward to have Claude watch this pull request's checks and comments."


def pull_request(state: str, commit: str = "", head: str = "", url: str = URL) -> team_host.PrInfo:
    return team_host.PrInfo(url, state, state == "merged", commit, head, "", (), ())


class ShipPrCase(ShipMergeCase):
    """`feat/login` in the main checkout; a bare `origin` that `main` tracks; a fake `gh` that is signed in."""

    def setUp(self):
        super().setUp()
        self.remote = self.origin()
        self.look_like(GITHUB_ORIGIN)
        self.gh()

    def look_like(self, url: str) -> None:
        """`origin` reports `url`; a push still goes to the bare repository."""
        git(self.root, "remote", "set-url", "origin", url)
        git(self.root, "config", f"url.{self.remote}.pushInsteadOf", url)

    def gh(self, *rules: dict, created: str = URL) -> None:
        fake_cli(self.bin, "gh", [*rules, {"argv": ["auth", "status"]},
                                  {"argv": ["pr", "list"], "stdout": []},
                                  {"argv": ["pr", "create"], "stdout": f"Creating pull request\n{created}\n"}])

    def gh_calls(self, *prefix: str) -> list[list[str]]:
        return [call[1:] for call in calls(self.bin) if call[0] == "gh" and call[1:1 + len(prefix)] == list(prefix)]

    def pushed(self, branch: str = "feat/login") -> str:
        return git(self.root, "ls-remote", "--heads", str(self.remote), branch)

    def pr(self, *args: str, found: team_host.PrInfo | None = None, **kwargs) -> tuple[int, str, str]:
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found):
            return self.ship("pr", *args, **kwargs)

    def pr_json(self, *args: str, found: team_host.PrInfo | None = None, **kwargs) -> tuple[int, dict]:
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found):
            return self.ship_json("pr", *args, **kwargs)

    def tracker(self) -> dict:
        return {str(p): p.read_text(encoding="utf-8") for p in sorted((self.root / ".planning/tasks").rglob("*.md"))}


class TestPr(ShipPrCase):
    def test_pr_step_order(self):
        checks = [step.__name__ for step in ship.CHECK_STEPS if step is not ship.options]
        self.assertEqual(["clean_tree", "pr_branch", *checks, "integrate", "archive", "host_cli", "evidence", "push",
                          "open_pull_request", "handoff"], [step.__name__ for step in ship.PR_STEPS])
        tracks = [self.track_worktree(1), self.track_worktree(2)]
        code, payload = self.pr_json()
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertEqual(["clean tree", "branch", "gate"], names[:3])
        self.assertEqual(["integrate", "archive", "host", "evidence", "push", "open", "handoff"], names[-7:])
        self.assertEqual(["integrate", "evidence", "push", "open"], payload["done"])
        self.assertIn(URL, self.step(payload, "open")["detail"])
        self.assertTrue(all(path.is_dir() for path in tracks))
        self.assertTrue(self.has("feat/login", "src/t1.py"))

    def test_pr_evidence_before_push(self):
        self.write_config(SUITE.replace("echo suite-output", "false"))
        self.commit("chore: failing suite")
        code, out, _ = self.pr()
        self.assertEqual(1, code, out)
        self.assertIn("failed evidence", out)
        self.assertIn("done: ", out)
        self.assertEqual("", self.pushed())
        self.assertEqual([], self.gh_calls("pr", "create"))
        self.write_config(SUITE)
        self.commit("chore: passing suite")
        code, payload = self.pr_json()
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertLess(names.index("evidence"), names.index("push"))
        self.assertNotEqual("", self.pushed())

    def test_pr_no_push_without_host_cli(self):
        real = ship.tool
        with mock.patch("workflow_core.ship.tool", lambda name, root=None: None if name == "gh" else real(name, root)):
            code, out, err = self.pr()
        self.assertEqual(2, code, out)
        self.assertIn("gh is not installed", err)
        self.assertIn("next: ", err)
        self.assertEqual("", self.pushed())
        self.assertNotIn("evidence", out)
        self.gh({"argv": ["auth", "status"], "stderr": "token ghp_secret rejected\n", "exit": 1})
        code, out, err = self.pr()
        self.assertEqual(2, code, out)
        self.assertIn("gh is not signed in", err)
        self.assertNotIn("ghp_secret", out + err)
        self.assertEqual("", self.pushed())
        self.assertEqual([], self.gh_calls("pr", "create"))

    def test_pr_without_an_origin_remote_exits_2(self):
        git(self.root, "remote", "remove", "origin")
        code, out, err = self.pr()
        self.assertEqual(2, code, out)
        self.assertIn("no origin remote", err)

    def test_pr_reuses_an_open_pull_request(self):
        code, out, _ = self.pr(found=pull_request("open", url="https://github.com/org/app/pull/3"))
        self.assertEqual(0, code, out)
        self.assertIn("reused https://github.com/org/app/pull/3", out)
        self.assertEqual([], self.gh_calls("pr", "create"))
        self.assertNotEqual("", self.pushed())

    def test_pr_does_not_reuse_a_merged_pull_request(self):
        for state in ("merged", "closed"):
            with self.subTest(state=state):
                old = "https://github.com/org/app/pull/3"
                code, payload = self.pr_json(found=pull_request(state, "a" * 40, url=old))
                self.assertEqual(0, code, payload)
                detail = self.step(payload, "open")["detail"]
                self.assertIn(f"{old} is {state}", detail)
                self.assertIn(f"opened {URL}", detail)
        self.assertEqual(2, len(self.gh_calls("pr", "create")))

    def test_pr_detached_head_needs_branch(self):
        git(self.root, "checkout", "-q", "--detach")
        code, out, _ = self.pr()
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: detached HEAD", out)
        self.assertIn("next: run gin ship pr --branch <name>", out)
        self.assertEqual("", self.pushed("feat/second"))
        code, payload = self.pr_json("--branch", "feat/second")
        self.assertEqual(0, code, payload)
        self.assertEqual("branch", payload["done"][0])
        self.assertEqual("feat/second", git(self.root, "branch", "--show-current"))
        self.assertNotEqual("", self.pushed("feat/second"))
        for name in ("-x", "has space", "@{-1}", ""):
            with self.subTest(name=name), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(2, self.pr("--branch", name)[0])

    def test_pr_branch_option_does_not_rename_a_named_branch(self):
        code, out, _ = self.pr("--branch", "feat/other")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch", out)
        self.assertEqual("", self.pushed("feat/other"))

    def test_pr_refuses_the_base_branch(self):
        git(self.root, "checkout", "-q", "main")
        code, out, _ = self.pr()
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on the base main", out)

    def test_pr_never_forces(self):
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(self.remote), str(other))
        git(other, "config", "user.email", "o@example.com")
        git(other, "config", "user.name", "O")
        git(other, "checkout", "-q", "-b", "feat/login")
        self.write("src/theirs.py", "# theirs\n", other)
        theirs = self.commit("feat: theirs", other)
        git(other, "push", "-q", "origin", "feat/login")
        code, out, _ = self.pr()
        self.assertEqual(1, code, out)
        self.assertIn("failed push", out)
        self.assertIn("cause: ", out)
        self.assertTrue(self.pushed().startswith(theirs))
        self.assertEqual([], self.gh_calls("pr", "create"))

    def test_pr_targets_the_base_branch(self):
        """#71: without `--base`, gh opens the pull request against the repository's default branch."""
        git(self.root, "branch", "staging", "main")
        code, out, _ = self.pr("--base", "staging")
        self.assertEqual(0, code, out)
        self.assertEqual([["pr", "create", "--fill", "--base=staging"]], self.gh_calls("pr", "create"))

    def test_pr_title_and_body_file_replace_fill(self):
        body = self.tmp / "body.md"
        body.write_text("Why\n", encoding="utf-8")
        code, out, _ = self.pr("--title=-Login", "--body-file", str(body))
        self.assertEqual(0, code, out)
        self.assertEqual([["pr", "create", "--title=-Login", f"--body-file={body}", "--base=main"]],
                         self.gh_calls("pr", "create"))
        code, out, _ = self.pr()
        self.assertEqual(0, code, out)
        self.assertEqual(["pr", "create", "--fill", "--base=main"], self.gh_calls("pr", "create")[-1])
        for argv in (["--title", " "], ["--body-file", str(self.tmp / "missing.md")], ["--body-file", str(self.tmp)]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(2, self.pr(*argv)[0])

    def test_pr_json_stdout_holds_only_the_steps(self):
        done = subprocess.run([sys.executable, str(LAUNCHER), "ship", "pr", "--repository", str(self.root),
                               "--workflow-id", WORKFLOW, "--format", "json"], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertIn("suite-output", done.stderr)
        self.assertEqual("ok", json.loads(done.stdout)["status"])

    def test_steward_line_conditions(self):
        cases = [("solo github, ledger off", "", GITHUB_ORIGIN, True, 0),
                 ("solo github, ledger on", "project:\n  review_ledger: true\n", GITHUB_ORIGIN, False, 0),
                 ("solo, origin is not github.com", "", "git@git.corp.com:org/app.git", False, 0)]
        for number in (1, 2):
            self.event("review.waived", {"reason": "docs only"}, task_id=f"{EPIC}.{number}")
        for name, extra, origin, offered, expected in cases:
            with self.subTest(name):
                self.look_like(origin)
                self.write_config(SUITE + extra + f"# {name}\n")
                self.commit(f"chore: {name}")
                with contextlib.redirect_stderr(io.StringIO()):
                    code, out, _ = self.pr()
                self.assertEqual((expected, offered), (code, STEWARD in out), out)

    def test_pr_closes_no_bead(self):
        track = self.track_worktree(1)
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        def snapshot():
            listed = git(self.root, "worktree", "list", "--porcelain").splitlines()
            return self.tracker(), [line for line in listed if not line.startswith("HEAD")]

        before = snapshot()
        code, out, _ = self.pr()
        self.assertEqual(0, code, out)
        self.assertEqual(before, snapshot())
        self.assertEqual("open", self.bead(f"{EPIC}.3")["status"])
        self.assertTrue(track.is_dir())
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))


class ShipCloseCase(ShipMergeCase):
    """`feat/login` in the main checkout; `origin` names GitHub, and `main` has no upstream to pull."""

    def setUp(self):
        super().setUp()
        git(self.root, "remote", "add", "origin", GITHUB_ORIGIN)

    def merged_on_the_host(self, squash: bool = False) -> str:
        """What the host does when the pull request merges: a commit on `main`; `feat/login` stays where it is."""
        git(self.root, "checkout", "-q", "main")
        if squash:
            git(self.root, "merge", "--squash", "-q", "feat/login")
            git(self.root, "commit", "-q", "-m", "feat: login (#9)")
        else:
            git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "feat/login")
        commit = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "feat/login")
        return commit

    def unrelated(self) -> str:
        """A commit on `main` that has nothing to do with `feat/login`."""
        git(self.root, "checkout", "-q", "main")
        self.write("src/unrelated.py", "# other team\n")
        commit = self.commit("feat: unrelated work")
        git(self.root, "checkout", "-q", "feat/login")
        return commit

    def close(self, *args: str, found: team_host.PrInfo | None = None, **kwargs) -> tuple[int, str, str]:
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found), \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=found):
            return self.ship("close", *args, **kwargs)

    def delete_the_feature_branch(self) -> None:
        """What a run of `merge` that stopped after `cleanup` leaves: the branch is gone and HEAD is on `main`."""
        git(self.root, "checkout", "-q", "main")
        git(self.root, "branch", "-D", "feat/login")

    def close_json(self, *args: str, found: team_host.PrInfo | None = None, **kwargs) -> tuple[int, dict]:
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found), \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=found):
            return self.ship_json("close", *args, **kwargs)

    def snapshot(self) -> dict:
        return {"refs": git(self.root, "for-each-ref"), "head": git(self.root, "symbolic-ref", "-q", "HEAD"),
                "worktrees": sorted(path.name for path in (self.root / ".planning/worktrees").glob("*")),
                "tracker": {str(p): p.read_text(encoding="utf-8")
                            for p in sorted((self.root / ".planning/tasks").rglob("*.md"))},
                "events": (self.root / ".agent-workflow/runtime/events.jsonl").read_text(encoding="utf-8")}


class TestClose(ShipCloseCase):
    def test_close_refuses_an_unmerged_branch(self):
        tip = git(self.root, "rev-parse", "HEAD")
        before = self.snapshot()
        for argv, found in ((["--evidence", tip], None), (["--evidence", URL], pull_request("open", "", tip)),
                            (["--evidence", URL], pull_request("closed", "", tip)), ([], pull_request("open")),
                            ([], pull_request("closed")), ([], None)):
            with self.subTest(argv=argv, found=found):
                code, out, _ = self.close(*argv, found=found)
                self.assertEqual(1, code, out)
                self.assertIn("failed merged", out)
                self.assertNotIn("cleanup", out)
                self.assertEqual(before, self.snapshot())
                self.assertEqual("open", self.bead(EPIC)["status"])
                self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_close_checks_the_merge_against_the_branch(self):
        commit = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "HEAD")
        self.write("src/later.py", "# committed after the merge\n")
        self.commit("feat: after the merge")
        before = self.snapshot()
        code, out, _ = self.close("--evidence", commit)
        self.assertEqual(1, code, out)
        self.assertIn("feat/login holds commits the merge does not contain", out)
        code, out, _ = self.close("--evidence", URL, found=pull_request("merged", commit, tip))
        self.assertEqual(1, code, out)
        self.assertEqual(before["refs"], self.snapshot()["refs"])
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_accepts_only_a_commit_or_a_url_of_this_host(self):
        merged = self.merged_on_the_host()
        for evidence in ("main", "HEAD", "feat/login", "-x", "zzzzzzz", "0" * 40, "https://github.com/other/app/pull/9",
                         "https://gitlab.com/org/app/pull/9", "ssh://x"):
            with self.subTest(evidence=evidence), contextlib.redirect_stderr(io.StringIO()) as err:
                code = self.close("--evidence", evidence, found=pull_request("merged", merged))[0]
                self.assertEqual(2, code, err.getvalue())
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_with_a_merge_commit(self):
        track = self.track_worktree(1)
        self.task("close", f"{EPIC}.1", "--reason", "done")
        git(self.root, "merge", "-q", "feat/login-t1")
        merged = self.merged_on_the_host()
        code, payload = self.close_json("--evidence", merged[:12])
        self.assertEqual(0, code, payload)
        self.assertEqual(["merged", "cleanup", "close out"], [step["name"] for step in payload["steps"]][-3:])
        self.assertEqual(["merged", "cleanup", "close out"], payload["done"])
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertFalse(track.exists())
        self.assertEqual("main", git(self.root, "branch", "--show-current"))
        self.assertEqual(("closed", f"shipped: {merged}"),
                         tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))
        code, payload = self.close_json("--evidence", merged)
        self.assertEqual(0, code, payload)
        self.assertIn("already done", self.step(payload, "close out")["detail"])

    def test_close_with_a_merged_pull_request(self):
        merged = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "feat/login")
        code, payload = self.close_json("--evidence", URL, found=pull_request("merged", merged, tip))
        self.assertEqual(0, code, payload)
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertEqual(("closed", f"shipped: {URL}"),
                         tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))

    def test_close_needs_the_merge_commit_of_the_pull_request_on_the_base(self):
        git(self.root, "checkout", "-q", "-b", "other", "main")
        self.write("src/other.py", "# not on main\n")
        elsewhere = self.commit("feat: elsewhere")
        git(self.root, "checkout", "-q", "feat/login")
        before = self.snapshot()
        for found in (pull_request("merged", elsewhere), pull_request("merged", "")):
            code, out, _ = self.close("--evidence", URL, found=found)
            self.assertEqual(1, code, out)
            self.assertIn("failed merged", out)
        self.assertEqual(before["tracker"], self.snapshot()["tracker"])
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_close_without_evidence_looks_up_the_branch(self):
        merged = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "feat/login")
        listed = pull_request("merged", merged)  # a listing has no head commit
        full = pull_request("merged", merged, tip)
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=listed) as asked, \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=full) as read:
            code, payload = self.ship_json("close")
        self.assertEqual(0, code, payload)
        asked.assert_called_with("github", "feat/login", self.root)
        read.assert_called_with(URL, "github", self.root)
        self.assertEqual(f"shipped: {URL}", self.bead(EPIC)["close_reason"])

    def test_close_ignores_a_pull_request_merged_before_the_workflow(self):
        old = git(self.root, "rev-parse", "main")
        later = (datetime.now(timezone.utc) + timedelta(seconds=3)).isoformat().replace("+00:00", "Z")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login", "again": True},
                   timestamp=later)
        code, out, _ = self.close(found=pull_request("merged", old))
        self.assertEqual(1, code, out)
        self.assertIn("before the workflow started", out)
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_host_unreachable_exits_2(self):
        with mock.patch("workflow_core.team_host.pr_for_branch", side_effect=team_host.HostCliMissing("gh missing")):
            code, out, err = self.ship("close")
        self.assertEqual(2, code, out)
        self.assertIn("gh missing", err)
        self.assertIn("next: sign in to the host CLI, then run gin ship close again", err)
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_after_squash_leaves_the_branch(self):
        squashed = self.merged_on_the_host(squash=True)
        tip = git(self.root, "rev-parse", "feat/login")
        code, payload = self.close_json("--evidence", URL, found=pull_request("merged", squashed, tip))
        self.assertEqual(0, code, payload)
        cleanup = self.step(payload, "cleanup")
        self.assertEqual("warn", cleanup["status"])
        self.assertIn("left feat/login", cleanup["detail"])
        self.assertEqual("git branch -D feat/login", cleanup["next"])
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_close_gate_runs_first(self):
        merged = self.merged_on_the_host()
        self.task("reopen", f"{EPIC}.2")
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(1, code, out)
        self.assertIn("failed gate", out)
        self.assertNotIn("merged", out)
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))

    def test_close_refuses_a_dirty_tree(self):
        self.write("notes.txt", "draft\n")
        code, out, _ = self.close("--evidence", self.merged_on_the_host())
        self.assertEqual(1, code, out)
        self.assertIn("failed clean tree", out)

    def test_close_runs_the_close_out(self):
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        merged = self.merged_on_the_host()
        code, payload = self.close_json("--evidence", merged)
        self.assertEqual(0, code, payload)
        self.assertEqual(("closed", f"not needed: {EPIC} shipped"),
                         tuple(self.bead(f"{EPIC}.3")[key] for key in ("status", "close_reason")))
        self.assertEqual(("closed", f"shipped: {merged}"),
                         tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))
        self.assertIn(f"closed {EPIC}.3, {EPIC}", self.step(payload, "close out")["detail"])

    def test_close_records_shipped_for_a_standalone_bead(self):
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        git(self.root, "checkout", "-q", "-b", "feat/solo", "main")
        self.write("src/typo.py", "# fixed\n")
        self.commit("fix: the typo")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "feat/solo")
        merged = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "feat/solo")
        code, payload = self.close_json("--evidence", URL, "--actor", "lead@corp.com", workflow="solo",
                                        found=pull_request("merged", merged, git(self.root, "rev-parse", "feat/solo")))
        self.assertEqual(0, code, payload)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        shipped = [event for event in events if (event.workflow_id, event.event_type) == ("solo", "delivery.shipped")]
        self.assertEqual(1, len(shipped))
        self.assertIn(URL, str(dict(shipped[0].payload)))
        self.assertEqual("lead@corp.com", shipped[0].actor)

    def test_close_standalone_without_an_actor_exits_2(self):
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        git(self.root, "config", "--unset", "user.email")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}):
            code, out, err = self.close("--evidence", "a" * 40, workflow="solo")
        self.assertEqual(2, code, out + err)
        self.assertIn("next: pass --actor <id>", err)

    def test_merge_rerun_names_close_when_the_feature_branch_is_gone(self):
        """A standalone bead worked on `feat/solo`: a run that stopped after `cleanup` deleted the branch."""
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo"}, "solo")
        git(self.root, "checkout", "-q", "-b", "feat/solo", "main")
        self.write("src/typo.py", "# fixed\n")
        self.commit("fix: the typo")
        git(self.root, "config", "core.logAllRefUpdates", "false")  # no reflog of main proves the merge
        shutil.rmtree(self.root / ".git/logs")
        steps = ship.MERGE_STEPS[:-1]  # everything but the close-out
        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": steps}), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge("--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(0, code, out)
        merged = git(self.root, "rev-parse", "main")
        self.assertEqual("", git(self.root, "branch", "--list", "feat/solo"))
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge("--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on main", out)
        self.assertIn("cause: feat/solo does not exist", out)
        self.assertIn("next: gin ship close --evidence <merge commit>", out)
        self.assertNotIn("checkout", out.split("next:")[1])
        # close cannot tie the commit to a branch that is gone and that feat/solo only guesses: the manual route
        code, out, _ = self.close("--evidence", merged, "--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(1, code, out)
        self.assertIn("failed merged", out)
        self.assertIn("next: gin record shipped --workflow-id solo --evidence <merge commit> --actor <id>", out)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual([], [event for event in events if event.event_type == "delivery.shipped"])

    def test_next_lines_name_the_built_close(self):
        merged = self.merged_on_the_host()
        found = pull_request("merged", merged, git(self.root, "rev-parse", "feat/login"))
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=found):
            code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        next_step = self.step(payload, "pull request")["next"]
        self.assertEqual(f"gin ship close --evidence {URL}", next_step)
        tail = next_step.split("gin ship close ")[1].split()
        self.assertEqual(("--evidence", URL), tuple(tail))
        code, out, _ = self.close(*tail, found=found)
        self.assertEqual(0, code, out)

    def test_close_lookup_needs_the_head_of_the_pull_request(self):
        merged = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "feat/login")
        self.write("src/later.py", "# committed after the merge\n")
        self.commit("feat: after the merge")
        stale = self.unrelated()
        before = self.snapshot()
        for name, found in (("the branch advanced after the merge", pull_request("merged", merged, tip)),
                            ("a host that gives no head", pull_request("merged", merged, "")),
                            ("a stale pull request of the same branch name", pull_request("merged", stale, "c" * 40))):
            with self.subTest(name):
                code, out, _ = self.close(found=found)
                self.assertEqual(1, code, out)
                self.assertIn("failed merged", out)
                self.assertEqual(before, self.snapshot())
                self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_gone_branch_needs_the_merge_of_that_branch(self):
        unrelated = self.unrelated()
        self.delete_the_feature_branch()
        before = self.snapshot()
        code, out, _ = self.close("--evidence", unrelated)
        self.assertEqual(1, code, out)
        self.assertIn("failed merged", out)
        self.assertIn(f'next: gin task close {EPIC} --reason "shipped: <merge commit>"', out)
        other = "https://github.com/org/app/pull/77"
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None), \
                mock.patch("workflow_core.team_host.fetch_pr",
                           return_value=pull_request("merged", unrelated, "b" * 40, url=other)):
            code, out, _ = self.ship("close", "--evidence", other)
        self.assertEqual(1, code, out)
        self.assertIn("failed merged", out)
        self.assertEqual(before, self.snapshot())
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_evidence_url_must_be_the_pull_request_of_the_branch(self):
        merged = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "feat/login")
        other = "https://github.com/org/app/pull/77"
        before = self.snapshot()
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=pull_request("merged", merged, tip)), \
                mock.patch("workflow_core.team_host.prs_for_branch", return_value=[pull_request("merged", merged, tip)]), \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=pull_request("merged", merged, tip, other)):
            code, out, _ = self.ship("close", "--evidence", other)
        self.assertEqual(1, code, out)
        self.assertIn("is not the pull request of feat/login", out)
        self.assertEqual(before, self.snapshot())

    def test_close_evidence_url_may_name_another_pull_request_of_the_branch(self):
        merged = self.merged_on_the_host()
        tip = git(self.root, "rev-parse", "feat/login")
        older = "https://github.com/org/app/pull/3"
        newest = pull_request("closed")
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=newest), \
                mock.patch("workflow_core.team_host.prs_for_branch",
                           return_value=[newest, pull_request("merged", merged, tip, older)]), \
                mock.patch("workflow_core.team_host.fetch_pr",
                           return_value=pull_request("merged", merged, tip, older)) as read:
            code, out, _ = self.ship("close", "--evidence", older)
        self.assertEqual(0, code, out)
        read.assert_called_with(older, "github", self.root)

    def test_close_gone_branch_with_the_local_merge_resumes(self):
        self.track_worktree(1)  # merged by the run, and its branch stays
        self.write("src/late.py", "# written after the workflow started\n")
        self.commit("feat: late")
        steps = ship.MERGE_STEPS[:-1]  # a run of merge that stopped after cleanup deleted the branch
        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": steps}), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge()
        self.assertEqual(0, code, out)
        merged = git(self.root, "rev-parse", "main")
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(0, code, out)
        self.assertEqual(("closed", f"shipped: {merged}"),
                         tuple(self.bead(EPIC)[key] for key in ("status", "close_reason")))

    def test_gone_branch_names_every_abandoned_track_branch(self):
        self.write("src/late.py", "# written after the workflow started\n")
        self.commit("feat: late")
        for number in (1, 2):  # abandoned attempts
            git(self.root, "worktree", "remove", "--force", str(self.track_worktree(number)))
        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": ship.MERGE_STEPS[:-1]}), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge()
        self.assertEqual(0, code, out)
        merged = git(self.root, "rev-parse", "main")
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        cause = f"cause: feat/login-t1, feat/login-t2 hold commits {merged[:12]} does not contain"
        for run, argv in ((self.merge, ()), (self.close, ("--evidence", merged))):
            code, out, _ = run(*argv)
            self.assertEqual(1, code, out)
            self.assertIn(cause, out)
            self.assertIn("git branch -D feat/login-t1 feat/login-t2", self.line(out, "next:"))
            self.assertEqual("open", self.bead(EPIC)["status"])
        git(self.root, "branch", "-D", "feat/login-t1", "feat/login-t2")
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(0, code, out)
        self.assertEqual(f"shipped: {merged}", self.bead(EPIC)["close_reason"])

    def test_gone_branch_names_the_stale_worktree_of_an_abandoned_track(self):
        self.write("src/late.py", "# written after the workflow started\n")
        self.commit("feat: late")
        git(self.root, "worktree", "remove", "--force", str(self.track_worktree(2)))
        with mock.patch.dict(ship.SUBCOMMANDS, {"merge": ship.MERGE_STEPS[:-1]}), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.merge()
        self.assertEqual(0, code, out)
        merged = git(self.root, "rev-parse", "main")
        worktrees.checkout(self.root, f"{EPIC}.2", "feat/login-t2", self.root)  # the stale worktree comes back
        for run, argv in ((self.merge, ()), (self.close, ("--evidence", merged))):
            code, out, _ = run(*argv)
            self.assertEqual(1, code, out)
            self.assertIn(f"cause: feat/login-t2 holds commits {merged[:12]} does not contain", out)
            self.assertIn(f"gin worktree cleanup {EPIC}.2, then git branch -D feat/login-t2,", self.line(out, "next:"))
        worktrees.cleanup(self.root, f"{EPIC}.2")
        git(self.root, "branch", "-D", "feat/login-t2")
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(0, code, out)

    def test_close_gone_branch_with_its_merged_pull_request(self):
        merged = self.merged_on_the_host()
        self.delete_the_feature_branch()
        code, out, _ = self.close("--evidence", merged, found=pull_request("merged", merged, "a" * 40))
        self.assertEqual(0, code, out)
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_close_needs_a_known_feature_branch(self):
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2"}, "wf3")
        git(self.root, "checkout", "-q", "main")
        before = self.snapshot()
        code, out, _ = self.close("--evidence", git(self.root, "rev-parse", "main"), workflow="wf3")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on the base main", out)
        self.assertIn("cause: the feature branch is unknown", out)
        self.assertEqual(before, self.snapshot())

    def test_close_runs_only_on_the_feature_branch_or_the_base(self):
        git(self.root, "checkout", "-q", "-b", "fix/other", "main")
        self.write("src/other.py", "# other\n")
        self.commit("fix: other")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #5", "fix/other")
        other = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "fix/other")
        before = self.snapshot()
        code, out, _ = self.close(found=pull_request("merged", other, git(self.root, "rev-parse", "HEAD"),
                                                     url="https://github.com/org/app/pull/5"))
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on fix/other", out)
        self.assertIn("next: run gin ship close from the feat/login checkout", out)
        self.assertEqual(before, self.snapshot())
        self.assertNotEqual("", git(self.root, "branch", "--list", "fix/other"))
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_close_moves_no_checkout_until_the_merge_is_proved(self):
        remote = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(remote))
        git(self.root, "remote", "set-url", "origin", str(remote))
        git(self.root, "push", "-q", "-u", "origin", "main")
        git(self.root, "push", "-q", "origin", "feat/login")
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(remote), str(other))
        git(other, "config", "user.email", "o@example.com")
        git(other, "config", "user.name", "O")
        self.write("src/elsewhere.py", "# elsewhere\n", other)
        elsewhere = self.commit("feat: elsewhere", other)
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        code, out, _ = self.close("--evidence", elsewhere)
        self.assertEqual(1, code, out)
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertEqual(elsewhere, git(self.root, "rev-parse", "main"))  # fast-forwarded without a checkout
        git(other, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "origin/feat/login")
        merged = git(other, "rev-parse", "HEAD")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(0, code, out)
        self.assertEqual("main", git(self.root, "branch", "--show-current"))
        self.assertEqual(merged, git(self.root, "rev-parse", "main"))
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_close_reason_is_never_empty(self):
        merged = self.merged_on_the_host()
        found = pull_request("merged", merged, git(self.root, "rev-parse", "feat/login"), url="")
        code, out, _ = self.close(found=found)
        self.assertEqual(0, code, out)
        self.assertEqual(f"shipped: {merged}", self.bead(EPIC)["close_reason"])

    def test_close_after_squash_names_the_pull_request_route(self):
        squashed = self.merged_on_the_host(squash=True)
        tip = git(self.root, "rev-parse", "feat/login")
        code, out, _ = self.close("--evidence", squashed)
        self.assertEqual(1, code, out)
        self.assertIn("feat/login holds commits the merge does not contain", out)
        self.assertIn("--evidence <pr-url>", out.split("next:")[1])
        with mock.patch("workflow_core.team_host.pr_for_branch", side_effect=team_host.HostCliMissing("gh missing")):
            code, out, err = self.ship("close")
        self.assertEqual(2, code, out)
        self.assertNotIn("--evidence <merge commit>", err)
        code, out, _ = self.close("--evidence", URL, found=pull_request("merged", squashed, tip))
        self.assertEqual(0, code, out)

    def test_close_needs_each_track_branch_in_the_merge(self):
        track = self.track_worktree(1)
        merged = self.merged_on_the_host()  # the feature branch merged on the host without the track commit
        before = self.snapshot()
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(1, code, out)
        self.assertIn("failed merged: feat/login-t1 holds commits the merge does not contain", out)
        self.assertIn("next: ", out)
        self.assertEqual(before, self.snapshot())
        self.assertTrue(track.is_dir())
        self.assertEqual("open", self.bead(EPIC)["status"])
        tip = git(self.root, "rev-parse", "feat/login")
        code, out, _ = self.close("--evidence", URL, found=pull_request("merged", merged, tip))
        self.assertEqual(1, code, out)
        self.assertTrue(track.is_dir())

    def test_close_after_squash_passes_with_the_track_integrated(self):
        track = self.track_worktree(1)
        git(self.root, "merge", "-q", "--no-edit", "feat/login-t1")
        squashed = self.merged_on_the_host(squash=True)
        tip = git(self.root, "rev-parse", "feat/login")
        code, out, _ = self.close("--evidence", URL, found=pull_request("merged", squashed, tip))
        self.assertEqual(0, code, out)
        self.assertFalse(track.exists())
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_close_after_squash_with_the_branch_gone_names_the_stale_worktree(self):
        track = self.track_worktree(1)
        git(self.root, "merge", "-q", "--no-edit", "feat/login-t1")
        squashed = self.merged_on_the_host(squash=True)
        tip = git(self.root, "rev-parse", "feat/login")
        self.delete_the_feature_branch()
        code, out, _ = self.close("--evidence", URL, found=pull_request("merged", squashed, tip))
        self.assertEqual(1, code, out)
        self.assertIn("failed merged: feat/login-t1 holds commits the merge does not contain", out)
        self.assertIn("feat/login is gone", self.line(out, "cause:"))
        self.assertIn(f"gin worktree cleanup {EPIC}.1", self.line(out, "next:"))
        self.assertNotIn("into feat/login", self.line(out, "next:"))
        self.assertTrue(track.is_dir())

    def test_close_ignores_a_recorded_branch_that_is_not_a_plain_name(self):
        # recorded before the merge: the workflow starts no later than the second of the merge commit
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; @{-1}"})
        merged = self.merged_on_the_host()
        git(self.root, "checkout", "-q", "main")
        git(self.root, "checkout", "-q", "feat/login")  # `@{-1}` now names main
        code, out, _ = self.close("--evidence", merged)
        self.assertEqual(0, code, out)
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def test_close_updates_a_base_that_a_linked_worktree_holds(self):
        remote = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(remote))
        git(self.root, "remote", "set-url", "origin", str(remote))
        git(self.root, "push", "-q", "-u", "origin", "main")
        git(self.root, "push", "-q", "-u", "origin", "feat/login")
        other = self.tmp / "other"
        git(self.tmp, "clone", "-q", str(remote), str(other))
        git(other, "config", "user.email", "o@example.com")
        git(other, "config", "user.name", "O")
        git(other, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "origin/feat/login")
        merged = git(other, "rev-parse", "HEAD")
        git(other, "push", "-q", "origin", "main")
        git(self.root, "fetch", "-q", "origin")
        git(self.root, "checkout", "-q", "-b", "parking", "main")
        held = self.tmp / "held"
        git(self.root, "worktree", "add", "-q", str(held), "main")
        code, out, _ = self.close("--evidence", merged, cwd=held)
        self.assertEqual(0, code, out)
        self.assertEqual(merged, git(held, "rev-parse", "HEAD"))
        self.assertEqual("parking", git(self.root, "branch", "--show-current"))
        self.assertEqual("closed", self.bead(EPIC)["status"])

    def standalone_on(self, branch: str, evidence: str) -> str:
        """The closed standalone bead `solo` with one commit on `branch`, merged on the host; HEAD on `branch`."""
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": evidence}, "solo")
        git(self.root, "checkout", "-q", "-b", branch, "main")
        self.write("src/typo.py", "# fixed\n")
        self.commit("fix: the typo")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", branch)
        merged = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", branch)
        return merged

    def test_close_standalone_on_its_feat_branch(self):
        merged = self.standalone_on("feat/solo", "solo")
        found = pull_request("merged", merged, git(self.root, "rev-parse", "feat/solo"))
        code, out, _ = self.close("--evidence", merged, "--actor", "lead@corp.com", workflow="solo", found=found)
        self.assertEqual(0, code, out)
        self.assertEqual("", git(self.root, "branch", "--list", "feat/solo"))

    def test_close_does_not_take_the_current_branch_as_the_feature_branch(self):
        merged = self.standalone_on("fix/typo", "solo")
        before = self.snapshot()
        code, out, _ = self.close("--evidence", merged, "--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on fix/typo", out)
        self.assertIn("cause: close runs on feat/solo or on main", out)
        self.assertEqual(before, self.snapshot())
        self.assertNotEqual("", git(self.root, "branch", "--list", "fix/typo"))


class TestStandaloneElsewhere(ShipMergeCase):
    """A standalone bead that recorded no branch ships `feat/<bead>`, never the branch the checkout happens to be on."""

    def setUp(self):
        super().setUp()
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo"}, "solo")
        self.solo = self.tmp / "solo-tree"
        git(self.root, "worktree", "add", "-q", "-b", "feat/solo", str(self.solo), "main")
        self.write("src/typo.py", "# fixed\n", self.solo)
        self.commit("fix: the typo", self.solo)

    def snapshot(self) -> dict:
        events = self.root / ".agent-workflow/runtime/events.jsonl"
        return {"refs": git(self.root, "for-each-ref"), "status": git(self.root, "status", "--porcelain"),
                "events": events.read_text(encoding="utf-8"),
                "tracker": {str(p): p.read_text(encoding="utf-8")
                            for p in sorted((self.root / ".planning/tasks").rglob("*.md"))}}

    def ship_solo(self, subcommand: str, *args: str, cwd: Path | None = None) -> tuple[int, str, str]:
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            return self.ship(subcommand, *args, workflow="solo", cwd=cwd)

    def free_solo(self) -> None:
        git(self.root, "worktree", "remove", "--force", str(self.solo))

    def test_check_refuses_another_feat_checkout(self):
        code, out, _ = self.ship_solo("check")
        self.assertEqual(1, code, out)
        self.assertEqual("failed branch: HEAD is on feat/login", out.splitlines()[0])
        self.assertIn("cause: check runs on feat/solo", out)
        self.assertIn(f"next: run gin ship check from {self.solo}", out)

    def test_merge_refuses_another_feat_checkout_and_writes_nothing(self):
        before = self.snapshot()
        code, out, _ = self.ship_solo("merge", "--actor", "lead@corp.com")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on feat/login", out)
        self.assertIn("cause: merge runs on feat/solo", out)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn("feat/solo", git(self.root, "branch", "--merged", "main"))
        events = (self.root / ".agent-workflow/runtime/events.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("delivery.shipped", events)

    def test_pr_and_discard_refuse_another_feat_checkout(self):
        for subcommand in ("pr", "discard"):
            with self.subTest(subcommand):
                code, out, _ = self.ship_solo(subcommand)
                self.assertEqual(1, code, out)
                self.assertIn("failed branch: HEAD is on feat/login", out)
                self.assertIn(f"cause: {subcommand} runs on feat/solo", out)
        self.assertEqual([], [call for call in calls(self.bin) if call[0] == "gh"])

    def test_next_names_git_checkout_without_a_worktree(self):
        self.free_solo()
        code, out, _ = self.ship_solo("check")
        self.assertEqual(1, code, out)
        self.assertIn("next: git checkout feat/solo, then run gin ship check again", out)

    def test_refuses_a_non_feat_branch(self):
        git(self.root, "checkout", "-q", "-b", "fix/typo", "main")
        code, out, _ = self.ship_solo("check")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on fix/typo", out)
        self.assertIn("cause: check runs on feat/solo", out)

    def test_own_checkout_is_unchanged(self):
        code, out, _ = self.ship_solo("check", "--format", "json", cwd=self.solo)
        names = [step["name"] for step in json.loads(out)["steps"]]
        self.assertEqual([step.__name__.replace("_", " ") for step in ship.CHECK_STEPS], names)
        code, out, _ = self.ship_solo("merge", "--actor", "lead@corp.com", cwd=self.solo)
        self.assertEqual(0, code, out)

    def test_orchestrated_epic_check_is_unchanged(self):
        code, payload = self.check_json()
        names = [step["name"] for step in payload["steps"]]
        self.assertEqual([step.__name__.replace("_", " ") for step in ship.CHECK_STEPS], names)

    def test_recorded_branch_still_wins(self):
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        code, out, _ = self.ship_solo("merge", "--actor", "lead@corp.com")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on feat/login", out)
        self.assertIn("cause: merge runs on feat/solo", out)


if __name__ == "__main__":
    unittest.main()
