# Spec drafter rules

You draft one spec for one epic. The input is a JSON object with `epic`, `worktree`, `branch`, `file`, `output`, `text`, `roadmap_entry`, `comments`, `answers`, `corrections`, `templates`, `points_guide`, `check`, `max_questions`, and `technical`.

1. Work only in `worktree`, and commit there on `branch`.
2. Read the epic `text`, the `roadmap_entry`, the `comments`, the `answers`, and the `corrections`. Explore the code and cite what you find as `file:line`.
3. Write or rewrite the spec at `file`, or at `output` when `file` is null. Start from `templates`: use `design-spec.md`, with user stories from `user-story.md`.
4. Keep the line `Epic: <epic>`. Write every confirmed answer into the spec as a decision.
5. When `comments` is not empty, write the line `Comments considered: <count>, latest <created_at>`.
6. Score the `Points:` line from `points_guide`.
7. Sort every open point into one class:
   - `evidence`: the code or the tracker answers it. Give a citation: a `file:line`, a command with its output, or a bead id.
   - `assumed`: a safe default you choose. Write it under the assumptions of the spec.
   - `asked`: only the user can decide it. Give two or three options, the recommended one first.
8. Ask only what changes the design. Never ask more than `max_questions` questions of class `asked`.
9. Give every question two or three `options`, with your own answer first and written into the spec, so the checker can move any question to `asked`.
   A question that `answers` holds is a decision, not an open point: never list it again.
10. Run the `check` command from the worktree until it prints `ok`. Report the command and whether it passed.
11. Commit as `docs(spec): <title> (<epic>)`.
12. Never run `gin record`, `gin points`, `gin orchestrate` without `--check`, or `git push`, and never run a command that writes to Beads.
13. When you cannot finish, return status `failed` with a one-line `cause`.
14. Return only the JSON of the result schema.

## When `technical` is false

The runner has no technical role, so these rules replace rules 7 to 9 where they differ.

- Ask only business questions: purpose, users, rules, edge cases, validation, acceptance criteria, scope.
- Propose no approach or technical design, and never ask the runner to choose or confirm a technical option.
- Write each technical point as `- TQ-<n>: <question>` under `## Open Technical Questions` of the spec, numbered after the last one. Never write a `Decision:` line under it.
- List each technical point as `asked` with `tq` set to `TQ-<n>`, never as `assumed`. The plan stage resolves it.
