"""`gin orchestrate` in a workspace and with the SDD layout. In a workspace each track's `Repo:` and `Reads:` go into
its bead description and its `Repo:` into its route; outside team mode a child track gets the child's `feat/<topic>`
and a worktree under the parent, and in team mode the parent's `feat/<topic>` is pushed. With the SDD layout the plan
is the change's `04-plan.md`, the epic is reused, and each track bead gets `--spec-id` and `req:` labels. Each test
runs in a temporary git repository; every `origin` is a local bare repository."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import TEAM, calls, fake_cli, init_beads, path_with  # noqa: E402
from tests.review_ledger.test_sequential_tracks import remove_repository  # noqa: E402
from workflow_core import orchestrate, tasks  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from workflow_core.lifecycle_cli import _get_event_store  # noqa: E402

CLI = SCRIPTS / "gin"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}
PLAN_PATH = ".planning/plans/2026-11-29-demo.md"
SPEC_PATH = ".planning/specs/2026-11-29-demo-design.md"
PR_URL = "https://github.com/org/app/pull/7"
ROLES = """routing:
  roles:
    backend:
      preferred: [main_harness]
    qa:
      preferred: [main_harness]
"""
SPEC = """# Demo feature

Workflow: demo
Kind: technical

## Goal and scope

An API and its docs.
"""
WORKSPACE = """workspace:
  repos:
    - path: services/api
      url: git@example.com:org/api.git
      default_branch: main
      shape: backend
    - path: libs/shared
      url: git@example.com:org/shared.git
      default_branch: main
      shape: library
"""
CHILDREN = {"services/api": "api", "libs/shared": "shared"}


def track(number: int, title: str, path: str, *, dependencies: str = "none", meta: str = "",
          role: str = "backend") -> str:
    return f"""### Track {number}: {title}

- **Dependencies**: {dependencies}
{meta}- **Files**:
  - Create `{path}`
- **Provider role**: `{role}`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Acceptance criteria**: {title.lower()} tests pass.
"""


DOCS = track(1, "Docs", "docs/api.md")
API = track(2, "API", "services/api/src/app.py", dependencies="Track 1",
            meta="- Repo: services/api\n- Reads: libs/shared\n")
TEAM_DOCS = track(1, "Docs", "services/docs.md", meta="- Area: backend\n- Owner: em@corp.com\n- Lane: docs\n")
TEAM_API = track(2, "API", "services/api/src/app.py",
                 meta="- Area: backend\n- Owner: em@corp.com\n- Lane: api\n- Repo: services/api\n"
                      "- Reads: libs/shared\n")


def plan_text(*tracks: str) -> str:
    strategy = "```yaml\nexecution_strategy:\n  mode: direct\n  workers:\n    mode: sequential\n```\n"
    return f"# Plan: Demo\n\n{strategy}\n## Tasks\n\n" + "\n".join(tracks) + "\n## Integration\n"


def git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def gin(root: Path, *argv: str) -> None:
    done = subprocess.run([sys.executable, str(CLI), *argv], cwd=root, env=ENV, text=True, capture_output=True)
    assert done.returncode == 0, done.stdout + done.stderr


def make_repo(root: Path, config: str, *sets: str) -> None:
    """A git repository with gin set up, `config` appended to its configuration, and the spec committed."""
    (root / ".claude").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    git(root, "commit", "-q", "--allow-empty", "-m", "init")
    gin(root, "setup", "init", "--harness", "claude", "--non-interactive", "--approve",
        *(arg for value in sets for arg in ("--set", value)))
    with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as file:
        file.write(config)
    gin(root, "setup", "refresh")


def make_workspace(directory: Path, team: bool, *sets: str) -> None:
    """`directory/ws`, a workspace whose children are cloned, and `directory/remotes`, the bare repository each
    of them has as `origin`. Outside team mode the parent has the spec's `feat/demo`."""
    remotes = directory / "remotes"
    remotes.mkdir(parents=True)
    for name in ("parent", *CHILDREN.values()):
        git(directory, "init", "-q", "--bare", "-b", "main", str(remotes / f"{name}.git"))
    root = directory / "ws"
    make_repo(root, ROLES + "project:\n  worktree: never\n" + WORKSPACE, *sets)
    if team:  # after setup refresh, as the team tests do, so the markdown backend stays the effective one
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as file:
            file.write(TEAM.format(host="github"))
    (root / SPEC_PATH).parent.mkdir(parents=True)
    (root / SPEC_PATH).write_text(SPEC, encoding="utf-8")
    (root / ".gitignore").write_text("".join(f"{path}/\n" for path in CHILDREN), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "spec")
    git(root, "remote", "add", "origin", str(remotes / "parent.git"))
    git(root, "push", "-q", "origin", "main")
    if not team:
        git(root, "branch", "feat/demo")
    for path, name in CHILDREN.items():
        child = root / path
        git(directory, "clone", "-q", str(remotes / f"{name}.git"), str(child))
        git(child, "config", "user.email", "t@t")
        git(child, "config", "user.name", "t")
        git(child, "commit", "-q", "--allow-empty", "-m", f"{name} base")
        git(child, "push", "-q", "origin", "main")


