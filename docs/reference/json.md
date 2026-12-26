# JSON output

Keys are added and never renamed or removed. A script that reads a key keeps working across releases; read only the keys you need and ignore the rest.

Each section below lists every key a command prints with `--format json` or `--json`. A path joins object keys with `.`. A list of objects ends with `[]`, and the keys of its items follow. A row ending in `.*` stands for a map whose keys are data, such as member emails. A key marked "present only" is missing from the output otherwise. Dates are `YYYY-MM-DD` strings. The commands are described in [CLI](cli.md).

## `gin state --format json`

| Key | Type | Meaning |
|---|---|---|
| `stage` | string | The next stage to run: `discuss`, `plan`, `orchestrate`, `execute`, `ship`, or `progress` when the decision is `hold` or `complete`. |
| `decision` | string | `route` when a stage is next, `hold` when something blocks the workflow, `complete` when it shipped. |
| `harness` | string | The main harness, or an empty string when none is set. |
| `is_session_harness_override` | boolean | True when this session runs on a harness other than the configured one. |
| `original_harness` | string or null | The configured harness when the session overrides it, else null. |
| `catalog` | object or null | The models and efforts the main harness accepts; null without a harness. |
| `catalog.harness` | string | The harness the catalog belongs to. |
| `catalog.models` | array of strings | Model names of the harness. |
| `catalog.efforts` | array of strings | Effort levels of the harness. |
| `gates` | object | The status of each lifecycle gate. |
| `gates.requirement_confirmed` | string | `satisfied`, `unmet`, `unknown`, or `waived(<reason>)`. |
| `gates.plan_approved` | string | Same values as `requirement_confirmed`. |
| `gates.orchestration_ready` | string | Same values as `requirement_confirmed`. |
| `gates.implementation_complete` | string | Same values as `requirement_confirmed`. |
| `gates.shipped` | string | Same values as `requirement_confirmed`. |
| `epic` | string or null | The epic recorded by `orchestration-ready`, else null. |
| `evidence` | array of strings | The facts behind the decision, such as `requirement_confirmed=false`. |
| `remedies` | array of strings | What to do about a `hold`; empty otherwise. |
| `project` | object | The project settings in force. |
| `project.stage` | string | The project stage: `greenfield`, `brownfield`, or `legacy`. |
| `project.shape` | string | The project shape: `frontend`, `backend`, `fullstack`, or `library`. |
| `project.monorepo` | boolean | True when the repository holds several packages. |
| `project.rigor` | string | The rigor preset: `easy`, `standard`, or `strict`. |
| `project.stack_intent` | string | The stack the team intends to use; empty when unset. |
| `project.packages` | array | The package entries of `project.packages` as written in the configuration. |
| `project.worktree` | string | Whether work runs in a worktree: `never`, `parallel`, or `always`. |
| `project.review` | string | How tracks are reviewed: `self_check` or `independent`. |
| `project.review_ledger` | boolean | True when the review ledger is on. |
| `project.parity_proof` | string | Whether an unproven parity stops `gin ship`: `off`, `warn`, or `block`. |
| `project.qa_check` | string | Whether a failed QA case check stops `gin ship`: `off`, `warn`, or `block`. |
| `project.auto_execute` | boolean | True when `/gin` starts execution right after orchestration. |
| `project.max_cycles` | integer | The most review cycles a track gets. |
| `project.run_at` | string | Where verification runs: `track`, `push`, or `host`. |
| `project.quick_max_files` | integer | The most files a `/quick` change may touch. |
| `project.max_questions` | integer | The most questions a clarify round asks. |
| `project.layout` | string | The artifact layout: `legacy` or `sdd`. |
| `project.spec_review` | string | How a spec is reviewed: `chat` or `pr`. |
| `project.verify_commands` | object | The configured verify checks. |
| `project.verify_commands.lint` | string | The lint command; present only when configured. |
| `project.verify_commands.typecheck` | string | The typecheck command; present only when configured. |
| `project.verify_commands.test` | string | The test command; present only when configured. |
| `project.verify_commands.build` | string | The build command; present only when configured. |
| `project.verify_commands.e2e` | string | The end-to-end test command; present only when configured. |
| `project.team` | object | The team mode summary; always present. |
| `project.team.enabled` | boolean | True when the repository has a `team:` block. |
| `project.team.host` | string or null | The git host (`github`, `gitlab`, and so on); null when team mode is off. |
| `project.team.me` | object or null | The member whose email matches `git config user.email`; null when team mode is off or the email is not a member. |
| `project.team.me.email` | string | The member's email. |
| `project.team.me.roles` | array of strings | The member's roles. |
| `project.team.me.areas` | array of strings | The areas the member works in. |
| `project.team.me.technical` | boolean | True when the member leads an area or holds a role in an area's `roles`. |
| `project.team.permissions` | object | Roles allowed for each permission; present only when team mode is on. |
| `project.team.permissions.*` | array of strings | One entry per permission name, such as `milestone`, with its roles. |
| `workspace` | object or null | The workspace the repository belongs to; null outside a workspace. |
| `workspace.root` | string | The absolute path of the workspace root. |
| `workspace.current_repo` | string or null | The manifest path of the child repository the command ran in; null at the root. |
| `workspace.current` | object or null | The manifest entry of that child; null at the root. |
| `workspace.current.path` | string | The child's path. |
| `workspace.current.shape` | string | The child's shape. |
| `workspace.current.checks` | object | The child's verify checks. |
| `workspace.current.checks.*` | string | One entry per check name, with its command. |
| `workspace.repos` | array of objects | Every repository of the manifest. |
| `workspace.repos[].path` | string | The repository path. |
| `workspace.repos[].shape` | string | The repository shape; empty when none is set. |
| `workspace.repos[].frozen` | boolean | True for a repository kept read-only. |
| `workspace.repos[].present` | boolean | True when the repository is cloned. |
| `workspace.repos[].branch` | string or null | The checked-out branch; null when not cloned. |
| `warnings` | array of strings | Warnings about the configuration, the event log, or the tracker. |
| `recent_quick` | array of objects | The last five `/quick` changes of the workflow. |
| `recent_quick[].timestamp` | string | When the change was recorded (UTC). |
| `recent_quick[].evidence` | string | The evidence recorded with it. |
| `review_waivers` | array of objects | Tracks closed without review. |
| `review_waivers[].task_id` | string or null | The waived track. |
| `review_waivers[].reason` | string | Why the review was waived. |
| `review_waivers[].actor` | string or null | Who waived it. |
| `review_waivers[].head` | string | The commit the waiver recorded: the tip of the track branch, else the HEAD of the track worktree; `""` when neither was found, or when the waiver was recorded before this field existed. |
| `sessions` | array of objects | The sessions bound to the workflow, oldest first. |
| `sessions[].session_id` | string | The session id. |
| `sessions[].bound_at` | string | When the session was first bound (UTC). |

