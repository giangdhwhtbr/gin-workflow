---
name: ship
description: Present integration options for completed work, run the approved one, and close out beads and ledgers.
effort: low
allowed-tools: Bash(gin stage *)
---

!`gin stage ship || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage ship` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Ship

This ends with the user's chosen option run by one `gin ship` command, after checks, reviews, and knowledge records.

## Steps

1. Run `gin ship check --workflow-id <id>` once. With several ids, run `gin ship batch check --workflow-id <id> ...` once instead. With no id and no workflow in the brief, run `gin ship batch list`: one row ships as above; with two or more, list them and ask which to ship. Show each `warn` line and a failure as printed, and stop on a failure. A `skipped` `qa` step means: tell the user the QA check was skipped; a `warn` one lists missing or stale cases that `project.qa_check: warn` lets through (for a failed one, the "Ship check" section of the `qa-track` skill's `session.md`). A `parity` line lists what the parity proof does not show; `project.parity_proof` (`off`, `warn`, `block`) decides whether it stops the ship.
2. Confirm that each track's review is approved or waived; the CLI cannot read this with `project.review_ledger` off. Send a track that is neither back to `/gin:review`. When the `branch review` step fails, do step 3 first, then follow its `next:` line: `gin:code-reviewer` reviews the branch diff, and `gin reviewer record --branch` records its two verdicts. On `changes requested`, reopen the track that owns the finding (`gin task reopen`) and fix it there.
With several ids, steps 2 and 3 run for each item on its own feature branch, before the approval.
3. Before the options, reconcile knowledge per `learn` and commit the records on the feature branch; a commit after approval may touch only `.planning/specs/`, `.planning/reviews/`, and `.planning/knowledge/`.
4. With several ids, ask one approval that names every item with its feature branch and base, in merge order, and offers only the option `merge`. Otherwise present exactly the options that `gin ship check` printed under `options`, without extra explanation:
   - Named branch: `1. Merge back to <base> locally` · `2. Push and create a Pull Request` · `3. Keep the branch as-is` · `4. Discard this work`
   - Detached HEAD (externally managed): `1. Push as new branch and create a PR` · `2. Keep as-is` · `3. Discard`
5. Get approval of the chosen option (the brief's Approvals), then run it with the same `--workflow-id` and `--base` as the check. `--actor <id>` goes only on `merge` and `close` of a standalone bead. `merge` and `pr` can take a long time: run them with the harness's long timeout or in the background.
   - To merge, run `gin ship merge`; with several ids, run `gin ship batch merge` with the same ids, `--base`, and `--actor`, using the long timeout.
   - To open a pull request, run `gin ship pr`; on a detached HEAD add `--branch <name>`.
   - Once the pull request has merged on the host, run `gin ship close`; add `--evidence <pr-url>` after a squash merge.
   - To keep, run `gin ship keep`.
   - To discard, run `gin ship discard`, which lists what it deletes; show the list, and only after the user typed the word `discard`, run `gin ship discard --confirm discard`.
6. On exit 1, with several ids report each item's report line as printed and do not retry; otherwise report the `cause:`, `done:`, and `next:` lines as printed, and do not retry. A failed suite goes to the `debugging` skill. A change after approval needs the last approved track reopened (`gin task reopen`) and reviewed again. A base that cannot fast-forward and a merge conflict go to the user: never rebase the base. On exit 2, report `error:` and `next:`, and never run a refused command again. When `next:` names a missing flag, ask the user (never guess) for the base branch (`--base <branch>`) or the actor (`--actor <id>`, on `merge` or `close`), run the same command again with it, and keep `--base` on every later `gin ship` command.
7. If this repository is itself a plugin/marketplace source installed elsewhere on this host, refresh each platform's installed snapshot (see `docs/reference/troubleshooting.md`).
8. Handoff: list `gin task ready --exclude-label prep` tasks grouped by dependency readiness and non-overlapping file scope, mark which can run in parallel, each item's merge commit when several ids merged, then the dependent epics that received a `[gin ship]` comment, and the `/steward` line when `gin ship pr` printed it.
9. Schedule suggestion: on `claude` with Beads, run `gin schedule list --format json`. When `unattended` has items, name them and suggest `/gin:schedule`, which queues and runs them. When `queued` has items, name them and suggest `gin schedule goal`, which prints the line that resumes them. With neither, suggest nothing; when the command fails, say so in one line and go on. Only suggest: never queue or start an item here. Then, unless the `gin` skill invoked this stage, end with `Next: /clear, then /gin:execute <id-1> <id-2>`.

## Exit

Return `shipped`. Do not start another lifecycle stage.
