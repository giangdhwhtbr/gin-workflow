# Skill audit measurement

## Method

Before is commit `59427977`. After is filled by Track 12.

1. `git archive 59427977 plugins/<name>/src` for the three plugins `gin-workflow`, `gin-qa`, `gin-ba`, extracted into a scratch folder.
2. Each `src` copied to `<scratch>/skills/gin`, `<scratch>/skills/gin-qa`, and `<scratch>/skills/gin-ba`.
3. `CLAUDE_CONFIG_DIR=<scratch> claude plugin details <plugin>` for `gin`, `gin-qa`, `gin-ba`.

This measures a commit without touching the installed plugins. Its always-on figures are lower than those in the spec (1,151, 273, 103 tokens here, against 1,610, 391, 159 from the installed copy), so Before and After both use it.

Card size: `gin prime --workflow-id gin-workflow-skill-audit` run from the source at that commit, in this repository. The card depends on the workflow state at the time of the run (here: stage execute, track work in progress).

Budget lines: `python3 -m workflow_core.budget --report` run from that source.

## Summary

| Measure | Before | After |
|---|---|---|
| `gin` always-on tokens | 1,151 | |
| `gin` sum of on-invoke tokens (rounded figures) | 34,640 | |
| `gin-qa` always-on tokens | 273 | |
| `gin-qa` sum of on-invoke tokens (rounded figures) | 7,510 | |
| `gin-ba` always-on tokens | 103 | |
| `gin-ba` sum of on-invoke tokens (rounded figures) | 2,160 | |
| `gin prime` card characters | 9,177 | |
| budget `discuss` characters | 7,671 | |
| budget `plan` characters | 7,927 | |
| budget `orchestrate` characters | 1,438 | |
| budget `execute` characters | 7,094 | |
| budget `ship` characters | 4,121 | |
| budget `review` characters | 7,431 | |
| budget `workflow` characters | 1,645 | |
| budget `progress` characters | 2,775 | |
| budget `quick` characters | 2,219 | |
| budget `gin` characters | 4,090 | |
| budget `descriptions` characters | 4,148 | |

## Characters per file

