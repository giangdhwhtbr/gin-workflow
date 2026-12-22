# Track 6 rule inventory: execute and its helper skills

Base commit: `b25b71f9`. Every path is relative to `plugins/gin-workflow/src/`. A `Source` line number refers to the base commit, and a `kept` line number to the tree of the rewrite.

## skills/execute/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 1 | Description: implement and validate ready work at its manifest route, one track in the session or every unattended track in a workflow | `skills/execute/SKILL.md:3` | `test_execute_skill_has_three_paths` | |
| 2 | The skill runs at `effort: medium` and may call `gin stage *` | `skills/execute/SKILL.md:4-5` | `test_stage_skills_inline_the_brief_and_the_fallback` | |
| 3 | First step: without a `Stage brief:` above, run `gin stage execute`; add `--workflow-id <id>` for a workflow the brief does not show | `skills/execute/SKILL.md:10` | `test_stage_skills_inline_the_brief_and_the_fallback` | |
| 4 | Require `orchestration_ready` | `skills/execute/SKILL.md:15` | none | |
| 5 | Standalone bead: claim it first, because `record` sets it `in_progress` and a later claim is refused | `skills/execute/SKILL.md:15` | none | |
| 6 | Standalone bead: record it as its own epic with `gin record orchestration-ready` and its flags | `skills/execute/SKILL.md:15` | none | |
| 7 | Standalone bead: route it with `gin routes resolve` before dispatch | `skills/execute/SKILL.md:15` | none | |
| 8 | A `roadmap` epic with no confirmed spec: refuse and recommend discuss | `skills/execute/SKILL.md:15` | none | |
| 9 | Never record that epic as its own epic | `skills/execute/SKILL.md:15` | none | |
| 10 | Resume first: list `in_progress` tracks of the epic without `prep`; if empty, use `task ready` without `prep` | `skills/execute/SKILL.md:16` | `test_execute_excludes_prep_tasks` | |
| 11 | Claim with `task update <id> --claim` | `skills/execute/SKILL.md:16` | none | |
| 12 | A bead labelled `prep` is not a track: refuse it | `skills/execute/SKILL.md:16` | none | |
| 13 | Take file scope and validation intent from the plan track, or from the description and acceptance criteria of a standalone unit | `skills/execute/SKILL.md:17` | none | |
| 14 | Review critically and raise concerns before starting | `skills/execute/SKILL.md:17` | none | |
| 15 | One worktree per track for `project.worktree: always`, or `parallel` with a parallel execution strategy (`worktrees` skill) | `skills/execute/SKILL.md:18` | `test_execute_follows_worktree_ledger_and_run_at` | |
| 16 | Always a worktree when the mode rules of the brief ask for one | `skills/execute/SKILL.md:18` | none | |
| 17 | Otherwise commit on `feat/<topic>` in the current checkout; a standalone bead on `feat/<bead-id>` from the base | `skills/execute/SKILL.md:18` | `test_tracks_push_only_in_team_mode` | |
| 18 | Follow the `Steps` of the track; without them derive the steps, test first, from the acceptance criteria, `Interfaces`, and `Tests` | `skills/execute/SKILL.md:21` | `test_execute_and_developer_follow_steps_or_derive_them` | |
| 19 | Keep changes minimal and in scope | `skills/execute/SKILL.md:21` | none | |
| 20 | Read the shape appendix for the `shape` of the brief before editing | `skills/execute/SKILL.md:22` | none | |
| 21 | Run `gin rules --files <scope files>` and give its output to the `developer` agent | `skills/execute/SKILL.md:23` | `test_rules_injected_only_into_implement_and_review_paths` | |
| 22 | Rules never widen the scope | `skills/execute/SKILL.md:23` | `test_developer_agent_reports_normalized_status` | |
| 23 | On a `greenfield` project, tooling setup starts from the `suggest` snippets of `gin setup doctor --format json` | `skills/execute/SKILL.md:24` | `test_greenfield_tooling_task_uses_rule_tool_check_snippets` | |
| 24 | Validate immediately and keep the command output as evidence | `skills/execute/SKILL.md:25` | none | |
| 25 | Do not proceed while tests fail or acceptance criteria are unmet | `skills/execute/SKILL.md:25` | none | |
| 26 | Stop and ask on a blocker, a plan gap, an unclear instruction, or repeated validation failure; do not guess | `skills/execute/SKILL.md:26` | none | |
| 27 | The bead stays in progress with a `gin task update <id> --notes` entry | `skills/execute/SKILL.md:26` | none | |
| 28 | A failure goes to the `debugging` skill | `skills/execute/SKILL.md:26` | none | |
| 29 | Post your learnings and those of each worker as `[gin learn]` per `learn` | `skills/execute/SKILL.md:27` | `test_learn_comments_from_every_stage` | |
| 30 | Dispatch each track with the six-step loop | `skills/execute/SKILL.md:30` | `test_in_session_loop_is_unchanged` | |
| 31 | `gin routes dispatch --workflow-id <w> --task-id <id> --json` gives the route | `skills/execute/SKILL.md:31` | `test_execute_skill_delegates_via_routes_dispatch` | |
| 32 | Implement the track as the mode rules of the brief say | `skills/execute/SKILL.md:32` | none | |
| 33 | Bounded context: track text, file scope, `gin rules` output, worktree path, `Reads:` checkouts, validation commands, `project.run_at` | `skills/execute/SKILL.md:32` | `test_execute_follows_worktree_ledger_and_run_at`, `test_skills_and_developer_carry_the_reads_repositories` | |
| 34 | Never pass the parent transcript or secrets | `skills/execute/SKILL.md:32` | none | |
| 35 | A track routed to `qa` also follows the `qa-track` skill | `skills/execute/SKILL.md:32` | `test_execute_names_qa_track_on_demand` | |
| 36 | On `done`, check the commits and command output, then request review | `skills/execute/SKILL.md:33` | none | |
| 37 | On `needs_clarification`, answer from the spec or plan and re-dispatch at the same route with the excerpt | `skills/execute/SKILL.md:34` | `test_execute_skill_delegates_via_routes_dispatch` | |
| 38 | Otherwise (Beads) post `[gin question] <track>: <question>` on the epic, ask the user, and leave the bead `in_progress` with a note | `skills/execute/SKILL.md:34` | none | |
| 39 | On resume, a newer `[gin answer] <track>:` comment answers the question | `skills/execute/SKILL.md:34` | none | |
| 40 | On `failed` with `invalid_result_contract` and new commits in the worktree, check them as on `done` | `skills/execute/SKILL.md:35` | none | |
| 41 | On another `failed`, escalate with `--escalate "<reason>"` and re-dispatch in the same worktree | `skills/execute/SKILL.md:35` | `test_execute_skill_delegates_via_routes_dispatch`, `test_in_session_loop_is_unchanged` | |
| 42 | On exit 2 of the escalation, ask the user | `skills/execute/SKILL.md:35` | none | |
| 43 | On `blocked`, ask the user | `skills/execute/SKILL.md:36` | none | |
| 44 | Read the delegation policy and the result contract before dispatching | `skills/execute/SKILL.md:37` | none | |
| 45 | Request review with the `review` skill as its implementer and wait for the outcome | `skills/execute/SKILL.md:40` | none | |
| 46 | With `mode: self_check` run no reviewer agent: do the self check and record it with `gin reviewer record` | `skills/execute/SKILL.md:40` | `test_self_check_mode_runs_no_reviewer` | |
| 47 | Close the bead once tests and review pass, with `gin task close <id> --reason "<evidence>"` | `skills/execute/SKILL.md:41` | `test_close_reason_names_both_verdicts` | |
| 48 | The reason names both verdicts, the reviewer or `self_check`, the cycle count, and the finding count | `skills/execute/SKILL.md:41` | `test_close_reason_names_both_verdicts`, `test_execute_follows_worktree_ledger_and_run_at` | |
| 49 | Closing unblocks dependents and needs no PR or merge | `skills/execute/SKILL.md:41` | none | |
| 50 | Commit any remaining changes (Git section of the brief) | `skills/execute/SKILL.md:42` | `test_tracks_push_only_in_team_mode` | |
| 51 | Never report "waiting for PR merge" without a real PR link | `skills/execute/SKILL.md:42` | `test_parent_deliverable_vs_track_bead_and_handoff_contracts` | |
| 52 | Unless the mode rules say otherwise, the branch is merged at ship and not pushed, so the suite runs once | `skills/execute/SKILL.md:42` | `test_tracks_push_only_in_team_mode` | |
| 53 | Return `implementation_complete` | `skills/execute/SKILL.md:43` | `test_in_session_loop_is_unchanged` | |
| 54 | Do not invoke `ship` | `skills/execute/SKILL.md:43` | `test_in_session_loop_is_unchanged` | |

