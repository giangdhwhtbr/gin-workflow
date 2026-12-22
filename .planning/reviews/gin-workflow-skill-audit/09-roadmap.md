# Track 9 rule inventory: roadmap, allocate, milestone, and retro

Base commit: `839608f0`. Every path is relative to `plugins/gin-workflow/src/`. A `Source` line number refers to the base commit, and a `kept` line number to the tree of the rewrite.

A `decision` names a row of the decisions table of the spec. Its wording for the setup guard is in the decisions of track 9 in the plan.

Criterion 6: the commands and flags were checked against `--help`, and the state, configuration, and JSON names against a grep. No description changed, so `docs/reference/skills.md` and `skills.vi.md` stay as they are.

Repeated passages that now have one home:

- The setup guard and the Beads requirement: `gin milestone list --json`. The old guard read `effective-config.yaml` of the main checkout; the command reads `.agent-workflow/config.yaml`.
- The formulas of `estimate_accuracy`, `capacity_used`, `completion_percent`, and `capacity`: `gin milestone show --json`. The working days from `started_at` to `closed_at` or today, which `milestone-close` and `retro` computed by hand: `epics[].actual_days` of the same output.
- The bound of a milestone: Load in `way-of-working.md`, for team mode and for a milestone that does not exist yet.
- Adoption candidates, the re-run rule, the outcome and demo question, keeping the confirmed way of working, and never asking the team composition: `roadmap/SKILL.md`.
- The `<capability> integration` epic: `capability-epics.md`. The exit criteria: the Milestone block of `way-of-working.md`.
- What a prep type needs, and where a finding or an answer is recorded: `prep-catalog.md`.

Wording to know at review:

- The `[gin roadmap]` comment names `/gin:discuss <epic>`. An epic whose newest comment has the old `/discuss` text gets one more comment on the next sync.
- `story-points.md` said "the confirmed spec" for a score that `discuss` takes before the spec is confirmed; it now says "the spec".
- `milestone-close` opens a pull request only when `team.approvals.roadmap` lists roles, and `roadmap` also for `host`. The text disagreed before this track, no decision covers it, and it stays as it was.

No test was removed. Changed: `test_roadmap_manager_view_and_milestone_plan`, `test_roadmap_cadence_points_to_allocate`, and `test_milestone_close_moves_spillover_and_records_the_result`, where `both ends included` left the list (covered by `TotalsTests`). New: `test_the_setup_guard_is_the_cli` and `test_list_without_setup_names_setup`. No line of `tests/install_smoke_test.sh` pins changed wording.

Characters, base commit to this tree:

| File | Before | After |
|---|---|---|
| `skills/roadmap/SKILL.md` | 11819 | 10917 |
| `skills/roadmap/references/capability-epics.md` | 1746 | 1604 |
| `skills/roadmap/references/manager-view.md` | 3136 | 2644 |
| `skills/roadmap/references/milestone-plan.md` | 3530 | 3462 |
| `skills/roadmap/references/story-points.md` | 3370 | 3312 |
| `skills/roadmap/references/way-of-working.md` | 4077 | 3691 |
| `skills/allocate/SKILL.md` | 3769 | 3702 |
| `skills/allocate/references/prep-catalog.md` | 1717 | 1629 |
| `skills/milestone-close/SKILL.md` | 9152 | 8638 |
| `skills/retro/SKILL.md` | 3166 | 2970 |

