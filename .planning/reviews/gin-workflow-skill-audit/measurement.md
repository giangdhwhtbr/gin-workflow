# Skill audit measurement

## Method

Before is commit `59427977`. After is measured by Track 12 at the last commit of Track 11. `776de0f7` is the plan commit after Track 10; the totals are the same at both commits.

1. `git archive 59427977 plugins/<name>/src` for the three plugins `gin-workflow`, `gin-qa`, `gin-ba`, extracted into a scratch folder.
2. Each `src` copied to `<scratch>/skills/gin`, `<scratch>/skills/gin-qa`, and `<scratch>/skills/gin-ba`.
3. `CLAUDE_CONFIG_DIR=<scratch> claude plugin details <plugin>` for `gin`, `gin-qa`, `gin-ba`.

This measures a commit without touching the installed plugins. Its always-on figures are lower than those in the spec (1,151, 273, 103 tokens here, against 1,610, 391, 159 from the installed copy), so Before and After both use it.

Card size: `gin prime --workflow-id gin-workflow-skill-audit` run from the source at that commit, in this repository. The card depends on the workflow state at the time of the run (here: stage execute, track work in progress).

Budget lines: `python3 -m workflow_core.budget --report` run from that source.

## Summary

| Measure | Before | After |
|---|---|---|
| `gin` always-on tokens | 1,151 | 1,113 |
| `gin` sum of on-invoke tokens (rounded figures) | 34,640 | 31,930 |
| `gin-qa` always-on tokens | 273 | 273 |
| `gin-qa` sum of on-invoke tokens (rounded figures) | 7,510 | 6,380 |
| `gin-ba` always-on tokens | 103 | 103 |
| `gin-ba` sum of on-invoke tokens (rounded figures) | 2,160 | 1,400 |
| `gin prime` card characters | 9,177 | 5,345 |
| budget `discuss` characters | 7,671 | 7,548 |
| budget `plan` characters | 7,927 | 7,909 |
| budget `orchestrate` characters | 1,438 | 1,420 |
| budget `execute` characters | 7,094 | 6,698 |
| budget `ship` characters | 4,121 | 4,116 |
| budget `review` characters | 7,431 | 3,801 |
| budget `workflow` characters | 1,645 | 1,642 |
| budget `progress` characters | 2,775 | 2,764 |
| budget `quick` characters | 2,219 | 2,217 |
| budget `gin` characters | 4,090 | 4,088 |
| budget `descriptions` characters | 4,148 | 4,023 |

Totals: always-on 1,527 tokens before (1,151 + 273 + 103), 1,489 after (1,113 + 273 + 103). Sum of the on-invoke figures 44,310 before, 39,710 after. Card 9,177 characters before, 5,345 after (the baseline card was printed again from `59427977` and gave 9,177). The sums include the agents of each plugin, as the baseline did. The Before and After `review` budget lines differ most because the reviewer rules moved into `agents/code-reviewer.md`, which the budget does not count.

## Characters per file

