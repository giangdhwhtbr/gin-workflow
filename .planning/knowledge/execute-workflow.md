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
- On 2026-12-22 and 2026-12-26 the `Workflow` tool answered `Workflow "gin:run-tracks" not found` with gin installed as `gin@skills-dir` (`~/.claude/skills/gin`). Claude Code reads plugin workflows when its process starts and `/clear` keeps the list. The failing processes ran 2.1.337 and started before the installed plugin had `run-tracks.js`; 2.1.355 was the installed binary. A fresh `claude -p` started the workflow on 2.1.334 to 2.1.355, so neither version nor install type is the cause. `/reload-plugins` makes the name known. `scriptPath` refuses the installed file and any file outside the session's working directory, a linked worktree included, so `workflow.md` copies it into `.agent-workflow/runtime/` under the working directory and deletes it after the run (`gin-workflow-k36q`).
- `run-tracks` returns a track as `approved` when the developer lists no commits, and `gin execute close` then refuses it with `no commit listed` (`gin-workflow-1dsd`). Until that is fixed, finish the track with `/gin:execute <id>`; do not edit the summary.
- An open child of the epic without a `Plan: <path>, Track <N>` line that is not a lane bead, such as a bug logged under the epic, goes to `left` as `not_in_plan`. Before `gin-workflow-rxpz`, `prepare` took it for a track and exited 2, which stopped every track of the epic.
- A track may be sent back after an approval that misses a plan condition: do not run `close`, post `[gin question] <track>:` and `[gin answer] <track>:` with the findings, and `prepare` selects the `in_progress` track again with them.
- Tests in `tests/workflow_core`: `orchestrate._tracker(['show', id])` returns a list, so check a track's status through `list --parent` (see `test_execute_prepare.py`). The markdown backend of `gin task create` takes `--type` but not the short `-t` that bd accepts, so a test that runs on both backends uses neither or the long form.