## skills/roadmap/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 1 | Description: turns the tech-doc set or a product brief into a confirmed roadmap file and dependent Beads epics, optionally under a dated milestone; reconciles both on re-run | `skills/roadmap/SKILL.md:3` | none | kept: `skills/roadmap/SKILL.md:3` |
| 2 | `disable-model-invocation: true` | `skills/roadmap/SKILL.md:4` | `test_skill_visibility.py` | kept: `skills/roadmap/SKILL.md:4` |
| 3 | Runs only on `/roadmap` | `skills/roadmap/SKILL.md:9` | `test_skill_visibility.py` | kept: `skills/roadmap/SKILL.md:9` |
| 4 | Outside the lifecycle: records no gate | `skills/roadmap/SKILL.md:9` | none | kept: `skills/roadmap/SKILL.md:9` |
| 5 | One question per message | `skills/roadmap/SKILL.md:9` | none | kept: `skills/roadmap/SKILL.md:9` |
| 6 | Never write the roadmap file or touch Beads before the PM explicitly confirms the roadmap | `skills/roadmap/SKILL.md:9` | none | kept: `skills/roadmap/SKILL.md:9` |
| 7 | Without gin setup (`effective-config.yaml` missing in the main checkout): tell the user to run `/setup` once and do nothing else | `skills/roadmap/SKILL.md:12` | none | decision: Repeated passages (the setup guard in four skills); now `skills/roadmap/SKILL.md:12` |
| 8 | `gin state --format json` gives `project.stage` and `project.layout` | `skills/roadmap/SKILL.md:13` | none | kept: `skills/roadmap/SKILL.md:13` |
| 9 | The roadmap file is `.planning/roadmap.md`, or `docs/roadmap.md` with `project.layout: sdd` | `skills/roadmap/SKILL.md:13` | `test_roadmap_file.py` | kept: `skills/roadmap/SKILL.md:13` |
| 10 | `brownfield` or `legacy` prefers the tech-doc folder: `.planning/codebase/`, or `artifacts.codebase` (default `docs/codebase/`) with the SDD layout | `skills/roadmap/SKILL.md:14` | none | kept: `skills/roadmap/SKILL.md:14` |
| 11 | Folder missing: recommend `/tech-doc` once in one sentence, then ask for a product brief (a path or the text) | `skills/roadmap/SKILL.md:14` | none | kept: `skills/roadmap/SKILL.md:14` |
| 12 | `greenfield` needs a product brief too | `skills/roadmap/SKILL.md:14` | none | kept: `skills/roadmap/SKILL.md:14` |
| 13 | `--milestone` 1: before anything else run `gin milestone show <id> --json` | `skills/roadmap/SKILL.md:17` | none | kept: `skills/roadmap/SKILL.md:17` |
| 14 | `--milestone` 1: a non-zero exit or `status: closed` stops the skill; report the message | `skills/roadmap/SKILL.md:17` | none | kept: `skills/roadmap/SKILL.md:17` |
| 15 | `--milestone` 1: in team mode stop when `project.team.permissions.milestone` lists roles and none is in `project.team.me.roles`; name the roles | `skills/roadmap/SKILL.md:17` | `test_req_012_milestone_writes_need_a_permitted_role` | kept: `skills/roadmap/SKILL.md:17` |
| 16 | `--milestone` 1: `project.team.me` is null for a non-member, so the check stops | `skills/roadmap/SKILL.md:17` | `test_req_012_milestone_writes_need_a_permitted_role` | kept: `skills/roadmap/SKILL.md:17` |
| 17 | `--milestone` 1: `permissions` is absent when team mode is off, so no check applies | `skills/roadmap/SKILL.md:17` | none | kept: `skills/roadmap/SKILL.md:17` |
| 18 | `--milestone` 2: in step 4 score `Points:` for every epic of the milestone per the Estimates block of milestone plan | `skills/roadmap/SKILL.md:18` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/SKILL.md:18` |
| 19 | `--milestone` 2: ask the demo of the milestone, or propose one from the capabilities of its epics | `skills/roadmap/SKILL.md:18` | none | kept: `skills/roadmap/SKILL.md:18` |
| 20 | `--milestone` 2: propose for adoption the epics the demo needs; name each one left out and why | `skills/roadmap/SKILL.md:18` | none | kept: `skills/roadmap/SKILL.md:18` |
| 21 | `--milestone` 2: ask the lanes of the sprint (streams of work that each run one epic at a time), default the number that starts the `AI capacity:` line | `skills/roadmap/SKILL.md:18` | `test_default_lanes_chain` | kept: `skills/roadmap/SKILL.md:18` |
| 22 | `--milestone` 2: bound adoption by the scarcest role group or the lanes, per the Load block of way of working | `skills/roadmap/SKILL.md:18` | none | kept: `skills/roadmap/SKILL.md:18` |
| 23 | `--milestone` 3: candidates are the beads of `gin task list --label roadmap --type epic --limit 0 --json` with status `open` or `in_progress` and no `parent` | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:19` |
| 24 | `--milestone` 3: propose which join, each with an estimate; `in_progress` uses its remaining working days | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:20` |
| 25 | `--milestone` 3: the PM may add or drop epics and change points | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:20` |
| 26 | `--milestone` 3: by dependency layer: no open blocker first; an epic with an open blocker only when that blocker is proposed too | `skills/roadmap/SKILL.md:19` | smoke test, `no open blocker first` | kept: `skills/roadmap/SKILL.md:21` |
| 27 | `--milestone` 3: stop when the sum of estimates reaches the bound times the working days (Monday to Friday) between `start` and `end` of the milestone | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:21`, `skills/roadmap/references/way-of-working.md:23` |
| 28 | `--milestone` 3: name the epics left out and why (blocked, or over capacity) | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:22` |
| 29 | `--milestone` 3: name each adopted epic that `gin milestone show` warns `oversized`, with a proposed split | `skills/roadmap/SKILL.md:19` | `test_oversized` | kept: `skills/roadmap/SKILL.md:22` |
| 30 | `--milestone` 3: never propose a closed epic | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:19` |
| 31 | `--milestone` 3: never change the title, description, or dependencies of an adopted epic | `skills/roadmap/SKILL.md:19` | none | kept: `skills/roadmap/SKILL.md:23` |
| 32 | `--milestone` 4: the file groups epics under `## Milestone: <title>` | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24` |
| 33 | `--milestone` 4: the group opens with `Outcome:` and `Demo:` (manager view), `Spec ready by:`, and the `Integration point:` block of the Milestone block | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24`, `skills/roadmap/references/way-of-working.md:29` |
| 34 | `--milestone` 4: `Milestone: <id>`, `Points: <n>`, and `Estimate: <days>` per epic | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24` |
| 35 | `--milestone` 4: name each adopted epic whose `spec_confirmed` is false in `gin milestone show` | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24` |
| 36 | `--milestone` 4: epics without a milestone go under `## Unassigned` | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24` |
| 37 | `--milestone` 4: a file without these lines is still valid input | `skills/roadmap/SKILL.md:20` | none | kept: `skills/roadmap/SKILL.md:24` |
| 38 | `--milestone` 5: in step 6, after the sync, and after the roadmap PR merges when `team.approvals.roadmap` has a policy, set membership with `gin milestone move <epic>... --to <id>` | `skills/roadmap/SKILL.md:21` | none | kept: `skills/roadmap/SKILL.md:25` |
| 39 | `--milestone` 5: points with `gin points` | `skills/roadmap/SKILL.md:21` | none | kept: `skills/roadmap/SKILL.md:25` |
| 40 | `--milestone` 5: lanes with `gin milestone update <id> --lanes <n>` when they differ from `lanes` of `gin milestone show` | `skills/roadmap/SKILL.md:21` | `test_lanes_on_create_and_update` | kept: `skills/roadmap/SKILL.md:25` |
| 41 | `--milestone` 5: set membership, points, and lanes in no other way | `skills/roadmap/SKILL.md:21` | none | kept: `skills/roadmap/SKILL.md:25` |
| 42 | `--milestone` 5: a non-zero `move` or `points` stops; report its message and which epics were already set | `skills/roadmap/SKILL.md:21` | none | kept: `skills/roadmap/SKILL.md:25` |
| 43 | `--milestone` 5: the four messages: a denied role (exit 2) naming the roles; `pull failed, nothing written`; `moved <epics>; <epic> failed: ...`; `<change> written locally but not pushed` | `skills/roadmap/SKILL.md:21` | `test_req_012_milestone_writes_need_a_permitted_role`, `test_req_016_failed_pull_writes_nothing`, `test_req_005_partial_move_names_moved_and_failed`, `test_req_016_rejected_or_timed_out_push_keeps_the_local_write` | kept: `skills/roadmap/SKILL.md:25`; cli: `test_req_012_milestone_writes_need_a_permitted_role`, `test_req_016_failed_pull_writes_nothing`, `test_req_005_partial_move_names_moved_and_failed`, `test_req_016_rejected_or_timed_out_push_keeps_the_local_write` |
| 44 | `--milestone` 5: a re-run continues, and Beads wins | `skills/roadmap/SKILL.md:21` | none | kept: `skills/roadmap/SKILL.md:25`, `skills/roadmap/SKILL.md:26` |
| 45 | `--milestone` 6: on a re-run Beads wins for membership and points | `skills/roadmap/SKILL.md:22` | none | kept: `skills/roadmap/SKILL.md:26` |
| 46 | `--milestone` 6: compare `gin milestone show` with the file and report each difference, for example `E1 points: file 5, Beads 8`, without writing Beads | `skills/roadmap/SKILL.md:22` | none | kept: `skills/roadmap/SKILL.md:26` |
| 47 | Step 1: read every file of the tech-doc folder, subsystem subfolders included, or the product brief | `skills/roadmap/SKILL.md:25` | smoke test, `every file of the tech-doc folder` | kept: `skills/roadmap/SKILL.md:29` |
| 48 | Step 1: read it yourself, no subagent summaries, because epic dependencies come from reading across files | `skills/roadmap/SKILL.md:25` | none | kept: `skills/roadmap/SKILL.md:29` |
| 49 | Step 1: then living specs (or `.planning/specs/`) and the roadmap file if it exists | `skills/roadmap/SKILL.md:25` | none | kept: `skills/roadmap/SKILL.md:29` |
| 50 | Step 1: then `gin task list --label roadmap --type epic --all --json`; `--type epic` keeps out the tracks, which inherit the label | `skills/roadmap/SKILL.md:25` | none | kept: `skills/roadmap/SKILL.md:29` |
| 51 | Step 1: with `.codegraph/`, check load-bearing claims with `codegraph explore` | `skills/roadmap/SKILL.md:25` | none | kept: `skills/roadmap/SKILL.md:29` |
| 52 | Step 2: at most `project.max_questions` questions (default 8) | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:31` |
| 53 | Step 2: at the cap, say the scope is too large or unclear and propose splitting it into smaller epics, or list the rest as assumptions | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:31` |
| 54 | Step 2: topics: business goals, deadline, fixed constraints (downtime, data migration), non-goals, cutover | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:30` |
| 55 | Step 2: never ask the team composition: team mode reads `team.members`, otherwise the lanes apply | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:33` |
| 56 | Step 2: ask about AI capacity: whether the team builds with AI agents, how many AI accounts, the quota of each member | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:32` |
| 57 | Step 2: when `AI capacity:` in `## Constraints` holds it, show the line and ask to confirm or correct it instead | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:32` |
| 58 | Step 2: step 5 writes the answer on that line | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:32` |
| 59 | Step 2: ask the project deadline (a date, or none); show an existing `Deadline:` line for confirmation instead | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:32` |
| 60 | Step 2: step 5 writes `- Deadline: YYYY-MM-DD` or leaves it empty | `skills/roadmap/SKILL.md:26` | `test_roadmap_file.py` | kept: `skills/roadmap/SKILL.md:32` |
| 61 | Step 2: step 5 starts `AI capacity:` with the number of lanes; `gin milestone list` reads both | `skills/roadmap/SKILL.md:26` | `test_list_forecast_line_uses_roadmap_lanes_and_deadline` | kept: `skills/roadmap/SKILL.md:32` |
| 62 | Step 2: on a plain run, ask the milestone plan | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:34` |
| 63 | Step 2: do not number questions against the cap (no `2/8`); it is a ceiling, ask only what changes the roadmap | `skills/roadmap/SKILL.md:26` | none | kept: `skills/roadmap/SKILL.md:31` |
| 64 | Step 3: propose 2–3 ways to split the work (bounded context, risk, or business value) with trade-offs; lead with your recommendation | `skills/roadmap/SKILL.md:27` | none | kept: `skills/roadmap/SKILL.md:35` |
| 65 | Step 3: sequence by spec readiness and real API or data needs only, with minimal dependencies | `skills/roadmap/SKILL.md:27` | none | kept: `skills/roadmap/SKILL.md:35` |
| 66 | Step 3: foundation epics first when the project lacks CI/CD, environments, auth, flags, shell, or a contract convention | `skills/roadmap/SKILL.md:27` | none | kept: `skills/roadmap/SKILL.md:35` |
| 67 | Step 3: then propose the way of working, tailored to the team and the tech-doc set, and revise until the PM confirms | `skills/roadmap/SKILL.md:27` | none | kept: `skills/roadmap/SKILL.md:35` |
| 68 | Step 3: on a re-run keep the confirmed `## Way of working` unless the PM asks for a change | `skills/roadmap/SKILL.md:27` | none | kept: `skills/roadmap/SKILL.md:35` |
| 69 | Step 4: each epic has title, `Epic: <id>`, `Goal:`, `Scope:`, `Out of scope:`, `Features:`, `Capabilities:`, `Legacy:`, `Depends on:`, `Evidence:`, `Risks:`, `Kind:`, `Complexity:` | `skills/roadmap/SKILL.md:28` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/SKILL.md:36` |
| 70 | Step 4: with `project.layout: sdd` `Capabilities:` names the capabilities its requirements go to, as `[a-z][a-z0-9-]*` | `skills/roadmap/SKILL.md:28` | `test_roadmap_names_capabilities_per_epic` | kept: `skills/roadmap/SKILL.md:39` |
| 71 | Step 4: the names come from `docs/specs/README.md`, else the Capability Catalog of `13-CAPABILITIES.md`, else the Feature Catalog of `02-FEATURES.md`, else the brief | `skills/roadmap/SKILL.md:28` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/SKILL.md:39` |
| 72 | Step 4: a name without a folder under `artifacts.specs` is marked `(new)` | `skills/roadmap/SKILL.md:28` | `test_roadmap_names_capabilities_per_epic` | kept: `skills/roadmap/SKILL.md:39` |
| 73 | Step 4: `Capabilities:` is omitted with the legacy layout unless `13-CAPABILITIES.md` exists | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:39` |
| 74 | Step 4: `Depends on:` holds epic ids; `Evidence:` the tech-doc file and section, or the brief | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:40` |
| 75 | Step 4: `Kind:` is `capability` (default), `technical`, or `parity`; an integration epic is `technical` | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:41` |
| 76 | Step 4: `Complexity:` is `low`, `medium`, or `high` and the main driver | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:41` |
| 77 | Step 4: every run scores `Points:` and shows the derived `Estimate:` per story points | `skills/roadmap/SKILL.md:28` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/SKILL.md:42` |
| 78 | Step 4: a new id is `<prefix>-<slug>`: `gin task config get issue_prefix`, slug `[a-z0-9-]` | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:37` |
| 79 | Step 4: an id never changes once written | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:37` |
| 80 | Step 4: if `gin task show <id>` finds a bead, choose another slug | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:37` |
| 81 | Step 4: keep dependencies acyclic | `skills/roadmap/SKILL.md:28` | `test_req_011_cycle_fails_show_but_not_list` | kept: `skills/roadmap/SKILL.md:40` |
| 82 | Step 4: with a workspace or team areas, add `Tracks:` (capability epics) | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:43` |
| 83 | Step 4: present the summary and legacy coverage per manager view and, with a milestone plan, the allocation table | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:45` |
| 84 | Step 4: on a re-run present only the differences from the file and Beads | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:36` |
| 85 | Step 4: revise until the PM confirms | `skills/roadmap/SKILL.md:28` | none | kept: `skills/roadmap/SKILL.md:36` |
| 86 | Step 5: write the file from `gin specs template roadmap.md` with the confirmed `## Way of working` | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 87 | Step 5: on branch `roadmap/<topic>`, and commit | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 88 | Step 5: a plain run with a milestone plan creates its missing milestones first (milestone plan, Write) | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 89 | Step 5: without a plan, omit the milestone heading and the `Milestone:` lines, keep `Points:` and `Estimate:`, and put the epics under `## Unassigned` | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 90 | Step 5: when `team.approvals.roadmap` has a policy (roles or `host`): push, ask approval, open the pull request, and return `awaiting_roadmap_review` | `skills/roadmap/SKILL.md:29` | `test_team_and_roadmap_handle_host_approvals` | kept: `skills/roadmap/SKILL.md:46` |
| 91 | Step 5: next run: take the PR URL from the PM or `gh pr list --head roadmap/<topic>`, then `gin team check <pr-url> --gate roadmap` | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 92 | Step 5: exit 0 continues with the merged file on the base branch; exit 1 shows the reasons and stops | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 93 | Step 5: never work around a rejection | `skills/roadmap/SKILL.md:29` | none | kept: `skills/roadmap/SKILL.md:46` |
| 94 | Step 6: run `gin task show <id> --json` before syncing each epic of the file | `skills/roadmap/SKILL.md:30` | none | kept: `skills/roadmap/SKILL.md:47` |
| 95 | Step 6: only an explicit not-found means missing; any other failure stops the sync | `skills/roadmap/SKILL.md:30` | none | kept: `skills/roadmap/SKILL.md:47` |
| 96 | Step 6, missing: `gin task create --id <id> --type epic --labels roadmap,kind:<kind> -d "<description>" "<title>"` | `skills/roadmap/SKILL.md:31` | none | kept: `skills/roadmap/SKILL.md:48` |
| 97 | Step 6, existing epic labelled `roadmap`: `gin task update <id> --title "<title>" -d "<description>"` | `skills/roadmap/SKILL.md:32` | none | kept: `skills/roadmap/SKILL.md:49` |
| 98 | Step 6: when `Kind:` differs from the label, also `--remove-label kind:<old> --add-label kind:<new>` | `skills/roadmap/SKILL.md:32` | none | kept: `skills/roadmap/SKILL.md:49` |
| 99 | Step 6: not for an `in_progress` or adopted epic; the comment rule covers it | `skills/roadmap/SKILL.md:32` | none | kept: `skills/roadmap/SKILL.md:49` |
| 100 | Step 6: never `gin task create --id` an existing id: it erases its description | `skills/roadmap/SKILL.md:32` | smoke test, "Never `gin task create --id` an existing id" | kept: `skills/roadmap/SKILL.md:49` |
| 101 | Step 6: existing without the `roadmap` label or not an epic: an id collision; stop and report, never update it | `skills/roadmap/SKILL.md:33` | none | kept: `skills/roadmap/SKILL.md:50` |
| 102 | Step 6: the description comes from `gin specs template epic.md`, with `Capabilities:`, `Features:`, `Legacy:`, `Kind:`, and `Complexity:` copied from the file | `skills/roadmap/SKILL.md:34` | none | kept: `skills/roadmap/SKILL.md:51` |
| 103 | Step 6: `gin task dep add <epic> <dependency>` for each `Depends on:` id | `skills/roadmap/SKILL.md:35` | none | kept: `skills/roadmap/SKILL.md:52` |
| 104 | Step 6: `gin task dep remove <epic> <dependency>` for a dependency on a `roadmap` epic that the file no longer lists (`gin task dep list <epic> --json`) | `skills/roadmap/SKILL.md:35` | none | kept: `skills/roadmap/SKILL.md:52` |
| 105 | Step 6: an epic that is `in_progress`, closed, or `open` and adopted into a milestone (in Beads or in the confirmed roadmap, since `milestone move` runs after the sync): warn and leave its title, description, and dependencies unchanged | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 106 | Step 6: not closed and its title, description, or `Depends on:` list differs: `gin task comment <epic> "[gin roadmap] <roadmap path> now says: ..."`, one line per difference | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 107 | Step 6: no comment when the most recent `[gin roadmap]` comment (`gin task comments <epic> --json`) has the same text | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 108 | Step 6: a closed epic gets no comment | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 109 | Step 6: a failed comment is reported and the sync continues | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 110 | Step 6: the markdown task backend has no comments: say so in one sentence | `skills/roadmap/SKILL.md:36` | `test_unchanged_epic_gets_a_comment_once` | kept: `skills/roadmap/SKILL.md:53` |
| 111 | Step 6: points per the Write block of story points | `skills/roadmap/SKILL.md:37` | none | kept: `skills/roadmap/SKILL.md:54` |
| 112 | Step 6: with a milestone plan, membership per the Write block of milestone plan | `skills/roadmap/SKILL.md:38` | none | kept: `skills/roadmap/SKILL.md:55` |
| 113 | Step 6: a `roadmap` epic the file no longer lists: report it and ask; never close or delete it | `skills/roadmap/SKILL.md:39` | smoke test, `never close or delete` | kept: `skills/roadmap/SKILL.md:56` |
| 114 | Step 6: a failing `gin task` call: stop and report the synced epics; a re-run continues | `skills/roadmap/SKILL.md:40` | none | kept: `skills/roadmap/SKILL.md:57` |
| 115 | Step 7: report the roadmap path, epics created and updated, dependency changes, epics that received a `[gin roadmap]` comment, `gin task ready` epics | `skills/roadmap/SKILL.md:41` | `test_report_lists_commented_epics` | kept: `skills/roadmap/SKILL.md:58` |
| 116 | Step 7: report the capability counts of manager view | `skills/roadmap/SKILL.md:41` | none | kept: `skills/roadmap/SKILL.md:58` |
| 117 | Step 7: report the `forecast` of `gin milestone list --json`: finish, deadline, spare or overflow working days, unestimated count | `skills/roadmap/SKILL.md:41` | `test_list_forecast_line_uses_roadmap_lanes_and_deadline` | kept: `skills/roadmap/SKILL.md:58` |
| 118 | Step 7: overflow is reported, never blocks | `skills/roadmap/SKILL.md:41` | none | kept: `skills/roadmap/SKILL.md:58` |
| 119 | Step 7: report the `spec_not_ready` warnings of `gin milestone show` when the milestone has a kickoff | `skills/roadmap/SKILL.md:41` | `test_spec_not_ready_after_kickoff_unless_confirmed` | kept: `skills/roadmap/SKILL.md:58` |
| 120 | Step 7: name the next step `/discuss <epic-id>`, and `gin setup refresh` to update the links in `AGENTS.md` | `skills/roadmap/SKILL.md:41` | `test_roadmap_and_tech_doc_skills_remind_refresh` | kept: `skills/roadmap/SKILL.md:58` |

