"""`gin execute prepare`: the tracks one workflow run takes, with their routes, review modes, and worktrees. Each test
runs in a copy of a repository that `gin orchestrate` set up once per class; the tests run on the markdown backend
and again on Beads with the `bd` skip guard, and the tests of epic comments run on Beads only."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import init_beads  # noqa: E402
from test_orchestrate import PLAN_PATH, git, make_template  # noqa: E402
from test_workflow_script import NODE, dev, rev, run_raw  # noqa: E402
from workflow_core import execute, lifecycle_cli, orchestrate  # noqa: E402
from workflow_core.configuration import require_yaml  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

WORKFLOW = "demo"
SPEC_PATH = ".planning/specs/2026-11-29-demo-design.md"


def track(number: int, title: str, files: str, model: str = "sonnet", effort: str = "medium",
          depends: str = "none", gate: str = "") -> str:
    return (f"### Track {number}: {title}\n\n- **Dependencies**: {depends}\n- **Files**:\n  - Create `{files}`\n"
            f"- **Provider role**: `backend`\n- **Model:** `{model}`\n- **Effort:** `{effort}`\n"
            f"- **Why:** {title.lower()}.\n" + (f"- **Human gate**: {gate}\n" if gate else "")
            + f"- **Acceptance criteria**: {title.lower()} works.\n")


TRACKS = [
    track(1, "Reader", "src/reader.py"),
    track(2, "Guide", "docs/guide.md"),
    track(3, "Tiny", "src/tiny.py", model="haiku", effort="low"),
    track(4, "Deploy", "src/deploy.py", gate="needs the production key."),
    track(5, "After deploy", "src/after.py", depends="Track 4"),
    track(6, "After reader", "src/later.py", depends="Track 1"),
]


def plan_text(mode: str = "sequential") -> str:
    strategy = f"```yaml\nexecution_strategy:\n  mode: direct\n  workers:\n    mode: {mode}\n```\n"
    return f"# Plan: Demo\n\nSpec: `{SPEC_PATH}`\n\n{strategy}\n## Tasks\n\n" + "\n".join(TRACKS) + "\n## Integration\n"


class Base(unittest.TestCase):
    backend = "markdown"

    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        extra = ("providers.task_tracking=beads",) if cls.backend == "beads" else ()
        root = make_template(Path(cls._templates.name) / "repo", *extra)
        if cls.backend == "beads":
            init_beads(root)
        (root / PLAN_PATH).parent.mkdir(parents=True, exist_ok=True)
        (root / PLAN_PATH).write_text(plan_text(), encoding="utf-8")
        with (root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write("project:\n  worktree: never\n")
        quiet = (contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()))
        with quiet[0], quiet[1]:
            assert 0 == lifecycle_cli.main(["record", "plan-approved", "--evidence", PLAN_PATH, "--workflow-id",
                                            WORKFLOW, "--actor", "t@t", "--repository", str(root)])
            assert 0 == cli_main(["orchestrate", "--plan", PLAN_PATH, "--workflow-id", WORKFLOW, "--actor", "t@t",
                                  "--repository", str(root)])
        cls.template = root

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "repo"
        shutil.copytree(self.template, self.root, symlinks=True)
        git(self.root, "checkout", "-q", "feat/demo")
        claude = Path(directory.name) / "claude-config"
        claude.mkdir()
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CODE_DISABLE_WORKFLOWS"}
        patcher = mock.patch.dict(os.environ, {**environment, "CLAUDE_CONFIG_DIR": str(claude)}, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.claude = claude
        epic = lifecycle_cli._recorded_epic(self.all_events(), WORKFLOW)
        children = orchestrate._tracker(self.root, ["list", "--parent", epic, "--all", "--limit", "0"])
        self.epic = epic
        self.ids = {int(re.search(r"Track (\d+)", child["description"])[1]): child["id"] for child in children}

    # helpers

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["execute", "prepare", "--workflow-id", WORKFLOW, *argv, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def prepare(self, *argv: str) -> tuple[int, dict]:
        code, out, err = self.run_cli("--json", *argv)
        try:
            return code, json.loads(out)
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out}{err}") from None

    def ready(self) -> dict:
        code, payload = self.prepare()
        self.assertEqual(0, code, payload)
        self.assertEqual("ready", payload["status"], payload)
        return payload

    def all_events(self) -> list[WorkflowEvent]:
        path = self.root / ".agent-workflow/runtime/events.jsonl"
        return WorkflowEventStore(path).read_all() if path.is_file() else []

    def events(self, event_type: str) -> list[WorkflowEvent]:
        return [event for event in self.all_events() if event.event_type == event_type]

    def append(self, event_type: str, number: int, payload: dict) -> None:
        bead = self.ids[number]
        store = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl")
        store.append(WorkflowEvent.create(event_type=event_type, workflow_id=WORKFLOW, task_id=bead,
                                          payload={"task_id": bead, **payload},
                                          idempotency_key=f"{bead}:{event_type}:{len(self.all_events())}"))

    def review(self, number: int, verdict: str) -> None:
        self.append("review.completed", number, {"scope": "track", "mode": "independent", "spec": verdict,
                                                 "code": verdict, "actor": "reviewer:claude:session-0", "head": "abc1234"})

    def tracker(self, *argv: str):
        return orchestrate._tracker(self.root, list(argv))

    def close(self, *numbers: int) -> None:
        for number in numbers:
            self.tracker("close", self.ids[number], "--reason", "done")

    def status(self, number: int) -> str:
        shown = self.tracker("show", self.ids[number])
        return (shown[0] if isinstance(shown, list) else shown)["status"]

    def worktree(self, number: int) -> Path:
        path = self.root / ".planning/worktrees" / self.ids[number]
        git(self.root, "worktree", "add", "-q", "-b", f"feat/demo-t{number}", str(path), "feat/demo")
        return path

    def route(self, number: int, model: str, effort: str) -> None:
        """Give track `number` another resolved route in the assignment manifest."""
        yaml, path = require_yaml(), self.root / f".agent-workflow/runtime/assignments/{WORKFLOW}.yaml"
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for item in [*data["assignments"], data["tracks"][self.ids[number]]]:
            if item.get("task_id", self.ids[number]) == self.ids[number]:
                item["resolved"] = {**item["resolved"], "model": model, "effort": effort}
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    def config(self, text: str) -> None:
        with (self.root / ".agent-workflow/config.yaml").open("a", encoding="utf-8") as config:
            config.write(text)

    def by_number(self, payload: dict) -> dict[int, dict]:
        return {entry["number"]: entry for entry in payload["tracks"]}

    def left(self, payload: dict) -> dict[str, dict]:
        return {item["id"]: item for item in payload["left"]}


class Shared:
    """Behaviour both backends share."""

    def test_selects_ready_tracks_in_dependency_order(self):
        payload = self.ready()
        self.assertEqual({1, 2, 3}, {entry["number"] for entry in payload["tracks"]})  # independent: any order
        entry = self.by_number(payload)[1]
        self.assertEqual(PLAN_PATH, entry["plan"])
        self.assertTrue(entry["text"].startswith("### Track 1: Reader"), entry["text"])
        self.assertNotIn("### Track 2", entry["text"])
        self.assertEqual(["src/reader.py"], entry["files"])
        self.assertEqual("backend", entry["provider_role"])
        self.assertEqual([], entry["reads"])
        self.assertEqual("Reader", entry["title"])
        left = self.left(payload)
        self.assertEqual({"reason": "open_dependency", "next": f"runs after {self.ids[1]}"},
                         {key: left[self.ids[6]][key] for key in ("reason", "next")})

    def test_leaves_out_a_human_gate_and_its_dependents(self):
        left = self.left(self.ready())
        self.assertEqual("human_gate", left[self.ids[4]]["reason"])
        self.assertEqual("depends_on_human_gate", left[self.ids[5]]["reason"])
        self.assertEqual(f"/gin:execute {self.ids[4]}", left[self.ids[4]]["next"])
        self.assertEqual(f"/gin:execute {self.ids[5]}", left[self.ids[5]]["next"])
        self.assertEqual("Deploy", left[self.ids[4]]["title"])

    def extra_child(self) -> str:
        """An open child of the epic without a Plan/Track line, such as a bug logged under the epic."""
        made = self.tracker("create", "Logged bug", "-d", "Found while working.", "--parent", self.epic)
        return (made[0] if isinstance(made, list) else made)["id"]

    def test_a_child_outside_the_plan_is_left_and_the_tracks_run(self):
        extra = self.extra_child()
        code, payload = self.prepare()
        self.assertEqual((0, "ready"), (code, payload["status"]), payload)
        self.assertEqual({1, 2, 3}, {entry["number"] for entry in payload["tracks"]})
        left = self.left(payload)
        self.assertEqual(("not_in_plan", f"/gin:execute {extra}"), (left[extra]["reason"], left[extra]["next"]))
        shown = self.tracker("show", extra)
        self.assertEqual("open", (shown[0] if isinstance(shown, list) else shown)["status"])

    def test_only_a_child_outside_the_plan_is_open(self):
        extra = self.extra_child()
        self.close(*range(1, 7))
        code, payload = self.prepare()
        self.assertEqual((0, "nothing_ready"), (code, payload["status"]), payload)
        self.assertEqual("not_in_plan", self.left(payload)[extra]["reason"])

    def test_selects_an_in_progress_track_again(self):
        self.ready()
        self.close(1)
        self.assertEqual("in_progress", self.status(2))
        self.assertEqual({2, 3, 6}, set(self.by_number(self.ready())))

    def test_selected_tracks_follow_their_dependencies(self):
        self.tracker("update", self.ids[6], "--claim")
        numbers = [entry["number"] for entry in self.ready()["tracks"]]
        self.assertLess(numbers.index(1), numbers.index(6))

    def test_closed_tracks_are_skipped(self):
        self.close(1, 2)
        ids = [entry["id"] for entry in self.ready()["tracks"]]
        self.assertNotIn(self.ids[1], ids)
        self.assertNotIn(self.ids[2], ids)
        self.assertIn(self.ids[6], ids)
        self.assertNotIn(self.ids[1], self.left(self.ready()))

    def test_claims_each_open_selected_track(self):
        self.ready()
        self.assertEqual(["in_progress"] * 3, [self.status(number) for number in (1, 2, 3)])
        self.assertEqual(["open"] * 3, [self.status(number) for number in (4, 5, 6)])

    def test_refused_claim_exits_1(self):
        real = orchestrate._tracker

        def refusing(root, argv):
            if argv[:1] == ["update"] and argv[1] == self.ids[2]:
                raise orchestrate.OrchestrateError("bd update failed: already claimed by b@corp.com")
            return real(root, argv)

        with mock.patch.object(orchestrate, "_tracker", refusing):
            code, out, err = self.run_cli("--json")
        self.assertEqual(1, code)
        self.assertEqual("", out)
        self.assertIn(f"cannot claim {self.ids[2]}", err)
        self.assertEqual("in_progress", self.status(1))
        self.assertFalse((self.root / f".agent-workflow/runtime/execute/{WORKFLOW}.run.json").exists())

    def test_route_comes_from_the_manifest_and_is_recorded(self):
        tracks = self.by_number(self.ready())
        self.assertEqual({"model": "sonnet", "effort": "medium", "actor": f"developer:claude:{self.ids[1]}"},
                         tracks[1]["developer"])
        self.assertEqual({"haiku", "low"}, {tracks[3]["developer"]["model"], tracks[3]["developer"]["effort"]})
        dispatched = {event.task_id: event.payload["model"] for event in self.events("route.dispatched")}
        self.assertEqual({self.ids[1]: "sonnet", self.ids[2]: "sonnet", self.ids[3]: "haiku"}, dispatched)

    def test_review_mode_docs_only(self):
        review = self.by_number(self.ready())[2]["review"]
        self.assertEqual(("self_check", "docs_only"), (review["mode"], review["reason"]))
        self.assertRegex(review["actor"], r"^reviewer:claude:session-[0-9a-f]{8}$")

    def test_review_mode_weakest_model_at_low(self):
        review = self.by_number(self.ready())[3]["review"]
        self.assertEqual(("self_check", "route"), (review["mode"], review["reason"]))

    def test_review_mode_independent_for_code(self):
        review = self.by_number(self.ready())[1]["review"]
        self.assertEqual(("independent", None), (review["mode"], review["reason"]))
        self.assertEqual(("sonnet", "medium"), (review["model"], review["effort"]))

    def test_review_mode_follows_project_review(self):
        self.config("  review: self_check\n")
        review = self.by_number(self.ready())[1]["review"]
        self.assertEqual(("self_check", "project"), (review["mode"], review["reason"]))

    def test_reviewer_route_is_raised_for_a_weak_route_with_code(self):
        review = self.by_number(self.ready())[3]["review"]
        self.assertEqual(("sonnet", "low"), (review["model"], review["effort"]))

    def test_independent_track_gets_the_raised_reviewer_route(self):
        self.route(1, "haiku", "medium")
        tracks = self.by_number(self.ready())
        self.assertEqual({"model": "haiku", "effort": "medium"},
                         {key: tracks[1]["developer"][key] for key in ("model", "effort")})
        review = tracks[1]["review"]
        self.assertEqual(("independent", None, "sonnet", "medium"),
                         (review["mode"], review["reason"], review["model"], review["effort"]))

    def test_self_check_track_carries_the_raised_reviewer_route(self):
        review = self.by_number(self.ready())[2]["review"]
        self.assertEqual(("sonnet", "medium"), (review["model"], review["effort"]))

    def test_cycle_and_max_cycles(self):
        self.review(1, "changes_requested")
        tracks = self.by_number(self.ready())
        self.assertEqual((2, 2), (tracks[1]["review"]["cycle"], tracks[1]["max_cycles"]))
        self.assertEqual(1, tracks[2]["review"]["cycle"])

    def test_an_approved_review_starts_the_cycles_again(self):
        self.review(1, "changes_requested")
        self.review(1, "approved")
        self.assertEqual(1, self.by_number(self.ready())[1]["review"]["cycle"])

    def test_track_at_the_cycle_cap_is_left(self):
        self.review(1, "changes_requested")
        self.review(1, "changes_requested")
        payload = self.ready()
        self.assertNotIn(1, self.by_number(payload))
        self.assertEqual({"reason": "review_cap", "next": f"/gin:execute {self.ids[1]}"},
                         {key: self.left(payload)[self.ids[1]][key] for key in ("reason", "next")})

    def test_parallel_plan_with_track_worktrees(self):
        (self.root / PLAN_PATH).write_text(plan_text("parallel"), encoding="utf-8")
        paths = {number: self.worktree(number) for number in (1, 2, 3)}
        payload = self.ready()
        self.assertTrue(payload["parallel"])
        for number, entry in self.by_number(payload).items():
            self.assertEqual((str(paths[number]), f"feat/demo-t{number}"), (entry["worktree"], entry["branch"]))

    def test_parallel_plan_without_worktrees_is_sequential(self):
        (self.root / PLAN_PATH).write_text(plan_text("parallel"), encoding="utf-8")
        self.worktree(1)
        self.assertFalse(self.ready()["parallel"])

    def test_sequential_plan(self):
        for number in (1, 2, 3):
            self.worktree(number)
        self.assertFalse(self.ready()["parallel"])

    def test_track_without_worktree_uses_the_feature_checkout(self):
        entry = self.by_number(self.ready())[1]
        self.assertEqual((str(self.root), "feat/demo"), (entry["worktree"], entry["branch"]))

    def test_default_branch_without_worktree_exits_1(self):
        git(self.root, "checkout", "-q", "main")
        code, out, err = self.run_cli("--json")
        self.assertEqual(1, code)
        self.assertRegex(err, r"no branch for \S+: check out feat/<topic> first")
        self.assertEqual(["open"] * 3, [self.status(number) for number in (1, 2, 3)])

    def test_validation_commands_follow_run_at(self):
        self.config("verify:\n  checks:\n    test: python3 -m pytest\n    lint: ruff check .\n")
        entry = self.by_number(self.ready())[1]
        self.assertEqual(([], "push"), (entry["validation"], entry["run_at"]))
        self.config("  run_at: track\n")
        entry = self.by_number(self.ready())[1]
        self.assertEqual(("track", ["python3 -m pytest", "ruff check ."]), (entry["run_at"], entry["validation"]))

    def test_open_dependency_names_only_open_blockers(self):
        outside = self.tracker("create", "Outside", "--type", "task")
        outside = (outside[0] if isinstance(outside, list) else outside)["id"]
        self.tracker("close", outside, "--reason", "done")
        self.tracker("dep", "add", self.ids[6], outside)
        item = self.left(self.ready())[self.ids[6]]
        self.assertEqual(("open_dependency", f"runs after {self.ids[1]}"), (item["reason"], item["next"]))

    def test_open_dependency_without_an_open_blocker_names_gin_execute(self):
        self.close(1)
        self.tracker("update", self.ids[6], "--status", "deferred")
        item = self.left(self.ready())[self.ids[6]]
        self.assertEqual(("open_dependency", f"/gin:execute {self.ids[6]}"), (item["reason"], item["next"]))

    def test_standalone_bead_runs_in_the_session(self):
        bead = self.tracker("create", "Solo fix", "--type", "task")
        bead = (bead[0] if isinstance(bead, list) else bead)["id"]
        self.assertEqual(0, self.quiet_record(bead))
        shown = self.tracker("show", bead)
        status = (shown[0] if isinstance(shown, list) else shown)["status"]  # the gate starts the bead on Beads
        before = len(self.all_events())
        code, out, err = self.run_cli("--json", "--workflow-id", "solo")
        payload = json.loads(out)
        self.assertEqual((0, "in_session", "a standalone bead runs in the session", [], []),
                         (code, payload["status"], payload["reason"], payload["tracks"], payload["left"]))
        shown = self.tracker("show", bead)
        self.assertEqual(status, (shown[0] if isinstance(shown, list) else shown)["status"])
        self.assertEqual(before, len(self.all_events()))
        self.assertFalse((self.root / payload["run_file"]).exists())

    def quiet_record(self, bead: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return lifecycle_cli.main(["record", "orchestration-ready", "--workflow-id", "solo", "--epic", bead,
                                       "--evidence", bead, "--actor", "t@t", "--repository", str(self.root)])

    def test_held_track_is_left_for_the_in_session_loop(self):
        for number, state in ((1, "failed"), (2, "blocked"), (3, "changes_requested")):
            self.append("execute.held", number, {"state": state, "cause": "cause"})
        payload = self.prepare()[1]
        self.assertEqual("nothing_ready", payload["status"])
        left = self.left(payload)
        self.assertEqual(["failed", "blocked", "changes_requested"],
                         [left[self.ids[number]]["reason"] for number in (1, 2, 3)])
        self.assertEqual(f"/gin:execute {self.ids[1]}", left[self.ids[1]]["next"])

    def test_nothing_ready_each_reason_exits_0(self):
        self.append("execute.held", 1, {"state": "failed", "cause": "x"})
        self.close(2, 3, 4, 5)
        code, payload = self.prepare()
        self.assertEqual((0, "nothing_ready", "open tracks wait on dependencies", []),
                         (code, payload["status"], payload["reason"], payload["tracks"]))
        self.close(1, 6)
        self.tracker("reopen", self.ids[4])
        code, payload = self.prepare()
        self.assertEqual((0, "only tracks that need a person are left"), (code, payload["reason"]))
        self.close(4)
        code, payload = self.prepare()
        self.assertEqual((0, f"every track of epic {self.epic} is closed", []), (code, payload["reason"], payload["left"]))
        self.assertFalse((self.root / payload["run_file"]).exists())

    def test_in_session_on_another_harness(self):
        path = self.root / ".agent-workflow/config.yaml"
        path.write_text(path.read_text(encoding="utf-8").replace("harness: claude", "harness: codex"), encoding="utf-8")
        code, payload = self.prepare()
        self.assertEqual((0, "in_session", "the main harness is codex, not claude"),
                         (code, payload["status"], payload["reason"]))

    def test_in_session_with_the_review_ledger(self):
        self.config("  review_ledger: true\n")
        self.assertEqual("project.review_ledger is true", self.prepare()[1]["reason"])

    def test_in_session_with_the_environment_variable(self):
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_WORKFLOWS": "0"}):
            self.assertEqual("ready", self.prepare()[1]["status"])
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_WORKFLOWS": "1"}):
            self.assertEqual(("in_session", "CLAUDE_CODE_DISABLE_WORKFLOWS is set"),
                             tuple(self.prepare()[1][key] for key in ("status", "reason")))

    def test_in_session_with_disable_workflows_in_settings(self):
        for path in (self.claude / "settings.json", self.root / ".claude/settings.json",
                     self.root / ".claude/settings.local.json"):
            path.write_text(json.dumps({"disableWorkflows": True}), encoding="utf-8")
            payload = self.prepare()[1]
            self.assertEqual(("in_session", f"disableWorkflows is true in {path}"),
                             (payload["status"], payload["reason"]))
            path.write_text(json.dumps({"disableWorkflows": False}), encoding="utf-8")

    def test_in_session_claims_nothing(self):
        before = len(self.all_events())
        with mock.patch.dict(os.environ, {"CLAUDE_CODE_DISABLE_WORKFLOWS": "1"}):
            code, payload = self.prepare()
        self.assertEqual((0, [], []), (code, payload["tracks"], payload["left"]))
        self.assertEqual(["open"] * 3, [self.status(number) for number in (1, 2, 3)])
        self.assertEqual(before, len(self.all_events()))
        self.assertFalse((self.root / payload["run_file"]).exists())

    def test_run_file_holds_the_printed_json(self):
        stale = self.root / f".agent-workflow/runtime/execute/{WORKFLOW}.results.json"
        stale.parent.mkdir(parents=True)
        stale.write_text("{}", encoding="utf-8")
        payload = self.ready()
        self.assertEqual(payload, json.loads((self.root / payload["run_file"]).read_text(encoding="utf-8")))
        self.assertEqual(f".agent-workflow/runtime/execute/{WORKFLOW}.run.json", payload["run_file"])
        self.assertEqual(f".agent-workflow/runtime/execute/{WORKFLOW}.results.json", payload["results_file"])
        self.assertFalse(stale.exists())

    def test_args_hold_each_track_with_its_text_in_a_file(self):
        payload = self.ready()
        tracks = []
        for entry in payload["tracks"]:
            path = (self.root / f".agent-workflow/runtime/execute/{entry['id']}.md").resolve()
            self.assertEqual(entry["text"], path.read_text(encoding="utf-8"))
            tracks.append({**{key: value for key, value in entry.items() if key != "text"}, "text_file": str(path)})
        self.assertEqual({"workflow_id": WORKFLOW, "epic": self.epic, "parallel": payload["parallel"],
                          "tracks": tracks}, payload["args"])
        if NODE:  # the run-tracks script takes the args as they are
            responses = {}
            for entry in tracks:
                responses[f"{entry['id']} develop"] = [dev(entry["id"])]
                responses[f"{entry['id']} review {entry['review']['cycle']}"] = [rev(entry["id"])]
            out = run_raw(payload["args"], responses)
            self.assertEqual(["approved"] * len(tracks), [item["state"] for item in out["result"]["tracks"]])
            self.assertIn(f"Track text: read the file {tracks[0]['text_file']}.", out["calls"][0]["prompt"])

    def test_first_prepare_records_the_start_of_each_track(self):
        payload = self.ready()
        head = git(self.root, "rev-parse", "HEAD")
        started = self.events("execute.started")
        self.assertEqual(sorted(entry["id"] for entry in payload["tracks"]), sorted(e.task_id for e in started))
        for event in started:
            self.assertEqual({"task_id": event.task_id, "base": head}, event.payload)
        self.assertEqual([None] * len(payload["tracks"]), [entry["review"]["base"] for entry in payload["tracks"]])

    def test_later_prepare_reviews_from_the_first_base(self):
        self.ready()
        first = git(self.root, "rev-parse", "HEAD")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "work")
        payload = self.ready()
        self.assertEqual({first}, {entry["review"]["base"] for entry in payload["tracks"]})
        started = [event.task_id for event in self.events("execute.started")]
        self.assertEqual(len(set(started)), len(started))

    def test_started_event_of_another_workflow_is_ignored(self):
        bead = self.ids[1]
        store = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl")
        store.append(WorkflowEvent.create(event_type="execute.started", workflow_id="other", task_id=bead,
                                          payload={"task_id": bead, "base": "abc1234"},
                                          idempotency_key=f"{bead}:execute.started:other"))
        self.assertIsNone(self.by_number(self.ready())[1]["review"]["base"])

    def test_unreadable_head_exits_1_and_writes_nothing(self):
        real = orchestrate._git

        def fail(cwd, *argv):
            if argv == ("rev-parse", "HEAD"):
                return mock.Mock(returncode=128, stdout="", stderr="fatal: bad HEAD")
            return real(cwd, *argv)

        with mock.patch.object(orchestrate, "_git", fail):
            code, _, err = self.run_cli("--json")
        self.assertEqual(1, code)
        self.assertIn("cannot read HEAD", err)
        self.assertEqual([], self.events("execute.started") + self.events("route.dispatched"))
        children = orchestrate._tracker(self.root, ["list", "--parent", self.epic, "--all", "--limit", "0"])
        self.assertNotIn("in_progress", [child["status"] for child in children])

    def test_json_keys_and_types(self):
        payload = self.ready()
        self.assertEqual(["status", "reason", "workflow_id", "epic", "parallel", "team", "run_file", "results_file",
                          "tracks", "left", "args"], list(payload))
        self.assertEqual((None, WORKFLOW, self.epic, False, None), (payload["reason"], payload["workflow_id"],
                                                                   payload["epic"], payload["parallel"], payload["team"]))
        for entry in payload["tracks"]:
            self.assertEqual(["id", "number", "title", "plan", "text", "files", "reads", "provider_role", "worktree",
                              "branch", "developer", "review", "max_cycles", "validation", "run_at", "answers"],
                             list(entry))
            self.assertEqual(["model", "effort", "actor"], list(entry["developer"]))
            self.assertEqual(["mode", "reason", "model", "effort", "actor", "cycle", "base"],
                             list(entry["review"]))
            self.assertIsInstance(entry["number"], int)
            self.assertIsInstance(entry["max_cycles"], int)
            self.assertEqual([], entry["answers"])
        for item in payload["left"]:
            self.assertEqual(["id", "title", "reason", "next"], list(item))

    def test_text_output_has_one_line_per_track(self):
        code, out, _ = self.run_cli()
        self.assertEqual(0, code)
        lines = out.strip().splitlines()
        self.assertEqual(6, len(lines))
        self.assertIn(f"{self.ids[1]}: selected, Track 1, review independent, {self.root}", lines)
        self.assertIn(f"{self.ids[4]}: left, human_gate; next: /gin:execute {self.ids[4]}", lines)

    def test_no_epic_exits_1(self):
        code, out, err = self.run_cli("--json", "--workflow-id", "other")
        self.assertEqual(1, code)
        self.assertIn("no epic recorded for other", err)

    def test_route_missing_from_the_manifest_exits_2(self):
        (self.root / f".agent-workflow/runtime/assignments/{WORKFLOW}.yaml").unlink()
        code, out, err = self.run_cli("--json")
        self.assertEqual(2, code)
        self.assertIn("manifest not found", err)
        self.assertEqual(["open"] * 3, [self.status(number) for number in (1, 2, 3)])

    def test_usage_errors_exit_2(self):
        self.assertEqual(2, self.run_cli("--workflow-id", "../x")[0])
        self.assertEqual(2, self.run_cli("--lane", "be")[0])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, cli_main(["execute", "prepare", "--repository", str(self.root)]))

    def test_state_and_orchestrate_json_unchanged(self):
        def state() -> dict:
            payload, _ = lifecycle_cli.state_payload(self.root, WORKFLOW, bind=False, warnings=False)
            return {key: payload[key] for key in ("stage", "decision", "gates", "epic", "evidence")}

        def check() -> dict:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                cli_main(["orchestrate", "--plan", PLAN_PATH, "--workflow-id", WORKFLOW, "--check", "--format", "json",
                          "--repository", str(self.root)])
            return json.loads(out.getvalue())

        before_state, before_check = state(), check()
        self.ready()
        self.assertEqual((before_state, before_check), (state(), check()))
        self.assertEqual(["branch", "dependencies_added", "diagnostics", "epic", "gate", "goal", "manifest", "next",
                          "status", "tracks", "warnings", "workflow_id", "worktrees"], list(before_check))


class MarkdownTests(Shared, Base):
    backend = "markdown"

    def test_markdown_backend_has_no_answers(self):
        self.assertEqual([[], [], []], [entry["answers"] for entry in self.ready()["tracks"]])


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class BeadsTests(Shared, Base):
    backend = "beads"

    def comment(self, text: str) -> None:
        self.tracker("comments", "add", self.epic, text)

    def test_open_question_leaves_the_track(self):
        self.comment(f"[gin question] {self.ids[1]}: which format?")
        payload = self.ready()
        self.assertNotIn(1, self.by_number(payload))
        item = self.left(payload)[self.ids[1]]
        self.assertEqual("question", item["reason"])
        self.assertEqual(f'answer with gin task comment {self.epic} "[gin answer] {self.ids[1]}: ..."', item["next"])

    def test_answer_returns_the_track_with_the_answer(self):
        self.comment(f"[gin question] {self.ids[1]}: which format?")
        self.comment(f"[gin answer] {self.ids[1]}: JSON lines")
        self.comment(f"[gin answer] {self.ids[2]}: not this track")
        tracks = self.by_number(self.ready())
        self.assertEqual([{"question": "which format?", "answer": "JSON lines"}], tracks[1]["answers"])


if __name__ == "__main__":
    unittest.main()
