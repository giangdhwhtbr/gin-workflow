# Plan: One-call stage brief

Spec: `.planning/specs/2026-11-30-stage-brief-design.md`
Epic: gin-workflow-stage-brief

## Objective

A stage learns its state and only the rules that apply to this project from one fast call. `gin stage <name>` prints a text brief: preflight, the state values the stage reads, the sections of the stage contract it needs, and one fragment per mode that is on. The nine stage skills inline it on Claude Code (`` !`gin stage <name>` ``) with a one-sentence fallback for every other case, and lose the preflight block, the forced read of `references/stage-contract.md`, and their mode-only lines. `gin state` makes one `bd` call while a track is open and two once every track is closed (spec TQ-1). `gin setup doctor` finishes in under 5 seconds on this repository.

Architecture: a new module `workflow_core/stage_brief.py` builds the brief from `state_payload` (no tracker call of its own), section cuts of `references/stage-contract.md`, and fragment files under `plugins/gin-workflow/src/templates/stage/`. The tracker changes sit in `lifecycle_cli.py` (`_delivery_state`, `_learn_comment_warning`) and `review_ledger/cleanup.py`.

Tech stack: Python 3 standard library, pytest, Markdown, Claude Code skill shell injection.

## Global Constraints

From the spec; they bind every track.

- The JSON of `gin state` gains no key and loses none (gin-console reads it).
- `gin stage` exits 0 for every project state, reports problems in its text, and exits 2 only for an unknown stage name or bad arguments. An inline command that exits non-zero aborts the whole skill on Claude Code.
- `gin stage` makes no tracker call beyond the ones `state_payload` makes.
- The brief is text, not JSON. A mode that is off adds nothing to it.
- Out of scope: rewriting skill prose (`gin-workflow-skill-audit`), new modes, the `team` and `sdd` skills and their references (`lanes.md`, `workspace.md`, `hosts.md`), `gin task ready`.
- A team project gets every rule the nine skills hold for team mode today, through the `team` fragments. The brief names the `team` skill where a stage has to read it.
- No rule is lost: every mode line removed from a skill appears in the brief of a config with that mode (inventory test, tracks 5 and 6).
- Skill chain caps stay as they are (`test_token_budget.py`). The brief gets its own two caps, set in track 6 from measured text.
- The other harness builds receive the same skill files; there the inline line is literal text and the fallback sentence applies. No installer change: `templates/` is already copied to every build (`copy_src`, `copy_bundle_dirs`).
- Line ranges are against master of 2026-11-30.
- Text written into skills, templates, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. The developer works test first: it writes each named test, sees it fail, writes the change, and sees it pass, then commits. No track runs on the weakest model, so none carries `Steps`.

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

- Problem statement: each of the nine stage skills opens with the same 482-character preflight block and a forced read of the 3,103-character stage contract, then runs `gin state` (up to three `bd` calls at ship). The skills carry about 8,700 characters of mode-only text (team, workspace, SDD, review ledger, harness) that a solo project reads on every run. The plan chain is at 11,993 of 12,000. `gin setup doctor` takes 53 seconds here: 34 sequential `bd show` calls, one per review ledger, in the dry run of the ledger cleanup (measured 2026-11-30 with a logging `bd` on `PATH`).
- Success criteria: each bullet of the spec's "Testing" section, with a test named below.
- Constraints: the section above.
- Non-goals: the spec's "Out of scope" list.

## Approach Options

### Option 1: one module renders the brief from `state_payload`, the contract file, and fragment files

- Summary: `stage_brief.render` calls `state_payload` once, cuts named `##` sections out of `references/stage-contract.md`, and appends `templates/stage/<stage>.<mode>.md` for each mode that is on.
- Pros: the contract keeps one copy, so skills that still link it and the brief cannot drift; fragments are plain Markdown that the inventory test can read; no tracker call of its own.
- Cons: the contract's `##` headings become an interface the code depends on.

### Option 2: a generated shared template copied from the contract at build time

- Summary: a build step writes `templates/stage/contract.md` from the reference, as the spec sketches.
- Pros: the command reads only templates.
- Cons: two copies of the same text and a build step that both installers and the marketplace (which has no build step) must run; a stale copy goes unnoticed.

### Recommended Approach

