"""Side-effect-aware operations behind ``gin setup``."""

from __future__ import annotations

import copy
import difflib
import os
from pathlib import Path
from typing import Any, Iterable, Mapping

from .atomic import atomic_write_many, atomic_write_bytes
from .bundles import export_bundle, verify_bundle
from .catalog import DEFAULT_CATALOGS
from .checkout import main_checkout
from .cli import CLI_VERSION
from .configuration import (
    RETIRED_KEYS_NOTICE,
    USAGE_IGNORED_NOTICE,
    legacy_worker_routing,
    require_yaml,
    resolve_effective_config,
    retired_keys,
    validate_portable_config,
)
from .project import preset_assignments, project_settings
from .project_detect import detect_project
from .executables import detect as detect_tools, doctor_report as executables_report, tool, write_local
from .migrations import (
    CURRENT_VERSION,
    apply_migration,
    migrate_config,
    propose_migration,
    rollback_migration,
    version_key,
)
from .executable_resolver import resolve_harness_executable
from .provider_config import DEFAULT_EXECUTABLES
from . import agents_block
from . import snapshot
from . import version_pin
from . import workspace as workspace_mod
from .schemas import SUPPORTED_CONFIG_VERSIONS


INIT_ACTIONS = [
    "create .agent-workflow/config.yaml",
    "create .agent-workflow/backups/",
    "create .agent-workflow/references/",
    "create .agent-workflow/runtime/evidence/",
    "generate .agent-workflow/generated/effective-config.yaml",
    "generate .agent-workflow/generated/config-provenance.yaml",
    "write .agent-workflow/.gitignore",
    "write .agent-workflow/executables.local.yaml",
    "create .ginrc",
]


class SetupError(ValueError):
    """Raised for invalid or approval-gated setup operations."""

    def __init__(self, message: str, *, status: str = "error") -> None:
        super().__init__(message)
        self.status = status


def _pin_update(root: Path) -> tuple[list[str], dict[Path, bytes]]:
    """The action and write that raise .ginrc to the installed version when it is missing or lower."""
    installed = CLI_VERSION
    path = root / version_pin.FILE
    current = "none"
    if path.exists():
        try:
            current = path.read_text(encoding="utf-8").strip()
            if version_pin.parse(current) >= version_pin.parse(installed):
                return [], {}
        except (OSError, UnicodeDecodeError, version_pin.PinError) as error:
            raise SetupError(f"{path} must hold one version X.Y.Z: {error}") from error
    return [f"write .ginrc {current} -> {installed}"], {path: f"{installed}\n".encode("utf-8")}


def _agents_writes(root: Path, config: Mapping[str, Any], *, create: bool) -> dict[Path, bytes]:
    try:
        return agents_block.planned_writes(root, config, create=create)
    except agents_block.AgentsBlockError as error:
        raise SetupError(str(error)) from error


def _agents_actions(root: Path, writes: Mapping[Path, bytes]) -> list[str]:
    names = {
        root / "AGENTS.md": "write AGENTS.md gin block",
        root / "CLAUDE.md": "add @AGENTS.md to CLAUDE.md",
    }
    return [names[path] for path in writes if path in names]


def _dependencies() -> None:
    require_yaml()


def _minimal_config() -> dict[str, str]:
    return {
        "schema_version": CURRENT_VERSION,
        "setup_cli_version": CURRENT_VERSION,
        "workflow_version": CURRENT_VERSION,
    }


def _yaml_text(value: Mapping[str, Any]) -> str:
    yaml = require_yaml()
    return yaml.safe_dump(
        dict(value),
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=True,
    )


LOCAL_GITIGNORE_ENTRIES = (
    "generated/",
    "runtime/",
    "backups/",
    "orchestrator.local.yaml",
    "providers.local.yaml",
    "executables.local.yaml",
    "attachments/",
)


def _merged_provider_gitignore(path: Path) -> bytes:
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    lines.extend(entry for entry in LOCAL_GITIGNORE_ENTRIES if entry not in lines)
    return ("\n".join(lines) + "\n").encode("utf-8")


def _read_local_file(path: Path) -> dict[str, Any]:
    yaml = require_yaml()
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise SetupError(f"invalid {path.name}: {error}") from error
    if not isinstance(loaded, Mapping):
        raise SetupError(f"{path.name} must contain a YAML mapping")
    return dict(loaded)


