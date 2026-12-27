# Batch discuss and plan

Epic: gin-workflow-batch-discuss
Kind: capability
Points: 13 (two CLI commands, one workflow script with its result schema, one skill with an in-session fallback, suggestion without ids, measurement comments, and spec and plan pull requests in team mode; same size as gin-workflow-execute-workflow = 13)
Status: draft for user review.

## Goal and scope

The specs and plans of several epics are drafted in one run, and the user answers their open questions and approves them in a few short sittings. An approved plan is orchestrated at once, so its epic is `unattended` for `gin schedule`.

Today each epic needs its own `/gin:discuss` and `/gin:plan`, one question per message, and the user stays in the session for each. With a backlog of five or six epics that is most of the user's time. `gin schedule` runs only orchestrated epics, so the backlog cannot run unattended until every epic has passed discuss, plan, and orchestrate.

In scope:

- `/gin:batch-discuss [epic...]`: one command that advances every chosen epic by one step per run.
- Without ids, the command suggests the epics to run.
- `gin batch prepare` and `gin batch close`, the two calls around a drafting run.
- The workflow `batch-draft` in the plugin's `workflows/`: one drafting agent per epic and one citation checker.
- Drafting of plans for epics whose spec is confirmed, with their technical questions gathered the same way.
- One approval that names every epic, for specs and for plans; an approved plan is orchestrated in the same run outside team mode.
- Measurement of every run on the epics.
- Team mode: a spec pull request and a plan pull request per epic.

Out of scope:

- An agent that confirms a spec or approves a plan. Both gates stay with the user, recorded with the user as actor.
- A decision backend or a decision log service.
- Any interface beyond Claude Code. Other harnesses use the in-session fallback.
- Running the schedule without an open session (`gin-workflow-schedule-runner`).
- A control group of epics discussed by hand.

Confirmed summary of the epic: the roadmap scope (drafts sorted into three classes of question, a citation checker, one gathered list, `/gin:discuss` resuming from the draft, a measured first run, team mode through the discuss role and spec review) is kept. The user added on 2026-12-27: batch plan in the same epic, orchestration on plan approval, suggestion of epics when no id is given, and per-epic branches (a worktree per epic when solo, pull requests in team mode). The epic has no comments.

## Requirements

### Steps of an epic

- `gin batch prepare` derives the step of each epic from existing state only; it writes no state file. The steps, in order:
  - `no_spec`: no spec with `Epic: <id>` on the epic's branch.
  - `spec_questions`: the epic has a `[gin question] spec:` comment without a newer `[gin answer] spec:` comment.
  - `spec_redraft`: an answer or a correction is newer than the draft spec.
  - `spec_review`: a draft spec exists, every spec question is answered, and no answer is newer than the draft.
  - `plan_draft`: `requirement_confirmed` is recorded and no plan for the epic exists.
  - `plan_questions`, `plan_review`, `plan_redraft`: the same rules with the `plan:` prefix.
  - `orchestrated`: `orchestration_ready` is recorded. The epic leaves the batch.
- A question comment reads `[gin question] spec: <n>. <question> | <option A> | <option B> ...` with the recommended option first; the answer reads `[gin answer] spec: <n>. <answer>`. The same shape with `plan:`. `/gin:progress` lists unanswered ones as it lists track questions.

### Suggestion without ids

- With no id, `prepare` lists every open epic whose dependencies are resolved. A dependency is resolved when its bead is closed or its epic has `requirement_confirmed`.
- Order: epics of the `active` milestone first, then epics labelled `roadmap`, then other epics; within each group by priority, then id.
- An epic already at `orchestrated`, or a container epic as `gin schedule` defines it, is not suggested.
- The skill shows the list and asks which to run; the default answer is all of them.

### Branches and worktrees

- Outside team mode, `prepare` gives each epic a branch `feat/<topic>` and a worktree for it, where `<topic>` is a slug of the epic title. Spec and plan are committed there; no pull request is opened. `gin orchestrate` later creates the track worktrees from that branch, as today.
- In team mode the spec goes on `spec/<topic>` and the plan on `plan/<topic>`, each with its own pull request, as the team skill does today. `prepare` treats the spec as confirmed only when `gin team check` proves the spec pull request's approval, and starts the plan branch from the default branch after that pull request is merged.

