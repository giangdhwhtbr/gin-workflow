# Track 7 rule inventory: the other stage skills

Base commit: `2784452e`. Every path is relative to `plugins/gin-workflow/src/`. A `Source` line number refers to the base commit.

## skills/discuss/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 1 | Description: clarify a requirement into a confirmed design spec before any planning, tasks, or code | `skills/discuss/SKILL.md:3` | none |  |
| 2 | The skill runs at `effort: high` and may call `gin stage *` | `skills/discuss/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 3 | First step: without a `Stage brief:` above, run `gin stage discuss`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/discuss/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 4 | Turn a requirement into a confirmed design | `skills/discuss/SKILL.md:14` | none |  |
| 5 | The user starts with an idea, not a Beads task; never ask them to run `gin task` during discovery | `skills/discuss/SKILL.md:14` | none |  |
| 6 | Roadmap epic: `/discuss <epic-id>` starts from `gin task show`, `gin task comments`, and the roadmap entry | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 7 | Stop if the id is missing, not an epic, or closed | `skills/discuss/SKILL.md:16` | none |  |
| 8 | Warn if the dependencies of the epic are still open | `skills/discuss/SKILL.md:16` | none |  |
| 9 | With comments, before any clarifying question: read the description, then each comment in `created_at` order | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 10 | Summarise the current understanding: goal, scope, what the comments changed, dependencies that shipped or changed | `skills/discuss/SKILL.md:16` | none |  |
| 11 | Ask the user to confirm or correct that summary | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 12 | This confirmation does not count against `project.max_questions` | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 13 | Never ask which comments to keep | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 14 | Write no comment except `[gin learn]` per `learn` | `skills/discuss/SKILL.md:16` | `test_learn_comments_from_every_stage` |  |
| 15 | Leave `[gin learn]` comments out of the summary and of `Comments considered:` | `skills/discuss/SKILL.md:16` | none |  |
| 16 | Markdown task backend: no comments; say so in one sentence and continue | `skills/discuss/SKILL.md:16` | `test_roadmap_epic_reads_comments_in_time_order` |  |
| 17 | Pass `--workflow-id <epic-id>` to every `state` and `record` call and never create another epic | `skills/discuss/SKILL.md:16` | none |  |
| 18 | Run `gin task list --parent <id> --label prep --all --json`; warn about each open prep task (title, assignee) and continue | `skills/discuss/SKILL.md:16` | `test_discuss_reads_prep_tasks` |  |
| 19 | Use the outputs that closed prep tasks name in their close reason | `skills/discuss/SKILL.md:16` | none |  |
| 20 | Read the epic's kind (`kind:` label, default `capability`) and follow epic kinds | `skills/discuss/SKILL.md:16` | none |  |
| 21 | Hard gate: no code, scaffolding, implementation skill, plan, or Beads task until the user explicitly confirms the design | `skills/discuss/SKILL.md:18` | none |  |
| 22 | The gate applies to every request, however simple | `skills/discuss/SKILL.md:18` | none |  |
| 23 | A simple design can be a few sentences, but it is still presented and confirmed | `skills/discuss/SKILL.md:18` | none |  |
| 24 | Step 1: send code lookups and behavior checks to `gin:agent-researcher` as the brief's mode rules say | `skills/discuss/SKILL.md:22` | `test_discuss_and_plan_delegate_exploration_to_researcher` |  |
| 25 | Step 1: weakest model at `low` to locate code, middle model at `medium` for cross-module checks, returning `file:line` evidence | `skills/discuss/SKILL.md:22` | none |  |
| 26 | Step 1: the main session reads only the lines needed to confirm claims before writing them | `skills/discuss/SKILL.md:22` | none |  |
| 27 | Step 1: several independent subsystems: say so first, help decompose into sub-projects with their own spec, plan, and implementation, and discuss only the first | `skills/discuss/SKILL.md:22` | none |  |
| 28 | Step 2: one question per message, multiple choice when possible | `skills/discuss/SKILL.md:23` | none |  |
| 29 | Step 2: without a roadmap epic, settle the kind first unless the request makes it obvious; a refactor, migration, or dependency upgrade is technical | `skills/discuss/SKILL.md:23` | `test_discuss_settles_the_kind_of_every_epic` |  |
| 30 | Step 2: the kind question does not count against `project.max_questions` | `skills/discuss/SKILL.md:23` | none |  |
| 31 | Step 2: then follow epic kinds | `skills/discuss/SKILL.md:23` | `test_discuss_settles_the_kind_of_every_epic` |  |
| 32 | Step 2: `project.max_questions` (`max_questions` in the brief, default 8) caps the clarifying questions in total | `skills/discuss/SKILL.md:23` | `test_discuss_settles_the_kind_of_every_epic` |  |
| 33 | Step 2: a question with a sensible default goes into the spec as an assumption | `skills/discuss/SKILL.md:23` | none |  |
| 34 | Step 2: at the cap, stop, say the scope is too large or unclear, and propose a split into smaller epics or list the remaining answers as assumptions for one review | `skills/discuss/SKILL.md:23` | none |  |
| 35 | Step 2: do not number questions against the cap; it is a ceiling, and only what changes the design is asked | `skills/discuss/SKILL.md:23` | none |  |
| 36 | Step 2: cover purpose, constraints, success criteria, edge cases, risks, dependencies, and assumptions | `skills/discuss/SKILL.md:24` | none |  |
| 37 | Step 3: propose 2–3 approaches with trade-offs; lead with the recommendation and why | `skills/discuss/SKILL.md:25` | none |  |
| 38 | Step 3: challenge assumptions that create risk; YAGNI | `skills/discuss/SKILL.md:25` | none |  |
| 39 | Step 4: sections scaled to complexity, a few sentences up to ~300 words; confirm each before moving on | `skills/discuss/SKILL.md:26` | none |  |
| 40 | Step 4: cover architecture, components, data flow, error handling, testing | `skills/discuss/SKILL.md:26` | none |  |
| 41 | Step 4: small units with one purpose and clear interfaces; existing patterns; only targeted improvements that serve the goal | `skills/discuss/SKILL.md:26` | none |  |
| 42 | Step 5: write the spec to `.planning/specs/YYYY-MM-DD-<topic>-design.md` from `gin specs template design-spec.md` | `skills/discuss/SKILL.md:27` | none |  |
| 43 | Step 5: `Epic: <id>` for a roadmap epic; with comments, end `## Goal and scope` with the confirmed summary and the `Comments considered:` line | `skills/discuss/SKILL.md:27` | `test_spec_records_comments_considered` |  |
| 44 | Step 5: user stories from `specs template user-story.md` | `skills/discuss/SKILL.md:27` | none |  |
| 45 | Step 5: the `Points:` line per **Points** | `skills/discuss/SKILL.md:27` | `test_discuss_scores_every_workflow` |  |
| 46 | Step 5: commit on `feat/<topic>`, created from the base branch if needed, never on `main`/`master` | `skills/discuss/SKILL.md:27` | none |  |
| 47 | Step 5: with `11-GLOSSARY.md` in the codebase docs folder (`.planning/codebase/`), name business concepts with its `confirmed` English terms | `skills/discuss/SKILL.md:28` | `test_discuss_and_plan_use_confirmed_glossary_terms` |  |
| 48 | Step 5: add a missing term as `proposed` and list it under the assumptions of the spec | `skills/discuss/SKILL.md:28` | none |  |
| 49 | Step 6: fix inline placeholders, contradictions, a scope too large for one plan, and requirements readable two ways | `skills/discuss/SKILL.md:29` | none |  |
| 50 | Step 6: every user story has acceptance criteria | `skills/discuss/SKILL.md:29` | none |  |
| 51 | Step 6: legacy layout: `gin specs lint --spec <path>` must print `ok`; `record requirement-confirmed` refuses the spec otherwise | `skills/discuss/SKILL.md:29` | none |  |
| 52 | Step 7: name the spec path and ask the user to review it before the plan is written | `skills/discuss/SKILL.md:30` | none |  |
| 53 | Step 7: apply changes and repeat step 6 until the user explicitly confirms | `skills/discuss/SKILL.md:30` | none |  |
| 54 | Step 8: `gin record requirement-confirmed --evidence <spec-path> --actor <user-id>` | `skills/discuss/SKILL.md:31` | none |  |
| 55 | Step 8: without a roadmap epic, pass `--workflow-id <topic>` and name it in the spec as `Workflow: <topic>` | `skills/discuss/SKILL.md:31` | none |  |
| 56 | Points, in every layout and in team mode: score per `story-points.md` into the `Points:` line before review | `skills/discuss/SKILL.md:33` | `test_discuss_scores_every_workflow` |  |
| 57 | Points: once `requirement-confirmed` is recorded and the workflow has an epic, write it with `gin points ... --stage discuss` | `skills/discuss/SKILL.md:33` | `test_discuss_scores_every_workflow` |  |
| 58 | Points: a refusal never blocks this stage | `skills/discuss/SKILL.md:33` | none |  |
| 59 | Exit: done only when the user confirmed the summarized understanding and the gate is recorded | `skills/discuss/SKILL.md:37` | none |  |
| 60 | Exit: return `requirement_confirmed`; the next stage is `plan`; do not invoke it | `skills/discuss/SKILL.md:37` | none |  |

