# Marketplace install without extra steps

Epic: gin-workflow-simpler-install
Kind: technical
Points: 8 (two plugin bin wrappers, vendored YAML, one hooks.json, a stable shim, git hook lookup, doctor checks, two installers, docs in two languages)
Status: draft for user review.

## Goal and scope

Installing the `gin` plugin, and the `gin-qa` plugin, from the marketplace is the whole install on Claude Code: no `install.sh`, no `pip install PyYAML`, and no PATH edits. After a marketplace install:

- skills reach `gin` (and `gin-qa`) as a bare command;
- the Claude Code hooks (safety check, `gin version --hook`, `gin prime --hook`, `gin prime --pre-compact`) run;
- the git hooks that `gin hooks install` writes find the CLI, also for a commit made from a terminal, and keep finding it after a plugin update.

In scope:
- `plugins/gin-workflow/src/bin/gin` and `bin/gin.cmd`; `plugins/gin-qa/src/bin/gin-qa` and `bin/gin-qa.cmd`.
- PyYAML vendored into the plugin; the PyYAML prerequisite goes.
- `plugins/gin-workflow/src/hooks/hooks.json` as the one source of the Claude Code hooks.
- A stable shim at `~/.local/share/gin/bin/gin`, and the git hook lookup that uses it.
- `gin setup doctor` checks for two copies of `gin` and for stale git hooks.
- `install.sh` and `install.ps1`: no launcher for a `claude`-only install; `_vendor/` copied into the launcher; the Claude Code hooks taken from `src/hooks/hooks.json`.
- README, getting started, troubleshooting, the Windows guide (both languages), and contributing.

Out of scope: the bundle layout for the other harnesses (deferred); gin-qa's Node requirement; gin-ba, which has no CLI. `install.sh` and `install.ps1` stay for the other harnesses.

The epic has no comments.

## Approach

### 1. CLI in the plugin's `bin/`
Claude Code puts a plugin's `bin/` on the Bash tool's `PATH`. `bin/gin` is a POSIX `sh` wrapper: it resolves its own directory, picks `python3`, else `python`, else `py -3`, and runs `exec <python> -X utf8 "<plugin root>/scripts/gin" "$@"`. `bin/gin.cmd` does the same for cmd and PowerShell on Windows (`py -3`, else `python`). Both files are committed with mode `100755`. `bin/gin-qa` and `bin/gin-qa.cmd` in `plugins/gin-qa/src` follow the same pattern for `scripts/gin-qa`.

The CLI already finds `rules/` and `templates/` relative to `__file__` (`rules.py:119`, `specs.py:244`), so it runs unchanged from the plugin cache directory.

### 2. Vendored PyYAML
`scripts/_vendor/yaml/` holds the pure-Python package of one pinned PyYAML 6.0.x release, with its LICENSE and a `_vendor/README` naming the version and source. One import helper returns the system `yaml` module when it imports, else the vendored one. `require_yaml()` (`configuration.py:87`) and the module import in `task_markdown.py:15` go through it, so the "pip install PyYAML" error and its exit code 3 for this case go away. `install_launcher` (both installers) copies `_vendor/` with `workflow_core/`.

`jsonschema` is also required at run time (`load_config` validates through `validate_instance`, `schemas.py:437`; `setup_service._dependencies` requires it), and jsonschema 4.x needs the compiled `rpds-py`, so it cannot be vendored. `schemas.validate_instance` uses `jsonschema` when it imports and otherwise a built-in checker, `workflow_core/schema_check.py`, that covers the keywords gin's schemas use. `require_jsonschema` and the jsonschema prerequisite go (TQ-1).

### 3. One `hooks.json`
`src/hooks/hooks.json` gains the hooks that `install.sh:341-367` writes today only into `dist/claude-code`:
- `SessionStart`: `gin version --hook`, and `gin prime --hook` for `startup|resume|clear|compact`;
- `PreCompact`: `gin prime --pre-compact`.

Each calls `"${CLAUDE_PLUGIN_ROOT}/bin/gin"` by its absolute path and exits 0 when the file is missing, as the safety hook does. `install.sh` and `install.ps1` copy this file into `dist/claude-code` instead of generating their own.

