# Execute review base: review every commit of a resumed track

Workflow: execute-review-base
Kind: technical
Points: 2 (2 components, prepare and run-tracks; review base event, cycle count after a self check)
Status: confirmed by the user 2026-12-07.

## Goal and scope

Fixes bug bead `gin-workflow-uwdl`, found in the review of `gin-workflow-execute-workflow.5`.

F2: `run-tracks.js` gives the reviewer `git diff <base>..HEAD`, with `base` the HEAD the developer of this run saw before its first edit. When a run stops after commit X and a later run resumes the track and commits Y, the reviewer sees only Y, and `gin execute close` closes the bead with X never reviewed.

F1: when the developer records a self check and the track still goes to the reviewer (a `docs_only` track that changed a file outside its boundary), `run-tracks.js:123` counts cycles from `review.cycle` of `prepare`, while `gin reviewer record` counts from 1 again, because the approved self check resets `cycles_used`.

In scope: `gin execute prepare`, `run-tracks.js`, their tests, and the `gin execute` section of `docs/reference/cli.md`.

Out of scope: `gin execute close` (its `_refusal` already checks that every listed commit is in the approved review head); reviews in the session (`/gin:execute` without the workflow).

## Approach

1. `prepare` records the start of a track. In its read-only loop it reads `git rev-parse HEAD` in the track's worktree. A HEAD that cannot be read exits 1 before anything is written. After the routes are dispatched, for each selected track without an earlier `execute.started` event of the workflow and track, it appends one: payload `{task_id, base}`, idempotency key `<id>:execute.started`.
2. `prepare` adds `base` to each track's `review` object: the `base` of the track's earliest `execute.started` event that existed before this run, else `null`. The first run thus keeps today's behaviour, and a resumed run reviews from the commit the track started at.
3. `run-tracks.js` diffs from `track.review.base || first.result.base`. The reviewer runs `gin rules` on the files of that diff (`git diff --name-only <base>..HEAD`), not only on the files this run's developer reported.
4. `run-tracks.js` starts the cycle count at 1 when the first developer result has `self_check: recorded` and the track still goes to the reviewer; otherwise at `review.cycle`, as today.
5. `docs/reference/cli.md` names `base` in the `review` key of a `tracks` item and the `execute.started` event.

## Risks and rollback

- On a branch shared by several tracks (no worktree of their own, or a team lane), a resumed track's diff also holds the commits of other tracks made after its start. The reviewer reads more than needed but misses no commit of the track.
- A track already `in_progress` before this change has no `execute.started` event; its next run records one and reviews as today. Only runs after that are covered.
- Rollback: revert the commits. The extra `execute.started` events stay in the log and nothing else reads them.

## Testing

- `tests/workflow_core/test_execute_prepare.py`: the first prepare of a track appends one `execute.started` event with the worktree HEAD and gives `review.base: null`; a second prepare appends none and gives the first base.
- `tests/workflow_core/test_workflow_script.py`: with `review.base` set, the reviewer prompt diffs from it and runs `gin rules` on that diff; with `null`, it diffs from the developer's `base`. A recorded self check that still goes to the reviewer labels the first review `review 1` and reports `cycles: 1`, even with `review.cycle: 2`.

## Open Technical Questions
