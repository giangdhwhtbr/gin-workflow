# Plan: Review sized to risk

Spec: `.planning/specs/2026-11-30-review-by-risk-design.md`
Epic: gin-workflow-review-by-risk

## Objective

A review blocks only on a real defect and returns two verdicts. Outside team mode, a docs-only track and a track on the weakest model at `low` effort are self-checked, and the branch gets one agent review at ship. Each review is recorded as a `review.completed` event, and the cycle cap is counted from those events, so it holds after `/clear` or a compaction.

Architecture: `workflow_core/reviewer.py` owns the review mode, the `review.completed` event, and the cycle count. `gin ship check` and `gin prime` read the same events through its helpers. The skills and the reviewer agent carry the blocking classes, the two verdict lines, and the self check path.

Tech stack: Python 3 standard library, git, pytest, the workflow event store (`workflow_core/events.py`), the task layer (`workflow_core/tasks.py`).

## Global Constraints

From the spec and the roadmap; they bind every track.

- A finding blocks when it shows wrong behaviour, an acceptance criterion or requirement that is not met, a security defect, or a loss of data. Style, naming, and optional hardening are notes. Notes never cause a new cycle.
- The reviewer's report starts with two lines, `spec: approved|changes requested` and `code: approved|changes requested`. A track is approved when both are `approved`.
- The review ledger does not change. A project with `project.review_ledger` on keeps its current flow, and `gin reviewer` always returns `mode: independent` there.
- `project.review: self_check`, the project-wide switch, keeps its meaning. Team approval policies and who may waive a review do not change.
- Team mode: an agent still reviews each track and a person still reviews the pull request of the lane. `gin reviewer` never returns `self_check` there, and the `branch review` step always passes. The team tests stay green, and the team behaviour is checked on the team's project before the release that carries it (`.planning/roadmap.md`, Constraints).
- The JSON of `gin reviewer` gains `mode` and `cycle`; no key is renamed or removed. The JSON of `gin ship check` gains one step. The `gin state` JSON keeps every key.
- A workflow with no `review.completed` event has cycle 1 next and needs no branch review unless a self check is recorded.
- Gates, evidence, and approvals do not change. `gin ship check` still writes nothing.
- Claude Code only: the change is built and verified on Claude Code. The other harness builds get the same skill and agent text through the installer and no other new behaviour.
- Skill files keep the character budgets the tests enforce: each stage chain at most 12,000 characters, each agent file at most 4,000, each shared skill at most 6,000. Every text change below gives its exact wording and its length change. No cap changes.
- The interfaces of the section "Fixed interfaces" are consumed by `gin-workflow-execute-workflow`. No track renames a key, a flag, or a value of them.
- Line ranges are against `master` of 2026-11-30. `gin-workflow-stage-brief`, `gin-workflow-lean-plans`, and `gin-workflow-stage-routes` ship before this epic and move lines, so the developer finds each place by the quoted text, not by the line number.
- `gin-workflow-stage-brief` replaces the `## Before you start` block of the stage skills with one line and moves the lines that apply to one mode (team, ledger, SDD) into templates under `plugins/gin-workflow/src/templates/stage/`. If that epic has shipped, a sentence of this plan that applies only to team mode or only to the ledger goes into the matching stage template fragment, with the same wording. This plan adds one such sentence: the clause `With project.review_ledger off` of step 5 in the review skill (Track 5, R2).
- Tests that need a real tracker carry the `bd` skip guard; the release runner has no `bd`. The tests of this plan mock `tasks.query_result` where they can.
- Text written into skills, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## Fixed interfaces

- Event type `review.completed`. Payload keys: `task_id` (string, or null for a branch review), `scope` (`"track"` or `"branch"`), `mode` (`"self_check"` or `"independent"`), `spec` and `code` (each `"approved"` or `"changes_requested"`), `cycle` (integer from 1), `actor` (string), `head` (the commit sha of the reviewed tip).
- `gin reviewer --base SHA --implementer PROVIDER --model MODEL [--effort EFFORT] [--worktree DIR] [--repository DIR] [--task-id ID] [--json]`. The JSON gains `mode` and, with `--task-id`, `cycle` (the number of the next cycle). Exit 2 with a message when the track has used `max_cycles`.
- `gin reviewer record (--task-id ID | --branch) --mode MODE --spec VERDICT --code VERDICT --actor ID [--workflow-id ID]` appends the event. Exit 2 and nothing written on bad input.
- `mode` is `self_check` when the diff is docs-only (`is_docs` for every changed file) or the implementer's route is the first catalog model at effort `low`. It is always `independent` in team mode or with `project.review_ledger` on. The rule that raises the reviewer to the middle model stays for independent reviews.
- `gin ship check` step `branch review`: required when a closed track of the epic has a `review.completed` event with `mode: self_check`; passes with a branch-scope event with both verdicts `approved` whose `head` is the current tip of the feature branch; always passes in team mode.
- Reviewer report: the first two lines are `spec: approved|changes requested` and `code: approved|changes requested`. The blocking classes are wrong behaviour, an unmet acceptance criterion or requirement, a security defect, and data loss. Everything else is a note.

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