## skills/roadmap/references/capability-epics.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 121 | Read when presenting epics (step 4) | `skills/roadmap/references/capability-epics.md:3` | none | kept: `skills/roadmap/references/capability-epics.md:3` |
| 122 | An epic delivers one capability | `skills/roadmap/references/capability-epics.md:6` | none | kept: `skills/roadmap/references/capability-epics.md:6` |
| 123 | In a workspace it holds at least one track in each repository the capability changes, with QA work as tracks in the `qa` repository of the same epic | `skills/roadmap/references/capability-epics.md:6` | none | kept: `skills/roadmap/references/capability-epics.md:6` |
| 124 | With team areas and no workspace, at least one track per area | `skills/roadmap/references/capability-epics.md:6` | none | kept: `skills/roadmap/references/capability-epics.md:6` |
| 125 | A track never spans two repositories or two areas | `skills/roadmap/references/capability-epics.md:6` | none | kept: `skills/roadmap/references/capability-epics.md:6` |
| 126 | Add `Tracks:` with a workspace or team areas, one item per track, in the form of the example | `skills/roadmap/references/capability-epics.md:9` | none | kept: `skills/roadmap/references/capability-epics.md:9` |
| 127 | Each track names the repository or area and what it builds, then its `Area:` | `skills/roadmap/references/capability-epics.md:9` | none | kept: `skills/roadmap/references/capability-epics.md:9` |
| 128 | Omit the line without a workspace and without areas | `skills/roadmap/references/capability-epics.md:9` | none | kept: `skills/roadmap/references/capability-epics.md:9` |
| 129 | `/plan` starts its tracks from this line and may split a track further | `skills/roadmap/references/capability-epics.md:9` | none | kept: `skills/roadmap/references/capability-epics.md:9` |
| 130 | The confirmed spec of the epic is the API contract of the capability | `skills/roadmap/references/capability-epics.md:12` | none | kept: `skills/roadmap/references/capability-epics.md:12` |
| 131 | `requirement_confirmed` freezes the business part | `skills/roadmap/references/capability-epics.md:12` | none | kept: `skills/roadmap/references/capability-epics.md:12` |
| 132 | Contract details left as technical questions (team mode, a discuss runner without a technical role) are frozen by `plan_approved` | `skills/roadmap/references/capability-epics.md:12` | none | kept: `skills/roadmap/references/capability-epics.md:12` |
| 133 | The service and app tracks build against that spec; the app track generates its mocks from it | `skills/roadmap/references/capability-epics.md:12` | none | kept: `skills/roadmap/references/capability-epics.md:12` |
| 134 | No separate contract epic | `skills/roadmap/references/capability-epics.md:12` | none | kept: `skills/roadmap/references/capability-epics.md:12` |
| 135 | With `--milestone`, propose one epic `<capability> integration` for each capability in `Integrates:` | `skills/roadmap/references/capability-epics.md:15` | none | kept: `skills/roadmap/references/capability-epics.md:15` |
| 136 | It depends on the build epics of the capability | `skills/roadmap/references/capability-epics.md:15` | none | kept: `skills/roadmap/references/capability-epics.md:15` |
| 137 | Its scope is "turn the flag on and run the E2E suite against the real API" | `skills/roadmap/references/capability-epics.md:15` | none | kept: `skills/roadmap/references/capability-epics.md:15` |
| 138 | It belongs to the milestone of that integration point | `skills/roadmap/references/capability-epics.md:15` | none | kept: `skills/roadmap/references/capability-epics.md:15` |
| 139 | It carries `Tracks:` only when the flag flip or the E2E run belongs to a specific repository | `skills/roadmap/references/capability-epics.md:15` | none | kept: `skills/roadmap/references/capability-epics.md:15` |