## skills/execute/workflow.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 55 | One run covers the tracks that are ready when it starts; repeat steps 1 to 4 until step 1 ends the loop | `skills/execute/workflow.md:3` | `test_workflow_path_repeats_until_nothing_is_ready` | |
| 56 | Run `gin execute prepare --workflow-id <id> --json` | `skills/execute/workflow.md:5` | `test_workflow_path_calls_prepare_run_and_close_in_order` | |
| 57 | On exit 1 or 2 of `prepare`, report the message and stop | `skills/execute/workflow.md:5` | none | |
| 58 | On `status: in_session`, say the `reason` and follow sections 1 to 4 of the skill | `skills/execute/workflow.md:5` | `test_workflow_path_falls_back_on_in_session` | |
| 59 | On `status: nothing_ready`, go to step 5 | `skills/execute/workflow.md:5` | `test_workflow_path_repeats_until_nothing_is_ready` | |
| 60 | Tell the user that Claude Code asks to allow the workflow and that the prompt is expected | `skills/execute/workflow.md:6` | `test_workflow_path_names_the_permission_prompt` | |
| 61 | Call the `Workflow` tool with the name `gin:run-tracks` and `args` set to the JSON of step 1, unchanged | `skills/execute/workflow.md:6` | `test_workflow_path_calls_prepare_run_and_close_in_order` | |
| 62 | The run takes no input: wait for its result | `skills/execute/workflow.md:6` | none | |
| 63 | If the run is declined or stops, say so and stop; the next `/gin:execute` selects the claimed tracks again | `skills/execute/workflow.md:6` | `test_selects_an_in_progress_track_again` | |
| 64 | Write the returned summary, unchanged, to the `results_file` | `skills/execute/workflow.md:7` | none | |
| 65 | Run `gin execute close --workflow-id <id> --results <results_file> --json` | `skills/execute/workflow.md:7` | `test_workflow_path_calls_prepare_run_and_close_in_order` | |
| 66 | On exit 2 of `close`, report the message and stop; exit 1 with JSON goes on to step 4 | `skills/execute/workflow.md:7` | none | |
| 67 | Report one line per track: the action and its detail | `skills/execute/workflow.md:8` | none | |
| 68 | When `push` is set, run its `command` and open no pull request | `skills/execute/workflow.md:8` | `test_workflow_path_pushes_the_lane_and_opens_no_pull_request` | |
| 69 | When `warning` is set, still run the push, then report it and tell the user to run `gin team sync` | `skills/execute/workflow.md:8` | `test_workflow_path_pushes_the_lane_and_opens_no_pull_request` | |
| 70 | A `refused` track ends the loop: report it, go to step 5; it is finished with `/gin:execute <id>` | `skills/execute/workflow.md:8` | `test_workflow_path_stops_on_a_refused_track` | |
| 71 | Report `reason` and each `left` track with its `next` | `skills/execute/workflow.md:9` | none | |
| 72 | Ask the user each question `close` posted; record an answer as `[gin answer] <track>: <answer>` | `skills/execute/workflow.md:9` | none | |
| 73 | When every track is closed, return `implementation_complete`; do not invoke `ship` | `skills/execute/workflow.md:9` | none | |
| 74 | No parallel run when failures are related, the work is exploratory debugging or needs the whole system, or agents would edit the same files | `skills/execute/workflow.md:11` | none | |
| 75 | The summary is the only result: never read a developer or reviewer hand-off | `skills/execute/workflow.md:13` | none | |
| 76 | A track `close` left `in_progress` is finished with `/gin:execute <id>`, not by another run | `skills/execute/workflow.md:13` | `test_held_track_is_left_by_the_next_prepare` | |

