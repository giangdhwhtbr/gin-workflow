---
name: progress
description: Report Beads task status, blockers, open waivers, and next ready work without mutating anything.
effort: low
allowed-tools: Bash(gin stage *)
---

!`gin stage progress || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage progress` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Progress

Read-only: this ends with a report.

1. Query Beads: `gin task list --status open,in_progress`, `gin task ready --exclude-label prep`, `gin task blocked`, and `gin task show <id>` for requested tasks. For a milestone: `gin task list --parent <milestone-id> --all --json` gives the epics; `gin task list --parent <epic> --all --json` gives each one's tracks. Report children labelled `prep` apart from the tracks, with assignee and status.
   - Milestone: with `--milestone <id>`, else the single milestone whose `status` is `active` in `gin milestone list --json`, run `gin milestone show <id> --json`. Start with two or three plain-language sentences: on track, or how many working days late (`overflow_days`), and what blocks it. Then show `deadline`, `finish`, `overflow_days`, `lanes`, and one line per epic with `status`, `spec_confirmed`, `remaining_days`, and `warnings`. List the `[gin quick]` comments of the milestone and its epics (`gin task comments <id> --json`): branch, pull request, author, date. With no or several active milestones and no `--milestone`, show the `forecast` line of `gin milestone list --json` and say why. On the markdown backend, or when a command exits non-zero, say milestone data is unavailable and give the error.
   - Spec: per epic, show `spec_confirmed` (unknown when null).
   - QA state: run the QA state check of the `qa-track` skill when it applies; without it, say the QA state was skipped.
2. Group as Pending, Active, Complete, and Failed. Recommend active dependencies first, then ready work by priority, then root blockers.
3. Add review status (the track's close reason or notes) and gate state (`gin state --format json`) when relevant, and recent quick runs (`recent_quick` in `gin state`).
4. Report open gate waivers (gates shown as `waived(<reason>)` by `gin state`) and check their follow-up tasks with `gin task show`, so that they do not become a habit.
5. With Beads, for each open epic in the report, list each `[gin question] <track>:` comment (`gin task comments <epic> --json`) that has no newer `[gin answer] <track>:` comment, with its date and text, as open questions for the BA. The markdown backend has no comments.
6. Label worker and worktree details as derived runtime metadata, never authoritative state.
7. Schedule suggestion: on `claude` with Beads, run `gin schedule list --format json`. When `unattended` has items, name them and suggest `/gin:schedule`, which queues and runs them. When `queued` has items, name them and suggest `gin schedule goal`, which prints the line that resumes them. With neither, suggest nothing; when the command fails, say so in one line and go on. Only suggest: never queue or start an item here.
8. Return the report. Never mutate state or chain into another stage.