### Drafting run

- `prepare --json` returns, per epic that needs drafting (`no_spec`, `spec_redraft`, `plan_draft`, `plan_redraft`): the epic id and text, its comments, the answers so far, the step, the worktree path, the template to use (`gin specs template design-spec.md` or the plan template), `max_questions`, and the drafter and checker routes.
- `prepare` labels each such epic `batch:drafting` before it returns and skips an epic that already holds the label, naming it. `close` removes the label.
- The workflow `batch-draft` takes that JSON. Per epic, a drafting agent explores the code, writes the spec or plan in the epic's worktree, runs `gin specs lint` on a spec, commits, and returns a result checked against a JSON schema: the file path, the commits, the points line, and the questions, each with its class:
  - `evidence`: answered with a citation (`file:line`, a command and its output, or a bead id);
  - `assumed`: a default that is easy to reverse, written in the spec's assumptions;
  - `asked`: for the user, with two or three options and a recommendation.
- A checker agent per epic reads every `evidence` citation. A citation that does not support its answer moves the question to `asked`. The checker returns its verdicts in a schema-checked result.
- A drafting agent never runs `gin record`, `gin orchestrate`, or `gin points`, and never pushes.
- The workflow's schemas equal those in `workflow_core/batch_schemas.py`, as `run-tracks` does with `execute_schemas.py`.

### Closing a run

- `gin batch close --results <file>` checks that each reported commit exists on the epic's branch, writes one `[gin question]` comment per `asked` question, writes the measurement comment, removes `batch:drafting`, and prints:
  - the gathered question list, grouped by epic, when any epic is at a `*_questions` step;
  - the review table otherwise: epic, file path, a summary of up to three lines, the number of assumptions, and the number of checked citations;
  - the epics that failed, with the cause.
- A failed or stopped agent leaves its epic at its step. After two failed runs in a row the epic is reported as needing the user with `/gin:discuss <epic>` or `/gin:plan`.
- An epic with more than `max_questions` asked questions is flagged `too large: split` in the output, and its questions are not gathered.

### Answers and approvals

- The user answers the gathered list in one message (`<epic>-<n>: <option or text>`); a question left out takes the recommended option. The skill writes each answer as a `[gin answer]` comment.
- The user approves from the review table in one message: `ok all`, `ok all except <epic>`, or a correction per epic. For an approved spec the skill runs `gin record requirement-confirmed` with the spec path and the user as actor, then `gin points ... --stage discuss`. For an approved plan it runs `gin record plan-approved` and then `gin orchestrate --plan <path> --workflow-id <epic>`; in team mode it opens the pull request instead and records nothing until `gin team check` proves it.
- A correction is written as a `[gin answer] spec:` or `plan:` comment and sends the epic back to its redraft step.
- The approvals that `/gin:plan` asks together with plan approval (production-impacting parallel work, a change of execution strategy, skipping a worktree) are shown in the table per plan and are approved with it.
- Every run ends with `Next: /clear, then /gin:batch-discuss` while an epic of the batch is not `orchestrated`.

### Measurement

- `close` writes one `[gin batch] <step>: evidence=<n> assumed=<n> asked=<n> citations_rejected=<n>` comment per drafted epic.
- The skill writes `[gin batch] review: corrected=<n> answers_changed=<n>` when the user corrects a draft, or changes an `evidence` or `assumed` question by an answer.
- `gin batch report [--json]` sums these comments over the epics of the batch and per class.

### Relation with the stages

- `/gin:discuss <epic>` on an epic with a batch draft starts from the draft and its answers instead of asking from the start.
- `/gin:plan` on an epic with a batch plan draft starts from that draft.
- Without the `Workflow` tool (another harness, or `disableWorkflows`), the skill drafts each epic in the session, one after another, with the same prepare and close calls.

## User Stories

### US-1: Draft the backlog in one run
As a maintainer, I want to start one command that drafts the specs of every epic that is ready to discuss, so that I do not drive each discuss by hand.

