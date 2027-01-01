# Batch discuss and batch plan

Epic: gin-workflow-batch-discuss
Kind: capability
Points: 13 (two CLI commands with a report, one workflow script with its result schema, two skills sharing one in-session fallback, suggestion without ids, measurement comments, batch plan with orchestration, and spec and plan pull requests in team mode; same size as gin-workflow-execute-workflow = 13)
Status: draft for user review.

## Goal and scope

The specs and plans of several epics are drafted in one run, and the user answers their open questions and approves them in a few short sittings. An approved plan is orchestrated at once, so its epic is `unattended` for `gin schedule`.

Today each epic needs its own `/gin:discuss` and `/gin:plan`, one question per message, and the user stays in the session for each. With a backlog of five or six epics that is most of the user's time. `gin schedule` runs only orchestrated epics, so the backlog cannot run unattended until every epic has passed discuss, plan, and orchestrate.

In scope:

- `/gin:batch-discuss [epic...]`: advances the spec of every chosen epic by one step per run, up to `requirement_confirmed`.
- `/gin:batch-plan [epic...]`: advances the plan of every chosen epic by one step per run, up to `orchestration_ready`.
- Without ids, each command suggests the epics to run.
- In team mode a business analyst runs `/gin:batch-discuss` and, after the spec pull requests merge, a developer runs `/gin:batch-plan`.
- `gin batch prepare --stage spec|plan`, `gin batch close --stage spec|plan`, and `gin batch report`.
- The workflow `batch-draft` in the plugin's `workflows/`: one drafting agent and one citation checker per epic.
- Drafting of plans for epics whose spec is confirmed, with their technical questions gathered the same way.
- One approval that names every epic, for specs and for plans; an approved plan is orchestrated in the same run outside team mode.
- Measurement of every run on the epics.
- Team mode: a spec pull request and a plan pull request per epic, for gates with a `team.approvals` policy.

Delivery order, one spec and one plan in two parts:

1. Part 1, the roadmap scope: `/gin:batch-discuss` outside team mode, with suggestion, spec drafting with questions, the citation checker, spec approval, measurement, and `/gin:discuss` resuming from a draft. Part 1 ends with the measured shadow run.
2. Part 2: `/gin:batch-plan` with plan approval and orchestration, `orchestrate_pending`, team mode for both commands, and the change to the scheduled run's workspace.

Out of scope:

- An agent that confirms a spec or approves a plan. Both gates stay with the user, recorded with the user as actor.
- A decision backend or a decision log service.
- Any interface beyond Claude Code. Other harnesses use the in-session fallback.
- Running the schedule without an open session (`gin-workflow-schedule-runner`).
- A control group of epics discussed by hand.
- A role check on who may run either command. Gates stay decided by `team.approvals` on the pull requests.
- The SDD layout (`project.layout: sdd`): the command exits 1 with `error: batch discuss supports the legacy layout only`.
- The markdown task backend: the command exits 1 with `error: batch discuss needs Beads`.

Confirmed summary of the epic: the roadmap scope (drafts sorted into three classes of question, a citation checker, one gathered list, `/gin:discuss` resuming from the draft, a measured first run, team mode with spec review) is kept. The user added on 2026-12-27: batch plan in the same epic, orchestration on plan approval, suggestion of epics when no id is given, and per-epic branches (a worktree per epic when solo, pull requests in team mode). After an independent review the user chose one spec delivered in two parts and the dependency rule below. After confirmation the user split the command in two (`/gin:batch-discuss` for specs, `/gin:batch-plan` for plans, in every mode) with no role check, so that in team mode a business analyst drafts specs and a developer drafts plans. The epic has no comments.

## Requirements

### Where an epic's files are

- The topic of an epic is fixed once. For an epic with a spec, it is the `<topic>` of the spec's file name `.planning/specs/<date>-<topic>-design.md`. For an epic without one, `prepare` derives it from the epic title: lower case, words joined by `-`, at most five words; `-2`, `-3` and so on is added when a branch `feat/<topic>` or `spec/<topic>` already exists for another epic.
- The spec of an epic is the design spec with the line `Epic: <id>`, found in this order: the main checkout's working tree, then the tip of each local branch `feat/*`, `spec/*`, and `plan/*` (`git grep` on the branch). Two specs naming the same epic make `prepare` report the epic as failed with both paths.
- The plan of an epic is the file under `.planning/plans/` with the line `Epic: <id>`, found the same way. The batch drafter always writes that line.
- The draft time of a spec or plan is the committer date of the last commit that touched the file on the epic's branch.