- Selected option: Option 1.
- Rationale: the marketplace install serves `plugins/gin-workflow/src` with no build step, so a generated copy would need committing and a drift test. Reading the reference directly meets the spec's intent ("`references/stage-contract.md` stays the source") with one copy. A test pins the section headings the code cuts by.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list; `plan/plan-schema.md` and `references/epic-kinds.md` keep their text (they are formats and references linked from the skills, not the nine skills; `gin-workflow-lean-plans` edits the schema next).

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: The brief builds on the state call of track 1; the skills inline the brief of track 3; the two fragment tracks edit the same tests in turn
```

## Tasks

### Track 1: One tracker call per `gin state` while a track is open

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/lifecycle_cli.py:119-157` (`_bead_closed`, `_delivery_state`), `:494-540` (`_learn_comment_warning`), `:542-571` (`_knowledge_warning`), `:574-697` (`state_payload`)
  - Modify `tests/workflow_core/test_lifecycle_cli.py:870-935` (`_us6_warnings`, `_beads_learn_warnings`: they patch `_delivery_state` with a three-value tuple and feed comments through a `comments` call)
  - Modify `tests/workflow_core/test_prime_team.py:77` (patches `_delivery_state` with a three-value tuple)
  - Test `tests/workflow_core/test_lifecycle_cli.py`, `tests/workflow_core/test_prime_team.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** a bounded change in one module, but the delivery gates have four paths (no epic, standalone bead, open tracks, all closed) and a tracker failure on each, which must keep their results exactly.
- **Acceptance criteria**: spec TQ-1; the "Call count" bullet of the spec's "Testing" section for `gin state`; every existing test of `test_lifecycle_cli.py`, `test_prime.py`, and `test_prime_team.py` passes, with only the helpers listed under Files changed: the three patches return a four-value tuple, and `_beads_learn_warnings` puts its comments into that fourth value (the epic record) instead of answering a `comments` call.
- **Estimated complexity**: medium

Interfaces:

```python
# lifecycle_cli.py
def _epic_record(repo_path: Path, epic: str, *, comments: bool) -> tuple[Mapping[str, Any] | None, str | None]: ...
# returns the epic's `show` record (with "comments" when asked and the backend is beads) or the tracker cause

def _delivery_state(repo_path, events, workflow_id, epic=None
                    ) -> tuple[dict[str, bool | None], bool | None, str | None, Mapping[str, Any] | None]: ...
# the fourth value is the epic record it read, or None when it read none

def _knowledge_warning(repo_path, config, events, workflow_id, gates, epic=None,
                       epic_record: Mapping[str, Any] | None = None) -> str | None: ...
