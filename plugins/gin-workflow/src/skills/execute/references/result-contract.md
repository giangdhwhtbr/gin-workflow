# Worker Result Contract

A worker result is accepted only when it contains every required field:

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

`knowledge_candidates` is an optional list of mappings, normalized to an empty list when omitted; execute posts the `fact` and `evidence` of each entry as `[gin learn]` and reports an entry without `fact` instead of posting it.

Reviewer result, one per review:

- `task_id`, `head`: the reviewed task and commit
- `spec`, `code`: `approved` or `changes_requested`
- `findings`: blocking findings only, each with `id`, `severity` (`CRITICAL` or `IMPORTANT`), `summary`, `location`, `fix`
- `notes`: list of strings; a note never starts a cycle
- `recorded`: true only when `gin reviewer record` exited 0

The workflow checks both results against these schemas; the in-session loop reads the same fields from the hand-off.

Missing fields, invalid field types, unsupported status, or a mismatched task identity fail with `invalid_result_contract`.
