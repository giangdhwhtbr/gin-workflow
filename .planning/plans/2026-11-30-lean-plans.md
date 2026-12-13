# Plan: Plans that record decisions

Spec: `.planning/specs/2026-11-30-lean-plans-design.md`
Epic: gin-workflow-lean-plans

## Objective

A plan track states its decisions, files, interfaces, and named tests. A track on the weakest model of the catalog also holds exact steps, and `gin orchestrate --check` warns when it does not. The developer follows `Steps` when a track has them and otherwise derives its steps, test first.

Architecture: the plan reader learns four block labels (`Decisions`, `Interfaces`, `Tests`, `Steps`) and reports whether a track has steps; `gin orchestrate --check` turns a weakest-model track without steps into a warning. The rest is wording in two skills, the plan schema, and one agent, inside the character caps the tests enforce.

Tech stack: Python 3 standard library, pytest, Markdown.

## Global Constraints

From the spec and the roadmap; they bind every track.

- The metadata lines that orchestrate reads (`Dependencies`, `Provider role`, `Model`, `Effort`, `Why`, `Human gate`, `Acceptance criteria`, `Requirements`), the `### Track N:` headings, the `Files` block, and the `execution_strategy` fence do not change (spec, "Out of scope").
- `Decisions`, `Interfaces`, `Tests`, and `Steps` are optional for the parser; a plan without them reads as before, and every plan in `.planning/plans/` reads as it does today (`test_every_plan_in_the_repository_reads`).
- The `Steps` warning is a warning: it never blocks `gin orchestrate` and never changes the exit code.
- On a catalog with one model, that model is the middle tier (`catalog.tier_of`), so no track needs `Steps`.
- In team mode nothing else changes: `gin team check-plan`, lanes, areas, and owners read the same lines (`.planning/roadmap.md:44`).
- Gates, evidence, and approvals do not change (`.planning/roadmap.md:49`).
- Skill files keep the character caps the tests enforce, and no cap changes (`.planning/roadmap.md:52`). On master of 2026-11-30 the plan chain is 11,993 of 12,000 characters and `agents/developer.md` is 3,944 of 4,000. Each wording change below gives its length change; the plan chain and the developer agent both end shorter than they start.
- The other harness builds receive the same skill and agent text; no installer changes.
- Line ranges are against master of 2026-11-30. `gin-workflow-stage-brief` ships first and replaces the `## Before you start` block of the stage skills, so lines shift: locate each edit by the quoted text, not by the number.
- Text written into skills, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. It holds exact wording only where a sentence is pinned by a test or a character cap. The developer agent works test first: it writes each named test, sees it fail, writes the change, and sees it pass, then commits.

## Route Rubric

- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis

- Problem statement: the plan skill asks for code in every step and the execute skill tells the developer to follow the steps exactly, so the code is written twice. The roadmap measured 47% of plan text as code in the 14 plans before 2026-11-26.
- Success criteria: the acceptance criteria of US-1, US-2, and US-3 in the spec, each with a test named below; the budget and routing tests stay green.
- Constraints: the section above.
- Non-goals: the spec format, the metadata lines, plans already written.

## Approach Options

### Option 1: the plan reader reports `steps`, and `--check` warns

- Summary: the reader treats `Decisions`, `Interfaces`, `Tests`, and `Steps` as block labels and sets `TrackSpec.steps`; `_check` compares it with the tier of the track's model.
- Pros: one place knows the plan format; a nested list item under a new block can no longer be read as a metadata line; the rule is a unit test on the reader.
- Cons: the reader gains one field, although the spec's `Points:` line says the parser does not change.

### Option 2: `orchestrate.py` scans the plan text for `Steps` itself

- Summary: a second pass over the plan file inside `_check`.
- Pros: `plan_reader.py` stays untouched.
- Cons: a second copy of the track and fence rules, which `.planning/knowledge/plan-fence-rule.md` records as the cause of an earlier defect.

### Recommended Approach

