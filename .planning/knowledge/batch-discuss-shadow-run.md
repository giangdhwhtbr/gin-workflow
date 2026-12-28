# Shadow run of `/gin:batch-discuss` (part 1 measure)

**Context**
Track 6 of `gin-workflow-batch-discuss` (`gin-workflow-batch-discuss.6`), 2026-12-28. The branch `feat/batch-discuss` was installed with `./install.sh` (gin 3.6.2 with `gin batch`), and `/gin:batch-discuss` ran in an interactive Claude Code session on this repository's backlog. The user answered the question list and approved the specs; the agent ran the commands and recorded what it saw. The question list and the review table were shown in a claude-artifacts page that saved the user's choices, read back with `db_list` (see `gin-workflow-batch-discuss.10`).

Batch: `gin-workflow-ewxi`, `gin-workflow-98du`, `gin-workflow-schedule-pr`, `gin-workflow-schedule-runner`, `gin-workflow-dsu6`, `gin-workflow-team-onboarding`. The suggestion listed only the first; the user chose to run all six (US-1 below).

Drafting ran through the `batch-draft` workflow: 12 agents (6 drafters, 6 checkers), 0 errors, 686,405 subagent tokens, 229 tool calls, 960 s. All six epics came back `drafted`; `close` reported no `failed` and no `too_large`.

## `gin batch report --json`

```json
{
  "epics": {
    "gin-workflow-98du": {"spec": {"evidence": 3, "assumed": 4, "asked": 4, "citations_rejected": 1, "corrected": 0, "answers_changed": 0, "runs": 1}},
    "gin-workflow-ewxi": {"spec": {"evidence": 4, "assumed": 2, "asked": 7, "citations_rejected": 2, "corrected": 0, "answers_changed": 0, "runs": 1}},
    "gin-workflow-schedule-pr": {"spec": {"evidence": 3, "assumed": 5, "asked": 5, "citations_rejected": 0, "corrected": 0, "answers_changed": 0, "runs": 1}},
    "gin-workflow-schedule-runner": {"spec": {"evidence": 4, "assumed": 8, "asked": 4, "citations_rejected": 0, "corrected": 0, "answers_changed": 0, "runs": 1}},
    "gin-workflow-dsu6": {"spec": {"evidence": 4, "assumed": 4, "asked": 4, "citations_rejected": 0, "corrected": 0, "answers_changed": 0, "runs": 1}},
    "gin-workflow-team-onboarding": {"spec": {"evidence": 4, "assumed": 4, "asked": 5, "citations_rejected": 2, "corrected": 0, "answers_changed": 0, "runs": 1}}
  },
  "stages": {"spec": {"evidence": 22, "assumed": 27, "asked": 29, "citations_rejected": 5, "corrected": 0, "answers_changed": 0, "runs": 6}},
  "total": {"evidence": 22, "assumed": 27, "asked": 29, "citations_rejected": 5, "corrected": 0, "answers_changed": 0, "runs": 6}
}
```

(Reformatted to one line per epic; the values are as printed.)

## The roadmap measure, per epic

| Epic | evidence | assumed | asked | citations_rejected | corrected | answers_changed |
|---|---|---|---|---|---|---|
| `gin-workflow-ewxi` | 4 | 2 | 7 | 2 | 0 | 0 |
| `gin-workflow-98du` | 3 | 4 | 4 | 1 | 0 | 0 |
| `gin-workflow-schedule-pr` | 3 | 5 | 5 | 0 | 0 | 0 |
| `gin-workflow-schedule-runner` | 4 | 8 | 4 | 0 | 0 | 0 |
| `gin-workflow-dsu6` | 4 | 4 | 4 | 0 | 0 | 0 |
| `gin-workflow-team-onboarding` | 4 | 4 | 5 | 2 | 0 | 0 |
| Total | 22 | 27 | 29 | 5 | 0 | 0 |

A question whose citation the checker rejected counts in both `evidence` and `asked` (`batch_cli.py:467`). The user answered 29 questions for 6 specs, 1 of them explicitly; 28 took the recommended option.

## Checks

### US-1: suggestion, worktrees, held line

- Suggestion order and dependency filter: **failed**, `gin-workflow-of82`. `gin batch prepare --stage spec --suggest --json` printed one suggestion of the six open epics without a spec:
  ```
  {"stage": "spec", "suggestions": [{"epic": "gin-workflow-ewxi", "title": "Skill and gin issue command to report a gin defect or gap as a checked GitHub issue", "step": "no_spec", "group": "other"}]}
  ```
  The other five had `requirement_confirmed=unmet`, `has no dependencies` (`bd dep list`), and 0 children; they carry no `roadmap`, `kind:` or `workflow:` label, so `schedule._is_container` (`schedule.py:127`) treats them as containers and `batch.suggest` drops them. This follows the spec's rule ("not a container as `gin schedule` defines it", spec line 93), which hides most epics of a real backlog. With one suggestion the order was not observable, and no epic had a blocker, so the dependency filter was not exercised. `prepare` with explicit ids accepted all six.
