# Plan: Team onboarding in one command

Epic: gin-workflow-team-onboarding
Spec: `.planning/specs/2026-12-28-team-onboarding-in-one-command-design.md`

## Objective

A new team member gets from a fresh machine to a working team repository with one script and one command, and is told only what a person must do. `gin team join` runs every member step it can and prints only the steps left; `/gin:team-setup` calls it; `gin team init` writes the `.claude/settings.json` entry that registers the marketplace and enables `gin`; `gin setup doctor` fails the team checks for an old `bd` or a Dolt server remote that does not answer; `scripts/bootstrap/gin-team.ps1` installs the prerequisites and the plugin on Windows; the team guide documents managed settings for an organization.

**Global constraints** (from the spec and the code):

- Code lives under `plugins/gin-workflow/src/scripts/workflow_core/`; the spec's short paths (`workflow_core/team_init.py`) mean that folder.
- Join never writes a tracked file, never replaces or deletes a Beads store, and never runs a login.
- `bd` `MIN_BD` is `1.3.4` (`executables.py:17`). Verified on 2026-12-29 with bd 1.3.4 (7ef2fd05e): `bd init --remote file://<remote> --non-interactive --skip-agents` in a fresh git repository cloned the remote's issues with the remote's prefix (`zz-11p`), set `origin` to the remote, and left `git status --porcelain` empty; `bd init` sets `core.hooksPath` to `<repo>/.beads/hooks`, which is why the hook step runs after the Beads step; `bd dolt remote list --json` prints `[{"name": "origin", "url": ...}]`; `bd dolt status` prints `Dolt engine: embedded (in-process, no server)` without a `dolt` binary.
- `pwsh` and `powershell` are not installed on this machine (`which pwsh powershell`: not found), so `scripts/bootstrap/gin-team.ps1` and `tests/bootstrap_smoke_test.ps1` are checked by the `windows` job of `.github/workflows/test.yml` (it has `workflow_dispatch`, `test.yml:4-7`), started by hand on the feature branch before ship.
- No config key or schema changes.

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
- Problem statement: a member follows five manual steps (`skills/team-setup/SKILL.md:25-30`, `docs/guides/team.md:78-82`); `install.sh` and `install.ps1` install no prerequisite (`install.ps1:1-13` takes only platform and plugin options); the Windows guide has the member put `bd` and `dolt` on `PATH` by hand (`docs/guides/windows.md:86`); `gin team init` writes no Claude Code settings (`team_init.py:119-164`); the doctor probes the Beads remote only for `git+` (`team_init.py:288-295`) and reports an old `bd` only in the executables section (`executables.py:126-131`, `setup_service.py:524`), so `checks.team` stays true (`setup_service.py:649`).
- Success criteria: the acceptance criteria of US-1 to US-6 of the spec; `python3 -m pytest -n auto` and `gin docs check` pass; the `windows` job of `test.yml` passes with the bootstrap smoke test under PowerShell 7 and Windows PowerShell 5.1; the manual check of the Validation section passes on a clean Windows VM.
- Constraints: as in Global constraints.
- Non-goals: logins and credentials; the lead's choices in `/gin:team-setup`; a bootstrap for other operating systems; the plugin's packaging (`gin-workflow-simpler-install`, closed); gin-qa's Node requirement and the `gin-qa` plugin entry; the other harnesses; how an organization deploys `managed-settings.json` (MDM, group policy).

## Approach Options
### Option 1: one `gin team join` command over the existing helpers, one PowerShell bootstrap
- Summary: a new module `team_join.py` calls `current_member`, `bd_version_problem`, `install_hook`, the host's sign-in check, `team_beads.sync`, and `doctor_report` in the spec's order; `gin team init` merges two keys into `.claude/settings.json`; the doctor gains `bd_version` and a TCP or path probe; one `gin-team.ps1` with `winget`.
- Pros: one source of truth for the member steps; the skill only relays; every step is safe to rerun.
- Cons: a second caller of the Beads and hook helpers; a PowerShell script that CI can test only against stubs.

