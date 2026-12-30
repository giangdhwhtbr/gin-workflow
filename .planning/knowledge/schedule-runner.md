# Scheduled runner: spike on `claude -p`

**Context**
Track 1 of epic `gin-workflow-schedule-runner` (spec `.planning/specs/2026-12-28-scheduled-runs-without-an-open-design.md`, section Spike). Taken on 2026-12-30 with `claude --version` = `2.1.358 (Claude Code)`, from inside a Claude Code session, in a scratch repository (own `git init`, `bd init`, `gin setup init --approve`, `gin setup configure` for `providers.task_tracking=beads`, `harness=claude`, `routing.roles.backend` and `routing.roles.review` as `preferred: [main_harness]`), never against this repository's queue. Every child ran as `env -u CLAUDECODE claude -p ... </dev/null`. Without `</dev/null`, `claude -p` prints `Warning: no stdin data received in 3s, proceeding without it` to stderr; Track 2 redirects stdin from `/dev/null`.

## Contradicts the plan

Nothing contradicts a decision of the plan. Two points the runner must know, neither a contradiction:

- Question 1: the stream carries a `rate_limit_event` on every normal run too (`status` `allowed`). The parser must accept `status` `rejected` only, never the bare type.
- Question 2: a live stop was not reached, so `autoContinueAtUsageLimit: false` is accepted but its effect at a limit is unverified (see Question 2).

## Fixtures: which are real

| Fixture | Source |
|---|---|
| `tests/fixtures/schedule_runner/finished.jsonl` | Real: the `system` `init`, the `assistant` line, and the `result` line of question 1, trimmed (init keeps only `type`, `subtype`, `cwd` rewritten to `/work/repo`, `session_id`, `model`, `permissionMode`, `claude_code_version`; the `result` is untrimmed). |
| `rate_limit_rejected.jsonl` | Built. The `rate_limit_event` has the real keys of question 1 with `status` `rejected`; `resetsAt` is `1798601400` (the real `five_hour` reset seen in question 1). The `result` line is invented (`is_error` true, text `You've hit your limit`). |
| `retry_wait.jsonl` | Built from the description string in the binary (below). The event name and the other keys (`subtype` `api_retry`, `attempt`, `max_retries`, `retry_delay_ms`, `error_status`, `error`) are a guess; only `rate_limit_type` and `resets_at` are documented by the binary. |
| `limit_without_reset.jsonl` | Built: a `rate_limit_event` `rejected` with no `resetsAt`, then an invented `result`. |
| `unknown_shape.jsonl` | Built: a `rate_limit_event` whose `rate_limit_info` has keys the parser must not accept (`state`, `until`, `window`). |

No live usage-limit stop happened during the spike, so every limit fixture is built.

## Question 1: which line reports a usage-limit stop

Command: `cd $SCRATCH/scratch && env -u CLAUDECODE claude -p "Reply with the single word ok" --output-format stream-json --verbose` (stdout to `q1.jsonl`). Exit code 0. 12 lines (4 `system` `hook_started`, 4 `system` `hook_response`, one `system` `init`, one `assistant`, one `rate_limit_event`, one `result`).

Trimmed output:

```
{"type":"system","subtype":"init","cwd":"...","session_id":"3409ce56-5d91-47e6-8f6c-9cd0d2c29292", ...}
{"type":"assistant","message":{"model":"claude-opus-5-6",...,"content":[{"type":"text","text":"ok"}],...},"session_id":"3409ce56-..."}
{"type":"rate_limit_event","rate_limit_info":{"status":"allowed","resetsAt":1798601400,"rateLimitType":"five_hour","overageStatus":"rejected","overageDisabledReason":"org_level_disabled","isUsingOverage":false,"unifiedWindows":{"five_hour":{"utilization":0.13,"resetsAt":1798601400,"status":"allowed"},"seven_day":{...}},"usageScopes":{...}},"session_id":"3409ce56-..."}
{"type":"result","stop_reason":"end_turn","session_id":"3409ce56-...","total_cost_usd":0.1874,"is_error":false,...}
```

