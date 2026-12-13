# Plan: Scheduled queue of unattended work

Spec: `.planning/specs/2026-12-08-schedule-queue-design.md`
Epic: gin-workflow-schedule-queue

## Objective

The user lists the open work of a repository split into what an agent can finish alone and what needs them, queues the first kind with `gin schedule add`, and runs the queue with one `/goal` from `gin schedule goal`. A scheduled run never asks: an item that needs the user is labelled `schedule:blocked` with its reason and resume command, and the run goes on. The goal ends when `gin schedule show --format json` has an empty `order`.

Architecture: `gin execute prepare` (`workflow_core/execute.py`) keeps its claims and events; its track selection moves into a pure function `_select` and a read-only wrapper `selection`, which the schedule calls per orchestrated epic. `workflow_core/schedule.py` holds pure functions over a `Snapshot` (bead rows, gates, selections, comments, runnable beads). `workflow_core/schedule_cli.py` builds the snapshot from Beads and the event log, runs the six subcommands, and writes labels, notes, and claims through `bd`. The skill `/gin:schedule`, the page `skills/execute/scheduled.md`, and one exception in the stage brief's mode rule carry the session side.

Tech stack: Python 3 standard library, pytest (unittest style), Markdown skills.

## Global Constraints

From the spec (`## Errors and compatibility`); they bind every track.

- No bead, an unknown id, or the task backend unavailable: `error: <message>` on stderr, exit 1. A markdown task backend: `gin schedule` exits 1 with `error: the schedule needs Beads`, because the queue is labels.
- An item that stops qualifying after it was queued goes to `stale` with a warning and is never run.
- The run stops at the weekly limit, after three automatic continuations, or when the terminal closes. The labels and bead states persist, and `gin schedule goal` resumes.
- The JSON read by gin-console does not change; the two labels are new values in an existing field. `gin goal`, `gin execute close`, and the output of `gin execute prepare` do not change.
- Claude Code only, as the roadmap decides. The CLI works on every harness; the skill and the `/goal` line are for Claude Code.
- `docs/reference/cli.md` documents `gin schedule` and `/gin:execute --scheduled`.

Repository rules that bind every track:

- Line ranges are against master `b982217e`.
- Run `gin rules --files <paths>` before editing and follow its output.
- Skills and pages never write a literal `` `bd `` command (`tests/test_no_direct_bd.py`); they use `gin task ...` or `gin schedule ...`.
- Tests that need `bd` carry `@unittest.skipUnless(shutil.which("bd"), ...)`, because the release runner has no `bd`.
- The total of all skill descriptions stays at or under 4,500 characters (3,970 today); the solo execute brief stays at or under 4,500 (3,797 today).

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. The developer works test first: it writes each named test, sees it fail, writes the change, and sees it pass, then commits. No track runs on the catalog's first model (`haiku`), so none carries `Steps`.

## Route Rubric

- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis

- Problem statement: nothing lists the open work of a repository, says which of it can run unattended, or chains several epics and standalone beads into one run that survives a usage-limit reset.
- Success criteria: the acceptance criteria of US-1 to US-5 in the spec; `test_execute_prepare.py` and `test_execute_team.py` pass unchanged; `gin docs check` and the budget tests pass.
- Constraints: see Global Constraints.
- Non-goals: a runner outside the session, pull requests, several repositories, single tracks as queue items, unattended discuss/plan/orchestrate/ship, a gin-console view.

## Approach Options

### Option 1: thin layer over execute (the spec's choice)
- Summary: pure `schedule.py` plus `schedule_cli.py`; selection shared with `prepare`; the session side in a skill and an execute page.
- Pros: execute stays the only code that selects, claims, and closes tracks; the schedule is tested on fixtures.
- Cons: the scheduled-run rules live in Markdown.

### Option 2: queue inside `gin execute close`
- Summary: `close` reads and writes the `schedule:` labels.
- Pros: less Markdown.
- Cons: ties execute to the queue and changes code that just shipped; rejected in the spec.

### Recommended Approach
- Selected option: Option 1.
- Rationale: confirmed in discuss; it changes `prepare` only by moving code, so its tests prove the move.

## Scope

- In scope: `workflow_core/execute.py` (selection moved, behaviour unchanged), `workflow_core/schedule.py`, `workflow_core/schedule_cli.py`, `workflow_core/cli.py`, `skills/schedule/SKILL.md`, `skills/execute/scheduled.md`, `templates/stage/execute.native.md`, `docs/reference/cli.md`, `docs/reference/skills.md`, `docs/reference/skills.vi.md`, their tests.
- Out of scope: `gin execute close`, `run-tracks.js`, `gin goal`, gin-console.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Each track builds on the interfaces of the one before it (Selection, then Snapshot and the schedule functions, then the CLI the skill names), and the last track is a manual run with a human gate.
```

