# Track 8 rule inventory: SDD, team, and setup skills

Base commit: `63b884e7`. Every path is relative to `plugins/gin-workflow/src/`. A `Source` line number refers to the base commit, and a `kept` line number to the tree of the rewrite.

A `decision` names a row of the decisions table of the spec. The approval rule that replaces the pointers has the wording of the decisions of track 8 in the plan.

Criterion 6: every command, flag, and path was checked against `--help` or a grep; nothing needed a correction. `project.layout` is the field of `gin state`, and `artifacts.layout` in `docs/reference/skills.md` is the configuration key, so both names stay. No description changed, so `docs/reference/skills.md` and `skills.vi.md` stay as they are.

Repeated passages that now have one home:

- What a track bead and an `external:` bead hold: Orchestrate in `lanes.md`. The `team` skill and Lane orchestrate no longer list it.
- What a claim takes, and the push after a track: Execute in `lanes.md`. When a claim is refused: the `team` skill, execute.
- `gin team complete` and its exit 1: the `team` skill, ship. `workspace.md` only adds when it runs in a workspace.
- The command that opens a pull request, with and without team mode: `hosts.md`. The `sdd` skill points to it.
- The path of the lane worktree: the top of `lanes.md`.

No test was removed, and no pinned sentence changed. New test: `test_on_demand_skills_do_not_cite_the_stage_contract`. No line of `tests/install_smoke_test.sh` pins text of this group.

Characters, base commit to this tree:

| File | Before | After |
|---|---|---|
| `skills/sdd/SKILL.md` | 5774 | 5763 |
| `skills/team/SKILL.md` | 5877 | 5754 |
| `skills/team-setup/SKILL.md` | 3148 | 3138 |
| `skills/setup/SKILL.md` | 4765 | 4705 |
| `skills/migrate-specs/SKILL.md` | 1494 | 1485 |
| `skills/team/references/hosts.md` | 1180 | 1117 |
| `skills/team/references/lanes.md` | 8308 | 7600 |
| `skills/team/references/workspace.md` | 2120 | 2032 |

## skills/sdd/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 1 | Description: use in a lifecycle stage when `project.layout` is `sdd`; covers change folders, REQ-IDs, trace, spec review, archive | `skills/sdd/SKILL.md:3` | none | kept: `skills/sdd/SKILL.md:3` |
| 2 | `user-invocable: false` | `skills/sdd/SKILL.md:4` | `test_harness_packaging.py` | kept: `skills/sdd/SKILL.md:4` |
| 3 | Applies only when `gin state --format json` reports `project.layout: sdd` | `skills/sdd/SKILL.md:9` | none | kept: `skills/sdd/SKILL.md:11` |
| 4 | Paths come from `artifacts.specs` (default `docs/specs`) and `artifacts.changes` (default `docs/changes`) | `skills/sdd/SKILL.md:9` | `test_sdd_config_defaults` | kept: `skills/sdd/SKILL.md:11` |
| 5 | Every `state` and `record` call for a change passes `--workflow-id <epic>` | `skills/sdd/SKILL.md:9` | none | kept: `skills/sdd/SKILL.md:11` |
| 6 | The commands run as `gin specs <command>`; exit 1: findings to fix; exit 2: wrong usage or layout | `skills/sdd/SKILL.md:9` | none | kept: `skills/sdd/SKILL.md:11` |
| 7 | `specs export <cap>` (or `--all`) writes the living specs to one SRS HTML file | `skills/sdd/SKILL.md:9` | `test_sdd_names_the_srs_export` | kept: `skills/sdd/SKILL.md:11` |
| 8 | Step 1: the confirmed design has a *Capabilities affected* table: per requirement group the capability, an existing folder under `artifacts.specs` or `(new)` | `skills/sdd/SKILL.md:12` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:14` |
| 9 | Step 1: the table also names what goes there and its assets as `<specs>/<cap>/assets/<YYYY-MM-DD>/<file>` | `skills/sdd/SKILL.md:12` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:14` |
| 10 | Step 1: sources in order: the `Capabilities:` line of the epic, `<specs>/README.md`, tech-doc `02-FEATURES.md`; ask only if none exist | `skills/sdd/SKILL.md:12` | none | kept: `skills/sdd/SKILL.md:15` |
| 11 | Step 1: the requirements of a feature, its UI included, go to the capability of the feature | `skills/sdd/SKILL.md:12` | none | kept: `skills/sdd/SKILL.md:16` |
| 12 | Step 1: `ui` holds only design system, layout, navigation, and shared components | `skills/sdd/SKILL.md:12` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:16` |
| 13 | Step 1: a rule in `<specs>/README.md` overrides the two placement rules | `skills/sdd/SKILL.md:12` | none | kept: `skills/sdd/SKILL.md:16` |
| 14 | Step 1: normalize names to `[a-z][a-z0-9-]*` | `skills/sdd/SKILL.md:12` | none | kept: `skills/sdd/SKILL.md:17` |
| 15 | Step 1: a `(new)` name that nearly matches an existing capability: use the existing one and say so | `skills/sdd/SKILL.md:12` | none | kept: `skills/sdd/SKILL.md:17` |
| 16 | Step 1: changing a capability after `specs next-id` means renumbering | `skills/sdd/SKILL.md:12` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:18` |
| 17 | Step 2: after the user confirms the design, create the epic with `gin task create --type epic --title "<title>" --labels kind:<kind>` | `skills/sdd/SKILL.md:13` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:19` |
| 18 | Step 2: a roadmap epic is reused | `skills/sdd/SKILL.md:13` | none | kept: `skills/sdd/SKILL.md:19` |
| 19 | Step 2: then `specs new <slug> --epic <epic> --kind <kind>` creates `<changes>/<epic>-<slug>/` | `skills/sdd/SKILL.md:13` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_specs_new_writes_the_kind` | kept: `skills/sdd/SKILL.md:19` |
| 20 | Step 3: write `01-proposal.md`, `02-spec-delta.md`, and `03-design.md` in the change folder | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:20` |
| 21 | Step 3: `01-proposal.md` lists `## User Stories` from `specs template user-story.md`, each with `REQ:` | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:21` |
| 22 | Step 3: `## Capabilities Affected` lists each capability with its REQ-IDs and asset paths | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:21` |
| 23 | Step 3: each batch of inputs gets a new dated folder | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:22` |
| 24 | Step 3: `specs assets add <cap> <files...> [--date <YYYY-MM-DD>]` copies the files and writes `description.md` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:22` |
| 25 | Step 3: `--legacy` puts screenshots of an existing feature under `legacy/` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_legacy_screenshots_from_outside_the_repository` | kept: `skills/sdd/SKILL.md:22` |
| 26 | Step 3: keep the originals unless the user asks | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:22` |
| 27 | Step 3: never edit an older dated folder; lint reports it | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_changes_to_a_folder_confirmed_on_the_base_are_reported` | kept: `skills/sdd/SKILL.md:22` |
| 28 | Step 3: before writing requirements, read the `description.md` of each dated folder and any `mockup/index.html` in the affected capabilities | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_reads_and_cites_confirmed_inputs` | kept: `skills/sdd/SKILL.md:23` |
| 29 | Step 3: cite only a folder whose `description.md` reads `Confirmed: <date>` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_reads_and_cites_confirmed_inputs` | kept: `skills/sdd/SKILL.md:23` |
| 30 | Step 3: a folder with `Confirmed: no` or no such line: ask the user to confirm it or leave it out | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_reads_and_cites_confirmed_inputs` | kept: `skills/sdd/SKILL.md:23` |
| 31 | Step 3: turn its `## Open questions` into questions or listed assumptions | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_reads_and_cites_confirmed_inputs` | kept: `skills/sdd/SKILL.md:23` |
| 32 | Step 3: a requirement taken from an input gets a `Source:` line after its statement, with backticked paths (`#<screen-id>` for a mockup screen) | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_reads_and_cites_confirmed_inputs` | kept: `skills/sdd/SKILL.md:24` |
| 33 | Step 3: the diagram and use-case rules apply unless the kind is `technical` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_technical_change_skips_diagram_rules` | kept: `skills/sdd/SKILL.md:28` |
| 34 | Step 3: each feature gets `<specs>/<cap>/diagrams/<feature>-activity.md` from `specs template activity.md` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:29` |
| 35 | Step 3: an entity with three or more states or a conditional transition gets `<entity>-state.md` from `specs template state.md` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:30` |
| 36 | Step 3: a feature where an actor uses the system, or one the user asks for, gets `<specs>/<cap>/use-cases/<slug>.md` from `specs template use-case.md` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:31` |
| 37 | Step 3: the `Requirements:` of the use case names the REQ-IDs it covers | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:31` |
| 38 | Step 3: a use case with an alternative or exception flow gets an activity diagram that names it on `Use case: <slug>` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_lint_against_base_needs_an_activity_diagram_per_changed_use_case` | kept: `skills/sdd/SKILL.md:31` |
| 39 | Step 3: that diagram is in lanes, with a label on each decision branch | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids`, `test_unlabelled_decision_edges` | kept: `skills/sdd/SKILL.md:31` |
| 40 | Step 3: cite diagrams in `03-design.md` `## Data Flow` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:32` |
| 41 | Step 3: list diagrams and use cases in `## Capabilities Affected`, and link each from `## Diagrams` or `## Use Cases` of an existing `spec.md` | `skills/sdd/SKILL.md:14` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:21`, `skills/sdd/SKILL.md:32` |
| 42 | Step 3: new IDs come from `specs next-id <cap>` | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:25` |
| 43 | Step 3: write `MODIFIED`, `REMOVED`, and `RETIRED` blocks as the comment in `02-spec-delta.md` says | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:25` |
| 44 | Step 3: a dropped requirement that no living spec holds moves to `## RETIRED` with `Reason:` | `skills/sdd/SKILL.md:14` | `test_retired_block_needs_only_a_reason` | kept: `skills/sdd/SKILL.md:25` |
| 45 | Step 3: never renumber to close a gap | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:25` |
| 46 | Step 3: old gaps: `specs gaps <cap> --into <change>`, then write the empty reasons | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:25` |
| 47 | Step 3: an architecture decision gets `docs/adr/NNNN-<slug>.md` from `specs template adr.md` | `skills/sdd/SKILL.md:14` | none | kept: `skills/sdd/SKILL.md:26` |
| 48 | Step 4: `specs lint --change <epic> --against <base>` must exit 0 | `skills/sdd/SKILL.md:15` | none | kept: `skills/sdd/SKILL.md:33` |
| 49 | Step 4: a taken ID: `specs renumber` | `skills/sdd/SKILL.md:15` | `test_lint_against_base_flags_id_taken_on_base_but_not_own_change` | kept: `skills/sdd/SKILL.md:33` |
| 50 | Step 4: an untracked cited file (ADR, mockup, asset folder): commit it with the change folder and lint again | `skills/sdd/SKILL.md:15` | `test_lint_change_flags_cited_paths_git_does_not_track` | kept: `skills/sdd/SKILL.md:33` |
| 51 | Step 5: `project.spec_review` decides the review: `chat` or `pr` | `skills/sdd/SKILL.md:16` | none | kept: `skills/sdd/SKILL.md:34` |
| 52 | Step 5, `chat`: the user confirms, then `gin record requirement-confirmed --workflow-id <epic> --evidence <change folder> --actor <id>` | `skills/sdd/SKILL.md:17` | none | kept: `skills/sdd/SKILL.md:35` |
| 53 | Step 5, `pr`: commit only the change folder and the files it cites on `spec/<epic>-<slug>`, and push | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:36` |
| 54 | Step 5, `pr`: get the approval of the user (stage contract, Approvals), then open the PR | `skills/sdd/SKILL.md:18` | none | decision: Pointers to a stage contract section; now `skills/sdd/SKILL.md:36` |
| 55 | Step 5, `pr`: team mode opens it with the `team.host` command in `references/hosts.md` of the `team` skill | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:36` |
| 56 | Step 5, `pr`: without team mode, `gh pr create --fill` | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:36`, `skills/team/references/hosts.md:12` |
| 57 | Step 5, `pr`: return `awaiting_spec_review` without recording | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:36` |
| 58 | Step 5, `pr`: later run `specs status --change <epic>` | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:36` |
| 59 | Step 5, `pr`: `merged`: record `requirement-confirmed` with evidence `<pr url>` (no team mode: `<pr url> <merge commit>`) | `skills/sdd/SKILL.md:18` | `test_sdd_discuss_confirms_capabilities_before_ids` | kept: `skills/sdd/SKILL.md:37` |
| 60 | Step 5, `pr`: `open`: report and stop | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:38` |
| 61 | Step 5, `pr`: `closed` or `none`: ask the user | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:39` |
| 62 | Step 5, `pr`: implementation branches from the updated base | `skills/sdd/SKILL.md:18` | none | kept: `skills/sdd/SKILL.md:37` |
| 63 | plan: write `<change>/04-plan.md` | `skills/sdd/SKILL.md:21` | none | kept: `skills/sdd/SKILL.md:42` |
| 64 | plan: the Metadata of each track adds `Requirements: REQ-…` | `skills/sdd/SKILL.md:21` | none | kept: `skills/sdd/SKILL.md:42` |
| 65 | plan: every `ADDED` or `MODIFIED` REQ of the delta is in at least one track | `skills/sdd/SKILL.md:21` | none | kept: `skills/sdd/SKILL.md:42` |
| 66 | plan: record `plan-approved` | `skills/sdd/SKILL.md:21` | none | kept: `skills/sdd/SKILL.md:42` |
| 67 | orchestrate: `gin orchestrate` gives each track bead `--spec-id <epic>-<slug>` and the labels `req:<REQ-ID>` from its `Requirements:` | `skills/sdd/SKILL.md:24` | `test_sdd_spec_id_and_req_labels` | kept: `skills/sdd/SKILL.md:45` |
| 68 | execute: new or changed tests carry the REQ-ID in their name or a comment (`# REQ-AUTH-003`) | `skills/sdd/SKILL.md:27` | none | kept: `skills/sdd/SKILL.md:48` |
| 69 | review: the reviewer checks that each scenario of the REQs of the track has a test | `skills/sdd/SKILL.md:27` | none | kept: `skills/sdd/SKILL.md:48` |
| 70 | review: missing or stale acceptance-coverage rows of the `qa-track` skill (Review coverage) count as missing tests | `skills/sdd/SKILL.md:27` | `test_sdd_reviewer_reads_gin_qa_plan` | kept: `skills/sdd/SKILL.md:48` |
| 71 | ship: `gin ship check` lints and traces the change | `skills/sdd/SKILL.md:30` | none | kept: `skills/sdd/SKILL.md:51` |
| 72 | ship: a `missing` REQ warns under `easy` rigor and fails under `standard` and `strict` | `skills/sdd/SKILL.md:30` | none | kept: `skills/sdd/SKILL.md:51` |
| 73 | ship: `gin ship merge` and `gin ship pr` archive the change and commit the archive on the feature branch | `skills/sdd/SKILL.md:30` | `test_sdd_archive_runs_at_the_start_of_pr_not_in_check` | kept: `skills/sdd/SKILL.md:51` |
| 74 | ship: `gin ship keep` leaves it unarchived | `skills/sdd/SKILL.md:30` | none | kept: `skills/sdd/SKILL.md:51` |
| 75 | quick: never creates a change folder | `skills/sdd/SKILL.md:33` | none | kept: `skills/sdd/SKILL.md:54` |
| 76 | quick: a change to behavior that a living-spec REQ describes: stop and recommend the full lifecycle | `skills/sdd/SKILL.md:33` | none | kept: `skills/sdd/SKILL.md:54` |

