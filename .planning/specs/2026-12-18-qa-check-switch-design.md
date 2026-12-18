# project.qa_check: what a failed QA case check does to gin ship

Epic: gin-workflow-8s4u
Kind: capability
Points: 2 (1 config key, 1 ship step, about 8 docs and test files; same size as gin-workflow-dn99 = 2)
Status: draft for user review.

## Goal and scope

`gin ship check` and `gin ship pr` run the `qa` step (`plugins/gin-workflow/src/scripts/workflow_core/ship.py`, `qa`) with the SDD layout and `gin-qa` on PATH. Exit 1 of `gin-qa cases check --change <epic> --format json` always becomes `failed`. A requirement that the plan covers with automated tests only, and no case file, fails the ship with "<REQ> has no test case", and nothing can accept or soften that finding. The only way through today is a `gin-qa` wrapper on PATH that exits 2, which hides the step for the whole run (GitHub #60, bead gin-workflow-s05m).

This epic adds a project setting, `project.qa_check`, that decides what a failed QA case check does to the ship: nothing (`off`), a warning (`warn`), or a failure (`block`, today's behaviour and the default). It mirrors `project.parity_proof`.

Out of scope: the other two fixes the issue suggests, an accept path (`gin-qa cases accept <REQ-ID> --reason`) and counting an automated test that names a REQ-ID as coverage. gin-qa itself does not change.

The epic has no comments.

## Requirements

1. `project.qa_check` takes `off`, `warn`, or `block`; the default is `block`. An unquoted `off` in YAML (read as `false`) is accepted as `off`. Any other value fails config validation like any invalid project key. The config `schema_version` does not change.
2. `gin state --format json` reports the resolved value as `project.qa_check`.
3. The `qa` step of `gin ship check`, and of every ship command that runs it, behaves as follows:
   - Not the SDD layout: `skipped`, `QA check (not the SDD layout)`, as today.
   - `off`: `skipped`, `QA check (project.qa_check is off)`; `gin-qa` is not run.
   - `gin-qa` not on PATH, a `gin-qa` that cannot start, or exit 2: `skipped`, as today.
   - Exit 0: `ok`, as today.
   - Exit 1 under `block`: `failed` with the findings as the cause and today's `next:`.
   - Exit 1 under `warn`: `warn`, `gin-qa cases check`, with the findings as the cause; the ship goes on.
4. Docs: the `project` table of `docs/reference/config.md`, step 8 (`qa`) of `gin ship check` in `docs/reference/cli.md`, `project.qa_check` in `docs/reference/json.md` and `docs/reference/json.vi.md`, `src/examples/config.full.yaml`, the `skipped`/`warn` `qa` line of the `ship` skill, and the Ship check section of the `qa-track` skill.

## User Stories

### US-1: Turn off the QA case check for a project without case files
As a maintainer of a project that covers its requirements with automated tests and writes no gin-qa case files, I want to set `project.qa_check: off`, so that `gin ship` stops failing on "has no test case" without a PATH wrapper.

Acceptance criteria:
- With `project.qa_check: off`, `gin ship check` prints the `qa` step as `skipped` with `QA check (project.qa_check is off)`.
- With `project.qa_check: off`, `gin-qa cases check` is not run.
- An unquoted `qa_check: off` in `.agent-workflow/config.yaml` gives the same result as `"off"`.

### US-2: See QA case findings without stopping the ship
As a maintainer, I want to set `project.qa_check: warn`, so that missing or stale cases are listed at ship while the ship goes on.

Acceptance criteria:
- With `project.qa_check: warn` and `gin-qa cases check` exiting 1, `gin ship check` prints the `qa` step as `warn` with the findings, and `gin ship check` does not fail on that step.
- With `project.qa_check: warn` and `gin-qa cases check` exiting 0, the step is `ok`.

### US-3: Keep today's behaviour by default
As a maintainer of an existing project, I want an unset `project.qa_check` to behave as `block`, so that upgrading gin does not weaken my ship check.

Acceptance criteria:
- With `project.qa_check` unset, `gin state --format json` shows `project.qa_check` as `block`.
- With `project.qa_check` unset or `block` and `gin-qa cases check` exiting 1, the `qa` step fails with the findings and `next: fix the missing or stale cases, then run gin ship check again`.
- A value other than `off`, `warn`, `block`, or `false` is rejected by config validation.

## Errors and compatibility

- The default `block` keeps every existing project's behaviour.
- No migration and no `schema_version` change: `project.parity_proof` was added the same way.
- An older gin that reads a config with `project.qa_check` rejects the unknown key; the changelog upgrade note says to remove it before installing an earlier version.

## Testing

- `tests/workflow_core/test_project_settings.py`: the default is `block`; `off`, `warn`, `block`, and `false` resolve; another value is rejected.
- `tests/workflow_core/test_ship_cli.py`: with a fake `gin-qa` on PATH, `off` skips without running it, `warn` turns exit 1 into `warn`, `block` and unset turn exit 1 into `failed`, and exit 0 is `ok` under `warn`.
- The docs tests (`test_docs_coverage`, the JSON output page test) pass with the new key.

## Open Technical Questions