## Tasks

### Track 1: Read-only track selection shared with prepare
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:209-216` (`_left` unchanged; new `Selection` dataclass and `_select` after it)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/execute.py:274-370` (`prepare` calls `_select`; new function `selection` after `prepare`)
  - Test `tests/workflow_core/test_execute_select.py`
  - Test `tests/workflow_core/test_execute_prepare.py` (unchanged, must pass)
  - Test `tests/workflow_core/test_execute_team.py` (unchanged, must pass)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** moves the core of a command that just shipped; the order of reads and writes in `prepare` must not change, and team mode has several refusal paths.
- **Acceptance criteria**: the named tests pass; `test_execute_prepare.py`, `test_execute_team.py`, and `test_execute_close.py` pass without edits; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `_select` is the loop of `prepare` at `execute.py:339-355`, moved as is: for each open track in order, `held` → `human_gate` or `depends_on_human_gate`; late or not ready (team mode, or not `in_progress`) → `open_dependency` with the open blockers; unanswered question → `question`; cycle above `max_cycles` → `review_cap`; `_held` state → that state; else selected. It returns the selected tuples and the `left` entries in that order. Blocker status is read through the `blocker_closed` callable, so `_select` does no I/O.
  - `prepare` keeps every step and its order: config, events, epic, `_in_session`, children, standalone check, `unattended`, team `_claimed_lane` and `team_beads.deps`, then `_select`, then its read-only loop, routes, events, claims, run file. Its JSON does not change.
  - `selection` repeats the read path of `prepare` without any write: no `team_beads.deps`, no claim, no event, no run file, no route dispatch. It does not stop at `_in_session`; it reports the reason in `in_session`.
  - In team mode, `selection` calls `require_member` and `_claimed_lane(children, member, epic, None)`. A `PrepareError` from `_claimed_lane` (no claimed lane, or claims in several lanes) does not propagate: `selection` returns no tracks and puts the message in `lane_problem`.
  - `selection` raises `PrepareError` (exit code as in `prepare`) for an unsafe workflow id, invalid configuration, an unreadable event log, no recorded epic, or the tracker unavailable.
- **Interfaces**:
  - `@dataclass(frozen=True) class Selection: workflow_id: str; epic: str; open: tuple[str, ...]; tracks: tuple[str, ...]; left: tuple[dict[str, str], ...]; in_session: str | None; lane: str | None; lane_problem: str | None`. `open` holds every open track in dependency order; `tracks` the selected ones; `left` the `_left` entries (`id`, `title`, `reason`, `next`).
  - `def _select(open_tracks: Mapping[str, Mapping[str, Any]], held: set[str], late: set[str], ready: set[str], comments: Sequence[Any], events: Sequence[WorkflowEvent], workflow_id: str, epic: str, max_cycles: int, team: bool, blocker_closed: Callable[[str], bool]) -> tuple[list[tuple[str, Mapping[str, Any], list[dict[str, str]], int]], list[dict[str, str]]]`
  - `def selection(root: Path, workflow_id: str) -> Selection`
- **Tests** (`test_execute_select.py`, on the fixtures of `test_execute_prepare.py`):
  - `test_select_resumes_an_in_progress_track`: an `in_progress` track whose blockers are closed is selected outside team mode, though `orchestrate._ready` leaves it out.
  - `test_select_reasons_match_prepare`: a `human-gate` track, its dependent, a track with an unanswered `[gin question]`, a track past `max_cycles`, and a track held by `execute.held` get `human_gate`, `depends_on_human_gate`, `question`, `review_cap`, and the held state, in that order.
  - `test_selection_writes_nothing`: after `selection`, the event log, the bead statuses and assignees, and `.agent-workflow/runtime` are byte-identical to before.
  - `test_selection_and_prepare_select_the_same_tracks`: on the same repository, `selection(...).tracks` equals the ids of `prepare(...)["tracks"]`.
  - `test_selection_reports_in_session`: with `project.review_ledger: true`, `selection` returns the tracks and `in_session == "project.review_ledger is true"`.
  - `test_selection_reports_lane_problem` (team, in `test_execute_select.py` with `team_fixtures`): no claimed lane gives no tracks and a `lane_problem` naming `gin team claim`; claims in two lanes give a `lane_problem` naming both lanes.

