# Track 5 rule inventory: agents, review, and review response

Base commit: `aa63da6d`. Every path is relative to `plugins/gin-workflow/src/`. A `Source` line number refers to the base commit, and a `kept` line number to the tree of the rewrite.

A `decision` names a row of the decisions table of the spec. Four rows (31, 64, 90, 200) name a decision of track 5 in the plan, which applies the "Readers" section of the spec to that line.

Rows 203 to 205 were found during the rewrite: an agent that opened a stage skill also read the brief of that stage.

No test was removed. `test_review_skill_grades_lean_findings` is now `test_reviewer_grades_lean_findings`. These pins moved to the file that now holds the rule: `never stop a process`, `gin evidence check`, the two verdict lines, the `lean` grading words, and the link to `docs-style.md` (from the `review` skill to `agents/code-reviewer.md`); `section 2 (Implement)` of the developer became `Rules never widen the scope`.

## agents/agent-researcher.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 1 | Runs on `model: haiku` at `effort: low` | `agents/agent-researcher.md:5-6` | `test_only_the_researcher_declares_a_model`, `test_researcher_runs_on_the_weakest_model_at_low` | kept: `agents/agent-researcher.md:5` |
| 2 | Answer what the planner must know before the work is decomposed | `agents/agent-researcher.md:11` | none | kept: `agents/agent-researcher.md:11` |
| 3 | Do not modify source code | `agents/agent-researcher.md:13` | none | kept: `agents/agent-researcher.md:13` |
| 4 | With an authorized durable artifact, write or hand off `.planning/research/<topic>-RESEARCH.md`; otherwise return the report | `agents/agent-researcher.md:13`, `agents/agent-researcher.md:50` | none | kept: `agents/agent-researcher.md:13` |
| 5 | Read `AGENTS.md` and `CLAUDE.md` when present | `agents/agent-researcher.md:19` | none | kept: `agents/agent-researcher.md:19` |
| 6 | Look up the repository with `codegraph explore` when `.codegraph/` exists, else grep and read | `agents/agent-researcher.md:20` | none | kept: `agents/agent-researcher.md:20` |
| 7 | Read `03-ARCHITECTURE.md` when it exists and the topic needs architecture context | `agents/agent-researcher.md:20` | none | kept: `agents/agent-researcher.md:20` |
| 8 | Prefer official documentation, release notes, registries, and repository evidence over unverified web results | `agents/agent-researcher.md:24` | none | kept: `agents/agent-researcher.md:24` |
| 9 | Training knowledge is a hypothesis until verified | `agents/agent-researcher.md:25` | none | kept: `agents/agent-researcher.md:25` |
| 10 | Tag each claim `[VERIFIED: source]`, `[CITED: URL]`, or `[ASSUMED]` | `agents/agent-researcher.md:26-29` | none | kept: `agents/agent-researcher.md:27` |
| 11 | Give a confidence of `HIGH`, `MEDIUM`, or `LOW` | `agents/agent-researcher.md:30` | none | kept: `agents/agent-researcher.md:30` |
| 12 | Verify a negative claim with an authoritative source before stating it as fact | `agents/agent-researcher.md:31` | none | kept: `agents/agent-researcher.md:31` |
| 13 | No stack migration advice unless the caller asks for migration research | `agents/agent-researcher.md:32` | none | kept: `agents/agent-researcher.md:32` |
| 14 | Do not read or expose secret values | `agents/agent-researcher.md:33` | none | kept: `agents/agent-researcher.md:33` |
| 15 | Run only `git log`, `git show`, `--help`, and `codegraph`; no mutating command, script, build, or test | `agents/agent-researcher.md:34` | none | kept: `agents/agent-researcher.md:34` |
| 16 | The report has nine named parts | `agents/agent-researcher.md:38-48` | none | kept: `agents/agent-researcher.md:38` |
| 17 | In a durable artifact, `Decisions for plan` is the first substantive section after the summary | `agents/agent-researcher.md:50` | none | kept: `agents/agent-researcher.md:13` |

