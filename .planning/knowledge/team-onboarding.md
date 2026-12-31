# Team onboarding: bootstrap scripts and gin team join

**Context**
Epic `gin-workflow-team-onboarding` (2026-12-29 to 2026-12-31). A member went through five manual steps and installed every prerequisite by hand. The epic added `gin team join`, the `.claude/settings.json` entry of `gin team init`, the doctor's `bd_version` check and Dolt server probe, `scripts/bootstrap/gin-team.ps1` (Windows, `winget`) and `scripts/bootstrap/gin-team.sh` (WSL Ubuntu, `apt`), and the "Install for an organization" docs.

**Decision/Solution**
- `gin team join` (`workflow_core/team_join.py`) runs member, Beads store, hook, host CLI, Beads sync, then the failing doctor checks. The hook step runs after the Beads step because `bd init` sets `core.hooksPath` to `.beads/hooks`. bd 1.3.4 `bd dolt remote list --json` prints `[{name, url, sql_url, status}]`, or `[]` when empty.
- Both scripts print `present:`, `install: <tool> (<source>)`, then `Steps left for you:` with the same wording. Each runs the plugin commands inside the repository directory, because `--scope project` writes `.claude/settings.json` under the cwd.
- `tests/workflow_core/test_rename_sweep.py` `OLD_SKILL` flags any `gin-team` (a retired skill name) in `tests/` and `docs/`. It exempts exactly `gin-team.sh` and `gin-team.ps1` with `team(?!\.(?:sh|ps1)\b)`. Name the scripts directly; never split strings or glob to dodge the sweep.
- Org install: Claude Code's docs page is `https://code.claude.com/docs/en/plugins/org` (`#pre-install-and-require-plugins`, `#require-plugins-per-repository`). `managed-settings.json` lives in `C:\Program Files\ClaudeCode\`, `/Library/Application Support/ClaudeCode/`, and `/etc/claude-code/`.

**Consequences**
- `pwsh` is not installed on the dev host, so the PowerShell script and `tests/bootstrap_smoke_test.ps1` run only in the `windows` job of `.github/workflows/test.yml`. `test.yml` runs on master pushes and on `workflow_dispatch`, so to check a branch, run `gh workflow run test.yml --ref <branch>` (run 52912550140 passed under pwsh 7 and Windows PowerShell 5.1).
- No test runs the real install paths (winget, apt, the bd archive, the aws zip, the Claude installer, the plugin commands). A person checks them on a clean Windows VM and a fresh WSL Ubuntu 24.04 before release.
- Known difference: `gin-team.ps1` lets `-Host` override `team.host`, while `gin-team.sh` lets `team.host` override `--host`.

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/{team_join,team_init,team_cli,executables}.py`, `scripts/bootstrap/gin-team.{ps1,sh}`
- Tests: `tests/test_bootstrap_ps1.py`, `tests/bootstrap_smoke_test.ps1`, `tests/test_bootstrap_sh.py`, `tests/workflow_core/test_rename_sweep.py`
- Docs: `docs/guides/team.md` (Join it, Install for an organization), `docs/guides/windows.md#team-members`, `docs/reference/cli.md`
- `.planning/specs/2026-12-28-team-onboarding-in-one-command-design.md`, `.planning/plans/2026-12-29-team-onboarding-in-one-command.md`
- Beads: `gin-workflow-team-onboarding`, `.1` to `.7`
- Related: [team-hosts](team-hosts.md), [rename-gin](rename-gin.md), [test-suite-speed](test-suite-speed.md)

**Scope**
Team mode on Windows and WSL Ubuntu, with the Claude harness.