## skills/team/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 77 | Description: use in a lifecycle stage when `project.team.enabled` is true; covers member identity, PR-proven gates, track areas and owners, claims, Beads sync | `skills/team/SKILL.md:3` | none | kept: `skills/team/SKILL.md:3` |
| 78 | `user-invocable: false` | `skills/team/SKILL.md:4` | `test_claude_code_build_keeps_the_visibility_keys` | kept: `skills/team/SKILL.md:4` |
| 79 | Applies only when `gin state --format json` reports `project.team.enabled: true` | `skills/team/SKILL.md:9` | none | kept: `skills/team/SKILL.md:11` |
| 80 | `project.team.me` is the member behind `git config user.email` | `skills/team/SKILL.md:9` | none | kept: `skills/team/SKILL.md:11` |
| 81 | When it is null, this clone cannot record gates or claim tracks: stop and point to `/gin:team-setup` | `skills/team/SKILL.md:9` | `test_identity_errors_exit_2` | kept: `skills/team/SKILL.md:11` |
| 82 | The commands run as `gin team <command>`; exit 1: findings or a rejection to report; exit 2: an identity, usage, or host problem to fix first | `skills/team/SKILL.md:9` | none | kept: `skills/team/SKILL.md:11` |
| 83 | Tracks are delivered in lanes: read `references/lanes.md` | `skills/team/SKILL.md:9` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/SKILL.md:11` |
| 84 | In a workspace, also follow `references/workspace.md` | `skills/team/SKILL.md:9` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/SKILL.md:11` |
| 85 | Gates: `record`, `unblock`, and `orchestrate` take the actor from the git email; omit `--actor` | `skills/team/SKILL.md:12` | `test_actor_other_than_the_member_exits_2` | kept: `skills/team/SKILL.md:15` |
| 86 | Gates: a gate with a policy in `team.approvals` (roles, `{all, any}`, `area_lead`, or `host`) is recorded with `--evidence <PR/MR URL>` | `skills/team/SKILL.md:13` | `test_team_and_roadmap_handle_host_approvals` | kept: `skills/team/SKILL.md:16` |
| 87 | Gates: `record` checks that the PR is merged; open is fine for `ship` | `skills/team/SKILL.md:13` | `test_rejections_record_nothing` | kept: `skills/team/SKILL.md:16` |
| 88 | Gates: `record` checks an approval by a member holding a listed role, never by the author of the PR | `skills/team/SKILL.md:13` | `test_rejections_record_nothing` | kept: `skills/team/SKILL.md:16` |
| 89 | Gates: exit 1 lists the missing approvals: report them | `skills/team/SKILL.md:13` | none | kept: `skills/team/SKILL.md:17` |
| 90 | Gates: never switch evidence or waive a gate | `skills/team/SKILL.md:13` | none | kept: `skills/team/SKILL.md:17` |
| 91 | Gates: `{all, any}` needs each `all` role | `skills/team/SKILL.md:13` | `test_all_requires_each_role` | kept: `skills/team/SKILL.md:16` |
| 92 | Gates: with `host`, ask no approver | `skills/team/SKILL.md:14` | `test_team_and_roadmap_handle_host_approvals` | kept: `skills/team/SKILL.md:18` |
| 93 | Gates: with `host`, `record` and `team check` check only that the PR merged in a known repository; the branch protection of the host enforces approvals | `skills/team/SKILL.md:14` | `test_team_and_roadmap_handle_host_approvals`, `test_record_shipped_trusts_a_merged_pr_and_refuses_an_open_one` | kept: `skills/team/SKILL.md:18` |
| 94 | Gates: `team check --gate <gate> <url>` re-verifies the gate of a teammate without recording it | `skills/team/SKILL.md:15` | `test_team_check_reverifies_without_recording` | kept: `skills/team/SKILL.md:19` |
| 95 | Gates: with Beads, `record` mirrors the proof into the epic bead | `skills/team/SKILL.md:16` | `test_record_writes_the_proof_into_the_epic_bead` | kept: `skills/team/SKILL.md:20` |
| 96 | Gates: `state --workflow-id <epic>` of a teammate shows the gate | `skills/team/SKILL.md:16` | `test_state_reads_a_gate_from_the_epic_bead` | kept: `skills/team/SKILL.md:20` |
| 97 | Gates: a `warning:` from `record` means the gate is recorded only locally: report it | `skills/team/SKILL.md:16` | `test_bead_write_failure_still_records` | kept: `skills/team/SKILL.md:20` |
| 98 | discuss: when `team.approvals.requirement_confirmed` has a policy, spec review is `pr` | `skills/team/SKILL.md:19` | none | kept: `skills/team/SKILL.md:23` |
| 99 | discuss: with `project.layout: sdd`, follow the `pr` flow of the `sdd` skill | `skills/team/SKILL.md:19` | none | kept: `skills/team/SKILL.md:23` |
| 100 | discuss: otherwise commit only the spec file on `spec/<topic>` and push | `skills/team/SKILL.md:19` | none | kept: `skills/team/SKILL.md:23` |
| 101 | discuss: open the PR after approval (stage contract, Approvals) | `skills/team/SKILL.md:19` | none | decision: Pointers to a stage contract section; now `skills/team/SKILL.md:14` |
| 102 | discuss: record `requirement-confirmed --evidence <pr-url>` once it is merged | `skills/team/SKILL.md:19` | none | kept: `skills/team/SKILL.md:23` |
| 103 | discuss: `--spec <path>` when the PR changes several specs | `skills/team/SKILL.md:19` | `test_requirement_needs_exactly_one_spec_in_the_pr` | kept: `skills/team/SKILL.md:23` |
| 104 | discuss: when `project.team.me.technical` is false, ask only business questions (purpose, users, rules, edge cases, validation, acceptance criteria, scope) | `skills/team/SKILL.md:21` | `test_team_discuss_limits_a_business_member_to_business_questions` | kept: `skills/team/SKILL.md:25`, `skills/team/SKILL.md:26` |
| 105 | discuss: then propose no approach or technical design | `skills/team/SKILL.md:21` | none | kept: `skills/team/SKILL.md:27` |
| 106 | discuss: then never ask the runner to choose or confirm a technical option | `skills/team/SKILL.md:21` | none | kept: `skills/team/SKILL.md:27` |
| 107 | discuss: write each technical point as `- TQ-<n>: <question>` under `## Open Technical Questions` of the design doc (the spec, or `03-design.md` with the SDD layout) | `skills/team/SKILL.md:21` | `test_team_discuss_limits_a_business_member_to_business_questions` | kept: `skills/team/SKILL.md:28` |
| 108 | discuss: such a point is not written as an assumption; plan resolves it | `skills/team/SKILL.md:21` | none | kept: `skills/team/SKILL.md:28` |
| 109 | plan: the Metadata of each track adds `Area: <area>`, `Lane: <lane>`, and `Owner: <member email>` | `skills/team/SKILL.md:24` | `test_missing_and_invalid_lane` | kept: `skills/team/SKILL.md:31` |
| 110 | plan: `Owner:` is required unless `team.beads_sync` is set | `skills/team/SKILL.md:24` | `test_local_mode_requires_owner` | kept: `skills/team/SKILL.md:31` |
| 111 | plan: reassigning a track means a new plan PR | `skills/team/SKILL.md:24` | none | kept: `skills/team/SKILL.md:31` |
| 112 | plan: the files of a track stay inside its area; split a track that crosses areas | `skills/team/SKILL.md:24` | `test_check_plan_findings` | kept: `skills/team/SKILL.md:32` |
| 113 | plan: no file may be listed by two tracks | `skills/team/SKILL.md:24` | `test_a_file_in_two_tracks_is_rejected` | kept: `skills/team/SKILL.md:32` |
| 114 | plan: `team check-plan <plan>` must exit 0 before asking for approval | `skills/team/SKILL.md:24` | none | kept: `skills/team/SKILL.md:34` |
| 115 | plan: a plan may declare lanes their owners plan; leave `(lane <name>)` questions to them | `skills/team/SKILL.md:24` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/SKILL.md:33` |
| 116 | plan: with a `plan_approved` policy, commit only the plan on `plan/<topic>`, push, and open a PR | `skills/team/SKILL.md:24` | none | kept: `skills/team/SKILL.md:35` |
| 117 | plan: after it merges, record `plan-approved --evidence <pr-url>` | `skills/team/SKILL.md:24` | none | kept: `skills/team/SKILL.md:35` |
| 118 | plan: `--plan <path>` when the PR changes several plans | `skills/team/SKILL.md:24` | `test_plan_approved_without_plan_file_needs_plan_flag` | kept: `skills/team/SKILL.md:35` |
| 119 | plan: the plan PR also carries the new `Decision:` lines of the design doc and, with the SDD layout, the filled `03-design.md` sections | `skills/team/SKILL.md:24` | `test_team_plan_puts_the_design_doc_in_the_plan_pull_request` | kept: `skills/team/SKILL.md:35` |
| 120 | orchestrate: the stage runs `gin orchestrate`, which labels each track bead `track:<N>`, `area:<area>`, `lane:<lane>` and assigns its owner | `skills/team/SKILL.md:27` | `test_labels_and_assignee` | kept: `skills/team/references/lanes.md:31` |
| 121 | orchestrate: a cross-lane dependency waits on a bead titled `external: <plan path>#<N>` | `skills/team/SKILL.md:27` | `test_external_track_bead` | kept: `skills/team/references/lanes.md:32` |
| 122 | orchestrate: with `team.beads_sync`, the lead orchestrates once for everyone | `skills/team/SKILL.md:28` | none | kept: `skills/team/SKILL.md:38` |
| 123 | orchestrate: with `team.beads_sync`, run `team sync` before and after | `skills/team/SKILL.md:28` | none | kept: `skills/team/SKILL.md:38` |
| 124 | orchestrate: without it, each member creates beads only for the tracks they own | `skills/team/SKILL.md:29` | `test_owner_filter_without_beads_sync` | kept: `skills/team/SKILL.md:39` |
| 125 | execute: `team deps` first: it closes `external:` placeholders whose track a merged PR lists | `skills/team/SKILL.md:32` | `test_deps_closes_placeholders_whose_track_merged` | kept: `skills/team/SKILL.md:42`, `skills/team/references/lanes.md:32` |
| 126 | execute: pick from `team ready` | `skills/team/SKILL.md:33` | none | kept: `skills/team/SKILL.md:43` |
| 127 | execute: `team claim <bead>` claims its whole lane | `skills/team/SKILL.md:33` | `test_claim_takes_every_open_track_of_the_lane` | kept: `skills/team/references/lanes.md:55`, `skills/team/SKILL.md:43` |
| 128 | execute: exit 1 means someone else holds an unexpired lease or you may not own its areas, so pick another | `skills/team/SKILL.md:33` | `test_claim_refuses_an_area_the_member_may_not_own`, `test_a_foreign_lease_on_a_track_of_the_lane_refuses_without_change` | kept: `skills/team/SKILL.md:43` |
| 129 | execute: `team ready` marks expired claims you may take over | `skills/team/SKILL.md:33` | `test_expired_claim_is_listed_and_taken_over` | kept: `skills/team/SKILL.md:43` |
| 130 | execute: without `team.beads_sync` the claim is advisory | `skills/team/SKILL.md:33` | none | kept: `skills/team/SKILL.md:43` |
| 131 | execute: out of quota or away: the assignee or area lead runs `team handoff <bead> <email>` from the main checkout | `skills/team/SKILL.md:34` | `test_a_member_who_neither_holds_nor_leads_the_lane_changes_nothing` | kept: `skills/team/SKILL.md:44` |
| 132 | execute: `--release` hands it to the pool | `skills/team/SKILL.md:34` | `test_release_opens_every_track_of_the_lane` | kept: `skills/team/SKILL.md:44` |
| 133 | execute: the new owner runs `team takeover <bead>` in their main checkout | `skills/team/SKILL.md:34` | `test_takeover_checks_out_the_lane_and_leases_every_track` | kept: `skills/team/SKILL.md:44` |
| 134 | execute: both move the lane | `skills/team/SKILL.md:34` | `test_handoff_gives_the_lane_to_the_member_and_pushes_one_branch` | kept: `skills/team/SKILL.md:44` |
| 135 | execute: the `Owner:` of the plan is not changed | `skills/team/SKILL.md:34` | none | kept: `skills/team/SKILL.md:44` |
| 136 | execute: in the lane worktree, `team deps --bead <bead>` must exit 0 before each track; exit 1 names the merge commit to merge in | `skills/team/SKILL.md:35` | `test_deps_for_bead_checks_ancestry_in_this_workspace` | kept: `skills/team/SKILL.md:45` |
| 137 | execute: after a track closes, push the lane branch and go on to the next track; open no PR | `skills/team/SKILL.md:36` | `test_close_names_the_lane_push`, `test_close_opens_no_pull_request` | kept: `skills/team/references/lanes.md:56` |
| 138 | execute: commits follow `team.commit_convention` | `skills/team/SKILL.md:36` | none | kept: `skills/team/SKILL.md:46` |
| 139 | execute: with `team.beads_sync`, run `team sync` after closing a bead | `skills/team/SKILL.md:37` | `test_close_syncs_with_beads_sync` | kept: `skills/team/SKILL.md:47` |
| 140 | review: a track is reviewed as outside team mode, by the agent `gin reviewer` picks: no PR and no other member | `skills/team/SKILL.md:40` | `test_team_review_needs_no_pull_request` | kept: `skills/team/SKILL.md:50` |
| 141 | review: with `project.review_ledger: true`, `init` takes `--actor-id` from `team whoami` | `skills/team/SKILL.md:40` | `test_progress_and_team_name_the_ledger_setting` | kept: `skills/team/SKILL.md:50` |
| 142 | review: and `start-review` takes the `actor_id` of `gin reviewer`, so the ledger refuses the owner | `skills/team/SKILL.md:40` | `test_progress_and_team_name_the_ledger_setting` | kept: `skills/team/SKILL.md:50` |
| 143 | review: a member with a `team.approvals.ship` role reviews the PR of the lane at ship; the owner answers there (`review-response`) | `skills/team/SKILL.md:40` | `test_team_and_roadmap_handle_host_approvals` | kept: `skills/team/SKILL.md:50` |
| 144 | ship: ship delivers one lane in one PR | `skills/team/SKILL.md:43` | `test_lane_gate_needs_only_delivered_tracks` | kept: `skills/team/SKILL.md:53` |
| 145 | ship: it needs only the tracks it delivers closed, not `implementation_complete` | `skills/team/SKILL.md:43` | `test_lane_gate_needs_only_delivered_tracks` | kept: `skills/team/SKILL.md:53` |
| 146 | ship: when `team.approvals.ship` has a policy, `gin ship` offers only the PR and keep options | `skills/team/SKILL.md:43` | `test_options_under_a_ship_policy` | kept: `skills/team/SKILL.md:54` |
| 147 | ship: after `gin ship pr`, ask for approval of the latest commit (with roles, from that role) | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:55` |
| 148 | ship: before merging, run `gin team check --gate ship <pr-url>`; stop if it reports reasons | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:56` |
| 149 | ship: for a child PR, run the check from its lane worktree | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:56` |
| 150 | ship: a later push needs a new approval | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:55` |
| 151 | ship: host settings are in `references/hosts.md` | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:14` |
| 152 | ship: when the check reports `approvals still syncing`, retry | `skills/team/SKILL.md:43` | `test_head_change_between_reads_is_unsettled` | kept: `skills/team/SKILL.md:56` |
| 153 | ship: merge per host rules (CODEOWNERS, branch protection) | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:56` |
| 154 | ship: after the pull request has merged, run `gin ship close`: it closes no bead | `skills/team/SKILL.md:43` | `test_team_close_out_writes_no_comment_and_closes_no_bead` | kept: `skills/team/SKILL.md:57` |
| 155 | ship: the ship of a member covers only their own lanes | `skills/team/SKILL.md:43` | none | kept: `skills/team/SKILL.md:53` |
| 156 | ship: an area lead runs `gin team complete <epic>` once a merged PR lists every track | `skills/team/SKILL.md:43` | `test_member_without_lead_role_exits_2` | kept: `skills/team/SKILL.md:58` |

