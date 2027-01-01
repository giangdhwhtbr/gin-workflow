"""`gin batch prepare`: the checks before anything else, suggestion without ids, where an epic's spec
is, its topic and worktree, the drafting label under the batch lock, and the JSON the `batch-draft` workflow reads.
The layout, backend, and stage tests need no `bd`; the others run on Beads and carry the skip guard."""

from __future__ import annotations

import contextlib
from datetime import date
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

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_batch_workflow_script import NODE, draft, run_raw  # noqa: E402
from test_orchestrate import ENV, git, make_template  # noqa: E402
from workflow_core import batch, batch_cli, orchestrate, specs  # noqa: E402
from workflow_core.catalog import Catalog  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

SKILLS = Path(__file__).resolve().parents[2] / "plugins/gin-workflow/src/skills"
OLD = "2026-01-01T00:00:00Z"  # the committer date of every spec commit, so each comment is newer
HELD = "{0}: held by another run; gin batch close --abandon {0} if that run stopped\n"


def run(root: Path, *argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli_main(["batch", "prepare", *argv, "--repository", str(root)])
    return code, out.getvalue(), err.getvalue()


def spec_text(epic: str, title: str = "Demo") -> str:
    return (f"# {title}\n\nEpic: {epic}\nKind: capability\nPoints: 3 (small)\n\n## Goal and scope\n\nA thing.\n\n"
            "## User Stories\n\n### US-1: Do it\nAs a user, I want it, so that it works.\n\n"
            "Acceptance criteria:\n- It works.\n")


def commit_on(root: Path, branch: str, path: str, text: str) -> None:
    """Commit `text` at `path` on `branch` (made from `main` when missing) with an old committer date, then return
    to `main`."""
    known = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=root,
                           capture_output=True).returncode == 0
    git(root, "checkout", "-q", *((branch,) if known else ("-b", branch, "main")))
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    git(root, "add", path)
    subprocess.run(["git", "commit", "-q", "-m", f"spec on {branch}"], cwd=root, check=True, capture_output=True,
                   env={**ENV, "GIT_COMMITTER_DATE": OLD, "GIT_AUTHOR_DATE": OLD})
    git(root, "checkout", "-q", "main")


TQ_SECTION = "\n## Open Technical Questions\n\n- TQ-1: Which lock?\n{decision}"
SPEC_PATH = ".planning/specs/2026-01-01-x-design.md"
PLAN_PATH = ".planning/plans/2026-01-02-x.md"


def plan_file(epic: str, title: str = "Demo") -> str:
    return f"# Plan: {title}\n\nEpic: {epic}\n\n## Objective\nA plan.\n"