## skills/plan/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 61 | Description: turn a confirmed requirement into a durable, Beads-ready implementation plan with routed tracks | `skills/plan/SKILL.md:3` | `tests/install_smoke_test.sh:185` |  |
| 62 | The skill runs at `effort: high` and may call `gin stage *` | `skills/plan/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 63 | First step: without a `Stage brief:` above, run `gin stage plan`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/plan/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 64 | A plan an engineer with zero context could execute: decisions, exact files, interfaces, named tests | `skills/plan/SKILL.md:14` | none |  |
| 65 | DRY, YAGNI, TDD | `skills/plan/SKILL.md:14` | none |  |
| 66 | Step 1: require `requirement_confirmed` (`gin state`) | `skills/plan/SKILL.md:18` | `test_step_one_reads_comments_newer_than_the_spec` |  |
| 67 | Step 1: unclear objectives, constraints, non-goals, or success criteria: stop and return to `discuss` | `skills/plan/SKILL.md:18` | none |  |
| 68 | Step 1: independent subsystems in the spec: one plan per subsystem | `skills/plan/SKILL.md:18` | none |  |
| 69 | Step 1: with an `Epic:` line, run `gin task comments <epic> --json` and take the comments, other than `[gin learn]`, newer than the timestamp of `Comments considered:`; all of them without that line | `skills/plan/SKILL.md:18` | `test_step_one_reads_comments_newer_than_the_spec`, `test_learn_comments_from_every_stage` |  |
| 70 | Step 1: with any, summarise the description and those comments in time order and ask whether to continue or return to `/discuss <epic>` | `skills/plan/SKILL.md:18` | `test_step_one_reads_comments_newer_than_the_spec` |  |
| 71 | Step 1: write nothing to the spec or the bead except `[gin learn]` per `learn` | `skills/plan/SKILL.md:18` | none |  |
| 72 | Step 1: markdown backend: no comments; say so | `skills/plan/SKILL.md:18` | `test_step_one_reads_comments_newer_than_the_spec` |  |
| 73 | Step 1: a `- TQ-<n>:` line under `## Open Technical Questions` of the design doc (the spec in the legacy layout) without a `Decision:` line: ask the user about each, one per message, 2–3 options, recommendation first | `skills/plan/SKILL.md:18` | `test_plan_resolves_open_questions_first` |  |
| 74 | Step 1: write `Decision: <answer>` under it and carry the decisions into Approach Options and the Recommended Approach | `skills/plan/SKILL.md:18` | `test_plan_resolves_open_questions_first` |  |
| 75 | Step 1: commit these edits with the plan; `record plan-approved` refuses while a question is open | `skills/plan/SKILL.md:18` | `test_plan_resolves_open_questions_first` |  |
| 76 | Step 2: save to `.planning/plans/YYYY-MM-DD-<feature>.md` in the format of `plan-schema.md` | `skills/plan/SKILL.md:19` | none |  |
| 77 | Step 2: start with Goal, Architecture, Tech Stack, and Global Constraints verbatim from the spec | `skills/plan/SKILL.md:19` | none |  |
| 78 | Step 2: commit the plan on the `feat/<topic>` branch of the spec | `skills/plan/SKILL.md:19` | none |  |
| 79 | Step 3: map files first, one responsibility per file | `skills/plan/SKILL.md:20` | none |  |
| 80 | Step 4: a track is the smallest unit with its own test cycle that a reviewer could reject independently | `skills/plan/SKILL.md:21` | none |  |
| 81 | Step 4: fold setup, config, and docs into the track that needs them | `skills/plan/SKILL.md:21` | none |  |
| 82 | Step 5: each track has Metadata: dependencies, `Provider role:`, `Model:`, `Effort:` (omitted when the catalog lists no efforts), `Why:` | `skills/plan/SKILL.md:22` | `test_plan_skill_and_schema_use_catalog_routes` |  |
| 83 | Step 5: `Human gate:` when a person must act: credentials, production access, a manual or third-party approval | `skills/plan/SKILL.md:22` | none |  |
| 84 | Step 5: Files with line ranges, and `Decisions`, `Interfaces`, and `Tests` as the schema shows | `skills/plan/SKILL.md:22` | `test_plan_skill_asks_for_decisions_interfaces_and_tests` |  |
| 85 | Step 5: code only for an exact signature, schema, or migration | `skills/plan/SKILL.md:22` | `test_plan_skill_asks_for_decisions_interfaces_and_tests` |  |
| 86 | Step 5: a track on the catalog's first model also has a `Steps` block | `skills/plan/SKILL.md:22` | `test_plan_skill_requires_steps_on_the_first_model` |  |
| 87 | Step 5: a roadmap entry with `Tracks:` is the start, and each track gets its `Area:` | `skills/plan/SKILL.md:22` | none |  |
| 88 | Step 6: choose `Model:` and `Effort:` from the main harness catalog with the Route Rubric; explain in `Why:` | `skills/plan/SKILL.md:23` | `test_planning_and_orchestration_contracts_require_portable_route_guidance` |  |
| 89 | Step 6: with unclear requirements, ask or return to `discuss` | `skills/plan/SKILL.md:23` | none |  |
| 90 | Step 6: send code lookups and behavior checks to `gin:agent-researcher` as the mode rules say, weakest/`low` or middle/`medium`, for `file:line` citations | `skills/plan/SKILL.md:23` | `test_discuss_and_plan_delegate_exploration_to_researcher` |  |
| 91 | Step 6: declare `execution_strategy` as in the schema | `skills/plan/SKILL.md:23` | none |  |
| 92 | Step 7: no TBD/TODO, "add error handling", "write tests for the above", "similar to Task N", or undefined names | `skills/plan/SKILL.md:24` | none |  |
| 93 | Step 8: every requirement maps to a track; names and signatures agree across tracks | `skills/plan/SKILL.md:25` | none |  |
| 94 | Step 8: business concepts use the `confirmed` English terms of `11-GLOSSARY.md`; fix inline | `skills/plan/SKILL.md:25` | `test_discuss_and_plan_use_confirmed_glossary_terms` |  |
| 95 | Step 9: run `gin orchestrate --plan <path> --workflow-id <id> --check` and fix every finding before asking for approval | `skills/plan/SKILL.md:26` | `test_plan_skill_checks_with_orchestrate` |  |
| 96 | Step 9: it covers the provider role, `Model:`, and `Effort:` of each track | `skills/plan/SKILL.md:26` | `test_planning_and_orchestration_contracts_require_portable_route_guidance` |  |
| 97 | Step 10: ask for explicit approval, outside team mode with each due: production-impacting parallel work, a change of execution strategy, skipping a worktree `project.worktree` asks for | `skills/plan/SKILL.md:27` | `test_plan_skill_asks_the_three_approvals` |  |
| 98 | Step 10: then `gin record plan-approved` with its flags; the id is the `Epic:` or `Workflow:` of the spec | `skills/plan/SKILL.md:27` | `test_handover_repeats_step_10_of_the_plan_skill` |  |
| 99 | Step 10: outside team mode then `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`, with `--no-worktrees` when the skip was approved | `skills/plan/SKILL.md:27` | `test_plan_skill_runs_orchestrate_outside_team_mode` |  |
| 100 | Step 10: record the approvals in the notes of the epic (`gin task update <epic> --notes`) | `skills/plan/SKILL.md:27` | none |  |
| 101 | Exit: return `plan_approved`; do not begin execution | `skills/plan/SKILL.md:31` | `test_plan_skill_runs_orchestrate_outside_team_mode` |  |
| 102 | Exit: when the command ran, show its goal and `Next:` lines verbatim | `skills/plan/SKILL.md:31` | none |  |

