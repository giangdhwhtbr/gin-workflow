"""`gin-qa parity run`: full, canary, and fresh runs (REQ-PARITY-R5)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts"))

from parity_fixtures import (CAP, GUIDELINES, LEGACY_LINES, entry, equivalence_of, fake,  # noqa: E402
                             fake_exit, fake_skip, make_parity_repo, parity_case, put_input, python_stub,
                             result_of, run_json, seed, write, write_manifest)
from qa_fixtures import qa, qa_in_process  # noqa: E402
from gin_qa import parity  # noqa: E402


class RunCase(unittest.TestCase):
    legacy = True

    def setUp(self):
        # On Windows a killed command can hold the folder open for a moment after the run returns.
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=os.name == "nt")
        self.root, self.bin = make_parity_repo(Path(self.tmp.name), legacy=self.legacy)

    def tearDown(self):
        self.tmp.cleanup()

    def run_parity(self, *args: str, expect: int | None = 0, inprocess: bool = False) -> dict:
        call = qa_in_process if inprocess else qa
        extra = {"through_files": True} if inprocess else {}
        result = call(self.root, self.bin, "run", CAP, *args, "--format", "json", group="parity", **extra)
        if expect is not None:
            self.assertEqual(expect, result.returncode, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def plain(self, *args: str):
        return qa(self.root, self.bin, "run", CAP, *args, group="parity")

    def no_run_folder(self):
        self.assertFalse((self.root / "qa/parity/auth/runs").exists())


class TestFullRun(RunCase):
    def test_live_run_writes_both_sides_the_comparison_and_run_json(self):
        seed(self.root, self.bin, "C01", "C02", legacy=False)
        payload = self.run_parity()
        run = self.root / payload["run"]
        self.assertEqual(["C01.json", "C02.json"], sorted(p.name for p in (run / "legacy").iterdir()))
        self.assertEqual(["C01.json", "C02.json"], sorted(p.name for p in (run / "new").iterdir()))
        self.assertTrue((run / "EQUIVALENCE.json").is_file())
        record = run_json(self.root, payload)
        self.assertEqual(("auth", "full", "live", ["C01", "C02"], 0), (
            record["parity"], record["kind"], record["mode"], record["entries"], record["compare_exit"]))
        self.assertEqual({"new": 0, "legacy": 0}, record["exits"])
        self.assertRegex(record["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(["echo-system", "new", str(run / "inputs"), str(run / "new")], record["commands"]["new"])
        self.assertEqual(["echo-system", "legacy", str(run / "inputs"), str(run / "legacy")],
                         record["commands"]["legacy"])
        self.assertEqual(("full", "live", 0), (payload["kind"], payload["mode"], payload["exit"]))
        self.assertEqual(["same", "same"], [row["verdict"] for row in payload["entries"]])
        self.assertEqual([{"tc": "TC-AUTH-001", "result": "passed"}], payload["recorded"])
        text = self.plain().stdout.splitlines()
        self.assertEqual(["C01 same", "C02 same", "TC-AUTH-001 passed"], text[:3])
        self.assertRegex(text[3], r"^run: qa/parity/auth/runs/.*-full(-2)?$")

    def test_each_case_reads_passed_failed_or_blocked(self):
        rows = []
        for n, screen in ((1, "Sign in"), (2, "Help"), (3, "Help")):
            pin = parity_case(self.root, self.bin, f"TC-AUTH-00{n}", screen)
            put_input(self.root, f"C0{n}.json", "{}\n")
            rows.append(entry(f"C0{n}", pin))
        write_manifest(self.root, rows)
        fake(self.root, "legacy", "C02.json", '{"a": 1}\n')
        fake_skip(self.root, "new", "C03.json")
        payload = self.run_parity(expect=1)
        self.assertEqual(["passed", "failed", "blocked"], [result_of(self.root, f"TC-AUTH-00{n}") for n in (1, 2, 3)])
        self.assertEqual({"TC-AUTH-001": "passed", "TC-AUTH-002": "failed", "TC-AUTH-003": "blocked"},
                         {row["tc"]: row["result"] for row in payload["recorded"]})

    def test_a_case_with_one_same_and_one_differing_entry_reads_failed(self):
        seed(self.root, self.bin, "C01", "C02", legacy=False)
        fake(self.root, "legacy", "C02.json", '{"a": 1}\n')
        self.run_parity(expect=1)
        self.assertEqual("failed", result_of(self.root, "TC-AUTH-001"))

    def test_a_masked_field_does_not_differ(self):
        pin = parity_case(self.root, self.bin, "TC-AUTH-001", "Sign in")
        put_input(self.root, "C01.json", "date 2026-12-06\n")
        fake(self.root, "legacy", "C01.json", "date 2026-11-01\n")
        write_manifest(self.root, [entry("C01", pin, mask=[{"regex": r"\d{4}-\d{2}-\d{2}", "why": "run date"}])])
        payload = self.run_parity()
        self.assertEqual(["same"], [row["verdict"] for row in payload["entries"]])
        self.assertEqual(["regex \\d{4}-\\d{2}-\\d{2} (run date)"], equivalence_of(self.root, payload)["cases"][0]["masked"])

    def test_a_float_inside_the_tolerance_is_the_same(self):
        pin = parity_case(self.root, self.bin, "TC-AUTH-001", "Sign in")
        put_input(self.root, "C01.json", "tax=1.0\n")
        fake(self.root, "legacy", "C01.json", "tax=1.00000000001\n")
        write_manifest(self.root, [entry("C01", pin)], tolerance={"rel": 1e-9, "abs": 0, "why": "last digit"})
        payload = self.run_parity()
        self.assertEqual(["same"], [row["verdict"] for row in payload["entries"]])
        self.assertEqual("passed", result_of(self.root, "TC-AUTH-001"))

    def test_a_tolerance_above_one_percent_exits_2_and_records_nothing(self):
        seed(self.root, self.bin, "C01", legacy=False,
             tolerance={"rel": 0.05, "abs": 0, "why": "too loose"})
        result = self.plain()
        self.assertEqual(2, result.returncode)
        self.assertIn("compare.py", result.stderr)
        self.assertEqual("not run", result_of(self.root, "TC-AUTH-001"))
        folder = next((self.root / "qa/parity/auth/runs").iterdir())
        self.assertEqual(2, json.loads((folder / "run.json").read_text(encoding="utf-8"))["compare_exit"])

    def test_a_run_record_names_the_run_folder(self):
        seed(self.root, self.bin, "C01", legacy=False)
        payload = self.run_parity()
        record = json.loads(next((self.root / "qa/runs").glob("*/*.jsonl")).read_text(encoding="utf-8"))
        self.assertEqual(("TC-AUTH-001", "passed", payload["run"], [payload["run"]]),
                         (record["case"], record["result"], record["run"], record["evidence"]))

    def test_a_failing_command_is_recorded_and_blocks_cases_with_no_output(self):
        seed(self.root, self.bin, "C01", legacy=False)
        fake_exit(self.root, "new", 3)
        fake_skip(self.root, "new", "C01.json")
        payload = self.run_parity(expect=1)
        self.assertEqual({"new": 3, "legacy": 0}, run_json(self.root, payload)["exits"])
        self.assertEqual("blocked", result_of(self.root, "TC-AUTH-001"))
        self.assertIn("new: exited 3", payload["findings"])

    def test_a_command_that_times_out_is_recorded(self):
        seed(self.root, self.bin, "C01", legacy=False)
        python_stub(self.bin, "slow-system", "#!/usr/bin/env python3\nimport time\ntime.sleep(30)\n")
        write(self.root, "qa/guidelines.md", (GUIDELINES + LEGACY_LINES).replace("echo-system new", "slow-system"))
        with mock.patch.object(parity, "TIMEOUT_SECONDS", 1):
            payload = self.run_parity(expect=1, inprocess=True)
        record = run_json(self.root, payload)
        self.assertEqual((None, ["new"]), (record["exits"]["new"], record["timed_out"]))
        self.assertEqual("blocked", result_of(self.root, "TC-AUTH-001"))

    @unittest.skipIf(os.name == "nt", "reads the child pid with os.kill")
    def test_a_timed_out_command_leaves_no_child_running(self):
        seed(self.root, self.bin, "C01", legacy=False)
        pid_file = Path(self.root) / "child.pid"
        body = ("#!/usr/bin/env python3\nimport subprocess, sys, time\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
                f"open({str(pid_file)!r}, 'w').write(str(child.pid))\ntime.sleep(30)\n")
        python_stub(self.bin, "slow-system", body)
        write(self.root, "qa/guidelines.md", (GUIDELINES + LEGACY_LINES).replace("echo-system new", "slow-system"))
        with mock.patch.object(parity, "TIMEOUT_SECONDS", 5):
            self.run_parity(expect=1, inprocess=True)
        pid = int(pid_file.read_text())
        for _ in range(50):  # init may need a moment to reap the killed orphan
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        os.kill(pid, 9)
        self.fail("the child of a timed-out command is still running")

    def test_stale_entries_are_not_run(self):
        pin = parity_case(self.root, self.bin, "TC-AUTH-001", "Sign in")
        put_input(self.root, "C01.json", "{}\n")
        put_input(self.root, "C02.json", "{}\n")
        write_manifest(self.root, [entry("C01", pin), entry("C02", "TC-AUTH-001@00000000")])
        record = run_json(self.root, self.run_parity())
        self.assertEqual((["C01"], ["C02"]), (record["entries"], record["stale"]))

    def test_an_accepted_difference_reads_passed_and_exits_0(self):
        pin = parity_case(self.root, self.bin, "TC-AUTH-001", "Sign in")
        put_input(self.root, "C01.json", "{}\n")
        fake(self.root, "legacy", "C01.json", '{"a": 1}\n')
        write_manifest(self.root, [entry("C01", pin, approvedDifference="legacy rounds down by design")])
        payload = self.run_parity(expect=0)
        self.assertEqual(["differs-approved"], [row["verdict"] for row in payload["entries"]])
        self.assertEqual("passed", result_of(self.root, "TC-AUTH-001"))

    def test_usage_and_declaration_errors_exit_2_and_leave_no_run_folder(self):
        seed(self.root, self.bin, "C01", legacy=False)
        self.assertEqual(2, self.plain("--canary", "x.patch", "--fresh").returncode)
        write(self.root, "qa/guidelines.md", "# Guidelines\n\n## Types\n\n- `parity`: x\n")
        result = self.plain()
        self.assertEqual(2, result.returncode)
        self.assertIn("no '## Parity' section; write it with /gin-qa:parity <capability>", result.stderr)
        write(self.root, "qa/guidelines.md", GUIDELINES.replace("echo-system new", "no-such-program"))
        result = self.plain()
        self.assertEqual(2, result.returncode)
        self.assertIn("no-such-program: not found", result.stderr)
        write(self.root, "qa/guidelines.md", GUIDELINES)
        write_manifest(self.root, [entry("C01", "TC-AUTH-001@00000000")])
        result = self.plain()
        self.assertEqual(2, result.returncode)
        self.assertIn("no current entry", result.stderr)
        self.no_run_folder()

    def test_the_run_folder_is_outside_the_evidence_root_and_gitignore_is_untouched(self):
        seed(self.root, self.bin, "C01", legacy=False)
        ignore = self.root / ".gitignore"
        before = ignore.read_bytes() if ignore.exists() else None
        payload = self.run_parity()
        self.assertRegex(payload["run"], r"^qa/parity/auth/runs/\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-full(-2)?$")
        self.assertFalse(payload["run"].startswith("qa/evidence"))
        self.assertEqual(before, ignore.read_bytes() if ignore.exists() else None)


class TestFullRunRecorded(RunCase):
    legacy = False

    def test_recorded_mode_takes_the_legacy_side_from_the_legacy_folder(self):
        seed(self.root, self.bin, "C01")
        payload = self.run_parity()
        record = run_json(self.root, payload)
        self.assertEqual(("recorded", None, None), (record["mode"], record["commands"]["legacy"],
                                                    record["exits"]["legacy"]))
        self.assertEqual("{}\n", (self.root / payload["run"] / "legacy/C01.json").read_text(encoding="utf-8"))
        self.assertEqual("passed", result_of(self.root, "TC-AUTH-001"))


class TestCanaryAndFresh(RunCase):
    def full(self, *names: str) -> dict:
        seed(self.root, self.bin, *names, legacy=False)
        return self.run_parity()

    def patch(self, text: str = "--- a\n+++ b\n") -> str:
        return str(write(self.root, "break.patch", text))

    def test_canary_copies_the_patch_and_compares_against_the_latest_full_run(self):
        base = self.full("C01", "C02")
        fake(self.root, "new", "C01.json", '{"broken": true}\n')
        payload = self.run_parity("--canary", self.patch(), expect=1)
        record = run_json(self.root, payload)
        self.assertEqual(("canary", base["run"], None, ["C01", "C02"]),
                         (record["kind"], record["base"], record["commands"]["legacy"], record["entries"]))
        self.assertEqual("--- a\n+++ b\n", (self.root / payload["run"] / "canary.patch").read_text(encoding="utf-8"))
        self.assertEqual(["differs", "same"], [row["verdict"] for row in payload["entries"]])
        self.assertEqual([], payload["recorded"])

    def test_canary_changes_no_result_line(self):
        self.full("C01")
        before = (next((self.root / "qa/cases").rglob("TC-AUTH-001*"))).read_text(encoding="utf-8")
        fake(self.root, "new", "C01.json", '{"broken": true}\n')
        self.run_parity("--canary", self.patch(), expect=1)
        self.assertEqual(before, next((self.root / "qa/cases").rglob("TC-AUTH-001*")).read_text(encoding="utf-8"))

    def test_an_empty_or_missing_patch_exits_2(self):
        self.full("C01")
        for argument in (self.patch(""), str(self.root / "none.patch")):
            result = self.plain("--canary", argument)
            self.assertEqual(2, result.returncode)
            self.assertIn("non-empty file", result.stderr)
        self.assertEqual(1, len(list((self.root / "qa/parity/auth/runs").iterdir())))

    def test_canary_without_a_full_run_exits_2(self):
        seed(self.root, self.bin, "C01", legacy=False)
        result = self.plain("--canary", self.patch())
        self.assertEqual(2, result.returncode)
        self.assertIn("no full run", result.stderr)
        self.no_run_folder()

    def fresh_inputs(self, data: str = "{}\n"):
        write(self.root, "qa/parity/auth/fresh/cases.json",
              json.dumps({"system": "auth", "cases": [entry("F01", input="F01.json")]}))
        put_input(self.root, "F01.json", data, fresh=True)

    def test_fresh_runs_both_commands_on_the_fresh_inputs(self):
        seed(self.root, self.bin, "C01", legacy=False)
        self.fresh_inputs()
        payload = self.run_parity("--fresh")
        record = run_json(self.root, payload)
        self.assertEqual(("fresh", ["F01"], {"new": 0, "legacy": 0}), (record["kind"], record["entries"],
                                                                        record["exits"]))
        self.assertEqual(["F01.json"], [p.name for p in (self.root / payload["run"] / "legacy").iterdir()])
        self.assertEqual([("F01", "same")], [(row["id"], row["verdict"]) for row in payload["entries"]])

    def test_fresh_changes_no_result_line(self):
        self.full("C01")
        self.fresh_inputs()
        fake(self.root, "legacy", "F01.json", '{"a": 1}\n')
        self.run_parity("--fresh", expect=1)
        self.assertEqual("passed", result_of(self.root, "TC-AUTH-001"))

    def test_fresh_without_a_legacy_command_exits_2_and_names_it(self):
        write(self.root, "qa/guidelines.md", GUIDELINES)
        seed(self.root, self.bin, "C01", legacy=False)
        self.fresh_inputs()
        result = self.plain("--fresh")
        self.assertEqual(2, result.returncode)
        self.assertIn("Legacy:", result.stderr)
        self.no_run_folder()


if __name__ == "__main__":
    unittest.main()