Answers:

- `session_id` appears on the first `system` message of subtype `init` (and on every later line, including `assistant`, `rate_limit_event`, and `result`). Hook messages before `init` (`hook_started`, `hook_response`) carry it too, so read the `init` line, not the first line.
- An assistant turn is a line with `type` `assistant`.
- A `rate_limit_event` is emitted on a normal run, with `rate_limit_info.status` `allowed`. `resetsAt` there is the reset of the five-hour window, not a stop. The stop is `status` `rejected`. In the binary (`LC_ALL=C grep -a -o` on `~/.local/share/claude/versions/2.1.358`) the description reads: "resetsAt is unix epoch seconds. status is the status the server sent for the window: allowed_warning once past a warning threshold, rejected at or past its limit." A `rejected` window also exists under `unifiedWindows.<window>.status`, with its own `resetsAt`.
- Retry wait: the binary describes a system message field set, "Present only while the retry waits for the account's usage limit to reset. rate_limit_type is which limit, with the values of SDKRateLimitInfo's rateLimitType (new values may appear). It's absent when the API didn't name one. resets_at is when the limit resets, in unix seconds. One wait lasts at most six hours, so a retry can come before resets_at and be refused again." The same binary holds the strings `api_retry`, `retry_delay_ms`, `max_retries`, `error_status`, and `rate_limit: rejected (... resets_at=`. The exact `subtype` of the line was not seen on a live stream; `retry_wait.jsonl` uses `api_retry`.
- Exit code at a limit: not observed (no live stop). A normal run exits 0.
- A `result` line has `is_error` and `stop_reason`; the spec's assumption that the runner reads the limit from the `rate_limit_event` line and not from the `result` text stands, because the `result` text of a limit stop was not observed.

## Question 2: `--settings '{"autoContinueAtUsageLimit": false}'`

Command: `env -u CLAUDECODE claude -p "Reply with the single word ok" --output-format stream-json --verbose --settings '{"autoContinueAtUsageLimit": false}' </dev/null`. Exit code 0, no stderr; the key is accepted and the run is unchanged. The string `autoContinueAtUsageLimit` is in the binary, next to `autoContinueKeyPresence` and `unsubscribeQuotaRejected`.

Not verified: that the process exits at a limit instead of waiting. A usage limit cannot be reached on demand, and none occurred. The runner keeps the spec's assumption and also keeps the 4-hour step timeout (a step that waits in its process is stopped and recorded as `failed` `timeout`). The first real limit of the manual run, last in the plan, confirms or refutes it; if a step waits instead, the retry-wait line (`retry_wait.jsonl`) is the signal to stop the step.

## Question 3: `claude -p --resume <session_id>`

Command: `env -u CLAUDECODE claude -p --resume 3409ce56-5d91-47e6-8f6c-9cd0d2c29292 "What single word did I ask you to reply with earlier? Answer with it only." --output-format stream-json --verbose </dev/null` in the same directory. Exit code 0. The `init` line and every other line carried `session_id` `3409ce56-5d91-47e6-8f6c-9cd0d2c29292` (the same id), the assistant replied `ok`, and the `result` was `ok` with `is_error` false. So `--resume` continues the earlier conversation under the same `session_id`, with the prior context.

Not verified: resuming a session stopped by a limit (none was reached); the question asked here covers only that a finished session resumes. It must be run from the same working directory as the first call, because sessions are stored per project directory (`~/.claude/projects/<cwd>`).

## Question 4: `/gin:execute --scheduled <id>` and the `gin:run-tracks` launch in `-p`

Setup: one standalone bead `scratch-cik` ("Add hello.txt containing the word hello") queued with `gin schedule add scratch-cik`. Command:

`env -u CLAUDECODE claude -p "/gin:execute --scheduled scratch-cik" --permission-mode auto --permission-prompts none --output-format stream-json --verbose --settings '{"autoContinueAtUsageLimit": false}' </dev/null`