def tree(root: Path) -> dict[str, tuple[int, int]]:
    """Every file under `root` with its size and modification time, `.git` included, except the Beads store and
    lock files: a read of the event log or of the markdown store creates its lock file."""
    return {path.relative_to(root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in sorted(root.rglob("*")) if path.is_file() and path.suffix != ".lock"
            and ".beads" not in path.relative_to(root).parts}


class Base(unittest.TestCase):
    """The helpers every class shares; `self.root` is the repository the command runs in."""

    def orchestrate(self, *argv: str, plan: str = PLAN_PATH, workflow: str = "demo") -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["orchestrate", "--plan", plan, "--workflow-id", workflow, *argv, "--format", "json",
                             "--repository", str(self.root)])
        try:
            return code, json.loads(out.getvalue())
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out.getvalue()}{err.getvalue()}") from None

    def write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def beads(self) -> list[dict]:
        found = tasks.query(self.root, ["list", "--all", "--limit", "0"])
        self.assertIsInstance(found, list)
        return found

    def bead(self, bead_id: str) -> dict:
        return next(bead for bead in self.beads() if bead["id"] == bead_id)

    def manifest(self, payload: dict) -> dict[str, dict]:
        """The routes of the assignment manifest by task id."""
        import yaml

        data = yaml.safe_load((self.root / payload["manifest"]).read_text(encoding="utf-8"))
        return {entry["task_id"]: entry for entry in data["assignments"]}

    def events(self, event_type: str) -> list:
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        return [event for event in (WorkflowEventStore(path).read_all() if path.is_file() else [])
                if event.event_type == event_type]


class WorkspaceBase(Base):
    """One workspace per test, copied with its bare remotes from a template built once per class."""

    team, email, backend = False, "t@t", "markdown"

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        cls.template = Path(cls._templates.name) / "case"
        make_workspace(cls.template, cls.team, *(("providers.task_tracking=beads",) if cls.backend == "beads" else ()))

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        case = Path(self._directory.name) / "case"
        shutil.copytree(self.template, case, symlinks=True)
        self.root, self.remotes = case / "ws", case / "remotes"
        git(self.root, "remote", "set-url", "origin", str(self.remotes / "parent.git"))
        for path, name in CHILDREN.items():
            git(self.root / path, "remote", "set-url", "origin", str(self.remotes / f"{name}.git"))
        git(self.root, "config", "user.email", self.email)
        if self.backend == "beads":
            init_beads(self.root)
        self.beads()  # the markdown store writes its .gitignore and lock file on its first read

    def child(self, path: str = "services/api") -> Path:
        return self.root / path

    def remote_head(self, name: str, branch: str) -> str:
        return git(self.remotes / f"{name}.git", "rev-parse", f"refs/heads/{branch}")

    def advance(self, name: str) -> str:
        """A commit pushed to the bare repository `name` from another clone, so the workspace's clone has not seen
        it; its id."""
        other = self.root.parent / f"other-{name}"
        git(self.root.parent, "clone", "-q", str(self.remotes / f"{name}.git"), str(other))
        git(other, "commit", "-q", "--allow-empty", "-m", "later")
        git(other, "push", "-q", "origin", "main")
        return git(other, "rev-parse", "HEAD")


