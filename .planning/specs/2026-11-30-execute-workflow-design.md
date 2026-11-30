# Execute as a Claude Code workflow

Epic: gin-workflow-execute-workflow
Kind: capability
Points: 13 (one workflow script, two CLI commands, the execute skill, one result contract, the build step, and lane runs in team mode, on a harness surface gin has not used)
Status: draft for user review.

## Goal and scope

All unattended tracks of an epic run from one command, and the main session reads one summary instead of every hand-off.

Today the main session drives each track by hand: it dispatches the developer, reads the result, requests the review, passes findings back, and closes the bead, each step at the full context of the session. Claude Code workflows run such a fan-out outside the main context: a script starts agents with a model, an effort, and a schema-checked result. A plugin ships workflows in its `workflows/` directory.

In scope:

- A workflow in the plugin that runs one pipeline per ready track.
- `gin execute prepare` and `gin execute close`, the two calls around a run.
- `/gin:execute` without arguments starts the workflow on Claude Code.
- One result contract for the developer and one for the reviewer.
- The build copies `workflows/` into the Claude Code bundle.

Out of scope:

- Review policy: which tracks are self-checked and what blocks (`gin-workflow-review-by-risk`). This epic uses the `mode` and the `review.completed` event of that epic and is built after it.
- Starting execution from plan approval (`gin-workflow-one-entry`).
- Workflows on other harnesses. Codex, OpenCode, Copilot, and Antigravity keep the in-session loop.
- Removing `gin goal`. It stays, and the measured result of this epic decides later.

Confirmed summary of the epic's comments: `gin-workflow-cli-orchestrate` shipped on 2026-11-30. Its outcome gives this epic its input without new design: `gin orchestrate` writes the route manifest, creates the track worktrees, labels tracks with a `Human gate:` as `human-gate`, and returns the tracks and worktree paths as JSON.

Comments considered: 1, latest 2026-11-30T00:06:26Z

## Requirements

- `/gin:execute` with no argument, on Claude Code with workflows available, runs the workflow. `/gin:execute <id>` runs the in-session loop for that track, as today. When workflows are disabled (`disableWorkflows`) or the harness is not Claude Code, `/gin:execute` with no argument uses the in-session loop.
- `gin execute prepare --workflow-id <id> --json` selects the tracks that are ready now, leaves out tracks labelled `human-gate` and tracks that depend on them, claims the selected tracks, and returns for each: the track id, its text from the plan, the developer route (model and effort), the review mode and reviewer route, the worktree path, the validation commands, and `max_cycles`. It also returns whether the tracks may run in parallel (`workers.mode: parallel` in the plan).
- The workflow `run-tracks` takes that JSON as its arguments. Per track it runs: `gin:developer` at the track's route; then, for an `independent` track, `gin:code-reviewer` at the reviewer route; then a fix loop of developer and reviewer, bounded by `max_cycles`. Every agent returns a result checked against a JSON schema. Tracks run in parallel when the plan allows it, otherwise one after another.
- An agent works in the worktree path it is given. The workflow does not use Claude Code's own worktree isolation, because that branches from the default branch and not from `feat/<topic>`.
- A track ends in one of: `approved`, `needs_clarification` (with the question), `changes_requested` (the cycle cap was reached), `failed`, or `blocked`. A track that is not `approved` never stops the other tracks.
- The workflow returns one summary: per track, the end state, the commits, the tests run, the review verdicts and cycle count, and the question or the blocker.
- `gin execute close --workflow-id <id> --results <file>` reads that summary. For an `approved` track it checks that the commits exist on the track's branch and that a `review.completed` event with two `approved` verdicts exists, then closes the bead with that evidence. For `needs_clarification` it adds the comment `[gin question] <track>: <question>` on the epic and leaves the bead `in_progress`. For the other states it leaves the bead `in_progress` and prints the cause.
- One run covers the tracks that are ready when it starts. After `close`, the skill runs `prepare` again and starts the next run when more tracks are ready; it stops when none is ready, or when only tracks that need the user are left. The main session reads one summary per run.
- The developer's statuses are `done`, `needs_clarification`, `failed`, and `blocked` in both `delegation-policy.md` and `result-contract.md`, and the contract gains a `question` field.
- In team mode `prepare` selects the tracks of the lane the member claimed (`gin team ready`, `gin team claim`), and the skill pushes the lane branch after `close`. Nothing opens a pull request.

## User Stories

### US-1: Run all unattended tracks with one command
As a maintainer, I want `/gin:execute` to run every ready track without a human gate, so that I do not type the command once per track.

