# Plan: Batch discuss and batch plan

Spec: `.planning/specs/2026-12-27-batch-discuss-design.md`
Epic: gin-workflow-batch-discuss

## Objective

The specs and plans of several epics are drafted in one run, and the user answers their open questions and approves them in a few short sittings. `/gin:batch-discuss` takes each chosen epic one step closer to `requirement_confirmed` per run. `/gin:batch-plan` takes each one step closer to `orchestration_ready`. An approved plan is orchestrated in the same run outside team mode, so `gin schedule list` shows its epic as `unattended`. Part 1 (Tracks 1 to 6) ships `/gin:batch-discuss` outside team mode and ends with a measured shadow run. Part 2 (Tracks 7 to 9) adds `/gin:batch-plan`, orchestration, the scheduled run's reuse of the epic worktree, and team mode for both commands.

Architecture: `workflow_core/batch.py` holds pure functions over an `EpicView`: the comment grammar, the step of an epic in each stage, holds, suggestion order, topic derivation, measurement sums, and the question list and review table. `workflow_core/batch_schemas.py` holds the JSON schemas of the drafter, the checker, and the run summary. `workflow_core/batch_cli.py` reads Beads, git, and the event log; finds specs and plans on branch tips; makes the epic worktrees; takes the batch lock; and writes labels and comments. It serves `gin batch prepare`, `close`, and `report`. The workflow `workflows/batch-draft.js` only coordinates: per epic, one drafter and one checker agent, which follow rule texts that `prepare` returns from `templates/batch/`. The two stage skills `skills/batch-discuss/SKILL.md` and `skills/batch-plan/SKILL.md` carry the session side and name one shared in-session fallback, `skills/batch-discuss/in-session.md`.

Tech stack: Python 3.12 standard library, pytest (unittest style), JavaScript for the Claude Code `Workflow` tool (run under node in tests), Markdown skills.

## Global Constraints

From the spec (`## Errors and compatibility` and `## Goal and scope`, verbatim); they bind every track.

- A drafting or checking agent that fails, stops, or returns a result that fails its schema ends that epic for the run; the other epics go on.
- A spec that still fails `gin specs lint`, or a plan whose `gin orchestrate --check` still exits 1, is reported as failed and not shown for approval.
- `close` refuses a result whose commit is not on the epic's branch and reports the epic as failed.
- A dependency whose spec changes after a dependent spec was confirmed is reported by `prepare` as a warning; nothing is reopened.
- `gin state`, `gin schedule`, `prime`, and `/gin:progress` output keep their keys; new keys may be added.
- Budget: `batch-discuss` and `batch-plan` are added to `budget.STAGES`, so `test_each_stage_chain_within_budget` checks each chain against 12,000 characters. The in-session fallback is a file named in backticks and gets an on-demand test like `test_workflow_path_loads_on_demand`. `discuss` and `plan` each grow by at most 400 characters (resume from a draft, the excluded comment tags) and stay within their chains.
- An agent that confirms a spec or approves a plan. Both gates stay with the user, recorded with the user as actor. (out of scope)
- The SDD layout (`project.layout: sdd`): the command exits 1 with `error: batch discuss supports the legacy layout only`.
- The markdown task backend: the command exits 1 with `error: batch discuss needs Beads`.
- Any interface beyond Claude Code. Other harnesses use the in-session fallback. (out of scope)

Decisions of the open technical questions (spec, `## Open Technical Questions`):

- TQ-1: the skill records from the epic's worktree: `gin record ... --repository <worktree>` with the evidence path relative to it. No change to `gin record`.
- TQ-2: the skill runs `gin orchestrate --check` and `gin orchestrate` with `--repository <worktree>`. No change to `orchestrate.py`.

Repository rules that bind every track:

