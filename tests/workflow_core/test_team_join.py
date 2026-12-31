"""`gin team join` (gin-workflow-team-onboarding, US-1): a team repository joined in one call, with `bd` and `gh` as
fake executables that record their arguments."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import (  # noqa: E402
    TEAM, calls, fake_bd, fake_cli, git, make_team_repo, path_with, run_cli_in_process, write,
)
from test_workspace import init_repo  # noqa: E402


class TestTeamJoin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.bin = self.base / "bin"
        self.remote_dir = self.base / "remote"
        self.remote_dir.mkdir()
        self.remote = self.remote_dir.as_uri()
        fake_cli(self.bin, "gh", [{"argv": ["auth", "status"], "stdout": "ok"}])
        fake_bd(self.bin)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, name: str = "r", *, email: str = "binh@corp.com", remote: str | None = "", extra: str = "",
             commit: bool = True) -> Path:
        """A team repository whose generated files (CODEOWNERS, template, hook) are committed, as a clone has them."""
        remote = self.remote if remote == "" else remote
        team = TEAM.format(host="github") + (f"  beads_sync:\n    remote: {remote}\n" if remote else "")
        root = make_team_repo(self.base / name, email=email, team=team, extra="artifacts:\n  spec_review: pr\n" + extra)
        init = run_cli_in_process(root, "team", "init", env=path_with(self.bin))
        self.assertEqual(0, init.returncode, init.stderr)
        if commit:
            git(root, "add", "-A")
            git(root, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "init")
        return root

    def join(self, root: Path, *args: str):
        return run_cli_in_process(root, "team", "join", *args, env=path_with(self.bin))

    def bd_calls(self) -> list[list[str]]:
        return [call[1:] for call in calls(self.bin) if call[0] == "bd" and call[1:] != ["--version"]]

    def tracked_changes(self, root: Path) -> list[str]:
        return [line for line in git(root, "status", "--porcelain").splitlines() if not line.startswith("??")]

    def test_fresh_member_joins_with_nothing_left(self):
        root = self.repo()
        self.assertFalse((root / ".beads").exists())
        result = self.join(root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertEqual("joined: binh@corp.com (be_lead, be_dev); nothing left to do", result.stdout.strip())
        self.assertIn(["init", "--remote", self.remote, "--non-interactive", "--skip-agents"], self.bd_calls())
        self.assertIn(["dolt", "pull"], self.bd_calls())
        self.assertIn(["dolt", "push"], self.bd_calls())
        self.assertTrue((root / ".beads/hooks/commit-msg").is_file())

    def test_unknown_email_is_a_step_and_other_steps_run(self):
        root = self.repo(email="stranger@corp.com")
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertIn("1. add stranger@corp.com to team.members (ask the lead)", result.stdout)
        self.assertEqual(1, len(result.stdout.strip().splitlines()), result.stdout)
        self.assertIn(["init", "--remote", self.remote, "--non-interactive", "--skip-agents"], self.bd_calls())
        self.assertTrue((root / ".beads/hooks/commit-msg").is_file())

    def test_host_not_logged_in_names_the_login_and_runs_none(self):
        root = self.repo()
        fake_cli(self.bin, "gh", [{"argv": ["auth", "status"], "exit": 1}])
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertEqual("1. run gh auth login", result.stdout.strip())
        self.assertEqual([], [call for call in calls(self.bin) if call[0] == "gh" and call[1:] != ["auth", "status"]])

    def test_existing_store_with_another_origin_is_left_alone(self):
        root = self.repo()
        self.assertEqual(0, self.join(root).returncode)
        other = "file:///elsewhere"
        (root / ".beads/remotes.json").write_text(json.dumps([{"name": "origin", "url": other}]), encoding="utf-8")
        before = len(self.bd_calls())
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertIn(other, result.stdout)
        self.assertIn("bd dolt remote remove origin", result.stdout)
        self.assertIn(f"bd dolt remote add origin {self.remote}", result.stdout)
        later = self.bd_calls()[before:]
        self.assertFalse([call for call in later if call[:3] in (["dolt", "remote", "add"], ["dolt", "remote", "remove"])
                          or call[:1] == ["init"]], later)
        self.assertEqual([{"name": "origin", "url": other}], json.loads((root / ".beads/remotes.json").read_text()))

    def test_existing_store_without_remote_gets_origin(self):
        root = self.repo()
        (root / ".beads/hooks").mkdir(parents=True)
        (root / ".beads/remotes.json").write_text("[]", encoding="utf-8")
        git(root, "config", "core.hooksPath", ".beads/hooks")
        result = self.join(root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn(["dolt", "remote", "add", "origin", self.remote], self.bd_calls())
        self.assertNotIn("init", [call[0] for call in self.bd_calls()])

    def test_old_bd_runs_no_init(self):
        root = self.repo()
        fake_bd(self.bin, version="1.3.3")
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertIn("1.3.3", result.stdout)
        self.assertIn("1.3.4", result.stdout)
        self.assertEqual([], [call for call in self.bd_calls() if call[0] == "init"])
        self.assertEqual(1, len(result.stdout.strip().splitlines()), result.stdout)

    def test_failed_init_quotes_the_bd_error(self):
        root = self.repo()
        fake_bd(self.bin, init_exit=1, init_stderr="Permission denied (publickey)")
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertIn("Permission denied (publickey)", result.stdout)

    def test_sync_conflict_is_a_step(self):
        root = self.repo()
        fake_bd(self.bin, sync_exit=1, sync_stderr="merge conflict in issues")
        result = self.join(root)
        self.assertEqual(1, result.returncode)
        self.assertIn("conflict", result.stdout)

    def test_beads_step_runs_before_the_hook(self):
        root = self.repo()
        self.assertEqual(0, self.join(root).returncode)
        self.assertEqual("init", self.bd_calls()[0][0])
        # bd init pointed git at .beads/hooks, and the shim went there, not into .git/hooks
        self.assertTrue((root / ".beads/hooks/commit-msg").is_file())
        self.assertFalse((root / ".git/hooks/commit-msg").exists())

    def test_second_run_changes_nothing(self):
        root = self.repo()
        self.assertEqual(0, self.join(root).returncode)
        inits = [call for call in self.bd_calls() if call[0] == "init"]
        self.assertEqual(1, len(inits))
        shim = (root / ".beads/hooks/commit-msg").read_text(encoding="utf-8")
        remotes = (root / ".beads/remotes.json").read_text(encoding="utf-8")
        again = self.join(root)
        self.assertEqual(0, again.returncode, again.stdout)
        self.assertEqual(inits, [call for call in self.bd_calls() if call[0] == "init"])
        self.assertNotIn(["dolt", "remote", "add", "origin", self.remote], self.bd_calls())
        self.assertEqual(shim, (root / ".beads/hooks/commit-msg").read_text(encoding="utf-8"))
        self.assertEqual(remotes, (root / ".beads/remotes.json").read_text(encoding="utf-8"))

    def test_json_output_keys(self):
        root = self.repo()
        ready = json.loads(self.join(root, "--format", "json").stdout)
        self.assertEqual({"status", "member", "done", "steps"}, set(ready))
        self.assertEqual("ready", ready["status"])
        self.assertEqual("binh@corp.com", ready["member"])
        self.assertEqual(["member", "beads_store", "hook", "host_cli", "beads_sync"], ready["done"])
        self.assertEqual([], ready["steps"])
        fake_cli(self.bin, "gh", [{"argv": ["auth", "status"], "exit": 1}])
        left = json.loads(self.join(root, "--format", "json").stdout)
        self.assertEqual("steps_left", left["status"])
        self.assertEqual([{"check": "host_cli", "action": "run gh auth login"}], left["steps"])
        git(root, "config", "user.email", "nobody@corp.com")
        unknown = json.loads(self.join(root, "--format", "json").stdout)
        self.assertIsNone(unknown["member"])
        self.assertEqual("member", unknown["steps"][0]["check"])

    def test_exit_two_without_team_config(self):
        bare = self.base / "bare"
        bare.mkdir()
        git(bare, "init", "-q", "-b", "main")
        result = self.join(bare)
        self.assertEqual(2, result.returncode)
        self.assertIn("gin setup is required", result.stderr)
        plain = make_team_repo(self.base / "plain", team="project:\n  shape: backend\n")
        result = self.join(plain)
        self.assertEqual(2, result.returncode)
        self.assertIn("team mode is off", result.stderr)

    def test_no_tracked_file_changes(self):
        root = self.repo()
        self.assertEqual(0, self.join(root).returncode)
        self.assertEqual([], self.tracked_changes(root))
        self.assertEqual(0, self.join(root).returncode)
        self.assertEqual([], self.tracked_changes(root))

    def test_without_a_beads_remote_there_is_no_beads_step(self):
        root = self.repo("nobeads", remote=None)
        result = self.join(root, "--format", "json")
        payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode, result.stdout)
        self.assertEqual(["member", "hook", "host_cli"], payload["done"])
        self.assertEqual([], self.bd_calls())

    def test_commit_convention_none_has_no_hook_step(self):
        root = self.repo("nohook", extra="", remote=None)
        config = root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace("  host: github\n",
                                                                     "  host: github\n  commit_convention: none\n"),
                          encoding="utf-8")
        payload = json.loads(self.join(root, "--format", "json").stdout)
        self.assertNotIn("hook", payload["done"])
        self.assertEqual([], payload["steps"])

    def test_missing_hook_file_and_leftover_doctor_checks(self):
        root = self.repo(commit=False)
        (root / ".githooks/commit-msg").unlink()
        write(root, ".github/CODEOWNERS", "# stale\n")
        steps = json.loads(self.join(root, "--format", "json").stdout)["steps"]
        by_check = {step["check"]: step["action"] for step in steps}
        self.assertIn("gin team init", by_check["hook"])
        self.assertIn("codeowners", by_check)
        self.assertNotIn("bd_version", by_check)
        self.assertNotIn("beads_remote", by_check)

    def test_workspace_children_get_the_hook(self):
        manifest = """workspace:
  repos:
    - path: services/order-api
      url: file:///unused
      shape: backend
    - path: web/shop
      url: file:///unused
      shape: frontend
"""
        team = TEAM.format(host="github") + f"  beads_sync:\n    remote: {self.remote}\n"
        root = make_team_repo(self.base / "ws", team=team, extra="artifacts:\n  spec_review: pr\n" + manifest)
        init_repo(root / "services/order-api")
        init_repo(root / "web/shop")
        init = run_cli_in_process(root, "team", "init", "--all-repos", env=path_with(self.bin))
        self.assertEqual(0, init.returncode, init.stderr)
        git(root, "add", "-A")
        git(root, "-c", "core.hooksPath=/dev/null", "commit", "-qm", "init")
        result = self.join(root)
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        for child in ("services/order-api", "web/shop"):
            self.assertTrue((root / child / ".git/hooks/commit-msg").is_file(), child)
        # a child without its generated hook file is a person step naming the child
        (root / "web/shop/.githooks/commit-msg").unlink()
        again = self.join(root)
        self.assertEqual(1, again.returncode)
        self.assertIn("web/shop", again.stdout)
        self.assertIn("gin team init --all-repos", again.stdout)


if __name__ == "__main__":
    unittest.main()
