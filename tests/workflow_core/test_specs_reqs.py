"""`gin specs reqs`: requirement blocks as JSON for tools built on the specs, and the `qa:` config key."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from specs_fixtures import (ADDED_BLOCK, AUTH_SPEC, LAUNCHER, commit_all, delta, make_change, make_repo,  # noqa: E402
                            write, write_activity)


def reqs(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(LAUNCHER), "specs", "reqs", "--repository", str(root),
                           "--format", "json", *args], capture_output=True, text=True)


def specs(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(LAUNCHER), "specs", *args, "--repository", str(root)],
                          capture_output=True, text=True)


class TestSpecsReqs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self.tmp.name) / "repo")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC)
        write_activity(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def payload(self, *args: str) -> dict:
        result = reqs(self.root, *args)
        self.assertEqual(0, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def test_living_blocks_with_scenarios(self):
        payload = self.payload()
        self.assertEqual("sdd", payload["layout"])
        self.assertEqual({}, payload["qa"])
        self.assertIn("tests/**", payload["test_globs"])
        first = payload["requirements"][0]
        self.assertEqual(
            {"id": "REQ-AUTH-001", "title": "Sign in with password", "capability": "auth", "section": "LIVING",
             "change": None, "epic": None, "type": "functional", "category": "", "source": "docs/specs/auth/spec.md:9",
             "reason": None,
             "scenarios": [{"title": "valid password", "given": ["a registered user"],
                            "when": ["they submit the right password"], "then": ["they are signed in"]}]},
            {key: value for key, value in first.items() if key != "hash"})
        self.assertRegex(first["hash"], "^[0-9a-f]{64}$")
        self.assertEqual(["REQ-AUTH-001", "REQ-AUTH-002"], [row["id"] for row in payload["requirements"]])

    def test_retired_entries_are_rows_with_a_reason(self):
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC + "\n## Retired\n\n### REQ-AUTH-003: Lock out\nReason: dropped in review\n")
        rows = self.payload()["requirements"]
        retired = [row for row in rows if row["id"] == "REQ-AUTH-003"]
        self.assertEqual([{"id": "REQ-AUTH-003", "section": "RETIRED", "reason": "dropped in review"}],
                         [{key: row[key] for key in ("id", "section", "reason")} for row in retired])
        self.assertEqual([None, None], [row["reason"] for row in rows if row["section"] == "LIVING"])
        make_change(self.root, spec_delta=delta(retired="### REQ-AUTH-004: X\nReason: y\n"))
        rows = self.payload("--change", "ep-1-lockout")["requirements"]
        self.assertEqual([("REQ-AUTH-004", "RETIRED", "y")],
                         [(row["id"], row["section"], row["reason"]) for row in rows if row["section"] == "RETIRED"])

    def test_rows_carry_type_and_category(self):
        nfr = ("### REQ-AUTH-004: Sign-in response time\nType: non-functional\nCategory: performance\n"
               "Measure: p95 below 300 ms\nThe system SHALL answer within 300 ms.\n")
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC.rstrip("\n") + "\n\n" + nfr)
        rows = {row["id"]: row for row in self.payload()["requirements"]}
        self.assertEqual(("non-functional", "performance"),
                         (rows["REQ-AUTH-004"]["type"], rows["REQ-AUTH-004"]["category"]))
        self.assertEqual(("functional", ""), (rows["REQ-AUTH-001"]["type"], rows["REQ-AUTH-001"]["category"]))

    def test_change_rows_carry_the_epic_of_their_proposal(self):
        make_change(self.root, spec_delta=delta(added=ADDED_BLOCK))
        make_change(self.root, "ep-2-audit", epic="ep-2", spec_delta=delta(added=ADDED_BLOCK.replace("003", "004")))
        proposal = self.root / "docs/changes/ep-2-audit/01-proposal.md"
        proposal.write_text(proposal.read_text(encoding="utf-8").replace("Epic: ep-2\n", ""), encoding="utf-8")
        rows = {row["id"]: row["epic"] for row in self.payload()["requirements"]}
        self.assertEqual({"REQ-AUTH-001": None, "REQ-AUTH-002": None, "REQ-AUTH-003": "ep-1", "REQ-AUTH-004": None},
                         rows)

    def test_and_bullets_continue_the_previous_step(self):
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC.replace(
            "- THEN they are signed in", "- THEN they are signed in\n- AND they see the dashboard"))
        scenario = self.payload()["requirements"][0]["scenarios"][0]
        self.assertEqual(["they are signed in", "they see the dashboard"], scenario["then"])

    def test_open_changes_follow_living_and_archive_is_skipped(self):
        modified = AUTH_SPEC.split("### REQ-AUTH-002")[1].replace("wrong password.", "wrong password twice.")
        make_change(self.root, spec_delta=delta(added=ADDED_BLOCK, modified="### REQ-AUTH-002" + modified))
        write(self.root, "docs/changes/archive/2026-01-01-ep-0-old/spec-delta.md",
              delta(added=ADDED_BLOCK.replace("003", "009")))
        rows = self.payload()["requirements"]
        self.assertEqual([("REQ-AUTH-001", "LIVING", None), ("REQ-AUTH-002", "LIVING", None),
                          ("REQ-AUTH-003", "ADDED", "ep-1-lockout"), ("REQ-AUTH-002", "MODIFIED", "ep-1-lockout")],
                         [(row["id"], row["section"], row["change"]) for row in rows])
        only = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual(["REQ-AUTH-003", "REQ-AUTH-002"], [row["id"] for row in only])

    def test_delta_hash_equals_living_hash_after_archive(self):
        make_change(self.root)
        commit_all(self.root)
        before = {row["id"]: row["hash"] for row in self.payload()["requirements"]}
        archived = specs(self.root, "archive", "--change", "ep-1")
        self.assertEqual(0, archived.returncode, archived.stdout + archived.stderr)
        after = self.payload()["requirements"]
        self.assertEqual([("REQ-AUTH-003", "LIVING")], [(r["id"], r["section"]) for r in after if r["id"].endswith("3")])
        self.assertEqual(before, {row["id"]: row["hash"] for row in after})

    def test_removed_block_is_listed(self):
        removed = "### REQ-AUTH-002: Reject wrong password\n<!-- base: " + "0" * 64 + " -->\nReason: merged into 001\n"
        make_change(self.root, spec_delta=delta(removed=removed))
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-002", "REMOVED", [])], [(r["id"], r["section"], r["scenarios"]) for r in rows])

    def test_qa_key_is_passed_through_and_validated(self):
        config = self.root / ".agent-workflow/config.yaml"
        config.write_text(config.read_text() + "qa:\n  cases: tests-design/cases\n  e2e: tests-design/e2e\n")
        self.assertEqual({"cases": "tests-design/cases", "e2e": "tests-design/e2e"}, self.payload()["qa"])
        config.write_text(config.read_text() + "  other: x\n")
        result = reqs(self.root)
        self.assertEqual(2, result.returncode)
        self.assertIn("other", result.stderr)

    def test_qa_dir_is_a_string_key(self):
        config = self.root / ".agent-workflow/config.yaml"
        original = config.read_text()
        config.write_text(original + "qa:\n  dir: new-app/testing\n")
        self.assertEqual({"dir": "new-app/testing"}, self.payload()["qa"])
        for value in ("5", '""'):
            with self.subTest(dir=value):
                config.write_text(original + f"qa:\n  dir: {value}\n")
                result = reqs(self.root)
                self.assertEqual(2, result.returncode)
                self.assertIn("qa", result.stderr)

    def test_legacy_layout_has_no_requirements(self):
        legacy = make_repo(Path(self.tmp.name) / "legacy", layout="legacy")
        result = reqs(legacy)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({"layout": "legacy", "requirements": []},
                         {key: value for key, value in json.loads(result.stdout).items() if key in ("layout", "requirements")})
        self.assertEqual(2, reqs(legacy, "--change", "ep-1").returncode)

    def test_unknown_change_exits_2(self):
        result = reqs(self.root, "--change", "nope")
        self.assertEqual(2, result.returncode)
        self.assertIn("unknown change", result.stderr)
        self.assertIn("docs/changes/archive", result.stderr)

    def test_archived_change_gives_the_living_blocks_of_its_delta(self):
        make_change(self.root)
        commit_all(self.root)
        archived = specs(self.root, "archive", "--change", "ep-1")
        self.assertEqual(0, archived.returncode, archived.stdout + archived.stderr)
        living = {row["id"]: row for row in self.payload()["requirements"]}
        [folder] = [p.name for p in (self.root / "docs/changes/archive").iterdir()]
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-003", "ADDED", folder, "ep-1", living["REQ-AUTH-003"]["hash"],
                           living["REQ-AUTH-003"]["source"])],
                         [(r["id"], r["section"], r["change"], r["epic"], r["hash"], r["source"]) for r in rows])
        self.assertEqual(living["REQ-AUTH-003"]["scenarios"], rows[0]["scenarios"])

    def test_an_open_change_wins_over_an_archived_one(self):
        write(self.root, "docs/changes/archive/2026-01-01-ep-1-old/02-spec-delta.md",
              delta(added=ADDED_BLOCK.replace("003", "009")))
        make_change(self.root)
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-003", "ep-1-lockout")], [(r["id"], r["change"]) for r in rows])

    def test_several_archived_changes_are_joined(self):
        living = AUTH_SPEC.rstrip("\n") + "\n\n" + ADDED_BLOCK + "\n" + ADDED_BLOCK.replace("003", "004")
        write(self.root, "docs/specs/auth/spec.md", living)
        modified = AUTH_SPEC.split("### REQ-AUTH-002")[1]
        write(self.root, "docs/changes/archive/2026-01-01-ep-1-lockout/01-proposal.md", "# A\n\nEpic: ep-1\n")
        write(self.root, "docs/changes/archive/2026-01-01-ep-1-lockout/02-spec-delta.md", delta(added=ADDED_BLOCK))
        write(self.root, "docs/changes/archive/2026-02-01-ep-1/06-signoff.md", "# Sign-off\n\nEpic: ep-1\n")
        write(self.root, "docs/changes/archive/2026-02-01-ep-1/02-spec-delta.md",
              delta(added=ADDED_BLOCK.replace("003", "004"), modified="### REQ-AUTH-002" + modified))
        write(self.root, "docs/changes/archive/2026-03-01-ep-10/02-spec-delta.md",
              delta(added=ADDED_BLOCK.replace("003", "010")))
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-003", "ADDED", "2026-01-01-ep-1-lockout", "ep-1"),
                          ("REQ-AUTH-004", "ADDED", "2026-02-01-ep-1", "ep-1"),
                          ("REQ-AUTH-002", "MODIFIED", "2026-02-01-ep-1", "ep-1")],
                         [(r["id"], r["section"], r["change"], r["epic"]) for r in rows])
        self.assertTrue(all(r["source"].startswith("docs/specs/auth/spec.md:") for r in rows))

    def test_archived_removed_and_retired_blocks_are_kept(self):
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC.split("### REQ-AUTH-002")[0].rstrip("\n")
              + "\n\n## Retired\n\n### REQ-AUTH-002: Reject wrong password\nReason: merged into 001\n\n"
              "### REQ-AUTH-004: X\nReason: y\n")
        removed = "### REQ-AUTH-002: Reject wrong password\n<!-- base: " + "0" * 64 + " -->\nReason: merged into 001\n"
        write(self.root, "docs/changes/archive/2026-01-01-ep-1-lockout/02-spec-delta.md",
              delta(removed=removed, retired="### REQ-AUTH-004: X\nReason: y\n"))
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-002", "REMOVED", "merged into 001", "docs/specs/auth/spec.md:"),
                          ("REQ-AUTH-004", "RETIRED", "y", "docs/specs/auth/spec.md:")],
                         [(r["id"], r["section"], r["reason"], r["source"].split(":")[0] + ":") for r in rows])

    def test_archived_block_retired_later_is_retired(self):
        write(self.root, "docs/specs/auth/spec.md", AUTH_SPEC + "\n## Retired\n\n### REQ-AUTH-003: Lock\nReason: gone\n")
        write(self.root, "docs/changes/archive/2026-01-01-ep-1-lockout/02-spec-delta.md", delta(added=ADDED_BLOCK))
        rows = self.payload("--change", "ep-1")["requirements"]
        self.assertEqual([("REQ-AUTH-003", "RETIRED", "gone")], [(r["id"], r["section"], r["reason"]) for r in rows])


if __name__ == "__main__":
    unittest.main()