- Selected option: Option 1.
- Rationale: the spec asks for a warning that names the track, and only the reader knows where a track starts and where a fence hides text. The added field is optional and defaults to "no steps", so every caller and every existing plan reads as before.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Track 2 describes the block labels and the warning that track 1 adds
```

## Tasks

### Track 1: Block labels in the plan reader and the `Steps` warning

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/plan_reader.py:15-27` (`TrackSpec`), `:38-47` (labels), `:78-110` (`_track_fields`), `:175-200` (`read_plan`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py:197-209` (a helper beside `_route_findings`), `:386-459` (`_check`)
  - Modify `docs/reference/cli.md:149` (the warning sentence of the `gin orchestrate` section)
  - Test `tests/workflow_core/test_plan_reader.py`, `tests/workflow_core/test_orchestrate.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a bounded change to one parser function and one check, with the detection rule and the message fixed below.
- **Acceptance criteria**: US-2 criteria 2 and 3 of the spec; the "Plan reader" and "`gin orchestrate --check`" bullets of its "Testing" section; every plan in `.planning/plans/` reads to the same `TrackSpec` values as before, apart from the new field.
- **Estimated complexity**: medium

Interfaces:

```python
@dataclass(frozen=True)
class TrackSpec:
    ...                                # the eleven fields of today, unchanged and in the same order
    steps: bool = False                # the track section has a Steps block

# orchestrate.py
def _steps_warnings(tracks: Sequence[TrackSpec], config: EffectiveConfig, harness: str) -> list[str]: ...
```

Warning text, one per track, printed as `warning: <text>` and listed in the JSON `warnings`:

```
Track <N>: Model <model> is the weakest of the catalog and the track has no Steps block; add exact steps or raise the model
```

Decisions:

- `Decisions`, `Interfaces`, `Tests`, and `Steps` join `_LABELS` and `_MULTILINE` in `plan_reader.py`. The lines indented under one of them are its value, so a nested item such as `- Human gate: none` under `Decisions` is no longer read as the track's `Human gate`. Today it is: `_track_fields` reads the first label match of any list item that is not under a multi-line label.
- `TrackSpec` exposes only `steps`. The values of `Decisions`, `Interfaces`, and `Tests` are read and dropped; nothing consumes them.
- A track has steps when, outside fenced code and outside the value of another multi-line label, one line of its section is, after stripping: a list label `- **Steps**:`, `- **Steps:**`, or `- Steps:` (the forms `_LABEL` reads); a bare label `**Steps**`, `**Steps:**`, or `Steps:`; a heading `#### Steps` (four to six `#`); or a checkbox step that starts with `- [ ] **Step <digit>` or `- [x] **Step <digit>`. A sentence such as `Steps are test first` is not a label. This rule finds steps in 471 of the 522 tracks of `.planning/plans/` on master of 2026-11-30.
- `steps` is the last field of `TrackSpec` and defaults to `False`, so the positional call in `read_plan` and any other constructor keep working.
- `_steps_warnings` returns one message per track whose `model` is in the catalog, whose `catalog.tier_of` is `low`, and whose `steps` is `False`. It uses `catalog_for(config.to_dict(), harness)` and returns nothing when the harness has no catalog, as `_route_findings` does.
- `_check` adds these warnings only when `check` is true. The plan stage is where the author can still add steps, and the full run on an approved plan stays quiet: the tests that pin `[] == payload["warnings"]` on a full run of the `haiku` fixture (`tests/workflow_core/test_orchestrate.py:332`, `:464`) pass unchanged.
- The warning does not make `findings` non-empty, so `--check` still prints `check: no findings` and exits 0.
- `docs/reference/cli.md:149` gains one sentence: with `--check`, a track on the weakest model of the catalog without a `Steps` block gives a `warning:` line.

Tests:

- `test_plan_reader.py`: `test_a_track_with_the_three_lists_and_no_code_reads_the_same_metadata` (a track with `Decisions`, `Interfaces`, `Tests`, and no fence gives the same dependencies, role, model, effort, why, gate, and acceptance as the same track without them); `test_a_label_inside_a_block_list_is_not_read` (`- Human gate: x` nested under `Decisions` leaves `human_gate` empty); `test_every_steps_spelling_is_found` (each form of the detection rule sets `steps`); `test_a_sentence_that_starts_with_steps_is_not_a_block`; `test_steps_inside_a_fence_are_not_a_block`; `test_steps_of_another_track_are_not_read`; `test_a_track_without_steps_reads_false`. `test_every_plan_in_the_repository_reads` stays green.
- `test_orchestrate.py`: `test_check_warns_for_a_weakest_model_track_without_steps` (the `haiku` fixture track gives exactly the warning above with `Track 2`, exit 0, status `checked`); `test_check_does_not_warn_with_steps` (the same track with a `- **Steps**:` block); `test_check_does_not_warn_for_another_model` (a plan of the `sonnet` track only); `test_a_one_model_catalog_needs_no_steps` (`_steps_warnings` with a catalog of one model returns nothing); `test_a_full_run_does_not_warn_about_steps` (without `--check`, `warnings` is empty).

### Track 2: Wording of the plan skill, the schema, the execute skill, and the developer agent

- **Dependencies**: Track 1
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md:12`, `:20`, `:22`, `:23`
  - Modify `plugins/gin-workflow/src/skills/plan/plan-schema.md:73` (four lines added after it), `:88`, `:90` (two notes removed)
  - Modify `plugins/gin-workflow/src/skills/execute/SKILL.md:20`
  - Modify `plugins/gin-workflow/src/agents/developer.md:28`, `:32-33`, `:36`
  - Modify `docs/changelog.md` (`## [Unreleased]`, `### Changed`)
  - Test `tests/workflow_core/test_skill_routing.py`, `tests/workflow_core/test_token_budget.py`
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** text edits under two character caps with seven free characters, where each sentence is given and the developer has to keep the counts exact.
- **Acceptance criteria**: US-1 criteria 1 and 2, US-2 criterion 1, and US-3 of the spec; the "Skill text" bullet of its "Testing" section; the plan chain is at most 11,987 characters and `agents/developer.md` at most 3,940 on master of 2026-11-30, or shorter by the same amounts after `gin-workflow-stage-brief`.
- **Estimated complexity**: medium

Decisions:

- Each change replaces the quoted text once and adds no line, so tests that read a skill by line number are not moved by this track.
- The plan skill points at the schema's Route Rubric and no longer repeats it. That is the cut that pays for the new wording: the rubric table in `plan-schema.md` already holds the three rows, and `test_assignments.py` pins it there.
- Two schema notes go. `Omit Effort: when the catalog lists no efforts` repeats step 5 of the skill. `Provider roles describe responsibility rather than filename patterns` is a rule `gin orchestrate --check` enforces: a role the configuration does not have is a finding.
- The developer agent loses guideline 7 (`Escalate out-of-scope changes instead of making them.`), which repeats the second paragraph of the file, and the list of statuses in the sentence that opens `## Output`, which the four bullets under it name. Guideline 8 becomes 7.
- `docs/changelog.md` gains one `### Changed` entry: plans state decisions, interfaces, and named tests; a track on the weakest model keeps exact steps, and `gin orchestrate --check` warns when it has none.

Wording. Lengths are in characters; "old" is the text on master of 2026-11-30.

`skills/plan/SKILL.md`, net -119:

| Line | Old | New | Change |
|---|---|---|---|
| 12 | `exact files, code, commands, and expected output. DRY` | `decisions, exact files, interfaces, and named tests. DRY` | +3 |
| 20 | `Files (with line ranges), and Interfaces (exact names and types consumed and produced).` | ``Files (with line ranges), and `Decisions`, `Interfaces`, and `Tests` as the schema shows; code only for an exact signature, schema, or migration. A track whose `Model:` is the catalog's first model also has a `Steps` block.`` | +136 |
| 22 | from ``using the rubric (weakest model/`low` effort`` to ``ask or return to `discuss`.`` | ``using the schema's Route Rubric. Explain the choice in `Why:`. With unclear requirements, ask or return to `discuss`.`` | -238 |
| 23 | `, steps without code, or undefined names.` | `, or undefined names.` | -20 |

`skills/plan/plan-schema.md`, net +113. After the line `- **Estimated complexity**: low | medium | high` add these four lines (+237):

```markdown
- **Decisions**: each choice the developer must not remake
- **Interfaces**: exact names and types the track adds or changes
- **Tests**: each test by name, with what it proves
- **Steps**: exact steps; only on the catalog's first model
```

Remove the note ``- Omit `Effort:` when the catalog lists no efforts.`` (-52) and the note `- Provider roles describe responsibility rather than filename patterns.` (-72).

The plan chain changes by -119 + 113 = -6: 11,993 to 11,987.

`skills/execute/SKILL.md:20`, +99 (the execute chain goes from 10,175 to 10,274 of 12,000):

- Old: `- Follow the plan steps exactly, test first. Keep changes minimal and in scope.`
- New: ``- Follow the track's `Steps` when it has them; otherwise derive the steps, test first, from the acceptance criteria, `Interfaces`, and `Tests`. Keep changes minimal and in scope.``

`agents/developer.md`, net -4 (3,944 to 3,940):

- Line 28, +108. Old: `3. Test first: write the failing test, watch it fail, implement the narrowest change, watch it pass.` New: ``3. Follow the track's `Steps`; with none, derive them from the acceptance criteria, `Interfaces`, and `Tests`. Test first: write the failing test, watch it fail, implement the narrowest change, watch it pass.``
- Lines 32-33, -57: remove `7. Escalate out-of-scope changes instead of making them.` and renumber `8.` to `7.`.
- Line 36, -55. Old: ``Report exactly one status: `done`, `needs_clarification`, `failed`, or `blocked`, with supporting evidence:`` New: `Report exactly one status, with supporting evidence:`

Tests:

- `test_skill_routing.py`: `test_plan_skill_asks_for_decisions_interfaces_and_tests` (the plan skill names the three lists and `exact signature, schema, or migration`, and holds neither `steps without code` nor `code, commands, and expected output`); `test_plan_skill_requires_steps_on_the_first_model` (one line holds `` `Model:` is the catalog's first model `` and `` `Steps` ``); `test_plan_schema_shows_the_four_blocks` (`plan-schema.md` holds the four added lines and no code fence inside a track); `test_execute_and_developer_follow_steps_or_derive_them` (both files hold `` `Steps` ``, `` `Interfaces` ``, and `` `Tests` `` on one line, `developer.md` still holds `Test first: write the failing test`, and neither file holds `Follow the plan steps exactly`).
- Unchanged and green: `test_plan_skill_and_schema_use_catalog_routes`, `test_planning_and_orchestration_contracts_require_portable_route_guidance` (`tests/workflow_core/test_assignments.py`), `test_developer_agent_reports_normalized_status`, `test_each_stage_chain_within_budget`, `test_commands_agents_and_shared_skills_within_budget`.
- `test_token_budget.py`: no new test; the developer reports the output of `python3 -m workflow_core.budget --report` before and after.

## Integration

- **Branch**: `feat/lean-plans`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `gin docs check` passes
- [ ] `bash tests/install_smoke_test.sh` exits 0 (the other harness builds copy the changed skills and agent)
- [ ] After `./install.sh` from the feature branch, `gin orchestrate --plan .planning/plans/2026-11-30-lean-plans.md --workflow-id gin-workflow-lean-plans --check` prints `check: no findings` and no `Steps` warning, because no track of this plan is on `haiku`
- [ ] The ship note records the baseline: size and share of fenced code of `2026-11-28-agent-tool-names.md` (18,311 characters, 1%), `2026-11-29-cli-orchestrate.md` (22,895, 6%), and `2026-11-29-cli-ship.md` (25,258, 6%), and the review cycles per track of those three epics from their bead close reasons
- [ ] The ship note records the same numbers for the plans written under the new wording that exist at ship time, and a follow-up bead holds the measurement for the rest of the first three

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-lean-plans`; track beads close after tests and review pass.
- The spec's `Points:` line says the plan parser does not change. Track 1 adds one optional field and four block labels to it, because the warning of US-2 needs the reader to know whether a track has steps. No existing plan reads differently: all 139 plan files of the repository were read with and without the four labels and gave equal results.
- The spec asks to measure the first three plans written after the change in the ship note of this epic. Those plans do not exist when this epic ships, so the last validation line records what exists and moves the rest to a follow-up bead.
- No track of this plan is on the weakest model, so none carries `Steps`.
