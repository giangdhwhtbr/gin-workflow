---
name: batch-plan
description: Draft and approve the plans of several epics in one run, then orchestrate each approved plan.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage batch-plan || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage batch-plan` and follow its output.

# Batch plan

This drafts the plans of several epics whose spec is confirmed, asks the open questions in one list, and records `plan_approved` for each epic the user approves, then orchestrates it. The user still approves every plan; never record the gate for an epic they did not approve. Commands and output: `gin batch`, stage plan, in the CLI reference.

1. Without epic ids, run `gin batch prepare --stage plan --suggest --json`. Show each epic with its step. An epic at `plan_waiting` is shown with its open dependency and cannot be chosen. Ask which to run; the default answer is every epic that can be chosen.
2. Run `gin batch prepare --stage plan <ids> --skills <the skills folder, the parent of this skill's folder> --json`. On exit 1 or 2, report the message and stop. Report each `skipped` and `failed` line.
3. Draft.
   - With `draft` entries and `in_session` null, tell the user Claude Code asks to allow the workflow, then call the `Workflow` tool with the name `gin:batch-draft` and `args` set to the `args` of step 2, unchanged. If the name is not found, copy `workflows/batch-draft.js` of the installed plugin as `skills/execute/workflow.md` does for `run-tracks.js`.
   - With `in_session` set, follow `in-session.md` in the `batch-discuss` skill's folder.
   - Write the summary, unchanged, to `results_file`, then run `gin batch close --stage plan --results <results_file> --json`.
   - Without `draft` entries, run `gin batch close --stage plan --epics <pending ids> --json`.
4. Question list: with the claude-artifacts tools, take the reply through the page that `answers-page.md` in the `batch-discuss` skill's folder describes; else show it in the chat. Take one reply of the form `<epic>-<n>: <option or text>`. A question the reply leaves out takes its recommended option. Write each answer with `gin task comment <epic> "[gin answer] plan-<n>: <answer>"`. An answer chosen from the options is written as the full option text, not its number or `(recommended)`. An answer to a `rejected` question that is not its first option counts as `answers_changed`. An answer to `<epic>-TQ<n>`, or to a plan question the drafter also wrote as a `TQ-<n>` line of the spec, is written as `Decision: <answer>` under that line in the spec in the epic's worktree and committed there.
5. Review table: take one reply, either `ok all`, `ok all except <epic>...`, or a correction per epic. Write a correction with `gin task comment <epic> "[gin correction] plan: <text>"`. For each approved plan, in order, from its worktree:
   - `gin task update <epic> --notes "<the approvals from the table>"`.
   - `gin record plan-approved --evidence <plan path relative to the worktree> --actor <user-id> --workflow-id <epic> --repository <worktree>`.
   - `gin orchestrate --plan <plan path relative to the worktree> --workflow-id <epic> --actor <user-id> --repository <worktree>`, with `--no-worktrees` when the table lists `skip worktrees`.
6. An epic at `orchestrate_pending` has an approved plan and no orchestration yet. Run `gin orchestrate` again for it as in step 5. On exit 1, print the findings and leave the epic at that step.
7. When the reply holds a correction or an `answers_changed` answer, write `gin task comment <epic> "[gin batch] plan review: corrected=<n> answers_changed=<n>"` for each epic.
8. End with `Next: /clear, then /gin:batch-plan` while an epic of the batch is not `orchestrated`, else `Next: /clear, then /gin:schedule`.