## skills/plan/plan-schema.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 103 | Section order of a plan: Objective, Route Rubric, Requirement Analysis, Approach Options, Scope, Execution Strategy, Tasks, Integration, Validation, Notes | `skills/plan/plan-schema.md:1-93` | none |  |
| 104 | Choose the weakest model that can do the work | `skills/plan/plan-schema.md:7` | none |  |
| 105 | Raise the model for broad context or design judgement | `skills/plan/plan-schema.md:8` | none |  |
| 106 | Raise the effort for intrinsic difficulty: intricate logic, many edge cases, long chains of steps | `skills/plan/plan-schema.md:9` | none |  |
| 107 | Three kinds of work with their model and effort | `skills/plan/plan-schema.md:11-15` | `test_planning_and_orchestration_contracts_require_portable_route_guidance` |  |
| 108 | Unclear requirements never raise the model or effort | `skills/plan/plan-schema.md:17` | none |  |
| 109 | Requirement Analysis: problem statement, success criteria, constraints, non-goals | `skills/plan/plan-schema.md:19-23` | none |  |
| 110 | Two options with summary, pros, and cons, then the recommended one with its rationale | `skills/plan/plan-schema.md:25-38` | none |  |
| 111 | Scope: in scope and out of scope | `skills/plan/plan-schema.md:40-42` | none |  |
| 112 | The `execution_strategy` YAML block with `mode`, `workers.mode`, and `rationale` | `skills/plan/plan-schema.md:46-52` | none |  |
| 113 | Valid pairings: `direct` with `sequential`, `worker` with `parallel` | `skills/plan/plan-schema.md:54` | none |  |
| 114 | Every track is dispatched at its manifest route; `mode` only schedules | `skills/plan/plan-schema.md:55` | none |  |
| 115 | `workers.mode` never contains provider model names, commands, credentials, or methodology | `skills/plan/plan-schema.md:56` | none |  |
| 116 | `Dependencies`: `none`, `Track N`, or `Tracks N, M`, separated by `,` or `;`, with an optional note in parentheses | `skills/plan/plan-schema.md:60` | none |  |
| 117 | `Repo`: workspace only, the path this track changes, `.` for the parent | `skills/plan/plan-schema.md:61` | none |  |
| 118 | `Reads`: workspace only, optional, paths this track reads and never edits, comma-separated | `skills/plan/plan-schema.md:62` | `test_skills_and_developer_carry_the_reads_repositories` |  |
| 119 | `Files`: one entry per file, indented; the check reads the leading backticked paths after an optional `Create`, `Modify`, `Test`, or `Delete`; notes are ignored | `skills/plan/plan-schema.md:63` | none |  |
| 120 | Three example entries for `Files` | `skills/plan/plan-schema.md:64-66` | none |  |
| 121 | `Provider role`, `Model`, `Effort`, `Why` with these labels | `skills/plan/plan-schema.md:67-70` | `test_planning_and_orchestration_contracts_require_portable_route_guidance` |  |
| 122 | `Human gate`: omit, or what a person must do; `/goal` runs stop before the track and its dependents | `skills/plan/plan-schema.md:71` | none |  |
| 123 | Acceptance criteria are strictly technical | `skills/plan/plan-schema.md:72` | none |  |
| 124 | Estimated complexity: low, medium, or high | `skills/plan/plan-schema.md:73` | none |  |
| 125 | `Decisions`, `Interfaces`, `Tests` and what each holds | `skills/plan/plan-schema.md:74-76` | `test_plan_schema_shows_the_four_blocks` |  |
| 126 | `Steps`: exact steps, only on the first model of the catalog | `skills/plan/plan-schema.md:77` | `test_plan_schema_shows_the_four_blocks` |  |
| 127 | Integration: branch and merge strategy | `skills/plan/plan-schema.md:82-84` | none |  |
| 128 | Validation: tests, type checks, manual steps | `skills/plan/plan-schema.md:86-89` | none |  |
| 129 | The user may override `Model:` and `Effort:` before plan approval | `skills/plan/plan-schema.md:92` | none |  |
| 130 | Merge-holds apply only to the parent bead | `skills/plan/plan-schema.md:93` | none |  |
| 131 | Track beads close upon passing tests and review, to unblock dependents | `skills/plan/plan-schema.md:93` | none |  |

