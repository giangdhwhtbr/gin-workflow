# Ship several finished workflows with one approval

Epic: gin-workflow-98du
Kind: capability
Points: 5 (4 user stories, 24 acceptance criteria: one `gin ship batch` subcommand group over the existing merge steps, a trial merge with one test run, a ship skill change, and one feature-branch defect fix; smaller than gin-workflow-cli-ship = 8, larger than gin-workflow-o9ts = 3)
Status: draft for user review.

## Goal and scope

After a scheduled run, the maintainer ships every finished workflow with one approval instead of one `/gin:ship <id>` and one `/clear` per item, and ship never merges the branch of another workflow.

Today `gin ship` takes one `--workflow-id` (`plugins/gin-workflow/src/scripts/workflow_core/ship.py:2439`), and the ship skill runs one check, one option, and one command (`plugins/gin-workflow/src/skills/ship/SKILL.md:18-29`). A scheduled run ends with one `/gin:ship` line per finished epic (`plugins/gin-workflow/src/skills/execute/scheduled.md:14`, `plugins/gin-workflow/src/scripts/workflow_core/schedule.py:214`). The schedule leaves ship to the user on purpose (`.planning/specs/2026-12-08-schedule-queue-design.md:32`), because a merge into the base needs the user's approval (`plugins/gin-workflow/src/references/stage-contract.md`, Approvals). So the batch belongs to ship, not to the schedule. `gin-workflow-schedule-pr` covers the other route, a pull request opened by the run, and leaves merging out.

In scope:

- `/gin:ship <id> <id> ...`, and `/gin:ship` without ids, which lists the finished workflows to choose from.
- `gin ship batch list`, `gin ship batch check`, and `gin ship batch merge`.
- A trial merge of all the feature branches and one run of the test suite on it, before the base changes.
- The merges in the given order. The first failure stops the batch and names what was merged and what was not.
- The feature branch of a standalone bead is no longer taken from the current checkout (defect below).
- The summary of a scheduled run names one `/gin:ship <id-1> <id-2> ...` line for its finished items.

Out of scope:

- The pull request, keep, and discard options in a batch (decision 1).
- A batch in a workspace or in team mode (decision 2).
- Rolling back merges that landed before a failure: ship rolls nothing back today (`docs/reference/cli.md:862`).
- Changing what `gin ship merge` does for one workflow, except the defect fix and the batch's `evidence` step.
- Running the batch from the schedule without the user.

### Defect: the feature branch of a standalone bead

On 2026-12-27 `gin ship check --workflow-id gin-workflow-rxpz`, run by mistake in the worktree of `gin-workflow-10c9`, exited 0 with `branch feat/schedule-container-children` and `pull request: none for feat/schedule-container-children`. The branch of the bead was `feat/gin-workflow-rxpz`. `gin ship merge` there was not run.

Cause: a standalone bead records `orchestration-ready --evidence <bead>` (`docs/concepts/lifecycle.md:34`), which names no branch, so `feature_branch.recorded_branch` returns "" (`plugins/gin-workflow/src/scripts/workflow_core/feature_branch.py:28-37`). A standalone bead has no plan, so `planned_branch` is "" too. `resolve_context` then takes the topic from the current branch when it starts with `feat/` (`ship.py:174`), and `feature_branch.choose` returns that topic branch before it considers `feat/<bead>` (`feature_branch.py:61-68`). `_feature` (`ship.py:999-1007`) gives it to `_on_feature` (`ship.py:1134-1148`), which accepts HEAD as the feature branch, so `merge` would merge the other workflow's branch and close the bead without its fix. `_track_worktrees` takes the same topic (`ship.py:813`). `close` already refuses a topic taken from the current branch (`_known_feature`, `ship.py:1838-1844`); `check`, `merge`, `pr`, and `discard` do not.

An orchestrated epic is not affected the same way: `gin orchestrate` records `<beads>; <worktrees>; <branch>` (`plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py:858`), and the recorded branch wins in `choose`.

## Requirements

### Decisions

