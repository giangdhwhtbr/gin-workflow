# Plan: Execute as a Claude Code workflow

Spec: `.planning/specs/2026-11-30-execute-workflow-design.md`
Epic: gin-workflow-execute-workflow

## Objective

`/gin:execute` with no argument, on Claude Code, runs every ready track that needs no person through one workflow run and reads one summary. `gin execute prepare` selects and claims the tracks and prints the input of the run. The plugin workflow `run-tracks` runs developer, review, and a bounded fix loop per track. `gin execute close` closes the approved tracks with their evidence and posts the questions. `/gin:execute <id>`, the other harnesses, a setup with workflows disabled, and a project with the review ledger keep the in-session loop.

Architecture: one new command module `workflow_core/execute.py` (`prepare`, `close`) that calls the existing selection, route, reviewer, tracker, team, and event functions in process; one schema module shared by the command, the tests, and the script; one plain JavaScript workflow file that only coordinates agents; one on-demand skill file for the workflow path. No existing command changes its output.

Tech stack: Python 3 standard library, `jsonschema` (already used by `workflow_core/schemas.py`), git, pytest, the `bd` CLI through the `gin task` layer, plain JavaScript for the workflow script, Node.js only in two test classes that skip without it.

## Global Constraints

From the spec, the roadmap, and the fixed decisions; they bind every track.

- Prerequisite: `gin-workflow-review-by-risk` is shipped before this epic starts. This plan consumes, and does not change: the event `review.completed` (payload `task_id`, `scope`, `mode`, `spec`, `code`, `cycle`, `actor`, `head`); `gin reviewer --task-id` (keys `mode` and `cycle`, exit 2 at `max_cycles`); `gin reviewer record (--task-id ID | --branch) --mode MODE --spec VERDICT --code VERDICT --actor ID`. Verdict values on the command line and in the event are `approved` and `changes_requested`.
- Epics ship in this order: stage-brief, lean-plans, stage-routes, review-by-risk, execute-workflow. All four earlier epics edit `skills/execute/SKILL.md` or the stage skills. Line ranges in this plan are against `master` of 2026-11-30 (`27e31e2f`); the developer finds each place again by the quoted text. A sentence that applies only in team mode or only on one harness goes into the matching fragment under `plugins/gin-workflow/src/templates/stage/` when that folder exists, and into the skill otherwise.
- `gin goal`, `gin state`, `gin orchestrate`, `gin routes`, `gin reviewer`, `gin team ready`, and `gin team claim` keep their output and exit codes. `goal.py` is refactored without a change that `tests/workflow_core/test_goal.py` can see.
- The workflow script has no filesystem, shell, or `import`, and never calls `Date.now()`, `Math.random()`, or `new Date()` without an argument. It passes no `isolation` option: every agent works in the worktree path it is given.
- A workflow run takes no user input. A human gate, a question, a review at its cycle cap, a failure, and a blocker each end one track and never stop another track.
- With `project.review_ledger: true`, on a harness other than `claude`, and with workflows disabled, `/gin:execute` uses the in-session loop and says why.
- In team mode every track gets an agent review, tracks of one lane run one after another, the lane branch is pushed after `close`, and nothing opens a pull request.
- Every stage chain stays within 12,000 characters and no cap changes. The execute chain is 10,175 characters on `master` of 2026-11-30 and near 11,950 after the earlier epics (stage-brief spec, line 12). The workflow path lives in `skills/execute/workflow.md`, which is named in backticks and is not linked, so `budget.stage_chain` does not count it (the rule `skills/review/ledger.md` already uses). `SKILL.md` may grow by at most 310 characters; if fewer are free when Track 6 starts, the developer stops and reports.
- `agents/developer.md` has 56 characters free under its 4,000-character cap and already lists the four statuses; this epic does not edit it. `agents/code-reviewer.md` is owned by review-by-risk and is not edited either.
- Tests that need a real tracker carry the `bd` skip guard, and tests that run Node.js carry a `node` skip guard; the release runner has neither.
- Text written into skills, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. It holds code only where a signature, a schema, or a format must be exact. The developer agent works test first: it writes each named test, sees it fail, writes the code, and sees it pass, then commits.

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

- Problem statement: the main session drives each track by hand (dispatch, read the hand-off, request review, pass findings back, close), and each step is a request at the full context of the session.
- Success criteria: the acceptance criteria of US-1 to US-6 and the bullets of the spec's "Testing" section, each mapped to a track under "Coverage" in Notes; the knowledge file of Track 8 records main-session tokens per track before and after.
- Constraints: the section above.
- Non-goals: review policy, starting execution from plan approval, workflows on other harnesses, removing `gin goal`, running ledger projects through the workflow.

## Approach Options

### Option 1: the CLI computes everything, the script only coordinates

- Summary: `prepare` resolves selection, routes, review mode, reviewer route, worktree, and cycle numbers before the run. The script holds the per-track control flow and two schemas. Agents write commits and the `review.completed` event. `close` verifies and closes.
- Pros: every rule lives in Python with tests; the script needs no shell; `close` can refuse on facts it reads from git and the event store.
- Cons: the reviewer route is fixed before the diff exists, so it is predicted from the plan's file list.

### Option 2: agents call `gin` for each decision inside the run

- Summary: the script gets only bead ids; each agent runs `gin routes dispatch` and `gin reviewer` itself.
- Pros: the reviewer route follows the real diff.
- Cons: the model and effort of an agent are options of the `agent()` call, so the script must know them before the agent starts; an extra agent per decision costs more than the prediction saves.

### Recommended Approach

