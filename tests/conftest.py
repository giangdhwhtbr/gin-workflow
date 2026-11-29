"""Tests run as in CI: without the id of the Claude Code session that may have started them."""

import os

os.environ.pop("CLAUDE_CODE_SESSION_ID", None)

import tempfile
from pathlib import Path

# gin version --hook and gin hooks install write the stable shim; tests and their subprocesses write a temporary one.
os.environ["GIN_STABLE_SHIM"] = str(Path(tempfile.mkdtemp(prefix="gin-stable-shim-")) / "gin")