## skills/roadmap/references/manager-view.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 140 | Read when presenting and writing the roadmap (steps 4, 5, and 7) | `skills/roadmap/references/manager-view.md:3` | none | kept: `skills/roadmap/references/manager-view.md:3` |
| 141 | Write `Goal:`, `Outcome:`, `Demo:`, and `Features:` for a manager: business words, no file paths, no code identifiers | `skills/roadmap/references/manager-view.md:6` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:6` |
| 142 | Paths stay in `Evidence:` and `Legacy:` | `skills/roadmap/references/manager-view.md:6` | none | kept: `skills/roadmap/references/manager-view.md:6` |
| 143 | `## Summary` has one row per `## Milestone:` block, in `end` order: period, `Outcome:`, `Demo:`, and the titles of its epics | `skills/roadmap/references/manager-view.md:9` | none | kept: `skills/roadmap/references/manager-view.md:9` |
| 144 | A last row `Unassigned` lists the epics without a milestone, with an empty outcome and demo | `skills/roadmap/references/manager-view.md:9` | none | kept: `skills/roadmap/references/manager-view.md:9` |
| 145 | A plain run without a milestone plan writes only that row | `skills/roadmap/references/manager-view.md:9` | none | kept: `skills/roadmap/references/manager-view.md:9` |
| 146 | `Outcome:` says what exists at the end of the milestone | `skills/roadmap/references/manager-view.md:12` | none | kept: `skills/roadmap/references/manager-view.md:12` |
| 147 | `Demo:` names the user flows that can be shown to the customer, each backed by an epic of this milestone or an earlier one | `skills/roadmap/references/manager-view.md:12` | none | kept: `skills/roadmap/references/manager-view.md:12` |
| 148 | Both are written only under a milestone heading in the roadmap file, never in Beads | `skills/roadmap/references/manager-view.md:12` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:12` |
| 149 | The demo belongs to a milestone, not to an epic | `skills/roadmap/references/manager-view.md:12` | none | kept: `skills/roadmap/references/manager-view.md:12` |
| 150 | `Result:` is written by `/milestone-close`; a `/roadmap` run keeps it and the lines under it unchanged | `skills/roadmap/references/manager-view.md:12` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:12` |
| 151 | `/roadmap --milestone <id>` asks for, or proposes, `Outcome:` and `Demo:` before it proposes the adoption | `skills/roadmap/references/manager-view.md:12` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/SKILL.md:18` |
| 152 | `Features:` uses the names of the Capability Map of `13-CAPABILITIES.md`, else the Feature Catalog of `02-FEATURES.md`, else the brief | `skills/roadmap/references/manager-view.md:15` | none | kept: `skills/roadmap/references/manager-view.md:15` |
| 153 | `Legacy:` names what the epic replaces, with counts and the tech-doc section, as in the example | `skills/roadmap/references/manager-view.md:15` | none | kept: `skills/roadmap/references/manager-view.md:15` |
| 154 | `Legacy:` is `none` for new behaviour | `skills/roadmap/references/manager-view.md:15` | none | kept: `skills/roadmap/references/manager-view.md:15` |
| 155 | Step 6 copies both lines to the description of the epic | `skills/roadmap/references/manager-view.md:15` | none | kept: `skills/roadmap/SKILL.md:51` |
| 156 | `## Legacy coverage` is written only when `13-CAPABILITIES.md` exists | `skills/roadmap/references/manager-view.md:18` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:18` |
| 157 | One row per capability of its Capability Catalog: screen count from `Migration Inventory`, the epics whose `Capabilities:` name it, their milestone, `Status` | `skills/roadmap/references/manager-view.md:18` | none | kept: `skills/roadmap/references/manager-view.md:18` |
| 158 | `planned`: an epic covers the capability | `skills/roadmap/references/manager-view.md:19` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:19` |
| 159 | `not migrated: <reason>`: the PM confirmed it is left out | `skills/roadmap/references/manager-view.md:20` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:20` |
| 160 | `unplanned`: no epic covers it and the PM made no decision | `skills/roadmap/references/manager-view.md:21` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:21` |
| 161 | Ask the PM about every `unplanned` capability once, in one question that lists them all | `skills/roadmap/references/manager-view.md:23` | none | kept: `skills/roadmap/references/manager-view.md:23` |
| 162 | That question does not count against `project.max_questions` | `skills/roadmap/references/manager-view.md:23` | none | kept: `skills/roadmap/references/manager-view.md:23` |
| 163 | Rows use the names of the Capability Catalog; an epic covers a row when `Capabilities:` has the catalog name or a name mapped to it | `skills/roadmap/references/manager-view.md:25` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:18` |
| 164 | With `project.layout: sdd`, each name of `docs/specs/README.md` that matches no catalog name goes into the same question, for the PM to map | `skills/roadmap/references/manager-view.md:25` | none | kept: `skills/roadmap/references/manager-view.md:23` |
| 165 | The report lists each name left unmapped | `skills/roadmap/references/manager-view.md:25` | none | kept: `skills/roadmap/references/manager-view.md:26` |
| 166 | Step 7 reports the number of capabilities, how many are `planned`, `not migrated`, and `unplanned`, and names each `unplanned` one | `skills/roadmap/references/manager-view.md:28` | none | kept: `skills/roadmap/references/manager-view.md:26` |
| 167 | Without `13-CAPABILITIES.md` it reports no counts | `skills/roadmap/references/manager-view.md:28` | none | kept: `skills/roadmap/references/manager-view.md:26` |
| 168 | With a milestone plan it names each milestone the run created and the epics it set into each one | `skills/roadmap/references/manager-view.md:28` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/manager-view.md:26` |

## skills/roadmap/references/milestone-plan.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 169 | Read on a plain `/roadmap`; with `--milestone`, read only the Estimates block | `skills/roadmap/references/milestone-plan.md:3` | none | kept: `skills/roadmap/references/milestone-plan.md:3` |
| 170 | Score points per story points | `skills/roadmap/references/milestone-plan.md:6` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 171 | `Estimate:` is the days `gin milestone show` derives from the points | `skills/roadmap/references/milestone-plan.md:6` | `test_show_and_list_report_points_and_pace` | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 172 | When `days_per_point` of `gin milestone list --json` has `measured_epics` 0 and the roadmap has no `- Days per point:` line, ask the PM once for the working days of one point (default 1) | `skills/roadmap/references/milestone-plan.md:6` | none | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 173 | That question does not count against `project.max_questions` | `skills/roadmap/references/milestone-plan.md:6` | none | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 174 | Write `- Days per point: <n> (assumed)` under `## Constraints` | `skills/roadmap/references/milestone-plan.md:6` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 175 | Mark each `Estimate:` line `(assumed)` | `skills/roadmap/references/milestone-plan.md:6` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:6` |
| 176 | In step 2 ask once for the plan: none; the open milestones of `gin milestone list --json`; or a list with a title, a start, and an end per milestone | `skills/roadmap/references/milestone-plan.md:9` | none | kept: `skills/roadmap/references/milestone-plan.md:9` |
| 177 | That question does not count against `project.max_questions` | `skills/roadmap/references/milestone-plan.md:9` | none | kept: `skills/roadmap/references/milestone-plan.md:9` |
| 178 | With none, only the Estimates block applies | `skills/roadmap/references/milestone-plan.md:9` | none | kept: `skills/roadmap/references/milestone-plan.md:9` |
| 179 | In step 4 present one table with, per milestone: period, capacity, `Outcome:`, `Demo:`, its epics with their estimates, and the sum of those estimates | `skills/roadmap/references/milestone-plan.md:12` | none | kept: `skills/roadmap/references/milestone-plan.md:12` |
| 180 | The capacity is the bound of the Load block of way of working | `skills/roadmap/references/milestone-plan.md:12` | none | kept: `skills/roadmap/references/milestone-plan.md:12`, `skills/roadmap/references/milestone-plan.md:12` |
| 181 | Candidates follow the adoption rule of `--milestone` step 3, plus the epics this run creates | `skills/roadmap/references/milestone-plan.md:14` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:14` |
| 182 | Candidates are `open` or `in_progress` `roadmap` epics with no `parent`, never a closed one | `skills/roadmap/references/milestone-plan.md:14` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:14`, `skills/roadmap/SKILL.md:19` |
| 183 | An `in_progress` epic counts its remaining working days | `skills/roadmap/references/milestone-plan.md:14` | none | kept: `skills/roadmap/SKILL.md:20` |
| 184 | Fill the milestones in `end` order by dependency layer | `skills/roadmap/references/milestone-plan.md:16` | none | kept: `skills/roadmap/references/milestone-plan.md:16` |
| 185 | Epics with no open blocker go first | `skills/roadmap/references/milestone-plan.md:17` | none | kept: `skills/roadmap/references/milestone-plan.md:17` |
| 186 | An epic never goes into a milestone that ends before the milestone of an epic it depends on | `skills/roadmap/references/milestone-plan.md:18` | none | kept: `skills/roadmap/references/milestone-plan.md:18` |
| 187 | Foundation epics go into the first milestone; those over its capacity go first into the next one | `skills/roadmap/references/milestone-plan.md:19` | none | kept: `skills/roadmap/references/milestone-plan.md:19` |
| 188 | Stop filling a milestone when the sum of its estimates reaches its capacity | `skills/roadmap/references/milestone-plan.md:20` | none | kept: `skills/roadmap/references/milestone-plan.md:20` |
| 189 | When the PM states a demo first, the epics it needs go into that milestone or an earlier one; name each one that does not fit | `skills/roadmap/references/milestone-plan.md:22` | none | kept: `skills/roadmap/references/milestone-plan.md:22` |
| 190 | An epic that fits no milestone stays under `## Unassigned` with the reason (blocked, or over capacity) | `skills/roadmap/references/milestone-plan.md:22` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:22` |
| 191 | When the last milestone with epics ends after `Deadline:`, name the overflow in working days | `skills/roadmap/references/milestone-plan.md:22` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:22` |
| 192 | In step 5, after the PM confirms and before the file is written, run the team permission check of `--milestone` step 1 | `skills/roadmap/references/milestone-plan.md:25` | none | kept: `skills/roadmap/references/milestone-plan.md:25` |
| 193 | Then `gin milestone create "<title>" --start <date> --end <date>` for each milestone whose title `gin milestone list --json` lacks; it prints the new id | `skills/roadmap/references/milestone-plan.md:25` | `test_req_001_create` | kept: `skills/roadmap/references/milestone-plan.md:25` |
| 194 | A failure stops before the file is written; report it as in `--milestone` step 5 | `skills/roadmap/references/milestone-plan.md:25` | none | kept: `skills/roadmap/references/milestone-plan.md:25`, `skills/roadmap/references/milestone-plan.md:27` |
| 195 | A created milestone holds no epic until step 6; after a rejected roadmap PR the empty milestones are reused by title next run | `skills/roadmap/references/milestone-plan.md:25` | none | kept: `skills/roadmap/references/milestone-plan.md:25` |
| 196 | Step 5 then writes each milestone block as `--milestone` step 4 describes | `skills/roadmap/references/milestone-plan.md:25` | none | kept: `skills/roadmap/references/milestone-plan.md:25` |
| 197 | In step 6, after the sync, and after the roadmap PR merges when `team.approvals.roadmap` has a policy, per milestone `gin milestone move <epic>... --to <id>` for its epics that have no milestone in Beads | `skills/roadmap/references/milestone-plan.md:27` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:27` |
| 198 | Then `gin points` under the points rule of step 6 | `skills/roadmap/references/milestone-plan.md:27` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:27` |
| 199 | Failures follow `--milestone` step 5 | `skills/roadmap/references/milestone-plan.md:27` | none | kept: `skills/roadmap/references/milestone-plan.md:27` |
| 200 | The adopted-epic rule of step 6 covers only epics that existed before this run | `skills/roadmap/references/milestone-plan.md:29` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:29` |
| 201 | An epic the sync creates gets its title, description, and `Depends on:` dependencies | `skills/roadmap/references/milestone-plan.md:29` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:29` |
| 202 | An existing `open` epic the plan allocates keeps its bead unchanged | `skills/roadmap/references/milestone-plan.md:29` | none | kept: `skills/roadmap/references/milestone-plan.md:29` |
| 203 | Beads wins for membership and points; compare `gin milestone show <id> --json` of each milestone with the file and report each difference without writing Beads | `skills/roadmap/references/milestone-plan.md:32` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/milestone-plan.md:32`, `skills/roadmap/SKILL.md:26` |
| 204 | Propose an allocation only for the candidates of the Allocation block | `skills/roadmap/references/milestone-plan.md:32` | none | kept: `skills/roadmap/references/milestone-plan.md:32` |
| 205 | `/roadmap --milestone <id>` changes one milestone later | `skills/roadmap/references/milestone-plan.md:32` | none | kept: `skills/roadmap/references/milestone-plan.md:32` |

## skills/roadmap/references/story-points.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 206 | Read on `/roadmap` (step 4 and `--milestone` step 2), on `/discuss`, and on `/orchestrate` when it creates the epic | `skills/roadmap/references/story-points.md:3` | none | kept: `skills/roadmap/references/story-points.md:3` |
| 207 | Points measure size relative to other epics, never time: 1, 2, 3, 5, 8, 13, 21 | `skills/roadmap/references/story-points.md:6` | `test_us1_points_refusals_write_nothing` | kept: `skills/roadmap/references/story-points.md:6` |
| 208 | Days come from `gin milestone show` or `list`: points times `days_per_point`, rounded up | `skills/roadmap/references/story-points.md:6` | `test_show_and_list_report_points_and_pace` | kept: `skills/roadmap/references/story-points.md:6`; cli: `test_show_and_list_report_points_and_pace` |
| 209 | The command refuses any other value | `skills/roadmap/references/story-points.md:6` | `test_us1_points_refusals_write_nothing` | kept: `skills/roadmap/references/story-points.md:6` |
| 210 | Drivers: volume, `Complexity:`, the unknowns of `Risks:`, and the outside dependencies (`Depends on:` and external services) | `skills/roadmap/references/story-points.md:9` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:9` |
| 211 | Volume in `/roadmap`: screens, endpoints, and tables of `Legacy:` | `skills/roadmap/references/story-points.md:9` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:9` |
| 212 | Volume in `/discuss`: the user stories and acceptance criteria of the confirmed spec, or the components of the design for a `technical` epic | `skills/roadmap/references/story-points.md:9` | none | kept: `skills/roadmap/references/story-points.md:9` |
| 213 | Anchors: from `gin task list --type epic --status closed --json`, one or two closed epics with `points` of similar drivers; compare (`same size as <epic> = 5`) | `skills/roadmap/references/story-points.md:10` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:10` |
| 214 | Without anchors, score from the drivers only | `skills/roadmap/references/story-points.md:10` | none | kept: `skills/roadmap/references/story-points.md:10` |
| 215 | Take the nearest scale value; above 21 propose a split into epics of 21 or less instead of a score | `skills/roadmap/references/story-points.md:11` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:11` |
| 216 | Reason: one line, business words plus the counts, as in the example | `skills/roadmap/references/story-points.md:12` | none | kept: `skills/roadmap/references/story-points.md:12` |
| 217 | Show `Points: <n> (<reason>)` with the derived `Estimate: <days>` per epic; the PM confirms or corrects each | `skills/roadmap/references/story-points.md:14` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:14` |
| 218 | A corrected score gets the reason `PM: <the PM's reason, else corrected>` | `skills/roadmap/references/story-points.md:14` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:14` |
| 219 | Scores and corrections do not count against `project.max_questions` | `skills/roadmap/references/story-points.md:14` | none | kept: `skills/roadmap/references/story-points.md:14` |
| 220 | Run `gin points <epic> <n> --reason "<reason>"` for each epic whose points are missing in Beads or changed in this run | `skills/roadmap/references/story-points.md:17` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:17` |
| 221 | On a re-run Beads wins: a differing `Points:` line is reported, not written | `skills/roadmap/references/story-points.md:17` | none | kept: `skills/roadmap/references/story-points.md:17` |
| 222 | An epic with only a day estimate is valid input; propose a score for it | `skills/roadmap/references/story-points.md:17` | none | kept: `skills/roadmap/references/story-points.md:17` |
| 223 | In every layout and in team mode, `/discuss` scores before the spec goes to review | `skills/roadmap/references/story-points.md:20` | `test_discuss_scores_every_workflow` | kept: `skills/roadmap/references/story-points.md:20` |
| 224 | It writes `Points: <n> (<reason>)` under `Kind:` of the design spec, or of `01-proposal.md` with the SDD layout | `skills/roadmap/references/story-points.md:20` | none | kept: `skills/roadmap/references/story-points.md:20` |
| 225 | When the epic has points in Beads, show the old and new points with the reason | `skills/roadmap/references/story-points.md:20` | none | kept: `skills/roadmap/references/story-points.md:20` |
| 226 | The line is reviewed with the spec, in chat or in its pull request | `skills/roadmap/references/story-points.md:20` | none | kept: `skills/roadmap/references/story-points.md:20` |
| 227 | A member without a technical role keeps it and never turns it into a `TQ-<n>` question | `skills/roadmap/references/story-points.md:20` | none | kept: `skills/roadmap/references/story-points.md:20` |
| 228 | Once `requirement-confirmed` is recorded and the workflow has an epic, run `gin points <epic> <n> --stage discuss --reason "<reason>"` with the values of the line, unless Beads already holds them | `skills/roadmap/references/story-points.md:22` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:22` |
| 229 | With spec review `pr`, the run that records the gate after the merge does it | `skills/roadmap/references/story-points.md:22` | none | kept: `skills/roadmap/references/story-points.md:22` |
| 230 | `/orchestrate` does the same right after it creates the epic for a spec without an `Epic:` line: copies the line, scores nothing, asks nothing | `skills/roadmap/references/story-points.md:22` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:22` |
| 231 | A spec without the line leaves the epic without points, and `/orchestrate` says so | `skills/roadmap/references/story-points.md:22` | none | kept: `skills/roadmap/references/story-points.md:22` |
| 232 | With the markdown task backend both skip `gin points`; the line stays in the spec | `skills/roadmap/references/story-points.md:22` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:22` |
| 233 | When `gin points` refuses because of the kickoff, or exits 2 for a missing role: show the score, its reason, and the exact command, name who can run it, and continue the stage | `skills/roadmap/references/story-points.md:24` | `test_us3_points_locked_after_kick_start`, `test_points_need_a_permitted_role` | kept: `skills/roadmap/references/story-points.md:24` |
| 234 | Who can run it: `/milestone-close` for a lock, a member holding a `team.permissions.milestone` role | `skills/roadmap/references/story-points.md:24` | `test_roadmap_manager_view_and_milestone_plan` | kept: `skills/roadmap/references/story-points.md:24` |
| 235 | Beads wins over the `Points:` line | `skills/roadmap/references/story-points.md:24` | none | kept: `skills/roadmap/references/story-points.md:24` |
| 236 | Points lock when the milestone of the epic kicks off | `skills/roadmap/references/story-points.md:27` | `test_us3_points_locked_after_kick_start` | kept: `skills/roadmap/references/story-points.md:27` |
| 237 | `gin milestone kickstart` stores the committed points and the pace for the velocity KPIs | `skills/roadmap/references/story-points.md:27` | `test_req_003_kickstart` | kept: `skills/roadmap/references/story-points.md:27` |
| 238 | After that only an `estimate` action of `/milestone-close` changes them, with `--stage close` | `skills/roadmap/references/story-points.md:27` | `test_us3_points_locked_after_kick_start` | kept: `skills/roadmap/references/story-points.md:27` |

## skills/roadmap/references/way-of-working.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 239 | Tailor each block to the team roles and the tech-doc set, present it with trade-offs | `skills/roadmap/references/way-of-working.md:3` | none | kept: `skills/roadmap/SKILL.md:35` |
| 240 | Write the confirmed text under `## Way of working` of the roadmap file | `skills/roadmap/references/way-of-working.md:3` | none | kept: `skills/roadmap/references/way-of-working.md:3` |
| 241 | Keep a confirmed section on re-runs unless the PM asks for a change | `skills/roadmap/references/way-of-working.md:3` | none | kept: `skills/roadmap/SKILL.md:35` |
| 242 | Foundation is the first milestone, 2 weeks by default, shorter when the tech-doc set shows the pieces exist | `skills/roadmap/references/way-of-working.md:6` | none | kept: `skills/roadmap/references/way-of-working.md:6` |
| 243 | Its pieces: CI/CD, environments, auth, feature flags, app shell, contract convention (OpenAPI first), onboarding | `skills/roadmap/references/way-of-working.md:6` | none | kept: `skills/roadmap/references/way-of-working.md:6` |
| 244 | In onboarding each member sets up the environment and learns the tools and the installed gin skills on one small capability | `skills/roadmap/references/way-of-working.md:6` | none | kept: `skills/roadmap/references/way-of-working.md:6` |
| 245 | Feature epics depend on the foundation epics they need | `skills/roadmap/references/way-of-working.md:6` | none | kept: `skills/roadmap/references/way-of-working.md:6` |
| 246 | The BA confirms the specs of milestone N+1 during milestone N | `skills/roadmap/references/way-of-working.md:9` | none | kept: `skills/roadmap/references/way-of-working.md:9` |
| 247 | `Spec ready by:` is the kickoff date, else the start date | `skills/roadmap/references/way-of-working.md:9` | none | kept: `skills/roadmap/references/way-of-working.md:29` |
| 248 | At kickoff `gin milestone show <id>` warns `spec_not_ready` for an open epic without a confirmed spec | `skills/roadmap/references/way-of-working.md:9` | `test_spec_not_ready_after_kickoff_unless_confirmed` | kept: `skills/roadmap/references/way-of-working.md:9` |
| 249 | Name those epics and the BA work due before kickoff, and run `/allocate --milestone <id>` to create that work as prep tasks | `skills/roadmap/references/way-of-working.md:9` | `test_roadmap_cadence_points_to_allocate` | kept: `skills/roadmap/references/way-of-working.md:9` |
| 250 | Contract first: the OpenAPI contract of a capability is agreed before BE and FE start, then both build in parallel | `skills/roadmap/references/way-of-working.md:12` | none | kept: `skills/roadmap/references/way-of-working.md:12` |
| 251 | FE runs against mocks generated from the contract, for example MSW handlers from orval | `skills/roadmap/references/way-of-working.md:12` | none | kept: `skills/roadmap/references/way-of-working.md:12` |
| 252 | For a migration the first FE target is a 1-1 copy of the legacy UI | `skills/roadmap/references/way-of-working.md:12` | none | kept: `skills/roadmap/references/way-of-working.md:12` |
| 253 | Sequence capabilities by spec readiness and real API or data needs only; keep `Depends on:` minimal | `skills/roadmap/references/way-of-working.md:12` | none | kept: `skills/roadmap/references/way-of-working.md:12` |
| 254 | One feature flag per capability, controlled by the backend; `GET /api/feature-flags` lists them | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 255 | The backend also guards the endpoints of an off feature | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 256 | A gate handler per capability passes requests to the real API when its flag is on and falls through to the mock when off | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 257 | The FE renders a `MOCK` watermark on a capability served by mocks (flags state, or an `X-Mock` header the mock handlers add) and removes it once the capability calls the real backend | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 258 | Capabilities that share data share a flag or integrate together | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 259 | CI runs a contract-diff check, and production builds carry no mocks | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:15` |
| 260 | The integration point is working day floor(0.75 * N); N counts Monday to Friday from `start` to `end` inclusive, `start` is working day 1; when the number is 0, use `start` | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:17` |
| 261 | The flags under `Flags on:` are turned on that day | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:17` |
| 262 | Each capability in `Integrates:` gets a `<capability> integration` epic in that milestone, blocked by its build epics, with the flag and E2E scope | `skills/roadmap/references/way-of-working.md:15` | none | kept: `skills/roadmap/references/way-of-working.md:17`, `skills/roadmap/references/capability-epics.md:15` |
| 263 | QA writes the E2E suite against the mocked UI during the build and reruns the same suite against the real API after the flip | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:20` |
| 264 | QA signs off the integration point per milestone | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:20` |
| 265 | The BA then accepts each integrated epic with a `[gin accept]` comment | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:20` |
| 266 | QA closes each epic inside its own milestone | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:20` |
| 267 | The days after the integration point are hardening days | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:20` |
| 268 | `Exit criteria:`: E2E green against the real API for every flag turned on, watermark gone, no open bug bead on the integrated epics | `skills/roadmap/references/way-of-working.md:18` | none | kept: `skills/roadmap/references/way-of-working.md:34` |
| 269 | Team mode: group the roles of `team.members` (`.agent-workflow/config.yaml`) by the first token before `_`: `be_*` BE, `fe_*` FE, `qa` and `qe` QA; `ba`, `sa`, `devops`, `pm` alone | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/references/way-of-working.md:24` |
| 270 | Print the grouping for the PM to correct | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/references/way-of-working.md:24` |
| 271 | Bound each milestone by the member count of the scarcest group that the adopted epics need, times the working days | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/references/way-of-working.md:24`, `skills/roadmap/references/way-of-working.md:23` |
| 272 | An epic needs the groups its `Scope:` names; QA is needed by every epic whose `Scope:` names tests or cases | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/references/way-of-working.md:24` |
| 273 | Without team mode, the bound is the lane count (`AI capacity:` or `--lanes`) times the working days | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/references/way-of-working.md:25`, `skills/roadmap/references/way-of-working.md:23` |
| 274 | Never ask the team composition | `skills/roadmap/references/way-of-working.md:21` | none | kept: `skills/roadmap/SKILL.md:33` |
| 275 | The Milestone block has the lines `Spec ready by:`, `Integration point:`, `- Integrates:`, `- Flags on:`, `- E2E scope:`, `- Exit criteria:` with the values shown | `skills/roadmap/references/way-of-working.md:24` | none | kept: `skills/roadmap/references/way-of-working.md:30` |

## skills/allocate/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 276 | Description: propose, assign, and create pre-discuss prep tasks (capture, mockup, spike, question) under roadmap epics, for one epic or a milestone | `skills/allocate/SKILL.md:3` | none | kept: `skills/allocate/SKILL.md:3` |
| 277 | `disable-model-invocation: true` | `skills/allocate/SKILL.md:4` | `test_skill_visibility.py` | kept: `skills/allocate/SKILL.md:4` |
| 278 | Runs only on `/allocate` | `skills/allocate/SKILL.md:9` | `test_skill_visibility.py` | kept: `skills/allocate/SKILL.md:9` |
| 279 | Outside the lifecycle: records no gate | `skills/allocate/SKILL.md:9` | none | kept: `skills/allocate/SKILL.md:9` |
| 280 | Never create or change a bead before the lead confirms the table | `skills/allocate/SKILL.md:9` | none | kept: `skills/allocate/SKILL.md:9` |
| 281 | Without gin setup (`effective-config.yaml` missing in the main checkout): tell the user to run `/setup` once and do nothing else | `skills/allocate/SKILL.md:12` | none | decision: Repeated passages (the setup guard in four skills); now `skills/allocate/SKILL.md:12` |
| 282 | `gin state --format json` gives `project.layout` and `project.team` | `skills/allocate/SKILL.md:13` | none | kept: `skills/allocate/SKILL.md:13` |
| 283 | Step 1, `--milestone <id>`: `gin milestone show <id> --json` gives each epic with `status`, `spec_confirmed`, and `depends_on` | `skills/allocate/SKILL.md:16` | `test_allocate_creates_prep_tasks_without_inherited_labels` | kept: `skills/allocate/SKILL.md:16` |
| 284 | Step 1: skip and name a closed epic and one with `spec_confirmed` set | `skills/allocate/SKILL.md:16` | none | kept: `skills/allocate/SKILL.md:16` |
| 285 | Step 1: `spec_confirmed: null` counts as not confirmed; say so | `skills/allocate/SKILL.md:16` | none | kept: `skills/allocate/SKILL.md:16` |
| 286 | Step 1, `<epic>`: `gin task show <epic> --json` and `gin state --workflow-id <epic> --format json` | `skills/allocate/SKILL.md:16` | none | kept: `skills/allocate/SKILL.md:16` |
| 287 | Step 1: stop when the epic is closed or its requirement is confirmed, because prep work comes before discuss | `skills/allocate/SKILL.md:16` | none | kept: `skills/allocate/SKILL.md:16` |
| 288 | Step 2: read `team.members` (email, roles), `team.areas` (name, lead role), and `team.beads_sync` from `.agent-workflow/config.yaml` of the main checkout | `skills/allocate/SKILL.md:17` | `test_allocate_creates_prep_tasks_without_inherited_labels` | kept: `skills/allocate/SKILL.md:17` |
| 289 | Step 2: stop when `team.beads_sync` is not set: prep tasks would exist only in the database of this runner | `skills/allocate/SKILL.md:17` | none | kept: `skills/allocate/SKILL.md:17` |
| 290 | Step 2: run `gin team sync` before and after writing | `skills/allocate/SKILL.md:17` | none | kept: `skills/allocate/SKILL.md:17` |
| 291 | Step 3: inputs per epic: its `kind:` label; `Capabilities:`, `Scope:`, `Evidence:`, `Risks:`, `Complexity:`, and `Tracks:` of its roadmap entry, else of its description; skip a missing line | `skills/allocate/SKILL.md:18` | none | kept: `skills/allocate/SKILL.md:18` |
| 292 | Step 3: its prep tasks from `gin task list --parent <epic> --label prep --all --json` | `skills/allocate/SKILL.md:18` | none | kept: `skills/allocate/SKILL.md:18` |
| 293 | Step 3: with `project.layout: sdd`, the confirmed asset folders of its capabilities | `skills/allocate/SKILL.md:18` | none | kept: `skills/allocate/SKILL.md:18` |
| 294 | Step 4: propose tasks from the prep catalog: type, default role, when proposed, what finishes each | `skills/allocate/SKILL.md:19` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/SKILL.md:19`, `skills/allocate/references/prep-catalog.md:5` |
| 295 | Step 4: name capture and mockup work by its output, a confirmed asset folder | `skills/allocate/SKILL.md:19` | none | kept: `skills/allocate/SKILL.md:19` |
| 296 | Step 5: team mode: a member who holds the role of the type; among several, the one with the fewest tasks from `gin task list --label prep --status open,in_progress --assignee <email> --json` | `skills/allocate/SKILL.md:20` | none | kept: `skills/allocate/SKILL.md:20` |
| 297 | Step 5: when nobody holds the role, ask the lead to name a member or drop the task | `skills/allocate/SKILL.md:20` | none | kept: `skills/allocate/SKILL.md:20` |
| 298 | Step 5: in solo mode set no assignee | `skills/allocate/SKILL.md:20` | none | kept: `skills/allocate/SKILL.md:20` |
| 299 | Step 6: with `--milestone`, priority by dependency layer: layer 0 (no open blocker in the run) 1, layer 1 2, deeper 3 | `skills/allocate/SKILL.md:21` | none | kept: `skills/allocate/SKILL.md:21` |
| 300 | Step 6: for one epic, use the priority of the epic | `skills/allocate/SKILL.md:21` | none | kept: `skills/allocate/SKILL.md:21` |
| 301 | Step 7: a `capture` or `mockup` task is identified by epic, type, and capability; one open task per identity | `skills/allocate/SKILL.md:22` | none | kept: `skills/allocate/SKILL.md:22` |
| 302 | Step 7: its title is `Capture: <capability>` or `Mockup: <capability>` | `skills/allocate/SKILL.md:22` | none | kept: `skills/allocate/SKILL.md:22` |
| 303 | Step 7: the lead matches `spike`, `question`, and `other`: show the existing prep tasks next to each proposal; create a new one only when the lead says it differs | `skills/allocate/SKILL.md:22` | none | kept: `skills/allocate/SKILL.md:22` |
| 304 | Step 8: one table: epic, type, title, assignee, priority, done when, existing match; revise until the lead confirms | `skills/allocate/SKILL.md:23` | none | kept: `skills/allocate/SKILL.md:23` |
| 305 | Step 9: `gin task create --parent <epic> --no-inherit-labels --labels prep,prep:<type> [--assignee <email>] -p <priority> --acceptance "<done when>" -d "<work, inputs, output>" "<title>"` | `skills/allocate/SKILL.md:24` | `test_allocate_creates_prep_tasks_without_inherited_labels` | kept: `skills/allocate/SKILL.md:24` |
| 306 | Step 10: on a re-run propose only differences: new tasks, `gin task update <id> --assignee <email>`, `gin task update <id> -p <priority>` | `skills/allocate/SKILL.md:25` | none | kept: `skills/allocate/SKILL.md:25` |
| 307 | Step 10: never delete a task | `skills/allocate/SKILL.md:25` | none | kept: `skills/allocate/SKILL.md:25` |
| 308 | Step 10: close one with reason `not needed` only when the lead confirms | `skills/allocate/SKILL.md:25` | none | kept: `skills/allocate/SKILL.md:25` |
| 309 | Step 11: report the prep tasks of each member in priority order | `skills/allocate/SKILL.md:26` | none | kept: `skills/allocate/SKILL.md:26` |
| 310 | Step 11: members find them with `gin team ready` in team mode, else `gin task list --label prep --status open,in_progress` | `skills/allocate/SKILL.md:26` | none | kept: `skills/allocate/SKILL.md:26` |
| 311 | Step 11: to finish `spike` and `question`, first `gin task comment <epic> "[gin answer] <prep-id>: <text>"` (Beads) | `skills/allocate/SKILL.md:26` | `test_allocate_creates_prep_tasks_without_inherited_labels` | kept: `skills/allocate/SKILL.md:26` |
| 312 | Step 11: then `gin task close <id> --reason "<output>"`; then `gin team sync` in team mode | `skills/allocate/SKILL.md:26` | none | kept: `skills/allocate/SKILL.md:26` |

