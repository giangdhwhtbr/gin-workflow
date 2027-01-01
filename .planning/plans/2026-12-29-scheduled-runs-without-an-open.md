# Plan: Scheduled runs without an open session

Epic: gin-workflow-schedule-runner
Spec: `.planning/specs/2026-12-28-scheduled-runs-without-an-open-design.md`

## Objective

With no Claude Code session open, a systemd user timer calls `gin schedule tick`, which starts one headless `claude -p` step for the first queued item only when `gin schedule show` has work and no usage limit is pending. A step stopped by the usage limit records `resets_at`; every tick before it reads only the runner state file, and the first tick after it resumes the stopped session. `gin schedule install` writes the timer, and `gin schedule status` shows the timer, the lock, `resets_at`, and the last step with its log.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: the queue runs only inside an open session (`plugins/gin-workflow/src/skills/schedule/SKILL.md:10,17-18`); in-session automatic continue stops after three continuations, and a usage-limit resume was never observed (`.planning/knowledge/schedule-queue.md:25`).
- Success criteria: the acceptance criteria of US-1 to US-5 of the spec, each proven by a named test below or by the manual run of Track 4.
- Constraints: keep the runner thin (`.planning/knowledge/retire-orchestrator.md`: gin keeps no worker processes of its own; the tick is one short process per timer call). No config schema change (`plugins/gin-workflow/src/scripts/workflow_core/migrations.py:17`). `list`, `add`, `remove`, `block`, `show`, `goal`, their output and JSON keys, `workflow_core/schedule.py`, `/gin:schedule`, and `skills/execute/scheduled.md` do not change. Never `bypassPermissions` or `--dangerously-skip-permissions`.
- Non-goals: pull requests and escalation (`gin-workflow-schedule-pr`), cloud scheduled tasks, writing a scheduler on macOS or Windows, notifications.

## Approach Options
### Option 1: A tick module beside the schedule CLI
- Summary: a new `workflow_core/schedule_runner.py` holds the state file, the stream parser, the step command, and `tick`; a new `workflow_core/schedule_install.py` holds the unit text and the printed manual lines; `schedule_cli.py` only adds three subparsers and dispatches to them. The tick reads the queue in process through `schedule_cli.snapshot` and `schedule.show`, and removes and blocks through the existing `_remove` and `_block`.
- Pros: `schedule.py` stays pure and unchanged; the queue rules, the tracker calls, and the team-member check are those of the other subcommands; the runner is testable with a fake `claude` and a patched snapshot.
- Cons: two new modules.

### Option 2: The tick shells out to `gin schedule show --format json`
- Summary: the tick runs `gin schedule show`, `remove`, and `block` as subprocesses and parses their output.
- Pros: the tick depends only on the public CLI.
- Cons: three extra process starts and tracker reads per tick, a `gin` path to resolve inside `gin`, and the JSON parsed back into what `schedule.Show` already is.

### Recommended Approach
- Selected option: Option 1.
- Rationale: same behavior as the CLI with fewer processes and no second parse; the spec's "runs `gin schedule remove`" is met by the same function that prints `removed <id>`.