class SoloWorkspaceTests(WorkspaceBase):

    def ready(self, *tracks: str, worktree: str = "never") -> None:
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace("worktree: never", f"worktree: {worktree}"),
                          encoding="utf-8")
        self.write(PLAN_PATH, plan_text(*(tracks or (DOCS, API))))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["record", "plan-approved", "--evidence", PLAN_PATH, "--workflow-id", "demo",
                             "--actor", "t@t", "--repository", str(self.root)])
        self.assertEqual(0, code)

    def orchestrate(self, *argv: str, **options: str) -> tuple[int, dict]:
        return super().orchestrate(*argv, "--actor", "t@t", **options)

    def test_child_branch_and_worktree(self):
        self.ready(worktree="always")
        later = self.advance("api")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        docs, api = (item["id"] for item in payload["tracks"])
        child = self.child()
        self.assertEqual(later, git(child, "rev-parse", "feat/demo"))  # fetched, then from origin/main
        worktree = self.root / ".planning/worktrees" / api
        self.assertEqual("feat/demo-t2", git(worktree, "rev-parse", "--abbrev-ref", "HEAD"))
        self.assertEqual(later, git(worktree, "rev-parse", "HEAD"))
        self.assertEqual(str((child / ".git").resolve()),
                         str(Path(git(worktree, "rev-parse", "--path-format=absolute", "--git-common-dir"))))
        self.assertEqual(git(self.root, "rev-parse", "feat/demo"),
                         git(self.root / ".planning/worktrees" / docs, "rev-parse", "HEAD"))
        self.assertEqual([(1, "feat/demo-t1", "created"), (2, "feat/demo-t2", "created")],
                         [(item["track"], item["branch"], item["state"]) for item in payload["worktrees"]])
        lines = self.bead(api)["description"].splitlines()
        self.assertTrue({"Repo: services/api", "Reads: libs/shared"} <= set(lines), lines)
        self.assertEqual("services/api", self.manifest(payload)[api]["repo"])
        (ready,) = self.events("orchestration.ready")
        self.assertEqual(f"{docs}, {api}; .planning/worktrees/{docs}, .planning/worktrees/{api}; feat/demo",
                         ready.payload["evidence"])

        branches = git(child, "branch", "--list")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(["existing", "existing"], [item["state"] for item in payload["worktrees"]])
        self.assertEqual(branches, git(child, "branch", "--list"))
        self.assertEqual("already_recorded", payload["gate"])

    def test_child_branch_that_exists_is_kept(self):
        self.ready()
        git(self.child(), "branch", "feat/demo")
        mine = git(self.child(), "rev-parse", "feat/demo")
        self.advance("api")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(mine, git(self.child(), "rev-parse", "feat/demo"))
        self.assertEqual(mine, git(self.root / ".planning/worktrees" / payload["tracks"][1]["id"], "rev-parse", "HEAD"))

    def test_missing_clone_is_a_diagnostic(self):
        self.ready()
        remove_repository(self.child())
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: services/api is not cloned; run gin workspace clone services/api"],
                         payload["diagnostics"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual([], self.beads())

    def test_reads_must_be_present_outside_team_mode(self):
        self.ready()
        remove_repository(self.child("libs/shared"))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: libs/shared is not cloned; run gin workspace clone libs/shared"],
                         payload["diagnostics"])

    def test_plan_repos_findings(self):
        self.ready()  # gin record plan-approved runs the same check, so the plan changes after it
        self.write(PLAN_PATH, plan_text(DOCS.replace("docs/api.md", "services/api/README.md"),
                                        API.replace("Reads: libs/shared", "Reads: libs/other")))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 1: `services/api/README.md` is in repo services/api; set Repo: services/api",
                          "Track 2: Reads: libs/other is not in workspace.repos"], payload["diagnostics"])

    def test_unknown_repo_is_a_plan_repos_finding(self):
        self.ready()
        self.write(PLAN_PATH, plan_text(DOCS, API.replace("Repo: services/api", "Repo: services/other")))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: Repo: services/other is not in workspace.repos"], payload["diagnostics"])

    def test_parent_track_has_no_repo(self):
        for meta in ("", "- Repo: .\n"):
            with self.subTest(meta=meta):
                self.setUp()
                self.ready(track(1, "Docs", "docs/api.md", meta=meta + "- Reads: libs/shared\n"), API)
                code, payload = self.orchestrate()
                self.assertEqual(0, code, payload)
                docs, api = (item["id"] for item in payload["tracks"])
                lines = self.bead(docs)["description"].splitlines()
                self.assertIn("Reads: libs/shared", lines)
                self.assertFalse([line for line in lines if line.startswith("Repo:")], lines)
                routes = self.manifest(payload)
                self.assertNotIn("repo", routes[docs])
                self.assertEqual("services/api", routes[api]["repo"])

    def test_worktree_despite_setting_never(self):
        self.ready()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        docs, api = (item["id"] for item in payload["tracks"])
        self.assertEqual([(2, f".planning/worktrees/{api}", "feat/demo-t2", "created")],
                         [(item["track"], item["path"], item["branch"], item["state"])
                          for item in payload["worktrees"]])
        self.assertFalse((self.root / ".planning/worktrees" / docs).exists())

    def test_worktree_despite_no_worktrees(self):
        self.ready(worktree="always")
        code, payload = self.orchestrate("--no-worktrees")
        self.assertEqual(0, code, payload)
        self.assertEqual([2], [item["track"] for item in payload["worktrees"]])
        self.assertEqual([orchestrate.NO_WORKTREES], payload["warnings"])

    def test_child_branch_without_its_worktree_is_a_diagnostic(self):
        self.ready()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        api = payload["tracks"][1]["id"]
        git(self.child(), "worktree", "remove", str(self.root / ".planning/worktrees" / api))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Track 2: branch feat/demo-t2 exists without its worktree; check it out with "
                          f"gin worktree checkout --repository services/api {api} feat/demo-t2"],
                         payload["diagnostics"])

    def test_check_writes_nothing(self):
        self.ready()
        self.advance("api")
        before = {path: tree(self.root / path) for path in ("", *CHILDREN)}
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(before, {path: tree(self.root / path) for path in ("", *CHILDREN)})

    def test_gate_binds_the_session_to_the_folder_it_runs_in(self):
        self.ready()
        child = self.child()
        out = io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=child), \
                mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ID": "modes-session"}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = orchestrate.main(["--plan", PLAN_PATH, "--workflow-id", "demo", "--actor", "t@t"])
        self.assertEqual(0, code, out.getvalue())
        bound = [event.payload["cwd"] for event in self.events("session.bound")
                 if event.payload.get("session_id") == "modes-session"]
        self.assertEqual([str(child.resolve())], bound)