- Line ranges are against master `1e6276fa`. The branch `feat/batch-discuss` changes only `.planning/`, so they also hold on the branch.
- Run `gin rules --files <paths>` before editing and follow its output.
- Skills, pages, and templates never write a literal `` `bd `` command (`tests/test_no_direct_bd.py`); they use `gin task ...` or `gin batch ...`.
- Tests that need `bd` carry `@unittest.skipUnless(shutil.which("bd"), ...)`; tests that need node carry the skip used in `tests/workflow_core/test_workflow_script.py`.
- The total of all skill descriptions stays at or under 4,500 characters (4,023 today). The discuss chain is 7,583 characters today and the plan chain 8,234.
- A stage skill (a name in `budget.STAGES`) contains none of `In a workspace`, `natively`, `in this session`, `auto mode`, `In team mode`, `project.team`, `project.layout: sdd`, `with the ledger` (`test_stage_brief.py:327-333`, `test_token_budget.py:158-167`), and has no `disable-model-invocation` (`test_skill_visibility.py:55-62`). Team rules go in `templates/stage/<stage>.team.md`.
- Docs edits also run `tests/workflow_core/test_docs_coverage.py` and `tests/workflow_core/test_retired_*_sweep.py`.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. The developer works test first: it writes each named test, sees it fail, makes the change, sees it pass, and then commits. No track runs on the catalog's first model (`haiku`), so no track has a `Steps` block.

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

- Problem statement: each epic needs its own `/gin:discuss` and `/gin:plan`, with one question per message, and the user has to stay in the session for each. `gin schedule` runs only orchestrated epics, so a backlog cannot run unattended until every epic has passed discuss, plan, and orchestrate.
- Success criteria: the acceptance criteria of US-1 to US-6 in the spec; the shadow run's `gin batch report` output (Track 6); the existing suites (`test_execute_*`, `test_schedule*`, `test_orchestrate*`, `test_prime*`, `test_stage_brief`, `test_token_budget`) pass.
- Constraints: see Global Constraints.
- Non-goals: an agent that approves a gate, a decision backend, a role check, the SDD layout, the markdown backend, running without an open session, a control group.

## Approach Options

### Option 1: CLI owns the state, a workflow drafts, skills drive the sittings (the spec's design)
- Summary: `gin batch prepare/close/report` derive every step from the spec, the plan, the comments, the labels, and the gates. They write no state file. One workflow serves both stages, and the rule texts come from `templates/batch/`.
- Pros: steps and counts are tested on fixtures. The workflow is stage-agnostic. The in-session fallback reads the same rule texts, so the rules are written once.
- Cons: three new Python modules and two stage skills.

### Option 2: extend `/gin:discuss` and `/gin:plan` with a batch mode
- Summary: the stage skills loop over epics in the session.
- Pros: no new commands.
- Cons: it puts the work of many epics in one main session and pushes both stage chains over budget. It also cannot run agents in parallel. The spec rejects it.

### Recommended Approach
- Selected option: Option 1.
- Rationale: it was confirmed in discuss. It leaves `gin record` and `gin orchestrate` unchanged (TQ-1, TQ-2) and reuses `schedule._is_container`, `worktrees`, `locking.file_lock`, `execute._in_session`, and `catalog_for`.

## Scope

- In scope: `workflow_core/batch.py`, `batch_schemas.py`, `batch_cli.py`, `cli.py`, `budget.py`, `stage_brief.py`, `roadmap_file.py`; `workflows/batch-draft.js`; `templates/batch/*.md`; `templates/stage/batch-discuss.team.md`, `templates/stage/batch-plan.team.md`; `skills/batch-discuss/`, `skills/batch-plan/`; edits to `skills/discuss/SKILL.md`, `skills/plan/SKILL.md`, `skills/execute/scheduled.md`; `tests/install_smoke_test.sh`; docs (`docs/reference/cli.md`, `docs/reference/skills.md`, `docs/reference/skills.vi.md`, `docs/concepts/lifecycle.md`, `docs/guides/team.md`, `README.md`); a knowledge record of the shadow run; their tests.
- Out of scope: `gin record`, `gin orchestrate`, and `gin schedule` code; `prime.py` code (only a test is added); gin-console; a control group.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Each track builds on the interfaces of the one before it (EpicView and steps, then prepare, close, the skill, and the shadow run that gates part 2), and Track 6 is a manual run with a human gate before part 2 starts.
```

## Tasks

### Track 1: Batch core: comment grammar, spec steps, holds, suggestion, topic, measurement
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/batch.py`
  - Test `tests/workflow_core/test_batch.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** pure logic with many spec cases: six spec steps, three holds, suggestion order and filter, topic suffixes, and measurement sums. It does no I/O, but every case is an acceptance criterion.
- **Acceptance criteria**: the named tests pass; `batch.py` imports nothing that runs a process, reads a file, or calls the tracker; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - Constants: `SPEC = "spec"`, `PLAN = "plan"`, `DRAFTING = "batch:drafting"`, `TOO_LARGE = "batch:too-large"`, `REJECTED = " (citation rejected)"`.
  - Comment grammar (spec, `### Comments`): a question is `[gin question] <stage>-<n>: <question> | <recommended> | <option>...`, where `|` separates the options and the first one is the recommended option. An answer is `[gin answer] <stage>-<n>: <answer>`. A correction is `[gin correction] <stage>: <text>`. A batch record is `[gin batch] <stage>: ...` or `[gin batch] <stage> review: ...`. Comments are read in `created_at` order. A question is open while no answer with the same key is newer. A question whose text ends with `REJECTED` was moved to `asked` by the checker.
  - Times: `created_at` and committer dates are compared as `datetime.fromisoformat(value.replace("Z", "+00:00"))`. A missing draft time makes every answer and correction count as newer.
  - `spec_step`, in order, first match (spec, `### Steps of an epic`): `confirmed` when `requirement_confirmed`; `spec_questions` when an open `spec-<n>` question exists; `spec_redraft` when a `spec-*` answer or `spec` correction is newer than `spec_time`; `spec_review` when `spec` is set; else `no_spec`. `spec_pr` is added in Track 9.
  - `DRAFT_STEPS = frozenset({"no_spec", "spec_redraft"})`. Track 7 adds `plan_draft` and `plan_redraft`.
  - `hold`, checked before the step: label `DRAFTING` gives `("held", "held by another run; gin batch close --abandon <epic> if that run stopped")`; label `TOO_LARGE` gives `("too_large", "/gin:discuss <epic>")`; two `[gin batch] <stage>: failed ` comments with no `[gin batch] <stage>: evidence=` comment between or after them give `("failed_twice", "/gin:discuss <epic>")`. For the plan stage the next command is `/gin:plan <epic>`.
  - `suggest(epics, SPEC, settled)`: the open epics (status `open` or `in_progress`) without `requirement_confirmed` that are not a `container` and whose every blocker satisfies `settled(id)`. The CLI's `settled` is "closed or has `requirement_confirmed`". Order: `in_active_milestone` first, then epics with label `roadmap`, then the rest; within a group by `priority`, then `id`.
  - `refusal(epic, SPEC)` is `<epic>: spec confirmed; /gin:batch-plan <epic>` when `requirement_confirmed`, else None. `refusal(epic, PLAN)` is `<epic>: spec not confirmed; /gin:batch-discuss <epic>` when not `requirement_confirmed`.
  - `derive_topic(title, taken)`: lower case; words are the runs of `[a-z0-9]`; keep the first five, joined by `-`. Then try `<topic>`, `<topic>-2`, `<topic>-3`, ... until `taken(candidate)` is false.
  - Measurement: `measurement_comment(stage, counts)` renders `[gin batch] <stage>: evidence=<n> assumed=<n> asked=<n> citations_rejected=<n>`; the review comment is `[gin batch] <stage> review: corrected=<n> answers_changed=<n>`. `report` sums every such comment: per epic per stage, per stage, and in total, plus `runs` (the number of measurement comments).
- **Interfaces**:
  - `@dataclass(frozen=True) class Question: stage: str; n: int; text: str; options: tuple[str, ...]` with properties `key -> str` (`"<stage>-<n>"`) and `rejected -> bool`.
  - `@dataclass(frozen=True) class EpicView: id: str; title: str; status: str; priority: int; labels: frozenset[str]; in_active_milestone: bool; container: bool; blockers: tuple[str, ...]; comments: tuple[Mapping[str, Any], ...]; requirement_confirmed: bool; plan_approved: bool; orchestration_ready: bool; spec: str | None; spec_time: str | None; plan: str | None = None; plan_time: str | None = None; open_tqs: tuple[str, ...] = ()`
  - `def parse_question(text: str) -> Question | None`
  - `def open_questions(comments: Sequence[Mapping[str, Any]], stage: str) -> list[Question]` (ordered by `n`)
  - `def next_number(comments: Sequence[Mapping[str, Any]], stage: str) -> int` (highest `n` of any `[gin question] <stage>-<n>` plus 1; 1 when none)
  - `def answers(comments, stage) -> list[dict[str, str]]` (`key`, `question`, `answer`), `def corrections(comments, stage) -> list[str]`
  - `def spec_step(epic: EpicView) -> str`
  - `def hold(epic: EpicView, stage: str) -> tuple[str, str] | None`
  - `def suggest(epics: Sequence[EpicView], stage: str, settled: Callable[[str], bool]) -> list[EpicView]`
  - `def refusal(epic: EpicView, stage: str) -> str | None`
  - `def derive_topic(title: str, taken: Callable[[str], bool]) -> str`
  - `def measurement_comment(stage: str, counts: Mapping[str, int]) -> str`
  - `def report(comments_by_epic: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]` (keys `epics`, `stages`, `total`)
- **Tests** (`test_batch.py`):
  - `test_parse_question_reads_key_and_options`: the recommended option is first; text without `|` gives no options; a non-question gives None.
  - `test_open_questions_drop_answered_keys`: `spec-1` answered, `spec-2` open, `plan-1` ignored for `SPEC`.
  - `test_next_number_keeps_increasing_across_redrafts`: with answered `spec-1..3`, the next number is 4.
  - `test_spec_steps_in_order`: one fixture per step (`confirmed`, `spec_questions`, `spec_redraft` from a newer answer, `spec_redraft` from a newer correction, `spec_review`, `no_spec`); a confirmed epic with an open question is `confirmed`.
  - `test_redraft_without_draft_time`: an answer and `spec_time=None` give `spec_redraft`.
  - `test_holds`: `DRAFTING`, `TOO_LARGE`, and two failures in a row give the three tuples; a failure, then a measurement, then a failure gives None.
  - `test_suggest_filters_and_orders`: a container is left out; an epic whose blocker is open and unconfirmed is left out; a confirmed blocker is kept; the order is active milestone, then `roadmap`, then the rest, each by priority, then id.
  - `test_refusals_name_the_other_command`: both messages verbatim.
  - `test_derive_topic_truncates_and_suffixes`: `"Milestone specs drafted in one run!"` gives `milestone-specs-drafted-in-one`; with that topic taken, `-2`.
  - `test_report_sums_per_epic_stage_and_total`: two epics, both stages, review comments included.

### Track 2: Draft and check schemas, rule texts, and the `batch-draft` workflow
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/batch_schemas.py`
  - Create `plugins/gin-workflow/src/workflows/batch-draft.js`
  - Create `plugins/gin-workflow/src/templates/batch/spec-drafter.md`
  - Create `plugins/gin-workflow/src/templates/batch/checker.md`
  - Modify `tests/install_smoke_test.sh:160` (also assert `dist/claude-code/workflows/batch-draft.js`)
  - Test `tests/workflow_core/test_batch_schemas.py`
  - Test `tests/workflow_core/test_batch_workflow_script.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** a schema contract shared by Python and JavaScript, with failure isolation across parallel agents; the pattern is `run-tracks.js` and `execute_schemas.py`, with several failure paths per epic.
- **Acceptance criteria**: the named tests pass; `test_workflow_script.py` passes unchanged; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `DRAFT_RESULT` (object, `additionalProperties: false`, all keys required): `status` enum `done|failed`; `epic` string; `file` string or null (the spec or plan path relative to the worktree); `commits` array of strings; `points` string or null (the `Points:` line); `check` object `{command: string, passed: boolean}`; `questions` array of objects `{id: string, text: string, class: enum evidence|assumed|asked, answer: string|null, citation: string|null, options: array of 2–3 strings, tq: string|null}`; `cause` string or null. Each question has options, the drafter's own answer first, so the checker can move any question to `asked`.
  - `CHECK_RESULT`: `{epic: string, verdicts: array of {id: string, supported: boolean}}`; no free-text field.
  - `SUMMARY`: `{stage: enum spec|plan, epics: array of {epic, state: enum drafted|failed, cause: string|null, file: string|null, commits, points, questions: array of the DRAFT_RESULT question object plus rejected: boolean}, pending: array of strings}`.
  - `PREPARE_INPUT` is checked by the script, not by a schema: an object with `stage`, `draft` (array), `pending` (array), and `rules` (`{drafter, checker}`); otherwise it throws `batch-draft needs the JSON of gin batch prepare: {stage, draft, pending, rules}`.
  - `batch-draft.js` starts with `export const meta = {"name": "batch-draft", "description": "Draft the spec or plan of each epic and check its citations", "phases": [{"title": "Draft"}, {"title": "Check"}]}`. `DRAFT_SCHEMA` and `CHECK_SCHEMA` are one-line JSON literals equal to `DRAFT_RESULT` and `CHECK_RESULT`, as `run-tracks.js:7-8` does.
  - Per draft entry, in parallel (`parallel` over thunks), the script calls the drafter: prompt = `rules.drafter` + `\n\nInput:\n` + the JSON of the entry; schema `DRAFT_SCHEMA`; model and effort from `entry.drafter`, set only when not null (as `routed` in `run-tracks.js`). The epic fails with the cause when the call throws or returns null (`agent stopped`), when `status` is `failed` (its `cause`), when `epic` differs (`result names <epic>`), or when `check.passed` is false (`check failed: <command>`).
  - When the draft has `evidence` questions, the script calls the checker: prompt = `rules.checker` + the JSON `{epic, worktree, questions}` of the `evidence` questions; schema `CHECK_SCHEMA`; route `entry.checker`. A failed checker call fails the epic (`checker: <cause>`). An `evidence` question that is not `supported`, or has no verdict, becomes `class: "asked"` with `rejected: true`; every other question gets `rejected: false`.
  - The summary holds only schema fields: `stage`, one entry per draft entry in input order, and `pending` as the `epic` ids of `input.pending`. One failed epic never stops the others.
  - `spec-drafter.md` (agent instructions, at most 4,000 characters) contains these rules, in order: work only in `worktree`, and commit there on `branch`. Read the epic `text`, the `roadmap_entry`, the `comments`, the `answers`, and the `corrections`, and explore the code with `file:line` evidence. Write or rewrite the spec at `file`, or at `output` when `file` is null, from `templates` (`design-spec.md` with user stories from `user-story.md`). Keep the line `Epic: <epic>`, and write the confirmed answers in as decisions. Write a `Comments considered: <count>, latest <created_at>` line when `comments` is not empty. Score the `Points:` line from `points_guide`. Sort every open point into `evidence` (with a `file:line`, command-and-output, or bead-id citation), `assumed` (written under the spec's assumptions), or `asked` (two or three options, recommended first). Ask only what changes the design: at most `max_questions` asked. Run the `check` command from the worktree until it prints `ok`. Commit as `docs(spec): <title> (<epic>)`. Never run `gin record`, `gin points`, `gin orchestrate` without `--check`, `git push`, or a command that writes to Beads. Return only the JSON. The non-technical section is added in Track 9.
  - `checker.md` (at most 1,500 characters): for each question, open its citation in `worktree` (read the file lines, rerun the read-only command, or `gin task show <id> --json`). `supported` is true only when the citation shows the answer. Never edit, commit, or write to Beads. Return only the JSON.
- **Interfaces**:
  - `DRAFT_RESULT`, `CHECK_RESULT`, `SUMMARY: dict[str, Any]` in `batch_schemas.py`
  - `def validate_draft(value: object) -> None`, `def validate_check(value: object) -> None`, `def validate_summary(value: object) -> None` (through `schemas.validate_instance`, as `execute_schemas.py:102-110`)
  - Workflow `gin:batch-draft`, `args` = the JSON of `gin batch prepare --json`.
- **Tests**:
  - `test_batch_schemas.py`: `test_valid_draft_passes`; `test_draft_with_one_option_fails`; `test_check_rejects_free_text_field`; `test_summary_requires_pending`.
  - `test_batch_workflow_script.py` (reuses `NODE` and `RUNNER` from `test_workflow_script` through the `sys.path` import pattern of `test_execute_select.py:8-12`): `test_schemas_equal_the_python_schemas` (as `test_workflow_script.py:123-128`); `test_meta_is_a_json_literal`; `test_phase_titles_match_meta`; `test_drafted_epic_with_supported_citation` (state `drafted`, `rejected` false); `test_rejected_citation_moves_to_asked`; `test_missing_verdict_moves_to_asked`; `test_failed_drafter_does_not_stop_the_other_epic` (two epics, one throws); `test_failed_check_command_fails_the_epic`; `test_checker_failure_fails_the_epic`; `test_no_checker_without_evidence_questions` (one agent call); `test_pending_ids_pass_through`; `test_bad_input_throws`.

### Track 3: `gin batch prepare --stage spec`
- **Dependencies**: Tracks 1, 2
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/batch_cli.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:13-15` (`batch` in `TOP_COMMANDS`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:221-223` (dispatch `batch` to `batch_cli.main`, next to `schedule`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/roadmap_file.py` (new `epic_entry` and `depends_on` after `read_roadmap`)
  - Modify `docs/reference/cli.md:572` (new `## \`gin batch\`` section before `gin schedule`, with `prepare`)
  - Test `tests/workflow_core/test_batch_prepare.py`
  - Test `tests/workflow_core/test_batch_worktree_gates.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** this track spans git (branch-tip search, worktrees), Beads (labels, comments, dependencies), the event log, configuration, and a cross-process lock. A label written outside the lock, or an epic held by mistake, would block later runs.
- **Acceptance criteria**: the named tests pass; `test_docs_coverage.py`, `test_schedule_cli.py`, and `test_worktrees*.py` pass; the review approves.
- **Estimated complexity**: high
- **Decisions**:
  - Command: `gin batch prepare --stage spec|plan (--suggest | <epic>...) [--skills DIR] [--json] [--repository PATH]`. `--suggest` writes nothing: no lock, label, worktree, or comment. Drafting needs `--skills`, the plugin's `skills/` folder, from which `prepare` reads `roadmap/references/story-points.md` (and, in Track 7, `plan/plan-schema.md`). A missing file exits 2 with `error: --skills <dir> has no <file>`. `--stage plan` exits 2 with `error: --stage plan comes with part 2` until Track 7.
  - Checks, in order, before anything else: the layout is not `legacy` → exit 1 `error: batch discuss supports the legacy layout only`; `tasks.backend(root)` is not Beads → exit 1 `error: batch discuss needs Beads`; team mode is on → exit 1 `error: batch discuss in team mode comes with part 2` (removed in Track 9); an unknown or non-epic id → exit 1 `error: <id> is not an open epic`.
  - All paths resolve against `main = main_checkout(root)`. Beads rows come from `orchestrate._tracker(main, ["list", "--all", "--limit", "0"])`. Events come from `orchestrate._events(main)`, and the gates of an epic from `lifecycle_cli._process_gate_state(events, epic)` OR `team_beads.gates_of(row)`. `container` uses `schedule._is_container` on a `schedule.Snapshot(beads, gates, {}, {}, frozenset(), None)`. `in_active_milestone` is true when `milestone._milestone_of(row, beads)` names a milestone whose `milestone.status(row, today)` is `active`. Comments are read for the candidate epics only, through `["show", ids..., "--include-comments"]` in batches, as `schedule_cli._comments` does.
  - `roadmap_file.epic_entry(main, layout, epic)` returns the `### ` block of `.planning/roadmap.md` that holds the line `Epic: <epic>`, or None. `depends_on(entry)` returns the ids after `Depends on:`, split on `,` and whitespace. An epic's `blockers` are its Beads `blocks` dependencies (`milestone._blocks`) plus `depends_on`, deduplicated, in that order.
  - Finding a spec (spec, `### Where an epic's files are`): first the main checkout's `.planning/specs/*-design.md` files that contain the line `Epic: <epic>`; then, for each ref of `git for-each-ref --format=%(refname:short) refs/heads/feat refs/heads/spec refs/heads/plan`, `git grep -l -E '^Epic: <epic>$' <ref> -- .planning/specs/`. The same path on several refs counts as one spec, with the epic's own branch preferred. Two different paths make the epic `failed` with `two specs name <epic>: <path>, <path>`. The topic is the `<topic>` of the file name `<date>-<topic>-design.md`. Without a spec it is `batch.derive_topic(title, taken)`, where `taken(t)` is true when `feat/<t>` or `spec/<t>` exists and no spec on it names this epic. The draft time is `git log -1 --format=%cI <ref> -- <path>`, where the ref of the main working tree is `HEAD`.
  - Worktree, outside team mode, only for epics selected for drafting or pending: when `.planning/worktrees/<epic>` exists (`checkout.worktrees`), it is reused if its branch is `feat/<topic>`; otherwise the epic fails with `worktree .planning/worktrees/<epic> is on <branch>, not feat/<topic>`. When it does not exist: `worktrees.checkout(main, epic, "feat/<topic>")` if the branch exists, else `worktrees.create(main, epic, "feat/<topic>", base_ref=team_beads.default_branch(main, None))`. A `ValueError` or `RuntimeError` fails the epic. Nothing is pushed.
  - Lock and labels: for the ids given, `prepare` takes `locking.file_lock(main / ".agent-workflow/runtime/batch.lock")`, then re-reads the labels of each epic inside the lock. It adds `DRAFTING` (`["update", epic, "--add-label", DRAFTING]`) only to epics whose step is in `DRAFT_STEPS` and that have no hold. A `TimeoutError` exits 1 with `error: another batch prepare or close is running`.
  - Each epic lands in exactly one list. `draft`: step in `DRAFT_STEPS`, labelled now. `pending`: `spec_questions` or `spec_review`, with its open questions. `skipped`: a hold, a refusal, or (stage plan, Track 7) `plan_waiting`. `failed`: an error in this run; `prepare` writes no comment for it.
  - A draft entry has these keys: `epic`, `title`, `text` (the bead description), `roadmap_entry`, `comments` (every comment except those of the batch tags and `[gin learn]`), `answers`, `corrections`, `step`, `topic`, `branch`, `worktree` (absolute), `file` (spec path relative to the worktree, or null), `output` (`.planning/specs/<today>-<topic>-design.md`), `templates` (`{"design-spec.md": ..., "user-story.md": ...}` from `specs.template_text`), `points_guide` (the text of `story-points.md`), `next_question` (`batch.next_number`), `max_questions` (`project_settings(config).max_questions`), `technical` (true outside team mode), `check` (`gin specs lint --spec <file or output>`), `drafter`, and `checker`.
  - Routes: `catalog = catalog_for(config, harness)`. `drafter = {"model": catalog.models[-1], "effort": "high" if "high" in catalog.efforts else None}`, because drafting needs broad context and design judgement. `checker = {"model": catalog.models[0], "effort": "low" if "low" in catalog.efforts else None}`, because it only reads citations.
  - Top-level JSON: `stage`, `results_file` (`.agent-workflow/runtime/batch/<stage>.results.json`, relative to the main checkout), `in_session` (`execute._in_session(main, harness, False)`), `rules` (`{"drafter": <templates/batch/spec-drafter.md>, "checker": <templates/batch/checker.md>}` from `specs.plugin_templates_dir()`), `draft`, `pending`, `skipped` (`epic`, `reason`, `next`), `failed` (`epic`, `cause`), and `warnings`. The text output prints one line per epic: `<epic>: <step or reason>[; <next>]`, and a held epic prints `<epic>: held by another run; gin batch close --abandon <epic> if that run stopped`.
  - `--suggest --json` prints `{"stage", "suggestions": [{"epic", "title", "step", "group"}]}` in `batch.suggest` order, where `group` is `active`, `roadmap`, or `other`.
- **Interfaces**:
  - `def main(argv: Sequence[str]) -> int` in `batch_cli.py`
  - `def prepare(root: Path, stage: str, ids: Sequence[str], skills: Path | None) -> dict[str, Any]` (raises `BatchError(message, code)`)
  - `def suggestions(root: Path, stage: str) -> list[dict[str, str]]`
  - `def find_files(main: Path, epic: str, kind: str) -> list[tuple[str, str]]` (`(path, ref)`; `kind` is `spec` or `plan`)
  - `def epic_worktree(main: Path, epic: str, branch: str) -> Path`
  - `class BatchError(Exception)` with `code: int`
  - `def epic_entry(root: Path, layout: str, epic: str) -> str | None`, `def depends_on(entry: str | None) -> list[str]` in `roadmap_file.py`
- **Tests**:
  - `test_batch_prepare.py`: `test_sdd_layout_exits_1` and `test_markdown_backend_exits_1` (no `bd`); `test_stage_plan_exits_2_until_part_2`; `test_suggest_orders_and_writes_nothing` (`bd`: labels, comments, and worktrees unchanged); `test_suggest_leaves_out_open_unconfirmed_dependency` (`bd`, through a Beads `blocks` edge and through a roadmap `Depends on:` line); `test_confirmed_epic_is_refused_with_batch_plan` (`bd`); `test_finds_spec_on_branch_tip` (`bd`, the spec committed only on `feat/x`); `test_two_specs_fail_with_both_paths` (`bd`); `test_topic_suffix_when_branch_taken` (`bd`); `test_creates_then_reuses_worktree` (`bd`, the second run reuses it; a worktree on another branch fails the epic); `test_labels_drafts_and_second_run_prints_held` (`bd`); `test_question_and_review_epics_are_pending_without_label` (`bd`); `test_too_large_and_failed_twice_are_skipped_with_discuss` (`bd`); `test_draft_entry_carries_templates_rules_routes_and_limits` (`bd`: every key named above, and routes from the catalog); `test_in_session_when_workflows_disabled` (`bd`, `CLAUDE_CODE_DISABLE_WORKFLOWS=1`); `test_missing_skills_dir_exits_2` (`bd`).
  - `test_batch_worktree_gates.py`: `test_gate_recorded_from_worktree_shows_in_main_checkout` (TQ-1: a spec committed only on `feat/x` in a linked worktree; `gin record requirement-confirmed --evidence .planning/specs/<f> --repository <worktree> --workflow-id x` exits 0, `gin state --workflow-id x` from the main checkout shows `requirement_confirmed=satisfied`, and a spec that fails lint is refused from the worktree).
  - Existing: `test_every_cli_subcommand_has_a_heading` with the new heading.

### Track 4: `gin batch close` and `gin batch report`
- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch_cli.py` (`close`, `report`, `abandon`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch.py` (new `question_list` and `review_table`)
  - Modify `docs/reference/cli.md` (the `gin batch` section: `close`, `report`, `--abandon`, exit codes)
  - Test `tests/workflow_core/test_batch_close.py`
  - Test `tests/workflow_core/test_batch.py` (renderer tests)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** a bounded command with a clear spec but many outcomes per epic (commit refusal, lint failure, too large, question numbering, measurement), all of which write to Beads.
- **Acceptance criteria**: the named tests pass; `test_batch_prepare.py` still passes; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - Commands: `gin batch close --stage spec|plan (--results FILE | --epics ID...) [--json]`, and `gin batch close --abandon ID...`. `--abandon` removes `DRAFTING` and nothing else. `--epics` writes nothing and prints the question list or review table for those epics. The skill uses it when `prepare` returned no `draft` entries. `close` takes the batch lock as `prepare` does.
  - `--results`: `batch_schemas.validate_summary`. An invalid summary exits 2 and changes nothing. The stage of the summary must equal `--stage`.
  - Per `epics` entry, in order. `failed`: comment `[gin batch] <stage>: failed <cause>`. `drafted`: each commit must pass `git merge-base --is-ancestor <sha> <branch>` in the main checkout (else failed `commit <sha> is not on <branch>`). The file must pass `specs.lint_design_spec(worktree / file, worktree)` (else failed `spec lint: <first error>`). When more than `max_questions` questions are `asked`, the epic gets label `TOO_LARGE`, comment `[gin batch] <stage>: too large, split`, and no question comments. Otherwise each `asked` question with `tq` null becomes `[gin question] <stage>-<n>: <text>[ (citation rejected)] | <option> | ...`, with `n` running from `batch.next_number` of the comments read at close time. Then the measurement comment is written. `DRAFTING` is removed from every epic of the summary, failed or not.
  - After writing, `close` re-derives the step of each epic in `epics` and `pending` from fresh reads. When any is at a question step, the output is the question list: grouped by epic; each question as `<epic>-<n>: <text>`, then its options numbered, the first marked `(recommended)`. Otherwise the output is the review table, one row per epic at `spec_review`: `| Epic | Step | File | Summary | Assumptions | Citations |`. File is relative to the worktree. Summary is the first three non-empty lines of `## Goal and scope`, each cut at 160 characters. Assumptions and Citations come from the epic's latest measurement comment (`assumed`, and `evidence` minus `citations_rejected`). Failed epics are listed last with their cause.
  - JSON output: `{"stage", "view": "questions"|"review", "questions": [{"epic", "key", "text", "options", "rejected"}], "review": [{"epic", "step", "file", "summary", "assumptions", "citations"}], "failed": [{"epic", "cause"}], "too_large": [...]}`.
  - `gin batch report [--json] [ID...]`: without ids, every epic with a `[gin batch]` comment. It prints `batch.report` as a table per epic, per stage, and the total.
- **Interfaces**:
  - `def close(root: Path, stage: str, summary: Mapping[str, Any] | None, epics: Sequence[str]) -> dict[str, Any]`
  - `def abandon(root: Path, ids: Sequence[str]) -> list[str]`
  - `def batch_report(root: Path, ids: Sequence[str]) -> dict[str, Any]`
  - `def question_list(questions: Sequence[tuple[str, Question]]) -> str`, `def review_table(rows: Sequence[Mapping[str, Any]]) -> str` in `batch.py`
- **Tests**:
  - `test_batch_close.py` (`bd` unless noted): `test_questions_get_increasing_numbers` (prior `spec-1..2` give new `spec-3`, `spec-4`); `test_tq_questions_get_no_comment`; `test_measurement_comment_counts`; `test_failed_epic_gets_failure_comment_and_label_removed`; `test_rejected_citation_appears_in_question_list` (US-2); `test_commit_outside_branch_fails_the_epic`; `test_lint_failure_fails_the_epic`; `test_too_large_labels_and_writes_no_questions`; `test_review_table_when_no_questions`; `test_epics_flag_writes_nothing`; `test_abandon_removes_only_the_label`; `test_invalid_summary_exits_2` (no `bd`); `test_report_json_sums` (fixture comments).
  - `test_batch.py`: `test_question_list_groups_by_epic_and_marks_recommended`; `test_review_table_columns`.

### Track 5: `/gin:batch-discuss`, the in-session fallback, and discuss and plan from a draft
- **Dependencies**: Track 4
- **Files**:
  - Create `plugins/gin-workflow/src/skills/batch-discuss/SKILL.md`
  - Create `plugins/gin-workflow/src/skills/batch-discuss/in-session.md`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/budget.py:10` (`"batch-discuss"` in `STAGES`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/stage_brief.py:23-46` (`SECTIONS` and `PROJECT_KEYS` for `batch-discuss`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/stage_brief.py:118-134` (no workflow lines for a batch stage)
  - Modify `plugins/gin-workflow/src/skills/discuss/SKILL.md:15-20` (resume from a draft; the batch tags left out)
  - Modify `plugins/gin-workflow/src/skills/plan/SKILL.md:20` (the batch tags left out; resume from a plan on the branch)
  - Modify `docs/reference/skills.md:26` and `docs/reference/skills.vi.md:26` (a `batch-discuss` row after `schedule`)
  - Modify `docs/concepts/lifecycle.md:119` (new `## Batch discuss` section before `## The quick path`)
  - Modify `README.md:89` (one sentence naming `/gin:batch-discuss`)
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_token_budget.py`
  - Test `tests/workflow_core/test_prime.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** instruction text with exact rules from the spec, under character caps and existing content tests, plus two small table edits in `stage_brief.py`.
- **Acceptance criteria**: the named tests pass; `test_token_budget.py`, `test_stage_brief.py`, `test_skill_visibility.py`, `test_no_direct_bd.py`, `test_docs_coverage.py`, `test_harness_packaging.py`, and `test_retired_*_sweep.py` pass; the discuss and plan chains each grow by at most 400 characters (`python3 -m workflow_core.budget --report` before and after); the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `SECTIONS["batch-discuss"] = ("State and gates", "Evidence", "Approvals", "Git", "Handoff")`; `PROJECT_KEYS["batch-discuss"] = ("max_questions", "layout", "team")`. For a stage name starting with `batch-`, `_state` reads no workflow and prints no `Workflow:`, `Stage:`, `Gates:`, or `Epic:` line, because a batch spans epics.
  - `SKILL.md` frontmatter: `name: batch-discuss`, a description of at most 110 characters without `: ` (for example `Draft and confirm the specs of several epics in one run, with one question list and one approval.`), `effort: high`, `allowed-tools: Bash(gin stage *)`, and the inline `` !`gin stage batch-discuss || true` `` line plus the first-step rule of `discuss/SKILL.md:8-10`. No `disable-model-invocation`.
  - `SKILL.md` body, in order:
    1. Without ids, run `gin batch prepare --stage spec --suggest --json`, show the list with each epic's step, and ask which to run; the default answer is all of them.
    2. Run `gin batch prepare --stage spec <ids> --skills <the parent folder of this skill's folder> --json`. On exit 1 or 2, report the message and stop. Report `skipped` and `failed` lines.
    3. With `draft` entries and `in_session` null: tell the user Claude Code asks to allow the workflow, then call the `Workflow` tool with name `gin:batch-draft` and `args` set to the prepare JSON unchanged. When the name is not found, copy `workflows/batch-draft.js` of the installed plugin as `skills/execute/workflow.md:6` does. With `in_session` set: follow `in-session.md` in this skill's folder. Write the summary unchanged to `results_file`, then run `gin batch close --stage spec --results <results_file> --json`. Without `draft` entries, run `gin batch close --stage spec --epics <pending ids> --json`.
    4. Question list: show it, and take one reply `<epic>-<n>: <option or text>`; a question left out takes its recommended option. Write each answer with `gin task comment <epic> "[gin answer] spec-<n>: <answer>"`. When an answered question was `rejected` and the answer is not its first option, count it as `answers_changed`.
    5. Review table: take one reply, `ok all`, `ok all except <epic>...`, or a correction per epic. A correction becomes `gin task comment <epic> "[gin correction] spec: <text>"`. For each approved epic, from its worktree: `gin record requirement-confirmed --evidence <spec path relative to the worktree> --actor <user> --workflow-id <epic> --repository <worktree>`, then `gin points <epic> <n> --stage discuss --reason "<reason>"` from the spec's `Points:` line.
    6. When the reply holds a correction or an `answers_changed` answer, write `[gin batch] spec review: corrected=<n> answers_changed=<n>` per epic.
    7. End with `Next: /clear, then /gin:batch-discuss` while an epic of the batch is not `confirmed`, else `Next: /clear, then /gin:plan <epic>`. Part 1 names `/gin:plan` because `test_skill_visibility.py::test_slash_names_carry_the_plugin_prefix` fails on a `/gin:<name>` with no `skills/<name>/SKILL.md`; Track 8 changes it to `/gin:batch-plan` (changed 2026-12-27 during execute).
  - `in-session.md` (at most 3,000 characters, named in backticks, never linked): for each `draft` entry, one after another, follow `rules.drafter` with the entry as input. Then, for its `evidence` questions, follow `rules.checker` as a separate pass and move unsupported ones to `asked` with `rejected: true`. Build the summary of `SUMMARY` in `batch_schemas.py` and continue at the skill's close step. It names both stages, so Track 8 reuses it unchanged.
  - `discuss/SKILL.md`: extend the sentence at line 20 so it leaves out `[gin learn]`, `[gin batch]`, `[gin correction]`, and the `spec-*`/`plan-*` `[gin question]` and `[gin answer]` comments. Add one bullet under **Roadmap epic**: when `.planning/worktrees/<id>` exists, work there; when a spec naming the epic exists there, start from it and its `[gin answer] spec-*` comments instead of asking from the start. The total addition is at most 400 characters.
  - `plan/SKILL.md:20`: "other than `[gin learn]`" becomes the same tag list. Add one sentence: an epic with a plan in `.planning/worktrees/<id>` starts from that plan. The total addition is at most 400 characters.
  - `lifecycle.md`'s new section: what a run does, the three classes, the question list, the review table, `gin batch report`, and that the gate is still recorded with the user as actor. Link `../reference/cli.md#gin-batch`.
- **Interfaces**:
  - Slash command `/gin:batch-discuss [epic...]`; `gin stage batch-discuss`.
- **Tests**:
  - `test_skill_routing.py`: `test_batch_discuss_calls_prepare_workflow_and_close_in_order`; `test_batch_discuss_records_from_the_worktree` (`--repository <worktree>` on the `gin record` line); `test_batch_discuss_next_lines` (both `Next:` lines verbatim); `test_discuss_and_plan_leave_out_batch_tags` (both files name `[gin batch]`, `[gin correction]`, and `spec-*`); `test_discuss_resumes_from_a_draft`.
  - `test_token_budget.py`: `test_batch_in_session_loads_on_demand` (`skills/batch-discuss/in-session.md` is not in `stage_chain(SRC, "batch-discuss")` and is at most 3,000 characters).
  - `test_prime.py`: `test_open_questions_lists_spec_questions_apart` (`[gin question] spec-1: ...`, `[gin question] spec-2: ...`, and `[gin answer] spec-1: ...` give only `spec-2: ...`; with no answer both are listed).
  - Existing: `test_each_stage_chain_within_budget`, `test_every_stage_prints_a_brief_with_its_contract_sections`, `test_the_contract_headings_the_brief_cuts_by_exist`, `test_no_harness_or_workspace_wording_is_left_in_the_skills`, `test_skill_visibility`, `test_description_chars`, `test_every_skill_is_in_the_skills_reference`.

### Track 6: Shadow run of `/gin:batch-discuss`
- **Dependencies**: Track 5
- **Files**:
  - Create `.planning/knowledge/batch-discuss-shadow-run.md`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** a person runs the batch in a real Claude Code session; the agent only records what was seen.
- **Human gate**: a person installs the branch (`./install.sh`), then runs `/gin:batch-discuss` in an interactive Claude Code session on this repository's backlog. They answer the question list, approve or correct each spec in the review table, and run `gin batch report --json` at the end.
- **Acceptance criteria**: the knowledge record holds the `gin batch report --json` output and the result of each check below, with the command output it rests on; each failed check has a bead.
- **Estimated complexity**: low
- **Decisions**:
  - Checks: US-1 (the suggestion order and dependency filter on the real backlog; specs that pass lint in `.planning/worktrees/<epic>` on `feat/<topic>`; a second `prepare` during the run prints the held line); US-2 (one reply answers the list, and a left-out question takes its recommendation); US-3 (`gin state --workflow-id <epic>` shows `requirement_confirmed=unmet` before the reply, and after `ok all except <epic>` it shows `satisfied` from the main checkout for the others; a correction shows a new draft on the next run); US-6 (each drafted epic has the four counts, and the report sums them).
  - The record gives, per epic, `evidence`, `assumed`, `asked`, `citations_rejected`, `corrected`, and `answers_changed`. These are the roadmap phase's measure: how many questions the user still answers.
  - A failed check opens a bug bead discovered from the epic and is recorded in the knowledge file; it does not reopen Tracks 1 to 5.
- **Interfaces**: none.
- **Tests**: none; the record and the report output are the evidence that close part 1.

### Track 7: Plan stage in prepare and close
- **Dependencies**: Track 6
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch.py` (`plan_step`, `PLAN` in `suggest` and `hold`, `DRAFT_STEPS`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch_cli.py` (`--stage plan` in `prepare` and `close`; dependency-change warning)
  - Create `plugins/gin-workflow/src/templates/batch/plan-drafter.md`
  - Modify `docs/reference/cli.md` (`--stage plan` in the `gin batch` section)
  - Test `tests/workflow_core/test_batch.py`
  - Test `tests/workflow_core/test_batch_prepare.py`
  - Test `tests/workflow_core/test_batch_close.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** eight plan steps, the spec's `TQ-<n>` lines read from the worktree, `gin orchestrate --check` as the plan check, and the approvals column. The interfaces from Tracks 1 to 4 already exist, so the work is bounded, but it has many cases.
- **Acceptance criteria**: the named tests pass; all `test_batch*.py` pass; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `plan_step`, in order, first match (spec, `### Steps of an epic`): `orchestrated` when `orchestration_ready`; `orchestrate_pending` when `plan_approved`; `plan_questions` when an open `plan-<n>` question or `open_tqs` exists; `plan_redraft` when a `plan-*` answer or `plan` correction is newer than `plan_time`; `plan_review` when `plan` is set; `plan_draft` when every blocker satisfies `closed(id)`; else `plan_waiting`. `plan_pr` is added in Track 9. `DRAFT_STEPS` gains `plan_draft` and `plan_redraft`.
  - `suggest(epics, PLAN, closed)`: open epics with `requirement_confirmed` and without `orchestration_ready`, at any step. `plan_waiting` epics are listed with `waiting_on` (the open blockers) and `selectable: false`. Same order as the spec stage.
  - `prepare --stage plan` drafts only epics with `requirement_confirmed`; another id goes to `skipped` with `batch.refusal`. It finds the plan with `find_files(main, epic, "plan")` under `.planning/plans/`. It reads `open_tqs` from `specs.technical_questions(worktree / spec)` (questions without `decision`) and the plan template from `<skills>/plan/plan-schema.md`. The draft entry gains `spec` (path relative to the worktree), `templates` (`{"plan-schema.md": ...}`), `output` (`.planning/plans/<today>-<topic>.md`), `catalog` (models and efforts), and `check` (`gin orchestrate --plan <file or output> --workflow-id <epic> --check --repository <worktree>`). `rules.drafter` is `templates/batch/plan-drafter.md`. `orchestrate_pending` epics go to `pending`.
  - Dependency-change warning: for each epic in the run with `requirement_confirmed`, when a blocker's spec draft time is later than the timestamp of the epic's latest `requirement.confirmed` event, `warnings` gets `<epic>: the spec of <blocker> changed after <epic> was confirmed`. Nothing is reopened.
  - `close --stage plan`: the file check is `orchestrate.run(worktree, worktree / file, epic, actor=None, check=True, no_worktrees=False, start=worktree, emit=lambda line: None)` instead of spec lint; a non-zero code fails the epic with `orchestrate --check: <first diagnostic>` (from the result's `diagnostics`). An `asked` question with `tq` set gets no comment. The question list also lists each open `TQ-<n>` of the spec as `<epic>-TQ<n>: <text>`. The review table adds an `Approvals` column from the plan's `## Notes` lines `- Approval needed: <name>`, where `<name>` is one of `production-impacting parallel work`, `change of execution strategy`, `skip worktrees`. The Summary column comes from `## Objective`.
  - `plan-drafter.md` (at most 4,000 characters) has the spec-drafter's rules, with these differences: write the plan from `plan-schema.md` with the line `Epic: <epic>`; choose `Model:` and `Effort:` from `catalog` with the schema's Route Rubric; write each new technical question as `- TQ-<n>:` under `## Open Technical Questions` of the spec in the worktree, commit it, and list it as `asked` with `tq`; with open `TQ-<n>` lines, draft on the recommended options; write each needed approval as `- Approval needed: <name>` under `## Notes`; run `check` until it exits 0; commit as `docs(plan): <title> (<epic>)`.
- **Interfaces**:
  - `def plan_step(epic: EpicView, closed: Callable[[str], bool]) -> str` in `batch.py`
  - `prepare(root, "plan", ids, skills)` and `close(root, "plan", ...)` as in Tracks 3 and 4
- **Tests**:
  - `test_batch.py`: `test_plan_steps_in_order` (one fixture per step, including `plan_questions` from an open `TQ-<n>` only, and `plan_waiting`); `test_suggest_plan_lists_waiting_as_unselectable`; `test_refusal_of_unconfirmed_epic_for_plan`.
  - `test_batch_prepare.py` (`bd`): `test_plan_stage_refuses_unconfirmed_epic` (US-4 message verbatim); `test_plan_draft_entry_has_schema_catalog_and_orchestrate_check`; `test_orchestrate_pending_is_pending`; `test_waiting_epic_is_skipped_not_drafted`; `test_warns_when_dependency_spec_changed_after_confirmation`.
  - `test_batch_close.py` (`bd`): `test_plan_question_list_includes_open_tqs` (US-4); `test_plan_orchestrate_check_failure_fails_the_epic`; `test_plan_review_table_lists_approvals`.

### Track 8: `/gin:batch-plan`, orchestration on approval, and the scheduled run in the epic worktree
- **Dependencies**: Track 7
- **Files**:
  - Create `plugins/gin-workflow/src/skills/batch-plan/SKILL.md`
  - Modify `plugins/gin-workflow/src/skills/batch-discuss/SKILL.md` (step 7: `else Next: /clear, then /gin:batch-plan`, and `test_batch_discuss_next_lines` to match)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/budget.py:10` (`"batch-plan"` in `STAGES`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/stage_brief.py:23-46` (`SECTIONS` and `PROJECT_KEYS` for `batch-plan`)
  - Modify `plugins/gin-workflow/src/skills/execute/scheduled.md:6` (reuse `.planning/worktrees/<epic>` on `feat/<topic>`)
  - Modify `docs/reference/skills.md`, `docs/reference/skills.vi.md` (a `batch-plan` row), `docs/concepts/lifecycle.md` (the batch section covers plans and orchestration)
  - Test `tests/workflow_core/test_skill_routing.py`
  - Test `tests/workflow_core/test_batch_worktree_gates.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** mostly instruction text following the Track 5 pattern, plus one integration test that runs `gin orchestrate` from a linked worktree to prove TQ-2.
- **Acceptance criteria**: the named tests pass; the Track 5 existing-test list passes for both batch stages; the review approves.
- **Estimated complexity**: medium
- **Decisions**:
  - `SECTIONS["batch-plan"] = ("State and gates", "Evidence", "Approvals", "Git", "Handoff")`; `PROJECT_KEYS["batch-plan"] = ("layout", "worktree", "team")`.
  - `SKILL.md` frontmatter as in Track 5 with `name: batch-plan`, a description of at most 110 characters, and `` !`gin stage batch-plan || true` ``. The body follows Track 5 with `--stage plan`. These are the differences:
    - The suggestion shows `plan_waiting` epics with their open dependency, and they cannot be chosen.
    - A `<epic>-TQ<n>` answer, or an answer to a plan question that the drafter also wrote as a `TQ-<n>` line, writes `Decision: <answer>` under that line in the worktree's spec and commits it.
    - For each approved plan, in order: `gin task update <epic> --notes "<approvals from the table>"`; `gin record plan-approved --evidence <plan> --actor <user> --workflow-id <epic> --repository <worktree>`; `gin orchestrate --plan <plan> --workflow-id <epic> --actor <user> --repository <worktree>`, plus `--no-worktrees` when the table lists `skip worktrees`.
    - At `orchestrate_pending` the skill runs `gin orchestrate` again. On exit 1 it prints the findings and leaves the epic at that step.
    - The skill ends with `Next: /clear, then /gin:batch-plan` while an epic is not `orchestrated`, else `Next: /clear, then /gin:schedule`.
    - The in-session fallback is `in-session.md` in the `batch-discuss` skill's folder, named in backticks.
  - `scheduled.md:6`: before `gin worktree checkout`, add one sentence: when `.planning/worktrees/<epic>` already exists on `feat/<topic>`, use it and run no checkout.
- **Interfaces**:
  - Slash command `/gin:batch-plan [epic...]`; `gin stage batch-plan`.
- **Tests**:
  - `test_skill_routing.py`: `test_batch_plan_records_then_orchestrates_from_the_worktree` (`gin task update`, `gin record plan-approved`, and `gin orchestrate` in that order, each orchestrate and record line with `--repository`); `test_batch_plan_next_lines`; `test_batch_plan_names_the_shared_fallback` (it names `in-session.md` and links no file); `test_scheduled_run_reuses_the_epic_worktree` (the line of `scheduled.md` that names `gin worktree checkout` also names `.planning/worktrees/<epic>`).
  - `test_token_budget.py`: `test_batch_in_session_loads_on_demand` now also checks the `batch-plan` chain.
  - `test_batch_worktree_gates.py`: `test_orchestrate_from_worktree_finds_branch_spec_and_places_tracks_in_main` (TQ-2, `bd`: spec and plan only on `feat/x` in `.planning/worktrees/x`; `gin orchestrate --check --repository <worktree>` exits 0; the full run creates track worktrees under the main checkout's `.planning/worktrees/`; `gin state --workflow-id x` from the main checkout shows `orchestration_ready=satisfied`; the route manifest is under the main checkout's `.agent-workflow/runtime/assignments`).

### Track 9: Team mode for both commands
- **Dependencies**: Track 8
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch.py` (`spec_pr` and `plan_pr` steps)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/batch_cli.py` (drop the team refusal; `spec/<topic>` and `plan/<topic>` branches; `technical`; removing a merged spec worktree)
  - Modify `plugins/gin-workflow/src/templates/batch/spec-drafter.md` (the non-technical rules)
  - Create `plugins/gin-workflow/src/templates/stage/batch-discuss.team.md`
  - Create `plugins/gin-workflow/src/templates/stage/batch-plan.team.md`
  - Modify `docs/guides/team.md:88` (new `### Batch discuss and batch plan` in `## What changes in each stage`: the analyst and developer split)
  - Test `tests/workflow_core/test_batch.py`
  - Test `tests/workflow_core/test_batch_team.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** this crosses team policy (`team.has_policy`, `authorize_record`), host pull requests, and per-member clones and branches. A wrong branch base or a removed worktree with uncommitted work loses a member's work.
- **Acceptance criteria**: the named tests pass; all `test_batch*.py`, `test_team*.py`, and `test_execute_team.py` pass; the review approves. The check on the team's project (`.planning/roadmap.md:45`) is dropped for this track: the user decided on 2026-12-29 that it cannot be done.
- **Estimated complexity**: high
- **Decisions**:
  - Steps: `spec_pr` comes right after `confirmed` in `spec_step`, and `plan_pr` right after `orchestrate_pending` in `plan_step`. Each applies when a `[gin batch] <stage>: pr <url>` comment exists. The url is the text after `pr `.
  - `prepare` in team mode resolves `team = team_for_repo(main)` and `member = require_member(main, team)`. `technical` comes from `team.technical(member)`. For the spec stage, when `team.has_policy("requirement_confirmed", team, kind)`, the branch is `spec/<topic>`; otherwise the solo rules apply. For the plan stage with a `plan_approved` policy, the branch is `plan/<topic>`. It is created after `git fetch origin <default>` from `origin/<default>`, in `.planning/worktrees/<epic>`. When that worktree exists on `spec/<topic>` and `git status --porcelain` there is empty, `worktrees.cleanup(main, epic)` removes it first. If the status is not empty, the epic fails with `spec worktree .planning/worktrees/<epic> has uncommitted changes`. A fetch failure fails the epic.
  - `spec-drafter.md` gains a section "When `technical` is false". It asks business questions only and proposes no approach. Each technical point becomes `- TQ-<n>:` under `## Open Technical Questions` and is listed as `asked` with `tq`, not as an assumption (the `team` skill's discuss rules, `skills/team/SKILL.md:25-28`).
  - `batch-discuss.team.md` (stage brief fragment, names the `team` skill in backticks). For a gate with a policy, the user's `ok` approves opening the pull request. Commit only the spec on `spec/<topic>`, push it, open the pull request as the `team` skill's host reference says, and write `gin task comment <epic> "[gin batch] spec: pr <url>"`. At `spec_pr`, run `gin record requirement-confirmed --evidence <url> --workflow-id <epic> --repository <worktree>`. On exit 1 the epic stays and the missing approvals are printed. Without a policy, follow the solo flow.
  - `batch-plan.team.md` is the same for `plan/<topic>` and `plan-approved`. The batch never runs `gin orchestrate` without `--check` in team mode and reports `/gin:orchestrate <epic>` per epic. The skill ends with `/gin:orchestrate <epic>` per epic in place of `/gin:schedule`.
- **Interfaces**:
  - `spec_step(epic)` and `plan_step(epic, closed)` return `spec_pr` and `plan_pr`; the draft entry's `technical` reflects the member.
- **Tests**:
  - `test_batch.py`: `test_spec_pr_and_plan_pr_steps`.
  - `test_batch_team.py` (`bd`, `team_fixtures`, fake host): `test_non_technical_runner_gets_technical_false`; `test_spec_branch_with_policy_and_feat_without` (US-5: a team without a `requirement_confirmed` policy gets `feat/<topic>`); `test_plan_branch_from_default_after_spec_merge` (`plan/<topic>` based on `origin/<default>`; the spec worktree on a merged `spec/<topic>` is removed); `test_dirty_spec_worktree_fails_the_epic`; `test_spec_pr_step_from_comment` and `test_plan_pr_step_from_comment`; `test_unmerged_spec_pr_stays_with_missing_approvals` (`gin record` exit 1 through the fake host, and the next `prepare` shows `spec_pr`); `test_team_fragments_name_the_team_skill` (both fragments name `` `team` skill ``, `[gin batch] spec: pr`, and `/gin:orchestrate`).

## Integration
- **Branch**: feat/batch-discuss
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto tests/workflow_core/test_batch.py tests/workflow_core/test_batch_schemas.py tests/workflow_core/test_batch_workflow_script.py tests/workflow_core/test_batch_prepare.py tests/workflow_core/test_batch_close.py tests/workflow_core/test_batch_worktree_gates.py tests/workflow_core/test_batch_team.py tests/workflow_core/test_skill_routing.py tests/workflow_core/test_token_budget.py tests/workflow_core/test_stage_brief.py tests/workflow_core/test_skill_visibility.py tests/workflow_core/test_prime.py tests/workflow_core/test_docs_coverage.py tests/test_no_direct_bd.py` passes
- [ ] The full suite passes at pre-push, and again with `bd` and `node` off `PATH` before a release tag
- [ ] `gin docs check` passes
- [ ] Track 6's knowledge record holds the shadow run's `gin batch report --json` output and each check
- [ ] Before the release that carries Track 9, the team flow is checked on the team's project

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
- Track 6 has a human gate: `/goal` runs stop before it, so part 2 starts only after the measured shadow run, as the spec's delivery order says.