### Comments

- A question: `[gin question] spec-<n>: <question> | <recommended option> | <option> ...`; its answer: `[gin answer] spec-<n>: <answer>`. The same with `plan-<n>`. `<n>` starts at 1 and keeps increasing for the epic across redrafts, so every question has its own key in `prime.open_questions` and `/gin:progress`.
- A correction from the review table: `[gin correction] spec: <text>` or `[gin correction] plan: <text>`.
- Measurement and run records: `[gin batch] <spec|plan>: ...`, as in Measurement below.
- `/gin:discuss` and `/gin:plan` leave `[gin question] spec-*`, `[gin question] plan-*`, `[gin answer] spec-*`, `[gin answer] plan-*`, `[gin correction]`, and `[gin batch]` comments out of the comments they treat as requirement changes, as they do with `[gin learn]`. A batch drafter does not write a `Comments considered:` line for these comments; it writes one, as discuss does, for the other comments it read.

### Steps of an epic

`gin batch prepare --stage spec|plan` derives the step of each epic from the spec, the plan, the comments, the labels, and the gates (`gin state --workflow-id <epic>`); it writes no state file. In order, the first that applies.

Stage `spec` (`/gin:batch-discuss`):

- `confirmed`: `requirement_confirmed` is recorded. The epic leaves the spec batch.
- `spec_pr` (part 2, team mode): a `[gin batch] spec: pr <url>` comment exists.
- `spec_questions`: a `[gin question] spec-<n>` comment has no `[gin answer] spec-<n>` comment.
- `spec_redraft`: a `[gin answer] spec-*` or `[gin correction] spec` comment is newer than the draft time.
- `spec_review`: the spec exists, and neither of the two rules above applies.
- `no_spec`: no spec names the epic.

Stage `plan` (`/gin:batch-plan`, part 2), only for epics with `requirement_confirmed`:

- `orchestrated`: `orchestration_ready` is recorded. The epic leaves the plan batch.
- `orchestrate_pending`: `plan_approved` is recorded and `orchestration_ready` is not.
- `plan_pr` (team mode): a `[gin batch] plan: pr <url>` comment exists.
- `plan_questions`: a `[gin question] plan-<n>` comment has no answer, or a `- TQ-<n>:` line of the spec has no `Decision:` line.
- `plan_redraft`: a `plan-*` answer or a `plan` correction is newer than the plan's draft time.
- `plan_review`: the plan exists.
- `plan_draft`: no plan exists and every epic in `Depends on:` (and every Beads `blocks` dependency) is closed.
- `plan_waiting` (reported, not drafted): a dependency is still open.

Labels that override the step, in both stages:

- `batch:drafting`: the epic is held by a run. `prepare` skips it and prints `<epic>: held by another run; gin batch close --abandon <epic> if that run stopped`.
- `batch:too-large`: the epic needs the user. `prepare` reports it with `/gin:discuss <epic>` (or `/gin:plan`) and does not draft it.
- After two `[gin batch] <spec|plan>: failed <cause>` comments with no successful draft in between, the epic is reported with `/gin:discuss <epic>` (or `/gin:plan`) and not drafted.

### Suggestion without ids

- `/gin:batch-discuss` with no id lists every open epic without `requirement_confirmed` that is not a container as `gin schedule` defines it, and whose dependencies (`Depends on:` and Beads `blocks`) are each closed or have `requirement_confirmed`.
- `/gin:batch-plan` with no id lists every open epic with `requirement_confirmed` and without `orchestration_ready`, at any plan step; those at `plan_waiting` are listed with the open dependency and are not selectable.
- Order, for both: epics of the `active` milestone first, then epics labelled `roadmap`, then other epics; within each group by priority, then id.
- The skill shows the list with each epic's step and asks which to run; the default answer is all of them.
- A `/gin:batch-plan` id without `requirement_confirmed` is refused with `<epic>: spec not confirmed; /gin:batch-discuss <epic>`; a `/gin:batch-discuss` id with it is refused with `<epic>: spec confirmed; /gin:batch-plan <epic>`.