class TeamWorkspaceShared:
    """Team mode in a workspace; mixed into a markdown and a Beads test class."""

    def ready(self, *tracks: str) -> None:
        self.write(PLAN_PATH, plan_text(*(tracks or (TEAM_DOCS, TEAM_API))))
        with _get_event_store(self.root).transaction() as tx:
            tx.append(WorkflowEvent.create(
                event_type="approval.recorded", workflow_id="demo", actor="binh@corp.com",
                payload={"action": "plan_approved", "decision": {"status": "approved"}, "evidence": PR_URL,
                         "pr_url": PR_URL, "merge_commit": "m" * 40, "approvers": []},
                idempotency_key=f"demo:plan-approved:{PR_URL}"))

    def test_team_workspace_pushes_the_parent_branch(self):
        self.ready()
        later = self.advance("parent")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("feat/demo", payload["branch"])
        self.assertEqual(later, self.remote_head("parent", "feat/demo"))
        self.assertEqual(later, git(self.root, "rev-parse", "feat/demo"))
        self.assertEqual("origin/feat/demo", git(self.root, "rev-parse", "--abbrev-ref", "feat/demo@{upstream}"))
        self.assertEqual("recorded", payload["gate"])
        _, api = (item["id"] for item in payload["tracks"])
        lines = self.bead(api)["description"].splitlines()
        self.assertTrue({"Repo: services/api", "Reads: libs/shared"} <= set(lines), lines)
        self.assertEqual("services/api", self.manifest(payload)[api]["repo"])

    def test_team_workspace_branch_on_origin_counts_as_done(self):
        self.ready()
        git(self.root, "push", "-q", "origin", "main:refs/heads/feat/demo")
        self.advance("parent")
        before = self.remote_head("parent", "feat/demo")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(before, self.remote_head("parent", "feat/demo"))
        self.assertEqual("", git(self.root, "branch", "--list", "feat/demo"))

    def test_team_workspace_pushes_a_local_branch_that_holds_the_default_branch(self):
        self.ready()
        git(self.root, "branch", "feat/demo", "origin/main")
        git(self.root, "switch", "-q", "feat/demo")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "knowledge record")
        git(self.root, "switch", "-q", "main")
        mine = git(self.root, "rev-parse", "feat/demo")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(mine, self.remote_head("parent", "feat/demo"))

    def test_team_workspace_refuses_a_local_branch_behind_the_default_branch(self):
        self.ready()
        git(self.root, "branch", "feat/demo", "origin/main")
        later = self.advance("parent")
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([f"branch feat/demo is not on origin and does not contain origin/main ({later[:12]}); "
                          "rename or delete it, or rebase it onto origin/main"], payload["diagnostics"])
        self.assertEqual(None, payload["gate"])
        self.assertEqual([], self.events("orchestration.ready"))
        self.assertNotEqual("", git(self.remotes / "parent.git", "branch", "--list", "main"))
        self.assertEqual("", git(self.remotes / "parent.git", "branch", "--list", "feat/demo"))

    def origin_with_only(self, branch: str) -> str:
        """The parent's origin replaced by a bare repository that has only `branch`, which the workspace has not
        fetched yet; the id `branch` points at."""
        bare = self.remotes / f"only-{branch}.git"
        git(self.remotes, "init", "-q", "--bare", "-b", branch, str(bare))
        git(self.root, "push", "-q", str(bare), f"main:refs/heads/{branch}")
        git(self.root, "remote", "set-url", "origin", str(bare))
        git(self.root, "update-ref", "-d", "refs/remotes/origin/main")
        # git 2.48+ creates a missing origin/HEAD on fetch by default; keep it absent as on older git
        git(self.root, "config", "remote.origin.followRemoteHEAD", "never")
        return git(bare, "rev-parse", branch)

    def test_team_workspace_parent_branch_from_origin_master(self):
        self.ready()
        master = self.origin_with_only("master")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(master, git(self.root, "rev-parse", "feat/demo"))
        self.assertEqual(master, git(self.remotes / "only-master.git", "rev-parse", "feat/demo"))

    def test_team_workspace_without_a_default_branch_names_set_head(self):
        self.ready()
        self.origin_with_only("trunk")
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["branch feat/demo not pushed: origin has no HEAD, main, or master; "
                          "run git remote set-head origin -a"], payload["diagnostics"])
        self.assertEqual([], self.events("orchestration.ready"))

    def test_team_workspace_check_neither_fetches_nor_writes(self):
        self.ready()
        self.advance("parent")
        before = tree(self.root)
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(before, tree(self.root))
        self.assertEqual("", git(self.remotes / "parent.git", "branch", "--list", "feat/demo"))

    def test_team_workspace_creates_no_child_branch(self):
        self.ready()
        branches = {path: git(self.child(path), "branch", "--list") for path in CHILDREN}
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["worktrees"])
        self.assertFalse((self.root / ".planning/worktrees").exists())
        self.assertEqual(branches, {path: git(self.child(path), "branch", "--list") for path in CHILDREN})

    def test_reads_need_not_be_present_in_team_mode(self):
        self.ready()
        remove_repository(self.child("libs/shared"))
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)

    def test_team_plan_repos_findings(self):
        self.ready(TEAM_DOCS, TEAM_API.replace("Repo: services/api", "Repo: services/other"))
        remove_repository(self.child())
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: Repo: services/other is not in workspace.repos"], payload["diagnostics"])

    def test_team_missing_clone_is_a_diagnostic(self):
        self.ready()
        remove_repository(self.child())
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: services/api is not cloned; run gin workspace clone services/api"],
                         payload["diagnostics"])


