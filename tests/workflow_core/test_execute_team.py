"""`gin execute prepare` and `close` in team mode (US-5): the run takes the tracks of the lane the member claimed, in
the lane worktree, each with an agent review, one after another; `close` names the push of the lane branch and opens
no pull request. Each test runs in a copy of a team repository and its bare origin that `gin orchestrate` set up once
per class on Beads; every test needs a real tracker and carries the `bd` skip guard."""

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

sys.path.insert(0, str(Path(__file__).resolve().parent))

from team_fixtures import TEAM, fake_cli, git, init_beads  # noqa: E402
from test_orchestrate_team import CLI, ENV, ROLES, SPEC, SPEC_PATH, track  # noqa: E402
from workflow_core import executables, team_beads, team_host  # noqa: E402
from workflow_core.cli import main as cli_main  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402
from workflow_core.lifecycle_cli import _recorded_epic  # noqa: E402

WORKFLOW = "demo"
PLAN_PATH = ".planning/plans/2026-11-29-demo.md"
PR_URL = "https://github.com/org/app/pull/7"
RESULTS = f".agent-workflow/runtime/execute/{WORKFLOW}.results.json"
RUN_FILE = f".agent-workflow/runtime/execute/{WORKFLOW}.run.json"
ME = "binh@corp.com"


def lane_track(number: int, title: str, path: str, *, lane: str = "api", owner: str = ME, area: str = "backend",
               depends: str = "none", model: str = "sonnet", effort: str = "medium") -> str:
    text = track(number, title, lane=lane, owner=owner, area=area, path=path, dependencies=depends)
    return text.replace("`sonnet`", f"`{model}`").replace("`medium`", f"`{effort}`")


TRACKS = [
    lane_track(1, "API", "services/auth/login.py"),
    lane_track(2, "API notes", "services/auth/README.md"),
    lane_track(3, "Tiny", "services/auth/tiny.py", model="haiku", effort="low"),
    lane_track(4, "Form", "web/login.tsx", lane="web", owner="chi@corp.com", area="frontend"),
    lane_track(5, "After form", "services/auth/after.py", depends="Track 4"),
    lane_track(6, "Ops", "services/ops.py", lane="ops"),
]


def plan_text() -> str:
    return f"# Plan: Demo\n\nSpec: `{SPEC_PATH}`\n\n## Tasks\n\n" + "\n".join(TRACKS) + "\n## Integration\n"


def bd(root: Path, *argv: str) -> str:
    return subprocess.run(["bd", *argv], cwd=root, check=True, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60).stdout


def make_template(base: Path) -> Path:
    """A team repository on Beads with an orchestrated epic, and its bare origin `base/origin.git`."""
    origin, root = base / "origin.git", base / "repo"
    git(base, "init", "-q", "--bare", "-b", "main", str(origin))
    (root / ".claude").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", ME)
    git(root, "config", "user.name", "t")
    git(root, "commit", "-q", "--allow-empty", "-m", "init")
    git(root, "remote", "add", "origin", str(origin))
    done = subprocess.run([sys.executable, str(CLI), "setup", "init", "--harness", "claude", "--non-interactive",
                           "--approve", "--set", "providers.task_tracking=beads"], cwd=root, env=ENV, text=True,
                          capture_output=True)
    assert done.returncode == 0, done.stdout + done.stderr
    config = root / ".agent-workflow/config.yaml"
    team = TEAM.format(host="github")
    # beads_sync lets one run create the tracks of every owner; it is taken out again after orchestrate
    config.write_text(config.read_text(encoding="utf-8") + ROLES + "project:\n  worktree: never\n" + team
                      + "  beads_sync: {remote: x}\n", encoding="utf-8")
    (root / SPEC_PATH).parent.mkdir(parents=True)
    (root / SPEC_PATH).write_text(SPEC, encoding="utf-8")
    (root / PLAN_PATH).parent.mkdir(parents=True)
    (root / PLAN_PATH).write_text(plan_text(), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "plan")
    git(root, "push", "-q", "origin", "main")
    init_beads(root)
    store = WorkflowEventStore(root / ".agent-workflow/runtime/events.jsonl")
    store.append(WorkflowEvent.create(
        event_type="approval.recorded", workflow_id=WORKFLOW, actor=ME,
        payload={"action": "plan_approved", "decision": {"status": "approved"}, "evidence": PR_URL,
                 "pr_url": PR_URL, "merge_commit": "m" * 40, "approvers": []},
        idempotency_key=f"{WORKFLOW}:plan-approved:{PR_URL}"))
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = cli_main(["orchestrate", "--plan", PLAN_PATH, "--workflow-id", WORKFLOW, "--actor", ME,
                         "--repository", str(root)])
    assert code == 0, out.getvalue()
    config.write_text(config.read_text(encoding="utf-8").replace("  beads_sync: {remote: x}\n", ""), encoding="utf-8")
    return root