### Branches and worktrees

- Outside team mode, `prepare` gives an epic without a worktree the branch `feat/<topic>` (from the default branch, or the existing branch) and the worktree `.planning/worktrees/<epic>` through `gin worktree create` or `gin worktree checkout`. Spec and plan are committed there; nothing is pushed and no pull request is opened.
- Part 2 changes step 1 of `skills/execute/scheduled.md`: when `.planning/worktrees/<epic>` already exists on `feat/<topic>`, the scheduled run uses it instead of running `gin worktree checkout`.
- `gin batch close --abandon <epic>` removes the `batch:drafting` label. `gin worktree cleanup` removes the worktree of a closed epic, as for tracks.
- In team mode (part 2), for a gate whose `team.approvals` entry has a policy, the spec is committed alone on `spec/<topic>` and the plan alone on `plan/<topic>`, as the `team` skill says. The plan branch starts from the default branch once the spec pull request has merged, in the worktree `.planning/worktrees/<epic>` of the member who runs `/gin:batch-plan`; a spec worktree left from `/gin:batch-discuss` in that clone is removed first when its branch is merged. For a gate without a policy the solo rules apply.

### Drafting run

- `prepare --json` takes the lock of the batch (a `file_lock` on `.agent-workflow/runtime/batch.lock` from `workflow_core/locking.py`), labels each epic it selects for drafting `batch:drafting`, and returns per such epic: the epic id and text, its roadmap entry, its comments, its answers and corrections, the step, the topic, the worktree path, the template (`gin specs template design-spec.md` and `user-story.md` for a spec, `skills/plan/plan-schema.md` for a plan), the next question number, `max_questions`, whether the runner is technical (`project.team.me.technical`, true outside team mode), and the drafter and checker routes. Epics at a question, review, pull request, or `orchestrate_pending` step are returned without drafting work, for the skill.
- The workflow `batch-draft` serves both stages. Per epic a drafting agent explores the code, writes or rewrites the spec or plan in the epic's worktree, commits it, and returns a result checked against a JSON schema: the file path, the commits, the `Points:` line, and the questions, each with its class:
  - `evidence`: answered, with a citation (`file:line`, a command and its output, or a bead id);
  - `assumed`: a default that is easy to reverse, written in the spec's assumptions or the plan's decisions;
  - `asked`: for the user, with two or three options, the recommended one first.
- A spec drafter for a runner who is not technical follows the `team` skill's discuss rules: business questions only, no approach, and each technical point written as `- TQ-<n>:` under `## Open Technical Questions` instead of an assumption.
- A spec drafter runs `gin specs lint --spec <path>` until it prints `ok`. A plan drafter writes each new technical question as `- TQ-<n>:` under `## Open Technical Questions` of the spec as well, and runs `gin orchestrate --plan <path> --workflow-id <epic> --check --repository <worktree>` until it exits 0; with open `TQ-<n>` lines it drafts the plan on its recommended options and lists them as `asked`.
- A checker agent per epic reads every `evidence` citation and returns, in a schema-checked result, a verdict per question. A citation that does not support its answer moves the question to `asked`.
- A drafting or checking agent never runs `gin record`, `gin points`, `gin orchestrate` without `--check`, `git push`, or a command that writes to Beads.
- The schemas of `batch-draft.js` equal those of `workflow_core/batch_schemas.py`.
- The workflow coordinates only: no free text of an agent enters the summary, and a failed epic never stops the other epics.

### Closing a run

- `gin batch close --stage spec|plan --results <file>` checks that each reported commit is on the epic's branch, writes one `[gin question]` comment per `asked` question that is not a `TQ-<n>` line, writes the measurement comment, removes `batch:drafting`, and prints:
  - the gathered question list, grouped by epic, when any epic is at a question step; for the plan stage it includes each open `TQ-<n>` of the spec;
  - the review table otherwise: epic, step, file path relative to the worktree, a summary of up to three lines, the number of assumptions, the number of checked citations, and for a plan the approvals `/gin:plan` asks (production-impacting parallel work, a change of execution strategy, skipping a worktree);
  - the epics that failed, with the cause, each also written as `[gin batch] <spec|plan>: failed <cause>`.
