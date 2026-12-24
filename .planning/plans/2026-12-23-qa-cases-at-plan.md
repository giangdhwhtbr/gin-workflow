# Plan: gin orchestrate names the gin-qa cases no track owns

Epic: gin-workflow-60uw
Spec: `.planning/specs/2026-12-23-qa-cases-at-plan-design.md`

## Goal

`gin orchestrate`, with and without `--check`, reports each requirement of an SDD change that has missing, stale, or obsolete gin-qa cases and no qa track, with the severity of `project.qa_check`.

## Architecture

Phase 1 of `gin orchestrate` (`_check` in `workflow_core/orchestrate.py`) already collects `findings` (exit 1) and `warnings` (the run continues). One new helper runs `gin-qa cases plan --change <epic> --format json`, compares its rows with the tracks `read_plan` returned (`TrackSpec.provider_role`, `TrackSpec.requirements`), and returns lines. `_check` puts them in one of the two lists. The plan skill and `plan-schema.md` state the rule that the check enforces.

## Tech Stack

Python 3 standard library, unittest run through `python3 -m pytest -n auto`; Markdown docs and skills.

## Global Constraints

- `block` is the default, so an SDD project with gin-qa whose plan has no qa track for its case work now stops at orchestrate instead of at ship. The ways through are a qa track or `project.qa_check: warn`.
- No new config key, no migration, and no `schema_version` change.
- The JSON output gets no new key: findings go to `diagnostics` and warnings to `warnings`.
- The plan stage stays inside its fixed budget of 12,000 characters.
- Out of scope: creating the qa track automatically, any change to gin-qa, and any change to the `qa` step of `gin ship check`, its `next:` line included.

## Objective