## skills/allocate/references/prep-catalog.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 313 | A prep task is pre-discuss work under a roadmap epic with the labels `prep` and `prep:<type>` | `skills/allocate/references/prep-catalog.md:3` | none | kept: `skills/allocate/references/prep-catalog.md:3` |
| 314 | It has neither `track:` nor `req:`; a bead with either is a track | `skills/allocate/references/prep-catalog.md:3` | none | kept: `skills/allocate/references/prep-catalog.md:3` |
| 315 | `capture`: role `ba`; SDD layout only | `skills/allocate/references/prep-catalog.md:7` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/references/prep-catalog.md:7` |
| 316 | `capture`: proposed for a `parity` epic, or a `capability` epic whose `Scope:` or `Evidence:` names existing behaviour, when the capability has no confirmed legacy capture | `skills/allocate/references/prep-catalog.md:7` | none | kept: `skills/allocate/references/prep-catalog.md:7` |
| 317 | `capture`: done when a confirmed legacy capture exists; the close reason names its folder | `skills/allocate/references/prep-catalog.md:7` | none | kept: `skills/allocate/references/prep-catalog.md:7` |
| 318 | `mockup`: role `ba`; SDD layout only; a `capability` epic whose scope includes new screens, when the capability has no confirmed mockup | `skills/allocate/references/prep-catalog.md:8` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/references/prep-catalog.md:8` |
| 319 | `mockup`: done when a confirmed mockup exists; the close reason names its folder | `skills/allocate/references/prep-catalog.md:8` | none | kept: `skills/allocate/references/prep-catalog.md:8` |
| 320 | `spike`: a member holding `team.areas.<area>.lead` of the area named in `Tracks:`, else a member whose role ends in `_lead` | `skills/allocate/references/prep-catalog.md:9` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/references/prep-catalog.md:9` |
| 321 | `spike`: proposed for a `technical` epic, `Complexity: high`, or a technical risk in `Risks:` | `skills/allocate/references/prep-catalog.md:9` | none | kept: `skills/allocate/references/prep-catalog.md:9` |
| 322 | `spike`: done when, with Beads, the epic has the comment `[gin answer] <prep-id>: <finding>`; with the markdown backend, the close reason holds the finding | `skills/allocate/references/prep-catalog.md:9` | none | kept: `skills/allocate/references/prep-catalog.md:9`, `skills/allocate/references/prep-catalog.md:13` |
| 323 | `question`: role `pm`, or `ba` for a business-rule question; each open business question in `Risks:` or the description | `skills/allocate/references/prep-catalog.md:10` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/references/prep-catalog.md:10` |
| 324 | `question`: done when, with Beads, the epic has the comment `[gin answer] <prep-id>: <answer>`; with the markdown backend, the close reason holds the answer | `skills/allocate/references/prep-catalog.md:10` | none | kept: `skills/allocate/references/prep-catalog.md:10`, `skills/allocate/references/prep-catalog.md:13` |
| 325 | `other`: the lead adds it, chooses the role, and writes when it is done | `skills/allocate/references/prep-catalog.md:11` | `test_prep_catalog_lists_the_five_types` | kept: `skills/allocate/references/prep-catalog.md:11` |
| 326 | A confirmed asset folder is `<specs>/<cap>/assets/<YYYY-MM-DD>/` whose `description.md` has a `Confirmed: <date>` line | `skills/allocate/references/prep-catalog.md:15` | none | kept: `skills/allocate/references/prep-catalog.md:17` |
| 327 | It is a legacy capture with `Kind: legacy` in that file, and a mockup when the folder holds `mockup/index.html` | `skills/allocate/references/prep-catalog.md:15` | none | kept: `skills/allocate/references/prep-catalog.md:17` |