### 4. Stable shim
`gin version --hook` (each `SessionStart`) and `gin hooks install` write `~/.local/share/gin/bin/gin` when the running CLI is inside a plugin root, that is when `bin/gin` exists next to its `scripts/`. The shim is a small `sh` script that holds the absolute plugin root. It checks that the root still exists and runs its `bin/gin`. If the root is gone, it prints `gin: plugin not found at <root>; reinstall the gin plugin or run gin hooks install` and exits 1. The write is atomic (temp file, then rename) and skipped when the content is unchanged. A fixed path is used because no Claude Code variable is known to reach git hooks run from a terminal.

When `gin version --hook` sees that `command -v gin` resolves to another file whose version differs from the plugin's, it prints one warning line naming both paths.

### 5. Git hook lookup
`_shim()` in `workflow_core/hooks.py` writes a hook that runs `~/.local/share/gin/bin/gin` when it is executable, else `gin` from `PATH`. When neither exists, it prints `gin not found; open Claude Code once or run gin hooks install` and exits 1. The stable shim comes first, so the git hooks and the session run the same copy. `MARKER` stays, so `gin hooks install` replaces an older shim and reports `installed`. `chain_hint` and the `findings` actions use the same lookup.

### 6. Doctor
`gin setup doctor` gains:
- a finding when a git hook is an older gin shim (no stable-shim lookup), with the action `gin hooks install`;
- a finding when a launcher `gin` (`~/.local/bin/gin` or the Windows equivalent) is on `PATH` with a version other than the plugin's, with the action to remove it, or to re-run the installer for another harness.

On Claude Code, its messages stop telling the user to run `./install.sh`.

### 7. Installers
`install.sh` and `install.ps1` install the launcher only when a selected platform other than `claude` needs it. A `claude`-only install builds and registers the plugin and leaves `~/.local/bin/gin` alone. Other harnesses keep the launcher as today.

## Risks and rollback

- **Configs written by hand must still load.** The vendored code is PyYAML itself, not a new parser. A test loads every config fixture and this repository's `.agent-workflow/` files with the vendored module forced, and compares the result with the system PyYAML.
- **Two copies of `gin` with different versions.** The `claude`-only install no longer creates the launcher. The git hooks prefer the stable shim. `SessionStart` warns about a mismatch, and the doctor offers removal.
- **The stable shim is missing or stale.** `gin hooks install` writes it as well as `SessionStart`. A shim whose root is gone says so and names the fix.
- **`bin/` on the Bash tool's `PATH` is not yet verified in this repository.** The first plan step checks it against the Claude Code plugin docs and in a real session. If it fails, the fallback is a `SessionStart` line that appends `bin/` to `PATH` through `CLAUDE_ENV_FILE`. The hooks already call the absolute path and do not depend on it.
- **The exec bit is lost in a `git-subdir` checkout.** A test checks mode `100755` for every `bin/` file in the git index.
- **Windows.** `bin/gin` runs under Git Bash and falls back to `py -3`; `gin.cmd` covers cmd and PowerShell.
- **Rollback:** revert the merge. Users fall back to the documented `install.sh` route, and existing git hooks keep working through `gin` on `PATH`.

## Testing

- Unit tests:
  - the `_shim()` text and lookup order;
  - `install` replacing an older shim with `installed`;
  - stable-shim writing: content, atomic rename, unchanged skip, missing root message;
  - the version mismatch warning;
  - the two doctor findings.
- Schema: the built-in checker and jsonschema agree on valid and invalid instances of every schema; every keyword in the schemas is one the checker supports.
- YAML: a subprocess with system `yaml` blocked imports the vendored module and loads the config fixtures with the same result as system PyYAML.
- `bin/gin` and `bin/gin-qa` run from a copy of `src/` in a temporary directory with only `python` on `PATH`. Modes are checked in the git index.
- `hooks.json`: the four hook commands call `${CLAUDE_PLUGIN_ROOT}/bin/gin` and exit 0 when it is missing. `dist/claude-code/hooks/hooks.json` equals the source.
- `tests/install_smoke_test.sh` and `.ps1`: a `claude`-only dry run creates no launcher, and the launcher copies `_vendor/`.
- Manual check, recorded in the plan: a marketplace install on a clean machine (Linux, and Windows with Git Bash) runs `/gin:setup`, shows the prime card, and commits from a terminal through the git hook.
- `gin docs check` passes.

## Open Technical Questions
- TQ-1: How does the CLI run without the jsonschema package, which 4.x cannot vendor as pure Python?
  Decision: a built-in checker for the keywords gin's schemas use; jsonschema is used when installed, and a test compares both on every schema.
