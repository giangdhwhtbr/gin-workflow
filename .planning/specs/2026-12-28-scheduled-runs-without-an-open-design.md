# Scheduled runs without an open session

Epic: gin-workflow-schedule-runner
Kind: capability
Points: 13 (5 user stories: one tick command, a systemd user timer and its install, a status command, usage-limit waits, a run lock and a log per step, and a spike on an undocumented result of `claude -p`; same size as gin-workflow-execute-workflow = 13)
Status: draft for user review.

## Goal and scope

The queue keeps running with no session open and resumes after every usage-limit reset, spending no tokens while it waits.

Today the queue of `gin schedule` runs only inside an open Claude Code session: `/gin:schedule` starts it in the session and prints a `/goal` resume line to paste when the session stops (`plugins/gin-workflow/src/skills/schedule/SKILL.md:20-21`). The 2026-12-08 spec left a runner outside the session to this epic (`.planning/specs/2026-12-08-schedule-queue-design.md:28`). In-session automatic continue stops after three continuations and is off when `autoContinueAtUsageLimit` is `false` (same spec, line 14 and 180), and the manual run of that epic never reached a usage limit (`.planning/knowledge/schedule-queue.md`, row "The run continues after a usage-limit reset": not run).

This epic adds a thin runner, in line with `.planning/knowledge/retire-orchestrator.md` (gin runs every stage in the session's own harness and keeps no worker processes of its own): a timer calls `gin schedule tick`, which reads files and the tracker, and starts one headless `claude -p` step only when the queue has work and no usage limit is pending.

In scope:

- A spike, first in the plan, on how `claude -p` reports a usage-limit stop and how it resumes.
- `gin schedule tick`: one decision and at most one step per call.
- A usage-limit wait: the tick records `resets_at` and starts nothing until then.
- One run at a time per repository, and a log per step.
- Headless permissions: `--permission-mode auto --permission-prompts none`, or an allowlist.
- `gin schedule install`: a systemd user timer on Linux, and the printed manual command elsewhere.
- `gin schedule status`: the runner state in one place.

Out of scope:

- Pull requests, CI, and escalation after a step (`gin-workflow-schedule-pr`, which extends `gin schedule status`).
- Cloud scheduled tasks: they have no local Beads.
- Installing a scheduler on Windows or macOS beyond a printed manual command.
- Notifications.
- A change to how `gin schedule` sorts, queues, or orders items (`workflow_core/schedule.py`), or to the in-session run of `/gin:schedule`.
- A config schema change: the runner keeps its options in the flags of the installed unit (`migrations.CURRENT_VERSION = "2.11"`, `plugins/gin-workflow/src/scripts/workflow_core/migrations.py:17`, stays).

## Requirements

### Spike

The first track answers these questions on the installed Claude Code and writes the answers into `.planning/knowledge/schedule-runner.md` before any other track starts:

1. Which line of `claude -p --output-format stream-json --verbose` reports a stop on the usage limit, with which reset time, and the exit code of the process. Claude Code 2.1.358 carries a `rate_limit_event` message with `rate_limit_info` (`status` `rejected` at the limit, `resetsAt` in unix seconds), and a retry wait with `rate_limit_type` and `resets_at`, of at most six hours per wait (strings in the binary at `~/.local/share/claude/versions/2.1.358`). None of it is in the public docs.
2. Whether `--settings '{"autoContinueAtUsageLimit": false}'` makes `claude -p` exit at the limit instead of waiting in the process. The key is read from `--settings` (2026-12-08 spec, line 91).
3. Whether `claude -p --resume <session_id> "<prompt>"` continues the stopped work after the reset.
4. Whether `/gin:execute --scheduled <workflow_id>` loads in `-p`, and whether the `gin:run-tracks` workflow launch, which asked once in an interactive auto-mode session (`.planning/knowledge/schedule-queue.md`, row "The first gin:run-tracks launch is the only permission prompt"), is denied under `--permission-prompts none`, and which allow rule lets it run.

A usage limit cannot be reached on demand. The spike records a live stop when it meets one, and otherwise builds its test fixtures from the message shapes of question 1; the parser of the runner accepts both. An answer that contradicts a decision below goes back to the user before the next track.

### Tick

`gin schedule tick [--repository PATH] [--permissions auto|allowlist]` runs from the main checkout (`checkout.main_checkout`, `plugins/gin-workflow/src/scripts/workflow_core/checkout.py:11`) and does exactly one of these, in this order, printing one line:

1. `skipped: a run is in progress` when another tick of the same repository holds the run lock.
2. `waiting: usage limit until <ISO time>` when the recorded `resets_at` is in the future. It reads no tracker and starts no process.
3. Runs `gin schedule remove` for each item of `finished` in `gin schedule show` (`schedule.show`, `plugins/gin-workflow/src/scripts/workflow_core/schedule.py:312-321`), and prints `removed <id>` for each.
4. `idle: nothing to run` when `order` is empty. It starts no process.
5. Starts one step for the first item of `order`, waits for it, records the outcome, and prints `step <item>: <outcome> (log <path>)`.

A step is one `claude -p` process for one queued item, with the prompt `/gin:execute --scheduled <workflow_id>`, the flags of the chosen permissions, `--output-format stream-json --verbose`, and `--settings '{"autoContinueAtUsageLimit": false}'`. Its working directory is the main checkout. The `scheduled.md` page of the execute skill chooses the workspace of the item, as in a session (`plugins/gin-workflow/src/skills/execute/scheduled.md`).

After the step the tick reads `gin schedule show` again and records one outcome:

- `finished` or `blocked`: the item left `order`.
- `usage_limit`: the stream reported a stop on the usage limit. The tick records `resets_at` and the session id of the step.
- `failed`: the item is still in `order` and no usage limit was reported: a non-zero exit, a crash, or the step timeout.

Two `failed` steps in a row on the same item make the tick run `gin schedule block <item> --cause "runner: <outcome detail>; see <log>"`, so a broken item does not spend tokens on every tick.

Exit codes follow `gin schedule`: 0 for every line above, including a blocked or failed item; 1 when the tracker or the `claude` executable cannot be used; 2 for usage. A repository on the markdown task backend exits 1 with `error: the schedule needs Beads`, as every subcommand does today (`plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py:192`).

### Usage-limit wait and resume

- `resets_at` comes from the stream of the step. Without a reset time the tick waits 60 minutes and records `resets_source: fallback`.
- A tick before `resets_at` reads only the runner state file (step 2 above): no tracker call, no process, no tokens.
- The first step after `resets_at` resumes the stopped session with `claude -p --resume <session_id>` and a prompt to continue `/gin:execute --scheduled <workflow_id>`. When the session id is missing, the item is no longer first in `order`, or the resume exits before any assistant turn, the tick starts a fresh step for the first item instead.

### Run lock, state, and logs

- One run at a time per repository: the tick takes an exclusive lock on `.agent-workflow/runtime/schedule/run.lock` of the main checkout without waiting. `locking.file_lock` waits up to 60 s and then raises `TimeoutError` (`plugins/gin-workflow/src/scripts/workflow_core/locking.py:11,53-63`); the tick needs a variant that does not wait.
- The runner state is `.agent-workflow/runtime/schedule/state.json`: `resets_at`, `resets_source`, the session to resume, the count of failed steps per item, and the last step (item, start, end, exit code, outcome, log). The `runtime/` folder is ignored by git (`.agent-workflow/.gitignore:4`).
- Each step writes one log, `.agent-workflow/runtime/schedule/logs/<UTC yyyymmddTHHMMSSZ>-<item>.log`: the command line without the prompt text, the stream-json output, and stderr. The tick keeps the 50 newest logs.
- A step that runs longer than 4 hours is stopped and recorded as `failed` with detail `timeout`.

### Permissions

- `--permissions auto` (the default): the step runs with `--permission-mode auto --permission-prompts none`. Both flags exist in Claude Code 2.1.358 (`claude --help`: `--permission-mode` choices `acceptEdits`, `auto`, `bypassPermissions`, `manual`, `dontAsk`, `plan`; `--permission-prompts none` denies anything that would prompt).
- `--permissions allowlist`: the step runs with `--permission-mode dontAsk --permission-prompts none`, so only the allow rules of the user and project settings apply.
- `bypassPermissions` and `--dangerously-skip-permissions` are never used.
- A denied tool call ends the item as the execute skill already handles it: blocked with a cause.

### Install

`gin schedule install [--every MINUTES] [--permissions auto|allowlist] [--remove] [--repository PATH]`:

- On Linux with a systemd user manager (`systemctl --user` answers), it writes `gin-schedule-<repo name>-<8 hex of the main checkout path>.service` and `.timer` under `~/.config/systemd/user/`, runs `systemctl --user daemon-reload` and `systemctl --user enable --now <name>.timer`, and prints the unit name and the interval. The service runs `<absolute gin path> schedule tick --repository <main checkout> --permissions <value>` with the `PATH` of the install call, because a user unit does not read the shell profile and `claude` and `bd` are often in `~/.local/bin` (`plugins/gin-workflow/src/scripts/workflow_core/executable_resolver.py:14-24`).
- It prints that the timer runs only while the user is logged in unless `loginctl enable-linger <user>` is set, when linger is off.
- `--every` defaults to 15 minutes, with a minimum of 5.
- A second install for the same repository replaces its units. `--remove` disables and deletes them.
- On macOS, on Windows, and on Linux without a systemd user manager, it writes nothing and prints the manual command: a `crontab` line on macOS and Linux, a `schtasks /Create` line on Windows, each calling the same `gin schedule tick` command. It exits 0.

### Status

`gin schedule status [--format text|json] [--repository PATH]` prints, without changing anything: whether a timer is installed for the repository and its interval, whether a run holds the lock, `resets_at` and its source, the last step, and its log path. With `--format json` the keys are `timer`, `running`, `resets_at`, `resets_source`, and `last_step`; keys are only ever added (`gin-workflow-schedule-pr` adds escalations).

## User Stories

### US-1: Run the queue with no session open
As the maintainer, I want the queued items to run while no Claude Code session is open, so that a night's queue moves without me.

Acceptance criteria:
- With two queued items and no session open, two ticks run one step each, and each step's item ends finished or blocked.
- A tick with an empty `order` prints `idle: nothing to run` and starts no `claude` process.
- A tick removes each finished item from the queue and prints `removed <id>`.
- An item whose two steps in a row fail without leaving `order` is labelled `schedule:blocked` with a cause that names the log.
- The main checkout stays on its base branch after the steps.

### US-2: Wait out a usage limit without spending tokens
As the maintainer, I want the run to stop at a usage limit and resume after the reset, so that the queue finishes without paying for idle waiting.

Acceptance criteria:
- A step whose stream reports a usage-limit stop records `resets_at` in the state file, and the tick prints `step <item>: usage_limit`.
- A tick before `resets_at` prints `waiting: usage limit until <time>`, makes no tracker call, and starts no process.
- The first tick after `resets_at` resumes the stopped session of that item with `--resume`.
- A stop without a reset time makes the ticks wait 60 minutes.
- A step never waits for the reset inside its own process.

### US-3: Install the timer once
As the maintainer, I want one command to install the scheduled run, so that I do not write units or cron lines by hand.

Acceptance criteria:
- On Linux with systemd, `gin schedule install` writes the service and timer under `~/.config/systemd/user/`, enables the timer, and `systemctl --user list-timers` lists it.
- The installed service runs `gin schedule tick` for the main checkout with the `PATH` of the install call.
- `gin schedule install --every 30` makes the timer fire every 30 minutes; `--every 2` is refused with exit 2.
- `gin schedule install --remove` leaves no unit of that repository behind.
- On macOS and Windows the command writes no file, prints a `crontab` or `schtasks` line, and exits 0.
- With linger off, the output says the timer runs only while the user is logged in and names `loginctl enable-linger`.

### US-4: One run at a time, with a log for each step
As the maintainer, I want only one run per repository and a log for every step, so that runs never collide and I can see what a step did.

Acceptance criteria:
- A tick started while another holds the lock prints `skipped: a run is in progress` and exits 0 at once.
- Ticks of two different repositories run at the same time.
- Each step leaves one log under `.agent-workflow/runtime/schedule/logs/` that holds its stream-json output and stderr.
- After 51 steps, 50 logs remain.
- A step that runs past 4 hours is stopped and recorded as `failed` with detail `timeout`.

### US-5: Run headless within chosen permissions
As the maintainer, I want headless steps to run within the permissions I chose, so that no step waits on a prompt nobody answers.

Acceptance criteria:
- With the default, the step command holds `--permission-mode auto --permission-prompts none`.
- With `--permissions allowlist`, it holds `--permission-mode dontAsk --permission-prompts none`.
- No step command holds `bypassPermissions` or `--dangerously-skip-permissions`.
- A step whose tool call is denied leaves its item blocked with a cause, and the next tick goes on with the next item.
- `gin schedule status` shows the timer, the lock, `resets_at`, and the last step with its log path.

## Questions for the user

No answer is confirmed yet. The requirements above follow the recommended option of each question; an answer that picks another option changes the named section.

- Q1: How much does one step run? Recommended: one queued item per step, so each item starts with a fresh context and has its own log. Other: one step runs the whole `order`, as `/gin:schedule` does in a session. (Tick)
- Q2: How does the first step after a usage-limit reset go on? Recommended: resume the stopped session with `--resume`, else a fresh step. Other: always a fresh `/gin:execute --scheduled` step, because execute reads its state from Beads and git. (Usage-limit wait and resume)
- Q3: Which headless permissions by default? Recommended: `auto` with `--permission-prompts none`, and an allowlist with `--permissions allowlist`. Others: allowlist only; `auto` only. (Permissions)
- Q4: Is `gin schedule status` part of this epic? Recommended: yes, and `gin-workflow-schedule-pr` extends it. Other: no command; the user reads the state file and the logs. (Status, US-5)

## Assumptions

- The tick passes `--settings '{"autoContinueAtUsageLimit": false}'` so that a step exits at the limit and the timer, not the process, waits. The spike confirms it.
- Without a reset time in the stream, the wait is 60 minutes.
- The default interval is 15 minutes, with a minimum of 5.
- A step stops after 4 hours.
- Two failed steps in a row on one item block it.
- The tick keeps the 50 newest logs.
- The tick removes finished items itself, with no tokens, instead of step 8 of `scheduled.md`.
- Options live in the flags of the installed unit, so the config schema does not change.
- Linux without a systemd user manager (for example WSL without systemd) gets the printed `crontab` line, like macOS.
- The step uses the model and effort of the user's Claude Code settings; the runner passes neither.

## Errors and compatibility

- New subcommands `tick`, `install`, and `status` of `gin schedule`. `list`, `add`, `remove`, `block`, `show`, and `goal`, their output, and their JSON keys do not change.
- `/gin:schedule` and the in-session run do not change; the runner is an extra way to run the same queue.
- `claude` not found: the tick exits 1 with `error: claude not found` and records nothing.
- An unreadable state file is reported and replaced by an empty state, so one bad file does not stop the queue for good.
- A usage-limit message whose shape the parser does not know reads as `failed`, and two of them block the item with the log path. This is the fallback if a later Claude Code changes the undocumented shape.
- Team mode: the tick needs the member identity like every subcommand (`schedule_cli._member`), and the execute skill pushes lane branches as it does in a session.
- Windows: `tick` and `status` work wherever `gin schedule` works; only `install` prints instead of writing.

## Testing

- The spike's answers and fixtures in `.planning/knowledge/schedule-runner.md`, with the Claude Code version they were taken on.
- Unit tests in `tests/workflow_core/test_schedule_runner.py`: each tick decision, outcome recording, the failure count, the usage-limit parser on the fixtures (`rate_limit_event` with `rejected`, a retry wait, a result without a reset time, an unknown shape), resume against fresh, log pruning, and the step timeout, with a fake `claude` executable.
- Lock tests: a second tick on the same repository skips at once; ticks on two repositories both run.
- Install tests with a fake `systemctl` and a temporary `HOME`: unit text, interval, replace, remove, linger hint, and the printed lines for macOS, Windows, and Linux without systemd.
- CLI tests in `tests/workflow_core/test_schedule_cli.py` for `tick`, `install`, and `status`, including the markdown backend refusal.
- A manual run, last in the plan: install the timer in this repository, queue a small orchestrated epic and one standalone bead, close every session, and check US-1 and US-4 from the logs and `gin schedule status`; check US-2 when the run reaches a usage limit. The plan records the results; a failure opens a bead.
- `gin docs check` passes. `docs/reference/cli.md` documents `tick`, `install`, and `status`; `docs/changelog.md` lists them.

## Open Technical Questions
