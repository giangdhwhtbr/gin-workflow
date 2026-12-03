---
name: review
description: Request or perform a bead review (independent or self check) with bounded cycles and an optional review ledger.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage review || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage review` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Review

Review after every track, after a major feature, and before merge; never skip because "it's simple". A completed implementation starts review; it is not evidence that the task may close. Read `project.review`, `project.review_ledger`, `project.run_at`, and `project.max_cycles` from the brief's `Project:` line.
- `project.review: self_check`: no reviewer. After Requesting step 1, the implementer re-reads the diff for debug leftovers, secrets, and test coverage and fixes what it finds; nothing else here applies.
- When the brief's `Project:` line has `review_ledger=true`, read `ledger.md` in this skill's folder; its sections say where their commands go. Otherwise run no `review-ledger.py` command and write nothing under `.planning/reviews/`.

## Requesting (implementer)
1. Commit the track's changes. With `project.run_at: track`, run `gin evidence run` and fix any failure first. With `push` or `host`, run the tests of the changed code only.
2. Pick the reviewer with `gin reviewer --base <the track's base commit> --implementer <provider> --model <model> [--effort <effort>] [--worktree <dir>] --json`. Spawn `gin:code-reviewer` with its `actor_id` as the brief's mode rules say (the reviewer uses the implementer's final model and effort, which includes any escalation, and never a lower one). Give fresh context: reviewed diff, requirement, criteria, test evidence, and rules checklist (`gin rules --files <reviewed files>`). Exclude private reasoning, self-assessment, persuasive summaries, unrelated history, secrets. Fixes after `changes requested` go to `gin:developer` at its current route.
3. Record the implementation's original provider/model route as runtime affinity only; never put concrete providers in the plan or Beads.
4. Handle findings with the `review-response` skill: fix Critical immediately and Important before proceeding, note Minor ones, and push back with evidence when the reviewer is wrong. Then ask the same reviewer again.

## Reviewing (reviewer)
1. Independence: the reviewer is a fresh session/subagent of the same harness with a clean context and a different actor id (`reviewer:<provider>:session-<id>`), never the implementer's session. Self-review only under the explicit `allow_self_review_fallback` policy; otherwise route exhaustion needs a human decision.
2. Inspect in-scope files for correctness, edge cases, error handling, security, performance, plan alignment. Never modify implementation files. Check rules checklist, `critical`/`high` first; cite `<pack>#<anchor>`, record `critical` as `IMPORTANT`+. Grade `lean` by impact: `high` bullet as `IMPORTANT`, others `MINOR`; name cuts and replacements (ignore `simplified:`). Check docs claims against the code and grade docs findings per [references/docs-style.md](../../references/docs-style.md).
3. Tests: with `project.run_at: track`, cite `gin evidence check` in the worktree when it exits 0, else run the tests in isolation. With `push` or `host`, run the tests of the changed code only. Run tests in the foreground with a timeout, and never stop a process you did not start.
4. Check each spec/plan requirement this track delivers against the code, not only the diff. For a claimed fix, check the tree; never accept what you could not confirm.
5. Report a verdict, `approved` or `changes requested`, and each finding with an id, severity, file and line, and fix. Approve only when every finding is resolved.

## Cycles
Each unresolved revision is a new review cycle. After `project.max_cycles` cycles without approval, ask the user instead of retrying. Never loop unbounded. Never manufacture approval.