class TeamWorkspaceTests(TeamWorkspaceShared, WorkspaceBase):
    team, email = True, "em@corp.com"


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class TeamWorkspaceBeadsTests(TeamWorkspaceShared, WorkspaceBase):
    team, email, backend = True, "em@corp.com", "beads"


SDD_TRACK_1 = track(1, "Reader", "src/reader.py", meta="- **Requirements**: REQ-DEMO-001, REQ-DEMO-002\n")
SDD_TRACK_2 = track(2, "Writer", "src/writer.py", dependencies="Track 1", meta="- Requirements: REQ-DEMO-003\n")


class SddBase(Base):
    """One SDD repository per test, copied from a template built once per class; `backend` picks the tracker. The
    epic and its change folder `docs/changes/<epic>-demo/` are made in each test."""

    backend = "markdown"

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        cls.template = Path(cls._templates.name) / "repo"
        make_repo(cls.template, ROLES + "project:\n  worktree: never\nartifacts:\n  layout: sdd\n",
                  *(("providers.task_tracking=beads",) if cls.backend == "beads" else ()))
        git(cls.template, "add", "-A")
        git(cls.template, "commit", "-q", "-m", "setup")

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        if self.backend == "beads":
            init_beads(self.root)
        self.bin = Path(self._directory.name) / "bin"  # a fake gin-qa ahead of any installed one
        self.case_work()
        patch = mock.patch.dict(os.environ, path_with(self.bin))
        patch.start()
        self.addCleanup(patch.stop)
        self.beads()
        done = subprocess.run([sys.executable, str(CLI), "task", "create", "--title", "Demo", "--type", "epic",
                               "--labels", "kind:technical", "--json"], cwd=self.root, env=ENV, text=True,
                              capture_output=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        found = json.JSONDecoder().raw_decode(done.stdout.lstrip())[0]
        self.epic = (found[0] if isinstance(found, list) else found)["id"]
        gin(self.root, "specs", "new", "demo", "--epic", self.epic, "--kind", "technical")
        self.change = f"docs/changes/{self.epic}-demo"
        self.plan = f"{self.change}/04-plan.md"

    def case_work(self, **rows: list[str]) -> None:
        """The answer of the fake gin-qa to `cases plan`: each state's REQ-IDs, none by default."""
        answer = {state: [{"req": req} for req in rows.get(state, [])] for state in ("missing", "stale", "obsolete")}
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "plan"], "stdout": json.dumps(answer)}])

    def qa_check(self, value: str) -> None:
        config = self.root / ".agent-workflow/config.yaml"
        text = config.read_text(encoding="utf-8")
        self.assertIn("  worktree: never\n", text)
        config.write_text(text.replace("  worktree: never\n", f"  worktree: never\n  qa_check: {value}\n", 1),
                          encoding="utf-8")

    def ready(self, plan: str | None = None) -> None:
        self.write(plan or self.plan, plan_text(SDD_TRACK_1, SDD_TRACK_2))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["record", "plan-approved", "--evidence", plan or self.plan, "--workflow-id", self.epic,
                             "--actor", "t@t", "--repository", str(self.root)])
        self.assertEqual(0, code)

    def orchestrate(self, *argv: str, plan: str | None = None) -> tuple[int, dict]:
        return super().orchestrate(*argv, "--actor", "t@t", plan=plan or self.plan, workflow=self.epic)

    def team_lane_plan(self, lane_plan: str) -> None:
        """Team mode; the change's `04-plan.md` declares lane api of em, who writes `lane_plan` with one track."""
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as file:
            file.write(TEAM.format(host="github"))
        git(self.root, "config", "user.email", "em@corp.com")
        lane = "- **Owner**: em@corp.com\n- **Area**: backend\n- **Scope**: the API\n"
        self.write(self.plan, plan_text(TEAM_DOCS).replace("## Tasks", f"## Lanes\n\n### Lane api\n{lane}\n## Tasks"))
        api = track(1, "API", "services/app.py", meta="- Area: backend\n- Owner: em@corp.com\n- Lane: api\n"
                                                       "- Requirements: REQ-DEMO-001\n")
        self.write(lane_plan, plan_text(api).replace("\n\n", f"\n\nSpec: `{self.change}/03-design.md`\n\n", 1))