## Scope
- In scope: the spike and its knowledge record and fixtures; `locking.py` (a no-wait lock); `schedule_runner.py`; `schedule_install.py`; the `tick`, `install`, and `status` subcommands in `schedule_cli.py`; their tests; `docs/reference/cli.md`; the manual run.
- Out of scope: `docs/changelog.md` (written at release from closed epics, `docs/contributing.md:136`; see Notes); `skills/schedule/SKILL.md` and `skills/execute/scheduled.md`, whose text stays true.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: The spike must answer before any other track starts, Track 3 edits schedule_cli.py and cli.md after Track 2, and Track 4 is a manual run behind a human gate, so no two tracks can run together.
```

## Tasks
### Track 1: Spike on how `claude -p` reports a usage limit and resumes
- **Dependencies**: none
- **Files**:
  - Create `.planning/knowledge/schedule-runner.md` (spike answers, Claude Code version, the lines each answer rests on)
  - Create `tests/fixtures/schedule_runner/rate_limit_rejected.jsonl` (a `rate_limit_event` with `rate_limit_info.status` `rejected` and `resetsAt`)
  - Create `tests/fixtures/schedule_runner/retry_wait.jsonl` (a retry wait with `rate_limit_type` and `resets_at`)
  - Create `tests/fixtures/schedule_runner/limit_without_reset.jsonl` (a usage-limit stop with no reset time)
  - Create `tests/fixtures/schedule_runner/unknown_shape.jsonl` (a limit-like message of a shape the parser must not accept)
  - Create `tests/fixtures/schedule_runner/finished.jsonl` (a normal run: `system` init with `session_id`, one `assistant` turn, a `result`)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded research with four fixed questions; it runs commands and records their output, with no design judgement beyond the spec.
- **Acceptance criteria**: the knowledge record answers questions 1 to 4 of the spec's Spike section, each with the command run, its output (trimmed), the exit code, and the Claude Code version (`claude --version`); each fixture is valid JSON Lines taken from a real stream or built from the message shapes of question 1, and the record says which; an answer that contradicts a decision of this plan is listed first under `Contradicts the plan`, and the track ends `needs_clarification` instead of closing; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Run every `claude -p` of the spike in a scratch repository under the session's scratchpad with its own `bd init` and `gin setup`, never against this repository's queue. Use the cheapest prompt that answers the question (for questions 1 to 3, a one-turn prompt; for question 4, one standalone bead queued in the scratch repository).
  - Run each child with `CLAUDECODE` removed from its environment (`env -u CLAUDECODE claude -p ...`), because the session sets it (`env` in a Claude Code session lists `CLAUDECODE` and `CLAUDE_CODE_*` variables). Record whether any other `CLAUDE_CODE_*` variable of the parent session changes the child, so Track 2 removes exactly those.
  - Question 1 also records where the `session_id` appears (expected: the first `system` message of subtype `init`) and what marks an assistant turn (expected: a line with `type` `assistant`).
  - A usage limit cannot be reached on demand: record a live stop only if one happens, else build `rate_limit_rejected.jsonl`, `retry_wait.jsonl`, and `limit_without_reset.jsonl` from the shapes found with `LC_ALL=C grep -a -o` in `~/.local/share/claude/versions/<version>`, and say so in the record.
  - Question 4 records the allow rule that lets the `gin:run-tracks` workflow launch run under `--permission-prompts none`, in the form a user or project `settings.json` takes, or that none is needed.
- **Interfaces**: none; the fixtures are the contract Track 2 parses.
- **Tests**: none; the record and the fixtures are the evidence.

### Track 2: `gin schedule tick`
- **Dependencies**: Track 1
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/locking.py:16-64` (`timeout` keyword; `0` fails at once)
  - Create `plugins/gin-workflow/src/scripts/workflow_core/schedule_runner.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py:135-149,190-234` (`tick` subparser and dispatch before the snapshot)
  - Modify `docs/reference/cli.md:572-603` (`tick` in the usage block and its paragraph; exit codes)
  - Test `tests/workflow_core/test_locking.py`
  - Test `tests/workflow_core/test_schedule_runner.py`
  - Test `tests/workflow_core/test_schedule_cli.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** a cross-process lock, a child process with a timeout and process-group kill, an undocumented stream format, a resume fallback chain, and a persistent state machine with many edge cases.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_locking.py tests/workflow_core/test_schedule_runner.py tests/workflow_core/test_schedule.py tests/workflow_core/test_schedule_cli.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/test_no_direct_bd.py` passes; `gin docs check` passes; no existing assertion of `test_schedule.py`, `test_schedule_cli.py`, or `test_locking.py` changes; `grep -rn "bypassPermissions\|dangerously-skip-permissions" plugins/gin-workflow/src/scripts/workflow_core/schedule_runner.py` finds nothing; review approved.
