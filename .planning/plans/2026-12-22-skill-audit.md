# Plan: Skill text audit for current models

Epic: gin-workflow-skill-audit
Spec: `.planning/specs/2026-12-22-skill-audit-design.md`

## Goal

Every skill and agent of the three plugins states the outcome it wants in the fewest words that still hold the rules, measured before and after. The text stops disagreeing with itself and with the CLI, and a new session loads less at start.

## Architecture

Three small CLI changes come first: the `gin prime` card cuts each Beads memory, `gin milestone show --json` gains four values, and `gin setup doctor` reports a `bd prime` hook. Then the two unused components go. Then the text is rewritten in seven file groups, one track per group, each with a rule inventory before the rewrite and a check of every row by a fresh reviewer after it. The last track measures the result and checks the rules that cross groups.

The text files keep their place and their loading path. Two things move: the reviewer's rules go from the `review` skill into `agents/code-reviewer.md`, and the session's sections of `qa-track` go into a sibling file. After this epic no agent reads a stage skill.

## Tech Stack

Markdown skills and agents, Python 3 standard library (`workflow_core`), one JavaScript workflow (`run-tracks.js`), unittest through `python3 -m pytest -n auto`, Bash and PowerShell installers, English and Vietnamese docs.

## Global Constraints

From the spec:

- Out of scope: the fragments under `plugins/gin-workflow/src/templates/stage/` and `plugins/gin-workflow/src/references/stage-contract.md`; the rule packs under `plugins/gin-workflow/src/rules/` and the artifact templates; new behaviour in a skill beyond the rows of the decisions table; an eval suite and checks on harnesses other than Claude Code; the content of the Beads memories.
- No cap in `tests/workflow_core/test_token_budget.py` is raised.
- Every team, workspace, and SDD rule ends as kept or guarded by the CLI.
- `gin milestone show --json` only gains fields, because gin-console reads it.
- The doctor changes no file, and its exit code stays 0.
- `CARD_CAP` stays at 9,500.
- A version bump and the changelog entry belong to the release steps of `docs/contributing.md`, after this epic.
- `gin-workflow-60uw`, `gin-workflow-o9ts`, `gin-workflow-batch-discuss`, `gin-workflow-team-onboarding`, and issue 72 merge before this epic starts or after it ships.

Added by this plan:

- The stage fragments name places in the skills. These names and numbers stay valid: `execute` sections 1 to 4, "Select and review" steps 2 and 4, and "Complete" step 3; `review` "Requesting" step 1; `quick` steps 7 and 9; `plan` step 1, and its steps 1 to 9 and 10 as `plan-handover.md` names them; `discuss` steps 5 to 8; `progress` step 3; the "Covering cases" section of `qa-track`.
- The first lines of a stage skill (the inlined `gin stage` call and the numbered fallback step) do not change.
- No track runs an installer against the real home folder. The workers of this epic run on the installed copy, which changes only after ship.

## Objective

The seven text groups meet the six audit criteria of the spec, every inventory row has a confirmed result, the decisions table is applied, both unused components are gone, the three CLI changes are tested, and the measured totals are lower than the baseline.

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
- Problem statement: skill text written for older models repeats itself, mixes readers, and in about a dozen places contradicts other text or the CLI; the memories on the `gin prime` card are the larger part of what a session loads at start.
- Success criteria: the Testing section of the spec.
- Constraints: see Global Constraints.
- Non-goals: see the out-of-scope lines above.

## Approach Options
### Option 1: One track per file group, one after another
- Summary: each group is read by one kind of reader or used in one kind of work; tracks run in order on `feat/skill-audit`.
- Pros: `tests/workflow_core/test_skill_routing.py` pins text of nearly every skill, and sequential tracks edit it without conflicts; a rule that moves between groups has its new home before the old one goes.
- Cons: longer wall-clock time.

### Option 2: Parallel tracks in worktrees
- Summary: split the shared text tests by group first, then rewrite the groups together.
- Pros: faster.
- Cons: an extra refactor of the test files; the moves between `review`, `execute`, and the agents still need an order.

### Recommended Approach
- Selected option: Option 1.
- Rationale: the shared test files and the moves between groups make the parallel split cost more than it saves.

