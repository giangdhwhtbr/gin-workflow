# Scheduled queue of unattended work

Epic: gin-workflow-schedule-queue
Kind: capability
Points: 8 (one CLI command with six subcommands, a read-only track selection shared with `gin execute prepare`, one new skill, a scheduled-run page for the execute skill, claims in team mode; smaller than gin-workflow-execute-workflow = 13)
Status: draft for user review.

## Goal and scope

The user picks the work an agent can finish alone from one list, starts it with one goal, and reads its state from the CLI, and the run keeps going when the subscription usage limit resets during it.

Today the user drives each work unit. `gin goal` covers the tracks of one orchestrated epic, and `gin execute prepare` with the `gin:run-tracks` workflow runs every ready track of one epic without asking (`workflow_core/execute.py`, `skills/execute/workflow.md`). A standalone bead runs only through `/gin:execute <bead>` in the session. Nothing lists the open work of a repository, says which of it can run unattended, or chains several epics and standalone beads into one run.

Claude Code waits for a usage-limit reset in an interactive session and continues by itself: after three automatic continuations it stops, a new prompt starts the count over, and it does not wait for a reset more than 24 hours away (docs, interactive mode, "Wait for a usage limit to reset"; `autoContinueAtUsageLimit`, on by default for a claude.ai subscription, Claude Code v2.1.234 or later). `/goal` resumes work toward its goal when that wait ends (docs, `/goal`). gin adds the selection and the queue, and writes the glue to these features instead of a runner of its own.

In scope:

- `gin schedule list`, `add`, `remove`, `block`, `show`, and `goal`, over the repository of the current directory.
- A queue item is an orchestrated epic (all its unattended tracks) or a standalone bead.
- The queue is two Beads labels: `schedule:queued` and `schedule:blocked`.
- A read-only track selection taken out of `gin execute prepare`, so the schedule and `prepare` select the same tracks.
- A new skill `/gin:schedule` that lists the work, suggests what can run unattended, adds what the user picks, and prints the `/goal` line.
- A scheduled-run page for the execute skill: an epic runs through the workflow path without the closing questions, a standalone bead runs in its own worktree without questions, and an item that needs the user is blocked and skipped.
- Team mode: the queue holds only the member's work and claims it.

Out of scope:

- A runner outside the session (`gin-workflow-schedule-runner`).
- Pull requests (`gin-workflow-schedule-pr`).
- Several repositories in one queue. A queue belongs to one repository.
- Single tracks as queue items. `gin execute prepare` and `run-tracks` work on an epic.
- Unattended discuss, plan, orchestrate, ship, review of a branch, or `/tech-doc`. They are listed as needing the user.
- A merge, a push to the base branch, a pull request, or recording a gate other than the ones execute records.
- A schedule view in gin-console. Its Beads board reads `labels` and searches by label, so `schedule:` in the search shows the queue.
- A scheduler of agents or a control plane (`gin-workflow-agent-roles` keeps it out). The queue serves one person's session.

The approach is a thin layer over execute. `workflow_core/schedule.py` holds pure functions over the bead rows, the workflow events, the comments, and the status of outside blockers; `schedule_cli.py` reads them from Beads and the event log and prints, as `milestone.py` and `milestone_cli.py` split the work. The selection `prepare` applies to an epic's tracks, the team-mode lane choice included, moves into one read-only function that `prepare` and the schedule both call; `prepare` keeps its claims and events. Two alternatives were rejected: putting the queue into `gin execute close` ties execute to the queue; a workflow that loops over the queue would move `prepare`, `close`, and the label changes into agent prompts, nest `run-tracks` in another workflow, and resume only in its own session, while labels resume from any session.

Confirmed summary of the roadmap epic and its comment: the goal and scope above are the roadmap entry's. `gin-workflow-execute-workflow` shipped (merge `2eafe6b5`) and changed this epic: selection reuses what `gin execute prepare` applies, never `prepare` itself, because it claims tracks and records events; the tracks of an epic already run without questions through `run-tracks`, so the scheduled rules cover the closing step of `workflow.md` and standalone beads; a queued epic replaces queued tracks; the `Workflow` tool can ask for permission, which an unattended run must not meet; `gin goal` stays, because the measured run of that epic was not made.
Comments considered: 1, latest 2026-12-07T10:16:57Z

## Requirements

### Items and selection

