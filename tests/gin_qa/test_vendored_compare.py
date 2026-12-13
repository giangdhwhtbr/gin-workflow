"""The copied `compare.py` of the code-modernization plugin: pinned bytes, license, and notice."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts"))

from gin_qa.vendor import compare  # noqa: E402

VENDOR = Path(__file__).resolve().parents[2] / "plugins/gin-qa/src/scripts/gin_qa/vendor"
COMPARE_SHA256 = "42da2625792868cc2f22df05bd6d26f05c7f6144159556ea41f5e2f41f1584fb"
LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestVendoredCompare(unittest.TestCase):
    def test_compare_py_is_the_pinned_copy(self):
        self.assertEqual(COMPARE_SHA256, sha256(VENDOR / "compare.py"))

    def test_license_and_notice_sit_beside_it(self):
        self.assertEqual(LICENSE_SHA256, sha256(VENDOR / "LICENSE"))
        notice = (VENDOR / "NOTICE").read_text(encoding="utf-8")
        for needle in ("code-modernization", "1.2.0", COMPARE_SHA256):
            self.assertIn(needle, notice)

    def test_compare_refuses_a_relative_tolerance_above_one_percent(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "legacy.txt").write_text("1.00\n")
            (folder / "new.txt").write_text("1.02\n")
            (folder / "cases.json").write_text(json.dumps({"system": "x", "cases": [
                {"id": "C01", "legacy": "legacy.txt", "new": "new.txt",
                 "tolerance": {"rel": 0.05, "why": "too wide"}}]}))
            self.assertEqual(2, compare.main([str(folder / "cases.json"), "--quiet"]))


if __name__ == "__main__":
    unittest.main()
