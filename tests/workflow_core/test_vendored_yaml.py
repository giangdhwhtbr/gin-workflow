"""The CLI loads YAML with the vendored PyYAML when the system has none."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins/gin-workflow/src/scripts"
SOURCES = [*sorted((ROOT / "tests/fixtures").rglob("*.yaml")), *sorted((ROOT / "tests/fixtures").rglob("*.yml")),
           *sorted((ROOT / "plugins/gin-workflow/src/examples").rglob("*.yaml")),
           *sorted((ROOT / ".agent-workflow").glob("*.yaml"))]
BLOCKED = (
    "import json, sys\n"
    "sys.modules['yaml'] = None\n"
    f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
    "from workflow_core.configuration import require_yaml\n"
    "yaml = require_yaml()\n"
    "out = {'module': yaml.__name__, 'docs': {}}\n"
    "for path in sys.argv[1:]:\n"
    "    with open(path, encoding='utf-8') as handle:\n"
    "        out['docs'][path] = list(yaml.safe_load_all(handle))\n"
    "print(json.dumps(out, default=str, sort_keys=True))\n"
)


class VendoredYamlTest(unittest.TestCase):
    def test_vendored_module_loads_every_config_like_the_system_one(self):
        self.assertTrue(SOURCES)
        done = subprocess.run([sys.executable, "-I", "-c", BLOCKED, *map(str, SOURCES)],
                              capture_output=True, text=True, check=False)
        self.assertEqual(0, done.returncode, done.stderr)
        out = json.loads(done.stdout)
        self.assertEqual("_vendor.yaml", out["module"])
        for path in SOURCES:
            with self.subTest(path=path.relative_to(ROOT).as_posix()), open(path, encoding="utf-8") as handle:
                expected = json.loads(json.dumps(list(yaml.safe_load_all(handle)), default=str, sort_keys=True))
                self.assertEqual(expected, out["docs"][str(path)])

    def test_vendored_release_is_pinned_and_licensed(self):
        vendor = SCRIPTS / "_vendor"
        self.assertIn("6.0.3", (vendor / "README.md").read_text(encoding="utf-8"))
        self.assertTrue((vendor / "yaml/LICENSE").is_file())
        self.assertIn("__version__ = '6.0.3'", (vendor / "yaml/__init__.py").read_text(encoding="utf-8"))

    def test_no_pip_install_message_for_yaml(self):
        text = (SCRIPTS / "workflow_core/configuration.py").read_text(encoding="utf-8")
        self.assertNotIn("PyYAML", text)
