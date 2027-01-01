"""`gin stage <name>`: the brief a stage skill inlines before the model reads it.

The brief is text: the state values the stage reads from `gin state`, the cut of the stage contract it needs, and one
fragment per mode that is on. It exits 0 for every project state, because a failing inline command aborts the skill."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

from .budget import STAGES
from .checkout import main_checkout

MODES = ("team", "workspace", "sdd", "ledger", "native", "in-session")
_NATIVE = ("claude", "antigravity")
_IN_SESSION = ("codex", "opencode", "copilot")
_GATES = ("requirement_confirmed", "plan_approved", "orchestration_ready", "implementation_complete", "shipped")
_ALL = ("State and gates", "Evidence", "Approvals", "Context", "Git", "Handoff")
SECTIONS: dict[str, tuple[str, ...]] = {
    "discuss": ("State and gates", "Evidence", "Context", "Git", "Handoff"),
    "plan": ("State and gates", "Evidence", "Approvals", "Git", "Handoff"),
    "orchestrate": ("State and gates", "Approvals", "Git", "Handoff"),
    "execute": _ALL,
    "ship": ("State and gates", "Evidence", "Approvals", "Git", "Handoff"),
    "review": ("Evidence", "Context", "Git", "Handoff"),
    "workflow": ("State and gates", "Handoff"),
    "progress": ("State and gates", "Handoff"),
    "quick": _ALL,
    "gin": ("Handoff",),
    "batch-discuss": ("State and gates", "Evidence", "Approvals", "Git", "Handoff"),
    "batch-plan": ("State and gates", "Evidence", "Approvals", "Git", "Handoff"),
}
PROJECT_KEYS: dict[str, tuple[str, ...]] = {
    "discuss": ("max_questions", "layout", "spec_review", "team"),
    "plan": ("layout", "worktree", "team"),
    "orchestrate": ("worktree", "layout", "team"),
    "execute": ("worktree", "shape", "layout", "run_at", "review_ledger", "team"),
    "ship": ("layout", "review_ledger", "team"),
    "review": ("review", "review_ledger", "run_at", "layout", "max_cycles"),
    "workflow": (),
    "progress": ("layout", "review_ledger", "team"),
    "quick": ("layout", "run_at", "rigor", "quick_max_files", "team"),
    "gin": ("team", "auto_execute"),
    "batch-discuss": ("max_questions", "layout", "team"),
    "batch-plan": ("layout", "worktree", "team"),
}


def _src() -> Path:
    """The directory holding `references/` and `templates/`: two levels up in the plugin and installed trees, one
    in the launcher layout."""
    here = Path(__file__).resolve().parent
    return next((base for base in (here.parent.parent, here.parent) if (base / "templates").is_dir()),
                here.parent.parent)


def modes_of(payload: Mapping[str, Any]) -> list[str]:
    """The modes that are on in a `gin state` payload, in MODES order."""
    project = payload.get("project") or {}
    harness = payload.get("harness")
    on = {"team": bool((project.get("team") or {}).get("enabled")),
          "workspace": payload.get("workspace") is not None,
          "sdd": project.get("layout") == "sdd",
          "ledger": bool(project.get("review_ledger")),
          "native": harness in _NATIVE,
          "in-session": harness in _IN_SESSION}
    return [mode for mode in MODES if on[mode]]


def contract_sections(text: str, headings: Sequence[str]) -> str:
    """The text before the first `##` of `text`, then the sections named in `headings`, each heading demoted to `###`."""
    preamble: list[str] = []
    sections: dict[str, list[str]] = {}
    current = preamble
    for line in text.splitlines():
        if line.startswith("## "):
            current = sections.setdefault(line[3:].strip(), [])
        else:
            current.append(line)
    parts = ["\n".join(preamble).strip()]
    parts += [f"### {name}\n" + "\n".join(sections[name]).strip() for name in headings if name in sections]
    return "\n\n".join(parts)


def _value(project: Mapping[str, Any], key: str) -> str:
    value = project.get(key)
    if key == "team" and isinstance(value, Mapping):
        return "on" if value.get("enabled") else "off"
    if value is None or isinstance(value, Mapping):
        return "unknown"
    return str(value).lower() if isinstance(value, bool) else str(value)


def _workflow(repo_path: Path, workflow_id: str | None) -> tuple[str | None, str]:
    """The workflow the brief reads and how it was found: the flag, the newest binding of this session, else the
    newest binding made in this folder whose workflow has no `delivery.shipped` event. No tracker call."""
    from . import prime
    from .session_binding import UNBOUND_WORKFLOW, SESSION_VARIABLE, folder_key, is_session_id

    if workflow_id:
        return workflow_id, "flag"
    events, cause = prime._events(repo_path)
    if cause:
        raise RuntimeError(cause)
    session = os.environ.get(SESSION_VARIABLE, "")
    folder = folder_key(repo_path)
    found = prime.resolve(events, flag=None, session_id=session if is_session_id(session) else "", folder=folder,
                          shipped=None)
    if found.workflow_id is None:
        candidates = [*(event.workflow_id for event in prime.folder_workflows(events, folder)),
                      *prime.recent_workflows(events, datetime.now(timezone.utc))]
        candidates = list(dict.fromkeys(candidates))
        found = prime.resolve(events, flag=None, session_id="", folder=folder,
                              shipped=prime.local_shipped(events, candidates))
    return (found.workflow_id, found.how) if found.workflow_id and found.workflow_id != UNBOUND_WORKFLOW else (None, "")


def _state(repo_path: Path, stage: str, workflow_id: str | None) -> tuple[list[str], list[str], list[str], list[str]]:
    """(state lines, warnings, remedies, modes) of the brief; raises when the state cannot be read."""
    from .lifecycle_cli import state_payload

    batch = stage.startswith("batch-")
    found, how = (None, "") if batch else _workflow(repo_path, workflow_id)
    payload, _ = state_payload(repo_path, found or "default-workflow", start=repo_path, bind=bool(workflow_id))
    project = payload.get("project") or {}
    lines = [] if batch else [f"Workflow: {found} ({how})" if found else "Workflow: none bound; pass --workflow-id <id>"]
    if found:
        lines.append(f"Stage: {payload.get('stage')}; decision: {payload.get('decision')}")
        lines.append("Gates: " + ", ".join(f"{gate}={(payload.get('gates') or {}).get(gate, 'unknown')}"
                                           for gate in _GATES))
        lines.append(f"Epic: {payload.get('epic') or 'none'}")
    lines.append(f"Harness: {payload.get('harness') or 'none'}")
    if PROJECT_KEYS[stage]:
        lines.append("Project: " + ", ".join(f"{key}={_value(project, key)}" for key in PROJECT_KEYS[stage]))
    return lines, list(payload.get("warnings") or []), list(payload.get("remedies") or []), modes_of(payload)


def render(repo_path: Path, stage: str, workflow_id: str | None, *, src: Path | None = None) -> str:
    """The brief of `stage` for the project at `repo_path`."""
    from . import version_pin
    from .cli import CLI_VERSION

    if not (main_checkout(repo_path) / ".agent-workflow/generated/effective-config.yaml").is_file():
        return f"Stage brief: {stage}: no effective config. Tell the user to run /gin:setup once, and stop."
    src = src or _src()
    warnings: list[str] = []
    pin = version_pin.verdict(CLI_VERSION, repo_path)
    if pin.status in ("older", "invalid", "newer_major"):
        warnings.append(version_pin.message(pin, CLI_VERSION))
    remedies: list[str] = []
    modes: list[str] = []
    try:
        state, found, remedies, modes = _state(repo_path, stage, workflow_id)
        warnings += found
    except Exception as error:  # broad on purpose: the brief is inlined, so any failure is reported in its text
        state = [f"State unavailable: {error}"]
    head = [f"Stage brief: {stage}", *state]
    if warnings:
        head.append("Warnings: " + "; ".join(warnings))
    if remedies:
        head.append("Remedies: " + "; ".join(remedies))
    try:
        contract = contract_sections((src / "references/stage-contract.md").read_text(encoding="utf-8"), SECTIONS[stage])
    except (OSError, ValueError) as error:  # the brief is inlined: report the cause in its text and still exit 0
        contract = f"Shared rules unavailable: {error}"
    parts = ["\n".join(head), f"## Shared rules\n\n{contract}"]
    for mode in modes:
        fragment = src / f"templates/stage/{stage}.{mode}.md"
        if fragment.is_file():
            try:
                rules = fragment.read_text(encoding="utf-8").strip()
            except (OSError, ValueError) as error:
                rules = f"Mode rules unavailable: {error}"
            parts.append(f"## Mode rules: {mode}\n\n{rules}")
    return "\n\n".join(parts)


def main(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(prog="gin stage", description="print the brief of one lifecycle stage")
    parser.add_argument("stage", help="one of " + ", ".join(STAGES))
    parser.add_argument("--workflow-id", default=None)
    parser.add_argument("--repository", type=Path, default=None)
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    if args.stage not in STAGES:
        print(f"error: unknown stage {args.stage}; one of {', '.join(STAGES)}", file=sys.stderr)
        return 2
    from .workspace import repository_root

    print(render(repository_root(args.repository), args.stage, args.workflow_id))
    return 0
