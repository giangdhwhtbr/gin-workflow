---
name: execute
description: Implement and validate ready work at its manifest route, either one track in the session or every unattended track in a workflow.
effort: medium
allowed-tools: Bash(gin stage *)
---

!`gin stage execute || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage execute` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Execute

Each track you take ends closed on test output and an approved review, or stays in progress with its question or blocker named. Nothing is shipped.

## 1. Select and review
1. Require `orchestration_ready`. An epic labelled `roadmap` with no confirmed spec: refuse, recommend `/gin:discuss <epic-id>`, and never record it as its own epic. A standalone bead is its own epic; before dispatch run, in this order:
   - `gin task update <bead> --claim` (with Beads, `record` sets it `in_progress` and a later claim is refused)
   - `gin record orchestration-ready --workflow-id <bead> --epic <bead> --evidence <bead> --actor <id>`
   - `gin routes resolve --workflow-id <bead> --tracks <file>`, a JSON list of one object with `task_id`, `provider_role`, `model`, and `effort`
2. Resume first: `gin task list --parent <epic> --status in_progress --exclude-label prep`; if empty, `gin task ready --exclude-label prep`. Claim with `gin task update <id> --claim`. A bead labelled `prep` is pre-discuss work, not a track: refuse it.
3. Take the file scope and validation intent from the plan track, or from the description and acceptance criteria of a standalone bead. Review them critically and raise concerns before starting.
4. Worktree (`worktrees` skill): one per track for `project.worktree: always`, for `parallel` with a parallel execution strategy, and whenever the brief's mode rules ask for one. Otherwise commit on `feat/<topic>` (a standalone bead: `feat/<bead-id>` from the base) in the current checkout.

## 2. Implement
The worker's rules are in the plugin's `agents/developer.md` (`gin-developer.md` on OpenCode). When the brief's mode rules have you implement the track, read that file and follow it yourself. Your part:
- Run `gin rules --files <scope files>` and give its output to the `developer` agent.
- On a `greenfield` project, a track that sets up lint, typecheck, or test starts from the `suggest` snippets of the missing checks in `checks_details.rules.tool_checks` of `gin setup doctor --format json`.
- Post your learnings and each worker's (`Learnings`, `knowledge_candidates`) as `[gin learn]` per `learn`.

## 3. Worker dispatch
Read [delegation policy](references/delegation-policy.md) and [result contract](references/result-contract.md) before dispatching. Then, for each track:
1. `gin routes dispatch --workflow-id <w> --task-id <id> --json` gives the route.
2. Implement the track as the brief's mode rules say, with this bounded context: task and workflow ID, track text, file scope, `gin rules` output, worktree path, `Reads:` checkouts, validation commands, `project.run_at`, and the retry identity; never the parent transcript, model names, or secrets. A track routed to `qa` goes to `gin:developer` at its route like any other, with the `qa-track` skill as its instructions and `gin rules` run on its case and test files.
3. On `done`, check the commits and command output, then request review.
4. On `needs_clarification`, answer from the spec or plan and re-dispatch at the same route with the excerpt. When they do not answer it, run (Beads) `gin task comment <epic> "[gin question] <track>: <question>"`, ask the user, and leave the bead `in_progress` with a note. On resume, a newer `[gin answer] <track>:` comment (`gin task comments <epic> --json`) answers it.
5. On `failed` with `invalid_result_contract` and new commits in the worktree, check them as on `done`. On another `failed`, run `gin routes dispatch --workflow-id <w> --task-id <id> --escalate "<reason>" --json` and re-dispatch in the same worktree; on exit 2, ask the user.
6. On `blocked`, ask the user.

## 4. Complete
1. Request review as the implementer (the `review` skill) and wait for its outcome. When `gin reviewer` returns `mode: self_check`, run no reviewer agent: do the self check and record it with `gin reviewer record`.
2. Once tests and review pass, close the track bead with `gin task close <id> --reason "<evidence>"` naming the `spec` and `code` verdicts, the reviewer (or `self_check`), cycle count, and finding count. This unblocks dependents and needs no PR or merge.
3. Commit any remaining changes (the brief's Git). Never report "waiting for PR merge" without a real PR link. Unless the brief's mode rules say otherwise, the track's branch is merged at ship and not pushed, so the suite runs once.
4. Return `implementation_complete`. Do not invoke `ship`.