An item is an epic or a standalone bead of the current repository. A standalone bead is open or `in_progress`, not an epic, not labelled `roadmap` or `prep`, has no parent, and has a description or acceptance criteria.

An epic's **runnable tracks** are the tracks the read-only selection of `prepare` would select: open tracks whose blockers are all closed, plus `in_progress` tracks it resumes, leaving out tracks labelled `human-gate` or depending on one, tracks with an unanswered `[gin question]`, tracks at the review cycle cap, tracks held by `execute.held`, and in team mode tracks outside the member's lane or waiting on another lane. A standalone bead is **runnable** when every blocking dependency is closed by the rule of `gin task ready` (`external:` dependencies included) and it has no `[gin question] <bead>:` comment newer than its last `[gin answer] <bead>:` comment.

`gin schedule list [--format json]` places every open item in exactly one group, with a reason:

- **unattended**: an epic with an `orchestration.ready` event and at least one runnable track, or a runnable standalone bead. Whether `prepare` would return `in_session` does not matter here; the scheduled run handles it.
- **needs_you**, each with its next command: an epic without a `requirement.confirmed` event (`/gin:discuss <id>`); a confirmed spec without `plan_approved` (`/gin:plan`); an approved plan without `orchestration_ready` (`/gin:orchestrate`); an orchestrated epic with no runnable track whose open tracks include one labelled `human-gate`, depending on one, with an unanswered question, at the cycle cap, or held (`/gin:execute <track>`, naming the first such track); an epic whose tracks are all closed (`/gin:ship`); a standalone bead with an unanswered question (`gin task comment <bead> "[gin answer] <bead>: <answer>"`).
- **waiting**: an open item that is in neither group above, with its reason, for example tracks or a bead that wait on open beads (named), or an epic that is neither labelled `roadmap` nor has any workflow event.
- **queued** and **blocked**: items labelled `schedule:queued` or `schedule:blocked`; they are shown here and not again in the groups above.

