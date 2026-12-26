# Child beads of a container epic in the schedule

Epic: gin-workflow-10c9
Kind: capability
Points: 3 (3 user stories: one rule and its texts in the schedule module, one attribution fix for reviews and waivers, no new command; same size as gin-workflow-o9ts = 3)
Status: draft for user review.

## Goal and scope

Small work grouped under a plain epic can be queued with `gin schedule`, and every refusal of `gin schedule add` says why.

Today a bead with a parent is never an item (`_is_item`, `workflow_core/schedule.py`), and the plain epic that groups it is refused with `no spec and no workflow yet`. So work grouped under an epic without a workflow has no way into the queue. `check_add` answers `not an item the schedule can run` for a child, a `prep` bead, a `roadmap` bead, and a bead without a description, although the schedule spec asks it to name the reason. Reported in https://github.com/giangdhwhtbr/gin-workflow/issues/76.

In scope:

- A child bead of a container epic is a standalone item of the schedule.
- `gin schedule add` names the reason for each bead that is not an item.
- `gin schedule list`, `add`, `show`, and `goal` treat such a child by the same rule.
- `gin reviewer record --task-id` and `gin task close --waive-review` write to the workflow of a bead that runs as its own epic, not to its parent's.

Out of scope:

- Queueing a container with one command, or closing it when its last child closes.
- Listing in `gin schedule list` the children it leaves out: most are tracks.
- `gin state --workflow-id <epic>` binds the session with an event, and an epic with any event moves from `waiting` to `needs_you`. That stays for every epic except a container with an open child.
- `gin execute prepare` takes an open child outside the plan for a track and exits 2 with `track '<bead>' not found in manifest`, which stops every track of the epic (seen in a throwaway repository on 2026-12-26). That is a separate defect of `prepare`.
- Changes to `execute`, `scheduled.md`, or `ship`. A trial in a throwaway repository on 2026-12-26 claimed a child of a plain epic, recorded it as its own epic, resolved its route, made its worktree on `feat/<bead-id>`, reviewed it, closed it, and ran `gin ship merge`: `shipped` was recorded for the child and the parent stayed open. Only the review went to the wrong workflow.

This replaces one rule of `.planning/specs/2026-12-08-schedule-queue-design.md`, that a standalone bead "has no parent". The rest of that spec stands. The alternatives rejected: a label that marks an epic as a container, because each epic then needs a manual step; and better refusal texts alone, because grouped work would still have no way into the queue.

## Requirements

### Container epic

An epic is a **container** when all of these hold:

- it has no `roadmap` label, no label that starts with `kind:`, and no label that starts with `workflow:`;
- none of `requirement_confirmed`, `plan_approved`, and `orchestration_ready` is recorded for it, in the event log of this machine or in the `gates` metadata of its bead. Other events, such as a session binding or a review, do not count;
- none of its child beads, open or closed, is a track. A track has a label that starts with `track:` or `lane:`, or a line `Plan: <path>, Track <N>` in its description.

The third condition works on a machine that did not run orchestrate, and outside team mode, where tracks carry no `track:` label. The status of the epic does not matter.

### Items

A standalone bead is open or `in_progress`, not an epic, not labelled `roadmap` or `prep`, has a description or acceptance criteria, and has no parent or a parent that is a container. A child of a container goes through every rule of a standalone bead: `human-gate`, unanswered questions, readiness, assignee, claim, `schedule:queued`, and `schedule:blocked`.

A child of a container also waits on the open beads that block its parent, because Beads does not report it ready. Its `waiting` reason names them, and `show` orders the child after them or puts it under `waiting`.

A container with at least one open child is in `waiting`, with no next command and the reason `groups <N> open bead(s): queue them, not the epic`, also when it has events that do not count. `<N>` counts its open and `in_progress` children that are not labelled `prep`. `gin schedule add <container>` refuses it with the same reason. A container without such a child is placed as today.

### Refusal reasons

`gin schedule add` replaces `not an item the schedule can run` with the first reason that fits. `unknown id`, `assigned to <member>`, and `closed` still come first.

1. `labelled prep` or `labelled roadmap`.
2. The parent is not an epic, or is not in the tracker: `child of <parent>, which is not an epic`.
3. The parent is a closed epic that is not a container: `child of <epic>, which is closed; run /gin:execute <bead>`.
4. The parent is orchestrated: `orchestration_ready` is recorded, or a child of it is a track. A bead that is a track gets `child of <epic>: queue the epic`. A bead that is not, for example a bug found during the work, gets `child of <epic>, but not in its plan; run /gin:execute <bead>`. It is not an item, because a scheduled run would branch it from the base, and the code it is about may exist only on the epic's branch.
5. The parent is any other epic that is not a container: `child of <epic>, which needs <command>`, with the command of its first missing gate: `/gin:discuss <epic>`, `/gin:plan`, or `/gin:orchestrate`.
6. `has no description or acceptance criteria`.

### Queue

