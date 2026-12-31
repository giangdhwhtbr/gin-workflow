# Native plan mode and Code Mode in gin stages: spike protocol

**Context**
Spike `gin-workflow-2ch9`, desk part written on 2026-12-31 with Claude Code 2.1.358 (`claude --version` on this host). The maintainer raised it on 2026-12-20 while planning `gin-workflow-one-entry` and kept it out of that epic. It asks where gin should rely on Claude Code's plan mode and experimental Code Mode instead of its own skill text. The three items are discuss steps 1 to 4 in plan mode, the clear-context option against the plan hand-over, and Code Mode on the execute loop and the ship check. Each item needs a person at an interactive terminal: someone answers the ExitPlanMode dialog and picks the clear-context option, and Code Mode runs only in an interactive `claude` session. This record holds the facts checked, the measurement protocol, and empty result tables for the person who runs it.

**Decision/Solution**
No recommendation is made yet: each item waits for its result table below. The leans here are provisional and follow from the facts checked alone. Once the tables are filled, each lean is replaced by adopt, wait, or drop.
- Discuss steps 1 to 4 in plan mode: provisional lean wait. Plan mode would let the harness enforce discuss's hard gate, because it blocks file-tool edits until the person approves. Two points work against it. No skill frontmatter field sets a permission mode, so the person must enter plan mode before `/gin:discuss`. In plan mode the design goes to the session's plan file, by default in `~/.claude/plans/`, while step 5 commits the spec under `.planning/specs/`. `plansDirectory` can point there, but no setting names the plan file, and discuss needs `YYYY-MM-DD-<topic>-design.md`. The measurement also shows whether one ExitPlanMode approval can stand in for the per-section confirmations of step 4 and the review of step 7. The step 1 researcher subagent stays in plan mode, which fits its read-only job.
- Clear context on plan accept: no provisional lean; the measurement decides. The plan hand-over already drafts the plan in a subagent, so drafting stays out of the main context. The docs do not say whether SessionStart fires after the clear-context option, so gin's state card may not come back. The settings reference says the option starts implementing from the plan alone. After a plan approval gin's next steps are `gin record plan-approved` and `gin orchestrate`; implementation waits for execute. Adopt only if the cleared session runs those two commands without editing code and the main session spends fewer tokens than with the hand-over; otherwise drop.
- Code Mode on the execute loop and the ship check: provisional lean wait. Code Mode is experimental, off by default, and may change or be removed in any release. It runs only in an interactive terminal `claude` session. Claude Code ignores its variable in project settings files, so gin cannot turn it on for a user. Every gin agent has a `tools` list without `REPL`, so workers keep the ordinary tools and only the main session's loop calls change. Proposed bar: name it in the docs as an optional user setting only if the main session needs at most half the baseline's requests or tokens, and no code stops at the ten-minute limit.

## Facts checked

Ten facts are confirmed, three are partly documented, and three are not documented; the protocol measures the last two groups. Each was checked on 2026-12-31 against the Claude Code docs and the changelog.