Each item holds `id`, `title`, `kind` (`epic` or `bead`), `workflow_id` (the workflow of the epic's `orchestration.ready` event; the bead's id for a bead; `null` when there is none), `priority`, `reason`, `next` (or `null`), and `tracks` (the epic's runnable tracks; empty for a bead). `--format json` prints one object with the keys `unattended`, `needs_you`, `waiting`, `queued`, and `blocked`.

In team mode `unattended` holds only beads assigned to the member or unassigned, and epics with runnable tracks for the member.

### Queue

- `gin schedule add <id>...` labels each id `schedule:queued` after checking it is in `unattended` now, or labelled `schedule:blocked` and runnable again; for a blocked item it replaces `schedule:blocked`. It refuses the others and names the reason; the accepted ids are still added. Exit 1 when any id was refused. In team mode it claims each added standalone bead for the member and refuses a bead assigned to another member; the tracks of an epic are claimed by `prepare` when the item runs.
- `gin schedule remove <id>...` removes both labels.
- `gin schedule block <id> --cause TEXT` replaces `schedule:queued` with `schedule:blocked` and adds a note with the cause. It posts no comment: the question is already posted by execute (`gin execute close` for a track, the in-session loop for a bead), where the answer is read. It exits 1 for an id that is not queued.
- `gin schedule show [--format json]` reads and changes nothing. It checks every queued item again and sorts it into one of four keys:
  - `order`: the items to run, in run order. Dependency between items wins; among items free to go, `in_progress` first, then priority, then id. An epic is here while it has a runnable track, a bead while it is runnable.
  - `finished`: a closed bead, or an epic whose tracks are all closed.
  - `waiting`: an item that depends on a blocked item, or on an open bead that is not in `order`, with the ids it waits on.
  - `stale`: an item that no longer qualifies (assigned to someone else, given `human-gate`, a track with a new question, no workflow event), with the reason as a warning.
- `gin schedule goal` prints one `/goal` line: run each item of `order`, first to last, with `/gin:execute --scheduled <workflow_id>`, until `gin schedule show --format json` shows an empty `order`. With no queued item it prints `No goal: the schedule is empty.`, and when queued items exist but `order` is empty, `No goal: nothing in the schedule can run: <id> (<reason>), ...`.
- The queue state is the labels and the bead states only: no runtime file.

### Scheduled run

`/gin:execute --scheduled <workflow_id>` follows the page `skills/execute/scheduled.md` in place of the choice the mode rules make between `workflow.md` and sections 1 to 4. `SKILL.md` gets one line that says so; the page is named in backticks, so the stage budget does not count it. The page:

- An epic runs through `workflow.md` with one change: step 5 asks the user nothing. While `prepare` returns ready tracks, run again. When it returns `nothing_ready` and a track is still open, run `gin schedule block <epic> --cause "<track>: <reason>"` for the first `left` track, and go on with the next item.
- An epic for which `prepare` returns `in_session` (workflows off, review ledger on) runs sections 1 to 4 for each of its runnable tracks, each in the worktree that orchestrate assigned to it, with the no-question rules below; a track that ends held blocks the epic as above.
- A standalone bead runs sections 1 to 4 in its own worktree on `feat/<bead-id>`, because the main checkout is shared, and is recorded as its own epic as execute does today.
- On `needs_clarification`, `blocked`, a repeated validation failure, or review not approved within its cycles: post the question as execute does, run `gin schedule block <id> --cause ...`, leave the bead `in_progress`, and go on with the next item. Never ask the user.
- Never merge, push the base branch, open a pull request, or record a gate other than the ones execute records. In team mode the lane branch is pushed as execute already does.
- At the end: run `gin schedule remove` for each item of `finished`, and print a summary: each finished item with its branch or worktree and its next command (`/gin:ship` for an epic), and each blocked or waiting item with its reason and the command that resumes it (`gin schedule add <id>` after the answer).

### Skill

`/gin:schedule` runs `gin schedule list`, shows `unattended` as suggestions and `needs_you` with their next command, asks which to add (all suggested items is the default answer), runs `gin schedule add`, and prints `gin schedule goal` verbatim. Before it prints the goal it warns:

- when `autoContinueAtUsageLimit` is `false` in a settings file gin can read, because the run then stops at the first usage limit;
- that a run stops at each permission prompt: in auto mode the first launch of the `gin:run-tracks` workflow asks once and later launches do not; in other modes, answer "Yes, and don't ask again" for it in this project before leaving the session.

It is a command the user can invoke.

## User Stories

### US-1: See what I can hand off
As the maintainer, I want one list of my open work split into what an agent can finish alone and what needs me, so that I decide what to queue without reading every bead.

Acceptance criteria:
- `gin schedule list` shows an orchestrated epic with an open, unblocked track without `human-gate` under "Unattended", with that track.
- It shows an orchestrated epic whose tracks are `in_progress` and not held under "Unattended".
- It shows a standalone bead with a description and no open blocker under "Unattended", and one with an open blocker under "Waiting" naming the blocker.
- It shows an orchestrated epic whose only open track is labelled `human-gate` under "Needs you" with `/gin:execute <track>`.
- It shows an epic labelled `roadmap` without a confirmed spec under "Needs you" with `/gin:discuss <id>`, and an epic whose tracks are all closed with `/gin:ship`.
- Every open epic and standalone bead of the fixture appears in exactly one group.
- `--format json` prints the keys `unattended`, `needs_you`, `waiting`, `queued`, and `blocked`, and each item has a `workflow_id`.

### US-2: Queue work and start it with one goal
As the maintainer, I want to queue the items I pick and start them with one `/goal`, so that several epics and standalone beads run one after another without me.

Acceptance criteria:
- `gin schedule add` labels an unattended epic or bead `schedule:queued`.
- `gin schedule add` refuses an epic without a runnable track, names the reason, adds the other ids, and exits 1.
- `gin schedule show` lists a dependency before its dependent, and an `in_progress` item before an item that is not started when neither depends on the other.
- `gin schedule show` lists a queued bead that was closed since under `finished`, and changes no label.
- `gin schedule goal` prints a `/goal` line with `/gin:execute --scheduled <workflow_id>` for each item of `order`; with no queued item it prints `No goal: the schedule is empty.`
- `/gin:schedule` adds the items the user picks and prints the goal line verbatim.

### US-3: Keep going through a usage limit
As the maintainer, I want the run to continue after the usage limit resets, so that a night's queue does not stop at the first limit.

Acceptance criteria:
- After a run stops (weekly limit, the third automatic continuation, or a closed terminal), `gin schedule show` keeps an epic whose tracks are `in_progress` in `order`, and a new `gin schedule goal` resumes it without redoing a closed track.
- `/gin:schedule` warns when `autoContinueAtUsageLimit` is `false` in a readable settings file.
- In the manual run, after a usage-limit wait ends, the agent continues with the queue without input.

### US-4: A blocked item does not stop the queue
As the maintainer, I want an item that needs me to be set aside with its question, so that the rest of the queue still runs, and I want to put it back once I answer.

Acceptance criteria:
- `gin schedule block <id> --cause TEXT` replaces `schedule:queued` with `schedule:blocked`, adds a note, posts no comment, and leaves the status unchanged.
- In a scheduled run, a standalone bead whose worker returns `needs_clarification` gets one `[gin question] <bead>:` comment and is blocked, and the next item of `order` starts after it.
- In a scheduled run, an epic whose only open track ends with a question posted by `gin execute close` is blocked, and nobody is asked.
- `gin schedule show` lists an item that depends on the blocked item under `waiting`, so `order` empties and the goal ends.
- After `[gin answer] <bead>:` is posted, `gin schedule add <bead>` moves the bead from `schedule:blocked` back to `schedule:queued`.
- The end summary lists the blocked item with its reason and `gin schedule add <id>`.

### US-5: Only my work in team mode
As a team member, I want the schedule to queue only my work and claim it, so that my run does not take a teammate's track.

Acceptance criteria:
- In team mode `gin schedule list` suggests only beads assigned to the member or unassigned, and epics with tracks the member may run.
- `gin schedule add` claims each added standalone bead for the member.
- `gin schedule add` refuses a bead assigned to another member.
- `gin execute prepare` selects the same tracks before and after the selection moves into the shared function (its existing tests pass unchanged).

## Errors and compatibility

- No bead, an unknown id, or the task backend unavailable: `error: <message>` on stderr, exit 1. A markdown task backend: `gin schedule` exits 1 with `error: the schedule needs Beads`, because the queue is labels.
- An item that stops qualifying after it was queued goes to `stale` with a warning and is never run.
- The run stops at the weekly limit, after three automatic continuations, or when the terminal closes. The labels and bead states persist, and `gin schedule goal` resumes.
- The JSON read by gin-console does not change; the two labels are new values in an existing field. `gin goal`, `gin execute close`, and the output of `gin execute prepare` do not change.
- Claude Code only, as the roadmap decides. The CLI works on every harness; the skill and the `/goal` line are for Claude Code.
- `docs/reference/cli.md` documents `gin schedule` and `/gin:execute --scheduled`.

## Testing

- Unit tests for `workflow_core/schedule.py` on bead, event, and comment fixtures: each group of US-1 (the catch-all included), the refusals of `add`, `add` of a blocked item, the keys and order of `show`, the texts of `goal`, `block`, and team mode (assigned, unassigned in a claimed lane, assigned to another member).
- The shared selection: the existing `test_execute_prepare.py` tests pass unchanged; new tests cover a resumed `in_progress` track.
- CLI tests through `gin schedule`: exit codes, the JSON keys, and that `show` changes no label.
- Skill text: `skills/schedule/SKILL.md` and the line added to `skills/execute/SKILL.md` stay within `test_token_budget`; the frontmatter passes `test_harness_packaging`.
- `gin docs check` passes.
- A manual run, last in the plan: queue a small orchestrated epic and two standalone beads, one made to return `needs_clarification`. It checks US-2 and US-4 end to end, that the first `gin:run-tracks` launch is the only permission prompt in auto mode, that `/gin:schedule` is reachable next to the built-in `/schedule`, and, when the run reaches a usage limit, that it continues after the reset. The plan records the results; a failure opens a bead.

## Assumptions and risks

- A queued epic stays in `order` while it has a runnable track; with none and an open track it is blocked by the scheduled run; with all tracks closed it is `finished` and the run removes its label.
- In team mode the lane choice and the claim of tracks are those of `prepare`.
- The name `/gin:schedule` sits next to Claude Code's built-in `/schedule` (cloud scheduled tasks). Plugin skills are namespaced, so both load (docs, skills); the docs give no rule for a plugin skill that shares a built-in's name, so the manual run checks it.
- Automatic continue needs a claude.ai subscription and Claude Code v2.1.234 or later, stops after three continuations until a new prompt, and is off when `autoContinueAtUsageLimit` is `false`; the docs name user and managed settings for the key.
- An unattended run needs auto mode or recorded consent for the `gin:run-tracks` workflow, and an allowlist for the commands it runs; any permission prompt stops it until the user answers.
- One long session for the whole queue fills its context; each item's work runs in subagents or the workflow, as execute already dispatches it.

## Open Technical Questions
