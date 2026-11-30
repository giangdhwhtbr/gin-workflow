# Plan: Orchestrate as one CLI command

Spec: `.planning/specs/2026-11-29-cli-orchestrate-design.md`
Epic: gin-workflow-cli-orchestrate

## Objective

`gin orchestrate --plan <path>` turns an approved plan into the epic, the track beads, their dependencies, the assignment manifest, the worktrees, and the `orchestration_ready` gate in one call. `/gin:orchestrate` becomes a skill of at most 2,500 characters. Outside team mode the plan stage runs the command right after `plan-approved`.

Architecture: one new reader module for the plan lines `plan_tracks` does not read, and one new command module that calls the existing functions in process. No existing command changes behaviour.

Tech stack: Python 3 standard library, pytest, the `bd` CLI through the `gin task` layer.

## Global Constraints

From the spec and the roadmap; they bind every track.

- Gates, evidence, and approvals do not change (`.planning/roadmap.md:49`). The three approvals of the stage move in time, not in rule (spec D-2).
- The `gin state` JSON keeps every key; `gin record`, `gin routes`, `gin worktree`, `gin team claim`, `gin team sync`, and the router keep their behaviour (spec A-18).
- Every stage chain stays within 12,000 characters, and no cap changes. The plan chain has 24 characters free, so every edit of the plan skill cuts at least what it adds.
- The command never updates, closes, or deletes a bead it finds, except that a lane plan run closes its lane bead (spec A-4).
- A plan line the reader cannot resolve is a diagnostic, never a guess.
- Team mode keeps `/gin:orchestrate` as a typed stage; the command does not run `gin team sync` (spec D-3).
- Tests that need a real tracker carry the `bd` skip guard; the release runner has no `bd`.
- Text written into skills, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. It holds code only where a signature or a format must be exact. The developer agent works test first: it writes each named test, sees it fail, writes the code, and sees it pass, then commits.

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

- Problem statement: the orchestrate stage is 8 steps that a model runs by hand, each a request that carries the whole session context; the roadmap puts it at 22% of main-session prompt tokens.
- Success criteria: spec requirements 1 to 16.
- Constraints: the section above.
- Non-goals: running tracks, `bd create --graph`, changes to the plan format, the stage brief, a team-mode run without a typed stage.

## Approach Options

### Option 1: check everything, then create, then record

- Summary: phase 1 reads the plan and collects every finding without writing; phase 2 creates what is missing, each step idempotent; phase 3 records the gate.
- Pros: a plan that cannot be routed leaves no beads behind; `--check` is phase 1 alone and serves the plan stage before approval.
- Cons: routes are validated twice (once without bead ids, once in `resolve`).

### Option 2: the skill's order in code

- Summary: create the beads, resolve routes, add dependencies, create worktrees, record.
- Pros: a line-for-line port.
- Cons: beads exist before the plan is known to be routable; no check mode; diagnostics arrive one step at a time.

### Recommended Approach

- Selected option: Option 1.
- Rationale: the epic asks for every diagnostic at once and for a clean resume, and the plan stage needs a check that writes nothing.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Tracks 2 to 4 edit the same module and its test file, and tracks 5 and 6 describe what they built
```

## Tasks

### Track 1: Plan reader for the lines orchestrate needs

- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/plan_reader.py`
  - Test `tests/workflow_core/test_plan_reader.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** one module with a clear contract, but the existing plans spell the same line in many ways and each spelling is an edge case.
- **Acceptance criteria**: the tests below pass; `plan_tracks` and its tests are unchanged.
- **Estimated complexity**: medium

Interface:

```python
@dataclass(frozen=True)
class TrackSpec:
    number: int
    title: str
    dependencies: tuple[int, ...]      # track numbers; () for none
    provider_role: str
    model: str
    effort: str | None
    why: str
    human_gate: str                    # "" when the track has no Human gate line
    acceptance: str
    requirements: tuple[str, ...]      # REQ ids of an SDD plan
    base: Track                        # the record plan_tracks returns: area, owner, files, repo, reads, lane

