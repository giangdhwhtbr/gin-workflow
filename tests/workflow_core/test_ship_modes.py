"""`gin ship` in team mode, in a workspace, and with the SDD layout, through the CLI on temporary repositories. The
host is mocked at `team_host`; pushes go to bare repositories; no test needs `bd`, `gh`, or the network."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
from typing import Callable
from unittest import mock

from workflow_core import team_host, worktrees
from workflow_core.cli import main as cli_main
from workflow_core.events import WorkflowEventStore
from tests.workflow_core.team_fixtures import calls, fake_cli
from tests.workflow_core.test_ship_cli import (EPIC, PLAN, STEWARD, SUITE, URL, ShipCloseCase,
                                               ShipMergeCase, ShipPrCase, git, pull_request)

TEAM = """team:
  host: {host}
  members:
    t@example.com: {{roles: [be_dev], login: t-dev}}
    q@example.com: {{roles: [qe], login: q-qe}}
"""
POLICY = "  approvals:\n    ship: [qe]\n"
BEADS_SYNC = "  beads_sync:\n    remote: beads-origin\n"
LANES = {f"{EPIC}.1": (1, "api"), f"{EPIC}.2": (2, "web")}
FILLED = (f"Plan: {PLAN}\nTracks: 1\nBeads: {EPIC}.1\n\n## Tracks\n\n1. API ({EPIC}.1)\n")
APPROVAL = f"Needs ship approval: run gin team check --gate ship {URL} before merging."


def listing(*numbers: int, url: str = "https://github.com/org/app/pull/4") -> team_host.PrInfo:
    """A merged pull request whose text lists `numbers` of the plan, as `gin team deps` reads it."""
    body = f"Plan: {PLAN}\nTracks: {', '.join(map(str, numbers))}\n"
    return team_host.PrInfo(url, "merged", True, "m" * 40, "", "", (), (), body)


def batch_refused(case, *ids: str) -> None:
    """`gin ship batch check` and `merge` exit 2 with `/gin:ship <id> for each workflow`, and change nothing."""
    main = git(case.root, "rev-parse", "main")
    for action in ("check", "merge"):
        argv = ["ship", "batch", action, "--repository", str(case.root)]
        for workflow in ids:
            argv += ["--workflow-id", workflow]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli_main(argv)
        case.assertEqual(2, code, out.getvalue() + err.getvalue())
        case.assertIn("next: /gin:ship <id> for each workflow", err.getvalue())
    case.assertEqual(main, git(case.root, "rev-parse", "main"))


class TeamMixin:
    """Team mode on top of a ship fixture: `ep.1` (track 1, lane api, closed), `ep.2` (track 2, lane web, closed),
    and `ep.3` (track 3, lane api, open); HEAD on the lane branch `feat/login-api` with one commit."""

    def team_setup(self, host: str = "github", extra: str = "") -> None:
        self.write_config(SUITE + TEAM.format(host=host) + extra)
        self.commit("chore: team mode")
        self.task("create", "--parent", EPIC, "--title", "Rate limit")
        for bead, (number, lane) in {**LANES, f"{EPIC}.3": (3, "api")}.items():
            self.task("update", bead, "--description", f"Plan: {PLAN}, Track {number}\nLane: {lane}")
        git(self.root, "checkout", "-q", "-b", "feat/login-api")
        self.write("src/api.py", "# api\n")
        self.commit("feat: api")

    def team(self, subcommand: str, *args: str, merged=(), found=None, **kwargs) -> tuple[int, str, str]:
        with mock.patch("workflow_core.team_host.merged_with_text", return_value=list(merged)), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=found), \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=found):
            return self.ship(subcommand, *args, **kwargs)

    def team_json(self, subcommand: str, *args: str, **kwargs) -> tuple[int, dict]:
        code, out, err = self.team(subcommand, "--format", "json", *args, **kwargs)
        return code, json.loads(out)

    def statuses(self) -> dict[str, str]:
        return {bead: self.bead(bead)["status"] for bead in (EPIC, f"{EPIC}.1", f"{EPIC}.2", f"{EPIC}.3")}


class TestTeamCheck(TeamMixin, ShipMergeCase):
    def setUp(self):
        super().setUp()
        self.team_setup()

    def test_lane_gate_needs_only_delivered_tracks(self):
        code, payload = self.team_json("check")
        self.assertEqual(0, code, payload)
        self.assertEqual(f"lane api delivers track 1 ({EPIC}.1); open tracks stay for a later pull request: {EPIC}.3",
                         self.step(payload, "gate")["detail"])
        self.assertNotIn(f"{EPIC}.2", self.step(payload, "gate")["detail"])
        # a merged pull request of the other lane does not deliver this lane's track
        code, payload = self.team_json("check", merged=[listing(2)])
        self.assertEqual(0, code, payload)
        code, out, _ = self.team("check", merged=[listing(1)])
        self.assertEqual(1, code, out)
        self.assertIn("failed gate: lane api: nothing to deliver", out)
        self.assertIn(f"no closed track that no merged pull request lists; open tracks stay for a later pull "
                      f"request: {EPIC}.3", out)
        with mock.patch("workflow_core.team_host.merged_with_text",
                        side_effect=team_host.HostCliMissing("gh is not installed")):
            code, out, err = self.ship("check")
        self.assertEqual(2, code, out)
        self.assertIn("the lane gate is unknown", err)

    def test_lane_from_branch_name(self):
        code, payload = self.team_json("check")
        self.assertEqual((0, "api"), (code, payload["context"]["modes"]["lane"]), payload)
        code, payload = self.team_json("check", "--lane", "web")
        self.assertEqual(0, code, payload)
        self.assertEqual(f"lane web delivers track 2 ({EPIC}.2)", self.step(payload, "gate")["detail"])
        git(self.root, "checkout", "-q", "feat/login")
        code, out, err = self.team("check")
        self.assertEqual(2, code, out)
        self.assertIn("feat/login is not the branch of a lane of ep", err)
        self.assertIn("pass --lane <name>", err)
        code, out, err = self.team("check", "--lane", "docs")
        self.assertEqual(2, code, out)
        self.assertIn("--lane docs: no track of ep is in that lane", err)
        self.write_config(SUITE)
        self.commit("chore: solo again")
        code, out, err = self.team("check", "--lane", "api")
        self.assertEqual(2, code, out)
        self.assertIn("--lane applies in team mode only", err)

    def test_lane_plan_runs_the_lane_plan_check(self):
        lane_plan = PLAN.replace(".md", ".lane-api.md")
        self.task("update", f"{EPIC}.1", "--description", f"Plan: {lane_plan}, Track 1\nLane: api")
        self.write(lane_plan, "# Plan: Login, lane api\n\n### Track 1: API\n- Lane: api\n")
        self.commit("docs: lane plan")
        code, out, _ = self.team("check")
        self.assertEqual(1, code, out)
        self.assertIn(f"failed lane plan: gin team check-plan {lane_plan}", out)
        self.assertIn("lane api is not declared", out)

    def test_batch_check_and_merge_exit_2_in_team_mode(self):
        batch_refused(self, "wf", "wf2")

    def test_branch_review_always_passes_in_team_mode(self):
        self.event("review.completed", {"task_id": f"{EPIC}.1", "scope": "track", "mode": "self_check",
                                        "spec": "approved", "code": "approved", "cycle": 1, "actor": "w1",
                                        "head": "0" * 40}, task_id=f"{EPIC}.1")
        code, payload = self.team_json("check")
        self.assertEqual(0, code, payload)
        step = self.step(payload, "branch review")
        self.assertEqual("ok", step["status"])
        self.assertIn("team mode", step["detail"])


class TestTeamPolicy(TeamMixin, ShipMergeCase):
    def setUp(self):
        super().setUp()
        self.team_setup(extra=POLICY)

    def test_merge_and_discard_refused_under_a_ship_policy(self):
        before = (git(self.root, "for-each-ref"), self.statuses(), git(self.root, "status", "--porcelain"))
        for argv in (("merge",), ("discard",), ("discard", "--confirm", "discard")):
            with self.subTest(argv=argv):
                code, out, _ = self.team(*argv)
                self.assertEqual(1, code, out)
                self.assertIn(f"failed ship policy: {argv[0]} is not offered", out)
                self.assertIn("next: choose the pr or keep option", out)
                self.assertNotIn("gate", out)
        self.assertEqual(0, self.team("keep")[0])
        self.assertEqual(before, (git(self.root, "for-each-ref"), self.statuses(),
                                  git(self.root, "status", "--porcelain")))

    def test_options_under_a_ship_policy(self):
        code, payload = self.team_json("check")
        self.assertEqual(0, code, payload)
        self.assertEqual(["pr", "keep"], [item["option"] for item in payload["options"]])


class TestTeamPr(TeamMixin, ShipPrCase):
    def setUp(self):
        super().setUp()
        self.team_setup()

    def test_team_pr_text_is_filled(self):
        code, payload = self.team_json("pr")
        self.assertEqual(0, code, payload)
        self.assertEqual([["pr", "create", "--title=Login (lane api)", f"--body={FILLED}", "--base=main"]],
                         self.gh_calls("pr", "create"))
        self.assertNotEqual("", self.pushed("feat/login-api"))
        self.assertEqual("", self.pushed("feat/login"))
        code, payload = self.team_json("pr", found=pull_request("open", url=URL))
        self.assertEqual(0, code, payload)
        self.assertEqual(f"reused {URL}", self.step(payload, "open")["detail"])
        self.assertEqual(1, len(self.gh_calls("pr", "create")))
        self.write_config(SUITE + TEAM.format(host="gitlab"))
        self.commit("chore: gitlab")
        fake_cli(self.bin, "glab", [{"argv": ["auth", "status"]},
                                    {"argv": ["mr", "create"], "stdout": "https://gitlab.com/org/app/-/merge_requests/3\n"}])
        code, payload = self.team_json("pr")
        self.assertEqual(0, code, payload)
        made = [call[1:] for call in calls(self.bin) if call[:3] == ["glab", "mr", "create"]]
        self.assertEqual([["mr", "create", "--title=Login (lane api)", f"--description={FILLED}",
                           "--target-branch=main", "--yes"]], made)
        self.assertNotIn(STEWARD, json.dumps(payload))

    def test_team_pr_command_of_gitea_and_codecommit(self):
        """The argv follow gitea.com/gitea/cli (`gt pr create`) and the AWS CLI reference (`create-pull-request`)."""
        self.write_config(SUITE + TEAM.format(host="gitea"))
        self.commit("chore: gitea")
        self.look_like("https://gitea.example.com/org/app.git")
        fake_cli(self.bin, "gt", [{"argv": ["auth", "status"]},
                                  {"argv": ["pr", "create"], "stdout": "https://gitea.example.com/org/app/pulls/3\n"}])
        code, payload = self.team_json("pr")
        self.assertEqual(0, code, payload)
        made = [call[1:] for call in calls(self.bin) if call[:3] == ["gt", "pr", "create"]]
        self.assertEqual([["pr", "create", "--title=Login (lane api)", f"--body={FILLED}", "--base=main",
                           "--no-input"]], made)
        self.write_config(SUITE + TEAM.format(host="codecommit"))
        self.commit("chore: codecommit")
        self.look_like("https://git-codecommit.us-east-1.amazonaws.com/v1/repos/app")
        fake_cli(self.bin, "aws", [{"argv": ["sts", "get-caller-identity"]},
                                   {"argv": ["codecommit", "create-pull-request"],
                                    "stdout": {"pullRequest": {"pullRequestId": "42"}}}])
        code, payload = self.team_json("pr")
        self.assertEqual(0, code, payload)
        made = [call[1:] for call in calls(self.bin) if call[:3] == ["aws", "codecommit", "create-pull-request"]]
        self.assertEqual([["codecommit", "create-pull-request", "--output", "json", "--region", "us-east-1",
                           "--title", "Login (lane api)", "--description", FILLED, "--targets",
                           "repositoryName=app,sourceReference=feat/login-api,destinationReference=main"]], made)
        self.assertIn("/repositories/app/pull-requests/42", self.step(payload, "open")["detail"])

    def test_team_pr_body_file_replaces_the_text(self):
        body = self.tmp / "body.md"
        body.write_text("Why\n", encoding="utf-8")
        code, out, _ = self.team("pr", "--body-file", str(body))
        self.assertEqual(0, code, out)
        self.assertEqual(["pr", "create", "--title=Login (lane api)", "--body=Why\n", "--base=main"],
                         self.gh_calls("pr", "create")[-1])
        code, out, _ = self.team("pr", "--body-file", str(body), "--title", "API lane")
        self.assertEqual(0, code, out)
        self.assertEqual(["pr", "create", "--title=API lane", "--body=Why\n", "--base=main"],
                         self.gh_calls("pr", "create")[-1])

    def test_pr_body_file_that_is_not_utf8_exits_2_before_the_push(self):
        body = self.tmp / "body.md"
        body.write_bytes(b"\xff\xfe not text\n")
        code, out, err = self.team("pr", "--body-file", str(body))
        self.assertEqual(2, code, out)
        self.assertEqual("", out)
        self.assertIn("is not readable UTF-8 text", err)
        self.assertEqual("", self.pushed("feat/login-api"))
        self.assertEqual([], self.gh_calls("pr", "create"))

    def test_team_pr_ends_with_the_approval_line(self):
        code, out, _ = self.team("pr")
        self.assertEqual(0, code, out)
        self.assertEqual(f"ok handoff: {APPROVAL}", out.strip().splitlines()[-1])
        self.assertNotIn(STEWARD, out)  # GitHub, origin on github.com, ledger off: only team mode leaves it out
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_team_pr_pushes_only_the_lane_branch(self):
        git(self.root, "checkout", "-q", "feat/login")
        code, out, _ = self.team("pr", "--lane", "api")
        self.assertEqual(1, code, out)
        self.assertIn("failed branch: HEAD is on feat/login", out)
        self.assertIn("next: run gin ship pr from the feat/login-api checkout", out)
        self.assertEqual("", self.pushed("feat/login"))


class TestTeamLedger(TeamMixin, ShipMergeCase):
    def test_ledger_of_a_lane_ignores_the_waivers_of_other_lanes(self):
        self.team_setup(extra="project:\n  review_ledger: true\n")
        self.approve(f"{EPIC}.1", "src/limit.py")
        self.write("src/late.py", "# after the approval\n")
        self.commit("fix: after the approval")
        self.event("review.waived", {"reason": "web only", "head": git(self.root, "rev-parse", "HEAD")},
                   task_id=f"{EPIC}.2")
        code, payload = self.team_json("check")
        self.assertEqual(1, code, payload)
        step = self.step(payload, "ledger")
        self.assertEqual("failed", step["status"])
        self.assertEqual("changed after approval: src/late.py", step["cause"])


class TestTeamMerge(TeamMixin, ShipMergeCase):
    def setUp(self):
        super().setUp()
        self.team_setup()

    def test_team_close_out_leaves_epic_prep_and_other_lanes(self):
        self.task("reopen", f"{EPIC}.2")
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        code, payload = self.team_json("merge")
        self.assertEqual(0, code, payload)
        self.assertTrue(self.has("main", "src/api.py"))
        self.assertEqual({EPIC: "open", f"{EPIC}.1": "closed", f"{EPIC}.2": "open", f"{EPIC}.3": "open"},
                         self.statuses())
        self.assertEqual("open", self.bead(f"{EPIC}.4")["status"])
        detail = self.step(payload, "close out")["detail"]
        self.assertIn(f"closed nothing: in team mode {EPIC} stays open for gin team complete {EPIC}", detail)
        self.assertNotIn("[gin ship]", detail)
        self.assertIn(f"{EPIC}.4 Spike stays open for gin team complete", self.step(payload, "prep")["detail"])
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login-api"))  # ep.3 still needs it
        self.assertIn("kept feat/login-api", self.step(payload, "cleanup")["detail"])


class TestTeamCloseOutBeads(TeamMixin, ShipMergeCase):
    """The Beads backend answered by a fake `bd` that logs each call."""

    def test_team_close_out_writes_no_comment_and_closes_no_bead(self):
        self.team_setup()
        children = [{"id": bead, "status": "closed" if bead != f"{EPIC}.3" else "open", "labels": [],
                     "description": f"Plan: {PLAN}, Track {number}\nLane: {lane}"}
                    for bead, (number, lane) in {**LANES, f"{EPIC}.3": (3, "api")}.items()]
        children.append({"id": f"{EPIC}.4", "status": "open", "labels": ["prep"]})
        dependent = {"id": "next", "issue_type": "epic", "status": "open"}
        fake_cli(self.bin, "bd", [
            {"argv": ["list", "--parent", EPIC], "stdout": children},
            {"argv": ["show", EPIC], "stdout": [{"id": EPIC, "title": "Login", "status": "in_progress",
                                                 "issue_type": "epic", "dependents": [dependent]}]},
            {"argv": ["comments"], "stdout": []},
            {"argv": ["close"], "stdout": [{"status": "closed"}]},
        ])
        with mock.patch("workflow_core.tasks.backend", return_value="beads"), \
                mock.patch("workflow_core.lifecycle_cli.tasks_backend", return_value="beads"):
            code, payload = self.team_json("merge")
        self.assertEqual(0, code, payload)
        bd = [call[1:] for call in calls(self.bin) if call[0] == "bd"]
        self.assertEqual([], [call for call in bd if call[0] == "close"])
        self.assertEqual([], [call for call in bd if call[:2] == ["comments", "add"]])
        self.assertIn(f"stays open for gin team complete {EPIC}", self.step(payload, "close out")["detail"])


class TestTeamClose(TeamMixin, ShipCloseCase):
    def setUp(self):
        super().setUp()
        self.team_setup()
        git(self.root, "checkout", "-q", "feat/login")
        self.lane = worktrees.checkout(self.root, f"{EPIC}-api", "feat/login-api")
        self.merged = self.merge_lane()

    def merge_lane(self) -> str:
        """The host merges the lane's pull request into `main`; the main checkout is on `main`."""
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "feat/login-api")
        return git(self.root, "rev-parse", "HEAD")

    def found(self) -> team_host.PrInfo:
        return pull_request("merged", self.merged, git(self.root, "rev-parse", "feat/login-api"))

    def test_team_close_cleans_the_lane_worktree_only_without_open_tracks(self):
        code, payload = self.team_json("close", "--lane", "api", found=self.found())
        self.assertEqual(0, code, payload)
        step = self.step(payload, "cleanup")
        self.assertEqual("warn", step["status"])
        self.assertIn(f"left {self.lane}: lane api has open tracks {EPIC}.3", step["detail"])
        self.assertIn(f"kept feat/login-api: lane api has open tracks {EPIC}.3", step["detail"])
        self.assertNotIn("branch -D", step["next"])
        self.assertNotIn("branch -d", step["next"])
        self.assertTrue(self.lane.is_dir())
        self.assertEqual(f"lane api: closed tracks {EPIC}.1; open tracks stay for a later pull request: {EPIC}.3",
                         self.step(payload, "gate")["detail"])
        self.task("close", f"{EPIC}.3", "--reason", "done")
        code, payload = self.team_json("close", "--lane", "api", found=self.found())
        self.assertEqual(0, code, payload)
        self.assertIn(f"removed {self.lane}", self.step(payload, "cleanup")["detail"])
        self.assertFalse(self.lane.exists())
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login-api"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assertTrue((self.root / ".planning/worktrees").is_dir())

    def test_team_close_leaves_the_lane_worktree_it_runs_in(self):
        self.task("close", f"{EPIC}.3", "--reason", "done")
        code, payload = self.team_json("close", found=self.found(), cwd=self.lane)
        self.assertEqual(0, code, payload)
        step = self.step(payload, "cleanup")
        self.assertIn(f"left {self.lane}: gin ship runs in it", step["detail"])
        self.assertIn(f"gin worktree cleanup {EPIC}-api", step["next"])
        self.assertTrue(self.lane.is_dir())

    def test_team_close_syncs_with_beads_sync(self):
        fake_cli(self.bin, "bd", [{"argv": ["dolt", "pull"]}, {"argv": ["dolt", "push"]}])
        code, payload = self.team_json("close", "--lane", "api", found=self.found())
        self.assertEqual(0, code, payload)
        self.assertEqual("skipped", self.step(payload, "team sync")["status"])
        self.assertEqual([], [call for call in calls(self.bin) if call[0] == "bd"])
        self.write_config(SUITE + TEAM.format(host="github") + BEADS_SYNC)
        git(self.root, "commit", "-q", "-am", "chore: share the beads")
        code, payload = self.team_json("close", "--lane", "api", found=self.found())
        self.assertEqual(0, code, payload)
        self.assertEqual(("ok", "team sync"), (payload["steps"][-1]["status"], payload["steps"][-1]["name"]))
        self.assertEqual([["bd", "dolt", "pull"], ["bd", "dolt", "push"]],
                         [call for call in calls(self.bin) if call[0] == "bd"])
        fake_cli(self.bin, "bd", [{"argv": ["dolt", "pull"], "stderr": "merge conflict in issues\n", "exit": 1}])
        code, payload = self.team_json("close", "--lane", "api", found=self.found())
        self.assertEqual(1, code, payload)
        self.assertEqual("resolve the conflict, then run gin team sync", payload["steps"][-1]["next"])

    def test_team_close_records_shipped_with_the_pull_request_url(self):
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/solo"}, "solo")
        git(self.root, "checkout", "-q", "-b", "feat/solo", "main")
        self.write("src/typo.py", "# fixed\n")
        tip = self.commit("fix: the typo")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #9", "feat/solo")
        merged = git(self.root, "rev-parse", "HEAD")
        code, payload = self.team_json("close", workflow="solo", found=pull_request("merged", merged, tip))
        self.assertEqual(0, code, payload)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        shipped = [event for event in events if (event.workflow_id, event.event_type) == ("solo", "delivery.shipped")]
        self.assertEqual(1, len(shipped))
        self.assertEqual("t@example.com", shipped[0].actor)
        self.assertIn(URL, str(dict(shipped[0].payload)))
        self.write_config(SUITE + TEAM.format(host="github") + POLICY)
        git(self.root, "commit", "-q", "-am", "chore: ship policy")
        code, out, err = self.team("close", "--evidence", merged, workflow="solo")
        self.assertEqual(2, code, out)
        self.assertIn("shipped is recorded with the pull request URL", err)


