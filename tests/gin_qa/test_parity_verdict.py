"""`gin-qa parity verdict`: the six checks and the verdict computed from run evidence (REQ-PARITY-R7)."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts"))

from parity_fixtures import (CAP, DESCRIPTION, GUIDELINES, LEGACY_DESCRIPTION, entry, fake, fake_skip,  # noqa: E402
                             make_parity_repo, parity_case, put_input, put_legacy, write, write_manifest)
from qa_fixtures import qa  # noqa: E402
from gin_qa import parity  # noqa: E402

MANIFEST = "qa/parity/auth/cases.json"
FRESH_MANIFEST = "qa/parity/auth/fresh/cases.json"
HELP = f"{LEGACY_DESCRIPTION}#Help"
CASE_1 = "qa/cases/auth/TC-AUTH-001-x.parity.md"
CASE_2 = "qa/cases/auth/TC-AUTH-002-x.parity.md"


def fresh_entries(count: int, root: Path) -> None:
    """`count` fresh inputs whose bytes differ from every manifest input, and their fresh manifest."""
    shutil.rmtree(root / "qa/parity/auth/fresh", ignore_errors=True)
    for number in range(1, count + 1):
        put_input(root, f"F{number:02}.json", json.dumps({"fresh": number}) + "\n", fresh=True)
    write_manifest(root, [entry(f"F{number:02}") for number in range(1, count + 1)], fresh=True)


def run(root: Path, bin_dir: Path, *args: str, expect: int | None = None):
    result = qa(root, bin_dir, "run", CAP, *args, group="parity")
    if expect is not None and result.returncode != expect:
        raise AssertionError(f"parity run {args}: exit {result.returncode}\n{result.stderr}")
    return result


def build(root: Path, bin_dir: Path) -> None:
    """Two parity cases (one per screen), a full run, a canary run that breaks C01, and a fresh run of 10 inputs."""
    pins = [parity_case(root, bin_dir, "TC-AUTH-001", "Sign in"), parity_case(root, bin_dir, "TC-AUTH-002", "Help")]
    for name in ("C01", "C02"):
        put_input(root, f"{name}.json", json.dumps({"id": name}) + "\n")
    write_manifest(root, [entry("C01", pins[0]), entry("C02", pins[1])])
    fresh_entries(10, root)
    run(root, bin_dir, expect=0)
    fake(root, "new", "C01.json", '{"broken": true}\n')
    run(root, bin_dir, "--canary", str(write(root, "break.patch", "--- a\n+++ b\n")), expect=1)
    (root / ".fake/new/C01.json").unlink()
    run(root, bin_dir, "--fresh", expect=0)


class VerdictCase(unittest.TestCase):
    template: Path
    bin: Path

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.template, cls.bin = make_parity_repo(Path(cls.tmp.name) / "template")
        build(cls.template, cls.bin)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.copy = tempfile.TemporaryDirectory()
        self.root = Path(self.copy.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)

    def tearDown(self):
        self.copy.cleanup()

    def verdict(self, *args: str, expect: int | None = None) -> dict:
        result = qa(self.root, self.bin, "verdict", CAP, "--format", "json", *args, group="parity")
        if expect is not None:
            self.assertEqual(expect, result.returncode, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def row(self, check: str, payload: dict | None = None) -> dict:
        return next(row for row in (payload or self.verdict())["checks"] if row["check"] == check)

    def state(self, check: str) -> str:
        return self.row(check)["state"]

    def drop_runs(self, kind: str) -> None:
        for folder in (self.root / "qa/parity/auth/runs").glob(f"*-{kind}*"):
            shutil.rmtree(folder)

    def latest(self, kind: str) -> Path:
        return sorted((self.root / "qa/parity/auth/runs").glob(f"*-{kind}*"))[-1]

    def edit(self, path: str, change) -> None:
        data = json.loads((self.root / path).read_text(encoding="utf-8"))
        change(data)
        (self.root / path).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def accept(self, target: str, reason: str = "by design") -> None:
        result = qa(self.root, self.bin, "accept", CAP, target, "--reason", reason, group="parity")
        self.assertEqual(0, result.returncode, result.stderr)


class TestChecks(VerdictCase):
    def test_ran_passes_after_a_full_run(self):
        row = self.row("Ran")
        self.assertEqual("pass", row["state"])
        self.assertIn("2 entries compared in qa/parity/auth/runs/", row["reason"])

    def test_ran_fails_without_a_full_run(self):
        self.drop_runs("full")
        row = self.row("Ran")
        self.assertEqual(("fail", "no full run"), (row["state"], row["reason"]))
        self.assertEqual("fail", self.state("Same behaviour"))

    def test_ran_fails_when_an_output_is_missing(self):
        fake_skip(self.root, "new", "C02.json")
        run(self.root, self.bin, expect=1)
        row = self.row("Ran")
        self.assertEqual("fail", row["state"])
        self.assertIn("C02", row["reason"])

    def test_same_behaviour_passes_when_nothing_differs(self):
        self.assertEqual("pass", self.state("Same behaviour"))

    def test_same_behaviour_passes_when_each_difference_is_accepted(self):
        fake(self.root, "new", "C01.json", '{"different": true}\n')
        run(self.root, self.bin, expect=1)
        self.assertEqual("fail", self.state("Same behaviour"))
        self.accept("C01")
        self.assertEqual("pass", self.state("Same behaviour"))

    def test_same_behaviour_fails_on_an_unaccepted_difference(self):
        fake(self.root, "new", "C01.json", '{"different": true}\n')
        run(self.root, self.bin, expect=1)
        row = self.row("Same behaviour")
        self.assertEqual("fail", row["state"])
        self.assertIn("C01", row["reason"])
        self.assertNotIn("C02", row["reason"])

    def test_screens_covered_passes_when_every_screen_has_a_current_case(self):
        self.assertEqual("pass", self.state("Screens covered"))

    def test_a_screen_without_a_case_is_a_gap_and_is_named(self):
        (self.root / CASE_2).unlink()
        row = self.row("Screens covered")
        self.assertEqual("gap", row["state"])
        self.assertIn(f"{HELP}: no current case", row["reason"])
        self.assertNotIn("#Sign in", row["reason"])

    def test_a_not_compared_screen_is_a_gap_with_its_reason(self):
        (self.root / CASE_2).unlink()
        self.accept(HELP, "static help page")
        row = self.row("Screens covered")
        self.assertEqual("gap", row["state"])
        self.assertIn(f"{HELP}: not compared: static help page", row["reason"])

    def test_a_malformed_pin_leaves_its_screen_uncovered(self):
        self.edit(MANIFEST, lambda data: data["cases"].append(
            {**data["cases"][0], "id": "C03", "case": "TC-AUTH-001@nothex"}))
        row = self.row("Screens covered")
        self.assertEqual("gap", row["state"])
        self.assertIn(f"{LEGACY_DESCRIPTION}#Sign in", row["reason"])

    def test_a_stale_entry_leaves_its_screen_uncovered(self):
        path = self.root / CASE_1
        path.write_text(path.read_text(encoding="utf-8").replace("Open /login", "Open /signin"), encoding="utf-8")
        row = self.row("Screens covered")
        self.assertEqual("gap", row["state"])
        self.assertIn(f"{LEGACY_DESCRIPTION}#Sign in", row["reason"])
        self.assertNotIn("#Help", row["reason"])

    def test_screens_covered_is_a_gap_without_a_confirmed_legacy_folder(self):
        (self.root / LEGACY_DESCRIPTION).unlink()
        row = self.row("Screens covered")
        self.assertEqual(("gap", "no confirmed legacy folder"), (row["state"], row["reason"]))

    def test_fresh_passes_with_10_counted_inputs(self):
        self.assertEqual("pass", self.state("Fresh inputs"))

    def test_fresh_with_9_counted_inputs_is_a_gap(self):
        fresh_entries(9, self.root)
        run(self.root, self.bin, "--fresh", expect=0)
        row = self.row("Fresh inputs")
        self.assertEqual("gap", row["state"])
        self.assertIn("9", row["reason"])

    def test_a_fresh_input_whose_legacy_output_equals_an_entry_is_not_counted(self):
        put_input(self.root, "F10.json", json.dumps({"id": "C01"}) + "\n", fresh=True)  # C01's bytes
        run(self.root, self.bin, "--fresh", expect=0)
        row = self.row("Fresh inputs")
        self.assertEqual("gap", row["state"])
        self.assertIn("9", row["reason"])

    def test_fresh_without_a_legacy_command_is_a_gap_that_says_so(self):
        write(self.root, "qa/guidelines.md", GUIDELINES)
        row = self.row("Fresh inputs")
        self.assertEqual(("gap", "the legacy system cannot run here (no Legacy: command)"),
                         (row["state"], row["reason"]))

    def test_fresh_without_a_fresh_run_is_a_gap(self):
        self.drop_runs("fresh")
        self.assertEqual("gap", self.state("Fresh inputs"))

    def test_fresh_fails_on_an_unaccepted_difference(self):
        fake(self.root, "legacy", "F01.json", '{"other": true}\n')
        run(self.root, self.bin, "--fresh", expect=1)
        row = self.row("Fresh inputs")
        self.assertEqual("fail", row["state"])
        self.assertIn("F01", row["reason"])
        self.accept("F01")
        self.assertNotEqual("fail", self.state("Fresh inputs"))

    def test_canary_passes_when_an_entry_turned_from_same_to_differs(self):
        self.assertEqual("pass", self.state("Canary"))

    def test_canary_without_a_run_is_a_gap(self):
        self.drop_runs("canary")
        self.assertEqual("gap", self.state("Canary"))

    def test_canary_fails_when_no_entry_changed(self):
        run(self.root, self.bin, "--canary", str(self.root / "break.patch"), expect=0)
        row = self.row("Canary")
        self.assertEqual(("fail", "the canary run changed no entry"), (row["state"], row["reason"]))

    def test_self_check_passes_in_the_runs_used(self):
        self.assertEqual("pass", self.state("Comparison self-check"))

    def test_self_check_fails_when_a_run_did_not_detect_its_change(self):
        canary = self.latest("canary")
        self.edit(f"{canary.relative_to(self.root)}/EQUIVALENCE.json",
                  lambda data: data["selfCheck"].update(passed=False, detail="nothing was detected"))
        row = self.row("Comparison self-check")
        self.assertEqual("fail", row["state"])
        self.assertIn(canary.name, row["reason"])
        self.assertIn("nothing was detected", row["reason"])


class TestVerdict(VerdictCase):
    def test_proven_when_every_check_passes(self):
        payload = self.verdict(expect=0)
        self.assertEqual("proven", payload["verdict"])
        self.assertEqual(["pass"] * 6, [row["state"] for row in payload["checks"]])

    def test_partly_proven_with_a_gap_and_no_failure(self):
        self.drop_runs("canary")
        payload = self.verdict(expect=0)
        self.assertEqual("partly proven", payload["verdict"])

    def test_not_proven_when_a_check_fails_and_exits_1(self):
        self.drop_runs("full")
        self.assertEqual("not proven", self.verdict(expect=1)["verdict"])

    def test_recorded_mode_with_all_else_passing_is_partly_proven(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, bin_dir = make_parity_repo(Path(tmp), legacy=False)
            pins = [parity_case(root, bin_dir, "TC-AUTH-001", "Sign in"), parity_case(root, bin_dir, "TC-AUTH-002", "Help")]
            for name in ("C01", "C02"):
                put_input(root, f"{name}.json", json.dumps({"id": name}) + "\n")
                put_legacy(root, f"{name}.json", json.dumps({"id": name}) + "\n")
            write_manifest(root, [entry("C01", pins[0], legacy="C01.json"), entry("C02", pins[1], legacy="C02.json")])
            run(root, bin_dir, expect=0)
            fake(root, "new", "C01.json", '{"broken": true}\n')
            run(root, bin_dir, "--canary", str(write(root, "break.patch", "--- a\n+++ b\n")), expect=1)
            result = qa(root, bin_dir, "verdict", CAP, "--format", "json", group="parity")
            self.assertEqual(0, result.returncode, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual("partly proven", payload["verdict"])
            self.assertEqual(["pass", "pass", "pass", "gap", "pass", "pass"], [row["state"] for row in payload["checks"]])
            self.assertIn("the legacy system cannot run here", self.row("Fresh inputs", payload)["reason"])

    def test_json_lists_checks_masks_accepted_not_compared_runs_and_what_it_does_not_prove(self):
        self.edit(MANIFEST, lambda data: data.update(tolerance={"rel": 1e-9, "abs": 0, "why": "digits"}))
        self.edit(MANIFEST, lambda data: data["cases"][0].update(mask=[{"regex": "\\d+", "why": "ids"}]))
        self.edit(MANIFEST, lambda data: data["cases"][1].update(
            mask=[{"bytes": "0-1", "why": "header"}], tolerance={"rel": 0.001, "why": "last digit"}))
        self.accept("C01", "legacy rounds down")
        self.accept(HELP, "static help page")
        payload = self.verdict(expect=0)
        self.assertEqual({"capability", "verdict", "checks", "masks", "tolerances", "accepted", "not_compared", "runs",
                          "does_not_prove"}, set(payload))
        self.assertEqual(("auth", list(parity.CHECKS)), (payload["capability"], [row["check"] for row in payload["checks"]]))
        self.assertEqual([{"entry": "C01", "mask": "regex \\d+", "why": "ids"},
                          {"entry": "C02", "mask": "bytes 0-1", "why": "header"}], payload["masks"])
        self.assertEqual([{"entry": "", "rel": 1e-9, "abs": 0, "why": "digits"},
                          {"entry": "C02", "rel": 0.001, "abs": None, "why": "last digit"}], payload["tolerances"])
        [accepted] = payload["accepted"]
        self.assertEqual(("C01", "legacy rounds down", "t@example.com"),
                         (accepted["entry"], accepted["reason"], accepted["by"]))
        self.assertRegex(accepted["at"], r"^\d{4}-\d{2}-\d{2}$")
        [skipped] = payload["not_compared"]
        self.assertEqual((HELP, "static help page"), (skipped["screen"], skipped["reason"]))
        self.assertEqual(["full", "canary", "fresh"], [row["kind"] for row in payload["runs"]])
        for used in payload["runs"]:
            self.assertEqual({"kind", "run", "mode", "started", "commit"}, set(used))
            self.assertEqual("live", used["mode"])
        self.assertEqual(list(parity.DOES_NOT_PROVE), payload["does_not_prove"])
        self.assertEqual(4, len(payload["does_not_prove"]))

    def test_an_accepted_entry_is_still_listed_as_a_difference(self):
        fake(self.root, "new", "C01.json", '{"different": true}\n')
        run(self.root, self.bin, expect=1)
        self.accept("C01", "legacy rounds down by design")
        payload = self.verdict()
        self.assertEqual("pass", self.row("Same behaviour", payload)["state"])
        self.assertIn("C01", self.row("Same behaviour", payload)["reason"])
        self.assertEqual(["C01"], [row["entry"] for row in payload["accepted"]])
        self.assertEqual("legacy rounds down by design", payload["accepted"][0]["reason"])

    def test_source_narrows_the_screens_and_an_unknown_source_exits_2(self):
        second = "docs/specs/auth/assets/2026-11-01/description.md"
        write(self.root, second, DESCRIPTION.replace("2026-10-02", "2026-11-02").replace("### Sign in", "### Billing")
              .replace("### Help", "### Receipts"))
        everything = self.verdict()
        first_only = self.verdict("--source", LEGACY_DESCRIPTION, expect=0)
        second_only = self.verdict("--source", second)
        self.assertEqual("gap", self.row("Screens covered", everything)["state"])
        self.assertIn(f"{second}#Billing", self.row("Screens covered", everything)["reason"])
        self.assertEqual("pass", self.row("Screens covered", first_only)["state"])
        self.assertNotIn("Billing", self.row("Screens covered", first_only)["reason"])
        reason = self.row("Screens covered", second_only)["reason"]
        self.assertEqual("gap", self.row("Screens covered", second_only)["state"])
        self.assertIn("#Billing", reason)
        self.assertNotIn("#Sign in", reason)
        others = [[row for row in payload["checks"] if row["check"] != "Screens covered"]
                  for payload in (everything, first_only, second_only)]
        self.assertEqual(others[0], others[1])
        self.assertEqual(others[0], others[2])
        result = qa(self.root, self.bin, "verdict", CAP, "--source", "docs/specs/auth/assets/x/description.md",
                    group="parity")
        self.assertEqual(2, result.returncode)
        self.assertIn("docs/specs/auth/assets/x/description.md", result.stderr)

    def test_verdict_twice_gives_the_same_result_and_writes_no_file(self):
        def tree() -> dict[str, bytes]:
            return {path.relative_to(self.root).as_posix(): path.read_bytes()
                    for path in self.root.rglob("*") if path.is_file() and ".git/" not in path.as_posix()}

        before = tree()
        first, second = self.verdict(), self.verdict()
        self.assertEqual(first, second)
        self.assertEqual(before, tree())

    def test_text_prints_the_verdict_one_line_per_check_and_what_it_does_not_prove(self):
        result = qa(self.root, self.bin, "verdict", CAP, group="parity")
        lines = result.stdout.splitlines()
        self.assertEqual("auth: proven", lines[0])
        self.assertTrue(lines[1].startswith("pass Ran: "), lines[1])
        self.assertEqual([f"does not prove: {item}" for item in parity.DOES_NOT_PROVE],
                         [line for line in lines if line.startswith("does not prove: ")])

    def test_a_declaration_error_exits_2(self):
        write(self.root, "qa/guidelines.md", "# G\n\n## Parity\n- Legacy: `x {inputs} {out}`\n")
        result = qa(self.root, self.bin, "verdict", CAP, group="parity")
        self.assertEqual(2, result.returncode)
        self.assertIn("needs a '- New:' line", result.stderr)

    def test_no_parity_section_exits_2_with_the_fixed_message(self):
        write(self.root, "qa/guidelines.md", "# G\n\n## Types\n\n- `parity`: x\n")
        result = qa(self.root, self.bin, "verdict", CAP, group="parity")
        self.assertEqual(2, result.returncode)
        self.assertEqual("gin-qa error: qa/guidelines.md: no '## Parity' section; "
                         "write it with /gin-qa:parity <capability>\n", result.stderr)


if __name__ == "__main__":
    unittest.main()
