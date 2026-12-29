# Batch discuss and batch plan (`gin batch`)

**Context**
Epic `gin-workflow-batch-discuss` (2026-12-27 to 2026-12-29), spec `.planning/specs/2026-12-27-batch-discuss-design.md`, plan `.planning/plans/2026-12-27-batch-discuss.md`. `gin batch prepare|close|answers|report` and the skills `/gin:batch-discuss`, `/gin:batch-plan` draft several epics' specs or plans in one run with one question list and one approval. The measured run is in [batch-discuss-shadow-run](batch-discuss-shadow-run.md).

**Decision/Solution**
- Comments: `batch.py` reads comment mappings with only `text` and `created_at`. `measurement_comment` needs all four counts (`evidence`, `assumed`, `asked`, `citations_rejected`); `report()` counts a run only from a comment with count pairs, so a failed comment is not a run. `[gin answer]` parsing does not split on `|`.
- Drafter results: `schema_check.KEYWORDS` has no `maxItems`, so `DRAFT_RESULT` options enforce only `minItems: 2`; the cap of 3 lives in `spec-drafter.md`. `batch-draft.js` reads `pending` as objects with an `epic` key.
- Topics: `prepare` counts `feat/`/`spec/` branches both local and on `origin` as taken (this repo has many origin-only `feat/` branches). `git grep` has no `-x`; use `-E '^...$'` with ERE escaping.
- Containers: `schedule._is_container` (`schedule.py:127`) treats an epic with no `roadmap`/`kind:`/`workflow:` label, no gates, and no children as a container, so `--suggest` hides it (5 of 6 on the real backlog, `gin-workflow-of82`). Test epics need a `kind:` label.
- Worktrees: `gin orchestrate --repository <epic worktree>` reads project config from that worktree's committed checkout, so track worktrees follow its committed `project.worktree`, not the main checkout's uncommitted config.
- Team mode: `team.check_approval` (`team.py:755-757`) rejects a `plan_approved` PR only when the plan file is not among its files, so one PR from `feat/<topic>` carrying spec and plan is valid. `plan/<topic>` is used only after a `spec/<topic>` spec.
- Answers page: the question list is answered in a claude-artifacts page; `db_list` returns one JSON object per line (`{"data":{...},"id",...}`), and `gin batch answers --db` expects them wrapped as `{"answers": [...]}` (`batch_page.py reply_lines`). `specs_export.fill` substitutes `{{name}}` even inside HTML comments, so a template comment must not name a placeholder in double braces.

**Consequences**
- Pass epic ids to `prepare` and to `report` until `gin-workflow-of82` and `gin-workflow-h2uv` (report without ids reads every bead's comments, >300 s) are fixed. The prepare JSON of six epics (48 KB) is too large to pass by hand as Workflow args (`gin-workflow-dnvj`).
- Tests: a spec-stage `prepare` leaves the batch DRAFTING label, so a later plan-stage `prepare` in the same test skips the epic as "held by another run" unless the label is removed. `git push` updates the local `origin/<branch>` ref, so a test proving a later `git fetch` must reset it with `git update-ref`. A test copying the setup template must delete `executables.local.yaml` for a fake `gh` to be used ([configured-executable-paths](configured-executable-paths.md)). Under pytest, `-k workflow` matches every test in this checkout because the path contains `gin-workflow`.
- Python 3.11 is the floor (`docs/contributing.md`): no f-strings nesting the same quote type (PEP 701 is 3.12); the 3.12 dev machine will not catch it.
- A skill naming `/gin:<name>` before `skills/<name>/SKILL.md` exists fails `test_skill_visibility::test_slash_names_carry_the_plugin_prefix`.

**References**
- Code: `plugins/gin-workflow/src/scripts/workflow_core/batch.py`, `batch_cli.py`, `batch_page.py`, `schedule.py`, `team.py`; skills `batch-discuss`, `batch-plan`, `batch-draft`
- Tests: `tests/workflow_core/test_batch_team.py`, `test_batch_worktree_gates.py`
- Beads: `gin-workflow-batch-discuss.1`–`.10`, `gin-workflow-of82`, `gin-workflow-h2uv`, `gin-workflow-dnvj`, `gin-workflow-lvpx`, `gin-workflow-m7p9`

**Scope**
`gin batch` and the batch skills, solo and team mode.