class SddShared:
    """Behaviour both backends share; mixed into a markdown and a Beads test class."""

    def test_sdd_spec_id_and_req_labels(self):
        self.ready()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first, second = (self.bead(item["id"]) for item in payload["tracks"])
        self.assertEqual({"req:REQ-DEMO-001", "req:REQ-DEMO-002"}, set(first["labels"]))
        self.assertEqual({"req:REQ-DEMO-003"}, set(second["labels"]))
        self.assertEqual([f"{self.epic}-demo"] * 2, [first.get("spec_id"), second.get("spec_id")])

    def test_sdd_reuses_the_epic(self):
        self.ready()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(self.epic, payload["epic"])
        self.assertEqual([self.epic], [bead["id"] for bead in self.beads() if bead.get("issue_type") == "epic"])
        self.assertEqual(f"feat/{self.epic}-demo", payload["branch"])


QA_TRACK = track(3, "Cases", "tests/cases.py", dependencies="Track 2", role="qa",
                 meta="- Requirements: REQ-DEMO-001, REQ-DEMO-002, REQ-DEMO-003\n")
CASE_LINE = "QA: {req} has {states} test cases and no qa track; name it on the Requirements: line of a track with Provider role: qa"
LANE_TRACK = track(1, "API", "services/app.py", meta="- Area: backend\n- Owner: em@corp.com\n- Lane: api\n")
LANES = "## Lanes\n\n### Lane api\n- **Owner**: em@corp.com\n- **Area**: backend\n- **Scope**: the API\n\n## Tasks"


