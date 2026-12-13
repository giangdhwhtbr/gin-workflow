# Plan: Execute review base

Spec: `.planning/specs/2026-12-07-execute-review-base-design.md`
Workflow: execute-review-base

## Objective

A track that a later `run-tracks` run resumes is reviewed from the commit it started at, so no commit of an earlier, stopped run reaches `gin execute close` unreviewed (bug `gin-workflow-uwdl`, F2). A track whose developer recorded a self check and that still goes to the reviewer counts its review cycles from 1, as `gin reviewer record` does (F1).

Architecture: `gin execute prepare` (`workflow_core/execute.py`) records the HEAD of each track's worktree in an `execute.started` event the first time it selects the track, and gives the recorded HEAD to later runs as `review.base`. The workflow script `plugins/gin-workflow/src/workflows/run-tracks.js` diffs from `review.base` when it is set, else from the developer's `base`, and resets its cycle count after a recorded self check.

Tech stack: Python 3 standard library, pytest, JavaScript (Claude Code workflow script, tested through node).

## Global Constraints

From the spec; they bind every track.

- The first run of a track keeps today's behaviour: `review.base` is `null` and the reviewer diffs from the developer's `base`.
- `gin execute close` does not change; its `_refusal` already checks that every listed commit is in the approved review head.
- Reviews in the session (`/gin:execute` without the workflow) are out of scope.
- A track already `in_progress` before this change gets its `execute.started` event on its next run; only runs after that are covered.
- Line ranges are against master `2eafe6b5`.
- Text written into docs follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. The developer works test first: it writes each named test, sees it fail, writes the change, and sees it pass, then commits. No track runs on the weakest model, so none carries `Steps`.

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

- Problem statement: `run-tracks.js:121` takes the review base from this run's first developer result, so the commits of an earlier run of the same track are outside the reviewed diff. `run-tracks.js:123` starts the cycle count at `review.cycle` even after the developer recorded an approved self check, which resets the count of `gin reviewer record` to 1.
- Success criteria: a second `prepare` of a track gives the HEAD seen by its first `prepare` as `review.base`; the reviewer prompt diffs from that base and runs `gin rules` on that diff's files; a review after a recorded self check is labelled and counted as cycle 1.
- Constraints: see Global Constraints.
- Non-goals: changing `gin execute close`, the in-session loop, or the reviewer CLI.

## Approach Options

### Option 1: base recorded by prepare in an event
- Summary: `prepare` appends `execute.started` with the worktree HEAD on a track's first selection and returns the recorded base later.
- Pros: works for track worktrees, a shared feature checkout, and team lanes; a stopped run that never reached `close` is still covered.
- Cons: on a branch shared by several tracks, a resumed diff also holds other tracks' commits.

### Option 2: merge-base of the track branch with the feature branch
- Summary: compute the base from git at `prepare`.
- Pros: no new event.
- Cons: no answer for tracks without their own worktree or for team lanes, where several tracks share one branch.

### Recommended Approach
- Selected option: Option 1.
- Rationale: it is the only option that covers every place a track runs; reviewing extra commits is safe, missing one is the bug.

## Scope

- In scope: `gin execute prepare`, `run-tracks.js`, their tests, the `gin execute` section of `docs/reference/cli.md`.
- Out of scope: `gin execute close`, the in-session execute loop, `gin reviewer`.

## Execution Strategy

```yaml
execution_strategy:
  mode: worker
  workers:
    mode: parallel
  rationale: The two tracks change disjoint files and meet only at the documented `review.base` key, which Track 2 tests with its own fixture.
```

## Tasks

