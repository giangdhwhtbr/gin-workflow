# Native plan mode and Code Mode in gin stages: spike results

**Context**
Spike `gin-workflow-2ch9`, measured on 2026-12-31 with Claude Code 2.1.358. It asked where gin should use Claude Code's plan mode, its clear-context option, or its experimental Code Mode instead of its own skill text. The maintainer raised it while planning `gin-workflow-one-entry`.

**Decision/Solution**
gin adopts none of the three now: two are dropped and Code Mode waits.
- Discuss steps 1 to 4 in plan mode: drop. It used more tokens, wrote the design under a name discuss does not use, and in one of two runs still needed a second confirmation. The normal path wrote nothing before the design was confirmed in either run, so plan mode's write block added no protection here.
- Clear context on plan accept: drop. It works, but the main sessions used about twice the new input tokens of the plan hand-over. The bar was fewer. Stopping before implementation also depends on a sentence the model writes into the plan, against a prompt that says "Implement the following plan:".
- Code Mode on the execute loop and the ship check: wait. gin works in it unchanged, but no token or request count reached the bar of half the baseline; the closest was ship's cache read, at about 65 percent. Measure again when Code Mode leaves experimental status, or when a workflow with many tracks makes the main session's loop much longer.

## Limits of the evidence

The results show direction, not precise sizes.
- Each side of a comparison has two runs. One more clear-context run (`pn1`) started from a project without routing roles, so its tokens are left out. Earlier trial runs of discuss and plan were discarded.
- The project was a 34-line Python notes command with the markdown task backend, the legacy layout, and a one-track plan.
- An agent drove real interactive `claude` sessions through tmux and answered the dialogs. No person judged how the approvals feel to use.
- Question dialogs always got the recommended first option. Plans in the discuss runs were accepted with "Yes, and use auto mode", so both sides ran in auto mode.
- Each gin skill's `effort` frontmatter replaced the `--effort high` flag while it ran. Discuss, plan, and the cleared sessions ran at high, the first four requests of the hand-over and of execute at medium, and ship at low. Only the clear-context comparison therefore had unequal effort between its sides. The cleared session alone already used more new input tokens than the hand-over's whole main session.
- The auto mode classifier gave no verdict on one shell command in `pn-q1`, in plan mode, because a hook on this host had rewritten it. It did the same once in `pn1`, in the cleared session, because another call in that response had changed. `pn-q1` then read the files one by one; `pn-q2` had no such refusal and missed the bar too.

## Discuss in plan mode

Plan mode cost about a quarter more new input tokens up to the recorded gate. "New input" is input plus cache creation tokens, here and below; each cell shows run 1, run 2.

| Main session, `/gin:discuss` to `requirement_confirmed` recorded | Baseline | Plan mode |
|---|---|---|
| Requests | 8, 9 | 9, 12 |
| New input tokens | 38,410, 39,415 | 47,958, 48,839 |
| Cache read tokens | 411,752, 480,316 | 491,722, 695,177 |
| Output tokens | 5,334, 6,268 | 5,877, 7,318 |
| Clarifying questions | 0, 1 | 2, 2 |
| Confirmations of the design or spec | 2, 2 | 1, 2 |

- Up to the first confirmation the counts were 3 and 4 requests against 7 and 7, and 33,588 and 36,883 new input tokens against 42,610 and 42,397. That point is not like for like: plan mode writes the full design before it, the baseline writes the spec after it.
- With `plansDirectory` set to `.planning/specs`, the plan files were `notes-should-support-tags-humble-scott.md` and `notes-should-support-tags-lovely-curry.md`.
- Both runs then produced `2026-12-31-note-tags-design.md`. The first renamed the plan file; the second wrote a new spec and left the plan file untracked beside it.
- After the ExitPlanMode approval, the first run recorded the gate at once. The second asked for a confirmation of the spec first.

## Clear context on plan accept

The option hands over reliably, but the hand-over subagent saves the main session about half its new input tokens.

| Up to the approval question | Hand-over, main | Hand-over, subagent | Plan mode, main |
|---|---|---|---|
| Requests | 5, 5 | 5, 5 | 6, 5 |
| New input tokens | 32,115, 32,830 | 38,574, 38,144 | 44,919, 41,672 |
| Cache read tokens | 220,479, 219,897 | 191,585, 192,566 | 307,387, 245,040 |
| Output tokens | 1,757, 1,957 | 5,029, 5,244 | 6,366, 5,001 |

| Whole stage, through `gin orchestrate` | Hand-over, main | Hand-over, main and subagent | Plan mode, both main sessions |
|---|---|---|---|
| Requests | 10, 9 | 15, 14 | 11, 11 |
| New input tokens | 37,544, 36,033 | 76,118, 74,177 | 82,794, 79,556 |
| Cache read tokens | 497,677, 442,791 | 689,262, 635,357 | 547,129, 540,331 |
| Output tokens | 3,577, 3,260 | 8,606, 8,504 | 8,735, 7,350 |

- Counting the subagent, the two paths cost about the same.
- Clearing leaves no smaller context at the end: 58,323 and 58,330 tokens in the cleared session, 59,118 and 57,534 in the hand-over's main session. A fresh session already carries most of that.
- In all three clear-context runs SessionStart fired with source `clear`, the session id changed, and gin's state card was in the new transcript.
- All three went on with nothing typed. They renamed and committed the plan, ran `gin record plan-approved` and `gin orchestrate`, and stopped with no source file edited.
- The cleared session's first message is "Implement the following plan:", the plan text, and the path of the earlier transcript.
- All three plans said that implementation comes later. Two had an "After approval" section and the third a line under "Notes". No run tested a plan without such text.