## skills/orchestrate/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 132 | Description: mirror one approved plan into Beads tracks, resolve routes, and prepare an isolated workspace | `skills/orchestrate/SKILL.md:3` | none |  |
| 133 | The skill runs at `effort: low` and may call `gin stage *` | `skills/orchestrate/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 134 | First step: without a `Stage brief:` above, run `gin stage orchestrate`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/orchestrate/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 135 | One command turns an approved plan into tracks, routes, dependencies, worktrees, and the `orchestration_ready` gate | `skills/orchestrate/SKILL.md:14` | `test_orchestrate_skill_is_thin` |  |
| 136 | Beads is the only source of status, ownership, readiness, dependencies, blockers, and closure | `skills/orchestrate/SKILL.md:14` | none |  |
| 137 | Step 1: ask for approval before production-impacting parallel work, a change of execution strategy, and skipping a worktree `project.worktree` asks for | `skills/orchestrate/SKILL.md:18` | `test_orchestrate_and_worktrees_follow_the_settings` |  |
| 138 | Step 1: record each in the notes of the epic once the command has created it | `skills/orchestrate/SKILL.md:18` | none |  |
| 139 | Step 2: run `gin orchestrate --plan <path> --workflow-id <id> --actor <id>`, with `--no-worktrees` when the skip was approved | `skills/orchestrate/SKILL.md:19` | `test_orchestrate_skill_is_thin`, `test_orchestrate_and_worktrees_follow_the_settings` |  |
| 140 | Step 3, exit 1: show every diagnostic, fix what the configuration or the plan allows without changing scope, run it again | `skills/orchestrate/SKILL.md:20` | none |  |
| 141 | Step 3: never create beads by hand | `skills/orchestrate/SKILL.md:20` | `test_orchestrate_skill_is_thin` |  |
| 142 | Step 3, exit 2: report the cause and stop | `skills/orchestrate/SKILL.md:20` | none |  |
| 143 | Exit: return `orchestration_ready`; do not begin execution | `skills/orchestrate/SKILL.md:24` | none |  |
| 144 | Exit: show verbatim the `gin goal --workflow-id <workflow>` text the command printed | `skills/orchestrate/SKILL.md:26` | `test_orchestrate_keeps_the_goal_text` |  |
| 145 | Exit: end with the `Next: /clear, then /gin:execute <id-1> <id-2>` line of the command | `skills/orchestrate/SKILL.md:26` | `test_orchestrate_and_ship_end_with_the_handoff_line` |  |

## skills/ship/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 146 | Description: present integration options for completed work, run the approved one, and close out beads and ledgers | `skills/ship/SKILL.md:3` | none |  |
| 147 | The skill runs at `effort: low` and may call `gin stage *` | `skills/ship/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 148 | First step: without a `Stage brief:` above, run `gin stage ship`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/ship/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 149 | Order: check, confirm reviews, reconcile knowledge, present options, run the approved command, hand off | `skills/ship/SKILL.md:14` | none |  |
| 150 | Step 1: run `gin ship check --workflow-id <id>` once | `skills/ship/SKILL.md:18` | `test_ship_skill_calls_the_cli` |  |
| 151 | Step 1: show each `warn` line and a failure as printed; stop on a failure | `skills/ship/SKILL.md:18` | none |  |
| 152 | Step 1: a `skipped` `qa` step: tell the user the QA check was skipped | `skills/ship/SKILL.md:18` | `test_ship_runs_the_gin_qa_check` |  |
| 153 | Step 1: a `warn` `qa` step lists missing or stale cases that `project.qa_check: warn` lets through | `skills/ship/SKILL.md:18` | none |  |
| 154 | Step 1: the `qa-track` skill, Ship check, covers a failed one | `skills/ship/SKILL.md:18` | `test_ship_runs_the_gin_qa_check` |  |
| 155 | Step 1: a `parity` line lists what the parity proof does not show; `project.parity_proof` (`off`, `warn`, `block`) decides whether it stops the ship | `skills/ship/SKILL.md:18` | none |  |
| 156 | Step 2: confirm that the review of each track is approved or waived; the CLI cannot read this with `project.review_ledger` off | `skills/ship/SKILL.md:19` | `test_ship_skill_keeps_the_review_confirmation` |  |
| 157 | Step 2: send a track that is neither back to `/gin:review` | `skills/ship/SKILL.md:19` | none |  |
| 158 | Step 2: when `branch review` fails, do step 3 first, then follow its `next:` line | `skills/ship/SKILL.md:19` | `test_ship_skill_sends_a_failed_branch_review_to_the_reviewer` |  |
| 159 | Step 2: `gin:code-reviewer` reviews the branch diff as the reviewer of the `review` skill | `skills/ship/SKILL.md:19` | `test_ship_skill_sends_a_failed_branch_review_to_the_reviewer` |  |
| 160 | Step 2: `gin reviewer record --branch` records its two verdicts | `skills/ship/SKILL.md:19` | `test_ship_skill_sends_a_failed_branch_review_to_the_reviewer` |  |
| 161 | Step 2: on `changes requested`, reopen the track that owns the finding (`gin task reopen`) and fix it there | `skills/ship/SKILL.md:19` | none |  |
| 162 | Step 3: before the options, reconcile knowledge per `learn` and commit the records on the feature branch | `skills/ship/SKILL.md:20` | `test_ship_writes_knowledge_before_the_options` |  |
| 163 | Step 3: a commit after approval may touch only the specs, reviews, and knowledge folders | `skills/ship/SKILL.md:20` | `test_ship_writes_knowledge_before_the_options` |  |
| 164 | Step 4: present exactly the options that `gin ship check` printed, without extra explanation | `skills/ship/SKILL.md:21` | none |  |
| 165 | Step 4: the four options on a named branch | `skills/ship/SKILL.md:22` | none |  |
| 166 | Step 4: the three options on a detached HEAD (externally managed) | `skills/ship/SKILL.md:23` | none |  |
| 167 | Step 5: get approval of the chosen option, then run it with the `--workflow-id` and `--base` of the check | `skills/ship/SKILL.md:24` | `test_ship_skill_passes_actor_only_to_merge_and_close` |  |
| 168 | Step 5: `--actor <id>` only on `merge` and `close` of a standalone bead | `skills/ship/SKILL.md:24` | `test_ship_skill_passes_actor_only_to_merge_and_close` |  |
| 169 | Step 5: run `merge` and `pr` with the long timeout of the harness or in the background | `skills/ship/SKILL.md:24` | none |  |
| 170 | Step 5: merge with `gin ship merge` | `skills/ship/SKILL.md:25` | `test_ship_skill_calls_the_cli` |  |
| 171 | Step 5: pull request with `gin ship pr`; detached HEAD adds `--branch <name>` | `skills/ship/SKILL.md:26` | `test_ship_skill_calls_the_cli` |  |
| 172 | Step 5: after the pull request merged on the host, `gin ship close`; `--evidence <pr-url>` after a squash merge | `skills/ship/SKILL.md:27` | `test_ship_skill_calls_the_cli` |  |
| 173 | Step 5: keep with `gin ship keep` | `skills/ship/SKILL.md:28` | `test_ship_skill_calls_the_cli` |  |
| 174 | Step 5: `gin ship discard` lists what it deletes; show the list, and run `--confirm discard` only after the user typed `discard` | `skills/ship/SKILL.md:29` | `test_ship_skill_passes_confirm_only_after_the_typed_word`, `test_discard_without_flag_lists_and_exits_1` |  |
| 175 | Step 6, exit 1: report the `cause:`, `done:`, and `next:` lines as printed; do not retry | `skills/ship/SKILL.md:30` | `test_ship_skill_splits_exit_1_from_exit_2` |  |
| 176 | Step 6: a failed suite goes to the `debugging` skill | `skills/ship/SKILL.md:30` | none |  |
| 177 | Step 6: a change after approval needs the last approved track reopened (`gin task reopen`) and reviewed again | `skills/ship/SKILL.md:30` | none |  |
| 178 | Step 6: a base that cannot fast-forward and a merge conflict go to the user; never rebase the base | `skills/ship/SKILL.md:30` | none |  |
| 179 | Step 6, exit 2: report `error:` and `next:`; never run a refused command again | `skills/ship/SKILL.md:30` | `test_ship_skill_splits_exit_1_from_exit_2` |  |
| 180 | Step 6: when `next:` names a missing flag, ask the user, never guess: `--base <branch>`, or `--actor <id>` on `merge` or `close`; then run the command again with it | `skills/ship/SKILL.md:30` | `test_ship_skill_splits_exit_1_from_exit_2` |  |
| 181 | Step 6: keep `--base` on every later `gin ship` command | `skills/ship/SKILL.md:30` | `test_ship_skill_splits_exit_1_from_exit_2` |  |
| 182 | Step 7: a repository that is a plugin or marketplace source installed on this host: refresh the installed snapshot of each platform (`docs/reference/troubleshooting.md`) | `skills/ship/SKILL.md:31` | none |  |
| 183 | Step 8: list `gin task ready --exclude-label prep`, grouped by readiness and non-overlapping file scope, and mark which can run in parallel | `skills/ship/SKILL.md:32` | `test_ship_handoff_lists_ready_tasks_without_prep` |  |
| 184 | Step 8: then the dependent epics that received a `[gin ship]` comment | `skills/ship/SKILL.md:32` | `test_handoff_lists_commented_epics` |  |
| 185 | Step 8: the `/steward` line when `gin ship pr` printed it | `skills/ship/SKILL.md:32` | none |  |
| 186 | Step 8: end with `Next: /clear, then /gin:execute <id-1> <id-2>` | `skills/ship/SKILL.md:32` | `test_orchestrate_and_ship_end_with_the_handoff_line` |  |
| 187 | Exit: return `shipped`; do not start another lifecycle stage | `skills/ship/SKILL.md:36` | none |  |

