"""SDD archive (delta -> living spec), traceability, spec-review status, and an end-to-end cycle."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from specs_fixtures import (ADDED_BLOCK, AUTH_SPEC, LAUNCHER, commit_all, delta, git,  # noqa: E402
                            make_change, make_repo, write, write_activity, STATE, USE_CASE)
from test_workspace import init_repo, make_workspace  # noqa: E402
from workflow_core import signoff, specs, specs_trace  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from workflow_core.specs_archive import ArchiveConflict, archive  # noqa: E402

TODAY = __import__("datetime").date(2026, 10, 3)
MODIFIED = """### REQ-AUTH-002: Reject wrong password
<!-- base: {base} -->
The system SHALL reject a wrong password and count the failure.

#### Scenario: wrong password
- GIVEN a registered user
- WHEN they submit a wrong password
- THEN they see "Invalid credentials" and the failure count grows
"""
MODIFIED_003 = ("### REQ-AUTH-003: Lock account after failed logins\n<!-- base: {base} -->\n"
                "The system SHALL lock an account for 30 minutes after 5 failed logins.\n\n"
                "#### Scenario: fifth failure locks\n- GIVEN a user with 4 failed logins\n"
                "- WHEN the next login fails\n- THEN the account is locked\n")


class TestArchive(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self.tmp.name) / "repo")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)
        write(self.root, "docs/specs/README.md", "# Specs\n\n## Capabilities\n- [auth](auth/spec.md)\n")
        self.cfg = specs.sdd_config(specs.load_config(self.root))
        self.base2 = specs.requirement_hash(self.root, self.cfg, "REQ-AUTH-002")[1]
        self.base1 = specs.requirement_hash(self.root, self.cfg, "REQ-AUTH-001")[1]

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_capability_spec_links_its_diagrams(self):
        write_activity(self.root, "billing", "pay")
        write(self.root, "docs/specs/billing/diagrams/invoice-state.md", STATE)
        auth_before = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        change = make_change(self.root, spec_delta=delta(
            added=ADDED_BLOCK + "\n" + ADDED_BLOCK.replace("REQ-AUTH-003", "REQ-BILLING-001")))
        commit_all(self.root)
        archive(self.root, self.cfg, change, today=TODAY)
        billing = (self.root / "docs/specs/billing/spec.md").read_text(encoding="utf-8")
        self.assertIn("## Diagrams\n\n- [invoice-state](diagrams/invoice-state.md)\n"
                      "- [pay-activity](diagrams/pay-activity.md)\n\n## Use Cases\n\n## Requirements", billing)
        auth = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        self.assertTrue(auth.startswith(auth_before.rstrip()))
        self.assertNotIn("## Diagrams", auth)
        self.assertEqual(STATE, (self.root / "docs/specs/billing/diagrams/invoice-state.md").read_text(encoding="utf-8"))

    def test_new_capability_spec_links_its_use_cases(self):
        write_activity(self.root, "billing", "pay")
        write(self.root, "docs/specs/billing/use-cases/pay-invoice.md",
              USE_CASE.replace("REQ-AUTH-001, REQ-AUTH-002", "REQ-BILLING-001"))
        auth_before = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        change = make_change(self.root, spec_delta=delta(
            added=ADDED_BLOCK + "\n" + ADDED_BLOCK.replace("REQ-AUTH-003", "REQ-BILLING-001")))
        commit_all(self.root)
        archive(self.root, self.cfg, change, today=TODAY)
        billing = (self.root / "docs/specs/billing/spec.md").read_text(encoding="utf-8")
        self.assertIn("## Use Cases\n\n- [pay-invoice](use-cases/pay-invoice.md)\n\n## Requirements", billing)
        auth = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        self.assertTrue(auth.startswith(auth_before.rstrip()))
        self.assertNotIn("## Use Cases", auth)

    def test_applies_added_modified_removed_and_new_capability(self):
        billing = ADDED_BLOCK.replace("REQ-AUTH-003", "REQ-BILLING-001")
        write_activity(self.root, "billing", "pay")
        change = make_change(self.root, spec_delta=delta(
            added=ADDED_BLOCK + "\n" + billing, modified=MODIFIED.format(base=self.base2),
            removed=f"### REQ-AUTH-001: Sign in with password\n<!-- base: {self.base1} -->\nReason: replaced by SSO\n"))
        commit_all(self.root)
        result = archive(self.root, self.cfg, change, today=TODAY)
        auth = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        requirements, retired = auth.split("\n## Retired\n", 1)
        self.assertNotIn("REQ-AUTH-001", requirements)
        self.assertIn("### REQ-AUTH-001: Sign in with password\nReason: replaced by SSO", retired)
        self.assertIn("and count the failure.", auth)
        self.assertNotIn("<!-- base:", auth)
        self.assertTrue(requirements.rstrip().endswith("- THEN the account is locked"))
        self.assertEqual(["REQ-AUTH-002", "REQ-AUTH-003"], [b.id for b in specs.parse_blocks(requirements)[0]])
        billing_spec = (self.root / "docs/specs/billing/spec.md").read_text(encoding="utf-8")
        self.assertTrue(billing_spec.startswith("# Billing\n"))
        self.assertIn("### REQ-BILLING-001", billing_spec)
        self.assertIn("- [billing](billing/spec.md)", (self.root / "docs/specs/README.md").read_text(encoding="utf-8"))
        self.assertEqual("docs/changes/archive/2026-10-03-ep-1-lockout", result["archived_to"])
        self.assertFalse(change.exists())
        self.assertTrue((self.root / result["archived_to"] / "02-spec-delta.md").is_file())
        self.assertTrue(any(line.startswith("R") for line in git(self.root, "status", "--porcelain").splitlines()))
        self.assertEqual([], specs.lint_living(self.root, self.cfg))

    def test_base_hash_conflict_writes_nothing(self):
        change = make_change(self.root, spec_delta=delta(modified=MODIFIED.format(base=self.base2)))
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC.replace("reject a wrong password.", "reject it."))
        before = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        with self.assertRaises(ArchiveConflict) as caught:
            archive(self.root, self.cfg, change, today=TODAY)
        self.assertIn("REQ-AUTH-002: living block changed since the delta was written", caught.exception.errors[0])
        self.assertEqual(before, (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8"))
        self.assertTrue(change.is_dir())

    def test_lint_errors_block_archive(self):
        change = make_change(self.root, spec_delta=delta(added="### REQ-AUTH-003: X\nNo statement.\n"))
        with self.assertRaises(ArchiveConflict):
            archive(self.root, self.cfg, change, today=TODAY)
        self.assertTrue(change.is_dir())

    def test_source_line_reaches_the_living_spec(self):
        source = "Source: `assets/2026-10-01/mockup/index.html#lock-screen`, `assets/2026-10-01/description.md`"
        block = ADDED_BLOCK.replace("5 failed logins.\n", "5 failed logins.\n" + source + "\n", 1)
        change = make_change(self.root, spec_delta=delta(added=block))
        self.assertEqual([], specs.lint_change(self.root, self.cfg, change))
        commit_all(self.root)
        archive(self.root, self.cfg, change, today=TODAY)
        auth = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        self.assertIn(source, auth)
        self.assertEqual([], specs.lint_living(self.root, self.cfg))


    def test_modified_on_in_flight_req_waits_for_its_change(self):
        first = make_change(self.root)
        base = specs.requirement_hash(self.root, self.cfg, "REQ-AUTH-003")[1]
        second = make_change(self.root, "ep-2-longer", epic="ep-2",
                             spec_delta=delta(modified=MODIFIED_003.format(base=base)))
        commit_all(self.root)
        living = self.root / "docs/specs/auth/spec.md"
        before = living.read_text(encoding="utf-8")
        with self.assertRaises(ArchiveConflict) as raised:
            archive(self.root, self.cfg, second, today=TODAY)
        self.assertIn("REQ-AUTH-003 is added by ep-1-lockout; archive ep-1-lockout first", raised.exception.errors)
        self.assertEqual(before, living.read_text(encoding="utf-8"))
        archive(self.root, self.cfg, first, today=TODAY)
        commit_all(self.root)
        archive(self.root, self.cfg, second, today=TODAY)
        after = living.read_text(encoding="utf-8")
        self.assertIn("30 minutes", after)
        self.assertNotIn("15 minutes", after)

    def test_archive_writes_retired_entries(self):
        removed = f"### REQ-AUTH-002: Reject wrong password\n<!-- base: {self.base2} -->\nReason: merged into REQ-AUTH-001\n"
        change = make_change(self.root, spec_delta=delta(added=ADDED_BLOCK.replace("003", "004"), removed=removed,
                                                         retired="### REQ-AUTH-003: Lock out\nReason: dropped\n"))
        commit_all(self.root)
        result = archive(self.root, self.cfg, change, today=TODAY)
        self.assertEqual(["REQ-AUTH-003"], result["retired"])
        self.assertEqual(["REQ-AUTH-002"], result["removed"])
        text = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        head, retired = text.split("\n## Retired\n", 1)
        self.assertIn("### REQ-AUTH-004:", head)
        self.assertNotIn("REQ-AUTH-002", head)
        self.assertIn("### REQ-AUTH-002: Reject wrong password\nReason: merged into REQ-AUTH-001", retired)
        self.assertIn("### REQ-AUTH-003: Lock out\nReason: dropped", retired)
        self.assertNotIn("base:", retired)
        self.assertEqual([], specs.lint_living(self.root, self.cfg))

    def test_archive_adds_before_an_existing_retired_section(self):
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC + "\n## Retired\n\n### REQ-AUTH-009: Old\nReason: x\n")
        change = make_change(self.root)
        commit_all(self.root)
        archive(self.root, self.cfg, change, today=TODAY)
        text = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        self.assertLess(text.index("### REQ-AUTH-003:"), text.index("## Retired"))
        self.assertTrue(text.rstrip().endswith("Reason: x"))


class TestArchiveSignoff(unittest.TestCase):
    """`archive` writes the change's sign-off into the archived folder as 06-signoff.md."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self.tmp.name) / "repo")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)
        write(self.root, "docs/specs/README.md", "# Specs\n\n## Capabilities\n- [auth](auth/spec.md)\n")
        self.cfg = specs.sdd_config(specs.load_config(self.root))
        self.change = make_change(self.root)
        commit_all(self.root)
        self.folder = self.root / "docs/changes/archive/2026-10-03-ep-1-lockout"

    def tearDown(self):
        self.tmp.cleanup()

    def log(self, event_type: str, payload: dict) -> None:
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        WorkflowEventStore(path).append(WorkflowEvent.create(event_type=event_type, workflow_id="ep-1", actor="ba",
                                                             payload=payload))

    def text(self) -> str:
        return (self.folder / signoff.SIGNOFF_FILE).read_text(encoding="utf-8")

    def test_signoff_from_the_event_log_is_written_and_staged(self):
        requirements = signoff.signed_requirements(self.root, "ep-1")[0]
        self.log("requirement.confirmed", {"evidence": "docs/changes/ep-1-lockout", "requirements": requirements})
        result = archive(self.root, self.cfg, self.change, today=TODAY)
        for line in ("Epic: ep-1", "By: ba", "Evidence: docs/changes/ep-1-lockout", "Source: events",
                     f"| REQ-AUTH-003 | {requirements[0]['hash8']} | added |"):
            self.assertIn(line, self.text())
        self.assertNotIn("Hashes: at archive", self.text())
        self.assertEqual(([], "docs/changes/archive/2026-10-03-ep-1-lockout/06-signoff.md"),
                         (result["warnings"], result["signoff"]))
        self.assertIn("A  docs/changes/archive/2026-10-03-ep-1-lockout/06-signoff.md",
                      git(self.root, "status", "--porcelain"))

    def test_a_requirement_changed_after_signoff_keeps_the_signed_hash(self):
        self.log("requirement.confirmed", {"evidence": "e", "requirements": [
            {"id": "REQ-AUTH-003", "hash8": "00000000", "op": "added"}]})
        result = archive(self.root, self.cfg, self.change, today=TODAY)
        self.assertEqual(["REQ-AUTH-003 changed after sign-off"], result["warnings"])
        self.assertIn("| REQ-AUTH-003 | 00000000 | added |", self.text())

    def test_a_waiver_is_written(self):
        self.log("gate.waived", {"gate": "requirement_confirmed", "gate_class": "process", "reason": "spike",
                                 "scope_hash": "s", "waived_by": "lead", "follow_up_task_id": None})
        archive(self.root, self.cfg, self.change, today=TODAY)
        for line in ("Waived: spike", "By: lead", "Hashes: at archive", "| REQ-AUTH-003 |"):
            self.assertIn(line, self.text())

    def test_an_event_without_requirements_takes_the_delta_hashes(self):
        self.log("requirement.confirmed", {"evidence": "e"})
        archive(self.root, self.cfg, self.change, today=TODAY)
        pinned = signoff.hash8(specs.parse_blocks(ADDED_BLOCK)[0][0])
        self.assertIn("Hashes: at archive", self.text())
        self.assertIn(f"| REQ-AUTH-003 | {pinned} | added |", self.text())

    def test_bead_gates_win_over_the_event_log(self):
        self.log("requirement.confirmed", {"evidence": "local"})
        gates = {"requirement_confirmed": {"pr_url": "https://h/pull/1", "actor": "an@corp.com",
                                           "at": "2026-10-02T00:00:00Z"}}
        with mock.patch.object(signoff, "load_gates", return_value=(gates, None)):
            archive(self.root, self.cfg, self.change, today=TODAY)
        for line in ("Source: beads", "By: an@corp.com", "Evidence: https://h/pull/1"):
            self.assertIn(line, self.text())

    def test_without_a_signoff_archive_warns_and_writes_no_file(self):
        result = archive(self.root, self.cfg, self.change, today=TODAY)
        self.assertEqual((["ep-1-lockout: no sign-off found; 06-signoff.md not written"], None),
                         (result["warnings"], result["signoff"]))
        self.assertFalse((self.folder / signoff.SIGNOFF_FILE).exists())
        self.assertTrue((self.folder / "02-spec-delta.md").is_file())

    def test_cli_prints_the_warning(self):
        done = subprocess.run([sys.executable, str(LAUNCHER), "specs", "archive", "--change", "ep-1",
                               "--repository", str(self.root)], capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertIn("warning: ep-1-lockout: no sign-off found; 06-signoff.md not written", done.stderr)


class TestTraceAndStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self.tmp.name) / "repo")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC)
        self.cfg = specs.sdd_config(specs.load_config(self.root))
        base = specs.requirement_hash(self.root, self.cfg, "REQ-AUTH-002")[1]
        self.change = make_change(self.root, spec_delta=delta(added=ADDED_BLOCK, modified=MODIFIED.format(base=base)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_trace_finds_code_tags_and_tests_md_rows(self):
        write(self.root, "tests/test_lockout.py", "def test_lock():  # REQ-AUTH-003\n    pass\n")
        write(self.root, "src/notes.py", "# REQ-AUTH-002 is not a test file\n")
        commit_all(self.root)
        result = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual(["REQ-AUTH-002"], result["missing"])
        self.assertEqual(["tests/test_lockout.py"], result["requirements"][0]["sources"])
        self.assertEqual([], result["skipped"])
        write(self.root, "docs/changes/ep-1-lockout/05-tests.md",
              "| TC | REQ | type | evidence |\n|---|---|---|---|\n| TC-1 | REQ-AUTH-002 | manual | screenshot.png |\n"
              "| TC-2 | REQ-AUTH-002 | manual | - |\n")
        result = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual([], result["missing"])
        self.assertEqual(["docs/changes/ep-1-lockout/05-tests.md#TC-1"], result["requirements"][1]["sources"])

    def test_trace_lists_tests_naming_a_retired_id_without_failing(self):
        write(self.root, "docs/specs/auth/spec.md",
              AUTH_SPEC + "\n## Retired\n\n### REQ-AUTH-009: Old\nReason: dropped\n")
        write(self.root, "tests/test_lock.py", "# REQ-AUTH-009\n")
        write(self.root, "tests/test_lockout.py", "# REQ-AUTH-003\n# REQ-AUTH-002\n")
        commit_all(self.root)
        result = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual([{"id": "REQ-AUTH-009", "sources": ["tests/test_lock.py"]}], result["retired"])
        cli = subprocess.run([sys.executable, str(LAUNCHER), "specs", "trace", "--change", "ep-1-lockout",
                              "--repository", str(self.root)], capture_output=True, text=True)
        self.assertEqual(0, cli.returncode, cli.stdout + cli.stderr)
        self.assertIn("retired: REQ-AUTH-009 tests/test_lock.py", cli.stdout)

    def _gh(self, stdout: str, returncode: int = 0):
        return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr="boom")

    def test_status_states(self):
        with mock.patch("workflow_core.team_host.tool", return_value=None):
            self.assertEqual("gh_unavailable", specs_trace.status(self.root, self.change)["status"])
        cases = [("[]", {"status": "none"}),
                 ('[{"url": "u", "state": "OPEN", "mergeCommit": null}]', {"status": "open", "url": "u"}),
                 ('[{"url": "u", "state": "MERGED", "mergeCommit": {"oid": "abc"}}]',
                  {"status": "merged", "url": "u", "merge_commit": "abc"}),
                 ('[{"url": "u", "state": "CLOSED", "mergeCommit": null}]', {"status": "closed", "url": "u"})]
        for stdout, expected in cases:
            with self.subTest(stdout=stdout), \
                    mock.patch("workflow_core.team_host.tool", return_value="/usr/bin/gh"), \
                    mock.patch("workflow_core.specs_trace.subprocess.run", return_value=self._gh(stdout)) as run:
                result = specs_trace.status(self.root, self.change)
                self.assertEqual({"change": "ep-1-lockout", "branch": "spec/ep-1-lockout", **expected}, result)
                self.assertIn("spec/ep-1-lockout", run.call_args.args[0])
        with mock.patch("workflow_core.team_host.tool", return_value="/usr/bin/gh"), \
                mock.patch("workflow_core.specs_trace.subprocess.run", return_value=self._gh("", 1)):
            with self.assertRaises(specs.SpecsError):
                specs_trace.status(self.root, self.change)


class TestTraceWorkspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_workspace(Path(self.tmp.name))
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8") + "artifacts:\n  layout: sdd\n", encoding="utf-8")
        write(self.root, ".gitignore", "services/\napps/\nlegacy/\n")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)
        self.change = make_change(self.root)
        commit_all(self.root)
        api = self.root / "services/api"
        write(api, "tests/test_lock.py", "def test_lock():  # REQ-AUTH-003\n    pass\n")
        commit_all(api)
        portal = init_repo(self.root / "legacy/portal")
        write(portal, "tests/test_old.py", "def test_old():  # REQ-AUTH-003\n    pass\n")
        commit_all(portal)
        self.cfg = specs.sdd_config(specs.load_config(self.root))

    def tearDown(self):
        self.tmp.cleanup()

    def test_child_tests_count_with_their_path(self):
        result = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual("covered", result["requirements"][0]["status"])
        self.assertEqual(["services/api/tests/test_lock.py"], result["requirements"][0]["sources"])
        self.assertEqual(["apps/web"], result["skipped"])

    def test_globs_match_relative_to_the_child(self):
        result = specs_trace.trace(self.root, {**self.cfg, "test_globs": ["tests/**"]}, self.change)
        self.assertEqual(["services/api/tests/test_lock.py"], result["requirements"][0]["sources"])

    def test_failing_child_is_skipped(self):
        with mock.patch.object(specs_trace, "_child_tracked", return_value=None):
            result = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual(["REQ-AUTH-003"], result["missing"])
        self.assertEqual(["services/api", "apps/web"], result["skipped"])

    def test_cli_text_lists_skipped_children(self):
        run = subprocess.run([sys.executable, str(LAUNCHER), "specs", "trace", "--change", "ep-1",
                              "--repository", str(self.root)], text=True, capture_output=True, check=False)
        self.assertEqual(0, run.returncode, run.stderr)
        self.assertIn("skipped: apps/web", run.stdout)

    def test_ref_reads_a_child_branch_that_is_not_checked_out(self):
        api = self.root / "services/api"
        base = git(api, "rev-parse", "--abbrev-ref", "HEAD").strip()
        git(api, "checkout", "-q", "-b", "lane")
        write(api, "tests/test_lane.py", "def test_lane():  # REQ-AUTH-003\n    pass\n")
        commit_all(api, "lane")
        git(api, "checkout", "-q", base)
        plain = specs_trace.trace(self.root, self.cfg, self.change)
        self.assertEqual(["services/api/tests/test_lock.py"], plain["requirements"][0]["sources"])
        laned = specs_trace.trace(self.root, self.cfg, self.change, {"services/api": "lane"})
        self.assertEqual(["services/api/tests/test_lane.py", "services/api/tests/test_lock.py"],
                         laned["requirements"][0]["sources"])

    def test_a_child_is_found_through_the_main_checkout_from_a_parent_worktree(self):
        wt = Path(self.tmp.name) / "wt"
        git(self.root, "worktree", "add", "-q", "-b", "wt-branch", str(wt))
        result = specs_trace.trace(wt, self.cfg, wt / "docs/changes/ep-1-lockout")
        self.assertEqual(["services/api/tests/test_lock.py"], result["requirements"][0]["sources"])
        self.assertEqual(["apps/web"], result["skipped"])

    def run_trace(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(LAUNCHER), "specs", "trace", *args, "--repository", str(self.root)],
                              text=True, capture_output=True, check=False)

    def test_cli_ref_errors_exit_2_with_their_message(self):
        workable = "is not a workable workspace repository"
        for value, message in (("nope=main", workable), ("legacy/portal=main", workable),
                               ("services/api=no-such-ref", "cannot resolve no-such-ref in services/api"),
                               ("services/api", "expected <repo>=<ref>"),
                               ("apps/web=main", "apps/web is not cloned; run gin workspace clone apps/web")):
            with self.subTest(value=value):
                run = self.run_trace("--change", "ep-1", "--ref", value)
                self.assertEqual(2, run.returncode)
                self.assertIn(message, run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_cli_trace_all_refuses_ref(self):
        run = self.run_trace("--all", "--ref", "services/api=main")
        self.assertEqual(2, run.returncode)
        self.assertIn("--ref needs --change", run.stderr)

    def test_a_non_utf8_file_on_the_ref_is_skipped(self):
        api = self.root / "services/api"
        base = git(api, "rev-parse", "--abbrev-ref", "HEAD").strip()
        git(api, "checkout", "-q", "-b", "lane")
        (api / "tests/test_bin.py").write_bytes(b"\xff\xfe REQ-AUTH-003\n")
        commit_all(api, "lane")
        git(api, "checkout", "-q", base)
        result = specs_trace.trace(self.root, self.cfg, self.change, {"services/api": "lane"})
        self.assertEqual(["services/api/tests/test_lock.py"], result["requirements"][0]["sources"])


class TestEndToEnd(unittest.TestCase):
    def run_specs(self, root: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(LAUNCHER), "specs", *args, "--repository", str(root)],
                              text=True, capture_output=True, check=False)

    def test_new_delta_lint_trace_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_repo(Path(directory) / "repo")
            write(root, "docs/specs/auth/spec.md", AUTH_SPEC)
            write_activity(root)
            commit_all(root)
            self.assertEqual(0, self.run_specs(root, "new", "lockout", "--epic", "ep-1").returncode)
            req = self.run_specs(root, "next-id", "auth").stdout.strip()
            write(root, "docs/changes/ep-1-lockout/02-spec-delta.md", delta(added=ADDED_BLOCK.replace("REQ-AUTH-003", req)))
            write_activity(root, name="lockout")
            self.assertEqual(0, self.run_specs(root, "lint", "--change", "ep-1", "--against", "main").returncode)
            self.assertEqual(1, self.run_specs(root, "trace", "--change", "ep-1").returncode)
            write(root, "tests/test_lockout.py", f"def test_lock():  # {req}\n    pass\n")
            commit_all(root)
            traced = json.loads(self.run_specs(root, "trace", "--change", "ep-1", "--format", "json").stdout)
            self.assertEqual([], traced["missing"])
            archived = self.run_specs(root, "archive", "--change", "ep-1", "--format", "json")
            self.assertEqual(0, archived.returncode, archived.stderr)
            self.assertIn(req, (root / "docs/specs/auth/spec.md").read_text(encoding="utf-8"))
            self.assertEqual(0, self.run_specs(root, "lint").returncode)

    def test_technical_change_empty_delta_lint_trace_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_repo(Path(directory) / "repo")
            write(root, "docs/specs/auth/spec.md", AUTH_SPEC)
            write_activity(root)
            commit_all(root)
            # Create a technical change without 02-spec-delta.md
            change = Path(root) / "docs/changes/ep-2-tech"
            write(root, "docs/changes/ep-2-tech/01-proposal.md", "# Refactor\n\nEpic: ep-2\nKind: technical\n")
            write(root, "docs/changes/ep-2-tech/05-tests.md", "| TC | REQ | type | evidence |\n|---|---|---|---|\n")
            cfg = specs.sdd_config(specs.load_config(root))

            # 1. lint_change does not error on missing spec-delta, and does not require activity diagrams
            errors = specs.lint_change(root, cfg, change)
            self.assertEqual([], errors)

            # 2. trace returns empty requirements and missing
            traced = specs_trace.trace(root, cfg, change)
            self.assertEqual("ep-2-tech", traced["change"])
            self.assertEqual([], traced["requirements"])
            self.assertEqual([], traced["missing"])
            self.assertEqual([], traced["skipped"])

            # 3. archive succeeds and updates no specs
            commit_all(root)
            archived = archive(root, cfg, change, today=TODAY)
            self.assertEqual("ep-2-tech", archived["change"])
            self.assertEqual([], archived["specs"])
            self.assertEqual([], archived["added"])
            self.assertEqual([], archived["modified"])
            self.assertEqual([], archived["removed"])
            self.assertTrue((root / "docs/changes/archive/2026-10-03-ep-2-tech").is_dir())
            self.assertFalse(change.exists())

            # 4. A technical change skips the activity diagram rule, even with an ADDED block
            change3 = Path(root) / "docs/changes/ep-3-tech"
            write(root, "docs/changes/ep-3-tech/01-proposal.md", "# Tech With Added\n\nEpic: ep-3\nKind: technical\n")
            write(root, "docs/changes/ep-3-tech/02-spec-delta.md", delta(added=ADDED_BLOCK.replace("auth", "billing").replace("AUTH", "BILLING")))
            write(root, "docs/changes/ep-3-tech/05-tests.md", "| TC | REQ | type | evidence |\n|---|---|---|---|\n")
            errors3 = specs.lint_change(root, cfg, change3)
            self.assertEqual([], errors3)


if __name__ == "__main__":
    unittest.main()
