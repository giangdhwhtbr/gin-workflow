"""`gin specs delivery`: the customer build of the living specs (gin-workflow-dsu6)."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from delivery_fixtures import (  # noqa: E402
    BILLING, DESCRIPTION, RESET_PNG, make_delivery_repo, run_specs, write_bytes)
from specs_fixtures import ADDED_BLOCK, commit_all, git, write  # noqa: E402
from workflow_core import specs, specs_delivery  # noqa: E402


class CollectTests(unittest.TestCase):
    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = make_delivery_repo(Path(self._directory.name)).resolve()

    def configure(self, delivery: str, layout: str = "sdd") -> None:
        write(self.root, ".agent-workflow/config.yaml",
              f"schema_version: '2.6'\nartifacts:\n  layout: {layout}\n{delivery}")

    def collect(self, ref: str | None = None) -> dict:
        config = specs.load_config(self.root)
        return specs_delivery.collect(self.root, config, specs.sdd_config(config), ref)

    def unit(self, result: dict, unit_id: str) -> dict:
        return next(row for row in result["units"] if row["id"] == unit_id)

    def units(self, ref: str | None = None) -> dict[str, specs_delivery.Unit]:
        config = specs.load_config(self.root)
        cfg = specs.sdd_config(config)
        with specs_delivery.snapshot(self.root, cfg, ref) as snap:
            found, _ = specs_delivery.units(snap, cfg, specs_delivery.delivery_config(config))
        return {unit.id: unit for unit in found}

    def test_lists_each_unit_kind_with_stable_ids(self):
        done = run_specs(self.root, "delivery", "collect")
        self.assertEqual(0, done.returncode, done.stderr)
        rows = [line.split(" ") for line in done.stdout.splitlines()]
        self.assertEqual([
            ["auth/purpose", "purpose", "living"],
            ["auth/sign-in", "use-case", "living"],
            ["auth/diagrams/login-activity", "diagram", "living"],
            ["auth/2026-05-11/sign-in-form", "screen", "living"],
            ["auth/2026-05-11/reset-password", "screen", "living"],
            ["REQ-AUTH-001", "requirement", "living"],
            ["REQ-AUTH-002", "requirement", "living"],
            ["REQ-AUTH-004", "requirement", "living"],
            ["REQ-AUTH-003", "requirement", "proposed"],
            ["billing/purpose", "purpose", "living"],
            ["billing/diagrams/invoice-state", "diagram", "living"],
            ["REQ-BILLING-001", "requirement", "living"],
        ], [row[:3] for row in rows])
        result = self.collect()
        for row, unit in zip(rows, result["units"]):
            self.assertEqual(4, len(row))
            self.assertEqual(unit["source_hash"][:8], row[3])
        self.assertEqual("Sign in", self.unit(result, "auth/sign-in")["title"])
        self.assertEqual("auth", self.unit(result, "auth/2026-05-11/sign-in-form")["cap"])

    def test_open_change_requirement_is_proposed(self):
        row = self.unit(self.collect(), "REQ-AUTH-003")
        block = specs.parse_blocks(ADDED_BLOCK)[0][0]
        self.assertEqual(("requirement", "proposed", "auth"), (row["kind"], row["status"], row["cap"]))
        self.assertEqual(specs.block_hash(block.text), row["source_hash"])

    def test_open_changes_false_leaves_it_out(self):
        self.configure("delivery:\n  open_changes: false\n")
        result = self.collect()
        self.assertNotIn("REQ-AUTH-003", [row["id"] for row in result["units"]])
        self.assertEqual([], result["excluded"])

    def test_uncommitted_edit_does_not_change_the_hash(self):
        before = self.unit(self.collect(), "REQ-AUTH-001")["source_hash"]
        spec = self.root / "docs/specs/auth/spec.md"
        spec.write_text(spec.read_text(encoding="utf-8").replace("valid password.", "valid passphrase."),
                        encoding="utf-8")
        write(self.root, "docs/specs/auth/use-cases/sign-out.md", "# Sign out\n")
        result = self.collect()
        self.assertEqual(before, self.unit(result, "REQ-AUTH-001")["source_hash"])
        self.assertNotIn("auth/sign-out", [row["id"] for row in result["units"]])

    def test_ref_reads_another_commit(self):
        first = git(self.root, "rev-parse", "HEAD").strip()
        before = self.unit(self.collect(), "REQ-AUTH-001")["source_hash"]
        spec = self.root / "docs/specs/auth/spec.md"
        spec.write_text(spec.read_text(encoding="utf-8").replace("valid password.", "valid passphrase."),
                        encoding="utf-8")
        commit_all(self.root, "edit")
        self.assertNotEqual(before, self.unit(self.collect(), "REQ-AUTH-001")["source_hash"])
        old = self.collect("HEAD~1")
        self.assertEqual(first, old["ref"])
        self.assertEqual(before, self.unit(old, "REQ-AUTH-001")["source_hash"])

    def test_default_ref_is_the_tip_of_main_from_a_feature_branch(self):
        main = git(self.root, "rev-parse", "main").strip()
        before = self.unit(self.collect(), "REQ-AUTH-001")["source_hash"]
        git(self.root, "checkout", "-q", "-b", "feature")
        spec = self.root / "docs/specs/auth/spec.md"
        spec.write_text(spec.read_text(encoding="utf-8").replace("valid password.", "valid passphrase."),
                        encoding="utf-8")
        commit_all(self.root, "feature edit")
        self.assertEqual(main, specs_delivery.default_ref(self.root))
        result = self.collect()
        self.assertEqual(main, result["ref"])
        self.assertEqual(before, self.unit(result, "REQ-AUTH-001")["source_hash"])
        self.assertNotEqual(before, self.unit(self.collect("HEAD"), "REQ-AUTH-001")["source_hash"])

    def test_exclude_glob_and_requirement_types_go_to_excluded(self):
        self.configure("delivery:\n  exclude: ['auth/2026-05-11/*', 'billing/diagrams/*']\n"
                       "  requirement_types: [functional]\n")
        result = self.collect()
        self.assertEqual([
            {"id": "auth/2026-05-11/sign-in-form", "kind": "screen", "reason": "exclude: auth/2026-05-11/*"},
            {"id": "auth/2026-05-11/reset-password", "kind": "screen", "reason": "exclude: auth/2026-05-11/*"},
            {"id": "REQ-AUTH-004", "kind": "requirement", "reason": "requirement_types"},
            {"id": "billing/diagrams/invoice-state", "kind": "diagram", "reason": "exclude: billing/diagrams/*"},
        ], result["excluded"])
        ids = [row["id"] for row in result["units"]]
        for gone in ("auth/2026-05-11/sign-in-form", "REQ-AUTH-004", "billing/diagrams/invoice-state"):
            self.assertNotIn(gone, ids)
        self.assertIn("REQ-AUTH-003", ids)

    def test_bead_id_tq_and_custom_pattern_are_leaks(self):
        self.configure("delivery:\n  leak_patterns: ['JIRA-\\d+']\n")
        write(self.root, "docs/specs/billing/spec.md", BILLING.replace(
            "Invoices for each order.", "Invoices for each order, tracked in acme-k2p9.1 under TQ-4 and JIRA-77."))
        commit_all(self.root, "leaky")
        done = run_specs(self.root, "delivery", "collect")
        self.assertEqual(1, done.returncode, done.stderr)
        findings = [line for line in done.stdout.splitlines() if ": " in line]
        self.assertEqual(3, len(findings), findings)
        for name, needle in (("bead id", "acme-k2p9.1"), ("technical question", "TQ-4"),
                             ("leak_patterns[0]", "JIRA-77")):
            with self.subTest(name=name):
                self.assertTrue(any(re.fullmatch(rf"billing/purpose: {re.escape(name)}: .*{re.escape(needle)}.*", line)
                                    for line in findings), findings)
        self.assertIn("billing/purpose: technical question: n acme-k2p9.1 under TQ-4 and JIRA-77.", findings)

    def test_leaks_names_each_builtin_pattern(self):
        patterns = specs_delivery.leak_patterns(self.root, specs_delivery.delivery_config({}))
        self.assertEqual(["bead id", "technical question", "epic line", "code citation", "html comment", "email"],
                         [name for name, _ in patterns])
        text = "Epic: x\nsee src/a.py:12 <!-- note --> ask a.b@example.com"
        self.assertEqual(["u: epic line: Epic: x see src/a.py:12 <",
                          "u: code citation: Epic: x see src/a.py:12 <!-- note --> ask a",
                          "u: html comment: : x see src/a.py:12 <!-- note --> ask a.b@ex",
                          "u: email: 2 <!-- note --> ask a.b@example.com"],
                         specs_delivery.leaks([("u", text)], patterns))

    def test_backticked_citation_is_stripped_and_no_leak(self):
        result = self.collect()
        self.assertEqual([], result["leaks"])
        screen = self.units()["auth/2026-05-11/sign-in-form"]
        self.assertIn("`src/auth/login.py:42`", screen.text)
        self.assertNotIn("login.py", specs_delivery.shown(screen.text, specs_delivery.delivery_config({})))
        self.configure("delivery:\n  strip: []\n")
        self.assertEqual(["auth/2026-05-11/sign-in-form: code citation: ust be registered (`src/auth/login.py:42`) |"],
                         self.collect()["leaks"])

    def test_hash_is_taken_before_strip(self):
        before = {row["id"]: row["source_hash"] for row in self.collect()["units"]}
        self.configure("delivery:\n  strip: ['registered', 'password']\n")
        after = {row["id"]: row["source_hash"] for row in self.collect()["units"]}
        self.assertEqual(before, after)

    def test_drop_sections_removes_open_questions(self):
        use_case = self.units()["auth/sign-in"]
        self.assertNotIn("Open questions", use_case.text)
        self.assertNotIn("single sign-on", use_case.text)
        self.assertIn("## Postconditions", use_case.text)
        self.assertEqual(specs.block_hash(use_case.text), use_case.source_hash)
        self.configure("delivery:\n  drop_sections: []\n")
        kept = self.units()["auth/sign-in"]
        self.assertIn("single sign-on", kept.text)
        self.assertNotEqual(use_case.source_hash, kept.source_hash)
        text = "# T\n\n## Keep\na\n\n### Notes\nb\n#### Deeper\nc\n### Next\nd\n```\n## Notes\n```\n## Notes\ne\n# Top\nf\n"
        self.assertEqual("# T\n\n## Keep\na\n\n### Next\nd\n```\n## Notes\n```\n# Top\nf\n",
                         specs_delivery.drop_sections(text, ["Notes"]))

    def test_screen_hash_covers_its_image(self):
        before = self.units()
        reset = before["auth/2026-05-11/reset-password"]
        self.assertNotIn("Screenshot:", reset.text)
        self.assertTrue(reset.text.startswith("### Reset password\n\nPurpose: send a reset link."))
        self.assertEqual("reset.png", reset.image.name)
        self.assertEqual(hashlib.sha256(specs.block_hash(reset.text).encode() + b"\n" + RESET_PNG).hexdigest(),
                         reset.source_hash)
        write_bytes(self.root, "docs/specs/auth/assets/2026-05-11/legacy/reset.png", RESET_PNG + b"-new")
        commit_all(self.root, "new screenshot")
        after = self.units()
        self.assertNotEqual(reset.source_hash, after["auth/2026-05-11/reset-password"].source_hash)
        self.assertEqual(before["auth/2026-05-11/sign-in-form"].source_hash,
                         after["auth/2026-05-11/sign-in-form"].source_hash)

    def test_duplicate_screen_slug_and_purpose_use_case_exit_2(self):
        for relative, text, needle in (
                ("docs/specs/auth/assets/2026-05-11/description.md",
                 DESCRIPTION.replace("### Reset password", "### Sign-in  form"), "sign-in-form"),
                ("docs/specs/auth/use-cases/purpose.md", "# Purpose\n", "purpose.md")):
            with self.subTest(needle=needle):
                original = (self.root / relative).read_text(encoding="utf-8") if (self.root / relative).exists() else None
                write(self.root, relative, text)
                commit_all(self.root, needle)
                done = run_specs(self.root, "delivery", "collect")
                self.assertEqual(2, done.returncode, done.stdout)
                self.assertIn(needle, done.stderr)
                if original is None:
                    (self.root / relative).unlink()
                else:
                    write(self.root, relative, original)
                commit_all(self.root, "restore")

    def test_legacy_layout_exits_2(self):
        self.configure("", layout="legacy")
        done = run_specs(self.root, "delivery", "collect")
        self.assertEqual(2, done.returncode)
        self.assertIn("needs 'sdd'", done.stderr)

    def test_unknown_ref_exits_2(self):
        done = run_specs(self.root, "delivery", "collect", "--ref", "no-such-ref")
        self.assertEqual(2, done.returncode)
        self.assertIn("cannot resolve no-such-ref", done.stderr)

    def test_invalid_regex_exits_2(self):
        for key in ("leak_patterns", "strip"):
            with self.subTest(key=key):
                self.configure(f"delivery:\n  {key}: ['(']\n")
                done = run_specs(self.root, "delivery", "collect")
                self.assertEqual(2, done.returncode, done.stdout)
                self.assertIn(f"delivery.{key}[0]: invalid regular expression", done.stderr)

    def test_export_attributes_do_not_change_the_snapshot(self):
        before = self.collect()
        write(self.root, ".gitattributes",
              "docs/specs/billing/** export-ignore\ndocs/specs/auth/spec.md export-subst\n")
        write(self.root, "docs/specs/auth/spec.md",
              (self.root / "docs/specs/auth/spec.md").read_text() + "\n$Format:%H$\n")
        commit_all(self.root, "export attributes")
        after = self.collect()
        self.assertEqual([row["id"] for row in before["units"]], [row["id"] for row in after["units"]])
        self.assertIn("billing/purpose", [row["id"] for row in after["units"]])
        cfg = specs.sdd_config(specs.load_config(self.root))
        with specs_delivery.snapshot(self.root, cfg, None) as snap:
            self.assertIn("$Format:%H$", (snap.tree / "docs/specs/auth/spec.md").read_text())

    def test_snapshot_refuses_a_symlink_member(self):
        os.symlink("spec.md", self.root / "docs/specs/auth/link.md")
        commit_all(self.root, "symlink")
        done = run_specs(self.root, "delivery", "collect")
        self.assertEqual(2, done.returncode, done.stdout)
        self.assertIn("snapshot refuses docs/specs/auth/link.md: not a regular file or folder", done.stderr)
        cfg = specs.sdd_config(specs.load_config(self.root))
        with self.assertRaises(specs.SpecsError):
            with specs_delivery.snapshot(self.root, cfg, None):
                pass

    def test_json_output_keys(self):
        done = run_specs(self.root, "delivery", "collect", "--format", "json")
        self.assertEqual(0, done.returncode, done.stderr)
        result = json.loads(done.stdout)
        self.assertEqual({"ref", "units", "excluded", "leaks"}, set(result))
        self.assertEqual(git(self.root, "rev-parse", "main").strip(), result["ref"])
        self.assertEqual({"id", "kind", "cap", "status", "title", "source_hash"}, set(result["units"][0]))

    def test_templates_resolve_and_hold_their_placeholders(self):
        for name, placeholders in (
                ("delivery.html", ("title", "date", "switch", "toc", "chapters", "history", "mermaid")),
                ("delivery-capability.html", ("cap", "capability", "purpose", "screens", "use_cases", "diagrams",
                                              "requirements"))):
            with self.subTest(name=name):
                done = run_specs(self.root, "template", name)
                self.assertEqual(0, done.returncode, done.stderr)
                for placeholder in placeholders:
                    self.assertIn("{{" + placeholder + "}}", done.stdout)
                self.assertNotIn("http", done.stdout)
        page = run_specs(self.root, "template", "delivery.html").stdout
        for needle in ('.l10n', 'data-lang', '.box', 'ol.legend', '.untranslated', '.proposed'):
            self.assertIn(needle, page)


if __name__ == "__main__":
    unittest.main()
