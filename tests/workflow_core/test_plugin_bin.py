"""The plugin's bin/ runs the CLI with whichever Python is on PATH, and the gin hooks skip without it."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = {"gin": ROOT / "plugins/gin-workflow/src", "gin-qa": ROOT / "plugins/gin-qa/src"}
SH = shutil.which("sh")


@unittest.skipIf(os.name == "nt" or SH is None, "POSIX sh wrapper")
class PluginBinTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = self.tmp / "path"
        self.path.mkdir()
        for tool in ("dirname",):
            os.symlink(shutil.which(tool), self.path / tool)

    def run_bin(self, cli, python_name):
        os.symlink(sys.executable, self.path / python_name)
        copy = self.tmp / cli
        shutil.copytree(PLUGINS[cli], copy, ignore=shutil.ignore_patterns("__pycache__"))
        return subprocess.run([SH, str(copy / "bin" / cli), "--version"], capture_output=True, text=True,
                              env={"PATH": str(self.path), "HOME": str(self.tmp)})

    def test_gin_runs_with_only_python_on_path(self):
        from workflow_core.cli import CLI_VERSION
        done = self.run_bin("gin", "python")
        self.assertEqual((0, f"gin {CLI_VERSION}"), (done.returncode, done.stdout.strip()), done.stderr)

    def test_gin_qa_runs_with_python3(self):
        done = self.run_bin("gin-qa", "python3")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertTrue(done.stdout.startswith("gin-qa "), done.stdout)

    def test_no_python_says_so(self):
        copy = self.tmp / "gin"
        shutil.copytree(PLUGINS["gin"], copy, ignore=shutil.ignore_patterns("__pycache__"))
        done = subprocess.run([SH, str(copy / "bin/gin"), "--version"], capture_output=True, text=True,
                              env={"PATH": str(self.path)})
        self.assertEqual(127, done.returncode)
        self.assertIn("Python 3.11 or later not found", done.stderr)


class PluginBinModesTest(unittest.TestCase):
    def test_bin_files_are_executable_in_the_index(self):
        listed = subprocess.run(["git", "ls-files", "-s", "plugins/gin-workflow/src/bin", "plugins/gin-qa/src/bin"],
                                cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
        modes = {line.split("\t")[1]: line.split()[0] for line in listed}
        self.assertEqual("100755", modes["plugins/gin-workflow/src/bin/gin"])
        self.assertEqual("100755", modes["plugins/gin-qa/src/bin/gin-qa"])
        self.assertEqual("100755", modes["plugins/gin-workflow/src/bin/gin.cmd"])
        self.assertEqual("100755", modes["plugins/gin-qa/src/bin/gin-qa.cmd"])


@unittest.skipIf(os.name == "nt", "runs the hook commands through bash")
class GinHooksTest(unittest.TestCase):
    def commands(self):
        hooks = json.loads((PLUGINS["gin"] / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
        version, card = hooks["SessionStart"]
        self.assertNotIn("matcher", version)
        self.assertEqual("startup|resume|clear|compact", card["matcher"])
        return {"version --hook": version["hooks"][0], "prime --hook": card["hooks"][0],
                "prime --pre-compact": hooks["PreCompact"][0]["hooks"][0]}

    def test_each_gin_hook_calls_the_plugin_bin_and_skips_without_it(self):
        base = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT")}
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "bin").mkdir()
            (Path(root) / "bin/gin").write_text('#!/bin/sh\necho "ran $*"\n', encoding="utf-8")
            for args, hook in self.commands().items():
                with self.subTest(hook=args):
                    self.assertIn('"${CLAUDE_PLUGIN_ROOT}/bin/gin"', hook["command"])
                    missing = subprocess.run(["bash", "-c", hook["command"]], capture_output=True, text=True, env=base)
                    self.assertEqual((0, ""), (missing.returncode, missing.stdout + missing.stderr))
                    ran = subprocess.run(["bash", "-c", hook["command"]], capture_output=True, text=True,
                                         env={**base, "CLAUDE_PLUGIN_ROOT": root})
                    self.assertEqual((0, f"ran {args}\n"), (ran.returncode, ran.stdout), ran.stderr)
