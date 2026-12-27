"""`gin reviewer`: review route and ordered reviewer routes (agent-facing, read-only)."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import git, write  # noqa: E402
from workflow_core import reviewer  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from workflow_core.catalog import DEFAULT_CATALOGS  # noqa: E402
from workflow_core.models import EffectiveConfig  # noqa: E402
from workflow_core.reviewer import ReviewerError, is_docs, review_mode, review_route, route  # noqa: E402


def config(root: Path, harness: str = "claude", **review) -> EffectiveConfig:
    return EffectiveConfig(
        {
            "schema_version": "2.9",
            "harness": harness,
            "routing": {"review": review},
        },
        root,
    )


class ReviewRouteTests(unittest.TestCase):
    def test_docs_detection(self):
        self.assertTrue(is_docs("README.md"))
        self.assertTrue(is_docs("docs/guide/setup.txt"))
        self.assertFalse(is_docs("plugins/x/src/skills/review/SKILL.md"))
        self.assertFalse(is_docs("src/app.py"))

    def test_low_with_only_docs_stays_low(self):
        catalog = DEFAULT_CATALOGS["claude"]
        self.assertEqual(("haiku", "low", None), review_route(catalog, "haiku", "low", ["README.md", "docs/a.md"]))

    def test_low_with_code_or_skill_becomes_medium(self):
        catalog = DEFAULT_CATALOGS["claude"]
        self.assertEqual(
            ("sonnet", "low", "non-docs files changed"),
            review_route(catalog, "haiku", "low", ["README.md", "src/app.py"]),
        )
        self.assertEqual(
            ("sonnet", None, "non-docs files changed"),
            review_route(catalog, "haiku", None, ["plugins/x/skills/y/SKILL.md"]),
        )

    def test_medium_and_high_never_change_and_empty_diff_keeps_the_route(self):
        catalog = DEFAULT_CATALOGS["claude"]
        self.assertEqual(("sonnet", "medium", None), review_route(catalog, "sonnet", "medium", ["src/app.py"]))
        self.assertEqual(("opus", "high", None), review_route(catalog, "opus", "high", ["README.md"]))
        self.assertEqual(("haiku", "low", None), review_route(catalog, "haiku", "low", []))


    def mode(self, model, effort, changed, *, agent="claude", team=False, ledger=False):
        return review_mode(DEFAULT_CATALOGS[agent], model, effort, changed, team=team, ledger=ledger)

    def test_mode_docs_only_is_self_check(self):
        self.assertEqual("self_check", self.mode("sonnet", "medium", ["README.md", "docs/a.md"]))

    def test_mode_weakest_model_at_low_is_self_check(self):
        self.assertEqual("self_check", self.mode("haiku", "low", ["src/app.py"]))

    def test_mode_weakest_model_at_medium_is_independent(self):
        self.assertEqual("independent", self.mode("haiku", "medium", ["src/app.py"]))

    def test_mode_middle_model_is_independent(self):
        self.assertEqual("independent", self.mode("sonnet", "low", ["src/app.py"]))

    def test_mode_empty_diff_follows_the_route(self):
        self.assertEqual("independent", self.mode("sonnet", "medium", []))
        self.assertEqual("self_check", self.mode("haiku", "low", []))

    def test_mode_one_model_catalog_is_independent(self):
        catalog = DEFAULT_CATALOGS["codex"]
        self.assertEqual("independent", review_mode(catalog, catalog.models[0], "low", ["src/app.py"], team=False, ledger=False))

    def test_mode_team_mode_is_always_independent(self):
        self.assertEqual("independent", self.mode("sonnet", "medium", ["README.md"], team=True))
        self.assertEqual("independent", self.mode("haiku", "low", ["src/app.py"], team=True))

    def test_mode_ledger_on_is_always_independent(self):
        self.assertEqual("independent", self.mode("sonnet", "medium", ["README.md"], ledger=True))
        self.assertEqual("independent", self.mode("haiku", "low", ["src/app.py"], ledger=True))


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "base")
        self.base = git(self.root, "rev-parse", "HEAD").strip()

    def change(self, path: str) -> None:
        write(self.root, path, "x\n")
        git(self.root, "add", path)
        git(self.root, "commit", "-q", "-m", path)

    def test_diff_runs_in_the_worktree_when_given(self):
        child = Path(self.tmp.name) / "child"
        child.mkdir()
        git(child, "init", "-q", "-b", "main")
        git(child, "commit", "-q", "--allow-empty", "-m", "child base")
        base = git(child, "rev-parse", "HEAD").strip()
        write(child, "src/app.py", "x\n")
        git(child, "add", ".")
        git(child, "commit", "-q", "-m", "c")
        out = route(self.root, base, model="haiku", effort="low", implementer="claude",
                    config=config(self.root), worktree=child)
        self.assertEqual("sonnet", out["model"])
        self.assertEqual("non-docs files changed", out["reason"])
        with self.assertRaisesRegex(ReviewerError, "git diff"):
            route(self.root, base, model="haiku", effort="low", implementer="claude", config=config(self.root))

    def test_a_worktree_that_is_not_a_directory_exits_2(self):
        stderr = io.StringIO()
        with mock.patch.object(reviewer, "load_effective_config", return_value=config(self.root)), \
                mock.patch("sys.stderr", stderr):
            code = reviewer.main(["--base", self.base, "--implementer", "claude", "--model", "sonnet",
                                  "--repository", str(self.root), "--worktree", str(self.root / "nope")])
        self.assertEqual(2, code)
        self.assertIn("is not a directory", stderr.getvalue())

    def test_reviewer_runs_on_the_main_harness_in_a_fresh_session(self):
        out = route(self.root, self.base, model="sonnet", effort="medium", implementer="claude", config=config(self.root, harness="claude"))
        self.assertEqual(out["model"], "sonnet")
        self.assertEqual(out["effort"], "medium")
        self.assertEqual(len(out["routes"]), 1)
        r = out["routes"][0]
        self.assertEqual(r["provider"], "claude")
        self.assertEqual(r["model"], "sonnet")
        self.assertEqual(r["effort"], "medium")
        self.assertRegex(r["actor_id"], r"^reviewer:claude:session-[0-9a-f]{8}$")

    def test_reviewer_haiku_with_changed_py_file_returns_sonnet_and_reason(self):
        self.change("src/app.py")
        out = route(self.root, self.base, model="haiku", effort="low", implementer="claude", config=config(self.root, harness="claude"))
        self.assertEqual(out["model"], "sonnet")
        self.assertEqual(out["effort"], "low")
        self.assertEqual(out["reason"], "non-docs files changed")
        self.assertEqual(out["routes"][0]["model"], "sonnet")

    def test_reviewer_haiku_with_only_md_changes_stays_haiku(self):
        self.change("docs/guide.md")
        out = route(self.root, self.base, model="haiku", effort="low", implementer="claude", config=config(self.root, harness="claude"))
        self.assertEqual(out["model"], "haiku")
        self.assertIsNone(out["reason"])
        self.assertEqual(out["routes"][0]["model"], "haiku")

    def test_route_document_carries_the_mode(self):
        self.change("README.md")
        out = route(self.root, self.base, model="sonnet", effort="medium", implementer="claude", config=config(self.root))
        self.assertEqual("self_check", out["mode"])
        for key in ("model", "effort", "reason", "warnings", "routes"):
            self.assertIn(key, out)
        team_config = EffectiveConfig(
            {"schema_version": "2.9", "harness": "claude", "routing": {"review": {}}, "team": {"host": "github"}},
            self.root,
        )
        out = route(self.root, self.base, model="sonnet", effort="medium", implementer="claude", config=team_config)
        self.assertEqual("independent", out["mode"])

    def test_raise_rule_stays_for_an_independent_review(self):
        self.change("src/app.py")
        out = route(self.root, self.base, model="haiku", effort="medium", implementer="claude", config=config(self.root))
        self.assertEqual("independent", out["mode"])
        self.assertEqual("sonnet", out["model"])
        self.assertEqual("non-docs files changed", out["reason"])

    def test_tier_flag_is_rejected_by_argparse(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch("sys.stdout", stdout), mock.patch("sys.stderr", stderr):
            code = reviewer.main([
                "--base", self.base,
                "--implementer", "claude",
                "--tier", "medium",
                "--repository", str(self.root),
            ])
        self.assertEqual(2, code)

    def test_model_or_effort_outside_the_catalog_exits_2(self):
        for model, effort in (("gpt-6-astra", None), ("sonnet", "bogus")):
            with self.subTest(model=model, effort=effort):
                stderr = io.StringIO()
                args = ["--base", self.base, "--implementer", "claude", "--model", model, "--repository", str(self.root)]
                if effort is not None:
                    args += ["--effort", effort]
                with mock.patch.object(reviewer, "load_effective_config", return_value=config(self.root, harness="claude")), \
                        mock.patch("sys.stderr", stderr):
                    code = reviewer.main(args)
                self.assertEqual(2, code)
                self.assertIn("not in the catalog", stderr.getvalue())

    def test_reviewer_of_another_implementer_is_provider_independent(self):
        # F2: the implementer's route is in its own catalog and maps by rank to the main harness.
        out = route(self.root, self.base, model="gpt-6-astra", effort="xhigh", implementer="codex",
                    config=config(self.root, harness="claude"))
        self.assertEqual(len(out["routes"]), 1)
        r = out["routes"][0]
        self.assertEqual(("claude", "sonnet", "xhigh"), (r["provider"], r["model"], r["effort"]))
        self.assertEqual(r["actor_id"], "reviewer:claude")

    def test_another_implementer_is_validated_against_its_own_catalog(self):
        # F2
        with self.assertRaisesRegex(ReviewerError, "model 'sonnet' is not in the catalog"):
            route(self.root, self.base, model="sonnet", effort=None, implementer="codex",
                  config=config(self.root, harness="claude"))

    def test_unknown_implementer_exits_2_naming_the_harness_without_traceback(self):
        stderr = io.StringIO()
        with mock.patch.object(reviewer, "load_effective_config", return_value=config(self.root, harness="claude")), \
                mock.patch("sys.stderr", stderr):
            code = reviewer.main(["--base", self.base, "--implementer", "nosuch", "--model", "g1",
                                  "--repository", str(self.root), "--json"])
        self.assertEqual(2, code)
        self.assertIn("unknown harness: nosuch", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_json_flag_prints_the_routes_document(self):
        stdout = io.StringIO()
        with mock.patch.object(reviewer, "load_effective_config", return_value=config(self.root, harness="claude")), \
                mock.patch("sys.stdout", stdout):
            code = reviewer.main([
                "--base", self.base,
                "--implementer", "claude",
                "--model", "sonnet",
                "--effort", "medium",
                "--repository", str(self.root),
                "--json",
            ])
        self.assertEqual(code, 0)
        doc = json.loads(stdout.getvalue())
        self.assertEqual(doc["model"], "sonnet")
        self.assertEqual(doc["effort"], "medium")
        self.assertEqual(len(doc["routes"]), 1)
        self.assertEqual(doc["routes"][0]["provider"], "claude")
        self.assertEqual(doc["routes"][0]["model"], "sonnet")
        self.assertEqual(doc["routes"][0]["effort"], "medium")
        self.assertRegex(doc["routes"][0]["actor_id"], r"^reviewer:claude:session-[0-9a-f]{8}$")


ACTOR = "reviewer:claude:session-1"


class ReviewLogCase(unittest.TestCase):
    """A git repository in a temporary folder with `tasks.query_result` mocked."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "base")
        self.base = git(self.root, "rev-parse", "HEAD").strip()
        self.log = self.root / ".agent-workflow/runtime/events.jsonl"
        self.settings: dict = {}
        self.shown = ([{"id": "t-1", "parent": "epic-1"}], None)
        self.cfg = mock.patch.object(reviewer, "load_effective_config", side_effect=lambda root: self.config())
        self.cfg.start()
        self.addCleanup(self.cfg.stop)
        self.query = mock.patch.object(reviewer.tasks, "query_result", side_effect=lambda *a, **k: self.shown)
        self.query.start()
        self.addCleanup(self.query.stop)

    def config(self) -> EffectiveConfig:
        data = {"schema_version": "2.9", "harness": "claude", "routing": {"review": {}}, **self.settings}
        return EffectiveConfig(data, self.root)

    def run_main(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdout", out), mock.patch("sys.stderr", err):
            code = reviewer.main([*args, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def record(self, *args: str) -> tuple[int, str, str]:
        return self.run_main("record", *args)

    def track(self, spec="changes_requested", code="changes_requested", mode="independent"):
        return self.record("--task-id", "t-1", "--mode", mode, "--spec", spec, "--code", code, "--actor", ACTOR)

    def events(self):
        return WorkflowEventStore(self.log).read_all() if self.log.exists() else []

    def ready(self, workflow: str, **payload) -> None:
        WorkflowEventStore(self.log).append(WorkflowEvent.create(
            event_type="orchestration.ready", workflow_id=workflow, actor="a", payload=payload))

    def commit(self, name: str) -> None:
        write(self.root, name, "x\n")
        git(self.root, "add", name)
        git(self.root, "commit", "-q", "-m", name)


class RecordTests(ReviewLogCase):
    def test_record_writes_the_event(self):
        self.ready("wf-epic", epic="epic-1")
        self.ready("wf-other", epic="epic-2")
        code, out, err = self.record("--task-id", "t-1", "--mode", "independent", "--spec", "approved",
                                     "--code", "changes_requested", "--actor", ACTOR)
        self.assertEqual((0, ""), (code, err))
        head = git(self.root, "rev-parse", "HEAD").strip()
        printed = json.loads(out)
        self.assertEqual("recorded", printed["status"])
        written = [e for e in self.events() if e.event_type == "review.completed"]
        self.assertEqual(1, len(written))
        event = written[0]
        self.assertEqual(printed["event_id"], event.event_id)
        self.assertEqual(("wf-epic", "t-1", ACTOR), (event.workflow_id, event.task_id, event.actor))
        self.assertEqual({"task_id": "t-1", "scope": "track", "mode": "independent", "spec": "approved",
                          "code": "changes_requested", "cycle": 1, "actor": ACTOR, "head": head},
                         dict(event.payload))
        self.assertEqual(("wf-epic", "track", 1, head), (printed["workflow_id"], printed["scope"], printed["cycle"], printed["head"]))

    def test_a_child_recorded_as_its_own_epic_keeps_its_review(self):
        self.ready("t-1", epic="t-1")
        code, out, _ = self.record("--task-id", "t-1", "--mode", "independent", "--spec", "approved",
                                   "--code", "approved", "--actor", ACTOR)
        self.assertEqual(0, code)
        self.assertEqual("t-1", json.loads(out)["workflow_id"])

    def test_the_latest_ready_event_of_the_bead_or_its_parent_wins(self):
        for order, expected in ((("t-1", "wf-epic"), "wf-epic"), (("wf-epic", "t-1"), "t-1")):
            with self.subTest(order=order):
                self.setUp()
                for wf in order:
                    self.ready(wf, epic="t-1" if wf == "t-1" else "epic-1")
                self.assertEqual(expected, json.loads(self.track()[1])["workflow_id"])

    def test_the_epic_is_the_workflow_when_no_ready_event_names_it(self):
        self.assertEqual(0, self.track()[0])
        self.assertEqual("epic-1", self.events()[0].workflow_id)

    def test_a_bead_without_a_parent_is_its_own_epic(self):
        self.shown = ([{"id": "t-1"}], None)
        self.assertEqual(0, self.track()[0])
        self.assertEqual("t-1", self.events()[0].workflow_id)

    def test_workflow_id_flag_wins(self):
        self.ready("wf-epic", epic="epic-1")
        code, *_ = self.record("--task-id", "t-1", "--mode", "independent", "--spec", "approved", "--code",
                               "approved", "--actor", ACTOR, "--workflow-id", "wf-given")
        self.assertEqual(0, code)
        self.assertEqual("wf-given", self.events()[-1].workflow_id)

    def test_cycle_number_across_three_reviews(self):
        cycles = []
        for spec, code in (("changes_requested", "approved"), ("approved", "changes_requested"), ("approved", "approved"),
                           ("changes_requested", "approved")):
            result = self.track(spec, code)
            self.assertEqual(0, result[0])
            cycles.append(json.loads(result[1])["cycle"])
        self.assertEqual([1, 2, 3, 1], cycles)

    def test_record_branch_writes_scope_branch_and_head(self):
        args = ("--branch", "--workflow-id", "wf", "--mode", "independent", "--spec", "approved",
                "--code", "approved", "--actor", ACTOR)
        self.assertEqual(0, self.record(*args)[0])
        first = git(self.root, "rev-parse", "HEAD").strip()
        self.commit("a.txt")
        self.assertEqual(0, self.record(*args)[0])
        one, two = self.events()
        self.assertEqual((None, "branch", first), (one.task_id, one.payload["scope"], one.payload["head"]))
        self.assertIsNone(one.payload["task_id"])
        self.assertEqual(git(self.root, "rev-parse", "HEAD").strip(), two.payload["head"])
        self.assertEqual(1, two.payload["cycle"])  # the first review was approved

    def test_record_branch_finds_the_workflow_from_the_branch(self):
        args = ("--branch", "--mode", "independent", "--spec", "approved", "--code", "approved", "--actor", ACTOR)
        self.ready("wf-a", epic="e", evidence="e; /w; feat/other")
        code, out, err = self.record(*args)
        self.assertEqual(2, code)
        self.assertIn("--workflow-id", err)
        self.assertEqual([e.workflow_id for e in self.events()], ["wf-a"])
        self.ready("wf-b", epic="e", evidence="e; /w; main")
        code, out, _ = self.record(*args)
        self.assertEqual(0, code)
        self.assertEqual("wf-b", json.loads(out)["workflow_id"])

    def test_record_refusals_write_nothing(self):
        ok = ("--mode", "independent", "--spec", "approved", "--code", "approved", "--actor", ACTOR)
        cases = {
            "unknown task": (["--task-id", "t-1", *ok], ([], "Error: issue t-1 not found")),
            "no record": (["--task-id", "t-1", *ok], ([], None)),
            "tracker unavailable": (["--task-id", "t-1", *ok], (None, "bd not found")),
            "bad verdict": (["--task-id", "t-1", "--mode", "independent", "--spec", "ok", "--code", "approved",
                             "--actor", ACTOR], None),
            "bad mode": (["--task-id", "t-1", "--mode", "quick", "--spec", "approved", "--code", "approved",
                          "--actor", ACTOR], None),
            "no target": (list(ok), None),
            "both targets": (["--task-id", "t-1", "--branch", *ok], None),
            "branch without workflow": (["--branch", *ok], None),
            "branch self check": (["--branch", "--workflow-id", "wf", "--mode", "self_check", "--spec", "approved",
                                   "--code", "approved", "--actor", ACTOR], None),
        }
        for name, (args, shown) in cases.items():
            with self.subTest(name):
                self.shown = shown or self.shown
                code, out, err = self.record(*args)
                self.assertEqual(2, code)
                self.assertEqual("", out)
                self.assertEqual([], self.events())
                self.assertFalse((self.root / ".agent-workflow/runtime").exists())
        self.shown = ([], "bd not found")
        self.assertIn("tracker unavailable: bd not found", self.track()[2])
        self.shown = ([], "Error: issue t-1 not found")
        self.assertIn("unknown task t-1", self.track()[2])

    def test_record_refuses_self_check_in_team_mode(self):
        self.settings = {"team": {"host": "github"}}
        code, _, err = self.track(mode="self_check")
        self.assertEqual(2, code)
        self.assertIn("self_check is not allowed in team mode", err)
        self.assertEqual([], self.events())
        self.assertEqual(0, self.track(mode="independent")[0])
        self.assertEqual(1, len(self.events()))

    def test_record_refuses_self_check_with_the_ledger(self):
        self.settings = {"project": {"review_ledger": True}}
        code, _, err = self.track(mode="self_check")
        self.assertEqual(2, code)
        self.assertIn("self_check is not allowed with the review ledger", err)
        self.assertEqual([], self.events())
        self.assertEqual(0, self.track(mode="independent")[0])

    def test_self_check_is_recorded_on_a_track(self):
        self.assertEqual(0, self.track("approved", "approved", "self_check")[0])
        self.assertEqual("self_check", self.events()[0].payload["mode"])

    def test_events_pass_the_store_validation(self):
        self.track()
        self.track("approved", "approved")
        self.assertEqual(["review.completed"] * 2, [e.event_type for e in WorkflowEventStore(self.log).read_all()])

    def test_a_worktree_that_is_not_a_directory_exits_2(self):
        code, _, err = self.track_with("--worktree", str(self.root / "nope"))
        self.assertEqual(2, code)
        self.assertIn("is not a directory", err)

    def workspace_with_lane(self) -> tuple[Path, Path]:
        """`self.root` as a workspace with child `app` and its lane worktree on branch `lane`, one commit ahead."""
        write(self.root, ".agent-workflow/config.yaml",
              "workspace:\n  repos:\n    - path: app\n      url: https://example.invalid/app.git\n      shape: backend\n")
        child = self.root / "app"
        child.mkdir()
        git(child, "init", "-q", "-b", "main")
        git(child, "commit", "-q", "--allow-empty", "-m", "child base")
        lane = self.root / ".planning/worktrees/epic-1-lane"
        git(child, "worktree", "add", "-q", "-b", "lane", str(lane))
        git(lane, "commit", "-q", "--allow-empty", "-m", "lane work")
        return child, lane

    def record_in(self, cwd: Path, *args: str) -> tuple[int, str, str]:
        """`gin reviewer record` run from `cwd`, without `--repository`."""
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(Path, "cwd", return_value=cwd), mock.patch("sys.stdout", out), \
                mock.patch("sys.stderr", err):
            code = reviewer.main(["record", *args, "--mode", "independent", "--spec", "approved",
                                  "--code", "approved", "--actor", ACTOR])
        return code, out.getvalue(), err.getvalue()

    def test_record_without_worktree_takes_the_head_of_the_checkout_it_runs_in(self):
        """#61: a workspace child's checkout records its own head, not the workspace root's."""
        child, lane = self.workspace_with_lane()
        heads = {path: git(path, "rev-parse", "HEAD").strip() for path in (self.root, child, lane)}
        self.assertEqual(3, len(set(heads.values())))
        for cwd, head in heads.items():
            with self.subTest(cwd=cwd.name):
                code, out, err = self.record_in(cwd, "--task-id", "t-1")
                self.assertEqual((0, ""), (code, err))
                self.assertEqual(head, json.loads(out)["head"])
                self.assertEqual(head, self.events()[-1].payload["head"])

    def test_record_branch_in_a_child_lane_worktree_finds_the_lane_workflow(self):
        _, lane = self.workspace_with_lane()
        self.ready("wf-lane", epic="e", evidence="e; /w; lane")
        code, out, err = self.record_in(lane, "--branch")
        self.assertEqual((0, ""), (code, err))
        printed = json.loads(out)
        self.assertEqual(("wf-lane", git(lane, "rev-parse", "HEAD").strip()), (printed["workflow_id"], printed["head"]))

    def bead_worktree(self) -> tuple[Path, str]:
        """The worktree of bead t-1 at its standard placement, one commit ahead of the main checkout."""
        tree = self.root / ".planning/worktrees/t-1"
        git(self.root, "worktree", "add", "-q", "-b", "feat/t-1", str(tree))
        write(tree, "t.txt", "x\n")
        git(tree, "add", "t.txt")
        git(tree, "commit", "-q", "-m", "t")
        return tree, git(tree, "rev-parse", "HEAD").strip()

    def test_a_bead_with_a_worktree_records_the_worktree_head(self):
        _, head = self.bead_worktree()
        code, out, err = self.track_with()
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(head, json.loads(out)["head"])
        self.assertEqual(head, self.events()[-1].payload["head"])

    def test_an_explicit_worktree_wins_over_the_bead_worktree(self):
        self.bead_worktree()
        other = self.root.parent / "other"
        git(self.root, "worktree", "add", "-q", "-b", "other", str(other))
        code, out, _ = self.track_with("--worktree", str(other))
        self.assertEqual(0, code)
        self.assertEqual(git(other, "rev-parse", "HEAD").strip(), json.loads(out)["head"])

    def test_a_plain_folder_at_the_placement_records_the_repository_head(self):
        (self.root / ".planning/worktrees/t-1").mkdir(parents=True)
        code, out, _ = self.track_with()
        self.assertEqual(0, code)
        self.assertEqual(self.base, json.loads(out)["head"])

    def test_git_off_path_exits_2(self):
        self.bead_worktree()
        with mock.patch.dict("os.environ", {"PATH": ""}):
            code, out, err = self.track_with()
        self.assertEqual((2, ""), (code, out))
        self.assertIn("git rev-parse HEAD failed", err)

    def track_with(self, *extra: str):
        return self.record("--task-id", "t-1", "--mode", "independent", "--spec", "approved", "--code", "approved",
                           "--actor", ACTOR, *extra)

    def test_an_unreadable_log_exits_2(self):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("not json\n")
        code, _, err = self.track()
        self.assertEqual(2, code)
        self.assertIn("cannot read", err)


class BranchReviewCase(ReviewLogCase):
    """`feat/x` holds one commit ahead of `main`; the checkout is on `chore/x`, which holds another."""

    def setUp(self):
        super().setUp()
        git(self.root, "checkout", "-q", "-b", "feat/x")
        self.commit("src/app.py")
        self.feature = git(self.root, "rev-parse", "HEAD").strip()
        git(self.root, "checkout", "-q", "-b", "chore/x", "main")
        self.commit("docs/note.md")

    def record_branch(self, *extra: str) -> tuple[int, str, str]:
        return self.record("--branch", "--workflow-id", "wf", "--mode", "independent", "--spec", "approved",
                           "--code", "approved", "--actor", ACTOR, *extra)

    def head_of_event(self) -> str:
        return self.events()[-1].payload["head"]


class RecordBranchTests(BranchReviewCase):
    def test_record_branch_from_another_branch_records_the_feature_tip(self):
        self.ready("wf", epic="e", evidence="e; none; feat/x")
        self.assertEqual(0, self.record_branch()[0])
        self.assertEqual(self.feature, self.head_of_event())

    def test_record_branch_finds_the_feature_branch_through_the_plan(self):
        write(self.root, ".planning/plans/p.md", "# Plan\n\n## Integration\n\n- **Branch**: feat/x\n")
        WorkflowEventStore(self.log).append(WorkflowEvent.create(
            event_type="approval.recorded", workflow_id="wf", actor="a",
            payload={"action": "plan_approved", "decision": {"status": "approved"},
                     "evidence": ".planning/plans/p.md"}))
        self.ready("wf", epic="e", evidence="e; none; none")
        self.assertEqual(0, self.record_branch()[0])
        self.assertEqual(self.feature, self.head_of_event())

    def test_record_branch_of_a_standalone_bead_on_the_base(self):
        git(self.root, "checkout", "-q", "main")
        git(self.root, "branch", "feat/b-1", self.feature)
        self.ready("wf", epic="b-1")
        self.shown = ([], None)
        self.assertEqual(0, self.record_branch()[0])
        self.assertEqual(self.feature, self.head_of_event())
        self.shown = ([{"id": "b-1.1", "labels": ["track:1"]}], None)
        self.assertEqual(0, self.record_branch()[0])
        self.assertEqual(self.base, self.head_of_event())
        self.shown = (None, "bd not found")
        before = len(self.events())
        code, _, err = self.record_branch()
        self.assertEqual(2, code)
        self.assertIn("tracker unavailable", err)
        self.assertEqual(before, len(self.events()))

    def test_record_branch_explicit_worktree_wins(self):
        self.ready("wf", epic="e", evidence="e; none; feat/x")
        self.assertEqual(0, self.record_branch("--worktree", str(self.root))[0])
        self.assertEqual(git(self.root, "rev-parse", "chore/x").strip(), self.head_of_event())

    def test_record_branch_without_the_feature_branch_writes_nothing(self):
        self.ready("wf", epic="e", evidence="e; none; feat/gone")
        code, _, err = self.record_branch()
        self.assertEqual(2, code)
        self.assertIn(f"feature branch feat/gone does not exist in {self.root}", err)
        self.assertEqual(["orchestration.ready"], [event.event_type for event in self.events()])

    def test_record_branch_in_team_mode_records_head(self):
        self.settings = {"team": {"host": "github"}}
        self.ready("wf", epic="e", evidence="e; none; feat/x")
        self.assertEqual(0, self.record_branch()[0])
        self.assertEqual(git(self.root, "rev-parse", "HEAD").strip(), self.head_of_event())


class ReviewBranchRouteTests(BranchReviewCase):
    def route_branch(self, *extra: str, model: str = "haiku", effort: str = "low") -> tuple[int, str, str]:
        return self.run_main("--base", "main", "--implementer", "claude", "--model", model, "--effort", effort,
                             "--branch", *extra)

    def test_route_branch_is_independent(self):
        git(self.root, "checkout", "-q", "-b", "feat/docs", "main")
        self.commit("docs/guide.md")
        self.ready("wf", epic="e", evidence="e; none; feat/docs")
        code, out, err = self.route_branch("--workflow-id", "wf")
        self.assertEqual((0, ""), (code, err))
        document = json.loads(out)
        self.assertEqual(("independent", "haiku", "low"), (document["mode"], document["model"], document["effort"]))

    def test_route_branch_diffs_the_feature_from_another_branch(self):
        self.ready("wf", epic="e", evidence="e; none; feat/x")
        code, out, err = self.route_branch("--workflow-id", "wf")
        self.assertEqual((0, ""), (code, err))
        document = json.loads(out)
        self.assertEqual(("independent", "sonnet", "non-docs files changed"),
                         (document["mode"], document["model"], document["reason"]))

    def test_route_branch_refusals(self):
        self.ready("wf", epic="e", evidence="e; none; feat/x")
        for extra, message in ((("--task-id", "t-1"), "--branch cannot be combined with --task-id or --worktree"),
                               (("--worktree", str(self.root)), "--branch cannot be combined with --task-id or --worktree"),
                               ((), "cannot find the workflow of this branch")):
            with self.subTest(extra=extra):
                code, out, err = self.route_branch(*extra)
                self.assertEqual((2, ""), (code, out))
                self.assertIn(message, err)
        code, _, err = self.run_main("--base", "main", "--implementer", "claude", "--model", "haiku",
                                     "--workflow-id", "wf")
        self.assertEqual(2, code)
        self.assertIn("--workflow-id applies only to --branch", err)


class CycleTests(ReviewLogCase):
    def reviewer(self, *extra: str):
        return self.run_main("--base", self.base, "--implementer", "claude", "--model", "sonnet",
                             "--effort", "medium", *extra)

    def test_reviewer_returns_the_next_cycle(self):
        code, out, _ = self.reviewer("--task-id", "t-1")
        self.assertEqual(0, code)
        self.assertEqual(1, json.loads(out)["cycle"])
        self.track()
        self.assertEqual(2, json.loads(self.reviewer("--task-id", "t-1")[1])["cycle"])

    def test_reviewer_exits_2_at_the_cap(self):
        self.settings = {"project": {"max_cycles": 2}}
        self.track()
        self.track()
        code, out, err = self.reviewer("--task-id", "t-1")
        self.assertEqual(2, code)
        self.assertEqual("", out)
        for text in ("t-1", "2 of 2", "ask the user"):
            self.assertIn(text, err)

    def test_reviewer_without_task_id_has_no_cycle_and_no_cap(self):
        self.settings = {"project": {"max_cycles": 2}}
        self.track()
        self.track()
        code, out, _ = self.reviewer()
        self.assertEqual(0, code)
        document = json.loads(out)
        self.assertNotIn("cycle", document)
        self.assertIn("mode", document)

    def test_an_approved_review_resets_the_cap(self):
        self.settings = {"project": {"max_cycles": 2}}
        self.track()
        self.track("approved", "approved")
        self.assertEqual(1, json.loads(self.reviewer("--task-id", "t-1")[1])["cycle"])

    def test_route_call_writes_nothing(self):
        self.assertFalse((self.root / ".agent-workflow/runtime").exists())
        self.assertEqual(0, self.reviewer("--task-id", "t-1")[0])
        self.assertFalse((self.root / ".agent-workflow/runtime").exists())

    def test_an_unreadable_log_exits_2(self):
        self.log.parent.mkdir(parents=True)
        self.log.write_text("not json\n")
        code, _, err = self.reviewer("--task-id", "t-1")
        self.assertEqual(2, code)
        self.assertIn("cannot read", err)


if __name__ == "__main__":
    unittest.main()
