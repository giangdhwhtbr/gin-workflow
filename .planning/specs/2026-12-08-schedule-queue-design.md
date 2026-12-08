# Scheduled queue of unattended work

Epic: gin-workflow-schedule-queue
Kind: capability
Points: 8 (one CLI command with six subcommands, one new skill, a scheduled-run page for the execute skill, claims in team mode, one spike on `/goal` across a usage-limit wait and the `Workflow` permission prompt; smaller than gin-workflow-execute-workflow = 13)
Status: draft for user review.

## Goal and scope

The user picks the work an agent can finish alone from one list, starts it with one goal, and reads its state from the CLI, and the run keeps going when the subscription usage limit resets during it.

Today the user drives each work unit. `gin goal` covers the tracks of one orchestrated epic, and `gin execute prepare` with the `gin:run-tracks` workflow runs every ready track of one epic without asking (`workflow_core/execute.py`, `skills/execute/workflow.md`). A standalone bead runs only through `/gin:execute <bead>` in the session. Nothing lists the open work of a repository, says which of it can run unattended, or chains several epics and standalone beads into one run.

Claude Code waits for a usage-limit reset in an interactive session and continues by itself, up to 3 times in a row, and does not wait for a reset more than 24 hours away (Claude Code docs, interactive mode, "Wait for a usage limit to reset"; setting `autoContinueAtUsageLimit`, on by default). `/goal` keeps the session working until its condition holds. gin adds the selection and the queue, and writes the glue to these features instead of a runner of its own.

In scope:

- `gin schedule list`, `add`, `remove`, `block`, `show`, and `goal`, over the repository of the current directory.
- A queue item is an orchestrated epic (all its unattended tracks) or a standalone bead.
- The queue is two Beads labels: `schedule:queued` and `schedule:blocked`.
- A new skill `/gin:schedule` that lists the work, suggests what can run unattended, adds what the user picks, and prints the `/goal` line.
- A scheduled-run page for the execute skill: an epic runs through the workflow path without the closing questions, a standalone bead runs in its own worktree without questions, and an item that needs the user is blocked and skipped.
- Team mode: the queue holds only the member's work and claims it.

Out of scope:

- A runner outside the session (`gin-workflow-schedule-runner`).
- Pull requests (`gin-workflow-schedule-pr`).
- Several repositories in one queue. A queue belongs to one repository.
- Single tracks as queue items. `gin execute prepare` and `run-tracks` work on an epic, and they do not change.
- Unattended discuss, plan, orchestrate, ship, review of a branch, or `/tech-doc`. They are listed as needing the user.
- A merge, a push to the base branch, a pull request, or recording a gate other than the ones execute records.
- A schedule view in gin-console. Its Beads board reads `labels` and searches by label, so `schedule:` in the search shows the queue.
- A scheduler of agents or a control plane (`gin-workflow-agent-roles` keeps it out). The queue serves one person's session.

The approach is a thin layer over execute: `workflow_core/schedule.py` holds pure functions over the `bd list --json` rows and the workflow events, `schedule_cli.py` reads them and prints, as `milestone.py` and `milestone_cli.py` split the work. Execute stays the only code that selects, claims, and closes tracks. Putting the queue into `gin execute close` was rejected because it ties execute to the queue; a workflow script that loops over the queue was rejected because a workflow cannot run `gin`.

Confirmed summary of the roadmap epic and its comment: the goal and scope above are the roadmap entry's. `gin-workflow-execute-workflow` shipped (merge `2eafe6b5`) and changed this epic: selection reuses the pure functions behind `gin execute prepare` (`goal.unattended`, `orchestrate._ready`), never `prepare` itself, because it claims tracks and records events; the tracks of an epic already run without questions through `run-tracks`, so the scheduled rules cover the closing step of `workflow.md` and standalone beads; a queued epic replaces queued tracks; the `Workflow` tool asks for permission, which an unattended run must not meet; `gin goal` stays, because the measured run of that epic was not made.
Comments considered: 1, latest 2026-12-07T10:16:57Z

## Requirements

### Items and selection

An item is an epic or a standalone bead of the current repository. A standalone bead is open, not an epic, not labelled `roadmap` or `prep`, has no parent, and has a description or acceptance criteria.

`gin schedule list [--format json]` sorts the open items into four groups and gives each item a reason:

- **Unattended**: an epic with an `orchestration.ready` event whose unattended tracks include at least one ready track, by the rules `gin execute prepare` applies (`goal.unattended`: not labelled `human-gate`, no dependency on such a track, in team mode not waiting on another lane; `orchestrate._ready`); or a standalone bead that is open or `in_progress`.
- **Needs you**, each with its next command: a `roadmap` epic without a `requirement.confirmed` event (`/gin:discuss <id>`); a confirmed spec without `plan_approved` (`/gin:plan`); an approved plan without `orchestration_ready` (`/gin:orchestrate`); an orchestrated epic whose open tracks all need a person or are held by `execute.held` (`/gin:execute <track>`, naming the first such track); an epic whose tracks are all closed (`/gin:ship`).
- **Queued** and **Blocked**: items labelled `schedule:queued` or `schedule:blocked`, shown in their own groups and not again in the first two.