- Problem statement: any unresolved finding makes a review return `changes requested`, every track gets an independent review whatever its size, and the cycle cap is prose that a compaction can lose. The measured period had 111 review runs for 105 developer runs.
- Success criteria: the acceptance criteria of US-1 to US-5 and the bullets of the spec's "Testing" section, each mapped to a track in "Requirement map" below; the ship note records review runs per developer run and reopened beads before and after.
- Constraints: the section "Global Constraints".
- Non-goals: the review ledger, team approval policies, who may waive a review, and the `project.review: self_check` switch.

### Requirement map

| Requirement | Track |
|---|---|
| US-1: blocking classes in `agents/code-reviewer.md`; a notes-only report starts with two `approved` lines; the review and review-response skills record notes without a new cycle | 5 |
| US-2: the `spec:` and `code:` lines; approved only when both are `approved`; the close reason names both verdicts, the cycle count, and the reviewer or `self_check` | 5 (text), 2 (the two verdicts in the event) |
| US-3: `mode: self_check` for a docs-only diff and for the first catalog model at `low`; `independent` for every other route, in team mode, and with the ledger on | 1 |
| US-3: the execute skill runs no reviewer agent for a `self_check` track and records the self check | 5 |
| US-4: the `branch review` step in its four cases, and in team mode | 3 |
| US-4: the branch is reviewed by `gin:code-reviewer` on the branch diff and recorded with `gin reviewer record --branch` | 2 (record), 3 (the `next:` line), 5 (ship skill) |
| US-5: one `review.completed` event per recorded review, with its cycle number | 2 |
| US-5: `gin reviewer --task-id` returns the next cycle and exits 2 at the cap, naming the track and the cap | 2 |
| US-5: the state card of `gin prime` shows the cycles used from the same events | 4 |
| Errors: without `--task-id` no cycle check; the refusals of `record`; no event means cycle 1 and no branch review | 1, 2, 3 |
| Testing: `review_route` modes | 1 |
| Testing: `gin reviewer record` and `gin reviewer --task-id` | 2 |
| Testing: `gin ship check` | 3 |
| Testing: `gin prime` | 4 |
| Testing: skill and agent text, budget tests green | 5 |
| Testing: the measure in the ship note | Validation |

## Approach Options

### Option 1: review events in the workflow event log, owned by `reviewer.py`

- Summary: `gin reviewer record` appends `review.completed` to `.agent-workflow/runtime/events.jsonl` through `WorkflowEventStore`. `gin reviewer`, `gin ship check`, and `gin prime` count cycles and find self checks with two helpers of `reviewer.py`.
- Pros: the event schema accepts any `event_type` and any payload object (`schemas.py:338-353`), so no schema or migration changes; `ship.py` and `prime.py` already read this log; `review.waived` is the precedent (`close_guard.py:26-37`).
- Cons: the log is local to one machine and is not in git, so a workflow continued on another machine starts at cycle 1 and has no recorded self check.

### Option 2: review records in the tracker

- Summary: write each review as a comment or a note on the track bead and count cycles from there.
- Pros: the record travels with the tracker.
- Cons: `gin ship check` and `gin prime` would need one tracker call per track; the markdown backend has no comments; the fixed interface names an event.

### Recommended Approach

- Selected option: Option 1.
- Rationale: it is the interface the next epic consumes, and it adds no tracker call to the state card or to the ship check.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list; `close_guard.py`, `events.py`, `schemas.py`, `project.py`, `catalog.py`, and `cli.py` are read and not changed.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Tracks 1 and 2 edit reviewer.py, tracks 1 to 4 edit docs/reference/cli.md, and track 5 describes what they built
```

## Tasks

### Track 1: Review mode in `gin reviewer`

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:14-17` (imports), `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:29-39` (a new `review_mode` after `review_route`), `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:42-102` (`route` returns `mode`)
  - Modify `docs/reference/cli.md:459-470` (the `gin reviewer` section: `mode`)
  - Test `tests/workflow_core/test_reviewer.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one pure function and one new key in one module, with the cases listed in the spec.
- **Acceptance criteria**: US-3 criteria 1 and 2; the existing tests of `test_reviewer.py` pass unchanged; `gin docs check` passes.
- **Estimated complexity**: low

Interface:

```python
MODES = ("self_check", "independent")

def review_mode(catalog: Catalog, model: str, effort: str | None, changed: Sequence[str],
                *, team: bool, ledger: bool) -> str: ...
