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
- Known gap: `gin-workflow-uwdl` (run-tracks reviews only this run's commits).
