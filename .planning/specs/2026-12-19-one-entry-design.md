# One entry command

Epic: gin-workflow-one-entry
Kind: capability
Points: 8 (one router skill, the plan hand-over to a subagent, the execute loop with its setting, the stops at pull request gates in team mode, visibility settings on 18 skills, docs in two languages; same size as gin-workflow-cli-orchestrate = 8)
Status: draft for user review.

## Goal and scope

A feature starts with one command and asks three decisions: confirm the spec, approve the plan, choose how to ship.

Today the user types four stage commands for a feature (`/gin:discuss`, `/gin:plan`, `/gin:execute`, "repeat `/gin:execute` until all tracks are done", `/gin:ship`; `docs/getting-started.md`, "Feature workflow"), and each stage ends with `Next: /clear, then <command>` (`plugins/gin-workflow/src/references/stage-contract.md`, Handoff). `/gin:workflow` routes to one stage and stops (`plugins/gin-workflow/src/skills/workflow/SKILL.md`, "Never invoke a second stage"). Every one of the 29 skills sits in the `/` menu, and the model sees the description of each.

Platform check: Claude Code gives a skill two visibility settings, `user-invocable: false` (hidden from the `/` menu, the model can still invoke it) and `disable-model-invocation: true` (only the user can invoke it, and its description leaves the model's context). Claude Code cannot clear its own context, but a subagent starts with a fresh one and returns only its result. `/gin:execute` already runs the Claude Code workflow `run-tracks`. This epic writes the glue to those features.

In scope:
- A new skill `gin`: `/gin <request>` sizes the work with `gin quick-check` and routes to `quick` or `discuss`; `/gin <epic-id | workflow-id>` and `/gin` alone continue a workflow.
- A confirmed spec hands over to plan: a subagent with a fresh context drafts the plan; the main session asks for approval.
- An approved plan runs `gin orchestrate`, then execute, wave after wave, and stops at the ship options. `project.auto_execute: false` stops after orchestrate instead.
- In team mode `/gin` stops at each gate that a pull request proves and continues once `gin team check` passes.
- Seven helper skills leave the `/` menu; eleven setup and one-off skills stop loading by themselves.
- Getting started and its use cases are rewritten around `/gin`.

Out of scope:
- Removing the stage commands: every `/gin:<stage>` stays and behaves as today when typed.
- Changes to the team approval policies (`team.approvals`).
- The `/gin` skill and the visibility settings on the Codex, OpenCode, Copilot, and Antigravity builds (roadmap constraint "Claude Code only").
- Changes to the `Next:` line of the `gin prime` card and to the JSON of `gin state` and `gin prime`.

Confirmed summary of the epic's comments: all five dependencies shipped. `gin-workflow-context-boundaries` gave the `gin prime` card, shown at every start, clear, resume, and compaction, and the `Next: /clear, then <command>` hand-off line; moving to the next stage without a typed command was left to this epic. `gin-workflow-cli-orchestrate` made plan approval run `gin orchestrate` outside team mode; in team mode `/gin:orchestrate` stays a typed stage and removing that step was left to this epic (its D-3). `gin-workflow-cli-ship` gave `gin ship` with the options merge, pr, keep, and discard; the router that stops at those options is this epic. `gin-workflow-stage-brief` freed room in the stage chains (plan 7,927, discuss 7,671, ship 4,121, workflow 1,645 characters of 12,000). `gin-workflow-execute-workflow` made `/gin:execute` without arguments run the workflow `run-tracks`; starting execution from plan approval was left to this epic, which also decides the brief's open question 3.

Comments considered: 6, latest 2026-12-07T10:17:04Z

## Requirements

### Entry
1. A new skill `plugins/gin-workflow/src/skills/gin/SKILL.md`, shipped in the Claude Code build only. It chooses the next step and invokes that stage's skill; every stage rule stays in its stage skill.
2. `/gin <request>`, where the text is not a workflow or epic id, is a new request. The router has `gin:agent-researcher` (at `low`) estimate the changed files and the modules they touch, then runs `gin quick-check --changed-files N --modules M --format json`:
   - `allowed`: invoke the `quick` skill with the request. Quick restates and confirms it as today.
   - `escalate` or `refused`: invoke the `discuss` skill with the request.
   - exit 2: report the error and stop.
3. `/gin <epic-id | workflow-id>` continues that workflow. A roadmap epic with no confirmed spec starts `discuss <epic-id>`.
4. `/gin` alone continues the workflow the `gin prime` card shows for this session or folder. With none, the router asks what to build.
5. A new request while another workflow is open starts the new one and names the open workflow's id in one line.

### Loop
6. The router reads `gin state --format json [--workflow-id ID]` and acts on its `stage` and `decision`, then reads it again after each step, until it reaches a stop:
   - `discuss`: invoke the `discuss` skill. The user confirms the spec (decision 1) and the stage records `requirement_confirmed`.
   - `plan`: see requirements 8 to 10.
   - `orchestrate`: invoke the `orchestrate` skill (team mode, or a plan approved with `/gin:plan` and not yet orchestrated).
   - `execute`: see requirements 11 and 12.
   - `ship`: invoke the `ship` skill, which shows `gin ship check` and the options (decision 3) and runs the approved option as today.
   - `hold` or blocked: report the gate table and remedies as `/gin:workflow` does, and stop.
   - `complete`: report it and stop.
7. A stage skill run under `/gin` returns to the router instead of ending with its hand-off line: one sentence in the Handoff section of `plugins/gin-workflow/src/references/stage-contract.md`. Typed `/gin:<stage>` commands are unchanged. Every stop of the router ends with `Next: /clear, then /gin`, except a stop at the ship options, which waits for the user's choice.

### Plan hand-over
8. When `requirement_confirmed` is satisfied and `plan_approved` is not, the router starts a subagent with a fresh context that runs steps 1 to 9 of the `plan` skill: it writes the plan, self-reviews it, and runs `gin orchestrate --plan <path> --workflow-id <id> --check` until it reports no finding. It returns the plan path, a summary of the tracks (title, provider role, model, effort, dependencies), the approvals that step 10 lists as due, and its open questions.
9. When the subagent returns open questions, the main session asks the user and starts the subagent again with the answers and the plan path. When it returns no plan, the router reports why, records nothing, and stops.
10. The main session shows the summary and asks for approval (decision 2), with the approvals that are due. Then it runs step 10 of the `plan` skill: `gin record plan-approved` and, outside team mode, `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`.

### Execute
11. A setting `project.auto_execute` (bool, default `true`), read through the project config like `project.qa_check`. With `true`, after orchestration the router invokes the `execute` skill without track ids, which runs the workflow `run-tracks` (or the in-session loop where workflows are unavailable). With `false`, the router stops after orchestration. The setting affects only `/gin`; typed `/gin:plan` and `/gin:execute` are unchanged.
12. After a run, the router runs execute again while every track of the run ended `approved` and new tracks are ready. It stops and reports when a track ended `needs_clarification` (with its question), `changes_requested`, `failed`, or `blocked`, or when only tracks labelled `human-gate` remain. When `implementation_complete` is satisfied, it goes to ship.

### Team mode
13. When `team.approvals` has a policy for `requirement_confirmed`, `plan_approved`, or `ship`, the stage opens its pull request as today (spec on `spec/<topic>`, plan on `plan/<topic>`, a lane at ship), and the router reports the pull request URL and stops.
14. The next `/gin` runs `gin team check --gate <gate> <url> --workflow-id <id>`:
    - exit 0: record the gate with `--evidence <url>` (for `ship`: continue the ship skill's merge and `gin ship close` steps) and continue the loop.
    - exit 1: report the missing approvals and stop.
    - exit 2: report the identity or host problem and stop.
15. In team mode the plan hand-over (requirements 8 to 10) ends with the plan pull request instead of `gin orchestrate`; once `plan_approved` is recorded, the router invokes the `orchestrate` skill, which also runs `team sync`. Execute keeps the lane rules of the `team` skill (`team deps`, `team ready`, `team claim`). The rules for a member without a technical role (business questions only, `TQ-<n>`) stay.

### Skill visibility
16. In the Claude Code build:
    - `user-invocable: false` on the seven helper skills: `debugging`, `parallel-agents`, `worktrees`, `review-response`, `sdd`, `team`, `qa-track`.
    - `disable-model-invocation: true` on the eleven setup and one-off skills: `setup`, `team-setup`, `beads-migration`, `migrate-specs`, `roadmap`, `allocate`, `milestone-close`, `retro`, `schedule`, `tech-doc`, `explain`.
    - The nine stage skills, `gin`, `learn`, and `write-doc` keep both defaults, because the router or the model invokes them.
17. `install.sh` removes the two keys from the skills of every other harness build, as it removes `effort` there today.
18. `plugins/gin-workflow/src/skills/migrate-specs/SKILL.md:14` ("run the `tech-doc` skill first") becomes a stop that names `/gin:tech-doc`, because the model can no longer invoke `tech-doc`.

### Docs
19. `docs/getting-started.md` and `docs/getting-started.vi.md` show the feature workflow as `/gin <request>` and its three decisions. Their "Feature workflow" and "Shortcuts" sections become use cases: a new feature, a small change, continuing after a break, and a team member at a pull request gate. The typed stage commands move to a section of their own.
20. `docs/guides/claude-workflow.md` and its `.vi.md`, `docs/concepts/lifecycle.md` (the router), `docs/reference/config.md` (`project.auto_execute`), and the quick start of `README.md` describe `/gin`.

## User Stories

### US-1: Start a feature with one command
As a developer, I want to type `/gin <request>` and answer only three decisions, so that I do not drive each stage by hand.

Acceptance criteria:
- `/gin <request>` for a change that `gin quick-check` sizes as `escalate` starts the `discuss` stage with that request.
- After the user confirms the spec, the plan is drafted and shown for approval with no typed command.
- After the user approves the plan, the epic and tracks exist (`gin state` shows `orchestration_ready` satisfied) and execution starts with no typed command.
- When every track is closed, the ship options are shown with no typed command.
- From `/gin <request>` to the ship options, the user is asked to decide exactly three times (spec, plan, ship option), plus the clarifying questions of discuss and any question a track raises.

### US-2: Small changes take the fast path
As a developer, I want `/gin` to send a small change to `quick`, so that a two-file fix does not get a spec and a plan.

Acceptance criteria:
- `/gin <request>` for a change that `gin quick-check` returns as `allowed` runs the `quick` skill, which restates the change and asks for confirmation.
- With `settings.rigor: strict` and no `requirement_confirmed` waiver, `quick-check` returns `refused` and the request goes to `discuss`.

### US-3: Continue where I stopped
As a developer, I want `/gin` alone to continue my workflow after a break, a `/clear`, or a stop, so that I do not need to know which stage comes next.

Acceptance criteria:
- `/gin` with a bound workflow at `plan` starts the plan hand-over; at `execute` it starts execute; at `ship` it shows the ship options.
- `/gin <epic-id>` for a roadmap epic with no confirmed spec starts `discuss <epic-id>`.
- `/gin` with no bound workflow asks what to build.
- Every stop of the router before the ship options ends with `Next: /clear, then /gin`.

### US-4: Plan drafted in a fresh context
As a developer, I want the plan drafted outside the discuss conversation, so that planning starts from the spec and not from the whole discussion.

Acceptance criteria:
- The plan is written by a subagent; the main session receives the plan path and a summary of its tracks, not the drafting transcript.
- The plan shown for approval passes `gin orchestrate --check` with no finding.
- An open question of the subagent is asked in the main session, and the plan is redrafted with the answer.
- When the subagent returns no plan, no gate is recorded and the stop names the reason.

### US-5: Execution runs until a person is needed
As a developer, I want execution to run wave after wave after plan approval, so that I return only for a question or for the ship options.

Acceptance criteria:
- With `project.auto_execute` unset, execution starts after orchestration.
- When the tracks of a run are all `approved` and dependent tracks became ready, the next run starts with no typed command.
- When a track ends `needs_clarification`, `changes_requested`, `failed`, or `blocked`, the router stops and reports that track and its question or reason.
- When only `human-gate` tracks remain, the router stops and names them.
- With `project.auto_execute: false`, the router stops after orchestration with `Next: /clear, then /gin`.
- `project.auto_execute` with a value that is not a bool is refused by the config check.

### US-6: Team member at a pull request gate
As a team member, I want `/gin` to stop while a pull request waits for approval and to continue once it is approved, so that the team's gates still hold.

Acceptance criteria:
- With a `team.approvals.requirement_confirmed` policy, `/gin` stops after the spec pull request is opened and shows its URL.
- The next `/gin` runs `gin team check` for that gate; on exit 0 the gate is recorded with the pull request URL and planning starts.
- On exit 1, the missing approvals are shown, no gate is recorded, and the router stops.
- With a `team.approvals.plan_approved` policy, `/gin` stops after the plan pull request is opened; after the check passes, the `orchestrate` skill runs, including `team sync`.
- With a `team.approvals.ship` policy, `/gin` stops after `gin ship pr`; after `gin team check --gate ship` passes, the ship skill's merge and close steps continue.

### US-7: A shorter menu
As a developer, I want the `/` menu to list the commands I type, so that helper skills do not crowd it.

Acceptance criteria:
- In the Claude Code build, the seven helper skills of requirement 16 are not in the `/` menu, and a stage that uses one (for example `execute` with `worktrees`) still loads it.
- The eleven setup and one-off skills of requirement 16 are in the `/` menu and run when typed, and the model does not invoke them on its own.
- The skills of the other harness builds carry neither key.

## Errors and compatibility

- The stage commands, `/gin:workflow`, the `Next:` line of `gin prime`, and the JSON of `gin state` and `gin prime` do not change. gin-console needs no change.
- `project.auto_execute` is a new key with a default; existing configs stay valid.
- `quick-check` exit 2, a subagent that returns no plan, and a `gin team check` exit 2 each stop the router with the reason; no gate is recorded on any of them.
- Gates, evidence, and approvals do not change. A merge, a pull request, or a force-push still needs explicit approval inside the stage that does it.
- Where workflows are disabled (`disableWorkflows`), execute uses its in-session loop, as today.
- Command name: Claude Code documents a plugin skill as `/<plugin>:<skill>`, so the documented form is `/gin:gin`; the skills page also says a bare name invokes a skill "unless another command already uses that name". A manual check before release decides whether the docs say `/gin` or `/gin:gin` (see Assumptions).

## Testing

- `tests/workflow_core/test_token_budget.py`: `gin` joins `STAGES` with the 12,000 cap; every chain stays within its cap after the sentence added to `stage-contract.md`.
- `tests/workflow_core/test_harness_packaging.py`: the Claude Code build contains `skills/gin`; no other build does; the seven and eleven skills of requirement 16 carry their key in the Claude Code build; no other build carries either key.
- Config tests: `project.auto_execute` defaults to `true` and a non-bool value is refused.
- `test_docs_coverage` and the `tests/workflow_core/test_retired_*_sweep.py` sweeps pass.
- Manual, on Claude Code, recorded in the ship note:
  - `/gin` typed bare, with gin installed by `install.sh` and by the marketplace.
  - A small change through `quick`, and a feature from `/gin <request>` to the ship options with exactly three decisions.
  - `project.auto_execute: false`.
  - A stop on a track that ends `needs_clarification`, and `/gin` after it.
  - Team mode on the team's project before the release that carries this epic (roadmap constraint).

## Assumptions

- **A-1. Command name.** The skill is `skills/gin`. If the manual check shows that bare `/gin` does not run it, the docs say `/gin:gin`; no rename and no personal skill outside the plugin.
- **A-2. Use cases.** No use-case page exists; "use cases" are the rewritten "Feature workflow" and "Shortcuts" sections of getting started (requirement 19).
- **A-3. How the plan subagent runs.** The plan decides whether the router starts it with the Agent tool and the plan skill's steps or with a forked skill (`context: fork`), and which agent and route it uses; requirements 8 to 10 hold either way.
- **A-4. Pull request URL at a team gate.** The router finds the waiting pull request the same way the `gin prime` card does in team mode; the plan names the call.
- **A-5. Visibility lists.** The seven and eleven skills are those of requirement 16; `learn` and `write-doc` stay visible to the model because it loads them from context, not from a typed command.

## Open Technical Questions
