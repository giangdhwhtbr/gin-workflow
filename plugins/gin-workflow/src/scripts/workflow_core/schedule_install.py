"""`gin schedule install` and the installed timer that `gin schedule status` reads."""

from __future__ import annotations

import getpass
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Sequence

from .checkout import main_checkout
from .schedule_cli import ScheduleError


def unit_name(checkout: Path) -> str:
    folder = re.sub(r"[^A-Za-z0-9_-]", "-", checkout.name)
    return f"gin-schedule-{folder}-{hashlib.sha256(str(checkout).encode('utf-8')).hexdigest()[:8]}"


def _arg(value: str) -> str:
    value = value.replace("%", "%%")
    if any(char.isspace() for char in value):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return value


def service_text(gin: str, checkout: Path, permissions: str, path_env: str) -> str:
    where = str(checkout).replace("%", "%%")
    path_value = path_env.replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    exec_start = " ".join(_arg(part) for part in
                          (gin, "schedule", "tick", "--repository", str(checkout), "--permissions", permissions))
    return (f"[Unit]\nDescription=gin schedule tick for {where}\n\n"
            f"[Service]\nType=oneshot\nWorkingDirectory={where}\n"
            f'Environment="PATH={path_value}"\nExecStart={exec_start}\n')


def timer_text(name: str, checkout: Path, every: int) -> str:
    where = str(checkout).replace("%", "%%")
    return (f"[Unit]\nDescription=gin schedule tick every {every} minutes for {where}\n\n"
            f"[Timer]\nOnActiveSec=1min\nOnUnitInactiveSec={every}min\nAccuracySec=1min\nUnit={name}.service\n\n"
            "[Install]\nWantedBy=timers.target\n")


def _unit_dir() -> Path:
    return Path.home() / ".config" / "systemd" / "user"


def installed_timer(root: Path) -> dict[str, Any] | None:
    name = unit_name(main_checkout(root))
    try:
        text = (_unit_dir() / f"{name}.timer").read_text(encoding="utf-8")
    except OSError:
        return None
    found = re.search(r"^OnUnitInactiveSec=(\d+)min$", text, re.MULTILINE)
    return {"unit": f"{name}.timer", "every_minutes": int(found.group(1))} if found else None


def _run(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(list(argv), capture_output=True, text=True, check=False)
    except OSError as error:
        return subprocess.CompletedProcess(list(argv), 127, "", str(error))


def _systemctl(*args: str, check: bool = True) -> None:
    done = _run(["systemctl", "--user", *args])
    if check and done.returncode != 0:
        raise ScheduleError(done.stderr.strip() or f"systemctl --user {' '.join(args)} failed")


def _has_systemd() -> bool:
    return sys.platform.startswith("linux") and _run(["systemctl", "--user", "show-environment"]).returncode == 0


def _linger_note() -> None:
    user = getpass.getuser()
    shown = _run(["loginctl", "show-user", user, "-p", "Linger", "--value"])
    if shown.returncode != 0 or shown.stdout.strip() != "yes":
        print(f"note: the timer runs only while you are logged in; run loginctl enable-linger {user} "
              "to keep it running")


def _remove(name: str, checkout: Path, windows: bool, systemd: bool) -> int:
    if not systemd:
        if windows:
            print("manual: run in a terminal:")
            print(f"schtasks /Delete /TN {name} /F")
        else:
            print("manual: delete the line from crontab -e that contains:")
            print(f"schedule tick --repository '{checkout}'")
        return 0
    _systemctl("disable", "--now", f"{name}.timer", check=False)
    for suffix in ("service", "timer"):
        (_unit_dir() / f"{name}.{suffix}").unlink(missing_ok=True)
    _systemctl("daemon-reload")
    print(f"removed {name}.timer")
    return 0


def install(root: Path, every: int, permissions: str, remove: bool = False) -> int:
    checkout = main_checkout(root)
    name = unit_name(checkout)
    windows = sys.platform == "win32"
    systemd = _has_systemd()
    if remove:
        return _remove(name, checkout, windows, systemd)
    found = shutil.which("gin")
    if found is None:
        raise ScheduleError("gin not found on PATH")
    gin = os.path.abspath(found)
    path_env = os.environ.get("PATH", "")
    if not systemd:
        if windows:
            print("manual: run in a terminal:")
            print(f'schtasks /Create /SC MINUTE /MO {every} /TN {name} /TR '
                  f'"\\"{gin}\\" schedule tick --repository \\"{checkout}\\" --permissions {permissions}"')
        else:
            print("manual: add this line with crontab -e:")
            print(f"*/{every} * * * * PATH='{path_env}' '{gin}' schedule tick --repository '{checkout}' "
                  f"--permissions {permissions}")
        return 0
    folder = _unit_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.service").write_text(service_text(gin, checkout, permissions, path_env), encoding="utf-8")
    (folder / f"{name}.timer").write_text(timer_text(name, checkout, every), encoding="utf-8")
    _systemctl("daemon-reload")
    _systemctl("enable", "--now", f"{name}.timer")
    print(f"installed {name}.timer: every {every} minutes")
    _linger_note()
    return 0
