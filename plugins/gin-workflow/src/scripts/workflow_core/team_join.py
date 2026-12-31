"""`gin team join`: the member steps of a team repository in one call; what is left is for a person.

Steps run in a fixed order and none stops the next: member, beads_store, hook, host_cli, beads_sync, then the failing
checks of the team doctor that no step above already reported. Join writes no tracked file, never replaces a Beads store,
and never runs a login."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any, Mapping

from . import team_beads, team_init, workspace
from .checkout import main_checkout
from .executables import bd_version_problem, tool
from .hosts import adapter
from .team import TeamConfig, TeamError, current_member, git_email

# the doctor checks a failing person step already speaks for
_COVERS = {
    "member": ("member",),
    "beads_store": ("bd_version", "beads_remote"),
    "hook": ("hook",),
    "host_cli": ("host_cli",),
    "beads_sync": ("beads_remote",),
}


def _quote(completed: subprocess.CompletedProcess) -> str:
    return (completed.stderr or completed.stdout or "").strip() or f"exit {completed.returncode}"


def _beads_store(root: Path, remote: str) -> tuple[bool, str | None]:
    """(done, person step action): the Beads store exists and its `origin` is the team remote."""
    store = main_checkout(root) / ".beads"
    try:
        if not store.is_dir():
            problem = bd_version_problem(root)
            if problem:
                return False, problem
            argv = ["init", "--remote", remote, "--non-interactive", "--skip-agents"]
            done = team_beads._bd(root, argv, timeout=team_beads.DOLT_TIMEOUT)
            if done.returncode != 0:
                return False, f"`bd {' '.join(argv)}` failed: {_quote(done)}"
            return True, None
        listed = team_beads._bd(root, ["dolt", "remote", "list", "--json"], timeout=team_beads.DOLT_TIMEOUT)
        if listed.returncode != 0:
            return False, f"`bd dolt remote list` failed: {_quote(listed)}"
        try:
            remotes = json.loads(listed.stdout or "[]")
        except ValueError:
            return False, "`bd dolt remote list --json` did not print JSON"
        origin = next((item for item in remotes if isinstance(item, dict) and item.get("name") == "origin"), None)
        if origin is None:
            added = team_beads._bd(root, ["dolt", "remote", "add", "origin", remote], timeout=team_beads.DOLT_TIMEOUT)
            if added.returncode != 0:
                return False, f"`bd dolt remote add origin {remote}` failed: {_quote(added)}"
            return True, None
        if str(origin.get("url", "")).rstrip("/") == remote.rstrip("/"):
            return True, None
        return False, (f"{store} has its Beads remote origin at {origin.get('url')}, not {remote}; join changed "
                       f"nothing. To use the team remote, run `bd dolt remote remove origin` and "
                       f"`bd dolt remote add origin {remote}`")
    except TeamError as error:
        return False, str(error)


def _hook(root: Path) -> tuple[bool, str | None]:
    located = workspace.locate(root).workspace
    targets: list[tuple[str, Path]] = [(".", root)]
    if located is not None:
        targets += [(repo.path, located.checkout(repo)) for repo in located.repos
                    if workspace.skip_reason(located, repo) is None]
    problems = []
    for label, target in targets:
        where = "" if label == "." else f"{label}: "
        try:
            result = team_init.install_hook(target)
        except (OSError, subprocess.CalledProcessError) as error:
            problems.append(f"{where}the commit-msg hook cannot be installed: {error}")
            continue
        if result["status"] == "missing":
            command = "gin team init" if label == "." else "gin team init --all-repos"
            problems.append(f"{where}the lead runs `{command}` and commits {team_init.HOOK}")
        elif result["status"] == "occupied":
            problems.append(f"{where}{result['path']} holds another commit-msg hook; chain "
                            f"{team_init.HOOK} from it, or move it aside and run `gin team hooks`")
    return not problems, "; ".join(problems) or None


def _host(root: Path, team: TeamConfig) -> tuple[bool, str | None]:
    host = adapter(team.host)
    if team_init._ok(host.auth_check_argv(root), root):
        return True, None
    if tool(host.executable, root) is None:
        return False, f"install {host.executable} (or re-run the bootstrap script)"
    return False, f"run {host.login_fix}"


def _sync(root: Path) -> tuple[bool, str | None]:
    try:
        team_beads.sync(root)
    except (team_beads.SyncConflict, TeamError) as error:
        return False, str(error)
    return True, None


def join(root: Path, team: TeamConfig, config: Mapping[str, Any]) -> dict[str, Any]:
    """Run the member steps; `{"status", "member", "done", "steps"}` with a step per thing a person must do."""
    done: list[str] = []
    steps: list[dict[str, str]] = []

    def record(check: str, result: tuple[bool, str | None]) -> bool:
        ok, action = result
        if ok:
            done.append(check)
        else:
            steps.append({"check": check, "action": action or check})
        return ok

    member = current_member(root, team)
    email = git_email(root)
    record("member", (member is not None,
                      f"add {email or '<unset>'} to team.members (ask the lead), or fix git config user.email"))
    store_ok = False
    if team.beads_remote:
        store_ok = record("beads_store", _beads_store(root, team.beads_remote))
    if team.commit_convention != "none":
        record("hook", _hook(root))
    record("host_cli", _host(root, team))
    if team.beads_remote and store_ok:
        record("beads_sync", _sync(root))

    covered = {name for step in steps for name in _COVERS.get(step["check"], ())}
    report = team_init.doctor_report(root, team, config)
    failing = [name for name, ok in report["checks"].items() if not ok]
    for name, action in zip(failing, report["actions"]):
        if name not in covered:
            steps.append({"check": name, "action": action})
    return {"status": "steps_left" if steps else "ready", "member": member.email if member else None,
            "done": done, "steps": steps}