```

`route(...)` keeps its signature and returns the same document with one more key: `"mode": "self_check" | "independent"`.

Decisions:

- `review_route` keeps its signature and its three-value result, because eight existing tests compare it. The mode is a second function, called by `route` with the same catalog, the implementer's model and effort as given on the command line, and the changed paths.
- `review_mode` returns `independent` when `team` or `ledger` is true. Otherwise it returns `self_check` when `changed` is not empty and `is_docs` is true for every path, or when `tier_of(catalog, model) == "low"` and `effort == "low"`. Otherwise `independent`.
- `tier_of` returns `medium` for a catalog with one model, so a one-model catalog (`codex`) never gets a self check from its route. A catalog without efforts never does either, because its effort is `None`.
- An empty diff is not docs-only: its mode comes from the route alone.
- `route` reads team mode with `team.load_team(config_dict) is not None` and the ledger with `project.project_settings(config_dict).review_ledger`. Both read the configuration `route` already has; no file is read twice.
- The other keys of the document do not change. For a weakest-model track with non-docs files at `low` effort the document says `mode: self_check` and still carries the raised `model` and `reason`; the stage ignores `routes` for a self check.
- `docs/reference/cli.md`: the `gin reviewer` section gains one paragraph for `mode` (the two `self_check` cases, `independent` in team mode and with the ledger on), and the route document in the text gains `"mode"`.

Tests (class `ReviewRouteTests` for the function, `RouteTests` for the document):

- `test_mode_docs_only_is_self_check`: `sonnet`/`medium` with `["README.md", "docs/a.md"]` gives `self_check`.
- `test_mode_weakest_model_at_low_is_self_check`: `haiku`/`low` with `["src/app.py"]` gives `self_check`.
- `test_mode_weakest_model_at_medium_is_independent`: `haiku`/`medium` with `["src/app.py"]` gives `independent`.
- `test_mode_middle_model_is_independent`: `sonnet`/`low` with `["src/app.py"]` gives `independent`.
- `test_mode_empty_diff_follows_the_route`: `[]` gives `independent` for `sonnet`/`medium` and `self_check` for `haiku`/`low`.
- `test_mode_one_model_catalog_is_independent`: the `codex` catalog at `low` with a code path gives `independent`.
- `test_mode_team_mode_is_always_independent`: `team=True` gives `independent` for a docs-only diff and for `haiku`/`low`. This is the team mode test of the track.
- `test_mode_ledger_on_is_always_independent`: `ledger=True` gives `independent` for the same two inputs.
- `test_route_document_carries_the_mode`: `route(...)` on a repository with one `.md` commit returns `mode: self_check`; with a `team:` section in the configuration it returns `independent`; every key of the old document is still present.
- `test_raise_rule_stays_for_an_independent_review`: `haiku`/`medium` with `src/app.py` returns `mode: independent`, `model: sonnet`, `reason: non-docs files changed`.

### Track 2: The `review.completed` event, `gin reviewer record`, and the cycle count

- **Dependencies**: Track 1
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:14-17` (imports), `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:42-102` (`route` returns `cycle`), `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:105-142` (`main`: `--task-id`, the cap, and the `record` subcommand)
  - Modify `docs/reference/cli.md:459-470` (the `gin reviewer` section: `--task-id`, `cycle`, `record`, exit codes)
  - Modify `docs/concepts/state-model.md:34` (the list of event types gains `review.completed`)
  - Test `tests/workflow_core/test_reviewer.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** one module, but the count, the cap, the refusals that must write nothing, and the workflow lookup are a list of edge cases that each need a test.
- **Acceptance criteria**: US-5 criteria 1 to 3; the "Errors and compatibility" rules for `gin reviewer` and `gin reviewer record`; `gin docs check` passes.
- **Estimated complexity**: medium

Interface:

```
gin reviewer --base SHA --implementer PROVIDER --model MODEL [--effort EFFORT] [--worktree DIR] [--repository DIR] [--task-id ID] [--json]
gin reviewer record (--task-id ID | --branch) --mode MODE --spec VERDICT --code VERDICT --actor ID [--workflow-id ID] [--worktree DIR] [--repository DIR]
```

```python
REVIEW_COMPLETED = "review.completed"
VERDICTS = ("approved", "changes_requested")

def is_approved(event: WorkflowEvent) -> bool: ...          # spec and code are both "approved"
def reviews(events: Iterable[WorkflowEvent], task_id: str | None, workflow_id: str | None = None) -> list[WorkflowEvent]: ...
def cycles_used(events: Iterable[WorkflowEvent], task_id: str | None, workflow_id: str | None = None) -> int: ...
def record(root: Path, *, task_id: str | None, mode: str, spec: str, code: str, actor: str,
           workflow_id: str | None = None, worktree: Path | None = None) -> dict[str, Any]: ...
```

The event, as `WorkflowEvent.create` gets it:

```python
WorkflowEvent.create(
    event_type="review.completed", workflow_id=workflow, task_id=task_id, actor=actor,
    payload={"task_id": task_id, "scope": "track" | "branch", "mode": mode, "spec": spec, "code": code,
             "cycle": cycle, "actor": actor, "head": head},
    idempotency_key=f"{task_id or 'branch'}:review.completed:{cycle}:{head}")