class TestCloseFeatureBranch(ShipCloseCase):
    def test_close_refuses_a_topic_taken_from_the_current_branch(self):
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": ".planning/plans/2026-11-29-elsewhere.md"}, "wf4")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2"}, "wf4")
        git(self.root, "checkout", "-q", "-b", "feat/other", "main")
        self.write("src/other.py", "# other\n")
        tip = self.commit("feat: other")
        git(self.root, "checkout", "-q", "main")
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #5", "feat/other")
        merged = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "feat/other")
        before = self.snapshot()
        code, out, _ = self.close("--evidence", merged, workflow="wf4", found=pull_request("merged", merged, tip))
        self.assertEqual(1, code, out)
        self.assertIn("cause: the feature branch is unknown", out)
        self.assertEqual(before, self.snapshot())
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/other"))
        self.assertEqual("open", self.bead(EPIC)["status"])


WORKSPACE = """workspace:
  repos:
    - path: services/api
      url: git@example.com:acme/api.git
      shape: backend
    - path: apps/web
      url: git@example.com:acme/web.git
      shape: frontend
"""
WORKSPACE_PLAN = """# Plan: Login

## Tasks

### Track 1: Form
- **Repo**: apps/web

### Track 2: API
- **Repo**: services/api

## Integration

- **Branch**: feat/login
"""


