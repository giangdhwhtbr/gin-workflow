"""One pull request per branch: `team_host.pr_for_branch` picks among every PR of the branch name (gin-workflow-1pgk)."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from workflow_core import team_host  # noqa: E402


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=True).stdout.strip()


class TestChoice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-q", "-m", "one")
        git(self.root, "branch", "feat/x")
        self.tip = git(self.root, "rev-parse", "feat/x")

    def rows(self, *rows):
        """`gh pr list` rows, newest first."""
        return mock.patch("workflow_core.team_host._run", return_value=list(rows))

    def row(self, number, state, head="0" * 40):
        return {"url": f"https://github.com/o/r/pull/{number}", "state": state.upper(), "headRefOid": head,
                "mergeCommit": {"oid": "m" * 40} if state == "merged" else None}

    def choose(self, *rows):
        with self.rows(*rows):
            found = team_host.pr_for_branch("github", "feat/x", self.root)
        return found.url.rsplit("/", 1)[1] if found else None

    def test_an_open_pull_request_wins_over_a_newer_merged_one(self):
        self.assertEqual("5", self.choose(self.row(9, "merged", self.tip), self.row(5, "open")))

    def test_the_pull_request_with_the_tip_wins_over_a_newer_closed_one(self):
        self.assertEqual("3", self.choose(self.row(9, "closed"), self.row(3, "merged", self.tip)))

    def test_the_newest_is_the_fallback(self):
        self.assertEqual("9", self.choose(self.row(9, "closed"), self.row(3, "merged")))

    def test_no_pull_request_is_none(self):
        self.assertIsNone(self.choose())

    def test_a_missing_branch_does_not_match_an_empty_head(self):
        with self.rows(self.row(9, "closed"), self.row(3, "merged", "")):
            found = team_host.pr_for_branch("github", "gone", self.root)
        self.assertEqual("9", found.url.rsplit("/", 1)[1])

    def test_every_candidate_is_listed_newest_first_with_its_head(self):
        with self.rows(self.row(9, "closed", "a" * 40), self.row(3, "merged", self.tip)):
            listed = team_host.prs_for_branch("github", "feat/x", self.root)
        self.assertEqual([("closed", "a" * 40), ("merged", self.tip)], [(p.state, p.head_sha) for p in listed])


if __name__ == "__main__":
    unittest.main()