- The slash command loads in `-p`: `init`'s `slash_commands` lists `gin:execute`, and the run read `scheduled.md` and `workflow.md` and followed them.
- First run (scratch repository without a harness in `.agent-workflow/config.yaml`): exit 0, `permission_denials` `[]`, ended with the item blocked in prose because `gin routes resolve` said `main harness unknown`. This is a setup fault of the scratch repository, not of `-p`. Lesson for the runner: a repository without `harness` and `routing.roles` blocks every item; `gin schedule tick` should say so in the cause. (The step did not call `gin schedule block`; it only reported in the final text, so the item stayed `in_progress` and left the queue. The tick must therefore treat "item left `order` and is not `finished` or `blocked`" as a failed step, which the spec's two-failures rule already does.)
- Second run (harness configured): exit 0, 113 lines, `permission_denials` `[]`, 10 turns, cost 0.53 USD, 66 s. The bead was claimed, a worktree `.planning/worktrees/scratch-cik` on `feat/scratch-cik` was created, a `gin:developer` subagent created `hello.txt` and committed (`15634e7 chore: add hello.txt`), `gin reviewer record` approved, the bead closed. The main checkout stayed on `master`. A standalone bead does not use the `gin:run-tracks` workflow, so this run did not launch it.
- The `Workflow` launch alone, tested with `claude -p 'Call the Workflow tool once with name "gin:run-tracks" and args {"workflow_id":"scratch-none","tracks":[]}...'`:
  - `--permission-mode auto --permission-prompts none`, no allow rule: launched, no denial (the user's settings carry no `Workflow` allow rule: `permissions` is `None`). Auto mode's check allowed it in this session; a stricter auto-mode configuration may not.
  - `--permission-mode dontAsk --permission-prompts none`, no allow rule: denied. `Permission to use Workflow has been denied because Claude Code is running in don't ask mode`; `permission_denials` lists the `Workflow` call.
  - `--permission-mode dontAsk --permission-prompts none` with `--settings '{"permissions":{"allow":["Workflow"]}}'`: launched, no denial.
  - The same with `"Workflow(gin:run-tracks)"`: launched, no denial.

Allow rule, in the form a user or project `settings.json` takes:

```json
{ "permissions": { "allow": ["Workflow(gin:run-tracks)"] } }
```

Needed with `--permissions allowlist` (`--permission-mode dontAsk`); not needed with `--permission-mode auto` in the session tested. The runner's `allowlist` mode needs this rule plus the rules for the tools the steps use (`Bash(gin *)`, `Bash(git *)`, `Bash(bd *)`, `Edit`, `Write`, `Agent`); only the `Workflow` rule was tested here.

## Environment variables of the parent session

The session sets `CLAUDECODE` and these `CLAUDE_CODE_*` variables: `CLAUDE_CODE_PERSONS_COREDUMP_FILTER`, `ENTRYPOINT`, `MESSAGING_SOCKET`, `MESSAGING_TOKEN`, `BRIDGE_SESSION_ID`, `EXECPATH`, `SESSION_ID`, `CHILD_SESSION`, `SESSION_ATTENDED`, `STARTER_READS_FOLDER_SETTINGS`, `CHILD_NOTES_DIR`.

All children ran with only `CLAUDECODE` removed and every other variable inherited, and all behaved as a fresh headless session: the child's own `CLAUDE_CODE_SESSION_ID` differed from the parent's (`b9d8fa83-...` against `d0858c31-...`), and the child set `CLAUDE_CODE_CHILD_SESSION=1` and `CLAUDE_CODE_SESSION_ATTENDED=0` itself. No other variable was seen to change the child, so Track 2 removes `CLAUDECODE` only. `CLAUDE_CODE_MESSAGING_SOCKET`, `MESSAGING_TOKEN`, and `BRIDGE_SESSION_ID` belong to the parent's session; a timer-started tick does not have them anyway, so removing them as well is harmless and keeps a tick started from a session equal to one started by the timer.
