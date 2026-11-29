"""`gin hooks install|run`: shims, idempotence, first-failure stop, push filtering."""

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

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))

from workflow_core import hooks, setup_service, verification  # noqa: E402
from workflow_core.configuration import ConfigValidationError  # noqa: E402
from workflow_core.events import WorkflowEventStore  # noqa: E402
from tests.workflow_core.test_workspace import init_repo, make_workspace  # noqa: E402

CONFIG = """schema_version: "2.7"
project:
  rigor: {rigor}
verify:
  checks:
    lint: '{lint}'
    typecheck: ""
    test: '{test}'
    build: ""
    e2e: ""
"""
ZERO = "0" * 40


def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=True).stdout.strip()


def make_repo(base, *, lint="true", test="true", rigor="standard", extra="", run_at=""):
    root = Path(base)
    git(root, "init", "-q")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    (root / ".agent-workflow").mkdir()
    text = CONFIG.format(rigor=rigor, lint=lint, test=test)
    if run_at:
        text = text.replace("verify:\n", f"verify:\n  run_at: {run_at}\n")
    (root / ".agent-workflow/config.yaml").write_text(text + extra)
    (root / "f.txt").write_text("x")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init", "--no-verify")
    return root


def push_ref(root):
    return f"refs/heads/main {git(root, 'rev-parse', 'HEAD')} refs/heads/main {ZERO}"


class TestHooksStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def status(self, root):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = hooks.main(["status", "--repository", str(root)])
        return code, json.loads(out.getvalue())

    def test_us8_missing_hook_is_not_ok(self):
        code, report = self.status(make_repo(self.tmp.name))
        self.assertEqual(1, code)
        self.assertEqual((False, "missing"), (report["ok"], report["hooks"]["pre-commit"]))
        self.assertEqual(["lint", "test"], report["verify_commands"])

    def test_us8_hooks_and_commands_in_place_are_ok(self):
        root = make_repo(self.tmp.name)
        hooks.install(root)
        code, report = self.status(root)
        self.assertEqual((0, True), (code, report["ok"]))

    def test_us8_no_verify_commands_is_not_ok(self):
        root = make_repo(self.tmp.name, lint="", test="")
        hooks.install(root)
        code, report = self.status(root)
        self.assertEqual((1, False, []), (code, report["ok"], report["verify_commands"]))


    def test_run_at_host_needs_only_the_pre_commit_commands(self):
        root = make_repo(self.tmp.name, test="", run_at="host")
        hooks.install(root)
        code, report = self.status(root)
        self.assertEqual((0, True, "host", ["lint"]), (code, report["ok"], report["run_at"], report["verify_commands"]))

    def test_run_at_host_without_pre_commit_commands_is_still_ok(self):
        root = make_repo(self.tmp.name, lint="", test="true", run_at="host")
        hooks.install(root)
        code, report = self.status(root)
        self.assertEqual((0, True, []), (code, report["ok"], report["verify_commands"]))


