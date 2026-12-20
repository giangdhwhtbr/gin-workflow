"""Project settings resolution and schema 2.4 compatibility."""

from __future__ import annotations

import unittest

from workflow_core.configuration import ConfigValidationError, validate_portable_config
from workflow_core.migrations import migrate_config
from workflow_core.project import preset_assignments, project_settings
from workflow_core.setup_service import _parse_assignment, _set_nested


class TestProjectSettings(unittest.TestCase):
    def test_missing_project_section_keeps_legacy_behavior(self):
        settings = project_settings({"schema_version": "2.3"})
        self.assertEqual(("fullstack", "standard"), (settings.shape, settings.rigor))
        self.assertEqual({}, settings.verify_commands)

    def test_explicit_project_values_are_read(self):
        settings = project_settings({
            "schema_version": "2.4",
            "project": {"stage": "brownfield", "shape": "frontend", "rigor": "easy", "worktree": "never"},
            "verify": {"checks": {"lint": "pnpm run lint", "e2e": ""}},
            "routing": {"review": {"independence": "session", "max_cycles": 2}},
            "quick": {"max_files": 7},
            "clarify": {"max_questions": 5},
        })
        self.assertEqual("frontend", settings.shape)
        self.assertEqual({"lint": "pnpm run lint"}, settings.verify_commands)
        self.assertEqual(7, settings.quick_max_files)
        self.assertEqual(5, settings.max_questions)
        self.assertEqual(8, project_settings({}).max_questions)

    def test_run_at_defaults_follow_the_rigor_and_an_explicit_value_wins(self):
        for rigor, expected in (("easy", "push"), ("standard", "push"), ("strict", "track")):
            self.assertEqual(expected, project_settings({"project": {"rigor": rigor}}).run_at, rigor)
        host = {"project": {"rigor": "strict"}, "verify": {"run_at": "host"}}
        self.assertEqual("host", project_settings(host).run_at)
        self.assertEqual("host", project_settings(host).to_dict()["run_at"])

    def test_run_at_accepts_track_push_host_and_rejects_other_values(self):
        for value in ("track", "push", "host"):
            validate_portable_config({"schema_version": "2.10", "verify": {"run_at": value}})
        with self.assertRaises(ConfigValidationError):
            validate_portable_config({"schema_version": "2.10", "verify": {"run_at": "nightly"}})

    def test_both_versions_validate_and_bad_enum_fails(self):
        validate_portable_config({"schema_version": "2.3"})
        validate_portable_config({"schema_version": "2.4", "project": {"shape": "frontend"}})
        with self.assertRaises(ConfigValidationError):
            validate_portable_config({"schema_version": "2.4", "project": {"shape": "mobile"}})
        with self.assertRaises(ConfigValidationError):
            validate_portable_config({"schema_version": "2.4", "routing": {"review": {"independence": "team"}}})

    def test_migration_2_3_to_2_4_only_bumps_versions(self):
        source = {"schema_version": "2.3", "workflow_version": "2.3", "setup_cli_version": "2.3",
                  "routing": {"review": {"max_cycles": 3}}}
        migrated = migrate_config(source, "2.4")
        self.assertEqual("2.4", migrated["schema_version"])
        self.assertEqual({"review": {"max_cycles": 3}}, migrated["routing"])
        self.assertNotIn("project", migrated)


def _apply(assignments):
    config = {"schema_version": "2.4"}
    for assignment in assignments:
        path, value = _parse_assignment(assignment)
        _set_nested(config, path, value)
    return config


class TestParityProof(unittest.TestCase):
    def test_parity_proof_defaults_to_off(self):
        self.assertEqual("off", project_settings({}).parity_proof)
        self.assertEqual("off", project_settings({"project": {}}).to_dict()["parity_proof"])

    def test_parity_proof_accepts_off_warn_block_and_yaml_false(self):
        for value, expected in (("off", "off"), ("warn", "warn"), ("block", "block"), (False, "off")):
            with self.subTest(value=value):
                config = {"schema_version": "2.11", "project": {"parity_proof": value}}
                validate_portable_config(config)
                self.assertEqual(expected, project_settings(config).parity_proof)

    def test_parity_proof_rejects_another_value(self):
        for value in ("strict", True):
            with self.subTest(value=value), self.assertRaises(ConfigValidationError):
                validate_portable_config({"schema_version": "2.11", "project": {"parity_proof": value}})


