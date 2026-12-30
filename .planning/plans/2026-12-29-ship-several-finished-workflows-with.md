# Plan: Ship several finished workflows with one approval

Epic: gin-workflow-98du
Spec: `.planning/specs/2026-12-28-ship-several-finished-workflows-with-design.md`

## Objective

After a scheduled run, `/gin:ship a b` shows one approval that names `a` and `b` with their feature branches, base, and `merge`. `gin ship batch merge --workflow-id a --workflow-id b` then proves that both branches merge and pass the verify commands together, and merges them in that order. If anything fails before the first merge, the base keeps its commit. A failure after that names what was merged and what was not. `gin ship check`, `merge`, `pr`, and `discard` of a standalone bead refuse a checkout on another branch instead of taking that branch as the feature branch.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: `gin ship` takes one `--workflow-id` (`plugins/gin-workflow/src/scripts/workflow_core/ship.py:2439`), so each finished item of a scheduled run needs its own `/gin:ship` and `/clear`. For a standalone bead that recorded no branch, `resolve_context` takes the topic from a current `feat/` branch (`ship.py:174`), and `feature_branch.choose` returns it before `feat/<bead>` (`plugins/gin-workflow/src/scripts/workflow_core/feature_branch.py:61-68`). `_on_feature` then accepts HEAD (`ship.py:1134-1137`), so `merge` from another workflow's checkout would merge that branch.
- Success criteria: the acceptance criteria of US-1 to US-4 of the spec, each proven by a test named below; `python3 -m pytest -n auto` and `gin docs check` pass.
- Constraints: the JSON and steps of single `gin ship` do not change, except the `branch` refusal of the standalone case and the `evidence` step of an item in a batch. `batch check` writes no commit on a branch, bead, event, or file outside its temporary worktree. A batch runs only outside team mode and outside a workspace. Both task backends work.
- Non-goals: the `pr`, `keep`, and `discard` options in a batch; rollback of merges that landed; running the batch from the schedule; changing `gin reviewer --branch`.
- Decisions confirmed in plan review:
  - TQ-1 of the spec, option 1: for a standalone bead that recorded no branch, `check`, `merge`, `pr`, and `discard` refuse every current branch other than `feat/<bead>` and the base, so `merge` and `close` agree (Track 1).
  - No track edits `docs/changelog.md`; it is written at release (`docs/contributing.md:136`). See Notes.
  - `gin ship batch list` reads the tracker with one `list --all --limit 0` query for all workflows, not one `show` per workflow (Track 2).
  - The trial's run of the verify commands records no verification pass: `hooks.verify(..., record=False)` (Track 3).

## Approach Options
### Option 1: A `ship_batch` module that drives the existing ship steps in process
- Summary: `workflow_core/ship_batch.py` resolves one `ship.Context` per item with `ship.resolve_context` in the item's checkout, runs `ship.steps_for(..., "check")` and `ship.steps_for(..., "merge")` with `ship.run_steps`, and adds its own `items`, `base`, `checks`, `trial`, and `trial checks` steps. `gin ship batch ...` is dispatched from `ship.main`.
- Pros: one implementation of every check and merge step; the "already done" rule of `before_merge` (`ship.py:1122-1131`) holds for free; per-item step results stay structured for the JSON report.
- Cons: `ship.Context` needs one new field for decision 5, and `ship_batch` depends on several private helpers of `ship.py`.

### Option 2: A loop over `gin ship check` and `gin ship merge` subprocesses
- Summary: `gin ship batch merge` runs `gin ship merge --workflow-id <id> --format json` in each checkout and parses the output.
- Pros: no change to `ship.py`.
- Cons: decision 5 needs a hidden flag or an environment variable to replace the `evidence` step; each item pays the start-up of a new process; the trial still has to be written in process.

### Recommended Approach
- Selected option: Option 1.
- Rationale: decision 5 and the per-item report need structured step results, and `ship.py` already keeps step functions separate from `main` (`ship.py:2286-2295`, `ship.py:2465-2495`).

