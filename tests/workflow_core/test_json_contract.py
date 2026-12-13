"""The key tables of `docs/reference/json.md` (and its Vietnamese twin) match the JSON the commands print."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from team_fixtures import TEAM, calls, fake_cli, gh_pr, git, init_beads, make_team_repo, path_with, write  # noqa: E402
from team_fixtures import run_cli_in_process as run_cli  # noqa: E402
import test_milestone_cli  # noqa: E402  (its test classes are used as fixture helpers, not imported by name)
import test_team_pending  # noqa: E402
from test_milestone_cli import TEAM_TEXT  # noqa: E402
from test_team_pending import EPIC, TRACK, PR_SPEC, PR_TRACK, SPEC_PATH  # noqa: E402
from tests.workflow_core.test_workspace import make_workspace  # noqa: E402
from workflow_core.events import WorkflowEvent, WorkflowEventStore  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "docs/reference/json.md"
PAGE_VI = ROOT / "docs/reference/json.vi.md"
COMMANDS = ("gin state --format json", "gin milestone list --json", "gin milestone show --json",
            "gin team check --format json", "gin team pending --format json", "gin team whoami --format json",
            "gin team ready --format json")
HEADING = re.compile(r"^## `([^`]+)`\s*$")
ROW = re.compile(r"^\| `([^`]+)` \|")
PR = "https://github.com/org/app/pull/7"


def documented(page: Path) -> dict[str, set[str]]:
    """Command heading -> the key paths in the first cell of the table rows under it."""
    found: dict[str, set[str]] = {}
    section: set[str] | None = None
    for line in page.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = HEADING.match(line)
            section = found.setdefault(heading.group(1), set()) if heading else None
        elif section is not None and (row := ROW.match(line)):
            section.add(row.group(1))
    return found


def key_paths(value: Any, open_maps: frozenset[str], prefix: str = "") -> set[str]:
    """The path of every key of every object in `value`: keys joined with `.`, list items marked `[]`. A map whose
    `<path>.*` row is in `open_maps` is not entered; it gives `<path>.*` when it has any key."""
    paths: set[str] = set()
    if isinstance(value, dict):
        if prefix and f"{prefix}.*" in open_maps:
            return {f"{prefix}.*"} if value else set()
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else key
            paths.add(path)
            paths |= key_paths(item, open_maps, path)
    elif isinstance(value, list):
        for item in value:
            paths |= key_paths(item, open_maps, f"{prefix}[]")
    return paths


def differences(rows: set[str], payloads: list[Any]) -> tuple[set[str], set[str]]:
    """(rows no payload prints, payload keys without a row)."""
    open_maps = frozenset(row for row in rows if row.endswith(".*"))
    printed = set().union(*(key_paths(payload, open_maps) for payload in payloads))
    return rows - printed, printed - rows


def loads(done) -> Any:
    assert done.stdout.strip(), done.stderr
    return json.loads(done.stdout)


def state_payloads() -> list[dict]:
    """`gin state`: a solo repository with a harness, a team repository, and a workspace child."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        solo = base / "solo"
        solo.mkdir()
        git(solo, "init", "-q", "-b", "main")
        write(solo, ".agent-workflow/config.yaml",
              "schema_version: '2.9'\nharness: claude\nverify:\n  checks:\n    lint: l\n    typecheck: y\n"
              "    test: t\n    build: b\n    e2e: e\n")
        store = WorkflowEventStore(solo / ".agent-workflow/runtime/events.jsonl")
        for kind, task, payload, actor in (
                ("quick.completed", None, {"evidence": "fix typo"}, None),
                ("review.waived", "t-1", {"reason": "docs only"}, "an"),
                ("session.bound", None, {"session_id": "s-1"}, None)):
            store.append(WorkflowEvent.create(event_type=kind, workflow_id="default-workflow", task_id=task,
                                              payload=payload, actor=actor, timestamp="2026-11-01T00:00:00Z"))
        team = make_team_repo(base / "team", team=TEAM_TEXT)
        workspace = make_workspace(base) / "services/api"
        return [loads(run_cli(root, "state", "--format", "json")) for root in (solo, team, workspace)]


