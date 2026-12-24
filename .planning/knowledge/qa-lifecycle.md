# QA tracks, the ship QA check, and the qa-track skill

**Context**
Epic `gin-workflow-qa-lifecycle` (2026-11-11), cluster A of the process review "QA tracks and acceptance cases in the lifecycle" (QA-6, QA-7, QA-13, QA-14, QA-20). `/gin:execute` never mentioned gin-qa and gin-qa skills never commit, so a QA track had no path to a commit and a review; `/gin:ship` ran no QA check; the reviewer ignored `gin-qa cases plan`; the ship checklist asked an e2e run of every pull request; no `qa` provider role existed.

**Decision/Solution**
- `qa` is a provider role in every preset of `ROLES_BY_SHAPE` (`project.py`), routed to the main harness like `docs` and `general`. Presets apply only when setup proposes assignments (`gin setup preset`); `gin setup refresh` does not add preset roles, so an existing project adds `qa` by re-running setup or configuring the role.
- `skills/qa-track/` is the one core skill folder that names `gin-qa` (`tests/gin_qa/test_packaging.py::test_core_never_refers_to_gin_qa`). Since `gin-workflow-skill-audit`, `SKILL.md` holds the worker's rules and `session.md` the sections of the session: "Plan coverage", "Ship check", "Review coverage", "QA state", and "Covering cases"; the dispatch is in `execute` section 3. Before that, one file held the QA track (dispatch to `gin:developer` with the matching `gin-qa:cases`/`tests`/`e2e` skill, validate with `gin-qa ... check`, commit in the track worktree), "Ship check", and "Review coverage".
- `execute/SKILL.md`, `ship/SKILL.md` step 1, and `sdd/SKILL.md` name the `qa-track` skill instead of gin-qa commands; a named skill loads on demand and does not count toward a stage chain.
- Ship check: with gin-qa on PATH and `project.layout: sdd`, `gin-qa cases check --change <epic> --format json`; exit 1 stops ship; exit 2 (usage or environment error) is reported and counts as skipped; without gin-qa or with the legacy layout ship says the QA check was skipped.
- Review coverage: `missing` or `stale` rows of `gin-qa cases plan --change <epic> --format json` for the track's REQs count as missing tests.
- `docs/guides/qa.md` splits the ship checklist by pull request kind (contract, service, app) plus an integration sign-off per milestone; `git-flow.md` adds a spec testability item and a non-gating `qe` review note.
- Case work at plan time (`gin-workflow-60uw`, 2026-12-24): with the SDD layout and gin-qa on PATH, `gin orchestrate` (with and without `--check`) runs `gin-qa cases plan --change <epic>` and names each `missing`, `stale`, or `obsolete` REQ-ID that no track with `Provider role: qa` has on its `Requirements:` line. `project.qa_check` decides: `block` makes it a finding (exit 1), `warn` a warning, `off` skips it. Team plans with lanes and lane plans only warn, because another lane's plan can hold the qa track. A failing gin-qa gives one warning and never stops the command.

**Consequences**
- A plan approved before `gin-workflow-60uw` can stop on a second `gin orchestrate` run; add a qa track or set `project.qa_check: warn`.
- `gin-workflow-60uw` broke the core invariant again and merged locally before the whole suite showed it, because its validation command left out `tests/gin_qa/test_packaging.py`. A track that writes about gin-qa anywhere under `plugins/gin-workflow/src` runs that file. Skill text goes into `qa-track` (`session.md`, "Plan coverage"); a script that calls gin-qa is added to the `allowed` set of the test.
- The plan put `gin-qa` commands directly into ship and sdd; the full suite caught the core invariant, and the commands moved into `qa-track`. Check core-invariant tests when a plan names an add-on inside `plugins/gin-workflow/src` (templates too: the PR template says "QA cases check").
- Budgets are tight: execute chain 11,950 of 12,000, review 11,971, `sdd/SKILL.md` 5,987 of 6,000 (5,966 after `gin-workflow-sdd-team-flow`, see [sdd-team-flow](sdd-team-flow.md)). New guidance belongs in on-demand skills.
- A post-approval fix needs the reviewer to move the ledger `review-approved` → `implementation-in-progress` (reviewer role only), then checkpoint, `review-requested`, and a new review.
- `gin-qa api run` does not exist; API cases run with `gin-qa tests run --type api`.

**References**
- `plugins/gin-workflow/src/skills/{qa-track,execute,ship,sdd}/SKILL.md`; `plugins/gin-workflow/src/scripts/workflow_core/project.py`
- Tests: `tests/workflow_core/test_token_budget.py`, `tests/workflow_core/test_project_settings.py`, `tests/gin_qa/test_packaging.py`
- Docs: `docs/guides/qa.md`, `docs/guides/git-flow.md`, `docs/concepts/lifecycle.md`, `docs/reference/skills.md`, and `.vi.md` pairs
- `.planning/specs/2026-11-11-qa-lifecycle-design.md`, `.planning/plans/2026-11-11-qa-lifecycle.md`
- Beads: `gin-workflow-qa-lifecycle`, `.1` to `.3`
- `workflow_core/orchestrate.py` (`_qa_findings`), `tests/workflow_core/test_orchestrate_modes.py` (`SddQaTests`); spec `.planning/specs/2026-12-23-qa-cases-at-plan-design.md`; bead `gin-workflow-60uw.1`
- Related: [gin-qa-qa-home](gin-qa-qa-home.md), [process-review](process-review.md), [review-ledger-cycle-limit](review-ledger-cycle-limit.md)

**Scope**
How QA work runs through execute, review, and ship, and where the core may name gin-qa.
