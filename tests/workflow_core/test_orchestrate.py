"""`gin orchestrate`: an approved plan becomes the epic, its track beads, their dependencies, the assignment manifest,
the track worktrees, and the orchestration_ready gate in one call. Each test runs in a temporary git repository; the
tests that need a real tracker run on Beads with the `bd` skip guard and again on the markdown backend."""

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
import types
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from workflow_core import lifecycle_cli, locking, orchestrate, tasks  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEventStore  # noqa: E402
from workflow_core.plan_reader import read_plan  # noqa: E402

CLI = SCRIPTS / "gin"
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@t"}
PLAN_PATH = ".planning/plans/2026-11-29-demo.md"
SPEC_PATH = ".planning/specs/2026-11-29-demo-design.md"
ROLES = """routing:
  roles:
    backend:
      preferred: [main_harness]
"""
SPEC = """# Demo feature

Workflow: demo
Kind: technical
Points: 3 (two small modules)

## Goal and scope

A reader and a writer.
"""
TRACK_1 = """### Track 1: Reader

- **Dependencies**: none
- **Files**:
  - Create `src/reader.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** the writer needs it.
- **Acceptance criteria**: reader tests pass.
"""
TRACK_2 = """### Track 2: Writer

- **Dependencies**: Track 1
- Area: backend
- Lane: api
- **Files**:
  - Create `src/writer.py`
- **Provider role**: `backend`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** it writes.
- **Human gate**: needs the production key.
- **Acceptance criteria**: writer tests pass.
"""


def plan_text(*tracks: str, mode: str = "sequential") -> str:
    strategy = f"```yaml\nexecution_strategy:\n  mode: direct\n  workers:\n    mode: {mode}\n```\n"
    return f"# Plan: Demo\n\nSpec: `{SPEC_PATH}`\n\n{strategy}\n## Tasks\n\n" + "\n".join(tracks) + "\n## Integration\n"


def git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def make_template(directory: Path, *assignments: str) -> Path:
    root = Path(directory)
    (root / ".claude").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@t")
    git(root, "config", "user.name", "t")
    git(root, "commit", "-q", "--allow-empty", "-m", "init")
    sets = [arg for value in assignments for arg in ("--set", value)]
    for argv in (["setup", "init", "--harness", "claude", "--non-interactive", "--approve", *sets],
                 ["setup", "refresh"]):
        if argv[1] == "refresh":
            with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
                config.write(ROLES)
        done = subprocess.run([sys.executable, str(CLI), *argv], cwd=root, env=ENV, text=True, capture_output=True)
        assert done.returncode == 0, done.stdout + done.stderr
    (root / SPEC_PATH).parent.mkdir(parents=True)
    (root / SPEC_PATH).write_text(SPEC, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "spec")
    git(root, "branch", "feat/demo")
    return root


def tree(root: Path) -> dict[str, tuple[int, int]]:
    """Every file under `root` with its size and modification time, except the Beads store and lock files: a read of
    the event log or of the markdown store creates its lock file."""
    return {path.relative_to(root).as_posix(): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in sorted(root.rglob("*")) if path.is_file() and path.suffix != ".lock"
            and ".beads" not in path.relative_to(root).parts}