## Scope
- In scope: the seven items of the spec's scope, plus the self-check line of `plugins/gin-workflow/src/workflows/run-tracks.js`, which today sends the developer agent to the `review` skill.
- Out of scope: see Global Constraints. CLI messages that print a bare `/setup` stay as they are.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: The text tracks share test_skill_routing.py and move rules between groups, so they run one after the other.
```

## Rewrite procedure

Tracks 5 to 11 follow this procedure. The developer and the reviewer both read it, with the sections "Readers", "Audit criteria", "Decisions on text that disagrees", and "Tests that pin text" of the spec.

1. Write the inventory `.planning/reviews/gin-workflow-skill-audit/<file named by the track>` before changing any text, and commit it. One row per rule, in a table with the columns `#`, `Rule`, `Source` (`file:line` at the commit the track starts from), `Guard` (a CLI test, a text test, or `none`), and `Result` (empty). A rule is any sentence that changes what the reader does: a condition, an exception, a command, a flag, an order, a value, a stop.
2. Rewrite the files to the six criteria, each in the fewest words that still hold its rules. Adding an outcome line is not a rewrite: a file ends shorter than at the start commit, or the inventory says why it could not. Fill `Result` for each row with one of: `kept: <file:line>`; `cli: <test name>`, only when that test fails without the behaviour; `decision: <row of the decisions table>`.
3. A rule worth dropping that fits none of the three stops the track: report `needs_clarification` with the rule and its source. Never drop it silently, and never add a rule.
4. Check every command, flag, path, skill name, and config key left in the text against `--help` output or a grep (criterion 6). Run the tests that read plugin text, about 12 seconds, and the other test files the track lists:
   `python3 -m pytest -n auto -q tests/test_no_direct_bd.py tests/gin_qa/test_packaging.py tests/gin_ba/test_ba_packaging.py tests/workflow_core/test_{token_budget,skill_routing,skill_visibility,agent_files,harness_packaging,stage_brief,stage_handoff,stage_routes,gin_router,epic_comments,role_aware_skills,rule_packs,reviewer,workflow_script,assignments,agents_block,config_examples,docs_coverage,no_verify_stage,tech_doc_skill,write_doc_skill,rename_sweep,snapshot,retired_extension_sweep,retired_usage_sweep}.py`
   When a line of `tests/install_smoke_test.sh` pins wording the track changes, update that line and run the script; it is not part of pytest.
   The whole suite takes about 19 minutes on this machine, longer than one command may run, so an agent does not start it. The dispatching session runs it before it closes the track.
5. Update a test that pins changed wording as "Tests that pin text" says. A test that goes is named in the inventory with the CLI test that covers it.
6. Commit the rewrite, its tests, and the filled inventory as one commit, so it reverts alone.
7. The reviewer reads the old text with `git show <base>:<file>`, confirms the result of each row in the tree, and looks for rules of the old text that have no row. A wrong, empty, or missing row is a blocking finding, and so is a file that grew or stayed the same without a reason in the inventory, or a passage that several files of the group still repeat. The report carries the note `inventory: <n> of <n> rows confirmed`; approval needs that note.

## Tasks
### Track 1: Prime card cuts memories, and the baseline
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/prime.py:24-32,548-571` (constant and `finish()`)
  - Modify `docs/reference/cli.md:100-115` (the memories lines of `gin prime`)
  - Modify `docs/guides/claude-workflow.md:47-49` (what the card carries)
  - Modify `docs/guides/claude-workflow.vi.md:47-49` (Vietnamese twin)
  - Create `.planning/reviews/gin-workflow-skill-audit/measurement.md`
  - Test `tests/workflow_core/test_prime.py:449-490`
  - Test `tests/workflow_core/test_prime_team.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one function with a clear spec; the edge cases are the room calculation and the hint line.
- **Acceptance criteria**: the tests below pass; `measurement.md` holds the baseline; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - A memory prints as `- <key>: <value>`. The value has its whitespace joined to single spaces, as today, and is cut to its first 160 characters followed by `…` when longer. A value of exactly 160 characters is not cut. `_cut()` is not reused, because it counts the dots inside the limit.
  - When at least one printed value was cut, the line `Cut memories end with …; bd recall <key> prints the full text` comes after the memories and after a `+N more: bd memories` line, right before `REFERENCE`. `bd memories <key>` is not named, because it cuts the text too.
  - The room calculation reserves the hint line whenever any value is cut, so the card never passes `CARD_CAP`.
  - `measurement.md` starts with the method, then a table with a `Before` column filled now and an `After` column left empty for Track 12. The method: `git archive <commit>` of the three `plugins/<name>/src` folders into a scratch folder, each copied to `<scratch>/skills/gin`, `gin-qa`, and `gin-ba`, then `CLAUDE_CONFIG_DIR=<scratch> claude plugin details <plugin>`. This measures a commit without touching the installed plugins. Its always-on figures are lower than those in the spec (about 1,151, 273, and 103 tokens at 59427977, against 1,610, 391, and 159 from the installed copy), so before and after both use it.
  - The table rows: characters of each `SKILL.md`, agent, sibling, and reference file; always-on tokens and the sum of on-invoke tokens per plugin; characters of `gin prime --workflow-id gin-workflow-skill-audit` run from the source at that commit; the lines of `python3 -m workflow_core.budget --report`. Before is commit `59427977`.
- **Interfaces**:
  - `prime.MEMORY_CAP: int = 160`.
  - `prime.finish(lines, memo)` keeps its signature.