@dataclass(frozen=True)
class PlanDoc:
    tracks: tuple[TrackSpec, ...]
    lanes: tuple[Lane, ...]
    workers_mode: str                  # "sequential" | "parallel" | "" when the block is missing
    diagnostics: tuple[str, ...]       # "Track <N>: <cause>"

def read_plan(path: Path, text: str | None = None) -> PlanDoc: ...
```

Decisions:

- `read_plan` calls `team.plan_tracks` and `team.plan_lanes` for the fields they read and adds its own pass for the rest; it does not change `team.py`.
- Lines inside fenced code are skipped, as `plan_tracks` does.
- A label matches with or without bold, with the colon inside or outside the bold (`- **Model:** x`, `- **Model**: x`, `- Model: x`), and with or without backticks around the value.
- `Dependencies` resolves from: `none`, `none.`, `[]`, `Track 1`, `Track 1, Track 2`, ``[`track-1`]`` (the number after `track-`), and a value followed by a note in parentheses, which is dropped. A line that joins several fields (`- **Dependencies**: none. **Provider role**: ...`) is a diagnostic `Track <N>: Dependencies and other fields on one line`. Anything else is `Track <N>: cannot read Dependencies '<value>'`.
- A dependency on a track number the plan does not have, and a cycle, are diagnostics.
- `workers_mode` comes from `workers.mode` in the first fenced `yaml` block that contains `execution_strategy:`.

Tests: one per spelling above; a dependency on a missing track; a cycle of two and of three; `Human gate`, `Why`, `Acceptance criteria`, and `Requirements` values; `workers_mode` for both modes and for a missing block; fenced code ignored; and `test_every_plan_in_the_repository_reads`, which runs `read_plan` over every file in `.planning/plans/` and asserts that each `Dependencies` line either resolves or produces one of the two diagnostics above, with the files that produce a diagnostic listed by name in the test.

### Track 2: `gin orchestrate` for a solo project

- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py` (add `orchestrate` to `TOP_COMMANDS` and dispatch it)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/lifecycle_cli.py` (a function that records a gate from code, used by `_record_command` and by the new module)
  - Modify `docs/reference/cli.md` (the `## \`gin orchestrate\`` section; the `orchestration-ready` row of `gin record`)
  - Test `tests/workflow_core/test_orchestrate.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** the command joins the plan reader, the tracker, routes, worktrees, and the event store, and its resume behaviour has many failure points.
- **Acceptance criteria**: spec requirements 1 to 7, 9 to 11, and 15 hold for the Beads and the markdown backend; `gin docs check` passes.
- **Estimated complexity**: high

Interface:

```
gin orchestrate --plan PATH [--workflow-id ID] [--actor ID] [--check] [--no-worktrees] [--repository DIR] [--format text|json]
```

```python
def run(root: Path, plan: Path, workflow_id: str, *, actor: str | None, check: bool,
        no_worktrees: bool, emit: Callable[[str], None]) -> tuple[dict[str, Any], int]: ...