### Track 1: Prepare records the start of each track
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:43-48` (new constant `STARTED`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:89-97` (new helper `_started_base` after `_cycles_used`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:373-410` (read HEAD in the read-only loop, add `review.base`, append the events)
  - Test `tests/workflow_core/test_execute_prepare.py`
  - Modify `docs/reference/cli.md:590-660` (the `gin execute` section)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to one function with a clear spec; the ordering of read-only steps before writes needs care.
- **Acceptance criteria**: the named tests pass; `test_execute_prepare.py` passes as a whole; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - The event type is `execute.started`, payload `{"task_id": <bead>, "base": <full sha>}`, idempotency key `<bead>:execute.started`, written with the workflow id of the run, to the event log of the main checkout (as `_hold` does).
  - The HEAD is read with `orchestrate._git(path, "rev-parse", "HEAD")` in the read-only loop (`for bead, track, answers, cycle in selected`), on the path the track works in (track worktree, feature checkout, or lane worktree). A non-zero exit raises `PrepareError(f"cannot read HEAD of {path} for {bead}: <git stderr>", 1)` before any event is written or any track claimed.
  - `review.base` is the `base` of the earliest `execute.started` event of the same workflow and track that existed before this call, else `null`. It is the last key of `review`, after `cycle`.
  - The events are appended after the route loop and before the claim loop, only for tracks whose `review.base` is `null`. A write error raises `PrepareError(f"cannot write the event log: {error}", 1)`.
  - Docs: the `review` row of the `tracks` table names `base`; one sentence after the route paragraph says `prepare` appends `execute.started` on a track's first selection; the exit-code paragraph adds that a track's worktree HEAD cannot be read.
- **Interfaces**:
  - `STARTED = "execute.started"`
  - `def _started_base(events: Sequence[WorkflowEvent], workflow_id: str, task_id: str) -> str | None`
  - each `tracks[*].review` gains `"base": str | None`
- **Tests**:
  - `test_first_prepare_records_the_start_of_each_track`: one `execute.started` event per selected track, with `base` equal to `git rev-parse HEAD` of the checkout, and `review.base` is `None` for every track.
  - `test_later_prepare_reviews_from_the_first_base`: after a first `prepare`, an empty commit on `feat/demo`, and a second `prepare`, `review.base` is the first HEAD and each track still has exactly one `execute.started` event.
  - `test_started_event_of_another_workflow_is_ignored`: an `execute.started` event for the same bead under another workflow id leaves `review.base` `None`.
  - `test_unreadable_head_exits_1_and_writes_nothing`: with `orchestrate._git` patched to fail `rev-parse HEAD`, exit 1, no `execute.started` or `route.dispatched` event, and no track claimed.
  - `test_json_keys_and_types` (update): `review` keys end with `"cycle", "base"`.

### Track 2: run-tracks reviews from the track's base and counts cycles after a self check
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/workflows/run-tracks.js:78-91` (`reviewerPrompt`)
  - Modify `plugins/gin-workflow/src/workflows/run-tracks.js:101-131` (`runTrack`: base, cycle, `changed`)
  - Test `tests/workflow_core/test_workflow_script.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** a few lines in one script with exact behaviour given; existing node harness covers it.
- **Acceptance criteria**: the named tests pass; `test_workflow_script.py` passes as a whole; the review approves.
- **Estimated complexity**: low
- **Decisions**:
  - The review base is `track.review.base || first.result.base`; a run file without the key behaves as today.
  - The reviewer prompt's rules line becomes ``Run `gin rules --files $(git diff --name-only <base>..HEAD)` and follow its output.`` with the same base as the diff line. `reviewerPrompt` loses its `changed` parameter, and `runTrack` loses the `changed` array that only fed it.
  - The cycle count starts at 1 when `first.result.self_check === 'recorded'` and the track goes on to the reviewer; otherwise at `review.cycle`.
  - The script stays free of new keys in the summary; `execute_schemas.py` does not change.
- **Interfaces**:
  - `reviewerPrompt(track, base, tests)` (was `reviewerPrompt(track, base, changed, tests)`)
  - reads `track.review.base` (`string | null | undefined`)
- **Tests**:
  - `test_resumed_track_reviews_from_the_recorded_base`: with `review.base` `bbb0000` and developer `base` `aaa0000`, the review prompt holds `git diff bbb0000..HEAD` and `gin rules --files $(git diff --name-only bbb0000..HEAD)`, and not `aaa0000..HEAD`.
  - `test_independent_track_is_approved_after_one_review` (update): the rules assertion becomes `gin rules --files $(git diff --name-only aaa0000..HEAD)`.
  - `test_review_after_a_recorded_self_check_starts_at_cycle_1`: a `docs_only` self-check track with `review.cycle` 2 whose developer recorded the self check but changed `b.py` outside its files is reviewed under the label `t.1 review 1` and ends with `review.cycles` 1.
  - The `track()` helper gains `base=None`, written into `review`.

## Integration
- **Branch**: feat/execute-review-base
- **Merge strategy**: parallel-then-merge

## Validation
- [ ] `python3 -m pytest -n auto tests/workflow_core/test_execute_prepare.py tests/workflow_core/test_workflow_script.py tests/workflow_core/test_execute_close.py` passes
- [ ] The full suite passes at pre-push
- [ ] `gin execute prepare --json` on a resumed track shows `review.base` set

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply exclusively to the Parent Bead. Individual track beads must close upon passing tests and code review to unblock downstream dependent tracks.