- **Tests**:
  - `test_a_long_memory_is_cut_and_the_card_names_recall`: a value of 161 characters prints 160 and `…`, and the hint line stands right before `REFERENCE`.
  - `test_a_memory_at_the_cap_is_whole`: 160 characters print unchanged and no hint line appears.
  - `test_memories_that_fit_are_all_shown_and_the_reference_ends_the_card`: unchanged.
  - `test_memories_that_do_not_fit_end_with_more`: many long values stay within `CARD_CAP`, with the `+N more` line, the hint line, and `REFERENCE` last.

### Track 2: Milestone values in the CLI
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/milestone.py:540-581` (a new function and `show_payload`)
  - Modify `docs/reference/json.md:156-201` (new rows)
  - Modify `docs/reference/json.vi.md` (Vietnamese twin of the rows)
  - Modify `docs/reference/cli.md:363-376` (one sentence on the new values)
  - Test `tests/workflow_core/test_milestone.py`
  - Test `tests/workflow_core/test_milestone_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a pure function over data the module already computes; the definitions are fixed below.
- **Acceptance criteria**: the tests below and `tests/workflow_core/test_json_contract.py` pass; no existing key changes; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - The values are top-level keys of `show --json` only. `list --json`, the text output of `show`, and `schema` (1) do not change.
  - The estimate of an epic is `epic_days(epic, pace)`, the value of `epics[].estimate_days`.
  - `estimate_accuracy`: the sum of estimates over the sum of `actual_days`, over the closed epics without points that have both; two decimals; null without such an epic.
  - `capacity.days`: `lanes_of(milestone, default_lanes)` times the working days, Monday to Friday, from `start` to `end`, both included. `away` days are not subtracted.
  - `capacity.estimate_days`: the sum of the estimates of all epics of the milestone that have one; 0 without any.
  - `capacity_used`: the sum of the estimates of the closed epics over `capacity.days`; two decimals; null when no closed epic has an estimate or `capacity.days` is 0.
  - `completion_percent`: closed epics over all epics of the milestone, as a whole percent; null without epics.
- **Interfaces**:
  - `milestone.totals(milestone, beads, today, default_lanes=1, pace=DEFAULT_PACE) -> dict[str, Any]` with the keys `completion_percent: int | None`, `estimate_accuracy: float | None`, `capacity_used: float | None`, `capacity: {"days": int, "estimate_days": int}`.
  - JSON rows: `completion_percent`, `estimate_accuracy`, `capacity_used`, `capacity`, `capacity.days`, `capacity.estimate_days`.
- **Tests**, in a new class `TotalsTests` of `test_milestone.py`:
  - `test_capacity_counts_monday_to_friday_with_both_ends`: a period from a Monday to the Friday of the next week with 2 lanes gives 20.
  - `test_capacity_ignores_away_days`.
  - `test_estimate_accuracy_leaves_out_epics_with_points`.
  - `test_estimate_accuracy_is_null_without_a_measured_epic`.
  - `test_capacity_used_counts_closed_epics_only`.
  - `test_capacity_used_is_null_without_estimates_or_working_days`: also a period that is one weekend.
  - `test_completion_percent`: 1 of 3 gives 33; no epics gives null.
  - In `test_milestone_cli.py`, `test_show_json_carries_the_totals`: the four keys are in the output.

### Track 3: Doctor reports a `bd prime` hook
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:66-80` (the settings reader)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/setup_service.py:512-527` (the check)
  - Modify `docs/reference/cli.md:40-56` (the check in the `doctor` text)
  - Test `tests/workflow_core/test_setup_cli.py`
  - Test `tests/workflow_core/test_execute_prepare.py:410-425`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one read-only check that reuses an existing reader; the settings shape and the cases are given.
- **Acceptance criteria**: the tests below pass; doctor writes nothing; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - The loop over the three settings files in `_workflows_off` becomes a function that yields each readable file and its mapping. `_workflows_off` and the doctor both use it, and `_workflows_off` behaves as before. `setup_service` imports it inside `doctor`, as it does for other modules.
  - The check runs when the main harness is `claude` and `providers.task_tracking` is `beads`; on the markdown backend the card carries no memories.
  - A hook counts when an entry under `hooks.SessionStart[].hooks[]` has a `command` that matches `\bbd prime\b`. Any other shape is skipped without an error.
  - `checks_details["bd_prime_hook"] = {"files": [<path>, ...]}`, only when a file has the hook. `checks` gets no key, so `status` and the exit code do not change.
  - One action per command: `beads: the gin prime card already carries the memories; remove the bd prime hook with bd setup claude --remove` for the project files, and the same line ending in `bd setup claude --remove --global` for the user file. bd 1.0.5 removes the project files without `--global` and the user file only with it (checked on 2026-12-22 in a scratch home).