### Option 2: keep the steps in the skill and add only the bootstrap
- Summary: the skill keeps five steps; the script installs tools.
- Pros: no new command.
- Cons: the skill and the CLI drift; an agent decides each step; the spec's US-1 is not met.

### Recommended Approach
- Selected option: Option 1, as the spec decides.
- Rationale: it meets US-1 to US-6 with the smallest new surface, and reuses the functions the spec names.

## Scope
- In scope: `team_init.py`, `team_cli.py`, a new `team_join.py`, `skills/team-setup/SKILL.md`, `scripts/bootstrap/gin-team.ps1`, `tests/bootstrap_smoke_test.ps1`, the `windows` job of `.github/workflows/test.yml`, the tests named per track, and the docs of Track 6.
- Out of scope: as in Non-goals; `install.sh` and `install.ps1` stay unchanged.

## Execution Strategy

```yaml
execution_strategy:
  mode: worker
  workers:
    mode: parallel
  rationale: Tracks 1 and 5 touch disjoint files and start together; Tracks 2, 3, 4, and 6 follow their dependencies, and every pair that shares a file is ordered by a dependency.
```

- The only valid pairings are `direct` with `workers.mode: sequential`, and `worker` with `workers.mode: parallel`.
- Every track is dispatched to a subagent or worker at its manifest route; `mode` only schedules: `direct` runs one track at a time, `worker` runs independent tracks together.

## Tasks