## skills/workflow/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 188 | Description: route current durable state to exactly one guarded lifecycle stage, or diagnose a held workflow | `skills/workflow/SKILL.md:3` | none |  |
| 189 | The skill runs at `effort: medium` and may call `gin stage *` | `skills/workflow/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 190 | First step: without a `Stage brief:` above, run `gin stage workflow`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/workflow/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 191 | Evaluate state and invoke one stage only | `skills/workflow/SKILL.md:14` | none |  |
| 192 | Step 1: run `gin state --format json [--workflow-id ID]` | `skills/workflow/SKILL.md:17` | none |  |
| 193 | Step 1: it replays the event stream, applies waivers, and returns the stage, decision, gates, evidence, and remedies | `skills/workflow/SKILL.md:17` | `test_unblock_process_gate_and_state_reflects_waiver` |  |
| 194 | Step 2: the five gates in order | `skills/workflow/SKILL.md:18` | none |  |
| 195 | Step 2: each is `satisfied`, `waived`, `unmet`, or `unknown` | `skills/workflow/SKILL.md:18` | none |  |
| 196 | Step 2: `unknown` means the tracker or event log could not be read; apply the remedy and never waive that gate with `unblock` | `skills/workflow/SKILL.md:18` | none |  |
| 197 | Step 2: blocked state routes to `progress` | `skills/workflow/SKILL.md:18` | none |  |
| 198 | Step 3: keep the returned stage, decision, evidence, and remedies | `skills/workflow/SKILL.md:19` | none |  |
| 199 | Step 3: invoke exactly the skill of that stage with a fresh context limited to it, and stop | `skills/workflow/SKILL.md:19` | none |  |
| 200 | Never invoke a second stage from the result of the first; never loop | `skills/workflow/SKILL.md:21` | none |  |
| 201 | Inspect with `gin state`: gate table, decision, evidence, remedies | `skills/workflow/SKILL.md:24` | none |  |
| 202 | Waive with `gin unblock --gate GATE --reason TEXT --actor ID [--follow-up TASK_ID]` | `skills/workflow/SKILL.md:25` | `test_unblock_process_gate_and_state_reflects_waiver` |  |
| 203 | The safety gate `review_approved` requires `--follow-up` | `skills/workflow/SKILL.md:25` | none |  |
| 204 | `implementation_complete` and `shipped` cannot be waived | `skills/workflow/SKILL.md:25` | none |  |
| 205 | Clear a blocker with `gin unblock --clear-blocker --reason TEXT --actor ID` (audited `blocker.cleared` event) | `skills/workflow/SKILL.md:26` | none |  |

## skills/progress/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 206 | Description: report Beads task status, blockers, open waivers, and next ready work without mutating anything | `skills/progress/SKILL.md:3` | none |  |
| 207 | The skill runs at `effort: low` and may call `gin stage *` | `skills/progress/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 208 | First step: without a `Stage brief:` above, run `gin stage progress`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/progress/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 209 | Read-only status report | `skills/progress/SKILL.md:14` | none |  |
| 210 | Step 1: query `gin task list --status open,in_progress`, `gin task ready --exclude-label prep`, `gin task blocked`, and `gin task show <id>` for requested tasks | `skills/progress/SKILL.md:16` | `test_ready_work_excludes_prep_tasks` |  |
| 211 | Step 1: for a milestone, `gin task list --parent <milestone-id> --all --json` gives the epics and `gin task list --parent <epic> --all --json` the tracks of each | `skills/progress/SKILL.md:16` | `tests/install_smoke_test.sh:202` |  |
| 212 | Step 1: children labelled `prep` are reported apart from the tracks, with assignee and status | `skills/progress/SKILL.md:16` | none |  |
| 213 | Milestone: `--milestone <id>`, else the single `active` one of `gin milestone list --json`; run `gin milestone show <id> --json` | `skills/progress/SKILL.md:17` | `test_progress_reports_milestone_approvals_and_qa_state` |  |
| 214 | Milestone: start with two or three plain-language sentences: on track or how many working days late (`overflow_days`), and what blocks it | `skills/progress/SKILL.md:17` | `test_progress_reports_milestone_approvals_and_qa_state` |  |
| 215 | Milestone: show `deadline`, `finish`, `overflow_days`, `lanes`, and one line per epic with `status`, `spec_confirmed`, `remaining_days`, `warnings` | `skills/progress/SKILL.md:17` | none |  |
| 216 | Milestone: list the `[gin quick]` comments of the milestone and its epics: branch, pull request, author, date | `skills/progress/SKILL.md:17` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` |  |
| 217 | Milestone: with no or several active ones and no `--milestone`, show the `forecast` line of `gin milestone list --json` and say why | `skills/progress/SKILL.md:17` | none |  |
| 218 | Milestone: markdown backend or a non-zero exit: say milestone data is unavailable and give the error | `skills/progress/SKILL.md:17` | none |  |
| 219 | Spec: per epic, show `spec_confirmed`, unknown when null | `skills/progress/SKILL.md:18` | none |  |
| 220 | QA state: run the QA state check of `qa-track` when it applies; without it, say the QA state was skipped | `skills/progress/SKILL.md:19` | `test_progress_reports_milestone_approvals_and_qa_state` |  |
| 221 | Step 2: group as Pending, Active, Complete, and Failed | `skills/progress/SKILL.md:20` | none |  |
| 222 | Step 2: recommend active dependencies first, then ready work by priority, then root blockers | `skills/progress/SKILL.md:20` | none |  |
| 223 | Step 3: add review status (close reason or notes of the track) and gate state (`gin state --format json`) when relevant | `skills/progress/SKILL.md:21` | `test_progress_and_team_name_the_ledger_setting` |  |
| 224 | Step 3: add recent `/quick` runs (`recent_quick` in `gin state`) | `skills/progress/SKILL.md:21` | none |  |
| 225 | Step 4: report open waivers (`waived(<reason>)`) and check their follow-up tasks with `gin task show`, so waivers do not become a habit | `skills/progress/SKILL.md:22` | `test_progress_reports_milestone_approvals_and_qa_state` |  |
| 226 | Step 5: with Beads, per open epic, list each `[gin question] <track>:` comment without a newer `[gin answer] <track>:`, with date and text, as open questions for the BA | `skills/progress/SKILL.md:23` | `test_progress_reports_milestone_approvals_and_qa_state` |  |
| 227 | Step 5: the markdown backend has no comments | `skills/progress/SKILL.md:23` | none |  |
| 228 | Step 6: label worker and worktree details as derived runtime metadata, never authoritative state | `skills/progress/SKILL.md:24` | none |  |
| 229 | Step 7: return the report; never mutate state or chain into another stage | `skills/progress/SKILL.md:25` | none |  |

## skills/quick/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 230 | Description: small, low-risk change without plan or beads: confirm, implement, verify per rigor, report | `skills/quick/SKILL.md:3` | none |  |
| 231 | The skill runs at `effort: medium` and may call `gin stage *` | `skills/quick/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 232 | First step: without a `Stage brief:` above, run `gin stage quick`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/quick/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 233 | A fast path for a small, low-risk change | `skills/quick/SKILL.md:14` | none |  |
| 234 | No plan, no beads, no lifecycle gates | `skills/quick/SKILL.md:14` | none |  |
| 235 | Usage: `/gin:quick [--epic <id> \| --milestone <id>]` | `skills/quick/SKILL.md:14` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` |  |
| 236 | Step 1: restate the requirement in 1–3 lines and get the confirmation of the user | `skills/quick/SKILL.md:16` | none |  |
| 237 | Step 2: estimate the changed files and source modules; tests and docs of a module count as that module | `skills/quick/SKILL.md:17` | none |  |
| 238 | Step 2: run `gin quick-check --changed-files N --modules M --format json` | `skills/quick/SKILL.md:17` | `test_quick_check_allows_small_change_with_rigor_commands` |  |
| 239 | Step 2, `refused`: stop and point to `/gin:discuss` (strict rigor needs a `requirement_confirmed` waiver first) | `skills/quick/SKILL.md:18` | `test_quick_check_refuses_strict_without_waiver` |  |
| 240 | Step 2, `escalate`: stop and recommend the full lifecycle | `skills/quick/SKILL.md:19` | `test_quick_check_escalates_over_threshold_or_multiple_modules` |  |
| 241 | Step 2, `allowed`: continue with the returned `verify_commands`, `run_at`, and `review` mode | `skills/quick/SKILL.md:20` | `test_quick_scopes_tests_by_run_at` |  |
| 242 | Step 3: run `gin rules --files <files to change>` and follow its output | `skills/quick/SKILL.md:21` | `test_rules_injected_only_into_implement_and_review_paths` |  |
| 243 | Step 3: implement; a failing test first when behavior changes | `skills/quick/SKILL.md:21` | none |  |
| 244 | Step 4: run every returned `verify_commands` entry fresh and keep its output | `skills/quick/SKILL.md:22` | none |  |
| 245 | Step 4: scope tests to the changed files, when the runner supports it, with `push`, or under `easy` rigor with `track` | `skills/quick/SKILL.md:22` | `test_quick_scopes_tests_by_run_at` |  |
| 246 | Step 4: with `host`, `verify_commands` holds only lint and typecheck | `skills/quick/SKILL.md:22` | `test_quick_scopes_tests_by_run_at`, `test_quick_check_reports_run_at_and_host_drops_the_pre_push_commands` |  |
| 247 | Step 4: an entry named `<package>:<name>` runs in the `<package>` directory | `skills/quick/SKILL.md:22` | `test_quick_check_lists_package_checks_by_package_path` |  |
| 248 | Step 5, `independent`: one review per the `review` skill with a fresh session or subagent | `skills/quick/SKILL.md:24` | none |  |
| 249 | Step 5, `self_check`: re-read the diff: no debug leftovers, no secrets, tests cover the change | `skills/quick/SKILL.md:25` | none |  |
| 250 | Step 6: grown beyond the estimate: re-run `quick-check`; on `escalate`, stop and recommend the full lifecycle | `skills/quick/SKILL.md:26` | none |  |
| 251 | Step 7: commit per the Git section of the brief; on `main`/`master`, first `git switch -c quick/<slug>` | `skills/quick/SKILL.md:27` | none |  |
| 252 | Step 7: in solo mode, or on an existing feature branch, do not push | `skills/quick/SKILL.md:27` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` |  |
| 253 | Step 8: `gin record quick-completed` with its evidence format and `--actor <id>` | `skills/quick/SKILL.md:28` | none |  |
| 254 | Step 9: report a summary of the change and the verify output | `skills/quick/SKILL.md:29` | none |  |
| 255 | Never create plans, beads, or gates | `skills/quick/SKILL.md:31` | none |  |