- Selected option: Option 1.
- Rationale: `agent(prompt, {model, effort})` needs the route before the agent exists. The prediction errs to the careful side (below, Track 2), and `close` checks the recorded event against the commits.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Tracks 2, 3, and 4 build the same module and the same docs section in order, and tracks 6 to 8 describe and measure what they built; only track 5 could run beside them
```

## Tasks

### Track 1: Result contract and schemas

- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/execute_schemas.py`
  - Modify `plugins/gin-workflow/src/skills/execute/references/result-contract.md:5-16` (statuses, the `question` field, the reviewer result)
  - Modify `plugins/gin-workflow/src/skills/execute/references/delegation-policy.md:7` (one sentence: the contract file holds the fields)
  - Modify `tests/workflow_core/test_skill_routing.py:201-210` (the assertion on `completed`, `failed`, or `cancelled`)
  - Test `tests/workflow_core/test_execute_schemas.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** three schemas with a fixed shape and two reference files; the cases are listed here.
- **Acceptance criteria**: both reference files name the developer statuses `done`, `needs_clarification`, `failed`, `blocked` and no other status; the contract has `question`; the three schemas accept and reject the listed cases; the execute chain stays within 12,000 characters.
- **Estimated complexity**: low

Interface:

```python
DEVELOPER_RESULT: dict   # JSON Schema, below
REVIEWER_RESULT: dict    # JSON Schema, below
SUMMARY: dict            # JSON Schema of the object the workflow returns, below
STATES = ("approved", "needs_clarification", "changes_requested", "failed", "blocked")
def validate_developer(value: object) -> None: ...   # raises ValueError naming the first failing path
def validate_reviewer(value: object) -> None: ...
def validate_summary(value: object) -> None: ...
```

The validators call `schemas.validate_instance`. The three constants are plain dicts that `json.dumps` can write, because Track 5 compares them with the script.

```json
{"type": "object", "additionalProperties": false,
 "required": ["status", "task_id", "summary", "base", "changed_files", "commits", "tests", "evidence", "question", "blockers", "self_check"],
 "properties": {
  "status": {"enum": ["done", "needs_clarification", "failed", "blocked"]},
  "task_id": {"type": "string"},
  "summary": {"type": "string", "maxLength": 600},
  "base": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"},
  "changed_files": {"type": "array", "items": {"type": "string"}},
  "commits": {"type": "array", "items": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}},
  "tests": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["command", "status"],
            "properties": {"command": {"type": "string"}, "status": {"enum": ["passed", "failed", "not_run"]}}}},
  "evidence": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["command", "output"],
               "properties": {"command": {"type": "string"}, "output": {"type": "string", "maxLength": 400}}}},
  "question": {"type": ["string", "null"]},
  "blockers": {"type": "array", "items": {"type": "string"}},
  "self_check": {"enum": ["recorded", "skipped"]},
  "knowledge_candidates": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["fact", "evidence"],
                           "properties": {"fact": {"type": "string"}, "evidence": {"type": "string"}}}}}}
```

`base` is the commit `HEAD` pointed at before the developer's first edit. `self_check` is `recorded` only when the developer did the self check and `gin reviewer record` exited 0.

```json
{"type": "object", "additionalProperties": false,
 "required": ["task_id", "spec", "code", "findings", "notes", "recorded", "head"],
 "properties": {
  "task_id": {"type": "string"},
  "spec": {"enum": ["approved", "changes_requested"]},
  "code": {"enum": ["approved", "changes_requested"]},
  "findings": {"type": "array", "items": {"type": "object", "additionalProperties": false,
               "required": ["id", "severity", "summary", "location", "fix"],
               "properties": {"id": {"type": "string"}, "severity": {"enum": ["CRITICAL", "IMPORTANT"]},
                              "summary": {"type": "string"}, "location": {"type": "string"}, "fix": {"type": "string"}}}},
  "notes": {"type": "array", "items": {"type": "string"}},
  "recorded": {"type": "boolean"},
  "head": {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}}}
```

`findings` holds only blocking findings; a note never causes a cycle. `recorded` is true only when `gin reviewer record` exited 0.

The summary object:

```json
{"type": "object", "additionalProperties": false, "required": ["workflow_id", "epic", "tracks"],
 "properties": {
  "workflow_id": {"type": "string"},
  "epic": {"type": "string"},
  "tracks": {"type": "array", "items": {"type": "object", "additionalProperties": false,
   "required": ["id", "state", "commits", "tests", "review", "question", "blocker", "cause", "open_findings", "learn"],
   "properties": {
    "id": {"type": "string"},
    "state": {"enum": ["approved", "needs_clarification", "changes_requested", "failed", "blocked"]},
    "commits": {"type": "array", "items": {"type": "string"}},
    "tests": {"type": "array", "items": {"type": "object", "required": ["command", "status"],
              "properties": {"command": {"type": "string"}, "status": {"type": "string"}}}},
    "review": {"type": "object", "additionalProperties": false, "required": ["mode", "spec", "code", "cycles", "actor"],
               "properties": {"mode": {"enum": ["self_check", "independent", null]},
                              "spec": {"enum": ["approved", "changes_requested", null]},
                              "code": {"enum": ["approved", "changes_requested", null]},
                              "cycles": {"type": "integer", "minimum": 0},
                              "actor": {"type": ["string", "null"]}}},
    "question": {"type": ["string", "null"]},
    "blocker": {"type": ["string", "null"]},
    "cause": {"type": ["string", "null"]},
    "open_findings": {"type": "array", "items": {"type": "object", "required": ["id", "summary", "location"],
                      "properties": {"id": {"type": "string"}, "summary": {"type": "string"}, "location": {"type": "string"}}}},
    "learn": {"type": "array", "items": {"type": "object", "required": ["fact", "evidence"],
              "properties": {"fact": {"type": "string"}, "evidence": {"type": "string"}}}}}}}}}