1. **Options in a batch (to confirm, question 1).** A batch merges locally. An item for which `gin ship check` offers no `merge` option (a detached HEAD, or a `team.approvals.ship` policy, `ship.py:935-945`) is refused from the batch, named with `/gin:ship <id>`.
2. **Workspace and team mode (to confirm, question 2).** `gin ship batch check` and `merge` exit 2 in a workspace and in team mode, with `next: /gin:ship <id> for each workflow`. `gin ship merge` is already refused in team mode in a workspace (`ship.py:2392-2394`) and replaced by `ship_policy` under a ship policy (`ship.py:2424-2425`).
3. **Command shape (to confirm, question 3).** `/gin:ship <id> <id> ...` ships the named workflows as one batch. `/gin:ship` without ids and without a workflow in the brief runs `gin ship batch list`: with one finished workflow it ships that one as today; with two or more it lists them and asks which to ship. `/gin:ship <id>` with one id is unchanged.
4. **Standalone feature branch.** For a standalone bead whose workflow recorded no branch, the feature branch is `feat/<bead>`, whatever the current branch is. The topic taken from the current branch (`ship.py:174`) no longer applies to it.
5. **One test run.** In `gin ship batch merge`, each item's own `evidence` step reports `ok` with `covered by the batch trial <tree>` instead of running the checks again. The trial tested the tree that lands; the commits written after it (`integrate`, `archive`, `ledger cleanup`) add only the track branches the trial already merged and files under `.planning/`.

### The finished workflows

A workflow is **finished** when it has an `orchestration.ready` event in the event log of the main checkout, `gin state` reports `implementation_complete` met, and `shipped` not met. `gin state` already counts a standalone bead as shipped only with a `delivery.shipped` event (`plugins/gin-workflow/src/scripts/workflow_core/lifecycle_cli.py:158-165`). The closed-epic rule of the `gin prime` card (`plugins/gin-workflow/src/scripts/workflow_core/prime.py:165-180`) is not used, because it takes a closed standalone bead for shipped.

`gin ship batch list [--format text|json]` prints one row per finished workflow, the oldest `orchestration.ready` first: workflow id, epic, title, feature branch, the checkout that has the feature branch checked out (or `none`), and base. It writes nothing. An unavailable tracker exits 2, as `gin ship` does.

### Feature branch and checkout of an item

The feature branch of an item is resolved without the current checkout: the lane branch is not used (decision 2); then the recorded branch, the plan's `feat/<topic>`, or for a standalone bead `feat/<bead>` (decision 4). An item with none of them is refused with `cause: the feature branch of <id> is unknown`.

The checkout of an item is the worktree, from `git worktree list --porcelain` of the main checkout, whose branch is the feature branch. An item whose feature branch does not exist, or is checked out nowhere, is refused with `next:` naming `git worktree add <path> <branch>`.

### The defect fix for single ship

When the workflow is a standalone bead, recorded no branch, and HEAD is on a branch other than `feat/<bead>` and other than the base:

- `check`, `merge`, `pr`, and `discard` fail the `branch` step with `cause: <subcommand> runs on feat/<bead>`, and `next:` names `run gin ship <subcommand> from <checkout>` when a worktree has `feat/<bead>` checked out, else `git checkout feat/<bead>`.
- `check` fails that step; today it has no `branch` step, so `check` gets one, first, for this case only. Every other case of `check` is unchanged.
- Nothing is written before the refusal.

### `gin ship batch check`

`gin ship batch check --workflow-id <id> [--workflow-id <id> ...] [--base <branch>] [--format text|json]` writes no commit, bead, event, or file outside a temporary worktree it removes before it exits. It runs, and stops at the first failure:

1. `items`: each id given once (a repeated id exits 2), each finished, each with a feature branch and a checkout. Fewer than two ids exit 2 with `next: gin ship check --workflow-id <id>`.
2. `base`: every item resolves the same base, as `gin ship` resolves it (`ship.py:124-136`), or the given `--base`. Two bases exit 2 and name each item's base.
3. `checks`: `gin ship check --workflow-id <id>` of each item in its own checkout, in order. Each item's step lines are printed under its id. A failed item stops the batch and is named with its `cause:` and `next:`. An item whose options lack `merge` fails here (decision 1).
4. `trial`: a detached worktree at the tip of the base, under `.planning/worktrees/`, where each item's feature branch is merged in order, followed by that item's unmerged track branches (`track_branches`, `ship.py:841-848`). A conflict names the item, the branch, the items merged before it, and the conflicting files.
5. `trial checks`: one run of the verify commands that `gin evidence run` runs (`docs/reference/cli.md:466`), in the trial worktree. With `verify.run_at: host` it is `skipped` with `verify.run_at is host`, and the trial proves only that the branches merge. A failure prints the output of the checks on stderr and names the trial tree.
6. The trial worktree is removed, on success and on failure.

