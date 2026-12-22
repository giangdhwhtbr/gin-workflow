---
name: quick
description: 'Small, low-risk change without plan or beads: confirm, implement, verify per rigor, report.'
effort: medium
allowed-tools: Bash(gin stage *)
---

!`gin stage quick || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage quick` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Quick

This ends with a small, low-risk change that is verified, committed, and recorded. Create no plan, bead, or lifecycle gate. Usage: `/gin:quick [--epic <id> | --milestone <id>]`.

1. Restate the requirement in 1–3 lines and get the user's confirmation.
2. Estimate the changed files and the source modules they touch (a module's tests and docs count as that module), then run `gin quick-check --changed-files N --modules M --format json`:
   - `refused`: stop and point to `/gin:discuss` (strict rigor needs a `requirement_confirmed` waiver first).
   - `escalate`: stop and recommend the full lifecycle.
   - `allowed`: continue with the returned `verify_commands`, `run_at`, and `review` mode.
3. Run `gin rules --files <files to change>` and follow its output. Implement the change, with a failing test first when behavior changes.
4. Run every returned `verify_commands` entry fresh and keep its output. Scope tests to the changed files, if the runner can, when `project.run_at` is `push`, or `track` with `easy` rigor. With `host` the entries are only lint and typecheck; testing the changed code is the rule of the developer and the reviewer of a track. An entry named `<package>:<name>` runs in `<package>`.
5. Review:
   - `review: independent`: one review per the `review` skill, with a fresh session or subagent.
   - `review: self_check`: re-read the diff; no debug leftovers, no secrets, and tests cover the change.
6. If the change grew beyond the estimate, re-run `quick-check`; on `escalate`, stop as in step 2.
7. Commit per the brief's Git: on `main`/`master`, first `git switch -c quick/<slug>`. In solo mode, or on an existing feature branch, do not push.
8. `gin record quick-completed --evidence "<files>; <verify results>[; <pr-url>]" --actor <id>`.
9. Report the change and the verify output.