## skills/team/references/hosts.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 157 | One row per `team.host`: open a pull request with the command of the host | `skills/team/references/hosts.md:3` | none | kept: `skills/team/references/hosts.md:3` |
| 158 | Set the branch protection and the approval reset that the row names | `skills/team/references/hosts.md:3` | none | kept: `skills/team/references/hosts.md:3` |
| 159 | Self-hosted Gitea and the CodeCommit approval rule template are in `docs/guides/team.md` | `skills/team/references/hosts.md:3` | none | kept: `skills/team/references/hosts.md:3` |
| 160 | The `github` row: `gh`, login, `gh pr create --fill`, "Require review from Code Owners", "Dismiss stale pull request approvals" (recommended) | `skills/team/references/hosts.md:7` | none | kept: `skills/team/references/hosts.md:7` |
| 161 | The `gitlab` row: `glab`, login, `glab mr create --fill`, Premium "Code owner approval", "Reset approvals on push" (required for `ship`) | `skills/team/references/hosts.md:8` | `test_ship_needs_reset_on_push` | kept: `skills/team/references/hosts.md:8` |
| 162 | The `gitea` row: `gt`, login with `--host` and `--with-token` or `--oauth`, `gt pr create --fill`, protected branch with required approvals, "Dismiss stale approvals" | `skills/team/references/hosts.md:9` | `test_team_pr_command_of_gitea_and_codecommit` | kept: `skills/team/references/hosts.md:9` |
| 163 | The `codecommit` row: `aws`, `aws configure` or `aws sso login`, `aws codecommit create-pull-request` with its flags, approval rule template, approvals per revision | `skills/team/references/hosts.md:10` | `test_team_pr_command_of_gitea_and_codecommit` | kept: `skills/team/references/hosts.md:10` |
| 164 | Without team mode, open the pull request with `gh pr create --fill` | `skills/team/references/hosts.md:12` | none | kept: `skills/team/references/hosts.md:12` |

