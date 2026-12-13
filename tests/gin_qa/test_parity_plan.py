"""`gin-qa parity plan` and the `## Parity` declaration (REQ-PARITY-R2, R3, R4)."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import textwrap
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts"))

from parity_fixtures import (GUIDELINES, LEGACY_DESCRIPTION, entry, make_parity_repo, parity_case,  # noqa: E402
                             put_input, put_legacy, write, write_manifest)
from qa_fixtures import qa_in_process as qa  # noqa: E402
from gin_qa import parity  # noqa: E402
from gin_qa.reqs import Effective  # noqa: E402


class TestParityDeclaration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.eff = Effective("sdd", "qa/cases", "qa/guidelines.md", [])

    def tearDown(self):
        self.tmp.cleanup()

    def declare(self, section: str):
        write(self.root, "qa/guidelines.md", "# Guidelines\n\n## Types\n\n- `parity`: x\n\n## Parity\n" + section)
        return parity.declared(self.root, self.eff)

    def test_new_only_is_recorded_mode(self):
        found, errors = self.declare("- New: `new-system {inputs} {out}`\n")
        self.assertEqual([], errors)
        self.assertEqual(parity.Declaration("new-system {inputs} {out}", None, "", False, False), found)

    def test_a_full_declaration_is_read(self):
        found, errors = self.declare("- New: `a {inputs} {out}`\n- Legacy: `b --in {inputs} --out {out}`\n"
                                     "- Legacy environment: staging; writes: yes\n- Malformed inputs: yes\n")
        self.assertEqual([], errors)
        self.assertEqual(parity.Declaration("a {inputs} {out}", "b --in {inputs} --out {out}", "staging", True, True),
                         found)

    def test_a_section_without_items_is_no_declaration(self):
        self.assertEqual((None, []), self.declare("\nFill this in when the capability has a legacy system.\n"))
        self.assertEqual((None, []), parity.declared(self.root / "elsewhere", self.eff))
        write(self.root, "qa/guidelines.md", "# Guidelines\n\n## Types\n\n- `parity`: x\n")
        self.assertEqual((None, []), parity.declared(self.root, self.eff))

    def test_missing_new_is_an_error(self):
        found, errors = self.declare("- Legacy: `b {inputs} {out}`\n- Legacy environment: staging; writes: no\n")
        self.assertIsNone(found)
        self.assertEqual(["qa/guidelines.md:7: needs a '- New:' line with one backticked command"], errors)

    def test_a_command_without_inputs_or_out_is_an_error(self):
        _, errors = self.declare("- New: `a {inputs}`\n- Legacy: `b {out}`\n- Legacy environment: s; writes: no\n")
        self.assertEqual(["qa/guidelines.md:8: New: needs {inputs} and {out}",
                          "qa/guidelines.md:9: Legacy: needs {inputs} and {out}"], errors)
        _, errors = self.declare("- New: `a 'unclosed {inputs} {out}`\n")
        self.assertRegex(errors[0], r"^qa/guidelines.md:8: New: .*quotation")

    def test_legacy_without_legacy_environment_is_an_error(self):
        _, errors = self.declare("- New: `a {inputs} {out}`\n- Legacy: `b {inputs} {out}`\n")
        self.assertEqual(["qa/guidelines.md:9: Legacy: needs a '- Legacy environment:' line"], errors)
        _, errors = self.declare("- New: `a {inputs} {out}`\n- Legacy: `b {inputs} {out}`\n"
                                 "- Legacy environment: staging\n")
        self.assertEqual(["qa/guidelines.md:10: Legacy environment: is '<name>; writes: yes|no'"], errors)

    def test_malformed_inputs_defaults_to_no(self):
        found, _ = self.declare("- New: `a {inputs} {out}`\n")
        self.assertFalse(found.malformed_inputs)
        _, errors = self.declare("- New: `a {inputs} {out}`\n- Malformed inputs: maybe\n")
        self.assertEqual(["qa/guidelines.md:9: Malformed inputs: is yes or no"], errors)


class PlanCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root, self.bin = make_parity_repo(Path(self.tmp.name), legacy=False)
        self.pin = parity_case(self.root, self.bin, "TC-AUTH-001", "Sign in")

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, *args: str):
        return qa(self.root, self.bin, "plan", "auth", *args, group="parity")

    def payload(self) -> dict:
        result = self.plan("--format", "json")
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return json.loads(result.stdout)

    def good_entry(self):
        put_input(self.root, "C01.json", "{}")
        put_legacy(self.root, "C01.json", "{}")
        return entry("C01", self.pin, legacy="C01.json")


class TestParityPlan(PlanCase):
    def test_lists_missing_stale_and_orphan(self):
        parity_case(self.root, self.bin, "TC-AUTH-002", "Help")
        parity_case(self.root, self.bin, "TC-AUTH-003", "Help")
        for name in ("C01", "C02", "C03"):
            put_input(self.root, f"{name}.json", "{}")
        put_legacy(self.root, "C01.json", "{}")
        write_manifest(self.root, [
            entry("C01", "TC-AUTH-001@00000000", legacy="C01.json"),     # stale
            entry("C02", "TC-AUTH-099@12345678", legacy="C01.json"),     # orphan: no such case
            entry("C03", "garbage", legacy="C01.json")])                # orphan: not a pin
        payload = self.payload()
        self.assertEqual(["TC-AUTH-002", "TC-AUTH-003"], [row["tc"] for row in payload["missing"]])
        self.assertEqual([("C01", "TC-AUTH-001")], [(row["id"], row["tc"]) for row in payload["stale"]])
        self.assertEqual(["C02", "C03"], [row["id"] for row in payload["orphan"]])
        self.assertEqual("qa/guidelines.md", payload["guidelines"])
        text = self.plan().stdout.splitlines()
        self.assertEqual(["missing TC-AUTH-002", "missing TC-AUTH-003", "stale C01 (TC-AUTH-001)", "orphan C02",
                          "orphan C03"], [line for line in text if not line.startswith("uncovered")])

    def test_lists_uncovered_screens_of_confirmed_legacy_folders(self):
        write_manifest(self.root, [self.good_entry()])
        payload = self.payload()
        self.assertEqual([], payload["missing"] + payload["stale"] + payload["orphan"])
        self.assertEqual([{"path": LEGACY_DESCRIPTION, "screen": "Help"}], payload["uncovered"])
        self.assertIn(f"uncovered {LEGACY_DESCRIPTION}#Help", self.plan().stdout)
        # an unconfirmed folder and a folder of another kind are not in scope
        write(self.root, "docs/specs/auth/assets/2026-11-01/description.md",
              "Kind: legacy\nConfirmed: no\n\n## As-is behaviour\n\n### Draft\n")
        write(self.root, "docs/specs/auth/assets/2026-11-02/description.md",
              "Kind: new\nConfirmed: 2026-11-03\n\n## As-is behaviour\n\n### Mockup\n")
        self.assertEqual([{"path": LEGACY_DESCRIPTION, "screen": "Help"}], self.payload()["uncovered"])

    def test_a_not_compared_screen_is_not_uncovered(self):
        write_manifest(self.root, [self.good_entry()], notCompared=[
            {"screen": f"{LEGACY_DESCRIPTION}#Help", "reason": "static", "by": "a@b.c", "at": "2026-12-06"}])
        self.assertEqual([], self.payload()["uncovered"])

    def test_a_legacy_reference_to_an_unknown_screen_is_a_finding(self):
        parity_case(self.root, self.bin, "TC-AUTH-002", "Nowhere")
        write(self.root, "qa/cases/auth/TC-AUTH-003-x.parity.md",
              (self.root / "qa/cases/auth/TC-AUTH-001-x.parity.md").read_text().replace("TC-AUTH-001", "TC-AUTH-003")
              .replace(LEGACY_DESCRIPTION, "docs/specs/auth/assets/2026-01-01/description.md"))
        findings = self.payload()["findings"]
        self.assertTrue(any("TC-AUTH-002" in f and "Nowhere" in f for f in findings), findings)
        self.assertTrue(any("TC-AUTH-003" in f and "no such file" in f for f in findings), findings)

    def test_a_mask_without_why_is_a_finding(self):
        good = self.good_entry()
        write_manifest(self.root, [{**good, "mask": [{"regex": "x"}], "tolerance": {"rel": 1e-9}}],
                       tolerance={"abs": 1e-9})
        findings = "\n".join(self.payload()["findings"])
        self.assertIn("qa/parity/auth/cases.json: C01: a mask needs a why", findings)
        self.assertIn("qa/parity/auth/cases.json: C01: a tolerance needs a why", findings)
        self.assertIn("qa/parity/auth/cases.json: the tolerance needs a why", findings)

    def test_a_missing_input_or_recorded_output_is_a_finding(self):
        write_manifest(self.root, [entry("C01", self.pin, legacy="gone.json"),
                                   entry("C02", self.pin, input="sub/x.json", legacy="C01.json"),
                                   entry("C03", self.pin)])
        put_legacy(self.root, "C01.json", "{}")
        findings = self.payload()["findings"]
        self.assertIn("qa/parity/auth/cases.json: C01: input C01.json is not a file of qa/parity/auth/inputs", findings)
        self.assertIn("qa/parity/auth/cases.json: C01: legacy output gone.json is not a file of qa/legacy/auth",
                      findings)
        self.assertIn("qa/parity/auth/cases.json: C02: input sub/x.json must be a file name without '/'", findings)
        self.assertIn("qa/parity/auth/cases.json: C03: recorded mode needs a legacy file name", findings)

    def test_a_declaration_error_is_a_finding_and_exits_1(self):
        write(self.root, "qa/guidelines.md", GUIDELINES.replace("`echo-system new {inputs} {out}`", "`echo-system`"))
        result = self.plan()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn("qa/guidelines.md:", result.stdout)
        self.assertIn("New: needs {inputs} and {out}", result.stdout)

    def test_no_parity_section_is_a_finding(self):
        write(self.root, "qa/guidelines.md", GUIDELINES.split("## Parity")[0])
        result = self.plan()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertIn("qa/guidelines.md: no '## Parity' section", result.stdout)

    def test_exit_0_without_findings(self):
        self.assertEqual(0, self.plan().returncode)  # missing, stale, orphan, and uncovered are not findings
        write_manifest(self.root, [self.good_entry()],
                       notCompared=[{"screen": f"{LEGACY_DESCRIPTION}#Help", "reason": "r", "by": "a@b.c",
                                     "at": "2026-12-06"}])
        result = self.plan()
        self.assertEqual((0, "nothing to do\n"), (result.returncode, result.stdout))

    def test_a_duplicate_entry_id_is_a_finding(self):
        good = self.good_entry()
        put_input(self.root, "F1.json", "{}", fresh=True)
        write_manifest(self.root, [good, dict(good)])
        write_manifest(self.root, [entry("C01", input="F1.json"), entry("F#2", input="F1.json")], fresh=True)
        findings = "\n".join(self.payload()["findings"])
        self.assertIn("qa/parity/auth/cases.json: C01: duplicate entry id", findings)
        self.assertIn("qa/parity/auth/fresh/cases.json: C01: duplicate entry id", findings)
        self.assertIn("qa/parity/auth/fresh/cases.json: F#2: an entry id has no '#'", findings)

    def test_an_unusable_manifest_is_a_finding(self):
        write(self.root, "qa/parity/auth/cases.json", '{"cases": 3}')
        write(self.root, "qa/parity/auth/fresh/cases.json", "not json")
        findings = self.payload()["findings"]
        self.assertEqual(2, len(findings), findings)
        self.assertTrue(all(f.startswith("qa/parity/auth/") for f in findings), findings)


class TestParityUsage(PlanCase):
    def test_a_legacy_layout_has_no_uncovered_screens(self):
        write(self.root, ".agent-workflow/config.yaml", "schema_version: '2.6'\nartifacts:\n  layout: legacy\n")
        self.assertEqual([], self.payload()["uncovered"])

    def test_a_tc_id_is_not_a_capability(self):
        result = qa(self.root, self.bin, "plan", "TC-AUTH-001", group="parity")
        self.assertEqual(2, result.returncode)
        self.assertIn("a TC-ID, not a capability", result.stderr)

    def test_a_capability_without_a_spec_exits_2(self):
        result = qa(self.root, self.bin, "plan", "billing", group="parity")
        self.assertEqual(2, result.returncode)
        self.assertIn("billing", result.stderr)


if __name__ == "__main__":
    unittest.main()