In an SDD repository with `gin-qa` on PATH, `gin orchestrate --check` on a plan without a qa track exits 1 and names each REQ-ID with case work. It prints `check: no findings` once a qa track names them all. `warn`, `off`, team lanes, a missing `gin-qa`, and a broken one behave as US-2 and US-3 of the spec say.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: missing, stale, or obsolete cases are first reported by the `qa` step of `gin ship check`, after every track is closed (GitHub #68).
- Success criteria: spec requirements 1-10 and the acceptance criteria of US-1, US-2, and US-3 hold, proven by the tests named in Track 1.
- Constraints: see Global Constraints.
- Non-goals: see the out-of-scope item of Global Constraints.

## Approach Options
### Option 1: A helper in `orchestrate.py`, called by `_check`
- Summary: the check runs in phase 1 beside `_sdd_findings` and reuses the plan, epic, config, and team that `_check` already read.
- Pros: `--check` and the full run share it; nothing is written before it; no new module.
- Cons: `orchestrate.py` grows by about 45 lines.

### Option 2: Share one gin-qa runner with the `qa` step of `ship.py`
- Summary: move the subprocess call of `ship.qa` and the new one into a common module.
- Pros: one place starts gin-qa.
- Cons: the commands (`cases check`, `cases plan`), exit codes, and results differ, so only the `subprocess.run` line is shared; it touches the ship step, which the spec excludes.

### Recommended Approach
- Selected option: Option 1.
- Rationale: the smallest change that meets the spec, and it leaves `ship.py` untouched.

## Scope
- In scope: the check, its tests, one clause in the plan skill, one note in `plan-schema.md`, and the docs of spec requirement 10.
- Out of scope: `docs/changelog.md` (written at release, see Notes), `ship.py`, gin-qa.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: The plan has one track; the skill and docs text describes the check and is reviewed with it.
```

## Tasks
### Track 1: Case ownership check in gin orchestrate
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/orchestrate.py:384-476` (new helpers after `_sdd_findings`; the call in `_check`)
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md:28` (step 8)
  - Modify `plugins/gin-workflow/src/skills/plan/plan-schema.md` (the `Provider role` line of Track 1)
  - Modify `docs/reference/cli.md:150-162` (check list of `gin orchestrate`)
  - Modify `docs/reference/config.md:86` (`qa_check` row)
  - Modify `docs/concepts/lifecycle.md:113` (QA sentence)
  - Modify `docs/guides/qa.md:82` (`gin-qa cases plan` item)
  - Modify `docs/guides/qa.vi.md:82` (Vietnamese twin)
  - Test `tests/workflow_core/test_orchestrate_modes.py:38-42,535-660`
  - Test `tests/workflow_core/test_skill_routing.py:868`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to one function of one module with a clear spec; the branches, messages, and page texts are all given below.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_orchestrate.py tests/workflow_core/test_orchestrate_modes.py tests/workflow_core/test_orchestrate_team.py tests/workflow_core/test_skill_routing.py tests/workflow_core/test_assignments.py tests/workflow_core/test_token_budget.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/workflow_core/test_retired_*_sweep.py` passes; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Condition, in `_check`: `sdd and spec_id and epic and qa_check != "off"`, where `qa_check` is `project_settings(config.to_dict()).qa_check`. The `project_settings` call that reads `worktree` further down is reused, not repeated. The block goes after `matched, warnings = _match(...)` and the `_steps_warnings` line, because `epic` and `warnings` exist only there.
  - `gin-qa` is found with `tool("gin-qa", root)`. `None` returns no lines and no warning.
  - The command runs with `cwd=root`, `stdin=subprocess.DEVNULL`, `encoding="utf-8"`, `errors="replace"`, and `timeout=_QA_TIMEOUT` (60 seconds, like the `bd` call of `_tracker`).
  - Rows are read as `found[state]` for `missing`, `stale`, `obsolete`, and `str(row["req"])` in each row. A missing key or another shape is unreadable output, not empty work.
  - Owned: a track with `provider_role == "qa"` whose `requirements` holds the REQ-ID. `Files:` and tracks of other roles do not count.
  - One line per unowned REQ-ID, in the order gin-qa first lists it (missing, then stale, then obsolete), with its distinct states in that same order: `QA: REQ-DEMO-001 has missing, stale test cases and no qa track; name it on the Requirements: line of a track with Provider role: qa`.
  - One warning for a `gin-qa` that cannot start, times out, exits non-zero, or prints unreadable output: `QA: gin-qa cases plan failed: <cause>; the case check was skipped`. `<cause>` is the exception text, the first non-blank line of stderr (else stdout, else `exit <code>`) for a non-zero exit, or `it printed no readable JSON`. `run` adds the `warning: ` prefix.
  - The unowned lines go to `warnings` when `qa_check` is `warn`, or when `team is not None` and the plan declares lanes (`doc.lanes`) or is a lane plan (`plan_lane(path)`). Otherwise they go to `findings`. A team plan without a `## Lanes` section keeps findings, because no other plan can hold its qa track.
  - Page texts, used verbatim:
    - `SKILL.md` step 8, inserted before `. Fix inline.`: `` , and with `project.layout: sdd` and gin-qa on PATH each REQ that `gin-qa cases plan --change <epic>` lists is on the `Requirements:` line of a track with `Provider role: qa` ``
    - `plan-schema.md`: ``- **Provider role**: `backend` (`qa` for test cases: with the SDD layout and gin-qa, each REQ with missing, stale, or obsolete cases is on the `Requirements:` line of a `qa` track)``. The note has no nested parentheses, so `plan_reader._plain` still reads `backend` from a copied line.
    - `cli.md`, a new last item of the check list: ``- With the SDD layout and `gin-qa` on PATH, unless `project.qa_check` is `off`: `gin-qa cases plan --change <epic>` lists a requirement as `missing`, `stale`, or `obsolete`, and no track with `Provider role: qa` names it on its `Requirements:` line. Each such REQ-ID gives one line. It is a finding under `block`, the default, and a `warning:` line under `warn`. In team mode a plan that declares lanes and a lane plan give warnings under `block` too, because the plan of another lane can hold the qa track. A `gin-qa` that fails, runs longer than 60 seconds, or prints no readable JSON gives one `warning:` line, and the run continues.``
    - `config.md` row: ``| `qa_check` | `off`, `warn`, `block`: what a failed QA case check (`gin-qa cases check` exit 1) does to the `qa` step of [`gin ship check`](cli.md#gin-ship-check), and what case work that no qa track owns does to [`gin orchestrate`](cli.md#gin-orchestrate) (nothing, a warning, a failure); an unquoted `off` in YAML is accepted | `block` |``
    - `lifecycle.md`, a new sentence after `and otherwise reports the check as skipped.`: `` `gin orchestrate` follows the same key when it reports each requirement whose missing, stale, or obsolete cases no qa track owns. ``
    - `qa.md`, appended to the `gin-qa cases plan` item: `` With the SDD layout, `gin orchestrate` runs it for the change and reports each requirement listed here that no track with `Provider role: qa` names on its `Requirements:` line; `project.qa_check` decides whether that stops the run. ``
    - `qa.vi.md`, appended to the same item: `` Với layout SDD, `gin orchestrate` chạy lệnh này cho change và báo từng requirement được liệt kê ở đây mà không track nào có `Provider role: qa` nêu trên dòng `Requirements:` của nó; `project.qa_check` quyết định việc đó có dừng lần chạy hay không. ``
- **Interfaces**:
  - `_QA_TIMEOUT = 60`, a module constant of `orchestrate.py`.
  - `_case_work(root: Path, executable: str, epic: str) -> dict[str, list[str]] | str`: the states by REQ-ID, or the cause of a failure.
  - `_qa_findings(root: Path, epic: str, tracks: Sequence[TrackSpec]) -> tuple[list[str], list[str]]`: the unowned lines, and the failure warning when there is one.
  - `_check` keeps its signature and return value.
- **Tests**:
  - Fixtures in `test_orchestrate_modes.py`:
    - `ROLES` gets a `qa` role with `preferred: [main_harness]`; without it a qa track gives `unknown provider role: qa`.
    - `track(...)` gets a keyword `role: str = "backend"` for its `Provider role` line.
    - `SddBase.setUp` puts a `fake_cli` `gin-qa` first on PATH (`self.bin`, with `path_with`, as `ShipCheckCase.setUp` does) that answers `cases plan` with three empty lists, so no test of the class reaches an installed gin-qa.
    - `SddBase.case_work(self, **rows)` rewrites that fake's answer from REQ-ID lists, for example `case_work(missing=["REQ-DEMO-001"])`; `SddBase.qa_check(self, value)` sets `project.qa_check` in the test repository's config.
  - New class `SddQaTests(SddBase)` on the markdown backend:
    - `test_unowned_case_work_is_a_finding`: for `missing`, `stale`, and `obsolete` each, with the key unset and with `block`, `--check` exits 1 and `diagnostics` is exactly the line above with that state; `calls(self.bin)` holds one `cases plan --change <epic> --format json` per run. The backend tracks of `ready()` already name the REQ-IDs, so this also proves that another role does not own them.
    - `test_one_finding_names_every_state`: a REQ-ID in `missing`, `stale` twice, and `obsolete` gives one line with `missing, stale, obsolete`.
    - `test_a_qa_track_that_names_every_req_passes`: a third track with `role="qa"` naming each listed REQ-ID gives exit 0, status `checked`, and no warning; in text format the output is `check: no findings`. With one REQ-ID left out, only that one is reported.
    - `test_the_run_without_check_creates_nothing`: after `ready()`, a run without `--check` exits 1 with the same finding, and `self.beads()` is unchanged.
    - `test_warn_continues`: `qa_check: warn` gives exit 0, no diagnostics, and the line in `warnings`; in text format it starts with `warning: QA: `.
    - `test_off_does_not_run_gin_qa`: unquoted `off` gives exit 0, no warning, and no `gin-qa` entry in `calls(self.bin)`.
    - `test_team_lanes_give_warnings`: in team mode with the key unset, a lead plan that declares lane api with a track in it, and a lane plan (`team_lane_plan`, moved to `SddBase`), each have the line in `warnings` and none in `diagnostics`.
    - `test_team_plan_without_lanes_keeps_the_finding`: a team plan with no `## Lanes` section has the line in `diagnostics`.
    - `test_legacy_layout_does_not_run_gin_qa`: with `artifacts.layout: legacy`, `calls(self.bin)` has no `gin-qa` entry.
    - `test_without_gin_qa_nothing_is_printed`: `orchestrate.tool` patched to return `None` for `gin-qa` gives exit 0 and empty `diagnostics` and `warnings`.
    - `test_a_broken_gin_qa_is_one_warning`: exit 2 with stderr, exit 1 with no output, text that is not JSON, JSON `null`, JSON without `obsolete`, a path that cannot start (`orchestrate.tool` patched), and a timeout (`orchestrate._QA_TIMEOUT` patched to 0.001) each give exit 0 and exactly one warning that starts with `QA: gin-qa cases plan failed: ` and holds the cause.
    - `test_a_broken_gin_qa_keeps_the_other_findings`: exit 2 together with a track without `Effort:` gives exit 1 with only the effort finding in `diagnostics`.
  - `test_skill_routing.py`, `test_plan_gives_case_work_to_a_qa_track`: step 8 of `skills/plan/SKILL.md` holds `gin-qa cases plan --change <epic>` and `Provider role: qa`; the `Provider role` line of `plan-schema.md` holds `` `qa` track ``, and `plan_reader._plain` of its value is `backend`.

## Integration
- **Branch**: feat/qa-cases-at-plan
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes (the whole suite; `verify.run_at: host` runs it on CI after the push).
- [ ] `PYTHONPATH=plugins/gin-workflow/src/scripts python3 -m workflow_core.budget --report` shows `plan` under 12,000 characters.
- [ ] Manual: in a scratch SDD repository with the installed gin-qa and one `ADDED` requirement without a case, `gin orchestrate --check` from this checkout names that REQ-ID and exits 1; after a qa track names it, the output is `check: no findings`.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead. The track bead closes upon passing tests and code review.
- Changelog: the section of the next release is written at release time from closed epics. The close reason of this epic must carry the upgrade note: with the SDD layout and gin-qa, `gin orchestrate` now stops on case work that no qa track owns, also on a second run of a plan approved before the upgrade; add a qa track or set `project.qa_check: warn`.
