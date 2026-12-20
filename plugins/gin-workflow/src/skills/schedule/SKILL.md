---
name: schedule
description: Queue open work an agent can finish alone and run it unattended in this session on Claude Code.
effort: low
disable-model-invocation: true
---

# Schedule

This skill queues work and starts the run in the same session. It runs `gin schedule list`, then `gin schedule add`, prints `gin schedule goal` as a resume line, and runs the queue. It needs Beads and Claude Code.

1. Run `gin schedule list`. Show the `unattended` items as suggestions, and each `needs_you` item with its `next` command. Show `waiting`, `queued`, and `blocked` items in one line each.
2. Ask which items to queue. The default answer is every suggested item. The answer is the go-ahead to run them.
3. Run `gin schedule add <id>...` for the chosen items. Report each `refused <id>: <reason>` line and go on with the accepted ones.
4. Check the continue setting. Warn that the run stops at the first usage limit when `autoContinueAtUsageLimit` is `false` in `~/.claude/settings.json`, or when that file leaves it unset and `.claude/settings.json` or `.claude/settings.local.json` sets it. Say that gin cannot read managed settings or a `--settings` file, so it cannot see those.
5. Warn that each permission prompt stops the run. In auto mode the first launch of the `gin:run-tracks` workflow asks once and later launches do not. In other modes, answer "Yes, and don't ask again" for it in this project before leaving the session.
6. Print the output of `gin schedule goal` verbatim and say it is a resume line: the user pastes it only if the session stops (usage limit or closed terminal). Add nothing else to it. When it starts with `No goal:`, print it and stop.
7. Start the run now, in this turn, without waiting for the user. Run `gin schedule show --format json`, take the first item of `order`, and run `/gin:execute --scheduled <workflow_id>` for it. Repeat until `order` is empty. An item blocked with `gin schedule block` counts as handled.