class Base(unittest.TestCase):
    """One repository per test, copied from a template built once per class; `backend` picks the tracker."""

    backend = "markdown"

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        extra = ("providers.task_tracking=beads",) if cls.backend == "beads" else ()
        cls.template = make_template(Path(cls._templates.name) / "repo", *extra)

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        if self.backend == "beads":
            init_beads(self.root)
        self.beads()  # the markdown store writes its .gitignore and lock file on its first read

    # helpers

    def write_plan(self, text: str | None = None) -> None:
        path = self.root / PLAN_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(plan_text(TRACK_1, TRACK_2) if text is None else text, encoding="utf-8")

    def configure(self, worktree: str) -> None:
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write(f"project:\n  worktree: {worktree}\n")

    def lifecycle(self, *argv: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return lifecycle_cli.main([*argv, "--repository", str(self.root)])

    def approve(self, workflow: str = "demo") -> None:
        self.assertEqual(0, self.lifecycle("record", "plan-approved", "--evidence", PLAN_PATH,
                                           "--workflow-id", workflow, "--actor", "t@t"))

    def ready_repo(self, worktree: str = "never") -> None:
        self.write_plan()
        self.configure(worktree)
        self.approve()

    def run_cli(self, *argv: str, workflow: str | None = "demo", actor: str | None = "t@t") -> tuple[int, str, str]:
        extra = [*(["--workflow-id", workflow] if workflow else []), *(["--actor", actor] if actor else [])]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["orchestrate", "--plan", PLAN_PATH, *extra, *argv, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def orchestrate(self, *argv: str, **options: str | None) -> tuple[int, dict]:
        code, out, err = self.run_cli(*argv, "--format", "json", **options)
        try:
            return code, json.loads(out)
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out}{err}") from None

    def beads(self) -> list[dict]:
        found = tasks.query(self.root, ["list", "--all", "--limit", "0"])
        self.assertIsInstance(found, list)
        return found

    def children(self, epic: str) -> list[dict]:
        return [bead for bead in self.beads() if any(dep.get("type") == "parent-child" and dep.get("depends_on_id") == epic
                                                     for dep in bead.get("dependencies") or [])]

    def events(self, event_type: str = "orchestration.ready") -> list:
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        found = WorkflowEventStore(path).read_all() if path.is_file() else []
        return [event for event in found if event.event_type == event_type]

    def task(self, *argv: str) -> dict:
        """One `gin task` call as a skill would run it; its JSON result."""
        done = subprocess.run([sys.executable, str(CLI), "task", *argv, "--json"], cwd=self.root, env=ENV, text=True,
                              capture_output=True)
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)
        result = json.JSONDecoder().raw_decode(done.stdout.lstrip())[0]
        return result[0] if isinstance(result, list) else result

    def worktree_list(self) -> str:
        return git(self.root, "worktree", "list", "--porcelain")