class BeforeAnything(unittest.TestCase):
    def repo(self, *assignments: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return make_template(Path(directory.name) / "repo", *assignments)

    def test_sdd_layout_exits_1(self):
        root = self.repo("artifacts.layout=sdd", "providers.task_tracking=beads")
        self.assertEqual(run(root, "--stage", "spec", "--suggest"),
                         (1, "", "error: batch discuss supports the legacy layout only\n"))

    def test_markdown_backend_exits_1(self):
        root = self.repo()
        self.assertEqual(run(root, "--stage", "spec", "--suggest"), (1, "", "error: batch discuss needs Beads\n"))

    def test_plan_stage_makes_the_same_checks(self):
        root = self.repo("artifacts.layout=sdd", "providers.task_tracking=beads")
        self.assertEqual(run(root, "--stage", "plan", "--suggest"),
                         (1, "", "error: batch discuss supports the legacy layout only\n"))
        self.assertEqual(run(self.repo(), "--stage", "plan", "--suggest"),
                         (1, "", "error: batch discuss needs Beads\n"))


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class OnBeads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        root = make_template(Path(cls._templates.name) / "repo", "providers.task_tracking=beads")
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("clarify:\n  max_questions: 5\n")
        git(root, "commit", "-q", "-am", "max questions")
        init_beads(root)
        cls.template = root

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CODE_DISABLE_WORKFLOWS"}
        patcher = mock.patch.dict(os.environ, {**environment, "CLAUDE_CONFIG_DIR": directory.name}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tracker(self, *argv: str):
        return orchestrate._tracker(self.root, list(argv))

    def epic(self, title: str, *labels: str, priority: int = 2, description: str = "Do the thing.") -> str:
        made = self.tracker("create", title, "-t", "epic", "-d", description, "-p", str(priority),
                            "--labels", ",".join(("kind:capability", *labels)))
        return (made[0] if isinstance(made, list) else made)["id"]

    def bare_epic(self, title: str) -> str:
        """An epic with no `kind:` label, as the real backlog has."""
        made = self.tracker("create", title, "-t", "epic", "-d", "Do the thing.")
        return (made[0] if isinstance(made, list) else made)["id"]

    def comment(self, bead: str, text: str) -> None:
        self.tracker("comments", "add", bead, text)

    def confirm(self, bead: str) -> None:
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
                event_type="requirement.confirmed", workflow_id=bead, payload={"evidence": "spec.md"}))

    def labels(self, bead: str) -> list[str]:
        shown = self.tracker("show", bead)
        return sorted((shown[0] if isinstance(shown, list) else shown).get("labels") or [])

    def state(self) -> dict[str, tuple[list[str], list[str]]]:
        rows = self.tracker("list", "--all", "--limit", "0")
        shown = self.tracker("show", *[row["id"] for row in rows], "--include-comments")
        return {record["id"]: (sorted(record.get("labels") or []),
                               [item["text"] for item in record.get("comments") or []]) for record in shown}

    def prepare(self, *ids: str) -> dict:
        code, out, err = run(self.root, "--stage", "spec", *ids, "--skills", str(SKILLS), "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def suggest(self) -> list[dict]:
        code, out, err = run(self.root, "--stage", "spec", "--suggest", "--json")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["stage"], "spec")
        return payload["suggestions"]

    def branch_of(self, worktree: Path) -> str:
        return git(worktree, "rev-parse", "--abbrev-ref", "HEAD")

    def test_suggest_orders_and_writes_nothing(self):
        made = self.tracker("create", "M1", "-t", "milestone", "--metadata", '{"kickoff": "2026-01-01"}')
        milestone = (made[0] if isinstance(made, list) else made)["id"]
        active = self.epic("Active", priority=3)
        self.tracker("update", active, "--parent", milestone)
        later = self.epic("Roadmap later", "roadmap", priority=1)
        first = self.epic("Roadmap first", "roadmap", priority=0)
        other = self.epic("Other", priority=0)
        self.comment(other, "[gin question] spec-1: Which store? | sqlite | files")
        container = self.tracker("create", "Group", "-t", "epic", "-d", "Groups beads.")
        container_id = (container[0] if isinstance(container, list) else container)["id"]
        grouped = self.bare_epic("Grouped")
        self.tracker("update", grouped, "--parent", container_id)
        childless = self.bare_epic("Childless")
        confirmed = self.epic("Confirmed")
        self.confirm(confirmed)
        closed = self.epic("Closed")
        self.tracker("close", closed)
        before = self.state()
        found = self.suggest()
        self.assertEqual([(item["epic"], item["group"], item["step"]) for item in found],
                         [(active, "active", "no_spec"), (first, "roadmap", "no_spec"),
                          (later, "roadmap", "no_spec"), (other, "other", "spec_questions"),
                          *((epic, "other", "no_spec") for epic in sorted((grouped, childless)))])
        self.assertEqual(found[0]["title"], "Active")
        self.assertNotIn(container_id, [item["epic"] for item in found])
        self.assertEqual(self.state(), before)
        self.assertFalse((self.root / ".planning/worktrees").exists())
        self.assertFalse((self.root / ".agent-workflow/runtime/batch.lock").exists())
        code, out, _ = run(self.root, "--stage", "spec", "--suggest")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], f"{active}: no_spec (active) Active")

    def test_malformed_kickoff_is_not_active(self):
        made = self.tracker("create", "M2", "-t", "milestone", "--metadata", '{"kickoff": "soon"}')
        epic = self.epic("Under a broken milestone")
        self.tracker("update", epic, "--parent", (made[0] if isinstance(made, list) else made)["id"])
        self.assertEqual([(item["epic"], item["group"]) for item in self.suggest()], [(epic, "other")])

    def test_suggest_leaves_out_open_unconfirmed_dependency(self):
        open_dep = self.epic("Open dependency")
        confirmed_dep = self.epic("Confirmed dependency")
        self.confirm(confirmed_dep)
        closed_dep = self.epic("Closed dependency")
        self.tracker("close", closed_dep)
        by_blocks = self.epic("Blocked in Beads")
        self.tracker("dep", "add", by_blocks, open_dep)
        by_roadmap = self.epic("Blocked in the roadmap")
        kept_blocks = self.epic("Waits on a confirmed spec")
        self.tracker("dep", "add", kept_blocks, confirmed_dep)
        kept_roadmap = self.epic("Waits on a closed epic")
        roadmap = self.root / ".planning/roadmap.md"
        roadmap.write_text(f"# Roadmap: X\n\n## Unassigned\n\n### Blocked in the roadmap\nEpic: {by_roadmap}\n"
                           f"Depends on: {open_dep}\n\n### Waits on a closed epic\nEpic: {kept_roadmap}\n"
                           f"Depends on: {closed_dep}\n", encoding="utf-8")
        found = {item["epic"] for item in self.suggest()}
        self.assertEqual(found, {open_dep, kept_blocks, kept_roadmap})

    def test_confirmed_epic_is_refused_with_batch_plan(self):
        epic = self.epic("Confirmed")
        self.confirm(epic)
        payload = self.prepare(epic)
        self.assertEqual(payload["skipped"],
                         [{"epic": epic, "reason": "spec confirmed", "next": f"/gin:batch-plan {epic}"}])
        self.assertEqual((payload["draft"], payload["pending"], payload["failed"]), ([], [], []))
        code, out, _ = run(self.root, "--stage", "spec", epic, "--skills", str(SKILLS))
        self.assertEqual((code, out), (0, f"{epic}: spec confirmed; /gin:batch-plan {epic}\n"))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_finds_spec_on_branch_tip(self):
        epic = self.epic("Branch spec")
        path = ".planning/specs/2026-01-01-x-design.md"
        commit_on(self.root, "feat/other", path, spec_text(epic))
        commit_on(self.root, "feat/x", path, spec_text(epic))
        self.assertFalse((self.root / path).exists())
        self.assertEqual(batch_cli.find_files(self.root, epic, "spec"), [(path, "feat/x")])
        payload = self.prepare(epic)
        self.assertEqual(payload["failed"], [])
        [entry] = payload["pending"]
        self.assertEqual((entry["epic"], entry["step"], entry["file"], entry["branch"]),
                         (epic, "spec_review", path, "feat/x"))
        worktree = Path(entry["worktree"])
        self.assertEqual(worktree, (self.root / ".planning/worktrees" / epic).resolve())
        self.assertEqual(self.branch_of(worktree), "feat/x")
        self.assertTrue((worktree / path).is_file())

    def test_two_specs_fail_with_both_paths(self):
        epic = self.epic("Two specs")
        first, second = ".planning/specs/2026-01-01-a-design.md", ".planning/specs/2026-01-01-b-design.md"
        commit_on(self.root, "feat/a", first, spec_text(epic))
        commit_on(self.root, "feat/b", second, spec_text(epic))
        payload = self.prepare(epic)
        self.assertEqual(payload["failed"], [{"epic": epic, "cause": f"two specs name {epic}: {first}, {second}"}])
        self.assertEqual((payload["draft"], payload["pending"]), ([], []))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        self.assertFalse((self.root / ".planning/worktrees" / epic).exists())

    def test_topic_suffix_when_branch_taken(self):
        epic = self.epic("Demo")  # the template has feat/demo, and no spec on it names this epic
        [entry] = self.prepare(epic)["draft"]
        self.assertEqual((entry["topic"], entry["branch"]), ("demo-2", "feat/demo-2"))
        self.assertEqual(entry["output"], f".planning/specs/{date.today().isoformat()}-demo-2-design.md")
        self.assertEqual(self.branch_of(Path(entry["worktree"])), "feat/demo-2")

    def test_topic_suffix_when_branch_is_only_on_origin(self):
        origin = self.root.parent / "origin.git"
        git(self.root.parent, "init", "-q", "--bare", str(origin))
        git(self.root, "remote", "add", "origin", str(origin))
        commit_on(self.root, "feat/schedule-queue", "old.txt", "another epic's old work\n")
        git(self.root, "push", "-q", "origin", "feat/schedule-queue")
        git(self.root, "branch", "-q", "-D", "feat/schedule-queue")
        epic = self.epic("Schedule queue")
        [entry] = self.prepare(epic)["draft"]
        self.assertEqual((entry["topic"], entry["branch"]), ("schedule-queue-2", "feat/schedule-queue-2"))
        worktree = Path(entry["worktree"])
        self.assertEqual(self.branch_of(worktree), "feat/schedule-queue-2")
        self.assertFalse((worktree / "old.txt").exists())

    def test_creates_then_reuses_worktree(self):
        epic = self.epic("Widget")
        [entry] = self.prepare(epic)["draft"]
        worktree = Path(entry["worktree"])
        self.assertEqual((worktree, self.branch_of(worktree)),
                         ((self.root / ".planning/worktrees" / epic).resolve(), "feat/widget"))
        self.tracker("update", epic, "--remove-label", batch.DRAFTING)
        again = self.prepare(epic)
        self.assertEqual(again["failed"], [])
        self.assertEqual([item["worktree"] for item in again["draft"]], [str(worktree)])
        other = self.epic("Gadget")
        git(self.root, "worktree", "add", "-q", "-b", "elsewhere", str(self.root / ".planning/worktrees" / other),
            "main")
        payload = self.prepare(other)
        self.assertEqual(payload["failed"], [{"epic": other, "cause": f"worktree .planning/worktrees/{other} is on "
                                                                       "elsewhere, not feat/gadget"}])
        self.assertNotIn(batch.DRAFTING, self.labels(other))

    def test_labels_drafts_and_second_run_prints_held(self):
        epic = self.epic("Held")
        payload = self.prepare(epic)
        self.assertEqual([item["epic"] for item in payload["draft"]], [epic])
        self.assertIn(batch.DRAFTING, self.labels(epic))
        code, out, err = run(self.root, "--stage", "spec", epic, "--skills", str(SKILLS))
        self.assertEqual((code, out, err), (0, HELD.format(epic), ""))
        self.assertEqual(self.prepare(epic)["skipped"],
                         [{"epic": epic, "reason": "held by another run",
                           "next": f"gin batch close --abandon {epic} if that run stopped"}])

    def test_question_and_review_epics_are_pending_without_label(self):
        asked = self.epic("Asked")
        self.comment(asked, "[gin question] spec-1: Which store? | sqlite | files")
        review = self.epic("Review")
        path = ".planning/specs/2026-01-01-review-design.md"
        commit_on(self.root, "feat/review", path, spec_text(review))
        payload = self.prepare(asked, review)
        self.assertEqual(payload["draft"], [])
        self.assertEqual([(item["epic"], item["step"]) for item in payload["pending"]],
                         [(asked, "spec_questions"), (review, "spec_review")])
        self.assertEqual(payload["pending"][0]["questions"],
                         [{"key": "spec-1", "text": "Which store?", "options": ["sqlite", "files"],
                           "rejected": False}])
        self.assertEqual(payload["pending"][1]["questions"], [])
        for bead in (asked, review):
            self.assertNotIn(batch.DRAFTING, self.labels(bead))
            self.assertTrue((self.root / ".planning/worktrees" / bead).is_dir())

    def test_too_large_and_failed_twice_are_skipped_with_discuss(self):
        large = self.epic("Large", batch.TOO_LARGE)
        failing = self.epic("Failing")
        self.comment(failing, "[gin batch] spec: failed agent stopped")
        self.comment(failing, "[gin batch] spec: failed check failed: gin specs lint")
        payload = self.prepare(large, failing)
        self.assertEqual(payload["skipped"], [
            {"epic": large, "reason": "too_large", "next": f"/gin:discuss {large}"},
            {"epic": failing, "reason": "failed_twice", "next": f"/gin:discuss {failing}"}])
        self.assertEqual((payload["draft"], payload["pending"]), ([], []))
        for bead in (large, failing):
            self.assertNotIn(batch.DRAFTING, self.labels(bead))
        self.assertFalse((self.root / ".planning/worktrees").exists())

    def test_draft_entry_carries_templates_rules_routes_and_limits(self):
        epic = self.epic("Full entry", description="The epic text.")
        (self.root / ".planning/roadmap.md").write_text(
            f"# Roadmap: X\n\n### Full entry\nEpic: {epic}\nGoal: everything.\nDepends on:\n\n### Next\nEpic: t-x\n",
            encoding="utf-8")
        for text in ("Please keep the CLI small.", "[gin learn] a lesson", "[gin batch] spec: failed agent stopped",
                     "[gin question] spec-1: Which store? | sqlite | files", "[gin answer] spec-1: sqlite",
                     "[gin correction] spec: name the store"):
            self.comment(epic, text)
        payload = self.prepare(epic)
        self.assertEqual(set(payload), {"stage", "results_file", "in_session", "rules", "draft", "pending",
                                        "skipped", "failed", "warnings", "args"})
        self.assertEqual((payload["stage"], payload["results_file"], payload["in_session"], payload["warnings"]),
                         ("spec", ".agent-workflow/runtime/batch/spec.results.json", None, []))
        templates = specs.plugin_templates_dir()
        self.assertEqual(payload["rules"], {
            "drafter": (templates / "batch/spec-drafter.md").read_text(encoding="utf-8"),
            "checker": (templates / "batch/checker.md").read_text(encoding="utf-8")})
        [entry] = payload["draft"]
        self.assertEqual(set(entry), {
            "epic", "title", "text", "roadmap_entry", "comments", "answers", "corrections", "step", "topic", "branch",
            "worktree", "file", "output", "templates", "points_guide", "next_question", "max_questions",
            "technical", "check", "drafter", "checker"})
        output = f".planning/specs/{date.today().isoformat()}-full-entry-design.md"
        self.assertEqual((entry["epic"], entry["title"], entry["text"], entry["step"], entry["topic"],
                          entry["branch"], entry["file"], entry["output"]),
                         (epic, "Full entry", "The epic text.", "spec_redraft", "full-entry", "feat/full-entry",
                          None, output))
        self.assertEqual(entry["roadmap_entry"], f"### Full entry\nEpic: {epic}\nGoal: everything.\nDepends on:")
        self.assertEqual([item["text"] for item in entry["comments"]], ["Please keep the CLI small."])
        self.assertEqual(entry["answers"], [{"key": "spec-1", "question": "Which store?", "answer": "sqlite"}])
        self.assertEqual(entry["corrections"], ["name the store"])
        self.assertEqual(entry["worktree"], str((self.root / ".planning/worktrees" / epic).resolve()))
        self.assertEqual(entry["templates"], {name: specs.template_text(self.root, name)
                                              for name in ("design-spec.md", "user-story.md")})
        self.assertEqual(entry["points_guide"],
                         (SKILLS / "roadmap/references/story-points.md").read_text(encoding="utf-8"))
        self.assertEqual((entry["next_question"], entry["max_questions"], entry["technical"]), (2, 5, True))
        self.assertEqual(entry["check"], f"gin specs lint --spec {output}")
        self.assertEqual((entry["drafter"], entry["checker"]),
                         ({"model": "opus", "effort": "high"}, {"model": "haiku", "effort": "low"}))
        self.assert_input_file(payload)
        self.tracker("update", epic, "--remove-label", batch.DRAFTING)
        with mock.patch.object(batch_cli, "catalog_for", return_value=Catalog(("small", "big"), ())):
            [entry] = self.prepare(epic)["draft"]
        self.assertEqual((entry["drafter"], entry["checker"]),
                         ({"model": "big", "effort": None}, {"model": "small", "effort": None}))

    def assert_input_file(self, payload: dict) -> None:
        """The workflow args name the input file of the draft epic, which holds the rules and its draft entry."""
        stage, [entry] = payload["stage"], payload["draft"]
        path = (self.root / f".agent-workflow/runtime/batch/{entry['epic']}.{stage}.json").resolve()
        self.assertEqual(payload["args"], {
            "stage": stage, "pending": [item["epic"] for item in payload["pending"]],
            "draft": [{"epic": entry["epic"], "worktree": entry["worktree"], "input_file": str(path),
                       "drafter": entry["drafter"], "checker": entry["checker"]}]})
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"rules": payload["rules"], "input": entry})
        if NODE:  # the batch-draft script takes the args as they are
            out = run_raw(payload["args"], {f"{entry['epic']} draft": [draft(entry["epic"])]})
            self.assertEqual(["drafted"], [item["state"] for item in out["result"]["epics"]])
            self.assertIn(f"Read the JSON file {path}.", out["calls"][0]["prompt"])

    def test_args_list_pending_ids_and_no_draft_without_drafts(self):
        asked = self.epic("Asked")
        self.comment(asked, "[gin question] spec-1: Which store? | sqlite | files")
        payload = self.prepare(asked)
        self.assertEqual(payload["args"], {"stage": "spec", "draft": [], "pending": [asked]})
        self.assertFalse((self.root / f".agent-workflow/runtime/batch/{asked}.spec.json").exists())

    def test_unwritable_input_file_fails_the_epic_without_a_label(self):
        epic = self.epic("Unwritable")
        with mock.patch.object(batch_cli, "atomic_write_text", side_effect=OSError("disk full")):
            payload = self.prepare(epic)
        path = self.root / f".agent-workflow/runtime/batch/{epic}.spec.json"
        self.assertEqual(payload["failed"], [{"epic": epic, "cause": f"cannot write {path}: disk full"}])
        self.assertEqual((payload["draft"], payload["args"]["draft"]), ([], []))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_in_session_when_workflows_disabled(self):
        epic = self.epic("In session")
        self.comment(epic, "[gin question] spec-1: Which store? | sqlite | files")
        self.assertIsNone(self.prepare(epic)["in_session"])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_WORKFLOWS": "1"}):
            self.assertEqual(self.prepare(epic)["in_session"], "CLAUDE_CODE_DISABLE_WORKFLOWS is set")

    def plan_prepare(self, *ids: str) -> dict:
        code, out, err = run(self.root, "--stage", "plan", *ids, "--skills", str(SKILLS), "--json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def approve_plan(self, bead: str) -> None:
        quiet = io.StringIO()
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
                event_type="approval.recorded", workflow_id=bead,
                payload={"action": "plan_approved", "decision": {"status": "approved"}}))

    def confirmed(self, title: str, topic: str = "x", decision: str = "  Decision: flock\n", **files: str) -> str:
        """An epic with a confirmed spec on `feat/<topic>`, and the plan files given as `{path: text}`."""
        epic = self.epic(title)
        self.confirm(epic)
        commit_on(self.root, f"feat/{topic}", f".planning/specs/2026-01-01-{topic}-design.md",
                  spec_text(epic) + TQ_SECTION.format(decision=decision))
        for path, text in files.items():
            commit_on(self.root, f"feat/{topic}", path, text.format(epic=epic))
        return epic

    def test_plan_stage_refuses_unconfirmed_epic(self):
        epic = self.epic("Unconfirmed")
        payload = self.plan_prepare(epic)
        self.assertEqual(payload["skipped"], [{"epic": epic, "reason": "spec not confirmed",
                                               "next": f"/gin:batch-discuss {epic}"}])
        self.assertEqual((payload["draft"], payload["pending"], payload["failed"]), ([], [], []))
        code, out, err = run(self.root, "--stage", "plan", epic, "--skills", str(SKILLS))
        self.assertEqual((code, out, err), (0, f"{epic}: spec not confirmed; /gin:batch-discuss {epic}\n", ""))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        self.assertFalse((self.root / ".planning/worktrees").exists())

    def test_plan_draft_entry_has_schema_catalog_and_orchestrate_check(self):
        epic = self.confirmed("Plan me")
        self.comment(epic, "Please keep it small.")
        payload = self.plan_prepare(epic)
        self.assertEqual((payload["stage"], payload["results_file"], payload["failed"], payload["skipped"]),
                         ("plan", ".agent-workflow/runtime/batch/plan.results.json", [], []))
        templates = specs.plugin_templates_dir()
        self.assertEqual(payload["rules"], {
            "drafter": (templates / "batch/plan-drafter.md").read_text(encoding="utf-8"),
            "checker": (templates / "batch/checker.md").read_text(encoding="utf-8")})
        self.assertLessEqual(len(payload["rules"]["drafter"]), 4000)
        [entry] = payload["draft"]
        worktree = str((self.root / ".planning/worktrees" / epic).resolve())
        output = f".planning/plans/{date.today().isoformat()}-x.md"
        self.assertEqual((entry["epic"], entry["step"], entry["topic"], entry["branch"], entry["worktree"],
                          entry["file"], entry["spec"], entry["output"]),
                         (epic, "plan_draft", "x", "feat/x", worktree, None, SPEC_PATH, output))
        self.assertEqual(entry["templates"],
                         {"plan-schema.md": (SKILLS / "plan/plan-schema.md").read_text(encoding="utf-8")})
        self.assertEqual(entry["catalog"], {"models": ["haiku", "sonnet", "opus"],
                                            "efforts": ["low", "medium", "high", "xhigh", "max"]})
        self.assertEqual(entry["check"], f"gin orchestrate --plan {output} --workflow-id {epic} --check "
                                         f"--repository {worktree}")
        self.assertEqual([item["text"] for item in entry["comments"]], ["Please keep it small."])
        self.assertEqual((entry["next_question"], entry["max_questions"]), (1, 5))
        self.assertEqual((entry["drafter"], entry["checker"]),
                         ({"model": "opus", "effort": "high"}, {"model": "haiku", "effort": "low"}))
        self.assertIn(batch.DRAFTING, self.labels(epic))
        self.assertEqual(self.branch_of(Path(worktree)), "feat/x")
        self.assert_input_file(payload)

    def test_plan_on_branch_is_reviewed_and_open_tq_is_a_question(self):
        reviewed = self.confirmed("Reviewed", **{PLAN_PATH: plan_file("{epic}")})
        payload = self.plan_prepare(reviewed)
        [entry] = payload["pending"]
        self.assertEqual((entry["epic"], entry["step"], entry["file"], entry["branch"], entry["questions"]),
                         (reviewed, "plan_review", PLAN_PATH, "feat/x", []))
        self.assertEqual(payload["draft"], [])
        self.assertNotIn(batch.DRAFTING, self.labels(reviewed))
        open_tq = self.confirmed("Open TQ", topic="y", decision="")
        [entry] = self.plan_prepare(open_tq)["pending"]
        self.assertEqual((entry["step"], entry["questions"]), ("plan_questions", [
            {"key": "TQ-1", "text": "Which lock?", "options": [], "rejected": False}]))

    def test_orchestrate_pending_is_pending(self):
        epic = self.confirmed("Approved", **{PLAN_PATH: plan_file("{epic}")})
        self.approve_plan(epic)
        payload = self.plan_prepare(epic)
        [entry] = payload["pending"]
        self.assertEqual((entry["epic"], entry["step"], entry["file"], entry["branch"]),
                         (epic, "orchestrate_pending", PLAN_PATH, "feat/x"))
        self.assertEqual((payload["draft"], payload["skipped"], payload["failed"]), ([], [], []))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_waiting_epic_is_skipped_not_drafted(self):
        blocker = self.epic("Blocker")
        epic = self.confirmed("Waits")
        self.tracker("dep", "add", epic, blocker)
        payload = self.plan_prepare(epic)
        self.assertEqual(payload["skipped"], [{"epic": epic, "reason": f"waiting on {blocker}",
                                               "next": f"/gin:batch-plan {epic}"}])
        self.assertEqual((payload["draft"], payload["pending"], payload["failed"]), ([], [], []))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        self.assertFalse((self.root / ".planning/worktrees").exists())
        code, out, _ = run(self.root, "--stage", "plan", "--suggest", "--json")
        found = {item["epic"]: item for item in json.loads(out)["suggestions"]}
        self.assertEqual((found[epic]["step"], found[epic]["waiting_on"], found[epic]["selectable"]),
                         ("plan_waiting", [blocker], False))
        self.assertNotIn(blocker, found)
        self.tracker("close", blocker)
        self.assertEqual([item["epic"] for item in self.plan_prepare(epic)["draft"]], [epic])

    def test_epic_without_a_spec_fails(self):
        epic = self.epic("Lost spec")
        self.confirm(epic)
        self.assertEqual(self.plan_prepare(epic)["failed"], [{"epic": epic, "cause": f"no spec names {epic}"}])
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_warns_when_dependency_spec_changed_after_confirmation(self):
        blocker = self.epic("Blocker")
        epic = self.confirmed("Dependent", topic="dependent")
        self.tracker("dep", "add", epic, blocker)
        commit_on(self.root, "feat/blocker", ".planning/specs/2026-01-01-blocker-design.md", spec_text(blocker))
        self.assertEqual(self.plan_prepare(epic)["warnings"], [])
        later = "2099-01-01T00:00:00Z"
        git(self.root, "checkout", "-q", "feat/blocker")
        path = self.root / ".planning/specs/2026-01-01-blocker-design.md"
        path.write_text(spec_text(blocker) + "\nChanged.\n", encoding="utf-8")
        git(self.root, "add", str(path))
        subprocess.run(["git", "commit", "-q", "-m", "change"], cwd=self.root, check=True, capture_output=True,
                       env={**ENV, "GIT_COMMITTER_DATE": later, "GIT_AUTHOR_DATE": later})
        git(self.root, "checkout", "-q", "main")
        self.assertEqual(self.plan_prepare(epic)["warnings"],
                         [f"{epic}: the spec of {blocker} changed after {epic} was confirmed"])
        code, out, err = run(self.root, "--stage", "plan", epic, "--skills", str(SKILLS))
        self.assertEqual((code, err), (0, f"warning: {epic}: the spec of {blocker} changed after {epic} "
                                         "was confirmed\n"))

    def test_creates_the_results_directory(self):
        epic = self.epic("Results dir")
        results = self.root / ".agent-workflow/runtime/batch"
        self.assertFalse(results.exists())
        self.prepare(epic)
        self.assertTrue(results.is_dir())
        self.prepare(epic)  # a second run keeps it

    def test_results_directory_failure_is_reported(self):
        epic = self.epic("Results dir blocked")
        blocker = self.root / ".agent-workflow/runtime/batch"
        blocker.parent.mkdir(parents=True, exist_ok=True)
        blocker.write_text("not a directory", encoding="utf-8")
        code, out, err = run(self.root, "--stage", "spec", epic, "--skills", str(SKILLS), "--json")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot create", err)
        self.assertNotIn(batch.DRAFTING, self.labels(epic))

    def test_missing_skills_dir_exits_2(self):
        epic = self.epic("No skills")
        empty = self.root.parent / "skills"
        empty.mkdir()
        code, out, err = run(self.root, "--stage", "spec", epic, "--skills", str(empty), "--json")
        self.assertEqual((code, out, err),
                         (2, "", f"error: --skills {empty} has no roadmap/references/story-points.md\n"))
        code, out, err = run(self.root, "--stage", "spec", epic, "--json")
        self.assertEqual((code, out, err), (2, "", "error: drafting needs --skills DIR\n"))
        self.assertNotIn(batch.DRAFTING, self.labels(epic))
        self.assertFalse((self.root / ".planning/worktrees").exists())


if __name__ == "__main__":
    unittest.main()