## Code Mode on execute and ship

Code Mode read less from the cache but used more new input on execute and about the same or slightly more on ship. The request counts differed by two at most.

| Main session | Execute, baseline | Execute, Code Mode | Ship steps 1 and 2, baseline | Ship steps 1 and 2, Code Mode |
|---|---|---|---|---|
| Requests | 7, 8 | 7, 6 | 5, 4 | 4, 4 |
| New input tokens | 39,368, 39,378 | 43,935, 44,910 | 36,836, 36,108 | 39,669, 36,226 |
| Cache read tokens | 354,099, 412,170 | 295,385, 246,039 | 229,385, 172,272 | 130,631, 130,055 |
| Output tokens | 2,337, 2,518 | 3,115, 2,762 | 1,880, 1,616 | 1,678, 1,814 |
| Turn time shown | 1m 1s, 1m 28s | 1m 12s, 58s | not compared | not compared |

- All four execute runs closed the track with the review approved in cycle 1.
- The `Workflow` call, `gin execute prepare`, `gin execute close`, and `gin ship check` ran from inside code.
- No code hit the ten-minute limit. The workflow ran in the background after its call returned, so these runs did not test that limit.
- `gin:developer` and `gin:code-reviewer`, started by the `Workflow` tool, used `REPL` in both Code Mode runs although their `tools` lists do not name it. The docs ask for `REPL` in such a list; agents started by the `Agent` tool were not tested.
- The first start shows a consent dialog and stores `codeModeCaveatsAcceptedV1` and `codeModeAutoModeCaveatAcceptedV1` in `~/.claude.json`. The dialog says auto mode checks each piece of JavaScript once, not each call inside it.
- Claude Code ignores the Code Mode variable in project settings files, so gin cannot turn it on for a user (https://code.claude.com/docs/en/code-mode.md).

## Repeat of the measurement

A repeat needs identical starting copies, a pinned model and effort, and request counts taken from the transcripts.

1. Build one project state per stage and copy it for every run. Copy the directory instead of cloning it: git ignores `.agent-workflow/generated/`, so a fresh clone has no effective config and `gin stage` refuses it. Declare `routing.roles` in `.agent-workflow/config.yaml` before the plan stage, or `gin orchestrate --check` rejects the plan's provider role.
2. Start each run with `claude --model claude-opus-5-6 --effort high` and `--permission-mode auto` or `plan`. The flag sets the effort only outside gin's skills, whose frontmatter sets their own.
3. Discuss: send `/gin:discuss Notes should support tags: tag a note when adding it, and filter the list by tag.` For plan mode, set `"plansDirectory": ".planning/specs"` in `.claude/settings.local.json`.
4. Plan: send `/gin <id>` for the hand-over. For plan mode, set `"plansDirectory": ".planning/plans"` and `"showClearContextOnPlanAccept": true`, send `/gin:plan <id>`, and choose "Yes, clear context (7% used) and use auto mode"; the percentage varies.
5. Execute and ship: send `/gin:execute`, then `/gin:ship <id> run steps 1 and 2 only, then stop`. For Code Mode, put `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1` before `claude`.
6. Count from the transcripts in `~/.claude/projects/`; subagents have their own files under `<session-id>/subagents/`. Take each assistant `message.id` once, because one response spans several entries.
7. Skip assistant entries whose usage is zero. In Code Mode every call inside code is such an entry with its own id, so counting ids alone gave 25 requests for a run that made 7.

**Consequences**
- gin's skills, hooks, and settings stay as they are, and the plan hand-over stays the plan path of `/gin`.
- A user can turn on Code Mode for themselves; the execute loop and ship steps 1 and 2 worked in it.
- gin's SessionStart hook already covers the clear-context option, because its matcher includes `clear`.
- Anyone who reopens the clear-context option needs a fixed instruction in the plan format that implementation waits for execute.
- These measurements do not need a person at the keyboard: tmux can drive the dialogs. A judgment of how the approvals feel still does.
- The behavior holds for Claude Code 2.1.358; check it again on a later version.

**References**
- Bead `gin-workflow-2ch9`; origin epic `gin-workflow-one-entry`
- `plugins/gin-workflow/src/skills/discuss/SKILL.md`, `plugins/gin-workflow/src/skills/gin/plan-handover.md`, `plugins/gin-workflow/src/skills/plan/SKILL.md`, `plugins/gin-workflow/src/skills/execute/workflow.md`, `plugins/gin-workflow/src/skills/ship/SKILL.md`
- `plugins/gin-workflow/src/agents/{developer,code-reviewer}.md` (`tools`), `plugins/gin-workflow/src/hooks/hooks.json` (SessionStart matcher)
- Docs: https://code.claude.com/docs/en/permission-modes.md, https://code.claude.com/docs/en/settings-reference.md, https://code.claude.com/docs/en/hooks.md, https://code.claude.com/docs/en/code-mode.md
- Related: [state-card](state-card.md), [session-binding](session-binding.md), [execute-workflow](execute-workflow.md), [gin-orchestrate-cli](gin-orchestrate-cli.md)

**Scope**
Claude Code's plan mode, clear-context option, and Code Mode in gin's discuss, plan, execute, and ship stages.