```

`record` prints one JSON object and exits 0: `{"status": "recorded", "event_id", "workflow_id", "task_id", "scope", "mode", "spec", "code", "cycle", "head"}`. Every refusal prints `error: <cause>` on stderr, exits 2, and writes nothing.

Decisions:

- `main` routes `record` as the first argument to a second parser; every other call is the route parser of today plus `--task-id`. `cli.py` already sends `reviewer` to `reviewer.main` (`cli.py:206-208`) and does not change.
- The log is `main_checkout(root) / ".agent-workflow/runtime/events.jsonl"`. `record` opens it with `lifecycle_cli._get_event_store(root)`, which creates the folder. The route call reads it with `WorkflowEventStore(path).read_all()` only when the file exists, so `gin reviewer` without `record` still writes nothing. An unreadable log exits 2 with its cause.
- `reviews(events, task_id)` returns the `review.completed` events of that track in log order, across workflow ids, because a bead id is unique in a repository. `reviews(events, None, workflow_id)` returns the branch-scope events of that workflow.
- `cycles_used` is the number of events after the last one that `is_approved`. An approved review ends a run of cycles, so a track reopened after its approval starts again at cycle 1.
- `gin reviewer --task-id ID` adds `"cycle": cycles_used + 1` to the document. It asks the tracker nothing: an id without events has cycle 1. When `cycles_used >= project_settings(config).max_cycles` it prints `error: <ID> has used <n> of <max> review cycles (routing.review.max_cycles); ask the user how to continue` and exits 2. Without `--task-id` the document has no `cycle` key and no cap applies; that is also how the stage runs a cycle the user allowed after the cap.
- `record` computes the cycle and appends inside one `store.transaction()`, so two calls never get the same cycle. The cycle of a track event is `cycles_used + 1` for the track; of a branch event, for the branch-scope events of the workflow. `record` applies no cap.
- `head` is `git rev-parse HEAD` in `--worktree`, else in the repository root. A failed `git rev-parse` exits 2.
- `--task-id` and `--branch` are a required mutually exclusive group; `--mode` takes `MODES`, `--spec` and `--code` take `VERDICTS`; argparse refuses anything else with exit 2.
- `record --task-id` asks the tracker with `tasks.query_result(root, ["show", ID])`. A cause, or no record, exits 2 with `unknown task <ID>` or `tracker unavailable: <cause>`.
- The workflow id of a track event is `--workflow-id`; else the workflow of the latest `orchestration.ready` event whose payload `epic` is the bead's `parent` (the bead itself when it has none); else that epic id. This is the lookup `close_guard._record_waiver` does (`close_guard.py:32-34`).
- The workflow id of a branch event is `--workflow-id`; else the workflow of the latest `orchestration.ready` event whose evidence names the current branch as its third `;` part (the form `ship._recorded_branch` reads, `ship.py:813-825`); else exit 2 with `pass --workflow-id <id>`.
- `record --branch --mode self_check` exits 2: a branch review is done by an agent. `record --mode self_check` in team mode or with the ledger on exits 2 with `self_check is not allowed in team mode` or `self_check is not allowed with the review ledger`.
- The log is local to the machine and is not in git. A workflow continued on another machine has no event there, so it starts at cycle 1; in team mode each member counts the cycles of the reviews run on their machine.
- `docs/reference/cli.md`: the usage block gains the two lines above; one paragraph for `--task-id` and the cap, one for `record` with its JSON and refusals; the exit code line gains the cap and the refusals of `record`.

Tests (new classes `CycleTests` and `RecordTests`, a git repository in a temporary folder, `tasks.query_result` mocked):

- `test_record_writes_the_event`: one `record --task-id t-1 --mode independent --spec approved --code changes_requested --actor reviewer:claude:session-1` appends one event with the eight payload keys, `scope: track`, `cycle: 1`, `head` equal to `git rev-parse HEAD`, the event `actor`, and the workflow of the `orchestration.ready` event of the bead's parent.
- `test_cycle_number_across_three_reviews`: two `changes_requested` reviews and one approved review of one track get cycles 1, 2, 3; a fourth review after the approval gets cycle 1.
- `test_record_branch_writes_scope_branch_and_head`: `record --branch --workflow-id wf` writes `task_id: null`, `scope: branch`, and the head; a second branch review after a new commit carries the new head.
- `test_record_branch_finds_the_workflow_from_the_branch`: without `--workflow-id`, the workflow of the `orchestration.ready` event whose evidence names the current branch is used; with no such event the call exits 2.
- `test_record_refusals_write_nothing`: an unknown task id, an unavailable tracker, a verdict `ok`, a mode `quick`, neither `--task-id` nor `--branch`, both of them, and `--branch --mode self_check` each exit 2 and leave the log unchanged or absent.
- `test_record_refuses_self_check_in_team_mode`: with a `team:` section, `record --mode self_check` exits 2 and writes nothing; `--mode independent` records. This is the team mode test of the track.
- `test_record_refuses_self_check_with_the_ledger`: the same with `project.review_ledger: true`.
- `test_reviewer_returns_the_next_cycle`: `gin reviewer --task-id t-1` returns `cycle: 1` with no event and `cycle: 2` after one `changes_requested` review.
- `test_reviewer_exits_2_at_the_cap`: with `max_cycles` 2 and two `changes_requested` reviews, exit 2 and the message names `t-1`, `2 of 2`, and `ask the user`.
- `test_reviewer_without_task_id_has_no_cycle_and_no_cap`: the same log, no `--task-id`: exit 0, no `cycle` key, `mode` present.
- `test_route_call_writes_nothing`: `gin reviewer --task-id t-1` on a repository without `.agent-workflow/runtime/` creates no folder and no file.
- `test_events_pass_the_store_validation`: the recorded log reads back with `WorkflowEventStore.read_all()`.

### Track 3: The `branch review` step of `gin ship check`

- **Dependencies**: Track 2
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:623-645` (a new step `branch_review` after `lane_plan`), `plugins/gin-workflow/src/scripts/workflow_core/ship.py:1990-1991` (`CHECK_STEPS`), `plugins/gin-workflow/src/scripts/workflow_core/ship.py:2022-2024` (`CHECK_NAMES`)
  - Modify `docs/reference/cli.md:616-637` (the step list of `gin ship check` and one paragraph for the step)
  - Test `tests/workflow_core/test_ship_cli.py`, `tests/workflow_core/test_ship_modes.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** one read-only step, but it joins the tracker, the event log, and git in a module whose step order three tests pin, and it must behave in team mode, in a workspace, and on a resumed `merge`.
- **Acceptance criteria**: the four criteria of US-4 and the team mode rule; `gin ship check` still writes nothing; the step order tests pass with the new step.
- **Estimated complexity**: medium

Interface:

```python
def branch_review(context: Context) -> StepResult: ...   # the step "branch review"

