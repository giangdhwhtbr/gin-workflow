"""`gin schedule install`: unit text, files, and the printed manual lines. `systemctl`, `loginctl`, and `gin` are fake
scripts on PATH that record their argv; HOME is a temporary folder; `sys.platform` is patched. REQ: US-3."""

from __future__ import annotations

import contextlib
import getpass
import io
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from workflow_core import schedule_cli, schedule_install  # noqa: E402


def make_checkout(parent: Path, name: str = "repo") -> Path:
    root = parent / name
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    return root.resolve()


class Fixture(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name).resolve()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.log = self.tmp / "calls.log"
        self.linger = self.tmp / "linger"
        self.linger.write_text("no\n")
        self.fake("systemctl", f'echo "systemctl $*" >> "{self.log}"\n[ -n "$FAIL_SYSTEMCTL" ] && '
                  f'[ "$2" = enable ] && {{ echo boom >&2; exit 1; }}\nexit 0')
        self.fake("loginctl", f'cat "{self.linger}"')
        self.fake("gin", "exit 0")
        self.checkout = make_checkout(self.tmp)
        self.path = f"{self.bin}{os.pathsep}/usr/bin{os.pathsep}/bin"
        for patcher in (mock.patch.dict(os.environ, {"HOME": str(self.home), "PATH": self.path}),
                        mock.patch.object(sys, "platform", "linux")):
            patcher.start()
            self.addCleanup(patcher.stop)

    def fake(self, name: str, body: str) -> None:
        script = self.bin / name
        script.write_text(f"#!/bin/sh\n{body}\n")
        script.chmod(0o755)

    def calls(self) -> list[str]:
        return self.log.read_text().splitlines() if self.log.exists() else []

    def units(self) -> Path:
        return self.home / ".config/systemd/user"

    def install(self, every: int = 15, permissions: str = "auto", remove: bool = False) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = schedule_install.install(self.checkout, every, permissions, remove)
        return code, out.getvalue()


class Names(unittest.TestCase):
    def test_unit_name_is_stable_and_safe(self):
        with tempfile.TemporaryDirectory() as directory:
            first = make_checkout(Path(directory) / "a", "my repo")
            second = make_checkout(Path(directory) / "b", "my repo")
            one, two = schedule_install.unit_name(first), schedule_install.unit_name(second)
        self.assertNotEqual(one, two)
        self.assertEqual(one, schedule_install.unit_name(first))
        self.assertRegex(one, r"^gin-schedule-my-repo-[0-9a-f]{8}$")

    def test_percent_and_spaces_are_escaped(self):
        text = schedule_install.service_text("/opt/my gin/gin", PurePosixPath("/work/100%/my repo"), "auto", "/a%b:/c")
        self.assertIn('ExecStart="/opt/my gin/gin" schedule tick --repository "/work/100%%/my repo" '
                      "--permissions auto\n", text)
        self.assertIn('Environment="PATH=/a%%b:/c"\n', text)
        self.assertIn("WorkingDirectory=/work/100%%/my repo\n", text)