## skills/execute/scheduled.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 77 | `--scheduled <workflow_id>` runs one queued item and never asks the user | `skills/execute/scheduled.md:3` | `test_scheduled_page_never_asks` | |
| 78 | An item that needs a person: record why with `gin schedule block` and go on with the next | `skills/execute/scheduled.md:3` | `test_scheduled_page_never_asks` | |
| 79 | `workflow.md` and sections 1 to 4 apply except where this page changes them | `skills/execute/scheduled.md:3` | none | |
| 80 | Outside team mode, an epic whose tracks have no worktree runs in a worktree of its own | `skills/execute/scheduled.md:5` | none | |
| 81 | The branch `feat/<topic>` comes from the evidence of the `orchestration.ready` event | `skills/execute/scheduled.md:5` | none | |
| 82 | `gin worktree checkout <epic> feat/<topic>` when the branch exists, else `gin worktree create <epic> feat/<topic>` | `skills/execute/scheduled.md:5` | none | |
| 83 | Run `prepare` and `close` from that worktree | `skills/execute/scheduled.md:5` | none | |
| 84 | `results_file` is relative to the main checkout: write the summary there, not in the worktree | `skills/execute/scheduled.md:5` | none | |
| 85 | A standalone bead runs in its own worktree on `feat/<bead-id>`, because the main checkout is shared | `skills/execute/scheduled.md:5` | none | |
| 86 | Run an epic through `workflow.md`; step 5 asks nothing | `skills/execute/scheduled.md:6` | none | |
| 87 | While `prepare` returns ready tracks, run again | `skills/execute/scheduled.md:6` | none | |
| 88 | On `nothing_ready` with an open track, block the epic with the `id`, `reason`, and `next` of the first `left` track, and go on | `skills/execute/scheduled.md:6` | none | |
| 89 | A track left with `refused` or `left_in_progress` is never run again here, because `prepare` would select it again; block the epic with its cause and go on | `skills/execute/scheduled.md:7` | none | |
| 90 | Exit 1 or 2 of `prepare` or `close`, or a declined run, blocks the item with the message | `skills/execute/scheduled.md:8` | none | |
| 91 | An epic with `in_session` runs sections 1 to 4 per runnable track, in its track worktree or the epic worktree of step 1 | `skills/execute/scheduled.md:9` | none | |
| 92 | A standalone bead runs sections 1 to 4 in its worktree and is recorded as its own epic | `skills/execute/scheduled.md:9` | none | |
| 93 | On `needs_clarification`, `blocked`, a repeated validation failure, or a review not approved within its cycles: post `[gin question] <track or bead>: ...` on the epic or bead | `skills/execute/scheduled.md:10` | `test_scheduled_page_never_asks` | |
| 94 | Then run `gin schedule block <item> --cause` with the cause and the answer command | `skills/execute/scheduled.md:10` | `test_scheduled_page_never_asks` | |
| 95 | Then leave the bead `in_progress` and go on | `skills/execute/scheduled.md:10` | none | |
| 96 | Never merge, push the base branch, open a pull request, or record another gate than execute records | `skills/execute/scheduled.md:11` | none | |
| 97 | Team: the lane branch is pushed as execute does | `skills/execute/scheduled.md:11` | none | |
| 98 | At the end, `gin schedule remove` for each item of `finished` | `skills/execute/scheduled.md:12` | `test_scheduled_page_never_asks` | |
| 99 | Print one line per item: a finished item with its branch or worktree and its next command | `skills/execute/scheduled.md:12` | none | |
| 100 | A blocked or waiting item with its reason and the resume command, then `gin schedule add <id>` | `skills/execute/scheduled.md:12` | none | |

