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
- First run (scratch repository without a harness in `.agent-workflow/config.yaml`): exit 0, `permission_denials` `[]`, ended with the item blocked in prose because `gin routes resolve` said `main harness unknown`. This is a setup fault of the scratch repository, not of `-p`. Lesson for the runner: a repository without `harness` and `routing.roles` blocks every item; `gin schedule tick` should say so in the cause. (The step did not call `gin schedule block`; it only reported in the final text, so the item stayed `in_progress` and left the queue. The tick records an unfinished item that left `order` as `blocked`. Such a step does not count toward the two failures that block an item.)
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

All children ran with only `CLAUDECODE` removed and every other variable inherited, and all behaved as a fresh headless session: the child's own `CLAUDE_CODE_SESSION_ID` differed from the parent's (`b9d8fa83-...` against `d0858c31-...`), and the child set `CLAUDE_CODE_CHILD_SESSION=1` and `CLAUDE_CODE_SESSION_ATTENDED=0` itself. No other variable was seen to change the child, so only `CLAUDECODE` has to go. The runner (`_DROPPED_ENV` in `schedule_runner.py`) also removes `CLAUDE_CODE_MESSAGING_SOCKET`, `CLAUDE_CODE_MESSAGING_TOKEN`, and `CLAUDE_CODE_BRIDGE_SESSION_ID`. These three belong to the parent's session, and a timer-started tick does not have them. Without them, a tick started from a session equals one started by the timer.

## Manual run

The timer ran one epic with no prompt and left the main checkout on `master`, but the tick recorded that finished epic as `blocked` (`gin-workflow-schedule-runner.5`). The standalone bead was run by a `gin schedule tick` typed by hand, not by the timer. No usage limit was reached, so US-2 was not run.

The run took place on 2027-01-01, and all times below are UTC. `gin` was built from `feat/scheduled-runs-without-an-open` at `80ba3c04`, with `master` merged in, and `claude` was 2.1.358. `gin schedule install` wrote the timer files at 10:17. The queue held two throwaway items, neither to be merged:
- `gin-workflow-bamk`: an epic with two serial tracks, on `feat/schedule-runner-smoke`.
- `gin-workflow-h00s`: a standalone bead, on `feat/gin-workflow-h00s`.

The run does not show that every session on the machine was closed. systemd started the first tick at 10:19:15. The maintainer's session in this repository had no transcript entry between its close and 10:24:57, and its new process started at 10:24:42. One other `claude` process in tmux, started on 2026-12-03, existed throughout. Transcripts of two other projects were written at 10:20:26 and 10:21:13.

| Check | Result | Output it rests on |
|---|---|---|
| US-1: each item ends finished or blocked, as it really ended | failed: `gin-workflow-schedule-runner.5` | The journal of the 10:19:15 tick reads `step gin-workflow-bamk: blocked (log .../20270101T101918Z-gin-workflow-bamk.log)`. `gin-workflow-bamk.1` (`20343286`) and `gin-workflow-bamk.2` (`4f9f0392`) are closed, and the step's final text says `implementation_complete`. `gin-workflow-h00s` closed at 10:22:42 with `c962e1c8`. |
| US-1: a tick removes a finished item and prints `removed <id>` | failed: `gin-workflow-schedule-runner.5` | Each step removed its own item with `gin schedule remove <id>`. No tick printed `removed`. |
| US-1: the main checkout stays on `master` | passed | `git branch --show-current` printed `master` after the run. The main checkout's `HEAD` reflog has no entry after 06:49:11. |
| A timer tick with an empty queue starts no step | passed | The 10:36:15 tick printed `idle: nothing to run`, and `logs/` gained no file. |
| US-3: `systemctl --user list-timers` lists the timer | passed | It listed `gin-schedule-gin-workflow-a75b4f32.timer` with `NEXT` 10:36:03 and `LAST` 10:19:15. The second timer tick started at 10:36:15. |
| US-3: `--remove` leaves no unit | passed | `gin schedule install --remove` printed `removed gin-schedule-gin-workflow-a75b4f32.timer` and exited 0. Afterwards `~/.config/systemd/user`, `list-timers`, and `list-unit-files` held no `gin-schedule*` entry, and `gin schedule status` said `timer: none`. |
| US-4: one log per step | passed | Two steps left two logs, `20270101T101918Z-gin-workflow-bamk.log` and `20270101T102144Z-gin-workflow-h00s.log`. The second log has no `# stderr` line. |
| US-4: a tick during a step prints `skipped` | passed with a test process holding the lock; not seen during a real step | After the run, a separate process held `run.lock`. `gin schedule status` said `running: yes`. `gin schedule tick` printed `skipped: a run is in progress`, exited 0 in 0.25 s, and wrote no log. |
| US-5: `gin schedule status` shows the timer, the lock, and the last step with its log | passed | See the JSON below, taken at 10:25:16. Its `outcome` is the wrong value of `gin-workflow-schedule-runner.5`. |
| US-5: no step waited on a prompt | passed | Both step commands hold `--permission-mode auto --permission-prompts none`. Every `result` line has `permission_denials` `[]`. The `bamk` step took 104 s, and the `result` line of `h00s` has `duration_ms` 62222. |
| US-2: the run continues after a usage-limit reset | not run | No usage limit was reached, and every `rate_limit_event` has `status` `allowed`. Whether the process exits at a limit (Question 2) is still open. |