def pending_payloads(case) -> list[dict]:
    """`gin team pending` on a `PendingCase`: a gate row with a missing approval, a track row, and a failed row."""
    case.bd(EPIC, TRACK)
    case.branches.update({"spec/good": {SPEC_PATH: "Epic: e-1\n"}, "spec/down": {}})
    case.gh(("spec/good", gh_pr(PR_SPEC, state="OPEN", files=[SPEC_PATH])),
            ("feat/login-t2", gh_pr(PR_TRACK, state="OPEN", author="em-dev", files=["web/login.tsx"],
                                    reviews=[("binh-dev", "APPROVED", "c1")])),
            extra=({"argv": ["pr", "list", "--head", "spec/down"], "exit": 1, "stderr": "HTTP 502"},))
    return [loads(run_cli(case.root, "team", "pending", "--format", "json", env=case.env))]


def team_payloads() -> list[list[dict]]:
    """`gin team check` (rejected and accepted ship), `gin team whoami`, and `gin team pending`."""
    with tempfile.TemporaryDirectory() as tmp:
        root = make_team_repo(Path(tmp) / "repo")
        git(root, "commit", "-q", "--allow-empty", "-m", "feat: x")
        head = git(root, "rev-parse", "HEAD").strip()
        env = path_with(Path(tmp) / "bin")
        checks = []
        for reviews in ([], [("dung-qe", "APPROVED", head)]):
            fake_cli(Path(tmp) / "bin", "gh", [{"argv": ["pr", "view", PR],
                                                "stdout": gh_pr(state="OPEN", head=head, reviews=reviews)}])
            checks.append(loads(run_cli(root, "team", "check", PR, "--gate", "ship", "--format", "json", env=env)))
        whoami = [loads(run_cli(root, "team", "whoami", "--format", "json"))]
    case = test_team_pending.PendingCase("pending")  # any existing method name will do; no test method runs
    case.setUp()
    try:
        pending = pending_payloads(case)
    finally:
        case.doCleanups()
    return [checks, whoami, pending]


def milestone_payloads() -> dict[str, list]:
    """`gin milestone list` and `show` against a real bd, on the seed of the milestone tests."""
    case = test_milestone_cli.MilestoneCliTests("seed")
    case.setUpClass()
    try:
        case.setUp()
        try:
            def run(*argv: str) -> Any:
                code, out, err = case.run_cli(*argv)
                assert code == 0, err
                return json.loads(out)

            case.seed()
            case.bd("create", "M2", "--id", "t-m2", "--type", "milestone",
                    "--metadata", '{"start":"2026-11-09","end":"2026-11-13"}')
            case.bd("create", "Outside", "--id", "t-x", "--type", "epic", "--estimate", "480")
            case.bd("update", "t-x", "--parent", "t-m2")
            case.bd("dep", "add", "t-a", "t-x")
            case.bd("update", "t-a", "--set-metadata", "points=3", "--set-metadata", "points_reason=known work")
            case.bd("update", "t-m1", "--set-metadata", "away=" + json.dumps({"an@corp.com": ["2026-11-03"]}),
                    "--set-metadata", "kickoff=2026-11-02", "--set-metadata", "committed_points=3")
            case.bd("update", "t-a", "--add-label", "roadmap")
            case.bd("update", "t-b", "--add-label", "roadmap")
            case.bd("create", "Bug", "--id", "t-bug", "--type", "bug")
            case.bd("dep", "add", "t-bug", "t-a", "--type", "discovered-from")
            case.epic("t-s", "Spilled", "t-m1")
            assert case.run_cli("move", "t-s", "--to", "t-m2")[0] == 0  # moved out after the kickoff, so `moved_out` has a row
            return {"gin milestone list --json": [run("list", "--json")],
                    "gin milestone show --json": [run("show", "t-m1", "--json")]}
        finally:
            case.doCleanups()
    finally:
        case.tearDownClass()


