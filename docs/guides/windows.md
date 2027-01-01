# Using gin-workflow on Windows

This guide covers native installation, configuration, and daily use of gin-workflow on Windows 10 and Windows 11.

## Prerequisites

### PowerShell 7
`install.ps1` requires PowerShell 7 (`#requires -Version 7.0`), so install `pwsh` instead of Windows PowerShell 5.1:
```powershell
winget install Microsoft.PowerShell
```

### Python 3.11

Install Python 3.11 or later from python.org or with winget. The rule checks import `tomllib`, which exists from 3.11, and `setup preset` and `setup doctor` load them. The launcher shim runs `py -3` when the `py` launcher exists and `python` otherwise, so one of them must be on `PATH`:
```powershell
winget install Python.Python.3.12
```
The CLI bundles its YAML reader, so no `pip install` is needed.

In Claude Code, install from the marketplace instead of `install.ps1`: `/plugin marketplace add giangdhwhtbr/gin-workflow`, then `/plugin install gin@gin-workflow-marketplace`. The plugin's `bin/gin` is a `sh` script, and the git hooks that `gin hooks install` writes run it through `sh`. Both need Git for Windows (see below), which provides `sh`. The plugin also ships `bin/gin.cmd`. Use `install.ps1` for the other harnesses.

### Git for Windows
Git for Windows supplies `sh`. Install Git:
```powershell
winget install Git.Git
```

## Environment configuration

### Developer Mode

Only `install.ps1 -Link` creates symbolic links. Creating them without administrator privileges requires Developer Mode. Without it, `-Link` prints one warning and copies the files instead:
1. Open **Windows Settings** (`Win + I`).
2. Go to **System**, then **For developers**.
3. Toggle **Developer Mode** to **On**.

### Execution policy
Allow local scripts to run in PowerShell:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Line endings
The repository's `.gitattributes` sets `LF` for repository files and `CRLF` for `*.ps1`, `*.bat`, and `*.cmd`. To stop Git from converting line endings globally:
```powershell
git config --global core.autocrlf false
```

## Installation

Run `install.ps1` from the root of the cloned gin-workflow repository:

### Install for all platforms (Claude, Antigravity, Copilot, Codex, OpenCode)
```powershell
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform all
```

### Install for one platform
```powershell
# For Claude Code
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform claude

# For Antigravity
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform antigravity

# For GitHub Copilot CLI
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Platform copilot
```

### Install into the current repository
```powershell
pwsh -ExecutionPolicy Bypass -File .\install.ps1 -Project .
```

### PATH
The installer adds `%USERPROFILE%\.local\bin` to your user `PATH` once. Open a new terminal to pick it up. Pass `-NoModifyPath` to leave `PATH` unchanged; the installer then prints the folder to add. `-Uninstall` removes the entry.

The installer also removes PowerShell's built-in `gin` alias, which runs `Get-ComputerInfo`, so that `gin` reaches the launcher. It appends a marked block to `profile.ps1` in `Documents\PowerShell` and `Documents\WindowsPowerShell`. `-NoModifyPath` leaves the profiles unchanged too, and `-Uninstall` removes the block. Where the profile does not run, type `gin.cmd` instead ([details](../reference/troubleshooting.md#gin-runs-get-computerinfo-in-powershell)).

## Team members

A member of a team repository does not need the steps above. Run the bootstrap script for where Claude Code runs, then `/gin:team-setup` in Claude Code; the [team guide](team.md#join-it-member) lists what it installs. `<tag>` is the release tag, for example `v3.7.0`.

- Claude Code on Windows: `gin-team.ps1`, in Windows PowerShell 5.1 or PowerShell 7. It installs missing tools with `winget`.

  ```powershell
  & ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) -Yes
  ```

  Add `-Repository <path>`, `-Host <github|gitlab|gitea|codecommit>`, or `-DryRun` as needed.

- Claude Code inside WSL Ubuntu 24.04 or later: `gin-team.sh`. It installs missing tools with `apt`.

  ```bash
  curl -fsSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.sh | bash -s -- --yes
  ```

  Add `--repository <path>`, `--host <github|gitlab|gitea|codecommit>`, or `--dry-run` as needed.

## Task tracking

gin-workflow supports two task tracking backends:

1. Markdown, the default. It needs no extra tools and stores tasks and epics as `.planning/tasks/*.md`. `/gin:setup` asks which backend to use and proposes Markdown by default.
2. Beads (`bd`). Outside a team, install the `bd` and `dolt` binaries for Windows and put them on `PATH` by hand. A team member runs the [bootstrap script](#team-members) instead.

The `beads-migration` skill moves `.beads` to `~/gin-beads/<name>` and links it back with a symlink, which is how the gin-workflow repository keeps its database. On Windows, use a junction instead, `cmd /c mklink /J .beads %USERPROFILE%\gin-beads\<name>`, or a plain copy of the directory.

## Daily use

Inside your AI harness (Claude Code, Antigravity, and others), use the slash commands:

- `/gin:setup`: initialize `.agent-workflow/config.yaml`.
- `/gin:discuss`: discover requirements and write the spec.
- `/gin:plan`: turn specs into implementation plans, then create worktrees and initialize tasks.
- `/gin:execute`: implement changes and verify them with tests.
- `/gin:review`: run independent review cycles.
- `/gin:ship`: close out tasks and merge.

From a PowerShell terminal, call the CLI directly:
```powershell
# Check current workflow state
gin state

# Record a gate
gin record requirement-confirmed --evidence "docs/specs/my-feature.md" --actor user

# Query tasks
gin task list
```

## Verifying the installation

Run the smoke test to check the installation, launchers, and CLI:

```powershell
pwsh -ExecutionPolicy Bypass -File .\tests\install_smoke_test.ps1
```

A passing run exits with code 0.
CI runs the same smoke test on `windows-latest` for every push and pull request.

## Troubleshooting

### `PermissionError: [WinError 32]` or `[WinError 5]`

gin-workflow retries file locks and atomic file replacement on Windows. If Windows Defender or another antivirus slows test runs, add a folder exclusion for the repository's `.planning/worktrees/` directory in Windows Security.

### `EventPersistenceError: cannot lock ...: file locking requires POSIX or Windows advisory file locking`

Run a CPython build that provides the standard library module `msvcrt`.

### `OSError: [WinError 1314]` when creating a symlink

Turn on Developer Mode in Windows Settings, or run PowerShell as Administrator. Only `install.ps1 -Link` creates symlinks; when it cannot, it copies the files and prints a warning.
