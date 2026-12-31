"""gin-team.sh against stub tools on a PATH that holds only a temp folder."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="WSL Ubuntu script")

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "bootstrap" / "gin-team.sh"
# system utilities the script calls itself
UTILITIES = ["bash", "awk", "sed", "grep", "sort", "head", "uname", "id", "mktemp", "rm", "mkdir", "cat"]
# every stub records its call here, so a dry run can prove it installed nothing
STUB = '#!/bin/sh\necho "$0 $*" >> "$STUB_LOG"\n%s\n'


def make_bin(tmp_path, tools, python="3.12"):
    """Temp bin/ with utility links and stubs; `tools` names the stubs that exist."""
    bin_dir = tmp_path / "bin"
    shutil.rmtree(bin_dir, ignore_errors=True)
    bin_dir.mkdir()
    for name in UTILITIES:
        found = shutil.which(name)
        assert found, name
        (bin_dir / name).symlink_to(found)
    bodies = {
        "python3": f'echo {python}',
        "bd": 'echo "bd version 1.3.4"',
        "claude": 'echo "cwd $PWD" >> "$STUB_LOG"; echo gin-workflow-marketplace gin@gin-workflow-marketplace',
    }
    for name in tools:
        stub = bin_dir / name
        stub.write_text(STUB % bodies.get(name, "echo stub 1.0"))
        stub.chmod(0o755)
    return bin_dir


def run(tmp_path, tools, *args, cwd=None, python="3.12", **kwargs):
    bin_dir = make_bin(tmp_path, tools, python)
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    log = tmp_path / "calls.log"
    log.write_text("")
    env = {"PATH": str(bin_dir), "HOME": str(home), "STUB_LOG": str(log)}
    result = subprocess.run(
        [str(bin_dir / "bash"), str(SCRIPT), *args],
        env=env, cwd=cwd or tmp_path, capture_output=True, text=True, **kwargs,
    )
    return result, log.read_text()


def team_repo(tmp_path, host):
    repo = tmp_path / "repo"
    (repo / ".agent-workflow").mkdir(parents=True)
    (repo / ".agent-workflow" / "config.yaml").write_text(f"project:\n  name: x\nteam:\n  enabled: true\n  host: {host}\n")
    return repo


BASE = ["apt-get", "sudo"]
ALL = BASE + ["python3", "git", "curl", "bd", "claude", "gh", "glab", "unzip", "aws"]


def test_nothing_present_lists_every_install(tmp_path):
    repo = team_repo(tmp_path, "github")
    result, calls = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert result.returncode == 0, result.stderr
    for tool in ("python3", "git", "bd", "gh", "claude"):
        assert f"install: {tool} " in result.stdout
    assert "present:" not in result.stdout
    assert calls == ""


def test_all_present_installs_nothing(tmp_path):
    repo = team_repo(tmp_path, "github")
    result, calls = run(tmp_path, ALL, "--dry-run", "--yes", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "install:" not in result.stdout
    assert "present: bd" in result.stdout
    assert "Steps left for you:" in result.stdout
    assert "/gin:team-setup" in result.stdout
    assert "open a new terminal" not in result.stdout


def test_host_from_team_config(tmp_path):
    repo = team_repo(tmp_path, "gitlab")
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert "install: glab " in result.stdout
    assert "install: gh " not in result.stdout


def test_codecommit_uses_the_aws_zip(tmp_path):
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", "--host", "codecommit")
    assert re.search(r"install: aws \(awscli-exe-linux-(x86_64|aarch64)\.zip\)", result.stdout)
    assert "install: unzip " in result.stdout


def test_outside_a_repository_without_host(tmp_path):
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes")
    assert "no host CLI" in result.stdout
    assert "clone your team repository, then run this script again inside it" in result.stdout
    assert "install: gh " not in result.stdout


def test_gitea_leaves_gt_to_the_person(tmp_path):
    repo = team_repo(tmp_path, "gitea")
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert "install gt, Gitea's CLI (Gitea 28 or later)" in result.stdout
    assert "log in to gitea: gt auth login --host <instance URL>" in result.stdout
    present, _ = run(tmp_path, BASE + ["gt"], "--dry-run", "--yes", cwd=repo)
    assert "present: gt" in present.stdout
    assert "install gt," not in present.stdout


def test_wording_matches_the_powershell_script(tmp_path):
    repo = team_repo(tmp_path, "github")
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert "install: git (apt package git)" in result.stdout
    assert "open a new terminal, so the new PATH applies" in result.stdout
    assert "log in to github: gh auth login" in result.stdout
    assert "in Claude Code, run /gin:team-setup" in result.stdout
    none, _ = run(tmp_path, BASE, "--dry-run", "--yes")
    assert "no host CLI: not in a team repository and --host was not given" in none.stdout


def test_old_python_stops(tmp_path):
    result, _ = run(tmp_path, BASE + ["python3"], "--dry-run", "--yes", python="3.10")
    assert result.returncode == 1
    assert "older than 3.11: use Ubuntu 24.04 or later in WSL" in result.stderr


def test_no_terminal_without_yes_stops(tmp_path):
    result, calls = run(tmp_path, BASE, start_new_session=True)
    assert result.returncode == 1
    assert "rerun with --yes" in result.stderr
    assert calls == ""


def test_unknown_option_and_bad_host_exit_2(tmp_path):
    assert run(tmp_path, BASE, "--nope")[0].returncode == 2
    assert run(tmp_path, BASE, "--host", "svn")[0].returncode == 2


def test_second_run_prints_the_same(tmp_path):
    repo = team_repo(tmp_path, "github")
    first, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    second, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert first.stdout == second.stdout


def test_min_bd_matches():
    core = (ROOT / "plugins/gin-workflow/src/scripts/workflow_core/executables.py").read_text()
    expected = re.search(r'^MIN_BD = "([^"]+)"', core, re.M).group(1)
    assert f'MIN_BD="{expected}"' in SCRIPT.read_text()


def test_marketplace_matches():
    name = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())["name"]
    assert f'MARKETPLACE="{name}"' in SCRIPT.read_text()


def test_plugin_checks_run_in_the_repository(tmp_path):
    repo = team_repo(tmp_path, "github").resolve()
    other = tmp_path / "elsewhere"
    other.mkdir()
    result, calls = run(tmp_path, BASE + ["claude"], "--dry-run", "--yes", "--repository", str(repo), cwd=other)
    assert result.returncode == 0, result.stderr
    assert f"cwd {repo}" in calls
    assert f"cwd {other}" not in calls


def test_repository_without_config_stops(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", "--repository", str(empty))
    assert result.returncode == 1
    assert "pass the path of a team repository" in result.stderr


def test_host_comment_is_stripped(tmp_path):
    repo = team_repo(tmp_path, "gitlab # our host")
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert result.returncode == 0, result.stderr
    assert "install: glab " in result.stdout


def test_empty_team_host_says_so(tmp_path):
    repo = team_repo(tmp_path, "")
    result, _ = run(tmp_path, BASE, "--dry-run", "--yes", cwd=repo)
    assert "no host CLI: team.host is not set in" in result.stdout
    assert "and --host was not given" in result.stdout