class WorkspaceCase(ShipMergeCase):
    """The parent on `feat/login`; `apps/web` (track 1, `ep.1`) and `services/api` (track 2, `ep.2`) cloned, each with
    `feat/login` and a track worktree under the parent's `.planning/worktrees/`."""

    config = SUITE + WORKSPACE

    def setUp(self):
        super().setUp()
        with open(self.root / ".git/info/exclude", "a", encoding="utf-8") as exclude:
            exclude.write("apps/\nservices/\n")
        self.write(PLAN, WORKSPACE_PLAN)
        self.commit("docs: workspace plan")
        self.children = {path: self.child(path, number) for number, path in ((1, "apps/web"), (2, "services/api"))}

    def child(self, path: str, number: int) -> Path:
        root = self.root / path
        root.mkdir(parents=True)
        git(root, "init", "-q", "-b", "main")
        git(root, "config", "user.email", "t@example.com")
        git(root, "config", "user.name", "T")
        self.write("f.txt", "base\n", root)
        self.commit("base", root)
        git(root, "branch", "feat/login")
        track = worktrees.create(root, f"{EPIC}.{number}", f"feat/login-t{number}", "feat/login", root=self.root)
        self.write(f"src/t{number}.py", f"# track {number}\n", track)
        self.commit(f"feat: track {number}", track)
        return root

    def on(self, path: str, revision: str, relative: str) -> bool:
        return subprocess.run(["git", "cat-file", "-e", f"{revision}:{relative}"], cwd=self.root / path).returncode == 0