Each item holds `id`, `title`, `kind` (`epic` or `bead`), `priority`, `reason`, `next` (or `null`), and `tracks` (the ids of the epic's unattended tracks; empty for a bead). `--format json` prints one object with the keys `unattended`, `needs_you`, `queued`, and `blocked`.

In team mode the unattended group holds only beads assigned to the member and epics with unattended tracks the member may run (assigned to the member, or unassigned in a lane the member claimed or can claim, as `gin execute prepare --lane` chooses).

### Queue

- `gin schedule add <id>...` labels each id `schedule:queued` after checking it is in the unattended group now. It refuses the others and names the reason; the accepted ids are still added. Exit 1 when any id was refused. In team mode it claims each added standalone bead for the member and refuses a bead assigned to another member; the tracks of an epic are claimed by `gin execute prepare` when the item runs.
- `gin schedule remove <id>...` removes both labels.
- `gin schedule block <id> --cause TEXT` replaces `schedule:queued` with `schedule:blocked`, adds the comment `[gin question] <id>: <cause>` and a note with the cause. It exits 1 for an id that is not queued.
- `gin schedule show [--format json]` lists the queue in run order: items `in_progress` first, then by dependency between items, then by priority, then by id. It checks each item again and lists the ones that no longer qualify (closed, no unattended track left, assigned to someone else) with a warning, and leaves them out of the order.
- `gin schedule goal` prints one `/goal` line for the queue: run each item in the order of `gin schedule show` with `/gin:execute <id>` and the scheduled-run rules, until `gin schedule show --format json` shows no item that is queued and still open. With an empty queue it prints `No goal: the schedule is empty.`, and when every item is blocked, `No goal: every scheduled item is blocked: <ids>.`
- The queue state is the labels and the bead states only: no runtime file.

### Scheduled run

The execute skill gets one line that points to a page `skills/execute/scheduled.md`, named in backticks so the stage budget does not count it. The page applies to an item run from the schedule goal:

- An epic runs through `workflow.md` with one change: step 5 asks the user nothing. After `gin execute close`, while `prepare` returns ready tracks, run again; when it returns `nothing_ready` and a track of the epic is still open, run `gin schedule block <epic> --cause "<track>: <question or cause>"` for the first held track and go on with the next item.
- An epic whose `prepare` returns `in_session` (workflows off, review ledger on) runs sections 1 to 4 of the skill under the rules for a standalone bead below.
- A standalone bead runs sections 1 to 4 in its own worktree on `feat/<bead-id>`, because the main checkout is shared, and is recorded as its own epic as execute does today.
- On `needs_clarification`, `blocked`, a repeated validation failure, or review not approved within its cycles: run `gin schedule block <id> --cause ...`, leave the bead `in_progress`, and go on with the next item. Never ask the user.
- An item that depends on a blocked item is skipped in this run.
- Never merge, push the base branch, open a pull request, or record a gate other than the ones execute records. In team mode the lane branch is pushed as execute already does.
- At the end, print a summary: each closed item with its branch or worktree, and each blocked item with its cause and the command that resumes it.

### Skill

`/gin:schedule` runs `gin schedule list`, shows the unattended items as suggestions and the needs-you items with their next command, asks which to add (all suggested items is the default answer), runs `gin schedule add`, and prints `gin schedule goal` verbatim. Before it prints the goal it warns when the session is not in auto mode, and when the spike found that the `Workflow` tool prompts, because an unattended run stops at each prompt. It is a command the user can invoke.

## User Stories

### US-1: See what I can hand off
As the maintainer, I want one list of my open work split into what an agent can finish alone and what needs me, so that I decide what to queue without reading every bead.

Acceptance criteria:
- `gin schedule list` shows an orchestrated epic with a ready track without `human-gate` under "Unattended", with its unattended tracks.
- It shows a ready standalone bead with a description under "Unattended".
- It shows an orchestrated epic whose only open track is labelled `human-gate` under "Needs you" with `/gin:execute <track>`.
- It shows an epic labelled `roadmap` without a confirmed spec under "Needs you" with `/gin:discuss <id>`.
- It shows an epic whose tracks are all closed under "Needs you" with `/gin:ship`.
- `--format json` prints the keys `unattended`, `needs_you`, `queued`, and `blocked`.

### US-2: Queue work and start it with one goal
As the maintainer, I want to queue the items I pick and start them with one `/goal`, so that several epics and standalone beads run one after another without me.

Acceptance criteria:
- `gin schedule add` labels an unattended epic or bead `schedule:queued`.
- `gin schedule add` refuses an epic without an unattended track, names the reason, adds the other ids, and exits 1.
- `gin schedule show` lists an `in_progress` item before a queued item that is not started, and a dependency before its dependent.
- `gin schedule show` lists a queued item that was closed since with a warning and leaves it out of the order.
- `gin schedule goal` prints a `/goal` line naming the queued items; with an empty queue it prints `No goal: the schedule is empty.`
- `/gin:schedule` adds the items the user picks and prints the goal line verbatim.

### US-3: Keep going through a usage limit
As the maintainer, I want the run to continue after the usage limit resets, so that a night's queue does not stop at the first limit.

Acceptance criteria:
- In a session run with the schedule goal, after a usage-limit wait ends, the agent continues with the next queued item without input (checked by the spike).
- After the run stops (weekly limit, the 3-reset cap, or a closed terminal), a new `gin schedule goal` resumes from the item left `in_progress` and does not redo a closed item.

### US-4: A blocked item does not stop the queue
As the maintainer, I want an item that needs me to be set aside with its question, so that the rest of the queue still runs.

Acceptance criteria:
- `gin schedule block <id> --cause TEXT` gives the item a `[gin question]` comment and the label `schedule:blocked`, removes `schedule:queued`, and leaves its status unchanged.
- In a scheduled run, a standalone bead whose worker returns `needs_clarification` is blocked and the next queued item starts after it.
- In a scheduled run, an epic whose only open track ends held by a question is blocked after `gin execute close`, and nobody is asked.
- An item that depends on the blocked item is not started in that run.
- The end summary lists the blocked item with its cause.

### US-5: Only my work in team mode
As a team member, I want the schedule to queue only my work and claim it, so that my run does not take a teammate's track.

Acceptance criteria:
- In team mode `gin schedule list` suggests only beads assigned to the member and epics with tracks the member may run.
- `gin schedule add` claims each added standalone bead for the member.
- `gin schedule add` refuses a bead assigned to another member.

## Errors and compatibility

- No bead, an unknown id, or the task backend unavailable: `error: <message>` on stderr, exit 1. A markdown task backend: `gin schedule` exits 1 with `error: the schedule needs Beads`, because the queue is labels.
- An item that stops qualifying after it was queued is left out of the order with a warning, never run.
- The run stops at the weekly limit, after 3 automatic resets, or when the terminal closes. The labels and bead states persist, and `gin schedule goal` resumes.
- The JSON read by gin-console does not change; the two labels are new values in an existing field. `gin goal`, `gin execute prepare`, and `gin execute close` do not change.
- Claude Code only, as the roadmap decides. The CLI works on every harness; the skill and the `/goal` line are for Claude Code.
- `docs/reference/cli.md` documents `gin schedule`.

## Testing

- Unit tests for `workflow_core/schedule.py` on Beads JSON and event fixtures: each unattended and needs-you case of US-1, the refusals of `add`, the run order of `show`, items that stop qualifying, the texts of `goal`, `block`, and team mode (assigned, unassigned in a claimed lane, assigned to another member).
- CLI tests through `gin schedule`: exit codes and the JSON keys.
- Skill text: `skills/schedule/SKILL.md` and the line added to `skills/execute/SKILL.md` stay within `test_token_budget`; the frontmatter passes `test_harness_packaging`.
- `gin docs check` passes.
- Spike, first in the plan: queue two small standalone beads and one small orchestrated epic, start the goal near a usage limit, and record (1) whether `/goal` continues after the automatic reset, (2) whether the `Workflow` tool prompts in auto mode and whether an allow rule removes the prompt, (3) whether `/gin:schedule` is reachable next to the built-in `/schedule`. If (1) fails, the skill tells the user to run the goal through `/loop`; if (2) cannot be removed, a scheduled epic runs sections 1 to 4 in the session; if (3) fails, the plan renames the skill. The plan records the results.
- A manual run of two queued items, one of them made to return `needs_clarification`, checks US-2 and US-4 end to end.

## Assumptions and risks

- A queued epic stays queued while it has an unattended track; it becomes blocked when no track can run and one is held; when all its tracks are closed it leaves the queue on the next `show` and appears under "Needs you" with `/gin:ship`.
- `add` takes an orchestrated epic with at least one unattended track, or a standalone bead with a description; everything else is refused with a reason.
- In team mode the lane choice and the claim of tracks are those of `gin execute prepare`.
- The name `/gin:schedule` sits next to Claude Code's built-in `/schedule` (cloud scheduled tasks); the user kept the name, and the spike checks that it is reachable.
- `/goal` holding its condition across an automatic usage-limit reset is not stated in the Claude Code docs; the spike settles it.
- An unattended run needs auto mode or an allowlist; a permission prompt, including the one for the `Workflow` tool, stops it until the user answers.
- One long session for the whole queue fills its context; each item's work runs in subagents or the workflow, as execute already dispatches it.

## Open Technical Questions
