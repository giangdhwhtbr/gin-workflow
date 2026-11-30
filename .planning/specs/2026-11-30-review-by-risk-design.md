# Review sized to risk

Epic: gin-workflow-review-by-risk
Kind: capability
Points: 8 (reviewer brief, review and review-response skills, the reviewer command with a new event and a new subcommand, one ship check step)
Status: draft for user review.

## Goal and scope

Review effort follows the risk of a track, and a second review cycle happens only for a real defect.

Today any unresolved finding makes a review return `changes requested`, every track gets an independent review whatever its size, and the cycle cap (`max_cycles`) is prose that a compaction can lose. In the measured period there were 111 review runs for 105 developer runs.

In scope:

- The reviewer brief names what blocks. Everything else is a note.
- One review returns a spec verdict and a code verdict.
- Outside team mode, a docs-only track and a track routed to the weakest model at `low` effort get a self check, and the branch gets one review at ship.
- A `review.completed` event, written by `gin reviewer record`. `gin reviewer` counts cycles from it.
- A branch review step in `gin ship check`.

Out of scope:

- The review ledger. A project with `project.review_ledger` on keeps its current flow.
- Team approval policies and who may waive a review.
- `project.review: self_check`, the project-wide switch. It keeps its meaning.

## Requirements

- A finding blocks when it shows wrong behaviour, an acceptance criterion or requirement that is not met, a security defect, or a loss of data. Style, naming, and optional hardening are notes.
- The reviewer's report starts with two lines, `spec: approved|changes requested` and `code: approved|changes requested`. A track is approved when both are `approved`. Notes never cause a new cycle.
- `gin reviewer` takes an optional `--task-id` and returns a `mode`:
  - `self_check` when the diff is docs-only (`reviewer.is_docs`), or when the implementer's route is the first model of the catalog at `low` effort;
  - `independent` otherwise, and always in team mode or with the review ledger on.
- With `mode: self_check` the implementer does the self check the review skill already describes, and no reviewer agent runs for the track.
- `gin reviewer record --task-id <id> --mode <mode> --spec <verdict> --code <verdict> --actor <id>` appends a `review.completed` event with the cycle number. `--branch` in place of `--task-id` records a branch review, with the head commit.
- With `--task-id`, `gin reviewer` returns `cycle` (the number of the next cycle) and exits 2 with a message when the track has used `max_cycles`. The message tells the stage to ask the user.
- `gin ship check` has a step `branch review`. It is required when at least one closed track of the epic was self-checked. It passes when a `review.completed` event for the branch has both verdicts `approved` at the current head.
- The branch review is done by `gin:code-reviewer` on the diff of the feature branch against the base branch, with the same brief and the same two verdicts.
- The rule that raises the reviewer to the middle model for a weakest-model track with non-docs files stays for tracks that still get an independent review.

## User Stories

### US-1: Only real defects block
As a maintainer, I want a review to block only on wrong behaviour, unmet requirements, security defects, and data loss, so that a second cycle is spent on a real defect.

Acceptance criteria:
- `agents/code-reviewer.md` lists the four blocking classes and says that everything else is a note.
- A report with notes only starts with `spec: approved` and `code: approved`.
- The review and review-response skills tell the implementer to record notes and not to start another cycle for them.

### US-2: Two verdicts from one review
As a maintainer, I want one review to say separately whether the track meets its spec and whether its code is sound, so that I see which of the two failed.

Acceptance criteria:
- The report starts with a `spec:` line and a `code:` line, each `approved` or `changes requested`.
- A track is treated as approved only when both lines say `approved`.
- The close reason of a track names both verdicts, the cycle count, and the reviewer or `self_check`.

### US-3: Self check for low-risk tracks
As a solo maintainer, I want docs-only tracks and tracks on the weakest model at `low` effort to be self-checked, so that an agent review is not spent on them.

Acceptance criteria:
- `gin reviewer` returns `mode: self_check` for a docs-only diff, and for a route on the first catalog model at `low` effort.
- It returns `mode: independent` for every other route, for every track in team mode, and for every track of a project with the review ledger on.
- The execute skill runs no reviewer agent for a `self_check` track and records the self check with `gin reviewer record`.

### US-4: One branch review at ship
As a maintainer, I want the branch reviewed once at ship when some tracks were only self-checked, so that a defect in them does not reach the base branch unseen.

Acceptance criteria:
- `gin ship check` reports `branch review` as failed when a closed track of the epic was self-checked and no approved branch review exists at the current head.
- After `gin:code-reviewer` reviews the branch diff and `gin reviewer record --branch` records two `approved` verdicts, the step passes.
- When no track was self-checked, the step passes without a branch review.
- A new commit on the branch after the branch review makes the step fail again.

### US-5: A cycle cap that survives a fresh context
As a maintainer, I want review cycles counted from recorded events, so that the cap holds after `/clear` or a compaction.

Acceptance criteria:
- Each recorded review adds one `review.completed` event with its cycle number.
- `gin reviewer --task-id <id>` returns the number of the next cycle.
- When the track has used `max_cycles`, `gin reviewer --task-id <id>` exits 2 and names the track and the cap.
- The state card of `gin prime` shows the cycles used from the same events.

## Errors and compatibility

- Without `--task-id`, `gin reviewer` behaves as today and returns `mode` from the route and diff alone, with no cycle check.
- `gin reviewer record` with an unknown task id, a verdict other than the two values, or without `--task-id` and `--branch` exits 2 and writes nothing.
- A workflow with no `review.completed` event (work started before this change) has cycle 1 next and needs no branch review unless a self check is recorded.
- Team mode: an agent still reviews each track and a person still reviews the pull request of the lane. `gin reviewer` never returns `self_check` there, and the `branch review` step always passes.
- The JSON of `gin reviewer` gains `mode` and `cycle`; no key is renamed or removed. The JSON of `gin ship check` gains one step.
- The other harness builds get the same skill and agent text.

## Testing

<!-- Each acceptance criterion names an observable outcome a tester can check. -->

- `review_route`: the mode for docs-only, weakest model at `low`, weakest model at `medium`, middle model, team mode, and ledger on.
- `gin reviewer record`: the event written, the cycle number across three reviews, the refusals.
- `gin reviewer --task-id`: the cycle returned, and exit 2 at the cap.
- `gin ship check`: the `branch review` step in the four cases of US-4, and in team mode.
- `gin prime`: cycles used come from the events.
- Skill and agent text: the blocking classes, the two verdict lines, the self check path; the budget tests stay green.
- Measure: review runs per developer run, and reopened beads, before and after. Both go into the ship note.

## Open Technical Questions