- Specs that pass lint in `.planning/worktrees/<epic>` on `feat/<topic>`: **passed**. `git worktree list` showed each epic's worktree on its own branch (for example `.planning/worktrees/gin-workflow-98du  [feat/ship-several-finished-workflows-with]`), each with one `docs(spec)` commit, and `gin specs lint --spec <spec>` printed `ok` in all six.
- A second `prepare` during the run prints the held line: **passed**. `gin batch prepare --stage spec gin-workflow-ewxi ... --json` while the first run was drafting returned `"skipped": [{"epic": "gin-workflow-ewxi", "reason": "held by another run", "next": "gin batch close --abandon gin-workflow-ewxi if that run stopped"}]`.

### US-2: one reply answers the list

- **Passed.** One submission answered the 29 questions. 28 were left out and took their first option, written as `[gin answer] spec-<n>: <option>` (28 `gin task comment` calls, all exit 0). The one explicit entry, on `gin-workflow-98du-1`, was a question back ("could it affect to the gin:ship skill?"); it was answered from the spec in the chat and the user then chose option a. Such text must not be written as an answer (noted on `gin-workflow-batch-discuss.10`).
- The first option of `gin-workflow-ewxi-1` contained `|`, and `close` split it into five options in the `[gin question]` comment, so a left-out answer would have taken a truncated text: `gin-workflow-m7p9`. The answer was written with the full option text; `[gin answer]` parsing does not split on `|` (`batch.py:24`).

### US-3: gate state and approval

- Before the reply, from the main checkout, `gin state --workflow-id <epic> --format json` gave `requirement_confirmed: unmet` for all six. **Passed.**
- The user's review was `ok all` (six `ok` verdicts). For each epic, from its worktree, `gin record requirement-confirmed --evidence <spec> --actor giangdhwhtbr --workflow-id <epic> --repository <worktree>` printed `requirement-confirmed recorded for <epic>`, and `gin points <epic> <n> --stage discuss` printed `points of <epic> set to <n>` (8, 5, 13, 13, 21, 8). Afterwards `gin state` from the main checkout gave `requirement_confirmed: satisfied` for all six, and `--suggest` returned `"suggestions": []`. **Passed.**
- `ok all except <epic>` and "a correction shows a new draft on the next run": **not exercised**. The user approved every spec and sent no correction, so no epic stayed unconfirmed and no redraft ran. Not a failure; the next batch with a correction covers it.

### US-6: measurement

- **Passed.** Each drafted epic got one `[gin batch] spec: evidence=<n> assumed=<n> asked=<n> citations_rejected=<n>` comment from `close`, and the report sums them: evidence 3+4+3+4+4+4 = 22, assumed 27, asked 29, citations_rejected 5. No `review:` comment was written, because there was no correction and no changed answer (skill step 6).

## Other findings

- `prepare` returns `results_file` `.agent-workflow/runtime/batch/spec.results.json`, but nothing creates the directory; writing the summary failed and `gin batch close --results` exited 2 (`cannot read ... No such file or directory`) until the directory was made: `gin-workflow-lvpx`.
- `gin batch report --json` with no ids did not finish within 300 s: it reads the comments of all 1089 beads, 10 per `bd show` call, to find the ones with `[gin batch]` (`batch_cli.py:603`). It finished in the background with the output above: `gin-workflow-h2uv`.
- The prepare JSON for six epics was 48 KB, and step 3 asks the model to pass it unchanged as the Workflow `args`. The run embedded it in a copy of `batch-draft.js` by script instead: `gin-workflow-dnvj`.
- The harness flagged two drafter results as instruction-shaped (`bypass-permissions`, `settings-json`); both were spec text about `claude --permission-mode` and `.claude/settings.json`, not instructions.
- The drafts write the recommended option of each `asked` question into the spec before the user answers. An answer that differs from it reaches the review table with a spec that still holds the recommendation; the skill does not say to redraft first (here every answer was the recommendation, so the approved specs match their answers).
- A question list of 29 and six specs of 135 to 223 lines are too long for the chat; the user asked for both in a page, for the same in batch-plan, and for an English/Vietnamese switch: `gin-workflow-batch-discuss.10`, a scope change recorded in the epic notes.

**Consequences**
- Part 2 starts from this record: the human gate of Track 6 is met.
- The questions the user still answers: 29 asked for 6 epics (4.8 per epic), 27 assumed, 22 answered from the code or tracker; the checker rejected 5 of 22 citations (23%). Every answer took the drafter's recommendation; the only explicit entry was a clarifying question.
- Fix `gin-workflow-of82` before relying on `--suggest`; until then pass epic ids.

**References**
- Spec `.planning/specs/2026-12-27-batch-discuss-design.md`, plan `.planning/plans/2026-12-27-batch-discuss.md` (Track 6)
- Code: `plugins/gin-workflow/src/scripts/workflow_core/batch.py`, `batch_cli.py`, `schedule.py:127`; skill `plugins/gin-workflow/src/skills/batch-discuss/SKILL.md`; workflow `batch-draft.js`
- Beads: `gin-workflow-of82`, `gin-workflow-m7p9`, `gin-workflow-lvpx`, `gin-workflow-h2uv`, `gin-workflow-dnvj`, `gin-workflow-batch-discuss.10`; drafted specs on `feat/skill-and-gin-issue-command`, `feat/ship-several-finished-workflows-with`, `feat/scheduled-work-through-pull-request`, `feat/scheduled-runs-without-an-open`, `feat/specs-delivery-build-for-customers`, `feat/team-onboarding-in-one-command`

**Scope**
`/gin:batch-discuss` outside team mode, spec stage, on Claude Code with the `Workflow` tool; one run of six epics.