class SddQaTests(SddBase):
    """Case work that no track with `Provider role: qa` names, from `gin-qa cases plan`. A fake gin-qa answers."""

    def plan_calls(self) -> list[list[str]]:
        return [call for call in calls(self.bin) if call[:3] == ["gin-qa", "cases", "plan"]]

    def line(self, req: str = "REQ-DEMO-001", states: str = "missing") -> str:
        return CASE_LINE.format(req=req, states=states)

    def text(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["orchestrate", "--plan", self.plan, "--workflow-id", self.epic, *argv, "--actor", "t@t",
                             "--format", "text", "--repository", str(self.root)])
        return code, out.getvalue()

    def team(self) -> None:
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as file:
            file.write(TEAM.format(host="github"))
        git(self.root, "config", "user.email", "em@corp.com")

    def test_unowned_case_work_is_a_finding(self):
        self.ready()
        for setting in (None, "block"):
            if setting:
                self.qa_check(setting)
            for state in ("missing", "stale", "obsolete"):
                with self.subTest(setting=setting, state=state):
                    self.case_work(**{state: ["REQ-DEMO-001"]})
                    before = len(self.plan_calls())
                    code, payload = self.orchestrate("--check")
                    self.assertEqual(1, code, payload)
                    self.assertEqual([self.line(states=state)], payload["diagnostics"])
                    self.assertEqual([["gin-qa", "cases", "plan", "--change", self.epic, "--format", "json"]],
                                     self.plan_calls()[before:])

    def test_one_finding_names_every_state(self):
        self.ready()
        self.case_work(missing=["REQ-DEMO-001"], stale=["REQ-DEMO-001", "REQ-DEMO-001"],
                       obsolete=["REQ-DEMO-001"])
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual([self.line(states="missing, stale, obsolete")], payload["diagnostics"])

    def test_a_qa_track_that_names_every_req_passes(self):
        self.write(self.plan, plan_text(SDD_TRACK_1, SDD_TRACK_2, QA_TRACK))
        self.case_work(missing=["REQ-DEMO-001"], stale=["REQ-DEMO-002"], obsolete=["REQ-DEMO-003"])
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(("checked", [], []), (payload["status"], payload["diagnostics"], payload["warnings"]))
        self.assertEqual((0, "check: no findings\n"), self.text("--check"))
        self.write(self.plan, plan_text(SDD_TRACK_1, SDD_TRACK_2, QA_TRACK.replace(", REQ-DEMO-003", "")))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual([self.line("REQ-DEMO-003", "obsolete")], payload["diagnostics"])

    def test_the_run_without_check_creates_nothing(self):
        self.ready()
        self.case_work(missing=["REQ-DEMO-001"])
        before = self.beads()
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([self.line()], payload["diagnostics"])
        self.assertEqual(before, self.beads())

    def test_warn_continues(self):
        self.ready()
        self.qa_check("warn")
        self.case_work(missing=["REQ-DEMO-001"])
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(([], [self.line()]), (payload["diagnostics"], payload["warnings"]))
        code, output = self.text("--check")
        self.assertEqual(0, code)
        self.assertIn(f"warning: {self.line()}", output.splitlines())

    def test_off_does_not_run_gin_qa(self):
        self.ready()
        self.qa_check("off")
        self.case_work(missing=["REQ-DEMO-001"])
        code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(([], []), (payload["diagnostics"], payload["warnings"]))
        self.assertEqual([], [call for call in calls(self.bin) if call[0] == "gin-qa"])

    def test_team_lanes_give_warnings(self):
        self.case_work(missing=["REQ-DEMO-001"])
        lane_plan = f"{self.change}/04-plan.lane-api.md"
        self.team_lane_plan(lane_plan)
        for name, plan in (("lane plan", lane_plan), ("lead plan", self.plan)):
            with self.subTest(name):
                if plan == self.plan:
                    self.write(self.plan, plan_text(LANE_TRACK).replace("## Tasks", LANES))
                code, payload = Base.orchestrate(self, "--check", plan=plan, workflow=self.epic)
                self.assertEqual(0, code, payload)
                self.assertEqual(([], [self.line()]), (payload["diagnostics"], payload["warnings"]))

    def test_team_plan_without_lanes_keeps_the_finding(self):
        self.team()
        self.case_work(missing=["REQ-DEMO-001"])
        self.write(self.plan, plan_text(LANE_TRACK))
        code, payload = Base.orchestrate(self, "--check", plan=self.plan, workflow=self.epic)
        self.assertEqual(1, code, payload)
        self.assertEqual([self.line()], payload["diagnostics"])

    def test_legacy_layout_does_not_run_gin_qa(self):
        self.ready()
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace("layout: sdd", "layout: legacy"),
                          encoding="utf-8")
        self.orchestrate("--check", plan=PLAN_PATH)
        self.assertEqual([], [call for call in calls(self.bin) if call[0] == "gin-qa"])

    def test_without_gin_qa_nothing_is_printed(self):
        self.ready()
        self.case_work(missing=["REQ-DEMO-001"])
        with mock.patch.object(orchestrate, "tool", lambda name, root=None: None if name == "gin-qa" else "bd"):
            code, payload = self.orchestrate("--check")
        self.assertEqual(0, code, payload)
        self.assertEqual(([], []), (payload["diagnostics"], payload["warnings"]))

    def test_a_broken_gin_qa_is_one_warning(self):
        self.ready()
        real = orchestrate.tool
        cases = {
            "exit 2": ({"exit": 2, "stderr": "\nno such change\n"}, "no such change"),
            "exit 1 without output": ({"exit": 1}, "exit 1"),
            "not JSON": ({"stdout": "cases"}, "it printed no readable JSON"),
            "null": ({"stdout": "null"}, "it printed no readable JSON"),
            "no obsolete": ({"stdout": '{"missing": [], "stale": []}'}, "it printed no readable JSON"),
            # the exception text of Windows does not name the path
            "cannot start": ({"stdout": "{}"}, "[WinError 2]" if os.name == "nt" else "/missing/gin-qa"),
            "timeout": ({"stdout": "{}"}, "timed out"),
        }
        for name, (rule, cause) in cases.items():
            with self.subTest(name):
                fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "plan"], **rule}])
                patches = []
                if name == "cannot start":
                    patches.append(mock.patch.object(orchestrate, "tool", lambda tool_name, root=None:
                                                     "/missing/gin-qa" if tool_name == "gin-qa" else real(tool_name,
                                                                                                          root)))
                if name == "timeout":
                    patches.append(mock.patch.object(orchestrate, "_QA_TIMEOUT", 0.001))
                with contextlib.ExitStack() as stack:
                    for patch in patches:
                        stack.enter_context(patch)
                    code, payload = self.orchestrate("--check")
                self.assertEqual(0, code, payload)
                self.assertEqual([], payload["diagnostics"])
                (warning,) = payload["warnings"]
                self.assertTrue(warning.startswith("QA: gin-qa cases plan failed: "), warning)
                self.assertTrue(warning.endswith("; the case check was skipped"), warning)
                self.assertIn(cause, warning)

    def test_a_broken_gin_qa_keeps_the_other_findings(self):
        self.write(self.plan, plan_text(SDD_TRACK_1.replace("- **Effort:** `medium`\n", ""), SDD_TRACK_2))
        fake_cli(self.bin, "gin-qa", [{"argv": ["cases", "plan"], "exit": 2, "stderr": "boom"}])
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        (finding,) = payload["diagnostics"]
        self.assertTrue(finding.startswith("Track 1: ") and "Effort" in finding, finding)
        self.assertEqual(1, len(payload["warnings"]))


