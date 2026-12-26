# Plan: Child beads of a container epic in the schedule

Epic: gin-workflow-10c9
Spec: `.planning/specs/2026-12-26-schedule-container-children-design.md`

## Goal

Small work grouped under a plain epic can be queued with `gin schedule`, every refusal of `gin schedule add` says why, and a child that runs as its own epic keeps its own review records.

## Architecture

`workflow_core/schedule.py` stays pure. One function there gives the reason a non-epic bead is not an item, or `None`. `list`, `add`, `show`, and `goal` all use it, so the rule and its texts cannot differ between them. `schedule_cli.snapshot` adds the event-log gates of the parents to the snapshot, from the events and rows it has already loaded. `reviewer.py` and `close_guard.py` share one lookup of the workflow a bead's review record belongs to.

## Tech Stack

Python 3 standard library, Beads (`bd`), unittest run through `python3 -m pytest -n auto`; Markdown docs.

## Global Constraints

- No new command, flag, label, or JSON key. The `reason` texts of refused children and of containers change.
- `add`, `show`, and `goal` read the gates of the parents they need from the event log and the bead rows already loaded, so the number of tracker calls does not grow with the number of parents.
- The queue stays two labels.
- Only the direct parent is judged. An epic under a container is an epic item as before.
- Reviews and waivers already written to a parent's workflow stay there. `--workflow-id` still wins.
- The markdown task backend is refused as before.
- No change to `execute`, `scheduled.md`, `ship`, or `gin execute prepare`.

## Objective

In a repository with a plain epic and two described children, `gin schedule add <child>` prints `queued <child>`, `gin schedule goal` names it, and `gin schedule add <epic>` prints `refused <epic>: groups 2 open bead(s): queue them, not the epic`. No call prints `not an item the schedule can run`.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: `schedule._is_item` drops every bead with a parent, `check_add` has one fixed text for every bead that is not an item, and a review of a child that runs as its own epic is written to its parent's workflow (GitHub #76).
- Success criteria: the acceptance criteria of US-1, US-2, and US-3, each proven by a test named below.
- Constraints: see Global Constraints.
- Non-goals: queueing or closing a container with one command, listing refused children in `gin schedule list`, and the `prepare` defect with a child outside the plan.

## Approach Options
### Option 1: One reason function that also decides
- Summary: `_not_an_item(snapshot, bead) -> str | None` returns the first reason of the spec's list; a non-epic bead is an item when it returns `None`.
- Pros: the rule and the refusal texts are one piece of code, and `show` gets its stale reason from the same call.
- Cons: `_is_item` now needs the snapshot, so `schedule_cli.snapshot` builds the gates before it selects the items.

### Option 2: Keep `_is_item` and add a separate function for the texts
- Summary: widen `_is_item` with the container rule; `check_add` calls a second function that works out the reason.
- Pros: smaller change to `schedule_cli.snapshot`.
- Cons: two copies of the same conditions. A bead could be refused without a reason, which is the defect of issue #76.

### Recommended Approach
- Selected option: Option 1.
- Rationale: the spec gives one ordered list of reasons that covers exactly the beads that are not items.