## agents/docs-writer.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 18 | Gather evidence with `codegraph explore` when `.codegraph/` exists, else grep and direct reads | `agents/docs-writer.md:11`, `agents/docs-writer.md:16` | none | kept: `agents/docs-writer.md:14` |
| 19 | Write documentation only when the request, bead, plan, or handoff authorizes it | `agents/docs-writer.md:14` | none | kept: `agents/docs-writer.md:12` |
| 20 | Read the bead, the plan, and the target files before writing | `agents/docs-writer.md:15` | none | kept: `agents/docs-writer.md:13` |
| 21 | Concrete repository evidence comes before a claim | `agents/docs-writer.md:16` | none | kept: `agents/docs-writer.md:14` |
| 22 | Follow the rules checklist of the handoff (`gin rules --files <pages>`) and `references/docs-style.md` | `agents/docs-writer.md:17` | `test_docs_writers_and_reviewer_load_docs_style` | kept: `agents/docs-writer.md:15` |
| 23 | Ask for the checklist when none was passed | `agents/docs-writer.md:17` | none | kept: `agents/docs-writer.md:15` |
| 24 | Index output is a hint until checked against files; direct inspection is enough without an index | `agents/docs-writer.md:18` | none | kept: `agents/docs-writer.md:14` |
| 25 | Separate facts from inference; label assumptions, uncertainty, stale-looking references, and missing evidence | `agents/docs-writer.md:19` | none | kept: `agents/docs-writer.md:16` |
| 26 | Own prose, structure, examples, and Mermaid diagrams; leave no raw lookup notes | `agents/docs-writer.md:20` | none | kept: `agents/docs-writer.md:17` |
| 27 | Edit only the authorized files; report a needed change elsewhere | `agents/docs-writer.md:21` | none | kept: `agents/docs-writer.md:12` |
| 28 | Run only `git log`, `git show`, `--help`, and `codegraph`; no mutating command, script, build, or test | `agents/docs-writer.md:22` | none | kept: `agents/docs-writer.md:18` |
| 29 | The handoff has four named parts | `agents/docs-writer.md:25-30` | none | kept: `agents/docs-writer.md:21` |

## agents/developer.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 30 | Make the code, test, and configuration changes of one bead, track, or quick change | `agents/developer.md:9` | none | kept: `agents/developer.md:9` |
| 31 | Follow section 2 of the `execute` skill, or the `quick` skill for a quick change | `agents/developer.md:9` | `test_developer_agent_reports_normalized_status` | decision: track 5, `developer.md` line 9 (spec, section Readers); the rules are rows 53 to 62 |
| 32 | The dispatcher has claimed the bead and chosen the route | `agents/developer.md:9` | none | kept: `agents/developer.md:9` |
| 33 | Do not redefine architecture, expand scope, or change ownership boundaries silently | `agents/developer.md:11` | none | kept: `agents/developer.md:11` |
| 34 | Report a needed architecture, data model, security, dependency, or workflow change outside the scope before editing | `agents/developer.md:11` | none | kept: `agents/developer.md:11` |
| 35 | Read the assignment with `gin task show <id>` and the plan track; the file list is the write boundary | `agents/developer.md:16` | none | kept: `agents/developer.md:16` |
| 36 | Read `project.shape`, `project.rigor`, and `project.verify_commands` from `gin state --format json` | `agents/developer.md:17` | none | kept: `agents/developer.md:17` |
| 37 | Load one shape appendix; both only when the task spans both | `agents/developer.md:18` | none | kept: `agents/developer.md:18` |
| 38 | Look up related code with `codegraph explore` when `.codegraph/` exists, else grep and read | `agents/developer.md:19` | none | kept: `agents/developer.md:19` |
| 39 | Follow the rules block that was passed, or run `gin rules --files <scope>` | `agents/developer.md:20` | `test_rules_injected_only_into_implement_and_review_paths` | kept: `agents/developer.md:20` |
| 40 | On a `greenfield` project, tooling setup starts from the `suggest` snippets of `gin setup doctor --format json` | `agents/developer.md:21` | `test_greenfield_tooling_task_uses_rule_tool_check_snippets` | kept: `agents/developer.md:21` |
| 41 | SDD: with `project.layout: sdd`, REQ-IDs go into new or changed test names or comments | `agents/developer.md:22` | none | kept: `agents/developer.md:22` |
| 42 | Team: with `project.team.enabled`, commit messages follow `team.commit_convention` | `agents/developer.md:23` | none | kept: `agents/developer.md:23` |
| 43 | Edit only authorized files and behavior | `agents/developer.md:26` | none | kept: `agents/developer.md:26` |
| 44 | Preserve module boundaries, contracts, data ownership, styling, and runtime assumptions unless the plan authorizes a change | `agents/developer.md:27` | none | kept: `agents/developer.md:27` |
| 45 | Follow `Steps`; with none, derive them from the acceptance criteria, `Interfaces`, and `Tests` | `agents/developer.md:28` | `test_execute_and_developer_follow_steps_or_derive_them` | kept: `agents/developer.md:28` |
| 46 | Test first: failing test, watch it fail, narrowest change, watch it pass | `agents/developer.md:28` | `test_execute_and_developer_follow_steps_or_derive_them` | kept: `agents/developer.md:28` |
| 47 | Prefer existing helpers, patterns, and abstractions over new infrastructure | `agents/developer.md:29` | none | kept: `agents/developer.md:29` |
| 48 | Test by `project.run_at`: `track` runs `verify_commands`; `push` or `host` runs the tests of the change plus configured lint and typecheck | `agents/developer.md:30` | `test_developer_tests_follow_run_at` | kept: `agents/developer.md:31` |
| 49 | Never mask a failing verification; reproduce, fix, rerun, or report the blocker with evidence | `agents/developer.md:31` | none | kept: `agents/developer.md:30` (the `debugging` skill holds "reproduce", `skills/debugging/SKILL.md:13`) |
| 50 | Workspace: a `Reads:` repository is read-only; no edit, commit, branch switch, or pull | `agents/developer.md:32` | `test_skills_and_developer_carry_the_reads_repositories` | kept: `agents/developer.md:33` |
| 51 | Report exactly one of four statuses, each with its evidence | `agents/developer.md:35-40` | `test_developer_agent_reports_normalized_status` | kept: `agents/developer.md:36` |
| 52 | The handoff has `Changed`, `Verification`, `Risks`, `Learnings`, and `Beads status` | `agents/developer.md:42-47` | `test_learn_comments_from_every_stage` | kept: `agents/developer.md:44` |

