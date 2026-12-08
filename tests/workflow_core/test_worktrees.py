import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"))

from workflow_core import worktrees  # noqa: E402
from tests.workflow_core.test_workspace import make_workspace  # noqa: E402


def git(root, *argv):
    return subprocess.run(["git", *argv], cwd=root, capture_output=True, text=True, check=True).stdout.strip()


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "t@example.com")
        git(self.root, "config", "user.name", "Test")
        (self.root / "file.txt").write_text("base", encoding="utf-8")
        git(self.root, "add", ".")
        git(self.root, "commit", "-q", "-m", "base")
        self.base = git(self.root, "rev-parse", "--abbrev-ref", "HEAD")
        self.worktrees = self.root / ".planning/worktrees"

    def test_create_from_current_branch_then_cleanup_twice(self):
        path = worktrees.create(self.root, "t1", "bead/t1")
        self.assertEqual(self.worktrees / "t1", path)
        self.assertEqual("bead/t1", git(path, "rev-parse", "--abbrev-ref", "HEAD"))
        self.assertEqual(git(self.root, "rev-parse", self.base), git(path, "rev-parse", "HEAD"))
        self.assertEqual(path, worktrees.cleanup(self.root, "t1"))
        self.assertFalse(path.exists())
        self.assertIsNone(worktrees.cleanup(self.root, "t1"))

    def test_a_linked_worktree_places_worktrees_under_the_main_checkout(self):
        # gh-40: run from inside a lane worktree, the lane target nested under that worktree.
        lane = worktrees.create(self.root, "lane", "feat/lane")
        for root in (lane, None):
            with self.subTest(root=root):
                self.assertEqual(lane, worktrees._target(lane, "lane", root))
                with self.assertRaisesRegex(ValueError, "already exists"):
                    worktrees.create(lane, "lane", "feat/other", root=root)
        self.assertEqual(self.worktrees / "t9", worktrees.create(lane, "t9", "bead/t9", root=lane))
        self.assertFalse((lane / ".planning").exists())

    def test_a_linked_worktree_of_a_submodule_places_worktrees_under_the_submodule_checkout(self):
        # gin-workflow-nghc: a submodule's git dir is <super>/.git/modules/<x>, not <checkout>/.git.
        parent = self.root / "super"
        parent.mkdir()
        git(parent, "init", "-q")
        git(parent, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(self.root), "child")
        child = parent / "child"
        self.assertTrue((child / ".git").is_file())
        lane = worktrees.create(child, "lane", "feat/lane")
        self.assertEqual(child / ".planning/worktrees/lane", lane)
        for root in (lane, None):
            with self.subTest(root=root):
                self.assertEqual(lane, worktrees._target(lane, "lane", root))
                with self.assertRaisesRegex(ValueError, "already exists"):
                    worktrees.create(lane, "lane", "feat/other", root=root)
        self.assertEqual(child / ".planning/worktrees/t9", worktrees.create(lane, "t9", "bead/t9", root=lane))
        self.assertFalse((lane / ".planning").exists())

    def test_a_plain_directory_inside_another_repository_keeps_its_own_path(self):
        # A workspace root that is no repository, inside one (a dotfiles home): worktrees stay under it.
        plain = self.root / "workspace"
        plain.mkdir()
        self.assertEqual(plain / ".planning/worktrees/k", worktrees._target(self.root, "k", plain))

    def test_create_from_explicit_base_ref(self):
        git(self.root, "branch", "other")
        path = worktrees.create(self.root, "t2", "bead/t2", "other")
        self.assertEqual(git(self.root, "rev-parse", "other"), git(path, "rev-parse", "HEAD"))

    def test_checkout_existing_local_branch(self):
        git(self.root, "branch", "feat/x")
        path = worktrees.checkout(self.root, "t3", "feat/x")
        self.assertEqual(self.worktrees / "t3", path)
        self.assertEqual("feat/x", git(path, "rev-parse", "--abbrev-ref", "HEAD"))

    def test_checkout_remote_only_branch_tracks_origin(self):
        remote = self.root.parent / f"{self.root.name}-origin.git"
        git(self.root, "init", "-q", "--bare", str(remote))
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(remote)], check=False))
        git(self.root, "remote", "add", "origin", str(remote))
        git(self.root, "push", "-q", "origin", "HEAD:refs/heads/feat/remote")
        git(self.root, "fetch", "-q", "origin")
        path = worktrees.checkout(self.root, "t4", "feat/remote")
        self.assertEqual("feat/remote", git(path, "rev-parse", "--abbrev-ref", "HEAD"))
        self.assertEqual("origin/feat/remote", git(path, "rev-parse", "--abbrev-ref", "@{upstream}"))

    def test_checkout_refuses_unknown_branch_and_existing_directory(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            worktrees.checkout(self.root, "t5", "nope")
        worktrees.create(self.root, "t6", "bead/t6")
        with self.assertRaisesRegex(ValueError, "already exists"):
            worktrees.checkout(self.root, "t6", "bead/t6")

    def test_rejects_unsafe_ids_without_side_effects(self):
        for track_id in ("../x", "a/b", "", ".", "..", "x y"):
            with self.subTest(track_id=track_id), self.assertRaises(ValueError):
                worktrees.create(self.root, track_id, "bead/x")
        self.assertFalse(self.worktrees.exists())
        self.assertEqual("", git(self.root, "branch", "--list", "bead/x"))

    def test_rejects_existing_target_and_empty_branch(self):
        (self.worktrees / "t3").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "already exists"):
            worktrees.create(self.root, "t3", "bead/t3")
        with self.assertRaisesRegex(ValueError, "branch"):
            worktrees.create(self.root, "t4", " ")
        self.assertEqual("", git(self.root, "branch", "--list", "bead/t3"))

    def test_detached_checkout_defaults_to_head(self):
        git(self.root, "checkout", "-q", "--detach")
        path = worktrees.create(self.root, "t7", "bead/t7")
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), git(path, "rev-parse", "HEAD"))

    def test_option_like_base_ref_is_not_an_option(self):
        with self.assertRaises(RuntimeError):
            worktrees.create(self.root, "t8", "bead/t8", "--quiet")
        self.assertFalse((self.worktrees / "t8").exists())

    def test_git_failure_is_a_runtime_error(self):
        with self.assertRaises(RuntimeError):
            worktrees.create(self.root, "t5", "bead/t5", "no-such-ref")

    def test_cli_create_cleanup_and_error(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(0, worktrees.main(["create", "--repository", str(self.root), "t6", "bead/t6"]))
            self.assertEqual(1, worktrees.main(["create", "--repository", str(self.root), "../x", "b"]))
            self.assertEqual(0, worktrees.main(["cleanup", "--repository", str(self.root), "t6"]))
            self.assertEqual(0, worktrees.main(["cleanup", "--repository", str(self.root), "t6"]))
        self.assertIn(str(self.worktrees / "t6"), out.getvalue())
        self.assertIn("error: invalid track-id '../x'", err.getvalue())


class WorkspaceWorktreeTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = make_workspace(Path(directory.name).resolve())
        self.child = self.root / "services/api"

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return worktrees.main(list(argv))

    def test_child_worktree_lives_under_workspace_and_shares_child_git(self):
        self.assertEqual(0, self.run_main("create", "--repository", str(self.child), "t1", "feat/x-t1", "main"))
        path = self.root / ".planning/worktrees/t1"
        self.assertTrue(path.is_dir())
        self.assertEqual(self.child / ".git", Path(git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")))
        self.assertEqual("feat/x-t1", git(path, "rev-parse", "--abbrev-ref", "HEAD"))
        self.assertEqual(0, self.run_main("cleanup", "--repository", str(self.child), "t1"))
        self.assertFalse(path.exists())

    def test_child_escaping_track_id_is_refused(self):
        self.assertEqual(1, self.run_main("create", "--repository", str(self.child), "../x", "feat/x", "main"))

    def test_parent_repository_keeps_its_own_path(self):
        base = git(self.root, "rev-parse", "--abbrev-ref", "HEAD")
        self.assertEqual(0, self.run_main("create", "--repository", str(self.root), "t2", "feat/p-t2", base))
        self.assertTrue((self.root / ".planning/worktrees/t2").is_dir())

    def test_two_tracks_on_one_child_are_two_worktrees_on_different_branches(self):
        self.assertEqual(0, self.run_main("create", "--repository", str(self.child), "t1", "feat/x-t1", "main"))
        self.assertEqual(0, self.run_main("create", "--repository", str(self.child), "t2", "feat/x-t2", "main"))
        for track, branch in (("t1", "feat/x-t1"), ("t2", "feat/x-t2")):
            path = self.root / ".planning/worktrees" / track
            self.assertTrue(path.is_dir())
            self.assertEqual(branch, git(path, "rev-parse", "--abbrev-ref", "HEAD"))

    def test_repository_may_be_a_linked_worktree_of_the_child(self):
        self.assertEqual(0, self.run_main("create", "--repository", str(self.child), "t1", "feat/x-t1", "main"))
        linked = self.root / ".planning/worktrees/t1"
        self.assertEqual(0, self.run_main("create", "--repository", str(linked), "t3", "feat/x-t3", "main"))
        path = self.root / ".planning/worktrees/t3"
        self.assertTrue(path.is_dir())
        self.assertEqual(self.child / ".git", Path(git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")))

    def test_cleanup_of_a_missing_child_worktree_removes_nothing(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = worktrees.main(["cleanup", "--repository", str(self.child), "missing"])
        self.assertEqual(0, code)
        self.assertIn("nothing to remove", out.getvalue())


if __name__ == "__main__":
    unittest.main()