- **Interfaces**:
  - `execute.claude_settings(checkout: Path) -> Iterator[tuple[Path, Mapping[str, Any]]]`, in the order user file, `.claude/settings.json`, `.claude/settings.local.json`.
- **Tests**:
  - In `test_setup_cli.py`, with `CLAUDE_CONFIG_DIR` set to a temporary folder:
    - `test_doctor_reports_a_bd_prime_hook_in_the_project`: the detail names the file, one action, exit 0, `status` unchanged.
    - `test_doctor_names_the_global_flag_for_the_user_settings`.
    - `test_doctor_ignores_a_gin_prime_hook_and_a_malformed_hooks_value`.
    - `test_doctor_skips_the_bd_prime_check_on_another_harness_and_on_markdown`.
  - `test_execute_prepare.py`: the `disableWorkflows` cases pass unchanged.

### Track 4: Remove `qa-agent` and `parallel-agents`
- **Dependencies**: none
- **Files**:
  - Delete `plugins/gin-workflow/src/agents/qa-agent.md`
  - Delete `plugins/gin-workflow/src/skills/parallel-agents/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/execute/workflow.md` (only a rule that no other file holds)
  - Modify `install.sh:654,889-897` (rename list and project cleanup)
  - Modify `install.ps1:398,967` (the same two places)
  - Modify `docs/reference/skills.md:38` (row goes)
  - Modify `docs/reference/skills.vi.md:38` (row goes)
  - Modify `docs/contributing.md:38` (list of renamed skills)
  - Modify `README.md:112` (list of lifecycle skills)
  - Create `.planning/reviews/gin-workflow-skill-audit/04-removed.md`
  - Test `tests/install_smoke_test.sh:163,170,268,433`
  - Test `tests/install_smoke_test.ps1:427`
  - Test `tests/workflow_core/test_token_budget.py:13`
  - Test `tests/workflow_core/test_skill_visibility.py:16`
  - Test `tests/workflow_core/test_skill_routing.py:355-359`
  - Test `tests/workflow_core/test_agent_files.py:48-58`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** mechanical removal across two installers and their tests, with one judgement on which rule survives.
- **Acceptance criteria**: `bash tests/install_smoke_test.sh` and `python3 -m pytest -n auto tests/workflow_core` pass; `grep -rn "qa-agent\|parallel-agents"` outside `.planning/`, `docs/changelog.md`, the cleanup code of the installers, and tests that assert absence finds nothing; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - `04-removed.md` lists each rule of the two files with the file that already holds it, or `none`. The cases that must not run in parallel (related failures, exploratory debugging, work that needs the whole system, agents that edit the same files) move to `execute/workflow.md` when no other file holds them. That file stays under its 3,000 character cap.
  - The loop that renames skills for OpenCode loses `parallel-agents`. `gin-parallel-agents` stays in the project cleanup lists.
  - A project install for Claude Code, Codex, or Antigravity copies skills over the old folder and never deletes one. The cleanup therefore also removes `skills/parallel-agents` when its `SKILL.md` contains `one bounded agent per domain`, and `agents/qa-agent.md` when it contains `Verifies assigned Beads work`. The text check protects a project's own files, as the existing check for `skills/report` does.
  - `install_smoke_test.ps1` cannot run on this machine, because PowerShell is not installed. The report says so, and the `windows` job of `test.yml` runs it before the release.
- **Interfaces**: none.
- **Tests**:
  - Both smoke tests assert that the two components are absent from each built bundle, and that a project install removes an old `skills/parallel-agents` with gin's text and keeps one with other text.
  - `test_deleted_agents_do_not_exist` also names `qa-agent`.
  - `test_ready_work_excludes_prep_tasks` checks `progress` only.