CHECK_STEPS: tuple[Step, ...] = (gate, hooks, review_waivers, acceptance, prep, ledger, sdd, qa, lane_plan,
                                 branch_review, pending, pull_request, options)
```

`CHECK_NAMES` gains `"branch review"`. The JSON of `gin ship check` gains one entry in `steps` with the keys every step has (`name`, `status`, `detail`, `cause`, `next`).

Decisions:

- The step comes after every check that can fail and before `pending`, so a commit that fixes another check is made before the branch is reviewed. `MERGE_STEPS` and `PR_STEPS` are built from `CHECK_STEPS` and get the step at the same place; `CLOSE_STEPS` does not have it.
- In team mode (`context.team is not None`) the step is `ok` with `team mode: a person reviews the pull request of the lane`.
- The tracks are `_closed_tracks(context)` (`ship.py:459-463`): the closed tracks of the epic that are not `prep`, or the standalone bead. The events are `_events(_home(context))`. A track is self-checked when `reviewer.reviews(events, track)` holds an event with `mode: self_check`.
- With no self-checked track, or no epic, the step is `ok` with `not needed: no track was self-checked`.
- The tip is `git rev-parse <_feature(context)>`. The step is `ok` with `approved at <sha> by <actor>` when a `review.completed` event has `scope: branch`, both verdicts `approved`, and `head` equal to the tip. The match is by commit, not by workflow id, because the commit names the reviewed content.
- Otherwise the step is `failed` with the detail `needed: <track ids> self-checked` and one of these causes: `no branch review at <sha>`; `the last branch review is at <sha>, and the branch has moved`; `the branch review at <sha> requested changes`.
- `next:` of that failure is one line: `review <base>...<feature> with gin:code-reviewer at the route of "gin reviewer --base <base> --implementer <harness> --model <first catalog model> [--effort low] --json", then gin reviewer record --branch --mode independent --spec <verdict> --code <verdict> --actor <actor_id> --workflow-id <id>, then run gin ship check again`. `<harness>` is the configured `harness` (the text `<provider>` when none is set), and the model is the first of `catalog_for(config, harness)`; `--effort low` is left out for a catalog without efforts. This route gives the branch reviewer the weakest model, raised to the middle one when the branch changes non-docs files: the route a self-checked track on the weakest model had before this change.
- When a branch review is needed and `track_branches(context)` is not empty, the step fails first with the cause `track branches are not merged into <feature>: <branches>` and `next: merge each into <feature> (git merge --no-edit <branch>), then run gin ship check again`. The review must cover the commits `integrate` would add, and `check` writes nothing, so it cannot merge them itself. `integrate` then finds nothing left to merge.
- `gin ship check` writes nothing: the step reads the log and runs `git rev-parse` only.
- A commit on the feature branch after the branch review fails the step again. This includes the knowledge commit of the ship skill and, with the SDD layout, the `archive` commit of a `merge` or `pr` run that stopped later: the second run asks for a new branch review. Track 5 puts the knowledge commit before the branch review in the ship skill.
- In a workspace the step checks the feature branch of the checkout `gin ship` runs in. The event has one `head`, so a later commit in a child repository is not seen by the step; the docs paragraph says so.
- `docs/reference/cli.md`: the list becomes 13 steps with `branch review` as step 10, and `pending`, `pull request`, and `options` become 11 to 13. One paragraph gives the pass rule, the three causes, the pending track branches, team mode, and the workspace limit.

Tests (`test_ship_cli.py`, a new class `TestBranchReview(ShipCheckCase)` that appends `review.completed` events to the fixture's log with `WorkflowEvent.create`; `test_ship_modes.py` for team mode):

- `test_check_all_ok` (existing, `test_ship_cli.py:189-199`): the expected list gains `branch review` between `lane plan` and `pending`.
- `test_branch_review_not_needed_without_a_self_check`: no event, and a log with only `mode: independent` track events: `ok branch review: not needed`.
- `test_branch_review_fails_without_a_branch_event`: one closed track with a `self_check` event: exit 1, `failed branch review`, the cause `no branch review at`, and `next:` names `gin reviewer record --branch` and the workflow id.
- `test_branch_review_passes_at_the_current_head`: the same plus an approved branch event at the tip: exit 0 and `approved at`.
- `test_branch_review_fails_after_a_new_commit`: the same, then one more commit on the feature branch: exit 1 with `the branch has moved`.
- `test_branch_review_fails_on_changes_requested`: a branch event at the tip with `code: changes_requested`: exit 1.
- `test_branch_review_ignores_a_self_check_of_another_epic`: a `self_check` event for a bead that is not a closed track of the epic: `not needed`.
- `test_branch_review_wants_pending_track_branches_merged`: a self-checked track with an unmerged track worktree: exit 1 and the cause names the track branch.
- `test_branch_review_writes_nothing`: HEAD, the index, the refs, and the log bytes are the same before and after a failing check.
- `test_branch_review_in_the_json_output`: `--format json` has a step named `branch review` with the five step keys.
- `test_merge_step_order` and `test_pr_step_order` (existing): pass unchanged, because they read `CHECK_STEPS`.
- `test_branch_review_always_passes_in_team_mode` (`test_ship_modes.py`, class `TestTeamCheck`): with the team fixture and a `self_check` event for a closed track of the lane, the step is `ok` with `team mode`. This is the team mode test of the track.

### Track 4: Review cycles on the state card

- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/prime.py:284-304` (a new `recorded_cycles` next to `review_cycles`), `plugins/gin-workflow/src/scripts/workflow_core/prime.py:403-404` (the `cycles` job)
  - Modify `docs/reference/cli.md:85` (the `Review cycles:` sentences of `gin prime`)
  - Test `tests/workflow_core/test_prime.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one small function on the helper of track 2, inside the bounded round of the card; the dependency on track 3 is only the shared docs file.
- **Acceptance criteria**: US-5 criterion 4; the card of a project with the ledger on does not change.
- **Estimated complexity**: low

Interface:

```python
def recorded_cycles(root: Path, epic: str, events: Sequence[WorkflowEvent], max_cycles: int) -> list[str]: ...
```

It returns `<bead> <used>/<max>` for each in-progress track of `epic` with at least one cycle used, in tracker order.

Decisions:

- `recorded_cycles` lists the in-progress tracks with the query `review_cycles` uses (`["list", "--parent", epic, "--status", "in_progress"]`) and counts with `reviewer.cycles_used(events, bead)`. It reads `ctx.events`, which the card already loaded, so it adds no file read.
- The `cycles` job runs when `ctx.beads and epic`: with `ctx.settings.review_ledger` it is `review_cycles` as today, otherwise `recorded_cycles(ctx.root, epic, ctx.events, ctx.settings.max_cycles)`.
- The line stays `Review cycles: <bead> <used>/<max>, ...` (`prime.py:447-452`), and it is left out when no track has a cycle used. A track whose last review is approved shows nothing.
- Team mode needs no branch here: the card shows the cycles of the reviews recorded on this machine.
- `docs/reference/cli.md:85`: `Review cycles:` appears with or without the ledger; without it, the cycles come from the `review.completed` events since the track's last approved review.

Tests (class `BeadsLinesTests`):

- `test_review_cycles_only_with_the_review_ledger` (existing, `test_prime.py:468-474`) is renamed `test_review_cycles_come_from_the_ledger_when_it_is_on` and keeps its second half: with `review_ledger: true` the line is the mocked `review_cycles` value and `recorded_cycles` is not called.
- `test_review_cycles_come_from_the_events`: ledger off, one in-progress track `t-1` with two `changes_requested` events: the card has `Review cycles: t-1 2/2`.
- `test_review_cycles_reset_after_an_approved_review`: `changes_requested`, `approved`, `changes_requested` for `t-1` gives `t-1 1/2`.
- `test_no_review_cycles_line_without_events`: ledger off and no `review.completed` event: no `Review cycles:` line.
- `test_review_cycles_in_team_mode`: with a `team:` section and one `changes_requested` event for an in-progress track, the line shows `1/2`. This is the team mode test of the track.

### Track 5: Reviewer brief, skills, and docs

- **Dependencies**: Track 4
- **Files**:
  - Modify `plugins/gin-workflow/src/agents/code-reviewer.md:51` (A1), `plugins/gin-workflow/src/agents/code-reviewer.md:59` (A2), `plugins/gin-workflow/src/agents/code-reviewer.md:65` (A3)
  - Modify `plugins/gin-workflow/src/skills/review/SKILL.md:19` (R1), `plugins/gin-workflow/src/skills/review/SKILL.md:21` (R2), `plugins/gin-workflow/src/skills/review/SKILL.md:28` (R3), `plugins/gin-workflow/src/skills/review/SKILL.md:31` (R4)
  - Modify `plugins/gin-workflow/src/skills/review-response/SKILL.md:11` (P1), `plugins/gin-workflow/src/skills/review-response/SKILL.md:37` (P2)
  - Modify `plugins/gin-workflow/src/skills/execute/SKILL.md:40-41` (X1, X2)
  - Modify `plugins/gin-workflow/src/skills/ship/SKILL.md:17` (S1)
  - Modify `docs/changelog.md`, `docs/concepts/lifecycle.md:74`, `docs/reference/skills.md:15`, `docs/reference/skills.vi.md`
  - Test `tests/workflow_core/test_skill_routing.py`, `tests/workflow_core/test_token_budget.py`
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** exact text replacements under character budgets, with a known list of tests that pin the old sentences.
- **Acceptance criteria**: US-1; US-2; US-3 criterion 3; the ship skill sends a failed `branch review` step to `gin:code-reviewer` and `gin reviewer record --branch`; `test_token_budget.py` passes with no cap changed; `gin docs check` passes.
- **Estimated complexity**: medium

Each edit replaces the quoted old text with the new text, once. Sizes are in characters, measured on `master` of 2026-11-30.

`agents/code-reviewer.md` (3,613 to 3,916; cap 4,000):

- A1 (+153). Old: `Lead with findings, ordered by severity. Do not pad the report with style nits. Every issue must include:` New: `A finding blocks only when it shows wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss. Everything else is a note: report it, and never request changes for it. Lead with blocking findings. Every issue must include:`
- A2 (-8). Old: ``- `Verdict`: `must fix`, `should fix`, or `consider`.`` New: ``- `Verdict`: `must fix` (blocking) or `note`.``
- A3 (+158). Old: ``Start the report with a verdict: `approved` or `changes requested`.`` New: ``Start the report with two lines: `spec: approved|changes requested` (the change meets its requirements and acceptance criteria) and `code: approved|changes requested` (the code is sound). With notes only, both say `approved`.``

`skills/review/SKILL.md` (4,765 to 5,522; the review chain 10,503 to 11,260; cap 12,000):

- R1 (+148), in Requesting step 2. Old: ``[--worktree <dir>] --json`; in a workspace, for a track whose `Repo:` is a child, pass its lane worktree as `--worktree`. Spawn`` New: ``[--worktree <dir>] --task-id <bead> --json`; in a workspace, for a track whose `Repo:` is a child, pass its lane worktree as `--worktree`. With `mode: self_check`, spawn no reviewer: do the self check above, record it (step 5), and skip the rest of this step. Otherwise spawn``
- R2 (+314), Requesting step 4 and a new step 5. Old: ``4. Handle findings with the `review-response` skill: fix Critical immediately and Important before proceeding, note Minor ones, and push back with evidence when the reviewer is wrong. Then ask the same reviewer again.`` New, two lines:

```
4. Handle findings with the `review-response` skill: fix each blocking finding, record each note without a new cycle, and push back with evidence when the reviewer is wrong. After `changes requested`, ask the same reviewer again.
5. With `project.review_ledger` off, record each review: `gin reviewer record --task-id <bead> --mode <mode> --spec <verdict> --code <verdict> --actor <the reviewer's actor_id, or yours for a self check>`, each verdict `approved` or `changes_requested`. The track is approved when both are `approved`.
```

- R3 (+165), Reviewing step 5. Old: ``5. Report a verdict, `approved` or `changes requested`, and each finding with an id, severity, file and line, and fix. Approve only when every finding is resolved.`` New: ``5. Start the report with `spec: approved|changes requested` and `code: approved|changes requested`, then each finding with an id, severity, file and line, and fix. Only a blocking finding requests changes: wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss. Everything else is a note.``
- R4 (+130), in Cycles. Old: ``Each unresolved revision is a new review cycle. After `project.max_cycles` cycles without approval, ask the user (with the ledger, `human_decision_required` per `ledger.md`) instead of retrying.`` New: ``Each recorded review is one cycle: `gin reviewer --task-id` prints the next `cycle` and exits 2 at the cap. After `project.max_cycles` cycles without approval, ask the user (with the ledger, `human_decision_required` per `ledger.md`) instead of retrying; a cycle the user then allows runs `gin reviewer` without `--task-id`.``

`skills/review-response/SKILL.md` (4,379 to 4,609; cap 6,000):

- P1 (+191), in Triage. Old: `each gets an explicit answer and there is no silent dismissal. When undecided` New: `each gets an explicit answer and there is no silent dismissal. A note (anything but wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss) goes into your report or a follow-up bead and never starts another cycle. When undecided`
- P2 (+39), in Completion. Old: `The cycle ends when the reviewer approves; with the ledger` New: ``The cycle ends when the reviewer's `spec:` and `code:` lines both say `approved`; with the ledger``

`skills/execute/SKILL.md` (5,552 to 5,715; the execute chain 10,175 to 10,338; cap 12,000):

- X1 (+131), step 4.1. Old: ``1. Request review (the `review` skill) as its implementer and wait for its outcome.`` New: ``1. Request review (the `review` skill) as its implementer and wait for its outcome. When `gin reviewer` returns `mode: self_check`, run no reviewer agent: do the self check and record it with `gin reviewer record`.``
- X2 (+32), step 4.2. Old: ``naming the reviewer (or `self_check`), cycle count, and finding count;`` New: ``naming the `spec` and `code` verdicts, the reviewer (or `self_check`), cycle count, and finding count;``

`skills/ship/SKILL.md` (4,777 to 5,101; the ship chain 7,880 to 8,204; cap 12,000):

- S1 (+324), step 2. Old: ``Send a track that is neither back to `/gin:review`.`` New: ``Send a track that is neither back to `/gin:review`. When the `branch review` step fails, do step 3 first, then follow its `next:` line: `gin:code-reviewer` reviews the branch diff as the `review` skill's reviewer, and `gin reviewer record --branch` records its two verdicts. On `changes requested`, reopen the track that owns the finding (`gin task reopen`) and fix it there.``

Decisions:

- If an earlier epic changed one of the old texts, the developer applies the same change of meaning to the text it finds, measures the file and its chain again with `workflow_core.budget.stage_chars`, and stops and asks when a cap would be passed.
- The ledger sentences of `agents/code-reviewer.md:65` and of the skills do not change. With the ledger on, `gin reviewer` returns `independent`, the ledger counts the cycles, and step 5 of the review skill does not apply.
- Team mode adds no sentence: the `## review` section of the `team` skill says a track is reviewed as outside team mode by the agent `gin reviewer` picks, and that stays true, because `gin reviewer` returns `independent` there and the `branch review` step passes.
- The line `project.review: self_check` of the review skill (`skills/review/SKILL.md:13`) does not change. It is the self check that R1 and X1 point to.
- The other harness builds take these files from `src/` when `install.sh` builds them; no file under `dist/` is edited.
- `docs/concepts/lifecycle.md:74` says in two more sentences: a review blocks only on the four classes and returns a `spec` and a `code` verdict; outside team mode a docs-only track and a track on the weakest model at `low` effort are self-checked and the branch is reviewed once at ship. It links to the `gin reviewer` section of the CLI reference and restates no flag.
- `docs/reference/skills.md:15` and its Vietnamese twin: the `review` row names the self check by risk and the two verdicts.
- `docs/changelog.md`, under `## [Unreleased]`: `### Added` for `gin reviewer record`, `mode` and `cycle` of `gin reviewer`, the `review.completed` event, and the `branch review` step; `### Changed` for the blocking classes, the two verdict lines, the self check of low-risk tracks, and `Review cycles:` on the state card without the ledger.

