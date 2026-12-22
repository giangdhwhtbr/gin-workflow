# Execute as a Claude Code workflow: `gin execute prepare/close` and `run-tracks`

**Context**
Epic `gin-workflow-execute-workflow` (2026-11-30, plan `.planning/plans/2026-11-30-execute-workflow.md`). `/gin:execute` ran every track in the session, one at a time, with the whole loop in the model's context.

**Decision/Solution**
- `workflow_core/execute.py`: `gin execute prepare` selects and claims the ready tracks that need no person and prints the run input; `gin execute close` closes approved tracks with their evidence, posts questions, and in team mode pushes the lane branch.
- The plugin workflow `run-tracks` only coordinates agents (developer, review, bounded fix loop per track); it has no filesystem, shell, or `isolation`, and a gate, question, cycle cap, or failure ends one track, never the run.
- The in-session loop stays for `/gin:execute <id>`, other harnesses, workflows disabled, and `project.review_ledger: true`. The workflow path lives in `skills/execute/workflow.md`, named in backticks so the stage budget does not count it.

**Consequences**
- Track 8 (a measured run on Claude Code) was closed without the measurement by user decision on 2026-12-06: no token or time numbers exist for the workflow path.
- `execute.py` still carries `simplified:` stand-ins for `reviewer.cycles_used` and the review event reader, although master with `gin-workflow-review-by-risk` is merged into the branch; replace them with the `reviewer.py` functions.
- `gin-workflow-uwdl` fixed by epic `gin-workflow-dn99` (plan `.planning/plans/2026-12-07-execute-review-base.md`): prepare records each track's start, and run-tracks reviews from the track's base and counts cycles after a self check.
- On 2026-12-22 the `Workflow` tool answered `Workflow "gin:run-tracks" not found` in a session where gin was installed as `gin@skills-dir` (`~/.claude/skills/gin`). The run used a scratch copy of the installed `run-tracks.js` through `scriptPath`, with the `prepare` JSON embedded in place of `args`. The cause was not investigated.
- A track may be sent back after an approval that misses a plan condition: do not run `close`, post `[gin question] <track>:` and `[gin answer] <track>:` with the findings, and `prepare` selects the `in_progress` track again with them.
- Tests in `tests/workflow_core`: `orchestrate._tracker(['show', id])` returns a list, so check a track's status through `list --parent` (see `test_execute_prepare.py`).