### Track 5: Agents, review, and review response
- **Dependencies**: Track 4
- **Files**:
  - Modify `plugins/gin-workflow/src/agents/developer.md`
  - Modify `plugins/gin-workflow/src/agents/code-reviewer.md`
  - Modify `plugins/gin-workflow/src/agents/agent-researcher.md`
  - Modify `plugins/gin-workflow/src/agents/docs-writer.md`
  - Modify `plugins/gin-workflow/src/skills/review/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/review/ledger.md`
  - Modify `plugins/gin-workflow/src/skills/review-response/SKILL.md`
  - Modify `plugins/gin-workflow/src/references/docs-style.md`
  - Modify `plugins/gin-workflow/src/references/shape-backend.md`
  - Modify `plugins/gin-workflow/src/references/shape-frontend.md`
  - Modify `plugins/gin-workflow/src/workflows/run-tracks.js:67-70` (the self-check line)
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/05-agents-review.md`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_agent_files.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_reviewer.py`
  - Test `tests/workflow_core/test_rule_packs.py`
  - Test `tests/workflow_core/test_workflow_script.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/workflow_core/test_stage_routes.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** rules move between a skill, two agents, and a workflow prompt; a lost rule weakens every later review.
- **Acceptance criteria**: the Rewrite procedure is complete; no file under `agents/` and no prompt in `run-tracks.js` sends an agent to a stage skill; each agent file is within 4,000 characters; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - `developer.md` line 9 loses its pointer to the `execute` and `quick` skills. The rules of `execute` section 2 that a worker needs are stated in the agent file.
  - The section "Reviewing (reviewer)" of the `review` skill moves into `code-reviewer.md`, and the generic checklists of that file shrink to make room. Picking a fresh reviewer, `allow_self_review_fallback`, and the human decision when no route is left stay in `review`, because the session acts on them. Rules that apply only with the ledger stay in `ledger.md`, which the reviewer reads by the path it is given.
  - The definition of a blocking finding has one home, `code-reviewer.md`. `review` and `review-response` say "blocking finding" and "note" without defining them.
  - Severities are `CRITICAL`, `IMPORTANT`, `MINOR`, and `SUGGESTION`; the first two block. A finding is `CRITICAL` or `IMPORTANT` only when it shows wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss. The grading lines for `critical` rules, `lean` rules, and docs findings (`docs-style.md:43`) say so: outside those four cases a finding is `MINOR`.
  - `code-reviewer.md` says "change no implementation file" in place of "Do not modify files", the wording of the `review` skill.
  - A self check is recorded with `gin reviewer record --mode self_check`. The words "nothing else here applies" go. The rule "never skip a review" names its exception, `self_check`.
  - `run-tracks.js` states the self check in the prompt: re-read the diff for debug leftovers, secrets, and test coverage, and fix what you find. The `gin reviewer record` command in that line does not change.
  - `project.run_at`: the developer and the reviewer run the tests of the changed code with `push` or `host`.
  - The agent files keep concrete steps and exact commands. `agent-researcher.md` keeps its `model:` and `effort:` lines.
- **Interfaces**: the report lines `spec: approved|changes requested` and `code: approved|changes requested`, and the four worker statuses, do not change.
- **Tests**:
  - `test_agents_do_not_read_a_stage_skill` in `test_agent_files.py`: no agent file names a stage skill as instructions to follow.
  - `test_the_reviewer_holds_the_severity_rule`: the four severities and the blocking rule are in `code-reviewer.md`, and the definition is in no other skill or agent file.
  - `test_the_self_check_prompt_names_no_skill` in `test_workflow_script.py`.

### Track 6: Execute and its helper skills
- **Dependencies**: Track 5
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/execute/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/execute/workflow.md`
  - Modify `plugins/gin-workflow/src/skills/execute/scheduled.md`
  - Modify `plugins/gin-workflow/src/skills/execute/references/delegation-policy.md`
  - Modify `plugins/gin-workflow/src/skills/execute/references/result-contract.md`
  - Modify `plugins/gin-workflow/src/skills/schedule/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/worktrees/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/debugging/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/learn/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/qa-track/SKILL.md`
  - Create `plugins/gin-workflow/src/skills/qa-track/session.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/06-execute.md`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_assignments.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/gin_qa/test_packaging.py:100-111`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** the execute loop has many conditions and three paths, and a wrong step runs unattended.
- **Acceptance criteria**: the Rewrite procedure is complete; the stage chain of `execute` is not larger than 7,094 characters; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - `execute` section 2 addresses the dispatching session only. Worker rules that Track 5 put into `developer.md` leave it. `gin rules --files` and the greenfield line stay in both files, because `test_token_budget.py` pins them and each reader acts on them.
  - `delegation-policy.md` and section 3 of the skill state the bounded context once.
  - `learn` line 16: `gin execute close` posts the `[gin learn]` comments of an unattended workflow run; in the session path the session posts them.
  - `worktrees`: `gin review` in line 42 becomes `gin reviewer`. Its three pointers to the stage contract become the rule itself: skipping a worktree the project asks for needs the user's approval, recorded in the bead notes; push only in team mode. The second heading numbered 3 is renumbered.
  - `debugging` description: `Use when a gin stage or track meets a bug, test failure, or build failure, to find the root cause before fixing.` The narrower trigger is intended.
  - `schedule` step 7: invoke the `execute` skill with `--scheduled <workflow_id>`.
  - `qa-track/SKILL.md` keeps what the worker does. The sentence on dispatching `gin:developer` goes to `execute` section 3. "Ship check", "Review coverage", "QA state", and "Covering cases" move to `session.md`, and `SKILL.md` ends with one line that names these four sections and the file. The core test that bans `gin-qa` outside `qa-track` allows `session.md`.
- **Interfaces**: the result fields of `result-contract.md` equal the schemas in `run-tracks.js` and do not change.
- **Tests**:
  - `test_qa_track_names_its_session_sections`: the four section names are in `SKILL.md` and are headings of `session.md`.
  - `test_schedule_invokes_the_execute_skill`.
  - `test_ship_runs_the_gin_qa_check` and `test_sdd_reviewer_reads_gin_qa_plan` read the commands from `session.md`.

### Track 7: The other stage skills
- **Dependencies**: Track 6
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/discuss/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/plan/plan-schema.md`
  - Modify `plugins/gin-workflow/src/skills/orchestrate/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/ship/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/workflow/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/progress/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/quick/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/gin/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/gin/plan-handover.md`
  - Modify `plugins/gin-workflow/src/references/epic-kinds.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/07-stages.md`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_gin_router.py`
  - Test `tests/workflow_core/test_epic_comments.py`
  - Test `tests/workflow_core/test_role_aware_skills.py`
  - Test `tests/workflow_core/test_stage_handoff.py`
  - Test `tests/workflow_core/test_assignments.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/install_smoke_test.sh:183-203` (line 199 pins the old `/discuss <epic-id>`)
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `medium`
- **Why:** nine stage skills with gates and approvals; judgement on what a strong model still needs, inside fixed step numbers.
- **Acceptance criteria**: the Rewrite procedure is complete; no stage chain grows over its baseline; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - `Next:` line in `orchestrate`, `ship`, and `plan`: show the line of the command unless the `gin` skill invoked the stage. `plan` gives the same condition for the `gin orchestrate` output it shows.
  - `discuss` line 18: the hard gate names its exception, a change that goes through `quick`.
  - `quick` step 4: `quick` runs the `verify_commands` the CLI returns, which with `host` are lint and typecheck. The wording separates this from the developer and the reviewer, who run the tests of the changed code.
  - `ship` step 2: `gin:code-reviewer` reviews the branch diff. The words "as the `review` skill's reviewer" go. The QA check points to the "Ship check" section of `qa-track`.
  - `plan-handover.md` keeps the text that repeats step 10 of `plan`, because the session that approves the plan has not loaded the `plan` skill; `test_gin_router.py` guards it.
  - `plan-schema.md` keeps every field name and the `execution_strategy` block, because `gin orchestrate` parses them.
- **Interfaces**: none.
- **Tests**:
  - `test_a_stage_leaves_the_next_line_to_the_router` in `test_stage_handoff.py`: the three skills name the exception.
  - `test_discuss_names_the_quick_exception`.

### Track 8: SDD, team, and setup skills
- **Dependencies**: Track 7
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/sdd/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/team/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/team/references/hosts.md`
  - Modify `plugins/gin-workflow/src/skills/team/references/lanes.md`
  - Modify `plugins/gin-workflow/src/skills/team/references/workspace.md`
  - Modify `plugins/gin-workflow/src/skills/team-setup/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/setup/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/migrate-specs/SKILL.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/08-modes.md`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_role_aware_skills.py`
  - Test `tests/workflow_core/test_config_examples.py`
  - Test `tests/workflow_core/test_stage_handoff.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/install_smoke_test.sh:183-203` (only a line that pins changed wording)
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `medium`
- **Why:** the densest rule text of the plugin, and the spec keeps every team, workspace, and SDD rule.
- **Acceptance criteria**: the Rewrite procedure is complete; no row of this inventory ends as `decision` unless the decisions table names it; `sdd` and `team` are each within 6,000 characters; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - Long paragraphs that hold several rules (`sdd` discuss step 3, `team` plan and ship) become lists, one rule per item. More line breaks are fine; the character caps still hold.
  - The pointers to the stage contract in `migrate-specs`, `sdd`, and `team` become the rule: ask the user for explicit approval before a pull request, a merge, or the migration, and give the pull request link or the merge commit in the handoff.
  - The headings that `test_token_budget.py` lists for `sdd` and `team` stay, because the fragments and the stages use them.
- **Interfaces**: none.
- **Tests**: `test_on_demand_skills_do_not_cite_the_stage_contract`: `migrate-specs`, `worktrees`, `sdd`, and `team` do not contain `stage-contract`.

### Track 9: Roadmap, allocate, milestone, and retro
- **Dependencies**: Track 2, Track 8
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/roadmap/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/roadmap/references/capability-epics.md`
  - Modify `plugins/gin-workflow/src/skills/roadmap/references/manager-view.md`
  - Modify `plugins/gin-workflow/src/skills/roadmap/references/milestone-plan.md`
  - Modify `plugins/gin-workflow/src/skills/roadmap/references/story-points.md`
  - Modify `plugins/gin-workflow/src/skills/roadmap/references/way-of-working.md`
  - Modify `plugins/gin-workflow/src/skills/allocate/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/allocate/references/prep-catalog.md`
  - Modify `plugins/gin-workflow/src/skills/milestone-close/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/retro/SKILL.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/09-roadmap.md`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_epic_comments.py`
  - Test `tests/workflow_core/test_agents_block.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/workflow_core/test_milestone_cli.py`
  - Test `tests/install_smoke_test.sh:183-203` (only a line that pins changed wording)
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `medium`
- **Why:** the largest group; the skills write Beads and a file that gin-console parses, so order and labels matter.
- **Acceptance criteria**: the Rewrite procedure is complete; `milestone-close` and `milestone-plan.md` state no formula for the four values; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - `milestone-close` reads `completion_percent`, `estimate_accuracy`, `capacity_used`, and `capacity` from the `gin milestone show <id> --json` run at the start, before any epic moves. The definitions on lines 31 and 32 go; their guard is `TotalsTests`. The label order and wording of the `[gin close]` comment and the `Result:` block do not change.
  - `milestone-plan.md` takes the capacity and the sum of the estimates from `capacity`. In team mode the bound stays the scarcest role group of the Load block, which the CLI does not compute.
  - The setup guard in `roadmap`, `allocate`, `milestone-close`, and `retro` has one home, the CLI: run `gin milestone list --json`, and when it says `gin setup is required`, tell the user to run `/gin:setup` once and stop. The Beads requirement of `milestone-close` and `retro` comes from the same command, which exits 1 on another backend. `roadmap` and `allocate` go on after that second message where they do today.
  - `story-points.md` keeps the point scale and its examples, because choosing points is a judgement.
- **Interfaces**: none.
- **Tests**:
  - `test_milestone_close_moves_spillover_and_records_the_result`: `both ends included` leaves the pinned list; `completion_percent` and `capacity` join it.
  - `test_the_setup_guard_is_the_cli`: the four skills do not contain `effective-config.yaml` as a guard and do contain `gin setup is required`.
  - `test_list_without_setup_names_setup` in `test_milestone_cli.py`: exit 1 and the message `gin setup is required`. No test covers it today.

### Track 10: Documentation and one-off skills
- **Dependencies**: Track 9
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/tech-doc/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/tech-doc/references/jvm-data.md`
  - Modify `plugins/gin-workflow/src/skills/tech-doc/references/jvm-routes.md`
  - Modify `plugins/gin-workflow/src/skills/tech-doc/references/webview-shells.md`
  - Modify `plugins/gin-workflow/src/skills/explain/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/write-doc/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/beads-migration/SKILL.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/10-docs-skills.md`
  - Test `tests/workflow_core/test_tech_doc_skill.py`
  - Test `tests/workflow_core/test_write_doc_skill.py`
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_rule_packs.py`
  - Test `tests/workflow_core/test_agents_block.py`
  - Test `tests/workflow_core/test_harness_packaging.py`
  - Test `tests/install_smoke_test.sh:183-203` (only a line that pins changed wording)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** self-contained skills with no gate and few links to other groups; the procedure and the criteria bound the work.
- **Acceptance criteria**: the Rewrite procedure is complete; the on-invoke figure of `tech-doc` is lower than its baseline; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - `tech-doc` keeps its output file names and required sections, which other skills read by name.
  - `beads-migration` keeps every command and its order, because each step is fragile, and keeps its job.
  - The tables in the `jvm-*` and `webview-shells` references are lookup data for evidence. Only prose around them is cut.
- **Interfaces**: none.
- **Tests**: the existing tests of the group, updated under "Tests that pin text".

### Track 11: gin-qa and gin-ba
- **Dependencies**: Track 6
- **Files**:
  - Modify `plugins/gin-qa/src/agents/e2e-tester.md`
  - Modify `plugins/gin-qa/src/skills/cases/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/e2e/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/e2e/references/explore-case.md`
  - Modify `plugins/gin-qa/src/skills/parity/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/report/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/run/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/setup/SKILL.md`
  - Modify `plugins/gin-qa/src/skills/tests/SKILL.md`
  - Modify `plugins/gin-ba/src/skills/capture/SKILL.md`
  - Modify `plugins/gin-ba/src/skills/capture/references/legacy-description.md`
  - Modify `plugins/gin-ba/src/skills/mockup/SKILL.md`
  - Modify `plugins/gin-ba/src/skills/mockup/references/mockup-html.md`
  - Modify `docs/reference/skills.md`
  - Modify `docs/reference/skills.vi.md`
  - Create `.planning/reviews/gin-workflow-skill-audit/11-addons.md`
  - Test `tests/gin_qa/test_packaging.py`
  - Test `tests/gin_qa/test_cases_cli.py`
  - Test `tests/gin_ba/test_ba_packaging.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** two add-ons with their own tests and few links to the core; the procedure bounds the work.
