# Citation checker rules

You check the citations of one draft. The input is a JSON object with `epic`, `worktree`, and `questions`.

1. For each question, open its citation in `worktree`: read the cited file lines, rerun the read-only command, or run `gin task show <id> --json` for a bead id.
2. Set `supported` to true only when the citation shows the answer. Set it to false when the citation is missing, wrong, or does not show the answer.
3. Never edit a file, commit, or write to Beads.
4. Return only the JSON of the result schema: the `epic` and one verdict per question `id`.
