# Plan: Branch review after the feature branch is merged

Epic: gin-workflow-o9ts
Spec: `.planning/specs/2026-12-25-branch-review-after-merge-design.md`

## Goal

The commands that the `next:` line of the `branch review` step prints, run as printed from any branch, end in a passing step when the review approves, also after the feature branch is merged into the base.

## Architecture

A new module, `workflow_core/feature_branch.py`, holds the lookup of a workflow's feature branch, moved out of `ship.py`. `ship.py` calls it from `_feature`; `reviewer.py` calls it for `gin reviewer --branch` and `gin reviewer record --branch`. It must be its own module because `ship.py` imports `reviewer.py`. `ship.branch_review` also works out where the review range starts from how the base holds the feature tip.

## Tech Stack

Python 3 standard library, git, unittest run through `python3 -m pytest -n auto`; Markdown docs.

## Global Constraints

- The step stays `failed` after the merge until an approved branch review exists; only `next:` changes. Status, `cause:`, and the match by commit do not change.
- An explicit `--worktree` of `record` still records the HEAD of that worktree.
- `--task-id` reviews and team mode behave as today.
- `gin ship merge`, `gin ship close`, and the `feature branch <name> does not exist` failure do not change.
- The model rule of `gin reviewer` does not change.
- No change to event or configuration formats.

## Objective