## Scope
- In scope: `schedule.py`, `schedule_cli.py`, `reviewer.py`, `close_guard.py`, their tests, `docs/reference/cli.md`, and a pointer in the 2026-12-08 schedule spec.
- Out of scope: `skills/schedule/SKILL.md`, whose text does not contradict the rule; `docs/changelog.md`, written at release from closed epics (see Notes).

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Both tracks edit docs/reference/cli.md, and Track 2 is small, so running them together saves little.
```

## Tasks
### Track 1: Children of a container epic in the schedule
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schedule.py:10-38,89-102,123-134,169-240` (container rule, reasons, blockers of the parent, stale reason)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py:75-115` (gates of parents, item selection)
  - Modify `docs/reference/cli.md:583-597` (`gin schedule`)
  - Modify `.planning/specs/2026-12-08-schedule-queue-design.md:46` (pointer to the new spec)
  - Test `tests/workflow_core/test_schedule.py`
  - Test `tests/workflow_core/test_schedule_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to one module and its CLI with a confirmed spec; the conditions, their order, and each text are fixed below.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_schedule.py tests/workflow_core/test_schedule_cli.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/workflow_core/test_token_budget.py tests/workflow_core/test_retired_*_sweep.py` passes; no existing assertion of the two schedule test files changes; `grep -rn "not an item the schedule can run" plugins docs` finds nothing; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - A gate of an epic is recorded when `Gates` holds it (event log) or when its key is in `team_beads.gates_of(row)`. A shared waiver in that metadata counts too, because only an epic with a workflow has one. Use this only for the container rule and the reasons. `_epic_group` and `_stale_reason` keep reading `Gates` alone, so epics that are not containers are placed as today.
  - A track is a bead with a label that starts with `track:` or `lane:`, or for which `team_pending.track_lane(description)` is not `None`. Do not write a second pattern for the `Plan:` line.
  - `Snapshot` gets a `functools.cached_property` `track_parents`: the ids of the parents that have a track among their children, open or closed. It is computed in one pass over `beads`, so the rule does not scan all beads for each child.
  - `_not_an_item` applies to beads that are not epics and checks in this order: `labelled prep`, `labelled roadmap`, parent not in `beads` or not an epic, then only for a parent that is not a container: closed, orchestrated, first missing gate; and last the missing description. The texts are those of the spec, word for word. "Orchestrated" is `orchestration_ready` recorded or the parent in `track_parents`.
  - An epic is always an item, whatever its labels or parent.
  - `_epic_group` starts with the container case: when the epic is a container and N > 0, return `("waiting", "groups <N> open bead(s): queue them, not the epic", None)`. N counts the children with status `open` or `in_progress` that are not labelled `prep`. A container with N = 0 falls through to today's code. `check_add` needs no case for a container, because it already returns the reason of a `waiting` item.
  - `check_add` keeps the order unknown id, assigned, closed, and then uses `_not_an_item`.
  - `_stale_reason` returns `_not_an_item` for a bead that is not an epic, after the assignee and `human-gate` checks. A queued bead that has since got the label `prep` or `roadmap`, or lost its description, becomes stale too; that follows from the single rule.
  - `_depends_on(snapshot, bead)` returns the bead's own blockers and, for a bead that is not an epic and whose parent is in `beads`, the parent's blockers, without duplicates. `_open_blockers`, `show`, `_run_order`, and the `in_progress` branch of `schedule_cli.snapshot` all use it. Beads refuses a blocker that is a descendant of the blocked epic, so add no case for a cycle through the parent.
  - `schedule_cli.snapshot` builds `Gates` for two sets of epics: the open epics that `detailed` accepts, as today, and the parent of every open or `in_progress` bead that is not an epic. It then makes a `Snapshot` with `beads` and `gates` and selects the items with `schedule._is_item(shot, bead)`. It fills in the rest with `dataclasses.replace`. A track selection is still read only for an epic that is itself an item `detailed` accepts, because `execute.selection` calls the tracker.
  - Remove `_NOT_AN_ITEM_LABELS` when nothing uses it.
  - `cli.md`: replace the sentence that defines an item with the standalone-bead rule, including a child of a container, and define a container in one sentence that names the labels, gates, and tracks. Group 5 (`waiting`) names a container with its reason. The `add` paragraph lists the reasons for a bead that is not an item. The `show` paragraph says a queued child becomes stale when its epic is no longer a container.
  - The 2026-12-08 spec keeps its text. Add one sentence after the "has no parent" rule of line 46: the rule is replaced by `2026-12-26-schedule-container-children-design.md`.
- **Interfaces**:
  - `schedule.Snapshot.track_parents: frozenset[str]` (cached property; the constructor does not change)
  - `schedule._is_track(row: Mapping[str, Any]) -> bool`
  - `schedule._recorded_gates(snapshot: Snapshot, epic: str) -> tuple[bool, bool, bool]`: requirement confirmed, plan approved, orchestration ready
  - `schedule._is_container(snapshot: Snapshot, epic: str) -> bool`
  - `schedule._not_an_item(snapshot: Snapshot, bead: str) -> str | None`
  - `schedule._is_item(snapshot: Snapshot, bead: str) -> bool`
  - `schedule._depends_on(snapshot: Snapshot, bead: str) -> list[str]`
- **Tests**:
  - `test_schedule.py`, new class `ContainerTests`; `row` gains an optional `metadata` argument:
    - `test_child_of_a_container_is_unattended`: also when the epic is closed.
    - `test_each_container_condition_alone_ends_it`: subtests for the labels `roadmap`, `kind:capability`, and `workflow:x`; each of the three gates in `gates`; each of the three in the bead's `gates` metadata, as a mapping and as a JSON string; and a sibling, open and closed, with `track:1`, with `lane:be`, and with a `Plan: p.md, Track 1` line. In each the child is in no group.
    - `test_other_events_do_not_end_a_container`: `Gates("epic", False, False, False)`.
    - `test_a_container_waits_and_counts_its_open_children`: open, `in_progress`, closed, and `prep` children give 2; the reason and `next` `None` match the spec; `check_add` refuses it with the same reason.
    - `test_a_container_without_an_open_child_is_placed_as_before`: `no spec and no workflow yet`.
    - `test_a_child_follows_the_rules_of_a_standalone_bead`: `human-gate` and an unanswered question go to `needs_you`; `schedule:queued` and `schedule:blocked` to their groups; a bead of another member is in none.
    - `test_a_child_waits_on_the_blocker_of_its_parent`: `classify` puts it in `waiting` and names the blocker.
    - `test_show_orders_a_child_after_the_blocker_of_its_parent`: in `order` after a queued blocker, in `waiting` when the blocker is not queued.
    - `test_a_queued_child_of_a_former_container_is_stale`: `show` gives the reason of `_not_an_item`, and `goal_line` does not name it in a `/goal`.
  - `test_schedule.py`, `AddTests`:
    - `test_add_names_the_reason_of_each_bead_that_is_not_an_item`: one subtest for each reason of the spec, with the exact text; for the missing gate one for each of the three commands; the parent absent from the tracker; and a track and a bug of the same orchestrated epic.
    - `test_the_first_reason_wins`: a `prep` child of an orchestrated epic, and a child without a description of a closed epic with a workflow.
  - `test_schedule_cli.py`, `OnBeads`:
    - `test_children_of_a_container_are_listed_queued_and_named_in_the_goal`: `list`, `add`, `show`, and `goal` for a container with two children; `goal` holds `` `<child>` (<child>) ``.
    - `test_a_container_still_waits_after_gin_state`: run `gin state --workflow-id <epic>` with a session id in the environment, check that the log has a `session.bound` event for the epic, and expect the same reason.
    - `test_add_refuses_a_track_and_a_bug_of_an_orchestrated_epic`: the exact texts, exit 1, and an accepted id of the same call is queued.
    - `test_a_queued_child_is_stale_after_its_epic_gets_a_spec`: `gin record requirement-confirmed --workflow-id <epic>`; `show` prints the warning.
    - `test_a_child_of_a_blocked_container_waits`: `bd dep add <epic> <blocker>`; also for a child that is `in_progress`.
    - `test_tracker_reads_do_not_grow_with_the_parents`: `add` of two children of one container and of two containers makes the same reads.

### Track 2: Reviews and waivers of a child that is its own epic
- **Dependencies**: Track 1 (both edit `docs/reference/cli.md`)
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/close_guard.py:68-79` (shared lookup)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/reviewer.py:283-286` (use it)
  - Modify `docs/reference/cli.md:506,832` (`gin reviewer record`; the `close` guard of `gin task`)
  - Test `tests/workflow_core/test_reviewer.py`
  - Test `tests/workflow_core/test_close_guard.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** about ten lines in two modules with a confirmed rule; the event log is append-only, so a wrong workflow id cannot be corrected later, which rules out the weakest model.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_reviewer.py tests/workflow_core/test_close_guard.py tests/workflow_core/test_execute_close.py tests/workflow_core/test_ship_cli.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py` passes; no existing assertion of those files changes; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - The lookup lives in `close_guard.py`, because `reviewer.py` already imports it. It takes the latest `orchestration.ready` event whose payload `epic` is the bead or `epic`, else returns `epic`. `epic` is what both callers have today: the parent, or the bead when it has none.
  - `_record_waiver` calls it inside its transaction, on `tx.events`. `reviewer.record` calls it only without `--workflow-id`.
  - `reviewer._ready_workflow` stays for branch reviews. `_track_epic`, the cycle count, and `gin reviewer --task-id` do not change: cycles are counted by bead, not by workflow.
  - `cli.md` line 506 says "the latest `orchestration.ready` event for the bead or its parent epic, else the parent, or the bead when it has no parent". The `close` paragraph says that the waiver goes to the same workflow.
- **Interfaces**:
  - `close_guard.review_workflow(events: Sequence[WorkflowEvent], bead: str, epic: str) -> str`
- **Tests**:
  - `test_reviewer.py`, `RecordTests`:
    - `test_a_child_recorded_as_its_own_epic_keeps_its_review`: `t-1` with parent `epic-1` and a ready event with `workflow_id` and `epic` `t-1` prints `"workflow_id": "t-1"`.
    - `test_the_latest_ready_event_of_the_bead_or_its_parent_wins`: both orders of the two events.
    - `test_record_writes_the_event` and `test_the_epic_is_the_workflow_when_no_ready_event_names_it` pass unchanged and cover a track.
  - `test_close_guard.py`, `CloseGuardTests`:
    - `test_the_waiver_of_a_child_recorded_as_its_own_epic_goes_to_the_child`: after `gin record orchestration-ready --workflow-id ep-1.1 --epic ep-1.1`.
    - `test_the_waiver_of_a_track_goes_to_the_workflow_of_its_epic`: a ready event with `workflow_id` `wf` and `epic` `ep-1`.

## Integration
- **Branch**: feat/schedule-container-children
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes.
- [ ] `gin docs check` passes.
- [ ] Manual: in a scratch Beads repository, a plain epic with two children goes through `list`, `add`, `show`, and `goal`; then `gin record orchestration-ready --workflow-id <child> --epic <child>` and `gin reviewer record --task-id <child>` print the child as the workflow, and `gin schedule list` still shows the epic as a container.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead. Track beads close upon passing tests and code review.
- Changelog: `docs/contributing.md` has the section of a release written at release time from closed epics, so no track edits `docs/changelog.md`, although the spec's Testing section names it. The close reason of this epic must say that children of a plain epic can be queued, that `gin schedule add` names the reason of each refusal, and that reviews and waivers of a child recorded as its own epic go to the child's workflow.
- `gin-workflow-6cza` is the intake record of the issue, not a track. It gets the label `prep` before orchestrate: `gin execute prepare` stops at an open child outside the plan, and `implementation_complete` waits for every child that is not `prep`. The bead then stays open until ship closes it.
