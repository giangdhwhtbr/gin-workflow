"""`read_plan`: the plan lines `gin orchestrate` needs, read from the spellings the repository's plans use."""

from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import team_fixtures  # noqa: E402,F401  (puts the workflow_core scripts on sys.path)
from workflow_core.plan_reader import read_plan, track_text  # noqa: E402
from workflow_core.team import _fence_line, plan_lanes, plan_tracks  # noqa: E402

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


def acceptance_lines(text: str) -> set[int]:
    """The numbers of the tracks that have an Acceptance criteria line outside fenced code."""
    found: set[int] = set()
    number, fences = 0, []
    for line in text.splitlines():
        if _fence_line(fences, line):
            continue
        if heading := re.match(r"^### Track (\d+):", line):
            number = int(heading.group(1))
        elif line.startswith("## "):
            number = 0
        elif number and re.match(r"^\s*- (?:\*\*)?Acceptance criteria", line):
            found.add(number)
    return found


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
            "- **Dependencies**: Tracks 1, 3": (1, 3),
            "- **Dependencies**: tracks 1, 3": (1, 3),
            "- **Dependencies**: `Track 1, Track 3`": (1, 3),
            "- **Dependencies**: Track 1, 3": (1, 3),
            "- **Dependencies**: Track 3; Track 1 (lane `contracts`: the merged contract, a, b)": (3, 1),
            "- **Dependencies**: Track 1 (first), Track 3 (second)": (1, 3),
            "- Dependencies: [`track-1`]": (1,),
            "- Dependencies: [`track-1`, `track-3`]": (1, 3),
            "- **Dependencies**: Track 1 (edits `team.py` and `team_fixtures.py`)": (1,),
            "- **Dependencies**: none (disjoint files; runs after Track 1 by the sequential strategy)": (),
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual((expected, ()), dependencies_of(line))

    def test_an_external_lane_dependency_is_a_diagnostic(self):
        for item in ("external `plans/lead.md#lane-contracts`", "external plans/lead.md#lane-contracts"):
            with self.subTest(item=item):
                found, diagnostics = dependencies_of(f"- **Dependencies**: Track 1; {item} (merged)")
                self.assertEqual((), found)
                self.assertEqual(1, len(diagnostics))
                self.assertIn("Depends on lanes:", diagnostics[0])

    def test_a_line_that_joins_several_fields_is_a_diagnostic(self):
        line = "- **Dependencies**: none. **Provider role**: `backend`. **Reasoning**: `low`. **Complexity**: low."
        found, diagnostics = dependencies_of(line)
        self.assertEqual(((), ("Track 2: Dependencies and other fields on one line",)), (found, diagnostics))

    def test_bold_text_in_a_note_is_not_another_field(self):
        found, diagnostics = dependencies_of("- **Dependencies**: Track 1 (**see** the spec)")
        self.assertEqual(((1,), ()), (found, diagnostics))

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

    def test_a_nested_list_is_one_item_per_line(self):
        (spec,) = read(plan(track(
            1, "- Dependencies: none", "- **Acceptance criteria**:", "  - first item", "  - second `item`",
            "- **Why:**", "  - a reason", "- **Human gate**:", "  - a person approves", "- Area: api"))).tracks
        self.assertEqual(("first item\nsecond `item`", "a reason", "a person approves"),
                         (spec.acceptance, spec.why, spec.human_gate))

    def test_a_line_after_the_value_continues_it(self):
        (spec,) = read(plan(track(
            1, "- Dependencies: none", "- **Acceptance criteria**: the new test and the full suite pass; the effective",
            "  config has `verify.checks.test`; US-3 criteria hold.", "", "- **Why:** after a blank line"))).tracks
        self.assertEqual(("the new test and the full suite pass; the effective config has `verify.checks.test`; "
                          "US-3 criteria hold.", "after a blank line"), (spec.acceptance, spec.why))

    def test_a_label_inside_a_nested_item_is_not_read(self):
        (spec,) = read(plan(track(1, "- Dependencies: none", "- **Why:**", "  - Model: nested"))).tracks
        self.assertEqual(("Model: nested", ""), (spec.why, spec.model))

    def test_a_fence_inside_a_nested_list_ends_the_value(self):
        (spec,) = read(plan(track(1, "- Dependencies: none", "- **Acceptance criteria**:", "  - one", "  ```", "  code",
                                  "  ```", "  - two"))).tracks
        self.assertEqual("one", spec.acceptance)

    def test_a_trailing_period_or_note_is_dropped_from_routing_values(self):
        lines = ("- **Provider role**: `backend`.", "- **Model**: `sonnet` (the cheap one)", "- **Effort**: `high`.")
        (spec,) = read(plan(track(1, "- Dependencies: none", *lines))).tracks
        self.assertEqual(("backend", "sonnet", "high"), (spec.provider_role, spec.model, spec.effort))

    def test_a_track_declared_twice_is_a_diagnostic(self):
        doc = read(plan(track(1, "- Dependencies: none"), track(2, "- Dependencies: none"),
                        track(1, "- Dependencies: none")))
        self.assertEqual(("Track 1: declared twice",), doc.diagnostics)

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

    def test_a_nested_fence_does_not_hide_the_fields_after_it(self):
        for outer, inner in (("```", "```bash"), ("```markdown", "```mermaid"), ("````", "```")):
            with self.subTest(outer=outer, inner=inner):
                text = plan(track(1, "- **Steps**:", "  1. Write:", f"     {outer}", "     ### Track 9: sample",
                                  f"     {inner}", "     gin team handoff", "     ```", f"     {outer.rstrip('abcdefghijklmnopqrstuvwxyz')}",
                                  "- **Acceptance criteria**: the docs match."))
                doc = read(text)
                self.assertEqual([1], [spec.number for spec in doc.tracks])
                self.assertEqual("the docs match.", doc.tracks[0].acceptance)

    def test_a_closing_fence_followed_by_prose_closes_the_block(self):
        text = plan(track(1, "- **Steps**:", "  1. Add a test:", "     ```python", "     def test(): pass",
                          "     ``` Run `python3 -m pytest`: fails.", "- **Acceptance criteria**: the tests pass."))
        self.assertEqual("the tests pass.", read(text).tracks[0].acceptance)

    def test_a_nested_yaml_block_is_not_the_execution_strategy(self):
        nested = ("```markdown\n```yaml\nexecution_strategy:\n  workers:\n    mode: parallel\n```\n```\n\n"
                  + WorkersModeTests().strategy("sequential"))
        self.assertEqual("sequential", read(plan(track(1, "- Dependencies: none"), strategy=nested)).workers_mode)

    def test_only_a_markdown_or_bare_backtick_fence_nests(self):
        cases = {"python": ["```python", 'PLAN = """', "```yaml", "x", '"""', "```"],
                 "tilde": ["~~~", "~~~ foo", "~~~"]}
        for name, block in cases.items():
            with self.subTest(fence=name):
                doc = read(plan(track(1, "- **Steps**:", *block, "- **Acceptance criteria**: one."),
                                track(2, "- **Acceptance criteria**: two.")))
                self.assertEqual([(1, "one."), (2, "two.")], [(spec.number, spec.acceptance) for spec in doc.tracks])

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

    def test_a_mode_that_is_neither_is_a_diagnostic(self):
        doc = read(plan(track(1, "- Dependencies: none"), strategy=self.strategy("Parallel")))
        self.assertEqual(("", ("Plan: cannot read workers.mode 'Parallel'",)), (doc.workers_mode, doc.diagnostics))

    def test_a_missing_block_is_not_a_diagnostic(self):
        self.assertEqual((), read(plan(track(1, "- Dependencies: none"))).diagnostics)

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