## skills/gin/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 256 | Description: start or continue a workflow from one command and stop only where a person decides | `skills/gin/SKILL.md:3` | none |  |
| 257 | The skill runs at `effort: medium` and may call `gin stage *` | `skills/gin/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 258 | First step: without a `Stage brief:` above, run `gin stage gin`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/gin/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` |  |
| 259 | Invoke the skill of each stage in turn and stop only where this skill says | `skills/gin/SKILL.md:14` | none |  |
| 260 | Every stage rule stays in its stage skill | `skills/gin/SKILL.md:14` | none |  |
| 261 | A stage that says not to invoke the next stage returns here, and you invoke it | `skills/gin/SKILL.md:14` | `test_the_contract_sends_a_stage_back_to_the_router` |  |
| 262 | `<id>` is the workflow id of the brief, or the one the last step used | `skills/gin/SKILL.md:14` | none |  |
| 263 | Check the arguments in this order | `skills/gin/SKILL.md:17` | none |  |
| 264 | No argument: continue the workflow of the brief with the loop | `skills/gin/SKILL.md:18` | none |  |
| 265 | No argument and `Workflow: none bound`: ask what to build; the answer is a new request | `skills/gin/SKILL.md:18` | none |  |
| 266 | A pull request URL: the proof of a team gate; the team rules of the brief decide; without them, say it is of no use here and stop | `skills/gin/SKILL.md:19` | `test_team_rules_name_the_gate_commands` |  |
| 267 | One word is an id: first read `gin task show <id> --json` and the `Gates:` line of `gin prime --workflow-id <id>` | `skills/gin/SKILL.md:20` | `test_router_reads_a_one_word_id_before_binding_it` |  |
| 268 | `gin stage gin --workflow-id <id>` binds the session for the next bare `/gin`, so run it only for an id you keep | `skills/gin/SKILL.md:20` | `test_router_reads_a_one_word_id_before_binding_it` |  |
| 269 | A bead that is not an epic: refuse it and name `/gin:execute <id>` | `skills/gin/SKILL.md:21` | `test_router_stops_and_hands_off` |  |
| 270 | No bead and every gate `unmet`: report that nothing has the id, start nothing, and stop | `skills/gin/SKILL.md:22` | none |  |
| 271 | Otherwise run `gin stage gin --workflow-id <id>` | `skills/gin/SKILL.md:23` | `test_router_reads_a_one_word_id_before_binding_it` |  |
| 272 | A roadmap epic (label `roadmap`) with `requirement_confirmed` unmet: invoke `discuss` with the id | `skills/gin/SKILL.md:23` | none |  |
| 273 | Any other: continue from the state of the new brief with the loop | `skills/gin/SKILL.md:23` | none |  |
| 274 | New request 1: name the id of a workflow that is not complete in one line, then go on | `skills/gin/SKILL.md:25` | none |  |
| 275 | New request 2: `gin:agent-researcher` estimates the changed files and source modules; tests and docs count as their module | `skills/gin/SKILL.md:26` | `test_router_sizes_a_new_request` |  |
| 276 | New request 2: run `gin quick-check --changed-files N --modules M --format json` | `skills/gin/SKILL.md:26` | `test_router_sizes_a_new_request` |  |
| 277 | `allowed`: invoke `quick` with the request; when it reports its summary, stop | `skills/gin/SKILL.md:27` | `test_router_sizes_a_new_request` |  |
| 278 | `escalate` or `refused`: invoke `discuss` with the request | `skills/gin/SKILL.md:28` | `test_router_sizes_a_new_request` |  |
| 279 | Exit 2 of `quick-check`: report the error and stop | `skills/gin/SKILL.md:29` | none |  |
| 280 | New request 3: when `quick` stops on `escalate` or `refused`, invoke `discuss` with the request | `skills/gin/SKILL.md:30` | none |  |
| 281 | New request 4: once `discuss` recorded its gate, `<id>` is the workflow id of that `gin record` call; go on with the loop | `skills/gin/SKILL.md:31` | none |  |
| 282 | Loop: act on `Stage:` and `decision:` of the brief | `skills/gin/SKILL.md:34` | none |  |
| 283 | Loop: after each step run `gin state --format json --workflow-id <id>` and act on its `stage` and `decision`, until a stop | `skills/gin/SKILL.md:34` | `test_router_passes_the_workflow_id_to_state` |  |
| 284 | A question to the user pauses the loop; the answer resumes it | `skills/gin/SKILL.md:34` | none |  |
| 285 | `hold`: report the gates, evidence, and remedies, name `/gin:workflow <id>` for the unblock commands, and stop | `skills/gin/SKILL.md:35` | none |  |
| 286 | `complete`: report it and stop | `skills/gin/SKILL.md:36` | none |  |
| 287 | `discuss`, `orchestrate`, `ship`: invoke that skill with `<id>` | `skills/gin/SKILL.md:37` | `test_router_names_the_stage_skills_and_the_handover` |  |
| 288 | `plan`: read `plan-handover.md` and follow it | `skills/gin/SKILL.md:38` | `test_router_names_the_stage_skills_and_the_handover` |  |
| 289 | `execute`: invoke `execute` with no track id; it runs `gin:run-tracks` with the `Workflow` tool, and the user's `/gin` is the request to run it | `skills/gin/SKILL.md:39` | `test_router_stops_and_hands_off` |  |
| 290 | `auto_execute=false`: stop after the step of this run that satisfied `orchestration_ready` | `skills/gin/SKILL.md:41` | `test_router_stops_and_hands_off` |  |
| 291 | A `/gin` that starts at stage `execute` runs execute whatever the value | `skills/gin/SKILL.md:41` | none |  |
| 292 | Progress: note the gates before each step | `skills/gin/SKILL.md:44` | none |  |
| 293 | Progress: invoke the same stage again only after a gate changed or, for execute, a track closed or a `[gin answer]` comment was recorded | `skills/gin/SKILL.md:44` | none |  |
| 294 | Progress: without it, stop and report what the stage reported; for execute, its `reason` and each track it left with its `next` | `skills/gin/SKILL.md:44` | none |  |
| 295 | Stops: end every stop with `Next: /clear, then /gin` | `skills/gin/SKILL.md:47` | `test_router_stops_and_hands_off` |  |
| 296 | Stops: a message that waits for the user (a question, the ship options) ends without it | `skills/gin/SKILL.md:47` | none |  |
| 297 | Stops: the report of `complete` ends with `Next: /clear` | `skills/gin/SKILL.md:47` | `test_router_stops_and_hands_off` |  |

