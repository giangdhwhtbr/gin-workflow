"""gin ship batch list and the feature branch of a workflow (gin-workflow-98du)."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
from unittest import mock

from workflow_core import feature_branch, ship, ship_batch, tasks
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEventStore
from tests.workflow_core.test_ship_cli import EPIC, PLAN, ShipMergeCase, git


class TestBatchList(ShipMergeCase):
    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(["ship", "batch", "list", "--repository", str(self.root), *argv])
        return code, out.getvalue(), err.getvalue()

    def solo(self, name: str = "solo", timestamp: str | None = None) -> None:
        self.task("create", "--id", name, "--title", f"Fix {name}")
        self.task("close", name, "--reason", "done")
        self.event("orchestration.ready", {"epic": name, "evidence": name}, name, timestamp=timestamp)

    def test_lists_an_epic_with_closed_tracks_and_an_open_epic(self):
        code, out, _ = self.run_cli()
        self.assertEqual(0, code)
        self.assertEqual(f"wf ep feat/login {self.root} main: Login\n", out)

    def test_lists_a_closed_standalone_bead_without_shipped(self):
        self.solo()
        code, out, _ = self.run_cli()
        self.assertIn("solo solo feat/solo none main: Fix solo", out)
        self.event("delivery.shipped", {"evidence": "abc"}, "solo")
        code, out, _ = self.run_cli()
        self.assertNotIn("solo solo", out)

    def test_leaves_out_an_open_track_and_a_closed_epic(self):
        self.task("create", "--id", "e2", "--title", "Open", "--type", "epic")
        self.task("create", "--parent", "e2", "--title", "T")
        self.event("orchestration.ready", {"epic": "e2", "evidence": "e2.1; none; feat/e2"}, "w2")
        self.task("create", "--id", "e3", "--title", "Done", "--type", "epic")
        self.task("create", "--parent", "e3", "--title", "T")
        self.task("close", "e3.1", "--reason", "done")
        self.task("close", "e3", "--reason", "shipped")
        self.event("orchestration.ready", {"epic": "e3", "evidence": "e3.1; none; feat/e3"}, "w3")
        code, out, _ = self.run_cli()
        self.assertEqual(["wf"], [line.split()[0] for line in out.splitlines()])

    def test_checkout_none_and_oldest_first(self):
        self.solo("early", timestamp="2020-01-01T00:00:00+00:00")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, "wf",
                   timestamp="2030-01-01T00:00:00+00:00")
        code, out, _ = self.run_cli()
        lines = out.splitlines()
        self.assertEqual(["early", "wf"], [line.split()[0] for line in lines])
        self.assertIn("feat/early none main", lines[0])

    def test_json_shape(self):
        self.solo()
        code, out, _ = self.run_cli("--format", "json")
        payload = json.loads(out)
        self.assertEqual(("ok", "batch list"), (payload["status"], payload["subcommand"]))
        by_id = {item["workflow_id"]: item for item in payload["workflows"]}
        self.assertEqual({"workflow_id", "epic", "title", "branch", "checkout", "base"}, set(by_id["solo"]))
        self.assertIsNone(by_id["solo"]["checkout"])
        self.assertEqual(str(self.root), by_id["wf"]["checkout"])

    def test_one_tracker_query(self):
        self.solo("a")
        self.solo("b")
        real = tasks.query_result
        with mock.patch.object(tasks, "query_result", side_effect=real) as spy:
            self.assertEqual(3, len(ship_batch.finished(self.root)))
        self.assertEqual(1, spy.call_count)

    def test_unavailable_tracker_exits_2(self):
        with mock.patch.object(tasks, "query_result", return_value=(None, "bd not found")):
            code, _, err = self.run_cli()
        self.assertEqual(2, code)
        self.assertIn("next: fix the tracker", err)

    def test_of_workflow_ignores_the_current_branch(self):
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertEqual("feat/solo", feature_branch.of_workflow(self.root, events, "none", standalone_bead="solo"))
        self.assertEqual("feat/login", feature_branch.of_workflow(self.root, events, "wf", standalone_bead="solo"))
        self.write(PLAN, "# Plan\n\n## Integration\n\n- **Branch**: feat/planned\n")
        self.commit("docs: plan")
        planned = [e for e in events if e.event_type != "orchestration.ready"]
        self.assertEqual("feat/planned", feature_branch.of_workflow(self.root, planned, "wf", standalone_bead="solo"))

    def test_ship_help_lists_batch(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            ship._parser().parse_args(["--help"])
        self.assertIn("batch", out.getvalue())
        self.assertIn("list, check, or merge several finished workflows", out.getvalue())


TRIAL = ship_batch.TRIAL_PREFIX


class TestBatch(ShipMergeCase):
    """`wf` (`ep`, `feat/login`) and `wf2` (`ep2`, `feat/signup`), each in a linked worktree; the main checkout is on
    `main`, one commit ahead of both branches, so each merge writes a merge commit."""

    def setUp(self):
        super().setUp()
        self.write("src/login.py", "# login\n")
        self.commit("feat: login")
        self.login = self.linked()
        self.signup = self.second("wf2", "ep2", "feat/signup", "src/signup.py")
        self.write("docs/main.md", "main\n")
        self.commit("docs: main")

    # helpers

    def second(self, workflow: str, epic: str, branch: str, relative: str) -> Path:
        """An epic workflow with one closed track whose branch, from `main`, is in a linked worktree."""
        self.task("create", "--id", epic, "--title", epic.upper(), "--type", "epic")
        self.task("create", "--parent", epic, "--title", "Track")
        self.task("close", f"{epic}.1", "--reason", "done")
        self.event("orchestration.ready", {"epic": epic, "evidence": f"{epic}.1; none; {branch}"}, workflow)
        path = self.tmp / workflow
        git(self.root, "worktree", "add", "-q", "-b", branch, str(path), "main")
        self.write(relative, f"# {workflow}\n", path)
        self.commit(f"feat: {workflow}", path)
        return path

    def solo(self) -> Path:
        """The standalone bead `solo`, closed, on `feat/solo` in a linked worktree."""
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        path = self.tmp / "solo"
        git(self.root, "worktree", "add", "-q", "-b", "feat/solo", str(path), "main")
        self.write("src/typo.py", "# fixed\n", path)
        self.commit("fix: the typo", path)
        return path

    def checkouts(self) -> list[Path]:
        return [self.root, self.login, self.signup]

    def configure(self, text: str) -> None:
        """The same config commit in every checkout, so each item and the trial read it."""
        for root in self.checkouts():
            self.write(".agent-workflow/config.yaml", f"schema_version: '2.11'\n{text}", root)
            self.commit("chore: config", root)

    def batch(self, action: str, *ids: str, extra: tuple[str, ...] = ()) -> tuple[int, str, str]:
        argv = ["ship", "batch", action, "--repository", str(self.root), *extra]
        for workflow in ids:
            argv += ["--workflow-id", workflow]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv)
        return code, out.getvalue(), err.getvalue()

    def batch_json(self, action: str, *ids: str, extra: tuple[str, ...] = ()) -> tuple[int, dict]:
        code, out, err = self.batch(action, *ids, extra=("--format", "json", *extra))
        return code, json.loads(out)

    def assert_no_trial(self) -> None:
        self.assertNotIn(TRIAL, git(self.root, "worktree", "list"))
        holder = self.root / ".planning/worktrees"
        self.assertEqual([], list(holder.glob(f"{TRIAL}*")) if holder.is_dir() else [])

    def subjects(self) -> list[str]:
        return git(self.root, "log", "--first-parent", "--format=%s", "main").splitlines()

    # tests

    def test_merges_two_epics_in_order(self):
        code, out, err = self.batch("merge", "wf", "wf2")
        self.assertEqual(0, code, out + err)
        self.assertEqual(["Merge branch 'feat/signup'", "Merge branch 'feat/login'", "docs: main"], self.subjects()[:3])
        self.assertEqual(("closed", "closed"), (self.bead(EPIC)["status"], self.bead("ep2")["status"]))
        first, second = git(self.root, "rev-parse", "main~1", "main").splitlines()
        self.assertEqual([f"wf: merged {first}", f"wf2: merged {second}"], out.splitlines()[-2:])
        for name in ("ok items:", "ok base: main", "ok checks: checked wf, wf2", "ok trial: merged feat/login, "
                     "feat/signup into main; tree ", "ok trial checks: the verify commands passed on the trial tree",
                     "item wf: feat/login in", "  ok merge: merged feat/login into main"):
            self.assertIn(name, out)
        self.assert_no_trial()

    def test_evidence_is_covered_by_the_trial(self):
        count = self.tmp / "count.txt"
        self.configure(f"verify:\n  run_at: push\n  checks:\n    test: 'echo run >> {count}'\n")
        code, payload = self.batch_json("merge", "wf", "wf2")
        self.assertEqual(0, code, payload)
        self.assertEqual("run\n", count.read_text())
        for item in payload["items"]:
            evidence = next(step for step in item["steps"] if step["name"] == "evidence")
            self.assertTrue(evidence["detail"].startswith("covered by the batch trial"), evidence)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        self.assertEqual([], [event for event in events if event.event_type == "verification.passed"])

    def test_standalone_item_records_shipped_with_the_actor(self):
        self.solo()
        code, payload = self.batch_json("merge", "solo", "wf", extra=("--actor", "lead@corp.com"))
        self.assertEqual(0, code, payload)
        solo = payload["items"][0]
        self.assertEqual(("solo", "merged"), (solo["workflow_id"], solo["status"]))
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        shipped = [event for event in events if (event.workflow_id, event.event_type) == ("solo", "delivery.shipped")]
        self.assertEqual(1, len(shipped))
        self.assertEqual("lead@corp.com", shipped[0].actor)
        self.assertIn(solo["merge_commit"], str(dict(shipped[0].payload)))

    def test_conflict_between_branches_stops_at_trial(self):
        self.write("src/app.py", "print('login')\n", self.login)
        self.commit("feat: login app", self.login)
        self.write("src/app.py", "print('signup')\n", self.signup)
        self.commit("feat: signup app", self.signup)
        main = git(self.root, "rev-parse", "main")
        code, out, err = self.batch("merge", "wf", "wf2")
        self.assertEqual(1, code, out + err)
        self.assertIn("failed trial: feat/signup does not merge", out)
        self.assertIn("cause: wf2: merging feat/signup conflicts in src/app.py; merged before it: wf", out)
        self.assertIn("next: make feat/signup merge with feat/login on its feature branch, or ship wf2 alone; then run "
                      "the same gin ship batch command again", out)
        self.assertEqual(["wf: not merged", "wf2: not merged"], out.splitlines()[-2:])
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assert_no_trial()

    def test_failure_only_on_the_union_stops_at_trial_checks(self):
        self.configure("verify:\n  checks:\n    test: 'test ! -f src/login.py -o ! -f src/signup.py'\n")
        main = git(self.root, "rev-parse", "main")
        code, out, err = self.batch("merge", "wf", "wf2")
        self.assertEqual(1, code, out + err)
        self.assertIn("failed trial checks: the verify commands failed", out)
        self.assertIn("cause: the verify commands exited 1 on the trial tree ", out)
        self.assertNotIn("item wf: feat/login in", out.split("failed trial checks")[1])
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assert_no_trial()

    def test_failed_item_check_stops_at_checks(self):
        # ep2.1 was only self-checked, and feat/signup has no branch review: `gin ship check` of wf2 fails.
        self.event("review.completed", {"task_id": "ep2.1", "scope": "track", "mode": "self_check",
                                        "spec": "approved", "code": "approved", "cycle": 1, "actor": "w1",
                                        "head": "0" * 40}, "wf2", task_id="ep2.1")
        main = git(self.root, "rev-parse", "main")
        code, out, err = self.batch("merge", "wf", "wf2")
        self.assertEqual(1, code, out + err)
        self.assertIn("  failed branch review: needed: ep2.1 self-checked", out)
        self.assertIn("failed checks: wf2 failed", out)
        self.assertIn("\ncause: wf2: branch review: no branch review at", out)
        self.assertIn("gin reviewer record --branch", self.line(out, "next: "))
        self.assertIn("wf2: failed\n  cause: no branch review at", out)
        self.assertNotIn("trial", out)
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_two_bases_exit_2(self):
        git(self.root, "branch", "develop", "main")
        plan = ".planning/plans/2026-12-01-signup.md"
        self.write(plan, "# Plan: Signup\n\n## Integration\n\n- **Base**: develop\n", self.signup)
        self.commit("docs: plan", self.signup)
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": plan}, "wf2")
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(2, code, out + err)
        self.assertIn("error: the items have different bases: wf main, wf2 develop", err)
        self.assert_no_trial()

    def test_missing_checkout_exits_2(self):
        git(self.root, "worktree", "remove", str(self.signup))
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(2, code, out + err)
        self.assertIn("error: feat/signup of wf2 is checked out nowhere", err)
        self.assertIn("next: git worktree add .planning/worktrees/wf2 feat/signup", err)

    def test_missing_branch_exits_2(self):
        git(self.root, "worktree", "remove", str(self.signup))
        git(self.root, "branch", "-D", "feat/signup")
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(2, code, out + err)
        self.assertIn("error: feat/signup does not exist", err)
        self.assertIn("next: gin ship close --workflow-id wf2 --evidence <merge commit> when it was merged", err)

    def test_unfinished_item_exits_2(self):
        self.task("create", "--parent", "ep2", "--title", "Open")
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(2, code, out + err)
        self.assertIn("error: wf2 is not finished", err)

    def test_main_checkout_item_must_be_first(self):
        git(self.root, "worktree", "remove", str(self.signup))
        git(self.root, "checkout", "-q", "feat/signup")
        code, out, err = self.batch("merge", "wf", "wf2")
        self.assertEqual(2, code, out + err)
        self.assertIn(f"next: list wf2 first, or git -C {self.root} checkout main and git worktree add "
                      ".planning/worktrees/wf2 feat/signup", err)
        self.assertEqual("feat/signup", git(self.root, "branch", "--show-current"))
        code, out, err = self.batch("merge", "wf2", "wf")
        self.assertEqual(0, code, out + err)
        self.assertEqual(["Merge branch 'feat/login'", "Merge branch 'feat/signup'", "docs: main"], self.subjects()[:3])

    def test_fewer_than_two_and_repeated_ids_exit_2(self):
        code, out, err = self.batch("check", "wf")
        self.assertEqual(2, code, out + err)
        self.assertIn("next: gin ship check --workflow-id <id>", err)
        code, out, err = self.batch("merge", "wf", "wf2", "wf")
        self.assertEqual(2, code, out + err)
        self.assertIn("error: --workflow-id wf is given more than once", err)
        code, payload = self.batch_json("check")
        self.assertEqual(("error", "batch check"), (payload["status"], payload["subcommand"]))
        self.assertEqual({"status", "subcommand", "cause", "next", "steps", "items"}, set(payload))

    def test_no_trial_worktree_is_left(self):
        git(self.root, "worktree", "add", "-q", "--detach", str(self.root / ".planning/worktrees" / f"{TRIAL}999"),
            "main")
        (self.root / ".planning/worktrees" / f"{TRIAL}998").mkdir()
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(0, code, out + err)
        self.assert_no_trial()

    def test_run_at_host_skips_trial_checks_and_still_stops_on_conflict(self):
        self.configure("verify:\n  run_at: host\n  checks:\n    test: 'false'\n")
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(0, code, out + err)
        self.assertIn("skipped trial checks: verify.run_at is host", out)
        self.assertEqual(["wf: checked", "wf2: checked"], out.splitlines()[-2:])
        self.write("src/app.py", "print('login')\n", self.login)
        self.commit("feat: login app", self.login)
        self.write("src/app.py", "print('signup')\n", self.signup)
        self.commit("feat: signup app", self.signup)
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(1, code, out + err)
        self.assertIn("failed trial: feat/signup does not merge", out)
        self.assert_no_trial()

    def test_second_of_three_fails_then_second_run(self):
        self.second("wf3", "ep3", "feat/search", "src/search.py")
        real, failed = ship.steps_for, []

        def failing(context: ship.Context) -> ship.StepResult:
            failed.append(context.workflow_id)
            return ship.StepResult("merge", "failed", "feat/signup does not merge into main",
                                   cause="conflicts in src/app.py", next="resolve the conflicts, then run again")

        def steps_for(context, subcommand, confirmed):
            steps = real(context, subcommand, confirmed)
            if subcommand != "merge" or context.workflow_id != "wf2" or failed:
                return steps
            return tuple(failing if getattr(step, "__wrapped__", None) is ship.merge else step for step in steps)

        main = git(self.root, "rev-parse", "main")
        with mock.patch.object(ship, "steps_for", side_effect=steps_for):
            code, out, err = self.batch("merge", "wf", "wf2", "wf3")
        self.assertEqual(1, code, out + err)
        self.assertEqual(["wf2"], failed)
        first = git(self.root, "rev-parse", "main")
        self.assertNotEqual(main, first)
        self.assertEqual([f"wf: merged {first}", "wf2: failed", "  cause: conflicts in src/app.py",
                          "  next: resolve the conflicts, then run again", "wf3: not merged"], out.splitlines()[-5:])
        code, out, err = self.batch("merge", "wf", "wf2", "wf3")
        self.assertEqual(0, code, out + err)
        second, third = git(self.root, "rev-parse", "main~1", "main").splitlines()
        self.assertEqual(["wf: already done", f"wf2: merged {second}", f"wf3: merged {third}"], out.splitlines()[-3:])
        self.assertIn("ok items: wf: already done", out)
        self.assert_no_trial()

    def test_standalone_without_an_actor_exits_2_before_anything_changes(self):
        self.solo()
        main = git(self.root, "rev-parse", "main")
        git(self.root, "config", "--unset", "user.email")
        with mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}):
            code, out, err = self.batch("merge", "wf", "solo")
        self.assertEqual(2, code, out + err)
        self.assertEqual("", out)
        self.assertIn("next: pass --actor <id>", err)
        self.assertEqual(main, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assert_no_trial()

    def test_batch_check_writes_nothing(self):
        def state() -> tuple:
            tasks_dir = self.root / ".planning/tasks"
            return ((self.root / ".agent-workflow/runtime/events.jsonl").read_bytes(),
                    git(self.root, "for-each-ref", "--format=%(refname) %(objectname)"),
                    git(self.root, "worktree", "list", "--porcelain"),
                    {path.name: path.read_bytes() for path in sorted(tasks_dir.rglob("*")) if path.is_file()},
                    [git(root, "status", "--porcelain") for root in self.checkouts()])

        before = state()
        code, out, err = self.batch("check", "wf", "wf2")
        self.assertEqual(0, code, out + err)
        self.assertEqual(before, state())
        self.assertEqual(["wf: checked", "wf2: checked"], out.splitlines()[-2:])

    def test_json_report(self):
        code, payload = self.batch_json("merge", "wf", "wf2")
        self.assertEqual(0, code, payload)
        self.assertEqual({"status", "subcommand", "steps", "items", "done"}, set(payload))
        self.assertEqual(("ok", "batch merge"), (payload["status"], payload["subcommand"]))
        self.assertEqual(["items", "base", "checks", "trial", "trial checks"],
                         [step["name"] for step in payload["steps"]])
        self.assertEqual(["merged", "merged"], [item["status"] for item in payload["items"]])
        self.assertEqual(["wf", "wf2"], payload["done"])
        item = payload["items"][0]
        self.assertEqual({"workflow_id", "branch", "checkout", "status", "merge_commit", "steps"}, set(item))
        self.assertEqual(("feat/login", str(self.login)), (item["branch"], item["checkout"]))
        names = [step["name"] for step in item["steps"]]
        self.assertEqual(["gate", "options", "clean tree"], [names[0], names[names.index("options")],
                                                             names[names.index("options") + 1]])
        self.assertEqual("close out", names[-1])
        code, payload = self.batch_json("check", "wf", "wf2")
        self.assertEqual(0, code, payload)
        self.assertEqual(["already done", "already done"], [item["status"] for item in payload["items"]])
        self.assertEqual(["wf", "wf2"], payload["done"])
