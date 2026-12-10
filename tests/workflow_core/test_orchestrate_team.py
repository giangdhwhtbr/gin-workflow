"""`gin orchestrate` in team mode: the track beads carry `track:<N>` and the owner as assignee, a dependency on another
lane is an `external:` bead, a declared lane without tracks gets a lane bead, no worktree is made, and a lane plan run
plans one lane and records no gate. Each test runs in a temporary git repository; the tests that need a real tracker
run on Beads with the `bd` skip guard and again on the markdown backend."""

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

from team_fixtures import TEAM, init_beads  # noqa: E402
from workflow_core import orchestrate, tasks, team_beads  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from workflow_core.lifecycle_cli import _get_event_store  # noqa: E402

CLI = SCRIPTS / "gin"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}
PLAN_PATH = ".planning/plans/2026-11-29-demo.md"
LANE_PLAN_PATH = ".planning/plans/2026-11-29-demo.lane-be.md"
SPEC_PATH = ".planning/specs/2026-11-29-demo-design.md"
PR_URL = "https://github.com/org/app/pull/7"
ROLES = """routing:
  roles:
    backend:
      preferred: [main_harness]
"""
SPEC = """# Demo feature

Workflow: demo
Kind: technical

## Goal and scope

A login API and its form.
"""


def track(number: int, title: str, *, lane: str, owner: str, area: str, path: str, dependencies: str = "none") -> str:
    return f"""### Track {number}: {title}

- **Dependencies**: {dependencies}
- Area: {area}
- Owner: {owner}
- Lane: {lane}
- **Files**:
  - Create `{path}`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Acceptance criteria**: {title.lower()} tests pass.
"""


API = track(1, "API", lane="api", owner="em@corp.com", area="backend", path="services/auth/login.py")
FORM = track(2, "Form", lane="web", owner="chi@corp.com", area="frontend", path="web/login.tsx",
             dependencies="Track 1")
LANE_WEB = """### Lane web
- **Owner**: chi@corp.com
- **Area**: frontend
- **Scope**: the login form
"""
LANE_API = """### Lane api
- **Owner**: em@corp.com
- **Area**: backend
- **Scope**: the login API
- **Depends on lanes**: web
"""
LANE_BE = """### Lane be
- **Owner**: em@corp.com
- **Area**: backend
- **Scope**: the login API and its tests
- **Depends on lanes**: web
"""


def plan_text(*tracks: str, lanes: str = "", spec: bool = False) -> str:
    declared = f"## Lanes\n\n{lanes}\n" if lanes else ""
    spec_line = f"Spec: `{SPEC_PATH}`\n\n" if spec else ""
    return f"# Plan: Demo\n\n{spec_line}{declared}## Tasks\n\n" + "\n".join(tracks) + "\n## Integration\n"


def lane_plan_text(*tracks: str) -> str:
    return plan_text(*tracks, spec=True)


LANE_TRACK_1 = track(1, "Login API", lane="be", owner="em@corp.com", area="backend", path="services/auth/api.py")
LANE_TRACK_2 = track(2, "Login tests", lane="be", owner="em@corp.com", area="backend",
                     path="tests/services/test_api.py", dependencies="Track 1")


def git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def make_template(directory: Path, backend: str) -> Path:
    root = Path(directory)
    (root / ".claude").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "t")
    git(root, "commit", "-q", "--allow-empty", "-m", "init")
    git(root, "remote", "add", "origin", "git@github.com:org/app.git")
    sets = ["--set", "providers.task_tracking=beads"] if backend == "beads" else []
    done = subprocess.run([sys.executable, str(CLI), "setup", "init", "--harness", "claude", "--non-interactive",
                           "--approve", *sets], cwd=root, env=ENV, text=True, capture_output=True)
    assert done.returncode == 0, done.stdout + done.stderr
    with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
        config.write(ROLES + "project:\n  worktree: never\n" + TEAM.format(host="github"))
    (root / SPEC_PATH).parent.mkdir(parents=True)
    (root / SPEC_PATH).write_text(SPEC, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "spec")
    return root