class TestWorkspaceMerge(WorkspaceCase):
    def test_workspace_merge_order_parent_last(self):
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertLess(names.index("repositories"), names.index("integrate"))
        self.assertLess(names.index("repositories"), names.index("merge"))
        detail = self.step(payload, "repositories")["detail"]
        self.assertLess(detail.index("apps/web: merge: merged feat/login into main"),
                        detail.index("services/api: merge: merged feat/login into main"))
        commits = {}
        for number, (path, root) in enumerate(self.children.items(), 1):
            self.assertTrue(self.on(path, "main", f"src/t{number}.py"), path)
            self.assertEqual("", git(root, "branch", "--list", "feat/login"))
            self.assertFalse((self.root / f".planning/worktrees/{EPIC}.{number}").exists())
            commits[path] = git(root, "rev-parse", "main")
        parent = git(self.root, "rev-parse", "main")
        self.assertTrue(self.has("main", PLAN))
        self.assertEqual(f"shipped: apps/web:{commits['apps/web']}, services/api:{commits['services/api']}, "
                         f"parent:{parent}", self.bead(EPIC)["close_reason"])

    def test_workspace_stop_in_the_second_repository(self):
        api = self.children["services/api"]
        git(api, "checkout", "-q", "feat/login")
        self.write("f.txt", "feature\n", api)
        self.commit("feat: on the feature", api)
        git(api, "checkout", "-q", "main")
        self.write("f.txt", "main\n", api)
        self.commit("fix: on main", api)
        parent = git(self.root, "rev-parse", "main")
        code, out, _ = self.merge()
        self.assertEqual(1, code, out)
        self.assertIn("failed repositories: merged: apps/web; services/api stopped at merge", out)
        self.assertIn("git merge --abort", self.line(out, "next:"))
        self.assertTrue(self.on("apps/web", "main", "src/t1.py"))  # stays merged: nothing is rolled back
        self.assertEqual(parent, git(self.root, "rev-parse", "main"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.write("f.txt", "resolved\n", api)
        resolved = self.commit("Resolve the login merge", api)
        code, payload = self.merge_json()
        self.assertEqual(0, code, payload)
        detail = self.step(payload, "repositories")["detail"]
        self.assertIn("apps/web: already done: feat/login is merged into main", detail)
        self.assertIn(f"services/api: already done: feat/login is merged into main at {resolved}", detail)
        self.assertFalse((self.root / f".planning/worktrees/{EPIC}.2").exists())
        self.assertIn(f"services/api:{resolved}", self.bead(EPIC)["close_reason"])

    def test_workspace_record_shipped_per_repository(self):
        self.task("create", "--id", "solo", "--title", "Fix the typo")
        self.task("close", "solo", "--reason", "done")
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": PLAN}, "solo")
        self.event("orchestration.ready", {"epic": "solo", "evidence": "solo; none; feat/login"}, "solo")
        code, payload = self.merge_json("--actor", "lead@corp.com", workflow="solo")
        self.assertEqual(0, code, payload)
        events = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()
        shipped = [event for event in events if (event.workflow_id, event.event_type) == ("solo", "delivery.shipped")]
        self.assertEqual(1, len(shipped))
        recorded = str(dict(shipped[0].payload))
        for path, root in self.children.items():
            self.assertIn(f"{path}:{git(root, 'rev-parse', 'main')}", recorded)
        self.assertIn(f"parent:{git(self.root, 'rev-parse', 'main')}", recorded)

    def test_workspace_needs_the_plan_and_each_clone(self):
        self.event("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"},
                                         "evidence": ".planning/plans/2026-11-29-elsewhere.md"}, "wf5")
        self.event("orchestration.ready", {"epic": EPIC, "evidence": "ep.1 ep.2; none; feat/login"}, "wf5")
        code, out, err = self.merge(workflow="wf5")
        self.assertEqual(2, code, out)
        self.assertIn("the approved plan .planning/plans/2026-11-29-elsewhere.md is not in this checkout", err)
        (self.children["services/api"] / ".git").rename(self.children["services/api"] / "moved.git")
        code, out, err = self.merge()
        self.assertEqual(2, code, out)
        self.assertIn("services/api is not cloned", err)
        self.assertEqual("open", self.bead(EPIC)["status"])


