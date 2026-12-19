# Plan: project.qa_check — what a failed QA case check does to gin ship

Epic: gin-workflow-8s4u
Spec: `.planning/specs/2026-12-18-qa-check-switch-design.md`

## Goal

Add the project setting `project.qa_check` (`off`, `warn`, `block`; default `block`) that decides whether exit 1 of `gin-qa cases check` skips, warns, or fails the `qa` step of `gin ship check`, mirroring `project.parity_proof`.

## Architecture

The setting is resolved like `project.parity_proof`: a field of `ProjectSettings` (`workflow_core/project.py`), an enum in the portable config schema (`workflow_core/schemas.py`), and a key of the `project` object that `gin state --format json` already builds from `project_settings(...).to_dict()` (`workflow_core/lifecycle_cli.py:694`). The `qa` step (`workflow_core/ship.py`, `qa`) reads the resolved value from `context.state["project"]`, as the `parity` step reads `parity_proof`.

## Tech Stack

Python 3 standard library, unittest run through `python3 -m pytest -n auto`; Markdown docs.

## Global Constraints

- The default `block` keeps every existing project's behaviour.
- No migration and no `schema_version` change: `project.parity_proof` was added the same way.
- An older gin that reads a config with `project.qa_check` rejects the unknown key; the changelog upgrade note says to remove it before installing an earlier version.
- Out of scope: an accept path (`gin-qa cases accept <REQ-ID> --reason`) and counting an automated test that names a REQ-ID as coverage. gin-qa itself does not change.

## Objective