### `gin ship batch merge`

`gin ship batch merge --workflow-id <id> [--workflow-id <id> ...] [--base <branch>] [--actor <id>] [--format text|json]` runs every step of `batch check` first; a failure there changes nothing. Then, for each item in order, it runs the steps of `gin ship merge --workflow-id <id>` in the item's checkout, with the `evidence` step of decision 5. `--actor` is passed to each standalone bead, as on `gin ship merge`; a standalone item without an actor and with an empty `git config user.email` exits 2 before anything changes (`ship.py:2410-2412`).

The first item whose merge fails stops the batch. The report names each item as `merged <merge commit>`, `failed` with the failing step's `cause:` and `next:`, or `not merged`. The items already merged stay merged. A second run with the same ids reports each merged item as `already done`, through the existing rule that a step finds the merge done (`ship.py:1122-1131`), and goes on with the rest. The trial runs again on the second run, from the new base tip.

Exit codes: 0 every item merged; 1 a step failed; 2 a problem to fix before the batch can run, as for `gin ship`.

### The ship skill

- `/gin:ship` takes one or more workflow ids (decision 3).
- With several ids: run `gin ship batch check` once, and show warnings and a failure as printed. Do the review confirmation and the knowledge records of steps 2 and 3 of the skill for each item, on its own feature branch.
- One approval names every item with its feature branch, its base, and the option `merge`, in the order they merge. After approval, run `gin ship batch merge` with the same ids, `--base`, and `--actor`, with the long timeout.
- On exit 1, report the per-item lines as printed and do not retry. The handoff lists each item's merge commit.

### Scheduled run summary

`scheduled.md` step 8 adds one line after the per-item lines when two or more finished items are epics or standalone beads: `Ship them: /gin:ship <id-1> <id-2> ...`.

## User Stories

### US-1: Ship several finished workflows after one approval
As the maintainer, I want to ship every finished workflow of a scheduled run with one approval, so that I do not run one ship and one `/clear` per item.

Acceptance criteria:
- `/gin:ship a b` shows one approval that lists `a` and `b`, each with its feature branch, base, and `merge`, in merge order.
- After that approval, `gin ship batch merge --workflow-id a --workflow-id b` merges `a`, then `b`, into the base, and the base log shows both merge commits in that order.
- The handoff lists the merge commit of each item, and both epics are closed.
- A standalone bead in the batch gets `shipped` recorded with its merge commit, with `--actor` or `git config user.email`.
- The verify commands run once for the batch; each item's `evidence` line reads `covered by the batch trial <tree>`.
- `/gin:ship a` with one id behaves as today.

### US-2: Choose from the finished workflows
As the maintainer, I want `/gin:ship` without ids to show the finished workflows, so that I do not copy ids from the schedule output.

Acceptance criteria:
- `gin ship batch list` prints a workflow whose tracks are all closed and whose epic is open, with its feature branch and checkout.
- It prints a closed standalone bead without a `delivery.shipped` event, and leaves out one with that event.
- It leaves out a workflow with an open track and a workflow whose epic is closed.
- `/gin:ship` with two finished workflows asks which to ship; with one it ships that one as today.
- The summary of a scheduled run with two finished items ends with `Ship them: /gin:ship <id-1> <id-2>`.

### US-3: Change nothing when the batch would break the base
As the maintainer, I want the batch to prove that all the branches merge and pass the tests together before the base changes, so that a failure leaves the base as it was.

Acceptance criteria:
- Two branches that each merge alone but conflict with each other make `batch merge` exit 1 at `trial`, naming both items and the conflicting files, and the base keeps its commit.
- A test that fails only on the union of two branches makes `batch merge` exit 1 at `trial checks`, and the base keeps its commit.
- An item whose `gin ship check` fails stops the batch at `checks` with that item's `cause:` and `next:`, and no item is merged.
- Items with two different bases exit 2 and name each base.
- An item whose feature branch is checked out nowhere exits 2 with a `git worktree add` line.
- No worktree is left under `.planning/worktrees/` from the trial after success or failure.
- With `verify.run_at: host`, `trial checks` is `skipped` and the batch still stops on a trial conflict.
- In team mode, or in a workspace, `batch check` exits 2 with `next: /gin:ship <id> for each workflow`.