- **Estimated complexity**: high
- **Decisions**:
  - Q1 of the spec (confirmed with the spec, `requirement.confirmed` of 2026-12-28): one queued item per step. Q2 (confirmed): resume the stopped session with `--resume`, else a fresh step. Q3 (confirmed): `--permissions auto` by default, `allowlist` opt-in.
  - One run at a time without waiting (confirmed answer plan-1): add a `timeout` keyword to `locking.file_lock(path, *, exclusive=True, timeout=LOCK_TIMEOUT)`; the deadline uses `timeout`, and with `timeout=0` the first contention raises `TimeoutError` without sleeping. Today the deadline is the constant `LOCK_TIMEOUT` (`plugins/gin-workflow/src/scripts/workflow_core/locking.py:11,53-63`). Every existing caller keeps the default. No second lock function.
  - Paths, all under `checkout.main_checkout(root)`: `.agent-workflow/runtime/schedule/run.lock`, `state.json`, and `logs/`. `runtime/` is ignored by git (`.agent-workflow/.gitignore:4`).
  - Tick order, one printed line each, exactly as the spec's Tick section: (0) backend check, `tasks.backend(root) != "beads"` raises `ScheduleError("the schedule needs Beads")`, as `_run` does at `schedule_cli.py:191-192`; (1) `file_lock(run.lock, timeout=0)`; on `TimeoutError` print `skipped: a run is in progress`, exit 0; (2) inside the lock, load the state; when `resets_at` is in the future print `waiting: usage limit until <resets_at ISO 8601 UTC>` and return 0 before any tracker call; (3) `schedule_cli.snapshot(root)` and `schedule.show`; call `schedule_cli._remove` for the ids of `finished` (it prints `removed <id>`); (4) empty `order`: `idle: nothing to run`; (5) one step for `order[0]`, then read the queue again and print `step <item>: <outcome> (log <path>)`. The tick holds the lock until it returns.
  - The tick calls `snapshot` only from step 3 on, so the team-member check of `schedule_cli._member` applies as in every subcommand and a waiting tick makes no tracker call.
  - `claude` is resolved with `executable_resolver.resolve_harness_executable("claude", "claude")` just before step 5; `None` raises `ScheduleError("claude not found")` (exit 1) and writes nothing to the state.
  - Step command, in this order: `<claude> -p <prompt> --output-format stream-json --verbose --settings '{"autoContinueAtUsageLimit": false}'` plus `--permission-mode auto --permission-prompts none` (`auto`) or `--permission-mode dontAsk --permission-prompts none` (`allowlist`), plus `--resume <session_id>` on a resume. No `--model` or `--effort`. The prompt is `/gin:execute --scheduled <workflow_id>`, with the item id when `workflow_id` is `None`; the resume prompt is `Continue /gin:execute --scheduled <workflow_id> from where it stopped.`
  - The step runs with `cwd` the main checkout, stdin `DEVNULL`, stdout and stderr to the log, and an environment without `CLAUDECODE` and the variables Track 1 names. On POSIX it starts with `start_new_session=True`, and the timeout kills the process group with `SIGTERM`, then `SIGKILL` after 10 s; on Windows `Popen.kill()`. `STEP_TIMEOUT_SECONDS = 4 * 3600`, patched in tests.
  - Log name `logs/<UTC yyyymmddTHHMMSSZ>-<item>.log`. First line: `# ` and the command with the prompt replaced by `<prompt>`; then the stream-json lines; stderr follows under a `# stderr` line (stderr is captured to a temporary file and appended after exit). After writing, keep the 50 newest logs by name and delete the rest.
  - `parse_stream` reads the log's stream lines and accepts the shapes of the Track 1 fixtures: a `rate_limit_event` whose `rate_limit_info.status` is `rejected` (reset from `resetsAt`, unix seconds), and the retry wait with `rate_limit_type` and `resets_at`; a stop Track 1 records without a reset time gives `usage_limit` with `resets_at` `None`. Any other line, including `unknown_shape.jsonl`, is not a usage limit. Malformed JSON lines are skipped.
  - Outcome after the step, from the second `schedule.show`: item not in `order` gives `finished` when it is in `finished`, else `blocked`; item still in `order` gives `usage_limit` when the stream reported one, else `failed` with detail `exit <code>`, `timeout`, or `crash: <exception class>`. A usage limit wins over the item leaving `order`: when the stream reported one and the item left, the outcome is the item's own (`finished` or `blocked`) and `resets_at` is still recorded.
  - On `usage_limit` the state gets `resets_at` (stream time, else now + 60 minutes with `resets_source: "fallback"`, else `"stream"`), and `resume: {"item", "workflow_id", "session_id"}`.
  - A tick at or after `resets_at` clears `resets_at` and `resets_source`. When `resume` is set, its item is still `order[0]`, and it has a `session_id`, step 5 runs the resume command; when that step's stream has no `assistant` line, the same tick starts a fresh step for `order[0]` and the printed line and the last step are those of the fresh step (both logs are kept). `resume` is cleared after any step.
  - `failures` counts `failed` outcomes per item id; any other outcome of that item resets its count to 0, except `usage_limit`, which leaves it. At 2 the tick calls `schedule_cli._block(root, shot, item, "runner: <detail>; see <log path>")`, resets the count, and the printed outcome stays `failed`. `_block` prints `blocked <item>` (`plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py:171-177`); that line comes before the `step` line and is kept.
  - State file: JSON `{"resets_at": str|null, "resets_source": "stream"|"fallback"|null, "resume": object|null, "failures": {item: int}, "last_step": {"item", "started", "ended", "exit_code", "outcome", "detail", "log"}|null}`, times ISO 8601 UTC. Written to a temporary file in the same folder and `os.replace`d. An unreadable or invalid file prints `warning: runner state unreadable, starting empty: <path>` on stderr and is replaced by the empty state.
  - Exit codes: 0 for every printed line, including a failed or blocked item; 1 for `ScheduleError` and `tasks.ConfigValidationError`, through the existing `main`; 2 for usage.
  - `schedule_cli` imports `schedule_runner` inside the `tick` branch, because `schedule_runner` imports `schedule_cli`. `tick`, `install`, and `status` dispatch before the snapshot of `_run`.
  - `cli.md`: add `gin schedule tick [--permissions auto|allowlist] [--repository PATH]` to the usage block; one paragraph with the five lines in order, the step command and both permission sets, the usage-limit wait and resume, the lock, the state file, the logs and the 50-log limit, the 4-hour timeout, and the block after two failed steps; add `claude not found` to the exit-1 list.