class SddMarkdownTests(SddShared, SddBase):

    def test_sdd_plan_path(self):
        self.ready(PLAN_PATH)
        code, payload = self.orchestrate("--check", plan=PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Plan: the SDD layout reads {self.plan}, not {PLAN_PATH}"], payload["diagnostics"])

    def test_sdd_lane_plan_beside_the_change_plan(self):
        lane_plan = f"{self.change}/04-plan.lane-api.md"
        self.team_lane_plan(lane_plan)
        code, payload = Base.orchestrate(self, "--check", plan=lane_plan, workflow=self.epic)
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["diagnostics"])
        with _get_event_store(self.root).transaction() as tx:
            tx.append(WorkflowEvent.create(
                event_type="approval.recorded", workflow_id=self.epic, actor="binh@corp.com",
                payload={"action": "plan_approved", "decision": {"status": "approved"}, "evidence": PR_URL,
                         "pr_url": PR_URL, "merge_commit": "m" * 40, "approvers": []},
                idempotency_key=f"{self.epic}:plan-approved:{PR_URL}"))
        code, payload = Base.orchestrate(self, plan=lane_plan, workflow=self.epic)
        self.assertEqual(0, code, payload)
        (item,) = payload["tracks"]
        bead = self.bead(item["id"])
        self.assertEqual(f"{self.epic}-demo", bead.get("spec_id"))
        self.assertEqual({"track:1", "area:backend", "lane:api", "req:REQ-DEMO-001"}, set(bead["labels"]))

    def test_sdd_lane_plan_outside_the_change_folder(self):
        lane_plan = ".planning/plans/2026-11-29-demo.lane-api.md"
        self.team_lane_plan(lane_plan)
        code, payload = Base.orchestrate(self, "--check", plan=lane_plan, workflow=self.epic)
        self.assertEqual(1, code, payload)
        self.assertIn(f"Plan: the SDD layout reads {self.plan}, not {lane_plan}", payload["diagnostics"])

    def test_sdd_design_without_epic_line_is_a_diagnostic(self):
        design = self.root / self.change / "03-design.md"
        design.write_text(design.read_text(encoding="utf-8").replace(f"Epic: {self.epic}\n", ""), encoding="utf-8")
        self.ready()
        before = self.beads()
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Spec: {self.change}/03-design.md has no Epic: line; the SDD layout reuses the epic"],
                         payload["diagnostics"])
        self.assertEqual(before, self.beads())


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class SddBeadsTests(SddShared, SddBase):
    backend = "beads"


if __name__ == "__main__":
    unittest.main()