class TestWorkspacePr(WorkspaceCase):
    def test_workspace_pr_per_repository(self):
        self.origin()
        for path, root in self.children.items():
            bare = self.tmp / f"{path.replace('/', '-')}.git"
            git(self.tmp, "init", "-q", "--bare", "-b", "main", str(bare))
            git(root, "remote", "add", "origin", str(bare))
        fake_cli(self.bin, "gh", [{"argv": ["auth", "status"]},
                                  {"argv": ["pr", "create"], "stdout": f"Creating pull request\n{URL}\n"}])
        with mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, payload = self.ship_json("pr")
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertLess(names.index("pull requests"), names.index("push"))
        detail = self.step(payload, "pull requests")["detail"]
        self.assertLess(detail.index(f"apps/web: open: opened {URL}"), detail.index(f"services/api: open: opened {URL}"))
        for number, path in enumerate(self.children, 1):
            bare = self.tmp / f"{path.replace('/', '-')}.git"
            self.assertNotEqual("", git(self.root, "ls-remote", "--heads", str(bare), "feat/login"))
            self.assertTrue(self.on(path, "feat/login", f"src/t{number}.py"))
        self.assertNotEqual("", git(self.root, "ls-remote", "--heads", str(self.tmp / "origin.git"), "feat/login"))
        self.assertEqual(3, len([call for call in calls(self.bin) if call[:3] == ["gh", "pr", "create"]]))
        self.assertEqual("open", self.bead(EPIC)["status"])


def merged_pull_requests(merges: dict) -> tuple[Callable, Callable]:
    """`pr_for_branch` and `fetch_pr` of a host on which the pull request of each checkout merged: `merges` maps a
    checkout to (merge commit, head commit, url, state)."""
    def info(root) -> team_host.PrInfo:
        commit, head, url, state = merges[Path(os.path.realpath(root))]
        return team_host.PrInfo(url, state, state == "merged", commit if state == "merged" else "", head, "", (), ())

    def for_branch(host, branch, cwd):
        return info(cwd)

    def fetch(url, host, cwd):
        return next(info(root) for root, values in merges.items() if values[2] == url)

    return for_branch, fetch


class TestWorkspaceClose(WorkspaceCase):
    def setUp(self):
        super().setUp()
        git(self.root, "remote", "add", "origin", "git@github.com:org/app.git")  # never pushed or fetched: no upstream
        self.merges = {}
        for number, (path, root) in enumerate(self.children.items(), 1):
            git(root, "checkout", "-q", "feat/login")
            git(root, "merge", "-q", "--no-edit", f"feat/login-t{number}")
            self.merges[root] = self.merged_on_the_host(root, f"https://github.com/org/{path.split('/')[1]}/pull/1")
            git(root, "checkout", "-q", "main")
        self.merges[self.root] = self.merged_on_the_host(self.root, URL)
        git(self.root, "checkout", "-q", "feat/login")

    def merged_on_the_host(self, root: Path, url: str) -> tuple[str, str, str, str]:
        head = git(root, "rev-parse", "feat/login")
        git(root, "checkout", "-q", "main")
        git(root, "merge", "--no-ff", "-q", "-m", "Merge pull request #1", "feat/login")
        return git(root, "rev-parse", "HEAD"), head, url, "merged"

    def close(self, *args: str, **kwargs) -> tuple[int, dict]:
        for_branch, fetch = merged_pull_requests(self.merges)
        with mock.patch("workflow_core.team_host.pr_for_branch", for_branch), \
                mock.patch("workflow_core.team_host.fetch_pr", fetch):
            return self.ship_json("close", *args, **kwargs)

    def everything(self) -> dict:
        return {str(root): (git(root, "for-each-ref"), git(root, "worktree", "list", "--porcelain"),
                            git(root, "branch", "--show-current"))
                for root in (self.root, *self.children.values())}

    def test_workspace_close_proves_each_repository(self):
        code, payload = self.close()
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertEqual(["clean tree", "branch", "gate", "repositories merged", "merged", "repositories cleanup",
                          "cleanup", "close out"], names)
        for number, root in enumerate(self.children.values(), 1):
            self.assertEqual("", git(root, "branch", "--list", "feat/login"))
            self.assertEqual("main", git(root, "branch", "--show-current"))
            self.assertFalse((self.root / f".planning/worktrees/{EPIC}.{number}").exists())
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login"))
        commits = {path: self.merges[root][0] for path, root in self.children.items()}
        self.assertEqual(f"shipped: apps/web:{commits['apps/web']}, services/api:{commits['services/api']}, "
                         f"parent:{self.merges[self.root][0]}", self.bead(EPIC)["close_reason"])

    def test_workspace_close_names_the_branch_a_repository_cleanup_left(self):
        api = self.children["services/api"]
        _, head, url, _ = self.merges[api]
        git(api, "reset", "-q", "--hard", "HEAD^")
        git(api, "merge", "--squash", "-q", "feat/login")
        git(api, "commit", "-q", "-m", "feat: login (#1)")
        self.merges[api] = (git(api, "rev-parse", "HEAD"), head, url, "merged")
        code, payload = self.close()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "repositories cleanup")
        self.assertEqual("warn", step["status"])
        self.assertEqual("services/api: git branch -D feat/login", step["next"])

    def test_workspace_close_changes_nothing_until_every_repository_is_proved(self):
        api = self.children["services/api"]
        commit, head, url, _ = self.merges[api]
        self.merges[api] = (commit, head, url, "open")
        before = self.everything()
        code, payload = self.close()
        self.assertEqual(1, code, payload)
        step = payload["steps"][-1]
        self.assertEqual(("repositories merged", "failed"), (step["name"], step["status"]))
        self.assertIn(f"services/api: {url} is open", step["detail"])
        self.assertEqual(before, self.everything())
        self.assertTrue((self.root / f".planning/worktrees/{EPIC}.1").exists())
        self.assertEqual("open", self.bead(EPIC)["status"])

    def test_workspace_close_takes_evidence_per_repository(self):
        values = [f"{path}:{self.merges[root][0]}" for path, root in self.children.items()]
        for argv in ([self.merges[self.root][0]], ["nope:" + self.merges[self.root][0]], [values[0], values[0]],
                     [f"apps/web:{URL}"], ["services/api:" + "f" * 40]):
            with self.subTest(argv=argv):
                code, out, err = self.ship("close", *(item for value in argv for item in ("--evidence", value)))
                self.assertEqual(2, code, out + err)
        with mock.patch("workflow_core.team_host.pr_for_branch",
                        side_effect=team_host.HostCliMissing("gh is not installed")):
            code, payload = self.ship_json("close", *(item for value in [*values, f"parent:{self.merges[self.root][0]}"]
                                                      for item in ("--evidence", value)))
        self.assertEqual(0, code, payload)
        self.assertEqual("closed", self.bead(EPIC)["status"])


