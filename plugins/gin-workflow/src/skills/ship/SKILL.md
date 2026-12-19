---
name: ship
description: Present integration options for completed work, run the approved one, and close out beads and ledgers.
effort: low
allowed-tools: Bash(gin stage *)
---

!`gin stage ship || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage ship` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Ship

Check → confirm reviews → reconcile knowledge → present options → run the approved `gin ship` command → hand off.

## Steps

1. Run `gin ship check --workflow-id <id>` once. Show each `warn` line and a failure as printed, and stop on a failure. A `skipped` `qa` step means: tell the user the QA check was skipped; a `warn` one lists missing or stale cases that `project.qa_check: warn` lets through (the `qa-track` skill, Ship check, covers a failed one). A `parity` line lists what the parity proof does not show; `project.parity_proof` (`off`, `warn`, `block`) decides whether it stops the ship.
2. Confirm that each track's review is approved or waived; the CLI cannot read this with `project.review_ledger` off. Send a track that is neither back to `/gin:review`. When the `branch review` step fails, do step 3 first, then follow its `next:` line: `gin:code-reviewer` reviews the branch diff as the `review` skill's reviewer, and `gin reviewer record --branch` records its two verdicts. On `changes requested`, reopen the track that owns the finding (`gin task reopen`) and fix it there.
3. Before the options, reconcile knowledge per `learn` and commit the records on the feature branch; a commit after approval may touch only `.planning/specs/`, `.planning/reviews/`, and `.planning/knowledge/`.
4. Present exactly the options that `gin ship check` printed under `options`, without extra explanation:
   - Named branch: `1. Merge back to <base> locally` · `2. Push and create a Pull Request` · `3. Keep the branch as-is` · `4. Discard this work`
   - Detached HEAD (externally managed): `1. Push as new branch and create a PR` · `2. Keep as-is` · `3. Discard`
5. Get approval of the chosen option (the brief's Approvals), then run it with the same `--workflow-id` and `--base` as the check. `--actor <id>` goes only on `merge` and `close` of a standalone bead. `merge` and `pr` can take a long time: run them with the harness's long timeout or in the background.
   - To merge, run `gin ship merge`.
   - To open a pull request, run `gin ship pr`; on a detached HEAD add `--branch <name>`.
   - Once the pull request has merged on the host, run `gin ship close`; add `--evidence <pr-url>` after a squash merge.
   - To keep, run `gin ship keep`.
   - To discard, run `gin ship discard`, which lists what it deletes; show the list, and only after the user typed the word `discard`, run `gin ship discard --confirm discard`.
6. On exit 1, report the `cause:`, `done:`, and `next:` lines as printed, and do not retry. A failed suite goes to the `debugging` skill. A change after approval needs the last approved track reopened (`gin task reopen`) and reviewed again. A base that cannot fast-forward and a merge conflict go to the user: never rebase the base. On exit 2, report `error:` and `next:`, and never run a refused command again. When `next:` names a missing flag, ask the user (never guess): the base branch for `--base <branch>`, or an actor for `--actor <id>` on `merge` or `close`; then run the same command again with that flag, and keep `--base` on every later `gin ship` command.
7. If this repository is itself a plugin/marketplace source installed elsewhere on this host (as the gin-workflow repository is), refresh each platform's installed snapshot (see `docs/reference/troubleshooting.md`).
8. Handoff: list `gin task ready --exclude-label prep` tasks grouped by dependency readiness and non-overlapping file scope, mark which can run in parallel, then the dependent epics that received a `[gin ship]` comment, and the `/steward` line when `gin ship pr` printed it, and end with `Next: /clear, then /gin:execute <id-1> <id-2>`.

## Exit

Return `shipped`. Do not start another lifecycle stage.