class StepsTests(unittest.TestCase):
    BASE = ["- **Dependencies**: none", "- **Provider role**: `backend`", "- **Model:** `sonnet`",
            "- **Effort:** `medium`", "- **Why:** because.", "- **Acceptance criteria**: it works."]
    LISTS = ["- **Decisions**:", "  - Human gate: x", "  - Model: opus", "- **Interfaces**:", "  - Why: nope",
             "- **Tests**:", "  - Dependencies: Track 9"]

    def one(self, *lines: str):
        return read(plan(track(1, *lines))).tracks[0]

    def test_a_track_with_the_three_lists_and_no_code_reads_the_same_metadata(self):
        plain, listed = self.one(*self.BASE), self.one(*self.BASE, *self.LISTS)
        self.assertEqual(plain, listed)

    def test_a_label_inside_a_block_list_is_not_read(self):
        spec = self.one("- **Dependencies**: none", "- **Decisions**:", "  - Human gate: x")
        self.assertEqual("", spec.human_gate)

    def test_every_steps_spelling_is_found(self):
        for line in ("- **Steps**:", "- **Steps:**", "- Steps:", "**Steps**", "**Steps:**", "Steps:",
                     "#### Steps", "###### Steps", "- [ ] **Step 1: x**", "- [x] **Step 2: y**"):
            self.assertTrue(self.one(*self.BASE, line).steps, line)

    def test_a_sentence_that_starts_with_steps_is_not_a_block(self):
        self.assertFalse(self.one(*self.BASE, "Steps are test first.").steps)

    def test_steps_inside_a_fence_are_not_a_block(self):
        self.assertFalse(self.one(*self.BASE, "```", "- **Steps**:", "```").steps)

    def test_steps_of_another_track_are_not_read(self):
        doc = read(plan(track(1, *self.BASE, "- **Steps**:"), track(2, *self.BASE)))
        self.assertEqual([True, False], [spec.steps for spec in doc.tracks])

    def test_a_track_without_steps_reads_false(self):
        self.assertFalse(self.one(*self.BASE).steps)


class TrackTextTests(unittest.TestCase):
    def test_track_text_returns_one_section(self):
        body = plan(track(1, "- Dependencies: none"), track(2, "- Dependencies: Track 1", title="Second"),
                    "## Integration\n\n- Branch: x\n")
        self.assertEqual("### Track 1: Title\n\n- Dependencies: none", track_text(body, 1))
        self.assertEqual("### Track 2: Second\n\n- Dependencies: Track 1", track_text(body, 2))
        self.assertEqual("", track_text(body, 3))

    def test_track_text_skips_fenced_headings(self):
        body = plan(track(1, "- Dependencies: none", "", "```markdown", "## 0. Path", "### Track 9: quoted", "```",
                          "- Why: after the fence"), track(2, "- Dependencies: none"))
        text = track_text(body, 1)
        self.assertIn("## 0. Path", text)
        self.assertIn("### Track 9: quoted", text)
        self.assertTrue(text.endswith("- Why: after the fence"), text)
        self.assertNotIn("### Track 2", text)
        self.assertEqual("", track_text(body, 9))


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

    def test_every_acceptance_criteria_line_in_the_repository_reads_a_value(self):
        for path in sorted((REPOSITORY / ".planning" / "plans").iterdir()):
            text = path.read_text(encoding="utf-8")
            labelled = acceptance_lines(text)
            tracks = read_plan(path, text).tracks
            self.assertLessEqual(labelled, {spec.number for spec in tracks}, path.name)
            for spec in tracks:
                if spec.number in labelled:
                    self.assertTrue(spec.acceptance, f"{path.name}: Track {spec.number}")


if __name__ == "__main__":
    unittest.main()
