"""Git host facade: one `PrInfo` view of a pull/merge request, fetched by the adapter of `team.host`
(`workflow_core.hosts`)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from typing import Any
from .executables import tool


class HostUnavailable(Exception):
    """The host CLI is missing, unauthenticated, or unreachable: exit 2, nothing recorded."""


class HostCliMissing(HostUnavailable):
    """The host CLI is not installed."""


@dataclass(frozen=True)
class PrInfo:
    url: str
    state: str                              # open | merged | closed
    merged: bool
    merge_commit: str
    head_sha: str
    author: str
    approvals: tuple[tuple[str, str], ...]  # (login, commit the approval was made on; "" when unknown)
    files: tuple[str, ...]
    body: str = ""
    approval_note: str = ""                 # why approvals carry no commit (GitLab), shown when none count


def _run(host: str, argv: list[str], cwd: Path) -> Any:
    """Run the host's CLI with `argv` and parse its JSON; adapters call it as `team_host._run` so tests can patch it."""
    from .hosts import adapter

    spec = adapter(host)
    name, fix = spec.executable, spec.login_fix
    executable = tool(name, cwd)
    if executable is None:
        raise HostCliMissing(f"{name} is not installed; install it, then run {fix}")
    try:
        completed = subprocess.run([executable, *argv], cwd=cwd, text=True, capture_output=True, check=False,
                                   timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        raise HostUnavailable(f"{name} failed: {error}") from error
    if completed.returncode in spec.auth_exit_codes:
        raise HostUnavailable(f"{name} is not logged in: run {fix}")
    if completed.returncode != 0:
        raise HostUnavailable(f"{name} {argv[0]} failed: {completed.stderr.strip()} (check `{fix}`)")
    try:
        return json.loads(completed.stdout or "null")
    except json.JSONDecodeError as error:
        raise HostUnavailable(f"{name} returned non-JSON output") from error


def fetch_pr(url: str, host: str, cwd: Path) -> PrInfo:
    from .hosts import adapter

    return adapter(host).fetch_pr(url, cwd)


def merged_with_text(host: str, text: str, cwd: Path) -> list[PrInfo]:
    """Merged PRs/MRs whose description mentions `text` (url, body, merge commit only)."""
    from .hosts import adapter

    return adapter(host).merged_with_text(text, cwd)


def prs_for_branch(host: str, branch: str, cwd: Path) -> list[PrInfo]:
    """Every PR/MR of any state from `branch`, newest first (url, state, merge commit, head sha only)."""
    from .hosts import adapter

    return adapter(host).prs_for_branch(branch, cwd)


def pr_for_branch(host: str, branch: str, cwd: Path) -> PrInfo | None:
    """The one PR/MR of `branch` every caller works with: an open one, else the one whose head is the local tip of
    `branch`, else the newest; None when the branch has none."""
    found = prs_for_branch(host, branch, cwd)
    if len(found) < 2:
        return found[0] if found else None
    for pull in found:
        if pull.state == "open":
            return pull
    tip = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=cwd, text=True,
                         capture_output=True, check=False).stdout.strip()
    return next((pull for pull in found if tip and pull.head_sha == tip), found[0] if found else None)