@unittest.skipUnless(shutil.which("bd"), "bd is not installed")
class TeamBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._templates = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._templates.cleanup)
        cls.template = make_template(Path(cls._templates.name).resolve())

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name).resolve()
        shutil.copytree(self.template.parent, self.base, symlinks=True, dirs_exist_ok=True)
        self.root = self.base / "repo"
        git(self.root, "remote", "set-url", "origin", str(self.base / "origin.git"))
        self.bin = self.base / "bin"
        fake_cli(self.bin, "gh", [{"argv": ["pr", "list"], "stdout": []}])
        local = self.root / ".agent-workflow/executables.local.yaml"  # setup init records the real gh
        if local.is_file():
            local.write_text("".join(line for line in local.read_text(encoding="utf-8").splitlines(keepends=True)
                                     if not line.strip().startswith("gh:")), encoding="utf-8")
        claude = self.base / "claude-config"
        claude.mkdir()
        environment = {key: value for key, value in os.environ.items() if key != "CLAUDE_CODE_DISABLE_WORKFLOWS"}
        patcher = mock.patch.dict(os.environ, {**environment, "CLAUDE_CONFIG_DIR": str(claude),
                                               "PATH": f"{self.bin}{os.pathsep}{environment.get('PATH', '')}"},
                                  clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        executables.clear_cache()
        self.addCleanup(executables.clear_cache)
        self.epic = _recorded_epic(self.events(), WORKFLOW)
        children = json.loads(bd(self.root, "list", "--parent", self.epic, "--all", "--limit", "0", "--json"))
        self.ids = {int(child["description"].split(", Track ")[1].split()[0]): child["id"] for child in children
                    if ", Track " in child.get("description", "")}
        (self.placeholder,) = [row["id"] for row in json.loads(bd(self.root, "list", "--all", "--limit", "0", "--json"))
                               if row["title"] == f"external: {PLAN_PATH}#4"]

    # helpers

    def events(self) -> list[WorkflowEvent]:
        return WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").read_all()

    def show(self, number: int) -> dict:
        data = json.loads(bd(self.root, "show", self.ids[number], "--json"))
        return data[0] if isinstance(data, list) else data

    def claim(self, number: int) -> dict:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["team", "claim", self.ids[number], "--format", "json", "--repository", str(self.root)])
        self.assertEqual(0, code, out.getvalue())
        return json.loads(out.getvalue())

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), contextlib.chdir(self.root):
            code = cli_main(["execute", *argv, "--repository", str(self.root)])
        return code, out.getvalue(), err.getvalue()

    def prepare(self, *argv: str) -> tuple[int, dict | None, str]:
        code, out, err = self.run_cli("prepare", "--workflow-id", WORKFLOW, "--json", *argv)
        return code, (json.loads(out) if out.strip() else None), err

    def ready(self, *argv: str) -> dict:
        code, payload, err = self.prepare(*argv)
        self.assertEqual((0, "ready"), (code, (payload or {}).get("status")), f"{payload} {err}")
        return payload

    def numbers(self, payload: dict) -> dict[int, dict]:
        by_id = {bead: number for number, bead in self.ids.items()}
        return {by_id[entry["id"]]: entry for entry in payload["tracks"]}

    def left(self, payload: dict) -> dict[int, dict]:
        by_id = {bead: number for number, bead in self.ids.items()}
        return {by_id[item["id"]]: item for item in payload["left"]}

    def config(self, text: str) -> None:
        path = self.root / ".agent-workflow/config.yaml"
        path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")

    def snapshot(self) -> tuple:
        rows = json.loads(bd(self.root, "list", "--all", "--limit", "0", "--json"))
        return (sorted((row["id"], row["status"], row.get("assignee"), json.dumps(row.get("metadata"), sort_keys=True))
                       for row in rows), len(self.events()), (self.root / RUN_FILE).exists())

    # close helpers

    def commit(self, worktree: Path, name: str) -> str:
        path = worktree / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding="utf-8")
        git(worktree, "add", name)
        git(worktree, "commit", "-q", "-m", name)
        return git(worktree, "rev-parse", "--short", "HEAD").strip()

    def approve(self, number: int, head: str) -> None:
        bead = self.ids[number]
        WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl").append(WorkflowEvent.create(
            event_type="review.completed", workflow_id=WORKFLOW, task_id=bead,
            payload={"task_id": bead, "scope": "track", "mode": "independent", "spec": "approved", "code": "approved",
                     "cycle": 1, "actor": "reviewer:claude:session-1", "head": head},
            idempotency_key=f"{bead}:review:{head}"))

    def entry(self, number: int, state: str = "approved", commits: tuple[str, ...] = (), **fields) -> dict:
        return {"id": self.ids[number], "state": state, "commits": list(commits),
                "tests": [{"command": "pytest -q", "status": "passed"}], "question": None, "blocker": None,
                "cause": None, "open_findings": [], "learn": [],
                "review": {"mode": None, "spec": None, "code": None, "cycles": 0, "actor": None}, **fields}

    def close(self, *entries: dict) -> tuple[int, dict]:
        path = self.root / RESULTS
        path.write_text(json.dumps({"workflow_id": WORKFLOW, "epic": self.epic, "tracks": list(entries)}),
                        encoding="utf-8")
        code, out, err = self.run_cli("close", "--workflow-id", WORKFLOW, "--results", RESULTS, "--json")
        try:
            return code, json.loads(out)
        except json.JSONDecodeError:
            raise AssertionError(f"no JSON (exit {code}): {out}{err}") from None


