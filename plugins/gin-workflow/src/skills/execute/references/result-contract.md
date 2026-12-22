# Worker Result Contract

A worker result is accepted only with every required field. A missing field, an invalid type, an unsupported status, or a mismatched task identity fails with `invalid_result_contract`.

- `status`: `done`, `needs_clarification`, `failed`, or `blocked`
- `task_id`: exactly the dispatched task identity
- `summary`: string
- `base`: the commit `HEAD` pointed at before the first edit
- `changed_files`: list of strings
- `commits`: list of strings
- `tests`: list of structured objects
- `evidence`: list of structured objects
- `question`: string or null; required with `needs_clarification`
- `blockers`: list of strings
- `self_check`: `recorded` only when `gin reviewer record` exited 0, else `skipped`

`knowledge_candidates` is an optional list of mappings, an empty list when omitted. The `fact` and `evidence` of each entry are posted per the `learn` skill; an entry without `fact` is reported instead.

Reviewer result, one per review:

- `task_id`, `head`: the reviewed task and commit
- `spec`, `code`: `approved` or `changes_requested`
- `findings`: blocking findings only, each with `id`, `severity` (`CRITICAL` or `IMPORTANT`), `summary`, `location`, `fix`
- `notes`: list of strings; a note never starts a cycle
- `recorded`: true only when `gin reviewer record` exited 0

The workflow checks both results against these schemas; the in-session loop reads the same fields from the hand-off.
