"""The stable shim lets git hooks run the plugin's gin after an update moves the plugin root."""

from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from workflow_core import cli, stable_shim


class StableShimTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.target = self.tmp / "share/gin/bin/gin"
        patcher = mock.patch.dict(os.environ, {"GIN_STABLE_SHIM": str(self.target)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.root = self.tmp / "plugin it's"
        (self.root / "bin").mkdir(parents=True)
        (self.root / "bin/gin").write_text('#!/bin/sh\necho "plugin gin $*"\n', encoding="utf-8")

    def test_stale_launcher_on_path_is_reported(self):
        home = self.tmp / "home"
        (home / ".local/bin").mkdir(parents=True)
        (home / ".local/bin/gin").write_text("", encoding="utf-8")
        env = {"HOME": str(home), "USERPROFILE": str(home), "PATH": str(home / ".local/bin")}
        with mock.patch.dict(os.environ, env), \
             mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.version_pin.version_of", return_value="3.0.0"):
            self.assertEqual((home / ".local/bin/gin", "3.0.0"), stable_shim.stale_launcher("3.5.4"))
        with mock.patch.dict(os.environ, {**env, "PATH": "/usr/bin"}), \
             mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root):
            self.assertIsNone(stable_shim.stale_launcher("3.5.4"))
        with mock.patch.dict(os.environ, env), mock.patch("workflow_core.stable_shim.plugin_root", return_value=None):
            self.assertIsNone(stable_shim.stale_launcher("3.5.4"))

    def test_write_is_atomic_executable_and_idempotent(self):
        self.assertEqual("written", stable_shim.write(self.root))
        self.assertEqual(stable_shim.content(self.root), self.target.read_text(encoding="utf-8"))
        if os.name != "nt":
            self.assertEqual(0o755, self.target.stat().st_mode & 0o777)
        with mock.patch("workflow_core.stable_shim.atomic_write_many") as write:
            self.assertEqual("unchanged", stable_shim.write(self.root))
            write.assert_not_called()
        self.assertEqual([], [p for p in self.target.parent.iterdir() if p != self.target])

    def test_outside_a_plugin_root_nothing_is_written(self):
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=None):
            self.assertEqual("skipped", stable_shim.write())
        self.assertFalse(self.target.exists())

    @unittest.skipIf(os.name == "nt", "runs the shim through sh")
    def test_shim_runs_the_plugin_gin_and_names_a_missing_root(self):
        stable_shim.write(self.root)
        ran = subprocess.run(["sh", str(self.target), "hooks", "run"], capture_output=True, text=True)
        self.assertEqual((0, "plugin gin hooks run\n"), (ran.returncode, ran.stdout), ran.stderr)
        shutil.rmtree(self.root)
        gone = subprocess.run(["sh", str(self.target)], capture_output=True, text=True)
        self.assertEqual(1, gone.returncode)
        self.assertIn(f"gin: plugin not found at {self.root.as_posix()}; reinstall the gin plugin or run gin hooks install",
                      gone.stderr)

    def test_plugin_root_is_the_src_tree_once_bin_gin_exists(self):
        src = Path(stable_shim.__file__).resolve().parents[2]
        self.assertEqual(src if (src / "bin/gin").is_file() else None, stable_shim.plugin_root())

    def test_other_gin_reports_a_different_version(self):
        other = self.tmp / "other/gin"
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(other)), \
             mock.patch("workflow_core.version_pin.version_of", return_value="3.0.0"):
            self.assertEqual((str(other), "3.0.0"), stable_shim.other_gin("3.5.4"))
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(other)), \
             mock.patch("workflow_core.version_pin.version_of", return_value="3.5.4"):
            self.assertIsNone(stable_shim.other_gin("3.5.4"))
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(self.root / "bin/gin")):
            self.assertIsNone(stable_shim.other_gin("3.5.4"))

    def test_version_hook_writes_the_shim_and_warns_once(self):
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.other_gin", return_value=("/usr/local/bin/gin", "3.0.0")), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(0, cli.main(["version", "--hook", "--repository", str(self.tmp)]))
        self.assertTrue(self.target.is_file())
        lines = out.getvalue().splitlines()
        self.assertEqual(1, len(lines), lines)
        self.assertIn("/usr/local/bin/gin", lines[0])
        self.assertIn(str(self.root / "bin/gin"), lines[0])

    def test_other_gin_probes_the_version_with_a_short_timeout(self):
        other = self.tmp / "other/gin"
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(other)), \
             mock.patch("workflow_core.version_pin.version_of", return_value="3.0.0") as probe:
            stable_shim.other_gin("3.5.4")
        probe.assert_called_once_with(str(other), "gin", timeout=5)

    def test_version_hook_prints_the_pin_warning_before_the_other_gin_line(self):
        (self.tmp / ".ginrc").write_text("999.0.0\n", encoding="utf-8")
        with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
             mock.patch("workflow_core.stable_shim.other_gin", return_value=("/usr/local/bin/gin", "3.0.0")), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(0, cli.main(["version", "--hook", "--repository", str(self.tmp)]))
        lines = out.getvalue().splitlines()
        self.assertEqual(2, len(lines), lines)
        self.assertIn("is older than this project needs (999.0.0", lines[0])
        self.assertIn("/usr/local/bin/gin", lines[1])

    def test_version_hook_survives_an_unwritable_shim(self):
        with mock.patch("workflow_core.stable_shim.write", side_effect=OSError("read-only")), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(0, cli.main(["version", "--hook", "--repository", str(self.tmp)]))
        self.assertEqual("", out.getvalue())
