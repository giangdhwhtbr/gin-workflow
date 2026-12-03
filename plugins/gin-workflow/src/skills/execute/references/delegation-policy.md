# Delegation Policy

Each plan track delegates implementation through `gin routes dispatch --workflow-id <w> --task-id <id> --json`. The dispatcher yields the assigned provider, model, and effort from the assignment manifest.

Each worker receives a bounded context: track text, file scope, rules output, worktree path, `Reads:` checkouts, validation commands, task ID, workflow ID, and retry identity. Model names, parent conversation context, and secrets are not worker inputs.

A `gin:developer` subagent reports one status: `done`, `needs_clarification`, `failed`, or `blocked`. The fields of the result are in the result contract. One task claim and one isolated worktree per worker. A requested route is never lowered; escalation only moves up.