def tree(root: Path) -> dict[str, tuple[int, int]]:
    """Every file under `root` with its size and modification time, except the Beads store and lock files."""
    return {path.relative_to(root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in sorted(root.rglob("*")) if path.is_file() and path.suffix != ".lock"
            and ".beads" not in path.relative_to(root).parts}


class Base(unittest.TestCase):
    """One team repository per test, copied from a template built once per class; `backend` picks the tracker."""

    backend = "markdown"

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        cls.template = make_template(Path(cls._templates.name) / "repo", cls.backend)

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        if self.backend == "beads":
            init_beads(self.root)
        self.member("em@corp.com")
        self.beads()  # the markdown store writes its .gitignore and lock file on its first read

    # helpers

    def member(self, email: str) -> None:
        git(self.root, "config", "user.email", email)

    def beads_sync(self) -> None:
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("  beads_sync: {remote: x}\n")

    def worktree(self, setting: str) -> None:
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text(encoding="utf-8").replace("worktree: never", f"worktree: {setting}"),
                          encoding="utf-8")

    def write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def approve(self, workflow: str = "demo") -> None:
        """The event `gin record plan-approved --evidence <merged plan PR>` writes once the host has proved it."""
        with _get_event_store(self.root).transaction() as tx:
            tx.append(WorkflowEvent.create(
                event_type="approval.recorded", workflow_id=workflow, actor="binh@corp.com",
                payload={"action": "plan_approved", "decision": {"status": "approved"}, "evidence": PR_URL,
                         "pr_url": PR_URL, "merge_commit": "m" * 40, "approvers": []},
                idempotency_key=f"{workflow}:plan-approved:{PR_URL}"))

    def ready_repo(self, text: str | None = None) -> None:
        self.write(PLAN_PATH, plan_text(API, FORM) if text is None else text)
        self.approve()

    def orchestrate(self, *argv: str, plan: str = PLAN_PATH, workflow: str = "demo") -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["orchestrate", "--plan", plan, "--workflow-id", workflow, *argv, "--format", "json",
                             "--repository", str(self.root)])
        try:
            return code, json.loads(out.getvalue())
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out.getvalue()}{err.getvalue()}") from None

    def beads(self) -> list[dict]:
        found = tasks.query(self.root, ["list", "--all", "--limit", "0"])
        self.assertIsInstance(found, list)
        return found

    def bead(self, bead_id: str) -> dict:
        return next(bead for bead in self.beads() if bead["id"] == bead_id)

    def titled(self, title: str) -> list[dict]:
        return [bead for bead in self.beads() if bead["title"] == title]

    def blockers(self, bead_id: str) -> set[str]:
        return {dep["depends_on_id"] for dep in self.bead(bead_id).get("dependencies") or [] if dep["type"] == "blocks"}

    def events(self, event_type: str = "orchestration.ready") -> list:
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        found = WorkflowEventStore(path).read_all() if path.is_file() else []
        return [event for event in found if event.event_type == event_type]

    def task(self, *argv: str) -> dict:
        done = subprocess.run([sys.executable, str(CLI), "task", *argv, "--json"], cwd=self.root, env=ENV, text=True,
                              capture_output=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        result = json.JSONDecoder().raw_decode(done.stdout.lstrip())[0]
        return result[0] if isinstance(result, list) else result

    def lead_run_with_lane_be(self) -> dict:
        """The lead plan declares lane be without tracks; em's run creates the epic and be's lane bead."""
        self.ready_repo(plan_text(FORM.replace("Track 2: Form", "Track 1: Form").replace("Track 1\n", "none\n"),
                                  lanes=LANE_WEB + "\n" + LANE_BE))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        return payload

    def lane_bead(self, epic: str) -> dict:
        (bead,) = [bead for bead in self.beads() if bead["title"] == "Lane be: the login API and its tests"]
        self.assertEqual(epic, bead.get("parent") or next(
            dep["depends_on_id"] for dep in bead["dependencies"] if dep["type"] == "parent-child"))
        return bead


class Shared:
    """Behaviour both backends share; mixed into a markdown and a Beads test class."""

    def test_labels_and_assignee(self):
        # requirement 13, command side: with team.beads_sync any member's run creates every track, lead or not
        self.beads_sync()
        self.ready_repo(plan_text(API, FORM.replace("Track 1\n", "none\n")))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first, second = (self.bead(item["id"]) for item in payload["tracks"])
        self.assertEqual({"track:1", "area:backend", "lane:api"}, set(first["labels"]))
        self.assertEqual({"track:2", "area:frontend", "lane:web"}, set(second["labels"]))
        self.assertEqual("em@corp.com", first["assignee"])
        self.assertEqual("chi@corp.com", second["assignee"])
        self.assertTrue({f"Plan: {PLAN_PATH}, Track 2", "Lane: web"} <= set(second["description"].splitlines()))

    def test_owner_filter_without_beads_sync(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([(1, "created")], [(item["number"], item["state"]) for item in payload["tracks"]])
        self.assertEqual([], [bead for bead in self.beads() if bead["title"] == "Form"])
        self.assertEqual(0, self.orchestrate()[0])
        self.assertEqual([], [bead for bead in self.beads() if bead["title"] == "Form"])

    def test_gate_when_the_members_beads_exist(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("recorded", payload["gate"])
        (ready,) = self.events()
        self.assertEqual(f"{payload['tracks'][0]['id']}; none; feat/demo", ready.payload["evidence"])
        self.assertEqual("em@corp.com", ready.actor)
        self.assertEqual(payload["epic"], ready.payload["epic"])
        self.assertIn("kind:technical", self.bead(payload["epic"])["labels"])  # from the spec's Kind: line

    def test_external_track_bead(self):
        self.beads_sync()
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        api, form = (item["id"] for item in payload["tracks"])
        (external,) = self.titled(f"external: {PLAN_PATH}#1")
        self.assertEqual({external["id"]}, self.blockers(form))
        self.assertNotIn(api, self.blockers(form))
        self.assertEqual([{"bead": form, "depends_on": external["id"]}], payload["dependencies_added"])
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["dependencies_added"])
        self.assertEqual(1, len(self.titled(f"external: {PLAN_PATH}#1")))

    def test_external_track_bead_without_beads_sync(self):
        self.member("chi@corp.com")
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([2], [item["number"] for item in payload["tracks"]])
        (external,) = self.titled(f"external: {PLAN_PATH}#1")
        self.assertEqual({external["id"]}, self.blockers(payload["tracks"][0]["id"]))
        self.assertEqual([], self.titled("API"))

    def test_planned_lane_depends_on_lanes(self):
        self.ready_repo(plan_text(API, FORM.replace("Track 1\n", "none\n"), lanes=LANE_API + "\n" + LANE_WEB))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        (api,) = payload["tracks"]
        (external,) = self.titled(f"external: {PLAN_PATH}#lane-web")
        self.assertEqual({external["id"]}, self.blockers(api["id"]))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["dependencies_added"])
        self.assertEqual(1, len(self.titled(f"external: {PLAN_PATH}#lane-web")))

    def test_no_sync_call(self):
        self.beads_sync()
        self.ready_repo()
        refuse = mock.Mock(side_effect=AssertionError("gin orchestrate ran a sync"))
        with mock.patch.object(team_beads, "sync", refuse), mock.patch.object(team_beads, "_dolt", refuse):
            code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("recorded", payload["gate"])
        refuse.assert_not_called()

    def test_external_lane_bead(self):
        self.lead_run_with_lane_be()
        self.assertEqual(1, len(self.titled(f"external: {PLAN_PATH}#lane-web")))
        self.assertEqual(0, self.orchestrate()[0])
        self.assertEqual(1, len(self.titled(f"external: {PLAN_PATH}#lane-web")))

    def test_lane_bead_without_tracks(self):
        payload = self.lead_run_with_lane_be()
        bead = self.lane_bead(payload["epic"])
        self.assertEqual({"lane:be", "area:backend"}, set(bead["labels"]))
        self.assertEqual("em@corp.com", bead["assignee"])
        self.assertEqual(f"Plan: {PLAN_PATH}, Lane be\nLane: be", bead["description"])
        self.assertEqual([], payload["tracks"])  # lane web is chi's, and lane be is no track
        self.assertIsNone(payload["manifest"])
        self.assertEqual("Next: /clear, then /gin:execute", payload["next"])  # a lane bead is planned, not executed
        code, again = self.orchestrate()
        self.assertEqual(0, code, again)
        self.assertEqual(1, len(self.titled("Lane be: the login API and its tests")))

    def test_lane_plan_creates_only_missing_beads(self):
        epic = self.lead_run_with_lane_be()["epic"]
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1, LANE_TRACK_2))
        real, creates = orchestrate._tracker, []

        def failing(root, argv):
            if argv[:1] == ["create"] and "--parent" in argv:
                if creates:
                    raise orchestrate.OrchestrateError("bd create failed: disk full")
                creates.append(argv)
            return real(root, argv)

        with mock.patch.object(orchestrate, "_tracker", failing):
            code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertEqual("open", self.lane_bead(epic)["status"])
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(0, code, payload)
        self.assertEqual(["existing", "created"], [item["state"] for item in payload["tracks"]])
        first, second = (self.bead(item["id"]) for item in payload["tracks"])
        self.assertEqual({"track:2", "area:backend", "lane:be"}, set(second["labels"]))
        self.assertEqual("em@corp.com", second["assignee"])
        self.assertTrue({f"Plan: {LANE_PLAN_PATH}, Track 2", "Lane: be"} <= set(second["description"].splitlines()))
        (external,) = self.titled(f"external: {PLAN_PATH}#lane-web")
        self.assertEqual({external["id"]}, self.blockers(first["id"]))
        self.assertEqual({first["id"], external["id"]}, self.blockers(second["id"]))
        manifest = (self.root / payload["manifest"]).read_text(encoding="utf-8")
        self.assertTrue(first["id"] in manifest and second["id"] in manifest)
        self.assertNotIn(self.lane_bead(epic)["id"], manifest)
        count = len(self.beads())
        self.assertEqual(0, self.orchestrate(plan=LANE_PLAN_PATH)[0])
        self.assertEqual(count, len(self.beads()))

    def test_lane_plan_closes_the_lane_bead(self):
        epic = self.lead_run_with_lane_be()["epic"]
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1, LANE_TRACK_2))
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(0, code, payload)
        ids = ", ".join(item["id"] for item in payload["tracks"])
        bead = self.lane_bead(epic)
        self.assertEqual("closed", bead["status"])
        self.assertEqual(f"planned in {LANE_PLAN_PATH}: {ids}", bead.get("close_reason"))

    def test_lane_plan_records_no_gate(self):
        epic = self.task("create", "--title", "Demo", "--type", "epic")["id"]
        self.write(SPEC_PATH, SPEC.replace("Workflow: demo", f"Epic: {epic}"))
        self.ready_repo(plan_text(FORM.replace("Track 2: Form", "Track 1: Form").replace("Track 1\n", "none\n"),
                                  lanes=LANE_WEB + "\n" + LANE_BE))
        self.approve(epic)
        self.task("create", "--title", "Lane be: the login API and its tests", "--parent", epic,
                  "--description", f"Plan: {PLAN_PATH}, Lane be\nLane: be")
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1, LANE_TRACK_2))
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH, workflow=epic)
        self.assertEqual(0, code, payload)
        self.assertEqual(epic, payload["epic"])
        self.assertIsNone(payload["gate"])
        self.assertEqual([], self.events())