### Track 1: Claude Code settings from `gin team init`
- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_init.py:141-164` (`init` merges `.claude/settings.json`; new constants and `planned_settings`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_cli.py:125-147` (skip reasons in the text of `init` and `init --all-repos`)
  - Test `tests/workflow_core/test_team_init.py`
  - Test `tests/workflow_core/test_hosts_gitea.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a bounded JSON merge in one module with every case listed in the spec; two callers' text output change.
- **Acceptance criteria**:
  - US-3 of the spec: new file written with the two keys (`wrote .claude/settings.json`); `permissions` and another plugin kept; second run `unchanged .claude/settings.json`; explicit `false` kept without `--force`, `true` with it; a file that is not a JSON object left as it is and reported `skipped .claude/settings.json (not a JSON object)`; `harness: codex` writes no file.
  - `--all-repos` writes `.claude/settings.json` in the parent only.
  - The existing init tests pass with `.claude/settings.json` added to their expected output (`test_team_init.py:25-26`, `test_hosts_gitea.py:425-426`).
- **Estimated complexity**: low
- **Decisions**:
  - The file is written only when `child is None` in `team_init.init` (the `--all-repos` loop passes `child=repo.path` for children, `team_cli.py:106-107`), so the parent-only rule needs no new flag.
  - The harness is `config.get("_original_harness", config.get("harness"))`: a session override (`configuration.py:320-323`) does not change what the repository commits. `None`, `""`, and `"claude"` write; any other value writes nothing and lists nothing.
  - Merge: `json.loads` keeps key order; missing maps are added at the end; the file is written as `json.dumps(data, indent=2, ensure_ascii=False) + "\n"` with mode `0o644` through `atomic_write_many`, after the host files, so `.claude/settings.json` is the last entry of `written`.
  - An existing `extraKnownMarketplaces["gin-workflow-marketplace"]` entry is kept as it is, whatever its source (a fork or mirror), and counts as present.
  - Without `--force`, an explicit `"gin@gin-workflow-marketplace": false` leaves the whole file unwritten (no marketplace entry added either) and reports `skipped .claude/settings.json (gin is disabled; --force enables it)`.
  - A file that does not parse as JSON, or parses to a non-object, is reported `skipped .claude/settings.json (not a JSON object)` and never touched, `--force` included.
  - `init` returns a new key `reasons: dict[str, str]` (empty when nothing has a special reason); the CLI prints `skipped <item> (<reason>)` from it and falls back to `no marker; --force overwrites` for the other files.
- **Interfaces**:
  - `team_init.SETTINGS = ".claude/settings.json"`, `MARKETPLACE = "gin-workflow-marketplace"`, `MARKETPLACE_REPO = "giangdhwhtbr/gin-workflow"`, `PLUGIN_ID = "gin@gin-workflow-marketplace"`.
  - `team_init.planned_settings(root: Path, config: Mapping[str, Any], *, force: bool) -> tuple[str, bytes | None, str | None]`: `(status, content, reason)` with status `written`, `unchanged`, `skipped`, or `off`.
  - `team_init.init(...)` returns `{"written", "skipped", "unchanged", "reasons"}`.
- **Tests** (new class `TestClaudeSettings` in `test_team_init.py`):
  - `test_settings_written_without_a_file`: the two keys exactly as in the spec, two-space indent, final newline.
  - `test_settings_keep_other_keys_and_plugins`: `permissions` and `enabledPlugins["other@m"]` survive.
  - `test_settings_second_run_is_unchanged`.
  - `test_explicit_false_needs_force`: stays `false` and skipped without `--force`; `true` with it.
  - `test_not_a_json_object_is_skipped`: `[]` and `{oops` are left byte for byte, with the reason.
  - `test_other_harness_writes_no_settings`: `harness: codex` in the config.
  - `test_all_repos_writes_settings_in_the_parent_only`.
  - `test_constants_match_the_marketplace_file`: `MARKETPLACE` equals `.claude-plugin/marketplace.json` `name` (`marketplace.json:2`), `MARKETPLACE_REPO` is the repository of the `gin` plugin's source URL, and `PLUGIN_ID` is `gin@<name>`.

### Track 2: Doctor checks for the `bd` version and a Dolt server remote
- **Dependencies**: Track 1 (same files)
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_init.py:270-312` (`doctor_report`: `bd_version`, the remote probe, the note)
  - Test `tests/workflow_core/test_team_init.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** two checks in one function with a socket probe and a path probe; the spec fixes every message.
- **Acceptance criteria**:
  - US-4 of the spec: an old `bd` makes `checks_details.team.checks.bd_version` and `checks.team` false with an action naming the found and minimum versions; an `https://` remote that refuses the connection makes `beads_remote` false with the remote in the action; one that accepts and is listed makes it true; an `aws://` remote adds the note `beads remote aws not probed` and does not fail; a `git+` remote is checked as before.
  - Every existing doctor test passes; a test whose fake `bd` lacks a `--version` rule and now runs the `bd_version` check gets one.
- **Estimated complexity**: medium
- **Decisions**:
  - `bd_version` exists when `team.beads_remote` is set or `(config.get("providers") or {}).get("task_tracking") == "beads"` (the condition of `setup_service.py:524`); its value is `executables.bd_version_problem(root) is None` and its action is the problem text.
  - The executables section keeps its own version action (`executables.py:126-131`); the two sections may name the same problem.
  - Remote probe after the `bd dolt remote list` check: `http`/`https` need `socket.create_connection((host, port), timeout=5)` with port default 443 or 80; `file://` needs `Path(url2pathname(urlparse(remote).path)).exists()`; `git+` keeps `git ls-remote --heads` (`team_init.py:293-295`); any other scheme is not probed and adds the note `beads remote <scheme> not probed`.
  - Action order for a failing `beads_remote`: when the remote is not listed, the existing `run bd dolt remote add origin <remote> and gin team sync`; when it is listed but the probe fails (http, https, or file), `the Dolt remote <url> does not answer: check that the server runs and is reachable (VPN, firewall), then gin team sync`.
- **Interfaces**:
  - `team_init.remote_answers(remote: str, root: Path) -> bool | None`: `None` for a scheme that is not probed.
  - `doctor_report` may add the checks `bd_version` and keeps the name `beads_remote`.
- **Tests** (in `TestTeamDoctor`, `test_team_init.py:319`):
  - `test_old_bd_fails_the_team_checks`: fake `bd --version` prints `bd version 1.3.3 (x)`.
  - `test_https_remote_that_refuses_fails`: a port bound and closed on `127.0.0.1`.
  - `test_https_remote_that_answers_passes`: a listening socket on `127.0.0.1:0`, the remote listed by the fake `bd dolt remote list`.
  - `test_file_remote_path_must_exist`.
  - `test_other_scheme_is_noted_not_probed`: `aws://`.
  - `test_git_remote_probe_is_unchanged`.

### Track 3: `gin team join`
- **Dependencies**: Track 1 (same `team_cli.py`); Track 2 (join reads the `bd_version` and `beads_remote` checks)
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/team_join.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_cli.py:16-58` (the `join` subparser) and `team_cli.py:72-84` (dispatch before `require_member`, `team_cli.py:241`)
  - Test `tests/workflow_core/test_team_join.py`
  - Modify `tests/workflow_core/team_fixtures.py` (a fake `bd` builder for join, if the tests need one)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** a new module over helpers that already exist, fully specified; effort high for the many states of the Beads step, the step order, idempotence, and exit codes.
- **Acceptance criteria**:
  - US-1 of the spec, every bullet, with `bd` as a fake executable that records its arguments.
  - The Beads step runs before the hook step (checked from the call log and the hook path).
  - `git status --porcelain` lists no tracked file changed after join.
  - Exit 0 when nothing is left, 1 when a person step is left, 2 for a usage or configuration error (no config, no `team:`).
- **Estimated complexity**: high
- **Decisions**:
  - Steps, names, and order as the spec: `member`, `beads_store`, `hook`, `host_cli`, `beads_sync`, then the doctor's failing checks. A step that has nothing to do (no `beads_sync.remote`, `commit_convention: none`) is neither done nor a step.
  - `bd` runs through `team_beads._bd(root, argv, timeout=team_beads.DOLT_TIMEOUT)` (`team_beads.py:33`, `team_beads.py:36-45`) for `init` and `dolt remote ...`; join reads remotes with `bd dolt remote list --json`.
  - The Beads store is `main_checkout(root) / ".beads"` (`checkout.py:11`), so a run from a linked worktree sees the main checkout's store.
  - `bd init` argv: `["init", "--remote", <remote>, "--non-interactive", "--skip-agents"]`; a non-zero exit becomes a person step quoting its stderr (else stdout).
  - The host step uses `team_init._ok(host.auth_check_argv(root), root)` and `executables.tool(host.executable, root)` (`team_init.py:213-221`, `hosts/base.py:25-26`); the actions are `install <executable> (or re-run the bootstrap script)` and `run <host.login_fix>`.
  - The sync step calls `team_beads.sync(root)` (`team_beads.py:212`) and turns `SyncConflict` or `TeamError` into a person step with its message.
  - Doctor dedupe: each failing person step marks the doctor checks it covers (`member` -> `member`; `beads_store` -> `bd_version`, `beads_remote`; `hook` -> `hook`; `host_cli` -> `host_cli`; `beads_sync` -> `beads_remote`); join adds the action of each other failing check of `doctor_report`, under the check's name.
  - In a workspace (`workspace.locate(root).workspace` is not None) the hook step installs into each child with no `skip_reason`, as `team_cli.py:153-195` does; the step fails when any child is `missing`, `occupied`, or errors.
  - Text: numbered `1. <action>` lines; with none, `joined: <email> (<roles joined by ", ">); nothing left to do`. JSON as the spec, keys `status`, `member`, `done`, `steps`.
- **Interfaces**:
  - `team_join.join(root: Path, team: TeamConfig, config: Mapping[str, Any]) -> dict[str, Any]` returning `{"status": "ready" | "steps_left", "member": str | None, "done": list[str], "steps": list[{"check": str, "action": str}]}`.
  - `gin team join [--repository <path>] [--format text|json]`.
- **Tests** (`tests/workflow_core/test_team_join.py`, with `team_fixtures.make_team_repo` and `fake_cli`):
  - `test_fresh_member_joins_with_nothing_left`: no `.beads/`, member email, logged-in `gh`, fake `bd` at 1.3.4: `bd init --remote <remote> --non-interactive --skip-agents` runs, the hook is installed, sync runs, the ready line prints, exit 0.
  - `test_unknown_email_is_a_step_and_other_steps_run`: exit 1, the step names the email and the lead.
  - `test_host_not_logged_in_names_the_login_and_runs_none`.
  - `test_existing_store_with_another_origin_is_left_alone`: no `remote add` or `remove` call; the step names both `bd dolt remote` commands.
  - `test_existing_store_without_remote_gets_origin`.
  - `test_old_bd_runs_no_init`.
  - `test_beads_step_runs_before_the_hook`.
  - `test_second_run_changes_nothing`: exit 0, no `bd init` on the second run.
  - `test_json_output_keys`.
  - `test_exit_two_without_team_config`.
  - `test_no_tracked_file_changes`.
  - `test_workspace_children_get_the_hook`.

### Track 4: `/gin:team-setup` joins through the command
- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/team-setup/SKILL.md:25-30` (member section)
  - Test `tests/workflow_core/test_skill_routing.py:829-835`
- **Provider role**: `general`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** a five-line skill section rewritten from the spec's text, plus one assertion.
- **Acceptance criteria**:
  - US-2 of the spec: the member section runs `gin team join`, relays its steps left, asks before any change to an existing `.beads/`, reruns until exit 0, and no longer lists `gin team whoami`, `gin team hooks`, or `bd init` as separate steps.
  - The lead section is byte for byte unchanged.
  - `python3 -m pytest tests/workflow_core/test_skill_routing.py tests/workflow_core/test_token_budget.py tests/test_no_direct_bd.py` passes.
- **Estimated complexity**: low
- **Decisions**:
  - The step for an existing `.beads/` with another `origin` is relayed as a question; the skill runs no `bd dolt remote` command without the person's yes.
- **Interfaces**: none.
- **Tests**:
  - `test_setup_team_setup_workflow_and_contract` gains: the member section names `gin team join`, and contains neither `gin team whoami` nor `bd init`.
- **Steps**:
  1. In `test_skill_routing.py`, inside `test_setup_team_setup_workflow_and_contract`, add after the `team_setup = read(...)` line:
     ```python
     member = team_setup.split("## Member: join", 1)[1]
     self.assertIn("`gin team join`", member)
     self.assertNotIn("gin team whoami", member)
     self.assertNotIn("bd init", member)
     ```
     Run `python3 -m pytest tests/workflow_core/test_skill_routing.py -k team_setup`; it fails.
  2. Replace lines 26-30 of `SKILL.md` with:
     ```markdown
     1. Run `gin team join`. It checks your entry in `team.members`, creates the shared Beads store when there is none, installs the commit-msg hook, checks the host CLI login, syncs Beads, and runs the team checks of the doctor.
     2. Relay each numbered step it prints to the person; never run a login for them.
     3. For a step about an existing `.beads/` whose `origin` points elsewhere, ask before running `bd dolt remote remove origin` or `bd dolt remote add origin <remote>`.
     4. Once the person has done their steps, run `gin team join` again, until it exits 0 and prints `joined: ...`.
     ```
  3. Run `python3 -m pytest tests/workflow_core/test_skill_routing.py tests/workflow_core/test_token_budget.py tests/test_no_direct_bd.py`; all pass.
  4. Commit.

### Track 5: Bootstrap script for Windows
- **Dependencies**: none
- **Files**:
  - Create `scripts/bootstrap/gin-team.ps1`
  - Create `tests/bootstrap_smoke_test.ps1`
  - Create `tests/test_bootstrap_script.py`
  - Modify `.github/workflows/test.yml:61-83` (the `windows` job runs the smoke test under `pwsh` and `powershell`)
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** one script with a precise spec, but many edge cases: two PowerShell versions, consent, rights, `PATH` refresh, idempotence, and a smoke test against stubs that cannot run on this machine.
- **Human gate**: none for the track; the clean-VM check of the Validation section is a person's step before release.
- **Acceptance criteria**:
  - US-5 of the spec, checked by `tests/bootstrap_smoke_test.ps1` with `-DryRun -Yes` against a stub `winget` and stub tools on `PATH`: the install list, the skip of present tools, the host CLI from a fixture `team.host`, no host CLI outside a repository without `-Host`, the final person steps, and the same output on a second run.
  - The `windows` job of `test.yml` passes with the smoke test under both `pwsh -NoProfile -File` and `powershell -NoProfile -ExecutionPolicy Bypass -File`.
  - `python3 -m pytest tests/test_bootstrap_script.py` passes locally.
- **Estimated complexity**: high
- **Decisions**:
  - Platform: Windows PowerShell with `winget` (spec Q-1, recommended option; see Open questions).
  - Claude Code, when `claude` is missing, is installed with Anthropic's native installer `irm https://claude.ai/install.ps1 | iex` (spec Q-2, recommended option).
  - `dolt` is not installed: bd 1.3.4 runs Dolt embedded (Global constraints; spec Q-3, recommended option).
  - Sources: Python `Python.Python.3.12`, Git `Git.Git`, `gh` `GitHub.cli`, `glab` `GLab.GLab`, `aws` `Amazon.AWSCLI`, all through `winget install --id <id> -e --accept-source-agreements --accept-package-agreements`; `bd` from `https://github.com/gastownhall/beads/releases/download/v<MinBd>/beads_<MinBd>_windows_amd64.zip`, checked against that release's `checksums.txt` as `test.yml:46-55` does for Linux, into `%LOCALAPPDATA%\gin\bin`, added once to the user `PATH`. Gitea's `gt` has no `winget` package the plan can verify, so the script installs none and prints the install page `https://docs.gitea.com/cli` as a person step. The ids are verified in the clean-VM check.
  - Present means the command resolves and reports an accepted version: Python through `py -3` then `python`, each with `-c "import sys; print('%d.%d' % sys.version_info[:2])"` and at least 3.11 (the Microsoft Store alias `python.exe` fails this and counts as missing); `bd --version` at least `$MinBd`; the others only need to resolve.
  - After installs, the script reloads `$env:Path` from the machine and user `PATH` so later checks in the same run see the new tools; the `open a new terminal` step is printed only when the user `PATH` changed.
  - Without `winget` the script stops and names "App Installer" from the Microsoft Store; an install that fails for rights stops with the tool's name and the manual command.
  - The host comes from the `host:` line of the `team:` block of `<repository>/.agent-workflow/config.yaml`, read line by line (no YAML module in Windows PowerShell 5.1); the repository is `-Repository`, else the current directory when that file exists there.
  - PowerShell's automatic `$Host` is read-only, so the parameter is `[Alias('Host')][ValidateSet('github','gitlab','gitea','codecommit')][string]$GitHost`; members still type `-Host`.
  - The plugin step runs only in a team repository: `claude plugin marketplace add giangdhwhtbr/gin-workflow` unless `claude plugin marketplace list` shows `gin-workflow-marketplace`, then `claude plugin install gin@gin-workflow-marketplace --scope project` unless `claude plugin list` shows `gin@gin-workflow-marketplace` (`claude plugin --help` lists `install`, `list`, `marketplace`; `install --help` lists `-s, --scope <scope>  user, project, or local`).
  - Windows PowerShell 5.1 compatibility: ASCII-only file, no `$IsWindows`, no `??`, `?:`, `&&`, or `||`; `Set-StrictMode -Version 2.0`; `[Net.ServicePointManager]::SecurityProtocol` gains TLS 1.2 before any download.
  - `$MinBd = '1.3.4'` and `$Marketplace = 'gin-workflow-marketplace'` are literals that `tests/test_bootstrap_script.py` keeps equal to `executables.MIN_BD` and `.claude-plugin/marketplace.json` `name`.
- **Interfaces**:
  - `gin-team.ps1 [-Repository <path>] [-Host github|gitlab|gitea|codecommit] [-Yes] [-DryRun]`, run as `& ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) ...`.
  - Output: a `present:` line per present tool, an `install:` line per planned install, then `Steps left for you:` with numbered steps; exit 0 unless it stopped (exit 1).
- **Tests**:
  - `tests/bootstrap_smoke_test.ps1`: `$env:Path` set to a stub folder plus `System32`; cases: nothing present (install list names Python, Git, bd, the host CLI, Claude Code); all present (nothing to install, only person steps); fixture config with `host: gitlab` (installs `GLab.GLab`); outside a repository without `-Host` (`no host CLI`); a second run prints the same output.
  - `tests/test_bootstrap_script.py`: `test_min_bd_matches`, `test_marketplace_matches`, `test_script_is_ascii`, `test_no_powershell_7_only_syntax` (no `$IsWindows`, ` ?? `, ` && `).

### Track 6: Docs
- **Dependencies**: Tracks 1, 2, 3, 5
- **Files**:
  - Modify `docs/guides/team.md:14-42` (Enable it: `.claude/settings.json`), `team.md:78-82` (Join it: the script, then `/gin:team-setup`), and a new section "Install for an organization"
  - Modify `docs/guides/team.vi.md`
  - Modify `docs/getting-started.md:16-29` (Prerequisites: the bootstrap script for a team member)
  - Modify `docs/getting-started.vi.md`
  - Modify `docs/guides/windows.md:81-88` (the bootstrap script for a team member)
  - Modify `docs/guides/windows.vi.md`
  - Modify `docs/reference/cli.md:330-360` (`join`, `init` with `.claude/settings.json`, the two doctor checks)
  - Modify `docs/starters/brownfield.md:175` (the member sentence)
  - Modify `docs/starters/brownfield.vi.md:175`
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** documentation, but it spans the behavior of four tracks and two languages, which needs broader context than the weakest model.
- **Acceptance criteria**:
  - US-6 of the spec: the "Install for an organization" section in both languages with the `extraKnownMarketplaces` and `enabledPlugins` entry of `managed-settings.json`, its location on Windows, macOS, and Linux, that the member then runs no `claude plugin` command, and links to the Claude Code docs "Pre-install and require plugins" and "Require plugins per repository"; it does not cover deployment.
  - The other docs bullets of the spec, in both languages, with the script URL on a release tag.
  - `gin docs check` and `python3 -m pytest tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_docs_check.py` pass.
- **Estimated complexity**: low
- **Decisions**:
  - `docs/changelog.md` gets no section in this epic: the release step writes the `## [X.Y.Z]` section from the closed epics (`docs/contributing.md:136`), and `release.yml` needs that form. The Notes below carry the upgrade note for it.
  - The brownfield starter's member sentence (`docs/starters/brownfield.md:175`, `brownfield.vi.md:175`) lists the five old steps, so it now names `gin team join`.
  - The script URL in docs uses the tag of the release that ships it, written as `<tag>` with one example, `v3.7.0`.
- **Interfaces**: none.
- **Tests**: `gin docs check`; the docs coverage tests.

## Integration
- **Branch**: feat/team-onboarding-in-one-command
- **Merge strategy**: parallel-then-merge

## Validation
- [ ] `python3 -m pytest -n auto` passes.
- [ ] `gin docs check` passes.
- [ ] The `windows` job of `.github/workflows/test.yml`, started by hand on the feature branch, passes, including the bootstrap smoke test under `pwsh` and `powershell`.
- [ ] Manual check (a person, before release): on a clean Windows VM, the script, then `/gin:team-setup` in Claude Code, reach a `gin team join` exit 0 on a throwaway team repository with a `git+` Beads remote, and a commit from a terminal passes the commit-msg hook; the `winget` ids and the `bd` release asset of Track 5 install; `claude plugin install --scope project` leaves the `.claude/settings.json` that `gin team init` wrote unchanged (if not, the script switches to `--scope local`, as the spec assumes). Repeat on the team's project before release.

## Open questions

Drafted on the recommended option of each spec question; the user decides before plan approval:

- Q-1 (spec): the members' platform: Windows PowerShell with `winget` (drafted); WSL Ubuntu with bash and `apt`; both.
- Q-2 (spec): Claude Code when `claude` is missing: the script installs it with the native installer (drafted); the script stops and names the install command.
- Q-3 (spec): `dolt`: not installed, because bd 1.3.4 runs Dolt embedded (drafted); installed as the roadmap entry lists.

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
- Upgrade note for the release's changelog section: a lead reruns `gin team init` and commits `.claude/settings.json`; a member whose `bd` is older than 1.3.4 or whose Dolt server remote does not answer now fails `checks.team`, and the doctor names the fix.