`gin ship check` on an SDD project with `project.qa_check: off` skips the `qa` step without running `gin-qa`; with `warn` it turns exit 1 into a `warn` line and the ship goes on; unset or `block` keeps today's failure. `gin state --format json` shows the resolved value, config validation rejects any other value, and the reference docs and skills describe the key.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis
- Problem statement: exit 1 of `gin-qa cases check --change <epic>` always fails the `qa` step, so a project that covers requirements with automated tests and writes no case files cannot ship without a `gin-qa` PATH wrapper that exits 2 (GitHub #60, bead gin-workflow-s05m).
- Success criteria: spec requirements 1–4 and the acceptance criteria of US-1, US-2, US-3 hold, proven by the tests named in Track 1 and the docs tests.
- Constraints: see Global Constraints.
- Non-goals: an accept command in gin-qa; counting automated tests as case coverage; any change to gin-qa.

## Approach Options
### Option 1: A `project.qa_check` key mirroring `project.parity_proof`
- Summary: one enum key resolved in `ProjectSettings`, read by the `qa` step from `context.state["project"]`.
- Pros: the same shape, validation, YAML `false` handling, and docs pattern as an existing key; no migration.
- Cons: an older gin rejects the key (covered by the upgrade note).

### Option 2: Reuse `project.rigor` (warn under `easy`, as the `sdd` step does)
- Summary: map rigor presets to the QA step's severity.
- Pros: no new key.
- Cons: cannot turn the check off; ties an unrelated preset to QA; changes behaviour of existing `easy` projects. Rejected by the spec.

### Recommended Approach
- Selected option: Option 1.
- Rationale: the spec defines it, and `parity_proof` already proves the pattern end to end.

## Scope
- In scope: the config key and its validation, the resolved state value, the `qa` step behaviour per value, the tests, and the docs listed in spec requirement 4, plus three existing sentences that would otherwise say the ship always stops on missing or stale cases (`docs/concepts/lifecycle.md:111`, `docs/guides/qa.md:284`, `docs/guides/qa.vi.md:248`).
- Out of scope: the changelog entry (written at release from the closed epic, see Notes); gin-qa; the `parity` step.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Track 2 documents and validates against the key Track 1 adds (config.full.yaml must pass the new schema), so the two tracks run one after the other.
```

## Tasks
### Track 1: qa_check setting and qa step behaviour
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/project.py:44,83` (field and resolution)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schemas.py:243` (enum)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/ship.py:643-658` (`qa` step)
  - Modify `docs/reference/json.md:39` (new `project.qa_check` row, required by `test_json_contract`)
  - Modify `docs/reference/json.vi.md:39` (Vietnamese twin of the row)
  - Test `tests/workflow_core/test_project_settings.py`
  - Test `tests/workflow_core/test_ship_cli.py:660-726` (`TestSddAndQa`)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to three modules with an existing twin (`parity_proof`) to copy; every branch of the step is listed in the spec.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_project_settings.py tests/workflow_core/test_ship_cli.py tests/workflow_core/test_json_contract.py tests/workflow_core/test_config_examples.py` passes; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - `ProjectSettings.qa_check: str = "block"`, declared right after `parity_proof`, so `to_dict()` and therefore `gin state --format json` report it as `project.qa_check` with no change to `lifecycle_cli.py`.
  - Resolution copies `parity_proof`: `qa_check="off" if project.get("qa_check") is False else str(project.get("qa_check", "block"))`, under the existing `# YAML reads an unquoted \`off\` as False.` comment.
  - Schema: `"qa_check": {"enum": ["off", "warn", "block", False]}` after `parity_proof` in the `project` properties. `schema_version` does not change.
  - The `qa` step checks, in this order: not the SDD layout → `skipped`, `QA check (not the SDD layout)`; `qa_check == "off"` → `skipped`, `QA check (project.qa_check is off)`, before looking up `gin-qa`, so it never runs; no `gin-qa` → `skipped`, `QA check (gin-qa is not on PATH)`; `OSError` → skipped as today; exit 0 → `ok` as today; exit 2 → skipped as today; exit 1 under `warn` → `StepResult("qa", "warn", "gin-qa cases check", cause=<findings>)` with no `next`; exit 1 otherwise → today's `failed` result, `next="fix the missing or stale cases, then run gin ship check again"`.
  - The step reads the mode as `str(context.state.get("project", {}).get("qa_check", "block"))`, like `parity`.
  - json.md row text: `` | `project.qa_check` | string | Whether a failed QA case check stops `gin ship`: `off`, `warn`, or `block`. | ``; json.vi.md row: `` | `project.qa_check` | chuỗi | Lần kiểm tra case QA thất bại có chặn `gin ship` hay không: `off`, `warn`, hoặc `block`. | ``. Both go right after the `project.parity_proof` row.
- **Interfaces**:
  - `ProjectSettings.qa_check: str` (`"off" | "warn" | "block"`, default `"block"`).
  - `ship.qa(context: Context) -> StepResult` keeps its signature; new outcomes `("skipped", "QA check (project.qa_check is off)")` and `("warn", "gin-qa cases check", cause=...)`.
- **Tests**:
  - `test_project_settings.py`, new class `TestQaCheck`:
    - `test_qa_check_defaults_to_block`: `project_settings({}).qa_check == "block"` and `project_settings({"project": {}}).to_dict()["qa_check"] == "block"` (US-3, `gin state` value).
    - `test_qa_check_accepts_off_warn_block_and_yaml_false`: `"off"`, `"warn"`, `"block"`, `False` validate with `validate_portable_config` (`schema_version` `"2.11"`) and resolve to `off`, `warn`, `block`, `off`.
    - `test_qa_check_rejects_another_value`: `"strict"` and `True` raise `ConfigValidationError`.
  - `test_ship_cli.py`, `TestSddAndQa` (extend the `sdd` helper with an optional `qa_check: str = ""` that appends `  qa_check: <value>\n` to the `project:` block when set):
    - `test_qa_off_skips_without_running_gin_qa`: for both `off` (unquoted, read by YAML as `false`) and `'"off"'`, a fake `gin-qa` that exits 1 is not called for `cases` (`calls(self.bin)`), the step is `skipped` with detail `QA check (project.qa_check is off)`, and the exit code is 0 (US-1).
    - `test_qa_warn_turns_exit_1_into_warn`: exit 1 with `{"findings": ["TC-1 stale"]}` gives code 0, status `warn`, detail `gin-qa cases check`, cause containing `TC-1 stale` (US-2).
    - `test_qa_warn_exit_0_is_ok`: exit 0 under `warn` gives status `ok` (US-2).
    - `test_qa_exit_1_fails` (extended): for unset and `block`, code 1, status `failed`, cause containing `TC-1 stale`, and `next` equal to `fix the missing or stale cases, then run gin ship check again` (US-3).
    - The existing `test_qa_exit_2_is_skipped` and `test_qa_without_the_sdd_layout_is_skipped` stay and pass unchanged.

### Track 2: Document project.qa_check
- **Dependencies**: Track 1
- **Files**:
  - Modify `docs/reference/config.md:85` (new `qa_check` row in the `project` table)
  - Modify `docs/reference/cli.md:863` (step 8, `qa`, of `gin ship check`)
  - Modify `plugins/gin-workflow/src/examples/config.full.yaml:17` (example key)
  - Modify `plugins/gin-workflow/src/skills/ship/SKILL.md:18` (the `skipped`/`warn` `qa` line)
  - Modify `plugins/gin-workflow/src/skills/qa-track/SKILL.md:16-18` (Ship check section)
  - Modify `docs/concepts/lifecycle.md:111` (ship sentence)
  - Modify `docs/guides/qa.md:284` (tester gate sentence)
  - Modify `docs/guides/qa.vi.md:248` (Vietnamese twin)
- **Provider role**: `docs`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** mechanical text replacements whose exact wording is given in the Steps.
- **Acceptance criteria**: every replacement below is applied verbatim; `python3 -m pytest -n auto tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/workflow_core/test_config_examples.py tests/workflow_core/test_token_budget.py tests/workflow_core/test_harness_packaging.py tests/workflow_core/test_retired_*_sweep.py` passes; review approved.
- **Estimated complexity**: low
- **Decisions**:
  - The Steps' quoted text is the page text; do not reword or extend it.
  - `config.full.yaml` shows the default, `qa_check: block`, unquoted.
  - The ship skill keeps the words `skipped` and `` `qa-track` `` (`test_ship_runs_the_gin_qa_check`), and the qa-track skill keeps `gin-qa cases check --change <epic>`.
- **Interfaces**: none (docs only).
- **Tests**: no new tests; the docs, config example, token budget, and packaging tests listed in the acceptance criteria must pass.
- **Steps**:
  1. `docs/reference/config.md`: after the `parity_proof` row of the `project` table (line 85), insert the row:
     `` | `qa_check` | `off`, `warn`, `block`: what a failed QA case check (`gin-qa cases check` exit 1) does to the `qa` step of [`gin ship check`](cli.md#gin-ship-check) (nothing, a warning, a failure); an unquoted `off` in YAML is accepted | `block` | ``
  2. `docs/reference/cli.md` line 863: replace the whole `8. \`qa\`: ...` line with:
     ``8. `qa`: with the SDD layout and `gin-qa` on PATH, unless `project.qa_check` is `off`, runs `gin-qa cases check --change <epic> --format json`. Exit 1 fails with its findings under `block`, the default, and warns with them under `warn`; exit 2 skips the step with its message. Otherwise it is skipped as `QA check (<reason>)`: not the SDD layout, the key is `off`, or no `gin-qa`.``
  3. `plugins/gin-workflow/src/examples/config.full.yaml`: after the line `  parity_proof: "off"`, add the line `  qa_check: block`.
  4. `plugins/gin-workflow/src/skills/ship/SKILL.md` step 1: replace the sentence `` A `skipped` `qa` step means: tell the user the QA check was skipped (the `qa-track` skill, Ship check, covers a failed one). `` with `` A `skipped` `qa` step means: tell the user the QA check was skipped; a `warn` one lists missing or stale cases that `project.qa_check: warn` lets through (the `qa-track` skill, Ship check, covers a failed one). ``
  5. `plugins/gin-workflow/src/skills/qa-track/SKILL.md`, section `## Ship check`: replace its paragraph with:
     ``With `gin-qa` on PATH, `project.layout: sdd`, and `project.qa_check` not `off`, run `gin-qa cases check --change <epic> --format json`. Exit 1 (missing or stale cases) stops ship with its findings under `project.qa_check: block`, the default, and only warns under `warn`; exit 2 (usage or environment error) is reported and the check counts as skipped. Without gin-qa or the SDD layout, or with `project.qa_check: off`, ship says the QA check was skipped.``
  6. `docs/concepts/lifecycle.md` line 111: replace `` `ship` also runs `gin-qa cases check`, stops on missing or stale cases, and otherwise reports the check as skipped. `` with `` `ship` also runs `gin-qa cases check`, stops on missing or stale cases (only warns with `project.qa_check: warn`; `off` skips the check), and otherwise reports the check as skipped. ``
  7. `docs/guides/qa.md` line 284: replace `` `/gin:ship` runs `gin-qa cases check` itself and stops on missing or stale cases, `` with `` `/gin:ship` runs `gin-qa cases check` itself and, with `project.qa_check` at its default `block`, stops on missing or stale cases, ``
  8. `docs/guides/qa.vi.md` line 248: replace `` `/gin:ship` tự chạy `gin-qa cases check` và dừng khi có case thiếu hoặc lỗi thời, `` with `` `/gin:ship` tự chạy `gin-qa cases check` và, khi `project.qa_check` ở mặc định `block`, dừng khi có case thiếu hoặc lỗi thời, ``
  9. Run the test command of the acceptance criteria and fix any failure it names, keeping the Steps' wording.
  10. Commit with `docs(qa-check): document project.qa_check (gin-workflow-8s4u)`.

## Integration
- **Branch**: feat/qa-check-switch
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes (the whole suite; `verify.run_at: host` runs it on CI after push to master).
- [ ] `python3 -m pytest -n auto tests/workflow_core/test_retired_*_sweep.py` passes after the docs edits.
- [ ] Manual: in a scratch SDD repo with a fake `gin-qa` that exits 1, `gin ship check` prints the `qa` step as `skipped` under `qa_check: off`, `warn` under `warn`, `failed` under `block`; `gin state --format json` shows `project.qa_check`.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply exclusively to the Parent Bead. Individual track beads must close upon passing tests and code review to unblock downstream dependent tracks.
- Changelog: entries are written at release from closed epics (`docs/contributing.md`, release step 2). The epic's close reason must say that `project.qa_check` was added and carry the upgrade note: remove `project.qa_check` from `.agent-workflow/config.yaml` before installing an earlier gin.