## `gin milestone list --json`

| Key | Type | Meaning |
|---|---|---|
| `schema` | integer | The payload version, 1. |
| `today` | string (date) | The day the command ran, `YYYY-MM-DD`. |
| `unassigned_epics` | integer | Open `roadmap` epics without a milestone. |
| `days_per_point` | object | The pace used to turn points into days. |
| `days_per_point.value` | number | Working days per point. |
| `days_per_point.measured_epics` | integer | How many closed epics the value is measured from. |
| `days_per_point.assumed` | boolean | True when no epic was measured and the value comes from the roadmap or the default of 1. |
| `milestones` | array of objects | The open milestones, or all with `--all`, by start date. |
| `milestones[].id` | string | The milestone bead id. |
| `milestones[].title` | string | The title. |
| `milestones[].status` | string | `planned`, `scheduled`, `active`, or `closed`. |
| `milestones[].start` | string (date) or null | The first day of the period. |
| `milestones[].end` | string (date) or null | The last day of the period. |
| `milestones[].kickoff` | string (date) or null | The kick-off day; null before kick-off. |
| `milestones[].lanes` | integer | How many epics run in parallel. |
| `milestones[].finish` | string (date) or null | When the last epic ends; null when no schedule could be computed. |
| `milestones[].epics` | object | Epic progress. |
| `milestones[].epics.total` | integer | Epics in the milestone; for a closed milestone also the epics moved out after kick-off. |
| `milestones[].epics.closed` | integer | Closed epics. |
| `milestones[].epics.moved_out` | integer | Epics moved out of the milestone after kick-off. |
| `milestones[].warnings` | integer or null | The number of epic warnings; null when `error` is set. |
| `milestones[].error` | string or null | Why the schedule failed, such as a dependency cycle; else null. |
| `milestones[].velocity` | object | The velocity figures of the milestone. |
| `milestones[].velocity.committed_points` | integer or null | Points committed at kick-off; null before kick-off. |
| `milestones[].velocity.completed_points` | integer | Points of the closed epics that have points. |
| `milestones[].velocity.added_points` | integer | Points of epics moved in after kick-off. |
| `milestones[].velocity.spilled_points` | integer | Points of epics moved out after kick-off. |
| `milestones[].velocity.spilled_epics` | array of strings | Ids of epics moved out after kick-off. |
| `milestones[].velocity.say_do` | number or null | Completed over committed points, rounded to 2 places; null without a commitment. |
| `milestones[].velocity.days_per_point` | number or null | Measured working days per point of the closed epics; null when none is measured. |
| `milestones[].velocity.planned_days_per_point` | number or null | The days per point recorded at kick-off; null when none. |
| `milestones[].velocity.accuracy` | number or null | Planned over measured days per point; null when either is missing. |
| `forecast` | object or null | When every open `roadmap` epic finishes; null without one. |
| `forecast.deadline` | string (date) or null | The `Deadline:` of the roadmap. |
| `forecast.lanes` | integer | The default lanes. |
| `forecast.start` | string (date) | The day the forecast starts from. |
| `forecast.finish` | string (date) or null | When the last open epic ends; null when none is placed. |
| `forecast.overflow_days` | integer | Working days past the deadline; 0 without a deadline. |
| `forecast.open_epics` | integer | Open `roadmap` epics. |
| `forecast.unestimated` | integer | Open epics without an estimate. |
| `forecast.error` | string or null | Why the forecast stopped early, or why the roadmap file could not be read (unreadable file or malformed `Deadline:`); else null. |
| `forecast.milestones` | array of objects | The open milestones in chain order. |
| `forecast.milestones[].id` | string | The milestone bead id. |
| `forecast.milestones[].start` | string (date) or null | The day its epics are placed from; null without an open `roadmap` epic. |
| `forecast.milestones[].finish` | string (date) or null | The day its last epic ends; null without an open `roadmap` epic. |
| `forecast.milestones[].overflow_days` | integer | Working days past the milestone end. |
| `forecast.epics` | array of objects | One row per placed open `roadmap` epic, by planned start. |
| `forecast.epics[].id` | string | The epic bead id. |
| `forecast.epics[].title` | string | The title. |
| `forecast.epics[].status` | string | The bead status. |
| `forecast.epics[].milestone` | string or null | The milestone id; null outside an open milestone. |
| `forecast.epics[].lane` | integer | The lane, counted from 1. |
| `forecast.epics[].planned_start` | string (date) | The first planned working day. |
| `forecast.epics[].planned_end` | string (date) | The last planned working day. |
| `forecast.epics[].remaining_days` | integer or null | Working days left; null when unestimated. |
| `forecast.epics[].estimate_source` | string or null | `points`, `days`, or `assumed`; null when no days are planned. |
| `forecast.epics[].warnings` | array of objects | The warnings of the epic. |
| `forecast.epics[].warnings[].code` | string | `overflow`, `late`, `unestimated`, `external_blocker`, `spec_due`, `spec_not_ready`, `after_integration`, `open_bugs`, or `oversized`. |
| `forecast.epics[].warnings[].days` | integer | Working days over, for `overflow` and `oversized` only. |
| `forecast.epics[].warnings[].count` | integer | Open bugs, for `open_bugs` only. |