Acceptance criteria:
- With three ready tracks and no human gate, one `/gin:execute` closes all three when their reviews are approved.
- A track labelled `human-gate`, and a track that depends on it, is not started and is named in the summary as left for `/gin:execute <id>`.
- When closing a track makes another track ready, the same `/gin:execute` runs it in a following run.

### US-2: One summary in the main session
As a maintainer, I want the main session to read one summary per run, so that its context does not hold every developer and reviewer hand-off.

Acceptance criteria:
- After a run, the main session receives one result that lists each track with its end state, commits, tests, verdicts, and cycle count.
- A developer or reviewer result that does not match its schema is retried inside the workflow and does not reach the main session as free text.
- The ship note of this epic records the main-session tokens per track before and after.

### US-3: Tracks close with their evidence in one call
As a maintainer, I want one command to close the approved tracks with their evidence, so that closing is not a model turn per track.

Acceptance criteria:
- `gin execute close` closes each `approved` track with a reason that names the commits, the tests, both verdicts, the cycle count, and the reviewer or `self_check`.
- It refuses to close a track whose commits are missing from its branch or whose approved review event is missing, names the track and the cause, and still closes the other tracks.
- It exits 0 when every track of the summary was handled as its state requires, and 1 when it refused at least one.

### US-4: A question stops only its track
As a maintainer, I want a track that needs an answer to stop cleanly, so that the run does not hang and the other tracks finish.

Acceptance criteria:
- A developer result `needs_clarification` ends that track's pipeline; the other tracks continue.
- `gin execute close` writes `[gin question] <track>: <question>` on the epic and leaves the bead `in_progress`.
- After the user's `[gin answer] <track>:` comment, the next `/gin:execute` picks the track up again with the answer in its context.

### US-5: A lane run in team mode
As a team member, I want `/gin:execute` to run the tracks of the lane I claimed, so that my lane runs unattended under the same gates.

Acceptance criteria:
- `gin execute prepare` returns only the tracks of the member's claimed lane and uses the lane worktree.
- Every track of the lane gets an agent review; none is self-checked.
- After `close`, the lane branch is pushed to `origin` and no pull request is opened.
- A member with no claimed lane gets a message that names `gin team claim`, and nothing runs.

### US-6: The in-session loop stays
As a user of another harness, or of a Claude Code setup with workflows disabled, I want `/gin:execute` to work as before, so that nothing depends on a feature I do not have.

Acceptance criteria:
- On Codex, OpenCode, Copilot, and Antigravity the execute skill behaves as it does today.
- On Claude Code with workflows disabled, `/gin:execute` with no argument runs the in-session loop and says why.
- The bundles for the other harnesses contain no `workflows/` directory.

## Errors and compatibility

- A workflow takes no user input during a run. Gates stay between runs: a human gate, a question, and a review past its cycle cap all end a track and wait for the user.
- A run resumes only in its session. After a stopped run, a new `/gin:execute` starts from `prepare`: closed beads are skipped, and a claimed track that is still open is selected again.
- Claude Code asks the user to allow a workflow run. The skill tells the user that this prompt is expected.
- `gin execute prepare` with nothing ready prints why (all closed, only human gates left, open dependencies) and exits 0 with an empty list.
- `gin execute close` is idempotent: a bead that is already closed is reported and skipped.
- The JSON of `gin state` and of `gin orchestrate` does not change.
- With the review ledger on, tracks are not run by the workflow in this epic; `/gin:execute` uses the in-session loop and says so.

## Testing

<!-- Each acceptance criterion names an observable outcome a tester can check. -->

- `gin execute prepare`: selection with and without human gates and their dependents, the routes and review modes returned, parallel and sequential plans, nothing ready, team mode with and without a claimed lane.
- `gin execute close`: each end state, the two refusals, a mixed summary, a second call on the same summary.
- The result schemas: valid and invalid developer and reviewer results.
- The workflow script: a static test that it parses, that its `meta` is a literal, and that it uses no call a workflow forbids (`Date.now`, `Math.random`, imports).
- Packaging: `workflows/` is in the Claude Code bundle and in no other bundle.
- Skill text: the three paths of the execute skill (workflow, one track in session, fallback); the budget tests stay green.
- One real run on Claude Code on an epic of this repository with at least three tracks, one of them with a human gate, recorded in the ship note with the token numbers of US-2.
- The team test suite stays green; the lane run is checked on the team's project before the release.

## Open Technical Questions
