# gin orchestrate: an approved plan becomes tracked work in one command

**Context**
Epic `gin-workflow-cli-orchestrate` (2026-11-29, spec `.planning/specs/2026-11-29-cli-orchestrate-design.md`). `/gin:orchestrate` was a skill of 8 steps and 6,053 characters: the model read the plan, created each track bead, wrote a routes file, resolved routes, added dependencies, created worktrees, and recorded the gate, one request per step. No Claude Code feature turns a plan file into tracker items with dependencies.

**Decision/Solution**
- `workflow_core/orchestrate.py` holds `gin orchestrate --plan PATH [--workflow-id] [--actor] [--check] [--no-worktrees] [--repository] [--format]`. Phase 1 checks everything and writes nothing (`--check` stops there); phase 2 creates the epic, track beads, dependencies, routes, and worktrees; phase 3 records `orchestration_ready` through `lifecycle_cli.record_gate`. Every diagnostic of a run is reported at once; exit 1 for findings, exit 2 for usage, identity, or host problems.
- `workflow_core/plan_reader.py` reads the plan lines `plan_tracks` does not (`Dependencies`, `Provider role`, `Model`, `Effort`, `Why`, `Human gate`, `Acceptance criteria`, `Requirements`, `execution_strategy`), in the spellings existing plans use, including multi-line values. `plan_tracks` is unchanged. Since `gin-workflow-lean-plans` it also reads the `Decisions`, `Interfaces`, `Tests`, and `Steps` blocks and reports `TrackSpec.steps`, which `--check` uses for the weakest-model warning ([lean-plans.md](lean-plans.md)).
- A re-run is idempotent: an existing track bead is found by its `Plan: <path>, Track <n>` description line, which the command appends when a project override of `task.md` drops it. A re-run never updates, closes, or deletes a bead, except that a lane plan run closes its lane bead; a difference from the plan is a warning.
- Outside team mode the plan stage runs the command right after `plan-approved` and asks the three approvals (production-impacting parallel work, a change of execution strategy, skipping a worktree) together with plan approval; docs show four typed stages. Team mode keeps `/gin:orchestrate` typed, with the command as its body, and `gin team sync` stays a skill step (removing the typed stage is `gin-workflow-one-entry`).
- Workspace: the session binds to `--repository` or the cwd, not the workspace root. The parent's `feat/<topic>` is pushed only when it contains `origin/<default>`; the parent base is `origin/HEAD`, else `origin/main`, else `origin/master`, else an error naming `git remote set-head origin -a`. `--no-worktrees` does not skip child worktrees. With SDD, `<topic>` is the change folder name and tracks get `req:` labels.
- Team mode: lane beads are matched by their `Plan:`/`Lane:` lines, not their title; the owner filter applies to lane beads too; `external:` beads are created without a parent.
- Since `gin-workflow-60uw` (2026-12-24, GitHub #68), phase 1 also reports `gin-qa` case work that no qa track owns, in the SDD layout only ([qa-lifecycle](qa-lifecycle.md)).

**Consequences**
- The orchestrate skill is 1,931 characters (was 6,053); the plan skill 5,520 (was 5,611), and the plan chain had 24 characters free before this epic.
- `gin record orchestration-ready` still does not require `plan_approved`; only `gin orchestrate` checks it (`--check` skips that finding).
- The router still returns the stage `orchestrate` while the gate is unmet, so `gin state` JSON is unchanged for gin-console.
- Open: the ship skill chain has 2 characters free (review S3 of track 5); one out-of-scope plan reader minor went to a follow-up bug bead (track 1 review).

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/{orchestrate,plan_reader,lifecycle_cli,cli}.py`, `plugins/gin-workflow/src/skills/{orchestrate,plan}/SKILL.md`, `skills/team/references/lanes.md`
- Tests: `tests/workflow_core/test_orchestrate.py`, `test_orchestrate_team.py`, `test_orchestrate_modes.py`, `test_plan_reader.py`, `test_skill_routing.py`, `test_token_budget.py`, `test_harness_packaging.py`
- Docs: `docs/reference/cli.md` (`gin orchestrate`), `docs/concepts/lifecycle.md`, `docs/concepts/providers.md`
- Spec and plan: `.planning/specs/2026-11-29-cli-orchestrate-design.md`, `.planning/plans/2026-11-29-cli-orchestrate.md`
- Beads: `gin-workflow-cli-orchestrate` and tracks `.1` to `.6`
- Related: [gin-ship-cli](gin-ship-cli.md), [team-lane-plans](team-lane-plans.md), [workspace](workspace.md), [roadmap-delivery-pipeline](roadmap-delivery-pipeline.md)

**Scope**
The `gin orchestrate` command, the plan reader, the thin orchestrate skill, and the plan stage hand-over in every mode.
