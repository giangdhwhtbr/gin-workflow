"""A gate recorded from an epic's worktree is read in the main checkout (TQ-1 of the batch discuss spec): `gin record
--repository <worktree>` lints the spec in the worktree and writes the event where `gin state` in the main checkout
reads it."""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_orchestrate import ENV, TRACK_1, git, make_template, plan_text  # noqa: E402
from workflow_core import orchestrate, worktrees  # noqa: E402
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

    @unittest.skipUnless(shutil.which("bd"), "bd not installed")
    def test_orchestrate_from_worktree_finds_branch_spec_and_places_tracks_in_main(self):
        """TQ-2: the spec and plan exist only on `feat/x` in `.planning/worktrees/x`."""
        with tempfile.TemporaryDirectory() as directory:
            root = make_template(Path(directory) / "repo", "providers.task_tracking=beads")
            init_beads(root)
            with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
                config.write("project:\n  worktree: always\n")
            git(root, "add", "-A")
            subprocess.run(["git", "commit", "-q", "-m", "worktree always"], cwd=root, env=ENV, check=True)
            made = orchestrate._tracker(root, ["create", "X", "-t", "epic", "-d", "A thing.", "--labels", "kind:capability"])
            epic = (made[0] if isinstance(made, list) else made)["id"]
            worktree = worktrees.create(root, epic, "feat/x", base_ref="main")
            spec, plan = ".planning/specs/2026-12-27-x-design.md", ".planning/plans/2026-12-27-x.md"
            commit(worktree, spec, SPEC.replace("Epic: x", f"Epic: {epic}"))
            commit(worktree, plan, plan_text(TRACK_1).replace(".planning/specs/2026-11-29-demo-design.md", spec))
            self.assertFalse((root / plan).exists())
            repo = str(worktree)
            code, out, err = gin("record", "plan-approved", "--evidence", plan, "--actor", "t@t", "--workflow-id", epic,
                                 "--repository", repo)
            self.assertEqual(code, 0, out + err)
            args = ("--plan", plan, "--workflow-id", epic, "--actor", "t@t", "--repository", repo)
            code, out, err = gin("orchestrate", "--check", *args)
            self.assertEqual(code, 0, out + err)
            code, out, err = gin("orchestrate", *args, "--format", "json")
            self.assertEqual(code, 0, out + err)
            payload = json.loads(out)
            (track,) = payload["tracks"]
            self.assertTrue((root / ".planning/worktrees" / track["id"]).is_dir())
            self.assertFalse((worktree / ".planning/worktrees" / track["id"]).exists())
            manifest = Path(payload["manifest"])
            self.assertTrue(manifest.is_file())
            self.assertEqual(manifest.parent, root / ".agent-workflow/runtime/assignments")
            code, out, err = gin("state", "--workflow-id", epic, "--format", "json", "--repository", str(root))
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["gates"]["orchestration_ready"], "satisfied")


if __name__ == "__main__":
    unittest.main()