- **Acceptance criteria**: the Rewrite procedure is complete; `python3 -m pytest -n auto tests/gin_qa tests/gin_ba` passes; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Follow `## Rewrite procedure` of `.planning/plans/2026-12-22-skill-audit.md`.
  - The first pass (commit `2784452e`) added an outcome line to each gin-qa skill and changed nothing else, so every gin-qa skill grew and gin-ba did not change. Its outcome lines and `/gin:setup` stay. The second pass applies criteria 2, 3, and 5 to all thirteen files and starts from the inventory `11-addons.md`, whose rows get new results.
  - The precondition that setup has run has one home, the CLI: outside a set up project every `gin-qa` command prints `gin setup is required` and exits 2. The five skills that spell out `effective-config.yaml` say it in one short sentence: when a command says that, tell the user to run `/gin:setup` and stop. What to install when `gin-qa` is not on `PATH` stays.
  - `e2e-tester.md` is a worker file: its steps and commands stay concrete. It and `explore-case.md` repeat each other for a session without subagents; that repeat stays only where the reader of one file does not have the other.
  - gin's own commands carry their prefix here too: `/setup` becomes `/gin:setup`.
  - The HTML contract in `mockup-html.md` and the field list in `legacy-description.md` stay complete, because `sdd` reads their output.