A queued child whose parent is no longer a container goes to `stale` in `show`, with the reason above, and is never run. The queue stays two labels, and no JSON key changes.

### Reviews and waivers

`gin reviewer record --task-id <bead>` without `--workflow-id`, and `gin task close <bead> --waive-review`, write to the workflow of the latest `orchestration.ready` event whose epic is the bead or its parent. Without such an event they write to the parent, or to the bead when it has no parent, as today. `--workflow-id` still wins.

## User Stories

### US-1: Queue small work grouped under an epic
As the maintainer, I want to queue the child beads of an epic that only groups work, so that audit findings and follow-ups run unattended without losing their grouping.

Acceptance criteria:
- `gin schedule list` shows a described, ready child of an epic without labels, gates, or tracks under "Unattended", and `gin schedule add` queues it.
- `gin schedule show` lists the queued child in `order`, and `gin schedule goal` names it with `/gin:execute --scheduled <bead>`.
- The parent is under "Waiting" with `groups 2 open bead(s): queue them, not the epic` when it has two open children, and still is after `gin state --workflow-id <epic>`.
- A child of an epic labelled `roadmap`, `kind:capability`, or `workflow:<id>` is in no group of `list`.
- A child of an epic with a recorded gate is in no group, whether the gate is in the event log or in the `gates` metadata.
- A child without a track marker is in no group when a sibling has a `Plan: <path>, Track <N>` line, a `track:` label, or a `lane:` label.
- A child labelled `human-gate` is under "Needs you", and one with an unanswered `[gin question]` is too.
- A child whose parent is blocked by an open bead is under "Waiting", and the reason names that bead.
- A queued child is under `stale` in `gin schedule show` once its parent has a confirmed spec, and `gin schedule goal` does not name it.

### US-2: Learn why a bead was refused
As the maintainer, I want `gin schedule add` to name the reason for each refused bead, so that I know what to do with it.

Acceptance criteria:
- A `prep` bead is refused with `labelled prep`, and a `roadmap` bead that is not an epic with `labelled roadmap`.
- A track of an orchestrated epic is refused with `child of <epic>: queue the epic`.
- A child of an orchestrated epic without a track marker is refused with `child of <epic>, but not in its plan; run /gin:execute <bead>`.
- A child of an epic that has no confirmed spec and is labelled `kind:capability` is refused with `child of <epic>, which needs /gin:discuss <epic>`.
- A child of a closed epic that had a workflow is refused with `child of <epic>, which is closed; run /gin:execute <bead>`.
- A child of a task is refused with `child of <task>, which is not an epic`.
- A bead without a description or acceptance criteria is refused with `has no description or acceptance criteria`.
- No refusal prints `not an item the schedule can run`; the accepted ids of the same call are still queued, and the exit code is 1.

### US-3: Keep a child's records with the child
As the maintainer, I want a child that runs as its own epic to keep its own review records, so that its container is not taken for an epic with a workflow.

Acceptance criteria:
- After `gin record orchestration-ready --workflow-id <child> --epic <child>`, `gin reviewer record --task-id <child>` prints `"workflow_id": "<child>"`.
- After the same record, `gin task close <child> --waive-review` with the review ledger on writes the waiver to the workflow `<child>`.
- For a track of an orchestrated epic, both still write to the epic's workflow.

## Errors and compatibility

- No new command, flag, label, or JSON key. The `reason` texts of refused children and of containers change.
- `list` returns more items than before in `unattended`, `needs_you`, and `waiting`: the children of containers.
- `add`, `show`, and `goal` read the gates of the parents they need from the event log and the bead rows already loaded, so the number of tracker calls does not grow with the number of parents.
- Reviews and waivers already written to a parent's workflow stay there.
- The markdown task backend is refused as before.

## Testing

- Unit tests in `tests/workflow_core/test_schedule.py`: each container condition alone, each refusal reason, the reason and count of a container, a blocked parent in `classify` and `show`, and a parent that stops being a container.
- CLI tests on Beads in `tests/workflow_core/test_schedule_cli.py`: `list`, `add`, `show`, and `goal` for a container with two children, and a container after `gin state`.
- Tests of `gin reviewer record` and `--waive-review` for a child as its own epic and for a track.
- `gin docs check` passes. `docs/reference/cli.md` describes the container rule and the reasons; `docs/changelog.md` lists the changes; the 2026-12-08 schedule spec points to this one at its "has no parent" rule.
- `skills/schedule/SKILL.md` changes only if its text contradicts the rule; `test_token_budget` passes.

## Assumptions and risks

- An epic for a feature that has no label and was never discussed looks like a container, so its described children are suggested. `/gin:schedule` asks before it queues anything, and `/gin:discuss` gives the epic a `kind:` label, which ends the case.
- Only the direct parent is judged. An epic under a container is an epic item as before.
- The bug bead `gin-workflow-6cza` is the intake record of the same issue under this epic. It is not a track, and it is closed when this epic ships.

## Open Technical Questions