Acceptance criteria:
- `/gin:batch-discuss` without ids lists the open epics with resolved dependencies, active milestone first, then `roadmap` epics, then others.
- An epic that depends on an open epic without `requirement_confirmed` is not listed.
- After the run, each chosen epic has a spec committed on its own `feat/<topic>` branch in its own worktree.
- A second run started while the first runs skips the epics labelled `batch:drafting` and names them.

### US-2: Answer every open question in one sitting
As a maintainer, I want the questions of all drafts in one list with recommendations, so that I answer them in one message.

Acceptance criteria:
- The list groups questions by epic and gives each two or three options with the recommended one first.
- A reply that answers some questions records those as `[gin answer]` comments and the left-out ones with the recommended option.
- A question whose citation the checker rejected appears in the list, not as answered.
- `/gin:progress` lists the unanswered `spec:` and `plan:` questions of each epic.

### US-3: Approve several specs or plans at once
As a maintainer, I want one table of drafts that I approve with one reply, so that a gate does not cost me one session per epic.

Acceptance criteria:
- `ok all except <epic>` records `requirement_confirmed` (or `plan_approved`) for every other epic in the table, with the user as actor and the file as evidence.
- A correction for an epic sends it back to redraft, and the next run shows the new draft.
- No drafting agent records a gate; `gin state --workflow-id <epic>` shows the gate only after the user's approval.

### US-4: Approved plans become schedulable
As a maintainer, I want an approved plan to be orchestrated at once, so that `gin schedule list` shows its epic as `unattended`.

Acceptance criteria:
- Outside team mode, after `ok` on a plan, `orchestration_ready` is recorded for its epic and `gin schedule list` puts the epic in `unattended` when a track is ready.
- In team mode no epic is orchestrated by the batch; the plan pull request is opened instead.

### US-5: Team mode through pull requests
As a team member holding the discuss role, I want each epic's spec and plan to go through their own pull requests, so that the team's review policy decides the gates.

Acceptance criteria:
- Each drafted spec is on `spec/<topic>` with an open pull request; each plan on `plan/<topic>` with its own.
- An epic whose spec pull request is not approved stays at `spec_review`, whatever the user replies in chat.

### US-6: Measure the drafts
As a maintainer, I want every run to count the evidence answers, assumptions, asked questions, and my corrections, so that I can judge whether the drafts can be trusted.

Acceptance criteria:
- Each drafted epic gets a `[gin batch]` comment with the four counts.
- A correction or a changed answer adds a `[gin batch] review:` comment.
- `gin batch report --json` returns the sums per epic and in total.

## Errors and compatibility

- A drafting or checking agent that fails, stops, or returns a result that fails its schema ends that epic for the run; the other epics go on.
- A spec that fails `gin specs lint` after the agent's fix is reported as failed, not shown for approval.
- `close` refuses a result whose commit is not on the epic's branch and reports the epic as failed.
- A dependency whose spec changes after a dependent spec was confirmed is reported by `prepare` as a warning; nothing is reopened.
- The command needs Beads (comments and labels); with the markdown backend it exits 1 with `error: batch discuss needs Beads`.
- `gin state`, `gin schedule`, and `/gin:progress` output keep their keys; new keys may be added.
- `discuss` gains about 300 characters for resuming from a draft. The batch skill is its own stage with its own 12,000-character budget; its in-session fallback lives in a file named in backticks, as `execute/workflow.md`, so the budget does not count it.

## Testing

- `tests/workflow_core/test_batch_prepare.py`: suggestion order and dependency filter; step derivation from specs, plans, comments, and gates; branch and worktree creation, with team branch names; the `batch:drafting` lock; two failed runs reported as needing the user.
- `tests/workflow_core/test_batch_close.py`: question and measurement comments; rejected citations moved to asked; the question list and the review table; refusal of a commit outside the branch; the `too large: split` flag.
- A test that `batch-draft.js` schemas equal `batch_schemas.py`.
- A test that `/gin:progress` data includes unanswered `spec:` and `plan:` questions.
- `gin batch report` sums over fixture comments.
- The first real run on this repository's backlog is the measured shadow run; its `gin batch report` output is the evidence that closes the last track.
- Docs: `docs/reference/cli.md` for `gin batch`, `docs/concepts/lifecycle.md` for the batch path, a README line; `test_docs_coverage` and the retired-name sweeps pass.

## Open Technical Questions