| File | Before | After |
|---|---|---|
| `gin-workflow/skills/allocate/SKILL.md` | 3,769 | 3,702 |
| `gin-workflow/skills/allocate/references/prep-catalog.md` | 1,717 | 1,629 |
| `gin-workflow/skills/beads-migration/SKILL.md` | 3,105 | 3,096 |
| `gin-workflow/skills/debugging/SKILL.md` | 3,099 | 2,969 |
| `gin-workflow/skills/discuss/SKILL.md` | 6,047 | 5,964 |
| `gin-workflow/skills/execute/SKILL.md` | 4,876 | 4,834 |
| `gin-workflow/skills/execute/references/delegation-policy.md` | 751 | 434 |
| `gin-workflow/skills/execute/references/result-contract.md` | 1,467 | 1,430 |
| `gin-workflow/skills/execute/scheduled.md` | 2,917 | 2,855 |
| `gin-workflow/skills/execute/workflow.md` | 1,796 | 2,032 |
| `gin-workflow/skills/explain/SKILL.md` | 2,854 | 2,837 |
| `gin-workflow/skills/gin/SKILL.md` | 4,090 | 4,088 |
| `gin-workflow/skills/gin/plan-handover.md` | 1,664 | 1,639 |
| `gin-workflow/skills/learn/SKILL.md` | 2,846 | 2,963 |
| `gin-workflow/skills/migrate-specs/SKILL.md` | 1,494 | 1,485 |
| `gin-workflow/skills/milestone-close/SKILL.md` | 9,152 | 8,638 |
| `gin-workflow/skills/orchestrate/SKILL.md` | 1,438 | 1,420 |
| `gin-workflow/skills/parallel-agents/SKILL.md` | 2,484 | removed |
| `gin-workflow/skills/plan/SKILL.md` | 4,375 | 4,374 |
| `gin-workflow/skills/plan/plan-schema.md` | 3,552 | 3,535 |
| `gin-workflow/skills/progress/SKILL.md` | 2,775 | 2,764 |
| `gin-workflow/skills/qa-track/SKILL.md` | 3,393 | 1,491 |
| `gin-workflow/skills/quick/SKILL.md` | 2,219 | 2,217 |
| `gin-workflow/skills/retro/SKILL.md` | 3,166 | 2,970 |
| `gin-workflow/skills/review/SKILL.md` | 4,796 | 3,801 |
| `gin-workflow/skills/review/ledger.md` | 2,745 | 3,000 |
| `gin-workflow/skills/review-response/SKILL.md` | 4,631 | 4,646 |
| `gin-workflow/skills/roadmap/SKILL.md` | 11,819 | 10,917 |
| `gin-workflow/skills/roadmap/references/capability-epics.md` | 1,746 | 1,604 |
| `gin-workflow/skills/roadmap/references/manager-view.md` | 3,136 | 2,644 |
| `gin-workflow/skills/roadmap/references/milestone-plan.md` | 3,530 | 3,462 |
| `gin-workflow/skills/roadmap/references/story-points.md` | 3,370 | 3,312 |
| `gin-workflow/skills/roadmap/references/way-of-working.md` | 4,077 | 3,691 |
| `gin-workflow/skills/schedule/SKILL.md` | 1,955 | 1,854 |
| `gin-workflow/skills/sdd/SKILL.md` | 5,774 | 5,763 |
| `gin-workflow/skills/setup/SKILL.md` | 4,765 | 4,705 |
| `gin-workflow/skills/ship/SKILL.md` | 4,121 | 4,116 |
| `gin-workflow/skills/team/SKILL.md` | 5,877 | 5,754 |
| `gin-workflow/skills/team/references/hosts.md` | 1,180 | 1,117 |
| `gin-workflow/skills/team/references/lanes.md` | 8,308 | 7,600 |
| `gin-workflow/skills/team/references/workspace.md` | 2,120 | 2,032 |
| `gin-workflow/skills/team-setup/SKILL.md` | 3,148 | 3,138 |
| `gin-workflow/skills/tech-doc/SKILL.md` | 13,130 | 12,547 |
| `gin-workflow/skills/tech-doc/references/jvm-data.md` | 3,065 | 2,522 |
| `gin-workflow/skills/tech-doc/references/jvm-routes.md` | 4,742 | 4,574 |
| `gin-workflow/skills/tech-doc/references/webview-shells.md` | 2,074 | 2,017 |
| `gin-workflow/skills/workflow/SKILL.md` | 1,645 | 1,642 |
| `gin-workflow/skills/worktrees/SKILL.md` | 4,226 | 4,351 |
| `gin-workflow/skills/write-doc/SKILL.md` | 2,605 | 2,497 |
| `gin-workflow/agents/agent-researcher.md` | 2,748 | 2,560 |
| `gin-workflow/agents/code-reviewer.md` | 3,916 | 3,775 |
| `gin-workflow/agents/developer.md` | 3,940 | 3,996 |
| `gin-workflow/agents/docs-writer.md` | 2,170 | 1,815 |
| `gin-workflow/agents/qa-agent.md` | 2,296 | removed |
| `gin-workflow/references/docs-style.md` | 2,635 | 2,731 |
| `gin-workflow/references/epic-kinds.md` | 1,624 | 1,584 |
| `gin-workflow/references/shape-backend.md` | 854 | 851 |
| `gin-workflow/references/shape-frontend.md` | 972 | 969 |
| `gin-workflow/references/stage-contract.md` | 3,358 | 3,358 |
| `gin-qa/skills/cases/SKILL.md` | 5,135 | 4,364 |
| `gin-qa/skills/e2e/SKILL.md` | 5,436 | 4,382 |
| `gin-qa/skills/e2e/references/explore-case.md` | 3,771 | 3,644 |
| `gin-qa/skills/parity/SKILL.md` | 4,111 | 4,101 |
| `gin-qa/skills/report/SKILL.md` | 1,380 | 1,254 |
| `gin-qa/skills/run/SKILL.md` | 3,146 | 3,005 |
| `gin-qa/skills/setup/SKILL.md` | 4,991 | 4,258 |
| `gin-qa/skills/tests/SKILL.md` | 4,785 | 4,205 |
| `gin-qa/agents/e2e-tester.md` | 2,157 | 1,080 |
| `gin-ba/skills/capture/SKILL.md` | 4,051 | 2,752 |
| `gin-ba/skills/capture/references/legacy-description.md` | 2,436 | 2,712 |
| `gin-ba/skills/mockup/SKILL.md` | 4,891 | 3,330 |
| `gin-ba/skills/mockup/references/mockup-html.md` | 4,456 | 4,334 |
| `gin-workflow/skills/debugging/find-polluter.sh` | 1983 | 1983 |

