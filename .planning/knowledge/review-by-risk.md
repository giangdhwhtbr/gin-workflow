# Review sized to risk: `review.completed` events and the branch review

**Context**
Epic `gin-workflow-review-by-risk` (2026-11-30, spec `.planning/specs/2026-11-30-review-by-risk-design.md`). Every track got an agent review, a review could block on style notes, and the cycle cap was counted from the session's memory, so it reset after `/clear` or a compaction.

**Decision/Solution**
- `workflow_core/reviewer.py` owns the review mode, the `review.completed` event, and the cycle count. `review_mode` returns `self_check` for a docs-only diff (`is_docs` for every file) or the first catalog model at effort `low`; never in team mode or with `project.review_ledger` on.
- `gin reviewer --task-id` adds `mode` and the next `cycle`, and exits 2 at `max_cycles`. `gin reviewer record (--task-id | --branch)` appends `review.completed` with `spec`, `code`, `cycle`, `actor`, and `head`; its idempotency key is `<task or branch>:review.completed:<cycle>:<head>`. A branch review refuses `self_check`.
- `gin ship check` step `branch review` (`ship.py`) is required only when a closed track was self-checked; it passes with an approved branch-scope event whose `head` is the feature branch tip, and always in team mode. `gin prime` shows `Review cycles:` from the same events without the ledger.
- The reviewer report starts with `spec:` and `code:` verdict lines; only wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss blocks. Everything else is a note and starts no cycle.

**Consequences**
- In `ship.py` steps, read config with `specs.load_config(context.worktree)`; `load_effective_config` raises "repository setup is required" in the ship test repositories.
- After `gin-workflow-stage-brief`, ledger-only sentences of the review skill live in `templates/stage/review.ledger.md`, which loads only with the ledger on, so a ledger-off clause (step 5, `gin reviewer record`) stays in `skills/review/SKILL.md`.
- The ship skill runs knowledge reconcile (step 3) before a branch review, so the reviewed `head` is the final tip.
- `gin-workflow-execute-workflow` consumes these interfaces; its `execute.py` carries `simplified:` stand-ins for `cycles_used` and the event reader until this branch is merged into it.