class Shared:
    """Behaviour both backends share; mixed into a markdown and a Beads test class."""

    def test_creates_beads_dependencies_manifest_worktrees_and_gate(self):
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("ready", payload["status"])
        epic = payload["epic"]
        children = {bead["id"]: bead for bead in self.children(epic)}
        ids = [track["id"] for track in payload["tracks"]]
        self.assertEqual(set(ids), set(children))
        self.assertEqual([(1, "created"), (2, "created")], [(t["number"], t["state"]) for t in payload["tracks"]])
        self.assertIn(f"Plan: {PLAN_PATH}, Track 1", children[ids[0]]["description"])
        self.assertIn(f"Plan: {PLAN_PATH}, Track 2", children[ids[1]]["description"])
        blocks = [dep["depends_on_id"] for dep in children[ids[1]]["dependencies"] if dep["type"] == "blocks"]
        self.assertEqual([ids[0]], blocks)
        self.assertEqual([{"bead": ids[1], "depends_on": ids[0]}], payload["dependencies_added"])
        manifest = (self.root / payload["manifest"]).read_text(encoding="utf-8")
        self.assertTrue(all(bead in manifest for bead in ids))
        self.assertEqual(".agent-workflow/runtime/assignments/demo.yaml", payload["manifest"])
        for number, bead in enumerate(ids, start=1):
            path = self.root / ".planning/worktrees" / bead
            self.assertEqual(f"feat/demo-t{number}", git(path, "rev-parse", "--abbrev-ref", "HEAD"))
            self.assertEqual(git(self.root, "rev-parse", "feat/demo"), git(path, "rev-parse", "HEAD"))
        self.assertEqual(["created", "created"], [w["state"] for w in payload["worktrees"]])
        (ready,) = self.events()
        self.assertEqual(epic, ready.payload["epic"])
        self.assertEqual(f"{ids[0]}, {ids[1]}; .planning/worktrees/{ids[0]}, .planning/worktrees/{ids[1]}; feat/demo",
                         ready.payload["evidence"])
        self.assertEqual("recorded", payload["gate"])

    def test_second_run_changes_nothing(self):
        self.ready_repo(worktree="always")
        self.assertEqual(0, self.orchestrate()[0])
        beads, worktrees = self.beads(), self.worktree_list()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(["existing", "existing"], [track["state"] for track in payload["tracks"]])
        self.assertEqual([], payload["dependencies_added"])
        self.assertEqual(["existing", "existing"], [worktree["state"] for worktree in payload["worktrees"]])
        self.assertEqual("already_recorded", payload["gate"])
        self.assertEqual(sorted(bead["id"] for bead in beads), sorted(bead["id"] for bead in self.beads()))
        self.assertEqual(worktrees, self.worktree_list())
        self.assertEqual(1, len(self.events()))

    def test_resume_after_tracker_failure(self):
        self.ready_repo()
        real, creates = orchestrate._tracker, []

        def failing(root, argv):
            if argv[:1] == ["create"] and "--parent" in argv:
                if len(creates) == 1:
                    raise orchestrate.OrchestrateError("bd create failed: disk full")
                creates.append(argv)
            return real(root, argv)

        with mock.patch.object(orchestrate, "_tracker", failing):
            code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual("error", payload["status"])
        self.assertIn("bd create failed: disk full", payload["diagnostics"][0])
        self.assertEqual([], self.events())
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(["existing", "created"], [track["state"] for track in payload["tracks"]])
        self.assertEqual(2, len(self.children(payload["epic"])))
        self.assertEqual(1, len([bead for bead in self.beads() if bead.get("issue_type") == "epic"]))
        self.assertEqual(1, len(self.events()))

    def test_track_never_inherits_epic_labels(self):
        epic = self.task("create", "--title", "Demo", "--type", "epic", "--labels", "roadmap,export:demo")["id"]
        (self.root / SPEC_PATH).write_text(SPEC.replace("Workflow: demo", f"Epic: {epic}"), encoding="utf-8")
        self.write_plan()
        self.configure("never")
        self.approve(epic)
        code, payload = self.orchestrate(workflow=epic)
        self.assertEqual(0, code, payload)
        self.assertEqual(epic, payload["epic"])
        for child in self.children(epic):
            self.assertFalse({"roadmap", "export:demo"} & set(child.get("labels") or []), child)

    def test_plan_line_survives_a_template_override(self):
        override = self.root / ".agent-workflow/templates/task.md"
        override.parent.mkdir(parents=True)
        override.write_text("{{summary}}\nFiles: {{files}}\n", encoding="utf-8")
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        for track in payload["tracks"]:
            (child,) = [bead for bead in self.children(payload["epic"]) if bead["id"] == track["id"]]
            self.assertIn(f"Plan: {PLAN_PATH}, Track {track['number']}", child["description"])
        count = len(self.beads())
        self.assertEqual(0, self.orchestrate()[0])
        self.assertEqual(count, len(self.beads()))

    def test_check_writes_nothing(self):
        self.ready_repo(worktree="always")
        before, beads, branches = tree(self.root), self.beads(), git(self.root, "branch", "--list")
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertEqual("checked", payload["status"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual(beads, self.beads())
        self.assertEqual(branches, git(self.root, "branch", "--list"))
        self.assertEqual([], self.events())

    def test_shipped_workflow_exits_2(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        for track in payload["tracks"]:
            self.task("close", track["id"])
        self.task("close", payload["epic"])
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(2, code, payload)
        self.assertEqual(["workflow demo is already shipped; pass --workflow-id <new-id> for new work"],
                         payload["diagnostics"])
        self.assertEqual(before, tree(self.root))

    def test_epic_created_with_kind_and_points(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        (epic,) = [bead for bead in self.beads() if bead.get("issue_type") == "epic"]
        self.assertEqual(payload["epic"], epic["id"])
        self.assertEqual("Demo feature", epic["title"])
        self.assertEqual({"kind:technical", "workflow:demo"}, set(epic.get("labels") or []))
        if self.backend == "beads":
            self.assertEqual(3, epic["metadata"]["points"])
            self.assertEqual("two small modules", epic["metadata"]["points_reason"])
        self.assertEqual([], payload["warnings"])

    def test_human_gate_and_area_labels(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first, second = (next(bead for bead in self.children(payload["epic"]) if bead["id"] == track["id"])
                         for track in payload["tracks"])
        self.assertEqual([], first.get("labels") or [])
        self.assertEqual({"human-gate", "area:backend", "lane:api"}, set(second["labels"]))
        self.assertIn("\nLane: api", second["description"])
        self.assertIn("writer tests pass.", str(second.get("acceptance_criteria")))


class MarkdownTests(Shared, Base):
    backend = "markdown"

    def test_unmet_plan_approval_writes_nothing(self):
        self.write_plan()
        self.configure("always")
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual("findings", payload["status"])
        self.assertEqual([f"Plan: plan_approved is unmet; record it with gin record plan-approved --evidence "
                          f"{PLAN_PATH} --workflow-id demo --actor <id>"], payload["diagnostics"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual([], self.beads())

    def test_check_before_plan_approval_has_no_finding_and_writes_nothing(self):
        self.write_plan()
        self.configure("always")
        before = tree(self.root)
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertEqual("checked", payload["status"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual([], self.beads())
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertTrue(payload["diagnostics"][0].startswith("Plan: plan_approved is unmet"))

    def test_check_warns_for_a_weakest_model_track_without_steps(self):
        self.write_plan()
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertEqual("checked", payload["status"])
        self.assertEqual(["Track 2: Model haiku is the weakest of the catalog and the track has no Steps block; "
                          "add exact steps or raise the model"], payload["warnings"])

    def test_check_does_not_warn_with_steps(self):
        self.write_plan(plan_text(TRACK_1, TRACK_2 + "- **Steps**:\n  - [ ] **Step 1: write it**\n"))
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["warnings"])

    def test_check_does_not_warn_for_another_model(self):
        self.write_plan(plan_text(TRACK_1))
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["warnings"])

    def test_a_one_model_catalog_needs_no_steps(self):
        tracks = read_plan(Path("plan.md"), plan_text(TRACK_1.replace("sonnet", "gpt-6-astra"))).tracks
        config = types.SimpleNamespace(to_dict=lambda: {})
        self.assertEqual([], orchestrate._steps_warnings(tracks, config, "codex"))

    def test_a_full_run_does_not_warn_about_steps(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["warnings"])

    def test_waived_plan_approval_proceeds(self):
        self.write_plan()
        self.configure("never")
        self.assertEqual(0, self.lifecycle("unblock", "--gate", "plan_approved", "--reason", "trivial",
                                           "--actor", "t@t", "--workflow-id", "demo"))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("ready", payload["status"])

    def test_all_diagnostics_in_one_run(self):
        no_model = TRACK_1.replace("- **Model:** `sonnet`\n", "")
        self.write_plan(plan_text(no_model, TRACK_2.replace("- **Model:** `haiku`\n", ""),
                                  TRACK_1.replace("Track 1: Reader", "Track 3: Third").replace("none", "Track 9")))
        self.configure("never")
        self.approve()
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 3: depends on Track 9, which the plan does not have",
                          "Track 1: model '' is not in the catalog; allowed: haiku, sonnet, opus",
                          "Track 2: model '' is not in the catalog; allowed: haiku, sonnet, opus"],
                         payload["diagnostics"])
        self.assertEqual(before, tree(self.root))
        self.assertEqual([], self.beads())

    def test_missing_effort_is_a_diagnostic(self):
        self.write_plan(plan_text(TRACK_1.replace("- **Effort:** `medium`\n", "")))
        self.configure("never")
        self.approve()
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 1: no Effort line; the catalog lists low, medium, high, xhigh, max"],
                         payload["diagnostics"])

    def test_default_workflow_id(self):
        (self.root / SPEC_PATH).write_text(SPEC.replace("Workflow: demo", "Workflow: default-workflow"),
                                           encoding="utf-8")
        self.write_plan()
        self.configure("never")
        self.approve("default-workflow")
        code, payload = self.orchestrate(workflow=None)
        self.assertEqual(0, code, payload)
        self.assertEqual("default-workflow", payload["workflow_id"])
        self.assertEqual(".agent-workflow/runtime/assignments/default-workflow.yaml", payload["manifest"])
        (ready,) = self.events()
        self.assertEqual("default-workflow", ready.workflow_id)

    def test_epic_from_spec_line(self):
        epic = self.task("create", "--title", "Roadmap epic", "--type", "epic", "--labels", "roadmap")["id"]
        (self.root / SPEC_PATH).write_text(SPEC.replace("Workflow: demo", f"Epic: {epic}"), encoding="utf-8")
        self.write_plan()
        self.configure("never")
        self.approve(epic)
        code, payload = self.orchestrate(workflow=epic)
        self.assertEqual(0, code, payload)
        self.assertEqual(epic, payload["epic"])
        self.assertEqual([epic], [bead["id"] for bead in self.beads() if bead.get("issue_type") == "epic"])
        self.assertEqual(2, len(self.children(epic)))

    def test_epic_line_naming_no_bead_is_a_diagnostic(self):
        (self.root / SPEC_PATH).write_text(SPEC.replace("Workflow: demo", "Epic: t-none"), encoding="utf-8")
        self.write_plan()
        self.configure("never")
        self.approve("t-none")
        code, payload = self.orchestrate(workflow="t-none")
        self.assertEqual(1, code, payload)
        self.assertEqual(1, len(payload["diagnostics"]))
        self.assertTrue(payload["diagnostics"][0].startswith("Spec: epic t-none cannot be read"), payload)

    def test_missing_spec_is_a_diagnostic(self):
        (self.root / SPEC_PATH).unlink()
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Spec: no spec in .planning/specs names Epic: demo or Workflow: demo"],
                         payload["diagnostics"])

    def test_worktree_setting(self):
        expected = {("never", "sequential"): 0, ("never", "parallel"): 0, ("parallel", "sequential"): 0,
                    ("parallel", "parallel"): 2, ("always", "sequential"): 2, ("always", "parallel"): 2}
        for (setting, mode), count in expected.items():
            with self.subTest(setting=setting, mode=mode):
                self.setUp()
                self.write_plan(plan_text(TRACK_1, TRACK_2, mode=mode))
                self.configure(setting)
                self.approve()
                code, payload = self.orchestrate()
                self.assertEqual(0, code, payload)
                self.assertEqual(count, len(payload["worktrees"]))
                self.assertEqual(count, len(list((self.root / ".planning/worktrees").glob("*"))))
                self.assertEqual([], payload["warnings"])

    def test_no_worktrees_warns(self):
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate("--no-worktrees")
        self.assertEqual(0, code, payload)
        self.assertEqual([], payload["worktrees"])
        self.assertEqual(["worktrees skipped: needs the approval recorded in the bead notes"], payload["warnings"])
        self.assertFalse((self.root / ".planning/worktrees").exists())
        self.assertTrue(self.events()[0].payload["evidence"].endswith("; none; feat/demo"))

    def test_existing_worktree_counts(self):
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first = payload["worktrees"]
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([{**worktree, "state": "existing"} for worktree in first], payload["worktrees"])

    def test_worktree_on_another_branch_is_a_diagnostic(self):
        self.ready_repo(worktree="never")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        bead = payload["tracks"][0]["id"]
        git(self.root, "worktree", "add", "-q", "-b", "other", f".planning/worktrees/{bead}", "main")
        self.configure("always")
        before = tree(self.root)
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Track 1: .planning/worktrees/{bead} is on other, not feat/demo-t1"],
                         payload["diagnostics"])
        self.assertEqual(before, tree(self.root))

    def test_missing_base_branch_is_a_diagnostic(self):
        git(self.root, "branch", "-D", "feat/demo")
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Worktrees: base branch feat/demo does not exist; create it with git branch feat/demo"],
                         payload["diagnostics"])
        self.assertEqual([], self.beads())

    def test_drift_is_a_warning(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first, second = (track["id"] for track in payload["tracks"])
        self.write_plan(plan_text(TRACK_1.replace("Track 1: Reader", "Track 1: Reader v2")))
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual([f"Track 1: {first} is titled 'Reader'; the plan says 'Reader v2'",
                          f"{second}: names Track 2, which the plan no longer has"], payload["warnings"])
        titles = {bead["id"]: bead["title"] for bead in self.beads()}
        self.assertEqual("Reader", titles[first])
        self.assertEqual("open", next(bead for bead in self.beads() if bead["id"] == second)["status"])

    def test_a_bead_titled_with_the_track_prefix_is_not_drift(self):
        doc = read_plan(Path(PLAN_PATH), plan_text(TRACK_1))
        child = {"id": "b1", "title": "Track 1: Reader", "description": f"Plan: {PLAN_PATH}, Track 1"}
        matched, warnings = orchestrate._match([child], PLAN_PATH, doc.tracks)
        self.assertEqual(([1], []), (list(matched), warnings))
        child["title"] = "Track 1: Other"
        self.assertEqual(["Track 1: b1 is titled 'Track 1: Other'; the plan says 'Reader'"],
                         orchestrate._match([child], PLAN_PATH, doc.tracks)[1])

    def test_state_json_unchanged(self):
        self.ready_repo()
        before = lifecycle_cli.state_payload(self.root, "demo", bind=False)[0]
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        after = lifecycle_cli.state_payload(self.root, "demo", bind=False)[0]
        self.assertEqual(sorted(before), sorted(after))
        self.assertEqual("satisfied", after["gates"]["orchestration_ready"])
        self.assertEqual(payload["epic"], after["epic"])
        self.assertEqual(sorted(before["gates"]), sorted(after["gates"]))

    def test_json_output_keys(self):
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual({"status", "workflow_id", "epic", "tracks", "dependencies_added", "manifest", "worktrees",
                          "branch", "gate", "diagnostics", "warnings", "goal", "next"}, set(payload))
        self.assertEqual({"number", "id", "state"}, set(payload["tracks"][0]))
        self.assertEqual({"track", "path", "branch", "state"}, set(payload["worktrees"][0]))
        self.assertEqual("feat/demo", payload["branch"])
        self.assertTrue(payload["goal"].startswith("/goal tracks"), payload["goal"])
        self.assertEqual(f"Next: /clear, then /gin:execute {payload['tracks'][0]['id']}", payload["next"])

    def test_text_output_has_one_line_per_step(self):
        self.ready_repo()
        code, out, _ = self.run_cli()
        self.assertEqual(0, code, out)
        lines = out.splitlines()
        self.assertTrue(lines[0].startswith("epic: ") and lines[0].endswith(" (created)"), lines)
        self.assertTrue(lines[1].startswith("Track 1: ") and lines[1].endswith(" (created)"), lines)
        self.assertTrue(any(line.startswith("dependency: ") for line in lines), lines)
        self.assertIn("manifest: .agent-workflow/runtime/assignments/demo.yaml", lines)
        self.assertIn("gate: orchestration-ready recorded", lines)
        self.assertTrue(lines[-1].startswith("Next: /clear, then /gin:execute "), lines)
        self.assertTrue(lines[-2].startswith("/goal tracks"), lines)

    def test_check_on_an_uninitialised_store_writes_nothing(self):
        shutil.rmtree(self.root / ".planning/tasks")
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate("--check", actor=None)
        self.assertEqual(0, code, payload)
        self.assertFalse((self.root / ".planning/tasks").exists())

    def test_next_leaves_out_prep_beads_and_tracks_blocked_outside_the_epic(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first = payload["tracks"][0]["id"]
        self.assertEqual(f"Next: /clear, then /gin:execute {first}", payload["next"])
        outside = self.task("create", "--title", "Outside work")["id"]
        self.task("dep", "add", first, outside)
        self.task("create", "--title", "Prep", "--parent", payload["epic"], "--labels", "prep")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual("Next: /clear, then /gin:execute", payload["next"])

    def test_next_counts_a_closed_blocker_outside_the_epic(self):
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first = payload["tracks"][0]["id"]
        outside = self.task("create", "--title", "Outside work")["id"]
        self.task("dep", "add", first, outside)
        self.task("close", outside)
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(f"Next: /clear, then /gin:execute {first}", payload["next"])

    def test_workspace_error_exits_2(self):
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("workspace: 3\n")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=self.root), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = orchestrate.main(["--plan", PLAN_PATH, "--workflow-id", "demo", "--actor", "t@t"])
        self.assertEqual(2, code, out.getvalue() + err.getvalue())
        self.assertEqual("error: workspace must be a mapping\n", err.getvalue())

    def test_workspace_error_prints_json(self):
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("workspace: 3\n")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=self.root), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(err):
            code = orchestrate.main(["--plan", PLAN_PATH, "--workflow-id", "demo", "--actor", "t@t",
                                     "--format", "json"])
        self.assertEqual(2, code, out.getvalue() + err.getvalue())
        payload = json.loads(out.getvalue())
        self.assertEqual(("error", ["workspace must be a mapping"], "demo"),
                         (payload["status"], payload["diagnostics"], payload["workflow_id"]))
        self.assertEqual({"status", "workflow_id", "epic", "tracks", "dependencies_added", "manifest", "worktrees",
                          "branch", "gate", "diagnostics", "warnings", "goal", "next"}, set(payload))

    def test_branch_without_its_worktree_is_a_diagnostic(self):
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        bead = payload["tracks"][0]["id"]
        git(self.root, "worktree", "remove", f".planning/worktrees/{bead}")
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Track 1: branch feat/demo-t1 exists without its worktree; check it out with "
                          f"gin worktree checkout {bead} feat/demo-t1"], payload["diagnostics"])
        git(self.root, "worktree", "add", "-q", f".planning/worktrees/{bead}", "feat/demo-t1")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        self.assertEqual(["existing", "existing"], [worktree["state"] for worktree in payload["worktrees"]])

    def test_branch_of_a_track_without_a_bead_is_a_diagnostic(self):
        git(self.root, "branch", "feat/demo-t2", "feat/demo")
        self.ready_repo(worktree="always")
        code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual(["Track 2: branch feat/demo-t2 exists, but the track has no bead yet; rename or delete "
                          "the branch"], payload["diagnostics"])

    def test_worktree_on_another_branch_found_while_creating(self):
        self.ready_repo(worktree="never")
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        bead = payload["tracks"][0]["id"]
        self.configure("always")
        real = orchestrate._check

        def then_another_run(*args, **kwargs):
            found = real(*args, **kwargs)
            git(self.root, "worktree", "add", "-q", "-b", "other", f".planning/worktrees/{bead}", "main")
            return found

        with mock.patch.object(orchestrate, "_check", then_another_run):
            code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertEqual([f"Track 1: .planning/worktrees/{bead} is on other, not feat/demo-t1"],
                         payload["diagnostics"])
        self.assertIsNone(payload["gate"])

    def test_actor_required(self):
        self.ready_repo()
        code, out, err = self.run_cli(actor=None)
        self.assertEqual(2, code, out + err)
        self.assertEqual("error: --actor is required\n", err)
        self.assertEqual([], self.beads())

    def test_two_runs_are_serialised(self):
        self.ready_repo()
        lock = self.root / ".agent-workflow/runtime/orchestrate-demo.lock"
        with locking.file_lock(lock), mock.patch.object(locking, "LOCK_TIMEOUT", 0.2):
            code, payload = self.orchestrate()
        self.assertEqual(1, code, payload)
        self.assertIn("orchestrate-demo.lock", payload["diagnostics"][0])
        self.assertEqual([], self.beads())
        self.assertEqual(0, self.orchestrate()[0])


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class BeadsTests(Shared, Base):
    backend = "beads"

    def test_next_counts_a_shipped_external_capability(self):
        provider = self.root.parent / "prov"
        provider.mkdir()
        git(provider, "init", "-q")
        init_beads(provider, "p")
        bd = lambda root, *argv: subprocess.run(["bd", *argv], cwd=root, check=True, capture_output=True, text=True,
                                                stdin=subprocess.DEVNULL, timeout=60).stdout
        capability = json.loads(bd(provider, "create", "Capability", "--labels", "provides:cap", "--json"))["id"]
        bd(self.root, "config", "set", "external_projects.prov", "../prov/.beads")
        self.ready_repo()
        code, payload = self.orchestrate()
        self.assertEqual(0, code, payload)
        first = payload["tracks"][0]["id"]
        bd(self.root, "dep", "add", first, "external:prov:cap")
        self.assertEqual("Next: /clear, then /gin:execute", self.orchestrate()[1]["next"])
        bd(provider, "close", capability)
        self.assertEqual(f"Next: /clear, then /gin:execute {first}", self.orchestrate()[1]["next"])


if __name__ == "__main__":
    unittest.main()
