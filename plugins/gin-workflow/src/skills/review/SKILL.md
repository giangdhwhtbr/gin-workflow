---
name: review
description: Review a finished track, major feature, or branch before merge, by an independent reviewer or a self check, with bounded cycles and an optional review ledger.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage review || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage review` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Review

When this ends, the change has a recorded `spec` and `code` verdict, both `approved`, or the user has decided how to go on. Review after every track, after a major feature, and before merge. A completed implementation starts review; it is not evidence that the task may close. Never skip the reviewer because the change is simple; the one exception is `self_check`, from `project.review` or from `gin reviewer`.

Read `project.review`, `project.review_ledger`, `project.run_at`, and `project.max_cycles` from the brief's `Project:` line.
- `project.review: self_check`: no reviewer. After Requesting step 1, the implementer re-reads the diff for debug leftovers, secrets, and test coverage, fixes what it finds, and records it as in step 5 with `--mode self_check`.
- When the brief's `Project:` line has `review_ledger=true`, read `ledger.md` in this skill's folder; its sections say where their commands go. Otherwise run no `review-ledger.py` command and write nothing under `.planning/reviews/`.

## Requesting (implementer)
1. Commit the track's changes. With `project.run_at: track`, run `gin evidence run` and fix any failure first. With `push` or `host`, run the tests of the changed code only.
2. Pick the reviewer with `gin reviewer --base <the track's base commit> --implementer <provider> --model <model> [--effort <effort>] [--worktree <dir>] --task-id <bead> --json`.
   - With `mode: self_check`, spawn no reviewer: do the self check above, record it (step 5), and skip the rest of this step.
   - Otherwise spawn `gin:code-reviewer` with its `actor_id` as the brief's mode rules say. It is a fresh session or subagent of the same harness with a clean context and its own actor id (`reviewer:<provider>:session-<id>`), never the implementer's session. A session opened to review follows the plugin's `code-reviewer` agent file. Self-review is allowed only under `allow_self_review_fallback`; when no route is left without it, a human decides.
   - The reviewer uses the implementer's final model and effort, which includes any escalation, and never a lower one.
   - Give it the reviewed diff, requirement, criteria, test evidence, and rules checklist (`gin rules --files <reviewed files>`). Exclude private reasoning, self-assessment, persuasive summaries, unrelated history, and secrets.
3. Record the implementation's original provider/model route as runtime affinity only; never put concrete providers in the plan or Beads.
4. Handle findings with the `review-response` skill: fix each blocking finding, record each note without a new cycle, and push back with evidence when the reviewer is wrong. Fixes after `changes requested` go to `gin:developer` at its current route; then ask the same reviewer again.
5. With `project.review_ledger` off, record each review: `gin reviewer record --task-id <bead> --mode <mode> --spec <verdict> --code <verdict> --actor <the reviewer's actor_id, or yours for a self check>`, each verdict `approved` or `changes_requested`. The track is approved when both are `approved`.

## Cycles
Each recorded review is one cycle: `gin reviewer --task-id` prints the next `cycle` and exits 2 at the cap. After `project.max_cycles` cycles without approval, ask the user instead of retrying; a cycle the user then allows runs `gin reviewer` without `--task-id`. Never manufacture approval.
