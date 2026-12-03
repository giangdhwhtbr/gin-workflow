---
name: workflow
description: Route current durable state to exactly one guarded lifecycle stage, or diagnose a held workflow.
effort: medium
allowed-tools: Bash(gin stage *)
---

!`gin stage workflow || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage workflow` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Workflow

Evaluate state and invoke one stage only.

## Routing
1. Run `gin state --format json [--workflow-id ID]`. It replays the persisted event stream, applies waivers, and returns the stage, decision, gates, evidence, and remedies.
2. Gates are evaluated in order: `requirement_confirmed`, `plan_approved`, `orchestration_ready`, `implementation_complete`, `shipped`. Each is `satisfied`, `waived`, `unmet`, or `unknown`. An `unknown` gate means the task tracker or event log could not be read; apply the remedy and never waive that gate with `unblock`. Blocked state routes to `progress`.
3. Keep the returned stage, decision, evidence, and remedies, then invoke exactly that stage's skill with a fresh context limited to that stage, and stop.

Never invoke a second stage based on the first stage's result, never loop.

## Held or blocked workflows
- Inspect: `gin state` (gate table, decision, evidence, remedies).
- Waive a gate: `gin unblock --gate GATE --reason TEXT --actor ID [--follow-up TASK_ID]`. The safety gate `review_approved` requires `--follow-up`; `implementation_complete` and `shipped` cannot be waived.
- Clear a blocker: `gin unblock --clear-blocker --reason TEXT --actor ID` (audited `blocker.cleared` event).