class TestHooksInstall(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_install_is_idempotent(self):
        first = hooks.install(self.root)
        self.assertEqual("installed", first["status"])
        self.assertEqual({"pre-commit": "installed", "pre-push": "installed"}, first["hooks"])
        hook = self.root / ".git/hooks/pre-push"
        if os.name != "nt":  # POSIX permission bits
            self.assertEqual(0o755, hook.stat().st_mode & 0o777)
        self.assertIn("hooks run pre-push", hook.read_text())
        again = hooks.install(self.root)
        self.assertEqual({"pre-commit": "unchanged", "pre-push": "unchanged"}, again["hooks"])

    def test_install_keeps_the_push_connection_alive_during_pre_push(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            for name in ("GIT_SSH", "GIT_SSH_COMMAND"):
                os.environ.pop(name, None)
            self.assertEqual("set", hooks.install(self.root)["ssh_keepalive"])
            self.assertEqual(hooks.SSH_KEEPALIVE, git(self.root, "config", "--local", "core.sshCommand"))
            git(self.root, "config", "core.sshCommand", "ssh -i key")
            self.assertEqual("kept", hooks.install(self.root)["ssh_keepalive"])
            self.assertEqual("ssh -i key", git(self.root, "config", "core.sshCommand"))

    def test_install_leaves_ssh_alone_when_the_environment_chooses_it(self):
        with mock.patch.dict(os.environ, {"GIT_SSH": "plink"}):
            self.assertEqual("kept", hooks.install(self.root)["ssh_keepalive"])
        self.assertEqual("", subprocess.run(["git", "config", "core.sshCommand"], cwd=self.root,
                                            text=True, capture_output=True).stdout)

    def test_install_reports_a_keepalive_it_cannot_write(self):
        failing = subprocess.CompletedProcess([], 1, b"", b"")
        real_run = subprocess.run
        def run(argv, **kwargs):
            return failing if argv[:3] == ["git", "config", "--local"] else real_run(argv, **kwargs)
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.object(hooks.subprocess, "run", run):
            for name in ("GIT_SSH", "GIT_SSH_COMMAND"):
                os.environ.pop(name, None)
            result = hooks.install(self.root)
        self.assertEqual(("installed", "failed"), (result["status"], result["ssh_keepalive"]))

    def test_foreign_hook_is_kept(self):
        foreign = self.root / ".git/hooks/pre-commit"
        foreign.write_text("#!/bin/sh\necho mine\n")
        result = hooks.install(self.root)
        self.assertEqual("occupied", result["status"])
        self.assertEqual("occupied", result["hooks"]["pre-commit"])
        self.assertEqual("installed", result["hooks"]["pre-push"])
        self.assertEqual("#!/bin/sh\necho mine\n", foreign.read_text())

    def test_missing_hooks_path_is_reported_not_created(self):
        git(self.root, "config", "core.hooksPath", str(self.root / "nope"))
        result = hooks.install(self.root)
        self.assertEqual("missing", result["status"])
        self.assertFalse((self.root / "nope").exists())

    def test_status(self):
        self.assertEqual({"pre-commit": "missing", "pre-push": "missing"}, hooks.status(self.root))
        hooks.install(self.root)
        self.assertEqual({"pre-commit": "ok", "pre-push": "ok"}, hooks.status(self.root))

    def test_chained_foreign_hook_counts_as_ok(self):
        (self.root / ".git/hooks/pre-push").write_text('#!/bin/sh\nmy-tool\nexec gin hooks run pre-push "$@"\n')
        self.assertEqual("ok", hooks.status(self.root)["pre-push"])
        (self.root / ".git/hooks/pre-commit").write_text("#!/bin/sh\necho mine\n")
        self.assertEqual("occupied", hooks.status(self.root)["pre-commit"])
        actions = setup_service.doctor(repository=self.root)["actions"]
        self.assertTrue(any("pre-commit" in a and "hooks run pre-commit" in a for a in actions), actions)

    def test_install_reports_a_chained_foreign_hook_as_chained(self):
        chained = '#!/bin/sh\nmy-tool\nexec gin hooks run pre-push\n'
        (self.root / ".git/hooks/pre-push").write_text(chained)
        result = hooks.install(self.root)
        self.assertEqual(("installed", "chained"), (result["status"], result["hooks"]["pre-push"]))
        self.assertEqual(chained, (self.root / ".git/hooks/pre-push").read_text())

    def test_doctor_reports_hooks_without_flipping_health(self):
        payload = setup_service.doctor(repository=self.root)
        self.assertEqual({"pre-commit": "missing", "pre-push": "missing"}, payload["checks_details"]["hooks"])
        self.assertTrue(any(action.startswith("hooks: pre-push is missing") for action in payload["actions"]))
        self.assertTrue(all(payload["checks"].get(name, True) for name in ("configuration",)))


    def test_install_rewrites_a_legacy_hook(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\n# generated by gin-workflow hooks install: pre-commit\n"
                        'exec gin-workflow hooks run pre-commit "$@"\n', encoding="utf-8")
        self.assertEqual("stale", hooks.status(self.root)["pre-commit"])
        self.assertEqual("installed", hooks.install(self.root)["hooks"]["pre-commit"])
        text = hook.read_text(encoding="utf-8")
        self.assertIn('exec "$gin" hooks run pre-commit "$@"', text)
        self.assertIn(hooks.STABLE, text)
        self.assertNotIn("gin-workflow", text)
        self.assertEqual("ok", hooks.status(self.root)["pre-commit"])

    def test_install_replaces_an_older_gin_shim(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\n# generated by gin hooks install: pre-commit\n"
                        'command -v gin >/dev/null 2>&1 || { echo "gin is not on PATH; run ./install.sh" >&2; exit 1; }\n'
                        'exec gin hooks run pre-commit "$@"\n', encoding="utf-8")
        self.assertEqual("outdated", hooks.status(self.root)["pre-commit"])
        self.assertEqual("installed", hooks.install(self.root)["hooks"]["pre-commit"])
        self.assertEqual("ok", hooks.status(self.root)["pre-commit"])

    def test_a_hook_chaining_the_stable_lookup_counts_as_ok(self):
        (self.root / ".git/hooks/pre-push").write_text(
            f'#!/bin/sh\nmy-tool\n{hooks.chain_line("pre-push")}\n', encoding="utf-8")
        self.assertEqual("ok", hooks.status(self.root)["pre-push"])
        self.assertEqual("chained", hooks.install(self.root)["hooks"]["pre-push"])

    @unittest.skipIf(os.name == "nt", "runs the hook through sh")
    def test_hook_prefers_the_stable_shim_then_path_then_fails(self):
        hooks.install(self.root)
        hook = self.root / ".git/hooks/pre-commit"
        home = Path(self.tmp.name) / "home"
        stable = home / ".local/share/gin/bin/gin"
        stable.parent.mkdir(parents=True)
        stable.write_text('#!/bin/sh\necho "stable $*"\n', encoding="utf-8")
        stable.chmod(0o755)
        bindir = Path(self.tmp.name) / "pathbin"
        bindir.mkdir()
        (bindir / "gin").write_text('#!/bin/sh\necho "path $*"\n', encoding="utf-8")
        (bindir / "gin").chmod(0o755)
        env = {"HOME": str(home), "PATH": f"{bindir}:/usr/bin:/bin"}
        run = lambda: subprocess.run(["sh", str(hook)], capture_output=True, text=True, env=env)
        self.assertEqual("stable hooks run pre-commit\n", run().stdout)
        stable.unlink()
        self.assertEqual("path hooks run pre-commit\n", run().stdout)
        (bindir / "gin").unlink()
        failed = run()
        self.assertEqual(1, failed.returncode)
        self.assertIn("gin not found; open Claude Code once or run gin hooks install", failed.stderr)

    def test_a_chained_legacy_call_is_stale(self):
        hook = self.root / ".git/hooks/pre-push"
        hook.write_text('#!/bin/sh\nmy-check && gin-workflow hooks run pre-push "$@"\n', encoding="utf-8")
        self.assertEqual("stale", hooks.status(self.root)["pre-push"])
        self.assertEqual("chained", hooks.install(self.root)["hooks"]["pre-push"])

    def test_doctor_tells_how_to_fix_a_stale_hook(self):
        hook = self.root / ".git/hooks/pre-push"
        hook.write_text('#!/bin/sh\nmy-check && gin-workflow hooks run pre-push "$@"\n', encoding="utf-8")
        actions = setup_service.doctor(repository=self.root)["actions"]
        self.assertIn("hooks: pre-push still calls gin-workflow; run gin hooks install, "
                      "or in a hook you wrote replace gin-workflow hooks run with gin hooks run", actions)

    def test_uninstall_removes_the_hooks_install_wrote(self):
        hooks.install(self.root)
        result = hooks.uninstall(self.root)
        self.assertEqual(("removed", {"pre-commit": "removed", "pre-push": "removed"}),
                         (result["status"], result["hooks"]))
        active = Path(result["path"])
        self.assertFalse((active / "pre-commit").exists() or (active / "pre-push").exists())

    def test_uninstall_leaves_a_chained_and_a_foreign_hook(self):
        active = Path(hooks.install(self.root)["path"])
        (active / "pre-commit").write_text('#!/bin/sh\nnpx lint-staged\nexec gin hooks run pre-commit "$@"\n')
        (active / "pre-push").write_text("#!/bin/sh\necho mine\n")
        result = hooks.uninstall(self.root)
        self.assertEqual(("chained", {"pre-commit": "chained", "pre-push": "foreign"}),
                         (result["status"], result["hooks"]))
        self.assertIn("npx lint-staged", (active / "pre-commit").read_text())
        self.assertEqual("#!/bin/sh\necho mine\n", (active / "pre-push").read_text())

    def test_uninstall_reports_absent_hooks_and_exits_zero(self):
        self.assertEqual({"pre-commit": "absent", "pre-push": "absent"}, hooks.uninstall(self.root)["hooks"])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(0, hooks.main(["uninstall", "--repository", str(self.root)]))
        self.assertIn("pre-commit: absent", out.getvalue())

    def test_uninstall_exits_one_while_a_chained_hook_still_calls_gin(self):
        active = Path(hooks.install(self.root)["path"])
        (active / "pre-push").write_text('#!/bin/sh\nexec gin hooks run pre-push "$@"\n')
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(1, hooks.main(["uninstall", "--repository", str(self.root)]))
        self.assertIn(f"remove `exec gin hooks run pre-push` from {active / 'pre-push'}", err.getvalue())


class TestHooksRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, name, **kwargs):
        path = self.base / name
        path.mkdir()
        return make_repo(path, **kwargs)

    def test_pre_commit_runs_only_lint_and_typecheck(self):
        self.assertNotEqual(0, hooks.run(self.repo("a", lint="false", test="false"), "pre-commit"))
        self.assertEqual(0, hooks.run(self.repo("b", lint="true", test="false"), "pre-commit"))

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_pre_push_runs_test_and_stops_at_first_failure(self):
        root = self.repo("a", test="echo ran >> ran.txt; false")
        self.assertNotEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("ran\n", (root / "ran.txt").read_text())

    def test_pre_push_skips_tags_deletes_and_other_shas(self):
        root = self.repo("a", test="false")
        head = git(root, "rev-parse", "HEAD")
        for ref in (f"refs/tags/v1 {head} refs/tags/v1 {ZERO}",
                    f"HEAD {head} refs/tags/v1 {ZERO}",
                    f"(delete) {ZERO} refs/heads/x {head}",
                    f"refs/heads/other {'a' * 40} refs/heads/other {ZERO}"):
            self.assertEqual(0, hooks.run(root, "pre-push", [ref]), ref)

    def test_empty_verify_commands_exit_zero(self):
        root = self.repo("a", lint="", test="")
        self.assertEqual(0, hooks.run(root, "pre-commit"))
        self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))

    def test_run_at_host_pre_push_runs_nothing_and_records_nothing(self):
        root = self.repo("h", test="echo ran >> ran.txt; false", run_at="host")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
            self.assertEqual(0, verification.run(root))
        self.assertFalse((root / "ran.txt").exists())
        self.assertIn("gin pre-push: the host CI runs the tests (verify.run_at: host); nothing to run", err.getvalue())
        self.assertFalse((root / ".agent-workflow/runtime/events.jsonl").exists())

    def test_run_at_host_pre_commit_still_runs_lint(self):
        root = self.repo("h", lint="false", run_at="host")
        self.assertNotEqual(0, hooks.run(root, "pre-commit"))

    def test_run_at_push_and_track_still_run_and_skip_a_proven_tree(self):
        for mode in ("push", "track"):
            root = self.repo(mode, test="echo run>> ran.txt", run_at=mode)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
                self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
            self.assertEqual("run\n", (root / "ran.txt").read_text(), mode)
            self.assertIn("already passed on this tree", err.getvalue())

    def test_us6_env_prefix_is_split_off_the_command(self):
        calls = []
        def fake_run(command, **kwargs):
            calls.append((command, kwargs["env"]))
            return subprocess.CompletedProcess(command, 0)
        with mock.patch.object(hooks.subprocess, "run", fake_run):
            hooks._run_commands("pre-commit", [("test", "PYTHONPATH=src A_B=x=y python -m unittest")], Path("."), {"PATH": "p"})
        self.assertEqual([("python -m unittest", {"PATH": "p", "PYTHONPATH": "src", "A_B": "x=y"})], calls)

    def test_us6_command_without_prefix_is_unchanged(self):
        calls = []
        with mock.patch.object(hooks.subprocess, "run", lambda command, **kwargs: calls.append(command) or subprocess.CompletedProcess(command, 0)):
            hooks._run_commands("pre-commit", [("test", "echo A=1; ls -l=x")], Path("."), {})
        self.assertEqual(["echo A=1; ls -l=x"], calls)

    def test_env_prefix_stops_at_shell_metacharacters(self):
        for command in ('A="x y" cmd', "A='x y' cmd", "A=$HOME cmd", "A=x;rm cmd"):
            with self.subTest(command=command):
                self.assertEqual((command, {}), hooks._split_env_prefix(command))

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_git_env_is_stripped(self):
        root = self.repo("a", lint='test -z "$GIT_INDEX_FILE"')
        os.environ["GIT_INDEX_FILE"] = "/nonexistent"
        try:
            self.assertEqual(0, hooks.run(root, "pre-commit"))
        finally:
            del os.environ["GIT_INDEX_FILE"]

    def test_package_checks_run_in_the_package_directory(self):
        extra = ("  packages:\n    - path: pkg\n      shape: library\n      verify:\n"
                 "        checks:\n          test: \"touch ../pkg-ran\"\n")
        root = self.repo("a", test="true", extra="")
        config = root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text().replace("project:\n  rigor: standard\n",
                                                     "project:\n  rigor: standard\n" + extra))
        (root / "pkg").mkdir()
        self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertTrue((root / "pkg-ran").exists())

    def monorepo(self, name, paths=("web", "api")):
        """A package per path as written in the config; each check leaves `<check>-<directory>` at the root,
        the root `test` leaves `test-root`."""
        root = self.repo(name, test="touch test-root")
        packages = "".join(f"    - path: {path}\n      shape: library\n      verify:\n        checks:\n"
                           f"          lint: \"touch ../lint-{Path(path).name}\"\n"
                           f"          test: \"touch ../test-{Path(path).name}\"\n" for path in paths)
        config = root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text().replace("  rigor: standard\n", "  rigor: standard\n  packages:\n" + packages))
        for path in paths:
            (root / path).mkdir()
            (root / path / "x.txt").write_text("x")
        git(root, "add", "-A")
        git(root, "commit", "-qm", "packages", "--no-verify")
        return root

    def commit_change(self, root, *paths):
        """Commit a change to `paths`; the pre-push line of a push from the commit before it to the new HEAD."""
        before = git(root, "rev-parse", "HEAD")
        for path in paths:
            (root / path).write_text("changed")
        git(root, "add", *paths)
        git(root, "commit", "-qm", "change", "--no-verify")
        return f"refs/heads/main {git(root, 'rev-parse', 'HEAD')} refs/heads/main {before}"

    def ran(self, root, check):
        """Where `check` ran since the last call; the marker files are removed so the next run starts clean."""
        found = sorted(path.name[len(check) + 1:] for path in root.glob(f"{check}-*"))
        for path in root.glob(f"{check}-*"):
            path.unlink()
        return found

    def test_pre_push_runs_only_the_package_a_change_touches(self):
        root = self.monorepo("a")
        ref = self.commit_change(root, "web/x.txt")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-push", [ref]))
        self.assertEqual(["root", "web"], self.ran(root, "test"))
        self.assertIn("gin pre-push: skipped api (no changed files)", err.getvalue())
        found, _ = verification.check(root, "HEAD")
        self.assertEqual(["test", "web:test"], found["commands"])

    def test_pre_push_runs_every_package_a_change_touches(self):
        root = self.monorepo("a")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, "web/x.txt", "api/x.txt")]))
        self.assertEqual(["api", "root", "web"], self.ran(root, "test"))

    def test_a_changed_file_outside_every_package_runs_all_packages(self):
        root = self.monorepo("a")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, "web/x.txt", "f.txt")]))
        self.assertEqual(["api", "root", "web"], self.ran(root, "test"))

    def test_an_unknown_pushed_range_runs_all_packages(self):
        root = self.monorepo("a")
        head = git(root, "rev-parse", "HEAD")
        for remote in (ZERO, "b" * 40):
            with self.subTest(remote=remote), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(0, hooks.run(root, "pre-push", [f"refs/heads/main {head} refs/heads/main {remote}"]))
                self.assertEqual(["api", "root", "web"], self.ran(root, "test"))
                (root / ".agent-workflow/runtime/events.jsonl").unlink()

    def untested(self, name, paths="[docs, NOTES.md]"):
        """A repository whose `test` leaves `ran.txt` and fails, with `verify.no_test_paths` set to `paths`."""
        root = self.repo(name, test="echo ran >> ran.txt; false")
        config = root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text().replace("verify:\n", f"verify:\n  no_test_paths: {paths}\n"))
        for directory in ("docs", ".planning"):
            (root / directory).mkdir()
        git(root, "add", "-A")
        git(root, "commit", "-qm", "paths", "--no-verify")
        return root

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_pre_push_runs_nothing_when_every_pushed_file_is_under_no_test_paths(self):
        root = self.untested("a")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, "docs/a.md", "NOTES.md")]))
        self.assertFalse((root / "ran.txt").exists())
        self.assertIn("gin pre-push: only docs, NOTES.md changed (verify.no_test_paths); nothing to run",
                      err.getvalue())
        self.assertFalse((root / ".agent-workflow/runtime/events.jsonl").exists())

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_pre_push_runs_the_checks_when_a_pushed_file_is_outside_no_test_paths(self):
        root = self.untested("a")
        for paths in (("docs/a.md", "f.txt"), ("docs2.md",)):
            with self.subTest(paths=paths), contextlib.redirect_stderr(io.StringIO()):
                self.assertNotEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, *paths)]))
                self.assertEqual("ran\n", (root / "ran.txt").read_text())
                (root / "ran.txt").unlink()

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_pre_push_runs_the_checks_when_the_pushed_range_is_unknown(self):
        root = self.untested("a")
        self.commit_change(root, "docs/a.md")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertNotEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("ran\n", (root / "ran.txt").read_text())

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_pre_push_runs_the_checks_when_the_pushed_commits_change_no_file(self):
        root = self.untested("a")
        before = git(root, "rev-parse", "HEAD")
        git(root, "commit", "-qm", "empty", "--allow-empty", "--no-verify")
        line = f"refs/heads/main {git(root, 'rev-parse', 'HEAD')} refs/heads/main {before}"
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertNotEqual(0, hooks.run(root, "pre-push", [line]))
        self.assertEqual("ran\n", (root / "ran.txt").read_text())
        self.assertNotIn("verify.no_test_paths", err.getvalue())

    @unittest.skipIf(os.name == "nt", "the verify command is POSIX sh syntax")
    def test_no_test_paths_takes_a_trailing_slash_and_evidence_run_still_runs(self):
        root = self.untested("a", paths='[".planning/"]')
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, ".planning/roadmap.md")]))
            self.assertFalse((root / "ran.txt").exists())
            self.assertNotEqual(0, verification.run(root))
        self.assertEqual("ran\n", (root / "ran.txt").read_text())

    def test_no_test_paths_must_be_a_list_of_paths(self):
        for index, value in enumerate(("docs", '[""]', "[1]")):
            root = self.untested(f"bad{index}", paths=value)
            with self.subTest(value=value), self.assertRaises(ConfigValidationError):
                hooks.run(root, "pre-push", [self.commit_change(root, "docs/a.md")])

    def test_evidence_run_runs_all_packages_and_covers_a_later_scoped_push(self):
        root = self.monorepo("a")
        ref = self.commit_change(root, "web/x.txt")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, verification.run(root))
            self.assertEqual(["api", "root", "web"], self.ran(root, "test"))
            self.assertEqual(0, hooks.run(root, "pre-push", [ref]))
        self.assertEqual([], self.ran(root, "test"))
        self.assertIn("test, web:test already passed on this tree", err.getvalue())

    def test_pre_commit_runs_only_the_packages_with_staged_files(self):
        root = self.monorepo("a")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-commit"))
            self.assertEqual([], self.ran(root, "lint"))
            (root / "api/x.txt").write_text("changed")
            git(root, "add", "api/x.txt")
            self.assertEqual(0, hooks.run(root, "pre-commit"))
        self.assertEqual(["api"], self.ran(root, "lint"))
        self.assertIn("gin pre-commit: skipped web (no changed files)", err.getvalue())

    def test_package_paths_match_as_directories_however_written(self):
        root = self.monorepo("a", paths=("web/", "./api", "webapp"))
        for change, expected in (("webapp/x.txt", ["webapp"]), ("web/x.txt", ["web"]), ("api/x.txt", ["api"])):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(0, hooks.run(root, "pre-push", [self.commit_change(root, change)]))
            self.assertEqual(sorted(["root", *expected]), self.ran(root, "test"), change)

    def gin_env(self):
        """The environment of a git command whose hooks find `gin` on PATH."""
        bin_dir = self.base / "bin"
        bin_dir.mkdir(exist_ok=True)
        wrapper = bin_dir / "gin"
        wrapper.write_text(f'#!/bin/sh\nexec python3 "{SCRIPTS / "gin"}" "$@"\n')
        wrapper.chmod(0o755)
        return {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}

    def test_real_git_commit_runs_only_the_packages_in_the_index_it_commits(self):
        root, env = self.monorepo("a"), self.gin_env()
        hooks.install(root)
        (root / "web/x.txt").write_text("changed")
        committed = subprocess.run(["git", "commit", "-qam", "web"], cwd=root, env=env, capture_output=True, text=True)
        self.assertEqual(0, committed.returncode, committed.stderr)
        self.assertEqual(["web"], self.ran(root, "lint"))
        self.assertIn("gin pre-commit: skipped api (no changed files)", committed.stderr)
        (root / "web/x.txt").write_text("again")
        (root / "api/x.txt").write_text("changed")
        committed = subprocess.run(["git", "commit", "-qm", "api", "--", "api/x.txt"], cwd=root, env=env,
                                   capture_output=True, text=True)
        self.assertEqual(0, committed.returncode, committed.stderr)
        self.assertEqual(["api"], self.ran(root, "lint"))

    def test_hooks_status_lists_every_package_check(self):
        root = self.monorepo("a")
        self.commit_change(root, "web/x.txt")
        self.assertEqual(["api:lint", "api:test", "lint", "test", "web:lint", "web:test"],
                         hooks.status_report(root)["verify_commands"])

    def test_real_git_push_runs_only_the_packages_the_pushed_commits_touch(self):
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        wrapper = bin_dir / "gin"
        wrapper.write_text(f'#!/bin/sh\nexec python3 "{SCRIPTS / "gin"}" "$@"\n')
        wrapper.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
        root = self.monorepo("a")
        git(self.base, "init", "-q", "--bare", str(self.base / "a.git"))
        git(root, "remote", "add", "origin", str(self.base / "a.git"))
        hooks.install(root)
        for change, expected in ((None, ["api", "root", "web"]), ("api/x.txt", ["api", "root"])):
            if change:
                self.commit_change(root, change)
            pushed = subprocess.run(["git", "push", "-q", "origin", "HEAD:refs/heads/main"], cwd=root, env=env,
                                    capture_output=True, text=True)
            self.assertEqual(0, pushed.returncode, pushed.stderr)
            self.assertEqual(expected, self.ran(root, "test"), change)

    def test_real_git_commit_is_blocked_by_installed_hook(self):
        root = self.repo("a", lint="false")
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        wrapper = bin_dir / "gin"
        wrapper.write_text(f'#!/bin/sh\nexec python3 "{SCRIPTS / "gin"}" "$@"\n')
        wrapper.chmod(0o755)
        hooks.install(root)
        (root / "f.txt").write_text("y")
        git(root, "add", "-A")
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
        blocked = subprocess.run(["git", "commit", "-qm", "x"], cwd=root, env=env, capture_output=True, text=True)
        self.assertNotEqual(0, blocked.returncode)
        self.assertIn("lint failed", blocked.stderr)

    def test_real_git_push_runs_the_installed_hook(self):
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        wrapper = bin_dir / "gin"
        wrapper.write_text(f'#!/bin/sh\nexec python3 "{SCRIPTS / "gin"}" "$@"\n')
        wrapper.chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
        for name, test, expected in (("ok", "true", 0), ("bad", "false", 1)):
            root = self.repo(name, test=test)
            remote = self.base / f"{name}.git"
            git(self.base, "init", "-q", "--bare", str(remote))
            git(root, "remote", "add", "origin", str(remote))
            hooks.install(root)
            pushed = subprocess.run(["git", "push", "-q", "origin", "HEAD:refs/heads/main"], cwd=root, env=env,
                                    capture_output=True, text=True)
            self.assertNotIn("unrecognized arguments", pushed.stderr)
            self.assertEqual(expected, int(pushed.returncode != 0), pushed.stderr)