Tests (`test_skill_routing.py`):

- `test_review_response_and_reviewer_use_the_ledger_only_when_on` (existing, line 466): the needle `` `approved` or `changes requested` `` becomes `` `spec: approved|changes requested` ``.
- `test_reviewer_brief_names_the_blocking_classes`: `agents/code-reviewer.md` holds `wrong behaviour`, `acceptance criterion or requirement`, `security defect`, `data loss`, and `Everything else is a note` in one line.
- `test_reviewer_report_starts_with_two_verdict_lines`: the agent file and the review skill both hold `` `spec: approved|changes requested` `` and `` `code: approved|changes requested` ``, and the agent file says that with notes only both say `approved`.
- `test_notes_never_start_a_cycle`: the review skill has a line with `record each note` and `without a new cycle`; the review-response skill has a line with `note` and `never starts another cycle`.
- `test_review_skill_records_each_review`: the review skill has a line with `gin reviewer record --task-id`, `--spec`, `--code`, and `approved when both`.
- `test_self_check_mode_runs_no_reviewer`: the review skill has a line with `mode: self_check` and `spawn no reviewer`; the execute skill has a line with `mode: self_check`, `no reviewer agent`, and `gin reviewer record`.
- `test_close_reason_names_both_verdicts`: the execute skill has a line with `gin task close`, `` `spec` and `code` verdicts ``, `self_check`, and `cycle count`.
- `test_ship_skill_sends_a_failed_branch_review_to_the_reviewer`: the ship skill has a line with `branch review`, `gin:code-reviewer`, `gin reviewer record --branch`, and `step 3 first`.
- `test_ship_skill_keeps_the_review_confirmation`, `test_review_and_dispatch_skills_keep_their_rules`, `test_review_skill_names_the_ledger_only_when_it_is_on`, and `test_team_review_needs_no_pull_request` (existing) pass unchanged; the last one is the team mode test of the track.
- `test_token_budget.py` passes unchanged: `test_each_stage_chain_within_budget` and `test_commands_agents_and_shared_skills_within_budget` are the budget checks.