- An epic with more than `max_questions` asked questions gets the label `batch:too-large` and the comment `[gin batch] <spec|plan>: too large, split`; its questions are not written.

### Answers and approvals

- The user answers the gathered list in one message, `<epic>-<n>: <option or text>` (`<epic>-TQ<n>` for a spec's technical question); a question left out takes the recommended option. The skill writes each answer as `[gin answer] spec-<n>:` or `plan-<n>:`. For a `TQ-<n>` line, or a plan question that the drafter also wrote as one, it writes `Decision: <answer>` under the line in the epic's worktree and commits it.
- The user approves from the review table in one message: `ok all`, `ok all except <epic>...`, or a correction per epic. A correction becomes a `[gin correction]` comment.
- Every `gin record` and `gin orchestrate` call of the skill runs with `--repository <epic worktree>` and an evidence path relative to it.
- An approved spec outside team mode: `gin record requirement-confirmed --evidence <spec> --actor <user> --workflow-id <epic>`, then `gin points <epic> <n> --stage discuss --reason "<reason>"` with the spec's `Points:` line.
- An approved plan outside team mode (part 2): the approvals shown in the table go to the epic's notes (`gin task update <epic> --notes`), then `gin record plan-approved --evidence <plan> --actor <user> --workflow-id <epic>`, then `gin orchestrate --plan <plan> --workflow-id <epic> --actor <user> --repository <worktree>`, with `--no-worktrees` when skipping a worktree was approved.
- `orchestrate_pending`: the skill runs `gin orchestrate` again; on exit 1 it prints the findings and leaves the epic at that step.
- Team mode (part 2), for a gate with a policy: the user's `ok` is the approval to open the pull request. The skill pushes `spec/<topic>` or `plan/<topic>`, opens the pull request, and writes `[gin batch] <spec|plan>: pr <url>`. At `spec_pr` or `plan_pr` the skill runs `gin record ... --evidence <url>`; it succeeds once the pull request is merged and approved per the policy, and on exit 1 the epic stays at that step with the missing approvals printed. The batch never orchestrates in team mode; it reports `/gin:orchestrate` for the epic.
- `/gin:batch-discuss` ends with `Next: /clear, then /gin:batch-discuss` while an epic of its batch is not `confirmed`, else `Next: /clear, then /gin:batch-plan`. `/gin:batch-plan` ends with `Next: /clear, then /gin:batch-plan` while an epic of its batch is not `orchestrated`, else `Next: /clear, then /gin:schedule` (in team mode, `/gin:orchestrate <epic>` per epic).

### Measurement

- `close` writes `[gin batch] <spec|plan>: evidence=<n> assumed=<n> asked=<n> citations_rejected=<n>` per drafted epic.
- The skill writes `[gin batch] <spec|plan> review: corrected=<n> answers_changed=<n>` when the user sends a correction or answers a question that was `evidence` or `assumed` before a citation was rejected.
- `gin batch report [--json] [epic...]` sums these comments per epic, per stage, and in total.

### Relation with the stages

- `/gin:discuss <epic>` on an epic with a spec on its branch starts from that draft and its answers instead of asking from the start.
- `/gin:plan` on an epic with a plan on its branch starts from that plan.
- Without the `Workflow` tool (another harness, or workflows disabled), each skill drafts its epics in the session, one after another, with the same `prepare` and `close` calls; both skills name one shared fallback file.

## User Stories

### US-1: Draft the backlog in one run
As a maintainer, I want to start one command that drafts the specs of every epic that is ready to discuss, so that I do not drive each discuss by hand.

Acceptance criteria:
- `/gin:batch-discuss` without ids lists the open epics whose dependencies are closed or have `requirement_confirmed`, active milestone first, then `roadmap` epics, then others.
- An epic that depends on an open epic without `requirement_confirmed` is not listed.
- After the run, each chosen epic that the run does not report as failed has a spec that passes `gin specs lint`, committed on `feat/<topic>` in `.planning/worktrees/<epic>`.
- A second run while the first holds an epic prints that epic as held, with the `--abandon` command.

### US-2: Answer every open question in one sitting
As a maintainer, I want the questions of all drafts in one list with recommendations, so that I answer them in one message.

Acceptance criteria:
- The list groups questions by epic and gives each two or three options with the recommended one first.
- A reply that answers some questions writes `[gin answer] spec-<n>` comments for those and the recommended option for the others.
- A question whose citation the checker rejected appears in the list.
- `/gin:progress` lists each unanswered `spec-<n>` and `plan-<n>` question of an epic separately.

### US-3: Approve several specs at once
As a maintainer, I want one table of drafts that I approve with one reply, so that a gate does not cost me one session per epic.

Acceptance criteria:
- `ok all except <epic>` records `requirement_confirmed` for every other epic in the table, with the user as actor and the spec path as evidence, and `gin state --workflow-id <epic>` from the main checkout shows the gate.
- A correction for an epic writes a `[gin correction]` comment, and the next run shows a new draft of it.
- Before the reply, `gin state --workflow-id <epic>` shows `requirement_confirmed=unmet` for every drafted epic.

### US-4: Approved plans become schedulable (part 2)
As a maintainer, I want `/gin:batch-plan` to draft the plans of the epics with a confirmed spec and orchestrate an approved plan at once, so that `gin schedule list` shows its epic as `unattended`.

Acceptance criteria:
- `/gin:batch-plan` without ids lists the epics with `requirement_confirmed` and without `orchestration_ready`; an epic with an open dependency is shown as waiting and is not drafted.
- `/gin:batch-plan <epic>` for an epic without `requirement_confirmed` prints `<epic>: spec not confirmed; /gin:batch-discuss <epic>`.
- The gathered list of `/gin:batch-plan` contains each `TQ-<n>` of the spec without a `Decision:` line, and an answer adds that line to the spec.
- After `ok` on a plan outside team mode, `orchestration_ready` is recorded for its epic, its approvals are in the epic's notes, and `gin schedule list` puts the epic in `unattended` when a track is ready.
- A scheduled run of that epic, when orchestrate made no track worktrees, runs in `.planning/worktrees/<epic>` without a checkout error.
- When `gin orchestrate` exits 1 after `plan_approved`, the next run shows the epic at `orchestrate_pending` with the findings.

### US-5: Team mode through pull requests (part 2)
As a business analyst, I want to draft and send the specs of several epics with `/gin:batch-discuss`, and as a developer I want to plan them with `/gin:batch-plan` once their spec pull requests merge, so that each role works its own part and the approval policy decides the gates.

Acceptance criteria:
- For a runner with `technical: false`, the drafted specs contain no approach and write technical points as `TQ-<n>` lines, not assumptions.
- After `ok` on a spec, `spec/<topic>` is pushed with a pull request and its URL is in a `[gin batch] spec: pr <url>` comment.
- After the spec pull request merges, `/gin:batch-discuss` records `requirement_confirmed` with the URL, and a developer's `/gin:batch-plan` lists the epic.
- After `ok` on a plan, `plan/<topic>` from the default branch is pushed with a pull request, and no `orchestration_ready` is recorded by the batch.
- An epic whose spec pull request is not merged stays at `spec_pr`, and `gin record` prints the missing approvals.
- A team without a `requirement_confirmed` policy gets the solo flow for specs.

### US-6: Measure the drafts
As a maintainer, I want every run to count the evidence answers, assumptions, asked questions, and my corrections, so that I can judge whether the drafts can be trusted.

Acceptance criteria:
- Each drafted epic gets a `[gin batch]` comment with the four counts.
- A correction or a changed answer adds a `[gin batch] ... review:` comment.
- `gin batch report --json` returns the sums per epic and in total.

## Errors and compatibility

- A drafting or checking agent that fails, stops, or returns a result that fails its schema ends that epic for the run; the other epics go on.
- A spec that still fails `gin specs lint`, or a plan whose `gin orchestrate --check` still exits 1, is reported as failed and not shown for approval.
- `close` refuses a result whose commit is not on the epic's branch and reports the epic as failed.
- A dependency whose spec changes after a dependent spec was confirmed is reported by `prepare` as a warning; nothing is reopened.
- `gin state`, `gin schedule`, `prime`, and `/gin:progress` output keep their keys; new keys may be added.
- Budget: `batch-discuss` and `batch-plan` are added to `budget.STAGES`, so `test_each_stage_chain_within_budget` checks each chain against 12,000 characters. The in-session fallback is a file named in backticks and gets an on-demand test like `test_workflow_path_loads_on_demand`. `discuss` and `plan` each grow by at most 400 characters (resume from a draft, the excluded comment tags) and stay within their chains.

## Testing

- `tests/workflow_core/test_batch_prepare.py`: suggestion order and dependency filter for each stage; refusal of an id at the wrong stage; topic derivation and its suffix; finding a spec and a plan on a branch tip; every step, including `spec_redraft` from a newer answer or correction and `plan_waiting`; the `batch:drafting`, `batch:too-large`, and two-failure rules; worktree creation and reuse; the layout and backend errors.
- `tests/workflow_core/test_batch_close.py`: question comments with increasing numbers; measurement and failure comments; rejected citations moved to asked; the question list and the review table; refusal of a commit outside the branch; `too large`; `--abandon`.
- A test that the schemas of `batch-draft.js` equal `batch_schemas.py`.
- A test that `prime.open_questions` and the progress data list `spec-1` and `spec-2` of one epic separately.
- Tests that the comment filters of discuss and plan leave out the batch tags.
- `gin batch report` sums over fixture comments.
- Part 2: tests for `plan_*` steps with open `TQ-<n>` lines, `orchestrate_pending`, the team `spec_pr` and `plan_pr` steps with a fake host, a non-technical runner's spec drafting input, and the scheduled run reusing `.planning/worktrees/<epic>`.
- The shadow run at the end of part 1 on this repository's backlog; its `gin batch report` output is the evidence that closes part 1's last track.
- Docs: `docs/reference/cli.md` for `gin batch`, `docs/concepts/lifecycle.md` for the batch path, `docs/guides/team.md` for the analyst and developer split, a README line; `test_docs_coverage` and the retired-name sweeps pass.

## Open Technical Questions

- TQ-1: Does `gin record --repository <worktree>` write the gate event where `gin state --workflow-id <epic>` and `gin milestone show` in the main checkout read it, or must the skill record from the main checkout with an evidence path into the worktree, and then how does spec lint find the file?
  Decision: The skill records from the epic's worktree: `gin record ... --repository <worktree>` with the evidence path relative to it. `_get_event_store` writes to `main_checkout(repo)/.agent-workflow/runtime/events.jsonl` (`lifecycle_cli.py:44-48`), so `gin state` and `gin milestone show` in the main checkout read the gate; `_spec_lint_errors` lints `repo_path / evidence` and silently skips a missing file (`lifecycle_cli.py:331-341`), so recording from the main checkout would skip lint. `bd` finds the Beads database from a fresh linked worktree without `.beads` (checked on 2026-12-27). A test proves the gate recorded from a worktree shows in the main checkout's `gin state`.
- TQ-2: Does `gin orchestrate --check` accept a plan whose spec is only on the epic's branch when run with `--repository <worktree>`, and does a full `gin orchestrate` from the worktree create track worktrees under the main checkout's `.planning/worktrees/`?
  Decision: Yes to both, with no change to `orchestrate.py`: the skill runs `gin orchestrate --check` and `gin orchestrate` with `--repository <worktree>`. `_spec_findings` finds the spec through `design_doc(root, ...)` in the worktree's tree (`orchestrate.py:238-245`); `worktrees._target` places track worktrees under `main_checkout` when the root is a linked worktree (`worktrees.py:28-31`), on `feat/<topic>-t<n>` from `feat/<topic>` (`orchestrate.py:716-729`); events and the route manifest go to the main checkout (`orchestrate.py:125-127`, `routes.py:128-130`). A test runs orchestrate from a linked worktree and checks all three.