- **Interfaces**:
  - `locking.file_lock(path: Path, *, exclusive: bool = True, timeout: float = LOCK_TIMEOUT) -> ContextManager[None]`
  - `schedule_runner.STEP_TIMEOUT_SECONDS: int = 14400`, `FALLBACK_WAIT = timedelta(minutes=60)`, `KEEP_LOGS = 50`, `FAILURES_TO_BLOCK = 2`
  - `schedule_runner.runtime_dir(root: Path) -> Path`: `<main checkout>/.agent-workflow/runtime/schedule`
  - `@dataclass(frozen=True) schedule_runner.StreamResult(session_id: str | None, assistant_turns: int, usage_limit: bool, resets_at: datetime | None)`
  - `schedule_runner.parse_stream(lines: Iterable[str]) -> StreamResult`
  - `schedule_runner.step_command(claude: str, permissions: str, prompt: str, resume: str | None = None) -> list[str]`
  - `schedule_runner.load_state(root: Path) -> dict[str, Any]`, `schedule_runner.save_state(root: Path, state: Mapping[str, Any]) -> None`
  - `schedule_runner.is_running(root: Path) -> bool`: tries `file_lock(run.lock, timeout=0)` and releases it
  - `schedule_runner.tick(root: Path, permissions: str = "auto") -> int`
  - `gin schedule tick [--permissions auto|allowlist] [--repository PATH]`