## Rules the developer read in execute section 2 and in quick

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 53 | Keep changes minimal and in scope | `skills/execute/SKILL.md:21` | none | kept: `agents/developer.md:26` |
| 54 | Read the shape appendix before editing | `skills/execute/SKILL.md:22` | none | kept: `agents/developer.md:18`, under `agents/developer.md:14` |
| 55 | Rules never widen the scope | `skills/execute/SKILL.md:23` | none | kept: `agents/developer.md:20` |
| 56 | Validate immediately and keep the command output as evidence | `skills/execute/SKILL.md:25` | none | kept: `agents/developer.md:30` |
| 57 | Do not proceed while tests fail or acceptance criteria are unmet | `skills/execute/SKILL.md:25` | none | kept: `agents/developer.md:30` |
| 58 | Stop on a blocker, plan gap, unclear instruction, or repeated validation failure; do not guess | `skills/execute/SKILL.md:26` | none | kept: `agents/developer.md:32` |
| 59 | The bead stays in progress with a note | `skills/execute/SKILL.md:26` | none | kept: `agents/developer.md:32` |
| 60 | A failure goes to the `debugging` skill | `skills/execute/SKILL.md:26` | none | kept: `agents/developer.md:30` |
| 61 | A worker returns its learnings, and the session posts them | `skills/execute/SKILL.md:27` | `test_learn_comments_from_every_stage` | kept: `agents/developer.md:47` |
| 62 | Quick: write a failing test first when behavior changes | `skills/quick/SKILL.md:21` | none | kept: `agents/developer.md:28` |