- **Interfaces**: none.
- **Tests**: the existing tests of the group, updated under "Tests that pin text".

### Track 12: Result and cross-group checks
- **Dependencies**: Track 1, Track 3, Track 10, Track 11
- **Files**:
  - Modify `.planning/reviews/gin-workflow-skill-audit/measurement.md` (the `After` column)
  - Modify `docs/contributing.md:97-101` (the authoring rules of the audit)
  - Test `tests/workflow_core/test_skill_visibility.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** measurement by a fixed method, one text test, and a read across groups.
- **Acceptance criteria**: the always-on total, the sum of the on-invoke figures, and the size of the `gin prime` card are each lower than the baseline; each file that grew has a reason in `measurement.md`; every row of the inventories 05 to 11 has a result; `python3 -m pytest -n auto`, `bash tests/install_smoke_test.sh`, and `mkdocs build --strict` pass; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Measure with the method in `measurement.md`, at the last commit of Track 11. The card is printed from the source of each commit with the same Beads memories, so both values are taken again in this track.
  - Check criterion 3 across groups: list each rule that two files still state, and report it as `needs_clarification` when it is not one of the repeats below. This track edits no skill.
    - Kept by this plan: `gin rules --files`, the greenfield line, `plan-handover.md`, the setup sentence of the four milestone skills (Track 9), and the precondition sentence of the five gin-qa skills (Track 11).
    - Accepted by a track review with a reason: the save question with `gin commit` in the gin-qa skills, each with its own paths; the choice of the active milestone in `retro` and `milestone-close`; the estimate of files and modules in `gin` and `quick`, two entry points that run before the other is loaded; the `gin specs assets confirm` line in `capture` and `mockup`.
    - List every repeat of both kinds in `measurement.md` with its reason.
  - `measurement.md` also says that `discuss` step 1 names `plan-schema.md` for the researcher routes, a file of about 3,500 characters that the budget report does not count.
  - The new text test allows the quoted CLI message in `team/references/lanes.md` (`run /plan for it`). A skill that breaks the test otherwise is reported, not edited.
  - The dispatching session runs the whole suite, because it takes longer than one command of an agent may run. The track runs the text tests of the Rewrite procedure, the smoke test, and `mkdocs build --strict`.
  - `docs/contributing.md` gets the six criteria in one short list, for whoever writes the next skill.
  - `mkdocs` is not installed on this machine: install `requirements-docs.txt` into a virtual environment in the scratch folder.
- **Interfaces**: none.
- **Tests**:
  - `test_slash_names_carry_the_plugin_prefix`: in the skills, agents, and references of the three plugins, no slash name of a gin, gin-qa, or gin-ba skill appears without its plugin prefix, and each prefixed name exists.

## Integration
- **Branch**: `feat/skill-audit`
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes, with the team, workspace, and SDD suites and `tests/workflow_core/test_stage_brief.py`
- [ ] `bash tests/install_smoke_test.sh` passes
- [ ] `mkdocs build --strict` passes
- [ ] `git diff 59427977 -- tests/workflow_core/test_token_budget.py` raises no cap
- [ ] `git diff --stat 59427977 -- plugins/gin-workflow/src/templates plugins/gin-workflow/src/references/stage-contract.md plugins/gin-workflow/src/rules` is empty
- [ ] By hand, after ship: `./install.sh --platform all`, then `bd setup claude --remove` in this repository, then a new session shows the shorter card once

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- The branches `quick/gh-70`, `quick/gh-71`, and `quick/gh-72` are not merged into `master`. They touch no skill file, only code and `docs/reference/cli.md`, which Tracks 1 to 3 also edit. Merge them before execution starts.
- The PowerShell smoke test runs in the `windows` job of `test.yml`, not on this machine.
- Deliverable merge-holds apply only to the parent bead. Track beads close after passing tests and review.
