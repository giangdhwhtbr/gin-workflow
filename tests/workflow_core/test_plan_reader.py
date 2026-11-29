"""`read_plan`: the plan lines `gin orchestrate` needs, read from the spellings the repository's plans use."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import team_fixtures  # noqa: E402,F401  (puts the workflow_core scripts on sys.path)
from workflow_core.plan_reader import read_plan  # noqa: E402
from workflow_core.team import plan_lanes, plan_tracks  # noqa: E402

REPOSITORY = Path(__file__).resolve().parents[2]
PATH = Path("plan.md")


def plan(*sections: str, strategy: str = "") -> str:
    return "# Plan\n\n" + strategy + "\n".join(sections)


def track(number: int, *lines: str, title: str = "Title") -> str:
    return f"### Track {number}: {title}\n\n" + "\n".join(lines) + "\n"


def read(text: str):
    return read_plan(PATH, text)


def dependencies_of(line: str):
    """The dependencies and diagnostics of Track 2 with `line` as its Dependencies line, next to tracks 1 and 3."""
    doc = read(plan(track(1, "- Dependencies: none"), track(2, line), track(3, "- Dependencies: none")))
    return {spec.number: spec.dependencies for spec in doc.tracks}[2], doc.diagnostics


class DependenciesTests(unittest.TestCase):
    def test_every_spelling_resolves(self):
        cases = {
            "- **Dependencies**: none": (),
            "- **Dependencies**: none.": (),
            "- Dependencies: none": (),
            "- **Dependencies:** none": (),
            "- Dependencies: []": (),
            "- **Dependencies**: Track 1": (1,),
            "- Dependencies: Track 1": (1,),
            "- **Dependencies:** Track 1": (1,),
            "- **Dependencies**: `Track 1`": (1,),
            "- **Dependencies**: Track 1, Track 3": (1, 3),
            "- Dependencies: [`track-1`]": (1,),
            "- Dependencies: [`track-1`, `track-3`]": (1, 3),
            "- **Dependencies**: Track 1 (edits `team.py` and `team_fixtures.py`)": (1,),
            "- **Dependencies**: none (disjoint files; runs after Track 1 by the sequential strategy)": (),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual((expected, ()), dependencies_of(line))

    def test_a_line_that_joins_several_fields_is_a_diagnostic(self):
        line = "- **Dependencies**: none. **Provider role**: `backend`. **Reasoning**: `low`. **Complexity**: low."
        found, diagnostics = dependencies_of(line)
        self.assertEqual(((), ("Track 2: Dependencies and other fields on one line",)), (found, diagnostics))

    def test_a_value_that_is_not_a_track_list_is_a_diagnostic(self):
        for value in ("[`gin-workflow-rl3`]", "Track 1, for sequential delivery and one final comparison.",
                      "see the spec"):
            with self.subTest(value=value):
                found, diagnostics = dependencies_of(f"- **Dependencies**: {value}")
                self.assertEqual(((), (f"Track 2: cannot read Dependencies '{value}'",)), (found, diagnostics))

    def test_a_dependency_on_a_track_the_plan_does_not_have_is_a_diagnostic(self):
        _, diagnostics = dependencies_of("- Dependencies: Track 7")
        self.assertEqual(("Track 2: depends on Track 7, which the plan does not have",), diagnostics)

    def test_a_cycle_of_two_is_a_diagnostic(self):
        doc = read(plan(track(1, "- Dependencies: Track 2"), track(2, "- Dependencies: Track 1")))
        self.assertEqual(("Track 1: dependency cycle Track 1 -> Track 2 -> Track 1",), doc.diagnostics)

    def test_a_cycle_of_three_is_a_diagnostic(self):
        doc = read(plan(track(1, "- Dependencies: Track 3"), track(2, "- Dependencies: Track 1"),
                        track(3, "- Dependencies: Track 2"), track(4, "- Dependencies: Track 1")))
        self.assertEqual(("Track 1: dependency cycle Track 1 -> Track 3 -> Track 2 -> Track 1",), doc.diagnostics)

    def test_a_track_that_depends_on_itself_is_a_cycle(self):
        doc = read(plan(track(1, "- Dependencies: Track 1")))
        self.assertEqual(("Track 1: dependency cycle Track 1 -> Track 1",), doc.diagnostics)

    def test_a_chain_has_no_diagnostic(self):
        doc = read(plan(track(1, "- Dependencies: none"), track(2, "- Dependencies: Track 1"),
                        track(3, "- Dependencies: Track 1, Track 2")))
        self.assertEqual(((), ((), (1,), (1, 2))), (doc.diagnostics, tuple(t.dependencies for t in doc.tracks)))


class FieldTests(unittest.TestCase):
    SECTION = track(
        1,
        "- **Dependencies**: none",
        "- **Provider role**: `backend`",
        "- **Model:** `sonnet`",
        "- **Effort:** `high`",
        "- **Why:** one module with a clear contract.",
        "- **Human gate**: the maintainer approves the release.",
        "- **Acceptance criteria**: the tests pass; `plan_tracks` is unchanged.",
        "- **Requirements**: REQ-AUTH-001, REQ-AUTH-003",
        "- Area: api",
        "- Owner: backend",
        "- **Files**:",
        "  - Create `src/a.py`",
        title="One")

    def test_fields_are_read(self):
        (spec,) = read(plan(self.SECTION)).tracks
        self.assertEqual(
            (1, "One", "backend", "sonnet", "high", "one module with a clear contract.",
             "the maintainer approves the release.", "the tests pass; `plan_tracks` is unchanged.",
             ("REQ-AUTH-001", "REQ-AUTH-003")),
            (spec.number, spec.title, spec.provider_role, spec.model, spec.effort, spec.why, spec.human_gate,
             spec.acceptance, spec.requirements))

    def test_the_base_is_the_record_plan_tracks_returns(self):
        text = plan(self.SECTION, track(2, "- Dependencies: Track 1", "- Files: `b.py`"))
        self.assertEqual(plan_tracks(PATH, text), [spec.base for spec in read(text).tracks])

    def test_every_label_spelling_matches(self):
        for line in ("- **Model:** `sonnet`", "- **Model**: `sonnet`", "- Model: `sonnet`", "- **Model:** sonnet",
                     "- Model: sonnet"):
            with self.subTest(line=line):
                (spec,) = read(plan(track(1, "- Dependencies: none", line))).tracks
                self.assertEqual("sonnet", spec.model)

    def test_missing_lines_are_empty(self):
        (spec,) = read(plan(track(1, "- Dependencies: none"))).tracks
        self.assertEqual(("", "", None, "", "", "", ()),
                         (spec.provider_role, spec.model, spec.effort, spec.why, spec.human_gate, spec.acceptance,
                          spec.requirements))

    def test_a_line_of_another_track_is_not_read(self):
        doc = read(plan(track(1, "- Dependencies: none", "- **Why:** first"), track(2, "- Dependencies: none")))
        self.assertEqual(("first", ""), tuple(spec.why for spec in doc.tracks))

    def test_text_after_the_tracks_is_not_read(self):
        text = plan(track(1, "- Dependencies: none"), "## Notes\n\n- **Why:** not a track line\n")
        self.assertEqual("", read(text).tracks[0].why)

    def test_fenced_code_is_ignored(self):
        text = plan(track(1, "- Dependencies: none", "", "```", "- **Why:** inside a fence",
                          "### Track 9: fenced", "- Dependencies: Track 9", "```"))
        doc = read(text)
        self.assertEqual((1, ""), (len(doc.tracks), doc.tracks[0].why))
        self.assertEqual((), doc.diagnostics)

    def test_lanes_are_the_ones_plan_lanes_returns(self):
        text = plan("## Lanes\n\n### Lane api\n\n- Owner: backend\n- Area: api\n\n", track(1, "- Dependencies: none"))
        self.assertEqual(plan_lanes(PATH, text), list(read(text).lanes))
        self.assertEqual(("api",), tuple(lane.name for lane in read(text).lanes))


class WorkersModeTests(unittest.TestCase):
    def strategy(self, mode: str, language: str = "yaml") -> str:
        return (f"## Execution Strategy\n\n```{language}\nexecution_strategy:\n  mode: direct\n  workers:\n"
                f"    mode: {mode}\n  rationale: why\n```\n\n")

    def test_both_modes(self):
        for mode in ("sequential", "parallel"):
            with self.subTest(mode=mode):
                self.assertEqual(mode, read(plan(track(1, "- Dependencies: none"), strategy=self.strategy(mode))).workers_mode)

    def test_a_missing_block_is_empty(self):
        self.assertEqual("", read(plan(track(1, "- Dependencies: none"))).workers_mode)

    def test_a_block_without_workers_is_empty(self):
        text = "```yaml\nexecution_strategy:\n  mode: direct\n```\n"
        self.assertEqual("", read(plan(track(1, "- Dependencies: none"), strategy=text)).workers_mode)

    def test_a_yaml_block_without_execution_strategy_is_skipped(self):
        other = "```yaml\nworkers:\n  mode: parallel\n```\n\n"
        text = plan(track(1, "- Dependencies: none"), strategy=other + self.strategy("sequential"))
        self.assertEqual("sequential", read(text).workers_mode)

    def test_a_block_that_is_not_yaml_is_skipped(self):
        text = plan(track(1, "- Dependencies: none"), strategy=self.strategy("parallel", language="text"))
        self.assertEqual("", read(text).workers_mode)

    def test_a_workers_mode_outside_the_workers_key_is_not_read(self):
        text = "```yaml\nexecution_strategy:\n  mode: direct\n  workers:\n    count: 2\n  other:\n    mode: parallel\n```\n"
        self.assertEqual("", read(plan(track(1, "- Dependencies: none"), strategy=text)).workers_mode)


# Historical plans whose Dependencies lines the reader does not resolve, and the diagnostic each one produces.
UNREADABLE = {
    "2026-09-17-review-ledger-cleanup-and-namespacing.md": [
        "Track 2: cannot read Dependencies '[`gin-workflow-rl1`]'",
        "Track 3: cannot read Dependencies '[`gin-workflow-rl2`]'"],
    "2026-10-05-ponytail-launcher-reuse.md": [
        "Track 2: cannot read Dependencies 'Track 1, for sequential delivery and one final shared behavior comparison.'"],
    "2026-10-05-provider-routing-fixes.md": [
        f"Track {number}: Dependencies and other fields on one line" for number in (1, 2, 3, 4)],
    "2026-10-06-tech-doc-blueprint.md": ["Track 1: Dependencies and other fields on one line"],
}


class RepositoryPlansTests(unittest.TestCase):
    def test_every_plan_in_the_repository_reads(self):
        unreadable: dict[str, list[str]] = {}
        for path in sorted((REPOSITORY / ".planning" / "plans").iterdir()):
            doc = read_plan(path)
            found = [message for message in doc.diagnostics
                     if "Dependencies" in message or "which the plan does not have" in message
                     or "dependency cycle" in message]
            self.assertEqual(list(doc.diagnostics), found, path.name)
            if found:
                unreadable[path.name] = found
        self.assertEqual(UNREADABLE, unreadable)


if __name__ == "__main__":
    unittest.main()