## skills/milestone-close/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 328 | Description: close a milestone in one guided run: summarise it, move open epics to the next milestone with reasons, record the result, apply actions | `skills/milestone-close/SKILL.md:3` | none | kept: `skills/milestone-close/SKILL.md:3` |
| 329 | `disable-model-invocation: true` | `skills/milestone-close/SKILL.md:4` | `test_skill_visibility.py` | kept: `skills/milestone-close/SKILL.md:4` |
| 330 | Runs only on `/milestone-close` | `skills/milestone-close/SKILL.md:9` | `test_skill_visibility.py` | kept: `skills/milestone-close/SKILL.md:9` |
| 331 | Outside the lifecycle: records no gate | `skills/milestone-close/SKILL.md:9` | none | kept: `skills/milestone-close/SKILL.md:9` |
| 332 | One question per message | `skills/milestone-close/SKILL.md:9` | none | kept: `skills/milestone-close/SKILL.md:9` |
| 333 | Write nothing until the person running the close confirms the table | `skills/milestone-close/SKILL.md:9` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:9` |
| 334 | Without gin setup (`effective-config.yaml` missing in the main checkout): tell the user to run `/setup` once and do nothing else | `skills/milestone-close/SKILL.md:12` | none | decision: Repeated passages (the setup guard in four skills); now `skills/milestone-close/SKILL.md:12` |
| 335 | Milestones need the Beads task backend; with another backend say so in one sentence and stop | `skills/milestone-close/SKILL.md:13` | `test_req_014_markdown_tracking_exits_1` | kept: `skills/milestone-close/SKILL.md:12` |
| 336 | Team mode: when `project.team.permissions.milestone` lists roles and none is in `project.team.me.roles`, or `project.team.me` is null, stop and name the roles (`team.permissions.milestone`) | `skills/milestone-close/SKILL.md:14` | `test_req_012_milestone_writes_need_a_permitted_role` | kept: `skills/milestone-close/SKILL.md:13` |
| 337 | With `team.beads_sync` set in `.agent-workflow/config.yaml` of the main checkout, run `gin team sync` first | `skills/milestone-close/SKILL.md:14` | none | kept: `skills/milestone-close/SKILL.md:13` |
| 338 | With an id, use it; otherwise the only milestone whose `status` is `active` in `gin milestone list --json` | `skills/milestone-close/SKILL.md:17` | none | kept: `skills/milestone-close/SKILL.md:16` |
| 339 | With none or several, list the open milestones (id, title, period, status) and ask which one | `skills/milestone-close/SKILL.md:17` | none | kept: `skills/milestone-close/SKILL.md:16` |
| 340 | Run `gin milestone show <id> --json`; on a non-zero exit report its message and stop | `skills/milestone-close/SKILL.md:17` | none | kept: `skills/milestone-close/SKILL.md:16` |
| 341 | When its `status` is `closed`, write nothing and say so | `skills/milestone-close/SKILL.md:17` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:16` |
| 342 | Before its `end`, say the close is early and ask whether to continue | `skills/milestone-close/SKILL.md:17` | none | kept: `skills/milestone-close/SKILL.md:16` |
| 343 | The summary is shown without writing | `skills/milestone-close/SKILL.md:20` | none | kept: `skills/milestone-close/SKILL.md:19` |
| 344 | Summary: the closed epics of the milestone | `skills/milestone-close/SKILL.md:21` | none | kept: `skills/milestone-close/SKILL.md:20` |
| 345 | Summary: open epics with `remaining_days`, and per epic the `count` of its `open_bugs` warning (0 without one) | `skills/milestone-close/SKILL.md:22` | none | kept: `skills/milestone-close/SKILL.md:21` |
| 346 | Summary: per epic its `points` when set and `estimate_days` | `skills/milestone-close/SKILL.md:23` | none | kept: `skills/milestone-close/SKILL.md:22` |
| 347 | Summary: the actual working days, Monday to Friday, from `started_at` to `closed_at` of `gin task show <epic> --json`, to today when open; `not started` without `started_at` | `skills/milestone-close/SKILL.md:23` | `test_actual_days_counts_working_days_both_ends` | kept: `skills/milestone-close/SKILL.md:22`; cli: `test_actual_days_counts_working_days_both_ends` |
| 348 | Summary: `Outcome:` and `Demo:` from the roadmap file (`.planning/roadmap.md`, or `docs/roadmap.md` with `project.layout: sdd`) | `skills/milestone-close/SKILL.md:24` | none | kept: `skills/milestone-close/SKILL.md:23` |
| 349 | Summary: propose `reached`, `partial`, or `missed` for each with a one-line note, or `not planned` when the file or the line is missing | `skills/milestone-close/SKILL.md:24` | none | kept: `skills/milestone-close/SKILL.md:23` |
| 350 | Summary: the newest `[gin retro]` comment per member from `gin task comments <id> --json` | `skills/milestone-close/SKILL.md:25` | none | kept: `skills/milestone-close/SKILL.md:24` |
| 351 | Summary: with none, say `no retros`; retros are optional | `skills/milestone-close/SKILL.md:25` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:24` |
| 352 | Summary: the number of `[gin quick]` comments on the milestone and its epics | `skills/milestone-close/SKILL.md:26` | `test_quick_in_team_mode_pushes_opens_a_pr_and_records_a_comment` | kept: `skills/milestone-close/SKILL.md:25` |
| 353 | Metrics are team level only, never per member | `skills/milestone-close/SKILL.md:29` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:28` |
| 354 | `completion`: closed epics over all epics at the start of this run, as `<closed>/<total>` | `skills/milestone-close/SKILL.md:30` | none | kept: `skills/milestone-close/SKILL.md:29`, `skills/milestone-close/SKILL.md:16` |
| 355 | `estimate_accuracy`: the sum of `estimate_days` over the sum of actual working days, over the closed epics without points that have both | `skills/milestone-close/SKILL.md:31` | `TotalsTests.test_estimate_accuracy_leaves_out_epics_with_points` | cli: `TotalsTests.test_estimate_accuracy_leaves_out_epics_with_points` |
| 356 | `estimate_accuracy`: two decimals; `n/a` without such an epic | `skills/milestone-close/SKILL.md:31` | `TotalsTests.test_estimate_accuracy_is_null_without_a_measured_epic` | kept: `skills/milestone-close/SKILL.md:28`; cli: `TotalsTests.test_estimate_accuracy_is_null_without_a_measured_epic` |
| 357 | `estimate_accuracy`: 1.00 is on estimate, below 1 took longer | `skills/milestone-close/SKILL.md:31` | none | kept: `skills/milestone-close/SKILL.md:30` |
| 358 | `capacity_used`: the sum of `estimate_days` of the closed epics over `lanes` times the working days | `skills/milestone-close/SKILL.md:32` | `TotalsTests.test_capacity_used_counts_closed_epics_only` | cli: `TotalsTests.test_capacity_used_counts_closed_epics_only` |
| 359 | `capacity_used`: Monday to Friday, from `start` to `end`, both ends included | `skills/milestone-close/SKILL.md:32` | `TotalsTests.test_capacity_counts_monday_to_friday_with_both_ends` | cli: `TotalsTests.test_capacity_counts_monday_to_friday_with_both_ends` |
| 360 | `capacity_used`: no `away` days subtracted | `skills/milestone-close/SKILL.md:32` | `TotalsTests.test_capacity_ignores_away_days` | cli: `TotalsTests.test_capacity_ignores_away_days` |
| 361 | `capacity_used`: two decimals; `n/a` without `lanes` or estimates | `skills/milestone-close/SKILL.md:32` | `TotalsTests.test_capacity_used_is_null_without_estimates_or_working_days` | kept: `skills/milestone-close/SKILL.md:28`; cli: `TotalsTests.test_capacity_used_is_null_without_estimates_or_working_days` |
| 362 | `velocity`, `say_do`, `days_per_point`, `accuracy` come from the `velocity` block of `gin milestone show`; `velocity` as `<completed_points>/<committed_points>` | `skills/milestone-close/SKILL.md:33` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:32` |
| 363 | Each is `n/a` when null | `skills/milestone-close/SKILL.md:33` | none | kept: `skills/milestone-close/SKILL.md:28` |
| 364 | Compare with the most recently closed milestone: in `gin milestone list --all --json`, the closed one with the latest `end` before the `start` of this one | `skills/milestone-close/SKILL.md:35` | none | kept: `skills/milestone-close/SKILL.md:34` |
| 365 | Read the `Metrics:` line of its newest `[gin close]` comment and show the change of each metric | `skills/milestone-close/SKILL.md:35` | none | kept: `skills/milestone-close/SKILL.md:34` |
| 366 | Without such a milestone, comment, or line, say `no earlier metrics` | `skills/milestone-close/SKILL.md:35` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:34` |
| 367 | Compare only the metrics both lines hold; a line written before gin 3.4.0 also holds `cost_per_epic` and `rework` | `skills/milestone-close/SKILL.md:35` | none | kept: `skills/milestone-close/SKILL.md:34` |
| 368 | The next milestone is the open one with the earliest `start` after the `start` of this one, in `gin milestone list --json` | `skills/milestone-close/SKILL.md:38` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:37` |
| 369 | With none, propose a new one from the first working day after this `end`, with the same number of working days, and ask the PM for its title | `skills/milestone-close/SKILL.md:38` | none | kept: `skills/milestone-close/SKILL.md:37` |
| 370 | It is created in Write, after confirmation | `skills/milestone-close/SKILL.md:38` | none | kept: `skills/milestone-close/SKILL.md:37` |
| 371 | Every open epic moves to the next milestone | `skills/milestone-close/SKILL.md:41` | none | kept: `skills/milestone-close/SKILL.md:40` |
| 372 | Reason: quote the retro line (`Slowed us:` or `Went well:`) that names the epic id or title, marked `retro` | `skills/milestone-close/SKILL.md:42` | none | kept: `skills/milestone-close/SKILL.md:41` |
| 373 | Without one, ask the person running the close, one epic per message, marked `asked` | `skills/milestone-close/SKILL.md:42` | none | kept: `skills/milestone-close/SKILL.md:41` |
| 374 | Decision: propose one: keep as is; re-estimate (new points for an epic with points, else new remaining days); split, done later with `/roadmap` or `/discuss <epic>`; or remove a named blocker | `skills/milestone-close/SKILL.md:43` | none | kept: `skills/milestone-close/SKILL.md:42` |
| 375 | When the moved epics take the next milestone over its capacity (the bound of the Load block), still move them; report the overflow in working days and propose what to do | `skills/milestone-close/SKILL.md:45` | none | kept: `skills/milestone-close/SKILL.md:44` |
| 376 | Propose actions from the summary, the retros, and the spillover, each with a kind | `skills/milestone-close/SKILL.md:48` | none | kept: `skills/milestone-close/SKILL.md:47` |
| 377 | `way_of_working`: the exact new text of a line in `## Way of working` of the roadmap file | `skills/milestone-close/SKILL.md:49` | none | kept: `skills/milestone-close/SKILL.md:48` |
| 378 | `estimate`: an epic and its new points, or its new days when it has no points | `skills/milestone-close/SKILL.md:50` | none | kept: `skills/milestone-close/SKILL.md:49` |
| 379 | `lesson`: a topic and a summary for a knowledge record | `skills/milestone-close/SKILL.md:51` | none | kept: `skills/milestone-close/SKILL.md:50` |
| 380 | `remember`: a short fact every session needs; keep it only when the PM chooses it | `skills/milestone-close/SKILL.md:52` | none | kept: `skills/milestone-close/SKILL.md:51` |
| 381 | One table: delivered epics; each spillover epic with target milestone, reason (retro or asked), and decision; `Outcome:` and `Demo:` results; the metrics and their change; the actions | `skills/milestone-close/SKILL.md:55` | none | kept: `skills/milestone-close/SKILL.md:54` |
| 382 | Flag a `committed_points` of 0 or null: fix it with `gin milestone kickstart <id> --recommit` | `skills/milestone-close/SKILL.md:55` | `test_closed_milestone_keeps_its_spillover_and_recommits` | kept: `skills/milestone-close/SKILL.md:54` |
| 383 | Revise the table until the person running the close confirms | `skills/milestone-close/SKILL.md:55` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:54` |
| 384 | Write in the given order, after confirmation | `skills/milestone-close/SKILL.md:58` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:57` |
| 385 | A failing step stops the run; report what was written | `skills/milestone-close/SKILL.md:58` | none | kept: `skills/milestone-close/SKILL.md:57` |
| 386 | A re-run continues: moved epics are no longer in the milestone | `skills/milestone-close/SKILL.md:58` | none | kept: `skills/milestone-close/SKILL.md:57` |
| 387 | A closed milestone is refused, so after a stop past step 5 finish the rest by hand from the report | `skills/milestone-close/SKILL.md:58` | none | kept: `skills/milestone-close/SKILL.md:57` |
| 388 | A resumed run lists only the epics it moved itself in `Spillover:`; its report says that moves of the earlier run are not in the comment | `skills/milestone-close/SKILL.md:58` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:57` |
| 389 | Write 1: when proposed, `gin milestone create "<title>" --start <date> --end <date>`; it prints the new id | `skills/milestone-close/SKILL.md:59` | `test_req_001_create` | kept: `skills/milestone-close/SKILL.md:58` |
| 390 | Write 2: `gin milestone move <epic>... --to <next-id>` for the spillover epics | `skills/milestone-close/SKILL.md:60` | `test_req_005_move` | kept: `skills/milestone-close/SKILL.md:59` |
| 391 | Write 3: `gin points <epic> <n> --stage close --reason "<text>"` for each `estimate` action on an epic with points, else `gin milestone estimate <epic> <days>` | `skills/milestone-close/SKILL.md:61` | `test_us2_estimate_refused_once_points_exist` | kept: `skills/milestone-close/SKILL.md:60` |
| 392 | Write 4: `gin task comment <milestone-id> "<text>"` with the given text | `skills/milestone-close/SKILL.md:62` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:61` |
| 393 | The `[gin close]` text: labels, order, and wording of its eight lines | `skills/milestone-close/SKILL.md:64` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:63` |
| 394 | `Delivered:` is `none` when no epic closed | `skills/milestone-close/SKILL.md:73` | none | kept: `skills/milestone-close/SKILL.md:72` |
| 395 | One `Spillover:` line per moved epic, `none` when there are none | `skills/milestone-close/SKILL.md:73` | none | kept: `skills/milestone-close/SKILL.md:72` |
| 396 | One `Action:` line per confirmed action, `none` when there are none; a `remember` fact the PM did not choose gets none | `skills/milestone-close/SKILL.md:73` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:72` |
| 397 | Replace line breaks inside a value with `; ` | `skills/milestone-close/SKILL.md:73` | none | kept: `skills/milestone-close/SKILL.md:72` |
| 398 | Never translate the labels: gin-console and later runs parse them | `skills/milestone-close/SKILL.md:73` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:72` |
| 399 | Write 5: `gin milestone close <milestone-id> --reason "Delivered <n> of <m> epics; <k> moved to <next-id>"` | `skills/milestone-close/SKILL.md:74` | `test_req_010_close` | kept: `skills/milestone-close/SKILL.md:73` |
| 400 | Write 6: on branch `milestone-close/<milestone-id>` of the repository of the main checkout, and commit | `skills/milestone-close/SKILL.md:75` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:74` |
| 401 | Write 6: in the roadmap file write the `Result:` block and apply each `way_of_working` action to `## Way of working` | `skills/milestone-close/SKILL.md:75` | none | kept: `skills/milestone-close/SKILL.md:74` |
| 402 | Write 6: write or update each `lesson` as `.planning/knowledge/<topic>.md` by the Reconcile steps of the `learn` skill | `skills/milestone-close/SKILL.md:75` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:74` |
| 403 | Write 6: when `team.approvals.roadmap` in `.agent-workflow/config.yaml` lists roles, push and open the pull request as `/roadmap` step 5 does | `skills/milestone-close/SKILL.md:75` | none | kept: `skills/milestone-close/SKILL.md:74` |
| 404 | Write 6: without a roadmap file, skip `Result:` and the way-of-working actions and say so; still write the lessons | `skills/milestone-close/SKILL.md:75` | none | kept: `skills/milestone-close/SKILL.md:74` |
| 405 | The `Result:` block is in business words and without file paths | `skills/milestone-close/SKILL.md:75` | none | kept: `skills/milestone-close/SKILL.md:74` |
| 406 | The `Result:` block: labels, order, and wording of its lines | `skills/milestone-close/SKILL.md:77` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:76` |
| 407 | The `<percent>` of `Metrics:` is the share of closed epics | `skills/milestone-close/SKILL.md:80` | `TotalsTests.test_completion_percent` | kept: `skills/milestone-close/SKILL.md:29`; cli: `TotalsTests.test_completion_percent` |
| 408 | Leave out the points part and the days-per-point part when their values are `n/a` | `skills/milestone-close/SKILL.md:80` | none | kept: `skills/milestone-close/SKILL.md:79` |
| 409 | Write 7: `gin task remember "<fact>"` for each `remember` action the PM chose | `skills/milestone-close/SKILL.md:84` | `test_milestone_close_moves_spillover_and_records_the_result` | kept: `skills/milestone-close/SKILL.md:83` |
| 410 | Write 8: with `team.beads_sync` set, `gin team sync` | `skills/milestone-close/SKILL.md:85` | none | kept: `skills/milestone-close/SKILL.md:84` |
| 411 | Report: the closed milestone, the metrics with their change, the next milestone and its load, each moved epic with its decision, the actions applied, the branch and commit (and pull request), and anything skipped | `skills/milestone-close/SKILL.md:88` | none | kept: `skills/milestone-close/SKILL.md:87` |
| 412 | Next steps: `/progress --milestone <next-id>`, and `/roadmap` or `/discuss <epic>` for each epic to split | `skills/milestone-close/SKILL.md:88` | none | kept: `skills/milestone-close/SKILL.md:87` |

