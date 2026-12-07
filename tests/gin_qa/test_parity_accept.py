"""`gin-qa parity accept` (REQ-PARITY-R6)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts"))

from parity_fixtures import CAP, LEGACY_DESCRIPTION, entry, make_parity_repo, seed  # noqa: E402
from qa_fixtures import qa  # noqa: E402

MANIFEST = Path("qa/parity/auth/cases.json")
FRESH = Path("qa/parity/auth/fresh/cases.json")


class TestAccept(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root, self.bin = make_parity_repo(Path(self.tmp.name))
        seed(self.root, self.bin, "C01", "C07", legacy=False, tolerance={"rel": 1e-9, "why": "digits"})

    def tearDown(self):
        self.tmp.cleanup()

    def accept(self, *args: str, reason: str | None = "legacy rounds down by design", env: dict | None = None):
        extra = ["--reason", reason] if reason is not None else []
        with mock.patch.dict(os.environ, env or {}):
            return qa(self.root, self.bin, "accept", CAP, *args, *extra, group="parity")

    def read(self, path: Path = MANIFEST) -> dict:
        return json.loads((self.root / path).read_text(encoding="utf-8"))

    def test_accept_an_entry_stores_reason_email_and_date(self):
        result = self.accept("C07", "--format", "json")
        self.assertEqual(0, result.returncode, result.stderr)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        row = next(row for row in self.read()["cases"] if row["id"] == "C07")
        self.assertEqual(("legacy rounds down by design", "t@example.com", today),
                         (row["approvedDifference"], row["approvedBy"], row["approvedAt"]))
        self.assertEqual({"capability": "auth", "target": "C07", "kind": "entry", "by": "t@example.com", "at": today,
                          "reason": "legacy rounds down by design", "file": MANIFEST.as_posix()},
                         json.loads(result.stdout))
        self.assertNotIn("approvedDifference", next(r for r in self.read()["cases"] if r["id"] == "C01"))

    def test_accept_a_fresh_entry_writes_the_fresh_manifest(self):
        (self.root / FRESH).parent.mkdir(parents=True)
        (self.root / FRESH).write_text(json.dumps({"system": "auth", "cases": [entry("F01")]}), encoding="utf-8")
        before = (self.root / MANIFEST).read_bytes()
        self.assertEqual(0, self.accept("F01").returncode)
        self.assertEqual("t@example.com", self.read(FRESH)["cases"][0]["approvedBy"])
        self.assertEqual(before, (self.root / MANIFEST).read_bytes())

    def test_accept_a_screen_adds_a_not_compared_row(self):
        target = f"{LEGACY_DESCRIPTION}#Help"
        self.assertEqual(0, self.accept(target).returncode)
        self.assertEqual(0, self.accept(target, reason="still static").returncode)
        rows = self.read()["notCompared"]
        self.assertEqual([(target, "still static", "t@example.com")], [(r["screen"], r["reason"], r["by"]) for r in rows])
        self.assertRegex(rows[0]["at"], r"^\d{4}-\d{2}-\d{2}$")
        (self.root / MANIFEST).unlink()
        self.assertEqual(0, self.accept(target).returncode)
        self.assertEqual(("auth", []), (self.read()["system"], self.read()["cases"]))

    def test_accept_keeps_the_other_keys_and_their_order(self):
        self.assertEqual(0, self.accept("C01").returncode)
        data = self.read()
        self.assertEqual(["system", "tolerance", "cases"], list(data))
        self.assertEqual(["id", "case", "input", "approvedDifference", "approvedBy", "approvedAt"],
                         list(data["cases"][0]))
        self.assertEqual({"rel": 1e-9, "why": "digits"}, data["tolerance"])
        self.assertTrue((self.root / MANIFEST).read_text(encoding="utf-8").endswith("}\n"))

    def test_an_empty_reason_exits_2_and_writes_nothing(self):
        before = (self.root / MANIFEST).read_bytes()
        for reason in ("", "  ", "two\nlines"):
            self.assertEqual(2, self.accept("C07", reason=reason).returncode)
        self.assertEqual(2, self.accept("C07", reason=None).returncode)
        self.assertEqual(before, (self.root / MANIFEST).read_bytes())

    def test_without_user_email_exits_2_and_writes_nothing(self):
        subprocess.run(["git", "config", "--local", "--unset", "user.email"], cwd=self.root, check=True)
        before = (self.root / MANIFEST).read_bytes()
        result = self.accept("C07", env={"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "HOME": self.tmp.name})
        self.assertEqual(2, result.returncode)
        self.assertIn("user.email", result.stderr)
        self.assertEqual(before, (self.root / MANIFEST).read_bytes())

    def test_an_unknown_entry_or_screen_exits_2_and_writes_nothing(self):
        before = (self.root / MANIFEST).read_bytes()
        self.assertEqual(2, self.accept("C99").returncode)
        self.assertEqual(2, self.accept(f"{LEGACY_DESCRIPTION}#Nope").returncode)
        self.assertEqual(2, self.accept("docs/other.md#Help").returncode)
        self.assertEqual(before, (self.root / MANIFEST).read_bytes())


if __name__ == "__main__":
    unittest.main()
