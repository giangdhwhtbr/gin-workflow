"""A gate recorded from an epic's worktree is read in the main checkout (TQ-1 of the batch discuss spec): `gin record
--repository <worktree>` lints the spec in the worktree and writes the event where `gin state` in the main checkout
reads it."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_orchestrate import ENV, git, make_template  # noqa: E402
from workflow_core import worktrees  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402

SPEC = """# X feature

Epic: x
Kind: capability
Points: 3 (small)

## Goal and scope

A thing.

## User Stories

### US-1: Do it
As a user, I want it, so that it works.

Acceptance criteria:
- It works.
"""


def gin(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(list(argv))
    return code, out.getvalue(), err.getvalue()


def commit(worktree: Path, path: str, text: str) -> None:
    (worktree / path).parent.mkdir(parents=True, exist_ok=True)
    (worktree / path).write_text(text, encoding="utf-8")
    git(worktree, "add", path)
    subprocess.run(["git", "commit", "-q", "-m", f"add {path}"], cwd=worktree, env=ENV, check=True,
                   capture_output=True)


class WorktreeGates(unittest.TestCase):
    def test_gate_recorded_from_worktree_shows_in_main_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = make_template(Path(directory) / "repo")
            worktree = worktrees.create(root, "x", "feat/x", base_ref="main")
            good, bad = ".planning/specs/2026-12-27-x-design.md", ".planning/specs/2026-12-27-y-design.md"
            commit(worktree, good, SPEC)
            self.assertFalse((root / good).exists())
            code, out, err = gin("record", "requirement-confirmed", "--evidence", good, "--actor", "t@t",
                                 "--workflow-id", "x", "--repository", str(worktree))
            self.assertEqual(code, 0, out + err)
            code, out, err = gin("state", "--workflow-id", "x", "--format", "json", "--repository", str(root))
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["gates"]["requirement_confirmed"], "satisfied")
            commit(worktree, bad, SPEC.replace("A thing.", "TBD"))
            code, out, err = gin("record", "requirement-confirmed", "--evidence", bad, "--actor", "t@t",
                                 "--workflow-id", "y", "--repository", str(worktree))
            self.assertEqual(code, 1, out + err)
            self.assertIn("spec lint failed", out + err)
            code, out, _ = gin("state", "--workflow-id", "y", "--format", "json", "--repository", str(root))
            self.assertEqual(json.loads(out)["gates"]["requirement_confirmed"], "unmet")


if __name__ == "__main__":
    unittest.main()