- **Tests**:
  - `test_locking.py`: `test_timeout_zero_fails_at_once_without_sleeping` (a held lock, `timeout=0`, `TimeoutError` and `time.sleep` never called).
  - `test_schedule_runner.py` (fake `claude`: a Python script in a temporary `bin` on `PATH` that prints a fixture named by an environment variable, records its argv and environment, and exits with a given code or sleeps; `schedule_cli.snapshot`, `_remove`, and `_block` patched with a scripted queue):
    - `test_parse_rate_limit_rejected`, `test_parse_retry_wait`, `test_parse_limit_without_reset`, `test_parse_unknown_shape_is_not_a_limit`, `test_parse_finished_reads_session_and_turns`, `test_parse_skips_malformed_lines`: one per Track 1 fixture.
    - `test_waiting_reads_no_tracker_and_starts_nothing` (US-2): future `resets_at`; the snapshot patch and the fake `claude` are never called; the line holds the ISO time.
    - `test_idle_starts_no_process` (US-1).
    - `test_finished_items_are_removed_and_printed` (US-1).
    - `test_one_step_per_tick_for_the_first_item` (US-1): two queued items, two ticks, one fake `claude` call each, in order.
    - `test_step_command_auto_and_allowlist` (US-5): the exact flags of each; neither holds `bypassPermissions` or `--dangerously-skip-permissions`; both hold `--settings` with `autoContinueAtUsageLimit` false and no `--model`.
    - `test_step_env_drops_claudecode`: the fake sees no `CLAUDECODE`.
    - `test_usage_limit_records_resets_at_and_session` (US-2): from `rate_limit_rejected.jsonl`; `resets_source` `stream`.
    - `test_limit_without_reset_waits_60_minutes` (US-2): `resets_source` `fallback`.
    - `test_after_reset_resumes_the_session` (US-2): the next tick past `resets_at` passes `--resume <session_id>` and the resume prompt.
    - `test_resume_falls_back_to_a_fresh_step`: subtests for no session id, the item no longer first, and a resume stream with no `assistant` line; the last case keeps two logs.
    - `test_two_failures_block_the_item` (US-1): exit 1 twice; `_block` called with a cause holding `runner:` and the log path; a success in between resets the count; a usage limit leaves it.
    - `test_unknown_limit_shape_counts_as_failed`.
    - `test_timeout_kills_the_step` (US-4): `STEP_TIMEOUT_SECONDS` patched to 1, a sleeping fake; outcome `failed`, detail `timeout`, the process group gone.
    - `test_log_holds_command_stream_and_stderr` (US-4): no prompt text in the command line.
    - `test_51_steps_leave_50_logs` (US-4).
    - `test_unreadable_state_is_replaced`: invalid JSON gives the warning and a tick that proceeds.
    - `test_claude_not_found_exits_1_and_records_nothing`.
  - `test_schedule_runner.py`, lock: `test_second_tick_skips_at_once` (US-4: a held `run.lock` in a child process; output `skipped: a run is in progress`, exit 0, under 2 s) and `test_two_repositories_tick_together` (US-4: two repositories, both ticks reach step 4).
  - `test_schedule_cli.py`: `MarkdownBackend.test_tick_exits_1` (the existing refusal text); `OnBeads.test_tick_removes_and_idles` (a closed queued bead: `removed <id>`, then `idle: nothing to run`, with no fake `claude` call); `OnBeads.test_tick_runs_one_step_and_blocks_after_two_failures` (a standalone queued bead and a fake `claude` that exits 1: after two ticks the bead is labelled `schedule:blocked` and its notes name the log).

### Track 3: `gin schedule install` and `gin schedule status`
- **Dependencies**: Track 2 (both edit `schedule_cli.py` and `docs/reference/cli.md`; `status` reads the runner state)
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/schedule_install.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schedule_cli.py` (`install` and `status` subparsers and dispatch)
  - Modify `docs/reference/cli.md:572-603` (`install` and `status` in the usage block and their paragraphs)
  - Test `tests/workflow_core/test_schedule_install.py`
  - Test `tests/workflow_core/test_schedule_cli.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded file writing and text formatting with every unit line, name, and printed command fixed below; the external calls are faked in tests.