## skills/team/references/lanes.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 165 | Read in team mode | `skills/team/references/lanes.md:3` | none | kept: `skills/team/references/lanes.md:3` |
| 166 | A lane is the tracks of one plan that one member does in one repository | `skills/team/references/lanes.md:3` | none | kept: `skills/team/references/lanes.md:3` |
| 167 | It has one branch `feat/<topic>-<lane>` | `skills/team/references/lanes.md:3` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:5` |
| 168 | `<topic>` is the plan file name without its date and without `.lane-<lane>`; an SDD plan `<change>/04-plan.md` gives its change folder name | `skills/team/references/lanes.md:3` | `test_topic_comes_from_the_plan` | kept: `skills/team/references/lanes.md:5` |
| 169 | It has one worktree `.planning/worktrees/<epic>-<lane>` and one pull request | `skills/team/references/lanes.md:3` | none | kept: `skills/team/references/lanes.md:6`, `skills/team/references/lanes.md:3` |
| 170 | A track bead without a `Lane:` line is its own lane `t<N>` and keeps `feat/<topic>-t<N>` and `.planning/worktrees/<bead>` | `skills/team/references/lanes.md:3` | `test_a_track_without_a_lane_line_is_its_own_lane` | kept: `skills/team/references/lanes.md:7` |
| 171 | The plan of the lead may declare a lane and leave its tracks to the owner, who writes them in a lane plan | `skills/team/references/lanes.md:3` | none | kept: `skills/team/references/lanes.md:14` |
| 172 | Plan: every track has `- **Lane**: <name>`: lowercase letters, digits, and `-`, never `t<digits>` | `skills/team/references/lanes.md:7` | `test_missing_and_invalid_lane` | kept: `skills/team/references/lanes.md:11` |
| 173 | Plan: the area name is the usual choice | `skills/team/references/lanes.md:7` | none | kept: `skills/team/references/lanes.md:11` |
| 174 | Plan: the tracks of a lane share `Owner:` and `Repo:` | `skills/team/references/lanes.md:7` | `test_lane_needs_one_owner_and_one_repository` | kept: `skills/team/references/lanes.md:11` |
| 175 | Plan: a lane may span areas its owner may own | `skills/team/references/lanes.md:7` | none | kept: `skills/team/references/lanes.md:11` |
| 176 | Plan: `## Contracts` before `## Tasks`, one entry per interface that a track of one lane produces and a track of another lane consumes | `skills/team/references/lanes.md:8` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:12` |
| 177 | Plan: an HTTP endpoint lists method, path, request, response, and error codes; anything else its exact names and types | `skills/team/references/lanes.md:8` | none | kept: `skills/team/references/lanes.md:12` |
| 178 | Plan: the consuming track names the entry in its Interfaces and does not depend on the producing track | `skills/team/references/lanes.md:8` | none | kept: `skills/team/references/lanes.md:12` |
| 179 | Plan: a track depends on a track of another lane only when it needs the merged code of that lane, such as an end-to-end QA track | `skills/team/references/lanes.md:9` | none | kept: `skills/team/references/lanes.md:13` |
| 180 | Plan: a contract entry changed after approval goes through a new plan PR | `skills/team/references/lanes.md:10` | none | kept: `skills/team/references/lanes.md:12` |
| 181 | Plan: to leave the tracks of a lane to its owner, add `## Lanes` before `## Contracts`, with one `### Lane <name>` per lane | `skills/team/references/lanes.md:11` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:14` |
| 182 | Plan: the example declaration with Owner, Area, Repo, Scope, Acceptance criteria, Contracts | `skills/team/references/lanes.md:12` | `test_lane_declaration_findings` | kept: `skills/team/references/lanes.md:16` |
| 183 | Plan: repeat `Area:` per area | `skills/team/references/lanes.md:21` | none | kept: `skills/team/references/lanes.md:24` |
| 184 | Plan: `Repo:` only in a workspace | `skills/team/references/lanes.md:21` | none | kept: `skills/team/references/lanes.md:24` |
| 185 | Plan: `Depends on lanes:` only when the tracks of the lane need the merged code of another lane | `skills/team/references/lanes.md:21` | none | kept: `skills/team/references/lanes.md:24` |
| 186 | Plan: a track whose `Lane:` names a declared lane has the owner and repository of that lane, and the lead plans that lane here | `skills/team/references/lanes.md:21` | `test_tracks_are_checked_against_their_declared_lane` | kept: `skills/team/references/lanes.md:24` |
| 187 | Plan: a declared lane without tracks is planned by its owner (Lane plan) | `skills/team/references/lanes.md:21` | none | kept: `skills/team/references/lanes.md:14` |
| 188 | Plan: a plan with `## Lanes` needs no track | `skills/team/references/lanes.md:21` | `test_a_plan_with_lanes_and_no_track_passes` | kept: `skills/team/references/lanes.md:24` |
| 189 | Plan: answer only the technical questions that concern more than one area | `skills/team/references/lanes.md:22` | none | kept: `skills/team/references/lanes.md:25` |
| 190 | Plan: a question for one lane is `- TQ-<n> (lane <name>): <question>`, left open for the owner of the lane | `skills/team/references/lanes.md:22` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:25` |
| 191 | Plan: `gin record plan-approved` accepts it open when the plan declares the lane | `skills/team/references/lanes.md:22` | `test_an_open_question_of_a_declared_lane_records_the_gate` | kept: `skills/team/references/lanes.md:25` |
| 192 | Plan: so pass `--plan <path>` with the PR URL | `skills/team/references/lanes.md:22` | `test_plan_approved_with_an_open_lane_question_needs_the_plan_file` | kept: `skills/team/references/lanes.md:25` |
| 193 | Plan: it refuses a question marked for a lane the plan does not declare | `skills/team/references/lanes.md:22` | `test_a_lane_the_plan_does_not_declare_refuses` | kept: `skills/team/references/lanes.md:25` |
| 194 | Plan: with `area_lead`, the lead of the area of each declared lane approves the plan PR | `skills/team/references/lanes.md:22` | `test_plan_approved_needs_the_lead_of_each_declared_lane_area` | kept: `skills/team/references/lanes.md:25` |
| 195 | Orchestrate: each track bead gets the label `lane:<lane>` and the line `Lane: <lane>` in its description, after the `Plan:` line | `skills/team/references/lanes.md:26` | `test_labels_and_assignee` | kept: `skills/team/references/lanes.md:31` |
| 196 | Orchestrate: a dependency inside a lane is `gin task dep add <blocked> <blocker>` | `skills/team/references/lanes.md:27` | none | kept: `skills/team/references/lanes.md:32` |
| 197 | Orchestrate: for a dependency on a track of another lane, a bead titled `external: <plan path>#<N>` blocks the dependent track, with and without `team.beads_sync` | `skills/team/references/lanes.md:27` | `test_external_track_bead`, `test_external_track_bead_without_beads_sync` | kept: `skills/team/references/lanes.md:32` |
| 198 | Orchestrate: `gin team deps` closes it when a merged PR lists that track | `skills/team/references/lanes.md:27` | `test_deps_closes_placeholders_whose_track_merged` | kept: `skills/team/references/lanes.md:32` |
| 199 | Orchestrate: each declared lane without tracks gets one lane bead under the epic with `--no-inherit-labels`, titled `Lane <name>: <scope>` | `skills/team/references/lanes.md:28` | `test_lane_bead_without_tracks` | kept: `skills/team/references/lanes.md:33` |
| 200 | Orchestrate: its labels are `lane:<name>` and `area:<area>` per area, with `--assignee <owner>` | `skills/team/references/lanes.md:28` | `test_lane_bead_without_tracks` | kept: `skills/team/references/lanes.md:33` |
| 201 | Orchestrate: its description lines are `Plan: <plan path>, Lane <name>` and `Lane: <name>` (in a workspace also `Repo: <path>`) | `skills/team/references/lanes.md:28` | `test_lane_bead_without_tracks` | kept: `skills/team/references/lanes.md:33` |
| 202 | Orchestrate: it is not a track: no `track:` label and no route | `skills/team/references/lanes.md:28` | `test_lane_bead_without_tracks` | kept: `skills/team/references/lanes.md:33` |
| 203 | Orchestrate: each name in `Depends on lanes:` gets one bead titled `external: <plan path>#lane-<name>`, once per named lane | `skills/team/references/lanes.md:29` | `test_external_lane_bead` | kept: `skills/team/references/lanes.md:34` |
| 204 | Orchestrate: the tracks of the dependent lane will depend on it | `skills/team/references/lanes.md:29` | `test_planned_lane_depends_on_lanes` | kept: `skills/team/references/lanes.md:34` |
| 205 | Orchestrate: `gin team deps` closes it when lane `<name>` has no open bead and merged PRs list every track of it | `skills/team/references/lanes.md:29` | `test_a_merged_lane_closes_its_placeholder`, `test_an_open_track_or_lane_bead_keeps_it_waiting_with_a_reason` | kept: `skills/team/references/lanes.md:34` |
| 206 | Lane plan: `gin team ready` lists your lane bead | `skills/team/references/lanes.md:33` | `test_ready_lists_the_lane_bead_on_the_lane_branch` | kept: `skills/team/references/lanes.md:38` |
| 207 | Lane plan: `gin team claim <bead>` claims it with every open track of the lane and creates the worktree of the lane | `skills/team/references/lanes.md:33` | `test_claiming_a_lane_bead_gives_the_lane_worktree` | kept: `skills/team/references/lanes.md:38`, `skills/team/references/lanes.md:55` |
| 208 | Lane plan: run the plan stage for the lane in that worktree | `skills/team/references/lanes.md:33` | none | decision: Slash names; now `skills/team/references/lanes.md:38` |
| 209 | Lane plan: record no gate and ask no other member | `skills/team/references/lanes.md:33` | none | kept: `skills/team/references/lanes.md:38` |
| 210 | Lane plan: write it next to the plan of the lead as `<lead plan stem>.lane-<lane>.md` | `skills/team/references/lanes.md:34` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:39` |
| 211 | Lane plan: `Spec: <design doc path>` under its title | `skills/team/references/lanes.md:34` | `test_the_lane_plan_names_its_design_doc` | kept: `skills/team/references/lanes.md:39` |
| 212 | Lane plan: tracks in the schema of the `plan` skill, numbered from 1 | `skills/team/references/lanes.md:34` | none | kept: `skills/team/references/lanes.md:39` |
| 213 | Lane plan: every track has the `Lane:`, `Owner:`, and `Repo:` of the lane, one of its areas as `Area:`, and files inside that area | `skills/team/references/lanes.md:34` | `test_another_lane_another_owner_or_a_file_outside_the_area_fails` | kept: `skills/team/references/lanes.md:39` |
| 214 | Lane plan: it uses only the `## Contracts` entries that `Contracts:` of the lane names | `skills/team/references/lanes.md:34` | none | kept: `skills/team/references/lanes.md:39` |
| 215 | Lane plan: ask the user about each `- TQ-<n> (lane <lane>):` question of the design doc as the plan stage does | `skills/team/references/lanes.md:35` | none | kept: `skills/team/references/lanes.md:40` |
| 216 | Lane plan: write `Decision: <answer>` under it | `skills/team/references/lanes.md:35` | none | kept: `skills/team/references/lanes.md:40` |
| 217 | Lane plan: leave every other question alone | `skills/team/references/lanes.md:35` | none | kept: `skills/team/references/lanes.md:40` |
| 218 | Lane plan: `gin team check-plan <lane plan>` must exit 0 | `skills/team/references/lanes.md:36` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:41` |
| 219 | Lane plan: it checks each track against the declaration of the lane in the plan of the lead | `skills/team/references/lanes.md:36` | `test_a_lane_plan_that_follows_its_lane_passes` | kept: `skills/team/references/lanes.md:41` |
| 220 | Lane plan: it reports each question marked for the lane without a decision and each malformed question line | `skills/team/references/lanes.md:36` | `test_an_open_question_of_the_lane_fails_and_others_are_ignored`, `test_a_malformed_lane_question_is_reported` | kept: `skills/team/references/lanes.md:41` |
| 221 | Lane plan: it refuses a `Spec:` path outside the repository | `skills/team/references/lanes.md:36` | `test_the_spec_stays_inside_the_repository` | kept: `skills/team/references/lanes.md:41` |
| 222 | Lane plan: then commit the lane plan and the design doc on the lane branch | `skills/team/references/lanes.md:36` | none | kept: `skills/team/references/lanes.md:42` |
| 223 | Lane plan: when the `Repo:` of the lane is a workspace child, commit them on `feat/<topic>` of the parent instead | `skills/team/references/lanes.md:36` | none | kept: `skills/team/references/lanes.md:42` |
| 224 | Lane plan: the lead reviews them with the PR of the lane | `skills/team/references/lanes.md:36` | none | kept: `skills/team/references/lanes.md:42` |
| 225 | Lane orchestrate: run the orchestrate stage (`gin orchestrate --plan <lane plan>`) for the lane plan in the lane worktree | `skills/team/references/lanes.md:40` | none | decision: Slash names; now `skills/team/references/lanes.md:46` |
| 226 | Lane orchestrate: it refuses while `gin team check-plan <lane plan>` exits 1 | `skills/team/references/lanes.md:40` | `test_lane_plan_refused_while_check_plan_has_findings` | kept: `skills/team/references/lanes.md:46` |
| 227 | Lane orchestrate: the command does everything below; do none of it by hand | `skills/team/references/lanes.md:40` | none | kept: `skills/team/references/lanes.md:29` |
| 228 | Lane orchestrate: it reads the children of the epic, and creates a bead for each track that has none with the line `Plan: <lane plan path>, Track <N>` | `skills/team/references/lanes.md:41` | `test_lane_plan_creates_only_missing_beads` | kept: `skills/team/references/lanes.md:48` |
| 229 | Lane orchestrate: the bead is under the epic with `--no-inherit-labels`, holding that line and `Lane: <lane>` (in a workspace also `Repo:` and `Reads:`) | `skills/team/references/lanes.md:41` | `test_lane_plan_creates_only_missing_beads` | kept: `skills/team/references/lanes.md:48`, `skills/team/references/lanes.md:31` |
| 230 | Lane orchestrate: its labels are `track:<N>`, `area:<area>`, and `lane:<lane>`, with `--assignee <owner>` | `skills/team/references/lanes.md:41` | `test_labels_and_assignee` | kept: `skills/team/references/lanes.md:31`, `skills/team/references/lanes.md:48` |
| 231 | Lane orchestrate: it adds the dependencies between them, and on every `external: <lead plan path>#lane-<name>` bead of `Depends on lanes:` | `skills/team/references/lanes.md:41` | `test_planned_lane_depends_on_lanes` | kept: `skills/team/references/lanes.md:49` |
| 232 | Lane orchestrate: it resolves the routes of these tracks only, as `gin routes resolve` does, and merges them into the assignment manifest of the workflow | `skills/team/references/lanes.md:42` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/lanes.md:50` |
| 233 | Lane orchestrate: when every track has its bead, it closes the lane bead with the reason `planned in <lane plan path>: <track bead ids>` | `skills/team/references/lanes.md:43` | `test_lane_plan_closes_the_lane_bead` | kept: `skills/team/references/lanes.md:51` |
| 234 | Lane orchestrate: it records no gate | `skills/team/references/lanes.md:43` | `test_lane_plan_records_no_gate` | kept: `skills/team/references/lanes.md:51` |
| 235 | Lane orchestrate: after a failure, run it again: it creates only the missing beads | `skills/team/references/lanes.md:43` | `test_lane_plan_creates_only_missing_beads` | kept: `skills/team/references/lanes.md:51` |
| 236 | Execute: `gin team claim <bead>` claims every open track of the lane and creates or reuses its worktree | `skills/team/references/lanes.md:47` | `test_claim_takes_every_open_track_of_the_lane`, `test_claiming_the_next_track_keeps_the_lane_worktree` | kept: `skills/team/references/lanes.md:55` |
| 237 | Execute: it refuses when another member holds an unexpired lease on any of them | `skills/team/references/lanes.md:47` | `test_a_foreign_lease_on_a_track_of_the_lane_refuses_without_change` | kept: `skills/team/SKILL.md:43` |
| 238 | Execute: claim again at the start of each track: it renews the lease and marks that track in progress | `skills/team/references/lanes.md:47` | `test_claiming_again_renews_the_lease_and_keeps_the_worktree` | kept: `skills/team/references/lanes.md:55` |
| 239 | Execute: run the tracks of the lane in dependency order in that worktree | `skills/team/references/lanes.md:48` | none | kept: `skills/team/references/lanes.md:56` |
| 240 | Execute: the reviewed diff of a track runs from the head of the lane branch when the track started to the last commit of the track | `skills/team/references/lanes.md:48` | none | kept: `skills/team/references/lanes.md:56` |
| 241 | Execute: after the track closes, `git push -u origin feat/<topic>-<lane>` and go on to the next one | `skills/team/references/lanes.md:48` | `test_close_names_the_lane_push` | kept: `skills/team/references/lanes.md:56` |
| 242 | Execute: `gin goal --workflow-id <id>` covers the tracks assigned to you | `skills/team/references/lanes.md:49` | `test_member_goal_covers_only_their_tracks` | kept: `skills/team/references/lanes.md:57` |
| 243 | Execute: `--lane <name>` picks one lane and also covers its unassigned tracks | `skills/team/references/lanes.md:49` | `test_lane_covers_own_and_unassigned_tracks_of_that_lane` | kept: `skills/team/references/lanes.md:57` |
| 244 | Execute: it leaves out tracks that need a human or wait for another lane to merge | `skills/team/references/lanes.md:49` | `test_human_and_waiting_sentences_come_in_that_order` | kept: `skills/team/references/lanes.md:57` |
| 245 | Execute: for a lane not planned yet it prints `No goal: lane <name> has no tracks yet; run /plan for it.` | `skills/team/references/lanes.md:49` | `test_only_lane_beads_left_say_to_plan_each_lane` | kept: `skills/team/references/lanes.md:57` |
| 246 | Execute: when the PR of the lane has merged and tracks remain, the next `gin team claim` starts the branch again from the default branch | `skills/team/references/lanes.md:50` | `test_a_merged_lane_branch_restarts_from_the_default_branch` | kept: `skills/team/references/lanes.md:58` |
| 247 | Execute: if the host kept the merged branch, delete it on origin before the next push | `skills/team/references/lanes.md:50` | none | kept: `skills/team/references/lanes.md:58` |
| 248 | Execute: if the claim reports commits made after the merged PR, merge `origin/<default>` into the branch | `skills/team/references/lanes.md:50` | `test_commits_after_the_merged_head_keep_the_branch` | kept: `skills/team/references/lanes.md:58` |
| 249 | Execute: never force-push | `skills/team/references/lanes.md:50` | none | kept: `skills/team/references/lanes.md:58` |
| 250 | Ship: with a lane plan, `gin team check-plan <lane plan>` must exit 0 before the PR | `skills/team/references/lanes.md:54` | `test_lane_plan_runs_the_lane_plan_check` | kept: `skills/team/references/lanes.md:62` |
| 251 | Ship: stop while a question marked for the lane has no `Decision:` | `skills/team/references/lanes.md:54` | `test_an_open_question_of_the_lane_fails_and_others_are_ignored` | kept: `skills/team/references/lanes.md:62`, `skills/team/references/lanes.md:41` |
| 252 | Ship: deliver the closed tracks of the lane that no merged PR lists yet | `skills/team/references/lanes.md:55` | none | kept: `skills/team/references/lanes.md:63` |
| 253 | Ship: each delivered track needs its review approved or waived | `skills/team/references/lanes.md:55` | none | kept: `skills/team/references/lanes.md:63` |
| 254 | Ship: open tracks stay for a later PR of the same lane | `skills/team/references/lanes.md:55` | `test_lane_gate_needs_only_delivered_tracks` | kept: `skills/team/references/lanes.md:63` |
| 255 | Ship: `gin ship pr` writes the PR body: `Plan:` with the plan path (the lane plan path for its tracks), `Tracks:` with every delivered track number, `Beads:`, and one line per track under `## Tracks` | `skills/team/references/lanes.md:56` | `test_team_pr_text_is_filled` | kept: `skills/team/references/lanes.md:64` |
| 256 | Ship: `gin team deps` and `gin team complete` read `Plan:` and `Tracks:` | `skills/team/references/lanes.md:56` | none | kept: `skills/team/references/lanes.md:64` |
| 257 | Ship: it refuses when the delivered tracks name several plans | `skills/team/references/lanes.md:56` | none | kept: `skills/team/references/lanes.md:64` |
| 258 | Ship: a fix the PR reviewer asks for is committed on the lane branch and pushed | `skills/team/references/lanes.md:57` | none | kept: `skills/team/references/lanes.md:65` |
| 259 | Ship: with `project.review_ledger: true`, first reopen the last approved track and have it reviewed again | `skills/team/references/lanes.md:57` | none | kept: `skills/team/references/lanes.md:65` |
| 260 | Ship: `gin ship close` removes the lane worktree when the lane has no open track | `skills/team/references/lanes.md:58` | `test_team_close_cleans_the_lane_worktree_only_without_open_tracks` | kept: `skills/team/references/lanes.md:66` |
| 261 | Ship: run inside that worktree, it leaves it and prints the `gin worktree cleanup` command to run from the main checkout | `skills/team/references/lanes.md:58` | `test_team_close_leaves_the_lane_worktree_it_runs_in` | kept: `skills/team/references/lanes.md:66` |

