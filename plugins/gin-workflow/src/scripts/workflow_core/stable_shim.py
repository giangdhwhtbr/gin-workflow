"""The stable shim at ~/.local/share/gin/bin/gin: git hooks run a plugin install's gin through it.

A marketplace plugin root changes with every update, and no Claude Code variable reaches a git hook
run from a terminal, so gin version --hook (each SessionStart) and gin hooks install rewrite this
fixed file to point at the running plugin root."""

from __future__ import annotations

import os
from pathlib import Path
import shutil

from .atomic import atomic_write_many
from . import version_pin


def shim_path() -> Path:
    override = os.environ.get("GIN_STABLE_SHIM")  # set by tests/conftest.py only
    return Path(override) if override else Path.home() / ".local/share/gin/bin/gin"


def plugin_root() -> Path | None:
    root = Path(__file__).resolve().parents[2]
    return root if (root / "bin/gin").is_file() else None


def stale_launcher(installed: str) -> tuple[Path, str] | None:
    """An installer's launcher (~/.local/bin/gin or gin.cmd) on PATH with a version other than this plugin's."""
    if plugin_root() is None:
        return None
    bin_dir = Path.home() / ".local/bin"
    entries = [Path(entry).expanduser() for entry in os.environ.get("PATH", "").split(os.pathsep) if entry]
    if bin_dir not in entries:
        return None
    for name in ("gin", "gin.cmd"):
        candidate = bin_dir / name
        if candidate.exists():
            version = version_pin.version_of(str(candidate), "gin", timeout=5)
            if version and version != installed:
                return candidate, version
    return None


def _quote(text: str) -> str:
    return "'" + text.replace("'", "'\\''") + "'"


def content(root: Path) -> str:
    return ("#!/bin/sh\n# gin stable shim: written by gin version --hook and gin hooks install\n"
            f"root={_quote(Path(root).as_posix())}\n"
            '[ -f "$root/bin/gin" ] || { echo "gin: plugin not found at $root; '
            'reinstall the gin plugin or run gin hooks install" >&2; exit 1; }\n'
            'exec sh "$root/bin/gin" "$@"\n')


def write(root: Path | None = None) -> str:
    """'written', 'unchanged', or 'skipped' when gin does not run from a plugin root."""
    root = plugin_root() if root is None else Path(root)
    if root is None:
        return "skipped"
    target, text = shim_path(), content(root)
    if target.is_file() and target.read_text(encoding="utf-8", errors="replace") == text:
        return "unchanged"
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_many({target: text.encode("utf-8")}, mode=0o755)
    return "written"


def other_gin(installed: str) -> tuple[str, str] | None:
    """The `gin` on PATH and its version, when it is not this plugin's and reports another version."""
    root = plugin_root()
    found = shutil.which("gin")
    if root is None or found is None:
        return None
    if Path(found).resolve() in {(root / "bin/gin").resolve(), shim_path().resolve()}:
        return None
    version = version_pin.version_of(found, "gin", timeout=5)  # within the 10 s of the SessionStart hook
    return (found, version) if version and version != installed else None