## skills/gin/plan-handover.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 298 | A subagent drafts the plan in a fresh context; the user approves it here | `skills/gin/plan-handover.md:3` | none |  |
| 299 | Step 1: one subagent with the `Agent` tool, type `general-purpose`, no `model` argument | `skills/gin/plan-handover.md:5` | `test_handover_runs_the_plan_skill_to_step_9` |  |
| 300 | Step 1: the prompt holds the workflow id, the spec path when known, and the instructions, and nothing of this conversation | `skills/gin/plan-handover.md:5` | none |  |
| 301 | Prompt: invoke `gin:plan` for the workflow, steps 1 to 9, and stop before step 10 | `skills/gin/plan-handover.md:6` | `test_handover_runs_the_plan_skill_to_step_9` |  |
| 302 | Prompt: ask the user nothing, record nothing, run `gin orchestrate` only with `--check` | `skills/gin/plan-handover.md:6` | none |  |
| 303 | Prompt: return the plan path; one line per track; the approvals step 10 lists as due; the open questions, with what step 1 would ask | `skills/gin/plan-handover.md:6` | `test_handover_runs_the_plan_skill_to_step_9` |  |
| 304 | Prompt: without a plan, return no plan and the reason | `skills/gin/plan-handover.md:6` | none |  |
| 305 | Step 2: ask the open questions one per message, then start a new subagent with the answers and the plan path when there is one | `skills/gin/plan-handover.md:7` | none |  |
| 306 | Step 3: no plan: report the reason, record nothing, and stop | `skills/gin/plan-handover.md:8` | none |  |
| 307 | Step 4: show the track summary and the plan path, and ask for approval with each approval that is due | `skills/gin/plan-handover.md:9` | none |  |
| 308 | Step 4: a change starts a new subagent with the request and the plan path; ask again once it returns a plan | `skills/gin/plan-handover.md:9` | none |  |
| 309 | Step 5: on approval, `gin record plan-approved` with its flags, then `gin orchestrate`, with `--no-worktrees` when the skip was approved | `skills/gin/plan-handover.md:10` | `test_handover_repeats_step_10_of_the_plan_skill` |  |
| 310 | Step 5: record the approvals in the notes of the epic (`gin task update <epic> --notes`) | `skills/gin/plan-handover.md:10` | none |  |
| 311 | Step 5: show the goal line that `gin orchestrate` printed, then go back to the loop | `skills/gin/plan-handover.md:10` | none |  |
| 312 | Step 5: team rules in the brief replace this step | `skills/gin/plan-handover.md:10` | none |  |