## Integration

- **Branch**: `feat/review-by-risk`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `python3 -m pytest -n auto` passes with `bd` off PATH (before a release tag only)
- [ ] `gin docs check` passes
- [ ] Manual, after `./install.sh` from the feature branch: `gin reviewer --base <sha> --implementer claude --model haiku --effort low --task-id <bead> --json` prints `mode: self_check` and `cycle: 1`; `gin reviewer record` for that bead prints `recorded`; `gin ship check` fails `branch review` until a branch review is recorded at the tip
- [ ] This epic ships with its own `branch review` step when one of its tracks was self-checked
- [ ] The ship note records review runs per developer run and reopened beads, before (111 review runs for 105 developer runs) and after, counted from the session transcripts the way the baseline was
- [ ] Team behaviour (`mode: independent`, the `branch review` step passing) is checked on the team's project before the release that carries it

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-review-by-risk`; track beads close after tests and review pass.
- `gin-workflow-execute-workflow` consumes the section "Fixed interfaces". It rewrites the execute skill, so X1 and X2 are the smallest edit that keeps the execute stage correct until then.
- Open points for the maintainer, each decided above in the smallest way that fits the spec: the cap has no command that lifts it, so an allowed extra cycle runs `gin reviewer` without `--task-id`; pending track branches are merged by hand before a branch review; the event log is local to one machine; a workspace branch review records one head.