def ready_payloads() -> list[dict]:
    """`gin team ready`: one ready bead and one whose claim expired."""
    from test_team_beads import bd, claim_meta, create

    with tempfile.TemporaryDirectory() as tmp:
        root = make_team_repo(Path(tmp) / "repo")
        git(root, "commit", "-q", "--allow-empty", "-m", "base")
        init_beads(root)
        create(root, "mine", "area:backend", "track:1")
        held = create(root, "held", "area:backend")
        bd(root, "update", held, "--claim", actor="em@corp.com")
        claim_meta(root, held, "em@corp.com", "2000-01-01T00:00:00Z")
        return [loads(run_cli(root, "team", "ready", "--format", "json"))]


class JsonContractTests(unittest.TestCase):
    def test_documented_keys_equal_the_output_keys(self):
        checks, whoami, pending = team_payloads()
        outputs = {"gin state --format json": state_payloads(), "gin team check --format json": checks,
                   "gin team whoami --format json": whoami, "gin team pending --format json": pending}
        rows = documented(PAGE)
        needs_bd = ("gin milestone list --json", "gin milestone show --json", "gin team ready --format json")
        if shutil.which("bd"):
            outputs.update(milestone_payloads())
            outputs["gin team ready --format json"] = ready_payloads()
        else:
            for command in needs_bd:
                with self.subTest(command):
                    self.skipTest("bd is not installed")
        for command, payloads in outputs.items():
            with self.subTest(command):
                unprinted, undocumented = differences(rows.get(command, set()), payloads)
                self.assertEqual((set(), set()), (unprinted, undocumented),
                                 f"{command}: rows no output prints, then output keys without a row")

    def test_every_command_section_exists(self):
        for page in (PAGE, PAGE_VI):
            with self.subTest(page.name):
                found = documented(page)
                self.assertEqual(set(COMMANDS), set(found))
                for command in COMMANDS:
                    self.assertTrue(found[command], f"{command} has no rows")

    def test_the_vietnamese_page_lists_the_same_keys(self):
        self.assertEqual(documented(PAGE), documented(PAGE_VI))

    def test_page_states_the_rule(self):
        text = " ".join(PAGE.read_text(encoding="utf-8").split())
        self.assertIn("Keys are added and never renamed or removed", text)

    def test_key_paths_marks_lists_and_stops_at_open_maps(self):
        value = {"a": {"b": 1}, "rows": [{"id": 1, "tags": ["x"]}, {"id": 2, "more": {"k": 1}}],
                 "away": {"an@corp.com": ["d"]}, "none": {}}
        self.assertEqual({"a", "a.b", "rows", "rows[].id", "rows[].tags", "rows[].more", "rows[].more.k", "away",
                          "away.*", "none"}, key_paths(value, frozenset({"away.*", "none.*"})))
        self.assertEqual({"rows", "rows[].*"}, key_paths({"rows": [{"x": 1}, {"y": 2}]}, frozenset({"rows[].*"})))

    def test_an_undocumented_key_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "json.md"
            page.write_text("## `gin x --json`\n\n| Key | Type | Meaning |\n|---|---|---|\n| `a` | string | one |\n",
                            encoding="utf-8")
            unprinted, undocumented = differences(documented(page)["gin x --json"], [{"a": "1", "b": 2}])
        self.assertEqual((set(), {"b"}), (unprinted, undocumented))

    def test_a_documented_key_absent_from_the_output_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "json.md"
            page.write_text("## `gin x --json`\n\n| Key | Type | Meaning |\n|---|---|---|\n| `a` | string | one |\n"
                            "| `gone` | string | no output prints it |\n\n## Next\n\n| `late` | x | y |\n",
                            encoding="utf-8")
            unprinted, undocumented = differences(documented(page)["gin x --json"], [{"a": "1"}])
        self.assertEqual(({"gone"}, set()), (unprinted, undocumented))


if __name__ == "__main__":
    unittest.main()