def main(argv: Sequence[str]) -> int: ...
```

JSON object: `status` (`ready`, `checked`, `findings`, `error`), `workflow_id`, `epic`, `tracks` (list of `{number, id, state}` with `state` `created` or `existing`), `dependencies_added`, `manifest`, `worktrees` (list of `{track, path, branch, state}`), `branch`, `gate` (`recorded`, `already_recorded`, or null), `diagnostics`, `warnings`, `goal`, `next`.

Decisions:

- `--workflow-id` defaults to `default-workflow`; `--actor` is required outside team mode, with the message `gin record` gives.
- Phase 1 in this order: a shipped workflow (exit 2, the message of `_record_refusal`); `plan_approved` satisfied or waived, read with `state_payload`; the plan exists and has a track; `read_plan` diagnostics; `validate_plan_assignments` on the tracks; the worktree checks. Every finding after the first item is collected; any finding ends the run with exit 1 and nothing written.
- The spec of the workflow is found with `specs.design_doc`; `<topic>` is its file name without the date and `-design.md`. No spec found is a diagnostic.
- Epic: the spec's `Epic:` line, else the epic of the workflow's `orchestration.ready` event, else the bead labelled `workflow:<id>`, else created with the title of the spec's first heading and the label `kind:<kind>` from the `Kind:` line, then `gin points <epic> <n> --stage discuss` from the `Points:` line (skipped with the markdown backend; a refusal is a warning).
- Track beads: listed once with `--parent <epic> --all`; a child whose description holds `Plan: <plan path>, Track <N>` is that track. A missing one is created with `--parent`, `--no-inherit-labels`, the description from `specs.template_text(root, "task.md")`, and `--acceptance`. When the rendered description lacks the `Plan:` line, the command appends it. Labels: `human-gate`, `area:<name>`, `lane:<name>`.
- Tracker writes go through one helper that runs `bd` (or the markdown backend) as `tasks.main` does, with the team actor environment, and returns the new id from `--json` output.
- Dependencies: read from the dependent bead, added only when missing.
- Routes: `routes.resolve` in process with the bead ids; no routes file.
- Worktrees: `always`, or `parallel` with `workers_mode == "parallel"`: `worktrees.create(root, <bead>, f"feat/{topic}-t{N}", f"feat/{topic}")`. An existing worktree on that branch is `existing`; a path on another branch and a missing `feat/<topic>` are phase 1 diagnostics. `--no-worktrees` skips them with the warning `worktrees skipped: needs the approval recorded in the bead notes`.
- Gate: recorded through the new `lifecycle_cli` function with `--epic` and the evidence `<bead ids>; <worktree paths or none>; <branch>`, so the idempotency key, the session binding, and `_start_epic` are the ones `gin record` uses.
- A lock file `.agent-workflow/runtime/orchestrate-<workflow>.lock` in the main checkout, held for phases 2 and 3 with the lock helper the assignment manifest uses; a second run waits at most 60 seconds, then exits 1.
- A changed title, or a child whose `Plan:` line names a track the plan no longer has, is a `warning:` line.
- Text output: one line per step, flushed as the step ends (spec TQ-3), then the output of `gin goal` for the workflow and `Next: /clear, then /gin:execute <ready ids>`.
- Exit codes: the table in the spec.

Tests (each with a temporary git repository; tracker tests with the `bd` skip guard and a twin on the markdown backend where the behaviour is shared): `test_creates_beads_dependencies_manifest_worktrees_and_gate`, `test_second_run_changes_nothing`, `test_unmet_plan_approval_writes_nothing`, `test_waived_plan_approval_proceeds`, `test_all_diagnostics_in_one_run`, `test_resume_after_tracker_failure` (the tracker helper fails after k creates), `test_track_never_inherits_epic_labels`, `test_plan_line_survives_a_template_override`, `test_check_writes_nothing`, `test_shipped_workflow_exits_2`, `test_default_workflow_id`, `test_epic_from_spec_line`, `test_epic_created_with_kind_and_points`, `test_human_gate_and_area_labels`, `test_worktree_setting` (three values against both worker modes), `test_no_worktrees_warns`, `test_existing_worktree_counts`, `test_worktree_on_another_branch_is_a_diagnostic`, `test_drift_is_a_warning`, `test_state_json_unchanged`, `test_json_output_keys`, `test_two_runs_are_serialised`.

### Track 3: Team mode and lane plans

- **Dependencies**: Track 2
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py`
  - Modify `docs/reference/cli.md` (the team paragraph of the section)
  - Test `tests/workflow_core/test_orchestrate_team.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** it turns the rules of the `team` skill and `references/lanes.md` into code for a mode that cannot be run on this machine, so the tests are the only check.
- **Acceptance criteria**: every bullet of "Team mode" in the spec has a test; spec requirement 13's command side holds (the command refuses nothing because of who typed it).
- **Estimated complexity**: high

Decisions:

- Team mode is `team_for_repo(root) is not None`. The actor is the member's git email; `project.team.me` null exits 2 with the pointer to `/gin:team-setup`.
- Phase 1 adds the findings of `gin team check-plan` (called in process) and, for a lane plan, that the lead plan declares the lane. An unmet `plan_approved` names `gin record plan-approved --evidence <plan-pr-url> --workflow-id <id>` (spec TQ-1).
- Track beads add `track:<N>` and `--assignee <owner>`. Without `team.beads_sync` only the tracks whose `Owner:` is the current member are created, and the gate is recorded when those exist.
- `external: <plan path>#<N>` and `external: <plan path>#lane-<name>` beads, and lane beads, as the spec lists them; each is found by its exact title before it is created.
- No worktree and no `feat/<topic>` child branch. `<topic>` is `team_pending.topic_of(<plan path>)` (spec TQ-2).
- A lane plan run creates the lane's track beads, their dependencies, the dependency on each `external: <lead plan>#lane-<name>` bead, resolves only these routes, closes the lane bead with `planned in <lane plan path>: <track bead ids>` once every track has a bead, and records no gate.
- The command makes no `gin team sync` call.