class TestQaCheck(unittest.TestCase):
    def test_qa_check_defaults_to_block(self):
        self.assertEqual("block", project_settings({}).qa_check)
        self.assertEqual("block", project_settings({"project": {}}).to_dict()["qa_check"])

    def test_qa_check_accepts_off_warn_block_and_yaml_false(self):
        for value, expected in (("off", "off"), ("warn", "warn"), ("block", "block"), (False, "off")):
            with self.subTest(value=value):
                config = {"schema_version": "2.11", "project": {"qa_check": value}}
                validate_portable_config(config)
                self.assertEqual(expected, project_settings(config).qa_check)

    def test_qa_check_rejects_another_value(self):
        for value in ("strict", True):
            with self.subTest(value=value), self.assertRaises(ConfigValidationError):
                validate_portable_config({"schema_version": "2.11", "project": {"qa_check": value}})


class TestAutoExecute(unittest.TestCase):
    def test_auto_execute_defaults_to_true(self):
        self.assertIs(True, project_settings({}).auto_execute)
        self.assertIs(True, project_settings({"project": {}}).to_dict()["auto_execute"])

    def test_auto_execute_accepts_true_and_false(self):
        for value in (True, False):
            with self.subTest(value=value):
                config = {"schema_version": "2.11", "project": {"auto_execute": value}}
                validate_portable_config(config)
                self.assertIs(value, project_settings(config).auto_execute)

    def test_auto_execute_rejects_a_non_bool(self):
        for value in ("yes", 1):
            with self.subTest(value=value), self.assertRaises(ConfigValidationError):
                validate_portable_config({"schema_version": "2.11", "project": {"auto_execute": value}})


class TestPresets(unittest.TestCase):
    def test_single_provider_frontend_standard(self):
        assignments = preset_assignments(stage="brownfield", shape="frontend", rigor="standard",
                                         task_tracking="markdown",
                                         verify_commands={"lint": "pnpm run lint", "test": "pnpm run test: unit"})
        self.assertFalse(any(a.startswith(("provider_mode", "routing.review.independence")) for a in assignments))
        config = _apply(assignments)
        validate_portable_config(config)
        self.assertEqual(["docs", "frontend", "general", "qa", "review"],
                         sorted(config["routing"]["roles"]))
        self.assertEqual({"preferred": ["main_harness"]}, config["routing"]["roles"]["frontend"])
        self.assertEqual("pnpm run test: unit", config["verify"]["checks"]["test"])
        self.assertEqual("parallel", config["project"]["worktree"])
        self.assertEqual("markdown", config["providers"]["task_tracking"])
        settings = project_settings(config)
        self.assertEqual(("frontend", "standard"), (settings.shape, settings.rigor))

    def test_every_shape_preset_routes_qa_to_the_main_harness(self):
        from workflow_core.project import ROLES_BY_SHAPE
        for shape in ROLES_BY_SHAPE:
            self.assertIn("qa", ROLES_BY_SHAPE[shape])
            assignments = preset_assignments(stage="brownfield", shape=shape, rigor="standard")
            self.assertFalse(any(a.startswith(("provider_mode", "routing.review.independence")) for a in assignments))
            config = _apply(assignments)
            self.assertEqual({"preferred": ["main_harness"]}, config["routing"]["roles"]["qa"])

    def test_preset_backend_standard_includes_single_harness_and_task_tracking(self):
        assignments = preset_assignments(stage="brownfield", shape="backend", rigor="standard", task_tracking="markdown")
        self.assertFalse(any(a.startswith(("provider_mode", "routing.review.independence")) for a in assignments))
        config = _apply(assignments)
        validate_portable_config(config)
        self.assertEqual("markdown", config["providers"]["task_tracking"])
        self.assertEqual(["backend", "docs", "general", "qa", "review"],
                         sorted(config["routing"]["roles"]))
        for role in ("backend", "docs", "general", "qa", "review"):
            self.assertEqual({"preferred": ["main_harness"]}, config["routing"]["roles"][role])

    def test_rejects_unknown_values(self):
        with self.assertRaises(ValueError):
            preset_assignments(stage="legacy", shape="mobile", rigor="standard", task_tracking="markdown")
        with self.assertRaises(ValueError):
            preset_assignments(stage="brownfield", shape="backend", rigor="standard", task_tracking="invalid")