```

`review.cycles` is the cycle number of the last review of the track in this run, the self check included, and 0 when no review ran.

Decisions:

- `result-contract.md` replaces the line `` `status`: `completed`, `failed`, or `cancelled`; ... `` with `` `status`: `done`, `needs_clarification`, `failed`, or `blocked` ``, adds `` `question`: string or null; required with `needs_clarification` ``, `base`, and `self_check`, and gains a second list, "Reviewer result", with the seven reviewer fields. The sentence on `invalid_result_contract` stays. The file says once that the workflow checks both results against these schemas and that the in-session loop reads the same fields from the hand-off.
- `delegation-policy.md` keeps its status sentence; it gains "The fields of the result are in the result contract." and nothing else.
- The two reference files are in the execute chain. The edit adds at most 420 characters to the chain; `test_each_stage_chain_within_budget` proves it.

Tests: `test_developer_result_accepts_each_status`, `test_developer_result_rejects_completed_and_cancelled` (the old vocabulary), `test_developer_result_rejects_a_missing_question_key`, `test_developer_result_rejects_an_extra_key`, `test_developer_result_rejects_a_commit_that_is_no_sha`, `test_reviewer_result_accepts_two_approved`, `test_reviewer_result_rejects_changes_requested_with_a_space` (the report spelling is not the JSON spelling), `test_reviewer_result_rejects_a_minor_finding`, `test_summary_accepts_each_end_state`, `test_summary_rejects_an_unknown_state`, `test_validators_name_the_failing_path`, `test_schemas_are_json_serialisable`; in `test_skill_routing.py`, `test_execute_references_use_dispatch_and_normalized_statuses` asserts the four statuses and `question` in both files and that `completed` and `cancelled` are gone.

### Track 2: `gin execute prepare`

- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/execute.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:13-15` (add `execute` to `TOP_COMMANDS`) and `cli.py:161-169` (dispatch it beside `goal` and `orchestrate`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/goal.py:27-97` (move the held and late computation of `goal_text` into `unattended`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/plan_reader.py:78-110` (add `track_text` beside `_track_fields`)
  - Modify `docs/reference/cli.md:517-529` (new section `` ## `gin execute` `` after `gin goal`: shared rules, `prepare`, its JSON, its exit codes)
  - Test `tests/workflow_core/test_execute_prepare.py`, `tests/workflow_core/test_plan_reader.py`, `tests/workflow_core/test_goal.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** the command joins the tracker, the goal selection, the route manifest, the reviewer rules, the worktrees, the plan text, the epic comments, and the event store, and every later track consumes its JSON.
- **Acceptance criteria**: outside team mode, the JSON below for every case of the spec's first Testing bullet; `gin goal` prints what it printed before; `gin docs check` passes.
- **Estimated complexity**: high

Interface:

```
gin execute prepare --workflow-id ID [--json] [--lane NAME] [--repository PATH]
```

```python
# goal.py
def unattended(tracks: Sequence[dict[str, Any]], *, waiting: frozenset[str] = frozenset()
               ) -> tuple[dict[str, dict[str, Any]], set[str], set[str]]:
    """(open tracks in dependency order, ids held by a human gate or behind one, ids waiting for another lane)."""

# plan_reader.py
def track_text(body: str, number: int) -> str:
    """The `### Track <number>:` section of a plan, heading included, up to the next track or `## ` heading; "" when absent."""

# execute.py
def prepare(root: Path, workflow_id: str, *, lane: str | None = None) -> tuple[dict[str, Any], int]: ...
def main(argv: Sequence[str]) -> int: ...
```

The JSON `prepare` prints with `--json`, and writes to `run_file` whenever `status` is `ready`:

| Key | Type | Meaning |
|---|---|---|
| `status` | string | `ready`, `nothing_ready`, or `in_session` |
| `reason` | string or null | why, for `nothing_ready` and `in_session` |
| `workflow_id` | string | as given |
| `epic` | string or null | the epic of the workflow |
| `parallel` | boolean | true only when the plan says `workers.mode: parallel`, team mode is off, and every selected track has a worktree of its own |
| `team` | object or null | in team mode `{"member": string, "lane": string, "branch": string, "worktree": string}` |
| `run_file` | string | `.agent-workflow/runtime/execute/<workflow-id>.run.json`, relative to the main checkout |
| `results_file` | string | `.agent-workflow/runtime/execute/<workflow-id>.results.json`, relative to the main checkout |
| `tracks` | list of objects | the selected tracks, in dependency order |
| `left` | list of objects | open tracks not selected: `{"id": string, "title": string, "reason": string, "next": string}` |

Each entry of `tracks`:

| Key | Type | Meaning |
|---|---|---|
| `id` | string | the bead id |
| `number` | integer | the track number in the plan |
| `title` | string | the bead title |
| `plan` | string | the plan path of the bead's `Plan:` line |
| `text` | string | `track_text` of that plan |
| `files` | list of strings | the track's `Files:` paths |
| `reads` | list of strings | the track's `Reads:` paths, `[]` outside a workspace |
| `provider_role` | string | from the plan |
| `worktree` | string | absolute path the agents work in |
| `branch` | string | the branch checked out there |
| `developer` | object | `{"model": string or null, "effort": string or null, "actor": "developer:claude:<id>"}`; `model` is null when the manifest route is `provider_default` |
| `review` | object | `{"mode": "self_check" or "independent", "reason": "docs_only", "route", "project", or null, "model": string or null, "effort": string or null, "actor": "reviewer:claude:session-<8 hex>", "cycle": integer}` |
| `max_cycles` | integer | `routing.review.max_cycles` |
| `validation` | list of strings | the `verify.checks` commands when `run_at` is `track`, else `[]` |
| `run_at` | string | `track`, `push`, or `host` |
| `answers` | list of objects | `{"question": string, "answer": string}` from the epic comments of this track |

`left[].reason` is one of `human_gate`, `depends_on_human_gate`, `open_dependency`, `question`, `review_cap`, `failed`, `blocked`, `changes_requested`. `next` is `/gin:execute <id>` for every reason except `open_dependency` (`runs after <ids>`) and `question` (`answer with gin task comment <epic> "[gin answer] <id>: ..."`).

Exit codes of `prepare`: 0 with one of the three statuses; 1 when no epic is recorded for the workflow, `orchestration_ready` is not satisfied, the tracker is unavailable, a claim is refused, or the checkout of a track without a worktree is on the default branch; 2 for a usage error, an unsafe workflow id, an invalid configuration, or a selected track with no route in the manifest. Without `--json` it prints one line per selected and per left track.

Decisions:

- Order of work: resolve the epic as `gin goal` does (`lifecycle_cli._recorded_epic`, then the bead itself for a standalone bead). Decide `in_session` first, before any write: the harness is not `claude`; `project.review_ledger` is true; the environment has `CLAUDE_CODE_DISABLE_WORKFLOWS` set to a value other than empty or `0`; or `disableWorkflows` is `true` in `settings.json` under `$CLAUDE_CONFIG_DIR` (default `~/.claude`), or in `.claude/settings.json` or `.claude/settings.local.json` of the main checkout. `reason` names which. A managed setting or the `/config` toggle cannot be read here; the skill covers them (Track 6).
- Selection: list the epic's children once (`list --parent <epic> --all --limit 0`, `prep.tracks_of`, lane beads left out). Candidates are the `in_progress` tracks and the tracks `orchestrate._ready` returns. `goal.unattended` gives the order and the held ids: a held candidate goes to `left` with `human_gate` or `depends_on_human_gate`. An open track that is neither a candidate nor held goes to `left` with `open_dependency`.
- A candidate is also left out when: its latest `[gin question] <id>:` comment has no newer `[gin answer] <id>:` (`question`); the next cycle exceeds `max_cycles` (`review_cap`); or its latest `execute.held` event (Track 3) names `failed`, `blocked`, or `changes_requested`. A held track is finished with `/gin:execute <id>`; the workflow never retries it. On the markdown task backend there are no comments, so `answers` is `[]` and no track is left for `question`.
- `nothing_ready`: `tracks` is `[]`, exit 0, and `reason` is `every track of epic <epic> is closed`, `only tracks that need a person are left`, or `open tracks wait on dependencies`.
- Claim: an `open` selected track is claimed with `gin task update <id> --claim` through `tasks.main`; a selected `in_progress` track is not claimed again. A refused claim exits 1 and names the bead; tracks claimed before it stay claimed.
- Route: `routes.dispatch(root, workflow_id, id)` per selected track, so each run appends the `route.dispatched` event and reads the manifest under its lock. The workflow never escalates a route; a `failed` track escalates in the in-session loop.
- Worktree: `worktrees._target(root, id)` when that path exists (the worktree `gin orchestrate` made), with its branch. Otherwise the checkout `prepare` runs in, with its current branch; when that is the default branch, exit 1 with `no branch for <id>: check out feat/<topic> first`.
- Review mode before the diff exists, from the plan's `files`: `independent` in team mode; else `self_check` with reason `project` when `project.review` is `self_check`; else `self_check` with reason `route` when the developer route is the first catalog model at `low`; else `self_check` with reason `docs_only` when the track lists files and `reviewer.is_docs` holds for each; else `independent`.
- Reviewer route before the diff exists: `reviewer.review_route(catalog, model, effort, files)` on the planned files. For a `self_check` track the route is computed with one non-docs path added, so the raise to the middle model applies: that route is used only when the track changed a file outside its plan. `cycle` is the next cycle number, read with the function `gin reviewer --task-id` uses.
- `prepare` writes `run_file` atomically (`atomic.atomic_write_text`) with the same JSON it prints and removes a `results_file` left from an earlier run.

Tests (the tracker, the manifest, and git in a temporary repository; `bd` skip guard where a real tracker is needed, and again on the markdown backend): `test_unattended_matches_goal_text` and the unchanged `test_goal.py` (the refactor), `test_track_text_returns_one_section`, `test_track_text_skips_fenced_headings`, `test_selects_ready_tracks_in_dependency_order`, `test_leaves_out_a_human_gate_and_its_dependents`, `test_selects_an_in_progress_track_again`, `test_closed_tracks_are_skipped`, `test_claims_each_open_selected_track`, `test_refused_claim_exits_1`, `test_route_comes_from_the_manifest_and_is_recorded`, `test_review_mode_docs_only`, `test_review_mode_weakest_model_at_low`, `test_review_mode_independent_for_code`, `test_reviewer_route_is_raised_for_a_weak_route_with_code`, `test_self_check_track_carries_the_raised_reviewer_route`, `test_cycle_and_max_cycles`, `test_track_at_the_cycle_cap_is_left`, `test_parallel_plan_with_track_worktrees`, `test_parallel_plan_without_worktrees_is_sequential`, `test_sequential_plan`, `test_track_without_worktree_uses_the_feature_checkout`, `test_default_branch_without_worktree_exits_1`, `test_validation_commands_follow_run_at`, `test_open_question_leaves_the_track`, `test_answer_returns_the_track_with_the_answer`, `test_held_track_is_left_for_the_in_session_loop`, `test_nothing_ready_each_reason_exits_0`, `test_in_session_on_another_harness`, `test_in_session_with_the_review_ledger`, `test_in_session_with_the_environment_variable`, `test_in_session_with_disable_workflows_in_settings`, `test_in_session_claims_nothing`, `test_run_file_holds_the_printed_json`, `test_json_keys_and_types`, `test_no_epic_exits_1`, `test_route_missing_from_the_manifest_exits_2`, `test_state_and_orchestrate_json_unchanged`.

### Track 3: `gin execute close`

- **Dependencies**: Track 2
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py`
  - Modify `docs/reference/cli.md` (`close`, its checks, the `execute.held` event, its exit codes, in the section of Track 2)
  - Test `tests/workflow_core/test_execute_close.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** one subcommand on the files and the schema of tracks 1 and 2; it closes beads on evidence, so the refusals and the second call are the edge cases.
- **Acceptance criteria**: US-3 and the second and third criteria of US-4; the spec's second Testing bullet (each end state, the two refusals, a mixed summary, a second call).
- **Estimated complexity**: medium

Interface:

```
gin execute close --workflow-id ID --results FILE [--json] [--repository PATH]
```

```python
def close(root: Path, workflow_id: str, results: Path) -> tuple[dict[str, Any], int]: ...
HELD = "execute.held"   # event type; payload {"task_id": str, "state": str, "cause": str}
```

JSON with `--json`: `{"status": "ok" or "refused", "workflow_id": string, "epic": string, "tracks": [{"id": string, "state": string, "action": "closed", "already_closed", "question_posted", "left_in_progress", or "refused", "detail": string}], "push": null, "next": string}`. Without `--json` it prints one line per track, `<id>: <action> (<detail>)`. `push` is filled only in team mode (Track 4).

Exit codes of `close`: 0 when every track of the summary was handled as its state requires; 1 when it refused at least one `approved` track; 2 when the results file is missing, is no JSON, or fails `validate_summary`, when `run_file` is missing, when the summary names a track that `run_file` does not hold, or when the tracker is unavailable. On exit 2 nothing is written.

Decisions:

- `close` reads `run_file` for each track's `branch`, `worktree`, `files`, and `review.reason`; the summary carries no path.
- A bead that is already closed is reported as `already_closed` and skipped before any check.
- `approved`, refusal 1, the commits: the summary lists at least one commit and `git merge-base --is-ancestor <commit> <branch>` holds for each, in the repository of the track's worktree. Otherwise `refused` with `commit <sha> is not on <branch>` or `no commit listed`.
- `approved`, refusal 2, the review: the latest `review.completed` event of the workflow with this `task_id` and `scope: track` has `spec` and `code` both `approved`, and every listed commit is an ancestor of, or equal to, the event's `head`. A `self_check` event on a track whose `review.reason` in `run_file` is `docs_only` also needs `reviewer.is_docs` for every file of the listed commits (`git show --name-only --format=`). Otherwise `refused` with `no approved review recorded`, `commit <sha> is newer than the approved review`, or `self check recorded on a diff with non-docs files`.
- A refused track stays `in_progress`; the other tracks of the summary are still handled.
- The close reason is `commits <sha, ...>; tests <n> passed: <commands>; spec approved, code approved; cycle <n>; reviewer <actor>` with `self_check` in place of the actor for a self check. The cycle and the actor come from the event, not from the summary. The bead is closed with `tasks.main(["close", id, "--reason", reason])`, so the close guard applies as it does for a typed close.
- `learn` entries of every track are posted on the epic as `[gin learn] execute <id>: <fact>. Evidence: <evidence>`; an entry without `fact` is reported and not posted. A failed comment is a warning in `detail`.
- `needs_clarification`: the comment `[gin question] <id>: <question>` on the epic, unless the same open question is already there; the bead stays `in_progress`. On the markdown backend the question is printed and no comment is written.
- `changes_requested`, `failed`, `blocked`: the bead stays `in_progress`, `detail` is the cause (`review cycle cap reached: <finding ids>`, the summary's `cause`, or its `blocker`), and one `execute.held` event is appended with `idempotency_key` `<id>:<state>:<cause>`.
- `next` is `gin execute prepare --workflow-id <id> --json` when at least one bead was closed in this call, else `none`.

Tests: `test_approved_track_is_closed_with_the_reason` (commits, tests, both verdicts, cycle, reviewer), `test_self_checked_track_reason_names_self_check`, `test_refuses_a_commit_missing_from_the_branch`, `test_refuses_without_an_approved_review_event`, `test_refuses_when_a_commit_is_newer_than_the_review`, `test_refuses_a_self_check_on_non_docs_files`, `test_refusal_closes_the_other_tracks_and_exits_1`, `test_needs_clarification_posts_the_question_and_keeps_in_progress`, `test_the_same_question_is_posted_once`, `test_changes_requested_failed_and_blocked_stay_in_progress_with_an_event`, `test_mixed_summary_exits_0`, `test_second_call_reports_already_closed_and_writes_nothing`, `test_learn_entries_are_posted_on_the_epic`, `test_invalid_summary_exits_2_and_writes_nothing`, `test_unknown_track_exits_2`, `test_missing_run_file_exits_2`, `test_markdown_backend_prints_the_question`, `test_prepare_after_close_selects_the_newly_ready_track` (US-1, third criterion), `test_prepare_after_an_answer_carries_it` (US-4, third criterion).

### Track 4: Lane run in team mode

- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py`
  - Modify `docs/reference/cli.md` (the team paragraph of the `gin execute` section)
  - Test `tests/workflow_core/test_execute_team.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** claims, leases, lane worktrees, and placeholders of other lanes decide what may run, in a mode this machine cannot run end to end.
- **Acceptance criteria**: the four criteria of US-5, each with a named test; the tests under `tests/workflow_core/test_team_*.py` pass unchanged.
- **Estimated complexity**: high

Decisions:

- The member is `team.require_member(root, team)`; a stranger exits 1 with its message.
- The lane: `--lane NAME`, else the one lane of the epic that has an open track assigned to the member with a claim that has not expired (`team_beads.claim_of`, `claim_expired`). No such lane exits 1 with `no claimed lane in epic <epic>: run gin team ready, then gin team claim <bead>` and writes nothing. Two or more exit 2 and name the lanes and `--lane`.
- `team_beads.deps(root, team)` runs first, as the `team` skill requires; a host that cannot be asked is a warning in `reason`.
- Candidates are the lane's tracks among the rows of `team_beads.ready(root, team, member, exclude=("prep",))` and the lane's `in_progress` tracks assigned to the member. `goal.unattended` gets the open `external:` placeholders as `waiting`; a late track is left with `open_dependency`.
- Each selected track is claimed with `team_beads.claim(root, team, member, id)`, which renews the lease and returns the lane worktree and branch. A `SyncConflict` exits 1 with its message. `team_beads.deps_for(root, id, cwd=<worktree>)` must report no `missing` entry; otherwise the track is left with `open_dependency` and the reason of the first missing entry in `next`.
- Every selected track has `review.mode: independent` and `review.reason: null`; `parallel` is false, because the tracks of a lane share one worktree; `team` is filled.
- `close` in team mode fills `push` with `{"worktree": string, "branch": string, "command": "git -C <worktree> push -u origin <branch>"}` when it closed at least one track, and runs `team_beads.sync(root)` after the closes when `team.beads_remote` is set. It calls no host command and opens no pull request; the skill runs the push (Track 6).

Tests (fixtures from `tests/workflow_core/team_fixtures.py`): `test_prepare_returns_only_the_claimed_lane`, `test_prepare_uses_the_lane_worktree_and_branch`, `test_every_lane_track_is_reviewed_independently` (a docs-only track and a weakest-model track included), `test_lane_run_is_never_parallel`, `test_no_claimed_lane_names_gin_team_claim_and_writes_nothing`, `test_two_claimed_lanes_need_the_lane_option`, `test_lane_option_picks_the_lane`, `test_stranger_exits_1`, `test_track_behind_another_lane_is_left`, `test_missing_merge_commit_leaves_the_track`, `test_prepare_renews_the_lease`, `test_claim_conflict_exits_1`, `test_close_names_the_lane_push`, `test_close_without_a_closed_track_names_no_push`, `test_close_opens_no_pull_request` (`team_host` mocked and never called), `test_close_syncs_with_beads_sync`.

### Track 5: Workflow script and packaging

- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/workflows/run-tracks.js`
  - Modify `install.sh:537` (after `copy_src` in `install_platform`: copy `workflows/` for platform `claude` only)
  - Modify `install.ps1:407-442` (`Install-PlatformLayout`: the same for harness `claude`)
  - Modify `tests/workflow_core/test_harness_packaging.py:139-147` (the per-harness loop) and `tests/install_smoke_test.sh:147-155`, `tests/install_smoke_test.ps1` (one assertion each)
  - Test `tests/workflow_core/test_workflow_script.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `medium`
- **Why:** the control flow of every track lives in a script that this repository can only check statically and with stubbed agents; an error in it shows only in a real run.
- **Acceptance criteria**: the third and fifth requirement of the spec; the second criterion of US-2; the third criterion of US-6; the Testing bullets "The workflow script" and "Packaging".
- **Estimated complexity**: high

The file begins with this statement, written as JSON so the test can parse it:

```js
export const meta = {"name": "run-tracks", "description": "Run each ready gin track: developer, review, and a bounded fix loop", "phases": [{"title": "Develop"}, {"title": "Review"}, {"title": "Fix"}]}
```

Two constants follow, each on lines of its own and written as JSON equal to Track 1's dicts: `const DEVELOPER_SCHEMA = {...}` and `const REVIEWER_SCHEMA = {...}`.

Decisions:

- Input: `const input = typeof args === 'string' ? JSON.parse(args) : args`. Scheduling: `input.parallel` true runs `parallel(input.tracks.map(track => () => runTrack(track)))`; otherwise a `for` loop awaits `runTrack` per track. A `null` or a thrown error for a track becomes the entry `failed` with cause `pipeline stopped`. The script returns `{workflow_id, epic, tracks}` in the shape of `SUMMARY`.
- Every `agent()` call sits in `try`/`catch`. A thrown call (the schema failed five times, or the agent stalled) and a `null` result both end the track as `failed`, with cause `invalid_result_contract: <first 200 characters of the message>` or `agent stopped`. Free text of an agent never enters the summary.
- Agent options: `agentType: 'gin:developer'` or `'gin:code-reviewer'`, `schema`, `label: '<id> <step>'`, `phase`, and `model` and `effort` only when the route value is not null.
- Developer prompt, built from the track entry only: the bead id and workflow id; `worktree` and `branch`, with the rule that every command and edit happens there and never in another checkout; `text`; `files` as the write boundary; `reads` as read-only; `validation` and `run_at`; each `answers` pair; the note that the worktree may hold earlier commits of this track to continue from; for `provider_role: qa` the sentence to follow the `qa-track` skill. For `review.mode: self_check` it adds: when every changed file is in `files`, do the self check of the `review` skill, run `gin reviewer record --task-id <id> --mode self_check --spec approved --code approved --actor <developer.actor>`, and set `self_check` to `recorded`; otherwise record nothing and set `skipped`.
- After `done`: the track is `approved` without a reviewer only when `review.mode` is `self_check`, the developer returned `self_check: 'recorded'`, and, for reason `docs_only`, every entry of `changed_files` is in `files`. In every other case the reviewer runs. So the developer writes the `review.completed` event of a self-checked track, and the reviewer writes it for every other track.
- Reviewer prompt: the bead id; `worktree`; the diff `git diff <base>..HEAD` with the developer's `base`; `text` as the requirement; the developer's `tests`; the instruction to run `gin rules --files <changed files>`; and the last step, run `gin reviewer record --task-id <id> --mode independent --spec <verdict> --code <verdict> --actor <review.actor>` and set `recorded` to whether it exited 0.
- Review loop: `cycle` starts at `review.cycle`. A review with `recorded` false ends the track as `failed` with cause `review not recorded`. Two `approved` verdicts end it as `approved`. Otherwise, when `cycle` equals `max_cycles`, the track ends as `changes_requested` with `open_findings`; else the developer runs again (phase `Fix`) with the findings, a result other than `done` ends the track in that state, its commits are added, its tests replace the earlier ones, and `cycle` rises by one.
- `needs_clarification` ends the track with `question` (or `no question given`); `blocked` with `blocker` (the blockers joined); `failed` with `cause` (the summary of the developer).
- Packaging: `install.sh` copies `src/workflows/` to `dist/claude-code/workflows/` with `copy_tree`, only for platform `claude` and only when the plugin has that directory; `install.ps1` does the same in `Install-PlatformLayout`. `copy_src`, `copy_bundle_dirs`, and `Copy-PluginSource` do not gain the directory, so no other bundle gets it. The manifest needs no `workflows` field: the directory is at the plugin root, and the marketplace source is `src`.

Tests in `test_workflow_script.py`: `test_script_starts_with_the_meta_export`, `test_meta_is_a_json_literal` (the object after `export const meta = ` parses with `json.loads`; `name` is `run-tracks`), `test_phase_titles_match_meta`, `test_schemas_equal_the_python_schemas`, `test_no_forbidden_call` (`Date.now`, `Math.random`, `new Date()`, `import`, `require(`, `process.`, and `isolation` are absent), `test_agent_types_are_the_gin_agents`, `test_script_parses` (the body wrapped in an async function passes `node --check`; `node` skip guard). Behaviour with stubbed `agent`, `parallel`, `phase`, and `log` under `node` (skip guard), each asserting the returned summary: `test_independent_track_is_approved_after_one_review`, `test_self_checked_track_runs_no_reviewer`, `test_self_check_with_a_file_outside_the_plan_runs_the_reviewer`, `test_fix_loop_ends_at_the_cycle_cap_as_changes_requested`, `test_fix_loop_approves_in_the_second_cycle`, `test_question_ends_only_its_track`, `test_schema_failure_becomes_failed_without_free_text`, `test_stopped_agent_becomes_failed`, `test_unrecorded_review_is_failed`, `test_sequential_run_awaits_each_track`, `test_parallel_run_starts_every_track`, `test_null_route_omits_model_and_effort`, `test_summary_matches_the_summary_schema`. In `test_harness_packaging.py`: `test_workflows_are_only_in_the_claude_code_bundle` (the file exists under `claude-code/workflows/` and no `workflows` directory exists under `codex`, `antigravity`, `opencode`, or `copilot/gin`).

### Track 6: The three paths of the execute skill

- **Dependencies**: Track 4, Track 5
- **Files**:
  - Create `plugins/gin-workflow/src/skills/execute/workflow.md`
  - Modify `plugins/gin-workflow/src/skills/execute/SKILL.md:3` (description) and `SKILL.md:10-12` (new section between `# Execute` and `## 1. Select and review`)
  - Test `tests/workflow_core/test_skill_routing.py`, `tests/workflow_core/test_token_budget.py`
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a text edit under a character budget with the wording given here and a known list of tests.
- **Acceptance criteria**: the first and eighth requirement of the spec; the first two criteria of US-6; the third criterion of US-5; the Testing bullet "Skill text"; the execute chain is at most 12,000 characters and `workflow.md` at most 3,000.
- **Estimated complexity**: medium

Decisions:

- The description becomes `Implement and validate ready work at its manifest route: one track in the session, or every unattended track in a workflow.` (118 characters, 46 more than today; `description_chars` is 3,914 of 4,500).
- `SKILL.md` gains this section, 262 characters with its heading, and loses nothing:

```markdown
## 0. Path
On `claude`, with no bead id and the `Workflow` tool in your tool list, read `workflow.md` in this skill's folder and follow it in place of sections 1 to 4. With a bead id, on another harness, or without that tool, follow sections 1 to 4 and say why.
```

- When `templates/stage/` exists, this section goes into the execute fragment for the `claude` harness and `SKILL.md` gains nothing.
- `workflow.md` holds exactly this text (1,930 characters):

```markdown
# Execute through the workflow

One run covers the tracks that are ready when it starts. Repeat steps 1 to 4 until step 1 ends the loop.

1. Run `gin execute prepare --workflow-id <id> --json`. On exit 1 or 2, report the message and stop. On `status: in_session`, say the `reason` and follow sections 1 to 4 of the skill. On `status: nothing_ready`, go to step 5.
2. Tell the user that Claude Code asks to allow the workflow and that this prompt is expected. Call the `Workflow` tool with the name `gin:run-tracks` and `args` set to the JSON of step 1, unchanged. The run takes no input: wait for its result. If the run is declined or stops, say so and stop; the next `/gin:execute` selects the claimed tracks again.
3. Write the returned summary, unchanged, to the `results_file` of step 1. Run `gin execute close --workflow-id <id> --results <results_file> --json`.
4. Report one line per track from that output: the action and its detail. When `push` is set, run its `command` and open no pull request.
5. Report `reason` and each `left` track with its `next`. Ask the user each question that `close` posted; record an answer with `gin task comment <epic> "[gin answer] <track>: <answer>"`. When every track is closed, return `implementation_complete`. Do not invoke `ship`.

The summary is the only result of a run: never read a developer or reviewer hand-off. A track that `close` left `in_progress` is finished with `/gin:execute <id>`, not by another run.
```

- `workflow.md` is named in backticks and is not a link, so it is outside the execute chain; `test_workflow_path_loads_on_demand` proves it and caps the file.

Tests: in `test_skill_routing.py`, `test_execute_skill_has_three_paths` (the section names `claude`, the `Workflow` tool, `workflow.md`, a bead id, another harness, and "say why"), `test_workflow_path_calls_prepare_run_and_close_in_order`, `test_workflow_path_names_the_permission_prompt`, `test_workflow_path_falls_back_on_in_session`, `test_workflow_path_pushes_the_lane_and_opens_no_pull_request`, `test_workflow_path_repeats_until_nothing_is_ready`, `test_in_session_loop_is_unchanged` (sections 1 to 4 hold the sentences the existing tests pin); in `test_token_budget.py`, `test_workflow_path_loads_on_demand` (`workflow.md` is not in `stage_chain(SRC, "execute")` and is at most 3,000 characters); `test_each_stage_chain_within_budget` and `test_descriptions_within_budget` pass unchanged.

### Track 7: Docs in both languages

- **Dependencies**: Track 6
- **Files**:
  - Modify `docs/changelog.md:5` (under `## [Unreleased]`)
  - Modify `docs/concepts/lifecycle.md:68-76`, `docs/concepts/architecture.md:105`, `docs/concepts/state-model.md:34`
  - Modify `docs/guides/claude-workflow.md:46-55`, `docs/guides/claude-workflow.vi.md`
  - Modify `docs/guides/team.md:98-105`, `docs/guides/team.vi.md`
  - Modify `docs/reference/skills.md:14`, `docs/reference/skills.md:198-201`, `docs/reference/skills.vi.md`
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** the same facts on a few pages in two languages; the commands are documented in `docs/reference/cli.md` by tracks 2 to 4.
- **Acceptance criteria**: `gin docs check` passes; each English edit has its Vietnamese twin where the twin exists; every other page links to the `gin execute` section and does not restate it.
- **Estimated complexity**: low

Decisions:

- `lifecycle.md`, "Execute and review": on Claude Code, `/gin:execute` with no id runs the ready tracks that need no person in one workflow run and repeats until none is ready; `/gin:execute <id>` runs one track in the session; the in-session loop is used on other harnesses, with workflows disabled, and with the review ledger. It names the five end states of a track.
- `state-model.md`: the event list gains `execute.held`, and the runtime files gain `.agent-workflow/runtime/execute/<workflow-id>.run.json` and `.results.json`.
- `claude-workflow.md`: the permission prompt of a workflow run is expected; `/workflows` shows progress; a run resumes only in its session and a new `/gin:execute` starts from `prepare`; `disableWorkflows` and `CLAUDE_CODE_DISABLE_WORKFLOWS=1` turn the path off; `gin goal` with `/goal` stays available.
- `team.md`: a member runs the claimed lane with `/gin:execute`; every track is reviewed by an agent; the lane branch is pushed after each run; no pull request is opened before ship.
- `skills.md`: the `execute` row and its example show both forms of the command.
- `architecture.md`: the developer line of the diagram keeps the four statuses; one sentence under it names the workflow path.
- The changelog entry: `### Added` for `gin execute prepare`, `gin execute close`, and the `run-tracks` workflow; `### Changed` for `/gin:execute` with no argument on Claude Code and for the developer statuses in the result contract.

### Track 8: A measured run on Claude Code

- **Dependencies**: Track 7
- **Files**:
  - Create `.planning/knowledge/execute-workflow.md`
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** the steps are listed here; the work is reading two session transcripts and writing the numbers down.
- **Human gate**: a person installs the branch build with `./install.sh`, opens Claude Code in this repository on an orchestrated epic with at least three tracks, one of them with a `Human gate:` line, types `/gin:execute`, allows the workflow run, and gives the agent the session id of that run and of one earlier in-session execute session of a comparable epic.
- **Acceptance criteria**: the knowledge file holds the numbers below for both sessions and the outcome of each checked behaviour; the ship note of the epic quotes the two token numbers.
- **Estimated complexity**: low

Steps for the agent, after the person has done the run:

1. For each of the two session files `~/.claude/projects/<project>/<session-id>.jsonl`, take the assistant entries that are not sidechain entries, from the `/gin:execute` prompt to the end of the stage.
2. Per session, sum `input_tokens`, `cache_creation_input_tokens`, and `cache_read_input_tokens` of `message.usage` over those entries, count the entries, and count the tracks closed in that span (`gin task list --parent <epic> --status closed`).
3. Write to the knowledge file, per session: the epic, the date, the Claude Code version, the tracks closed, the requests, the main-session prompt tokens, and the tokens per track; then the ratio of the two tokens-per-track numbers.
4. Record what the run showed for each of these: the three ready tracks closed after approved reviews; the human-gate track and its dependents were named as left for `/gin:execute <id>`; a track that became ready after `close` ran in a following run; the main session received one summary per run; the `Workflow` tool accepted the name `gin:run-tracks`; the permission prompt appeared as the skill said.
5. When one of these did not hold, stop, write what happened, and return the track as `blocked` with the observation; do not edit code in this track.

## Integration

- **Branch**: `feat/execute-workflow`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `python3 -m pytest -n auto` passes with `bd` and `node` off PATH (before a release tag only)
- [ ] `gin docs check` passes
- [ ] `python3 -m workflow_core.budget --report` (from `plugins/gin-workflow/src/scripts`) shows the execute chain at or under 12,000 characters
- [ ] `./install.sh --dry-run` builds `plugins/gin-workflow/dist/claude-code/workflows/run-tracks.js` and no `workflows` directory in the other four bundles
- [ ] Manual, on Claude Code: the run of Track 8, with the token numbers of US-2 in `.planning/knowledge/execute-workflow.md` and in the ship note
- [ ] Manual, on Claude Code with `CLAUDE_CODE_DISABLE_WORKFLOWS=1`: `/gin:execute` with no argument runs the in-session loop and says why
- [ ] The team test suite (`tests/workflow_core/test_team_*.py`, `test_execute_team.py`) passes, and the lane run is checked on the team's project before the release that carries it

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-execute-workflow`; track beads close after tests and review pass.
- Eight tracks for 13 points: the docs are apart from the measured run so that only Track 8 waits for a person.
- Coverage of the spec. Requirements 1 and 8 (the paths and the repeat): Track 6. Requirement 2 (`prepare`): Track 2. Requirements 3, 4, 5, and 6 (the workflow, the worktree path, the end states, the summary): Tracks 1 and 5. Requirement 7 (`close`): Track 3. Requirement 9 (statuses and `question`): Track 1. Requirement 10 (team mode): Tracks 4 and 6.
- Coverage of the stories. US-1: criteria 1 and 2 in Tracks 2 and 8, criterion 3 in Track 3 (`test_prepare_after_close_selects_the_newly_ready_track`) and Track 6. US-2: criterion 1 in Tracks 1 and 5, criterion 2 in Track 5, criterion 3 in Track 8. US-3: Track 3. US-4: criterion 1 in Track 5, criteria 2 and 3 in Track 3. US-5: criteria 1, 2, and 4 in Track 4, criterion 3 in Tracks 4 and 6. US-6: criteria 1 and 2 in Tracks 2 and 6, criterion 3 in Track 5.
- Coverage of "Errors and compatibility": no input during a run and gates between runs, Tracks 5 and 6; a stopped run starts again from `prepare`, Track 2 (`test_selects_an_in_progress_track_again`); the permission prompt, Track 6; nothing ready, Track 2; idempotent `close`, Track 3; unchanged `gin state` and `gin orchestrate` JSON, Track 2; the review ledger, Track 2.
- Coverage of "Testing": bullet 1 in Tracks 2 and 4; bullet 2 in Track 3; bullet 3 in Track 1; bullet 4 in Track 5; bullet 5 in Track 5; bullet 6 in Track 6; bullet 7 in Track 8; bullet 8 in Track 4 and Validation.