class PrepareTests(TeamBase):
    """US-5: the tracks of the claimed lane only, in the lane worktree, each reviewed by an agent."""

    def test_prepare_returns_only_the_claimed_lane(self):
        self.claim(1)
        payload = self.ready()
        self.assertEqual({1, 2, 3}, set(self.numbers(payload)))
        self.assertEqual({5}, set(self.left(payload)))  # lane api's track behind lane web; nothing of web or ops
        self.assertEqual({"member": ME, "lane": "api"}, {key: payload["team"][key] for key in ("member", "lane")})
        self.assertEqual(payload, json.loads((self.root / RUN_FILE).read_text(encoding="utf-8")))

    def test_prepare_uses_the_lane_worktree_and_branch(self):
        claimed = self.claim(1)
        payload = self.ready()
        self.assertTrue(claimed["worktree"].endswith(f".planning/worktrees/{self.epic}-api"), claimed["worktree"])
        for entry in payload["tracks"]:
            self.assertEqual((claimed["worktree"], "feat/demo-api"), (entry["worktree"], entry["branch"]))
        self.assertEqual((claimed["worktree"], "feat/demo-api"),
                         (payload["team"]["worktree"], payload["team"]["branch"]))

    def test_every_lane_track_is_reviewed_independently(self):
        self.claim(1)
        tracks = self.numbers(self.ready())
        self.assertEqual(["services/auth/README.md"], tracks[2]["files"])  # docs only
        self.assertEqual(("haiku", "low"), (tracks[3]["developer"]["model"], tracks[3]["developer"]["effort"]))
        for entry in tracks.values():
            self.assertEqual(("independent", None), (entry["review"]["mode"], entry["review"]["reason"]))

    def test_lane_run_is_never_parallel(self):
        plan = self.root / PLAN_PATH
        strategy = "```yaml\nexecution_strategy:\n  mode: direct\n  workers:\n    mode: parallel\n```\n\n"
        plan.write_text(plan.read_text(encoding="utf-8").replace("## Tasks", strategy + "## Tasks"), encoding="utf-8")
        self.claim(1)
        self.assertFalse(self.ready()["parallel"])

    def test_no_claimed_lane_names_gin_team_claim_and_writes_nothing(self):
        before = self.snapshot()
        code, payload, err = self.prepare()
        self.assertEqual((1, None), (code, payload))
        self.assertIn(f"no claimed lane in epic {self.epic}: run gin team ready, then gin team claim <bead>", err)
        self.assertEqual(before, self.snapshot())

    def test_two_claimed_lanes_need_the_lane_option(self):
        self.claim(1)
        self.claim(6)
        before = self.snapshot()
        code, payload, err = self.prepare()
        self.assertEqual((2, None), (code, payload))
        self.assertIn("api, ops", err)
        self.assertIn("--lane", err)
        self.assertEqual(before, self.snapshot())

    def test_lane_option_picks_the_lane(self):
        self.claim(1)
        self.claim(6)
        payload = self.ready("--lane", "ops")
        self.assertEqual({6}, set(self.numbers(payload)))
        self.assertEqual(("ops", "feat/demo-ops"), (payload["team"]["lane"], payload["team"]["branch"]))

    def test_stranger_exits_1(self):
        git(self.root, "config", "user.email", "nobody@corp.com")
        code, payload, err = self.prepare()
        self.assertEqual((1, None), (code, payload))
        self.assertIn("nobody@corp.com is not in team.members", err)

    def test_track_behind_another_lane_is_left(self):
        self.claim(1)
        left = self.left(self.ready())
        self.assertEqual({"reason": "open_dependency", "next": f"runs after {self.placeholder}"},
                         {key: left[5][key] for key in ("reason", "next")})
        bd(self.root, "update", self.ids[5], "--status", "in_progress")  # started by hand: late, still left
        payload = self.ready()
        self.assertNotIn(5, self.numbers(payload))
        self.assertEqual("open_dependency", self.left(payload)[5]["reason"])

    def test_missing_merge_commit_leaves_the_track(self):
        bd(self.root, "close", self.placeholder, "--reason", "merged by hand")  # no merge_commit recorded
        self.claim(1)
        payload = self.ready()
        self.assertNotIn(5, self.numbers(payload))
        self.assertEqual({"reason": "open_dependency", "next": "no merge commit recorded; run team deps"},
                         {key: self.left(payload)[5][key] for key in ("reason", "next")})

    def test_prepare_renews_the_lease(self):
        self.claim(1)
        bd(self.root, "update", self.ids[2], "--set-metadata",
           f'claim={json.dumps({"holder": ME, "expires_at": "2000-01-01T00:00:00Z"})}')
        bd(self.root, "update", self.ids[1], "--set-metadata",
           f'claim={json.dumps({"holder": ME, "expires_at": "2999-01-01T00:00:00Z"})}')
        self.ready()
        for number in (1, 2, 3):
            expires = team_beads.claim_of(self.show(number))["expires_at"]
            self.assertTrue("2000-01-01T00:00:00Z" < expires < "2999", expires)
            self.assertEqual("in_progress", self.show(number)["status"])

    def test_claim_conflict_exits_1(self):
        self.claim(1)
        held = json.dumps({"holder": "em@corp.com", "expires_at": "2999-01-01T00:00:00Z"})
        bd(self.root, "update", self.ids[2], "--assignee", "em@corp.com", "--set-metadata", f"claim={held}")
        code, payload, err = self.prepare()
        self.assertEqual((1, None), (code, payload))
        self.assertIn("claimed by em@corp.com until 2999-01-01T00:00:00Z", err)

    def host_down(self) -> None:
        fake_cli(self.bin, "gh", [{"argv": ["pr", "list"], "stderr": "network down", "exit": 1}])

    def hold(self, *numbers: int) -> None:
        store = WorkflowEventStore(self.root / ".agent-workflow/runtime/events.jsonl")
        for number in numbers:
            bead = self.ids[number]
            store.append(WorkflowEvent.create(
                event_type="execute.held", workflow_id=WORKFLOW, task_id=bead,
                payload={"task_id": bead, "state": "failed", "cause": "tests fail"},
                idempotency_key=f"{bead}:failed:tests fail"))

    def test_host_that_cannot_be_asked_is_a_warning_in_reason(self):
        self.claim(1)
        self.host_down()
        payload = self.ready()
        self.assertEqual({1, 2, 3}, set(self.numbers(payload)))
        self.assertIn("warning: cannot ask the host whether other lanes merged", payload["reason"])
        code, out, _ = self.run_cli("prepare", "--workflow-id", WORKFLOW)
        self.assertEqual(0, code)
        self.assertIn("warning: cannot ask the host whether other lanes merged", out)

    def test_host_warning_stays_in_the_nothing_ready_reason(self):
        self.claim(1)
        self.hold(1, 2, 3)
        self.host_down()
        code, payload, err = self.prepare()
        self.assertEqual((0, "nothing_ready"), (code, (payload or {}).get("status")), err)
        self.assertTrue(payload["reason"].startswith("open tracks wait on dependencies; warning: cannot ask the host"),
                        payload["reason"])

    def test_claim_note_is_a_warning_in_reason(self):
        note = "feat/demo-api has commits after its merged pull request; merge origin/main into it"
        claim = team_beads.claim
        self.claim(1)
        with mock.patch.object(team_beads, "claim", side_effect=lambda *args: {**claim(*args), "note": note}):
            payload = self.ready()
        self.assertEqual(f"warning: {note}", payload["reason"])  # once, though each of three tracks is claimed

    def test_lane_option_without_an_open_track_exits_2(self):
        self.claim(1)
        before = self.snapshot()
        code, payload, err = self.prepare("--lane", "docs")
        self.assertEqual((2, None), (code, payload))
        self.assertIn(f"lane docs has no open track in epic {self.epic}", err)
        self.assertEqual(before, self.snapshot())