`gin-workflow/skills/qa-track/session.md` is new (1,999 characters): the four session sections moved there from `qa-track/SKILL.md`. `gin-workflow/skills/parallel-agents/SKILL.md` and `gin-workflow/agents/qa-agent.md` are removed.

## Files that grew or stayed the same

| File | Before | After | Reason |
|---|---|---|---|
| `gin-workflow/skills/execute/workflow.md` | 1,796 | 2,032 | The list of cases that must not run in parallel moved in from the removed `parallel-agents` skill (decision of Track 4), and the file now ends every track "closed or with its next command". |
| `gin-workflow/skills/learn/SKILL.md` | 2,846 | 2,963 | It opens with its outcome, and step 6 names who posts the `[gin learn]` comments: `gin execute close` for an unattended run, the session otherwise (decision table, `learn` line 16). |
| `gin-workflow/skills/review/ledger.md` | 2,745 | 3,000 | The reviewer reads it by path, so it now opens with its outcome and names the flags (`--review-ref`, `--actor-id`, `--finding-id`, `--lease-id`) that the ledger refuses to run without (criterion 6). The rules of the `review` skill and the agent moved here only when they apply with the ledger. |
| `gin-workflow/skills/review-response/SKILL.md` | 4,631 | 4,646 | It opens with its outcome and its description names the stages that use it. The definition of a blocking finding left it for `code-reviewer.md`. |
| `gin-workflow/skills/worktrees/SKILL.md` | 4,226 | 4,351 | Three pointers to the stage contract became the rule itself (decision table: skipping a worktree needs the user's approval, recorded in the bead notes; push only in team mode), and the baseline step names `verify.checks.test`. |
| `gin-workflow/agents/developer.md` | 3,940 | 3,996 | The worker rules that left `execute` section 2 are stated here, so the developer reads no stage skill (Track 5). It stays within the 4,000 character cap. |
| `gin-workflow/references/docs-style.md` | 2,635 | 2,731 | The grading lines name the four blocking cases of `code-reviewer.md`, the one home of the severity rule. |
| `gin-ba/skills/capture/references/legacy-description.md` | 2,436 | 2,712 | The section contents of step 4 of `capture` moved in; the two files together shrank (4,051 + 2,436 to 2,752 + 2,712). |
| `gin-workflow/references/stage-contract.md` | 3,358 | 3,358 | No track changed it. |
| `gin-workflow/skills/debugging/find-polluter.sh` | 1983 | 1983 | A script, outside the text audit. |

## The `discuss` references

Step 1 of `discuss` names `plan-schema.md` for the researcher routes. That file is about 3,500 characters (3,552 before, see its row above) and the budget report does not count it, so the `discuss` line above is lower than what a `discuss` run reads.

## Rules that two files still state

Found by Track 12 with a sentence-level scan of the skills, agents, and references of the three plugins (sentences of 45 characters or more, compared after lowercasing and stripping punctuation). A near-paraphrase that differs in wording is not found by this scan.

Kept by the plan:

| Rule | Files | Reason |
|---|---|---|
| `gin rules --files` | `execute`, `agents/developer.md` and others | Each reader acts on it; `test_token_budget.py` pins it. |
| The greenfield line | `execute`, `agents/developer.md` | Same. |
| `plan-handover.md` | `gin`, `plan` | The plan decision names the file as the shared home. It also repeats step 10 of `plan`, because the session that approves the plan has not loaded the `plan` skill. |
| "When it says `gin setup` is required, tell the user to run `/gin:setup` once and stop", with "It is outside the lifecycle and records no gate" | `allocate`, `milestone-close`, `retro`, `roadmap` | The setup sentence of the four milestone skills (Track 9): each skill can be typed without the others loaded. |
| "When `gin-qa` is not on PATH, stop and name `install.sh --plugin gin-qa`", and "when a command says `gin setup` is required..." | `cases`, `e2e`, `parity`, `report`, `run`, `tests` (and `setup` for the second) | The precondition sentence of the five gin-qa skills (Track 11). |

Accepted by a track review:

| Rule | Files | Reason |
|---|---|---|
| The save question with `gin commit` | the gin-qa skills | Each skill has its own paths to commit. |
| The choice of the active milestone: "with none or several, list the open milestones and ask which one"; "milestones need Beads"; "on a non-zero exit, report its message and stop" | `retro`, `milestone-close` | Each is typed alone and runs before the other is loaded. |
| The estimate of files and modules | `gin`, `quick` | Two entry points; each runs before the other is loaded. |
| `gin specs assets confirm` | `capture`, `mockup` | Each skill ends on it, and the BA may run only one of them. |
| "Add `--workflow-id <id>` if the user named a workflow the brief does not show" | the ten stage skills: `discuss`, `execute`, `gin`, `orchestrate`, `plan`, `progress`, `quick`, `review`, `ship`, `workflow` | The plan keeps the first lines of a stage skill, and `test_stage_skills_inline_the_brief_and_the_fallback` pins them. |
| The frozen workspace entries (`gin workspace clone <path>`; unknown state on failure) | `capture` (gin-ba), `explain`, `tech-doc` | Each is typed alone, in two plugins. |
| "On exit 2, stop and report any commit already made" | `e2e` (gin-qa), `qa-track` | `e2e` is typed alone and asks the user before a commit; the worker of a QA track commits itself. |
| "The host's branch protection enforces approvals" | `team`, `team-setup` | One records gates, the other proposes the policy once. |
| "This question does not count against `project.max_questions`" | `discuss`, `roadmap/references/manager-view.md` | Two different questions that do not count. |
| "After `project.max_cycles` cycles without approval, ask the user instead of retrying" | `review`, `review-response` | The owner of a lane answers a pull request review with `review-response` alone. |
| "With `push` or `host`, run the tests of the changed code only" | `agents/code-reviewer.md`, `review` | The `run_at` decisions table keeps both rules. |
| "Do not run mutating commands, scripts, builds, or tests" | `agents/agent-researcher.md`, `agents/docs-writer.md` | Two workers; each loads only its own file. |
| "Read the guidelines file (`plan --format json` names it under `guidelines`)" | `parity`, `tests` | Each skill is typed alone. |
| "Exit 1 means findings to fix; exit 2 wrong usage or a missing tool" | `cases`, `e2e` | Each skill is typed alone. |