## skills/execute/references/delegation-policy.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 101 | Each plan track is delegated through `gin routes dispatch --workflow-id <w> --task-id <id> --json` | `skills/execute/references/delegation-policy.md:3` | `test_execute_references_use_dispatch_and_normalized_statuses` | |
| 102 | The dispatcher gives the provider, model, and effort from the assignment manifest | `skills/execute/references/delegation-policy.md:3` | none | |
| 103 | Bounded context: the list of section 3, plus task ID, workflow ID, and retry identity | `skills/execute/references/delegation-policy.md:5` | `test_skills_and_developer_carry_the_reads_repositories` | |
| 104 | Model names, the parent conversation, and secrets are not worker inputs | `skills/execute/references/delegation-policy.md:5` | none | |
| 105 | A `gin:developer` subagent reports one of four statuses; the fields are in the result contract | `skills/execute/references/delegation-policy.md:7` | `test_execute_references_use_dispatch_and_normalized_statuses` | |
| 106 | One task claim and one isolated worktree per worker | `skills/execute/references/delegation-policy.md:7` | `test_execute_references_use_dispatch_and_normalized_statuses` | |
| 107 | A requested route is never lowered; escalation only moves up | `skills/execute/references/delegation-policy.md:7` | `test_review_and_dispatch_skills_keep_their_rules` | |

## skills/execute/references/result-contract.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 108 | A worker result is accepted only with every required field | `skills/execute/references/result-contract.md:3` | `test_developer_result_rejects_a_missing_question_key` | |
| 109 | Eleven required fields with their types | `skills/execute/references/result-contract.md:5-15` | `test_schemas_equal_the_python_schemas`, `test_developer_result_accepts_each_status` | |
| 110 | `task_id` is exactly the dispatched task | `skills/execute/references/result-contract.md:6` | none | |
| 111 | `base` is the commit `HEAD` pointed at before the first edit | `skills/execute/references/result-contract.md:8` | none | |
| 112 | `question` is required with `needs_clarification` | `skills/execute/references/result-contract.md:13` | none | |
| 113 | `self_check` is `recorded` only when `gin reviewer record` exited 0 | `skills/execute/references/result-contract.md:15` | none | |
| 114 | `knowledge_candidates` is optional and normalized to an empty list | `skills/execute/references/result-contract.md:17` | none | |
| 115 | Execute posts `fact` and `evidence` of each entry as `[gin learn]` | `skills/execute/references/result-contract.md:17` | `test_learn_entries_are_posted_on_the_epic` | |
| 116 | An entry without `fact` is reported, not posted | `skills/execute/references/result-contract.md:17` | none | |
| 117 | Reviewer result, one per review, with six fields | `skills/execute/references/result-contract.md:19-25` | `test_schemas_equal_the_python_schemas` | |
| 118 | `findings` holds blocking findings only, each with five fields | `skills/execute/references/result-contract.md:23` | `test_reviewer_result_rejects_a_minor_finding` | |
| 119 | A note never starts a cycle | `skills/execute/references/result-contract.md:24` | none | |
| 120 | `recorded` is true only when `gin reviewer record` exited 0 | `skills/execute/references/result-contract.md:25` | none | |
| 121 | The workflow checks both results against the schemas; the in-session loop reads the same fields from the hand-off | `skills/execute/references/result-contract.md:27` | none | |
| 122 | Missing fields, invalid types, unsupported status, or a mismatched task fail with `invalid_result_contract` | `skills/execute/references/result-contract.md:29` | none | |

