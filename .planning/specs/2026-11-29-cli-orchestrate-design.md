# Orchestrate as one CLI command

Epic: gin-workflow-cli-orchestrate
Kind: technical
Points: 8 (every mode of the orchestrate stage moves into code: team lanes, workspace repositories, SDD labels; same size as gin-workflow-ch2v = 8)
Status: draft for user review.

Paths below are relative to the repository root. `SRC` stands for `plugins/gin-workflow/src`. Markers `D-n`, `E-n`, and `A-n` point to the sections "Decisions", "Evidence", and "Assumptions" at the end. The spec was drafted by an agent from the repository, its citations were checked by a second agent, and the maintainer answered the open questions on 2026-11-29 (a shadow run for `gin-workflow-batch-discuss`).

## Goal and scope

The roadmap goal reads: "An approved plan becomes tracked work in one step, with no typed stage and no model turns spent on bookkeeping." (E-1)

This epic meets "with no typed stage" outside team mode only. In team mode `/gin:orchestrate` stays a typed stage, with the command as its body, and removing that typed step is left to `gin-workflow-one-entry` (D-3). "One step" and "no model turns spent on bookkeeping" hold in every mode.

Today `/gin:orchestrate` is a skill of 8 steps and 6,053 characters. The model reads the plan, runs one `gin task create` per track, writes a routes file, runs `gin routes resolve`, adds each dependency, creates each worktree, and records the gate. The roadmap attributes 22% of main-session prompt tokens to this stage (E-1). Every one of these steps is a rule with no judgement in it, except three approvals (D-2).

Platform check (roadmap constraint "Platform first", E-22): Claude Code has no feature that turns a plan file into tracker items with dependencies, and the epic's scope has the command create worktrees per `project.worktree` (E-14). So this epic writes code in the `gin` CLI, which is where state and rules live. This check rests on the roadmap text; the Claude Code docs were not read in this run (see "Not verified").

In scope:

- A new command `gin orchestrate --plan <path>` that does what steps 1 to 6 and 8 of the skill do today, in every mode: solo, team (lead plan and lane plan), workspace, SDD layout, and the markdown task backend.
- The command is idempotent, resumes after a failure, and reports every diagnostic of a run at once.
- `SRC/skills/orchestrate/SKILL.md` becomes a thin skill: preflight, one command, failure handling, the approvals a person gives, the hand-off. It is one file for every harness build and is verified on Claude Code only (D-5).
- Outside team mode, the plan stage runs the command right after `plan-approved` is recorded (D-1), and asks the three approvals together with plan approval (D-2).
- The `## orchestrate` text of the `team` and `sdd` skills and of `references/lanes.md` names the command (A-9).
- Docs show four typed stages outside team mode, and five in team mode (D-1, D-3); `docs/reference/cli.md` documents the command.

Out of scope:

- Running tracks (`gin-workflow-execute-workflow`) and starting execution after plan approval (`gin-workflow-one-entry`) (E-2).
- `bd create --graph`, which needs bd 1.4: the command makes one tracker call per bead and per dependency (E-2).
- Changes to the plan format (`gin-workflow-lean-plans`): the command reads the metadata lines that `plan-schema.md` defines today, in the spellings existing plans use (E-5).
- The stage preflight and the move of mode text into CLI templates (`gin-workflow-stage-brief`).
- Removing `/gin:orchestrate`: it becomes a thin skill and stays (E-2).
- A team-mode run without a typed stage (`gin-workflow-one-entry`, D-3).
- New behaviour of `gin record`, `gin routes`, `gin worktree`, `gin team claim`, `gin team sync`, or the router (A-18). The `gin state` JSON keeps every key (E-15).
- Project setup and the test baseline inside a new worktree: they stay with the `worktrees` skill at execute (A-12).

## Approach

### Command

```
gin orchestrate --plan PATH [--workflow-id ID] [--actor ID] [--check] [--no-worktrees] [--repository DIR] [--format text|json]
```

- `--plan` is the lead plan, an SDD `<change>/04-plan.md`, or a lane plan `<stem>.lane-<lane>.md` (E-9). It is required (A-1).
- `--workflow-id` is optional and defaults to `default-workflow`, as in `gin state` and `gin record`; the skill always passes the spec's `Epic:` or `Workflow:` id (D-6).
- `--actor` is required outside team mode and comes from the git email in team mode, as for `gin record` (E-12).
- `--check` runs phase 1 only and writes nothing (A-3).
- `--no-worktrees` creates no track worktree where `project.worktree` asks for one; it is passed only after the approval of D-2.
- `--format json` prints one JSON object; the default is text (D-6).

The command lives in a new module `workflow_core/orchestrate.py`, is added to `TOP_COMMANDS` in `workflow_core/cli.py`, and calls the existing functions in process: `plan_tracks` and `plan_lanes` for the fields they read today, `routes.resolve` for the routes, `worktrees.create`, the `gin task` layer for tracker calls, and the `gin record orchestration-ready` code path for the gate (E-3). `plan_tracks` reads only `Area`, `Owner`, `Repo`, `Lane`, `Reads`, and `Files` (E-4), so the epic adds a reader for the other lines the stage needs: `Dependencies`, `Provider role`, `Model`, `Effort`, `Why`, `Human gate`, `Acceptance criteria`, `Requirements` (SDD), and the `execution_strategy` block (E-5).

### Phases

The command works in three phases. Phase 1 writes nothing.