```

Decisions:

- With an open non-prep track, `_delivery_state` makes exactly one call, `list --parent <epic> --all --limit 0`, as today.
- When every non-prep child is closed, or the epic has no children, it makes one more call, `show <epic> --include-comments` on the beads backend and `show <epic>` on the markdown backend (`task_markdown.query` does not take the flag). It returns that record.
- `_learn_comment_warning` reads `comments` from the record it is given and makes no call. When the record has no `comments` key (markdown, or a tracker failure), it returns `None`, as a failing `comments` call does today.
- `state_payload` passes the record from `_delivery_state` to `_knowledge_warning`; `gin prime` (`warnings=False`) is unchanged.
- `_bead_closed` stays for its other caller (`:379`, `record orchestration-ready`). The other callers of `_delivery_state`, `lifecycle_cli.py:178` and `specs_migrate.py:70`, read `[0]` and keep working with the fourth value.
- Team mode (`shared_gates`) is out of this count; its calls do not change.

Tests (`test_lifecycle_cli.py`, with `fake_cli` and `calls` from `team_fixtures.py` and `tasks_backend` patched to `beads`, as `_record_with_fake_bd` does):

- `test_state_with_an_open_track_calls_bd_once`: a recorded epic with one open and one closed child; `gin state --format json` makes one call, `list --parent`. This pins today's behaviour and passes before the change; it guards against a regression.
- `test_state_with_every_track_closed_calls_bd_twice`: the second call is `show <epic> --include-comments --json`; `shipped` follows the epic's status.
- `test_learn_warning_reads_comments_from_the_epic_record`: a `[gin learn]` comment in the show record and no commit to the knowledge folder gives the warning of today; no `comments` call is made.
- `test_standalone_bead_reads_the_show_record_once`: no children; one `list` and one `show`.
- `test_tracker_failure_on_show_keeps_shipped_unknown`: the `show` call exits 1; `shipped` is `None` in the gates and the cause is in `warnings`, as today.
- `test_state_json_keys_are_unchanged`: the sorted top-level keys of the payload equal the list of today (`catalog`, `decision`, `epic`, `evidence`, `gates`, `harness`, `is_session_harness_override`, `original_harness`, `project`, `recent_quick`, `remedies`, `review_waivers`, `sessions`, `stage`, `warnings`, `workspace`).

### Track 2: Batched bead statuses in the review ledger cleanup

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/review_ledger/cleanup.py:34-100` (`_load_issues_cache`, `_query_beads_status`), `:218-300` (`cleanup_review_ledgers`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/setup_service.py:557-576` (the review ledger check)
  - Test `tests/review_ledger/test_cleanup.py`, `tests/workflow_core/test_setup_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one batching change with a measured cause and a fixed target; the cleanup's fallback order stays as it is.
- **Acceptance criteria**: the `gin setup doctor` bullet of the spec's "Testing" section; `gin setup doctor --format json` on this repository finishes in under 5 seconds, measured before and after with the command in Validation; `checks.review_ledgers` and `stale_count` on this repository are the same before and after.
- **Estimated complexity**: medium

Interfaces:

```python
# review_ledger/cleanup.py
def _batch_statuses(bead_ids: Sequence[str], repo_root: Path) -> dict[str, str]: ...
# one `bd list --all --limit 0 --id <a,b,...> --json`; {} when bd is missing or fails
```

Decisions:

- The measured cause (2026-11-30): the dry run makes one `bd show` per ledger, sequentially, about 1.5 s each (34 ledgers, 53 s). `bd list --id` answers many ids in one call of about 1.5 s (`.planning/knowledge/beads-call-costs.md`).
- With `all_closed=True`, `cleanup_review_ledgers` collects the candidate ids first, calls `_batch_statuses` once, and passes the result to `is_bead_closed` and on to `_query_beads_status`.
- The batch result is a separate dict, not merged into `issues_cache` (built from `.beads/issues.jsonl`, which can be stale). `_query_beads_status` gains a `batch: Mapping[str, str] | None` argument and looks an id up in this order: the batch; then, only when the batch call failed, `bd show`; then the JSONL cache, as today. An id missing from a batch call that succeeded is not a bead (for example `.planning/reviews/2026-11-07-process-review`), so it is reported as not found without a `bd show`, and `is_bead_closed` goes on to its git fallback as today. The single-bead path (`bead_id=...`) keeps one `bd show`.
- Before changing anything, the developer times the phases of the dry run on this repository (status lookups, `git ls-remote origin`, the merge checks) and reports them. If the doctor is still at 5 seconds or more after batching and `git ls-remote origin` is the rest, the doctor's dry run skips the remote listing (`cleanup_review_ledgers(..., remote=False)`, a new keyword defaulting to `True`); stale ledgers that exist only as remote refs are then reported by `review-ledger.py cleanup --all-closed` itself, not by the doctor. Otherwise `remote` is not added.
- The before and after times go into the epic's notes (`gin task update gin-workflow-stage-brief --notes`) for the ship note.

Tests:

- `test_cleanup.py`: `test_all_closed_reads_every_status_in_one_bd_call` (three ledgers, a fake `bd` on `PATH`; one call, `list --all --limit 0 --id <three ids> --json`; no `show`); `test_an_id_missing_from_a_successful_batch_is_not_found_without_show`; `test_a_failing_batch_falls_back_to_each_show` (the results equal today's); `test_the_batch_wins_over_a_stale_jsonl_cache`.
- `test_setup_cli.py`: `test_doctor_review_ledger_check_makes_a_bounded_number_of_bd_calls` (five ledgers; the doctor makes at most one `bd list` and no `bd show`); `test_doctor_flags_stale_review_ledgers` stays green.

### Track 3: `gin stage <name>`

- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/stage_brief.py`
  - Create `plugins/gin-workflow/src/templates/stage/README.md` (what the folder holds and the file name rule)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:13-15` (`TOP_COMMANDS`), `:200-215` (dispatch)
  - Modify `docs/reference/cli.md:57-72` (a `## gin stage` section after `## gin state`)
  - Create `tests/workflow_core/test_stage_brief.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** a new command with a fixed output contract and many states to survive (no config, no workflow, tracker down, unknown stage), each of which must still exit 0.
- **Acceptance criteria**: the "`gin stage <name>`" and "Missing effective config" bullets of the spec's "Testing" section for a solo config; the "Call count" bullet for `gin stage`; `gin docs check` passes.
- **Estimated complexity**: high

Interfaces:

```python
# stage_brief.py
STAGES: tuple[str, ...]            # == workflow_core.budget.STAGES
MODES: tuple[str, ...] = ("team", "workspace", "sdd", "ledger", "native", "in-session")
SECTIONS: dict[str, tuple[str, ...]]      # stage -> contract `##` headings, in contract order
PROJECT_KEYS: dict[str, tuple[str, ...]]  # stage -> keys of state_payload()["project"]

def modes_of(payload: Mapping[str, Any]) -> list[str]: ...
def contract_sections(text: str, headings: Sequence[str]) -> str: ...
def render(repo_path: Path, stage: str, workflow_id: str | None, *, src: Path | None = None) -> str: ...
def main(argv: Sequence[str]) -> int: ...
```

```text
gin stage <name> [--workflow-id ID] [--repository PATH]
```

Brief layout (text; lines in angle brackets are filled, the rest is literal):

```text
Stage brief: <stage>
Workflow: <id> (<source>)
Stage: <stage>; decision: <decision>
Gates: requirement_confirmed=<s>, plan_approved=<s>, orchestration_ready=<s>, implementation_complete=<s>, shipped=<s>
Epic: <id or none>
Harness: <harness>
Project: <key>=<value>, ...
Warnings: <warning>; <warning>
Remedies: <remedy>; <remedy>

## Shared rules

<the contract sections of SECTIONS[stage], each with its own ## heading demoted to ###>

## Mode rules: <mode>

<the fragment>
```

Decisions:

- Preflight: when `.agent-workflow/generated/effective-config.yaml` is missing in the main checkout (`main_checkout(repo_path)`), the whole brief is one line, `Stage brief: <stage>: no effective config. Tell the user to run /setup once, and stop.`, with exit 0.
- Workflow: `--workflow-id` wins (source `flag`); else the newest binding of this session (`prime.resolve` with `CLAUDE_CODE_SESSION_ID`; source `this session`); else, because `/clear` starts a new session with no binding, the newest binding made in this folder whose workflow has no local `delivery.shipped` event (`prime.resolve` with `shipped=local_shipped(events, candidates)`, the candidates built as `prime.py:607-610` builds them; source `last session in this folder, <timestamp>`). `local_shipped` reads only the event log, so this lookup makes no tracker call. Else none. With none, the line reads `Workflow: none bound; pass --workflow-id <id>`, the `Stage`, `Gates`, and `Epic` lines are left out, and `state_payload` runs for `default-workflow` with `bind=False` only to read `project`, `harness`, and `workspace` (no recorded epic, so no tracker call).
- `state_payload` runs once, with `bind=True` only when `--workflow-id` was given, as `gin state` binds today.
- `Project:` lists `PROJECT_KEYS[stage]` in that order; `team` prints as `team=on` or `team=off`; a value missing from the payload prints `unknown`. `Warnings:` and `Remedies:` are left out when empty.

  | Stage | `PROJECT_KEYS` |
  |---|---|
  | discuss | `max_questions`, `layout`, `spec_review`, `team` |
  | plan | `layout`, `worktree`, `team` |
  | orchestrate | `worktree`, `layout`, `team` |
  | execute | `worktree`, `shape`, `layout`, `run_at`, `review_ledger`, `team` |
  | ship | `layout`, `review_ledger`, `team` |
  | review | `review`, `review_ledger`, `run_at`, `layout`, `max_cycles` |
  | workflow | none (the `Project:` line is left out) |
  | progress | `layout`, `review_ledger`, `team` |
  | quick | `layout`, `run_at`, `rigor`, `quick_max_files`, `team` |

- Contract sections, cut from `references/stage-contract.md` by `##` heading; the text before the first `##` (the title line and the one-action rule) always comes first:

  | Stage | `SECTIONS` |
  |---|---|
  | discuss | `State and gates`, `Evidence`, `Context`, `Git`, `Handoff` |
  | plan | `State and gates`, `Evidence`, `Approvals`, `Git`, `Handoff` |
  | orchestrate | `State and gates`, `Approvals`, `Git`, `Handoff` |
  | execute | `State and gates`, `Evidence`, `Approvals`, `Context`, `Git`, `Handoff` |
  | ship | `State and gates`, `Evidence`, `Approvals`, `Git`, `Handoff` |
  | review | `Evidence`, `Context`, `Git`, `Handoff` |
  | workflow | `State and gates`, `Handoff` |
  | progress | `State and gates`, `Handoff` |
  | quick | `State and gates`, `Evidence`, `Approvals`, `Context`, `Git`, `Handoff` |

- Modes from the payload: `team` when `project.team.enabled`; `workspace` when `workspace` is not null; `sdd` when `project.layout == "sdd"`; `ledger` when `project.review_ledger`; `native` when `harness` is `claude` or `antigravity`; `in-session` for `codex`, `opencode`, and `copilot`. A harness that is null adds neither.
- A fragment is `templates/stage/<stage>.<mode>.md`. A missing file adds nothing, so a mode that has no rule for a stage needs no file. Fragments are read as they are; nothing is filled in.
- Any exception after the preflight (config error, tracker cause, unreadable event log) still prints the brief: the state lines are replaced by `State unavailable: <cause>`, and the shared rules follow. Exit 0.
- `gin stage` with an unknown name prints `error: unknown stage <name>; one of <list>` to stderr and exits 2; argparse errors exit 2.
- `stage` joins `TOP_COMMANDS` and `UNPINNED`, and the dispatch imports `stage_brief.main`, as `ship` does. A pinned command exits 2 on a version mismatch (`cli.py:142-148`), which would abort the skill; `gin stage` instead checks the pin itself, as `gin prime` does, and puts `version_pin.message(...)` into the brief as its first `Warnings:` item.
- `docs/reference/cli.md` gains a `## gin stage` section: what it prints, the four parts, the flags, exit 0 vs 2, and that stage skills inline it.

Tests (`test_stage_brief.py`; repositories built as `test_lifecycle_cli.py` builds them, with `gin setup init --approve --non-interactive`):

- `test_every_stage_prints_a_brief_with_its_contract_sections`: for each stage, the brief starts with `Stage brief: <stage>` and holds exactly the `###` headings of its `SECTIONS` row.
- `test_the_contract_headings_the_brief_cuts_by_exist`: every heading in `SECTIONS` is a `## ` line of `references/stage-contract.md`.
- `test_a_solo_config_adds_no_mode_rules`: a solo config with harness `claude` gives only the `native` mode section (or none for a stage without a `native` fragment); no `Mode rules: team|workspace|sdd|ledger` heading.
- `test_modes_of_reads_each_mode_from_the_payload`: one case per mode and per harness group.
- `test_project_line_lists_the_stage_keys`: the plan brief holds `Project: layout=legacy, worktree=..., team=off`.
- `test_missing_effective_config_prints_one_line_and_exits_0`.
- `test_no_bound_workflow_prints_the_hint_and_makes_no_bd_call` (solo config, empty event log, fake `bd` on `PATH`; zero calls; in team mode `shared_gates` still calls the tracker).
- `test_after_clear_the_folder_binding_is_used` (an event log with a binding of another session id in this folder: the brief shows that workflow with source `last session in this folder`, and no tracker call is made to find it).
- `test_a_tracker_failure_still_prints_the_brief_and_exits_0`.
- `test_unknown_stage_exits_2`.
- `test_a_version_pin_mismatch_is_a_warning_and_exits_0` (a `.ginrc` pinned to an older version).
- `test_stage_brief_calls_bd_no_more_than_state`: with an open track, `gin stage execute --workflow-id <epic>` makes one call; with every track closed, two.
- `test_stage_command_is_documented` is covered by `test_docs_coverage` once `cli.md` has the section.

### Track 4: The nine skills inline the brief

- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/discuss/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/plan/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/orchestrate/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/execute/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/ship/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/review/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/workflow/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/progress/SKILL.md:6-8`, `plugins/gin-workflow/src/skills/quick/SKILL.md:6-8`
  - Modify `tests/workflow_core/test_token_budget.py:191-200` (`test_stage_skills_inline_setup_guard_and_contract_read`)
  - Modify `tests/install_smoke_test.sh:182`, `:272`
  - Test `tests/workflow_core/test_token_budget.py`, `tests/workflow_core/test_stage_handoff.py`
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** the same replacement and one frontmatter key in nine files, plus the tests that pin the old lines.
- **Acceptance criteria**: the "Each of the nine skills holds the inline line and the fallback sentence" bullet of the spec's "Testing" section; `python3 -m workflow_core.budget --report` before and after in the developer's report, each chain shorter by at least 3,300 characters (the 482-character block and the 3,103-character contract leave, about 260 characters of new lines arrive); `bash tests/install_smoke_test.sh` exits 0.
- **Estimated complexity**: medium

Decisions:

- Lines 6-8 of each skill (`## Before you start` and its two items) become two lines before the first `# ` heading:

  ```markdown
  !`gin stage <name> || true`

  1. Before anything else: if the text above is not a stage brief (a brief starts with `Stage brief:`), run `gin stage <name>` and follow its output. Add `--workflow-id <id>` when the user named a workflow that the brief does not show.
  ```

  with `<name>` the skill's stage name. The fallback is a numbered first step, not a pointer: a one-line pointer is not followed by models (`test_token_budget.py:192`, gin-workflow-hei), and on Codex, OpenCode, Copilot, and Antigravity it is the only path. `|| true` keeps the skill alive when `gin` is missing (exit 127).
- Each of the nine skills adds `allowed-tools: Bash(gin stage *)` to its frontmatter. Claude Code checks an inline command against the permission rules, and outside auto mode a result other than "allow" aborts the skill invocation; the key allows the one command while the skill runs. If a run in default permission mode (Validation) still prompts or aborts because of the `|| true` part, drop `|| true` from the nine lines and report it.
- A skill line that still says to read `references/stage-contract.md`, or names a contract section ("stage-contract Approvals", "stage-contract Git"), keeps the section name and drops the file: "the brief's Approvals". Skills that link the contract file for a reason other than the preflight keep the link.
- `budget.stage_chain` counts only the files a skill links (`_linked`: Markdown links and bare `references/...` paths), so the contract leaves a chain once no line of the skill links or names `references/stage-contract.md`. `budget.py` does not change. The inlined brief is not part of a chain; track 6 caps it on its own.
- The tests of `test_skill_routing.py` that pin contract text (`:345`, `:513`, `:638`, `:677`, `:694`) already read `references/stage-contract.md` directly and do not change.
- The smoke tests check `skills/orchestrate/SKILL.md` for `` !`gin stage orchestrate` `` instead of the old read line, in both the claude-code and codex builds.

Tests:

- `test_token_budget.py`: `test_stage_skills_inline_the_brief_and_the_fallback` replaces `test_stage_skills_inline_setup_guard_and_contract_read`: for each of the nine skills, `` !`gin stage <name>` `` and `If no stage brief appears above` occur before the first `\n# `, and `## Before you start`, `effective-config.yaml does not exist`, and `Read [references/stage-contract.md]` do not occur; the frontmatter has `allowed-tools: Bash(gin stage *)`. `test_every_skill_frontmatter_is_strict_yaml` stays green.
- `test_stage_handoff.py`: `test_the_contract_holds_the_handoff_rule` stays green, and `test_every_stage_brief_carries_the_handoff_rule` asserts `Next: /clear, then <command>` is in the brief of each stage.
- `test_each_stage_chain_within_budget` and `test_quick_chain_within_8000` stay green.

### Track 5: Mode rules leave discuss, plan, orchestrate, workflow, and quick

- **Dependencies**: Track 4
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/discuss/SKILL.md:14`, `:20-21`, `:26-28`
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md:16-17`, `:20-22`, `:26`, `:30`
  - Modify `plugins/gin-workflow/src/skills/orchestrate/SKILL.md:17`, `:22`, `:24`
  - Modify `plugins/gin-workflow/src/skills/quick/SKILL.md:12`, `:14`, `:19`, `:26-39`
  - Create `plugins/gin-workflow/src/templates/stage/discuss.team.md`, `discuss.workspace.md`, `discuss.sdd.md`, `discuss.native.md`, `discuss.in-session.md`, `plan.team.md`, `plan.workspace.md`, `plan.sdd.md`, `plan.native.md`, `plan.in-session.md`, `orchestrate.team.md`, `orchestrate.sdd.md`, `orchestrate.native.md`, `quick.team.md`, `quick.workspace.md`, `quick.sdd.md` (all under `plugins/gin-workflow/src/templates/stage/`)
  - Create `tests/fixtures/stage_brief/moved.json`
  - Modify `tests/workflow_core/test_token_budget.py:135-160` (`test_sdd_guidance_loads_on_demand`, `test_team_guidance_loads_on_demand`)
  - Modify `tests/workflow_core/test_skill_routing.py` (tests that pin moved text of these five skills)
  - Test `tests/workflow_core/test_stage_brief.py`
- **Provider role**: `general`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** each moved sentence must keep its rule in the fragment and leave a skill sentence that still reads; a lost team or SDD rule breaks another project, and the tests that pin moved text are spread over three files.
- **Acceptance criteria**: the "Inventory test" bullet of the spec's "Testing" section for these five stages; the full team test suite (`tests/workflow_core/test_team*.py`) stays green; the five chains shrink by the moved characters.
- **Estimated complexity**: high

Interfaces:

```text
tests/fixtures/stage_brief/moved.json, one entry per moved rule:
[{"stage": "discuss", "mode": "team", "text": "<the exact moved text>"}]
```

Decisions:

- The rules to move are the mode-only texts of these five skills listed in the research of 2026-11-30 (discuss 918 characters, plan 1,107, orchestrate 281, workflow 0, quick 1,749): every sentence or clause that applies only with team mode, a workspace, the SDD layout, the review ledger, or one harness group. Text that applies in every mode stays, as does the legacy-layout branch at `discuss/SKILL.md:28` (it applies when SDD is off, which is the solo default).
- A moved sentence goes into its fragment verbatim, so the inventory test can find it. A clause cut out of a mixed sentence goes into the fragment as a full sentence that starts with its condition ("With `project.team.enabled`, ..."), and that sentence is the `text` of its inventory entry. The skill sentence it leaves keeps its general rule and stays grammatical.
- Harness text: the `native` fragment holds the Claude Code and Antigravity wording (spawn natively; "suggest auto mode"), the `in-session` fragment the Codex, OpenCode, and Copilot wording ("do the lookup in this session"). The skill keeps a neutral line, "send code lookups to `gin:agent-researcher` as the brief's mode rules say", only where it needs one.
- A skill step that runs `gin state --format json` only to read a value the brief now holds (`max_questions` and `layout` for discuss, `layout` for plan) reads it from the brief. A `gin state` call that reads state after the stage changes it stays.
- Every `team` fragment names the `team` skill where today's skill line does; every `sdd` fragment names the `sdd` skill.
- `test_sdd_guidance_loads_on_demand` and `test_team_guidance_loads_on_demand` move their "names the skill" check to the fragments for the stages of this track only (discuss, plan, orchestrate, quick); execute, review, and ship keep today's assertions until track 6 moves them. For each stage moved, the `sdd` or `team` fragment holds "`sdd` skill" or "`team` skill", the skill holds no `project.team` line and no `project.layout: sdd` line, and the `sdd` and `team` skills stay out of every chain.

Tests (`test_stage_brief.py`):

- `test_moved_rules_are_gone_from_the_skills`: no `text` of `moved.json` occurs in its stage's `SKILL.md`.
- `test_moved_rules_are_in_the_brief_of_their_mode`: for each entry, the brief of its stage, rendered with a config where only that mode is on (harness `claude` for `native`, `codex` for `in-session`), holds the `text`.
- `test_moved_rules_are_not_in_a_solo_brief`: no `team`, `workspace`, `sdd`, or `ledger` entry occurs in the solo brief of its stage.
- `test_team_brief_names_the_team_skill`: the team brief of discuss, plan, orchestrate, and quick holds "`team` skill".

### Track 6: Mode rules leave execute, ship, review, and progress; brief caps and docs

- **Dependencies**: Track 5
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/execute/SKILL.md:15`, `:17`, `:21-22`, `:32`, `:42`
  - Modify `plugins/gin-workflow/src/skills/ship/SKILL.md:16-18`, `:22`, `:24-25`, `:28`
  - Modify `plugins/gin-workflow/src/skills/review/SKILL.md:14-15`, `:18-19`, `:25`, `:31`
  - Modify `plugins/gin-workflow/src/skills/progress/SKILL.md:16-18`, `:21`
  - Create `plugins/gin-workflow/src/templates/stage/execute.team.md`, `execute.workspace.md`, `execute.sdd.md`, `execute.ledger.md`, `execute.native.md`, `execute.in-session.md`, `ship.team.md`, `ship.workspace.md`, `ship.sdd.md`, `ship.ledger.md`, `review.ledger.md`, `review.workspace.md`, `review.sdd.md`, `review.native.md`, `review.in-session.md`, `progress.team.md`, `progress.workspace.md`, `progress.sdd.md`, `progress.ledger.md` (all under `plugins/gin-workflow/src/templates/stage/`)
  - Modify `tests/fixtures/stage_brief/moved.json`
  - Modify `tests/workflow_core/test_token_budget.py` (two brief caps; `test_sdd_guidance_loads_on_demand` and `test_team_guidance_loads_on_demand` for execute, review, and ship), `tests/workflow_core/test_skill_routing.py` (tests that pin moved text of these four skills, among them `:509`, which pins the execute line "In team mode a track pushes its lane branch")
  - Modify `docs/changelog.md` (`## [Unreleased]`), `docs/concepts/lifecycle.md` (the paragraph that says a stage reads the stage contract)
  - Test `tests/workflow_core/test_stage_brief.py`, `tests/workflow_core/test_token_budget.py`
- **Provider role**: `general`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** the same judgement as track 5 on the four skills with the most mixed sentences (execute's harness split, ship's team and workspace close-out, review's ledger path), plus the caps every later edit must live under.
- **Acceptance criteria**: the "Inventory test" and "Budget tests" bullets of the spec's "Testing" section for every stage; `python3 -m pytest -n auto` passes; `gin docs check` passes.
- **Estimated complexity**: high

Decisions:

- The moving rules of track 5 apply unchanged (execute 1,076 characters, ship 844, review 775, progress 1,094 in the research of 2026-11-30). `ship/SKILL.md:29` (refresh the installed snapshot of a plugin source repository) is not a mode and stays.
- `review/SKILL.md:14` keeps one neutral sentence that the review ledger, when the brief lists it, is read from `ledger.md` in this skill's folder: `test_review_ledger_loads_on_demand` pins "`ledger.md`" in the skill and must stay green.
- `execute/SKILL.md:32` splits by harness: the `native` fragment holds the `claude` and `antigravity` spawn rules, the `in-session` fragment the `codex`, `opencode`, and `copilot` rule; the skill keeps "implement the track as the brief's mode rules say, with this context".
- Brief caps, set from the measured text after this track: render every stage's brief for a solo config with harness `claude`, and for a config with every mode on (team, workspace, SDD, ledger, harness `claude`); the solo cap is the largest solo brief rounded up to the next 500 characters plus 500, and the all-modes cap the same over the largest all-modes brief. The developer writes both numbers and the measured maxima into the test's docstring. The cap applies to the brief without the `Warnings:` and `Remedies:` lines, which depend on the repository.
- `docs/changelog.md` gains `### Changed`: stage skills read a brief from `gin stage <name>`; mode rules print only when their mode is on; `gin state` makes fewer tracker calls; `gin setup doctor` reads review ledger statuses in one call.
- `docs/concepts/lifecycle.md`: the sentence that tells a stage to read the stage contract says the brief carries the sections it needs.

Tests:

- `test_stage_brief.py`: the three inventory tests of track 5 now cover all nine stages; `test_team_brief_names_the_team_skill` adds execute and ship.
- `test_token_budget.py`: `test_solo_brief_within_cap` and `test_all_modes_brief_within_cap`, over the nine stages.
- `test_review_ledger_loads_on_demand`, `test_execute_names_qa_track_on_demand`, `test_rules_injected_only_into_implement_and_review_paths` stay green.

## Integration

- **Branch**: `feat/stage-brief`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `bash tests/install_smoke_test.sh` exits 0
- [ ] `gin docs check` passes
- [ ] After `./install.sh` from the branch: `/usr/bin/time -f "%e s" gin setup doctor --format json >/dev/null` on this repository prints under 5 s; the before (53 s on 2026-11-30) and after times are in the ship note
- [ ] With a logging `bd` first on `PATH`, `gin state --format json --workflow-id <an epic with an open track>` logs one call and `gin stage ship --workflow-id <a shipped epic>` logs two
- [ ] In a Claude Code session on the installed branch, in default permission mode (not auto mode), `/gin:progress` runs without a permission prompt and shows the brief in place of the inline line (the skill content the model sees starts with `Stage brief: progress`); the same with `gin` off `PATH` loads the skill and the model runs the fallback step
- [ ] `python3 -m workflow_core.budget --report` before and after is in the ship note
- [ ] `gin orchestrate --plan .planning/plans/2026-11-30-stage-brief.md --workflow-id gin-workflow-stage-brief --check` prints `check: no findings`

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-stage-brief`; track beads close after tests and review pass.
- Spec TQ-1 was decided at plan time (2026-11-30): at ship, `gin state` makes two tracker calls, not one, because no `bd` command returns the epic's status, its children's labels, and its comments together.
- The spec's shared template file is read straight from `references/stage-contract.md` (Recommended Approach); there is no generated copy.
- `gin-workflow-lean-plans` and `gin-workflow-stage-routes` edit the same skills after this epic and locate their edits by quoted text.
- An independent review of this plan on 2026-11-30 found the version-pin exit, the permission check on inline commands, the tests that patch `_delivery_state`, the lost workflow after `/clear`, and the contract sections that ship, quick, and orchestrate rely on; the decisions above cover each.
