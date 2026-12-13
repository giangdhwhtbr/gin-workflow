from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(
    0,
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../../plugins/gin-workflow/src/scripts")
    ),
)

from review_ledger import cleanup
from review_ledger.cleanup import cleanup_review_ledgers, is_bead_closed


class TestReviewLedgerCleanup(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.repo_root = Path(self.test_dir)
        # Initialize git repo in test_dir
        subprocess.run(["git", "init"], cwd=self.repo_root, check=True, capture_output=True)
        subprocess.run(
            ["git", "config", "user.email", "test@example.com"],
            cwd=self.repo_root,
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Test User"],
            cwd=self.repo_root,
            check=True,
            capture_output=True,
        )
        # Create an initial commit
        (self.repo_root / "README.md").write_text("# Test Repo\n")
        subprocess.run(["git", "add", "."], cwd=self.repo_root, check=True, capture_output=True)
        subprocess.run(
            ["git", "commit", "-m", "initial commit"],
            cwd=self.repo_root,
            check=True,
            capture_output=True,
        )

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _create_scoped_review(self, bead_id: str, state: str = "review-approved") -> Path:
        review_dir = self.repo_root / ".planning" / "reviews" / bead_id
        review_dir.mkdir(parents=True, exist_ok=True)
        (review_dir / "review.json").write_text(json.dumps({
            "review_state": state,
            "repositories": [{"checkpoint_sha": "HEAD", "repository_path": "."}],
        }))
        (review_dir / "review.md").write_text("# Review\n")
        (review_dir / ".review.lock").write_bytes(b"")
        return review_dir

    def _create_legacy_review(self, bead_id: str, state: str = "review-approved") -> Path:
        legacy_dir = self.repo_root / ".planning" / bead_id
        legacy_dir.mkdir(parents=True, exist_ok=True)
        (legacy_dir / "review.json").write_text(json.dumps({
            "review_state": state,
            "repositories": [{"checkpoint_sha": "HEAD", "repository_path": "."}],
        }))
        (legacy_dir / "review.md").write_text("# Legacy Review\n")
        (legacy_dir / ".review.lock").write_bytes(b"")
        return legacy_dir

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_specific_closed_bead(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        review_dir = self._create_scoped_review("closed-bead-1")
        self.assertTrue(review_dir.exists())
        self.assertTrue((review_dir / ".review.lock").exists())

        result = cleanup_review_ledgers(self.repo_root, bead_id="closed-bead-1")

        self.assertFalse(review_dir.exists())
        self.assertEqual(len(result["cleaned"]), 1)
        self.assertEqual(result["cleaned"][0]["bead_id"], "closed-bead-1")
        self.assertEqual(len(result["skipped"]), 0)

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_open_bead_skips_and_preserves_directory(self, mock_beads):
        mock_beads.return_value = ("in_progress", "bead status is in_progress")
        review_dir = self._create_scoped_review("open-bead-1")

        result = cleanup_review_ledgers(self.repo_root, bead_id="open-bead-1")

        self.assertTrue(review_dir.exists())
        self.assertEqual(len(result["cleaned"]), 0)
        self.assertEqual(len(result["skipped"]), 1)
        self.assertEqual(result["skipped"][0]["bead_id"], "open-bead-1")

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_dry_run_does_not_delete(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        review_dir = self._create_scoped_review("closed-bead-dry")

        result = cleanup_review_ledgers(self.repo_root, bead_id="closed-bead-dry", dry_run=True)

        self.assertTrue(review_dir.exists())
        self.assertEqual(len(result["cleaned"]), 1)
        self.assertEqual(result["cleaned"][0]["bead_id"], "closed-bead-dry")
        self.assertTrue(result["dry_run"])

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_legacy_directory(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        legacy_dir = self._create_legacy_review("legacy-bead-1")
        self.assertTrue(legacy_dir.exists())

        result = cleanup_review_ledgers(self.repo_root, bead_id="legacy-bead-1")

        self.assertFalse(legacy_dir.exists())
        self.assertEqual(len(result["cleaned"]), 1)
        self.assertEqual(result["cleaned"][0]["bead_id"], "legacy-bead-1")

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_all_closed_cleans_both_scoped_and_legacy_and_skips_active(self, mock_beads):
        def fake_beads_status(bead_id, repo_root, **kwargs):
            if bead_id.startswith("closed"):
                return "closed", "bead status is closed"
            return "open", "bead status is open"

        mock_beads.side_effect = fake_beads_status

        closed_scoped = self._create_scoped_review("closed-bead-a")
        open_scoped = self._create_scoped_review("open-bead-b")
        closed_legacy = self._create_legacy_review("closed-bead-c")
        open_legacy = self._create_legacy_review("open-bead-d")

        # Canonical dirs that must never be touched
        canonical_plans = self.repo_root / ".planning" / "plans"
        canonical_plans.mkdir(parents=True, exist_ok=True)
        (canonical_plans / "plan.md").write_text("# Plan\n")

        canonical_specs = self.repo_root / ".planning" / "specs"
        canonical_specs.mkdir(parents=True, exist_ok=True)
        (canonical_specs / "spec.md").write_text("# Spec\n")

        result = cleanup_review_ledgers(self.repo_root, all_closed=True)

        self.assertFalse(closed_scoped.exists())
        self.assertFalse(closed_legacy.exists())
        self.assertTrue(open_scoped.exists())
        self.assertTrue(open_legacy.exists())
        self.assertTrue(canonical_plans.exists())
        self.assertTrue(canonical_specs.exists())

        cleaned_ids = {item["bead_id"] for item in result["cleaned"]}
        skipped_ids = {item["bead_id"] for item in result["skipped"]}

        self.assertEqual(cleaned_ids, {"closed-bead-a", "closed-bead-c"})
        self.assertEqual(skipped_ids, {"open-bead-b", "open-bead-d"})

    def test_merged_git_fallback_when_beads_not_found(self):
        # Create a commit that is merged into HEAD
        commit_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo_root, capture_output=True, text=True, check=True
        ).stdout.strip()

        review_dir = self.repo_root / ".planning" / "reviews" / "git-merged-bead"
        review_dir.mkdir(parents=True, exist_ok=True)
        (review_dir / "review.json").write_text(json.dumps({
            "review_state": "review-approved",
            "repositories": [{"checkpoint_sha": commit_sha, "repository_path": "."}],
        }))

        with patch("review_ledger.cleanup._query_beads_status", return_value=(None, "not found in beads")):
            is_closed, reason = is_bead_closed("git-merged-bead", self.repo_root, review_dir)
            self.assertTrue(is_closed)
            self.assertIn("merged", reason)

    def test_cli_cleanup_subcommand_success(self):
        script_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../plugins/gin-workflow/src/scripts/review-ledger.py")
        )
        commit_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo_root, capture_output=True, text=True, check=True
        ).stdout.strip()

        review_dir = self._create_scoped_review("cli-bead-1")
        # Update review.json to point to commit_sha
        (review_dir / "review.json").write_text(json.dumps({
            "review_state": "review-approved",
            "repositories": [{"checkpoint_sha": commit_sha, "repository_path": "."}],
        }))

        res = subprocess.run(
            [sys.executable, script_path, "cleanup", "--repository", str(self.repo_root), "--bead-id", "cli-bead-1"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, res.returncode, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(len(data["cleaned"]), 1)
        self.assertEqual(data["cleaned"][0]["bead_id"], "cli-bead-1")
        self.assertFalse(review_dir.exists())

    def test_cli_cleanup_requires_bead_or_all_closed(self):
        script_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../plugins/gin-workflow/src/scripts/review-ledger.py")
        )
        res = subprocess.run(
            [sys.executable, script_path, "cleanup", "--repository", str(self.repo_root)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, res.returncode)
        self.assertIn("Either --bead-id or --all-closed must be specified", res.stderr)

    def test_cli_cleanup_rejects_mutually_exclusive_options(self):
        script_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../plugins/gin-workflow/src/scripts/review-ledger.py")
        )
        res = subprocess.run(
            [sys.executable, script_path, "cleanup", "--repository", str(self.repo_root), "--bead-id", "b1", "--all-closed"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, res.returncode)
        self.assertIn("mutually exclusive", res.stderr)

    def test_path_traversal_bead_id_raises_value_error(self):
        for bad_id in ("../src", "../../etc", "foo/bar", "foo\\bar", ".", ".."):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValueError):
                    cleanup_review_ledgers(self.repo_root, bead_id=bad_id)

    @patch("review_ledger.cleanup._query_beads_status")
    def test_protected_planning_dir_as_bead_id_is_skipped_and_preserved(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        plans_dir = self.repo_root / ".planning" / "plans"
        plans_dir.mkdir(parents=True, exist_ok=True)
        (plans_dir / "my_plan.md").write_text("# Sensitive Plan\n")

        result = cleanup_review_ledgers(self.repo_root, bead_id="plans")

        self.assertTrue(plans_dir.exists())
        self.assertTrue((plans_dir / "my_plan.md").exists())
        self.assertEqual(len(result["cleaned"]), 0)
        self.assertEqual(len(result["skipped"]), 1)
        self.assertIn("protected directory", result["skipped"][0]["reason"])

    @patch("review_ledger.cleanup._query_beads_status")
    def test_directory_without_review_artifacts_is_not_cleaned(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        custom_dir = self.repo_root / ".planning" / "custom-bead"
        custom_dir.mkdir(parents=True, exist_ok=True)
        (custom_dir / "notes.txt").write_text("not a review ledger")

        result = cleanup_review_ledgers(self.repo_root, bead_id="custom-bead")

        self.assertTrue(custom_dir.exists())
        self.assertEqual(len(result["cleaned"]), 0)
        self.assertEqual(len(result["skipped"]), 1)
        self.assertIn("No review directory found", result["skipped"][0]["reason"])

    def test_multi_repository_review_requires_all_repos_merged(self):
        commit_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo_root, capture_output=True, text=True, check=True
        ).stdout.strip()
        unmerged_sha = "0123456789abcdef0123456789abcdef01234567"

        review_dir = self.repo_root / ".planning" / "reviews" / "multi-repo-bead"
        review_dir.mkdir(parents=True, exist_ok=True)
        # One merged, one unmerged
        (review_dir / "review.json").write_text(json.dumps({
            "review_state": "review-approved",
            "repositories": [
                {"checkpoint_sha": commit_sha, "repository_path": "."},
                {"checkpoint_sha": unmerged_sha, "repository_path": "sub-repo"},
            ],
        }))

        with patch("review_ledger.cleanup._query_beads_status", return_value=(None, "not in beads")):
            is_closed, reason = is_bead_closed("multi-repo-bead", self.repo_root, review_dir)
            self.assertFalse(is_closed)
            self.assertIn("not closed in task tracking and not merged in git", reason)


if __name__ == "__main__":
    unittest.main()


class TestReviewRefCleanup(unittest.TestCase):
    """Cleanup also deletes the checkpoint refs that pin a ledger's commits."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.repo_root = Path(self.test_dir)
        self.git("init", "-q")
        (self.repo_root / "README.md").write_text("# Test Repo\n")
        self.git("add", ".")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "initial")

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.repo_root, check=True,
                              capture_output=True, text=True).stdout

    def refs(self) -> list[str]:
        return self.git("for-each-ref", "--format=%(refname)", "refs/gin/review/").split()

    def make_ref(self, bead_id: str) -> str:
        ref = f"refs/gin/review/{bead_id}"
        self.git("update-ref", ref, "HEAD")
        return ref

    def make_ledger(self, bead_id: str) -> Path:
        ref = self.make_ref(bead_id)
        review_dir = self.repo_root / ".planning" / "reviews" / bead_id
        review_dir.mkdir(parents=True)
        (review_dir / "review.json").write_text(json.dumps({
            "review_state": "review-approved",
            "repositories": [{"checkpoint_sha": "HEAD", "checkpoint_ref": ref, "repository_path": "."}],
        }))
        return review_dir

    @patch("review_ledger.cleanup._query_beads_status")
    def test_cleanup_of_a_closed_bead_deletes_its_ref(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        self.make_ledger("b-closed")
        result = cleanup_review_ledgers(self.repo_root, bead_id="b-closed")
        self.assertEqual([], self.refs())
        self.assertEqual(["refs/gin/review/b-closed"], result["cleaned"][0]["refs"])

    @patch("review_ledger.cleanup._query_beads_status")
    def test_open_bead_and_dry_run_keep_the_ref(self, mock_beads):
        mock_beads.return_value = ("in_progress", "bead status is in_progress")
        self.make_ledger("b-open")
        cleanup_review_ledgers(self.repo_root, bead_id="b-open")
        self.assertEqual(["refs/gin/review/b-open"], self.refs())
        mock_beads.return_value = ("closed", "bead status is closed")
        result = cleanup_review_ledgers(self.repo_root, bead_id="b-open", dry_run=True)
        self.assertEqual(["refs/gin/review/b-open"], self.refs())
        self.assertEqual(["refs/gin/review/b-open"], result["cleaned"][0]["refs"])

    @patch("review_ledger.cleanup._query_beads_status")
    def test_bead_id_cleanup_deletes_a_ref_whose_ledger_is_already_gone(self, mock_beads):
        mock_beads.return_value = ("closed", "bead status is closed")
        self.make_ref("b-orphan")
        result = cleanup_review_ledgers(self.repo_root, bead_id="b-orphan")
        self.assertEqual([], self.refs())
        self.assertEqual(["refs/gin/review/b-orphan"], result["cleaned"][0]["refs"])

    @patch("review_ledger.cleanup._query_beads_status")
    def test_all_closed_sweeps_orphan_refs_of_closed_beads_only(self, mock_beads):
        statuses = {"o-closed": "closed", "o-open": "open", "l-closed": "closed"}

        def fake(bead_id, repo_root, **kwargs):
            status = statuses.get(bead_id)
            return status, "bead not found in beads task tracking" if status is None else f"bead status is {status}"

        mock_beads.side_effect = fake
        for bead_id in ("o-closed", "o-open", "o-unknown"):
            self.make_ref(bead_id)
        self.make_ledger("l-closed")
        result = cleanup_review_ledgers(self.repo_root, all_closed=True)
        self.assertEqual(["refs/gin/review/o-open", "refs/gin/review/o-unknown"], self.refs())
        self.assertEqual({"l-closed", "o-closed"}, {item["bead_id"] for item in result["cleaned"]})
        self.assertEqual({"o-open", "o-unknown"}, {item["bead_id"] for item in result["skipped"]})

    def make_unmerged_ledger(self, bead_id: str) -> Path:
        review_dir = self.repo_root / ".planning" / "reviews" / bead_id
        review_dir.mkdir(parents=True)
        (review_dir / "review.json").write_text(json.dumps({"review_state": "draft", "repositories": []}))
        return review_dir

    def fake_bd(self, listing: list[dict], *, list_exit: int = 0, show_status: str = "closed") -> tuple[dict, Path]:
        """A `bd` on PATH that logs its arguments; returns the environment patch and the log."""
        bin_dir = self.repo_root / "fake-bin"
        bin_dir.mkdir()
        log = self.repo_root / "bd-calls.log"
        (bin_dir / "bd").write_text(
            "#!/bin/sh\n"
            f'echo "$@" >> "{log}"\n'
            'if [ "$1" = list ]; then\n'
            f"  echo '{json.dumps(listing)}'\n"
            f"  exit {list_exit}\n"
            "fi\n"
            f'echo \'[{{"id": "x", "status": "{show_status}"}}]\'\n'
        )
        (bin_dir / "bd").chmod(0o755)
        return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}, log

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_all_closed_reads_every_status_in_one_bd_call(self):
        ids = ["b-one", "b-three", "b-two"]
        for bead_id in ids:
            self.make_unmerged_ledger(bead_id)
        env, log = self.fake_bd([{"id": i, "status": "closed"} for i in ids])
        with patch.dict(os.environ, env):
            result = cleanup_review_ledgers(self.repo_root, all_closed=True, dry_run=True)
        self.assertEqual(ids, sorted(item["bead_id"] for item in result["cleaned"]))
        self.assertEqual(["list --all --limit 0 --id b-one,b-three,b-two --json"], log.read_text().splitlines())

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_an_id_missing_from_a_successful_batch_is_not_found_without_show(self):
        self.make_unmerged_ledger("b-closed")
        self.make_unmerged_ledger("2026-11-07-process-review")
        env, log = self.fake_bd([{"id": "b-closed", "status": "closed"}])
        with patch.dict(os.environ, env):
            result = cleanup_review_ledgers(self.repo_root, all_closed=True, dry_run=True)
        self.assertEqual(["b-closed"], [item["bead_id"] for item in result["cleaned"]])
        skipped = {item["bead_id"]: item["reason"] for item in result["skipped"]}
        self.assertIn("not closed in task tracking", skipped["2026-11-07-process-review"])
        self.assertNotIn("show", [line.split()[0] for line in log.read_text().splitlines()])

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_a_failing_batch_falls_back_to_each_show(self):
        self.make_unmerged_ledger("b-one")
        self.make_unmerged_ledger("b-two")
        env, log = self.fake_bd([], list_exit=1, show_status="closed")
        with patch.dict(os.environ, env):
            result = cleanup_review_ledgers(self.repo_root, all_closed=True, dry_run=True)
        self.assertEqual(["b-one", "b-two"], sorted(item["bead_id"] for item in result["cleaned"]))
        verbs = [line.split()[0] for line in log.read_text().splitlines()]
        self.assertEqual(["list", "show", "show"], verbs)

    @unittest.skipIf(os.name == "nt", "needs an extensionless stub with the POSIX execute bit on PATH")
    def test_the_batch_wins_over_a_stale_jsonl_cache(self):
        self.make_unmerged_ledger("b-now-closed")
        beads = self.repo_root / ".beads"
        beads.mkdir()
        (beads / "issues.jsonl").write_text(json.dumps({"id": "b-now-closed", "status": "open"}) + "\n")
        env, _ = self.fake_bd([{"id": "b-now-closed", "status": "closed"}], show_status="open")
        with patch.dict(os.environ, env):
            result = cleanup_review_ledgers(self.repo_root, all_closed=True, dry_run=True)
        self.assertEqual(["b-now-closed"], [item["bead_id"] for item in result["cleaned"]])

    def test_remote_false_does_not_list_origin(self):
        with patch("review_ledger.cleanup._remote_review_refs") as listing:
            cleanup_review_ledgers(self.repo_root, all_closed=True, dry_run=True, remote=False)
        listing.assert_not_called()

    def test_bd_is_resolved_through_tool_not_a_hard_coded_search(self):
        self.assertFalse(hasattr(cleanup, "_find_bd_executable"))
