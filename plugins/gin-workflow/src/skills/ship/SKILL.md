---
name: ship
description: Present integration options for completed work, run the approved one, and close out beads and ledgers.
---

## Before you start
1. If `.agent-workflow/generated/effective-config.yaml` does not exist in the main checkout (the parent of `git rev-parse --path-format=absolute --git-common-dir`; linked worktrees have none), stop: tell the user to run `/setup` once and do nothing else. (`capabilities: {}` is a valid config.)
2. Read [references/stage-contract.md](../../references/stage-contract.md) now: it defines the gate CLI, valid evidence, approval, and git rules this stage relies on.

# Ship

Check → confirm reviews → reconcile knowledge → present options → run the approved `gin ship` command → hand off.

## Steps

1. Run `gin ship check --workflow-id <id>` once. Show each `warn` line and a failure as printed, and stop on a failure. A `skipped` `qa` step means: tell the user the QA check was skipped (the `qa-track` skill, Ship check, covers a failed one). With `project.layout: sdd`, the check also lints and traces the change (the `sdd` skill). With `project.team.enabled`, ship delivers one lane, so add `--lane <name>` when no lane branch is checked out (the `team` skill).
2. Confirm that each track's review is approved or waived; the CLI cannot read this with `project.review_ledger` off. Send a track that is neither back to `/gin:review`.
3. Before the options, reconcile knowledge per `learn` and commit the records on the feature branch; a commit after approval may touch only `.planning/specs/`, `.planning/reviews/`, `.planning/knowledge/`, and the SDD spec dirs.
4. Present exactly the options that `gin ship check` printed under `options`, without extra explanation:
   - Named branch: `1. Merge back to <base> locally` · `2. Push and create a Pull Request` · `3. Keep the branch as-is` · `4. Discard this work`
   - Detached HEAD (externally managed): `1. Push as new branch and create a PR` · `2. Keep as-is` · `3. Discard`
5. Get approval of the chosen option (stage-contract Approvals), then run it with the same `--workflow-id`, `--lane`, and `--base` as the check. `--actor <id>` goes only on `merge` and `close` of a standalone bead. `merge` and `pr` can take a long time: run them with the harness's long timeout or in the background.
   - To merge, run `gin ship merge`.
   - To open a pull request, run `gin ship pr`; on a detached HEAD add `--branch <name>`. Under a `team.approvals.ship` policy, ask the listed role to approve the latest commit of the pull request (`gin team check --gate ship <pr-url>`); once every lane has merged, close the epic with `gin team complete <epic>` (the `team` skill).
   - Once the pull request has merged on the host, run `gin ship close`; add `--evidence <pr-url>` after a squash merge. In a workspace, `--evidence` takes `<repo>:<merge commit>` for each repository and `parent:<merge commit>`; in team mode, add `--lane <name>`.
   - To keep, run `gin ship keep`.
   - To discard, run `gin ship discard`, which lists what it deletes; show the list, and only after the user typed the word `discard`, run `gin ship discard --confirm discard`.
6. On exit 1, report the `cause:`, `done:`, and `next:` lines as printed, and do not retry. A failed suite goes to the `debugging` skill. A change after approval needs the last approved track reopened (`gin task reopen`) and reviewed again. A base that cannot fast-forward and a merge conflict go to the user: never rebase the base. On exit 2, report `error:` and `next:`, and never run a refused command again. When `next:` names a missing flag, ask the user (never guess): the base branch for `--base <branch>`, or an actor for `--actor <id>` on `merge` or `close`; then run the same command again with that flag, and keep `--base` on every later `gin ship` command. `merge` and `discard` under a ship policy exit 1 with `choose the pr or keep option`; in a workspace they exit 2 with the commands to run in `next:`. Run the commands of a refused `discard` only after you showed them as what they delete and the user typed the word `discard`; run the commands of a refused `merge` only with the user's approval.
7. If this repository is itself a plugin/marketplace source installed elsewhere on this host (as the gin-workflow repository is), refresh each platform's installed snapshot (see `docs/reference/troubleshooting.md`).
8. Handoff: list `gin task ready --exclude-label prep` tasks grouped by dependency readiness and non-overlapping file scope, mark which can run in parallel, then the dependent epics that received a `[gin ship]` comment, and the `/steward` line when `gin ship pr` printed it, and end with `Next: /clear, then /gin:execute <id-1> <id-2>`.

## Exit

Return `shipped`. Do not start another lifecycle stage.