class TestWorkspaceSteps(WorkspaceCase):
    def test_batch_check_and_merge_exit_2_in_a_workspace(self):
        batch_refused(self, "wf", "wf2")

    def test_workspace_child_evidence_stops_before_its_merge(self):
        self.write_config(SUITE + WORKSPACE.replace("      shape: backend\n",
                                                    "      shape: backend\n      verify: {checks: {test: 'false'}}\n"))
        self.commit("chore: a failing suite in services/api")
        api_main = git(self.children["services/api"], "rev-parse", "main")
        parent = git(self.root, "rev-parse", "main")
        code, payload = self.merge_json()
        self.assertEqual(1, code, payload)
        step = self.step(payload, "repositories")
        self.assertIn("merged: apps/web; services/api stopped at evidence", step["detail"])
        self.assertEqual(["repositories"], payload["done"])  # names only; the detail names the repositories
        self.assertTrue(self.on("apps/web", "main", "src/t1.py"))
        self.assertEqual(api_main, git(self.children["services/api"], "rev-parse", "main"))
        self.assertEqual(parent, git(self.root, "rev-parse", "main"))
        code, out, _ = self.merge()
        self.assertIn("done: repositories (apps/web)", out)

    def test_workspace_hooks_per_repository(self):
        self.write_config(SUITE + WORKSPACE.replace("      shape: backend\n",
                                                    "      shape: backend\n      verify: {checks: {test: 'true'}}\n"))
        self.commit("chore: checks in services/api")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "hooks")
        self.assertEqual("warn", step["status"])
        self.assertIn("services/api: pre-push missing", step["detail"])
        self.assertNotIn("apps/web", step["detail"])
        self.assertEqual("gin hooks install --all-repos", step["next"])

    def test_check_and_keep_run_without_a_clone(self):
        (self.children["services/api"] / ".git").rename(self.children["services/api"] / "moved.git")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        step = self.step(payload, "pending")
        self.assertEqual("warn", step["status"])
        self.assertIn("the repositories are unknown: services/api is not cloned", step["detail"])
        self.assertEqual(0, self.ship("keep")[0])
        (self.children["services/api"] / "moved.git").rename(self.children["services/api"] / ".git")
        code, payload = self.check_json()
        self.assertIn("repositories apps/web, services/api, then the parent", self.step(payload, "pending")["detail"])

    def test_workspace_discard_is_refused_with_the_commands(self):
        code, out, err = self.ship("discard", "--confirm", "discard")
        self.assertEqual(2, code, out + err)
        self.assertIn("gin ship discard does not handle a workspace", err)
        self.assertIn("gin worktree cleanup --repository <repo> <track-id>", err)
        self.assertIn("git branch -D feat/login", err)
        self.assertNotEqual("", git(self.root, "branch", "--list", "feat/login"))


class TeamWorkspaceCase(WorkspaceCase):
    """Team mode in the workspace: lane web (track 1, `ep.1`) in apps/web, lane api (tracks 2 and 3, `ep.2` closed,
    `ep.3` open) in services/api, whose lane worktree `ep-api` is on `feat/login-api` with one commit; the parent on
    `feat/login`; every repository has a bare `origin`."""

    def setUp(self):
        super().setUp()
        self.write_config(SUITE + WORKSPACE + TEAM.format(host="github"))
        self.commit("chore: team mode")
        self.task("create", "--parent", EPIC, "--title", "Rate limit")
        for bead, (number, lane, path) in {f"{EPIC}.1": (1, "web", "apps/web"), f"{EPIC}.2": (2, "api", "services/api"),
                                           f"{EPIC}.3": (3, "api", "services/api")}.items():
            self.task("update", bead, "--description", f"Plan: {PLAN}, Track {number}\nLane: {lane}\nRepo: {path}")
        self.api = self.children["services/api"]
        git(self.api, "branch", "feat/login-api", "main")
        self.lane = worktrees.checkout(self.api, f"{EPIC}-api", "feat/login-api", root=self.root)
        self.write("src/api.py", "# api\n", self.lane)
        self.commit("feat: api", self.lane)
        self.origin()
        self.remotes = {}
        for path, root in self.children.items():
            self.remotes[path] = self.tmp / f"{path.replace('/', '-')}.git"
            git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.remotes[path]))
            git(root, "remote", "add", "origin", str(self.remotes[path]))
        fake_cli(self.bin, "gh", [{"argv": ["auth", "status"]},
                                  {"argv": ["pr", "create"], "stdout": f"Creating pull request\n{URL}\n"}])

    def team(self, subcommand: str, *args: str, found=None, **kwargs) -> tuple[int, dict]:
        with mock.patch("workflow_core.team_host.merged_with_text", return_value=[]), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=found), \
                mock.patch("workflow_core.team_host.fetch_pr", return_value=found):
            return self.ship_json(subcommand, *args, **kwargs)

    def statuses(self) -> dict[str, str]:
        return {bead: self.bead(bead)["status"] for bead in (EPIC, f"{EPIC}.1", f"{EPIC}.2", f"{EPIC}.3")}