Confirmed:
- No SKILL.md frontmatter field sets a permission mode, and Claude Code ignores a field whose name it does not recognise (https://code.claude.com/docs/en/skills.md).
- When the main conversation is in plan mode, a subagent stays in plan mode whatever `permissionMode` it sets, unless it runs as an agent team teammate (https://code.claude.com/docs/en/sub-agents.md).
- In plan mode, edits through file tools are usually blocked until the person approves the edit or the plan. A shell command run during planning can still change files. The session's own plan file, in `~/.claude/plans/` or `plansDirectory`, stays writable (https://code.claude.com/docs/en/permission-modes.md).
- During planning, with auto mode available and `useAutoModeDuringPlan` on (its default), the classifier reviews shell commands. Otherwise each command outside the read-only set prompts (https://code.claude.com/docs/en/permission-modes.md).
- Since 2.1.81 the plan approval dialog hides the clear-context option by default. `"showClearContextOnPlanAccept": true` adds a first option, "Yes, clear context and …", whose label names the next permission mode and the context planning used (https://code.claude.com/docs/en/settings-reference.md, https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md).
- Hooks see ExitPlanMode's `tool_input` with `plan` (Markdown) and `planFilePath`; `allowedPrompts` is deprecated and ignored. A PostToolUse hook reads `tool_response.plan` and `tool_response.filePath` (https://code.claude.com/docs/en/hooks.md).
- The model alias `opusplan` uses opus during plan mode, then sonnet for execution (https://code.claude.com/docs/en/model-config.md).
- Code Mode starts with `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1`, from 2.1.323, in interactive terminal `claude` sessions only, not VS Code, Desktop, or cloud sessions. It is experimental, off by default, and may change or be removed in any release (https://code.claude.com/docs/en/code-mode.md).
- In Code Mode Claude writes JavaScript that makes several tool calls in one step, run by the `REPL` tool; Ctrl+O shows it. In auto mode the classifier reviews the code, not each call. Deny and ask rules and PreToolUse hooks still apply under each tool's usual name (https://code.claude.com/docs/en/code-mode.md).
- Claude Code ignores the Code Mode variable in a project's settings files. A subagent with a `tools` list uses Code Mode only with `REPL` in it. Code that Claude waits on stops after ten minutes; background code needs a session started in auto or bypassPermissions mode (https://code.claude.com/docs/en/code-mode.md).

Partly documented:
- `plansDirectory` is a path relative to the project root; a path outside the root, or one with a backslash, falls back to `~/.claude/plans`. How Claude Code names plan files is not documented (https://code.claude.com/docs/en/settings-reference.md).
- The settings reference says the clear-context option approves the plan, clears the context, and starts implementing from the plan alone. It does not say what else the new context holds (https://code.claude.com/docs/en/settings-reference.md).
- The Code Mode page never calls Code Mode a permission mode; it says the session's permission mode decides how the code is checked (https://code.claude.com/docs/en/code-mode.md).

Not documented:
- Whether SessionStart fires after the clear-context option. Its `source` values are `startup`, `resume`, `clear`, `compact`, and `fork`, and `clear` is described as `/clear` (https://code.claude.com/docs/en/hooks.md).
- Plan mode inside `Workflow` tool scripts or workflow agents.
- Code Mode together with the `Workflow` tool or plan mode: the Code Mode page names neither.

Also relevant to the protocol:
- `/plan` can open a sidebar since 2.1.346, in fullscreen terminals at least 110 columns wide. The sidebar keeps the current permission mode and skips ExitPlanMode. `--permission-mode plan` avoids it, as does a settings hook whose matcher names ExitPlanMode (https://code.claude.com/docs/en/permission-modes.md, https://code.claude.com/docs/en/hooks.md).
- `/usage` (alias `/cost`) shows the session's tokens by model and the wall time. Its totals reset when `/clear` starts a new session. `/context` shows the current context use (https://code.claude.com/docs/en/costs.md, https://code.claude.com/docs/en/commands.md).
- In the changelog from 2.1.354 to 2.1.358, only 2.1.354 touches plan mode: `/rewind` keeps the permission mode, and a VS Code fix for plan mode lost on rewind or fork. None of those releases mentions ExitPlanMode, the clear-context option, `plansDirectory`, or Code Mode (https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md).

## Measurement protocol

### Shared setup

Every run starts a fresh `claude` process in the main checkout with the same model, and is measured the same way.

1. Run `claude --version` and write the version into each table. On a version after 2.1.358, check the facts above again.
2. Pick one full model id that Code Mode supports (Opus 5.5 or later) and pass it as `--model <id>` in every run. An alias can move between releases: 2.1.354 made Opus 5.6 the default Opus.
3. Create `/tmp/gin-spike-2ch9/` and save the two scripts below in it.
4. Create `.claude/settings.local.json` in the main checkout (git ignores `/.claude/`) with the hooks below. Each item adds its own keys; start a new `claude` after every change to the file.

`probe.py` appends one JSON line per hook call to `/tmp/gin-spike-2ch9/<name>.jsonl`:

```python
import json, sys

event = json.load(sys.stdin)
response = event.get("tool_response")
fields = {
    "source": event.get("source"),
    "session_id": event.get("session_id"),
    "transcript_path": event.get("transcript_path"),
    "tool_name": event.get("tool_name"),
    "plan_file": response.get("filePath") if isinstance(response, dict) else None,
}
with open(f"/tmp/gin-spike-2ch9/{sys.argv[1]}.jsonl", "a") as log:
    log.write(json.dumps({k: v for k, v in fields.items() if v}) + "\n")
```

`tally.py` prints, for the transcripts it is given, the API requests (distinct assistant message ids), the tool calls by name, and the summed token fields of each request:

```python
import collections, json, sys

seen, tools, tokens = set(), collections.Counter(), collections.Counter()
for path in sys.argv[1:]:
    for line in open(path):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        message = entry.get("message") or {}
        if entry.get("type") != "assistant" or not message.get("id"):
            continue
        blocks = [b for b in message.get("content") or [] if isinstance(b, dict)]
        tools.update(b["name"] for b in blocks if b.get("type") == "tool_use")
        if message["id"] not in seen:
            seen.add(message["id"])
            tokens.update({k: v for k, v in message.get("usage", {}).items() if k.endswith("tokens")})
print("requests", len(seen))
print("tool calls", dict(tools))
print("tokens", dict(tokens))
```

The settings file for every run:

```json
{
  "hooks": {
    "SessionStart": [
      {"hooks": [{"type": "command", "command": "python3 /tmp/gin-spike-2ch9/probe.py session-start"}]}
    ],
    "PostToolUse": [
      {"matcher": "ExitPlanMode", "hooks": [{"type": "command", "command": "python3 /tmp/gin-spike-2ch9/probe.py exit-plan-mode"}]}
    ],
    "PreToolUse": [
      {"matcher": "*", "hooks": [{"type": "command", "command": "python3 /tmp/gin-spike-2ch9/probe.py pre-tool-use"}]}
    ]
  }
}
```

"Measure" in the steps below means these readings:
- Requests, tool calls, and tokens: from a second terminal, `python3 /tmp/gin-spike-2ch9/tally.py <transcript>`. The transcript is the `transcript_path` of the session's line in `session-start.jsonl`.
- Context and session totals: `/context` and the Session block of `/usage` in the session.
- Messages the person typed and permission prompts: counted by hand.

Subagent transcripts sit in `<transcript path without .jsonl>/subagents/` (seen on this host); tally them on their own. Without a SessionStart line, the session's transcript is the newest `.jsonl` in `~/.claude/projects/<slug>/`. There `<slug>` is the main checkout's absolute path with each `/` replaced by `-` (seen on this host). After the last run, copy the results into this record, delete `.claude/settings.local.json` and any untracked plan files, and remove `/tmp/gin-spike-2ch9/`.

### Discuss in plan mode

Both runs measure discuss from `/gin:discuss` to the point where the design waits for the person's confirmation; only the native run goes on.

Preconditions:
- One real small request in `/tmp/gin-spike-2ch9/request.txt`, needing at least one clarifying question and one to three tracks. The same request goes through all three items and becomes a real workflow.
- Baseline: the shared settings only. Native run: add `"plansDirectory": ".planning/specs"`.

Steps:
1. Baseline: run `claude --permission-mode auto --model <id>` and send `/gin:discuss` followed by the request text.
2. Answer each question and confirm each design section, and write every answer into `/tmp/gin-spike-2ch9/answers.txt`.
3. When discuss asks to confirm the whole design, or its last section, before writing the spec, do not answer. Measure, then `/exit`. If discuss step 5 starts anyway, press Esc, measure, and delete what it wrote.
4. Native run: add the key, run `claude --permission-mode plan --model <id>`, and send the same `/gin:discuss` message.
5. Give the same answers. Note whether `Stage brief: discuss` loads, whether questions come in the chat or a question dialog, and whether the design comes as the ExitPlanMode dialog.
6. With the dialog open, measure, and note the newest file in `.planning/specs/` (the plan file) and its name.
7. Choose "Yes, manually approve edits", so every write shows. Note where discuss step 5 writes the spec and what `gin specs lint --spec <path>` prints.
8. Note whether discuss step 7 asks for a review again and whether discuss step 8 runs `gin record requirement-confirmed`. Ask for any step the run skips, note it, and let discuss finish: this records the request's real `requirement_confirmed`.

| Measure | Baseline | Native run |
|---|---|---|
| Claude Code version, model id, session id | | |
| Requests to the confirmation point | | |
| Tool calls to that point, by name | | |
| Tokens to that point, as printed | | |
| `/context` at that point | | |
| Messages typed by the person | | |
| Permission prompts | | |
| How the design was confirmed | | |
| Plan file path and name | not used | |
| Spec path after the approval, and `gin specs lint` output | not reached | |
| Discuss step 7 review asked again | not reached | |
| `requirement-confirmed` recorded by the model | not reached | |

### Clear context on plan accept

The baseline measures the plan hand-over up to its approval question. The native run plans in the main session in plan mode and accepts with the clear-context option.

Preconditions:
- The workflow from the discuss runs is at stage plan: `gin state --format json --workflow-id <id>` prints `"stage": "plan"`.
- Native run: set `"plansDirectory": ".planning/plans"` and add `"showClearContextOnPlanAccept": true`.

Steps:
1. Baseline: run `claude --permission-mode auto --model <id>` and send `/gin <id>`. At stage plan the `gin` skill follows `plan-handover.md`, and a subagent drafts the plan.
2. Answer the open questions it relays, and note them.
3. At the approval question of hand-over step 4, measure the main transcript and its subagents. Copy the plan file to `/tmp/gin-spike-2ch9/baseline-plan.md`, decline, and `/exit`.
4. If the subagent committed the plan, undo that commit: when `git log -1 --stat` on its branch shows only the plan file, run `git reset --hard HEAD~1`.
5. Native run: change the keys, run `claude --permission-mode plan --model <id>`, and send `/gin:plan <id>`. `/gin` is not used, because at stage plan it starts the hand-over subagent, which would stay in plan mode.
6. Give the same answers. Note what happens to plan step 2, which saves the plan under `.planning/plans/` and commits it, and where the plan file lands.
7. With the ExitPlanMode dialog open, measure, and note the context share in the first option's label.
8. Choose the first option, "Yes, clear context and …", and type nothing for two minutes.
9. Note any new line in `session-start.jsonl`, its `source`, and whether its `session_id` differs from the planning session's.
10. Note whether the model starts without a typed message, its first commands in order, and whether the new transcript holds `gin state card`, the heading of gin's prime hook output.
11. If the model edits a file outside `.planning/` before `gin record plan-approved`, press Esc and note it.
12. When the cleared session ends or stops, measure it. If it did not record the approval and run `gin orchestrate`, do hand-over step 5 yourself, with the plan saved under the name plan step 2 gives, and note it.

| Measure | Baseline (hand-over) | Native run (clear context) |
|---|---|---|
| Claude Code version, model id, session ids | | |
| Main-session requests to the approval question | | |
| Main-session tokens to that point | | |
| Subagent requests and tokens | | not used |
| `/context` at that point | | |
| Context share in the clear-context label | not used | |
| SessionStart line after the accept, and its `source` | not used | |
| Session id changed | not used | |
| `gin state card` in the new transcript | not used | |
| Model continued without a typed message | not used | |
| First commands after the clear | not used | |
| Files edited before `gin record plan-approved` | not used | |
| `gin record plan-approved` and `gin orchestrate` run by the model | not reached | |
| Cleared-session requests and tokens | not used | |
| Plan file path | | |

### Code Mode on execute and ship

Code Mode is compared with the ordinary tools on the main session of the execute loop and of ship steps 1 and 2.

Preconditions:
- The requirements on the Code Mode page hold, among them the native build, 2.1.323 or later, a supported model, and a terminal session. The variable goes on the command line, since project settings files cannot set it: `CLAUDE_CODE_EXPERIMENTAL_CODE_MODE=1 claude --permission-mode auto --model <id>`.
- In the first Code Mode session, choose "Yes, turn on Code Mode". The line `Code Mode (experimental) is on · this session can be resumed only with Code Mode on` must show.
- Every run in this section starts in auto mode, since background code needs a session started in auto mode.
- Execute: the request's workflow is at stage execute with ready tracks, and `gin prime` in a shell names it on its `Workflow:` line. The `Workflow` tool is in the tool list, so the execute brief's mode rules send `/gin:execute` to `workflow.md`.
- Execute baseline: the next workflow due for execute, with the same number of ready tracks, and named by `gin prime` when its run starts. Tracks run once, so the two runs cannot share a workflow.
- Ship: the workflow from the native execute run, at stage ship. `gin ship check` writes nothing, so both ship runs see the same state.

Steps:
1. Execute in Code Mode: start with the variable and send `/gin:execute`. Allow the `Workflow` prompt, which the skill announces as expected, and wait for the loop to end.
2. Measure. Also note the `REPL` count in the tally, the `pre-tool-use.jsonl` lines with this session's id by `tool_name`, and the wall time in `/usage`.
3. Press Ctrl+O and note which calls ran inside `Code` rows, whether the `Workflow` call was one of them, and whether any code stopped at the ten-minute limit.
4. Execute baseline: on the other workflow, start without the variable, send `/gin:execute`, and measure the same way.
5. Ship baseline: start without the variable, send `/gin:ship <id> run steps 1 and 2 only, then stop`, measure, and `/exit`.
6. Ship in Code Mode: start with the variable, send the same message, measure, and `/exit`. Note whether `gin ship check` ran inside code.
7. Ship the workflow as usual afterwards; that run is not measured.

| Measure | Execute, baseline | Execute, Code Mode | Ship, baseline | Ship, Code Mode |
|---|---|---|---|---|
| Claude Code version, model id, session id | | | | |
| Workflow id and ready tracks | | | | |
| Main-session requests | | | | |
| Tool calls in the transcript, by name, `REPL` included | | | | |
| PreToolUse calls logged, by `tool_name` | | | | |
| Main-session tokens | | | | |
| Wall time from `/usage` | | | | |
| Permission prompts | | | | |
| Calls that ran inside code | not used | | not used | |
| Code stopped at the ten-minute limit | not used | | not used | |

**Consequences**
- Nothing in gin's skills, hooks, or settings changes until the tables are filled and a recommendation is recorded per item.
- The bead keeps its `schedule:blocked` label: its notes say an unattended run cannot measure these items.
- The protocol turns one real request into a real workflow. Discuss and plan finish in the native runs; their baselines stop before the person confirms or approves, and record nothing.
- `opusplan` stays out of the protocol: it switches the model at the approval, so tokens before and after would not compare.
- Five releases came out between 2026-12-20 (changelog head 2.1.353) and 2026-12-31 (2.1.358). Check the facts again when the protocol runs on a later version.
- By the bead's outcome rule, an adopted item becomes an epic through `/gin:roadmap`.

**References**
- Bead `gin-workflow-2ch9`; origin epic `gin-workflow-one-entry`
- Skills: `plugins/gin-workflow/src/skills/discuss/SKILL.md` (steps 1 to 8), `skills/gin/plan-handover.md`, `skills/gin/SKILL.md` (Loop), `skills/plan/SKILL.md` (steps 2, 9, 10), `skills/execute/workflow.md`, `skills/ship/SKILL.md`
- Agents `plugins/gin-workflow/src/agents/*.md` (`tools` lists); hooks `plugins/gin-workflow/src/hooks/hooks.json` (SessionStart matcher `startup|resume|clear|compact`, PreToolUse safety check)
- Commands checked with `--help`: `gin execute prepare|close`, `gin ship check`, `gin record`, `gin orchestrate`, `gin specs lint`, `gin stage`, `gin prime`; `claude --permission-mode`, `--model`
- Docs: https://code.claude.com/docs/en/skills.md, https://code.claude.com/docs/en/sub-agents.md, https://code.claude.com/docs/en/permission-modes.md, https://code.claude.com/docs/en/settings-reference.md, https://code.claude.com/docs/en/hooks.md, https://code.claude.com/docs/en/model-config.md, https://code.claude.com/docs/en/code-mode.md, https://code.claude.com/docs/en/costs.md, https://code.claude.com/docs/en/commands.md
- Changelog: https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md
- Related: [state-card](state-card.md), [session-binding](session-binding.md), [execute-workflow](execute-workflow.md), [gin-orchestrate-cli](gin-orchestrate-cli.md)

**Scope**
Where gin could rely on Claude Code's plan mode, clear-context option, and Code Mode, and the protocol that decides it; no gin behavior changes.