## `gin milestone show --json`

| Key | Type | Meaning |
|---|---|---|
| `schema` | integer | The payload version, 1. |
| `id` | string | The milestone bead id. |
| `title` | string | The title. |
| `description` | string | The description; empty when none. |
| `status` | string | `planned`, `scheduled`, `active`, or `closed`. |
| `start` | string (date) | The first day of the period. |
| `end` | string (date) | The last day of the period. |
| `kickoff` | string (date) or null | The kick-off day; null before kick-off. |
| `schedule_start` | string (date) | The day the schedule starts from: `--start`, else the kick-off, else the start. |
| `preview` | boolean | True when `--start` made this a read-only preview. |
| `today` | string (date) | The day the command ran, `YYYY-MM-DD`. |
| `lanes` | integer | How many epics run in parallel. |
| `away` | object | Days off by member; empty when none. |
| `away.*` | array of strings | One entry per member email, with that member's days or ranges off. |
| `integration` | string (date) or null | The integration date; null when none. |
| `deadline` | string (date) or null | The `Deadline:` of the roadmap. |
| `days_per_point` | object | The pace used to turn points into days. |
| `days_per_point.value` | number | Working days per point. |
| `days_per_point.measured_epics` | integer | How many closed epics the value is measured from. |
| `days_per_point.assumed` | boolean | True when no epic was measured and the value comes from the roadmap or the default of 1. |
| `velocity` | object | The velocity figures of the milestone. |
| `velocity.committed_points` | integer or null | Points committed at kick-off; null before kick-off. |
| `velocity.completed_points` | integer | Points of the closed epics that have points. |
| `velocity.added_points` | integer | Points of epics moved in after kick-off. |
| `velocity.spilled_points` | integer | Points of epics moved out after kick-off. |
| `velocity.spilled_epics` | array of strings | Ids of epics moved out after kick-off. |
| `velocity.say_do` | number or null | Completed over committed points, rounded to 2 places; null without a commitment. |
| `velocity.days_per_point` | number or null | Measured working days per point of the closed epics; null when none is measured. |
| `velocity.planned_days_per_point` | number or null | The days per point recorded at kick-off; null when none. |
| `velocity.accuracy` | number or null | Planned over measured days per point; null when either is missing. |
| `completion_percent` | integer or null | Closed epics over all epics of the milestone, as a whole percent; null without epics. |
| `estimate_accuracy` | number or null | Estimated over actual working days of the closed epics without points that have both, rounded to 2 places; null without such an epic. |
| `capacity_used` | number or null | Estimates of the closed epics over `capacity.days`, rounded to 2 places; null when no closed epic has an estimate or `capacity.days` is 0. |
| `capacity` | object | The working capacity of the milestone. |
| `capacity.days` | integer | `lanes` times the working days, Monday to Friday, from `start` to `end`, both included; `away` days are not subtracted. |
| `capacity.estimate_days` | integer | The sum of the estimates of all epics of the milestone that have one; 0 without any. |
| `finish` | string (date) or null | When the last epic ends; null without a placed epic. |
| `overflow_days` | integer | Working days past `end`. |
| `moved_out` | array of objects | Epics moved out after kick-off, by id. |
| `moved_out[].id` | string | The epic bead id. |
| `moved_out[].title` | string | The title. |
| `moved_out[].status` | string | The bead status. |
| `moved_out[].points` | integer or null | The story points; null when none. |
| `moved_out[].moved_out_to` | string or null | The milestone it moved to; null when it moved to none. |
| `epics` | array of objects | The epics of the milestone, by planned start. |
| `epics[].id` | string | The epic bead id. |
| `epics[].title` | string | The title. |
| `epics[].status` | string | The bead status. |
| `epics[].estimate_days` | integer or null | The estimate in working days; null when none. |
| `epics[].points` | integer or null | The story points; null when none. |
| `epics[].points_reason` | string or null | Why the points were set; null without points. |
| `epics[].estimate_source` | string or null | `points`, `days`, or `assumed`; null when no days are planned. |
| `epics[].actual_days` | integer or null | Working days from start to close, counted to today for a started open epic; null when not started, or closed without a close date. |
| `epics[].actual_days_per_point` | number or null | Actual days over points; null without both. |
| `epics[].remaining_days` | integer or null | Working days left; null when unestimated. |
| `epics[].assumed_days` | integer or null | The days planned for an epic without an estimate; null when estimated. |
| `epics[].spec_confirmed` | boolean or null | Whether the epic's spec is confirmed; null when the event log is unreadable. |
| `epics[].planned_start` | string (date) | The first planned working day. |
| `epics[].planned_end` | string (date) | The last planned working day. |
| `epics[].depends_on` | array of strings | Epics of this milestone that block it. |
| `epics[].external_depends_on` | array of objects | Blockers outside this milestone. |
| `epics[].external_depends_on[].id` | string | The blocking epic id. |
| `epics[].external_depends_on[].milestone` | string or null | Its milestone; null when it has none. |
| `epics[].warnings` | array of objects | The warnings of the epic. |
| `epics[].warnings[].code` | string | `overflow`, `late`, `unestimated`, `external_blocker`, `spec_due`, `spec_not_ready`, `after_integration`, `open_bugs`, or `oversized`. |
| `epics[].warnings[].days` | integer | Working days over, for `overflow` and `oversized` only. |
| `epics[].warnings[].count` | integer | Open bugs, for `open_bugs` only. |

