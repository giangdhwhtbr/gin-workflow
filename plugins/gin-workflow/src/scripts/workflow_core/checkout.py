"""Where a repository's local, untracked workflow state lives."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess


def main_checkout(repo: Path) -> Path:
    """The repository's main checkout, also when `repo` is one of its linked worktrees."""
    try:
        done = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=repo,
                              text=True, capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return repo
    if done.returncode != 0:
        return repo
    common = Path(done.stdout.strip())
    if common.name == ".git":
        return common.parent.resolve()
    # The git dir lives outside the checkout (a submodule's .git/modules/<x>): its core.worktree, relative to the
    # git dir, names the main checkout. `git worktree list` reports the git dir there instead. Without one (a bare
    # repository, a plain --separate-git-dir) git records no main checkout, so `repo` stays.
    try:
        config = subprocess.run(["git", "config", "--file", str(common / "config"), "--get", "core.worktree"],
                                cwd=repo, text=True, capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return repo
    worktree = config.stdout.strip()
    return (common / worktree).resolve() if config.returncode == 0 and worktree else repo


@dataclass(frozen=True)
class Worktree:
    path: Path
    branch: str


def _inside(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
    except ValueError:
        return False
    return True


def worktrees(repo: Path) -> list[Worktree]:
    """Git worktrees inside the repository (`.planning/worktrees`, harness-native ones too) with their branch."""
    try:
        listed = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=repo, text=True,
                                capture_output=True, check=False, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return []
    if listed.returncode != 0:
        return []
    base = Path(os.path.realpath(repo))
    found: list[Worktree] = []
    path: Path | None = None
    branch = ""
    for line in listed.stdout.splitlines() + [""]:
        if line.startswith("worktree "):
            path, branch = Path(os.path.realpath(line[len("worktree "):])), ""
        elif line.startswith("branch "):
            branch = line[len("branch "):].removeprefix("refs/heads/")
        elif not line and path is not None:
            if path != base and _inside(path, base):
                found.append(Worktree(path, branch))
            path = None
    return found