**Phase 1: read and check.** A workflow that is already shipped is refused first, with the message and exit 2 that `gin record` gives (E-12). Every other finding of this phase is collected and printed together; with any finding the command stops with exit 1 and has written nothing.

1. `plan_approved` is `satisfied` or `waived` for the workflow, read the way `gin state` reads it: from the local event log or, in team mode with Beads, from the epic bead's `gates` (E-13, E-24, D-4). The skill checks this today; `gin record orchestration-ready` does not.
2. The plan file exists and has at least one `### Track N:` section, or (team mode) one declared lane.
3. Each implementation or review track has a provider role, a model, and an effort when the catalog lists efforts; each value is valid in the main harness catalog. This is `validate_plan_assignments`, which needs no bead id (E-6).
4. Each `Dependencies:` entry names a track of the plan, and the dependency graph has no cycle. A `Dependencies:` line the reader cannot resolve to track numbers or to `none` is a diagnostic, never a guess (see "Risks").
5. Team mode: `gin team check-plan` findings for the plan; for a lane plan, the lane is declared in the lead plan.
6. Workspace: each `Repo:` is a workable `workspace.repos` entry and is cloned; a missing clone is reported with the line `gin workspace clone <repo>`. Outside team mode each `Reads:` repository is `present` (E-10).
7. SDD layout: the plan is `<change>/04-plan.md` and the epic exists.
8. Worktrees are due (see "Worktrees") and the base branch `feat/<topic>` does not exist, or a worktree path exists on another branch (A-8).

**Phase 2: create what is missing.** Each step first reads what exists and creates only the rest. A step that fails stops the run with exit 1 (exit 2 when the tracker is unavailable). Nothing is rolled back: everything created so far stays, and the next run continues from there (E-25).

1. Epic. With an `Epic:` line in the spec, that bead is the parent and no other epic is created. Without one, the command looks for the epic recorded for the workflow, then creates it: title from the spec's first heading, `kind:<kind>` from the spec's `Kind:` line, and the spec's `Points:` line written with `gin points <epic> <n> --stage discuss`; the points call is skipped with the markdown backend (E-7, A-5).
2. Track beads. One per plan track, under the epic, never inheriting the epic's labels. A track is matched to an existing child by the description line `Plan: <plan path>, Track <N>`. The description comes from the `task.md` template, where a project override wins and may have dropped that line; the command therefore writes the `Plan:` line itself whatever the template holds, so a re-run never duplicates beads (E-8). The rest of the description: summary from the track title and `Why:`, then `Files:`, `Route:`, `Acceptance:`; `--acceptance` holds the track's acceptance criteria and never a merge hold of the parent. Labels: `human-gate` for a `Human gate:` line, `area:<name>` for `Area:`, `lane:<name>` plus the description line `Lane: <name>` for `Lane:` (E-7).
3. Dependencies. `Dependencies: Track N` becomes a blocking dependency of the dependent bead on the bead of track N, added only when missing.
4. Routes. `routes.resolve` runs in process on `{task_id, provider_role, model, effort, repo}` per track, with the bead ids of step 2. It merges into the workflow's assignment manifest, so a second run and a lane plan add or replace entries by `task_id` (E-6). No routes file is written under `.agent-workflow/runtime/` any more; `gin routes resolve` keeps its interface for other callers (A-6).
5. Worktrees and branches, per mode (below).

**Phase 3: record.** Only when phase 2 completed with nothing missing, the command records `orchestration-ready` for the workflow with `--epic <epic>` and the evidence `<bead ids>; <worktree paths or none>; <branch>`, through the same code as `gin record`, so the idempotency key, the team gate sharing, and setting the epic `in_progress` are unchanged (E-12). In team mode without `team.beads_sync`, "nothing missing" means the beads of the member who runs it (D-4). A lane plan run records no gate (E-9).

The output then lists: the epic, each track bead with `created` or `existing`, dependencies added, the manifest path, each worktree and branch, warnings, the text of `gin goal --workflow-id <id>`, and the line `Next: /clear, then /gin:execute <ready ids>` (A-10).

### Idempotency and drift

- A second run on an unchanged plan creates nothing, records nothing new (`already_recorded`), and exits 0.
- The command never updates, closes, or deletes a bead it finds, with one exception: a lane plan run closes the lane bead of its lane once every track of the lane plan has a bead (E-9, A-4). When a child bead carries a `Plan: <this plan>, Track <N>` line for a track the plan no longer has, or its title differs from the plan's, the run prints a `warning:` and continues (A-4). A change of scope or strategy after approval still needs the approval the stage contract names.
- Two runs at the same time are serialised by a file lock on the workflow, like the assignment manifest (A-13).

### Diagnostics and exit codes

Each diagnostic is one line: `<track or scope>: <cause>` and, when one command fixes it, that command. All phase 1 findings appear in one run (E-1).

| Exit | Meaning |
|---|---|
| 0 | Everything exists and the gate is recorded (or `--check` found nothing; or a lane plan run completed) |
| 1 | Findings or a refusal: phase 1 diagnostics, a phase 2 step that failed, a team rejection. Nothing is recorded |
| 2 | Usage, identity, configuration, an unavailable tracker or host, or a workflow that is already shipped |

This is the convention of `gin team` and `gin record` (E-26). `gin routes resolve` keeps its own exit 2 for diagnostics.

### Worktrees

Outside lanes, `<topic>` comes from the spec file name `.planning/specs/<date>-<topic>-design.md`, and the plan is committed on the spec's `feat/<topic>` branch (E-11). The command finds the spec of the workflow the way `gin record plan-approved` finds the design doc. The rule "plan file name without its date" applies to lane branches only, which `gin team claim` creates.

