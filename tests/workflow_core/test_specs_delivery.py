"""`gin specs delivery`: the customer build of the living specs (gin-workflow-dsu6)."""

from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import sys
import struct
import tempfile
import unittest
from datetime import date
from unittest import mock
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))

from delivery_fixtures import (  # noqa: E402
    BILLING, DESCRIPTION, RESET_PNG, make_delivery_repo, run_specs, write_bytes)
from specs_fixtures import ADDED_BLOCK, commit_all, git, write  # noqa: E402
from workflow_core import (  # noqa: E402
    specs, specs_cli, specs_delivery, specs_delivery_items, specs_delivery_release, specs_delivery_render)

HAS_PPTX = importlib.util.find_spec("pptx") is not None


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


SIGN_IN = "auth/2026-05-11/sign-in-form"
RESET = "auth/2026-05-11/reset-password"
BOXES = [{"n": 1, "x": 10, "y": 20, "w": 30, "h": 8.5, "label": "Email field"},
         {"n": 2, "x": 10, "y": 40, "w": 30, "h": 8, "label": "Sign in"}]


class ItemTests(unittest.TestCase):
    """The item store, `items` subcommands, and the review page (US-2)."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = make_delivery_repo(Path(self._directory.name)).resolve()
        self.scratch = Path(self._directory.name)

    def configure(self, delivery: str) -> None:
        write(self.root, ".agent-workflow/config.yaml",
              f"schema_version: '2.6'\nartifacts:\n  layout: sdd\n{delivery}")

    def bilingual(self) -> None:
        self.configure("delivery:\n  languages: [en, vi]\n")

    def file(self, body, name: str = "body") -> str:
        path = self.scratch / name
        path.write_text(body if isinstance(body, str) else json.dumps(body), encoding="utf-8")
        return str(path)

    def items(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return run_specs(self.root, "delivery", "items", *args)

    def set(self, unit: str, kind: str, body, lang: str | None = None):
        extra = ["--lang", lang] if lang else []
        return self.items("set", unit, "--kind", kind, *extra, "--file", self.file(body))

    def stored(self, relative: str) -> dict:
        return json.loads((self.root / "docs/delivery/items" / relative).read_text(encoding="utf-8"))

    def hash_of(self, unit_id: str) -> str:
        config = specs.load_config(self.root)
        return next(row["source_hash"] for row in specs_delivery.collect(
            self.root, config, specs.sdd_config(config), None)["units"] if row["id"] == unit_id)

    def edit_screen(self) -> None:
        path = "docs/specs/auth/assets/2026-05-11/description.md"
        write(self.root, path, (self.root / path).read_text(encoding="utf-8").replace(
            "Purpose: sign a user in.", "Purpose: sign a staff member in."))
        commit_all(self.root, "edit screen")

    def test_set_writes_a_draft_with_the_current_hash(self):
        # REQ US-2 AC1
        done = self.set(SIGN_IN, "annotation", BOXES, "en")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual(f"{SIGN_IN}#annotation@en", done.stdout.strip())
        self.assertEqual({
            "id": f"{SIGN_IN}#annotation@en", "unit": SIGN_IN, "kind": "annotation", "lang": "en",
            "source_hash": self.hash_of(SIGN_IN), "status": "draft", "body": BOXES, "approved_by": None,
            "approved_at": None}, self.stored("auth/2026-05-11/sign-in-form/annotation.en.json"))
        self.set("auth/purpose", "translation", "Mục đích.\n", "en")
        self.assertEqual(2, self.set("auth/purpose", "translation", "x", "en").returncode)
        self.bilingual()
        self.assertEqual(0, self.set("auth/purpose", "translation", "Mục đích.\n", "vi").returncode)
        self.assertEqual("Mục đích.\n", self.stored("auth/purpose/translation.vi.json")["body"])
        self.assertEqual(0, self.set(SIGN_IN, "link", "  sign-in\n").returncode)
        self.assertEqual({"lang": None, "body": "sign-in"},
                         {key: self.stored("auth/2026-05-11/sign-in-form/link.json")[key] for key in ("lang", "body")})

    def test_set_on_an_approved_item_makes_it_draft(self):
        self.set(SIGN_IN, "annotation", BOXES, "en")
        self.assertEqual(0, self.items("approve", f"{SIGN_IN}#annotation@en", "--by", "Ann").returncode)
        self.assertEqual("approved", self.stored("auth/2026-05-11/sign-in-form/annotation.en.json")["status"])
        self.set(SIGN_IN, "annotation", BOXES[:1], "en")
        found = self.stored("auth/2026-05-11/sign-in-form/annotation.en.json")
        self.assertEqual(("draft", None, None), (found["status"], found["approved_by"], found["approved_at"]))

    def test_approve_sets_name_and_today(self):
        # REQ US-2 AC2
        self.set(SIGN_IN, "annotation", BOXES, "en")
        done = self.items("approve", f"{SIGN_IN}#annotation@en", "--by", "Ann Lee")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual(f"{SIGN_IN}#annotation@en", done.stdout.strip())
        found = self.stored("auth/2026-05-11/sign-in-form/annotation.en.json")
        self.assertEqual(("approved", "Ann Lee", date.today().isoformat()),
                         (found["status"], found["approved_by"], found["approved_at"]))

    def test_changed_source_makes_the_item_stale_everywhere(self):
        # REQ US-2 AC3
        item = f"{SIGN_IN}#annotation@en"
        self.set(SIGN_IN, "annotation", BOXES, "en")
        self.set(RESET, "annotation", BOXES, "en")
        self.items("approve", item, "--by", "Ann")
        self.assertEqual(f"{item} approved\n{RESET}#annotation@en draft", self.items("list").stdout.strip())
        self.edit_screen()
        self.assertEqual(f"{item} stale\n{RESET}#annotation@en draft", self.items("list").stdout.strip())
        self.assertEqual(f"{item} stale", self.items("list", "--status", "stale").stdout.strip())
        refused = self.items("approve", item, "--by", "Bob")
        self.assertEqual(1, refused.returncode)
        self.assertEqual(f"stale: {item}", refused.stdout.strip())
        self.assertEqual("Ann", self.stored("auth/2026-05-11/sign-in-form/annotation.en.json")["approved_by"])
        checked = self.items("check")
        self.assertEqual(1, checked.returncode)
        self.assertEqual([f"stale: {item}", f"draft: {RESET}#annotation@en"],
                         [line for line in checked.stdout.splitlines() if "#link" not in line])

    def test_approve_refuses_all_when_one_is_refused(self):
        self.set(SIGN_IN, "annotation", BOXES, "en")
        self.set(RESET, "annotation", [{**BOXES[0], "x": 95}], "en")
        done = self.items("approve", f"{SIGN_IN}#annotation@en", f"{RESET}#annotation@en", "--by", "Ann")
        self.assertEqual(1, done.returncode)
        self.assertEqual(f"invalid: {RESET}#annotation@en: box 1: x + w is 125, over 100 percent", done.stdout.strip())
        self.assertEqual("draft", self.stored("auth/2026-05-11/sign-in-form/annotation.en.json")["status"])

    def test_matching_approved_item_needs_no_new_approval(self):
        # REQ US-2 AC4 (store half)
        item = f"{SIGN_IN}#annotation@en"
        self.set(SIGN_IN, "annotation", BOXES, "en")
        self.items("approve", item, "--by", "Ann")
        write(self.root, "docs/specs/billing/spec.md",
              (self.root / "docs/specs/billing/spec.md").read_text(encoding="utf-8") + "\nMore.\n")
        commit_all(self.root, "unrelated edit")
        self.assertEqual(f"{item} approved", self.items("list", "--lang", "en").stdout.strip())
        self.assertEqual("", self.items("list", "--lang", "vi").stdout.strip())
        self.assertEqual([f"missing: {RESET}#annotation@en"],
                         [line for line in self.items("check").stdout.splitlines() if "#link" not in line])
        rows = json.loads(self.items("list", "--format", "json").stdout)
        self.assertEqual(["approved"], [row["state"] for row in rows])
        self.assertEqual(self.hash_of(SIGN_IN), rows[0]["source_hash"])

    def test_check_names_a_screen_without_an_annotation_per_language(self):
        # REQ US-2 AC5 (annotation half)
        self.bilingual()
        expected = [f"missing: {unit}#annotation@{lang}" for unit in (SIGN_IN, RESET) for lang in ("en", "vi")]

        def annotations() -> list[str]:
            return [line for line in self.items("check").stdout.splitlines() if "#annotation" in line]

        self.assertEqual(1, self.items("check").returncode)
        self.assertEqual(expected, annotations())
        self.set(SIGN_IN, "annotation", BOXES, "vi")
        self.assertEqual([expected[0], f"draft: {SIGN_IN}#annotation@vi", *expected[2:]], annotations())
        self.configure("")
        self.assertEqual([f"missing: {SIGN_IN}#annotation@en", f"invalid: {SIGN_IN}#annotation@vi: "
                          "language 'vi' is not in delivery.languages", f"missing: {RESET}#annotation@en"],
                         annotations())

    def test_annotation_box_outside_0_100_is_invalid(self):
        # REQ US-2 AC6 (annotation part)
        item = f"{SIGN_IN}#annotation@en"
        bad = [{"n": 2, "x": -1, "y": 20, "w": 30, "h": 8, "label": "A"},
               {"n": 2, "x": 10, "y": 20, "w": 101, "h": 8, "label": "B"},
               {"n": 3, "x": 80, "y": 95, "w": 30, "h": 10, "label": "  "},
               {"n": 4, "x": 1, "y": 1, "w": 0, "h": "x", "label": "D"}]
        self.set(SIGN_IN, "annotation", bad, "en")
        done = self.items("check")
        self.assertEqual(1, done.returncode)
        self.assertEqual([
            f"invalid: {item}: box 1: n is 2, expected 1",
            f"invalid: {item}: box 1: x -1 is outside 0 to 100 percent",
            f"invalid: {item}: box 2: w 101 is outside 0 to 100 percent",
            f"invalid: {item}: box 2: x + w is 111, over 100 percent",
        ], done.stdout.splitlines()[:4])
        text = done.stdout
        for needle in ("box 3: x + w is 110, over 100 percent", "box 3: y + h is 105, over 100 percent",
                       "box 3: label is empty", "box 4: w 0 is outside 0 to 100 percent",
                       "box 4: h must be a number"):
            self.assertIn(f"invalid: {item}: {needle}", text)
        self.assertEqual(1, self.items("approve", item, "--by", "Ann").returncode)
        for body, reason in (("nope", "body must be a non-empty list of boxes"),
                             ([], "body must be a non-empty list of boxes"), (["x"], "box 1: not an object")):
            self.set(SIGN_IN, "annotation", json.dumps(body), "en")
            self.assertIn(f"invalid: {item}: {reason}", self.items("check").stdout)

    def test_unreadable_item_file_is_invalid(self):
        write(self.root, "docs/delivery/items/auth/purpose/translation.vi.json", "{not json")
        write(self.root, "docs/delivery/items/auth/purpose/link.json", json.dumps({"id": "x"}))
        done = self.items("check")
        self.assertEqual(1, done.returncode)
        lines = done.stdout.splitlines()
        self.assertTrue(lines[0].startswith("invalid: docs/delivery/items/auth/purpose/link.json: missing key"), lines)
        self.assertTrue(lines[1].startswith("invalid: docs/delivery/items/auth/purpose/translation.vi.json: "), lines)

    def test_unknown_unit_or_wrong_lang_exits_2(self):
        self.bilingual()
        self.set(SIGN_IN, "annotation", BOXES, "en")
        for args, needle in (
                (("set", "auth/nothing", "--kind", "annotation", "--lang", "en"), "unknown unit: auth/nothing"),
                (("set", SIGN_IN, "--kind", "annotation", "--lang", "fr"),
                 "language 'fr' is not in delivery.languages"),
                (("set", SIGN_IN, "--kind", "annotation"), "kind annotation needs a language"),
                (("set", SIGN_IN, "--kind", "link", "--lang", "en"), "a link takes no language"),
                (("set", "auth/purpose", "--kind", "translation", "--lang", "en"), "source language"),
                (("set", "auth/purpose", "--kind", "annotation", "--lang", "en"),
                 "does not apply to the purpose unit"),
                (("set", "auth/diagrams/login-activity", "--kind", "translation", "--lang", "vi"),
                 "does not apply to the diagram unit"),
                (("approve", f"{SIGN_IN}#annotation@vi", "--by", "Ann"), f"unknown item: {SIGN_IN}#annotation@vi"),
                (("approve", f"{SIGN_IN}#annotation@en", "--by", " "), "--by needs a name")):
            with self.subTest(args=args):
                done = self.items(*args, *([] if args[0] == "approve" else ["--file", self.file(BOXES)]))
                self.assertEqual(2, done.returncode, done.stdout)
                self.assertIn(needle, done.stderr)
        done = self.items("set", SIGN_IN, "--kind", "annotation", "--lang", "en", "--file", self.file("not json"))
        self.assertEqual(2, done.returncode)
        self.assertIn("is not JSON", done.stderr)
        self.assertEqual(2, self.items("list", "--status", "weird").returncode)

    def test_approved_annotation_label_leak_is_a_collect_finding(self):
        item = f"{SIGN_IN}#annotation@en"
        self.set(SIGN_IN, "annotation", [{**BOXES[0], "label": "Ask a.b@example.com about TQ-9"}], "en")
        self.assertEqual(0, run_specs(self.root, "delivery", "collect").returncode)
        self.items("approve", item, "--by", "Ann")
        done = run_specs(self.root, "delivery", "collect")
        self.assertEqual(1, done.returncode, done.stderr)
        findings = [line for line in done.stdout.splitlines() if line.startswith(f"{item}: ")]
        self.assertEqual(2, len(findings), done.stdout)
        self.assertTrue(any(": technical question: " in line and "TQ-9" in line for line in findings), findings)
        self.assertTrue(any(": email: " in line for line in findings), findings)
        self.edit_screen()
        self.assertEqual(0, run_specs(self.root, "delivery", "collect").returncode)

    def test_review_page_shows_state_preview_and_approve_command(self):
        # REQ US-2 AC7
        self.bilingual()
        self.set(SIGN_IN, "annotation", BOXES, "en")
        self.items("approve", f"{SIGN_IN}#annotation@en", "--by", "Ann Lee")
        self.set(RESET, "annotation", BOXES, "en")
        self.set("auth/purpose", "translation", "Mục đích <b>x</b>", "vi")
        self.items("approve", "auth/purpose#translation@vi", "--by", "Ann")
        spec = (self.root / "docs/specs/auth/spec.md").read_text(encoding="utf-8")
        write(self.root, "docs/specs/auth/spec.md", spec.replace("## Purpose\n", "## Purpose\n\nChanged.\n", 1))
        commit_all(self.root, "purpose changed")
        done = run_specs(self.root, "delivery", "review")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual(".agent-workflow/runtime/delivery/review.html", done.stdout.strip())
        page = (self.root / done.stdout.strip()).read_text(encoding="utf-8")
        self.assertEqual(1, page.count("<html"))
        for needle in (f"{SIGN_IN}#annotation@en", "approved", "Approved by Ann Lee on",
                       '<img src="data:image/png;base64,',
                       'class="box"', "Email field", "left:10%;top:20%;width:30%;height:8.5%",
                       f"gin specs delivery items approve {RESET}#annotation@en --by NAME",
                       "auth/purpose#translation@vi", "stale: the source changed", "Mục đích &lt;b&gt;x&lt;/b&gt;",
                       f"missing: {RESET}#annotation@vi"):
            self.assertIn(needle, page)
        self.assertNotIn("approve auth/purpose#translation@vi --by", page)
        for needle in ('<div class="pair">', "<h4>Source</h4>", "<h4>Translation (vi)</h4>"):
            self.assertIn(needle, page)
        for banned in ("<form", "<input", "<button", "fetch(", "<script"):
            self.assertNotIn(banned, page)
        pinned = run_specs(self.root, "delivery", "review", "--out", "out/review.html", "--ref", "HEAD~1",
                           "--format", "json")
        self.assertEqual(0, pinned.returncode, pinned.stderr)
        self.assertEqual("out/review.html", json.loads(pinned.stdout)["path"])
        self.assertIn(f"{RESET}#annotation@en --by NAME --ref HEAD~1",
                      (self.root / "out/review.html").read_text(encoding="utf-8"))
        outside = run_specs(self.root, "delivery", "review", "--out", "../review.html")
        self.assertEqual(2, outside.returncode)
        self.assertIn("--out must stay inside the repository", outside.stderr)

    def test_translation_is_owed_per_target_language_and_needs_a_text_body(self):
        self.bilingual()
        lines = self.items("check").stdout.splitlines()
        translations = [line for line in lines if "#translation" in line]
        self.assertEqual(["missing: auth/purpose#translation@vi", "missing: auth/sign-in#translation@vi",
                          f"missing: {SIGN_IN}#translation@vi", f"missing: {RESET}#translation@vi",
                          "missing: REQ-AUTH-001#translation@vi"], translations[:5])
        self.assertEqual(10, len(translations))
        self.assertNotIn("missing: auth/diagrams/login-activity#translation@vi", lines)
        self.set("auth/purpose", "translation", "  \n", "vi")
        self.assertIn("invalid: auth/purpose#translation@vi: body must be a non-empty text",
                      self.items("check").stdout.splitlines())
        self.assertEqual(1, self.items("approve", "auth/purpose#translation@vi", "--by", "Ann").returncode)

    def test_review_lists_a_missing_screenshot(self):
        self.set(SIGN_IN, "annotation", BOXES, "en")
        (self.root / "docs/specs/auth/assets/2026-05-11/legacy/sign-in.png").unlink()
        commit_all(self.root, "image gone")
        done = run_specs(self.root, "delivery", "review")
        self.assertEqual(1, done.returncode, done.stderr)
        self.assertIn(f"missing image: {SIGN_IN}: docs/specs/auth/assets/2026-05-11/legacy/sign-in.png", done.stdout)


RENDER_DIR = ".agent-workflow/runtime/delivery"
PAGE = f"{RENDER_DIR}/delivery.html"
TEXT_KINDS = ("purpose", "requirement", "use-case", "screen")


class RenderTests(unittest.TestCase):
    """`gin specs delivery render`: the customer page, its languages, and its fallbacks (US-2 AC4, US-3)."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = make_delivery_repo(Path(self._directory.name)).resolve()

    def configure(self, delivery: str) -> None:
        write(self.root, ".agent-workflow/config.yaml",
              f"schema_version: '2.6'\nartifacts:\n  layout: sdd\n{delivery}")

    def bilingual(self) -> None:
        self.configure("delivery:\n  languages: [en, vi]\n")

    def context(self):
        config = specs.load_config(self.root)
        return config, specs.sdd_config(config)

    def fill(self, skip=(), boxes=None, bodies=None) -> None:
        """Approved items for every owed translation and annotation, but those in `skip`; `bodies` and `boxes`
        (by language) replace the generated text."""
        config, cfg = self.context()
        dcfg = specs_delivery.delivery_config(config)
        languages = list(dcfg["languages"])
        with specs_delivery.snapshot(self.root, cfg, None) as snap:
            kept, _ = specs_delivery.units(snap, cfg, dcfg)
        by_id = {unit.id: unit for unit in kept}
        ids = []
        for unit in kept:
            for kind, lang in specs_delivery_items.required(unit, languages):
                item = specs_delivery_items.item_id(unit.id, kind, lang)
                if item in skip:
                    continue
                if kind == "translation":
                    body = (bodies or {}).get(unit.id, f"# VI heading {unit.id}\n\nVI body {unit.id}\n")
                elif kind == "link":
                    body = "auth/sign-in"
                elif kind == "diagram":
                    body = unit.text.replace("How a user signs in.", "VI diagram text.")
                else:
                    body = ((boxes or {}).get(lang) or BOXES)
                specs_delivery_items.set_item(self.root, cfg, unit, kind, lang, body, languages)
                ids.append(item)
        approved, refused = specs_delivery_items.approve(self.root, cfg, ids, "Ann", by_id, languages)
        self.assertEqual([], refused)

    def render(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return run_specs(self.root, "delivery", "render", *args)

    def page(self) -> str:
        return (self.root / PAGE).read_text(encoding="utf-8")

    def built(self) -> specs_delivery_render.Build:
        config, cfg = self.context()
        return specs_delivery_render.build(self.root, config, cfg, None)

    def built_page(self) -> str:
        return next(iter(self.built().files.values())).decode("utf-8")

    def test_two_languages_all_approved_render_and_exit_0(self):
        # REQ US-3 AC1
        self.bilingual()
        self.fill()
        done = self.render()
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertEqual(PAGE, done.stdout.strip())
        page = self.page()
        self.assertIn('<nav class="switch"', page)
        self.assertIn('<button type="button" data-lang="vi">VI</button>', page)
        # one block per language of each of the ten text units and two diagrams
        self.assertEqual(12, page.count('<div class="l10n" lang="en">'))
        self.assertEqual(12, page.count('<div class="l10n" lang="vi">'))
        self.assertNotIn('class="untranslated"', page)
        for needle in ("VI body auth/purpose", "VI body REQ-AUTH-002", "VI body billing/purpose",
                       "The system SHALL reject a wrong password.", "Sign-in."):
            self.assertIn(needle, page)
        self.assertNotIn("login.py:42", page)
        self.assertEqual([], re.findall(
            r"\{\{(?:title|date|switch|toc|chapters|history|mermaid|cap|capability|purpose|screens|use_cases|diagrams"
            r"|requirements)\}\}", page))
        as_json = json.loads(self.render("--format", "json").stdout)
        self.assertEqual({"path": PAGE, "untranslated": [], "missing": [], "leaks": []}, as_json)

    def test_one_language_has_no_switch(self):
        # REQ US-3 AC2
        self.fill()
        done = self.render()
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        page = self.page()
        self.assertNotIn('<nav class="switch"', page)
        self.assertNotIn("<button", page)
        self.assertEqual(12, page.count('<div class="l10n" lang="en">'))
        self.assertNotIn('lang="vi"', page)

    def test_missing_translation_shows_source_marked_and_exits_1(self):
        # REQ US-3 AC3
        self.bilingual()
        self.fill(skip=["REQ-AUTH-002#translation@vi"])
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertEqual("not translated: REQ-AUTH-002 (vi)", done.stdout.strip())
        self.assertFalse((self.root / RENDER_DIR).exists())
        self.assertEqual(["REQ-AUTH-002 (vi)"], self.built().untranslated)
        page = self.built_page()
        self.assertEqual(1, page.count('<div class="untranslated">'))
        self.assertIsNotNone(re.search(
            r'<div class="l10n" lang="vi"><div class="untranslated"><p class="untranslated-label">not translated</p>'
            r'.*?reject a wrong password\.', page, re.DOTALL))
        self.assertIn("missing: REQ-AUTH-002#translation@vi", run_specs(self.root, "delivery", "items",
                                                                       "check").stdout.splitlines())

    def test_screen_without_an_approved_annotation_shows_the_image_and_is_listed(self):
        self.bilingual()
        self.fill(skip=[f"{SIGN_IN}#annotation@vi"])
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertEqual(f"not translated: {SIGN_IN}#annotation (vi)", done.stdout.strip())
        section = re.search(r'<section class="screen" id="auth-2026-05-11-sign-in-form">.*?</section>',
                            self.built_page(), re.DOTALL).group(0)
        vi = section.split('<div class="l10n" lang="vi">')[1]
        self.assertIn('<img src="data:image/png;base64,', vi)
        self.assertNotIn('class="box"', vi)
        self.assertNotIn('class="legend"', vi)
        self.assertIn("not translated", vi)

    def test_draft_translation_is_never_shown(self):
        # REQ US-3 AC4
        self.bilingual()
        self.fill()
        config, cfg = self.context()
        with specs_delivery.snapshot(self.root, cfg, None) as snap:
            kept, _ = specs_delivery.units(snap, cfg, specs_delivery.delivery_config(config))
        unit = next(unit for unit in kept if unit.id == "REQ-AUTH-001")
        specs_delivery_items.set_item(self.root, cfg, unit, "translation", "vi", "DRAFT TEXT", ["en", "vi"])
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertEqual("not translated: REQ-AUTH-001 (vi)", done.stdout.strip())
        page = self.built_page()
        self.assertNotIn("DRAFT TEXT", page)
        self.assertNotIn("VI body REQ-AUTH-001", page)
        self.assertIn("VI body REQ-AUTH-002", page)

    def test_screen_boxes_match_the_legend_numbers(self):
        # REQ US-3 AC5
        self.bilingual()
        vi = [{"n": 1, "x": 5, "y": 6, "w": 7, "h": 8, "label": "Truong email"},
              {"n": 2, "x": 5, "y": 50, "w": 20, "h": 10, "label": "Dang nhap"},
              {"n": 3, "x": 50, "y": 50, "w": 20, "h": 10, "label": "Quen mat khau"}]
        self.fill(boxes={"en": BOXES, "vi": vi})
        self.assertEqual(0, self.render().returncode)
        section = re.search(r'<section class="screen" id="auth-2026-05-11-sign-in-form">.*?</section>',
                            self.page(), re.DOTALL).group(0)
        blocks = {lang: body for lang, body in re.findall(
            r'<div class="l10n" lang="(\w+)">(.*?)(?=<div class="l10n"|</section>)', section, re.DOTALL)}
        self.assertEqual({"en", "vi"}, set(blocks))
        for lang, boxes in (("en", BOXES), ("vi", vi)):
            body = blocks[lang]
            self.assertEqual([str(b["n"]) for b in boxes], re.findall(r'<span class="n">(\d+)</span>', body))
            self.assertEqual([str(b["n"]) for b in boxes], re.findall(r'<li value="(\d+)">', body))
            self.assertEqual([b["label"] for b in boxes], re.findall(r'<li value="\d+">(.*?)</li>', body))
            self.assertIn('<ol class="legend">', body)
            self.assertIn('<img src="data:image/png;base64,', body)
        self.assertIn("left:10%;top:20%;width:30%;height:8.5%", blocks["en"])
        self.assertIn("left:5%;top:6%;width:7%;height:8%", blocks["vi"])
        self.assertLess(blocks["vi"].index('class="shot"'), blocks["vi"].index('class="legend"'))

    def test_leak_in_an_approved_translation_writes_nothing(self):
        # REQ US-3 AC6
        self.bilingual()
        self.fill(bodies={"REQ-AUTH-001": "# Dang nhap\n\nLien he a.b@example.com ve TQ-9\n"})
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertTrue(any(line.startswith("REQ-AUTH-001#translation@vi: email: ") for line in
                            done.stdout.splitlines()), done.stdout)
        self.assertFalse((self.root / RENDER_DIR).exists())
        self.assertEqual({}, self.built().files)
        as_json = json.loads(self.render("--format", "json").stdout)
        self.assertIsNone(as_json["path"])
        self.assertEqual(2, len(as_json["leaks"]))

    def test_page_is_offline_and_embeds_mermaid(self):
        # REQ US-3 AC7
        self.bilingual()
        self.fill()
        self.assertEqual(0, self.render().returncode)
        page = self.page()
        self.assertIn('<pre class="mermaid">', page)
        vendored = (specs.plugin_templates_dir() / "vendor" / "mermaid.min.js").read_text(encoding="utf-8")
        self.assertIn("<script>" + vendored + "</script>", page)
        markup = page.replace("<script>" + vendored + "</script>", "")
        self.assertNotRegex(markup, r"<script[^>]*\ssrc=")
        self.assertNotIn("<link", markup)
        self.assertNotRegex(markup, r"""(?:src|href)=["']https?://""")
        self.assertNotRegex(markup, r"""url\(\s*["']?https?://|@import""")

    def test_render_reuses_an_approved_item_without_new_approval(self):
        # REQ US-2 AC4 (render half)
        self.bilingual()
        self.fill()
        self.assertEqual(0, self.render().returncode)
        before = self.page()
        stored = self.root / "docs/delivery/items/REQ-AUTH-001/translation.vi.json"
        approval = stored.read_bytes()
        write(self.root, "NOTES.md", "unrelated\n")
        commit_all(self.root, "unrelated commit")
        done = self.render()
        self.assertEqual(0, done.returncode, done.stdout)
        self.assertEqual(before, self.page())
        self.assertEqual(approval, stored.read_bytes())
        self.assertEqual("approved", json.loads(approval)["status"])
        spec = self.root / "docs/specs/auth/spec.md"
        write(self.root, "docs/specs/auth/spec.md",
              spec.read_text(encoding="utf-8").replace("valid password.", "valid passphrase."))
        commit_all(self.root, "REQ-AUTH-001 changes")
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertEqual("not translated: REQ-AUTH-001 (vi)", done.stdout.strip())

    def test_proposed_requirement_is_marked(self):
        self.bilingual()
        self.fill()
        self.assertEqual(0, self.render().returncode)
        page = self.page()
        self.assertEqual(2, page.count('<span class="proposed">proposed</span>'))
        section = re.search(r'<section class="requirement" id="REQ-AUTH-003">.*?</section>', page,
                            re.DOTALL).group(0)
        self.assertEqual(2, section.count('<span class="proposed">proposed</span>'))

    def test_out_outside_the_repository_exits_2(self):
        done = self.render("--out", "../elsewhere")
        self.assertEqual(2, done.returncode)
        self.assertIn("--out must stay inside the repository", done.stderr)
        self.fill()
        done = self.render("--out", "site/customer")
        self.assertEqual(0, done.returncode, done.stdout)
        self.assertEqual("site/customer/delivery.html", done.stdout.strip())
        self.assertTrue((self.root / "site/customer/delivery.html").is_file())

    def test_export_output_is_unchanged(self):
        before = run_specs(self.root, "export", "--all", "--out", "srs-before.html")
        self.assertEqual(0, before.returncode, before.stderr)
        self.bilingual()
        self.fill()
        self.assertEqual(0, self.render().returncode)
        after = run_specs(self.root, "export", "--all", "--out", "srs-after.html")
        self.assertEqual(0, after.returncode, after.stderr)
        first = (self.root / "srs-before.html").read_bytes()
        self.assertEqual(first, (self.root / "srs-after.html").read_bytes())
        self.assertNotIn(b"l10n", first)


ACTIVITY_ID = "auth/diagrams/login-activity"


class LinkDiagramTests(unittest.TestCase):
    """Link and diagram items: the check, the render, and their validation (US-2 AC5 AC6, US-4)."""

    configure, bilingual, context, fill, render, built, built_page = (
        RenderTests.configure, RenderTests.bilingual, RenderTests.context, RenderTests.fill, RenderTests.render,
        RenderTests.built, RenderTests.built_page)

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = make_delivery_repo(Path(self._directory.name)).resolve()
        self.scratch = Path(self._directory.name)

    def set(self, unit: str, kind: str, body, lang: str | None = None):
        path = self.scratch / "body"
        path.write_text(body, encoding="utf-8")
        extra = ["--lang", lang] if lang else []
        return run_specs(self.root, "delivery", "items", "set", unit, "--kind", kind, *extra, "--file", str(path))

    def check(self, needle: str) -> list[str]:
        out = run_specs(self.root, "delivery", "items", "check").stdout.splitlines()
        return [line for line in out if needle in line]

    def section(self, css: str, anchor: str) -> str:
        return re.search(rf'<section class="{css}" id="{anchor}">.*?</section>', self.built_page(), re.DOTALL).group(0)

    def test_check_names_a_screen_without_a_link(self):
        # REQ US-2 AC5 (link half)
        self.bilingual()
        self.assertEqual([f"missing: {SIGN_IN}#link", f"missing: {RESET}#link"], self.check("#link"))
        self.assertEqual(0, self.set(SIGN_IN, "link", "auth/sign-in\n").returncode)
        self.assertEqual([f"draft: {SIGN_IN}#link", f"missing: {RESET}#link"], self.check("#link"))
        self.assertEqual([f"missing: {ACTIVITY_ID}#diagram@vi", "missing: billing/diagrams/invoice-state#diagram@vi"],
                         self.check("#diagram"))

    def test_link_to_unknown_use_case_and_other_mermaid_type_are_invalid(self):
        # REQ US-2 AC6 (the other two parts)
        self.bilingual()
        self.set(SIGN_IN, "link", "auth/nope")
        self.set(ACTIVITY_ID, "diagram", "# Login\n\n```mermaid\nsequenceDiagram\n  A->>B: hi\n```\n", "vi")
        self.assertEqual(f"invalid: {SIGN_IN}#link: body must name a use case unit; 'auth/nope' is not one",
                         self.check("#link")[0])
        self.assertEqual([f"invalid: {ACTIVITY_ID}#diagram@vi: Mermaid type is 'sequenceDiagram', the source diagram "
                          "is 'flowchart'"], self.check("#diagram@vi")[:1])
        self.set(ACTIVITY_ID, "diagram", "# Dang nhap\n\n```mermaid\nflowchart LR\n  A --> B\n```\n", "vi")
        self.assertEqual([f"draft: {ACTIVITY_ID}#diagram@vi"], self.check(f"{ACTIVITY_ID}#diagram"))

    def test_linked_screen_shows_the_use_case_title_as_a_link(self):
        # REQ US-4 AC1
        self.bilingual()
        self.fill()
        section = self.section("screen", "auth-2026-05-11-sign-in-form")
        en, vi = section.split('<div class="l10n" lang="vi">')
        self.assertIn('<a href="#auth-sign-in">Sign in</a>', en)
        self.assertIn('<a href="#auth-sign-in">VI heading auth/sign-in</a>', vi)
        self.assertIn('<section class="use-case" id="auth-sign-in">', self.built_page())

    def test_vietnamese_diagram_in_vi_view_and_source_in_en_view(self):
        # REQ US-4 AC2
        self.bilingual()
        self.fill()
        en, vi = self.section("diagram", "auth-diagrams-login-activity").split('<div class="l10n" lang="vi">')
        self.assertIn("How a user signs in.", en)
        self.assertNotIn("VI diagram text.", en)
        self.assertIn("VI diagram text.", vi)
        self.assertNotIn("How a user signs in.", vi)
        self.assertIn('<pre class="mermaid">', vi)
        self.assertEqual([], self.built().untranslated)

    def test_diagram_without_approved_item_is_listed_as_not_translated(self):
        # REQ US-4 AC3
        self.bilingual()
        self.fill(skip=[f"{ACTIVITY_ID}#diagram@vi"])
        done = self.render()
        self.assertEqual(1, done.returncode)
        self.assertEqual(f"not translated: {ACTIVITY_ID}#diagram (vi)", done.stdout.strip())
        vi = self.section("diagram", "auth-diagrams-login-activity").split('<div class="l10n" lang="vi">')[1]
        self.assertIn('<p class="untranslated-label">not translated</p>', vi)
        self.assertIn("How a user signs in.", vi)


def _png() -> bytes:
    """A real 40 x 20 image, so python-pptx can place it on a slide."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    rows = b"".join(b"\x00" + b"\xff\xff\xff" * 40 for _ in range(20))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 40, 20, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


RELEASES = "docs/delivery/releases"
REQ = "REQ-AUTH-001"


class ReleaseTests(unittest.TestCase):
    """`gin specs delivery release`: refusals that write nothing, the manifest, and the revision history (US-6)."""

    configure, bilingual, context, fill = (
        RenderTests.configure, RenderTests.bilingual, RenderTests.context, RenderTests.fill)

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.scratch = Path(self._directory.name)
        self.root = self.fresh("first")

    def fresh(self, name: str) -> Path:
        """A bilingual repository with every item approved, under its own folder."""
        self.root = make_delivery_repo(self.scratch / name).resolve()
        for image in ("sign-in", "reset"):
            write_bytes(self.root, f"docs/specs/auth/assets/2026-05-11/legacy/{image}.png", _png())
        commit_all(self.root, "images")
        self.bilingual()
        self.fill()
        return self.root

    def release(self, *args: str) -> "subprocess.CompletedProcess[str]":
        return run_specs(self.root, "delivery", "release", *args)

    def manifest(self, revision: str = "001") -> dict:
        return json.loads((self.root / RELEASES / f"{revision}.json").read_text(encoding="utf-8"))

    def edit_requirement(self) -> None:
        spec = self.root / "docs/specs/auth/spec.md"
        spec.write_text(spec.read_text(encoding="utf-8").replace("valid password.", "valid passphrase."),
                        encoding="utf-8")
        commit_all(self.root, "edit")

    def row(self, revision: str) -> list[str]:
        """The cells of one revision of the history of the page, as text."""
        page = (self.root / PAGE).read_text(encoding="utf-8")
        found = re.search(rf"<tr><td>{revision}</td>(.*?)</tr>", page, re.DOTALL)
        self.assertIsNotNone(found, f"no revision {revision} in the history")
        return [cell for cell in re.findall(r"<td>(.*?)</td>", f"<td>{revision}</td>" + found.group(1))]

    def assertNothingWritten(self) -> None:
        self.assertFalse((self.root / RELEASES).exists())
        self.assertFalse((self.root / RENDER_DIR).exists())

    @unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
    def test_first_release_writes_001_with_commit_languages_units_items_and_hashes(self):
        # REQ US-6 AC1
        done = self.release("--note", "First delivery")
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        manifest = self.manifest()
        self.assertEqual("001", manifest["revision"])
        self.assertEqual(git(self.root, "rev-parse", "main").strip(), manifest["source_commit"])
        self.assertEqual(["en", "vi"], manifest["languages"])
        self.assertEqual("First delivery", manifest["note"])
        self.assertEqual(date.today().isoformat(), manifest["date"])
        config, cfg = self.context()
        collected = specs_delivery.collect(self.root, config, cfg, None)
        self.assertEqual([{"id": u["id"], "status": u["status"], "source_hash": u["source_hash"]}
                          for u in collected["units"]], manifest["units"])
        stored, _ = specs_delivery_items.load_items(self.root, cfg)
        self.assertEqual({item.id for item in stored}, {row["id"] for row in manifest["items"]})
        one = next(item for item in stored if item.id == f"{REQ}#translation@vi")
        self.assertIn({"id": one.id, "source_hash": one.source_hash,
                       "body_hash": hashlib.sha256(json.dumps(one.body, sort_keys=True, ensure_ascii=False,
                                                              separators=(",", ":")).encode()).hexdigest()},
                      manifest["items"])
        self.assertEqual([f"{RENDER_DIR}/{name}" for name in ("delivery.html", "deck-en.pptx", "deck-vi.pptx")],
                         [row["path"] for row in manifest["outputs"]])
        self.assertEqual([*(row["path"] for row in manifest["outputs"]), f"{RELEASES}/001.json"],
                         done.stdout.split())
        added = self.row("001")[3].split(", ")
        self.assertEqual([row["id"] for row in manifest["units"]], added)

    @unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
    def test_second_release_lists_the_changed_req_in_revision_002(self):
        # REQ US-6 AC2
        self.assertEqual(0, self.release().returncode)
        self.edit_requirement()
        self.fill()
        done = self.release("--note", "Passphrase wording")
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertTrue((self.root / RELEASES / "002.json").is_file())
        self.assertEqual("001", self.manifest("001")["revision"])
        _, _, note, added, changed, removed = self.row("002")
        self.assertEqual((REQ, "", "", "Passphrase wording"), (changed, added, removed, note))
        self.assertEqual("", self.row("001")[2])
        self.assertEqual("", self.row("001")[4])

    def test_refuses_draft_stale_untranslated_or_leak_and_writes_no_manifest(self):
        # REQ US-6 AC3
        def draft():
            self.assertEqual(0, run_specs(self.root, "delivery", "items", "set", REQ, "--kind", "translation",
                                          "--lang", "vi", "--file", str(self.scratch / "body")).returncode)

        def stale():
            self.edit_requirement()

        def leak():
            write(self.root, "docs/specs/billing/spec.md", BILLING.replace(
                "Invoices for each order.", "Invoices for each order, see TQ-4."))
            commit_all(self.root, "leaky")

        (self.scratch / "body").write_text("# Draft\n\nDraft body\n", encoding="utf-8")
        causes = {"draft": (draft, f"draft: {REQ}#translation@vi"),
                  "stale": (stale, f"stale: {REQ}#translation@vi"),
                  "untranslated": (None, "missing: billing/purpose#translation@vi"),
                  "leak": (leak, "technical question")}
        for name, (change, expected) in causes.items():
            with self.subTest(name):
                self.fresh(f"case-{name}")
                if name == "untranslated":
                    (self.root / "docs/delivery/items/billing/purpose/translation.vi.json").unlink()
                if change:
                    change()
                done = self.release()
                self.assertEqual(1, done.returncode, done.stdout + done.stderr)
                self.assertIn(expected, done.stdout)
                self.assertNothingWritten()
                as_json = json.loads(self.release("--format", "json").stdout)
                self.assertIsNone(as_json["manifest"])
                self.assertEqual([], as_json["outputs"])
                self.assertIn(expected, "\n".join(as_json["findings"]))

    @unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
    def test_refuses_a_missing_image_and_a_leaking_note(self):
        # REQ US-6 AC3
        write(self.root, "docs/specs/auth/assets/2026-05-11/description.md",
              DESCRIPTION.replace("legacy/sign-in.png", "legacy/nope.png"))
        commit_all(self.root, "no image")
        self.fill()
        done = self.release()
        self.assertEqual(1, done.returncode)
        self.assertIn(f"missing image: {SIGN_IN}: docs/specs/auth/assets/2026-05-11/legacy/nope.png", done.stdout)
        self.assertNothingWritten()
        self.fresh("note")
        done = self.release("--note", "see TQ-9")
        self.assertEqual(1, done.returncode)
        self.assertIn("release 001 note: technical question", done.stdout)
        self.assertNothingWritten()

    def test_without_python_pptx_a_clean_release_exits_2_and_writes_nothing(self):
        # REQ US-6 AC3 (Release 1 renders with --decks)
        errors = io.StringIO()
        with mock.patch.dict(sys.modules, {"pptx": None}), contextlib.redirect_stderr(errors), \
                contextlib.redirect_stdout(io.StringIO()):
            code = specs_cli.main(["delivery", "release", "--repository", str(self.root)])
        self.assertEqual(2, code)
        self.assertIn("Install it with: python3 -m pip install python-pptx", errors.getvalue())
        self.assertNothingWritten()

    @unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
    def test_manifest_sha256_matches_each_output(self):
        # REQ US-6 AC4
        self.assertEqual(0, self.release().returncode)
        outputs = self.manifest()["outputs"]
        self.assertEqual(3, len(outputs))
        for row in outputs:
            self.assertEqual(hashlib.sha256((self.root / row["path"]).read_bytes()).hexdigest(), row["sha256"])

    @unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
    def test_release_commits_nothing(self):
        # REQ US-6 AC5
        commit_all(self.root, "items")
        head = git(self.root, "rev-parse", "HEAD")
        count = git(self.root, "rev-list", "--count", "--all")
        self.assertEqual("", git(self.root, "status", "--porcelain", "--untracked-files=all"))
        self.assertEqual(0, self.release().returncode)
        self.assertEqual(head, git(self.root, "rev-parse", "HEAD"))
        self.assertEqual(count, git(self.root, "rev-list", "--count", "--all"))
        self.assertEqual("", git(self.root, "status", "--porcelain", "--untracked-files=no"))
        untracked = git(self.root, "status", "--porcelain", "--untracked-files=all").splitlines()
        self.assertIn(f"?? {RELEASES}/001.json", untracked)

    def test_plain_render_lists_the_existing_manifests_only(self):
        units = [{"id": "REQ-AUTH-001", "status": "living", "source_hash": "a"},
                 {"id": "REQ-AUTH-002", "status": "living", "source_hash": "b"}]
        write(self.root, f"{RELEASES}/001.json", json.dumps(
            {"revision": "001", "date": "2026-01-02", "note": "Hello <b>", "units": units}))
        write(self.root, f"{RELEASES}/002.json", json.dumps(
            {"revision": "002", "date": "2026-02-03", "note": None,
             "units": [{**units[0], "source_hash": "c"}, {"id": "REQ-NEW-001", "status": "living",
                                                         "source_hash": "d"}]}))
        done = run_specs(self.root, "delivery", "render")
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        self.assertEqual(["001", "2026-01-02", "Hello &lt;b&gt;", "REQ-AUTH-001, REQ-AUTH-002", "", ""],
                         self.row("001"))
        self.assertEqual(["002", "2026-02-03", "", "REQ-NEW-001", "REQ-AUTH-001", "REQ-AUTH-002"], self.row("002"))
        table = re.search(r'<table class="revisions">.*?</table>', (self.root / PAGE).read_text(encoding="utf-8"),
                          re.DOTALL).group(0)
        self.assertEqual(2, table.count("<tr><td>"))

    def test_a_leak_in_a_manifest_note_stops_render(self):
        write(self.root, f"{RELEASES}/001.json", json.dumps(
            {"revision": "001", "date": "2026-01-02", "note": "fixes TQ-9", "units": []}))
        done = run_specs(self.root, "delivery", "render")
        self.assertEqual(1, done.returncode)
        self.assertIn("release 001 note: technical question", done.stdout)
        self.assertFalse((self.root / RENDER_DIR).exists())

    def test_without_a_manifest_the_history_is_empty(self):
        self.assertEqual(0, run_specs(self.root, "delivery", "render").returncode)
        page = (self.root / PAGE).read_text(encoding="utf-8")
        self.assertNotIn("<table class=\"revisions\">", page)
        self.assertEqual([], specs_delivery_release.manifests(self.root, self.context()[1]))

    def test_diff_added_changed_removed(self):
        previous = {"units": [{"id": "a", "status": "living", "source_hash": "1"},
                              {"id": "b", "status": "living", "source_hash": "2"},
                              {"id": "c", "status": "living", "source_hash": "3"}]}
        units = [{"id": "d", "status": "living", "source_hash": "4"},
                 {"id": "b", "status": "living", "source_hash": "2"},
                 {"id": "a", "status": "proposed", "source_hash": "9"}]
        self.assertEqual({"added": ["d"], "changed": ["a"], "removed": ["c"]},
                         specs_delivery_release.diff(previous, units))
        self.assertEqual({"added": ["d", "b", "a"], "changed": [], "removed": []},
                         specs_delivery_release.diff(None, units))


if __name__ == "__main__":
    unittest.main()