class TestTeamWorkspace(TeamWorkspaceCase):
    def test_team_workspace_pr_opens_the_lane_and_the_parent_pull_requests(self):
        before = self.statuses()
        code, payload = self.team("pr", "--lane", "api")
        self.assertEqual(0, code, payload)
        lane_text = f"Plan: {PLAN}\nTracks: 2\nBeads: {EPIC}.2\n\n## Tracks\n\n2. Form ({EPIC}.2)\n"
        made = [call[1:] for call in calls(self.bin) if call[:3] == ["gh", "pr", "create"]]
        self.assertEqual([["pr", "create", "--title=Login (lane api)", f"--body={lane_text}", "--base=main"],
                          ["pr", "create", "--title=Login", f"--body=Plan: {PLAN}\nBeads: {EPIC}.2\n", "--base=main"]],
                         made)
        self.assertNotEqual("", git(self.root, "ls-remote", "--heads", str(self.remotes["services/api"]),
                                    "feat/login-api"))
        self.assertNotEqual("", git(self.root, "ls-remote", "--heads", str(self.tmp / "origin.git"), "feat/login"))
        self.assertEqual("", git(self.root, "ls-remote", "--heads", str(self.remotes["apps/web"])))
        names = [step["name"] for step in payload["steps"]]
        self.assertLess(names.index("lane pull request"), names.index("parent pull request"))
        self.assertEqual(f"{APPROVAL}\n{APPROVAL}", self.step(payload, "handoff")["detail"])
        self.assertNotIn(STEWARD, json.dumps(payload))
        self.assertEqual(before, self.statuses())

    def test_team_workspace_pr_body_file_and_title_apply_to_the_lane(self):
        body = self.tmp / "body.md"
        body.write_text("Why\n", encoding="utf-8")
        code, payload = self.team("pr", "--lane", "api", "--body-file", str(body), "--title", "API lane")
        self.assertEqual(0, code, payload)
        made = [call[1:] for call in calls(self.bin) if call[:3] == ["gh", "pr", "create"]]
        self.assertEqual([["pr", "create", "--title=API lane", "--body=Why\n", "--base=main"],
                          ["pr", "create", "--title=Login", f"--body=Plan: {PLAN}\nBeads: {EPIC}.2\n", "--base=main"]],
                         made)

    def test_team_workspace_pr_failure_lists_only_applied_parts(self):
        self.write_config(SUITE + WORKSPACE.replace("      shape: backend\n",
                                                    "      shape: backend\n      verify: {checks: {test: 'false'}}\n")
                          + TEAM.format(host="github"))
        self.commit("chore: a failing suite in services/api")
        code, payload = self.team("pr", "--lane", "api")
        self.assertEqual(1, code, payload)
        self.assertEqual("lane pull request", payload["steps"][-1]["name"])
        self.assertEqual([], payload["done"])
        with mock.patch("workflow_core.team_host.merged_with_text", return_value=[]), \
                mock.patch("workflow_core.team_host.pr_for_branch", return_value=None):
            code, out, _ = self.ship("pr", "--lane", "api")
        self.assertEqual(1, code, out)
        self.assertIn("done: none", out)

    def test_team_workspace_pr_defers_the_archive_while_other_lanes_have_requirements_left(self):
        self.write_config(SUITE + WORKSPACE + TEAM.format(host="github") + "artifacts:\n  layout: sdd\n")
        self.write("docs/changes/ep-lockout/01-proposal.md", f"# Lockout\n\nEpic: {EPIC}\n")
        self.commit("chore: SDD layout and the open change")
        self.task("update", f"{EPIC}.1", "--add-label", "req:REQ-AUTH-001")
        self.task("update", f"{EPIC}.2", "--add-label", "req:REQ-AUTH-002")
        seen: list[str] = []

        def specs_main(argv):
            seen.append(argv[0])
            print(json.dumps({"findings": [], "missing": ["REQ-AUTH-001"] if argv[0] == "trace" else []}))
            return 1 if argv[0] == "trace" else 0

        with mock.patch("workflow_core.specs_cli.main", specs_main):
            code, payload = self.team("pr", "--lane", "api")
        self.assertEqual(0, code, payload)
        step = self.step(payload, "archive")
        self.assertEqual("skipped", step["status"], payload)
        self.assertIn("left to other lanes: REQ-AUTH-001", step["detail"])
        self.assertIn(f"gin specs archive --change {EPIC}", step["next"])
        self.assertIn("archive ep-lockout deferred", self.step(payload, "pending")["detail"])
        self.assertNotIn("archive", seen)
        self.assertNotEqual(f"docs(specs): archive {EPIC}", git(self.root, "log", "-1", "--format=%s"))

    def parent_lane(self) -> tuple[Path, str]:
        """Lane docs in the parent (`Repo: .`, track 4, `ep.4` closed) with its worktree and one commit."""
        self.task("create", "--parent", EPIC, "--title", "Docs")
        self.task("update", f"{EPIC}.4", "--description", f"Plan: {PLAN}, Track 4\nLane: docs\nRepo: .")
        self.task("close", f"{EPIC}.4", "--reason", "done")
        git(self.root, "branch", "feat/login-docs", "main")
        lane = worktrees.checkout(self.root, f"{EPIC}-docs", "feat/login-docs")
        self.write("docs/x.md", "# x\n", lane)
        self.commit("docs: x", lane)
        git(lane, "push", "-q", "-u", "origin", "feat/login-docs")  # a lane pushes its branch after each track
        return lane, git(self.root, "rev-parse", "feat/login-docs")

    def merge_into(self, base: str, branch: str) -> str:
        git(self.root, "checkout", "-q", base)
        git(self.root, "merge", "--no-ff", "-q", "-m", "Merge pull request #7", branch)
        merged = git(self.root, "rev-parse", "HEAD")
        if base == "main":
            git(self.root, "push", "-q", "origin", "main")  # the host merged it: origin holds the merge
        git(self.root, "checkout", "-q", "feat/login")
        return merged

    def test_team_workspace_close_of_a_parent_lane_keeps_the_parent_on_its_branch(self):
        lane, tip = self.parent_lane()
        merged = self.merge_into("main", "feat/login-docs")
        code, payload = self.team("close", "--lane", "docs", found=pull_request("merged", merged, tip))
        self.assertEqual(0, code, payload)
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))
        self.assertFalse(lane.exists())
        self.assertEqual("", git(self.root, "branch", "--list", "feat/login-docs"))

    def test_team_workspace_parent_lane_honours_base(self):
        _, tip = self.parent_lane()
        git(self.root, "branch", "release", "main")
        merged = self.merge_into("release", "feat/login-docs")
        found = pull_request("merged", merged, tip)
        code, payload = self.team("close", "--lane", "docs", found=found)
        self.assertEqual(1, code, payload)
        self.assertIn("is not on main", payload["steps"][-1]["detail"])
        code, payload = self.team("close", "--lane", "docs", "--base", "release", found=found)
        self.assertEqual(0, code, payload)
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))

    def test_team_workspace_pr_needs_the_lane_worktree(self):
        git(self.api, "worktree", "remove", str(self.lane))
        code, payload = self.team("pr", "--lane", "api")
        self.assertEqual(1, code, payload)
        step = payload["steps"][-1]
        self.assertIn("lane: no worktree of feat/login-api", step["detail"])
        self.assertIn(f"gin team claim {EPIC}.2", step["next"])
        self.assertEqual("", git(self.root, "ls-remote", "--heads", str(self.tmp / "origin.git"), "feat/login"))

    def merge_the_lane(self) -> team_host.PrInfo:
        git(self.api, "merge", "--no-ff", "-q", "-m", "Merge pull request #2", "feat/login-api")
        return pull_request("merged", git(self.api, "rev-parse", "HEAD"), git(self.api, "rev-parse", "feat/login-api"))

    def test_team_workspace_close_does_the_members_part_only(self):
        self.task("reopen", f"{EPIC}.1")  # lane web still works
        self.task("create", "--parent", EPIC, "--title", "Spike", "--labels", "prep")
        found = self.merge_the_lane()
        code, payload = self.team("close", "--lane", "api", found=found)
        self.assertEqual(0, code, payload)
        self.assertEqual({EPIC: "open", f"{EPIC}.1": "open", f"{EPIC}.2": "closed", f"{EPIC}.3": "open"},
                         self.statuses())
        self.assertEqual("open", self.bead(f"{EPIC}.4")["status"])
        self.assertTrue(self.lane.is_dir())
        self.assertNotEqual("", git(self.api, "branch", "--list", "feat/login-api"))
        self.assertIn(f"stays open for gin team complete {EPIC}", self.step(payload, "close out")["detail"])
        self.task("close", f"{EPIC}.3", "--reason", "done")
        code, payload = self.team("close", "--lane", "api", found=found)
        self.assertEqual(0, code, payload)
        self.assertFalse(self.lane.exists())
        self.assertEqual("", git(self.api, "branch", "--list", "feat/login-api"))
        self.assertEqual("open", self.bead(EPIC)["status"])
        self.assertEqual("feat/login", git(self.root, "branch", "--show-current"))

    def test_team_workspace_close_names_the_lane_branch_cleanup_left(self):
        self.task("close", f"{EPIC}.3", "--reason", "done")
        tip = git(self.api, "rev-parse", "feat/login-api")
        git(self.api, "merge", "--squash", "-q", "feat/login-api")
        git(self.api, "commit", "-q", "-m", "feat: api (#2)")
        found = pull_request("merged", git(self.api, "rev-parse", "HEAD"), tip)
        code, payload = self.team("close", "--lane", "api", found=found)
        self.assertEqual(0, code, payload)
        step = self.step(payload, "lane close")
        self.assertEqual("warn", step["status"])
        self.assertIn("left feat/login-api", step["detail"])
        self.assertEqual("git branch -D feat/login-api", step["next"])

    def test_team_workspace_refuses_merge_and_discard(self):
        for argv, needle in ((("merge", "--lane", "api"), "next: gin ship pr --lane <name>"),
                             (("discard", "--confirm", "discard", "--lane", "api"), "gin worktree cleanup --repository")):
            with self.subTest(argv=argv):
                code, out, err = self.ship(*argv)
                self.assertEqual(2, code, out + err)
                self.assertIn(f"gin ship {argv[0]} does not handle team mode in a workspace", err)
                self.assertIn(needle, err)
        self.assertTrue(self.lane.is_dir())
        self.assertEqual("open", self.bead(EPIC)["status"])