- `project.worktree: always`, or `parallel` when the plan's `execution_strategy.workers.mode` is `parallel`: each track gets `gin worktree create <track bead> feat/<topic>-t<N> feat/<topic>`, so each track branch holds the spec and plan. A worktree that already exists on its expected branch counts as done (A-8).
- `never`, or `parallel` with sequential tracks: none; tracks commit on `feat/<topic>`.
- The worktree goes under `.planning/worktrees/` of the checkout the command runs in, which may itself be a linked worktree, as `gin worktree` does today (E-16).
- `--no-worktrees` skips them and prints a warning that names the approval (D-2).

### Modes

**Solo, Beads.** As above. The plan stage runs the command right after `plan-approved` is recorded (D-1).

**Markdown backend.** The same flow through the `gin task` layer; the points call and the epic claim are skipped, as today (E-17).

**Team mode** (`project.team.enabled`) (E-9, D-3, D-4):

- `/gin:orchestrate` stays a typed stage for every member; its body is the command. The plan stage does not run the command in team mode. It runs after the plan pull request merged and `plan-approved` is recorded with its URL; phase 1 item 1 enforces that.
- `gin team sync` stays a step of the skill, before and after the command, when `team.beads_sync` is set. The command does not sync.
- Track beads add the label `track:<N>` and `--assignee <owner>`.
- With `team.beads_sync` the lead runs it once. Without it, the command creates beads only for the tracks whose `Owner:` is the current member, reads `plan_approved` as `gin state` does (local log or the epic bead's `gates`), and records `orchestration_ready` when that member's beads are complete (D-4).
- A dependency on a track of another lane becomes a bead titled `external: <plan path>#<N>` that blocks the dependent bead. Each name in a lane's `Depends on lanes:` gets one bead `external: <plan path>#lane-<name>`.
- A declared lane without tracks gets one lane bead `Lane <name>: <scope>` with `lane:` and `area:` labels, the assignee, and the lines `Plan: <plan path>, Lane <name>` and `Lane: <name>`; no `track:` label and no route.
- No `feat/<topic>` child branch and no worktree: `gin team claim` creates the worktree of a lane (E-1).
- Lane plan (`--plan <stem>.lane-<lane>.md`): refuses while `gin team check-plan <lane plan>` has findings; creates the missing track beads of the lane with their dependencies and the dependency on each `external: <lead plan>#lane-<name>` bead; resolves the routes of these tracks only; closes the lane bead with the reason `planned in <lane plan path>: <track bead ids>` once every track has a bead; records no gate.
- The `kind:` label of an epic the command creates decides which `requirement_confirmed` approval policy applies to it, because the policy is chosen per kind (E-27). The label therefore comes from the spec's `Kind:` line and is never guessed (A-5).
- Team behaviour is checked on the team's project before the release that carries it, and the ship note records the result (E-20).

**Workspace** (E-10):

- Each track's `Repo:` and `Reads:` go into the bead description, and `repo` into its route. A parent track (`Repo: .` or none) uses the parent's branch and worktree, and its bead and route get no `repo`.
- Outside team mode: for each distinct `Repo:` whose child lacks `feat/<topic>`, the command runs `git fetch origin` there and creates `feat/<topic>` from `origin/<default_branch>`; then it creates the child's track worktree with `--repository <repo>` under the parent's `.planning/worktrees/`, whatever `project.worktree` says.
- Team mode: no child branch and no worktree; the command creates the parent's `feat/<topic>` from the parent's `origin/<default_branch>` and pushes it (it holds the knowledge records and the review ledgers).

**SDD layout** (`project.layout: sdd`) (E-11): the plan is `<change>/04-plan.md`; the epic is reused; each track bead gets `--spec-id <epic>-<slug>` and one `req:<REQ-ID>` label per id on its `Requirements:` line.

### The thin skill

`SRC/skills/orchestrate/SKILL.md` keeps (E-18):

1. The "Before you start" block (setup guard, stage-contract read), unchanged.
2. One step: run `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`; in team mode with `team.beads_sync`, `gin team sync` before and after it (D-3).
3. On exit 1: show every diagnostic, fix what the configuration or the plan allows without changing scope, and run it again; never create beads by hand. On exit 2: report the cause and stop.
4. The three approvals, for a typed run (D-2): production-impacting parallel work, a change of execution strategy, and skipping a worktree the setting asks for (`--no-worktrees`), each recorded in the bead notes.
5. One line for team mode (the `team` skill and `references/lanes.md`) and one for the SDD layout (the `sdd` skill), in the form the budget tests require.
6. Exit: return `orchestration_ready`, do not begin execution, show the `gin goal` text the command printed, and end with the `Next:` line.

Target size: at most 2,500 characters, pinned by a test (A-15). The skill is the same file for every harness build (D-5).

### Plan stage

Outside team mode (D-1, D-2, A-16):

- Before asking for plan approval, the plan stage asks the three approvals when one is due: production-impacting parallel work, a change of execution strategy, skipping a worktree that `project.worktree` asks for. They are recorded as the stage contract says.
- After `gin record plan-approved`, step 11 runs `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`, with `--no-worktrees` when the skip was approved. The Exit line no longer says "Do not orchestrate"; it says not to begin execution.
- Step 10 (validation before approval) becomes `gin orchestrate --plan <path> --workflow-id <id> --check`, and step 7 (parent bead against track beads) goes, because the command applies it.
- `references/stage-contract.md` (first line, "one action, then stops") and `docs/concepts/lifecycle.md` (a stage "never starts the next one") get this one exception.

The plan chain has 24 characters free (E-19), so the plan-skill change must cut text: the edits above remove more than they add, and the budget test proves it.

### Docs

- `docs/reference/cli.md`: a `## \`gin orchestrate\`` section (usage, phases, modes, diagnostics, exit codes); the `gin record` row for `orchestration-ready` says the command records it.
- Four typed stages outside team mode, five in team mode; orchestrate is a step the plan stage runs (D-1, D-3), in each of these and its `.vi.md` twin (E-21): `docs/index.md`, `docs/getting-started.md` (diagram and the "Orchestrate" step), `docs/roles.md`, `docs/reference/skills.md`, `docs/concepts/lifecycle.md` (stage table, the sentence that a stage never starts the next one, the workspace sentence), `docs/concepts/state-model.md`, `docs/concepts/architecture.md`, `docs/starters/greenfield.md`, `docs/starters/brownfield.md`, and `README.md`.
- Guides, each with its `.vi.md` twin: `ai-strategy.md` ("Create track beads by hand" becomes `gin orchestrate`), `team.md`, `workspace.md`, `sdd.md`, `use-cases.md`, `claude-workflow.md`, `customizing-templates.md`, `windows.md`.
- `docs/changelog.md` has the entry.

## Requirements

1. `gin orchestrate --plan P --workflow-id W --actor A` on an approved solo plan with N tracks creates N child beads under the epic, their dependencies, the assignment manifest, the worktrees `project.worktree` asks for, and one `orchestration.ready` event with the epic; exit 0.
2. Run again unchanged, it creates no bead, no dependency, no worktree, and no event; exit 0.
3. With `plan_approved` unmet it writes nothing and exits 1 with the cause; with `plan_approved` waived it proceeds.
4. With two tracks lacking a model and one unknown `Repo:`, one run prints all three diagnostics and creates nothing.
5. When the tracker fails after k of N beads, the run exits non-zero without a gate; the next run creates N-k beads and records the gate.
6. No track bead carries a label of its epic.
7. With a project `task.md` override that has no `Plan:` line, each track bead still holds `Plan: <plan path>, Track <N>`, and a second run creates no bead.
8. Each mode behaves as its paragraph in "Modes" says; each behaviour there has a test.
9. `--check` writes no file, bead, branch, or event.
10. A shipped workflow is refused with exit 2 and nothing written.
11. Without `--workflow-id`, the command uses `default-workflow`.
12. The orchestrate skill is at most 2,500 characters and holds no `gin task create`, `gin task dep add`, `gin routes resolve`, or `gin worktree create` call.
13. Outside team mode the plan skill runs the command after `plan-approved`; in team mode it does not.
14. Every stage chain stays within its character cap; no cap changes (E-19).
15. `gin state --format json` output is unchanged for the same state.
16. The ship note records the main-session prompt tokens and the model turns of the orchestrate stage before and after, from a transcript scan (A-17).

## Risks and rollback

- A wrong reading of a plan line creates wrong beads without a model noticing. The plans in `.planning/plans/` spell `Dependencies` in these ways: `- **Dependencies**: Track 1, Track 2`, `- **Dependencies:** Track 1`, `- Dependencies: Track 2`, `none`, `none.`, `[]`, ``- Dependencies: [`track-1`]`` (ids, not `Track N`), `none (sequenced after Track 1)` (a note after the value), and lines that join several fields (`- **Dependencies**: none. **Provider role**: ...`). The reader is tested against every plan there: each line either resolves to track numbers or `none`, or is listed in the test as a spelling the command reports as a diagnostic. A line it cannot read is never a guess.
- Team and workspace behaviour must match the skill text it replaces, and no project on the maintainer's machine uses team mode (E-20).
- In team mode a plan problem found after the plan pull request merged needs a new plan pull request. `--check` in the plan stage finds it before approval.
- The command pushes a branch (team workspace) and fetches (workspace). The skill does both today (E-10); the difference is that no model turn sees them first.
- Outside team mode, beads and worktrees now appear with no prompt after plan approval (D-1). The three approvals are asked before approval instead (D-2).
- The thin skill reaches the Codex, OpenCode, Copilot, and Antigravity builds unverified (D-5).
- Tests pin phrases of the skill (E-18); each pinned rule moves to a behaviour test of the command, so the rule stays tested.
- An interrupted run leaves beads without a gate; the router keeps the stage at `orchestrate`, and a second run completes it.
- Rollback: revert the merge and run `install.sh`. Beads, manifests, worktrees, and events the command wrote have the same form as today's, so the old skill continues from them.

## Testing

- New `tests/workflow_core/test_orchestrate.py` (with the `bd` skip guard where a real tracker is needed): requirements 1 to 11; epic creation with and without `Epic:`; labels (`human-gate`, `area:`, `lane:`, `track:`, `req:`); description lines; the evidence string; `project.worktree` in its three values against both execution strategies; `--no-worktrees`; drift warnings.
- Team tests: owner filter without `beads_sync`, with `plan_approved` read from the epic bead's `gates` and the gate recorded when the member's beads are complete; `external:` beads; lane beads; a lane plan run closes the lane bead and records no gate; no worktree; no sync call from the command. Workspace tests: child branch and worktree, missing clone, `Reads:` presence, parent branch pushed in team mode (a local bare remote). SDD test: `--spec-id` and `req:` labels. Markdown backend test.
- Plan reader: every plan under `.planning/plans/`, with the spellings listed under "Risks".
- Skill phrase tests that change, because the phrase leaves the skill (E-18): `test_assignments.py` (create before resolve; parent and track bead phrases; the `Distinguish the Parent Bead` phrase of the plan skill), `test_skill_routing.py` (tracks file format, `--no-inherit-labels` in the orchestrate skill, points line, `gin task ready --exclude-label prep`, team phrases, worktree setting line, `Reads:` line, track worktree line, ledger line), `tests/install_smoke_test.sh` (`create no other epic`). Tests that keep passing unchanged: the setup guard and contract read, the hand-off line, the `gin goal` text, the `team`, `sdd`, and `references/lanes.md` pointer lines, the packaging list, the 12,000-character caps.
- New skill tests: the 2,500-character cap; the plan skill names `gin orchestrate` and the three approvals.
- `test_docs_coverage.py` finds `## \`gin orchestrate\``; `gin docs check` passes.
- Full suite `python3 -m pytest -n auto` at pre-push.

## Open Technical Questions

- TQ-1: Does the shared-gate read of `gin state` (`lifecycle_cli.py:599-605`, `team_beads.shared_gates`) work without `team.beads_sync`? D-4 depends on it.
  Decision: The read does not depend on `team.beads_sync`: `state_payload` calls `shared_gates` whenever team mode is on and the backend is Beads (`lifecycle_cli.py:595-605`, `team_beads.py:935-941`). Without shared Beads a member's clone holds `plan_approved` only after that member records it with the merged plan pull request URL, so the phase 1 diagnostic for an unmet gate names `gin record plan-approved --evidence <plan-pr-url> --workflow-id <id>`.
- TQ-2: In a team workspace, is the parent's `feat/<topic>` named after the spec or after the plan? They differ only when the two slugs differ.
  Decision: In team mode `<topic>` is `team_pending.topic_of(<plan path>)`, the function that names the lane branches `feat/<topic>-<lane>`, so the parent branch and the lane branches share one topic. Outside team mode it is the spec's topic (E-11).
- TQ-3: Does a run need a progress line? A plan of 7 tracks makes about a dozen tracker calls and may take tens of seconds.
  Decision: Yes. With `--format text` each step line is printed and flushed when the step ends; `--format json` prints one object at the end.
- TQ-4: Does `stage_chain` for plan hold exactly the three files counted in E-19 (24 characters free)?
  Decision: Yes. `budget.stage_chain(src, "plan")` returns `skills/plan/SKILL.md` (5,611), `references/stage-contract.md` (3,050), and `skills/plan/plan-schema.md` (3,315): 11,976 characters, 24 free. The orchestrate chain is `SKILL.md` (6,053) plus the stage contract: 9,103.

## Decisions (maintainer, 2026-11-29)

- **D-1 (was Q-1).** Outside team mode the plan stage runs `gin orchestrate` right after `plan-approved` is recorded, with no further prompt. Docs show four typed stages. The plan chain has 24 characters free, so the plan-skill change must cut text.
- **D-2 (was Q-2; includes former A-7).** The plan stage asks the three approvals (production-impacting parallel work, a change of execution strategy, skipping a worktree `project.worktree` asks for) together with plan approval. Skipping a worktree passes `--no-worktrees`. The thin skill keeps the three for a typed run.
- **D-3 (was Q-3; replaces former A-14).** Team mode keeps `/gin:orchestrate` as a typed stage for everyone; only its body becomes the command. `gin team sync` stays a step of the skill; the command does not run it. The goal's "with no typed stage" is met outside team mode only in this epic; team mode is left to `gin-workflow-one-entry`.
- **D-4 (new, from the citation check of E-13 and E-9).** Without `team.beads_sync`, the command reads `plan_approved` the way `gin state` does (local log or the epic bead's `gates`), and records `orchestration_ready` when the beads of the member running it are complete.
- **D-5 (was Q-4).** One thin skill for every build; verified on Claude Code only.
- **D-6 (shared with the cli-ship spec).** `--workflow-id` is optional and defaults to `default-workflow`, as in `gin state` and `gin record` (`SRC/scripts/workflow_core/lifecycle_cli.py:845`); the skill always passes the id. Machine output is `--format json`.

## Evidence

- **E-1. Goal, command name, what it does, idempotency, all diagnostics at once, team timing.** Goal, `.planning/roadmap.md:157`: "An approved plan becomes tracked work in one step, with no typed stage and no model turns spent on bookkeeping." Scope, `.planning/roadmap.md:158`: "`gin orchestrate --plan <path>` creates the epic and track beads, mirrors dependencies, resolves routes, creates worktrees per `project.worktree`, and records `orchestration_ready`; it is idempotent and reports every diagnostic at once; ... in team mode it runs after the plan pull request merges and creates no worktree, because `gin team claim` creates the worktree of a lane; `/gin:orchestrate` becomes a thin skill; the docs show four typed stages." The 22% figure: `.planning/roadmap.md:163` (it cites the brief, which was not read).
- **E-2. Out of scope, and that the skill stays.** `.planning/roadmap.md:159` (running tracks, `bd create --graph`, plan format). Execution after plan approval belongs to one-entry: `.planning/roadmap.md:55` ("Starting execution right after plan approval belongs to `gin-workflow-one-entry`"). The skill stays: `.planning/roadmap.md:158` ("`/gin:orchestrate` becomes a thin skill").
- **E-3. Which code is reused.** `.planning/roadmap.md:158` ("it reuses `plan_tracks` and the route resolver"); `SRC/scripts/workflow_core/team.py:288` (`def plan_tracks`); `SRC/scripts/workflow_core/routes.py:54` (`def resolve`); `SRC/scripts/workflow_core/worktrees.py:35` (`create`); `SRC/scripts/workflow_core/cli.py:13-15` (`TOP_COMMANDS`).
- **E-4. Is `plan_tracks` enough to orchestrate? No.** The `Track` record holds number, title, area, owner, files, repo, reads, lane (`SRC/scripts/workflow_core/team.py:220-228`), and the reader matches only `Area|Owner|Repo|Lane` and `Reads` and `Files` (`team.py:242-244`). A search of `SRC/scripts` for `Provider role`, `Human gate`, `Dependencies`, and `execution_strategy` found no plan reader for them.
- **E-5. Which plan lines exist.** `SRC/skills/plan/plan-schema.md:60-73` (Dependencies, Repo, Reads, Files, Provider role, Model, Effort, Why, Human gate, Acceptance criteria) and `plan-schema.md:46-55` (`execution_strategy`, with `workers.mode` `sequential` or `parallel`). `Requirements:` per track with SDD: `SRC/skills/sdd/SKILL.md:20`.
- **E-6. Can routes be checked before beads exist, and does a second resolve merge?** `validate_plan_assignments` falls back to `task-<n>` when a track has no id (`SRC/scripts/workflow_core/assignments.py:129`); `resolve` writes nothing on a diagnostic (`routes.py:61`, `routes.py:97-104`); `write_assignments` merges entries by `task_id` (`assignments.py:164`).
- **E-7. Parent and track bead rules, labels, points.** `SRC/skills/orchestrate/SKILL.md:16` (an `Epic:` line is the parent, "create no other epic"), `:20` (points on a created epic, skipped with the markdown backend), `:21` (`--no-inherit-labels`, `human-gate`, `area:`, `lane:`, acceptance criteria technical only). `SRC/skills/roadmap/references/story-points.md:3`.
- **E-8. How an existing track bead is recognised, and why the command writes the line itself.** The key is the description line `Plan: {{plan_path}}, Track {{track}}` (`SRC/templates/task.md:4`); lane orchestrate already keys on it (`SRC/skills/team/references/lanes.md:41`); code reads it in `track_lane` (`SRC/scripts/workflow_core/team_pending.py:49-60`). A project override of the template wins over the plugin's (`SRC/scripts/workflow_core/specs.py:251-257`) and may drop the line, so the template alone cannot guarantee the key.
- **E-9. Team mode rules, and that lane plans are in scope.** `SRC/skills/team/SKILL.md:26-28` (labels, assignee, `external:` beads, lead once with `beads_sync`, else each member their own tracks); `SRC/skills/team/references/lanes.md:26-29` (lane label and line, external beads, lane beads) and `:40-43` (lane orchestrate: check-plan first, missing beads only, routes of these tracks, close the lane bead, "Record no gate"). In scope: `.planning/roadmap.md:153` ("every mode of the orchestrate stage moves into code: team lanes, workspace repositories, SDD labels"). Actor from the git email: `SRC/skills/team/SKILL.md:11`.
- **E-10. Workspace rules, including the fetch and the push.** `SRC/skills/orchestrate/SKILL.md:24` (child branch, fetch, worktree with `--repository`, `Repo:` and `Reads:` in the description, `Reads:` presence outside team mode; "A parent track (`Repo: .` or none) uses the parent's branch and worktree, and its bead and route get no `repo`"); `SRC/skills/team/references/workspace.md:8` ("It creates the parent's `feat/<topic>` from the parent's default branch and pushes it").
- **E-11. SDD rules, and where `<topic>` comes from.** SDD: `SRC/skills/sdd/SKILL.md:23`; `SRC/skills/orchestrate/SKILL.md:16`. Outside lanes `<topic>` is the spec's: `SRC/references/stage-contract.md:34` ("`<topic>` from `.planning/specs/<date>-<topic>-design.md`") and `SRC/skills/plan/SKILL.md:17` ("Commit the plan on the spec's `feat/<topic>` branch"). The plan-file-name rule is for lane branches: `SRC/skills/team/references/lanes.md:3`, `SRC/scripts/workflow_core/team_pending.py:40-46`.
- **E-12. What recording the gate does, and the shipped refusal.** `SRC/scripts/workflow_core/lifecycle_cli.py:375-382` (`--epic`, prep refusal), `:454` (idempotency key), `:467-470` (team sharing, epic set in progress), `:178-180` (a shipped workflow is refused with exit 2); `docs/reference/cli.md:107`; evidence form `SRC/skills/orchestrate/SKILL.md:26`.
- **E-13. Does `gin record orchestration-ready` require `plan_approved` today? No; only the skill does.** `SRC/skills/orchestrate/SKILL.md:16` ("Require `plan_approved`"); `_record_command` (`lifecycle_cli.py:370-437`) has checks for `requirement-confirmed` and `plan-approved` and none of earlier gates for `orchestration-ready`; `_record_refusal` (`lifecycle_cli.py:172-196`) refuses only a shipped workflow.
- **E-14. The command creates the track worktrees.** `.planning/roadmap.md:158` ("creates worktrees per `project.worktree`").
- **E-15. Gates, evidence, approvals, and JSON keys stay.** `.planning/roadmap.md:49` ("Gates, evidence, and approvals do not change") and `:50` ("add keys, never rename or remove them"). These two lines say nothing about the router or other commands; that is A-18.
- **E-16. Where a worktree goes when the command runs inside a linked worktree.** Under that checkout's top level: `SRC/scripts/workflow_core/worktrees.py:27-28`. `git worktree list` in this repository shows track worktrees nested under `.claude/worktrees/simpler-install/.planning/worktrees/`.
- **E-17. Markdown backend.** `gin task` serves both backends (`SRC/scripts/workflow_core/tasks.py:221-222`); points are skipped (`SRC/skills/orchestrate/SKILL.md:20`); the epic stays unchanged at record (`docs/reference/cli.md:107`).
- **E-18. What tests force the thin skill to keep, and which phrases they pin.**
  Keep: the setup guard and contract read for every stage (`tests/workflow_core/test_token_budget.py:208-217`); the hand-off line and `gin goal` text (`tests/workflow_core/test_stage_handoff.py:22-30`); "`sdd` skill" on at most 2 lines that contain "sdd" (`test_token_budget.py:155-156`); "`team` skill" with exactly one `project.team` line (`test_token_budget.py:169-170`), and `lanes.md` outside the stage chain (`:172`); the `references/lanes.md` pointer (`tests/workflow_core/test_skill_routing.py:424-426`); no `gin rules` (`test_token_budget.py:113-115`); `skills/orchestrate/SKILL.md` present in every build (`tests/workflow_core/test_harness_packaging.py:29`).
  Pinned phrases that leave: `tests/workflow_core/test_assignments.py:53-57`, `:66-70`; `tests/workflow_core/test_skill_routing.py:60-63`, `:66-71`, `:269-274`, `:328-332`, `:432-434`, `:509-512`, `:523-526`, `:585-586`, `:626`; `tests/install_smoke_test.sh:192`.
- **E-19. Budgets.** Each stage chain is capped at 12,000 characters (`tests/workflow_core/test_token_budget.py:77-79`), counted in characters, not bytes (`SRC/scripts/workflow_core/budget.py:65-66`); "An epic that moves text into the CLI moves its budget test too" (`.planning/roadmap.md:52`). Plan chain today: `SKILL.md` 5,611 + `plan-schema.md` 3,315 + `stage-contract.md` 3,050 = 11,976 characters (`wc -m`), 24 free.
- **E-20. Team mode must stay supported and be checked on the team's project.** `.planning/roadmap.md:44-45`.
- **E-21. Docs that name the stage, in two languages.** `docs/index.md:3`; `docs/getting-started.md:7-13,67-71` and `docs/getting-started.vi.md:10-11,67-71`; `docs/roles.md:7,22`; `docs/reference/skills.md:13,191-194`; `docs/concepts/lifecycle.md:13,17,19`; `docs/concepts/state-model.md:21-24`; `docs/starters/greenfield.md:90,93,138`; `docs/starters/brownfield.md:334,352`; `README.md:83`; `docs/guides/ai-strategy.md:89-97`; `docs/guides/team.md:97` and `docs/guides/team.vi.md:97`; `docs/guides/sdd.md:216`; `docs/guides/workspace.md:99`; `docs/guides/use-cases.md:35`; `docs/guides/claude-workflow.md:68`; `docs/guides/windows.md:98` and `docs/guides/windows.vi.md:98`. The `.vi.md` twins of `index`, `roles`, `reference/skills`, `starters/greenfield`, and `starters/brownfield` exist. A CLI command needs a heading in `docs/reference/cli.md`: `tests/workflow_core/test_docs_coverage.py:43-48`.
- **E-22. A platform check belongs in the spec.** `.planning/roadmap.md:46` ("Every epic checks in its discuss whether a Claude Code feature already does the job").
- **E-23. A measured value belongs in the ship note.** `.planning/roadmap.md:64` ("An epic that targets a number records the measured value before and after in its ship note").
- **E-24 (was A-11). A waived `plan_approved` counts.** The router gives a waived gate the status `waived` (`SRC/scripts/workflow_core/router.py:388-389`) and passes it like a satisfied one (`router.py:439-445`). `gin state` reads team gates from the epic bead (`SRC/scripts/workflow_core/lifecycle_cli.py:599-605`).
- **E-25 (was part of A-13). No rollback after a failure.** `.planning/roadmap.md:164` ("a run that fails halfway must resume cleanly"); `SRC/skills/team/references/lanes.md:43` ("After a failure, run it again: it creates only the missing beads"); `SRC/skills/orchestrate/SKILL.md:22` ("after fixing the configuration, run it again; the beads stay").
- **E-26 (was part of A-2). Exit 1 for findings or a refusal, exit 2 for usage, identity, or host problems.** `SRC/skills/team/SKILL.md:8` ("exit 1 means findings or a rejection to report, exit 2 means an identity, usage, or host problem to fix first"); `SRC/scripts/workflow_core/lifecycle_cli.py:382` (a rejection returns 1) and `:373` (a usage error returns 2).
- **E-27. The `kind:` label decides the approval policy.** `docs/reference/cli.md:105` ("in team mode it uses the policy of that kind").

## Assumptions

Ids keep their first numbers. A-2 (output and exit codes) is now D-6 and E-26; A-7 is part of D-2; A-11 is E-24; A-14 is replaced by D-3.

- **A-1. `--plan` is required.** Reversible: making it optional later breaks no caller. Alternative: take the plan from the `plan_approved` evidence, which adds a lookup that can fail.
- **A-3. Check everything first, write after; `--check` stops after the checks.** Reversible: the flag can be dropped. Alternative: keep the skill's order (create beads, then resolve routes, "the beads stay"), which leaves beads behind for a plan that cannot be routed.
- **A-4. A re-run never updates, closes, or deletes an existing bead, except that a lane plan run closes its lane bead (E-9); a difference from the plan is a warning.** Reversible: an `--update` mode can be added. Alternative: sync beads to the plan, which could overwrite notes or close work in progress.
- **A-5. An epic the command creates gets its title from the spec's first heading and `kind:<kind>` from the spec's `Kind:` line.** Reversible with `gin task update`. Alternative: `--title`; or leave the kind label off (the default kind is `capability`), which would mislabel a technical workflow and, in team mode, apply the wrong approval policy (E-27).
- **A-6. `gin routes resolve` and its tracks file stay as they are; the command calls `resolve` in process and writes no routes file.** Reversible. Alternative: retire the subcommand, which would break hand-written flows.
- **A-8. An existing worktree on its expected branch counts as done; a path on another branch, or a missing `feat/<topic>` base (the spec's topic, E-11), is a phase 1 diagnostic.** Reversible. Alternative: fail on any existing directory, as `gin worktree create` does (`SRC/scripts/workflow_core/worktrees.py:38-39`), which would break resume.
- **A-9. The `## orchestrate` sections of the `team` and `sdd` skills and the two orchestrate sections of `lanes.md` keep their headings and their rules, and gain one line that names the command; moving the rule text into the CLI is left to `gin-workflow-stage-brief`.** Reversible: text only. Alternative: cut the rules now, which risks losing one before the stage brief carries it.
- **A-10. The command prints the `gin goal` text and the `Next:` line itself.** Reversible. Alternative: the skill runs `gin goal` as a second call.
- **A-12. The command creates git worktrees only; dependency install and the baseline stay with the `worktrees` skill at execute.** Reversible. Alternative: run project setup in the command, which makes it slow and able to fail for reasons outside orchestration.
- **A-13. A per-workflow file lock serialises two runs.** Reversible. Alternative: no lock, relying on the key line of E-8, which two runs at once could both miss.
- **A-15. The thin skill is capped at 2,500 characters by a test.** Reversible: one number. Alternative: no own cap, only the 12,000 chain cap.
- **A-16. The hand-over of D-1 is text in the plan skill that runs the command; `gin record plan-approved` gains no side effect.** Reversible: text only. Alternative: `gin record plan-approved --orchestrate`, which hides bead and worktree creation inside a gate record.
- **A-17. The epic sets no pass/fail number for itself; it records before and after.** Reversible. The phase gate (median context under 120K) belongs to the whole phase. Alternative: a target such as "orchestrate takes at most 3 model turns".
- **A-18 (was part of E-15). The router, `gin record`, `gin routes`, `gin worktree`, `gin team claim`, and `gin team sync` keep their behaviour; the router still returns the stage `orchestrate` while the gate is unmet.** Reversible: each can change in a later epic. Alternative: drop the `orchestrate` stage from the router, which changes the `gin state` JSON that gin-console reads.

## Not verified

- The product brief (a private Claude Doc) was not read. The 22% share, "epic 3", and any open question of the brief that belongs to this epic are known only through the roadmap. If the brief holds a decision about orchestrate, it is missing here.
- The platform check was not made against the Claude Code docs; it rests on the roadmap's own statements.
- No command, test, or budget tool was run. The plan chain size (11,976) is a `wc -m` sum over the three files the plan chain was assumed to hold; `stage_chain` itself was not run to confirm the chain has only these three.
- The cost of the tracker calls was not measured. A plan of 7 tracks needs about 7 creates, a few dependency calls, one list, and the record; the context-boundaries spec measured 4 `bd` calls at about 5 seconds in a row, so a run may take tens of seconds. Whether that needs a progress line is undecided.
- How `gin task create` returns the new bead id on each backend, `check_plan_repos`, `specs.design_doc`, `team_beads.sync`, `team_beads.shared_gates`, and `team_beads.track_worktree` were located but not read in full. In particular, D-4 rests on `gin state` reading the epic bead's `gates` (`lifecycle_cli.py:599-605`); whether that read works without `team.beads_sync` was not checked.
- Which `<topic>` names the parent's `feat/<topic>` in a team workspace (the spec's or the plan's) was not settled from the text read; they differ only when the spec and the plan have different slugs.
- Team mode, a workspace, and the SDD layout cannot be exercised on this machine; their paragraphs restate skill text.
- Disagreements found:
  - The epic and the roadmap cite `routes.py:53` for `resolve`; the definition is at `routes.py:54` (line 53 is blank).
  - Who creates a solo track worktree is stated twice: the orchestrate skill (`SRC/skills/orchestrate/SKILL.md:24`) and the execute skill (`SRC/skills/execute/SKILL.md:17`, "one per track for `project.worktree: always`"), and the `worktrees` skill names execute (`SRC/skills/worktrees/SKILL.md:16`). The draft follows the epic: the command creates them.
  - The `worktrees` skill says "Native tool first" (`SRC/skills/worktrees/SKILL.md:19`), while the epic has the command create the worktrees (`.planning/roadmap.md:158`). The draft follows the roadmap.
  - `docs/reference/cli.md:107` says `orchestration-ready` records that "beads, dependencies, and the worktree exist", but the code checks none of the three; the command would be the first place that makes the sentence true.
  - `<topic>` is not a disagreement (corrected): the spec's name rules outside lanes and the plan's name rules lane branches (E-11).
