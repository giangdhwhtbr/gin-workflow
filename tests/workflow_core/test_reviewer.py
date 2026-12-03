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


if __name__ == "__main__":
    unittest.main()