After a merge commit of `feat/<topic>` and a commit on `chore/<x>`, `gin ship check` prints a route and a record command that work unedited, except for the verdicts and the actor id, and the next `gin ship check` prints `ok branch review: approved at <feature tip>`.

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
- Problem statement: D1, D2, and D3 of the spec (GitHub #69).
- Success criteria: the five points of the spec's Approach hold, proven by the tests of Track 1.
- Constraints: see Global Constraints.
- Non-goals: a deleted feature branch, and the ranges of earlier merges when a feature reached the base through several pull requests.

## Approach Options
### Option 1: A shared module for the lookup
- Summary: move the lookup of `ship.py` to `feature_branch.py`; both commands call it.
- Pros: the recorded head and the compared head come from the same rule, which is the root cause of D1.
- Cons: about 40 lines move between files.

### Option 2: `next:` passes the tip as a new `--head` flag
- Summary: `ship check` prints `--head <tip>` for both commands; no lookup in `reviewer.py`.
- Pros: less code.
- Cons: a plain `gin reviewer record --branch` still records the wrong HEAD, which the user decided against.

### Recommended Approach
- Selected option: Option 1.
- Rationale: the confirmed spec asks for one lookup, and it fixes the command itself, not only the printed line.

## Scope
- In scope: the new module, `reviewer.py`, `ship.py`, their tests, and `docs/reference/cli.md`.
- Out of scope: `docs/changelog.md` (written at release, see Notes), and `skills/ship/SKILL.md`, whose step 2 already says to follow the `next:` line and stays correct.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: The plan has one track; the end-to-end test needs both commands and the ship step together.
```

## Tasks
### Track 1: One feature branch for ship check and gin reviewer
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/feature_branch.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:104-189,192-199,225-279,282-355` (route, git head, record, both parsers)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:31-40,125-143,783-825,1011-1058` (moved lookup, `next:`, merge range)
  - Modify `docs/reference/cli.md:487-508,869` (`gin reviewer`; item 11 of `gin ship check`)
  - Test `tests/workflow_core/test_reviewer.py`
  - Test `tests/workflow_core/test_ship_cli.py:187-301`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to two commands with a confirmed spec; the lookup moves unchanged, and each case is listed below.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_reviewer.py tests/workflow_core/test_ship_cli.py tests/workflow_core/test_ship_modes.py tests/workflow_core/test_skill_routing.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/workflow_core/test_retired_*_sweep.py` passes; no existing assertion of `test_ship_cli.py` or `test_ship_modes.py` changes, except the route text in `test_branch_review_route_follows_the_harness`; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - The bodies of `ship._recorded_branch`, `ship._approved_plan`, and `ship._integration` with `_INTEGRATION` move to `feature_branch.py` without a change of behaviour. `ship.py` keeps `_recorded_branch(context)` as the wrapper that caches in `context.found`. Remove the imports of `ship.py` that the move leaves unused.
  - `ship._feature` keeps its signature and its lane rule, then returns `choose(...)` with `context.topic`, so a child context of a workspace still resolves as today.
  - `resolve` is for `reviewer.py`. It takes the plan from the checkout first, then from the main checkout. The topic branch is the plan's `Branch` when it starts with `feat/`, else the current branch when it does. The base is the plan's `Base`, else `main` or `master`.
  - `resolve` asks the tracker (`tasks.query_result(root, ["list", "--parent", epic, "--all", "--limit", "0"])`) only when there is no recorded and no topic branch, the current branch is the base, and the workflow's latest `orchestration.ready` event names an epic. The epic is a standalone bead when `tracks_of` of the answer is empty. A tracker failure raises `FeatureBranchError("tracker unavailable: <cause>")`; `reviewer.py` turns it into a `ReviewerError`.
  - The tip is `git rev-parse --verify --quiet <branch>^{commit}` in the checkout the command runs in: the checkout of a workspace child as `workspace.current(Path.cwd()).checkout` gives it when `--repository` is absent, else the root. A missing branch exits 2 with `feature branch <branch> does not exist in <checkout>`. On a detached HEAD `workspace.branch` gives `HEAD`, which resolves by itself; add no case for it.
  - `record --branch` finds the workflow id first, as today, and then the tip. An explicit `--worktree` skips the lookup and records that worktree's HEAD. In team mode (`load_team(config) is not None`) it records HEAD of the checkout as today. All refusals come before the event store is opened.
  - `_record_main` no longer passes the current checkout as `worktree`. It passes it as `checkout`, so `record` can tell it from an explicit `--worktree`. For `--task-id` the order stays: `worktree`, `checkout`, the bead's worktree, the root.
  - `gin reviewer --branch` finds the workflow id and the tip through the same helper as `record --branch`, and in team mode uses HEAD. It diffs `<base>...<tip>`. The mode is `independent` without a call to `review_mode`; `review_route` still raises the model. `--branch` with `--task-id` or `--worktree` exits 2 with `--branch cannot be combined with --task-id or --worktree`. `--workflow-id` without `--branch` exits 2 with `--workflow-id applies only to --branch`.
  - The start of the range: the base while the tip is not an ancestor of the base. Otherwise the first parent, as a full commit id, of the oldest commit on `git rev-list --first-parent --ancestry-path --reverse <tip>..<base>`. When there is no such commit, or its first parent is the tip, the merge was a fast-forward and the start is the literal `<commit before the feature>`. `_merged_by_history` uses the same helper for that commit and keeps its result. `_since_start` does not apply to the range.
  - The new `next:` text: `review <start>...<feature> with gin:code-reviewer at the route of "gin reviewer --branch --base <start> --workflow-id <workflow id> --implementer <harness> --model <model>[ --effort low] --json", then gin reviewer record --branch ...`. From `then gin reviewer record --branch` on, it stays as it is.
  - `cli.md`: the usage line of `gin reviewer` gains `[--branch [--workflow-id ID]]`. The text says what `--branch` diffs, that its mode is always `independent`, how the feature branch is found, that `record --branch` records its tip and not the HEAD of the current checkout, that `--worktree` wins, and each new exit 2. Item 11 says which start the range has for an unmerged or squash-merged branch, a merge commit, and a fast-forward.
- **Interfaces**:
  - `feature_branch.FeatureBranchError(Exception)`
  - `feature_branch.recorded_branch(root: Path, events: Sequence[WorkflowEvent], workflow_id: str) -> str`
  - `feature_branch.approved_plan(events: Sequence[WorkflowEvent], roots: Sequence[Path], workflow_id: str) -> Path | None`
  - `feature_branch.integration(plan: Path | None) -> dict[str, str]`
  - `feature_branch.choose(*, recorded: str, topic_branch: str, current: str, base: str, standalone: str) -> str`: `recorded`, else `topic_branch`, else `feat/<standalone>` when `standalone` is set and `current == base`, else `current`; `standalone` is the bead id or `""`.
  - `feature_branch.resolve(root: Path, checkout: Path, workflow_id: str, events: Sequence[WorkflowEvent]) -> str`
  - `reviewer.route(..., head: str | None = None)`: the tip of a branch review; with it, the diff ends there and the mode is `independent`.
  - `reviewer.record(..., checkout: Path | None = None)`
  - `reviewer._branch_target(root: Path, checkout: Path, workflow_id: str | None, *, team: bool) -> tuple[str, str]`: the workflow id and the commit of a branch review.
  - `ship._merging_commit(root: Path, tip: str, base: str) -> str`: `""` after a fast-forward.
  - `ship._review_start(context: Context, tip: str) -> str`
- **Tests**:
  - `test_ship_cli.py`, `TestBranchReview`:
    - `test_next_can_be_followed_after_the_merge`: with `harness: claude`, a self-checked track, a `--no-ff` merge into `main`, and a commit on `chore/x`, `check` fails with a `next:` that names the first parent of the merge. The test takes both commands out of `next:` with `shlex`, fills in the verdicts and the actor, and runs them through `cli_main` with `--repository`. The route prints `mode: independent` and `reason: non-docs files changed` for a feature that changes `src/`. The next `check` prints `ok branch review: approved at <feature tip>`. This is issue #69; run it before the change and see it fail.
    - `test_next_names_the_base_for_an_unmerged_and_a_squash_merged_branch`: both give `--base main` and `main...feat/login`.
    - `test_next_has_a_placeholder_after_a_fast_forward`: with `--ff-only`, once with `main` at the tip and once with a later commit on `main`, the start is `<commit before the feature>`.
    - `test_branch_review_route_follows_the_harness` expects the new route text.
  - `test_reviewer.py`:
    - `test_record_branch_from_another_branch_records_the_feature_tip`: found through the `orchestration.ready` evidence, and through the plan's `Branch` when the evidence names none.
    - `test_record_branch_of_a_standalone_bead_on_the_base`: `feat/<bead>` when the epic has no tracks; the base tip when it has one; exit 2 when the tracker is unavailable.
    - `test_record_branch_explicit_worktree_wins`: `--worktree` on `chore/x` records the head of `chore/x`.
    - `test_record_branch_without_the_feature_branch_writes_nothing`: exit 2, the message above, and no event.
    - `test_record_branch_in_team_mode_records_head`.
    - `test_route_branch_is_independent`: `haiku` at `low`, and a diff of documentation only.
    - `test_route_branch_diffs_the_feature_from_another_branch`: a feature that changes `src/` raises `haiku` to `sonnet` while the checkout is on a branch that changes only documentation.
    - `test_route_branch_refusals`: `--branch` with `--task-id`, `--branch` with `--worktree`, `--workflow-id` without `--branch`, and no workflow found, each exit 2.
    - `test_record_branch_in_a_child_lane_worktree_finds_the_lane_workflow` and the other tests of #61 pass unchanged.

## Integration
- **Branch**: feat/branch-review-after-merge
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes.
- [ ] Manual: in a scratch repository, the steps of issue #69 followed with the printed `next:` end in `ok branch review`.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead. The track bead closes upon passing tests and code review.
- Changelog: the section of the next release is written at release time from closed epics. The close reason of this epic must say that `gin reviewer record --branch` now records the tip of the workflow's feature branch instead of the HEAD of the current checkout, and that `--worktree` keeps the old result.