- **Acceptance criteria**: the tests below pass; `python3 -m pytest -n auto tests/workflow_core/test_schedule_install.py tests/workflow_core/test_schedule_runner.py tests/workflow_core/test_schedule_cli.py tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py tests/test_no_direct_bd.py` passes; `gin docs check` passes; review approved.
- **Estimated complexity**: medium
- **Decisions**:
  - Q4 of the spec (confirmed): `gin schedule status` is part of this epic; `gin-workflow-schedule-pr` only adds keys.
  - Both subcommands go through the backend check of Track 2 and never call the tracker.
  - Unit name: `gin-schedule-<name>-<hash>`, where `<name>` is the main checkout's folder name with each character outside `[A-Za-z0-9_-]` replaced by `-`, and `<hash>` is the first 8 hex digits of `sha256` of the main checkout's absolute path.
  - A systemd user manager is present when `sys.platform` starts with `linux` and `systemctl --user show-environment` exits 0.
  - `gin` is `shutil.which("gin")`, made absolute; `None` raises `ScheduleError("gin not found on PATH")`. `PATH` is `os.environ["PATH"]` of the install call.
  - Service text: `[Unit]` `Description=gin schedule tick for <checkout>`; `[Service]` `Type=oneshot`, `WorkingDirectory=<checkout>`, `Environment="PATH=<PATH>"`, `ExecStart=<gin> schedule tick --repository <checkout> --permissions <value>`. A `Type=oneshot` unit has no start timeout by default, so the tick's own 4-hour limit applies. Each `%` is written `%%`, and an argument with whitespace is wrapped in double quotes.
  - Timer text: `[Unit]` `Description=gin schedule tick every <N> minutes for <checkout>`; `[Timer]` `OnActiveSec=1min`, `OnUnitInactiveSec=<N>min`, `AccuracySec=1min`, `Unit=<name>.service`; `[Install]` `WantedBy=timers.target`. `OnUnitInactiveSec` counts from the end of the last tick, so a 4-hour step never overlaps the next.
  - Install: write both files under `~/.config/systemd/user/` (created when missing), then `systemctl --user daemon-reload` and `systemctl --user enable --now <name>.timer`; print `installed <name>.timer: every <N> minutes`. A second install overwrites both files and runs the same two commands. A failing `systemctl` call exits 1 with its stderr.
  - Linger: run `loginctl show-user <getpass.getuser()> -p Linger --value`; unless it prints `yes`, print `note: the timer runs only while you are logged in; run loginctl enable-linger <user> to keep it running`.
  - `--remove`: `systemctl --user disable --now <name>.timer` (its failure ignored), delete both files when present, `systemctl --user daemon-reload`, print `removed <name>.timer`. Without a systemd user manager, `--remove` prints the matching line to delete from crontab or the `schtasks /Delete /TN <name> /F` line.
  - `--every` is an integer from 5 up, default 15; a smaller value is an argparse error (exit 2). `--permissions` defaults to `auto`.
  - Without a systemd user manager nothing is written and the output is `manual: add this line with crontab -e:` and `*/<N> * * * * PATH='<PATH>' '<gin>' schedule tick --repository '<checkout>' --permissions <value>` on macOS and Linux, or `manual: run in a terminal:` and `schtasks /Create /SC MINUTE /MO <N> /TN <name> /TR "\"<gin>\" schedule tick --repository \"<checkout>\" --permissions <value>"` on Windows; exit 0.
  - Status: `timer` is `{"unit": "<name>.timer", "every_minutes": N}` read from the `OnUnitInactiveSec=` line of the installed timer file, else `null`; `running` is `schedule_runner.is_running(root)`; `resets_at`, `resets_source`, and `last_step` come from `schedule_runner.load_state(root)` unchanged. `--format json` prints exactly these five keys. Text prints one line each: `timer: <unit> every <N> minutes` or `timer: none`; `running: yes|no`; `usage limit: until <time> (<source>)` or `usage limit: none`; `last step: <item> <outcome> (<started>, log <path>)` or `last step: none`. Status changes nothing, also not an unreadable state file.
  - `cli.md`: add both lines to the usage block, one paragraph for `install` with the unit names, the `PATH` rule, the linger note, the manual lines, and `--remove`; one for `status` with its five JSON keys and that keys are only added.
- **Interfaces**:
  - `schedule_install.unit_name(checkout: Path) -> str`
  - `schedule_install.service_text(gin: str, checkout: Path, permissions: str, path_env: str) -> str`
  - `schedule_install.timer_text(name: str, checkout: Path, every: int) -> str`
  - `schedule_install.install(root: Path, every: int, permissions: str, remove: bool = False) -> int`
  - `schedule_install.installed_timer(root: Path) -> dict[str, Any] | None`
  - `gin schedule install [--every MINUTES] [--permissions auto|allowlist] [--remove] [--repository PATH]`
  - `gin schedule status [--format text|json] [--repository PATH]`
