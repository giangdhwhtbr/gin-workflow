"""Shared helpers for team-mode tests: a git repository with a team config and fake host CLIs on PATH."""

from __future__ import annotations

import atexit
import contextlib
import functools
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

LAUNCHER = SCRIPTS / "gin"

TEAM = """team:
  host: {host}
  members:
    an@corp.com: {{roles: [ba], login: an-ba}}
    binh@corp.com: {{roles: [be_lead, be_dev], login: binh-dev}}
    chi@corp.com: {{roles: [fe_lead, fe_dev], login: chi-fe}}
    dung@corp.com: {{roles: [qe], login: dung-qe}}
    em@corp.com: {{roles: [be_dev], login: em-dev}}
  areas:
    backend: {{paths: ["services/**", "tests/services/**"], lead: be_lead, roles: [be_dev]}}
    frontend: {{paths: ["web/**"], lead: fe_lead, roles: [fe_dev]}}
  approvals:
    requirement_confirmed: [ba, be_lead, fe_lead]
    plan_approved: area_lead
    ship: [qe]
"""

PLAN = """# Plan: Login

## Tasks

### Track 1: API
**Metadata:**
- Area: backend
- Owner: em@corp.com
- Lane: api

**Files:**
- Create: `services/auth/login.py`
- Test: `tests/services/test_login.py:1-40`

### Track 2: Form
**Metadata:**
- Area: frontend
- Owner: chi@corp.com
- Lane: web

**Files:**
- Modify: `web/login.tsx:10-20`

## Integration
- Branch: feat/login
"""

FAKE = """#!{python}
import json, sys
from pathlib import Path
here = Path(sys.argv[0]).resolve().parent
with open(here / "calls.log", "a", encoding="utf-8") as log:
    log.write(json.dumps([Path(sys.argv[0]).stem, *sys.argv[1:]]) + "\\n")
rules = json.loads((here / (Path(sys.argv[0]).stem + ".json")).read_text(encoding="utf-8"))
argv = sys.argv[1:]
best = None
for rule in rules:
    prefix = rule["argv"]
    if argv[:len(prefix)] == prefix and (best is None or len(prefix) > len(best["argv"])):
        best = rule
if best is None:
    sys.stderr.write("fake: no rule for " + " ".join(argv) + "\\n")
    sys.exit(1)
out = best.get("stdout", "")
sys.stdout.write(out if isinstance(out, str) else json.dumps(out))
sys.stderr.write(best.get("stderr", ""))
sys.exit(best.get("exit", 0))
"""

BD_FAKE = """#!{python}
import json, subprocess, sys
from pathlib import Path
here = Path(sys.argv[0]).resolve().parent
argv = sys.argv[1:]
with open(here / "calls.log", "a", encoding="utf-8") as log:
    log.write(json.dumps(["bd", *argv]) + "\\n")
cfg = json.loads((here / "bd.json").read_text(encoding="utf-8"))
store = Path.cwd() / ".beads"
remotes_file = store / "remotes.json"


def fail(message, code=1):
    sys.stderr.write(message + "\\n")
    sys.exit(code)


def remotes():
    return json.loads(remotes_file.read_text(encoding="utf-8")) if remotes_file.is_file() else []


if argv == ["--version"]:
    print("bd version " + cfg["version"] + " (fake)")
elif argv[:1] == ["init"]:
    if cfg.get("init_exit"):
        fail(cfg.get("init_stderr", "init failed"), cfg["init_exit"])
    (store / "hooks").mkdir(parents=True)
    given = argv[argv.index("--remote") + 1] if "--remote" in argv else None
    remotes_file.write_text(json.dumps([{{"name": "origin", "url": given}}] if given else []), encoding="utf-8")
    subprocess.run(["git", "config", "core.hooksPath", ".beads/hooks"], check=True)
elif argv[:3] == ["dolt", "remote", "list"]:
    if not store.is_dir():
        fail("no beads store")
    found = remotes()
    if "--json" in argv:
        print(json.dumps([{{**item, "status": "ok"}} for item in found]))
    else:
        print("".join(item["name"] + " " + item["url"] + "\\n" for item in found) or "No remotes configured.")
elif argv[:3] == ["dolt", "remote", "add"]:
    remotes_file.write_text(json.dumps([*remotes(), {{"name": argv[3], "url": argv[4]}}]), encoding="utf-8")
elif argv[:3] == ["dolt", "remote", "remove"]:
    remotes_file.write_text(json.dumps([r for r in remotes() if r["name"] != argv[3]]), encoding="utf-8")
elif argv[:2] in (["dolt", "pull"], ["dolt", "push"]):
    if cfg.get("sync_exit"):
        fail(cfg.get("sync_stderr", "sync failed"), cfg["sync_exit"])
else:
    fail("fake: no rule for " + " ".join(argv))
"""


@functools.lru_cache(maxsize=None)
def beads_seed(prefix: str = "t") -> Path:
    """A `.beads` directory initialised once per prefix; `bd init` costs about 3 s, a copy a few ms."""
    seed = Path(tempfile.mkdtemp(prefix="beads-seed-"))
    atexit.register(shutil.rmtree, seed, ignore_errors=True)
    subprocess.run(["git", "init", "-q"], cwd=seed, check=True)
    subprocess.run(["bd", "init", "--prefix", prefix, "-q"], cwd=seed, check=True, capture_output=True,
                   stdin=subprocess.DEVNULL, timeout=60)
    return seed / ".beads"


