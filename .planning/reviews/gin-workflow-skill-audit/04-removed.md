# Removed: qa-agent and parallel-agents

Each rule of the two removed files, with the file that already holds it.

## qa-agent

| Rule | Held by |
| --- | --- |
| Verify work against the bead, plan track, and acceptance criteria | `agents/code-reviewer.md`, `skills/execute/SKILL.md` |
| Turn criteria into a checklist; report pass, fail, or not verified | `agents/code-reviewer.md` |
| Run focused tests, linters, and builds with fresh output | `skills/execute/SKILL.md` (verification), `docs/concepts/lifecycle.md` |
| Regression checks around the changed area | `agents/code-reviewer.md` |
| Report defects with steps, expected, actual, and evidence | `agents/code-reviewer.md` |
| Separate verified failures from risks and gaps | `agents/code-reviewer.md` |
| Do not fix out-of-scope defects; record them | `agents/code-reviewer.md`, `skills/execute/SKILL.md` |
| Handoff format (Scope, Acceptance criteria, Verification run, Issues, Risks, Remediation boundary) | none |

## parallel-agents

| Rule | Held by |
| --- | --- |
| One agent per independent domain, concurrent | `skills/execute/workflow.md` and `workflows/run-tracks.js` (tracks run in one workflow) |
| Use only for different root causes, independent, no shared state | `skills/execute/workflow.md` (ready tracks only) |
| Do not run in parallel: related failures, exploratory debugging, whole-system work, agents editing the same files | none; moved to `skills/execute/workflow.md` |
| Production-impacting parallel work needs approval | `references/stage-contract.md` (Approvals) |
| Group by what is affected; confirm dependency-ready with `gin task ready --exclude-label prep` | `skills/execute/workflow.md`, `skills/progress/SKILL.md` |
| Brief with goal, dependencies, file scope, validation, pointers, return; no transcript or secrets | none (the plan track carries these fields) |
| Own worktree and one bead claim per agent | `skills/worktrees/SKILL.md`, `skills/execute/SKILL.md` |
| Integrate: record outcome, check out-of-scope edits, run the full suite | `skills/execute/workflow.md` (`gin execute close`) |