## Scope
- In scope: the standalone feature-branch fix in `ship.py`; `gin ship batch list`, `check`, and `merge` in a new `ship_batch.py`; a branch lookup without a checkout in `feature_branch.py`; a pure delivery-gate helper in `lifecycle_cli.py`; a `record` switch in `hooks.verify`; the ship skill; step 8 of `scheduled.md`; `docs/reference/cli.md`; the `ship` example in `docs/reference/skills.md` and its translation.
- Out of scope: `docs/changelog.md` (see Notes), `schedule.py` (its `/gin:ship` next line at `plugins/gin-workflow/src/scripts/workflow_core/schedule.py:214` stays), `feature_branch.resolve` and `gin reviewer --branch` (`plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:244`), team mode and workspaces in a batch.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Each track builds on the one before it. Tracks 1 to 3 all edit ship.py and docs/reference/cli.md, Track 3 extends the module Track 2 creates, and Track 4 describes the output Track 3 prints.
```

## Tasks
### Track 1: Standalone bead feature branch is never the current checkout
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:138-184,1134-1165,1635-1663,2422-2434` (topic of a standalone bead, refusal helper, `branch`, `discard_branch`, `pr_branch`, `steps_for` of `check`, `checkout_of`)
  - Modify `docs/reference/cli.md:864-880,891-897,936,953-959,966` (the `branch` steps of `check`, `merge`, `pr`, `discard`, and the feature branch of a standalone bead)
  - Test `tests/workflow_core/test_ship_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to one module with exact rules from the spec; the cases are listed below.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_ship_cli.py tests/workflow_core/test_ship_modes.py tests/workflow_core/test_reviewer.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py` passes; `gin docs check` passes; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Decision 4 of the spec. In `resolve_context`, a standalone bead's `topic` is the plan's `feat/<topic>`, else the bead id. It never comes from the current branch. Every other workflow keeps `ship.py:174`. `_feature` then gives the recorded branch, else `feat/<topic>`, which is `feat/<bead>`. `feature_branch.choose` does not change.
  - TQ-1 of the spec, decided as option 1. The refusal covers every branch other than `feat/<bead>` and the base, including a non-`feat/` branch such as `fix/typo`.
  - `_standalone_elsewhere(context)` returns the failed `branch` step when all of these hold: `context.standalone`, no `lane_branch`, `_recorded_branch(context)` is "", `planned_branch` is "", and `context.branch` is neither "" (detached), `feat/<epic>`, nor `context.base`. Detail: `HEAD is on <branch>`. Cause: `<subcommand> runs on feat/<epic>`. Next: `run gin ship <subcommand> from <path>` when `checkout_of(main_root, feat/<epic>)` finds a worktree; else `git checkout feat/<epic>, then run gin ship <subcommand> again`.
  - `branch` (merge) calls it right after the detached-HEAD case, before the `merge_commit` case. `discard_branch` calls it after the detached-HEAD case. `pr_branch` calls it first when `context.branch` is set.
  - `steps_for(context, "check", False)` returns `(check_branch, *CHECK_STEPS)` only when `_standalone_elsewhere(context)` is not None. `check_branch` returns that result. In every other case `check` prints the steps it prints today. The step name is `branch`, which `CHECK_NAMES` already lists (`ship.py:2271-2272`).
  - `checkout_of(main_root, branch)` returns the path of the worktree that has `branch` checked out, or None. Read it from `git branch --list --format=%(worktreepath) <branch>`, as `_delete_branch` does (`ship.py:1370`). Track 3 uses it too.
  - `close` keeps refusing a standalone bead's foreign checkout. With the new topic its `_known_feature` (`ship.py:1838-1844`) knows `feat/<bead>`, so the cause becomes `close runs on feat/<bead> or on <base>`. Update the one assertion of `test_close_does_not_take_the_current_branch_as_the_feature_branch` that names the old cause. Keep the rest of the test: exit 1 and nothing written.
  - Move `test_merge_rerun_names_close_when_the_feature_branch_is_gone` from `fix/typo` to `feat/solo`, because TQ-1's decision refuses `fix/typo`. Keep its assertions.
  - `cli.md`: the feature branch of a standalone bead that recorded no branch is `feat/<bead>`, whatever the current branch is. Name the new `branch` step of `check` and its cause and next for each of the four subcommands.
- **Interfaces**:
  - `ship._standalone_elsewhere(context: Context) -> StepResult | None`
  - `ship.check_branch(context: Context) -> StepResult`
  - `ship.checkout_of(main_root: Path, branch: str) -> Path | None`