## references/epic-kinds.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 313 | One kind per epic: `capability`, `technical`, or `parity`; without a `kind:` label it is `capability` | `references/epic-kinds.md:3` | `test_invalid_or_several_kind_labels_are_errors` |  |
| 314 | The kind is the `kind:` label; the spec repeats it on a `Kind:` line, which the gate checks | `references/epic-kinds.md:6` | `test_record_requirement_refuses_an_epic_kind_mismatch` |  |
| 315 | Add the line to a technical or parity spec; a capability spec may omit it | `references/epic-kinds.md:8` | none |  |
| 316 | In a change folder (`project.layout: sdd`) `01-proposal.md` carries `Epic: <id>` and the `Kind:` line; with the legacy layout the design spec does | `references/epic-kinds.md:8` | none |  |
| 317 | A label and a line that disagree, two `kind:` labels, an unknown kind, or an unreadable tracker make `gin` refuse the epic and name the cause | `references/epic-kinds.md:8` | `test_mismatch_names_both_kinds`, `test_invalid_or_several_kind_labels_are_errors` |  |
| 318 | Epic without a label: ask once which kind it is, then run `gin task update <epic> --add-label kind:<kind>` | `references/epic-kinds.md:11` | none |  |
| 319 | Capability: discuss as usual, with stories, use cases, and diagrams | `references/epic-kinds.md:14` | none |  |
| 320 | Technical: technical questions only; no user stories, use cases, or activity diagrams | `references/epic-kinds.md:17` | none |  |
| 321 | Technical, legacy layout: start from `gin specs template technical-design.md` | `references/epic-kinds.md:19` | none |  |
| 322 | Technical, SDD: write `03-design.md`; `01-proposal.md` still exists and says `Kind: technical`; `02-spec-delta.md` may be missing | `references/epic-kinds.md:19` | none |  |
| 323 | Parity: read the confirmed `Kind: legacy` asset folders of the behaviour to keep | `references/epic-kinds.md:22` | none |  |
| 324 | Parity: write a `Parity with:` line that names them as backticked paths, in `01-proposal.md` with SDD | `references/epic-kinds.md:22` | none |  |
| 325 | Parity: ask for, and write, stories or REQs only for the deltas | `references/epic-kinds.md:22` | none |  |
| 326 | Approval: `team.approvals.requirement_confirmed` may hold one policy per kind | `references/epic-kinds.md:25` | none |  |
| 327 | Approval: `gin team check --gate requirement_confirmed <url> --workflow-id <epic>` applies the policy of the epic's kind | `references/epic-kinds.md:25` | none |  |