## skills/team/references/workspace.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 262 | Read when `gin state --format json` reports `workspace` and `project.team.enabled` is true | `skills/team/references/workspace.md:3` | none | kept: `skills/team/references/workspace.md:3` |
| 263 | Facts of each command are in `docs/reference/cli.md` (`gin team`) and `docs/concepts/state-model.md` | `skills/team/references/workspace.md:3` | none | kept: `skills/team/references/workspace.md:3` |
| 264 | A lane branch starts from `origin/<default_branch>` of the repository of the lane | `skills/team/references/workspace.md:7` | `test_claim_creates_the_child_worktree_from_the_fetched_default_branch` | kept: `skills/team/references/workspace.md:7` |
| 265 | That repository is the child that `Repo:` of its tracks names, else the parent (`Repo: .` or none) | `skills/team/references/workspace.md:7` | `test_a_dot_repo_line_is_the_parent` | kept: `skills/team/references/workspace.md:7` |
| 266 | Its PR targets that branch and is approved by the `team.approvals.ship` roles | `skills/team/references/workspace.md:7` | none | kept: `skills/team/references/workspace.md:7` |
| 267 | Orchestrate creates no child `feat/<topic>` | `skills/team/references/workspace.md:8` | `test_team_workspace_creates_no_child_branch` | kept: `skills/team/references/workspace.md:8` |
| 268 | It creates `feat/<topic>` of the parent from the default branch of the parent and pushes it | `skills/team/references/workspace.md:8` | `test_team_workspace_pushes_the_parent_branch` | kept: `skills/team/references/workspace.md:8` |
| 269 | That branch holds the knowledge records of the epic and, with `project.review_ledger: true`, its review ledgers | `skills/team/references/workspace.md:8` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/team/references/workspace.md:8` |
| 270 | Spec and plan reach the default branch through their own PRs first; lanes start after both merge | `skills/team/references/workspace.md:9` | none | kept: `skills/team/references/workspace.md:9` |
| 271 | `gin team claim <bead>` creates the lane worktree at `.planning/worktrees/<epic>-<lane>` of the checkout where it runs | `skills/team/references/workspace.md:13` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/workspace.md:13`, `skills/team/references/lanes.md:6` |
| 272 | Run it from a parent checkout, or a worktree of it, on `feat/<topic>` | `skills/team/references/workspace.md:13` | none | kept: `skills/team/references/workspace.md:13` |
| 273 | A repository not cloned stops the claim with `gin workspace clone <path>` | `skills/team/references/workspace.md:14` | `test_uncloned_child_refuses_claim_and_takeover_without_a_lease` | kept: `skills/team/references/workspace.md:14` |
| 274 | After a git failure the lease stays: run the claim again | `skills/team/references/workspace.md:14` | `test_fetch_failure_keeps_the_lease_and_says_to_claim_again` | kept: `skills/team/references/workspace.md:14` |
| 275 | The Ledgers section applies with `project.review_ledger: true` | `skills/team/references/workspace.md:18` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/team/references/workspace.md:18` |
| 276 | The ledger of a child track is written to `.planning/reviews/<bead>/` of the parent on `feat/<topic>` | `skills/team/references/workspace.md:20` | none | kept: `skills/team/references/workspace.md:20` |
| 277 | `review-ledger.py` finds it from the track worktree | `skills/team/references/workspace.md:20` | none | kept: `skills/team/references/workspace.md:20` |
| 278 | Checkpoint commits and the review ref stay in the child | `skills/team/references/workspace.md:20` | none | kept: `skills/team/references/workspace.md:20` |
| 279 | Every ledger session, implementer or reviewer, starts with `git pull --rebase` on `feat/<topic>` | `skills/team/references/workspace.md:21` | `test_team_branch_model_is_in_the_skills` | kept: `skills/team/references/workspace.md:21` |
| 280 | It ends with a commit of `.planning/reviews/<bead>/` and a push | `skills/team/references/workspace.md:21` | none | kept: `skills/team/references/workspace.md:21` |
| 281 | This is a team convention; the tools do not do it | `skills/team/references/workspace.md:21` | none | kept: `skills/team/references/workspace.md:21` |
| 282 | For a child track, `team handoff` pushes `feat/<topic>` of the parent when it has unpushed ledger commits | `skills/team/references/workspace.md:22` | `test_handoff_pushes_the_parent_ledger_branch_and_takeover_pulls_it_first` | kept: `skills/team/references/workspace.md:22` |
| 283 | It refuses another branch with such commits | `skills/team/references/workspace.md:22` | `test_handoff_pushes_only_a_parent_feat_branch_and_a_rejected_push_keeps_the_bead` | kept: `skills/team/references/workspace.md:22` |
| 284 | `team takeover` pulls it when it has an upstream | `skills/team/references/workspace.md:22` | `test_handoff_pushes_the_parent_ledger_branch_and_takeover_pulls_it_first` | kept: `skills/team/references/workspace.md:22` |
| 285 | Ship opens the `feat/<topic>` PR of the parent, targeting the default branch of the parent | `skills/team/references/workspace.md:26` | `test_team_workspace_pr_opens_the_lane_and_the_parent_pull_requests` | kept: `skills/team/references/workspace.md:26` |
| 286 | After the last PR has merged, an area lead runs `gin team complete <epic>` | `skills/team/references/workspace.md:27` | `test_member_without_lead_role_exits_2` | kept: `skills/team/references/workspace.md:26`, `skills/team/SKILL.md:58` |
| 287 | Exit 1 lists what is missing: report it and wait | `skills/team/references/workspace.md:27` | `test_track_no_merged_pull_request_lists_leaves_epic_open_and_exits_1` | kept: `skills/team/SKILL.md:58` |

## skills/team-setup/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 288 | Description: set up or join gin team mode: members, roles, areas, approvals, generated conventions, hooks, and optional shared Beads | `skills/team-setup/SKILL.md:3` | none | kept: `skills/team-setup/SKILL.md:3` |
| 289 | `disable-model-invocation: true` | `skills/team-setup/SKILL.md:4` | none | kept: `skills/team-setup/SKILL.md:4` |
| 290 | Requires `.agent-workflow/config.yaml`; if it is missing, tell the user to run the setup skill once and stop | `skills/team-setup/SKILL.md:9` | none | decision: Slash names; now `skills/team-setup/SKILL.md:9` |
| 291 | Ask one question per message | `skills/team-setup/SKILL.md:9` | none | kept: `skills/team-setup/SKILL.md:9` |
| 292 | Ask whether the user is the lead enabling team mode or a member joining | `skills/team-setup/SKILL.md:9` | none | kept: `skills/team-setup/SKILL.md:9` |
| 293 | Lead 1: collect the host (`github`, `gitlab`, `gitea`, or `codecommit`) and the commit convention (`conventional` or `none`) | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:13` |
| 294 | Lead 1: collect the git email, roles, and host login of each member | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:14` |
| 295 | Lead 1: on `codecommit`, also `aws_identity` of each approver: the IAM user name, or `<role>/<session>` such as `Dev/alice` for an assumed role | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:14` |
| 296 | Lead 1: collect areas: name, path globs that include the tests of the area, `lead` role, optional `roles` allowed to own tracks | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:15` |
| 297 | Lead 1: propose `host` for `requirement_confirmed`, `plan_approved`, `ship`, and `roadmap`: a merged pull request is the proof, and the branch protection of the host enforces approvals | `skills/team-setup/SKILL.md:12` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/team-setup/SKILL.md:16` |
| 298 | Lead 1: or roles instead: `requirement_confirmed` roles, `plan_approved: area_lead` or roles, `ship` roles, `roadmap` roles (who approves the roadmap PR), `[]` for none | `skills/team-setup/SKILL.md:12` | none | decision: Slash names; now `skills/team-setup/SKILL.md:17` |
| 299 | Lead 1: `{all: [..], any: [..]}` requires each `all` role and one `any` role | `skills/team-setup/SKILL.md:12` | `test_any_required_with_all` | kept: `skills/team-setup/SKILL.md:17` |
| 300 | Lead 1: `permissions.milestone` roles: who may write milestones; empty or unset for any member | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:18` |
| 301 | Lead 1: optional shared Beads: a separate repository that already has one commit (for example created with a README), as `beads_sync.remote` such as `git+ssh://git@github.com/<org>/<project>-beads.git` | `skills/team-setup/SKILL.md:12` | none | kept: `skills/team-setup/SKILL.md:19` |
| 302 | Lead 2: show the resulting `team:` YAML and get confirmation | `skills/team-setup/SKILL.md:13` | none | kept: `skills/team-setup/SKILL.md:20` |
| 303 | Lead 2: write it with `gin setup configure --approve --set 'team=<json>'` | `skills/team-setup/SKILL.md:13` | `test_configure_requires_explicit_approval_before_user_authored_write` | kept: `skills/team-setup/SKILL.md:20` |
| 304 | Lead 2: add `--set 'artifacts.spec_review="pr"'` when `requirement_confirmed` has roles or `host` | `skills/team-setup/SKILL.md:13` | none | kept: `skills/team-setup/SKILL.md:20` |
| 305 | Lead 2: exit 2 lists every rule the config breaks; fix them and retry | `skills/team-setup/SKILL.md:13` | none | kept: `skills/team-setup/SKILL.md:20` |
| 306 | Lead 3: `gin team init` (`--ci` adds a CI job) | `skills/team-setup/SKILL.md:14` | `test_gitlab_files_and_ci` | kept: `skills/team-setup/SKILL.md:21` |
| 307 | Lead 3: report the files it skipped | `skills/team-setup/SKILL.md:14` | `test_user_owned_file_is_skipped_unless_forced` | kept: `skills/team-setup/SKILL.md:21` |
| 308 | Lead 3: commit on a branch, push, and offer to open a PR | `skills/team-setup/SKILL.md:14` | none | kept: `skills/team-setup/SKILL.md:21` |
| 309 | Lead 4: with `beads_sync`: `bd dolt remote add origin <remote>`, then `gin team sync` | `skills/team-setup/SKILL.md:15` | `test_sync_needs_a_remote` | kept: `skills/team-setup/SKILL.md:22` |
| 310 | Lead 5: tell the lead what to enable on the host: branch protection on the base branch requiring a PR with one approval, code-owner review where the host has it, and required status checks where the host runs CI | `skills/team-setup/SKILL.md:16` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/team-setup/SKILL.md:23` |
| 311 | Lead 5: the settings per host are in `references/hosts.md` of the `team` skill | `skills/team-setup/SKILL.md:16` | none | kept: `skills/team-setup/SKILL.md:23` |
| 312 | Lead 5: the CI spec and CODEOWNERS step runs only when the repository variable `GIN_WORKFLOW_INSTALL` holds a command that installs gin-workflow | `skills/team-setup/SKILL.md:16` | none | kept: `skills/team-setup/SKILL.md:23` |
| 313 | Lead 5: on GitLab also add the `include` for `.gitlab/ci/gin-workflow.yml` (the CI section of `docs/guides/team.md`) | `skills/team-setup/SKILL.md:16` | none | kept: `skills/team-setup/SKILL.md:23` |
| 314 | Member 1: `gin team whoami` must print your entry; otherwise fix `git config user.email` or ask the lead to add you | `skills/team-setup/SKILL.md:19` | none | kept: `skills/team-setup/SKILL.md:26` |
| 315 | Member 2: `gin team hooks` installs the commit-msg hook without replacing Beads hooks | `skills/team-setup/SKILL.md:20` | `test_shim_in_active_hooks_dir` | kept: `skills/team-setup/SKILL.md:27` |
| 316 | Member 3: log in to the host CLI with the login command in `references/hosts.md` | `skills/team-setup/SKILL.md:21` | none | kept: `skills/team-setup/SKILL.md:28` |
| 317 | Member 4: with `beads_sync` and no `.beads/` yet: `bd init --remote <remote>` | `skills/team-setup/SKILL.md:22` | none | kept: `skills/team-setup/SKILL.md:29` |
| 318 | Member 4: with an existing `.beads/`, ask before replacing it | `skills/team-setup/SKILL.md:22` | none | kept: `skills/team-setup/SKILL.md:29` |
| 319 | Member 5: `gin setup doctor --format json`: every check in `checks_details.team` must be true; follow its `team:` actions otherwise | `skills/team-setup/SKILL.md:23` | none | kept: `skills/team-setup/SKILL.md:30` |

## skills/setup/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 320 | Description: use when a repository needs first-time gin-workflow configuration or explicitly requested setup maintenance | `skills/setup/SKILL.md:3` | none | kept: `skills/setup/SKILL.md:3` |
| 321 | `disable-model-invocation: true` | `skills/setup/SKILL.md:4` | `test_claude_code_build_keeps_the_visibility_keys` | kept: `skills/setup/SKILL.md:4` |
| 322 | One setup session outside the lifecycle | `skills/setup/SKILL.md:9` | none | kept: `skills/setup/SKILL.md:9` |
| 323 | Do not require generated configuration, a context manifest, or a durable approval record before the initial setup; they do not exist until it completes | `skills/setup/SKILL.md:9` | none | kept: `skills/setup/SKILL.md:9` |
| 324 | The CLI is `gin setup <subcommand>` | `skills/setup/SKILL.md:9` | none | kept: `skills/setup/SKILL.md:9` |
| 325 | Setup runs with one main harness | `skills/setup/SKILL.md:13` | none | kept: `skills/setup/SKILL.md:13` |
| 326 | Ask exactly one question at a time and wait for its answer; do not combine questions | `skills/setup/SKILL.md:15` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:13` |
| 327 | Do not infer required answers | `skills/setup/SKILL.md:15` | none | kept: `skills/setup/SKILL.md:13` |
| 328 | 1 Project type: show the `project` block of `gin setup detect --format json` (stage, shape, monorepo, stack, packages); confirm or edit | `skills/setup/SKILL.md:17` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:15` |
| 329 | 1 Never propose `legacy` unless the user says so | `skills/setup/SKILL.md:17` | none | kept: `skills/setup/SKILL.md:15` |
| 330 | 2 Rigor: suggest `suggested_rigor` | `skills/setup/SKILL.md:18` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:16` |
| 331 | 2 `easy`: no worktree, self-check review; `standard`: worktree for parallel work, independent review; `strict`: always a worktree, independent review with a review ledger | `skills/setup/SKILL.md:18` | none | kept: `skills/setup/SKILL.md:16` |
| 332 | 3 Verify commands: confirm the detected lint, typecheck, test, build, and e2e commands; the user may edit any | `skills/setup/SKILL.md:19` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:17` |
| 333 | 3 On greenfield, ask for `stack_intent` instead | `skills/setup/SKILL.md:19` | none | kept: `skills/setup/SKILL.md:17` |
| 334 | 4 Code index: brownfield or legacy only | `skills/setup/SKILL.md:20` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:18` |
| 335 | 4 `codegraph.installed` true and not `indexed`: offer `codegraph init`, and run it only on approval | `skills/setup/SKILL.md:20` | none | kept: `skills/setup/SKILL.md:18` |
| 336 | 4 `codegraph.installed` false: print one line suggesting CodeGraph with the link to the recommended-tools guide; do not ask, install, or wait | `skills/setup/SKILL.md:20` | none | kept: `skills/setup/SKILL.md:18` |
| 337 | 5 Task tracking: `markdown` (default) or `beads` (needs Beads), passed as `--task-tracking` | `skills/setup/SKILL.md:21` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:19` |
| 338 | 6 Workspace: ask whether this repository is the parent of several repositories (services, apps, a frozen legacy, shared Beads) | `skills/setup/SKILL.md:22` | none | kept: `skills/setup/SKILL.md:20` |
| 339 | 6 On yes pass `--workspace` to `preset` and `init`; it writes an empty `workspace.repos` and the `.gitignore` lines of the parent | `skills/setup/SKILL.md:22` | none | kept: `skills/setup/SKILL.md:20` |
| 340 | 6 Then ask for each repository its `path`, `url`, `shape`, whether it is frozen, its default branch, and its checks, and run `gin workspace add` for each | `skills/setup/SKILL.md:22` | `test_workspace_skills_use_child_aware_commands` | kept: `skills/setup/SKILL.md:20` |
| 341 | 6 Run `gin workspace clone --all`, which installs the hooks | `skills/setup/SKILL.md:22` | `test_clone_installs_verify_hooks` | kept: `skills/setup/SKILL.md:20` |
| 342 | 6 In team mode, after `/gin:team-setup` run `gin team init --all-repos`, then commit and open a pull request in each child | `skills/setup/SKILL.md:22` | `test_workspace_skills_use_child_aware_commands` | kept: `skills/setup/SKILL.md:20` |
| 343 | 7 Host CI: ask whether the host runs CI on pull requests | `skills/setup/SKILL.md:23` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/setup/SKILL.md:21` |
| 344 | 7 On yes add `--set verify.run_at=host`: the host CI runs the test suite and the pre-push hook runs none | `skills/setup/SKILL.md:23` | `test_setup_team_setup_workflow_and_contract` | kept: `skills/setup/SKILL.md:21` |
| 345 | 7 On no, the rigor decides (`push`, or `track` under `strict`) | `skills/setup/SKILL.md:23` | none | kept: `skills/setup/SKILL.md:21` |
| 346 | Then 1: `gin setup preset` with its flags returns the assignments | `skills/setup/SKILL.md:26` | `test_preset_proposes_explicit_assignments` | kept: `skills/setup/SKILL.md:24` |
| 347 | Then 1: add any user edits as extra `--set` assignments | `skills/setup/SKILL.md:26` | none | kept: `skills/setup/SKILL.md:24` |
| 348 | Then 2: run `init --dry-run` with the harness and every assignment | `skills/setup/SKILL.md:27` | `test_init_dry_run_returns_complete_proposed_configuration` | kept: `skills/setup/SKILL.md:25` |
| 349 | Then 2: present `configuration` | `skills/setup/SKILL.md:27` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:25` |
| 350 | Then 2: present the proposed `rule_packs`; the user may add or remove packs as an extra `--set rules.packs=[...]` | `skills/setup/SKILL.md:27` | none | kept: `skills/setup/SKILL.md:25` |
| 351 | Then 2: present each `rule_tool_checks` item with its `suggest` snippet (suggestions only; setup never edits lint or type configs) | `skills/setup/SKILL.md:27` | none | kept: `skills/setup/SKILL.md:25` |
| 352 | Then 2: present the exact files and actions, and any validation error | `skills/setup/SKILL.md:27` | `test_init_dry_run_reports_exact_actions_without_writing` | kept: `skills/setup/SKILL.md:25` |
| 353 | Then 2: do not write on dry-run | `skills/setup/SKILL.md:27` | `test_init_dry_run_reports_exact_actions_without_writing` | kept: `skills/setup/SKILL.md:25` |
| 354 | Then 3: obtain explicit native-harness approval for the proposal | `skills/setup/SKILL.md:28` | `test_init_requires_approval_before_any_first_time_write` | kept: `skills/setup/SKILL.md:26` |
| 355 | Then 4: run one approved `init` with the same harness and the same assignments | `skills/setup/SKILL.md:29` | `test_setup_quick_flow_asks_five_questions_without_advanced_groups` | kept: `skills/setup/SKILL.md:27` |
| 356 | Then 4: the CLI validates before any atomic write | `skills/setup/SKILL.md:29` | `test_init_applies_approved_configuration_atomically_in_one_call` | kept: `skills/setup/SKILL.md:27` |
| 357 | Then 5: when `verify.checks` is configured, run `gin hooks install` (quality checks run in `pre-commit`/`pre-push`) | `skills/setup/SKILL.md:30` | none | kept: `skills/setup/SKILL.md:28` |
| 358 | Then 5: if it reports `occupied` or `missing`, show the user the printed instruction; never overwrite a hook | `skills/setup/SKILL.md:30` | none | kept: `skills/setup/SKILL.md:28` |
| 359 | Then 6: Claude Code main harness only, when `~/.claude/settings.json` has no `autoCompactWindow`: propose `200000` in one sentence | `skills/setup/SKILL.md:31` | `test_setup_offers_the_compaction_point_only_when_unset` | kept: `skills/setup/SKILL.md:29` |
| 360 | Then 6: the reason: a session then compacts near 200K tokens instead of near its 1M window, and the `gin prime` card brings the workflow state back | `skills/setup/SKILL.md:31` | none | kept: `skills/setup/SKILL.md:29` |
| 361 | Then 6: write the key only on yes and keep the other keys of the file | `skills/setup/SKILL.md:31` | none | kept: `skills/setup/SKILL.md:29` |
| 362 | Then 6: never change an existing value, and never write project settings | `skills/setup/SKILL.md:31` | `test_setup_offers_the_compaction_point_only_when_unset` | kept: `skills/setup/SKILL.md:29` |
| 363 | Then 7: report the structured result and stop; do not invoke `discuss` or any other lifecycle stage | `skills/setup/SKILL.md:32` | none | kept: `skills/setup/SKILL.md:30` |
| 364 | Answers become `--set` assignments in `.agent-workflow/config.yaml` | `skills/setup/SKILL.md:34` | none | kept: `skills/setup/SKILL.md:23` |
| 365 | One invocation of setup completes the initial setup | `skills/setup/SKILL.md:36` | none | decision: Slash names; now `skills/setup/SKILL.md:32` |
| 366 | Repeated identical `init` calls are idempotent | `skills/setup/SKILL.md:36` | `test_init_creates_documented_layout_and_is_idempotent` | kept: `skills/setup/SKILL.md:32` |
| 367 | Lifecycle stages never call setup automatically | `skills/setup/SKILL.md:36` | none | kept: `skills/setup/SKILL.md:32` |
| 368 | Maintenance: on an initialized repository, run only the action the user requested, from the listed eleven | `skills/setup/SKILL.md:40` | none | kept: `skills/setup/SKILL.md:36` |
| 369 | Maintenance: `doctor` reports missing git hooks and missing verify commands, a stale codegraph index, and a greenfield stage that now has sources | `skills/setup/SKILL.md:40` | none | kept: `skills/setup/SKILL.md:36` |
| 370 | Maintenance: present the dry-run output before user-authored configuration changes, upgrades, rollback, or data movement | `skills/setup/SKILL.md:40` | none | kept: `skills/setup/SKILL.md:36` |
| 371 | Maintenance: after bootstrap, protected mutations use the approval and evidence capabilities | `skills/setup/SKILL.md:40` | none | kept: `skills/setup/SKILL.md:36` |
| 372 | The CLI must not prompt, choose policy, or manufacture approval | `skills/setup/SKILL.md:42` | none | kept: `skills/setup/SKILL.md:38` |

## skills/migrate-specs/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 373 | Description: move a legacy .planning specs/plans layout into the SDD docs/ layout, then optionally seed living specs | `skills/migrate-specs/SKILL.md:3` | none | kept: `skills/migrate-specs/SKILL.md:3` |
| 374 | `disable-model-invocation: true` | `skills/migrate-specs/SKILL.md:4` | none | kept: `skills/migrate-specs/SKILL.md:4` |
| 375 | Load only when the user invokes it | `skills/migrate-specs/SKILL.md:9` | none | kept: `skills/migrate-specs/SKILL.md:9` |
| 376 | 1: run `gin specs migrate --dry-run`; show the moves, skipped files, and refusals | `skills/migrate-specs/SKILL.md:11` | `test_dry_run_changes_nothing` | kept: `skills/migrate-specs/SKILL.md:11` |
| 377 | 2: uncommitted changes always stop; ask the user to commit first | `skills/migrate-specs/SKILL.md:12` | `test_refusals` | kept: `skills/migrate-specs/SKILL.md:12` |
| 378 | 2: an approved-but-unshipped workflow or an open worktree stops unless the user explicitly accepts `--force` | `skills/migrate-specs/SKILL.md:12` | `test_refusals`, `test_open_worktree_refuses` | kept: `skills/migrate-specs/SKILL.md:12` |
| 379 | 3: get the approval of the user (stage contract, Approvals) | `skills/migrate-specs/SKILL.md:13` | none | decision: Pointers to a stage contract section; now `skills/migrate-specs/SKILL.md:13` |
| 380 | 3: `git switch -c chore/migrate-specs`, run `gin specs migrate [--force]`, then commit (`chore(specs): migrate .planning to SDD layout`) | `skills/migrate-specs/SKILL.md:13` | `test_migrate_moves_with_git_and_switches_layout` | kept: `skills/migrate-specs/SKILL.md:13` |
| 381 | 3: never commit on `main`/`master` | `skills/migrate-specs/SKILL.md:13` | none | kept: `skills/migrate-specs/SKILL.md:13` |
| 382 | 4: ask whether to seed living specs now | `skills/migrate-specs/SKILL.md:14` | none | kept: `skills/migrate-specs/SKILL.md:14` |
| 383 | 4: if `artifacts.codebase` is empty, stop and ask the user to run `/gin:tech-doc` first | `skills/migrate-specs/SKILL.md:15` | none | kept: `skills/migrate-specs/SKILL.md:15` |
| 384 | 4: propose a capability list from `docs/codebase` and `docs/changes/archive/*/03-design.md` (`design.md` in folders from before numbering); the user edits it | `skills/migrate-specs/SKILL.md:16` | none | kept: `skills/migrate-specs/SKILL.md:16` |
| 385 | 4: for each capability, one at a time: draft `docs/specs/<cap>/spec.md` from `gin specs template spec.md`, describing current behavior only | `skills/migrate-specs/SKILL.md:17` | none | kept: `skills/migrate-specs/SKILL.md:17` |
| 386 | 4: IDs `REQ-<CAP>-001…` and at least one GIVEN/WHEN/THEN scenario each | `skills/migrate-specs/SKILL.md:17` | none | kept: `skills/migrate-specs/SKILL.md:17` |
| 387 | 4: add it to `docs/specs/README.md`, run `gin specs lint`, show the draft and wait for approval, then commit | `skills/migrate-specs/SKILL.md:17` | none | kept: `skills/migrate-specs/SKILL.md:17` |
| 388 | 4: stopping midway keeps the committed capabilities | `skills/migrate-specs/SKILL.md:18` | none | kept: `skills/migrate-specs/SKILL.md:18` |
| 389 | 5: report the branch, commits, and remaining capabilities | `skills/migrate-specs/SKILL.md:19` | none | kept: `skills/migrate-specs/SKILL.md:19` |
| 390 | 5: merging needs approval (stage contract, Approvals) | `skills/migrate-specs/SKILL.md:19` | none | decision: Pointers to a stage contract section; now `skills/migrate-specs/SKILL.md:19` |