## skills/schedule/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 123 | Typed only, at `effort: low` | `skills/schedule/SKILL.md:4-5` | `test_setup_and_one_off_skills_are_typed_only` | |
| 124 | Queues work and starts the run in the same session | `skills/schedule/SKILL.md:10` | none | |
| 125 | Needs Beads and Claude Code | `skills/schedule/SKILL.md:10` | `test_markdown_backend_exits_1` | |
| 126 | Run `gin schedule list`; show `unattended` as suggestions and each `needs_you` item with its `next` | `skills/schedule/SKILL.md:12` | `test_schedule_skill_prints_the_goal_verbatim` | |
| 127 | Show `waiting`, `queued`, and `blocked` in one line each | `skills/schedule/SKILL.md:12` | none | |
| 128 | Ask which items to queue; the default is every suggested item; the answer is the go-ahead to run | `skills/schedule/SKILL.md:13` | none | |
| 129 | Run `gin schedule add <id>...`; report each `refused <id>: <reason>` line and go on with the accepted | `skills/schedule/SKILL.md:14` | `test_schedule_skill_prints_the_goal_verbatim` | |
| 130 | Warn about the usage limit under the two `autoContinueAtUsageLimit` conditions | `skills/schedule/SKILL.md:15` | `test_schedule_skill_prints_the_goal_verbatim` | |
| 131 | Say that gin cannot read managed settings or a `--settings` file | `skills/schedule/SKILL.md:15` | none | |
| 132 | Warn that each permission prompt stops the run | `skills/schedule/SKILL.md:16` | none | |
| 133 | In auto mode the first launch of `gin:run-tracks` asks once and later launches do not | `skills/schedule/SKILL.md:16` | none | |
| 134 | In other modes, answer "Yes, and don't ask again" for it before leaving the session | `skills/schedule/SKILL.md:16` | none | |
| 135 | Print `gin schedule goal` verbatim as a resume line, to paste only if the session stops; add nothing to it | `skills/schedule/SKILL.md:17` | `test_schedule_skill_prints_the_goal_verbatim` | |
| 136 | When it starts with `No goal:`, print it and stop | `skills/schedule/SKILL.md:17` | none | |
| 137 | Start the run now, in this turn, without waiting | `skills/schedule/SKILL.md:18` | none | |
| 138 | Take the first item of `order` of `gin schedule show --format json` | `skills/schedule/SKILL.md:18` | none | |
| 139 | Run `/gin:execute --scheduled <workflow_id>` for it | `skills/schedule/SKILL.md:18` | none | |
| 140 | Repeat until `order` is empty; a blocked item counts as handled | `skills/schedule/SKILL.md:18` | none | |

