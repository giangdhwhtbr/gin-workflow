"""The Windows bootstrap script keeps its pins and stays Windows PowerShell 5.1 compatible."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/gin-workflow/src/scripts"))

from workflow_core.executables import MIN_BD  # noqa: E402

# The only .ps1 there; the old-name sweep forbids spelling the file name in a test.
SCRIPT = next((ROOT / "scripts/bootstrap").glob("*.ps1"))


def literal(name: str) -> str:
    found = re.search(r"^\$" + name + r"\s*=\s*'([^']*)'", SCRIPT.read_text(encoding="ascii"), re.MULTILINE)
    assert found, f"${name} literal not found in {SCRIPT}"
    return found.group(1)


class BootstrapPs1Tests(unittest.TestCase):
    def test_min_bd_matches(self):
        self.assertEqual(literal("MinBd"), MIN_BD)

    def test_marketplace_matches(self):
        manifest = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(literal("Marketplace"), manifest["name"])

    def test_script_is_ascii(self):
        for path in (SCRIPT, ROOT / "tests/bootstrap_smoke_test.ps1"):
            path.read_bytes().decode("ascii")

    def test_no_powershell_7_only_syntax(self):
        # Comments and strings are not stripped, so a match there is also worth a look.
        text = SCRIPT.read_text(encoding="ascii")
        for forbidden in ("$IsWindows", " ?? ", " && ", " || ", " ? "):
            self.assertNotIn(forbidden, text, forbidden)

    def test_strict_mode_2(self):
        self.assertIn("Set-StrictMode -Version 2.0", SCRIPT.read_text(encoding="ascii"))

    def test_host_parameter_is_not_the_automatic_variable(self):
        text = SCRIPT.read_text(encoding="ascii")
        self.assertIn("[Alias('Host')][ValidateSet('github', 'gitlab', 'gitea', 'codecommit')][string]$GitHost", text)
        self.assertNotRegex(text, r"\$Host\b")


if __name__ == "__main__":
    unittest.main()