Tests: `test_labels_and_assignee`, `test_owner_filter_without_beads_sync`, `test_gate_when_the_members_beads_exist`, `test_plan_approval_read_from_the_epic_bead`, `test_unmet_gate_names_the_record_command`, `test_external_track_bead`, `test_external_lane_bead`, `test_lane_bead_without_tracks`, `test_no_worktree_in_team_mode`, `test_lane_plan_creates_only_missing_beads`, `test_lane_plan_closes_the_lane_bead`, `test_lane_plan_records_no_gate`, `test_lane_plan_refused_while_check_plan_has_findings`, `test_no_sync_call`, `test_member_unknown_exits_2`.

### Track 4: Workspace and the SDD layout

- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py`
  - Modify `docs/reference/cli.md` (the workspace and SDD paragraphs of the section)
  - Test `tests/workflow_core/test_orchestrate_modes.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** the command creates branches in child repositories, fetches, and in team mode pushes; a wrong repository or branch is costly to undo.
- **Acceptance criteria**: every bullet of "Workspace" and "SDD layout" in the spec has a test; spec requirement 8 holds.
- **Estimated complexity**: high

Decisions:

- Phase 1 adds `check_plan_repos` for the plan, a missing clone with `gin workspace clone <repo>`, and, outside team mode, each `Reads:` repository present.
- `Repo:` and `Reads:` lines go into the bead description; `repo` goes into the route. A parent track (`Repo: .` or none) gets no `repo` in its route.
- Outside team mode: per distinct `Repo:` whose child lacks `feat/<topic>`, `git -C <repo> fetch origin` then `git -C <repo> branch feat/<topic> origin/<default_branch>`; then `worktrees.create` with the child as `repo` and the parent as `root`, whatever `project.worktree` says.
- Team mode: the parent's `feat/<topic>` from the parent's `origin/<default_branch>`, pushed with `git push -u origin feat/<topic>`; a branch that exists on origin counts as done.
- SDD layout: the plan must be `<change>/04-plan.md`; the epic is reused; each track bead gets `--spec-id <epic>-<slug>` and one `req:<REQ-ID>` label per id of its `Requirements:` line.

Tests (a local bare repository as `origin`): `test_child_branch_and_worktree`, `test_missing_clone_is_a_diagnostic`, `test_reads_must_be_present_outside_team_mode`, `test_parent_track_has_no_repo`, `test_worktree_despite_setting_never`, `test_team_workspace_pushes_the_parent_branch`, `test_team_workspace_creates_no_child_branch`, `test_sdd_plan_path`, `test_sdd_spec_id_and_req_labels`, `test_sdd_reuses_the_epic`.

### Track 5: Thin skill, plan stage, and the skill tests

