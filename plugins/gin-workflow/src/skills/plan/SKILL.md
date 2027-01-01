---
name: plan
description: Turn a confirmed requirement into a durable, Beads-ready implementation plan with routed tracks.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage plan || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage plan` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Plan

This ends with an approved plan that an engineer with zero context could execute: decisions, exact files, interfaces, and named tests. DRY, YAGNI, TDD.

## Steps

1. Require `requirement_confirmed` (`gin state`), then settle what the spec leaves open:
   - Unclear objectives, constraints, non-goals, or success criteria: stop and return to `discuss`. Independent subsystems in one spec: propose one plan per subsystem.
   - An `Epic:` line: run `gin task comments <epic> --json` and take the comments, other than `[gin learn]`, `[gin batch]`, `[gin correction]`, and the `spec-*` and `plan-*` questions and answers, with a `created_at` after the timestamp on the spec's `Comments considered:` line (all of them without that line). With any, summarise the description and those comments in time order and ask whether to continue or return to `/gin:discuss <epic>`. An epic with a plan in `.planning/worktrees/<id>` starts from that plan. Write nothing to the spec or the bead for them except `[gin learn]` per `learn`. The markdown backend has no comments: say so.
   - A `- TQ-<n>:` line under `## Open Technical Questions` of the design doc (the spec in the legacy layout) without an indented `Decision:` line: ask the user about each in turn (one per message, 2–3 options, your recommendation first), write `Decision: <answer>` under it, and carry the decisions into Approach Options and the Recommended Approach. Commit these edits with the plan; `record plan-approved` refuses while a question is open.
2. Save to `.planning/plans/YYYY-MM-DD-<feature>.md` in the format of [plan-schema.md](plan-schema.md). Start with Goal, Architecture, Tech Stack, and **Global Constraints** (verbatim from the spec). Commit the plan on the spec's `feat/<topic>` branch.
3. Map files first: each file one responsibility.
4. Size tracks: the smallest unit with its own test cycle that a reviewer could reject on its own. Fold setup, config, and docs into the track that needs them.
5. Give each track Metadata (dependencies, `Provider role:`, `Model:`, `Effort:` [omitted when the catalog lists no efforts], `Why:`, and `Human gate:` when a person must act: credentials, production access, a manual or third-party approval), Files (with line ranges), and `Decisions`, `Interfaces`, and `Tests` as the schema shows; code only for an exact signature, schema, or migration. A track whose `Model:` is the catalog's first model also has a `Steps` block. When the epic's roadmap entry has `Tracks:`, start from it and give each track its `Area:`.
6. Choose `Model:` and `Effort:` from the main harness catalog with the schema's Route Rubric, and explain it in `Why:`. With unclear requirements, ask or return to `discuss`. Look up code and check behavior as the brief's mode rules say; `gin:agent-researcher` takes its route from the rubric. Declare `execution_strategy` as in the schema.
7. **No placeholders**: no TBD/TODO, "add error handling", "write tests for the above", "similar to Task N", or undefined names.
8. Self-review against the spec: every requirement maps to a track, names and signatures agree across tracks, business concepts use the `confirmed` English terms of `11-GLOSSARY.md` when the codebase docs folder has one, and with the SDD layout every REQ with case work is on the `Requirements:` line of a track with `Provider role: qa` (the "Plan coverage" section of the `qa-track` skill's `session.md`). Fix inline.
9. Run `gin orchestrate --plan <path> --workflow-id <id> --check` and fix every finding before asking for approval; it covers each track's provider role, `Model:`, and `Effort:`.
10. Ask for explicit approval (the brief's Approvals), outside team mode with each due: production-impacting parallel work, a change of execution strategy, skipping a worktree `project.worktree` asks for. Then `gin record plan-approved --evidence <plan-path> --actor <user-id> --workflow-id <id>` (the spec's `Epic:` or `Workflow:` id) and, outside team mode, `gin orchestrate --plan <path> --workflow-id <id> --actor <id>` (`--no-worktrees` when the skip was approved). Record the approvals in the epic's notes (`gin task update <epic> --notes`).

## Exit

Return `plan_approved`. Do not begin execution. When `gin orchestrate` ran, show its goal verbatim and, unless the `gin` skill invoked this stage, its `Next:` line.
