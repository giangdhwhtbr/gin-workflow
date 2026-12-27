# Draft in the session

Use this when `prepare` returned `in_session`, or when the `Workflow` tool is not available. It does the work of the `batch-draft` workflow one epic after another, for either stage. The rule texts are the ones in the prepare JSON, so both ways follow the same rules.

For each `draft` entry, in order:

1. Follow `rules.drafter` with the entry as its input. Work in the entry's `worktree` and commit on its `branch`.
2. When the draft has `evidence` questions, follow `rules.checker` as a separate pass over only those questions. Open each citation again and keep the question as `evidence` only when the citation shows the answer. Change every other one to `asked`, set `rejected` to true, and give it the options it already has.
3. Set `rejected` to false on every question that was not changed.
4. If the drafter stops, its check command does not pass, or the checker cannot run, mark that epic `failed` with the cause and go on to the next epic.

Then build the summary in the shape of `SUMMARY` in `batch_schemas.py`: the `stage`, one `epics` entry per draft entry in input order, with `state` `drafted` or `failed`, and `pending` holding the ids of the pending entries. Put nothing else in it. Continue with the close step of the skill.