Output of `gin schedule status --format json`, with the log directory shortened to `...`:

```json
{"timer": {"unit": "gin-schedule-gin-workflow-a75b4f32.timer", "every_minutes": 15}, "running": false, "resets_at": null, "resets_source": null, "last_step": {"item": "gin-workflow-bamk", "started": "2027-01-01T10:19:18Z", "ended": "2027-01-01T10:21:02Z", "exit_code": 0, "outcome": "blocked", "detail": "exit 0", "log": ".../20270101T101918Z-gin-workflow-bamk.log"}}
```

### Cause of the wrong outcome

The step removes its finished item before the tick reads the queue again. Step 8 of `skills/execute/scheduled.md` tells the step to run `gin schedule remove <id>`. The tick then finds the item in neither `order` nor `finished`, and records `blocked`. The same removal is why no tick printed `removed <id>`.

### The hand-typed ticks

Two ticks ran one step each, one started by the timer and one typed by hand. The timer tick ended at 10:21:03. The output file of the hand-typed command was created at 10:21:43, and the `h00s` log is `20270101T102144Z-gin-workflow-h00s.log`. A second hand-typed tick at 10:23:01 printed `idle: nothing to run`. Neither met a held lock.

### Findings outside the checks

The tick that ran `gin-workflow-h00s` did not complete (`gin-workflow-schedule-runner.6`). Its log has no `# stderr` line, and `last_step` in `state.json` still names `gin-workflow-bamk`. An interrupt with Ctrl-C would explain this; that is an inference, which the maintainer has not confirmed.

A separate reproduction with a fake `claude` shows the effect of an interrupt. `SIGINT` made the tick exit with `KeyboardInterrupt`. The step stayed alive while `is_running` was `False`, and then finished on its own.

### Fixes before ship

Both bugs were fixed on `feat/scheduled-runs-without-an-open` after the manual run, and the timer run was not repeated.
- `gin-workflow-schedule-runner.5` (`3febab9b`, `b952130b`): an item that its own step removed from the queue is recorded as `finished`. A tick still prints no `removed <id>` for it.
- `gin-workflow-schedule-runner.6` (`8c63495b`): SIGINT, SIGTERM, or SIGHUP to the tick stops the step's process group before the lock is freed.

A later fix, `gin-workflow-sf5s`, covers an epic whose track read fails while it has an open child that is not a prep bead. `gin schedule show` lists it under `stale` with the error as its reason. A tick keeps it in the queue.

## Decisions and lessons

These hold for later changes to the runner.
- `locking.file_lock` reads its default timeout at call time, so `timeout=None` means `LOCK_TIMEOUT`. A default of `timeout=LOCK_TIMEOUT` is fixed at definition and breaks the tests that patch `locking.LOCK_TIMEOUT`.
- A `Selection` with an empty `open` does not prove that an epic is finished. `schedule_cli.snapshot` stores the same shape, with the error in `lane_problem`, when `execute.selection` raises. In team mode an epic with every track closed looks the same, so `schedule.is_finished` checks the children when the selection has an error.
- `_Interrupts` in `schedule_runner.py` holds a signal in a handler while `subprocess.Popen` runs. `pthread_sigmask` would not work: the child inherits the blocked mask and would not receive the later SIGTERM, while `exec` resets caught signals.
- SIGKILL of a tick still leaves its step running.

## References

- Code: `schedule_runner.py`, `schedule_install.py`, `schedule_cli.py`, and `locking.py` in `plugins/gin-workflow/src/scripts/workflow_core/`; tests in `tests/workflow_core/test_schedule_runner.py` and `test_schedule_install.py`
- Beads: `gin-workflow-schedule-runner.1` to `.6`, `gin-workflow-sf5s`
- The queue itself: `.planning/knowledge/schedule-queue.md`

## Scope

`gin schedule tick`, `install`, and `status` on Claude Code.