## skills/worktrees/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 141 | Description: before implementation, detect or create a worktree and, when tests run per track, verify a clean baseline | `skills/worktrees/SKILL.md:3` | none | |
| 142 | Hidden from the menu | `skills/worktrees/SKILL.md:4` | `test_helper_skills_are_hidden_from_the_menu` | |
| 143 | Order: existing isolation, the native tool of the harness, then git; never fight the harness | `skills/worktrees/SKILL.md:9` | none | |
| 144 | Detect with `git rev-parse --git-dir` against `--git-common-dir`, resolved | `skills/worktrees/SKILL.md:13` | none | |
| 145 | A path from `--show-superproject-working-tree` means a submodule: treat it as a normal repo | `skills/worktrees/SKILL.md:14` | none | |
| 146 | Different dirs, no submodule: already isolated; report the path and branch, or "detached HEAD, externally managed", and skip to step 2 | `skills/worktrees/SKILL.md:16` | none | |
| 147 | Never nest worktrees | `skills/worktrees/SKILL.md:16` | `test_a_linked_worktree_places_worktrees_under_the_main_checkout` | |
| 148 | In a normal checkout, create a worktree when `project.worktree` asks for one (the `execute` skill) | `skills/worktrees/SKILL.md:17` | none | |
| 149 | Skipping it needs approval (stage-contract Approvals) | `skills/worktrees/SKILL.md:17` | none | |
| 150 | Use the native worktree tool when there is one; a `git worktree add` beside one makes state the harness cannot manage | `skills/worktrees/SKILL.md:20` | none | |
| 151 | Git fallback under `.planning/worktrees/<track-id>`, one explicit id, no wildcards or unresolved paths | `skills/worktrees/SKILL.md:21` | `test_rejects_unsafe_ids_without_side_effects` | |
| 152 | The root must be ignored: `git check-ignore -q .planning/worktrees`; else add it to `.gitignore` and commit on the feature branch | `skills/worktrees/SKILL.md:22` | none | |
| 153 | New branch: `gin worktree create <track-id> <branch> [base-ref]`; `base-ref` defaults to the current branch | `skills/worktrees/SKILL.md:23` | `test_create_from_current_branch_then_cleanup_twice`, `test_create_from_explicit_base_ref` | |
| 154 | It validates the id and the path and always creates the branch | `skills/worktrees/SKILL.md:23` | `test_rejects_unsafe_ids_without_side_effects` | |
| 155 | Existing branch: `git worktree add .planning/worktrees/<track-id> <branch>` | `skills/worktrees/SKILL.md:24` | none | |
| 156 | A branch is checked out in only one worktree, so switch the main checkout away first | `skills/worktrees/SKILL.md:24` | none | |
| 157 | Work from inside the new directory | `skills/worktrees/SKILL.md:25` | none | |
| 158 | Paths and branch names are runtime metadata; Beads owns status | `skills/worktrees/SKILL.md:25` | none | |
| 159 | Creation fails on a sandbox or permission error: tell the user and work in place only with approval (stage-contract Approvals) | `skills/worktrees/SKILL.md:26` | none | |
| 160 | Install with the tooling of the project; the lockfile decides; skip what does not apply | `skills/worktrees/SKILL.md:29` | none | |
| 161 | `push` or `host`: skip the baseline and report `Worktree ready at <path>` | `skills/worktrees/SKILL.md:32` | `test_orchestrate_and_worktrees_follow_the_settings` | |
| 162 | `track`: run the project test command | `skills/worktrees/SKILL.md:32` | `test_orchestrate_and_worktrees_follow_the_settings` | |
| 163 | Workspace child: the command is `workspace.current.checks.test`; when missing, report it and ask | `skills/worktrees/SKILL.md:32` | none | |
| 164 | Workspace child: never run the commands of the parent, which belong to another repository | `skills/worktrees/SKILL.md:32` | none | |
| 165 | Outside a workspace child the command is the configured `verify.commands` | `skills/worktrees/SKILL.md:32` | none | |
| 166 | Baseline fails: report and ask whether to proceed or investigate | `skills/worktrees/SKILL.md:32` | none | |
| 167 | Baseline passes: report the path, the count, and 0 failures | `skills/worktrees/SKILL.md:32` | none | |
| 168 | Clean up only after merge or a confirmed discard, from the main checkout, never from inside the worktree | `skills/worktrees/SKILL.md:35` | none | |
| 169 | Order: `gin worktree cleanup <track-id>`, `git worktree prune`, delete the branch | `skills/worktrees/SKILL.md:35` | `test_create_from_current_branch_then_cleanup_twice` | |
| 170 | Keep the worktree for PR and keep-as-is outcomes | `skills/worktrees/SKILL.md:35` | none | |
| 171 | Workspace: `workspace.current_repo` means one child repository with the parent as project root | `skills/worktrees/SKILL.md:38` | none | |
| 172 | Workspace: strip the `<repo>/` prefix of `Files:` | `skills/worktrees/SKILL.md:39` | none | |
| 173 | Workspace: read `references/shape-<shape>.md` for `workspace.current.shape`; `library` and `qa` have none | `skills/worktrees/SKILL.md:40` | none | |
| 174 | Workspace: commit in this worktree only | `skills/worktrees/SKILL.md:41` | `test_tracks_commit_in_their_worktrees` | |
| 175 | Push only in team mode (stage-contract Git) | `skills/worktrees/SKILL.md:41` | `test_tracks_commit_in_their_worktrees` | |
| 176 | Workspace: the spec and plan live in the parent; a track reads them and never edits them | `skills/worktrees/SKILL.md:41` | none | |
| 177 | Workspace: `gin` commands inside the worktree resolve the parent; `gin task`, `gin state`, and `gin review` need no `--repository` | `skills/worktrees/SKILL.md:42` | none | |
| 178 | Workspace: clean up from the parent with `gin worktree cleanup --repository <repo> <track-id>` | `skills/worktrees/SKILL.md:43` | none | |
| 179 | Workspace: for a track with `Reads:`, take the row of each named repository from `gin workspace status --json` before the developer starts | `skills/worktrees/SKILL.md:45` | `test_skills_and_developer_carry_the_reads_repositories` | |
| 180 | Workspace: a repository that is not `present` stops the track with `gin workspace clone <path>` | `skills/worktrees/SKILL.md:45` | `test_skills_and_developer_carry_the_reads_repositories` | |
| 181 | Workspace: give the developer its `checkout`, `branch`, and `commit` as read-only context; never switch or pull it | `skills/worktrees/SKILL.md:45` | `test_skills_and_developer_carry_the_reads_repositories` | |

