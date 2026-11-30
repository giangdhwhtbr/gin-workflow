# Marketplace install: gin in the plugin's bin/, vendored PyYAML, stable shim

**Context**
Epic `gin-workflow-simpler-install` (2026-11-28 to 2026-11-30). A Claude Code marketplace install left `gin` off `PATH`, needed PyYAML and jsonschema, and git hooks called `gin` from `PATH`, so `install.sh` was a required extra step.

**Decision/Solution**
- `plugins/gin-workflow/src/bin/gin` (POSIX `sh`: `python3`, else `python`, else `py -3`, run with `-X utf8`) and `bin/gin.cmd` start `scripts/gin`; `plugins/gin-qa/src/bin/gin-qa{,.cmd}` do the same. Every `bin/` file is mode `100755` in the git index (a test checks it).
- PyYAML 6.0.3 is vendored under `scripts/_vendor/yaml/`; one import helper prefers the system `yaml`. jsonschema cannot be vendored (needs compiled `rpds-py`), so `schemas.validate_instance` falls back to `workflow_core/schema_check.py`, which covers only the keywords gin's schemas use. A new schema keyword needs support there.
- `src/hooks/hooks.json` is the one hook file: `SessionStart` (`gin version --hook`, `gin prime --hook`) and `PreCompact` call `"${CLAUDE_PLUGIN_ROOT}/bin/gin"` and exit 0 when it is missing. The installers copy it instead of generating hooks.
- `gin version --hook` and `gin hooks install` write the stable shim `~/.local/share/gin/bin/gin`, holding the absolute plugin root (atomic write, skipped when unchanged). Git hooks run the stable shim first, else `gin` from `PATH`.
- `gin setup doctor` reports an older hook shim and a launcher `gin` whose version differs from the plugin's. A `claude`-only `install.sh`/`install.ps1` run no longer writes `~/.local/bin/gin`.

**Consequences**
- The manual check on a clean Linux machine and on Windows Git Bash was waived at ship; `gin-workflow-hygo` carries it. Until then, real marketplace installs are proven only by tests.
- Two copies of `gin` can coexist (launcher and plugin); `SessionStart` warns on a version mismatch.
- Rollback: revert the merge; `install.sh` still works and existing hooks fall back to `gin` on `PATH`.

**References**
- `.planning/specs/2026-11-28-simpler-install-design.md`, `.planning/plans/2026-11-28-simpler-install.md`
- `plugins/gin-workflow/src/{bin,hooks/hooks.json,scripts/_vendor}`, `workflow_core/{hooks,schemas,schema_check}.py`, `install.sh`, `install.ps1`
- Tests: `tests/workflow_core/test_vendored_yaml.py` and the track tests; beads `gin-workflow-simpler-install.1` to `.8`, follow-up `gin-workflow-hygo`
- Related: [windows-cmd-shims-and-hook-port](windows-cmd-shims-and-hook-port.md)

**Scope**
Installing gin and gin-qa on Claude Code, git hook lookup, and the runtime dependencies of the CLI.