class TestSdd(WorkspaceCase):
    def test_sdd_trace_refs_for_unmerged_lanes(self):
        self.write_config(SUITE + WORKSPACE + TEAM.format(host="github") + "artifacts:\n  layout: sdd\n")
        self.commit("chore: team mode, SDD layout")
        for bead, (number, lane, path) in {f"{EPIC}.1": (1, "web", "apps/web"),
                                           f"{EPIC}.2": (2, "api", "services/api")}.items():
            self.task("update", bead, "--description", f"Plan: {PLAN}, Track {number}\nLane: {lane}\nRepo: {path}")
            root = self.children[path]
            git(root, "branch", f"feat/login-{lane}", f"feat/login-t{number}")
        git(self.children["apps/web"], "merge", "-q", "--ff-only", "feat/login-web")  # lane web has merged
        seen: list[list[str]] = []

        def specs_main(argv):
            seen.append(list(argv))
            print(json.dumps({"findings": [], "missing": []}))
            return 0

        with mock.patch("workflow_core.specs_cli.main", specs_main), \
                mock.patch("workflow_core.team_host.merged_with_text", return_value=[]):
            code, payload = self.check_json("--lane", "api")
        self.assertEqual(0, code, payload)
        trace = next(argv for argv in seen if argv[0] == "trace")
        self.assertIn("services/api=feat/login-api", trace)
        self.assertEqual("--ref", trace[trace.index("services/api=feat/login-api") - 1])
        self.assertFalse([item for item in trace if item.startswith("apps/web=")])
        lint = next(argv for argv in seen if argv[0] == "lint")
        self.assertNotIn("--ref", lint)

    def lane_sdd(self, missing: list[str], labels: bool = True) -> tuple[int, dict]:
        """`gin ship check --lane api` where lane web's track names REQ-AUTH-001 and lane api's REQ-AUTH-002 in
        `req:` labels, and `specs trace` reports `missing`."""
        self.write_config(SUITE + WORKSPACE + TEAM.format(host="github") + "artifacts:\n  layout: sdd\n")
        self.commit("chore: team mode, SDD layout")
        for bead, (number, lane, path, req) in {f"{EPIC}.1": (1, "web", "apps/web", "REQ-AUTH-001"),
                                                f"{EPIC}.2": (2, "api", "services/api", "REQ-AUTH-002")}.items():
            self.task("update", bead, "--description", f"Plan: {PLAN}, Track {number}\nLane: {lane}\nRepo: {path}",
                      *(("--add-label", f"req:{req}") if labels else ()))

        def specs_main(argv):
            print(json.dumps({"findings": [], "missing": missing if argv[0] == "trace" else []}))
            return 1 if argv[0] == "trace" and missing else 0

        with mock.patch("workflow_core.specs_cli.main", specs_main), \
                mock.patch("workflow_core.team_host.merged_with_text", return_value=[]):
            return self.check_json("--lane", "api")

    def test_sdd_lane_passes_with_requirements_of_other_lanes_missing(self):
        code, payload = self.lane_sdd(["REQ-AUTH-001"])
        step = self.step(payload, "sdd")
        self.assertEqual("ok", step["status"], payload)
        self.assertIn("left to other lanes: REQ-AUTH-001", step["detail"])
        self.assertEqual(0, code, payload)

    def test_sdd_lane_fails_only_on_its_own_requirements(self):
        code, payload = self.lane_sdd(["REQ-AUTH-001", "REQ-AUTH-002"])
        step = self.step(payload, "sdd")
        self.assertEqual("failed", step["status"], payload)
        self.assertEqual("no test or code names REQ-AUTH-002", step["cause"])
        self.assertIn("left to other lanes: REQ-AUTH-001", step["detail"])
        self.assertEqual(1, code, payload)

    def test_sdd_lane_fails_on_a_requirement_no_track_names(self):
        code, payload = self.lane_sdd(["REQ-AUTH-001", "REQ-AUTH-009"])
        step = self.step(payload, "sdd")
        self.assertEqual("failed", step["status"], payload)
        self.assertEqual("no test or code names REQ-AUTH-009", step["cause"])
        self.assertIn("left to other lanes: REQ-AUTH-001", step["detail"])

    def test_sdd_lane_without_requirement_labels_traces_the_whole_change(self):
        code, payload = self.lane_sdd(["REQ-AUTH-001"], labels=False)
        step = self.step(payload, "sdd")
        self.assertEqual("failed", step["status"], payload)
        self.assertEqual("no test or code names REQ-AUTH-001", step["cause"])


class TestSddArchivePlace(ShipPrCase):
    config = SUITE + "artifacts:\n  layout: sdd\nproject:\n  rigor: easy\n"

    def test_sdd_archive_runs_at_the_start_of_pr_not_in_check(self):
        self.sdd_change(covered=True)
        head = git(self.root, "rev-parse", "HEAD")
        code, payload = self.check_json()
        self.assertEqual(0, code, payload)
        self.assertEqual(head, git(self.root, "rev-parse", "HEAD"))
        self.assertIn("archive ep-lockout", self.step(payload, "pending")["detail"])
        code, payload = self.pr_json()
        self.assertEqual(0, code, payload)
        names = [step["name"] for step in payload["steps"]]
        self.assertLess(names.index("archive"), names.index("push"))
        self.assertEqual(f"docs(specs): archive {EPIC}", git(self.root, "log", "-1", "--format=%s"))
        self.assertTrue(self.pushed().startswith(git(self.root, "rev-parse", "HEAD")))
