# Stage Contract

Shared rules for every lifecycle stage skill. One stage invocation performs one action, then stops; outside team mode, plan then runs `gin orchestrate`.

## State and gates
- Read: `gin state --format json [--workflow-id ID]`
- Record: `gin record <requirement-confirmed|plan-approved|orchestration-ready|shipped> --evidence <path|ids|output> --actor <id> [--workflow-id ID]` (`orchestration-ready` also takes `--epic <parent-bead>`)
- Waive: `gin unblock --gate GATE --reason TEXT --actor ID [--follow-up TASK_ID]`
`implementation_complete` is derived: every child of the recorded epic not labelled `prep` is closed in Beads. `shipped` is derived: the epic itself is closed. Neither can be waived.
Quality checks run in git hooks (`gin hooks install`): lint and typecheck at pre-commit, the suite at pre-push (on the host CI with `project.run_at: host`).
Standalone bead (no plan): use `--workflow-id <bead>` on every `state` and `record` call for it. `record orchestration-ready --workflow-id <bead> --epic <bead>` makes the bead its own epic; its description stands in for the spec and plan, so `requirement_confirmed` and `plan_approved` count as satisfied while it has no child beads. `implementation_complete` is then the bead closed, and `record shipped --evidence <merge commit>` marks it shipped after the merge.

## Evidence
Valid: test/command output, the review ledger (`project.review_ledger`) or the reviewer's report, bead IDs, spec/plan paths. Never: self-assessment or summaries.

## Approvals
Get explicit user confirmation in the harness before each action below, and record it where the table says before acting.

| Action | Recorded as |
|---|---|
| Approve a plan | `gin record plan-approved` |
| Production-impacting parallel work | bead notes (`gin task update <id> --notes`) |
| Skip a worktree that `project.worktree` asks for, or work on an unrelated branch | bead notes |
| Change the execution strategy or scope | bead notes, and the plan when it changes |
| Create a pull request | the PR link in the handoff |
| Merge into the base branch | the merge commit in the handoff |
| Force-push (only when the user asks) | the handoff |
| Discard work (the user types `discard`) | the handoff |

## Context
Load only the requirement, file scope, and validation intent. Look up symbols, tests, and knowledge on demand: `codegraph explore "<query>"` when `.codegraph/` exists, else grep/read. Build an artifact from `gin specs template <name>` when one exists; never invent its structure.

## Git
Commit only on a feature or worktree branch, never on `main`/`master`. `discuss` and `plan` commit on `feat/<topic>` (`<topic>` from `.planning/specs/<date>-<topic>-design.md`); SDD and team modes use their own `spec/...` branch. `quick` commits on the current feature branch, or on a new `quick/<slug>` from `main`/`master`, pushed only in team mode. `execute` pushes a lane branch only in team mode.

## Handoff
End the stage's last message with one line, `Next: /clear, then <command>`: the next stage's command, as the `gin prime` card shows it once the stage has recorded its gate, if it records one; `Next: /clear` if none. A message that waits for the user's review, confirmation, or answer is not the last message and ends without it. Invoked by the `gin` skill, a stage prints no `Next:` line and returns to it.