## skills/debugging/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 182 | Description: any bug, test failure, build failure, or unexpected behavior | `skills/debugging/SKILL.md:3` | none | |
| 183 | No fix without root-cause investigation, also under time pressure or when a fix seems obvious | `skills/debugging/SKILL.md:9` | none | |
| 184 | Investigate read-first; defer destructive actions until the cause is confirmed | `skills/debugging/SKILL.md:9` | none | |
| 185 | Read the error, the warnings, and the full stack trace | `skills/debugging/SKILL.md:12` | none | |
| 186 | Reproduce with exact steps; if you cannot, gather data and do not guess | `skills/debugging/SKILL.md:13` | none | |
| 187 | Check recent changes: diff, commits, dependencies, config, environment | `skills/debugging/SKILL.md:14` | none | |
| 188 | Multi-component system: instrument each boundary, run once, locate the break before investigating that component | `skills/debugging/SKILL.md:15` | none | |
| 189 | Deep error: trace back to the original trigger and fix at the source | `skills/debugging/SKILL.md:16` | none | |
| 190 | Then consider validation at the layers the bad value passed through | `skills/debugging/SKILL.md:16` | none | |
| 191 | When tracing stalls, log the inputs and a stack trace before the failing operation | `skills/debugging/SKILL.md:16` | none | |
| 192 | Test pollution: `find-polluter.sh <path-to-check> '<test-glob>'` in the skill folder bisects the tests | `skills/debugging/SKILL.md:17` | none | |
| 193 | Find similar working code; read a reference implementation completely | `skills/debugging/SKILL.md:20` | none | |
| 194 | List every difference between working and broken, plus dependencies, config, and assumptions | `skills/debugging/SKILL.md:20` | none | |
| 195 | State one hypothesis with its reason; test it with the smallest change, one variable at a time | `skills/debugging/SKILL.md:23` | none | |
| 196 | A wrong hypothesis is replaced; fixes are not stacked | `skills/debugging/SKILL.md:23` | none | |
| 197 | Say when you do not understand something, and research or ask | `skills/debugging/SKILL.md:23` | none | |
| 198 | Write a failing test that reproduces the bug, or a one-off script without a framework | `skills/debugging/SKILL.md:26` | none | |
| 199 | One minimal fix at the root cause; no other change or bundled refactor | `skills/debugging/SKILL.md:27` | none | |
| 200 | Never swallow errors, skip or comment out failing tests, or turn the failing path into a log-only no-op | `skills/debugging/SKILL.md:28` | none | |
| 201 | A fix outside the bead or plan scope: stop and report | `skills/debugging/SKILL.md:29` | none | |
| 202 | Re-run the new test and the affected checks; the original symptom is gone | `skills/debugging/SKILL.md:30` | none | |
| 203 | After a failed fix, go back to step 1 with the new information | `skills/debugging/SKILL.md:31` | none | |
| 204 | After 3 failed fixes, stop and discuss the architecture with the user before fix 4 | `skills/debugging/SKILL.md:31` | none | |
| 205 | Return to step 1 on "quick fix for now", "just try X", "it's probably X", "skip the test", a fix before the data flow is traced, or several changes at once | `skills/debugging/SKILL.md:33` | none | |
| 206 | The user saying "stop guessing", "is that not happening?", or "we're stuck?" means the same | `skills/debugging/SKILL.md:33` | none | |

## skills/learn/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 207 | Description: capture decisions, constraints, and lessons during work; reconcile at ship | `skills/learn/SKILL.md:3` | none | |
| 208 | Knowledge lives in `.planning/knowledge/` (the configured `artifacts.knowledge`) as small Markdown records | `skills/learn/SKILL.md:8` | none | |
| 209 | A short fact every session needs goes in `gin task remember "<fact>"` | `skills/learn/SKILL.md:8` | none | |
| 210 | Knowledge is looked up on demand and never copied wholesale into the context of a stage | `skills/learn/SKILL.md:8` | none | |
| 211 | Capture only reusable knowledge of the five named kinds | `skills/learn/SKILL.md:11` | none | |
| 212 | Do not capture routine steps, transient worker state, private reasoning, or self-assessment | `skills/learn/SKILL.md:11` | none | |
| 213 | One line per fact in the `[gin learn]` format with its six stages; `-` means no track | `skills/learn/SKILL.md:12` | `test_learn_comments_from_every_stage` | |
| 214 | With Beads and a bead for the workflow, run `gin task comment <bead> "<line>"`; the learning of a track goes on its epic | `skills/learn/SKILL.md:13` | none | |
| 215 | Team: run `gin team sync` after posting | `skills/learn/SKILL.md:13` | none | |
| 216 | A failed comment never blocks the stage: put the line under `## Learnings` of the spec | `skills/learn/SKILL.md:13` | none | |
| 217 | Without a spec, put it in the handoff and post it once the tracker works | `skills/learn/SKILL.md:13` | none | |
| 218 | With no bead yet, append the line under `## Learnings` at the end of the spec or plan | `skills/learn/SKILL.md:14` | `test_learn_comments_from_every_stage` | |
| 219 | Markdown backend: write or update the record as in Reconcile and mention it in the bead notes | `skills/learn/SKILL.md:15` | none | |
| 220 | Workers never post: the dispatching session posts each `Learnings` item and each `knowledge_candidates` entry | `skills/learn/SKILL.md:16` | `test_learn_comments_from_every_stage` | |
| 221 | Reconcile at ship, before the options | `skills/learn/SKILL.md:18` | `test_learn_comments_from_every_stage` | |
| 222 | Team: run `gin team sync` before collecting | `skills/learn/SKILL.md:19` | none | |
| 223 | Collect every `[gin learn]` comment of the epic and the `## Learnings` lines of the spec and plan; with none, say so in one sentence | `skills/learn/SKILL.md:19` | none | |
| 224 | Search first (`grep`, `gin task memories`); update an existing record and merge duplicates | `skills/learn/SKILL.md:20` | none | |
| 225 | Write `.planning/knowledge/<topic>.md` with the five named parts | `skills/learn/SKILL.md:21` | none | |
| 226 | An architectural decision starts from `gin specs template adr.md` | `skills/learn/SKILL.md:21` | none | |
| 227 | Update related records with evidence; correct contradictions and stale statements | `skills/learn/SKILL.md:22` | none | |
| 228 | Commit the records on the feature branch | `skills/learn/SKILL.md:23` | none | |
| 229 | Close beads only after the records are written, or after a skipped update is stated in the handoff | `skills/learn/SKILL.md:23` | none | |
| 230 | If the knowledge location is unavailable, say so in the handoff | `skills/learn/SKILL.md:23` | none | |