### Track 2: Schedule core: groups, add checks, run order, goal text
- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/schedule.py`
  - Test `tests/workflow_core/test_schedule.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** pure logic with many cases (five groups, four `show` keys, refusals, team rules, dependency order); no I/O, but every case is a spec criterion.
- **Acceptance criteria**: the named tests pass; `schedule.py` imports nothing that runs a process or reads a file; the review approves.
- **Estimated complexity**: high
- **Decisions**:
  - Labels: `QUEUED = "schedule:queued"`, `BLOCKED = "schedule:blocked"`.
  - An item is an open or `in_progress` epic, or a standalone bead: not an epic, no label `roadmap` or `prep`, no `parent`, and a non-empty `description` or `acceptance_criteria`. Closed beads are items only for `show` (`finished`).
  - `classify` places each open item in exactly one group, checked in this order: `queued` or `blocked` (by label, `blocked` wins when both); for an epic: `needs_you` `/gin:discuss <id>` when labelled `roadmap` or with a workflow event and no `requirement_confirmed`; `/gin:plan` when no `plan_approved`; `/gin:orchestrate` when no `orchestration_ready`; `waiting` when neither labelled `roadmap` nor with a workflow event; `needs_you` with the `lane_problem` text when set; `needs_you` `/gin:ship` when `open` is empty; `unattended` when `tracks` is non-empty; `needs_you` with the `next` of the first `left` entry whose reason is not `open_dependency` when one exists; else `waiting` naming the open blockers of the `left` entries. For a bead: `needs_you` with `gin task comment <bead> "[gin answer] <bead>: <answer>"` when its latest `[gin question] <bead>:` comment is newer than its latest `[gin answer] <bead>:` comment (parsed with `execute._thread`); `unattended` when it is in `runnable_beads`; else `waiting` naming its open blockers.
  - Team mode (`member` set): a bead assigned to another member is left out of every group; `unattended` beads are assigned to the member or unassigned.
  - `check_add` accepts an id in `unattended`, or labelled `blocked` and runnable again (an epic with non-empty `tracks`, a bead in `runnable_beads` without an unanswered question); it refuses every other id with its group's reason, an unknown id with `unknown id`, and in team mode a bead assigned to another member with `assigned to <assignee>`.
  - `show` checks every item labelled `queued`: `finished` when closed, or an epic whose `open` is empty; `stale` with a reason when assigned to another member, given `human-gate`, an epic without `orchestration_ready`, an epic with a `lane_problem`, or an epic with no `tracks` whose first non-`open_dependency` `left` entry exists (for example a new question); `waiting` when it depends (a `blocks` dependency of the item, or for an epic of the epic bead) on a `blocked` item or on an open bead that is not in `order`, with those ids; else `order`.
  - The `order` sort: a topological order over the `blocks` dependencies between items of `order`; among items free at the same step, started first (a bead `in_progress`, or an epic with a selected track that is `in_progress`), then `priority` ascending, then `id`.
  - `goal_line` with `order` non-empty returns exactly: ``/goal `gin schedule show --format json` shows an empty `order`. Work through that order first to last, one item at a time, each with `/gin:execute --scheduled <workflow_id>`: `` followed by `` `<workflow_id>` (<id>)`` per item joined by `, `, and a final `.`. The condition comes first and is checkable from command output, as `gin goal` keeps it (`.planning/knowledge/jvm-legacy-rules.md`). With no `queued` item: `No goal: the schedule is empty.` With `queued` items and an empty `order`: `No goal: nothing in the schedule can run: <id> (<reason>), ...` over `waiting` and `stale` items, and the `blocked` items as `<id> (blocked)`.
  - Every item serialises as `{"id", "title", "kind", "workflow_id", "priority", "reason", "next", "tracks"}` in that order; `kind` is `epic` or `bead`; `workflow_id` is the epic's from its `orchestration.ready` event, the bead's id for a bead, else `None`.