## skills/retro/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 413 | Description: record the retro of one member on an open milestone (went well, slowed the work, change next) as a comment for the milestone close | `skills/retro/SKILL.md:3` | none | kept: `skills/retro/SKILL.md:3` |
| 414 | `disable-model-invocation: true` | `skills/retro/SKILL.md:4` | `test_skill_visibility.py` | kept: `skills/retro/SKILL.md:4` |
| 415 | Runs only on `/retro` | `skills/retro/SKILL.md:9` | `test_skill_visibility.py` | kept: `skills/retro/SKILL.md:9` |
| 416 | Outside the lifecycle: records no gate | `skills/retro/SKILL.md:9` | none | kept: `skills/retro/SKILL.md:9` |
| 417 | One question per message | `skills/retro/SKILL.md:9` | none | kept: `skills/retro/SKILL.md:9` |
| 418 | Write nothing until the member confirms the comment | `skills/retro/SKILL.md:9` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:9` |
| 419 | Without gin setup (`effective-config.yaml` missing in the main checkout): tell the user to run `/setup` once and do nothing else | `skills/retro/SKILL.md:12` | none | decision: Repeated passages (the setup guard in four skills); now `skills/retro/SKILL.md:12` |
| 420 | Milestones and comments need the Beads task backend; with another backend say so in one sentence and stop | `skills/retro/SKILL.md:13` | `test_req_014_markdown_tracking_exits_1` | kept: `skills/retro/SKILL.md:12` |
| 421 | Step 1: with `project.team.enabled` the member is the email of `project.team.me` | `skills/retro/SKILL.md:16` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:15` |
| 422 | Step 1: when it is null, stop and name the git email (`git config user.email`) that is not a member | `skills/retro/SKILL.md:16` | none | kept: `skills/retro/SKILL.md:15` |
| 423 | Step 1: without team mode the member is `git config user.name` | `skills/retro/SKILL.md:16` | none | kept: `skills/retro/SKILL.md:15` |
| 424 | Step 1: in team mode with `team.beads_sync` set in `.agent-workflow/config.yaml` of the main checkout, run `gin team sync` first | `skills/retro/SKILL.md:16` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:15` |
| 425 | Step 2: `--milestone <id>`, otherwise the only milestone whose `status` is `active` in `gin milestone list --json` | `skills/retro/SKILL.md:17` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:16` |
| 426 | Step 2: with none or several, list the open milestones (id, title, period, status) and ask which one | `skills/retro/SKILL.md:17` | none | kept: `skills/retro/SKILL.md:16` |
| 427 | Step 2: run `gin milestone show <id> --json`; on a non-zero exit report its message and stop | `skills/retro/SKILL.md:17` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:16` |
| 428 | Step 2: when its `status` is `closed`, write nothing and say its close already read the retros | `skills/retro/SKILL.md:17` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:16` |
| 429 | Step 3: list each epic with `title`, `status`, `estimate_days`, and the `count` of its `open_bugs` warning (0 without one) | `skills/retro/SKILL.md:18` | none | kept: `skills/retro/SKILL.md:17` |
| 430 | Step 3: add the working days, Monday to Friday, from `started_at` to `closed_at` of `gin task show <epic> --json`, to today when open; `not started` without `started_at` | `skills/retro/SKILL.md:18` | `test_actual_days_counts_working_days_both_ends` | kept: `skills/retro/SKILL.md:17`; cli: `test_actual_days_counts_working_days_both_ends` |
| 431 | Step 3: in team mode keep only the epics with a track whose `assignee` is the member (`gin task list --parent <epic> --all --json`), and say how many other epics the milestone has | `skills/retro/SKILL.md:18` | none | kept: `skills/retro/SKILL.md:17` |
| 432 | Step 3: the list never goes into the comment | `skills/retro/SKILL.md:18` | none | kept: `skills/retro/SKILL.md:17` |
| 433 | Step 4: questions in this order: what went well; what slowed the work; what to change in the next milestone | `skills/retro/SKILL.md:19` | none | kept: `skills/retro/SKILL.md:18` |
| 434 | Step 4: ask nothing else and suggest no answer | `skills/retro/SKILL.md:19` | none | kept: `skills/retro/SKILL.md:18` |
| 435 | Step 4: the member may skip a question; write `-` for it | `skills/retro/SKILL.md:19` | none | kept: `skills/retro/SKILL.md:18` |
| 436 | Step 5: show the exact text and ask the member to confirm or edit it | `skills/retro/SKILL.md:20` | none | kept: `skills/retro/SKILL.md:19` |
| 437 | Step 5: the `[gin retro]` text: labels and order | `skills/retro/SKILL.md:22` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:21` |
| 438 | Step 5: replace line breaks inside an answer with `; ` | `skills/retro/SKILL.md:27` | none | kept: `skills/retro/SKILL.md:26` |
| 439 | Step 5: never translate the labels, whatever language the answers use: the milestone close parses them | `skills/retro/SKILL.md:27` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:26` |
| 440 | Step 6: after the member confirms, `gin task comment <milestone-id> "<text>"` | `skills/retro/SKILL.md:28` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:27` |
| 441 | Step 6: on a non-zero exit report the error, show the text again for a retry, and write nothing else | `skills/retro/SKILL.md:28` | none | kept: `skills/retro/SKILL.md:27` |
| 442 | Step 6: in team mode with `team.beads_sync` set, run `gin team sync` | `skills/retro/SKILL.md:28` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:27` |
| 443 | Step 6: without it, say that other members see the comment only on the database of this runner | `skills/retro/SKILL.md:28` | none | kept: `skills/retro/SKILL.md:27` |
| 444 | Step 7: report the milestone, the member, and that the comment was written | `skills/retro/SKILL.md:29` | none | kept: `skills/retro/SKILL.md:28` |
| 445 | Step 7: running `/retro` again adds a new comment, and the newest one counts | `skills/retro/SKILL.md:29` | `test_retro_records_one_comment_on_an_open_milestone` | kept: `skills/retro/SKILL.md:28` |