- **Tests** (`test_ship_cli.py`, new class `TestStandaloneElsewhere(ShipMergeCase)`. The standalone bead `solo` is closed and recorded with evidence `solo`. `feat/solo` has one commit and is checked out in a linked worktree. The main checkout is on `feat/login`.):
  - `test_check_refuses_another_feat_checkout`: exit 1; the first step is `failed branch: HEAD is on feat/login`; `cause: check runs on feat/solo`; `next:` names the linked worktree path.
  - `test_merge_refuses_another_feat_checkout_and_writes_nothing`: exit 1 at `branch`; `main` keeps its commit; `solo` stays as it was; no `delivery.shipped` event.
  - `test_pr_and_discard_refuse_another_feat_checkout`: both exit 1 at `branch` with their own subcommand in the cause; no push is attempted (the fake `gh` log is empty).
  - `test_next_names_git_checkout_without_a_worktree`: with `feat/solo` checked out nowhere, `next:` is `git checkout feat/solo, then run gin ship check again`.
  - `test_refuses_a_non_feat_branch`: from `fix/typo` the same refusal (TQ-1, option 1).
  - `test_own_checkout_is_unchanged`: from the `feat/solo` worktree, `check` prints the same step names as before the change (no `branch` step) and `merge` exits 0.
  - `test_orchestrated_epic_check_is_unchanged`: `check --workflow-id wf` from `feat/login` lists the same step names as `CHECK_STEPS`.
  - `test_recorded_branch_still_wins`: evidence `solo; none; feat/solo` from `feat/login`: `merge` fails at `branch` with the existing `merge runs on feat/solo` cause.

