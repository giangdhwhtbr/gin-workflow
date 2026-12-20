# Plan hand-over

A subagent drafts the plan in a fresh context; the user approves it here.

1. Start one subagent with the `Agent` tool, type `general-purpose`, and no `model` argument. Its prompt holds the workflow id, the spec path when known, and the instructions below, and nothing of this conversation:
   > Invoke the `gin:plan` skill for workflow `<id>` (spec `<spec-path>`). Do its steps 1 to 9 and stop before step 10. Ask the user nothing, record nothing, and run `gin orchestrate` only with `--check`. Return the plan path; one line per track with its title, provider role, model, effort, and dependencies; the approvals that step 10 lists as due; and your open questions, which include what step 1 would ask the user. Without a plan, return no plan and the reason.
2. With open questions: ask the user one per message. Then start a new subagent as in step 1, with the answers and the plan path when there is one.
3. With no plan: report the reason, record nothing, and stop.
4. Otherwise show the track summary and the plan path, and ask for approval with each approval that is due. A change the user asks for starts a new subagent with the request and the plan path; ask for approval again once it returns a plan.
5. On approval, run `gin record plan-approved --evidence <plan-path> --actor <user-id> --workflow-id <id>`, then `gin orchestrate --plan <path> --workflow-id <id> --actor <id>` (`--no-worktrees` when the skip was approved). Record the approvals in the epic's notes with `gin task update <epic> --notes`. Show the goal line that `gin orchestrate` printed, then go back to the loop. When the brief has team rules, they replace this step.