| File | Before | After |
|---|---|---|
| `gin-workflow/skills/allocate/SKILL.md` | 3,769 | |
| `gin-workflow/skills/allocate/references/prep-catalog.md` | 1,717 | |
| `gin-workflow/skills/beads-migration/SKILL.md` | 3,105 | |
| `gin-workflow/skills/debugging/SKILL.md` | 3,099 | |
| `gin-workflow/skills/discuss/SKILL.md` | 6,047 | |
| `gin-workflow/skills/execute/SKILL.md` | 4,876 | |
| `gin-workflow/skills/execute/references/delegation-policy.md` | 751 | |
| `gin-workflow/skills/execute/references/result-contract.md` | 1,467 | |
| `gin-workflow/skills/execute/scheduled.md` | 2,917 | |
| `gin-workflow/skills/execute/workflow.md` | 1,796 | |
| `gin-workflow/skills/explain/SKILL.md` | 2,854 | |
| `gin-workflow/skills/gin/SKILL.md` | 4,090 | |
| `gin-workflow/skills/gin/plan-handover.md` | 1,664 | |
| `gin-workflow/skills/learn/SKILL.md` | 2,846 | |
| `gin-workflow/skills/migrate-specs/SKILL.md` | 1,494 | |
| `gin-workflow/skills/milestone-close/SKILL.md` | 9,152 | |
| `gin-workflow/skills/orchestrate/SKILL.md` | 1,438 | |
| `gin-workflow/skills/parallel-agents/SKILL.md` | 2,484 | |
| `gin-workflow/skills/plan/SKILL.md` | 4,375 | |
| `gin-workflow/skills/plan/plan-schema.md` | 3,552 | |
| `gin-workflow/skills/progress/SKILL.md` | 2,775 | |
| `gin-workflow/skills/qa-track/SKILL.md` | 3,393 | |
| `gin-workflow/skills/quick/SKILL.md` | 2,219 | |
| `gin-workflow/skills/retro/SKILL.md` | 3,166 | |
| `gin-workflow/skills/review/SKILL.md` | 4,796 | |
| `gin-workflow/skills/review/ledger.md` | 2,745 | |
| `gin-workflow/skills/review-response/SKILL.md` | 4,631 | |
| `gin-workflow/skills/roadmap/SKILL.md` | 11,819 | |
| `gin-workflow/skills/roadmap/references/capability-epics.md` | 1,746 | |
| `gin-workflow/skills/roadmap/references/manager-view.md` | 3,136 | |
| `gin-workflow/skills/roadmap/references/milestone-plan.md` | 3,530 | |
| `gin-workflow/skills/roadmap/references/story-points.md` | 3,370 | |
| `gin-workflow/skills/roadmap/references/way-of-working.md` | 4,077 | |
| `gin-workflow/skills/schedule/SKILL.md` | 1,955 | |
| `gin-workflow/skills/sdd/SKILL.md` | 5,774 | |
| `gin-workflow/skills/setup/SKILL.md` | 4,765 | |
| `gin-workflow/skills/ship/SKILL.md` | 4,121 | |
| `gin-workflow/skills/team/SKILL.md` | 5,877 | |
| `gin-workflow/skills/team/references/hosts.md` | 1,180 | |
| `gin-workflow/skills/team/references/lanes.md` | 8,308 | |
| `gin-workflow/skills/team/references/workspace.md` | 2,120 | |
| `gin-workflow/skills/team-setup/SKILL.md` | 3,148 | |
| `gin-workflow/skills/tech-doc/SKILL.md` | 13,130 | |
| `gin-workflow/skills/tech-doc/references/jvm-data.md` | 3,065 | |
| `gin-workflow/skills/tech-doc/references/jvm-routes.md` | 4,742 | |
| `gin-workflow/skills/tech-doc/references/webview-shells.md` | 2,074 | |
| `gin-workflow/skills/workflow/SKILL.md` | 1,645 | |
| `gin-workflow/skills/worktrees/SKILL.md` | 4,226 | |
| `gin-workflow/skills/write-doc/SKILL.md` | 2,605 | |
| `gin-workflow/agents/agent-researcher.md` | 2,748 | |
| `gin-workflow/agents/code-reviewer.md` | 3,916 | |
| `gin-workflow/agents/developer.md` | 3,940 | |
| `gin-workflow/agents/docs-writer.md` | 2,170 | |
| `gin-workflow/agents/qa-agent.md` | 2,296 | |
| `gin-workflow/references/docs-style.md` | 2,635 | |
| `gin-workflow/references/epic-kinds.md` | 1,624 | |
| `gin-workflow/references/shape-backend.md` | 854 | |
| `gin-workflow/references/shape-frontend.md` | 972 | |
| `gin-workflow/references/stage-contract.md` | 3,358 | |
| `gin-qa/skills/cases/SKILL.md` | 5,135 | |
| `gin-qa/skills/e2e/SKILL.md` | 5,436 | |
| `gin-qa/skills/e2e/references/explore-case.md` | 3,771 | |
| `gin-qa/skills/parity/SKILL.md` | 4,111 | |
| `gin-qa/skills/report/SKILL.md` | 1,380 | |
| `gin-qa/skills/run/SKILL.md` | 3,146 | |
| `gin-qa/skills/setup/SKILL.md` | 4,991 | |
| `gin-qa/skills/tests/SKILL.md` | 4,785 | |
| `gin-qa/agents/e2e-tester.md` | 2,157 | |
| `gin-ba/skills/capture/SKILL.md` | 4,051 | |
| `gin-ba/skills/capture/references/legacy-description.md` | 2,436 | |
| `gin-ba/skills/mockup/SKILL.md` | 4,891 | |
| `gin-ba/skills/mockup/references/mockup-html.md` | 4,456 | |
| `gin-workflow/skills/debugging/find-polluter.sh` | 1983 | |