if __name__ == "__main__":
    unittest.main()


class TestPassingRunRecords(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(os.path.realpath(self.tmp.name))
        self.root = make_repo(self.base)

    def other(self, name, **kwargs):
        path = self.base / name
        path.mkdir()
        return make_repo(path, **kwargs)

    def records(self, root):
        path = root / ".agent-workflow/runtime/events.jsonl"
        events = WorkflowEventStore(path).read_all() if path.is_file() else []
        return [event for event in events if event.event_type == verification.EVENT_TYPE]

    def test_us4_passing_pre_push_records_the_tested_tree(self):
        self.assertEqual(0, hooks.run(self.root, "pre-push", [push_ref(self.root)]))
        found, _ = verification.check(self.root, "HEAD")
        self.assertEqual(found["tree"], git(self.root, "rev-parse", "HEAD^{tree}"))
        self.assertEqual((found["hook"], found["commands"]), ("pre-push", ["test"]))

    def test_pre_push_skips_commands_already_proven_on_the_tree(self):
        root = self.other("b", test="echo run>> ran.txt")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("run\n", (root / "ran.txt").read_text())
        self.assertEqual(1, len(self.records(root)))
        self.assertIn("test already passed on this tree", err.getvalue())
        self.assertEqual(0, verification.run(root))
        self.assertEqual("run\n", (root / "ran.txt").read_text())

    def test_pre_push_reruns_when_the_record_lacks_a_configured_command(self):
        root = self.other("b", test="echo run>> ran.txt")
        verification.record(root, "pre-push", git(root, "rev-parse", "HEAD^{tree}"), ["pkg:test"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("run\n", (root / "ran.txt").read_text())
        self.assertEqual(2, len(self.records(root)))

    def test_pre_push_reruns_on_a_different_tree(self):
        root = self.other("b", test="echo run>> ran.txt")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
            (root / "f.txt").write_text("z")
            git(root, "commit", "-qam", "change", "--no-verify")
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("run\nrun\n", (root / "ran.txt").read_text())
        self.assertEqual(2, len(self.records(root)))

    def test_pre_push_runs_when_the_record_file_is_unreadable(self):
        root = self.other("b", test="echo run>> ran.txt")
        events = root / ".agent-workflow/runtime/events.jsonl"
        events.parent.mkdir(parents=True)
        events.write_text("not json\n")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual("run\n", (root / "ran.txt").read_text())
        self.assertIn("earlier runs not readable", err.getvalue())

    def test_us4_failing_run_records_nothing(self):
        root = self.other("b", test="false")
        self.assertNotEqual(0, hooks.run(root, "pre-push", [push_ref(root)]))
        self.assertEqual([], self.records(root))

    def test_us4_tracked_changes_record_nothing(self):
        (self.root / "f.txt").write_text("y")
        self.assertEqual(0, hooks.run(self.root, "pre-push", [push_ref(self.root)]))
        self.assertEqual([], self.records(self.root))

    def test_us4_pre_commit_records_nothing(self):
        self.assertEqual(0, hooks.run(self.root, "pre-commit"))
        self.assertEqual([], self.records(self.root))

    def test_us4_failed_record_warns_and_keeps_the_exit_code(self):
        err = io.StringIO()
        with mock.patch.object(verification, "record", side_effect=OSError("disk full")), \
                contextlib.redirect_stderr(err):
            self.assertEqual(0, hooks.run(self.root, "pre-push", [push_ref(self.root)]))
        self.assertIn("passing run not recorded: disk full", err.getvalue())

    def test_us4_check_needs_a_test_command(self):
        tree = git(self.root, "rev-parse", "HEAD^{tree}")
        self.assertEqual((None, f"no passing check recorded for tree {tree}"), verification.check(self.root, "HEAD"))
        verification.record(self.root, "pre-push", tree, ["lint"])
        found, reason = verification.check(self.root, "HEAD")
        self.assertIsNone(found)
        self.assertIn("ran no test command", reason)
        verification.record(self.root, "pre-push", tree, ["pkg:test"])
        self.assertIsNotNone(verification.check(self.root, "HEAD")[0])

    def test_us4_check_without_commit_needs_a_clean_tree(self):
        verification.record(self.root, "pre-push", git(self.root, "rev-parse", "HEAD^{tree}"), ["test"])
        self.assertIsNotNone(verification.check(self.root)[0])
        (self.root / "f.txt").write_text("y")
        found, reason = verification.check(self.root)
        self.assertIsNone(found)
        self.assertIn("commit them first", reason)

    def test_us4_evidence_cli_run_and_check(self):
        quiet = contextlib.redirect_stdout(io.StringIO())
        with quiet, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(1, verification.main(["check", "--repository", str(self.root)]))
            self.assertEqual(0, verification.main(["run", "--repository", str(self.root)]))
            self.assertEqual(0, verification.main(["check", "--commit", "HEAD", "--repository", str(self.root)]))
            (self.root / "f.txt").write_text("y")
            self.assertEqual(2, verification.main(["run", "--repository", str(self.root)]))

    def test_us4_record_from_a_linked_worktree_lands_in_the_main_checkout(self):
        tree = self.base / "wt"
        git(self.root, "worktree", "add", "-q", "-b", "track", str(tree))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(0, verification.run(tree))
        self.assertEqual(1, len(self.records(self.root)))
        self.assertIsNotNone(verification.check(self.root, "HEAD")[0])


class WorkspaceHookTests(unittest.TestCase):
    """Hooks fired in a child repository run that entry's checks and record in the workspace."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = make_workspace(Path(directory.name).resolve())
        self.child = self.root / "services/api"
        config = self.root / ".agent-workflow/config.yaml"
        text = config.read_text(encoding="utf-8").replace(
            'verify: {checks: {test: "echo api-test"}}', 'verify: {checks: {lint: "touch child-lint", test: "true"}}')
        config.write_text(text + "verify:\n  checks:\n    lint: touch parent-lint\n", encoding="utf-8")

    def hook(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = hooks.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def events(self):
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        return WorkflowEventStore(path).read_all() if path.is_file() else []

    def test_pre_commit_in_a_child_runs_only_the_entry_checks(self):
        code, _, _ = self.hook("run", "pre-commit", "--repository", str(self.child))
        self.assertEqual(0, code)
        self.assertTrue((self.child / "child-lint").is_file())
        self.assertFalse((self.child / "parent-lint").exists() or (self.root / "parent-lint").exists())

    def test_status_in_a_child_lists_the_entry_checks_only(self):
        _, out, _ = self.hook("status", "--repository", str(self.child))
        self.assertEqual(["services/api:lint", "services/api:test"], json.loads(out)["verify_commands"])

    def test_passing_pre_push_in_a_child_records_in_the_workspace(self):
        with mock.patch.object(sys, "stdin", io.StringIO(push_ref(self.child))):
            self.assertEqual(0, self.hook("run", "pre-push", "--repository", str(self.child))[0])
        self.assertEqual(1, len(self.events()))
        self.assertFalse((self.child / ".agent-workflow/runtime/events.jsonl").exists())
        with mock.patch.object(sys, "stdin", io.StringIO(push_ref(self.child))):
            code, _, err = self.hook("run", "pre-push", "--repository", str(self.child))
        self.assertEqual(0, code)
        self.assertIn("already passed on this tree", err)
        self.assertEqual(1, len(self.events()))

    def test_a_child_uses_the_parent_no_test_paths_on_its_own_paths(self):
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8") + "  no_test_paths: [docs]\n", encoding="utf-8")
        before = git(self.child, "rev-parse", "HEAD")
        (self.child / "docs").mkdir()
        (self.child / "docs/a.md").write_text("a", encoding="utf-8")
        git(self.child, "add", "docs/a.md")
        git(self.child, "commit", "-qm", "docs", "--no-verify")
        line = f"refs/heads/main {git(self.child, 'rev-parse', 'HEAD')} refs/heads/main {before}"
        with mock.patch.object(sys, "stdin", io.StringIO(line)):
            code, _, err = self.hook("run", "pre-push", "--repository", str(self.child))
        self.assertEqual(0, code)
        self.assertIn("gin pre-push: only docs changed (verify.no_test_paths); nothing to run", err)
        self.assertEqual([], self.events())

    def child_worktree(self):
        worktree = self.root / ".planning/worktrees/t1"
        git(self.child, "worktree", "add", "-q", str(worktree), "-b", "feat/t1", "main")
        return worktree

    def test_pre_commit_in_a_child_worktree_runs_the_checks_there(self):
        worktree = self.child_worktree()
        code, _, _ = self.hook("run", "pre-commit", "--repository", str(worktree))
        self.assertEqual(0, code)
        self.assertTrue((worktree / "child-lint").is_file())
        self.assertFalse((self.child / "child-lint").exists())

    def test_pre_push_in_a_child_worktree_records_the_worktree_tree(self):
        worktree = self.child_worktree()
        with mock.patch.object(sys, "stdin", io.StringIO(push_ref(worktree))):
            self.assertEqual(0, self.hook("run", "pre-push", "--repository", str(worktree))[0])
        self.assertFalse((self.child / "child-lint").exists())
        self.assertEqual([git(worktree, "rev-parse", "HEAD^{tree}")],
                         [event.payload["tree"] for event in self.events()])

    def test_install_all_repos_skips_frozen_beads_and_missing_clones(self):
        code, out, _ = self.hook("install", "--all-repos", "--repository", str(self.root))
        self.assertEqual(0, code)
        self.assertTrue((self.child / ".git/hooks/pre-commit").is_file())
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        for line in ("services/api: pre-commit: installed", "legacy/portal: skipped (frozen)",
                     ".beads: skipped (beads)", "apps/web: skipped (not cloned)"):
            self.assertIn(line, out)

    def test_install_all_repos_outside_a_workspace_fails(self):
        with tempfile.TemporaryDirectory() as plain:
            code, _, err = self.hook("install", "--all-repos", "--repository", str(make_repo(plain)))
        self.assertEqual((1, "error: not in a workspace\n"), (code, err))

    def test_a_child_without_checks_has_nothing_to_run(self):
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace(
            'verify: {checks: {lint: "touch child-lint", test: "true"}}', "verify: {checks: {}}"), encoding="utf-8")
        code, _, err = self.hook("run", "pre-commit", "--repository", str(self.child))
        self.assertEqual(0, code)
        self.assertIn("no verify commands configured", err)
        self.assertFalse((self.root / "parent-lint").exists())

    def test_status_all_repos_reports_each_workable_clone(self):
        code, out, _ = self.hook("status", "--all-repos", "--repository", str(self.root))
        report = json.loads(out)
        self.assertEqual((1, ["services/api"], False), (code, sorted(report["repos"]), report["ok"]))
        self.assertEqual("missing", report["repos"]["services/api"]["hooks"]["pre-commit"])
        self.hook("install", "--all-repos", "--repository", str(self.root))
        code, out, _ = self.hook("status", "--all-repos", "--repository", str(self.child))
        report = json.loads(out)
        self.assertEqual((0, True), (code, report["ok"]))
        self.assertEqual({"hooks": {"pre-commit": "ok", "pre-push": "ok"},
                          "verify_commands": ["services/api:lint", "services/api:test"], "run_at": "push",
                          "ok": True},
                         report["repos"]["services/api"])

    def test_run_at_host_in_a_child_runs_no_pre_push_and_status_is_ok(self):
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace(
            "verify:\n  checks:\n    lint: touch parent-lint\n", "verify:\n  run_at: host\n"), encoding="utf-8")
        child_config = config.read_text(encoding="utf-8").replace('lint: "touch child-lint", test: "true"',
                                                                  'test: "touch ran-in-child"')
        config.write_text(child_config, encoding="utf-8")
        self.hook("install", "--all-repos", "--repository", str(self.root))
        with mock.patch.object(sys, "stdin", io.StringIO(push_ref(self.child))):
            code, _, err = self.hook("run", "pre-push", "--repository", str(self.child))
        self.assertEqual(0, code)
        self.assertIn("the host CI runs the tests", err)
        self.assertFalse((self.child / "ran-in-child").exists())
        code, out, _ = self.hook("status", "--all-repos", "--repository", str(self.root))
        self.assertEqual((0, True), (code, json.loads(out)["ok"]))

    def test_status_all_repos_leaves_out_a_child_without_checks(self):
        init_repo(self.root / "apps/web")
        self.hook("install", "--all-repos", "--repository", str(self.root))
        code, out, _ = self.hook("status", "--all-repos", "--repository", str(self.root))
        report = json.loads(out)
        self.assertEqual((0, ["services/api"], True), (code, sorted(report["repos"]), report["ok"]))

    def test_status_all_repos_outside_a_workspace_fails(self):
        with tempfile.TemporaryDirectory() as plain:
            code, _, err = self.hook("status", "--all-repos", "--repository", str(make_repo(plain)))
        self.assertEqual((1, "error: not in a workspace\n"), (code, err))

    def test_install_all_repos_reports_a_missing_hooks_directory(self):
        hooks_dir = self.child / ".git/hooks"
        shutil.rmtree(hooks_dir)
        code, out, err = self.hook("install", "--all-repos", "--repository", str(self.root))
        self.assertEqual(2, code)
        self.assertNotIn("services/api: pre-commit", out)
        self.assertIn(f"services/api: hooks directory {hooks_dir} does not exist; create it or fix core.hooksPath", err)

    def test_install_all_repos_keeps_a_foreign_hook_and_tells_how_to_chain_it(self):
        hook = self.child / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\nnpx lint-staged\n", encoding="utf-8")
        code, out, err = self.hook("install", "--all-repos", "--repository", str(self.root))
        self.assertEqual(1, code)
        self.assertIn("services/api: pre-commit: occupied", out)
        self.assertIn("services/api: pre-push: installed", out)
        self.assertEqual("#!/bin/sh\nnpx lint-staged\n", hook.read_text(encoding="utf-8"))
        self.assertIn(f'services/api: add `{hooks.chain_line("pre-commit")}` to {hook} to chain it', err)

    def test_uninstall_all_repos_removes_the_hooks_of_each_clone(self):
        self.assertEqual(0, self.hook("install", "--all-repos", "--repository", str(self.root))[0])
        code, out, _ = self.hook("uninstall", "--all-repos", "--repository", str(self.root))
        self.assertEqual(0, code)
        self.assertIn("services/api: pre-commit: removed", out)
        self.assertEqual({"pre-commit": "missing", "pre-push": "missing"}, hooks.status(self.child))


class WorkspaceEvidenceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = make_workspace(Path(directory.name).resolve())
        self.child = self.root / "services/api"
        config = self.root / ".agent-workflow/config.yaml"
        text = config.read_text(encoding="utf-8").replace(
            'verify: {checks: {test: "echo api-test"}}',
            'verify: {checks: {test: "touch child-tested"}}')
        config.write_text(text + "verify:\n  checks:\n    test: touch parent-tested\n", encoding="utf-8")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "config", "--no-verify")

    def run_gin(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        launcher = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts/gin"
        return subprocess.run([sys.executable, str(launcher), *args], cwd=cwd, text=True, capture_output=True,
                              check=False)

    def test_evidence_run_in_a_child_runs_entry_checks_and_records_in_workspace(self):
        done = self.run_gin(self.child, "evidence", "run")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertTrue((self.child / "child-tested").is_file())
        self.assertFalse((self.root / "parent-tested").exists())
        self.assertFalse((self.root / "child-tested").exists())

    def test_evidence_check_in_a_child_worktree_finds_record(self):
        wt = self.root / ".planning/worktrees/t1"
        git(self.child, "worktree", "add", "-q", str(wt), "-b", "feat/t1", "main")
        run_done = self.run_gin(wt, "evidence", "run")
        self.assertEqual(0, run_done.returncode, run_done.stderr)
        self.assertTrue((wt / "child-tested").is_file())
        check_done = self.run_gin(wt, "evidence", "check", "--json")
        self.assertEqual(0, check_done.returncode, check_done.stderr)
        payload = json.loads(check_done.stdout)
        self.assertIsNotNone(payload.get("record"))
        self.assertIn("services/api:test", payload["record"]["commands"])

    def test_evidence_run_in_the_parent_uses_parent_checks(self):
        done = self.run_gin(self.root, "evidence", "run")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertTrue((self.root / "parent-tested").is_file())
        self.assertFalse((self.child / "child-tested").exists())