- **Dependencies**: Track 4
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/orchestrate/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md`
  - Modify `plugins/gin-workflow/src/references/stage-contract.md`
  - Modify `plugins/gin-workflow/src/skills/team/SKILL.md`, `plugins/gin-workflow/src/skills/sdd/SKILL.md`, `plugins/gin-workflow/src/skills/team/references/lanes.md` (one line each that names the command)
  - Test `tests/workflow_core/test_assignments.py`, `tests/workflow_core/test_skill_routing.py`, `tests/workflow_core/test_token_budget.py`, `tests/workflow_core/test_stage_handoff.py`, `tests/install_smoke_test.sh`
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** text edits under character budgets, with a known list of tests that pin the old phrases.
- **Acceptance criteria**: spec requirements 12, 13, and 14 hold; the plan chain is at most 12,000 characters; the installed build passes `tests/install_smoke_test.sh`.
- **Estimated complexity**: medium

Decisions:

- The orchestrate skill keeps the six items of "The thin skill" in the spec and nothing else. It holds no `gin task create`, `gin task dep add`, `gin routes resolve`, or `gin worktree create`.
- The plan skill: before asking for approval it asks the three approvals when one is due; step 10 becomes `gin orchestrate --plan <path> --workflow-id <id> --check`; step 7 goes; step 11 adds, outside team mode, `gin orchestrate --plan <path> --workflow-id <id> --actor <id>` (with `--no-worktrees` when the skip was approved); the Exit line says not to begin execution.
- The stage contract's first line gains the exception: outside team mode, plan runs `gin orchestrate` after plan approval.
- Each test in spec E-18 that pins a phrase leaving a skill is deleted or rewritten to the new phrase; the rule it guarded is already tested as behaviour in tracks 2 to 4, and the commit message names the behaviour test for each deleted assertion.

Tests: `test_orchestrate_skill_is_thin` (at most 2,500 characters, none of the four calls), `test_plan_skill_runs_orchestrate_outside_team_mode`, `test_plan_skill_asks_the_three_approvals`, `test_plan_skill_checks_with_orchestrate`; the existing chain-cap, setup-guard, hand-off, `team`, `sdd`, and `lanes.md` pointer tests pass unchanged.

### Track 6: Docs in both languages

- **Dependencies**: Track 5
- **Files**:
  - Modify `README.md`, `docs/changelog.md`
  - Modify `docs/index.md`, `docs/index.vi.md`, `docs/getting-started.md`, `docs/getting-started.vi.md`, `docs/roles.md`, `docs/roles.vi.md`
  - Modify `docs/reference/skills.md`, `docs/reference/skills.vi.md`
  - Modify `docs/concepts/lifecycle.md`, `docs/concepts/state-model.md`, `docs/concepts/architecture.md` and the `.vi.md` twin of each that exists
  - Modify `docs/starters/greenfield.md`, `docs/starters/brownfield.md` and their `.vi.md` twins
  - Modify `docs/guides/ai-strategy.md`, `docs/guides/team.md`, `docs/guides/workspace.md`, `docs/guides/sdd.md`, `docs/guides/use-cases.md`, `docs/guides/claude-workflow.md`, `docs/guides/customizing-templates.md`, `docs/guides/windows.md` and the `.vi.md` twin of each that exists
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** the same two facts repeated across many pages in two languages.
- **Acceptance criteria**: `gin docs check` passes; `grep -rn "orchestrate" docs README.md` shows no page that tells a solo user to type `/gin:orchestrate` as a required step; each English edit has its Vietnamese twin.
- **Estimated complexity**: low

Decisions:

- The two facts: outside team mode there are four typed stages and the plan stage runs `gin orchestrate` after approval; in team mode `/gin:orchestrate` stays a typed stage and runs the same command.
- `docs/guides/ai-strategy.md`: "Create track beads by hand" becomes `gin orchestrate`.
- `docs/concepts/lifecycle.md`: the stage table, the sentence that a stage never starts the next one (with the exception), and the workspace sentence.
- The changelog entry goes under `## [Unreleased]`, `### Added` for the command and `### Changed` for the stage count.

## Integration

- **Branch**: `feat/cli-orchestrate`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `python3 -m pytest -n auto` passes with `bd` off PATH (before a release tag only)
- [ ] `gin docs check` passes
- [ ] `./install.sh`, then in a scratch repository: plan approval runs `gin orchestrate`, a second run reports `existing` for every bead
- [ ] The ship note records the main-session prompt tokens and the model turns of the orchestrate stage before and after, from a transcript scan (spec requirement 16)
- [ ] Team behaviour is checked on the team's project before the release that carries it

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-cli-orchestrate`; track beads close after tests and review pass.
- `gin-workflow-cli-ship` is planned on its own branch and shares two decisions with this plan: `--workflow-id` defaults to `default-workflow`, and machine output is `--format json`.
