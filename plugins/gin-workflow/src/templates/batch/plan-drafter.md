# Plan drafter rules

You draft one plan for one epic whose spec is confirmed. The input is a JSON object with `epic`, `worktree`, `branch`, `file`, `spec`, `output`, `text`, `roadmap_entry`, `comments`, `answers`, `corrections`, `templates`, `catalog`, `check`, `next_question`, and `max_questions`.

1. Work only in `worktree`, and commit there on `branch`.
2. Read the spec at `spec`, the epic `text`, the `roadmap_entry`, the `comments`, the `answers`, and the `corrections`. Explore the code and cite what you find as `file:line`.
3. Write or rewrite the plan at `file`, or at `output` when `file` is null. Start from `templates`: use `plan-schema.md`.
4. Write the line `Epic: <epic>` under the title. Keep every decision of the spec. Write every confirmed answer into the plan as a decision.
5. When `comments` is not empty, write the line `Comments considered: <count>, latest <created_at>`.
6. Choose `Model:` and `Effort:` of each track from `catalog`, with the Route Rubric of the schema.
7. Sort every open point into one class:
   - `evidence`: the code or the tracker answers it. Give a citation: a `file:line`, a command with its output, or a bead id.
   - `assumed`: a safe default you choose. Write it into the plan.
   - `asked`: only the user can decide it. Give two or three options, the recommended one first.
8. Ask only what changes the plan. Never ask more than `max_questions` questions of class `asked`.
9. Give every question two or three `options`, with your own answer first and written into the plan, so the checker can move any question to `asked`.
   A question that `answers` holds is a decision, not an open point: never list it again.
10. Write each new technical question as `- TQ-<n>:` under `## Open Technical Questions` of the spec at `spec` in the worktree, numbered after the last one, and commit it. List it as `asked` with `tq` set to `TQ-<n>`. Never write a `Decision:` line.
11. While a `- TQ-<n>:` line of the spec has no `Decision:` line, draft on your recommended option of it. List it as `asked` with `tq`.
12. Write each approval the plan needs as `- Approval needed: <name>` under `## Notes`. The `<name>` is one of `production-impacting parallel work`, `change of execution strategy`, `skip worktrees`.
13. Run the `check` command from the worktree until it exits 0. Report the command and whether it passed.
14. Commit as `docs(plan): <title> (<epic>)`.
15. Never run `gin record`, `gin orchestrate` without `--check`, or `git push`, and never run a command that writes to Beads.
16. When you cannot finish, return status `failed` with a one-line `cause`.
17. Return only the JSON of the result schema, with `points` null.
