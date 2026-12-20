---
name: gin
description: Start or continue a workflow from one command and stop only where a person decides.
effort: medium
allowed-tools: Bash(gin stage *)
---

!`gin stage gin || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage gin` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Gin

Take one request through the stages: invoke each stage's skill in turn, and stop only where this skill says. Every stage rule stays in its stage skill. A stage that says not to invoke the next stage returns here, and you invoke it. `<id>` is the workflow id of the brief, or the one the last step used.

## Arguments
Check the arguments in this order.
1. None: continue the workflow of the brief with the loop. When the brief shows `Workflow: none bound`, ask what to build; the answer is a new request (item 4).
2. A pull request URL: the proof of a team gate; the brief's team rules say what to do. Without team rules in the brief, report that the URL is of no use here and stop.
3. One word: an id. Read it first with `gin task show <id> --json` and `gin prime --workflow-id <id>` (its `Gates:` line). Neither binds the session; `gin stage gin --workflow-id <id>` does, and a bound id becomes the workflow of the next bare `/gin`, so run it only for an id you keep.
   - A bead that is not an epic: refuse it and name `/gin:execute <id>`.
   - No bead and every gate `unmet`: report that no workflow, epic, or bead has the id, start nothing, and stop.
   - Otherwise run `gin stage gin --workflow-id <id>`. A roadmap epic (label `roadmap`) with `requirement_confirmed` unmet: invoke the `discuss` skill with the id. Any other: continue from the state of the new brief with the loop.
4. More words: a new request.
   1. When the brief shows a workflow that is not complete, name its id in one line, then go on with the new request.
   2. Give the request to `gin:agent-researcher` to estimate the changed files and the source modules they touch (a module's tests and docs count as that module). Then run `gin quick-check --changed-files N --modules M --format json`:
      - `allowed`: invoke the `quick` skill with the request. When it reports its summary, stop.
      - `escalate` or `refused`: invoke the `discuss` skill with the request.
      - exit 2: report the error and stop.
   3. When `quick` stops on `escalate` or `refused`, invoke the `discuss` skill with the request.
   4. Once `discuss` has recorded its gate, `<id>` is the workflow id of that `gin record` call; go on with the loop.

## Loop
Act on the brief's `Stage:` and `decision:`. After each step, run `gin state --format json --workflow-id <id>` and act on its `stage` and `decision` the same way, until a stop. A question to the user pauses the loop; the answer resumes it.
- decision `hold`: report the gates, the evidence, and the remedies of that state, name `/gin:workflow <id>` for the unblock commands, and stop.
- decision `complete`: report it and stop.
- `discuss`, `orchestrate`, `ship`: invoke that skill with `<id>`.
- `plan`: read `plan-handover.md` in this skill's folder and follow it.
- `execute`: invoke the `execute` skill with no track id. It runs the Claude Code workflow `gin:run-tracks` with the `Workflow` tool, and the user's `/gin` is the request to run it.

With `auto_execute=false` in the brief, stop after the step of this run that satisfied `orchestration_ready`. A `/gin` that starts at stage `execute` runs execute whatever the value.

## Progress
Note the gates before each step. Invoke the same stage again only after progress: a gate that changed or, for execute, a track that closed or a `[gin answer]` comment recorded during the invocation. Without progress, stop and report what the stage reported. For execute, that is its `reason` and each track it left with its `next`.

## Stops
End every stop with `Next: /clear, then /gin`. Two kinds of message end without it: one that waits for the user (a question, the ship options), and the report of `complete`, which ends with `Next: /clear`.