- **Tests** (fake `systemctl` and `loginctl` scripts on `PATH` that record their argv; a temporary `HOME`; `sys.platform` patched):
  - `test_schedule_install.py`:
    - `test_unit_name_is_stable_and_safe`: two checkouts with the same folder name get different names; a space becomes `-`.
    - `test_install_writes_service_and_timer` (US-3): exact unit text, the absolute `gin`, the install `PATH`, `daemon-reload` then `enable --now`.
    - `test_every_sets_the_interval` (US-3): `--every 30` gives `OnUnitInactiveSec=30min`.
    - `test_every_below_5_is_a_usage_error` (US-3): exit 2.
    - `test_second_install_replaces_the_units`.
    - `test_remove_leaves_no_unit` (US-3).
    - `test_linger_off_prints_the_hint` (US-3) and `test_linger_on_prints_no_hint`.
    - `test_macos_prints_a_crontab_line_and_writes_nothing` (US-3), `test_windows_prints_a_schtasks_line` (US-3), `test_linux_without_systemd_prints_a_crontab_line`: no file under `HOME`, exit 0.
    - `test_percent_and_spaces_are_escaped`.
  - `test_schedule_cli.py`:
    - `MarkdownBackend.test_install_and_status_exit_1`.
    - `test_status_json_keys` (US-5): exactly `timer`, `running`, `resets_at`, `resets_source`, `last_step`; with a state file and an installed timer file, the values match.
    - `test_status_text_lines` (US-5) and `test_status_changes_nothing`: the state file and the folder are unchanged after the call.
    - `test_status_reports_a_held_lock`: `running` true while a child process holds `run.lock`.

### Track 4: Manual run without a session
- **Dependencies**: Track 3
- **Files**:
  - Modify `.planning/knowledge/schedule-runner.md` (a `Manual run` section with one row per check)
  - Modify `.planning/plans/2026-12-29-scheduled-runs-without-an-open.md` (the result of each check under Validation)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** a person runs the timer; the agent records what the logs and `gin schedule status` show.
- **Human gate**: a person installs the gin build of this branch, runs `gin schedule install` in the main checkout of this repository, queues the items, closes every Claude Code session, and comes back after the queue is empty or a day has passed.
- **Acceptance criteria**: the knowledge record holds the result of each check below with the output it rests on (log lines, `gin schedule status --format json`, `systemctl --user list-timers`, `git -C <checkout> branch --show-current`); each failed check has a bead; the Validation boxes of this plan show each result.
- **Estimated complexity**: low
- **Decisions**:
  - The queue: one small orchestrated epic and one standalone bead, both throwaway and never merged, as in `.planning/knowledge/schedule-queue.md`.
  - Checks: US-1 (each item ends finished or blocked; a finished item is removed by a tick; the main checkout stays on `master`); US-3 (`systemctl --user list-timers` lists the timer; `--remove` leaves no unit); US-4 (one log per step; a tick during a step prints `skipped`); US-5 (`gin schedule status` shows the timer, the lock, and the last step with its log; no step prompt waited); US-2 when a usage limit is reached, else recorded as `not run` with the reason.
  - A failed check opens a bug bead under the epic and is recorded; it does not reopen Tracks 1 to 3.
- **Interfaces**: none.
- **Tests**: none; the record is the evidence.

## Integration
- **Branch**: feat/scheduled-runs-without-an-open
- **Merge strategy**: sequential

## Validation
- [ ] `python3 -m pytest -n auto` passes. Not run on the merged branch; 180 tests of the schedule, locking, docs, token budget, and sweep files passed at `80ba3c04`.
- [x] `gin docs check` passes. `gin docs check docs/reference/cli.md` printed `ok` at `80ba3c04`.
- [x] Track 1: the spike record answers questions 1 to 4 with the Claude Code version.
- [x] Track 4: each manual check has its result and output in `.planning/knowledge/schedule-runner.md`.
  - US-1, each item ends finished or blocked as it really ended: failed (`gin-workflow-schedule-runner.5`).
  - US-1, a tick removes a finished item: failed (`gin-workflow-schedule-runner.5`).
  - US-1, the main checkout stays on `master`: passed.
  - A timer tick with an empty queue starts no step: passed.
  - US-3, the timer is listed and `--remove` leaves no unit: passed.
  - US-4, one log per step: passed.
  - US-4, a tick during a step prints `skipped`: passed with a test process holding the lock; not seen during a real step.
  - US-5, `gin schedule status` and no step waiting on a prompt: passed.
  - US-2: not run, because no usage limit was reached.
  - Outside the checks: an interrupted tick leaves its step running (`gin-workflow-schedule-runner.6`).

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
- Changelog: `docs/contributing.md:136` writes the section of a release at release time from the epics closed since the last tag, so no track edits `docs/changelog.md`, although the spec's Testing section names it. The close reason of this epic must name `gin schedule tick`, `install`, and `status`, the usage-limit wait, and the headless permission flags.
- An answer of the spike that contradicts a decision of Track 2 or 3 goes back to the user before Track 2 starts (spec, Spike section).