### Track 2: `gin ship batch list` and the feature branch of an item
- **Dependencies**: Track 1 (both edit `ship.py` and `docs/reference/cli.md`; the item branch follows decision 4)
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/ship_batch.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/feature_branch.py:86-95` (add `of_workflow` after `resolve`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/lifecycle_cli.py:139-172` (extract the pure part of `_delivery_state`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:2437-2470` (`batch` in the parser help, dispatch in `main`)
  - Modify `docs/reference/cli.md:843-852` (usage lines), and a new `### gin ship batch` subsection before `## review-ledger.py` (`docs/reference/cli.md:1032`)
  - Test `tests/workflow_core/test_ship_batch.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a read-only listing with a fixed rule and one tracker query; the refactor of `_delivery_state` is covered by its existing tests.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_ship_batch.py tests/workflow_core/test_ship_cli.py tests/workflow_core/test_lifecycle_cli.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py` passes; no assertion of `test_lifecycle_cli.py` changes; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - `ship.main` hands `argv[1:]` to `ship_batch.main` when `argv[0] == "batch"`, before it parses anything. Import it inside `main`, because `ship_batch` imports `ship`. `_parser` lists `batch` with the help `list, check, or merge several finished workflows`, so that `gin ship --help` shows it.
  - `ship_batch.main` parses `list`, `check`, and `merge` with argparse. This track implements `list`. `check` and `merge` are parsed with their flags from the spec and exit 2 with `cause: not implemented yet` until Track 3 replaces that.
  - Confirmed in plan review: one tracker query for all workflows. Finished, per the spec. The candidates are the workflow ids that have an `orchestration.ready` event in the event log of the main checkout (`ship._events(main_checkout(root))`). The epic of each is `lifecycle_cli._recorded_epic`. Read the tracker once, `["list", "--all", "--limit", "0"]`, as `schedule_cli.snapshot` does (`plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py:78`). Each `bd show` costs about a second (`plugins/gin-workflow/src/scripts/workflow_core/prime.py:176`). Group the rows by `parent`; both backends give that key (`plugins/gin-workflow/src/scripts/workflow_core/task_markdown.py:23`).
  - Extract `lifecycle_cli.delivery_gates(children, record, events, workflow_id) -> dict[str, bool]` from the body of `_delivery_state` (`lifecycle_cli.py:158-172`), with `children` already passed through `tracks_of`. `_delivery_state` calls it, and its return values do not change. `ship_batch` calls it with the rows of the one list query. A workflow is finished when `implementation_complete` is true and `shipped` is false.
  - `feature_branch.of_workflow(root, events, workflow_id, *, standalone_bead)` returns the first of: `recorded_branch`; the approved plan's `Branch` when it starts with `feat/`, read from the main checkout only; `feat/<standalone_bead>` when that is not ""; else "". It never reads the current branch or a lane branch (decision 2).
  - The checkout of an item is `ship.checkout_of(main_root, branch)` (Track 1).
  - The base of a row: `ship._base(checkout or main_root, None, plan base)`, where the plan base is the `Base` line of the approved plan read from the main checkout. A `ShipError` there prints `unknown`.
  - Order: by the timestamp of each workflow's latest `orchestration.ready`, oldest first.
  - Text output: one line per workflow, `<workflow_id> <epic> <branch or unknown> <checkout or none> <base>: <title>`. With none, the line is `no finished workflow`. JSON: `{"status": "ok", "subcommand": "batch list", "workflows": [{"workflow_id", "epic", "title", "branch", "checkout", "base"}]}`, where `checkout` is null when there is none.
  - An unavailable tracker exits 2 with `next: fix the tracker, then run the same gin ship command again` (`ship.TRACKER_NEXT`, `ship.py:955`). `list` writes nothing and runs in every mode.
  - `cli.md`: the usage lines of `batch list`, `batch check`, and `batch merge`; the definition of a finished workflow; the `list` output. Track 3 writes the rest of the subsection.
- **Interfaces**:
  - `lifecycle_cli.delivery_gates(children: Sequence[Mapping[str, Any]], record: Mapping[str, Any] | None, events: Sequence[WorkflowEvent], workflow_id: str) -> dict[str, bool]`
  - `feature_branch.of_workflow(root: Path, events: Sequence[WorkflowEvent], workflow_id: str, *, standalone_bead: str) -> str`
  - `ship_batch.Finished` (frozen dataclass: `workflow_id: str`, `epic: str`, `title: str`, `branch: str`, `checkout: Path | None`, `base: str`)
  - `ship_batch.finished(root: Path) -> list[Finished]` (raises `ship.ShipError` on a tracker failure)
  - `ship_batch.main(argv: Sequence[str]) -> int`
- **Tests** (`test_ship_batch.py`, new class `TestBatchList(ShipMergeCase)` imported from `test_ship_cli`, markdown backend):
  - `test_lists_an_epic_with_closed_tracks_and_an_open_epic`: the fixture's `wf` with branch `feat/login`, checkout the main checkout, base `main`, and title `Login`.
  - `test_lists_a_closed_standalone_bead_without_shipped`: `solo` recorded with evidence `solo` is listed with branch `feat/solo`. With a `delivery.shipped` event it is left out.
  - `test_leaves_out_an_open_track_and_a_closed_epic`: one workflow whose epic has an open track and one whose epic is closed are not listed.
  - `test_checkout_none_and_oldest_first`: a branch checked out nowhere prints `none`; two workflows print in `orchestration.ready` order.
  - `test_json_shape`: the keys above, and `checkout` is null for none.
  - `test_one_tracker_query`: with `tasks.query_result` patched to count calls, `list` makes one query for three workflows.
  - `test_unavailable_tracker_exits_2`: a failing query gives exit 2 and `next: fix the tracker`.
  - `test_of_workflow_ignores_the_current_branch`: for a standalone bead, `of_workflow` gives `feat/<bead>` from a checkout on `feat/login`; the recorded branch wins over it; a plan `Branch` wins over `feat/<bead>`.
  - `test_ship_help_lists_batch`: `gin ship --help` prints `batch`.

### Track 3: `gin ship batch check` and `merge` with one trial
- **Dependencies**: Track 2 (extends `ship_batch.py` and the `gin ship batch` subsection of `docs/reference/cli.md`)
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship_batch.py` (`check`, `merge`, their steps and report)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:55-89,1277-1299` (`Context.batch_trial`, the `evidence` step)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/hooks.py:275-314` (`record` keyword of `verify`)
  - Modify `docs/reference/cli.md` (the `### gin ship batch` subsection that Track 2 adds)
  - Test `tests/workflow_core/test_ship_batch.py`
  - Test `tests/workflow_core/test_ship_modes.py`
  - Test `tests/workflow_core/test_hooks.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** a long chain of git operations over several worktrees: a temporary trial worktree, merges in order, a stop at the first failure, and a resumable second run. It has many failure cases, and each must leave the base unchanged.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto` passes; `gin docs check` passes; `git worktree list` in each test repository holds no `ship-batch-trial-*` entry after a test; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Mode refusal (decision 2) comes first. With `team_for_repo(root)` set, or with `workspace.locate(start).workspace`, `batch check` and `batch merge` exit 2 with `next: /gin:ship <id> for each workflow`.
  - `items`: fewer than two `--workflow-id` values exit 2 with `next: gin ship check --workflow-id <id>`, and a repeated id exits 2. Rows come from `finished`'s query and rule (Track 2). An id whose workflow `delivery_gates` reports shipped is `already done`: it is printed and reported with that status, and left out of every later step. This lets a second run go on after the merges that landed, whose feature branches and checkouts `cleanup` may have removed. An id that is neither finished nor shipped exits 2 with `cause: <id> is not finished`. An item without a branch exits 2 with `cause: the feature branch of <id> is unknown`. An item whose branch does not exist exits 2 with `cause: <branch> does not exist` and `next: gin ship close --workflow-id <id> --evidence <merge commit> when it was merged`. An item whose branch is checked out nowhere exits 2 with `next: git worktree add .planning/worktrees/<id> <branch>`.
  - Only the first item may be checked out in the main checkout. The `base` step of the first merge checks out the base there (`ship.py:1302-1310`), which would take a later item's branch away from it. A later item in the main checkout exits 2 with `next: list <id> first, or git -C <main checkout> checkout <base> and git worktree add .planning/worktrees/<id> <branch>`.
  - Each item's `ship.Context` comes from `ship.resolve_context(checkout, namespace)`. The namespace holds `subcommand`, `workflow_id`, `base` (the given `--base` or None), `lane=None`, `repository=checkout`, `format`, and `actor` for `merge`. `batch merge` calls `ship.refuse(context, "merge")` for each item inside `items`, so a standalone item without an actor exits 2 before anything changes.
  - `base`: every item's `context.base` must be equal. When they differ, exit 2 and name each item's base. The step prints `ok base: <base>`.
  - `checks`: for each item in order, print `item <id>: <branch> in <checkout>`, then `ship.run_steps(context, ship.steps_for(context, "check", False), emit)`. `emit` prints the item's step lines as `_text_emitter` prints them, indented by two spaces. The first failed item fails `checks` with `cause: <id>: <step>: <cause>` and that step's `next:`. An item whose `ship.options_for(context)` has no `merge` fails with `cause: <id>: gin ship check offers no merge option` and `next: /gin:ship <id>` (decision 1). Exit 1.
  - `trial`: first remove every leftover `.planning/worktrees/ship-batch-trial-*` (`git worktree remove --force`, then `git worktree prune`). Then run `git worktree add --detach <main>/.planning/worktrees/ship-batch-trial-<pid> <base>`. For each item in order, merge its branch with `git -c user.name=gin -c user.email=gin@localhost merge --no-edit`, then each of its `ship.track_branches(context)`. The identity is fixed because the trial's commits are discarded. A conflict aborts that merge and fails with `cause: <id>: merging <branch> conflicts in <files>; merged before it: <ids or none>` and `next: make <branch> merge with <earlier branches> on its feature branch, or ship <id> alone; then run the same gin ship batch command again`. Exit 1. The detail of a passing trial names each merged branch and the trial tree hash.
  - `trial checks`: with `context.run_at == "host"` it is `skipped` with `verify.run_at is host`. Otherwise run `hooks.verify(trial, "pre-push", record=False)` inside `ship._stdout_to_stderr()`. Confirmed in plan review: nothing is recorded, because `batch check` writes no event (spec). A non-zero exit fails with `cause: the verify commands exited <code> on the trial tree <tree>; their output is on stderr`. Exit 1.
  - The trial worktree is removed in a `finally` after `trial checks`, on success and on failure, before any merge starts. The main checkout's `clean tree` therefore never sees it.
  - `hooks.verify(..., record: bool = True)`: with `record=False` the passing run is not recorded (`hooks.py:308-313`). The "already passed on this tree" shortcut stays.
  - Decision 5: `Context.batch_trial: str = ""`. In `evidence`, when `batch_trial` is set and `run_at == "push"`, return `ok` with `covered by the batch trial <tree[:12]>` before any other work. `batch merge` sets it with `dataclasses.replace` only when `trial checks` ran. Single `gin ship` never sets it.
  - `batch merge` runs `items`, `base`, `checks`, `trial`, and `trial checks` first. Then, for each item in order, it resolves the item's context again, so `found` is fresh and the main checkout's state is current. It runs `ship.steps_for(context, "merge", False)` with the indented emitter. The item status is `already done` when its `merge` step detail starts with `already done`, else `merged` with `context.found["merge commit"]`. The first failed step makes that item `failed` with the step's `cause` and `next`, and every later item is `not merged`. Exit 1.
  - Report. Text: after the steps, one line per item, `<id>: merged <commit>`, `<id>: already done`, `<id>: failed` followed by indented `cause:` and `next:` lines, or `<id>: not merged`. `batch check` uses `checked`, `failed`, `not checked`, and `already done`. JSON: `{"status": "ok" | "failed" | "error", "subcommand": "batch check" | "batch merge", "steps": [the batch steps], "items": [{"workflow_id", "branch", "checkout", "status", "merge_commit", "steps"}], "done": [the ids merged or already done]}`. An item's `steps` holds its check steps, then its merge steps, each as `ship._step_json`. Exit 2 prints `{"status": "error", "subcommand", "cause", "next", "steps", "items"}`, as `ship.main` does (`ship.py:2477-2486`).
  - Exit codes: 0 every item merged, checked, or already done; 1 at `checks`, `trial`, `trial checks`, or a merge step; 2 for the mode refusal, `items`, `base`, bad arguments, and an unavailable tracker.
  - `cli.md`: the steps of `batch check` and `batch merge`, the report, the exit codes, the second run, and the leftover trial worktree.
- **Interfaces**:
  - `ship.Context.batch_trial: str = ""` (the trial tree hash; "" outside a batch)
  - `hooks.verify(root: Path, hook: str, changed: Collection[str] | None = None, *, record: bool = True) -> int`
  - `ship_batch.TRIAL_PREFIX = "ship-batch-trial-"`
  - `ship_batch.Item` (dataclass: `workflow_id: str`, `branch: str`, `checkout: Path | None`, `status: str`, `merge_commit: str`, `steps: list[ship.StepResult]`, `context: ship.Context | None`)
- **Tests**:
  - `test_ship_batch.py`, new class `TestBatch(ShipMergeCase)`. A helper adds a second epic workflow `wf2` with branch `feat/signup` in a linked worktree. The fixture's `wf` moves to a linked worktree, and the main checkout is on `main`.
    - `test_merges_two_epics_in_order`: exit 0. `git log --first-parent main` shows the merge of `feat/login` and then of `feat/signup`. Both epics are closed. The text ends with `wf: merged <commit>` and `wf2: merged <commit>`.
    - `test_evidence_is_covered_by_the_trial`: with `verify.run_at: push` and a counting test command, the command runs once. Each item's `evidence` detail starts with `covered by the batch trial`.
    - `test_standalone_item_records_shipped_with_the_actor`: `solo` and `wf` with `--actor lead@corp.com` give one `delivery.shipped` event with that actor and the merge commit.
    - `test_conflict_between_branches_stops_at_trial`: two branches edit the same line. Exit 1 at `trial`, naming `wf2`, `feat/signup`, `wf` as merged before it, and the file. `main` keeps its commit.
    - `test_failure_only_on_the_union_stops_at_trial_checks`: a test that fails only when both files exist. Exit 1 at `trial checks`, and `main` keeps its commit.
    - `test_failed_item_check_stops_at_checks`: `wf2` with an open track. Exit 1 at `checks` with `wf2`'s cause and next, and nothing merged.
    - `test_two_bases_exit_2`: `wf2`'s plan names `Base: develop`. Exit 2, and both bases are named.
    - `test_missing_checkout_exits_2`: `feat/signup` is checked out nowhere. Exit 2 with `git worktree add`.
    - `test_main_checkout_item_must_be_first`: exit 2 when the second item is checked out in the main checkout; exit 0 when it is the first.
    - `test_fewer_than_two_and_repeated_ids_exit_2`.
    - `test_no_trial_worktree_is_left`: after success, after a trial conflict, and after a failing trial check, no `ship-batch-trial-*` is in `git worktree list` or on disk. A leftover one from a killed run is removed by the next run.
    - `test_run_at_host_skips_trial_checks_and_still_stops_on_conflict`.
    - `test_second_of_three_fails_then_second_run`: the second merge fails (patch `ship.merge` for `wf2` once). The report reads `merged`, `failed` with cause and next, and `not merged`, with exit 1. A second run with the same ids reads `already done`, `merged`, `merged`, with exit 0.
    - `test_standalone_without_an_actor_exits_2_before_anything_changes`.
    - `test_batch_check_writes_nothing`: the event log, `main`, the branch tips, and `bd`/markdown task files are the same before and after `batch check`.
    - `test_json_report`: the keys of the report, the item statuses, and `done`.
  - `test_ship_modes.py`: `test_batch_check_and_merge_exit_2_in_team_mode` and `test_batch_check_and_merge_exit_2_in_a_workspace`, each with `next: /gin:ship <id> for each workflow`.
  - `test_hooks.py`: `test_pre_push_with_record_false_records_nothing`, a passing run with `record=False` that leaves no `verification` event.

### Track 4: The ship skill and the scheduled run summary
- **Dependencies**: Track 3 (the skill names the commands and report lines that Track 3 prints)
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/ship/SKILL.md:10-35` (several ids, `batch list` without ids, one approval, `batch merge`)
  - Modify `plugins/gin-workflow/src/skills/execute/scheduled.md:14` (step 8 `Ship them:` line)
  - Modify `docs/reference/skills.md:257-264` (a `ship` example with two ids)
  - Modify `docs/reference/skills.vi.md:257-264` (the same example)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** instruction text whose content the spec fixes; it must pass the docs style check and the token budget of the ship stage.
- **Acceptance criteria**: `python3 -m pytest -n auto tests/workflow_core/test_token_budget.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py` passes; `gin docs check` passes; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - Decision 3. Step 1 of `SKILL.md`: with several ids, run `gin ship batch check --workflow-id <id> ...` once, instead of `gin ship check`. Without ids and without a workflow in the brief, run `gin ship batch list`. With one row, ship it as today. With two or more, list them and ask which to ship.
  - With several ids, steps 2 and 3 run for each item on its own feature branch, before the approval.
  - Step 4 with several ids: one approval names every item with its feature branch and base, and the option `merge`, in merge order. There is no other option (decision 1).
  - Step 5 with several ids: run `gin ship batch merge` with the same ids, `--base`, and `--actor`, using the long timeout.
  - Step 6 with several ids: on exit 1, report each item's report line as printed, and do not retry. Exit 2 is handled as today.
  - Step 8 handoff lists each item's merge commit.
  - `scheduled.md` step 8 adds, when two or more finished items are epics or standalone beads, a last line `Ship them: /gin:ship <id-1> <id-2> ...`.
  - `skills.md` and `skills.vi.md` get a second `ship` example: `/gin:ship <id-1> <id-2>`, with no prose.
  - Keep each change inside the existing numbered steps; add no new section.
- **Interfaces**: none (instruction text)
- **Tests**: `test_token_budget.py` (the ship chain stays within its budget), `test_docs_check.py` (style rules), `test_docs_coverage.py`.

## Integration
- **Branch**: feat/ship-several-finished-workflows-with
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes.
- [ ] `gin docs check` passes.
- [ ] Manual: in a scratch repository with two finished epics in their own worktrees, `gin ship batch list` lists both; `gin ship batch check --workflow-id a --workflow-id b` exits 0 and leaves `git worktree list` and the event log as they were; `gin ship batch merge` with the same ids merges both in order.
- [ ] Manual: `gin ship check --workflow-id <standalone bead>` run in another epic's worktree exits 1 at `branch` and names the bead's worktree.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
- Changelog, confirmed in plan review: no track edits `docs/changelog.md`; it is written at release. `docs/contributing.md:136` has the section of a release written at release time from closed epics, although the spec's Testing section names the file. The close reason of this epic must name `gin ship batch list`, `check`, and `merge`, `/gin:ship` with several ids, and the refusal of a standalone bead's foreign checkout.
- Batch tests go in a new file, `tests/workflow_core/test_ship_batch.py`, which reuses `ShipMergeCase` from `test_ship_cli.py`. The spec names `test_ship_cli.py`, but that file already has 2532 lines.
- TQ-1 of the spec is decided as option 1 (spec, `## Open Technical Questions`). Track 1 implements it; the two existing tests named in Track 1 change because of it.
- Risk: the trial starts at the local tip of the base. When the base has an upstream ahead, the first item's `base` step fast-forwards it (`ship.py:1311-1323`), so the merges land on a newer base than the trial tested.