## skills/qa-track/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 231 | Description: a track routed to `qa` writes or updates cases, tests, or e2e specs, validates them, and commits them | `skills/qa-track/SKILL.md:3` | none | |
| 232 | Hidden from the menu | `skills/qa-track/SKILL.md:4` | `test_helper_skills_are_hidden_from_the_menu` | |
| 233 | A track with `Provider role: qa` changes QA files in the QA home (`cases/`, test globs, or `e2e/`) | `skills/qa-track/SKILL.md:9` | none | |
| 234 | Execute dispatches it like any track; these rules add to execute and do not replace it | `skills/qa-track/SKILL.md:9` | none | |
| 235 | Dispatch `gin:developer` at the route of the track | `skills/qa-track/SKILL.md:11` | none | |
| 236 | Its instructions are the gin-qa skill that matches the files: `gin-qa:cases`, `gin-qa:tests`, or `gin-qa:e2e` | `skills/qa-track/SKILL.md:11` | none | |
| 237 | Pass `gin rules --files <case and test files>` | `skills/qa-track/SKILL.md:11` | none | |
| 238 | The track runs in its worktree: that of the `qa` child in a workspace, else the feature worktree; gin-qa finds the QA home from there | `skills/qa-track/SKILL.md:12` | none | |
| 239 | Validate before review with `gin-qa cases check --change <epic>`, plus `gin-qa tests check` or `gin-qa e2e check` for what changed | `skills/qa-track/SKILL.md:13` | none | |
| 240 | Exit 1 lists findings: fix them before review | `skills/qa-track/SKILL.md:13` | none | |
| 241 | gin-qa skills never commit; the developer commits on the track branch with the bead in the message | `skills/qa-track/SKILL.md:14` | none | |
| 242 | One `gin commit` per repository, run from the repository of the QA home or with absolute paths | `skills/qa-track/SKILL.md:14` | none | |
| 243 | On exit 2 of `gin commit`, stop and report any commit already made | `skills/qa-track/SKILL.md:14` | none | |
| 244 | Review and close follow the Complete steps of execute | `skills/qa-track/SKILL.md:15` | none | |
| 245 | Ship check: applies with `gin-qa` on PATH, `project.layout: sdd`, and `project.qa_check` not `off` | `skills/qa-track/SKILL.md:19` | none | |
| 246 | Ship check: run `gin-qa cases check --change <epic> --format json` | `skills/qa-track/SKILL.md:19` | `test_ship_runs_the_gin_qa_check` | |
| 247 | Ship check: exit 1 stops ship under `block`, the default, and only warns under `warn` | `skills/qa-track/SKILL.md:19` | none | |
| 248 | Ship check: exit 2 is reported and the check counts as skipped | `skills/qa-track/SKILL.md:19` | none | |
| 249 | Ship check: without gin-qa or SDD, or with `off`, ship says the check was skipped | `skills/qa-track/SKILL.md:19` | none | |
| 250 | Review coverage: with gin-qa, `missing` or `stale` rows of `gin-qa cases plan --change <epic> --format json` for the REQs of the track are missing tests | `skills/qa-track/SKILL.md:23` | `test_sdd_reviewer_reads_gin_qa_plan` | |
| 251 | QA state: applies with `gin-qa` on PATH and SDD; run from the QA home for each epic of the report | `skills/qa-track/SKILL.md:27` | `test_qa_track_defines_qa_state` | |
| 252 | QA state: `cases plan` gives the `missing` and `stale` counts | `skills/qa-track/SKILL.md:29` | `test_qa_track_defines_qa_state` | |
| 253 | QA state: REQ-IDs from `gin specs reqs --change <epic> --format json`, without `REMOVED` and `RETIRED` sections | `skills/qa-track/SKILL.md:30` | none | |
| 254 | QA state: `failed` and `blocked` counts from `gin-qa cases export --format json`, for the cases whose `reqs` belong to that set | `skills/qa-track/SKILL.md:30` | none | |
| 255 | QA state: show the newest non-empty `run` folder, only when gin-qa returns one | `skills/qa-track/SKILL.md:31` | none | |
| 256 | QA state: without gin-qa or SDD, or on any non-zero exit, report `QA state skipped: <reason>` with the error of the command | `skills/qa-track/SKILL.md:33` | `test_qa_track_defines_qa_state` | |
| 257 | Covering cases: for a quick change in team mode, with `gin-qa` on PATH | `skills/qa-track/SKILL.md:36` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` | |
| 258 | Covering cases: `gin-qa cases export --format json` from the QA home; keep `id` and `title` of each case whose `capability` the member confirmed | `skills/qa-track/SKILL.md:36` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` | |
| 259 | Covering cases: `cases plan` lists missing and stale work, not covering cases | `skills/qa-track/SKILL.md:36` | none | |
| 260 | Covering cases: without gin-qa, a confirmed capability, or on a non-zero exit, the result is `no covering cases found` and why | `skills/qa-track/SKILL.md:36` | none | |