def init_beads(root: Path, prefix: str = "t") -> None:
    """The `.beads` directory `bd init --prefix <prefix> -q` creates, copied from the seed (not the CLAUDE.md,
    AGENTS.md, .claude and .agents files or the .git/info/exclude entries bd init also writes)."""
    shutil.copytree(beads_seed(prefix), Path(root) / ".beads")


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def make_team_repo(root: Path, *, email: str = "binh@corp.com", host: str = "github", team: str | None = None,
                   extra: str = "") -> Path:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", email)
    git(root, "config", "user.name", "T")
    origin = {"gitlab": "https://gitlab.corp.com/group/app.git"}.get(host, "git@github.com:org/app.git")
    git(root, "remote", "add", "origin", origin)
    (root / ".agent-workflow").mkdir()
    body = TEAM.format(host=host) if team is None else team
    (root / ".agent-workflow/config.yaml").write_text(f"schema_version: '2.7'\n{extra}{body}", encoding="utf-8")
    return root


def write(root: Path, relative: str, text: str) -> Path:
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def fake_cli(bin_dir: Path, name: str, rules: list | dict, script: str = FAKE) -> Path:
    """An executable `name` on `bin_dir` answering by longest argv prefix; every call is logged to calls.log."""
    bin_dir = Path(bin_dir)
    bin_dir.mkdir(parents=True, exist_ok=True)
    (bin_dir / f"{name}.json").write_text(json.dumps(rules), encoding="utf-8")
    if os.name == "nt":
        # an .exe, as pip.exe is built: pip's launcher runs the zip appended to it with the #! Python. A .cmd would
        # not do: cmd.exe ends an argument at its first newline, so a multi-line --body never reached the fake.
        path = bin_dir / f"{name}.exe"
        if not path.is_file():  # the same bytes for every name; the rules are in the .json
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("__main__.py", script.format(python=sys.executable))
            python = f'"{sys.executable}"' if " " in sys.executable else sys.executable
            launcher = Path(importlib.util.find_spec("pip").origin).parent / "_vendor/distlib/t64.exe"
            path.write_bytes(launcher.read_bytes() + f"#!{python}\n".encode() + archive.getvalue())
        return path
    path = bin_dir / name
    path.write_text(script.format(python=sys.executable), encoding="utf-8")
    path.chmod(0o755)
    return path


def fake_bd(bin_dir: Path, *, version: str = "1.3.4", **settings: object) -> Path:
    """A stateful `bd`: `init --remote` makes `.beads/` in its working directory and points git hooks at
    `.beads/hooks`, `dolt remote list|add|remove` act on `.beads/remotes.json`, `dolt pull|push` succeed. Settings:
    init_exit/init_stderr, sync_exit/sync_stderr. Every call is logged to calls.log (see `calls`)."""
    return fake_cli(bin_dir, "bd", {"version": version, **settings}, script=BD_FAKE)


def calls(bin_dir: Path) -> list[list[str]]:
    log = Path(bin_dir) / "calls.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def path_with(bin_dir: Path) -> dict[str, str]:
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}


def gh_pr(url: str = "https://github.com/org/app/pull/7", *, state: str = "MERGED", author: str = "an-ba",
          reviews: list[tuple[str, str, str]] = (), files: list[str] = (), head: str = "h" * 40,
          body: str = "") -> dict:
    return {
        "url": url, "state": state, "mergeCommit": {"oid": "m" * 40} if state == "MERGED" else None,
        "headRefOid": head, "author": {"login": author},
        "reviews": [{"author": {"login": login}, "state": review_state, "commit": {"oid": commit}}
                    for login, review_state, commit in reviews],
        "files": [{"path": item} for item in files], "body": body,
    }


def gitea_pr(number: int = 5, *, merged: bool = True, state: str = "", author: str = "an-ba", head: str = "h" * 40,
             body: str = "", branch: str = "feat/x", html_url: str = "") -> dict:
    """The JSON of `GET repos/{owner}/{repo}/pulls/{index}` (a merged PR is `closed` with `merged: true`)."""
    return {
        "number": number, "state": state or ("closed" if merged else "open"), "merged": merged,
        "merge_commit_sha": "m" * 40 if merged else None, "head": {"sha": head, "ref": branch},
        "user": {"login": author}, "body": body, "html_url": html_url,
    }


def run_cli(root: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(LAUNCHER), *args, "--repository", str(root)], cwd=root, text=True,
                          capture_output=True, env={**os.environ, **(env or {})}, check=False)


def run_cli_in_process(root: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    """What `run_cli` returns, without starting an interpreter (about 0.4 s a call): `gin <args> --repository <root>`
    through `workflow_core.cli.main`, run from `root` with `env` added to the environment."""
    from workflow_core import cli, executables

    out, err = io.StringIO(), io.StringIO()
    executables.clear_cache()
    with mock.patch.dict(os.environ, env or {}), contextlib.chdir(root), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main([*args, "--repository", str(root)])
        except SystemExit as error:  # argparse exits 2 on a usage error
            code = error.code if isinstance(error.code, int) else 0 if error.code is None else 1
    return subprocess.CompletedProcess(list(args), code, out.getvalue(), err.getvalue())