@unittest.skipIf(sys.platform == "win32", "the fake systemctl and loginctl are POSIX scripts")
class Install(Fixture):
    def test_install_writes_service_and_timer(self):
        code, out = self.install()
        name = schedule_install.unit_name(self.checkout)
        self.assertEqual((code, out.splitlines()[0]), (0, f"installed {name}.timer: every 15 minutes"))
        gin = str(self.bin / "gin")
        self.assertEqual((self.units() / f"{name}.service").read_text(),
                         f"[Unit]\nDescription=gin schedule tick for {self.checkout}\n\n"
                         f"[Service]\nType=oneshot\nWorkingDirectory={self.checkout}\n"
                         f'Environment="PATH={self.path}"\n'
                         f"ExecStart={gin} schedule tick --repository {self.checkout} --permissions auto\n")
        self.assertEqual((self.units() / f"{name}.timer").read_text(),
                         f"[Unit]\nDescription=gin schedule tick every 15 minutes for {self.checkout}\n\n"
                         f"[Timer]\nOnActiveSec=1min\nOnUnitInactiveSec=15min\nAccuracySec=1min\n"
                         f"Unit={name}.service\n\n[Install]\nWantedBy=timers.target\n")
        self.assertEqual(self.calls()[-2:], ["systemctl --user daemon-reload",
                                             f"systemctl --user enable --now {name}.timer"])

    def test_every_sets_the_interval(self):
        code, out = self.install(every=30)
        self.assertIn("every 30 minutes", out)
        timer = next(self.units().glob("*.timer")).read_text()
        self.assertIn("OnUnitInactiveSec=30min\n", timer)
        self.assertEqual(schedule_install.installed_timer(self.checkout)["every_minutes"], 30)

    def test_second_install_replaces_the_units(self):
        self.install(every=15)
        self.install(every=45, permissions="allowlist")
        files = sorted(path.name for path in self.units().iterdir())
        self.assertEqual(len(files), 2)
        self.assertIn("OnUnitInactiveSec=45min", next(self.units().glob("*.timer")).read_text())
        self.assertIn("--permissions allowlist", next(self.units().glob("*.service")).read_text())
        name = schedule_install.unit_name(self.checkout)
        self.assertEqual(self.calls()[-2:], ["systemctl --user daemon-reload",
                                             f"systemctl --user enable --now {name}.timer"])

    def test_failing_systemctl_raises_with_stderr(self):
        with mock.patch.dict(os.environ, {"FAIL_SYSTEMCTL": "1"}), \
                self.assertRaisesRegex(schedule_cli.ScheduleError, "boom"):
            self.install()

    def test_remove_leaves_no_unit(self):
        self.install()
        name = schedule_install.unit_name(self.checkout)
        code, out = self.install(remove=True)
        self.assertEqual((code, out), (0, f"removed {name}.timer\n"))
        self.assertEqual(list(self.units().iterdir()), [])
        self.assertEqual(self.calls()[-2:], [f"systemctl --user disable --now {name}.timer",
                                             "systemctl --user daemon-reload"])
        self.assertIsNone(schedule_install.installed_timer(self.checkout))

    def test_linger_off_prints_the_hint(self):
        _, out = self.install()
        self.assertIn(f"note: the timer runs only while you are logged in; run loginctl enable-linger "
                      f"{getpass.getuser()} to keep it running\n", out)

    def test_linger_on_prints_no_hint(self):
        self.linger.write_text("yes\n")
        _, out = self.install()
        self.assertNotIn("note:", out)


class Errors(Fixture):  # also on Windows: no case needs a fake script to start
    def test_every_below_5_is_a_usage_error(self):
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
            schedule_cli.main(["install", "--every", "4", "--repository", str(self.checkout)])
        self.assertEqual(raised.exception.code, 2)

    def test_gin_missing_is_an_error(self):
        (self.bin / "gin").unlink()
        with mock.patch.dict(os.environ, {"PATH": str(self.bin)}), \
                self.assertRaisesRegex(schedule_cli.ScheduleError, "gin not found on PATH"):
            self.install()


class Manual(Fixture):  # also on Windows: no case needs a fake script to start
    def assert_nothing_written(self):
        self.assertEqual(list(self.home.rglob("*")), [])

    def test_macos_prints_a_crontab_line_and_writes_nothing(self):
        with mock.patch.object(sys, "platform", "darwin"):
            code, out = self.install(every=20)
        self.assertEqual((code, out), (0, "manual: add this line with crontab -e:\n"
                                          f"*/20 * * * * PATH='{self.path}' '{self.bin / 'gin'}' schedule tick "
                                          f"--repository '{self.checkout}' --permissions auto\n"))
        self.assert_nothing_written()
        self.assertEqual(self.calls(), [])

    def test_windows_prints_a_schtasks_line(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(schedule_install.shutil, "which", return_value=str(self.bin / "gin")):
            code, out = self.install()
        name = schedule_install.unit_name(self.checkout)
        gin = self.bin / "gin"
        self.assertEqual((code, out), (0, "manual: run in a terminal:\n"
                                          f'schtasks /Create /SC MINUTE /MO 15 /TN {name} /TR "\\"{gin}\\" '
                                          f'schedule tick --repository \\"{self.checkout}\\" --permissions auto"\n'))
        self.assert_nothing_written()

    def test_windows_remove_prints_the_delete_line(self):
        with mock.patch.object(sys, "platform", "win32"):
            _, out = self.install(remove=True)
        self.assertEqual(out, "manual: run in a terminal:\n"
                              f"schtasks /Delete /TN {schedule_install.unit_name(self.checkout)} /F\n")

    def test_linux_without_systemd_prints_a_crontab_line(self):
        self.fake("systemctl", "exit 1")
        code, out = self.install()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("manual: add this line with crontab -e:\n*/15 * * * * PATH='"))
        self.assert_nothing_written()


if __name__ == "__main__":
    unittest.main()