class CloseTests(TeamBase):
    """US-5: `close` names the push of the lane branch, opens no pull request, and syncs Beads when shared."""

    def setUp(self):
        super().setUp()
        self.claim(1)
        self.payload = self.ready()
        self.worktree = Path(self.payload["team"]["worktree"])

    def test_close_names_the_lane_push(self):
        sha = self.commit(self.worktree, "services/auth/login.py")
        self.approve(1, sha)
        code, result = self.close(self.entry(1, commits=(sha,)))
        self.assertEqual((0, "closed"), (code, result["tracks"][0]["action"]), result)
        self.assertEqual({"worktree": str(self.worktree), "branch": "feat/demo-api",
                          "command": f"git -C {self.worktree} push -u origin feat/demo-api"}, result["push"])

    def test_close_reads_the_lane_commits_from_git_and_not_a_sibling_commit(self):
        sha = self.commit(self.worktree, "services/auth/login.py")
        self.approve(1, sha)
        self.approve(3, sha)  # track 3 of the lane committed nothing
        code, result = self.close(self.entry(1), self.entry(3))
        self.assertEqual({self.ids[1]: "closed", self.ids[3]: "refused"},
                         {item["id"]: item["action"] for item in result["tracks"]}, result)
        self.assertTrue(result["tracks"][0]["detail"].startswith(f"commits {sha}; "), result)
        self.assertTrue(result["tracks"][1]["detail"].startswith("no commit since its review base"), result)

    def test_close_without_a_closed_track_names_no_push(self):
        code, result = self.close(self.entry(1, "failed", cause="tests fail"))
        self.assertEqual((0, "left_in_progress", None), (code, result["tracks"][0]["action"], result["push"]))

    def test_close_opens_no_pull_request(self):
        sha = self.commit(self.worktree, "services/auth/login.py")
        self.approve(1, sha)
        with mock.patch.object(team_host, "_run", side_effect=AssertionError("host called")) as host:
            code, result = self.close(self.entry(1, commits=(sha,)))
        self.assertEqual(0, code, result)
        host.assert_not_called()
        self.assertNotIn("pull", json.dumps(result))

    def test_close_syncs_with_beads_sync(self):
        sha = self.commit(self.worktree, "services/auth/login.py")
        self.approve(1, sha)
        self.config("  beads_sync: {remote: x}\n")
        seen: list[str] = []  # the bead's status when sync runs: after the close
        with mock.patch.object(team_beads, "sync", side_effect=lambda root: seen.append(self.show(1)["status"])):
            code, result = self.close(self.entry(1, commits=(sha,)))
        self.assertEqual((0, "closed"), (code, result["tracks"][0]["action"]), result)
        self.assertEqual(["closed"], seen)

    def test_failed_sync_still_names_the_push_and_exits_1(self):
        sha = self.commit(self.worktree, "services/auth/login.py")
        self.approve(1, sha)
        self.config("  beads_sync: {remote: x}\n")
        with mock.patch.object(team_beads, "sync", side_effect=team_beads.SyncConflict("bd dolt push: conflict")):
            code, result = self.close(self.entry(1, commits=(sha,)))
        self.assertEqual((1, "closed"), (code, result["tracks"][0]["action"]), result)
        self.assertEqual("feat/demo-api", result["push"]["branch"])
        self.assertIn("bd dolt push: conflict", result["warning"])
        self.assertIn("run gin team sync", result["warning"])
        self.assertEqual("closed", self.show(1)["status"])

    def test_close_without_beads_sync_has_no_warning(self):
        code, result = self.close(self.entry(1, "failed", cause="tests fail"))
        self.assertEqual((0, None), (code, result["warning"]))


if __name__ == "__main__":
    unittest.main()