def _local_tier_models(local: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    """Per provider, the tier-to-model mapping that schema 2.9 moves into the `models:` catalog."""
    providers = local.get("providers")
    if not isinstance(providers, Mapping):
        return {}
    return {
        str(name): entry["models"]
        for name, entry in providers.items()
        if isinstance(entry, Mapping) and isinstance(entry.get("models"), Mapping)
    }


def _catalog_from_tiers(provider: str, tiers: Mapping[str, Any]) -> dict[str, list[str]]:
    """Tier models in order; a tier effort carries over the provider's default effort range."""
    models: list[str] = []
    has_effort = False
    for tier in ("low", "medium", "high"):
        target = tiers.get(tier)
        model = target.get("model") if isinstance(target, Mapping) else target
        if model and str(model) not in models:
            models.append(str(model))
        has_effort = has_effort or (isinstance(target, Mapping) and target.get("effort") is not None)
    entry = {"models": models}
    default = DEFAULT_CATALOGS.get(provider)
    if has_effort and default is not None and default.efforts:
        entry["efforts"] = list(default.efforts)
    return entry


def detect(repository: Path, *, harness: str | None = None, **_: Any) -> dict[str, Any]:
    root = Path(repository).resolve()
    detected = []
    for name, marker in (
        ("claude", ".claude"),
        ("codex", ".codex"),
        ("antigravity", ".agents"),
        ("opencode", ".opencode"),
        ("copilot", ".github/agents"),
    ):
        if (root / marker).exists():
            detected.append(name)
    selected = harness or (detected[0] if len(detected) == 1 else None)
    return {
        "status": "detected",
        "repository": str(root),
        "initialized": (root / ".agent-workflow/config.yaml").is_file(),
        "detected_harnesses": detected,
        "harness": selected,
        "project": detect_project(root),
        "beads_installed": tool("bd", root) is not None,
        "actions": [],
    }


def initialize(
    repository: Path,
    *,
    dry_run: bool = False,
    harness: str | None = None,
    assignments: Iterable[str] = (),
    approve: bool = False,
    workspace: bool = False,
    **_: Any,
) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    workflow = root / ".agent-workflow"
    config_path = workflow / "config.yaml"
    if config_path.exists():
        generated = workflow / "generated/effective-config.yaml"
        provenance = workflow / "generated/config-provenance.yaml"
        missing_directories = [
            workflow / relative
            for relative in ("backups", "references", "runtime/evidence")
            if not (workflow / relative).is_dir()
        ]
        if not generated.is_file() or not provenance.is_file() or missing_directories:
            actions = ["repair incomplete one-time setup"]
            effective_result = resolve_effective_config(root, write=False)
            agents_writes = _agents_writes(root, effective_result.config.to_dict(), create=True)
            if dry_run:
                return {
                    "status": "would_repair",
                    "repository": str(root),
                    "actions": actions + _agents_actions(root, agents_writes),
                }
            if not approve:
                raise SetupError(
                    "setup repair requires explicit --approve before writing repository configuration",
                    status="approval_required",
                )
            resolve_effective_config(root)
            for path in missing_directories:
                path.mkdir(parents=True, exist_ok=True)
            agents_block.write(agents_writes)
            actions.extend(_agents_actions(root, agents_writes))
            return {
                "status": "repaired",
                "repository": str(root),
                "actions": actions,
            }
        effective_result = resolve_effective_config(root, write=False)
        agents_writes = _agents_writes(root, effective_result.config.to_dict(), create=True)
        if not agents_writes:
            return {"status": "already_initialized", "repository": str(root), "actions": []}
        agents_actions = _agents_actions(root, agents_writes)
        if dry_run:
            return {
                "status": "would_update",
                "repository": str(root),
                "actions": agents_actions,
            }
        if not approve:
            raise SetupError(
                "setup update requires explicit --approve before writing repository configuration",
                status="approval_required",
            )
        agents_block.write(agents_writes)
        return {
            "status": "updated",
            "repository": str(root),
            "actions": agents_actions,
        }

    changes = list(assignments)
    if not dry_run and not approve:
        raise SetupError(
            "initial setup requires explicit --approve before writing repository configuration",
            status="approval_required",
        )

    config: dict[str, Any] = _minimal_config()
    if harness:
        config["harness"] = harness
    for assignment in changes:
        path, value = _parse_assignment(assignment)
        _set_nested(config, path, value)
    validate_portable_config(config)
    resolved = resolve_effective_config(root, repository_config=config, write=False)
    agents_writes = _agents_writes(root, resolved.config.to_dict(), create=True)
    agents_actions = _agents_actions(root, agents_writes)
    config_text = _yaml_text(config)
    pin = root / version_pin.FILE
    init_actions = [action for action in INIT_ACTIONS if action != "create .ginrc" or not pin.exists()]
    if dry_run:
        payload = {
            "status": "would_initialize",
            "repository": str(root),
            "actions": init_actions,
            "configuration": config,
        }
        payload["actions"].extend(agents_actions)
        return payload

    writes = {
        config_path: config_text.encode("utf-8"),
        workflow / ".gitignore": _merged_provider_gitignore(workflow / ".gitignore"),
        resolved.effective_config_path: _yaml_text(resolved.config.to_dict()).encode("utf-8"),
        resolved.provenance_path: _yaml_text(resolved.provenance.to_dict()).encode("utf-8"),
    }
    if not pin.exists():
        writes[pin] = f"{CLI_VERSION}\n".encode("utf-8")
    atomic_write_many(writes)
    write_local(root, detect_tools(root=root))
    for relative in ("backups", "references", "runtime/evidence"):
        (workflow / relative).mkdir(parents=True, exist_ok=True)
    agents_block.write(agents_writes)
    if workspace:
        workspace_mod.ensure_gitignore(root, ["/.beads", ".planning/worktrees/"])
    actions = init_actions
    actions.extend(agents_actions)
    return {"status": "initialized", "repository": str(root), "actions": actions}


def _parse_assignment(assignment: str) -> tuple[list[str], Any]:
    if "=" not in assignment:
        raise SetupError(f"configuration assignment must use KEY=VALUE: {assignment}")
    key, raw_value = assignment.split("=", 1)
    path = [part for part in key.split(".") if part]
    if not path:
        raise SetupError("configuration assignment key must not be empty")
    yaml = require_yaml()
    try:
        value = yaml.safe_load(raw_value)
    except yaml.YAMLError as error:
        raise SetupError(f"invalid configuration value for {key}: {error}") from error
    return path, value


def _set_nested(config: dict[str, Any], path: list[str], value: Any) -> None:
    current = config
    for component in path[:-1]:
        child = current.get(component)
        if child is None:
            child = {}
            current[component] = child
        elif isinstance(child, str):
            child = {"model": child}
            current[component] = child
        elif not isinstance(child, dict):
            raise SetupError(f"cannot set nested value below non-mapping field {component}")
        current = child
    current[path[-1]] = value


def configure(
    repository: Path,
    *,
    assignments: Iterable[str] = (),
    approve: bool = False,
    dry_run: bool = False,
    harness: str | None = None,
    **_: Any,
) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    config_path = root / ".agent-workflow/config.yaml"
    if not config_path.is_file():
        raise SetupError("repository is not initialized")
    yaml = require_yaml()
    try:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise SetupError(f"invalid YAML in {config_path}: {error}") from error
    if not isinstance(loaded, Mapping):
        raise SetupError("repository configuration must contain a YAML mapping")
    config = {str(key): value for key, value in loaded.items()}
    changes = list(assignments)
    for assignment in changes:
        path, value = _parse_assignment(assignment)
        _set_nested(config, path, value)
    if harness:
        config["harness"] = harness
        changes.append(f"harness={harness}")
    if not changes:
        return {"status": "no_changes", "repository": str(root), "actions": []}
    validate_portable_config(config)
    resolved = resolve_effective_config(root, repository_config=config, write=False)
    actions = ["update .agent-workflow/config.yaml", "refresh generated configuration"]
    if dry_run:
        return {"status": "would_configure", "repository": str(root), "actions": actions}
    if not approve:
        raise SetupError(
            "configure requires explicit --approve before changing user-authored configuration",
            status="approval_required",
        )
    writes = {
        config_path: _yaml_text(config).encode("utf-8"),
        resolved.effective_config_path: _yaml_text(resolved.config.to_dict()).encode("utf-8"),
        resolved.provenance_path: _yaml_text(resolved.provenance.to_dict()).encode("utf-8"),
    }
    atomic_write_many(writes)
    return {"status": "configured", "repository": str(root), "actions": actions}


def refresh(repository: Path, *, dry_run: bool = False, **_: Any) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    result = resolve_effective_config(root, write=False)
    writes = _agents_writes(root, result.config.to_dict(), create=False)  # broken markers fail before any write
    if not dry_run:
        result = resolve_effective_config(root, write=True)
    agents_state = (
        "updated"
        if writes
        else ("unchanged" if agents_block.status(root, result.config.to_dict()) == "ok" else "absent")
    )
    if writes and not dry_run:
        agents_block.write(writes)
    actions = [
        "generate .agent-workflow/generated/effective-config.yaml",
        "generate .agent-workflow/generated/config-provenance.yaml",
        "write .agent-workflow/executables.local.yaml",
        "write .agent-workflow/.gitignore",
    ]
    if not dry_run:
        write_local(root, detect_tools(root=root))
        # a repository set up before a local file existed lacks its ignore line
        ignore_path = root / ".agent-workflow/.gitignore"
        atomic_write_bytes(ignore_path, _merged_provider_gitignore(ignore_path))
    if writes:
        actions.append("update AGENTS.md gin block")
    return {
        "status": "would_refresh" if dry_run else "refreshed",
        "repository": str(root),
        "actions": actions,
        "effective_config": str(result.effective_config_path),
        "provenance": str(result.provenance_path),
        "agents_block": agents_state,
    }


def status(repository: Path, **_: Any) -> dict[str, Any]:
    root = Path(repository).resolve()
    workflow = root / ".agent-workflow"
    config = workflow / "config.yaml"
    generated = [
        workflow / "generated/effective-config.yaml",
        workflow / "generated/config-provenance.yaml",
    ]
    return {
        "status": "initialized" if config.is_file() else "not_initialized",
        "repository": str(root),
        "config": str(config),
        "generated": all(path.is_file() for path in generated),
        "actions": [],
    }


def doctor(repository: Path, *, current: Path | None = None, **_: Any) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    entry = workspace_mod.locate(current).entry if current is not None else None
    checks: dict[str, bool] = {"repository": root.is_dir(), "initialized": False, "configuration": False}
    checks_details: dict[str, Any] = {}
    config = root / ".agent-workflow/config.yaml"
    checks["initialized"] = config.is_file()
    effective_cfg: dict[str, Any] = {}
    backend_actions: list[str] = []
    if config.is_file():
        effective_cfg = resolve_effective_config(root, write=False).config.to_dict()
        checks["configuration"] = True
        user_cfg = require_yaml().safe_load(config.read_text(encoding="utf-8")) or {}
        providers_block = user_cfg.get("providers")
        backend_unset = not (isinstance(providers_block, Mapping) and "task_tracking" in providers_block)
        if (root / ".beads").is_dir() and backend_unset and "team" not in user_cfg:
            backend_actions.append(
                ".beads exists but providers.task_tracking is unset, so tasks use markdown; to keep Beads run "
                "gin setup configure --set providers.task_tracking=beads --approve"
            )
        if "worktrees" in (effective_cfg.get("artifacts") or {}):
            backend_actions.append(
                "artifacts.worktrees is not supported; worktrees always live under .planning/worktrees. "
                "Remove it from your configuration"
            )
        user_schema = str(user_cfg.get("schema_version", ""))
        if (
            user_schema not in SUPPORTED_CONFIG_VERSIONS or version_key(user_schema) < version_key("2.8")
        ) and legacy_worker_routing(user_cfg):
            backend_actions.append(
                "worker routing under routing: is ignored; run gin setup update --to-version 2.8 --approve"
            )
        if "model_tiers" in effective_cfg:
            backend_actions.append("model_tiers is ignored since schema 2.9; list models per harness under models:")
        if "notifications" in effective_cfg:
            backend_actions.append(
                "notifications is ignored since schema 2.10; run gin setup update --to-version 2.10 --approve"
            )
        if retired_keys(effective_cfg):
            backend_actions.append(RETIRED_KEYS_NOTICE)
        if "usage" in effective_cfg:
            backend_actions.append(USAGE_IGNORED_NOTICE)
        local_path = main_checkout(root) / ".agent-workflow/orchestrator.local.yaml"
        if local_path.is_file():
            if not _local_tier_models(_read_local_file(local_path)):
                backend_actions.append("orchestrator.local.yaml is not read since gin 3.3.0; delete it")
            elif user_schema in SUPPORTED_CONFIG_VERSIONS and version_key(user_schema) > version_key("2.9"):
                backend_actions.append(
                    "orchestrator.local.yaml lists models per provider; run gin setup update --to-version 2.11 "
                    "--approve, or move them into the models: catalog and delete orchestrator.local.yaml"
                )
            else:
                backend_actions.append(
                    "orchestrator.local.yaml lists models per provider; move them into the models: catalog with "
                    "gin setup update --to-version 2.9 --approve"
                )

    h = effective_cfg.get("harness") or detect(root).get("harness")
    h_exe = None
    if h and h in DEFAULT_EXECUTABLES:
        h_exe = resolve_harness_executable(DEFAULT_EXECUTABLES[h], provider=h)
    checks["harness"] = bool(h_exe)
    checks_details["harness"] = {"name": h, "executable": h_exe}
    if not h_exe:
        backend_actions.append(
            f"main harness {h}: executable not found on PATH" if h else "main harness is not configured; run gin setup init"
        )

    require_bd = (effective_cfg.get("providers") or {}).get("task_tracking") == "beads"
    ok, details, exe_actions = executables_report(root, require_bd=require_bd)
    checks["executables"] = ok
    checks_details["executables"] = details
    backend_actions.extend(exe_actions)

    if h == "claude" and require_bd:
        import re

        from .execute import claude_settings

        pattern = re.compile(r"\bbd prime\b")
        found_files: list[Path] = []
        for path, found_settings in claude_settings(root):
            hooks = found_settings.get("hooks")
            groups = hooks.get("SessionStart") if isinstance(hooks, Mapping) else None
            commands = [
                item.get("command")
                for group in (groups if isinstance(groups, list) else [])
                for item in (group.get("hooks") if isinstance(group, Mapping) and isinstance(group.get("hooks"), list) else [])
                if isinstance(item, Mapping)
            ] if isinstance(groups, list) else []
            if any(isinstance(command, str) and pattern.search(command) for command in commands):
                found_files.append(path)
        if found_files:
            checks_details["bd_prime_hook"] = {"files": [str(path) for path in found_files]}
            home_settings = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json"
            line = ("beads: the gin prime card already carries the memories; "
                    "remove the bd prime hook with bd setup claude --remove")
            if any(path == home_settings for path in found_files):
                backend_actions.append(line + " --global")
            if any(path != home_settings for path in found_files):
                backend_actions.append(line)

    hook_actions: list[str] = []
    if checks["configuration"]:
        settings = project_settings(effective_cfg)
        if entry is not None:
            checks_details["entry"] = {"path": entry.path, "shape": entry.shape}
        commands, checked = (entry.checks, current) if entry is not None else (settings.verify_commands, root)
        local = ("lint", "typecheck") if settings.run_at == "host" else ("lint", "typecheck", "test", "build")
        missing = [k for k in local if not commands.get(k)]
        checks_details["verify_commands"] = {"missing": missing, "run_at": settings.run_at}
        if commands:
            from .hooks import findings as hook_findings

            checks_details["hooks"], found = hook_findings(checked)
            hook_actions = [f"hooks: {action}" for action in found]
        detected = detect_project(root)
        if settings.stage == "greenfield" and detected["stage"] == "brownfield":
            checks_details["project_stage"] = {"suggestion": "project now has a manifest/sources; run /gin:setup configure to set project.stage=brownfield"}
        graph = dict(detected["codegraph"])
        if not graph["installed"]:
            graph["suggestion"] = ("codegraph is not installed (optional); see "
                                   "https://github.com/giangdhwhtbr/gin-workflow/blob/master/docs/guides/recommended-tools.md")
        elif graph["stale"]:
            graph["suggestion"] = "codegraph index is older than HEAD; run `codegraph sync`"
        checks_details["codegraph"] = graph

    actions: list[str] = [*backend_actions, *hook_actions]
    checks["review_ledgers"] = True
    planning_dir = root / ".planning"
    if planning_dir.is_dir():
        try:
            from review_ledger.cleanup import cleanup_review_ledgers
            preview = cleanup_review_ledgers(root, all_closed=True, dry_run=True, remote=False)
            stale_cleaned = preview.get("cleaned", [])
            stale_count = len(stale_cleaned)
            if stale_count > 0:
                checks["review_ledgers"] = False
                checks_details["review_ledgers"] = {
                    "stale_count": stale_count,
                    "stale_beads": [item["bead_id"] for item in stale_cleaned],
                    "remedy": "Run 'python3 review-ledger.py cleanup --all-closed' to remove stale review ledgers.",
                }
                actions.append(
                    f"Run 'python3 review-ledger.py cleanup --all-closed' to remove {stale_count} stale review ledger(s)."
                )
        except Exception:
            checks["review_ledgers"] = True

    if checks["configuration"]:
        from .rules_checks import rules_doctor

        effective = effective_cfg
        if entry is not None:
            from .rules import entry_config

            rules_detail = rules_doctor(current, entry_config(effective, entry))
        else:
            rules_detail = rules_doctor(root, effective)
        checks_details["rules"] = rules_detail
        for item in rules_detail.get("tool_checks", []):
            if item["status"] == "missing":
                actions.append(f"rules: add {item['id']} for pack {item['pack']} (suggestion in checks_details.rules)")
        for item in rules_detail.get("conflicts", []):
            actions.append(f"rules: {item['file']} says '{item['project_conflict']}', pack {item['pack']} says "
                           f"'{item['pack_says']}'; the project wins, record the divergence")

        state = agents_block.status(root, effective)
        checks_details["agents_block"] = state
        if state == "stale":
            actions.append("agents: AGENTS.md block is stale; run gin setup refresh")
        elif state == "invalid":
            actions.append("agents: AGENTS.md block cannot be updated (broken markers or a symbolic link); fix it by hand")

        from .specs import sdd_config
        from .specs_migrate import sdd_report

        sdd_detail = sdd_report(root, effective, sdd_config(effective))
        checks_details["sdd"] = sdd_detail
        if "suggestion" in sdd_detail:
            actions.append(f"sdd: {sdd_detail['suggestion']}")
        if "conflict" in sdd_detail:
            actions.append(f"sdd: {sdd_detail['conflict']['path']} holds non-SDD files; "
                           f"{sdd_detail['conflict']['suggestion']}")

        from .team import load_team

        team = load_team(effective)
        if team is not None:
            from .team_init import doctor_report

            team_detail = doctor_report(root, team, effective)
            checks_details["team"] = team_detail
            checks["team"] = all(team_detail["checks"].values())
            actions.extend(f"team: {action}" for action in team_detail["actions"])
        space = workspace_mod.load(root)
        if space is not None:
            detail = workspace_mod.doctor(root, space)
            checks_details["workspace"] = detail
            actions.extend(f"workspace: {action}" for action in detail["actions"])

    installed = CLI_VERSION
    found = version_pin.verdict(installed, root)
    checks_details["version"] = {"installed": installed, "required": found.required, "status": found.status}
    if found.status == "none" and checks["initialized"]:
        actions.append("version: no .ginrc; run gin setup update --approve")
    elif found.status == "newer_major":
        actions.append(f"version: .ginrc {found.required} is an older major version; run gin setup update --approve")
    from . import stable_shim

    plugin = stable_shim.plugin_root() is not None
    for name, version in ((version_pin.QA, version_pin.qa_version()),):
        if version and version != installed:
            fix = f"update the {name} plugin" if plugin else f"run ./install.sh --plugin {name}"
            actions.append(f"version: {name} {version} differs from gin {installed}; {fix}")
    launcher = stable_shim.stale_launcher(installed)
    if launcher is not None:
        actions.append(f"install: {launcher[0]} is gin {launcher[1]}, the plugin is gin {installed}; "
                       "remove it, or re-run the installer of the other harness that uses it")

    stale = snapshot.check(Path(__file__).absolute().parents[1])
    checks_details["snapshot"] = {"warning": stale}
    if stale:
        actions.append(f"install: {stale}")

    healthy = all(checks.values())
    payload: dict[str, Any] = {
        "status": "healthy" if healthy else "issues_found",
        "repository": str(root),
        "checks": checks,
        "actions": actions,
    }
    if checks_details:
        payload["checks_details"] = checks_details
    return payload


def diff(repository: Path, **_: Any) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    result = resolve_effective_config(root, write=False)
    expected = {
        result.effective_config_path: _yaml_text(result.config.to_dict()),
        result.provenance_path: _yaml_text(result.provenance.to_dict()),
    }
    changes: dict[str, str] = {}
    for path, wanted in expected.items():
        current = path.read_text(encoding="utf-8") if path.is_file() else ""
        rendered = "".join(
            difflib.unified_diff(
                current.splitlines(keepends=True),
                wanted.splitlines(keepends=True),
                fromfile=str(path),
                tofile=f"{path} (expected)",
            )
        )
        if rendered:
            changes[str(path.relative_to(root))] = rendered
    return {
        "status": "clean" if not changes else "changes",
        "repository": str(root),
        "diff": changes,
        "actions": [],
    }


def update(
    repository: Path,
    *,
    target_version: str = CURRENT_VERSION,
    approve: bool = False,
    dry_run: bool = False,
    assignments: Iterable[str] = (),
    **_: Any,
) -> dict[str, Any]:
    _dependencies()
    root = Path(repository).resolve()
    config_path = root / ".agent-workflow/config.yaml"
    yaml = require_yaml()
    try:
        loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise SetupError(f"invalid repository configuration: {error}") from error
    if not isinstance(loaded, Mapping):
        raise SetupError("repository configuration must contain a YAML mapping")
    migrated = migrate_config({str(key): value for key, value in loaded.items()}, target_version)
    for assignment in assignments:
        path, value = _parse_assignment(assignment)
        _set_nested(migrated, path, value)
    main = main_checkout(root)
    local_dir = main / ".agent-workflow"
    old_local, new_local = local_dir / "providers.local.yaml", local_dir / "orchestrator.local.yaml"
    rename_local = version_key(target_version) >= version_key("2.8") and old_local.is_file() and not new_local.exists()
    local_source = old_local if rename_local else new_local
    local_actions: list[str] = []
    local_writes: dict[Path, bytes] = {}
    local_backup: dict[str, bytes] = {}
    retire_local = version_key(target_version) >= version_key("2.11") and local_source.is_file()
    if version_key(target_version) >= version_key("2.9") and local_source.is_file():
        local = _read_local_file(local_source)
        tiered = _local_tier_models(local)
        if tiered:
            catalog = migrated.setdefault("models", {})
            for provider, tiers in tiered.items():
                if provider not in catalog:
                    catalog[provider] = _catalog_from_tiers(provider, tiers)
                    local_actions.append(f"catalog entry for {provider} from {local_source.name}")
            rewritten = copy.deepcopy(local)
            for provider in tiered:
                rewritten["providers"][provider].pop("models")
            if not retire_local:
                local_actions.append(f"remove provider models: from {local_source.relative_to(main)}")
            local_writes[new_local] = _yaml_text(rewritten).encode("utf-8")
            local_backup[local_source.name] = local_source.read_bytes()
    if retire_local:
        local_writes.pop(new_local, None)
        local_backup[local_source.name] = local_source.read_bytes()
        local_actions.append(f"remove {local_source.relative_to(main).as_posix()}")
    removed_local = [local_source] if retire_local else []
    if retire_local and local_source is not old_local and old_local.is_file():
        removed_local.append(old_local)
        local_backup[old_local.name] = old_local.read_bytes()
        local_actions.append(f"remove {old_local.relative_to(main).as_posix()}")
    validate_portable_config(migrated)
    resolved = resolve_effective_config(root, repository_config=migrated, write=False)

    pin_actions, pin_writes = _pin_update(root)
    proposal = propose_migration(root, target_version=target_version)
    if (local_actions or pin_actions) and proposal["status"] == "up_to_date":
        proposal["status"] = "migration_available"
    proposal["actions"] = [*proposal.get("actions", ()), *local_actions, *pin_actions]
    if rename_local and not retire_local:
        proposal["actions"] = [*proposal.get("actions", ()), f"rename {old_local.relative_to(main).as_posix()} to {new_local.name}"]
    payload = {**proposal, "configuration": migrated}
    if dry_run or not approve:
        return payload
    additional_writes: dict[Path, bytes] = {
        resolved.effective_config_path: _yaml_text(resolved.config.to_dict()).encode("utf-8"),
        resolved.provenance_path: _yaml_text(resolved.provenance.to_dict()).encode("utf-8"),
        **local_writes,
        **pin_writes,
    }
    res = apply_migration(
        root,
        target_version=target_version,
        prepared_config=migrated,
        additional_writes=additional_writes,
        backup_files=local_backup,
    )
    if pin_writes:
        if res["status"] == "up_to_date":  # no migration ran, so nothing was written yet
            atomic_write_many(pin_writes)
            res["status"] = "updated"
        res.setdefault("actions", []).extend(pin_actions)
    if retire_local:
        for path in removed_local:
            path.unlink()
            res.setdefault("actions", []).append(f"remove {path.relative_to(main).as_posix()}")
    elif rename_local:
        if local_writes:
            old_local.unlink()
        else:
            os.replace(old_local, new_local)
        res.setdefault("actions", []).append(f"rename {old_local.relative_to(main).as_posix()} to {new_local.name}")
        ignore_path = root / ".agent-workflow/.gitignore"
        atomic_write_bytes(ignore_path, _merged_provider_gitignore(ignore_path))
    return res


def rollback(repository: Path, *, backup: Path | None, dry_run: bool = False, **_: Any) -> dict[str, Any]:
    _dependencies()
    if backup is None:
        raise SetupError("rollback requires an explicit --backup target")
    result = rollback_migration(repository, backup, dry_run=dry_run)
    root = Path(repository).resolve()
    main = main_checkout(root)
    local_dir = main / ".agent-workflow"
    old_local, new_local = local_dir / "providers.local.yaml", local_dir / "orchestrator.local.yaml"
    restored_version = str(result.get("restored_version") or "0")
    pre_2_8 = restored_version not in SUPPORTED_CONFIG_VERSIONS or version_key(restored_version) < version_key("2.8")
    if pre_2_8 and new_local.is_file() and not old_local.exists():
        if not dry_run:
            os.replace(new_local, old_local)
        result.setdefault("actions", []).append(f"rename {new_local.relative_to(main).as_posix()} to {old_local.name}")
    for local in (old_local, new_local):
        saved = Path(result["backup"]) / local.name
        if saved.is_file():
            if not dry_run:
                atomic_write_bytes(local, saved.read_bytes())
            result.setdefault("actions", []).append(f"restore {local.relative_to(main)} from validated backup")
    return result


def export(repository: Path, *, output: Path | None, dry_run: bool = False, **_: Any) -> dict[str, Any]:
    if output is None:
        output = Path(repository).resolve() / "gin-workflow-bundle.json"
    return export_bundle(repository, output, dry_run=dry_run)


def verify(*, bundle: Path | None, **_: Any) -> dict[str, Any]:
    if bundle is None:
        raise SetupError("verify-bundle requires an explicit --bundle target")
    return verify_bundle(bundle)


def harness_override(
    repository: Path,
    *,
    harness: str | None = None,
    reset: bool = False,
    clear: bool = False,
    dry_run: bool = False,
    **_: Any,
) -> dict[str, Any]:
    runtime_dir = main_checkout(Path(repository).resolve()) / ".agent-workflow" / "runtime"
    override_file = runtime_dir / "session-harness.override"

    should_reset = reset or clear

    if should_reset:
        if harness:
            raise SetupError("cannot specify both --harness and --reset/--clear")
        if dry_run:
            return {
                "status": "dry_run",
                "message": "would clear session harness override",
                "actions": [f"delete {override_file}"],
            }
        if override_file.exists():
            override_file.unlink()
            return {
                "status": "success",
                "message": "cleared session main harness override",
                "actions": [f"deleted {override_file}"],
            }
        return {
            "status": "success",
            "message": "no active session main harness override file to clear",
            "actions": [],
        }

    if not harness:
        if override_file.is_file():
            current = override_file.read_text(encoding="utf-8").strip()
            return {
                "status": "success",
                "message": f"active session main harness override: '{current}'",
                "actions": [],
                "harness": current,
            }
        return {
            "status": "success",
            "message": "no session main harness override active",
            "actions": [],
        }

    selected = harness.strip().lower()
    from .configuration import SUPPORTED_HARNESSES

    if selected not in SUPPORTED_HARNESSES:
        raise SetupError(
            f"invalid harness '{harness}'; expected one of: {', '.join(SUPPORTED_HARNESSES)}"
        )

    if dry_run:
        return {
            "status": "dry_run",
            "message": f"would set session main harness override to '{selected}'",
            "actions": [f"write '{selected}' to {override_file}"],
            "harness": selected,
        }

    runtime_dir.mkdir(parents=True, exist_ok=True)
    override_file.write_text(selected, encoding="utf-8")
    return {
        "status": "success",
        "message": f"set session main harness override to '{selected}'",
        "actions": [f"wrote '{selected}' to {override_file}"],
        "harness": selected,
    }


def preset(repository: Path, *, project_stage: str | None = None, project_shape: str | None = None,
           rigor: str | None = None, task_tracking: str | None = None, monorepo: bool = False,
           stack_intent: str = "", workspace: bool = False, **_: Any) -> dict[str, Any]:
    from .rules import load_plugin_packs, plugin_rules_dir
    from .rules_checks import propose_packs, tool_check_report
    from .specs import SDD_DEFAULTS
    from .specs_migrate import sdd_report

    root = Path(repository).resolve()
    detected = detect_project(root)
    plugin = load_plugin_packs(plugin_rules_dir())
    rule_packs = propose_packs(root, plugin, stack_intent=stack_intent)
    stage = project_stage or detected["stage"]
    layout = "sdd" if stage == "greenfield" else ""
    try:
        assignments = preset_assignments(
            stage=stage, shape=project_shape or detected["shape"],
            rigor=rigor or detected["suggested_rigor"], task_tracking=task_tracking or "markdown",
            monorepo=monorepo or detected["monorepo"], stack_intent=stack_intent,
            verify_commands=detected["verify_commands"], packages=tuple(detected["packages"]),
            rule_packs=rule_packs, layout=layout)
    except ValueError as error:
        raise SetupError(str(error)) from error
    if workspace:
        assignments.append("workspace.repos=[]")
    missing = [key for key, value in detected["verify_commands"].items() if not value and key != "e2e"]
    tool_checks = [item for item in tool_check_report(root, [plugin[name] for name in rule_packs])
                   if item["status"] != "present"]
    sdd = sdd_report(root, {}, dict(SDD_DEFAULTS), proposed=bool(layout)) if layout else {"layout": "legacy"}
    return {"status": "proposed", "assignments": assignments, "detected": detected,
            "rule_packs": rule_packs, "rule_tool_checks": tool_checks, "sdd": sdd,
            "warnings": [f"no {key} command detected" for key in missing], "actions": []}


COMMANDS = {
    "detect": detect,
    "preset": preset,
    "init": initialize,
    "configure": configure,
    "refresh": refresh,
    "update": update,
    "doctor": doctor,
    "status": status,
    "diff": diff,
    "rollback": rollback,
    "export-bundle": export,
    "verify-bundle": verify,
    "harness-override": harness_override,
}