### US-4: Know where a batch stopped, and never merge the wrong branch
As the maintainer, I want a stopped batch to name what was merged and what was not, and ship to refuse the checkout of another workflow, so that no bead closes without its own fix.

Acceptance criteria:
- When the second of three merges fails, the report lists the first as `merged <commit>`, the second as `failed` with its `cause:` and `next:`, and the third as `not merged`; the exit code is 1.
- A second run with the same ids reports the first item as `already done` and merges the others.
- `gin ship check --workflow-id <bead>` for a standalone bead, run in a checkout on another `feat/<topic>` branch, exits 1 at `branch` with `cause: check runs on feat/<bead>` and names the checkout of `feat/<bead>`.
- `gin ship merge` in the same case exits 1 at `branch`, the base keeps its commit, and the bead stays open.
- `gin ship check` for an orchestrated epic run from its own checkout prints the same steps as before.

## Errors and compatibility

- New: the `gin ship batch` subcommands, their JSON (`status`, `subcommand`, `items` with `workflow_id`, `branch`, `checkout`, `status`, `merge_commit`, `steps`; `done`), and a `branch` step at the start of `gin ship check` for the standalone case only.
- `gin ship check`, `merge`, `pr`, and `discard` of a standalone bead run in a checkout on another `feat/` branch now fail where they passed. That passing was the defect.
- The JSON of `gin ship` for one workflow does not change.
- With the markdown task backend, `batch list` reads `gin state` as `gin ship` does; nothing is Beads-only.
- A trial worktree left by a killed run is under `.planning/worktrees/ship-batch-trial-*`; the next batch removes it before it starts.

## Testing

- CLI tests in `tests/workflow_core/test_ship_cli.py`, in throwaway repositories: two epics merged in order; a conflict between two branches at `trial`; a failure only on the union at `trial checks`; a failed item check; two bases; a missing checkout; a failure at the second of three merges, then a second run; the `evidence` line of decision 5; the trial worktree removed after success and after failure.
- Tests of the defect: a standalone bead's `check`, `merge`, `pr`, and `discard` from another `feat/` checkout refused with nothing written; from its own `feat/<bead>` checkout unchanged; an orchestrated epic unchanged.
- Tests of `batch list`: an epic with closed tracks, a closed standalone bead with and without `delivery.shipped`, a workflow with an open track.
- Mode tests in `tests/workflow_core/test_ship_modes.py`: team mode and a workspace exit 2.
- `gin docs check` passes; `docs/reference/cli.md` documents `gin ship batch` and the `branch` step; the ship skill and `scheduled.md` describe the batch; `docs/changelog.md` lists the changes.

## Assumptions and risks

- The fix of decision 4 is limited to standalone beads, as the epic proposes. An epic orchestrated by an older gin without a recorded branch and without a plan `Branch` line keeps taking its topic from the current branch.
- The merge order is the order of the ids; `batch list` suggests the oldest `orchestration.ready` first.
- Each item keeps its own `gin ship merge` checks; only the `evidence` step is replaced, so a batch of N items reads the tracker N times, as N single ships do.
- The base moves between merges: each item's `base` step fast-forwards it, and its `merge` merges onto the previous item's merge commit, which is the tree the trial tested up to that item.
- The review confirmation and knowledge records stay per item and are done by the skill before the approval, as in single ship.
- Risk: a long batch holds the main checkout on the base for its whole run; a user who edits it meanwhile makes `clean tree` of the next item fail, which stops the batch as any failure does.

## Open Technical Questions
- TQ-1: For a standalone bead whose workflow recorded no branch, which current branches do `check`, `merge`, `pr`, and `discard` refuse? The defect section and decision 4 say any branch other than `feat/<bead>` and the base; Errors and compatibility says only another `feat/` branch. Today `merge` ships a standalone bead from a non-`feat/` branch such as `fix/typo` (`tests/workflow_core/test_ship_cli.py:2178-2186`), while `close` already refuses it (`tests/workflow_core/test_ship_cli.py:2519-2527`). Options: (1) refuse every branch other than `feat/<bead>` and the base, as decision 4 says, so `merge` and `close` agree (recommended); (2) refuse only another `feat/` branch, so a standalone bead on `fix/typo` still ships from it.
  Decision: option 1: refuse every branch other than `feat/<bead>` and the base, as decision 4 says, so `merge` and `close` agree.
