# Branch review after the feature branch is merged

Epic: gin-workflow-o9ts
Kind: technical
Points: 3 (2 commands, 1 shared feature branch lookup, 1 new flag, 1 merge range, about 6 files; same size as gin-workflow-60uw = 3)
Status: confirmed by the user 2026-12-25.

## Goal and scope

Fixes issue #69. Once `feat/<topic>` is merged into the base and `gin ship check` runs from another branch, for example `chore/<x>`, the `next:` line of the `branch review` step cannot be followed:

- D1: `gin reviewer record --branch` records the HEAD of the current checkout (`reviewer.py:252-253`), while the step compares with the tip of the workflow's feature branch (`ship.py:792-807`). The recorded review never matches.
- D2: `next:` names `<base>...<feature>`, which is empty once the base holds the feature tip.
- D3: `next:` cites `gin reviewer` with the weakest model at effort `low`, which returns `mode: self_check`, and then asks for `record --branch --mode independent`. That route also diffs the HEAD of the current checkout, not the feature branch.

Goal: the commands `next:` prints, run as printed from any branch, end in a passing `branch review` step when the review approves.

Decisions of the user (2026-12-25):

- The step stays `failed` after the merge until an approved branch review exists; only `next:` changes.
- `record --branch` records the tip of the feature branch, instead of refusing on another branch.
- `gin reviewer` gets a `--branch` scope, instead of a stronger suggested model.

In scope: the `branch review` step of `gin ship check`, `gin reviewer`, `gin reviewer record --branch`, their tests, `docs/reference/cli.md`, and the `ship` skill where its wording no longer fits. The changelog entry is written at the next release, as for the other fixes since 3.6.2.

Out of scope:

- `gin ship merge` and `gin ship close`: `merge` keeps treating the step as already done once the base holds the feature branch, and `close` keeps not running it.
- A deleted feature branch: the step keeps failing with `feature branch <name> does not exist`.
- `--task-id` reviews and team mode, where a person reviews the pull request.

## Approach

1. **One feature branch lookup.** `ship check`, `gin reviewer --branch`, and `gin reviewer record --branch` find the branch with one shared function, in the order `ship.py:_feature` uses today outside team mode: the branch of the workflow's latest `orchestration.ready` evidence; else the plan's `Branch` when it is `feat/<topic>`; else the current branch, or `feat/<bead>` for a standalone bead when the current branch is the base. The function lives outside `ship.py`, because `ship.py` imports `reviewer.py`. The tip is read with `git rev-parse` in the checkout the command runs in, so the branch needs no checkout of its own and a workspace child reads its own branch.
2. **`gin reviewer record --branch`.** Without `--worktree`, `head` is the tip of the feature branch. A feature branch that does not exist in that checkout exits 2 and writes nothing. An explicit `--worktree` still records the HEAD of that worktree. On a detached HEAD with no feature branch known, it records HEAD as today. The workflow is found as today: `--workflow-id`, else from the current branch, else exit 2. In team mode it records HEAD as today.
3. **`gin reviewer --branch [--workflow-id ID]`.** It diffs `<base>...<feature tip>` and always returns `mode: independent`. The workflow and the feature branch are found as in `record --branch`, with the same refusals. `--branch` with `--task-id` or `--worktree` exits 2. The model rule does not change: a diff with more than documentation still raises the weakest model to the next one. Without `--branch` the command behaves as today.
4. **The range in `next:`.** The step picks the start of the range from how the base holds the feature tip:

   | Feature tip | Range |
   |---|---|
   | Not in the base: not merged, or a squash or rebase merge | `<base>...<feature>`, as today |
   | In the base through a merge commit | `<first parent of the merge commit>...<feature>` |
   | In the base through a fast-forward | `<commit before the feature>...<feature>`, a placeholder the reader fills in |

   The merge commit is the first commit on the base's first-parent line that contains the tip. The first parent is printed as a commit id, not as `<merge>^1`, because `^` is an escape character in the Windows command prompt.
5. **The commands in `next:`.** The route becomes `gin reviewer --branch --base <start of the range> --workflow-id <id> --implementer ... --model ... [--effort low] --json`. `gin reviewer record --branch ...` and the rerun of `gin ship check` stay as they are. Status, `cause:`, and the match by commit do not change.

## Risks and rollback

- `record --branch` reads the tip when it runs, so a commit added to the feature branch between the review and the record counts as reviewed. Accepted; `ship check` still asks again for any later commit.
- A feature branch merged through several pull requests gets the range of the last merge only, so the earlier ones are not named. Accepted.
- A script that relied on `record --branch` recording the HEAD of another branch now records the feature tip. `--worktree` keeps the old result.
- Rollback: revert the commits. Event and configuration formats do not change.

## Testing

- `tests/workflow_core/test_ship_cli.py`, `TestBranchReview`:
  - The case of issue #69: merge the feature with a merge commit, commit on `chore/<x>`, and run `ship check`. Its `next:` names the first parent of the merge. Run the route and the record command it prints: the route gives `mode: independent`, and the next `ship check` passes the step.
  - A squash merge keeps `<base>...<feature>`; a fast-forward prints the placeholder; an unmerged feature keeps today's range.
- `tests/workflow_core/test_reviewer.py`:
  - `record --branch` from another branch records the feature tip, found through the `orchestration.ready` evidence and through the plan's `Branch`.
  - An explicit `--worktree` wins. A missing feature branch exits 2 and writes no event. Team mode records HEAD.
  - `gin reviewer --branch` returns `independent` for the weakest model at effort `low` and for a diff of documentation only, and diffs the feature range from another branch. `--branch` with `--task-id` or `--worktree` exits 2.
  - The workspace child case of #61 still passes.
- The full suite, `python3 -m pytest -n auto`, passes.

## Open Technical Questions