- **Interfaces**:
  - `@dataclass(frozen=True) class Gates: workflow_id: str | None; requirement_confirmed: bool; plan_approved: bool; orchestration_ready: bool`
  - `@dataclass(frozen=True) class Snapshot: beads: Mapping[str, Mapping[str, Any]]; gates: Mapping[str, Gates]; selections: Mapping[str, execute.Selection]; comments: Mapping[str, Sequence[Any]]; runnable_beads: frozenset[str]; member: str | None`. `gates` and `selections` are keyed by epic id; `comments` by standalone bead id.
  - `@dataclass(frozen=True) class Item: id: str; title: str; kind: str; workflow_id: str | None; priority: int; reason: str; next: str | None; tracks: tuple[str, ...]` with `def to_json(self) -> dict[str, Any]`
  - `def classify(snapshot: Snapshot) -> dict[str, list[Item]]` with the keys `unattended`, `needs_you`, `waiting`, `queued`, `blocked`
  - `def check_add(snapshot: Snapshot, ids: Sequence[str]) -> tuple[list[str], dict[str, str]]` (accepted ids, refused id → reason)
  - `@dataclass(frozen=True) class Show: order: list[Item]; finished: list[Item]; waiting: list[Item]; stale: list[Item]` with `def to_json(self) -> dict[str, Any]` (keys `order`, `finished`, `waiting`, `stale`)
  - `def show(snapshot: Snapshot) -> Show`
  - `def goal_line(snapshot: Snapshot, shown: Show) -> str`
- **Tests** (`test_schedule.py`, snapshot builders in the test file, no `bd`):
  - `test_epic_with_a_ready_track_is_unattended`
  - `test_epic_with_in_progress_tracks_is_unattended`
  - `test_bead_with_description_and_no_blocker_is_unattended`
  - `test_bead_with_an_open_blocker_is_waiting_and_names_it`
  - `test_epic_with_only_a_human_gate_track_needs_you_with_execute`
  - `test_roadmap_epic_without_spec_needs_discuss`
  - `test_epic_with_all_tracks_closed_needs_ship`
  - `test_epic_without_roadmap_label_or_events_is_waiting`
  - `test_bead_with_unanswered_question_needs_an_answer`
  - `test_every_open_item_is_in_exactly_one_group`: a fixture with every case above.
  - `test_queued_and_blocked_items_are_only_in_their_groups`
  - `test_add_refuses_an_epic_without_runnable_track_and_accepts_the_rest`
  - `test_add_takes_back_a_blocked_bead_after_its_answer`
  - `test_show_puts_a_dependency_before_its_dependent`
  - `test_show_puts_a_started_item_first_when_free`
  - `test_show_lists_a_closed_bead_as_finished`
  - `test_show_lists_a_dependent_of_a_blocked_item_as_waiting`
  - `test_show_lists_an_item_given_human_gate_as_stale`
  - `test_goal_line_names_each_item_with_its_workflow_id`
  - `test_goal_line_empty_queue` and `test_goal_line_nothing_can_run`
  - `test_team_lists_only_my_beads_and_unassigned_ones`, `test_team_add_refuses_a_bead_of_another_member`, `test_team_epic_with_lane_problem_needs_you`
  - `test_item_json_keys`: the key order of `Item.to_json` and the four keys of `Show.to_json`.