class MarkdownTests(Shared, Base):
    backend = "markdown"

    def test_unmet_gate_names_the_record_command(self):
        self.write(PLAN_PATH, plan_text(API, FORM))
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Plan: plan_approved is unmet; record it with gin record plan-approved --evidence "
                          "<plan-pr-url> --workflow-id demo"], payload["diagnostics"])
        self.assertEqual(before, tree(self.root))

    def test_no_worktree_in_team_mode(self):
        self.worktree("always")
        self.ready_repo()
        branches = git(self.root, "branch", "--list")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["worktrees"])
        self.assertEqual([], payload["warnings"])
        self.assertEqual("feat/demo", payload["branch"])
        self.assertFalse((self.root / ".planning/worktrees").exists())
        self.assertEqual(branches, git(self.root, "branch", "--list"))

    def test_topic_comes_from_the_plan(self):
        self.write(SPEC_PATH.replace("demo-design", "other-design"), SPEC)
        (self.root / SPEC_PATH).unlink()
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("feat/demo", payload["branch"])

    def test_lane_plan_refused_while_check_plan_has_findings(self):
        self.lead_run_with_lane_be()
        count = len(self.beads())
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1.replace("Owner: em@corp.com", "Owner: binh@corp.com")))
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertIn("Track 1: Owner: binh@corp.com is not the owner of lane be (em@corp.com)",
                      payload["diagnostics"])
        self.assertEqual(count, len(self.beads()))

    def test_plan_diagnostics_are_reported_once(self):
        self.ready_repo(plan_text(API, FORM.replace("Track 1\n", "see the spec\n")))
        code, payload = self.orchestrate("--check")
        self.assertEqual(1, code, payload)
        self.assertEqual(1, payload["diagnostics"].count("Track 2: cannot read Dependencies 'see the spec'"))
        self.lead_run_with_lane_be()
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1, LANE_TRACK_2.replace("Track 1\n", "Track 7\n")))
        code, payload = self.orchestrate("--check", plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        message = "Track 2: depends on Track 7, which the plan does not have"
        self.assertEqual(1, payload["diagnostics"].count(message), payload["diagnostics"])

    def test_lead_plan_with_check_plan_findings_writes_nothing(self):
        self.ready_repo(plan_text(API.replace("services/auth/login.py", "web/other.tsx")))
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 1: web/other.tsx is outside area backend"], payload["diagnostics"])
        self.assertEqual([], self.beads())

    def test_lane_without_scope_is_a_diagnostic(self):
        self.ready_repo(plan_text(FORM.replace("Track 2: Form", "Track 1: Form").replace("Track 1\n", "none\n"),
                                  lanes=LANE_WEB + "\n" + LANE_BE.replace("- **Scope**: the login API and its tests\n",
                                                                          "")))
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["lane be: no Scope: line to title its lane bead"], payload["diagnostics"])

    def test_lane_scope_after_a_nested_fence_is_read(self):
        nested = "# Plan: Demo\n\n```markdown\n```mermaid\nflowchart TD\n```\n```\n\n"
        self.ready_repo(plan_text(FORM.replace("Track 2: Form", "Track 1: Form").replace("Track 1\n", "none\n"),
                                  lanes=LANE_WEB + "\n" + LANE_BE).replace("# Plan: Demo\n\n", nested))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.lane_bead(payload["epic"])

    def test_lane_plan_needs_the_epic(self):
        self.ready_repo(plan_text(FORM.replace("Track 2: Form", "Track 1: Form").replace("Track 1\n", "none\n"),
                                  lanes=LANE_WEB + "\n" + LANE_BE))
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1))
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Plan: no epic for demo yet; run gin orchestrate --plan {PLAN_PATH} first"],
                         payload["diagnostics"])
        self.assertEqual([], self.beads())

    def test_lane_plan_by_another_member_without_beads_sync_is_a_finding(self):
        self.lead_run_with_lane_be()
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1))
        self.member("chi@corp.com")
        count = len(self.beads())
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertEqual(["Plan: lane be is owned by em@corp.com; without team.beads_sync only the lane owner runs "
                          "its lane plan"], payload["diagnostics"])
        self.assertEqual(count, len(self.beads()))

    def test_lane_plan_diagnostics_name_relative_paths(self):
        self.ready_repo(plan_text(API))
        self.write(LANE_PLAN_PATH, lane_plan_text(LANE_TRACK_1))
        code, payload = self.orchestrate(plan=LANE_PLAN_PATH)
        self.assertEqual(1, code, payload)
        self.assertIn(f"{LANE_PLAN_PATH}: lane be is not declared in {PLAN_PATH}", payload["diagnostics"])

    def test_member_unknown_exits_2(self):
        self.member("stranger@corp.com")
        self.ready_repo()
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(2, code, payload)
        self.assertEqual(["git user.email stranger@corp.com is not in team.members; run /gin:team-setup"],
                         payload["diagnostics"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual([], self.beads())

    def test_actor_other_than_the_member_exits_2(self):
        self.ready_repo()
        code, payload = self.orchestrate("--actor", "chi@corp.com")
        self.assertEqual(2, code, payload)
        self.assertEqual(["--actor chi@corp.com does not match git user.email em@corp.com"], payload["diagnostics"])
        self.assertEqual([], self.beads())


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class BeadsTests(Shared, Base):
    backend = "beads"

    def test_plan_approval_read_from_the_epic_bead(self):
        epic = self.task("create", "--title", "Demo", "--type", "epic")["id"]
        self.write(SPEC_PATH, SPEC.replace("Workflow: demo", f"Epic: {epic}"))
        self.write(PLAN_PATH, plan_text(API, FORM))
        code, payload = self.orchestrate(workflow=epic)
        self.assertEqual(1, code, payload)
        proof = {"plan_approved": {"pr_url": PR_URL, "merge_commit": "m" * 40, "approvers": [],
                                   "actor": "binh@corp.com", "at": "2026-11-29T00:00:00Z"}}
        done = subprocess.run(["bd", "update", epic, "--set-metadata", f"gates={json.dumps(proof)}"], cwd=self.root,
                              capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual([], self.events("approval.recorded"))
        code, payload = self.orchestrate(workflow=epic)
        self.assertEqual(0, code, payload)
        self.assertEqual("recorded", payload["gate"])


if __name__ == "__main__":
    unittest.main()
