---
name: orchestrate
description: Mirror one approved plan into Beads tracks, resolve routes, and prepare an isolated workspace.
---

## Before you start
1. If `.agent-workflow/generated/effective-config.yaml` does not exist in the main checkout (the parent of `git rev-parse --path-format=absolute --git-common-dir`; linked worktrees have none), stop: tell the user to run `/setup` once and do nothing else. (`capabilities: {}` is a valid config.)
2. Read [references/stage-contract.md](../../references/stage-contract.md) now: it defines the gate CLI, valid evidence, approval, and git rules this stage relies on.

# Orchestrate

Run one command that turns an approved plan into Beads tracks, routes, dependencies, worktrees, and the `orchestration_ready` gate. Beads is the only source of status, ownership, readiness, dependencies, blockers, and closure.

## Steps

1. Run `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`. With `project.team.enabled` and `team.beads_sync`, run `gin team sync` before and after it; team mode follows the `team` skill and `references/lanes.md`, and `project.layout: sdd` follows the `sdd` skill.
2. Exit 1: show every diagnostic, fix what the configuration or the plan allows without changing scope, and run it again. Never create beads by hand. Exit 2: report the cause and stop.
3. Ask for approval, and record it in the bead notes (stage-contract Approvals), before production-impacting parallel work, before a change of execution strategy, and before skipping a worktree that `project.worktree` asks for (`--no-worktrees`).

## Exit

Return `orchestration_ready`. Do not begin execution.

Show verbatim the text of `gin goal --workflow-id <workflow>` that the command printed, then end with its `Next: /clear, then /gin:execute <id-1> <id-2>` line.