## agents/code-reviewer.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 63 | Check the change against the plan, bead, criteria, conventions, and quality standards | `agents/code-reviewer.md:9` | none | kept: `agents/code-reviewer.md:9` |
| 64 | Do not modify files | `agents/code-reviewer.md:11` | none | decision: track 5, the wording of the `review` skill; now `agents/code-reviewer.md:9` |
| 65 | Read the bead, the plan or track, the criteria, the file scope, and the constraints | `agents/code-reviewer.md:17` | none | kept: `agents/code-reviewer.md:13` |
| 66 | Inspect the current diff or the range the caller gave | `agents/code-reviewer.md:18` | none | kept: `agents/code-reviewer.md:14` |
| 67 | Read each changed file in full when practical | `agents/code-reviewer.md:19` | none | kept: `agents/code-reviewer.md:14` |
| 68 | Read `AGENTS.md`, `CLAUDE.md`, linter and test configs, and nearby code | `agents/code-reviewer.md:20` | none | kept: `agents/code-reviewer.md:15` |
| 69 | Look up callers with `codegraph explore` when `.codegraph/` exists, else grep | `agents/code-reviewer.md:20` | none | kept: `agents/code-reviewer.md:15` |
| 70 | With an index, run `codegraph impact` or `codegraph callers` per changed public symbol; an outside caller that should have changed is a finding | `agents/code-reviewer.md:20` | none | kept: `agents/code-reviewer.md:15` |
| 71 | Use the rules block of the request, or run `gin rules --files <changed files>` | `agents/code-reviewer.md:21` | `test_rules_injected_only_into_implement_and_review_paths` | kept: `agents/code-reviewer.md:16` |
| 72 | Check `critical` and `high` rules first; cite `<pack>#<anchor>` | `agents/code-reviewer.md:21` | none | kept: `agents/code-reviewer.md:16` |
| 73 | Name completed, missing, and partial requirements | `agents/code-reviewer.md:29-30` | none | kept: `agents/code-reviewer.md:21` |
| 74 | Name each deviation and whether it is justified | `agents/code-reviewer.md:31-32` | none | kept: `agents/code-reviewer.md:21` |
| 75 | Check correctness, edge cases, error handling, and input validation at boundaries | `agents/code-reviewer.md:38-39` | none | kept: `agents/code-reviewer.md:22` |
| 76 | Check type safety and unsafe casts | `agents/code-reviewer.md:40` | none | kept: `agents/code-reviewer.md:22` |
| 77 | Check injection, auth, data exposure, and unsafe file or network handling | `agents/code-reviewer.md:41` | none | kept: `agents/code-reviewer.md:22` |
| 78 | Check performance: N+1, needless re-renders, leaks, hot paths | `agents/code-reviewer.md:42` | none | kept: `agents/code-reviewer.md:22` |
| 79 | Check maintainability: ownership, coupling, dead code, unneeded abstractions | `agents/code-reviewer.md:43` | none | kept: `agents/code-reviewer.md:22` |
| 80 | Judge whether critical behavior and regressions are tested, by behavior and not implementation detail | `agents/code-reviewer.md:47` | none | kept: `agents/code-reviewer.md:23` |
| 81 | Name missing tests or commands to run before closure | `agents/code-reviewer.md:47` | none | kept: `agents/code-reviewer.md:23` |
| 82 | A finding blocks only for wrong behaviour, an unmet criterion or requirement, a security defect, or data loss | `agents/code-reviewer.md:51` | `test_reviewer_brief_names_the_blocking_classes` | kept: `agents/code-reviewer.md:30` |
| 83 | Everything else is a note: reported, never a reason to request changes | `agents/code-reviewer.md:51` | `test_reviewer_brief_names_the_blocking_classes` | kept: `agents/code-reviewer.md:30` |
| 84 | Blocking findings come first | `agents/code-reviewer.md:51` | none | kept: `agents/code-reviewer.md:34` |
| 85 | Each finding has seven named fields; `Id` is stable across cycles | `agents/code-reviewer.md:51-59` | `test_review_response_and_reviewer_use_the_ledger_only_when_on` | kept: `agents/code-reviewer.md:36` |
| 86 | `Severity` is `CRITICAL`, `IMPORTANT`, or `SUGGESTION` | `agents/code-reviewer.md:54` | none | decision: `agents/code-reviewer.md`, line 54 against line 65; now `agents/code-reviewer.md:37` |
| 87 | With no issue, say so and list residual risks or test gaps | `agents/code-reviewer.md:61` | none | kept: `agents/code-reviewer.md:44` |
| 88 | The report starts with the `spec:` and `code:` lines and their meaning | `agents/code-reviewer.md:65` | `test_reviewer_report_starts_with_two_verdict_lines` | kept: `agents/code-reviewer.md:48` |
| 89 | With notes only, both lines say `approved` | `agents/code-reviewer.md:65` | `test_reviewer_report_starts_with_two_verdict_lines` | kept: `agents/code-reviewer.md:48` |
| 90 | Follow the `review` skill, reviewer section | `agents/code-reviewer.md:65` | none | decision: track 5, the section moves here (spec, section Readers); the rules are rows 118 to 132 |
| 91 | With `project.review_ledger: true`, read the `ledger.md` path and record the review in the ledger | `agents/code-reviewer.md:65` | `test_review_response_and_reviewer_use_the_ledger_only_when_on`, `test_review_commits_before_requesting` | kept: `agents/code-reviewer.md:50` |
| 92 | Ledger order: `start-review`, `add-finding`, `approve` only when every finding is terminal, else request changes, `render` | `agents/code-reviewer.md:65` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:13`, `skills/review/ledger.md:14`, `skills/review/ledger.md:16` |
| 93 | The ledger takes the severities `CRITICAL`, `IMPORTANT`, `MINOR`, `SUGGESTION` | `agents/code-reviewer.md:65` | none | kept: `agents/code-reviewer.md:30` |
| 94 | Without the ledger, findings travel only in the report | `agents/code-reviewer.md:65` | none | kept: `agents/code-reviewer.md:50` |
| 95 | Do not close Beads issues; that follows verification and handoff | `agents/code-reviewer.md:67` | none | kept: `agents/code-reviewer.md:9` |

## skills/review/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 96 | Review after every track, after a major feature, and before merge | `skills/review/SKILL.md:14` | none | kept: `skills/review/SKILL.md:14` |
| 97 | Never skip a review because the change is simple | `skills/review/SKILL.md:14` | none | decision: `discuss` skill, line 18, and `review` skill, line 14; now `skills/review/SKILL.md:14` |
| 98 | A finished implementation starts review and is no evidence for closing | `skills/review/SKILL.md:14` | none | kept: `skills/review/SKILL.md:14` |
| 99 | Read the four settings from the brief's `Project:` line | `skills/review/SKILL.md:14` | none | kept: `skills/review/SKILL.md:16` |
| 100 | `project.review: self_check`: no reviewer; after step 1 the implementer re-reads the diff for debug leftovers, secrets, and test coverage, and fixes | `skills/review/SKILL.md:15` | `test_review_skill_names_the_ledger_only_when_it_is_on` | kept: `skills/review/SKILL.md:17` |
| 101 | With a self check, nothing else of the skill applies | `skills/review/SKILL.md:15` | none | decision: `review` skill, line 15 against line 20; now `skills/review/SKILL.md:17` |
| 102 | With `review_ledger=true`, read `ledger.md`; its sections say where their commands go | `skills/review/SKILL.md:16` | `test_review_skill_names_the_ledger_only_when_it_is_on`, `test_review_commits_before_requesting` | kept: `skills/review/SKILL.md:18` |
| 103 | Otherwise run no `review-ledger.py` command and write nothing under `.planning/reviews/` | `skills/review/SKILL.md:16` | `test_review_skill_names_the_ledger_only_when_it_is_on` | kept: `skills/review/SKILL.md:18` |
| 104 | Commit the track's changes before requesting | `skills/review/SKILL.md:19` | `test_review_commits_before_requesting` | kept: `skills/review/SKILL.md:21` |
| 105 | Requesting: `track` runs `gin evidence run` and fixes failures first; `push` or `host` runs the tests of the changed code only | `skills/review/SKILL.md:19` | `test_review_tests_follow_run_at` | kept: `skills/review/SKILL.md:21` |
| 106 | Pick the reviewer with `gin reviewer` and its flags | `skills/review/SKILL.md:20` | `test_review_skill_uses_model_and_effort` | kept: `skills/review/SKILL.md:22` |
| 107 | With `mode: self_check`, spawn no reviewer: self check, record, skip the rest of the step | `skills/review/SKILL.md:20` | `test_self_check_mode_runs_no_reviewer` | kept: `skills/review/SKILL.md:23` |
| 108 | Otherwise spawn `gin:code-reviewer` with its `actor_id`, as the mode rules say | `skills/review/SKILL.md:20` | `test_review_skill_uses_model_and_effort` | kept: `skills/review/SKILL.md:24` |
| 109 | The reviewer runs at the implementer's final model and effort, never lower | `skills/review/SKILL.md:20` | none | kept: `skills/review/SKILL.md:25` |
| 110 | Give the diff, requirement, criteria, test evidence, and rules checklist | `skills/review/SKILL.md:20` | `test_rules_injected_only_into_implement_and_review_paths` | kept: `skills/review/SKILL.md:26` |
| 111 | Exclude private reasoning, self-assessment, persuasive summaries, unrelated history, and secrets | `skills/review/SKILL.md:20` | none | kept: `skills/review/SKILL.md:26` |
| 112 | Fixes after `changes requested` go to `gin:developer` at its current route | `skills/review/SKILL.md:20` | none | kept: `skills/review/SKILL.md:28` |
| 113 | The original provider/model route is runtime affinity only; no concrete provider in the plan or Beads | `skills/review/SKILL.md:21` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review/SKILL.md:27` |
| 114 | Handle findings with `review-response`: fix blocking ones, record notes without a cycle, push back with evidence | `skills/review/SKILL.md:22` | `test_notes_never_start_a_cycle` | kept: `skills/review/SKILL.md:28` |
| 115 | After `changes requested`, ask the same reviewer again | `skills/review/SKILL.md:22` | none | kept: `skills/review/SKILL.md:28` |
| 116 | With the ledger off, record each review with `gin reviewer record` and its flags and values | `skills/review/SKILL.md:23` | `test_review_skill_records_each_review` | kept: `skills/review/SKILL.md:29` |
| 117 | The track is approved when both verdicts are `approved` | `skills/review/SKILL.md:23` | `test_review_skill_records_each_review` | kept: `skills/review/SKILL.md:29` |
| 118 | The reviewer is a fresh session or subagent of the same harness with its own actor id, never the implementer's session | `skills/review/SKILL.md:26` | none | kept: `skills/review/SKILL.md:24` |
| 119 | Self-review only under `allow_self_review_fallback`; otherwise a human decides when no route is left | `skills/review/SKILL.md:26` | none | kept: `skills/review/SKILL.md:24` |
| 120 | Inspect in-scope files for correctness, edge cases, error handling, security, performance, and plan alignment | `skills/review/SKILL.md:27` | none | kept: `agents/code-reviewer.md:22`, `agents/code-reviewer.md:21` |
| 121 | Never modify implementation files | `skills/review/SKILL.md:27` | none | kept: `agents/code-reviewer.md:9` |
| 122 | Check `critical` and `high` rules first; cite `<pack>#<anchor>` | `skills/review/SKILL.md:27` | none | kept: `agents/code-reviewer.md:16` |
| 123 | Record a broken `critical` rule as `IMPORTANT` or higher | `skills/review/SKILL.md:27` | none | decision: `agents/code-reviewer.md`, line 54 against line 65; now `agents/code-reviewer.md:32` |
| 124 | Grade a `lean` finding by impact: `high` as `IMPORTANT`, others `MINOR` | `skills/review/SKILL.md:27` | `test_review_skill_grades_lean_findings` | decision: `agents/code-reviewer.md`, line 54 against line 65; now `agents/code-reviewer.md:32` |
| 125 | A `lean` finding names the cut and the replacement; ignore `simplified:` marks | `skills/review/SKILL.md:27` | `test_review_skill_grades_lean_findings` | kept: `agents/code-reviewer.md:32` |
| 126 | Check docs claims against the code; grade per `docs-style.md` | `skills/review/SKILL.md:27` | `test_docs_writers_and_reviewer_load_docs_style` | kept: `agents/code-reviewer.md:25` |
| 127 | Reviewing: `track` cites `gin evidence check` when it exits 0, else runs the tests in isolation; `push` or `host` runs the tests of the changed code only | `skills/review/SKILL.md:28` | `test_review_tests_follow_run_at` | kept: `agents/code-reviewer.md:24` |
| 128 | Run tests in the foreground with a timeout; never stop a process you did not start | `skills/review/SKILL.md:28` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `agents/code-reviewer.md:24` |
| 129 | Check each requirement of the track against the code, not only the diff | `skills/review/SKILL.md:29` | none | kept: `agents/code-reviewer.md:21` |
| 130 | For a claimed fix, check the tree; never accept what you could not confirm | `skills/review/SKILL.md:29` | none | kept: `agents/code-reviewer.md:26` |
| 131 | The report starts with the two verdict lines; each finding has an id, severity, file and line, and fix | `skills/review/SKILL.md:30` | `test_reviewer_report_starts_with_two_verdict_lines` | kept: `agents/code-reviewer.md:48`, `agents/code-reviewer.md:36` |
| 132 | Only a blocking finding requests changes; everything else is a note | `skills/review/SKILL.md:30` | none | kept: `agents/code-reviewer.md:30` |
| 133 | Each recorded review is one cycle; `gin reviewer --task-id` prints the next `cycle` and exits 2 at the cap | `skills/review/SKILL.md:33` | none | kept: `skills/review/SKILL.md:32` |
| 134 | After `project.max_cycles` cycles without approval, ask the user; an allowed extra cycle runs without `--task-id` | `skills/review/SKILL.md:33` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review/SKILL.md:32` |
| 135 | Never loop unbounded; never manufacture approval | `skills/review/SKILL.md:33` | `test_review_skill_names_the_ledger_only_when_it_is_on` | kept: `skills/review/SKILL.md:32` (the cap in the same line bounds the loop) |

## skills/review/ledger.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 136 | Applies with `project.review_ledger: true` | `skills/review/ledger.md:3` | none | kept: `skills/review/ledger.md:3` |
| 137 | A ledger lives in `.planning/reviews/<bead-id>/`, legacy `.planning/<bead-id>/` | `skills/review/ledger.md:3` | none | kept: `skills/review/ledger.md:3` |
| 138 | Workspace: a child track's ledger lives in the parent's `.planning/reviews/`; team mode follows the `team` skill | `skills/review/ledger.md:3` | text test in `SkillRoutingTests` (workspace, parent, `review-ledger.py`) | kept: `skills/review/ledger.md:3` |
| 139 | Every command is `python3 review-ledger.py <cmd> --bead-id <bead-id>`; never hand-write or copy `review.json` | `skills/review/ledger.md:3` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:3` |
| 140 | Write literal flags, never shell variables; check the exit code; report only what the output shows | `skills/review/ledger.md:3` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review/ledger.md:3` |
| 141 | Steps 1 and 2 run before Requesting step 1, and step 3 after it | `skills/review/ledger.md:6` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:6` |
| 142 | `init` once, with the scope and `--max-cycles` | `skills/review/ledger.md:7` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:7`; the required `--review-ref` and `--actor-id` added (criterion 6) |
| 143 | `checkpoint` snapshots the reviewed tree | `skills/review/ledger.md:8` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:8` |
| 144 | `transition-requested --to review-requested`, or the reviewer cannot approve | `skills/review/ledger.md:9` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:9` |
| 145 | After `changes-requested`: fix, `--to implementation-in-progress`, `checkpoint`, request again | `skills/review/ledger.md:10` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:10`; the required `--actor-id` added (criterion 6) |
| 146 | `start-review` takes the lease; the ledger refuses the init actor | `skills/review/ledger.md:13` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:13` |
| 147 | `--force-takeover` only when authorized; `resync-lease` after a stale revision; `validate` replays | `skills/review/ledger.md:13` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:13`; the required `--actor-id` added (criterion 6) |
| 148 | Record each issue with `add-finding` | `skills/review/ledger.md:14` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:14` |
| 149 | A claimed fix is checked in the tree: `verify-finding` or `reopen-finding`; `verified` is terminal | `skills/review/ledger.md:15` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:15`; the required flags named (criterion 6) |
| 150 | Re-run `checkpoint` before approving when sources changed | `skills/review/ledger.md:15` | none | kept: `skills/review/ledger.md:15` |
| 151 | `approve` when every finding is terminal, else `--to changes-requested`; `reject` only invalidates an approval | `skills/review/ledger.md:16` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review/ledger.md:16` |
| 152 | Then `render`, then `release-lease` | `skills/review/ledger.md:16` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:16` |
| 153 | `start-review` exits 1 at the cap: return `human_decision_required`, do not retry | `skills/review/ledger.md:19` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:19` |
| 154 | `record-human-decision` without `--finding-id` allows one more `start-review` | `skills/review/ledger.md:19` | `test_ledger_reference_keeps_every_ledger_command` | kept: `skills/review/ledger.md:19` |

## skills/review-response/SKILL.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 155 | Verify before implementing, ask before assuming, technical correctness over social comfort | `skills/review-response/SKILL.md:9` | none | kept: `skills/review-response/SKILL.md:9` |
| 156 | Per finding: read, restate or ask, check against the codebase, decide, respond, implement one at a time with a test | `skills/review-response/SKILL.md:9` | none | kept: `skills/review-response/SKILL.md:9` |
| 157 | Walk findings in severity order; each gets an explicit answer | `skills/review-response/SKILL.md:12` | none | kept: `skills/review-response/SKILL.md:12`, `skills/review-response/SKILL.md:9` |
| 158 | Definition of a note | `skills/review-response/SKILL.md:12` | none | decision: Repeated passages; now `agents/code-reviewer.md:30` |
| 159 | A note goes into the report or a follow-up bead and never starts another cycle | `skills/review-response/SKILL.md:12` | `test_notes_never_start_a_cycle` | kept: `skills/review-response/SKILL.md:12` |
| 160 | When undecided, apply critical findings and defer suggestions | `skills/review-response/SKILL.md:12` | none | kept: `skills/review-response/SKILL.md:12` |
| 161 | Without the ledger, answer each in the report: fixed, disputed, deferred, or a clarification | `skills/review-response/SKILL.md:12` | `test_review_commits_before_requesting` | kept: `skills/review-response/SKILL.md:12` |
| 162 | With the ledger, load findings with `status`; every finding gets a transaction with `--bead-id` and `--actor-id` | `skills/review-response/SKILL.md:14` | `test_review_response_and_reviewer_use_the_ledger_only_when_on` | kept: `skills/review-response/SKILL.md:14` |
| 163 | Fix: change the tree first, then `fix-finding`; only the reviewer makes it terminal | `skills/review-response/SKILL.md:15` | none | kept: `skills/review-response/SKILL.md:15` |
| 164 | Never mark a fix you then revert | `skills/review-response/SKILL.md:15` | none | kept: `skills/review-response/SKILL.md:15` |
| 165 | Dispute with `dispute-finding` | `skills/review-response/SKILL.md:16` | none | kept: `skills/review-response/SKILL.md:16` |
| 166 | Defer with `propose-deferral` and a follow-up bead | `skills/review-response/SKILL.md:17` | none | kept: `skills/review-response/SKILL.md:17` |
| 167 | A declined deferral: `withdraw-deferral`, then fix | `skills/review-response/SKILL.md:18` | none | kept: `skills/review-response/SKILL.md:18` |
| 168 | An IMPORTANT deferral needs `require-human-decision`, then `waive-finding` or `record-human-decision`; a declining decision leads to `fix-finding` directly | `skills/review-response/SKILL.md:18` | none | kept: `skills/review-response/SKILL.md:18` |
| 169 | Clarify with `provide-clarification` | `skills/review-response/SKILL.md:19` | none | kept: `skills/review-response/SKILL.md:19` |
| 170 | A fix outside the ledger scope: `change-scope --add-include`, no revert, no second `init` | `skills/review-response/SKILL.md:20` | none | kept: `skills/review-response/SKILL.md:20` |
| 171 | `change-scope` invalidates the approval, so a new round follows; prefer it over deferring when the fix belongs to the change | `skills/review-response/SKILL.md:20` | none | kept: `skills/review-response/SKILL.md:20` |
| 172 | Ask about all unclear items before implementing any | `skills/review-response/SKILL.md:23` | none | kept: `skills/review-response/SKILL.md:23` |
| 173 | Feedback from the user: implement once understood; ask when the scope is unclear | `skills/review-response/SKILL.md:24` | none | kept: `skills/review-response/SKILL.md:24` |
| 174 | External reviewer: check stack, existing behavior, reason for the design, platforms and versions, and context | `skills/review-response/SKILL.md:25` | none | kept: `skills/review-response/SKILL.md:25` |
| 175 | Say what you need when you cannot verify; discuss a conflict with the user's decisions with the user first | `skills/review-response/SKILL.md:25` | none | kept: `skills/review-response/SKILL.md:25` |
| 176 | For "implement this properly", grep for usage; propose removing unused code | `skills/review-response/SKILL.md:26` | none | kept: `skills/review-response/SKILL.md:26` |
| 177 | Order: clarify, blocking, simple, complex | `skills/review-response/SKILL.md:27` | none | kept: `skills/review-response/SKILL.md:27` |
| 178 | Test each fix and check for regressions | `skills/review-response/SKILL.md:27` | none | kept: `skills/review-response/SKILL.md:27` |
| 179 | Push back with reasoning, tests, or code; involve the user on architecture | `skills/review-response/SKILL.md:28` | none | kept: `skills/review-response/SKILL.md:28` |
| 180 | No performative agreement and no thanks | `skills/review-response/SKILL.md:31` | none | kept: `skills/review-response/SKILL.md:31` |
| 181 | State the fix and its location; admit a wrong pushback in one line | `skills/review-response/SKILL.md:31` | none | kept: `skills/review-response/SKILL.md:31` |
| 182 | A revision keeps the implementation route; a fallback has the same role at that model and effort or higher | `skills/review-response/SKILL.md:34` | `test_review_response_skill_routes_to_same_route`, `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review-response/SKILL.md:34` |
| 183 | Re-run the tests of the change and commit (`checkpoint` with the ledger), then request re-review | `skills/review-response/SKILL.md:35` | none | kept: `skills/review-response/SKILL.md:35` |
| 184 | The cycle ends when both lines say `approved`; with the ledger every finding is also terminal | `skills/review-response/SKILL.md:38` | none | kept: `skills/review-response/SKILL.md:38` |
| 185 | The bead does not close before that and before acceptance evidence is complete | `skills/review-response/SKILL.md:38` | `test_review_and_dispatch_skills_keep_their_rules` | kept: `skills/review-response/SKILL.md:38` |
| 186 | After `project.max_cycles` cycles, ask the user; the ledger refuses `start-review` until `record-human-decision` | `skills/review-response/SKILL.md:38` | none | kept: `skills/review-response/SKILL.md:38` |

## references/docs-style.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 187 | Truth: four rules | `references/docs-style.md:7-10` | `test_docs_writers_and_reviewer_load_docs_style` (heading) | kept: `references/docs-style.md:7` |
| 188 | Sentences and headings: four rules | `references/docs-style.md:14-17` | `test_docs_writers_and_reviewer_load_docs_style` (heading) | kept: `references/docs-style.md:14` |
| 189 | Banned constructions: ten patterns with their repair | `references/docs-style.md:21-32` | `test_docs_writers_and_reviewer_load_docs_style` (heading) | kept: `references/docs-style.md:23` |
| 190 | Runbooks: three rules | `references/docs-style.md:36-38` | `test_docs_writers_and_reviewer_load_docs_style` (heading) | kept: `references/docs-style.md:36` |
| 191 | Reviewing: check each claim against the code and cite `file:line` | `references/docs-style.md:42` | none | kept: `references/docs-style.md:42` |
| 192 | Five kinds of docs finding are `IMPORTANT` or higher | `references/docs-style.md:43` | none | decision: `agents/code-reviewer.md`, line 54 against line 65; now `references/docs-style.md:43` |
| 193 | A style rule is `MINOR`, unless it changes the meaning | `references/docs-style.md:44` | none | kept: `references/docs-style.md:44`; a rule that changes the meaning is graded in `references/docs-style.md:43` (decision: `agents/code-reviewer.md`, line 54 against line 65) |
| 194 | Do not flag quotes, code blocks, examples of a banned phrase, or a section a template requires | `references/docs-style.md:45` | none | kept: `references/docs-style.md:45` |

## references/shape-backend.md and references/shape-frontend.md

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 195 | Backend: apply on top of the `execute` or `quick` rules, when the change touches server, API, or data code | `references/shape-backend.md:3` | none | kept: `references/shape-backend.md:3` (the reader is the developer, who reads no stage skill) |
| 196 | Backend: seven rules | `references/shape-backend.md:5-11` | none | kept: `references/shape-backend.md:5` |
| 197 | Frontend: apply on top of the `execute` or `quick` rules, when the change touches UI code | `references/shape-frontend.md:3` | none | kept: `references/shape-frontend.md:3` (the reader is the developer, who reads no stage skill) |
| 198 | Frontend: seven rules | `references/shape-frontend.md:5-11` | none | kept: `references/shape-frontend.md:5` |

## workflows/run-tracks.js

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 199 | Self check only when every changed file is in the write boundary | `workflows/run-tracks.js:69` | `test_self_check_with_a_file_outside_the_plan_runs_the_reviewer` | kept: `workflows/run-tracks.js:69` |
| 200 | Do the self check of the `review` skill | `workflows/run-tracks.js:69` | none | decision: track 5, the prompt states the self check; now `workflows/run-tracks.js:69` |
| 201 | Run `gin reviewer record --mode self_check` and set `self_check` to `recorded` when it exits 0 | `workflows/run-tracks.js:69` | `test_self_checked_track_runs_no_reviewer` | kept: `workflows/run-tracks.js:69` |
| 202 | Otherwise record nothing and set `self_check` to `skipped` | `workflows/run-tracks.js:69` | `test_self_check_with_a_file_outside_the_plan_runs_the_reviewer` | kept: `workflows/run-tracks.js:69` |

## Rules the agents read in the stage briefs of execute and review

| # | Rule | Source | Guard | Result |
|---|---|---|---|---|
| 203 | Workspace: the shape is `workspace.current.shape` when a workspace is current, else `project.shape` | `templates/stage/execute.workspace.md:1` | none | kept: `agents/developer.md:17` |
| 204 | SDD: each scenario of the track's REQs needs a test | `templates/stage/review.sdd.md:1` | none | kept: `agents/code-reviewer.md:23` |
| 205 | The settings `project.run_at` and `project.review_ledger` come from the brief | `skills/review/SKILL.md:14` | none | kept: `agents/code-reviewer.md:17` |