## `gin team check --format json`

| Key | Type | Meaning |
|---|---|---|
| `status` | string | `ok` or `rejected`. |
| `gate` | string | The gate that was checked. |
| `url` | string | The pull request URL. |
| `reasons` | array of strings | Why the pull request fails the gate; empty when `ok`. |
| `approvers` | array of objects | The approvers that count for this gate. |
| `approvers[].login` | string | The login on the host. |
| `approvers[].email` | string | The member's email. |
| `approvers[].roles` | array of strings | The member's roles. |
| `artifact` | string | The path of the approved spec or plan; empty for `ship`. |
| `notes` | array of strings | Notes that do not fail the gate. |
| `kind` | string or null | The epic kind (`capability`, `technical`, or `parity`) for `requirement_confirmed`; else null. |

## `gin team pending --format json`

| Key | Type | Meaning |
|---|---|---|
| `pending` | array of objects | One row per open pull request of a candidate branch. |
| `pending[].gate` | string or null | The gate the pull request is for; null on a track row. |
| `pending[].branch` | string | The branch name. |
| `pending[].url` | string | The pull request URL; empty when the lookup failed. |
| `pending[].author` | string | The author's login; empty when the lookup failed. |
| `pending[].epic` | string or null | The epic id, when known. |
| `pending[].approvals` | array of strings | Logins that approved. |
| `pending[].missing` | array of strings | The reasons the gate gives before merge; empty on a track row. |
| `pending[].missing_roles` | array of objects | One entry per approval still needed. |
| `pending[].missing_roles[].roles` | array of strings | Roles of which any holder can give the approval. |
| `pending[].missing_roles[].area` | string or null | The area, under an `area_lead` policy; else null. |
| `pending[].notes` | array of strings | Notes, such as `approvals: host`. |
| `pending[].error` | string | Why the lookup failed; present only on a failed row. |

## `gin team whoami --format json`

| Key | Type | Meaning |
|---|---|---|
| `email` | string | Your member email. |
| `login` | string | Your login on the host. |
| `roles` | array of strings | Your roles. |
| `areas` | array of strings | The areas you work in. |
| `technical` | boolean | True when you lead an area or hold a role in an area's `roles`. |
| `agent` | boolean | True when the member is an agent (`agent: true`). |

## `gin team ready --format json`

| Key | Type | Meaning |
|---|---|---|
| `ready` | array of objects | Ready beads in your areas, then beads whose claim expired. |
| `ready[].id` | string | The bead id. |
| `ready[].title` | string | The title. |
| `ready[].assignee` | string | The assignee's email; empty when unclaimed. |
| `ready[].areas` | array of strings | The `area:` labels. |
| `ready[].priority` | integer or null | The bead priority. |
| `ready[].lane` | string or null | The `Lane:` of a track bead. |
| `ready[].branch` | string or null | The lane branch of a track bead. |
| `ready[].released` | boolean | True for a bead labelled `released`; absent on an expired claim. |
| `ready[].expired_claim` | string | The email of the holder whose claim expired; present only on such a row. |
