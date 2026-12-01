---
name: orchestrate
description: Mirror one approved plan into Beads tracks, resolve routes, and prepare an isolated workspace.
allowed-tools: Bash(gin stage *)
---

!`gin stage orchestrate || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage orchestrate` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Orchestrate

Run one command that turns an approved plan into Beads tracks, routes, dependencies, worktrees, and the `orchestration_ready` gate. Beads is the only source of status, ownership, readiness, dependencies, blockers, and closure.

## Steps

1. Ask for approval before production-impacting parallel work, a change of execution strategy, and skipping a worktree that `project.worktree` asks for. Record each in the epic's notes (the brief's Approvals) once the command has created it.
2. Run `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`, adding `--no-worktrees` when the skip was approved. In team mode (`project.team.enabled`) omit `--actor`; with `team.beads_sync`, run `gin team sync` before and after it. Team mode follows the `team` skill and `references/lanes.md`; `project.layout: sdd` follows the `sdd` skill.
3. Exit 1: show every diagnostic, fix what the configuration or the plan allows without changing scope, and run it again. Never create beads by hand. Exit 2: report the cause and stop.

## Exit

Return `orchestration_ready` (a lane plan run records no gate). Do not begin execution.

Show verbatim the text of `gin goal --workflow-id <workflow>` that the command printed, suggest auto mode, then end with its `Next: /clear, then /gin:execute <id-1> <id-2>` line.
