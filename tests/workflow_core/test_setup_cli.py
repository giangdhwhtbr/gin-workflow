import contextlib
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "plugins/gin-workflow/src/scripts/gin"
sys.path.insert(0, str(ROOT / "plugins/gin-workflow/src/scripts"))

from workflow_core import setup_service  # noqa: E402
from workflow_core.cli import CLI_VERSION  # noqa: E402
from tests.workflow_core.team_fixtures import fake_cli  # noqa: E402


class SetupCliTests(unittest.TestCase):
    def test_version_and_usage_name_gin(self):
        from workflow_core import cli
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["--version"]), 0)
        self.assertEqual(out.getvalue().strip(), f"gin {cli.CLI_VERSION}")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main([]), 2)
        self.assertTrue(err.getvalue().startswith("usage: gin {"))

    def test_reports_current_setup_cli_version(self):
        result = subprocess.run(
            [sys.executable, str(LAUNCHER), "--version"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

        self.assertEqual(0, result.returncode, result.stderr)
        release_version = json.loads((ROOT / "plugins/gin-workflow/plugin.meta.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(f"gin {release_version}", result.stdout.strip())

    def test_help_describes_every_action(self):
        result = subprocess.run([sys.executable, str(LAUNCHER), "setup", "--help"], cwd=ROOT, text=True,
                                capture_output=True, check=False)
        self.assertEqual(0, result.returncode, result.stderr)
        for action in setup_service.COMMANDS:
            self.assertIn(f"\n  {action} ", result.stdout)
        self.assertIn("refresh            regenerate .agent-workflow/generated/", result.stdout)

    def run_cli(self, repository: Path, *arguments: str,
                env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        # Run outside this checkout: executable lookups follow the cwd, and a host's
        # executables.local.yaml here would shadow the fakes on PATH.
        return subprocess.run(
            [sys.executable, str(LAUNCHER), "setup", *arguments, "--repository", str(repository), "--format", "json"],
            cwd=tempfile.gettempdir(),
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )

    def test_preset_proposes_explicit_assignments(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_cli(Path(directory), "preset", "--project-stage", "brownfield", "--project-shape",
                                  "frontend", "--rigor", "easy", "--task-tracking", "markdown")
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual("proposed", payload["status"])
            self.assertIn('project.rigor="easy"', payload["assignments"])
            self.assertFalse(any(a.startswith(("provider_mode", "routing.review.independence"))
                                 for a in payload["assignments"]))
            self.assertIn('providers.task_tracking="markdown"', payload["assignments"])
            self.assertEqual(["core"], payload["rule_packs"])
            self.assertIn('rules.packs=["core"]', payload["assignments"])
            self.assertEqual([], payload["rule_tool_checks"])

    def test_doctor_reports_rules_without_changing_health(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            (repository / "CLAUDE.md").write_text("Use default export for pages.\n", encoding="utf-8")
            self.assertEqual(0, self.run_cli(repository, "configure", "--approve",
                                             "--set", 'rules.packs=["core", "react"]').returncode)
            payload = json.loads(self.run_cli(repository, "doctor", "--format", "json").stdout)
            rules = payload["checks_details"]["rules"]
            self.assertEqual(["core", "react", "typescript"], sorted(rules["packs"]))
            self.assertEqual("react", rules["conflicts"][0]["pack"])
            self.assertNotIn("rules", payload["checks"])

    def test_init_creates_documented_layout_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            first = self.run_cli(repository, "init", "--approve", "--non-interactive")
            self.assertEqual(0, first.returncode, first.stderr)
            self.assertEqual("initialized", json.loads(first.stdout)["status"])

            workflow = repository / ".agent-workflow"
            expected = (
                workflow / "config.yaml",
                workflow / "generated/effective-config.yaml",
                workflow / "generated/config-provenance.yaml",
                workflow / "backups",
                workflow / "references",
                workflow / "runtime/evidence",
            )
            for path in expected:
                self.assertTrue(path.exists(), path)

            config_before = (workflow / "config.yaml").read_bytes()
            generated_before = (workflow / "generated/effective-config.yaml").read_bytes()
            second = self.run_cli(repository, "init", "--non-interactive")

            self.assertEqual(0, second.returncode, second.stderr)
            self.assertEqual("already_initialized", json.loads(second.stdout)["status"])
            self.assertEqual(config_before, (workflow / "config.yaml").read_bytes())
            self.assertEqual(generated_before, (workflow / "generated/effective-config.yaml").read_bytes())

    def test_init_writes_gitignore_with_local_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            lines = (repository / ".agent-workflow/.gitignore").read_text(encoding="utf-8").splitlines()
            self.assertEqual(
                ["generated/", "runtime/", "backups/", "orchestrator.local.yaml", "providers.local.yaml",
                 "executables.local.yaml", "attachments/"], lines
            )
            written = repository / ".agent-workflow/executables.local.yaml"
            self.assertIn("git:", written.read_text(encoding="utf-8"))

    def test_init_merges_existing_gitignore_without_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            ignore = repository / ".agent-workflow/.gitignore"
            ignore.parent.mkdir()
            ignore.write_text("custom.tmp\nruntime/\n", encoding="utf-8")
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            lines = ignore.read_text(encoding="utf-8").splitlines()
            self.assertEqual("custom.tmp", lines[0])
            self.assertEqual(1, lines.count("runtime/"))
            self.assertEqual(
                {"generated/", "runtime/", "backups/", "orchestrator.local.yaml", "providers.local.yaml",
                 "executables.local.yaml", "attachments/"},
                set(lines) - {"custom.tmp"},
            )

    def test_init_dry_run_writes_no_gitignore(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--dry-run", "--non-interactive").returncode)
            self.assertFalse((repository / ".agent-workflow/.gitignore").exists())

    def test_init_writes_no_local_provider_file(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            result = self.run_cli(
                repository,
                "init",
                "--approve",
                "--non-interactive",
                "--harness",
                "claude",
            )
            self.assertEqual(0, result.returncode, result.stderr)
            workflow = repository / ".agent-workflow"
            self.assertTrue(workflow.is_dir())
            self.assertTrue((workflow / "config.yaml").is_file())
            self.assertFalse((workflow / "providers.local.yaml").exists())
            self.assertFalse((workflow / "orchestrator.local.yaml").exists())

    def test_init_applies_approved_configuration_atomically_in_one_call(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            result = self.run_cli(
                repository,
                "init",
                "--harness",
                "codex",
                "--set",
                "policy.mode=guarded",
                "--approve",
                "--non-interactive",
            )

            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("initialized", json.loads(result.stdout)["status"])
            config = (repository / ".agent-workflow/config.yaml").read_text(encoding="utf-8")
            generated = (
                repository / ".agent-workflow/generated/effective-config.yaml"
            ).read_text(encoding="utf-8")
            self.assertIn("harness: codex", config)
            self.assertIn("mode: guarded", config)
            self.assertIn("mode: guarded", generated)

    def test_init_stages_all_configuration_files_before_mutating_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            with mock.patch.object(
                setup_service,
                "atomic_write_many",
                side_effect=OSError("staging failed"),
                create=True,
            ):
                with self.assertRaisesRegex(OSError, "staging failed"):
                    setup_service.initialize(repository, approve=True)

            self.assertFalse((repository / ".agent-workflow").exists())

    def test_init_repairs_interrupted_setup_with_config_but_no_generated_files(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            workflow = repository / ".agent-workflow"
            workflow.mkdir()
            (workflow / "config.yaml").write_text(
                "schema_version: '2.3'\n"
                "workflow_version: '2.3'\n"
                "setup_cli_version: '2.3'\n",
                encoding="utf-8",
            )

            preview = self.run_cli(
                repository, "init", "--dry-run", "--non-interactive"
            )

            self.assertEqual(0, preview.returncode, preview.stderr)
            self.assertEqual("would_repair", json.loads(preview.stdout)["status"])
            self.assertFalse(
                (workflow / "generated/effective-config.yaml").exists()
            )

            denied = self.run_cli(repository, "init", "--non-interactive")

            self.assertNotEqual(0, denied.returncode)
            self.assertEqual("approval_required", json.loads(denied.stdout)["status"])
            self.assertFalse(
                (workflow / "generated/effective-config.yaml").exists()
            )

            result = self.run_cli(
                repository, "init", "--approve", "--non-interactive"
            )

            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("repaired", json.loads(result.stdout)["status"])
            self.assertTrue(
                (workflow / "generated/effective-config.yaml").is_file()
            )
            self.assertTrue(
                (workflow / "generated/config-provenance.yaml").is_file()
            )

    def test_init_requires_approval_before_any_first_time_write(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            result = self.run_cli(repository, "init", "--non-interactive")

            self.assertNotEqual(0, result.returncode)
            self.assertEqual("approval_required", json.loads(result.stdout)["status"])
            self.assertFalse((repository / ".agent-workflow").exists())

    def test_init_rejects_unapproved_configuration_without_partial_setup(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            result = self.run_cli(
                repository,
                "init",
                "--set",
                "policy.mode=guarded",
                "--non-interactive",
            )

            self.assertNotEqual(0, result.returncode)
            self.assertEqual("approval_required", json.loads(result.stdout)["status"])
            self.assertFalse((repository / ".agent-workflow").exists())

    def test_init_dry_run_reports_exact_actions_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            result = self.run_cli(repository, "init", "--dry-run", "--non-interactive")

            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual("would_initialize", payload["status"])
            self.assertEqual(
                [
                    "create .agent-workflow/config.yaml",
                    "create .agent-workflow/backups/",
                    "create .agent-workflow/references/",
                    "create .agent-workflow/runtime/evidence/",
                    "generate .agent-workflow/generated/effective-config.yaml",
                    "generate .agent-workflow/generated/config-provenance.yaml",
                    "write .agent-workflow/.gitignore",
                    "write .agent-workflow/executables.local.yaml",
                    "create .ginrc",
                    "write AGENTS.md gin block",
                    "add @AGENTS.md to CLAUDE.md",
                ],
                payload["actions"],
            )
            self.assertFalse((repository / ".agent-workflow").exists())

    def test_init_dry_run_returns_complete_proposed_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            result = self.run_cli(
                repository,
                "init",
                "--dry-run",
                "--harness",
                "codex",
                "--set",
                "policy.mode=guarded",
                "--non-interactive",
            )

            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertIn("configuration", payload)
            self.assertEqual(
                {
                    "harness": "codex",
                    "policy": {"mode": "guarded"},
                    "schema_version": "2.11",
                    "setup_cli_version": "2.11",
                    "workflow_version": "2.11",
                },
                payload["configuration"],
            )
            self.assertFalse((repository / ".agent-workflow").exists())

    def test_configure_requires_explicit_approval_before_user_authored_write(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            initialized = self.run_cli(
                repository, "init", "--approve", "--non-interactive"
            )
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            config = repository / ".agent-workflow/config.yaml"
            before = config.read_bytes()

            denied = self.run_cli(
                repository,
                "configure",
                "--set",
                "policy.mode=guarded",
                "--non-interactive",
            )

            self.assertNotEqual(0, denied.returncode)
            self.assertEqual("approval_required", json.loads(denied.stdout)["status"])
            self.assertEqual(before, config.read_bytes())

            approved = self.run_cli(
                repository,
                "configure",
                "--set",
                "policy.mode=guarded",
                "--approve",
                "--non-interactive",
            )
            self.assertEqual(0, approved.returncode, approved.stderr)
            self.assertEqual("configured", json.loads(approved.stdout)["status"])
            self.assertIn("mode: guarded", config.read_text(encoding="utf-8"))

    def test_update_previews_then_applies_v2_3_routing(self):
        arguments = (
            "--to-version", "2.7",
            "--set", "routing.concurrency.claude=1",
            "--set", "routing.roles.backend.preferred=[claude]",
        )
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            workflow = repository / ".agent-workflow"
            workflow.mkdir()
            (workflow / "config.yaml").write_text(
                "schema_version: '2.2'\nworkflow_version: '2.2'\nsetup_cli_version: '2.2'\nharness: codex\n",
                encoding="utf-8",
            )

            preview = self.run_cli(repository, "update", "--dry-run", *arguments)

            self.assertEqual(0, preview.returncode, preview.stderr)
            payload = json.loads(preview.stdout)
            self.assertEqual("migration_available", payload["status"])
            self.assertIn("configuration", payload)
            self.assertEqual("2.7", payload["configuration"]["schema_version"])

            applied = self.run_cli(repository, "update", "--approve", *arguments)

            self.assertEqual(0, applied.returncode, applied.stderr)
            self.assertEqual("migrated", json.loads(applied.stdout)["status"])
            self.assertIn("routing:", (workflow / "config.yaml").read_text(encoding="utf-8"))
            effective = (workflow / "generated/effective-config.yaml").read_text(encoding="utf-8")
            provenance = (workflow / "generated/config-provenance.yaml").read_text(encoding="utf-8")
            self.assertIn("schema_version: '2.7'", effective)
            self.assertIn("routing:", effective)
            self.assertIn("schema_version: '2.3'", provenance)

    def test_read_only_commands_do_not_change_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            initialized = self.run_cli(
                repository, "init", "--approve", "--non-interactive"
            )
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            before = {
                path.relative_to(repository): path.read_bytes()
                for path in repository.rglob("*")
                if path.is_file()
            }

            for command in ("detect", "doctor", "status", "diff"):
                with self.subTest(command=command):
                    result = self.run_cli(repository, command, "--non-interactive")
                    self.assertEqual(0, result.returncode, result.stderr)
                    json.loads(result.stdout)

            after = {
                path.relative_to(repository): path.read_bytes()
                for path in repository.rglob("*")
                if path.is_file()
            }
            self.assertEqual(before, after)

    def test_harness_override_command_and_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive")
            self.assertEqual(0, initialized.returncode, initialized.stderr)

            # Set override to claude
            set_res = self.run_cli(repository, "harness-override", "--harness", "claude")
            self.assertEqual(0, set_res.returncode, set_res.stderr)
            payload = json.loads(set_res.stdout)
            self.assertEqual("success", payload["status"])
            self.assertEqual("claude", payload["harness"])

            override_file = repository / ".agent-workflow" / "runtime" / "session-harness.override"
            self.assertTrue(override_file.is_file())
            self.assertEqual("claude", override_file.read_text().strip())

            # Query current override
            get_res = self.run_cli(repository, "harness-override")
            self.assertEqual(0, get_res.returncode, get_res.stderr)
            get_payload = json.loads(get_res.stdout)
            self.assertEqual("claude", get_payload["harness"])

            # Reset override
            reset_res = self.run_cli(repository, "harness-override", "--reset")
            self.assertEqual(0, reset_res.returncode, reset_res.stderr)
            reset_payload = json.loads(reset_res.stdout)
            self.assertEqual("success", reset_payload["status"])
            self.assertFalse(override_file.exists())

    def test_doctor_under_run_at_host_lists_only_pre_commit_checks_as_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive",
                                       "--set", "verify.run_at=host", "--set", "verify.checks.lint=ruff")
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            details = json.loads(self.run_cli(repository, "doctor").stdout)["checks_details"]
            self.assertEqual({"missing": ["typecheck"], "run_at": "host"}, details["verify_commands"])

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_reports_the_main_harness_executable(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_dir:
            repository = Path(directory)
            fake_claude = Path(bin_dir) / "claude"
            fake_claude.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake_claude.chmod(0o755)

            initialized = self.run_cli(
                repository,
                "init",
                "--approve",
                "--non-interactive",
                "--harness",
                "claude",
            )
            self.assertEqual(0, initialized.returncode, initialized.stderr)

            # Doctor with fake claude on PATH
            doc = self.run_cli(
                repository,
                "doctor",
                "--format",
                "json",
                env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"},
            )
            self.assertEqual(0, doc.returncode, doc.stderr)
            payload = json.loads(doc.stdout)
            self.assertTrue(payload["checks"]["harness"])
            self.assertEqual(payload["checks_details"]["harness"]["name"], "claude")
            self.assertEqual(
                payload["checks_details"]["harness"]["executable"],
                str(fake_claude.resolve()),
            )

    def test_refresh_rewrites_executables_file(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            target = repository / ".agent-workflow/executables.local.yaml"
            gone = str(repository / "gone" / "bd")
            target.write_text(f"executables:\n  bd: {gone}\n", encoding="utf-8")
            self.assertEqual(0, self.run_cli(repository, "refresh").returncode)
            self.assertNotIn(gone, target.read_text(encoding="utf-8"))

    def test_refresh_adds_missing_local_entries_to_an_older_gitignore(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            ignore = repository / ".agent-workflow/.gitignore"
            older = "# kept comment\ngenerated/\nruntime/\nbackups/\norchestrator.local.yaml\n"
            ignore.write_text(older, encoding="utf-8")
            self.assertEqual(0, self.run_cli(repository, "refresh", "--dry-run").returncode)
            self.assertEqual(older, ignore.read_text(encoding="utf-8"))
            self.assertEqual(0, self.run_cli(repository, "refresh").returncode)
            lines = ignore.read_text(encoding="utf-8").splitlines()
            self.assertEqual(older.splitlines(), lines[:5])
            self.assertIn("executables.local.yaml", lines)
            self.assertIn("providers.local.yaml", lines)
            self.assertEqual(len(lines), len(set(lines)))

    def test_doctor_reports_stale_and_missing_executables(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            target = repository / ".agent-workflow/executables.local.yaml"
            target.write_text(f"executables:\n  gh: {repository / 'gone' / 'gh'}\n", encoding="utf-8")
            report = json.loads(self.run_cli(repository, "doctor", "--format", "json").stdout)
            self.assertFalse(report["checks"]["executables"])
            self.assertEqual(["gh"], report["checks_details"]["executables"]["stale"])
            self.assertTrue(any("setup refresh" in action for action in report["actions"]))
            self.assertEqual(0, self.run_cli(repository, "refresh").returncode)
            report = json.loads(self.run_cli(repository, "doctor", "--format", "json").stdout)
            self.assertTrue(report["checks"]["executables"])

    def test_doctor_lists_missing_optional_tools_without_failing(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            (repository / ".agent-workflow/executables.local.yaml").unlink()
            python_dir = os.path.dirname(sys.executable)
            report = json.loads(self.run_cli(
                repository, "doctor", "--format", "json", env={**os.environ, "PATH": python_dir}
            ).stdout)
            self.assertIn("glab", report["checks_details"]["executables"]["missing"])
            self.assertTrue(report["checks"]["executables"])

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_checks_the_bd_version_of_a_beads_project(self):
        cases = {
            "bd version 1.3.1 (abc1234)": "bd: 1.3.1 is older than the 1.3.4 gin needs; update Beads",
            "bd version 1.3.4 (abc1234)": None,
            "bd 1.4.0": None,
            "bd version 1.4.0-rc1 (abc1234)": None,
            "bd version 1.3.4-rc1 (abc1234)": None,
            "bd version 1.3.3-rc1 (abc1234)": "bd: 1.3.3-rc1 is older than the 1.3.4 gin needs; update Beads",
            "bd version dev": "bd: cannot read the version 'dev'",
            "garbage": "bd: cannot read the version from `bd --version`",
        }
        for output, expected in cases.items():
            with self.subTest(output=output), tempfile.TemporaryDirectory() as directory, \
                    tempfile.TemporaryDirectory() as bin_directory:
                repository = Path(directory)
                stub = Path(bin_directory) / "bd"
                stub.write_text(f"#!/bin/sh\necho '{output}'\n", encoding="utf-8")
                stub.chmod(0o755)
                env = {**os.environ, "PATH": f"{bin_directory}{os.pathsep}{os.environ['PATH']}"}
                initialized = self.run_cli(repository, "init", "--approve", "--non-interactive",
                                           "--set", "providers.task_tracking=beads", env=env)
                self.assertEqual(0, initialized.returncode, initialized.stderr)
                actions = json.loads(self.run_cli(repository, "doctor", "--format", "json", env=env).stdout)["actions"]
                found = [action for action in actions if action.startswith("bd:")]
                if expected is None:
                    self.assertEqual([], found)
                else:
                    self.assertEqual(1, len(found), actions)
                    self.assertTrue(found[0].startswith(expected), found)

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_does_not_check_the_bd_version_of_a_markdown_project(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_directory:
            repository = Path(directory)
            stub = Path(bin_directory) / "bd"
            stub.write_text("#!/bin/sh\necho 'bd version 1.0.0 (x)'\n", encoding="utf-8")
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_directory}{os.pathsep}{os.environ['PATH']}"}
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive",
                                             "--set", "providers.task_tracking=markdown", env=env).returncode)
            actions = json.loads(self.run_cli(repository, "doctor", "--format", "json", env=env).stdout)["actions"]
            self.assertEqual([], [action for action in actions if action.startswith("bd:")])

    def _bd_prime_report(self, tracking, harness, project_settings=None, user_settings=None):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as config:
            repository = Path(directory)
            env = {**os.environ, "CLAUDE_CONFIG_DIR": config}
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive", "--harness", harness,
                                       "--set", f"providers.task_tracking={tracking}", env=env)
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            if project_settings is not None:
                (repository / ".claude").mkdir()
                (repository / ".claude/settings.json").write_text(json.dumps(project_settings), encoding="utf-8")
            if user_settings is not None:
                (Path(config) / "settings.json").write_text(json.dumps(user_settings), encoding="utf-8")
            before = sorted(p.relative_to(repository).as_posix() for p in repository.rglob("*") if p.is_file())
            base = self.run_cli(repository, "doctor", "--format", "json", env={**env, "CLAUDE_CONFIG_DIR": directory + "/none"})
            result = self.run_cli(repository, "doctor", "--format", "json", env=env)
            after = sorted(p.relative_to(repository).as_posix() for p in repository.rglob("*") if p.is_file())
            self.assertEqual(before, after)
            return repository, json.loads(base.stdout), result, json.loads(result.stdout)

    @staticmethod
    def _hook(command):
        return {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": command}]}]}}

    def test_doctor_reports_a_bd_prime_hook_in_the_project(self):
        repository, base, result, report = self._bd_prime_report("beads", "claude", self._hook("bd prime"))
        self.assertEqual(0, result.returncode)
        self.assertEqual([str(repository / ".claude/settings.json")], report["checks_details"]["bd_prime_hook"]["files"])
        found = [a for a in report["actions"] if a.startswith("beads:")]
        self.assertEqual(["beads: the gin prime card already carries the memories; "
                          "remove the bd prime hook with bd setup claude --remove"], found)
        self.assertEqual(base["status"], report["status"])
        self.assertEqual(base["checks"], report["checks"])

    def test_doctor_names_the_global_flag_for_the_user_settings(self):
        _, _, result, report = self._bd_prime_report("beads", "claude", user_settings=self._hook("bd prime --stealth"))
        self.assertEqual(0, result.returncode)
        found = [a for a in report["actions"] if a.startswith("beads:")]
        self.assertEqual(1, len(found), report["actions"])
        self.assertTrue(found[0].endswith("bd setup claude --remove --global"), found)

    def test_doctor_ignores_a_gin_prime_hook_and_a_malformed_hooks_value(self):
        for settings in (self._hook("gin prime"), {"hooks": "bd prime"}, {"hooks": {"SessionStart": "bd prime"}},
                         {"hooks": {"SessionStart": [{"hooks": 3}, 5, {"hooks": [{"command": 7}]}]}}):
            with self.subTest(settings=settings):
                _, _, result, report = self._bd_prime_report("beads", "claude", settings)
                self.assertEqual(0, result.returncode)
                self.assertNotIn("bd_prime_hook", report["checks_details"])
                self.assertEqual([], [a for a in report["actions"] if a.startswith("beads:")])

    def test_doctor_skips_the_bd_prime_check_on_another_harness_and_on_markdown(self):
        for tracking, harness in (("beads", "codex"), ("markdown", "claude")):
            with self.subTest(tracking=tracking, harness=harness):
                _, _, _, report = self._bd_prime_report(tracking, harness, self._hook("bd prime"))
                self.assertNotIn("bd_prime_hook", report["checks_details"])

    def test_doctor_explains_a_missing_main_harness_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive", "--harness", "claude")
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            with mock.patch.object(setup_service, "resolve_harness_executable", return_value=None):
                report = setup_service.doctor(repository)
            self.assertFalse(report["checks"]["harness"])
            self.assertIn("main harness claude: executable not found on PATH", report["actions"])

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_reports_verify_commands_project_stage_and_codegraph_read_only(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_directory:
            repository = Path(directory)
            git = lambda *args: subprocess.run(["git", *args], cwd=repository, check=True, capture_output=True)  # noqa: E731
            git("init")
            git("config", "user.email", "t@example.com")
            git("config", "user.name", "Tester")
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive",
                                       "--set", "project.stage=greenfield", "--set", 'verify.checks.test=""',
                                       "--set", "verify.checks.lint=ruff")
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            (repository / "package.json").write_text("{}", encoding="utf-8")
            index = repository / ".codegraph"
            index.mkdir()
            (index / "graph.db").write_text("x", encoding="utf-8")
            os.utime(index / "graph.db", (1_000_000, 1_000_000))
            git("add", "package.json")
            git("commit", "-m", "init")
            before = {path: path.read_bytes() for path in repository.rglob("*")
                      if path.is_file() and ".git" not in path.relative_to(repository).parts}

            stub = Path(bin_directory) / "codegraph"
            stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            stub.chmod(0o755)

            result = self.run_cli(repository, "doctor",
                                  env={**os.environ, "PATH": f"{bin_directory}{os.pathsep}{os.environ['PATH']}"})

            self.assertEqual(0, result.returncode, result.stderr)
            details = json.loads(result.stdout)["checks_details"]
            self.assertIn("test", details["verify_commands"]["missing"])
            self.assertNotIn("lint", details["verify_commands"]["missing"])
            self.assertEqual("push", details["verify_commands"]["run_at"])
            self.assertIn("suggestion", details["project_stage"])
            self.assertTrue(details["codegraph"]["indexed"])
            self.assertTrue(details["codegraph"]["stale"])
            self.assertIn("codegraph sync", details["codegraph"]["suggestion"])
            after = {path: path.read_bytes() for path in repository.rglob("*")
                     if path.is_file() and ".git" not in path.relative_to(repository).parts}
            self.assertEqual(before, after)

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_suggests_installing_codegraph_only_when_missing(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_directory:
            repository = Path(directory)
            subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
            git_dir = str(Path(shutil.which("git")).parent)
            # init with only git on PATH, so executables.local.yaml records no codegraph path
            initialized = self.run_cli(repository, "init", "--approve", "--non-interactive",
                                       env={**os.environ, "PATH": git_dir})
            self.assertEqual(0, initialized.returncode, initialized.stderr)
            missing = self.run_cli(repository, "doctor", env={**os.environ, "PATH": git_dir})
            self.assertEqual(0, missing.returncode, missing.stderr)
            graph = json.loads(missing.stdout)["checks_details"]["codegraph"]
            self.assertFalse(graph["installed"])
            self.assertIn("recommended-tools", graph["suggestion"])
            stub = Path(bin_directory) / "codegraph"
            stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            stub.chmod(0o755)
            present = self.run_cli(repository, "doctor", env={**os.environ, "PATH": f"{bin_directory}{os.pathsep}{git_dir}"})
            self.assertEqual(0, present.returncode, present.stderr)
            graph = json.loads(present.stdout)["checks_details"]["codegraph"]
            self.assertTrue(graph["installed"])
            self.assertNotIn("suggestion", graph)

    def test_doctor_flags_stale_review_ledgers(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repository, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Tester"], cwd=repository, check=True, capture_output=True)
            (repository / "init.txt").write_text("init")
            subprocess.run(["git", "add", "."], cwd=repository, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=repository, check=True, capture_output=True)

            self.run_cli(repository, "init", "--approve", "--non-interactive")

            head_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=repository, check=True, capture_output=True, text=True
            ).stdout.strip()

            review_dir = repository / ".planning" / "reviews" / "closed-bead"
            review_dir.mkdir(parents=True, exist_ok=True)
            (review_dir / "review.json").write_text(json.dumps({
                "review_state": "review-approved",
                "repositories": [{"checkpoint_sha": head_sha, "repository_path": "."}],
            }))

            doc_run = self.run_cli(repository, "doctor", "--format", "json")
            self.assertEqual(0, doc_run.returncode, doc_run.stderr)
            payload = json.loads(doc_run.stdout)
            self.assertEqual("issues_found", payload["status"])
            self.assertFalse(payload["checks"]["review_ledgers"])
            self.assertIn("review_ledgers", payload["checks_details"])
            self.assertEqual(payload["checks_details"]["review_ledgers"]["stale_count"], 1)
            self.assertIn("closed-bead", payload["checks_details"]["review_ledgers"]["stale_beads"])
            self.assertTrue(any("review-ledger.py cleanup --all-closed" in action for action in payload["actions"]))

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_doctor_review_ledger_check_makes_a_bounded_number_of_bd_calls(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_directory:
            repository = Path(directory)
            subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
            ids = [f"bead-{n}" for n in range(5)]
            for bead_id in ids:
                review_dir = repository / ".planning" / "reviews" / bead_id
                review_dir.mkdir(parents=True)
                (review_dir / "review.json").write_text(json.dumps({"review_state": "draft", "repositories": []}))
            log = Path(bin_directory) / "calls.log"
            listing = json.dumps([{"id": i, "status": "closed"} for i in ids])
            stub = Path(bin_directory) / "bd"
            stub.write_text(
                "#!/bin/sh\n"
                f'echo "$1" >> "{log}"\n'
                f"if [ \"$1\" = list ]; then echo '{listing}'; fi\n",
                encoding="utf-8",
            )
            stub.chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_directory}{os.pathsep}{os.environ['PATH']}"}
            # init records the bd it finds, so it runs with the stub on PATH too
            self.run_cli(repository, "init", "--approve", "--non-interactive", env=env)
            log.write_text("")
            result = self.run_cli(repository, "doctor", env=env)
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(5, payload["checks_details"]["review_ledgers"]["stale_count"])
            verbs = log.read_text().split()
            self.assertEqual(1, verbs.count("list"))
            self.assertNotIn("show", verbs)


    def test_init_writes_agents_block_and_claude_import(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            result = self.run_cli(
                repository,
                "init",
                "--approve",
                "--harness",
                "claude",
                "--set",
                'verify.checks.test="pytest"',
            )
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertIn("write AGENTS.md gin block", payload["actions"])
            self.assertIn("add @AGENTS.md to CLAUDE.md", payload["actions"])
            agents = repository / "AGENTS.md"
            claude = repository / "CLAUDE.md"
            self.assertTrue(agents.is_file())
            self.assertTrue(claude.is_file())
            self.assertIn("test `pytest`", agents.read_text(encoding="utf-8"))
            self.assertEqual("@AGENTS.md", claude.read_text(encoding="utf-8").splitlines()[0])

    def test_init_dry_run_lists_agents_actions_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            result = self.run_cli(
                repository,
                "init",
                "--dry-run",
                "--harness",
                "claude",
                "--set",
                'verify.checks.test="pytest"',
            )
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertIn("write AGENTS.md gin block", payload["actions"])
            self.assertIn("add @AGENTS.md to CLAUDE.md", payload["actions"])
            self.assertFalse((repository / "AGENTS.md").exists())
            self.assertFalse((repository / "CLAUDE.md").exists())

    def test_init_on_initialized_repo_adds_missing_block(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(
                0,
                self.run_cli(
                    repository,
                    "init",
                    "--approve",
                    "--harness",
                    "claude",
                    "--set",
                    'verify.checks.test="pytest"',
                ).returncode,
            )
            (repository / "AGENTS.md").unlink()

            dry = self.run_cli(repository, "init", "--dry-run")
            self.assertEqual(0, dry.returncode, dry.stderr)
            dry_payload = json.loads(dry.stdout)
            self.assertEqual("would_update", dry_payload["status"])
            self.assertIn("write AGENTS.md gin block", dry_payload["actions"])
            self.assertFalse((repository / "AGENTS.md").exists())

            unapproved = self.run_cli(repository, "init")
            self.assertNotEqual(0, unapproved.returncode)
            self.assertEqual("approval_required", json.loads(unapproved.stdout)["status"])
            self.assertFalse((repository / "AGENTS.md").exists())

            approved = self.run_cli(repository, "init", "--approve")
            self.assertEqual(0, approved.returncode, approved.stderr)
            approved_payload = json.loads(approved.stdout)
            self.assertEqual("updated", approved_payload["status"])
            self.assertIn("write AGENTS.md gin block", approved_payload["actions"])
            self.assertTrue((repository / "AGENTS.md").exists())

            further = self.run_cli(repository, "init", "--approve")
            self.assertEqual(0, further.returncode, further.stderr)
            further_payload = json.loads(further.stdout)
            self.assertEqual("already_initialized", further_payload["status"])

    def test_refresh_updates_existing_block_only(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(
                0,
                self.run_cli(
                    repository,
                    "init",
                    "--approve",
                    "--harness",
                    "claude",
                    "--set",
                    'verify.checks.test="pytest"',
                ).returncode,
            )
            (repository / ".planning").mkdir(parents=True, exist_ok=True)
            (repository / ".planning/roadmap.md").write_text("roadmap", encoding="utf-8")

            refreshed = self.run_cli(repository, "refresh")
            self.assertEqual(0, refreshed.returncode, refreshed.stderr)
            payload = json.loads(refreshed.stdout)
            self.assertEqual("updated", payload.get("agents_block"))
            self.assertIn("Roadmap: `.planning/roadmap.md`", (repository / "AGENTS.md").read_text(encoding="utf-8"))

            (repository / "AGENTS.md").write_text("# Custom without block\n", encoding="utf-8")
            refreshed_absent = self.run_cli(repository, "refresh")
            self.assertEqual(0, refreshed_absent.returncode, refreshed_absent.stderr)
            absent_payload = json.loads(refreshed_absent.stdout)
            self.assertEqual("absent", absent_payload.get("agents_block"))
            self.assertEqual("# Custom without block\n", (repository / "AGENTS.md").read_text(encoding="utf-8"))

    def test_refresh_and_init_fail_on_broken_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(
                0,
                self.run_cli(
                    repository,
                    "init",
                    "--approve",
                    "--harness",
                    "claude",
                    "--set",
                    'verify.checks.test="pytest"',
                ).returncode,
            )
            from workflow_core import agents_block
            agents = repository / "AGENTS.md"
            with open(agents, "a", encoding="utf-8") as f:
                f.write(f"\n{agents_block.START}\n")
            broken_bytes = agents.read_bytes()
            effective = repository / ".agent-workflow/generated/effective-config.yaml"
            effective.unlink()

            refreshed = self.run_cli(repository, "refresh")
            self.assertNotEqual(0, refreshed.returncode)
            self.assertEqual(broken_bytes, agents.read_bytes())
            self.assertFalse(effective.exists())

            initialized = self.run_cli(repository, "init", "--approve")
            self.assertNotEqual(0, initialized.returncode)
            self.assertEqual(broken_bytes, agents.read_bytes())

    def test_doctor_reports_agents_block_state(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(["git", "init"], cwd=repository, check=True, capture_output=True)
            self.assertEqual(
                0,
                self.run_cli(
                    repository,
                    "init",
                    "--approve",
                    "--harness",
                    "claude",
                    "--set",
                    'verify.checks.test="pytest"',
                ).returncode,
            )
            doc_ok = self.run_cli(repository, "doctor")
            self.assertEqual(0, doc_ok.returncode, doc_ok.stderr)
            payload_ok = json.loads(doc_ok.stdout)
            self.assertEqual("ok", payload_ok["checks_details"]["agents_block"])

            (repository / ".planning").mkdir(parents=True, exist_ok=True)
            (repository / ".planning/roadmap.md").write_text("roadmap", encoding="utf-8")
            doc_stale = self.run_cli(repository, "doctor")
            self.assertEqual(0, doc_stale.returncode, doc_stale.stderr)
            payload_stale = json.loads(doc_stale.stdout)
            self.assertEqual("stale", payload_stale["checks_details"]["agents_block"])
            self.assertTrue(any("gin setup refresh" in action for action in payload_stale["actions"]))

            (repository / "AGENTS.md").write_text("# Custom without block\n", encoding="utf-8")
            doc_absent = self.run_cli(repository, "doctor")
            self.assertEqual(0, doc_absent.returncode, doc_absent.stderr)
            payload_absent = json.loads(doc_absent.stdout)
            self.assertEqual("absent", payload_absent["checks_details"]["agents_block"])
            self.assertNotIn("agents_block", payload_absent["checks"])
            self.assertTrue(payload_absent["checks"]["configuration"])

    def test_doctor_warns_when_beads_exists_and_backend_is_unset(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            workflow = repository / ".agent-workflow"
            workflow.mkdir()
            (workflow / "config.yaml").write_text("schema_version: '2.8'\nharness: claude\n", encoding="utf-8")
            (repository / ".beads").mkdir()
            res = self.run_cli(repository, "doctor", "--format", "json")
            self.assertEqual(0, res.returncode, res.stderr)
            payload = json.loads(res.stdout)
            self.assertTrue(any("providers.task_tracking=beads" in action for action in payload.get("actions", [])))

    def test_doctor_does_not_warn_about_the_backend_in_team_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=repository, check=True)
            (repository / ".agent-workflow").mkdir()
            (repository / ".agent-workflow/config.yaml").write_text(
                "schema_version: '2.8'\nharness: claude\nteam:\n  host: github\n  members:\n"
                "    a@example.com: {roles: [be_dev], login: a}\n", encoding="utf-8")
            (repository / ".beads").mkdir()
            res = self.run_cli(repository, "doctor", "--format", "json")
            self.assertEqual(0, res.returncode, res.stderr)
            payload = json.loads(res.stdout)
            self.assertFalse(any("providers.task_tracking" in action for action in payload.get("actions", [])))

    def test_doctor_flags_the_unsupported_artifacts_worktrees_key(self):
        needle = "artifacts.worktrees is not supported"
        key = "artifacts:\n  worktrees: .custom/trees\n"
        for body, local, expected in ((key, None, True), ("", key, True), ("", None, False)):
            with tempfile.TemporaryDirectory() as directory:
                repository = Path(directory)
                (repository / ".agent-workflow").mkdir()
                (repository / ".agent-workflow/config.yaml").write_text(
                    "schema_version: '2.8'\nharness: claude\n" + body, encoding="utf-8")
                if local is not None:
                    (repository / ".agent-workflow/local.yaml").write_text(local, encoding="utf-8")
                res = self.run_cli(repository, "doctor", "--format", "json")
                self.assertEqual(0, res.returncode, res.stderr)
                actions = json.loads(res.stdout).get("actions", [])
                self.assertEqual(expected, any(needle in action for action in actions), actions)

    def test_doctor_suggests_the_2_8_migration_for_legacy_worker_routing(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            workflow = repository / ".agent-workflow"
            workflow.mkdir()
            (workflow / "config.yaml").write_text(
                "schema_version: '2.7'\nharness: claude\nrouting:\n  concurrency:\n    claude: 2\n",
                encoding="utf-8"
            )
            res = self.run_cli(repository, "doctor", "--format", "json")
            self.assertEqual(0, res.returncode, res.stderr)
            payload = json.loads(res.stdout)
            self.assertTrue(any("setup update --to-version 2.8" in action for action in payload.get("actions", [])))

    def test_init_writes_ginrc_with_the_installed_version(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            result = self.run_cli(repository, "init", "--approve", "--non-interactive")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("create .ginrc", json.loads(result.stdout)["actions"])
            self.assertEqual(f"{CLI_VERSION}\n", (repository / ".ginrc").read_text(encoding="utf-8"))

    def test_init_keeps_an_existing_ginrc(self):
        lower = f"{CLI_VERSION.split('.')[0]}.0.0\n"
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            (repository / ".ginrc").write_text(lower, encoding="utf-8")
            result = self.run_cli(repository, "init", "--approve", "--non-interactive")
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertNotIn("create .ginrc", json.loads(result.stdout)["actions"])
            self.assertEqual(lower, (repository / ".ginrc").read_text(encoding="utf-8"))

    def test_update_proposes_then_writes_a_missing_ginrc(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            (repository / ".ginrc").unlink()

            preview = self.run_cli(repository, "update")
            self.assertEqual(0, preview.returncode, preview.stderr)
            payload = json.loads(preview.stdout)
            self.assertEqual("migration_available", payload["status"])
            self.assertEqual([f"write .ginrc none -> {CLI_VERSION}"], payload["actions"])
            self.assertFalse((repository / ".ginrc").exists())

            applied = self.run_cli(repository, "update", "--approve")
            self.assertEqual(0, applied.returncode, applied.stderr)
            self.assertIn(f"write .ginrc none -> {CLI_VERSION}", json.loads(applied.stdout)["actions"])
            self.assertEqual(f"{CLI_VERSION}\n", (repository / ".ginrc").read_text(encoding="utf-8"))

            again = json.loads(self.run_cli(repository, "update").stdout)
            self.assertEqual(("up_to_date", []), (again["status"], again["actions"]))

    def test_update_raises_a_lower_ginrc_with_the_configuration_migration(self):
        lower = f"{CLI_VERSION.split('.')[0]}.0.0"
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            workflow = repository / ".agent-workflow"
            workflow.mkdir()
            (workflow / "config.yaml").write_text(
                "schema_version: '2.9'\nworkflow_version: '2.9'\nsetup_cli_version: '2.9'\nharness: claude\n",
                encoding="utf-8",
            )
            (repository / ".ginrc").write_text(lower + "\n", encoding="utf-8")

            preview = json.loads(self.run_cli(repository, "update").stdout)
            self.assertEqual("migration_available", preview["status"])
            self.assertIn(f"write .ginrc {lower} -> {CLI_VERSION}", preview["actions"])

            applied = self.run_cli(repository, "update", "--approve")
            self.assertEqual(0, applied.returncode, applied.stderr)
            self.assertEqual("migrated", json.loads(applied.stdout)["status"])
            self.assertEqual(f"{CLI_VERSION}\n", (repository / ".ginrc").read_text(encoding="utf-8"))

    def test_doctor_reports_a_missing_ginrc_and_a_companion_of_another_version(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as bin_dir:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            payload = json.loads(self.run_cli(repository, "doctor").stdout)
            self.assertEqual({"installed": CLI_VERSION, "required": CLI_VERSION, "status": "compatible"},
                             payload["checks_details"]["version"])
            self.assertFalse(any(action.startswith("version: no .ginrc") for action in payload["actions"]))

            (repository / ".ginrc").unlink()
            fake_cli(Path(bin_dir), "gin-qa", [{"argv": ["--version"], "stdout": "gin-qa 9.9.9\n"}])
            env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
            result = self.run_cli(repository, "doctor", env=env)
            self.assertEqual(0, result.returncode, result.stderr)
            missing = json.loads(result.stdout)
            self.assertEqual({"installed": CLI_VERSION, "required": None, "status": "none"},
                             missing["checks_details"]["version"])
            self.assertIn("version: no .ginrc; run gin setup update --approve", missing["actions"])
            self.assertIn(f"version: gin-qa 9.9.9 differs from gin {CLI_VERSION}; update the gin-qa plugin",
                          missing["actions"])
            self.assertNotIn("version", missing["checks"])
            self.assertEqual(payload["status"], missing["status"])

    def test_doctor_reports_a_pin_of_an_older_major_version(self):
        older_major = f"{int(CLI_VERSION.split('.')[0]) - 1}.9.9"
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive").returncode)
            (repository / ".ginrc").write_text(older_major + "\n", encoding="utf-8")
            result = self.run_cli(repository, "doctor")
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual("newer_major", payload["checks_details"]["version"]["status"])
            self.assertIn(f"version: .ginrc {older_major} is an older major version; run gin setup update --approve",
                          payload["actions"])

    def test_doctor_never_reports_telegram_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)
            self.assertEqual(0, self.run_cli(repository, "init", "--approve", "--non-interactive", "--harness", "claude").returncode)

            base_env = {k: v for k, v in os.environ.items() if not k.startswith("TELEGRAM_")}
            with_creds = {**base_env, "TELEGRAM_BOT_TOKEN": "token", "TELEGRAM_CHAT_ID": "123"}
            for env in (base_env, with_creds):
                res = self.run_cli(repository, "doctor", env=env)
                self.assertEqual(0, res.returncode, res.stderr)
                payload = json.loads(res.stdout)
                self.assertFalse(any("telegram" in a.lower() for a in payload.get("actions", [])), payload)

if __name__ == "__main__":
    unittest.main()