### Track 3: `gin schedule` command
- **Dependencies**: Track 2
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:13-15` (`"schedule"` in `TOP_COMMANDS`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:215-220` (a `schedule` branch next to `milestone`)
  - Modify `docs/reference/cli.md:551-563` (a `## \`gin schedule\`` section after `gin goal`)
  - Test `tests/workflow_core/test_schedule_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded I/O layer over the Track 2 functions, following `milestone_cli.py` and `goal.py`; the writes are single `bd update` calls.
- **Acceptance criteria**: the named tests pass; `test_docs_coverage.py` and `test_retired_*_sweep.py` pass; `gin docs check` passes; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - Usage: `gin schedule list [--format text|json]`, `add ID...`, `remove ID...`, `block ID --cause TEXT`, `show [--format text|json]`, `goal`; every subcommand takes `--repository PATH` (default the current directory, resolved by `workspace.repository_root`).
  - The backend check comes first: `tasks.backend(root) != "beads"` prints `error: the schedule needs Beads` and exits 1.
  - The snapshot: beads from `bd list --all --limit 0 --json` through `orchestrate._tracker`; events from `WorkflowEventStore(main_checkout(root)/".agent-workflow/runtime/events.jsonl").read_all()`; per epic, the workflow id from its latest `orchestration.ready` event whose `payload.epic` is the epic, else the epic id; `Gates` from `lifecycle_cli._process_gate_state(events, workflow_id)`; `execute.selection(root, workflow_id)` for each open epic with `orchestration_ready`; comments with `lifecycle_cli._epic_record(root, bead, comments=True)` for each standalone bead; `runnable_beads` = the ids of `tasks.query(root, ["ready", "--limit", "0"])` plus each `in_progress` standalone bead whose `blocks` dependencies are all closed (read with `orchestrate._blocker_closed`); `member` from `team.require_member` in team mode.
  - A `PrepareError` from `selection` for one epic does not stop the command: that epic gets `Gates` as read and a `Selection` with no tracks and `lane_problem` set to the message, so it lands in `needs_you`.
  - Writes, each one `bd update` through `orchestrate._tracker`: `add` → `--add-label schedule:queued` (and `--remove-label schedule:blocked` for a blocked item), plus `--claim` in team mode for a standalone bead not yet assigned to the member; `remove` → `--remove-label schedule:queued --remove-label schedule:blocked`; `block` → `--remove-label schedule:queued --add-label schedule:blocked --append-notes "schedule blocked: <cause>"`. `block` of an id without `schedule:queued` prints `error: <id> is not queued` and exits 1. `add` prints `queued <id>` per accepted id and `refused <id>: <reason>` per refused id, and exits 1 when any id was refused.
  - Text output of `list`: one heading per non-empty group (`Unattended`, `Needs you`, `Waiting`, `Queued`, `Blocked`), one line per item: `<id> <kind> <title> — <reason>` and ` → <next>` when set. `show` prints `Order`, `Finished`, `Waiting`, `Stale` the same way, and each `stale` item also as `warning: <id> no longer qualifies: <reason>` on stderr. `goal` prints `goal_line` alone.
  - JSON: `list` prints the five groups of `classify`; `show` prints `Show.to_json()`; keys are only ever added.
  - Docs: the section gives the usage block, the groups and their order of checks, each subcommand, the labels, the JSON keys, the exit codes, the `/goal` text, and one paragraph on `/gin:execute --scheduled <workflow_id>` pointing to the skill.
- **Interfaces**:
  - `def main(argv: Sequence[str]) -> int`
  - `def snapshot(root: Path) -> schedule.Snapshot`
- **Tests** (`test_schedule_cli.py`):
  - `test_markdown_backend_exits_1` (no `bd` needed): a repository set up with the markdown backend gets `error: the schedule needs Beads` and exit 1.
  - `test_list_json_keys` (`bd`): the five keys, and an orchestrated demo epic under `unattended` with its `workflow_id`.
  - `test_add_labels_and_refuses_with_exit_1` (`bd`): one accepted bead gets `schedule:queued`, one epic without runnable tracks is refused, exit 1.
  - `test_block_replaces_the_label_and_appends_a_note` (`bd`): no comment is added.
  - `test_block_of_an_unqueued_id_exits_1` (`bd`)
  - `test_show_changes_no_label` (`bd`): labels and statuses identical before and after `show`.
  - `test_remove_clears_both_labels` (`bd`)
  - `test_goal_prints_the_empty_queue_line` (`bd`)
  - `test_selection_error_lands_in_needs_you` (`selection` patched to raise `PrepareError`)
  - `test_every_cli_subcommand_has_a_heading` in `test_docs_coverage.py` passes with the new heading.

### Track 4: `/gin:schedule` skill and the scheduled-run page
- **Dependencies**: Track 3
- **Files**:
  - Create `plugins/gin-workflow/src/skills/schedule/SKILL.md`
  - Create `plugins/gin-workflow/src/skills/execute/scheduled.md`
  - Modify `plugins/gin-workflow/src/templates/stage/execute.native.md:3` (the exception for `--scheduled`)
  - Modify `docs/reference/skills.md:22-24` (a `schedule` row) and `docs/reference/skills.vi.md` (the same row in Vietnamese)
  - Test `tests/workflow_core/test_skill_routing.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** instruction text with exact rules from the spec, under character caps and existing content tests; no code.
