"""Route cost comparison over recorded developer and reviewer transcripts."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/benchmark/route_cost.py"
FIXTURE = ROOT / "tests/fixtures/route_cost"
spec = importlib.util.spec_from_file_location("route_cost", SCRIPT)
route_cost = importlib.util.module_from_spec(spec)
sys.modules["route_cost"] = route_cost
spec.loader.exec_module(route_cost)

PRICES = {"sonnet": (1.0, 2.0, 3.0, 4.0), "opus": (10.0, 20.0, 30.0, 40.0), "haiku": (0.5, 1.0, 1.5, 2.0)}


def report(prices=None, closed=None):
    closed_ids = closed if closed is not None else (FIXTURE / "closed.txt").read_text().split()
    return route_cost.build(
        [FIXTURE / "transcripts/-demo-project"], FIXTURE / "manifests", set(closed_ids), prices or PRICES)


def row(rep, route):
    return next(r for r in rep.rows if r["route"] == route)


class TestRouteCost(unittest.TestCase):
    def test_runs_join_the_first_bead_id_of_the_prompt(self):
        # d1 names demo-one.1 first and demo-one.9 later; the first one is the track.
        self.assertEqual(1, row(report(), "sonnet/medium")["tracks"])

    def test_both_agent_type_prefixes_are_read(self):
        # d2 and r2 carry the pre-rename agent type prefix (developer, code-reviewer); d1 is gin:developer.
        rep = report()
        self.assertEqual(1, row(rep, "haiku/low")["tracks"])
        self.assertEqual(2, row(rep, "haiku/low")["review_cycles"])

    def test_route_comes_from_the_resolved_manifest_entry(self):
        # The meta.json of d1 says haiku/low; the manifest resolved entry says sonnet/medium.
        rep = report()
        self.assertNotIn("haiku/low", [r["route"] for r in rep.rows if r["tokens"] == 1_600_000])
        self.assertEqual(1_600_000, row(rep, "sonnet/medium")["tokens"])

    def test_a_manifest_entry_without_effort_falls_back_to_reasoning(self):
        self.assertEqual(1, row(report(), "sonnet/high")["tracks"])

    def test_meta_json_gives_the_route_without_a_manifest_entry(self):
        self.assertEqual(4_000_000, row(report(), "haiku/low")["tokens"])

    def test_only_closed_tracks_count(self):
        # demo-four.1 is not in closed.txt: only demo-three.1 counts for sonnet/high.
        self.assertEqual(1, row(report(), "sonnet/high")["tracks"])
        self.assertEqual([], report(closed=["demo-nine.1"]).rows)

    def test_review_cycles_count_reviewer_runs(self):
        rep = report()
        self.assertEqual(1, row(rep, "sonnet/medium")["review_cycles"])
        self.assertEqual(0, row(rep, "sonnet/high")["review_cycles"])

    def test_cost_uses_the_price_of_the_model_each_run_used(self):
        rep = report()
        # d1 ran on haiku (its meta.json model): 0.5 + 0.5 * 1 = 1.0; r1 on opus: 0.1 * 10 = 1.0.
        self.assertAlmostEqual(2.0, row(rep, "sonnet/medium")["usd"])
        # d2 on haiku: 1.5 + 2.0; r2 and r3 on haiku: 0.5 each.
        self.assertAlmostEqual(4.5, row(rep, "haiku/low")["usd"])

    def test_a_model_without_a_price_exits_2_and_names_it(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--transcripts", str(FIXTURE / "transcripts/-demo-project"),
             "--manifests", str(FIXTURE / "manifests"), "--closed", str(FIXTURE / "closed.txt"),
             "--price", "sonnet=1,2,3,4", "--price", "haiku=1,2,3,4"],
            capture_output=True, text=True)
        self.assertEqual(2, result.returncode)
        self.assertIn("opus", result.stderr)

    def test_skipped_runs_are_counted_by_cause(self):
        rep = report()
        self.assertEqual((6, 1, 1), (rep.joined, rep.no_bead, rep.no_route))
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--transcripts", str(FIXTURE / "transcripts/-demo-project"),
             "--manifests", str(FIXTURE / "manifests"), "--closed", str(FIXTURE / "closed.txt"),
             "--price", "sonnet=1,2,3,4", "--price", "haiku=1,2,3,4", "--price", "opus=1,2,3,4"],
            capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("joined runs: 6; skipped runs: 2 (no bead id: 1, no route: 1)",
                         result.stdout.strip().splitlines()[-1])
        self.assertIn("| Route | Tracks closed | Tokens per closed track | USD per closed track | "
                      "Review cycles per track |", result.stdout)
