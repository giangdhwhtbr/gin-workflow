---
name: batch-discuss
description: Draft and confirm the specs of several epics in one run, with one question list and one approval.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage batch-discuss || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage batch-discuss` and follow its output.

# Batch discuss

This drafts the specs of several epics at once, asks the open questions in one list, and records `requirement_confirmed` for each epic the user approves. The user still confirms every spec; never record the gate for an epic they did not approve. Commands and output: `gin batch` in the CLI reference.

1. Without epic ids, run `gin batch prepare --stage spec --suggest --json`. Show each epic with its step and ask which to run; the default answer is all of them.
2. Run `gin batch prepare --stage spec <ids> --skills <the skills folder, the parent of this skill's folder> --json`. On exit 1 or 2, report the message and stop. Report each `skipped` and `failed` line.
3. Draft.
   - With `draft` entries and `in_session` null, tell the user Claude Code asks to allow the workflow, then call the `Workflow` tool with the name `gin:batch-draft` and `args` set to the `args` of step 2, unchanged. If the name is not found, copy `workflows/batch-draft.js` of the installed plugin as `skills/execute/workflow.md` does for `run-tracks.js`.
   - With `in_session` set, follow `in-session.md` in this skill's folder.
   - Write the summary, unchanged, to `results_file`, then run `gin batch close --stage spec --results <results_file> --json`.
   - Without `draft` entries, run `gin batch close --stage spec --epics <pending ids> --json`.
4. Question list: with the claude-artifacts tools, take the reply through the page that `answers-page.md` in this skill's folder describes; else show it in the chat. Take one reply of the form `<epic>-<n>: <option or text>`. A question the reply leaves out takes its recommended option. Write each answer with `gin task comment <epic> "[gin answer] spec-<n>: <answer>"`. An answer chosen from the options is written as the full option text, not its number or `(recommended)`. An answer to a `rejected` question that is not its first option counts as `answers_changed`.
5. Review table: take one reply, either `ok all`, `ok all except <epic>...`, or a correction per epic. Write a correction with `gin task comment <epic> "[gin correction] spec: <text>"`. For each approved epic, run from its worktree `gin record requirement-confirmed --evidence <spec path relative to the worktree> --actor <user-id> --workflow-id <epic> --repository <worktree>`, then `gin points <epic> <n> --stage discuss --reason "<reason>"` with the values of the spec's `Points:` line.
6. When the reply holds a correction or an `answers_changed` answer, write `gin task comment <epic> "[gin batch] spec review: corrected=<n> answers_changed=<n>"` for each epic.
7. End with `Next: /clear, then /gin:batch-discuss` while an epic of the batch is not `confirmed`, else `Next: /clear, then /gin:batch-plan`.