- **Acceptance criteria**: the named tests pass; `test_token_budget.py`, `test_harness_packaging.py`, `test_no_direct_bd.py`, `test_docs_coverage.py`, and `test_retired_*_sweep.py` pass; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `skills/schedule/SKILL.md` frontmatter: `name: schedule`, a description of at most 120 characters without `: `, `effort: low`. Body, in order: run `gin schedule list`; show `unattended` as suggestions and `needs_you` with their next command; ask which to add, all suggested as the default; run `gin schedule add`; warn when `autoContinueAtUsageLimit` is `false` in `~/.claude/settings.json`, or that file leaves it unset and `.claude/settings.json` or `.claude/settings.local.json` sets it, and say gin cannot read managed settings or `--settings`; warn that each permission prompt stops the run (auto mode: the first `gin:run-tracks` launch asks once; other modes: answer "Yes, and don't ask again" for it in this project); print `gin schedule goal` verbatim and add nothing to it.
  - `skills/execute/scheduled.md` holds the rules of the spec's `### Scheduled run` section, as steps: the epic worktree when orchestrate made none (`gin worktree checkout` or `create` on `feat/<topic>` from the `orchestration.ready` evidence, `prepare` and `close` run from it); the epic through `workflow.md` with step 5 asking nothing, re-run while `prepare` returns tracks, `gin schedule block <epic> --cause "<track>: <reason>; <next>"` on `nothing_ready` with an open track; `refused` and `left_in_progress` block with `/gin:execute <track>`; an exit 1 or 2 of `prepare` or `close`, or a declined run, blocks with the message and `/gin:execute <workflow_id>`; `in_session` epics and standalone beads run sections 1 to 4 in their worktree with the no-question rule (post `[gin question] <track or bead>: <question or cause>` in all four cases, then `gin schedule block`); never merge, push the base branch, open a pull request, or record another gate; at the end `gin schedule remove` for `finished` items and the summary.
  - The exception in `execute.native.md` is one sentence at the start of line 3: ``With `--scheduled <workflow_id>`, read `scheduled.md` in this skill's folder and follow it in place of the rest of this rule.`` It names the page in backticks, so the stage budget does not count it.
  - `SKILL.md` of execute is not edited.
- **Interfaces**:
  - Slash command `/gin:schedule` (no arguments).
  - `/gin:execute --scheduled <workflow_id>`.
- **Tests** (`test_skill_routing.py`):
  - `test_scheduled_flag_routes_to_the_scheduled_page`: the line of `execute.native.md` that names `scheduled.md` holds `--scheduled`.
  - `test_scheduled_page_never_asks`: `scheduled.md` holds `gin schedule block`, `gin schedule remove`, `[gin question]`, and no sentence that asks the user (no `ask the user`).
  - `test_schedule_skill_prints_the_goal_verbatim`: `skills/schedule/SKILL.md` names `gin schedule list`, `gin schedule add`, `gin schedule goal`, and `autoContinueAtUsageLimit`, in that order.
  - Existing: `test_each_stage_chain_within_budget`, `TestBriefCaps`, `test_description_chars` (total at or under 4,500), the strict-YAML frontmatter test, `test_no_direct_bd`.

### Track 5: Manual scheduled run
- **Dependencies**: Track 4
- **Files**:
  - Create `.planning/knowledge/schedule-queue.md`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** a person runs the queue in a real Claude Code session; the agent only records what was seen.
- **Human gate**: a person runs `/gin:schedule` and the goal in an interactive Claude Code session in auto mode, signed in with a claude.ai subscription, from the main checkout on `master`, ideally near a usage limit.
- **Acceptance criteria**: the knowledge record holds the result of each check below with the command output it rests on; each failed check has a bead.
- **Estimated complexity**: low
- **Decisions**:
  - The queue: one small orchestrated epic whose tracks have no worktree, and two standalone beads, one made to return `needs_clarification` (a description that leaves one choice open).
  - Checks: US-2 (the goal runs all three, the epic commits on its `feat/<topic>` in `.planning/worktrees/<epic>`, the main checkout stays on `master`); US-4 (the bead is blocked with one `[gin question]`, the next item starts, the summary lists it with `gin schedule add`); the first `gin:run-tracks` launch is the only permission prompt; `/gin:schedule` is reachable next to the built-in `/schedule`; when a usage limit is reached, the run continues after the reset.
  - A failed check opens a bug bead under the epic's discovered-from link and is recorded in the knowledge file; it does not reopen Tracks 1 to 4.
- **Interfaces**: none.
- **Tests**: none; the record is the evidence.

## Integration
- **Branch**: feat/schedule-queue
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto tests/workflow_core/test_execute_select.py tests/workflow_core/test_execute_prepare.py tests/workflow_core/test_execute_team.py tests/workflow_core/test_execute_close.py tests/workflow_core/test_schedule.py tests/workflow_core/test_schedule_cli.py tests/workflow_core/test_skill_routing.py tests/workflow_core/test_token_budget.py tests/workflow_core/test_docs_coverage.py tests/test_no_direct_bd.py` passes
- [ ] The full suite passes at pre-push, and again with `bd` off `PATH` before a release tag
- [ ] `gin docs check` passes
- [ ] Track 5's knowledge record shows each manual check

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply to the parent epic only; track beads close when their tests and review pass.
