# One entry command

Epic: gin-workflow-one-entry
Kind: capability
Points: 8 (one router skill, the plan hand-over to a subagent, the execute loop with its setting, the stops at pull request gates in team mode, visibility settings on 18 skills, docs in two languages; same size as gin-workflow-cli-orchestrate = 8)
Status: draft for user review.

## Goal and scope

A feature starts with one command and asks three decisions: confirm the spec, approve the plan, choose how to ship.

Today the user types four stage commands for a feature (`/gin:discuss`, `/gin:plan`, `/gin:execute`, "repeat `/gin:execute` until all tracks are done", `/gin:ship`; `docs/getting-started.md`, "Feature workflow"), and each stage ends with `Next: /clear, then <command>` (`plugins/gin-workflow/src/references/stage-contract.md`, Handoff). `/gin:workflow` routes to one stage and stops (`plugins/gin-workflow/src/skills/workflow/SKILL.md`, "Never invoke a second stage"). `/gin:execute` without track ids already repeats its runs until no track is ready (`plugins/gin-workflow/src/skills/execute/workflow.md`); the getting-started text is older than that. Every one of the 29 skills sits in the `/` menu, and the model sees the description of each.

Platform check: Claude Code gives a skill two visibility settings, `user-invocable: false` (hidden from the `/` menu, the model can still invoke it) and `disable-model-invocation: true` (only the user can invoke it, and its description leaves the model's context). Claude Code cannot clear its own context, but a subagent starts with a fresh one and returns only its result. `/gin:execute` already runs the Claude Code workflow `run-tracks`. This epic writes the glue to those features. Checked on Claude Code 2.1.339 on 2026-12-20, in a headless run with a test plugin loaded by `--plugin-dir`: a bare `/<name>` runs the plugin skill of that name, and with `disable-model-invocation: true` the Skill tool refuses the model while the typed command still runs.

In scope:
- A new skill `gin`: `/gin <request>` sizes the work with `gin quick-check` and routes to `quick` or `discuss`; `/gin <epic-id | workflow-id>` and `/gin` alone continue a workflow.
- `gin stage gin` prints the router's brief: the workflow bound to the session, its state, and in team mode the router's team rules.
- A confirmed spec hands over to plan: a subagent with a fresh context drafts the plan; the main session asks for approval.
- An approved plan runs `gin orchestrate`, then execute, wave after wave, and stops at the ship options. `project.auto_execute: false` stops after orchestrate instead.
- In team mode `/gin` stops at each gate that a pull request proves and continues once `gin team check` passes. It also stops at three steps that stay with the member: choosing a lane, planning a lane, and shipping a lane.
- Seven helper skills leave the `/` menu; eleven setup and one-off skills stop loading by themselves.
- Getting started and its use cases are rewritten around `/gin`.

Out of scope:
- Removing the stage commands: every `/gin:<stage>` stays and behaves as today when typed.
- Changes to the team approval policies (`team.approvals`).
- In team mode: choosing a lane (`gin team claim`), planning a lane that its owner plans (`/gin:plan`), and shipping a lane while other lanes are open (`/gin:ship`). The router stops and names the command (requirement 15).
- The `/gin` skill and the visibility settings on the Codex, OpenCode, Copilot, and Antigravity builds (roadmap constraint "Claude Code only").
- Changes to the `Next:` line of the `gin prime` card. In the JSON of `gin state` and `gin prime` no key is renamed or removed; `gin state` gains `project.auto_execute`.

Confirmed summary of the epic's comments: all five dependencies shipped. `gin-workflow-context-boundaries` gave the `gin prime` card, shown at every start, clear, resume, and compaction, and the `Next: /clear, then <command>` hand-off line; moving to the next stage without a typed command was left to this epic. `gin-workflow-cli-orchestrate` made plan approval run `gin orchestrate` outside team mode; in team mode `/gin:orchestrate` stays a typed stage and removing that step was left to this epic (its D-3). `gin-workflow-cli-ship` gave `gin ship` with the options merge, pr, keep, and discard; the router that stops at those options is this epic. `gin-workflow-stage-brief` freed room in the stage chains (plan 7,927, discuss 7,671, ship 4,121, workflow 1,645 characters of 12,000). `gin-workflow-execute-workflow` made `/gin:execute` without arguments run the workflow `run-tracks`; starting execution from plan approval was left to this epic, which also decides the brief's open question 3.

Comments considered: 6, latest 2026-12-07T10:17:04Z

## Requirements

### Entry
1. A new skill `plugins/gin-workflow/src/skills/gin/SKILL.md`, shipped in the Claude Code build only. It chooses the next step and invokes that stage's skill; every stage rule stays in its stage skill.
   - Its head inlines `gin stage gin`, as every stage skill inlines its brief. `gin stage gin [--workflow-id ID]` prints the router's brief: the workflow bound to the session or folder, its stage, decision, and gates, the project values `team` and `auto_execute`, the stage-contract sections the router needs, and in team mode the router's team rules (`plugins/gin-workflow/src/templates/stage/gin.team.md`). The skill file itself names no team setting.
   - The router passes the brief's workflow id as `--workflow-id` to every `gin state` call: without it, `gin state` does not follow the binding.
2. `/gin <request>`, where the text is not a workflow or epic id, is a new request. The router has `gin:agent-researcher` (at `low`) estimate the changed files and the modules they touch, then runs `gin quick-check --changed-files N --modules M --format json`:
   - `allowed`: invoke the `quick` skill with the request. Quick restates and confirms it as today.
   - `escalate` or `refused`: invoke the `discuss` skill with the request.
   - exit 2: report the error and stop.
   - Quick keeps its own estimate and `quick-check` (its steps 2 and 6); the router's estimate only chooses the route. When quick stops on `escalate` or `refused`, the router invokes the `discuss` skill with the request.
3. `/gin <epic-id | workflow-id>` continues that workflow. A roadmap epic with no confirmed spec starts `discuss <epic-id>`. One word is read as an id. An id that no workflow, epic, or bead has is reported, and nothing starts. A bead that is not an epic (a track or a standalone bead) is refused with a pointer to `/gin:execute <bead>`. A pull request URL is the proof of a team gate (requirement 14).
4. `/gin` alone continues the workflow its brief shows, which is the one the `gin prime` card shows for this session or folder. With none, the router asks what to build.
5. A new request while another workflow is open starts the new one and names the open workflow's id in one line.

### Loop
6. The router acts on the `stage` and `decision` of its brief, then reads `gin state --format json --workflow-id <id>` again after each step, until it reaches a stop:
   - `discuss`: invoke the `discuss` skill. The user confirms the spec (decision 1) and the stage records `requirement_confirmed`.
   - `plan`: see requirements 8 to 10.
   - `orchestrate`: invoke the `orchestrate` skill (team mode, or a plan approved with `/gin:plan` and not yet orchestrated).
   - `execute`: see requirements 11 and 12.
   - `ship`: invoke the `ship` skill, which shows `gin ship check` and the options (decision 3) and runs the approved option as today.
   - decision `hold` (a held or blocked workflow; the stage is then `progress`): report the gate table and remedies as `/gin:workflow` does, and stop.
   - decision `complete`: report it and stop.
   - No progress: the router invokes a stage again only after progress, which is a gate that changed or, for execute, a track that closed or an answer recorded for a track's question. Without progress it stops and reports what the stage reported.
7. A stage skill run under `/gin` returns to the router instead of ending with its hand-off line: one sentence in the Handoff section of `plugins/gin-workflow/src/references/stage-contract.md`, short enough for every brief to stay under its cap (the solo `execute` brief has 148 characters left). The sentences of the stage skills that forbid invoking the next stage stay: under `/gin` the router invokes it, not the stage. Typed `/gin:<stage>` commands are unchanged. Every stop of the router ends with `Next: /clear, then /gin`, except a stop that waits for the user (a question, the ship options), a stop at a spec or plan pull request (requirement 13), and a stop at `complete`, which ends with `Next: /clear`.

### Plan hand-over
8. When `requirement_confirmed` is satisfied and `plan_approved` is not, the router starts a subagent with a fresh context that runs steps 1 to 9 of the `plan` skill: it writes the plan, self-reviews it, and runs `gin orchestrate --plan <path> --workflow-id <id> --check` until it reports no finding. It returns the plan path, a summary of the tracks (title, provider role, model, effort, dependencies), the approvals that step 10 lists as due, and its open questions. The subagent asks the user nothing: what step 1 asks the user (new epic comments, each open `TQ-<n>`) and its own questions come back as open questions, in one batch. It runs step 6 as written and sends code lookups to `gin:agent-researcher` (A-6). In team mode it follows the plan rules of the `team` skill, and `gin team check-plan <path>` exits 0 before it returns.
9. When the subagent returns open questions, the main session asks the user and starts the subagent again with the answers and the plan path. When the user asks for a change at approval, the router starts it again with the request and the plan path, and asks for approval again once the new plan passes the check. When it returns no plan, the router reports why, records nothing, and stops.
10. The main session shows the summary and asks for approval (decision 2), with the approvals that are due. Then it runs step 10 of the `plan` skill: `gin record plan-approved` and, outside team mode, `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`.

### Execute
11. A setting `project.auto_execute` (bool, default `true`), read through the project config like `project.qa_check` and shown in the `project` block of `gin state`. With `true`, after orchestration the router invokes the `execute` skill without track ids, which runs the workflow `run-tracks` (or the in-session loop where workflows are unavailable). With `false`, the router stops after orchestration. The setting affects only `/gin`; typed `/gin:plan` and `/gin:execute` are unchanged.
12. The `execute` skill owns the wave loop and its stops, as today: it repeats runs until `gin execute prepare` reports `nothing_ready`, leaves a track that ended `changes_requested`, `failed`, or `blocked` out of later runs, and asks the user each question a track raised. After it returns, the router reads state. When `implementation_complete` is satisfied, it goes to ship. Otherwise it invokes execute again only after progress (requirement 6), and else stops and reports execute's `reason` and each track it left with its `next`: `/gin:execute <bead>` for a track that needs a person (one that ended as above, reached the review cap, or is labelled `human-gate`), and the `[gin answer]` comment for an open question.

### Team mode
13. When `team.approvals` has a policy for `requirement_confirmed`, `plan_approved`, or `ship`, the stage opens its pull request as today (spec on `spec/<topic>`, plan on `plan/<topic>`, a lane at ship), and the router reports the pull request URL and stops. For the spec and the plan gate the stop says to continue after the merge and ends with `Next: /clear, then /gin <url>`.
14. The next `/gin` continues from the pull request. While it is open, `gin team pending --workflow-id <id> --format json` lists it. The spec and the plan gate need it merged, so for an open one the router reports what it still misses and stops. A merged pull request is no longer listed, so the user passes its URL: `/gin <url>`. The ship gate accepts an open pull request, and the router takes its URL from the list. With the URL the router runs `gin team check --gate <gate> <url> --workflow-id <id>`:
    - exit 0: record the gate with `--evidence <url>` (for `ship`: continue the ship skill's merge and `gin ship close` steps, with the same `--lane`) and continue the loop.
    - exit 1: report the missing approvals and stop.
    - exit 2: report the identity or host problem and stop.
15. In team mode the plan hand-over (requirements 8 to 10) ends with the plan pull request instead of `gin orchestrate`; once `plan_approved` is recorded, the router invokes the `orchestrate` skill, which runs `team sync` when `team.beads_sync` is set. Execute keeps the lane rules of the `team` skill (`team deps`, `team ready`, `team claim`). The rules for a member without a technical role (business questions only, `TQ-<n>`) stay. Three steps stay with the member; the router stops at each and names the command:
    - Lane choice: `gin execute prepare` exits 1 while the member holds no claimed lane. The router reports its message (`gin team ready`, then `gin team claim <bead>`); the next `/gin` runs the claimed lane.
    - Lane plan: a lane that its owner plans is planned with `/gin:plan`, as today.
    - Lane ship: `gin state` reaches `ship` only when every lane is closed, and a member ships a finished lane before that with `/gin:ship`, as today. Requirement 14 continues that ship once its pull request passes the check.

### Skill visibility
16. In the Claude Code build:
    - `user-invocable: false` on the seven helper skills: `debugging`, `parallel-agents`, `worktrees`, `review-response`, `sdd`, `team`, `qa-track`.
    - `disable-model-invocation: true` on the eleven setup and one-off skills: `setup`, `team-setup`, `beads-migration`, `migrate-specs`, `roadmap`, `allocate`, `milestone-close`, `retro`, `schedule`, `tech-doc`, `explain`.
    - The nine stage skills, `gin`, `learn`, and `write-doc` keep both defaults, because the router or the model invokes them.
17. `install.sh` and `install.ps1` remove the two keys from the skills of every other harness build, as they remove `effort` there today, and leave `skills/gin` out of those builds.
18. `plugins/gin-workflow/src/skills/migrate-specs/SKILL.md:14` ("run the `tech-doc` skill first") becomes a stop that names `/gin:tech-doc`, because the model can no longer invoke `tech-doc`.

### Docs
19. `docs/getting-started.md` and `docs/getting-started.vi.md` show the feature workflow as `/gin <request>` and its three decisions. Their "Feature workflow" and "Shortcuts" sections become use cases: a new feature, a small change, continuing after a break, and a team member at a pull request gate. The typed stage commands move to a section of their own.
20. `docs/guides/claude-workflow.md` and its `.vi.md`, `docs/concepts/lifecycle.md` (the router), `docs/reference/config.md` (`project.auto_execute`), `docs/reference/json.md` and its `.vi.md` (`project.auto_execute`), `docs/reference/cli.md` (`gin stage gin`), `docs/reference/skills.md` and its `.vi.md` (the `gin` skill, and which skills are typed only or loaded only by a stage), and the quick start of `README.md` describe `/gin`. The changelog entry written at release carries the upgrade note of Errors and compatibility.

## User Stories

### US-1: Start a feature with one command
As a developer, I want to type `/gin <request>` and answer only three decisions, so that I do not drive each stage by hand.

Acceptance criteria:
- `/gin <request>` for a change that `gin quick-check` sizes as `escalate` starts the `discuss` stage with that request.
- After the user confirms the spec, the plan is drafted and shown for approval with no typed command.
- After the user approves the plan, the epic and tracks exist (`gin state` shows `orchestration_ready` satisfied) and execution starts with no typed command.
- When every track is closed, the ship options are shown with no typed command.
- From `/gin <request>` to the ship options, the user is asked to decide exactly three times (spec, plan, ship option), plus the clarifying questions of discuss, any question a track raises, and the permission prompts of Claude Code (it asks to allow each workflow run).

### US-2: Small changes take the fast path
As a developer, I want `/gin` to send a small change to `quick`, so that a two-file fix does not get a spec and a plan.

Acceptance criteria:
- `/gin <request>` for a change that `gin quick-check` returns as `allowed` runs the `quick` skill, which restates the change and asks for confirmation.
- With `settings.rigor: strict` and no `requirement_confirmed` waiver, `quick-check` returns `refused` and the request goes to `discuss`.

### US-3: Continue where I stopped
As a developer, I want `/gin` alone to continue my workflow after a break, a `/clear`, or a stop, so that I do not need to know which stage comes next.

Acceptance criteria:
- `/gin` with a bound workflow at `plan` starts the plan hand-over; at `execute` it starts execute; at `ship` it shows the ship options.
- `/gin` alone continues the workflow that `gin stage gin` prints for the session, also when `gin state` without an id shows another state.
- `/gin <epic-id>` for a roadmap epic with no confirmed spec starts `discuss <epic-id>`.
- `/gin <id>` with an id that no workflow, epic, or bead has reports it and starts nothing.
- `/gin` with no bound workflow asks what to build.
- A stop on a track that needs a person names `/gin:execute <bead>`; `/gin` after that track closes continues the loop.
- Every stop of the router that does not wait for the user ends with `Next: /clear, then /gin`; a stop at `complete` ends with `Next: /clear`.

### US-4: Plan drafted in a fresh context
As a developer, I want the plan drafted outside the discuss conversation, so that planning starts from the spec and not from the whole discussion.

Acceptance criteria:
- The plan is written by a subagent; the main session receives the plan path and a summary of its tracks, not the drafting transcript.
- The plan shown for approval passes `gin orchestrate --check` with no finding.
- An open question of the subagent is asked in the main session, and the plan is redrafted with the answer.
- A change the user asks for at approval is made by the subagent, and approval is asked again once the new plan passes the check.
- When the subagent returns no plan, no gate is recorded and the stop names the reason.

### US-5: Execution runs until a person is needed
As a developer, I want execution to run wave after wave after plan approval, so that I return only for a question or for the ship options.

Acceptance criteria:
- With `project.auto_execute` unset, execution starts after orchestration.
- When tracks of a run are `approved` and dependent tracks became ready, the next run starts with no typed command.
- A track that ends `changes_requested`, `failed`, or `blocked` is left out of later runs while the other ready tracks still run; the stop reports that track, its reason, and `/gin:execute <bead>`.
- A track's question is asked in the session; once its answer is recorded, the track runs again with no typed command.
- When only tracks that need a person remain (for example `human-gate`), the router stops and names each with `/gin:execute <bead>`.
- When execute returns without progress, the router does not invoke it again.
- With `project.auto_execute: false`, the router stops after orchestration with `Next: /clear, then /gin`.
- `project.auto_execute` with a value that is not a bool is refused by the config check.

### US-6: Team member at a pull request gate
As a team member, I want `/gin` to stop while a pull request waits for approval and to continue once it is approved, so that the team's gates still hold.

Acceptance criteria:
- With a `team.approvals.requirement_confirmed` policy, `/gin` stops after the spec pull request is opened and shows its URL.
- While that pull request is open, the next `/gin` reports what it still misses and stops. After the merge, `/gin <url>` runs `gin team check` for that gate; on exit 0 the gate is recorded with the pull request URL and planning starts.
- On exit 1, the missing approvals are shown, no gate is recorded, and the router stops.
- With a `team.approvals.plan_approved` policy, `/gin` stops after the plan pull request is opened; after the check passes, the `orchestrate` skill runs, with `team sync` when `team.beads_sync` is set.
- After orchestration, `/gin` stops with the message of `gin execute prepare` while the member holds no claimed lane; after `gin team claim`, the next `/gin` runs that lane.
- While other lanes are open, `/gin` does not start ship; the member ships a finished lane with `/gin:ship`.
- With a `team.approvals.ship` policy, a ship stops after `gin ship pr`; the next `/gin` runs `gin team check --gate ship`, and once it passes, the ship skill's merge and close steps continue.

### US-7: A shorter menu
As a developer, I want the `/` menu to list the commands I type, so that helper skills do not crowd it.

Acceptance criteria:
- In the Claude Code build, the seven helper skills of requirement 16 are not in the `/` menu, and a stage that uses one (for example `execute` with `worktrees`) still loads it.
- The eleven setup and one-off skills of requirement 16 are in the `/` menu and run when typed, and the model does not invoke them on its own.
- The skills of the other harness builds carry neither key.

## Errors and compatibility

- The stage commands, `/gin:workflow`, and the `Next:` line of `gin prime` do not change. `gin state` gains the key `project.auto_execute`, and no key of `gin state` or `gin prime` is renamed or removed (roadmap constraint). gin-console needs no change.
- `project.auto_execute` is a new key with a default; existing configs stay valid. No migration and no `schema_version` change: `project.qa_check` was added the same way.
- An older gin that reads a config with `project.auto_execute` rejects the unknown key. The changelog upgrade note says to raise `.ginrc` with `gin setup update --approve` in a project that sets the key, so that an older gin is told to update, and to remove the key before installing an earlier version. This matters most in team mode, where `config.yaml` is shared.
- `.ginrc` is a minimum version, not a switch: once the plugin is updated, every project on the machine has `/gin` and the visibility settings, whatever its pin.
- `/gin` keeps the discuss conversation in the main session through execute and ship; only the plan is drafted in a fresh context. A user who wants a fresh context types `/clear`, then `/gin`, at any stop.
- `quick-check` exit 2, a subagent that returns no plan, and a `gin team check` exit 2 each stop the router with the reason; no gate is recorded on any of them.
- Gates, evidence, and approvals do not change. A merge, a pull request, or a force-push still needs explicit approval inside the stage that does it.
- Where workflows are disabled (`disableWorkflows`), execute uses its in-session loop, as today.
- Command name: Claude Code documents a plugin skill as `/<plugin>:<skill>`, so the documented form is `/gin:gin`; the skills page also says a bare name invokes a skill "unless another command already uses that name". A headless run confirmed the bare name (A-1); the interactive check before release decides whether the docs say `/gin` or `/gin:gin`.

## Testing

- `tests/workflow_core/test_token_budget.py`: `gin` joins `STAGES` (`workflow_core/budget.py`), so its chain stays within the 12,000 cap, its head inlines `gin stage gin` like every stage skill, and its brief stays within the brief caps (`TestBriefCaps`: 4,500 solo, 6,000 with every mode on). No cap is raised: the sentence added to `stage-contract.md` is part of every brief, not of a chain.
- Stage brief tests: `gin stage gin` prints the bound workflow, `team`, and `auto_execute`, and the router's team rules only in team mode.
- `tests/workflow_core/test_harness_packaging.py`: the Claude Code build contains `skills/gin`; no other build does; the seven and eleven skills of requirement 16 carry their key in the Claude Code build; no other build carries either key.
- Config tests: `project.auto_execute` defaults to `true`, a non-bool value is refused, and `gin state` shows the key.
- `test_docs_coverage` and the `tests/workflow_core/test_retired_*_sweep.py` sweeps pass.
- Manual, on Claude Code, recorded in the ship note:
  - `/gin` typed bare in an interactive session, with gin installed by `install.sh` and by the marketplace.
  - A small change through `quick`, and a feature from `/gin <request>` to the ship options with exactly three decisions.
  - `project.auto_execute: false`.
  - The size of the main session's context at the ship options (`/context`).
  - A stop on a track that ends `needs_clarification`, and `/gin` after it.
  - Team mode on the team's project before the release that carries this epic (roadmap constraint).

## Assumptions

- **A-1. Command name.** The skill is `skills/gin`. A headless run on Claude Code 2.1.339 (2026-12-20, a test plugin loaded with `--plugin-dir`) ran a plugin skill from its bare name, also with `disable-model-invocation: true`. If the interactive check shows that bare `/gin` does not run it, the docs say `/gin:gin`; no rename and no personal skill outside the plugin.
- **A-2. Use cases.** No use-case page exists; "use cases" are the rewritten "Feature workflow" and "Shortcuts" sections of getting started (requirement 19).
- **A-3. How the plan subagent runs.** The plan decides whether the router starts it with the Agent tool and the plan skill's steps or with a forked skill (`context: fork`), and which agent and route it uses; requirements 8 to 10 hold either way. The plan also decides whether a second round continues the same subagent or starts a new one.
- **A-4. Pull request URL at a team gate.** The router finds an open pull request the same way the `gin prime` card does, with `gin team pending`. No command finds a merged pull request whose gate is not recorded, so the user passes that URL (requirement 14), as they give it to `gin record` today.
- **A-5. Visibility lists.** The seven and eleven skills are those of requirement 16; `learn` and `write-doc` stay visible to the model because it loads them from context, not from a typed command.
- **A-6. Nested subagents.** Checked on Claude Code 2.1.339 (2026-12-20, headless runs): a general-purpose subagent loads a plugin skill with the Skill tool and starts another subagent. The plan subagent therefore runs the `plan` skill itself and keeps step 6. If a later version removes either, the subagent does the lookups itself.
- **A-7. Team stops.** Lane choice, lane plan, and lane ship stay with the member (requirement 15): each needs a person's choice or a lane checkout, and no project on the maintainer's machine uses team mode. The check on the team's project confirms that these stops read well.

## Open Technical Questions
