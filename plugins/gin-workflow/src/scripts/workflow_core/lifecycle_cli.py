"""Lifecycle command-line interface for workflow state inspection, gate recording, and unblocking."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, Mapping, Sequence

from .artifacts import ArtifactResolutionError, resolve_artifact
from .catalog import catalog_for
from .checkout import main_checkout
from .configuration import (
    RETIRED_KEYS_NOTICE,
    USAGE_IGNORED_NOTICE,
    ConfigValidationError,
    resolve_effective_config,
    retired_keys,
)
from .events import EventPersistenceError, WorkflowEvent, WorkflowEventStore
from .session_binding import bind_session, bound_sessions
from .models import thaw
from .prep import is_prep, tracks_of
from .project import project_settings
from .tasks import backend as tasks_backend
from . import epic_kind, workspace
from .team import TeamConfig, load_team, summary as team_summary, team_for_repo
from .router import _STAGE_GATES, route_next_stage, _gate_status
from .waivers import (
    NON_WAIVABLE_GATES,
    WAIVER_EVENT_TYPE,
    GateClass,
    GateWaiver,
    build_waiver_event,
    classify_gate,
    collect_waivers,
    waivers_from_events,
)


def _get_event_store(repo_path: Path) -> WorkflowEventStore:
    runtime_dir = main_checkout(repo_path) / ".agent-workflow" / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    events_path = runtime_dir / "events.jsonl"
    return WorkflowEventStore(events_path)


def _resolve_scope_hash(repo_path: Path) -> str:
    # Check planning ledgers for scope_hash if available.
    # FIXME: This picks the first matching hash from any review.json in .planning/.
    # When multiple beads are active simultaneously, this may return a hash from
    # the wrong bead. The caller should pass an explicit --scope-hash when it matters.
    planning_dir = repo_path / ".planning"
    if planning_dir.is_dir():
        candidates = list(planning_dir.glob("reviews/*/review.json")) + list(planning_dir.glob("*/review.json"))
        for review_json in candidates:
            try:
                data = json.loads(review_json.read_text("utf-8"))
                for repo in data.get("repositories", []):
                    if repo.get("source_scope_hash"):
                        return str(repo["source_scope_hash"])
            except Exception:
                pass
    return "default-scope"


def _read_events(store: WorkflowEventStore) -> tuple[list[WorkflowEvent] | None, str | None]:
    try:
        return store.read_all(), None
    except (EventPersistenceError, OSError, ValueError) as error:
        return None, f"event log unreadable: {error}; waivers not applied"


def _process_gate_state(events: Sequence[WorkflowEvent], workflow_id: str) -> dict[str, bool | None]:
    """Reconstruct process gates from durable events for one workflow only."""
    gates: dict[str, bool | None] = {
        "requirement_confirmed": False,
        "plan_approved": False,
        "orchestration_ready": False,
    }
    for event in events:
        if event.workflow_id != workflow_id:
            continue
        payload = event.payload if isinstance(event.payload, Mapping) else {}
        if event.event_type == "requirement.confirmed":
            gates["requirement_confirmed"] = True
        elif event.event_type == "approval.recorded":
            decision = payload.get("decision")
            approved = (
                isinstance(decision, Mapping)
                and decision.get("status") == "approved"
            )
            if payload.get("action") == "plan_approved" and approved:
                gates["plan_approved"] = True
        elif event.event_type == "orchestration.ready":
            gates["orchestration_ready"] = True
    return gates


def _beads_json(repo_path: Path, argv: list[str]) -> tuple[Any, str | None]:
    """Run one read-only task query on the configured backend: (data, None), or (None, cause) when it fails."""
    from .tasks import query_result

    return query_result(repo_path, argv)


def _recorded_epic(events: Sequence[WorkflowEvent], workflow_id: str) -> str:
    epic = ""
    for event in events:
        payload = event.payload if isinstance(event.payload, Mapping) else {}
        if event.workflow_id == workflow_id and event.event_type == "orchestration.ready" and payload.get("epic"):
            epic = str(payload["epic"])
    return epic


def _bead_closed(repo_path: Path, bead_id: str) -> tuple[bool, str | None]:
    shown, cause = _beads_json(repo_path, ["show", bead_id])
    record = shown[0] if isinstance(shown, list) and len(shown) == 1 else shown
    return isinstance(record, Mapping) and record.get("status") == "closed", cause


def _epic_record(repo_path: Path, epic: str, *, comments: bool) -> tuple[Mapping[str, Any] | None, str | None]:
    """The epic's `show` record, with its comments when asked and the backend is beads (markdown has no such
    flag), or the tracker cause."""
    argv = ["show", epic]
    try:
        if comments and tasks_backend(repo_path) == "beads":
            argv.append("--include-comments")
    except ConfigValidationError:
        pass  # query_result reports the invalid backend config as the cause
    shown, cause = _beads_json(repo_path, argv)
    record = shown[0] if isinstance(shown, list) and len(shown) == 1 else shown
    return (record if isinstance(record, Mapping) else None), cause


def _delivery_state(
    repo_path: Path, events: Sequence[WorkflowEvent], workflow_id: str, epic: str | None = None
) -> tuple[dict[str, bool | None], bool | None, str | None, Mapping[str, Any] | None]:
    """Derive delivery gates: implementation from closed epic children, shipped from the closed epic
    (closed only after a confirmed merge). A standalone bead recorded as its own epic has no children:
    implementation is the bead itself closed, and shipped comes from an explicit `record shipped`.
    A standalone bead also carries its requirement and scope, so it needs no discuss or plan gate.

    Returns the gates, whether the epic is standalone, the tracker failure, and the epic record it read
    (None when it read none); None marks a value that failure left unknown. `epic` overrides the epic recorded in the local log."""
    unknown: dict[str, bool | None] = {"implementation_complete": None, "shipped": None}
    epic = _recorded_epic(events, workflow_id) if epic is None else epic
    if not epic:
        return {"implementation_complete": False, "shipped": False}, False, None, None
    children, cause = _beads_json(repo_path, ["list", "--parent", epic, "--all", "--limit", "0"])
    if cause:
        return unknown, None, cause, None
    if isinstance(children, list):
        children = tracks_of(children)
    if children == []:
        record, cause = _epic_record(repo_path, epic, comments=True)
        if cause:
            return unknown, True, cause, None
        return dict(delivery_gates([], record, events, workflow_id)), True, None, record
    if isinstance(children, list) and all(
        isinstance(child, Mapping) and child.get("status") == "closed" for child in children
    ):
        record, cause = _epic_record(repo_path, epic, comments=True)
        gates: dict[str, bool | None] = dict(delivery_gates(children, record, events, workflow_id))
        if cause:
            gates["shipped"] = None
        return gates, False, cause, record
    return {"implementation_complete": False, "shipped": False}, False, None, None


def delivery_gates(
    children: Sequence[Mapping[str, Any]], record: Mapping[str, Any] | None, events: Sequence[WorkflowEvent],
    workflow_id: str,
) -> dict[str, bool]:
    """The delivery gates of one epic from its track rows (already through `tracks_of`) and its own record.
    No tracks: a standalone bead, implemented when closed and shipped only with a `delivery.shipped` event.
    Otherwise implemented when every track is closed, and shipped when the epic is closed."""
    closed = bool(record and record.get("status") == "closed")
    if not children:
        shipped = closed and any(
            event.workflow_id == workflow_id and event.event_type == "delivery.shipped" for event in events
        )
        return {"implementation_complete": closed, "shipped": shipped}
    if all(child.get("status") == "closed" for child in children):
        return {"implementation_complete": True, "shipped": closed}
    return {"implementation_complete": False, "shipped": False}


REMOVED_VERIFY_MESSAGE = ("the verify stage and verification_passed gate were removed; quality checks run in git hooks "
                          "(gin hooks install)")
_RECORDABLE_GATES = {
    "requirement-confirmed": ("requirement.confirmed", {}),
    "plan-approved": ("approval.recorded", {"action": "plan_approved", "decision": {"status": "approved"}}),
    "orchestration-ready": ("orchestration.ready", {}),
    "quick-completed": ("quick.completed", {}),
    "shipped": ("delivery.shipped", {}),
}
_PROCESS_GATES = ("requirement-confirmed", "plan-approved", "orchestration-ready")


def _record_refusal(
    repo_path: Path, events: Sequence[WorkflowEvent], args: argparse.Namespace
) -> tuple[dict[str, Any], int] | None:
    """The result for a record that the current events and tracker forbid or already hold, else None."""
    # simplified: a hung bd can hold the lock for two 30 s queries (~LOCK_TIMEOUT);
    # pass a shorter per-query timeout if waiters time out.
    if args.gate in _PROCESS_GATES and _delivery_state(repo_path, events, args.workflow_id)[0]["shipped"]:
        return {"status": "error", "message": f"workflow {args.workflow_id} is already shipped; "
                "pass --workflow-id <new-id> for new work"}, 2
    if args.gate != "shipped":
        return None
    if any(event.workflow_id == args.workflow_id and event.event_type == "delivery.shipped" for event in events):
        return {"status": "already_recorded", "gate": args.gate, "event_type": "delivery.shipped",
                "workflow_id": args.workflow_id, "message": f"{args.workflow_id} is already shipped"}, 0
    epic = _recorded_epic(events, args.workflow_id)
    children, cause = (None, None) if not epic else _beads_json(
        repo_path, ["list", "--parent", epic, "--all", "--limit", "0"])
    if cause:
        return {"status": "error", "message": f"shipped not recorded: tracker unavailable: {cause}"}, 2
    if isinstance(children, list):
        children = tracks_of(children)
    if children != []:
        return {"status": "error", "message": "shipped is recordable only for a standalone bead recorded as its own "
                "epic (orchestration-ready --epic <bead>); an epic with children ships by closing it"}, 2
    return None


_SHARED_EVENTS = {"requirement.confirmed": "requirement_confirmed", "approval.recorded": "plan_approved",
                  "delivery.shipped": "shipped"}


def _proof(payload: Mapping[str, Any], actor: str, at: str) -> dict[str, Any]:
    return {"pr_url": payload.get("pr_url", ""), "merge_commit": payload.get("merge_commit", ""),
            "approvers": [a.get("email", "") for a in payload.get("approvers", []) if isinstance(a, Mapping)],
            **({"pull_requests": payload["pull_requests"]} if "pull_requests" in payload else {}),
            **({"requirements": thaw(payload["requirements"])} if "requirements" in payload else {}),
            "actor": actor, "at": at}


def _proven_locally(events: Sequence[WorkflowEvent], workflow_id: str) -> list[WorkflowEvent]:
    """The workflow's events that carry a PR proof worth sharing."""
    return [event for event in events if event.workflow_id == workflow_id and event.event_type in _SHARED_EVENTS
            and isinstance(event.payload, Mapping) and event.payload.get("pr_url")]


def _share_gate(repo_path: Path, events: Sequence[WorkflowEvent], args: argparse.Namespace, actor: str,
                team_payload: Mapping[str, Any]) -> str | None:
    """Team mode with Beads: mirror the PR proof of this record (and, at orchestration-ready, the earlier ones)
    into the epic bead. Returns a warning when nothing could be shared; the local event stays the source of truth."""
    from .team_beads import _bd, _show, epic_for, gates_of, utc_now, write_gate

    gate = args.gate.replace("-", "_")
    epic = args.epic
    try:
        if tasks_backend(repo_path) != "beads":
            return None
        if args.gate == "orchestration-ready":
            if not epic:
                return None
            held = gates_of(_show(repo_path, epic))
            for prior in _proven_locally(events, args.workflow_id):
                write_gate(repo_path, epic, _SHARED_EVENTS[prior.event_type],
                           _proof(prior.payload, prior.actor, prior.timestamp), actor=actor)
            proven = {_SHARED_EVENTS[p.event_type] for p in _proven_locally(events, args.workflow_id)}
            scope = getattr(args, "scope_hash", None) or _resolve_scope_hash(repo_path)
            waived_at = {e.payload.get("gate"): e.timestamp for e in events
                         if e.workflow_id == args.workflow_id and e.event_type == WAIVER_EVENT_TYPE
                         and e.payload.get("scope_hash") == scope}
            for waived, waiver in waivers_from_events(events, workflow_id=args.workflow_id, scope_hash=scope).items():
                if waived in _SHARED_WAIVABLE and waived not in proven and not _is_proof(held.get(waived)):
                    write_gate(repo_path, epic, waived, _waiver_entry(waiver, waived_at[waived]), actor=actor)
            write_gate(repo_path, epic, "orchestration_ready", {"actor": actor, "at": utc_now(), "epic": epic}, actor=actor)
            labelled = _bd(repo_path, ["update", epic, "--add-label", f"workflow:{args.workflow_id}"], actor=actor)
            if labelled.returncode != 0:
                return f"could not label {epic} workflow:{args.workflow_id}: {labelled.stderr.strip()}"
            return None
        epic = epic_for(repo_path, args.workflow_id, _recorded_epic(events, args.workflow_id))
        if not epic:
            return f"gate {gate} proven locally; no epic bead to share it"
        write_gate(repo_path, epic, gate, _proof(team_payload, actor, utc_now()), actor=actor)
    except Exception as error:  # broad on purpose: the local event is already durable, sharing is best effort
        return f"gate recorded locally; could not write it to {epic or 'the epic bead'}: {error}"
    return None


_SHARED_WAIVABLE = ("requirement_confirmed", "plan_approved")


def _waiver_entry(waiver: GateWaiver, at: str) -> dict[str, Any]:
    return {"waived": True, "reason": waiver.reason, "waived_by": waiver.waived_by, "at": at}


def _is_proof(entry: Any) -> bool:
    """True for an epic bead `gates` entry that proves its gate: a mapping that is not a shared waiver."""
    return isinstance(entry, Mapping) and not entry.get("waived")


def _share_waiver(repo_path: Path, events: Sequence[WorkflowEvent], workflow_id: str, waiver: GateWaiver,
                  actor: str) -> str | None:
    """Team mode with Beads: mirror a waiver of requirement_confirmed or plan_approved into the epic bead.
    Returns a warning when it could not; the local event stays the source of truth."""
    from .team_beads import _show, epic_for, gates_of, utc_now, write_gate

    if waiver.gate not in _SHARED_WAIVABLE:
        return None
    try:
        if tasks_backend(repo_path) != "beads":
            return None
        epic = epic_for(repo_path, workflow_id, _recorded_epic(events, workflow_id))
        if not epic:
            return f"gate {waiver.gate} waived locally; no epic bead to share it"
        if _is_proof(gates_of(_show(repo_path, epic)).get(waiver.gate)):
            return f"gate {waiver.gate} waived locally; the epic bead already holds its proof"
        write_gate(repo_path, epic, waiver.gate, _waiver_entry(waiver, utc_now()), actor=actor)
    except Exception as error:  # broad on purpose, as in _share_gate: the waiver event is durable, sharing best effort
        return f"gate waived locally; could not write it to the epic bead: {error}"
    return None


def _start_epic(repo_path: Path, epic: str, team: TeamConfig | None) -> str | None:
    """Mark the epic bead in_progress, claimed like `task update --claim` when it has no assignee. In team mode
    nobody holds the epic: its tracks carry the claims, and any lead may close it.

    Returns a warning on failure; the recorded gate stands."""
    from .configuration import ConfigValidationError
    from .tasks import _bd_env
    from .team import TeamError
    from .team_beads import _bd, _show

    try:
        if tasks_backend(repo_path) != "beads":
            return None
        env = _bd_env(repo_path, [])
        start = (["--status", "in_progress"] if team is not None or _show(repo_path, epic, timeout=30).get("assignee")
                 else ["--claim"])
        done = _bd(repo_path, ["update", epic, *start], actor=env["BD_ACTOR"] if env else "", timeout=30)
    except (ConfigValidationError, TeamError, OSError, subprocess.SubprocessError, ValueError, IndexError) as error:
        return f"could not set {epic} in_progress: {error}"
    if done.returncode != 0:
        return f"could not set {epic} in_progress: {done.stderr.strip()}"
    return None


def _spec_lint_errors(repo_path: Path, evidence: str) -> list[str]:
    """Legacy-layout spec lint for a Markdown evidence file; other evidence is not checked."""
    from .specs import lint_design_spec

    path = repo_path / evidence
    if not evidence.endswith(".md") or not path.is_file():
        return []
    config = resolve_effective_config(repo_path, write=False).config.to_dict()
    if project_settings(config).layout != "legacy":
        return []
    return lint_design_spec(path, repo_path)


def _open_questions(repo_path: Path, workflow_id: str) -> list[tuple[str, str]]:
    """(`<path>:<line>: TQ-<n>`, lane) for each open technical question in the workflow's design doc; the lane is "" for a question not marked `(lane <name>)`."""
    from .specs import SpecsError, design_doc, sdd_config, shown, technical_questions

    if not (repo_path / ".agent-workflow/config.yaml").is_file():
        return []
    config = resolve_effective_config(repo_path, write=False).config.to_dict()
    design = design_doc(repo_path, sdd_config(config), workflow_id)
    if design is None:
        return []
    try:
        questions, _ = technical_questions(design)
    except (OSError, UnicodeDecodeError) as error:
        raise SpecsError(f"{shown(repo_path, design)}: cannot read the design doc: {error}") from error
    return [(f"{shown(repo_path, design)}:{item.line}: {item.id}", item.lane)
            for item in questions if not item.decision]



def _plan_path(root: Path, value: str | None) -> Path | None:
    if not value:
        return None
    candidate = Path(value)
    candidate = candidate if candidate.is_absolute() else root / candidate
    return candidate if candidate.is_file() else None


def _lane_question_refusal(plan: Path | None, marked: Sequence[tuple[str, str]]) -> str | None:
    """Why plan-approved refuses open questions marked for a lane: no plan file to read its `## Lanes` from,
    or a lane the plan does not declare; None when the plan declares every lane."""
    from .team import plan_lanes

    if plan is None:
        return ("plan-approved refused: questions marked for a lane need the plan file as --plan or --evidence\n"
                + "\n".join(f"{label} (lane {lane})" for label, lane in marked))
    declared = {lane.name for lane in plan_lanes(plan)}
    undeclared = [f"{label} (lane {lane})" for label, lane in marked if lane not in declared]
    if undeclared:
        return "plan-approved refused: questions marked for a lane the plan does not declare\n" + "\n".join(undeclared)
    return None


def _record_command(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    event_type, base_payload = _RECORDABLE_GATES[args.gate]
    if len(args.evidence) > 1 and args.gate != "shipped":
        return {"status": "error", "message": "only shipped takes several --evidence values"}, 2
    evidence = ", ".join(args.evidence)
    if args.epic and args.gate != "orchestration-ready":
        return {"status": "error", "message": "--epic applies only to orchestration-ready"}, 2
    if args.gate == "orchestration-ready" and args.epic:
        root = Path(args.repository).resolve()
        shown, cause = _beads_json(root, ["show", args.epic])
        record = shown[0] if isinstance(shown, list) and len(shown) == 1 else shown
        if cause is None and isinstance(record, Mapping) and is_prep(record):
            return {"status": "rejected", "message": f"orchestration-ready refused: {args.epic} is a prep task, not implementation work"}, 1
    if args.gate == "requirement-confirmed":
        errors = _spec_lint_errors(Path(args.repository).resolve(), evidence)
        if errors:
            return {"status": "rejected", "message": "requirement-confirmed refused: spec lint failed\n"
                    + "\n".join(errors)}, 1
        # Team mode also checks the spec a PR resolves to (authorize_record); evidence is then a URL.
        mismatch = epic_kind.lookup(Path(args.repository).resolve(), args.workflow_id, args.spec or evidence)[1]
        if mismatch:
            return {"status": "rejected", "message": f"requirement-confirmed refused: {mismatch}"}, 1
    if args.gate == "plan-approved":
        from .specs import SpecsError

        try:
            open_questions = _open_questions(Path(args.repository).resolve(), args.workflow_id)
        except SpecsError as error:
            return {"status": "error", "message": str(error)}, 2
        unmarked = [label for label, lane in open_questions if not lane]
        if unmarked:
            return {"status": "rejected", "message": "plan-approved refused: open technical questions\n"
                    + "\n".join(unmarked)}, 1
        marked = [(label, lane) for label, lane in open_questions if lane]
        if marked:
            root = Path(args.repository).resolve()
            refusal = _lane_question_refusal(_plan_path(root, args.plan) or _plan_path(root, evidence), marked)
            if refusal:
                return {"status": "rejected", "message": refusal}, 1
        located = workspace.locate(Path(args.repository).resolve())
        if located.workspace is not None:
            plan = _plan_path(located.root, args.plan) or _plan_path(located.root, evidence)
            if plan is None:
                return {"status": "rejected",
                        "message": "plan-approved refused: a workspace needs the plan file as --plan or --evidence"}, 1
            from .team import check_plan_repos

            errors = check_plan_repos(located.workspace, plan)
            if errors:
                return {"status": "rejected",
                        "message": "plan-approved refused: workspace tracks\n" + "\n".join(errors)}, 1
    store = _get_event_store(Path(args.repository).resolve())
    actor, team_payload = args.actor, {}
    team = team_for_repo(Path(args.repository).resolve())
    if team is not None:
        from .team import TeamError, TeamRejected, authorize_record
        from .team_host import HostUnavailable

        try:
            actor, team_payload = authorize_record(Path(args.repository).resolve(), team, args.gate.replace("-", "_"),
                                                   args.evidence, actor=args.actor, plan=args.plan,
                                                   spec=args.spec, workflow_id=args.workflow_id)
        except (TeamError, HostUnavailable) as error:
            return {"status": "error", "message": str(error)}, 2
        except TeamRejected as rejected:
            return {"status": "rejected", "message": str(rejected), "reasons": rejected.reasons}, 1
    elif not actor:
        return {"status": "error", "message": "--actor is required"}, 2
    payload = {**base_payload, "evidence": evidence, **team_payload}
    unsigned = None
    if args.gate == "requirement-confirmed":
        from .signoff import signed_requirements

        requirements, unsigned = signed_requirements(Path(args.repository).resolve(), args.workflow_id,
                                                     str(team_payload.get("merge_commit") or ""))
        if requirements is not None:
            payload["requirements"] = requirements
            if team_payload:
                team_payload = {**team_payload, "requirements": requirements}
    if args.epic:
        payload["epic"] = args.epic
    key = f"{args.workflow_id}:{args.gate}:{evidence}"
    try:
        with store.transaction() as tx:
            refusal = _record_refusal(Path(args.repository).resolve(), tx.events, args)
            if refusal is not None:
                return refusal
            prior = list(tx.events)
            # The event id covers the payload, so a later record that finds the list adds it as a new event; one that
            # does not find it must not replace a sign-off that already lists the requirements.
            kept = args.gate == "requirement-confirmed" and "requirements" not in payload and any(
                e.idempotency_key == key and "requirements" in (e.payload or {}) for e in prior)
            appended = not kept and tx.append(WorkflowEvent.create(event_type=event_type, workflow_id=args.workflow_id,
                                                                   actor=actor, payload=payload, idempotency_key=key))
    except (EventPersistenceError, RuntimeError, OSError) as error:
        return {"status": "error", "message": f"{args.gate} not recorded for {args.workflow_id}: {error}"}, 1
    bind_session(store, args.workflow_id, start=getattr(args, "start", None))
    warning = None if kept else unsigned
    if team is not None and appended and (team_payload or args.gate == "orchestration-ready"):
        shared = _share_gate(Path(args.repository).resolve(), prior, args, actor, team_payload)
        warning = "; ".join(w for w in (warning, shared) if w) or None
    if appended and args.epic:
        started = _start_epic(Path(args.repository).resolve(), args.epic, team)
        warning = "; ".join(w for w in (warning, started) if w) or None
    result = {
        "status": "recorded" if appended else "already_recorded",
        "gate": args.gate,
        "event_type": event_type,
        "workflow_id": args.workflow_id,
        "message": f"{args.gate} recorded for {args.workflow_id}",
    }
    if warning:
        result["warning"] = warning
    return result, 0


def record_gate(repository: Path, gate: str, evidence: str, *, workflow_id: str, actor: str = "", epic: str = "",
                start: Path | None = None) -> tuple[dict[str, Any], int]:
    """Record one gate from code exactly as `gin record <gate>` does: the same checks, idempotency key, session
    binding, team sharing, and epic start. `repository` is the resolved repository root; the result and exit code
    are those of `gin record`."""
    return _record_command(argparse.Namespace(gate=gate, evidence=[evidence], workflow_id=workflow_id, actor=actor,
                                              epic=epic, plan=None, spec=None, scope_hash=None,
                                              repository=Path(repository), start=start))


def _learn_comment_warning(repo_path: Path, knowledge: Path, epic_record: Mapping[str, Any] | None) -> str | None:
    comments = epic_record.get("comments") if epic_record else None
    if not isinstance(comments, list):
        return None  # no epic record, a tracker failure, or a backend without comments
    learns = [
        item for item in comments
        if isinstance(item, Mapping) and str(item.get("text") or "").lstrip().startswith("[gin learn]")
    ]
    if not learns:
        return None
    try:
        done = subprocess.run(["git", "log", "-1", "--format=%cI", "--", str(knowledge)],
                              cwd=repo_path, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode:
        return None
    output = done.stdout.strip()
    last = None
    if output:
        try:
            last = datetime.fromisoformat(output)
        except ValueError:
            return None
    pending = []
    for item in learns:
        raw_created = item.get("created_at")
        if not raw_created or not isinstance(raw_created, str):
            pending.append(item)
            continue
        try:
            created = datetime.fromisoformat(raw_created)
        except ValueError:
            pending.append(item)
            continue
        if created.tzinfo is None:
            pending.append(item)
            continue
        if last is None or created > last:
            pending.append(item)
    if not pending:
        return None
    shown = knowledge.relative_to(repo_path).as_posix() if knowledge.is_relative_to(repo_path) else knowledge
    return f"{len(pending)} learn comments not yet in {shown}; reconcile knowledge (learn) before ship"


def _knowledge_warning(repo_path: Path, config: Any, events: Sequence[WorkflowEvent] | None,
                       workflow_id: str, gates: Mapping[str, bool | None],
                       epic: str | None = None, epic_record: Mapping[str, Any] | None = None) -> str | None:
    """Ship-time reminder: no commit touched the knowledge directory since orchestration-ready."""
    if not gates.get("implementation_complete"):
        return None
    try:
        knowledge = resolve_artifact(config, "knowledge")
    except ArtifactResolutionError:
        return None
    try:
        name = tasks_backend(repo_path)
    except ConfigValidationError:
        return None
    if name == "beads":
        return _learn_comment_warning(repo_path, knowledge, epic_record)

    ready = [e for e in events or () if e.workflow_id == workflow_id and e.event_type == "orchestration.ready"]
    if not ready:
        return None
    since = ready[-1].timestamp
    try:
        done = subprocess.run(["git", "log", f"--since={since}", "--format=%H", "--", str(knowledge)],
                              cwd=repo_path, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode or done.stdout.strip():
        return None
    shown = knowledge.relative_to(repo_path).as_posix() if knowledge.is_relative_to(repo_path) else knowledge
    return f"no commit changed {shown} since orchestration-ready ({since}); reconcile knowledge (learn) before ship"


def state_payload(repo_path: Path, workflow_id: str, *, start: Path | None = None, scope_hash: str | None = None,
                  bind: bool = True, warnings: bool = True,
                  record: dict[str, Any] | None = None) -> tuple[dict[str, Any], int]:
    """The payload of `gin state` and its exit code. `gin prime` passes bind=False, because it never writes, and
    warnings=False, which skips the knowledge and learn-comment checks, and `record`, which receives the workflow
    bead's `show` row when team mode reads it."""
    resolved_config = resolve_effective_config(repo_path, write=False)
    config = resolved_config.config

    team = load_team(config.to_dict())
    unshared: list[str] = []

    if bind:
        event_store = _get_event_store(repo_path)
    else:  # read only: no runtime directory is created, and a missing one holds no event
        event_store = WorkflowEventStore(main_checkout(repo_path) / ".agent-workflow" / "runtime" / "events.jsonl")
    scope_hash = scope_hash or _resolve_scope_hash(repo_path)

    warn_epic: str | None = None
    epic_record: Mapping[str, Any] | None = None
    events, log_error = _read_events(event_store) if event_store.path.parent.is_dir() else ([], None)
    if events is not None and bind:
        bound = bind_session(event_store, workflow_id, events, start=start)
        if bound is not None:
            events = [*events, bound]
    if events is None:
        gates_state: dict[str, bool | None] = {gate: None for _, gate in _STAGE_GATES}
        causes, waivers = [log_error], {}
    else:
        gates_state = _process_gate_state(events, workflow_id)
        recorded = _recorded_epic(events, workflow_id)
        shared_epic, shared, shared_cause = "", {}, None
        shared_waived: dict[str, Mapping[str, Any]] = {}
        try:
            share = team is not None and tasks_backend(repo_path) == "beads"
        except ConfigValidationError as error:
            share, shared_cause = False, f"tracker unavailable: {error}"
        if share:
            from .team_beads import shared_gates

            shared_epic, shared, shared_cause = shared_gates(repo_path, workflow_id, recorded, record)
            for gate in ("requirement_confirmed", "plan_approved", "orchestration_ready"):
                if gate in shared and isinstance(shared[gate], Mapping) and shared[gate].get("waived"):
                    shared_waived[gate] = shared[gate]
                elif gate in shared:
                    gates_state[gate] = True
        warn_epic = shared_epic or recorded or None
        delivery, standalone, tracker_error, epic_record = _delivery_state(repo_path, events, workflow_id,
                                                                           epic=shared_epic or None)
        if "shipped" in shared and standalone:
            delivery["shipped"] = delivery["implementation_complete"]
        if shared_epic and shared_epic != recorded and standalone:
            # A childless bead found only through the tracker may be an epic still in discuss or plan;
            # its requirement and plan gates come from its `gates` metadata, not from being standalone.
            standalone = False
        gates_state.update(delivery)
        for gate in ("requirement_confirmed", "plan_approved"):
            if standalone:
                gates_state[gate] = True
            elif standalone is None and not gates_state[gate]:
                gates_state[gate] = None
        causes = [f"tracker unavailable: {tracker_error}"] if tracker_error else []
        if shared_cause:
            causes.append(shared_cause)
        elif share and not shared_epic:
            unshared = [f"gate {gate} proven locally; no epic bead to share it" for gate in
                        dict.fromkeys(_SHARED_EVENTS[event.event_type] for event in _proven_locally(events, workflow_id))]
        waivers = waivers_from_events(events, workflow_id=workflow_id, scope_hash=scope_hash)
        for gate, entry in shared_waived.items():
            waivers.setdefault(gate, GateWaiver(
                gate=gate, gate_class=GateClass.PROCESS, reason=str(entry.get("reason") or "").strip() or "waived",
                scope_hash=scope_hash, waived_by=str(entry.get("waived_by") or "").strip() or "unknown"))

    state: dict[str, Any] = {
        "workflow_id": workflow_id,
        "audit_event_store": event_store,
        "scope_hash": scope_hash,
        "waivers": waivers,
        "unknown_causes": causes,
        **gates_state,
    }
    decision = route_next_stage(state, config)

    gates_status: dict[str, str] = {}
    for stage, gate in _STAGE_GATES:
        status = _gate_status(state, gate, waivers)
        gates_status[gate] = f"waived({waivers[gate].reason})" if status == "waived" else status

    catalog_payload = None
    if config.harness:
        catalog = catalog_for(config.to_dict(), config.harness)
        catalog_payload = {"harness": config.harness, "models": list(catalog.models), "efforts": list(catalog.efforts)}

    payload = {
        "stage": decision.stage,
        "decision": decision.decision,
        "harness": config.harness,
        "is_session_harness_override": config.is_session_harness_override,
        "original_harness": config.original_harness if config.is_session_harness_override else None,
        "catalog": catalog_payload,
        "gates": gates_status,
        "epic": _recorded_epic(events or (), workflow_id) or None,
        "evidence": list(decision.evidence),
        "remedies": list(decision.remedies),
        "project": {**project_settings(config.to_dict()).to_dict(),
                    "team": team_summary(repo_path, team)},
        "workspace": workspace.summary(workspace.locate(start or repo_path)),
        "warnings": [w for w in ((RETIRED_KEYS_NOTICE if retired_keys(config.to_dict()) else None),
                                 (USAGE_IGNORED_NOTICE if "usage" in config.to_dict() else None), *causes, *unshared,
                                 (_knowledge_warning(repo_path, config, events, workflow_id, gates_state,
                                                     epic=warn_epic, epic_record=epic_record) if warnings else None)) if w],
        "recent_quick": [
            {"timestamp": event.timestamp, "evidence": event.payload.get("evidence", "")}
            for event in events or ()
            if event.workflow_id == workflow_id and event.event_type == "quick.completed"
        ][-5:],
        "review_waivers": [
            {"task_id": event.task_id, "reason": event.payload.get("reason", ""), "actor": event.actor,
             "head": event.payload.get("head", "")}
            for event in events or ()
            if event.workflow_id == workflow_id and event.event_type == "review.waived"
        ],
        "sessions": bound_sessions(events or (), workflow_id),
    }

    exit_code = 0 if decision.decision == "route" else 1
    return payload, exit_code


def _state_command(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    return state_payload(Path(args.repository).resolve(), getattr(args, "workflow_id", None) or "default-workflow",
                         start=getattr(args, "start", None), scope_hash=getattr(args, "scope_hash", None))



def _unblock_command(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    repo_path = Path(args.repository).resolve()
    event_store = _get_event_store(repo_path)
    workflow_id = getattr(args, "workflow_id", None) or "default-workflow"
    scope_hash = getattr(args, "scope_hash", None) or _resolve_scope_hash(repo_path)
    actor = args.actor
    reason = args.reason

    if not reason.strip():
        return {"status": "error", "message": "--reason is required"}, 1

    team = team_for_repo(repo_path)
    if team is not None:
        from .team import TeamError, authorize_waiver

        # A kind that cannot be read comes back as capability, the default policy.
        kind = epic_kind.lookup(repo_path, workflow_id, None)[0] if args.gate == "requirement_confirmed" else None
        try:
            actor = authorize_waiver(repo_path, team, None if args.clear_blocker else args.gate, actor=actor, kind=kind)
        except TeamError as error:
            return {"status": "error", "message": str(error)}, 2
    elif not actor:
        return {"status": "error", "message": "--actor is required"}, 2

    if getattr(args, "clear_blocker", False):
        event = WorkflowEvent.create(
            event_type="blocker.cleared",
            workflow_id=workflow_id,
            payload={"reason": reason, "cleared_by": actor},
            actor=actor,
        )
        event_store.append(event)
        bind_session(event_store, workflow_id, start=getattr(args, "start", None))
        return {
            "status": "success",
            "message": f"Blocker cleared. Recorded event {event.event_id}",
            "event_id": event.event_id,
        }, 0

    gate = getattr(args, "gate", None)
    if not gate:
        return {
            "status": "error",
            "message": "Either --gate or --clear-blocker must be specified",
        }, 1

    if gate == "verification_passed":
        return {"status": "error", "message": REMOVED_VERIFY_MESSAGE}, 2

    if gate in NON_WAIVABLE_GATES:
        return {"status": "error", "message": f"Gate '{gate}' is non-waivable."}, 1

    try:
        gate_class = classify_gate(gate)
    except ValueError as err:
        return {"status": "error", "message": str(err)}, 1

    follow_up = getattr(args, "follow_up", None)
    if gate_class == GateClass.SAFETY and not (follow_up and follow_up.strip()):
        return {
            "status": "error",
            "message": f"Safety gate '{gate}' requires --follow-up task ID.",
        }, 1

    try:
        waiver = GateWaiver(
            gate=gate,
            gate_class=gate_class,
            reason=reason,
            scope_hash=scope_hash,
            waived_by=actor,
            follow_up_task_id=follow_up if follow_up else None,
        )
        event = build_waiver_event(waiver, workflow_id=workflow_id)
        event_store.append(event)
        bind_session(event_store, workflow_id, start=getattr(args, "start", None))
    except (ValueError, TypeError) as err:
        return {"status": "error", "message": str(err)}, 1

    result = {
        "status": "success",
        "message": f"Waived gate '{gate}'. Recorded event {event.event_id}",
        "event_id": event.event_id,
        "gate": gate,
    }
    if team is not None:
        prior, _ = _read_events(event_store)
        warning = _share_waiver(repo_path, prior or (), workflow_id, waiver, actor)
        if warning is not None:
            result["warning"] = warning
    return result, 0


_QUICK_COMMANDS = {"easy": ("lint", "typecheck", "test"), "standard": ("lint", "typecheck", "test", "build"),
                   "strict": ("lint", "typecheck", "test", "build", "e2e")}


def _quick_check_command(args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    repo_path = Path(args.repository).resolve()
    located = workspace.locate(getattr(args, "start", repo_path))
    config = resolve_effective_config(located.root, write=False).config
    settings = project_settings(config.to_dict())
    verify_commands = dict(located.entry.checks) if located.entry is not None else dict(settings.verify_commands)
    allowed = _QUICK_COMMANDS[settings.rigor]
    if settings.run_at == "host":
        allowed = tuple(name for name in allowed if name in ("lint", "typecheck"))
    commands = {k: v for k, v in verify_commands.items() if k in allowed and v}
    if located.entry is None:
        for package in settings.packages:
            checks = (package.get("verify") or {}).get("checks") or {}
            commands.update({f"{package['path']}:{name}": checks[name] for name in allowed if checks.get(name)})
    base = {"rigor": settings.rigor, "verify_commands": commands, "run_at": settings.run_at,
            "review": settings.review}
    if settings.rigor == "strict":
        store = _get_event_store(repo_path)
        waivers = collect_waivers(store, workflow_id=args.workflow_id,
                                  scope_hash=getattr(args, "scope_hash", None) or _resolve_scope_hash(repo_path))
        if "requirement_confirmed" not in waivers:
            return {**base, "decision": "refused",
                    "reason": "strict rigor requires /discuss; waive requirement_confirmed with gin unblock to use /quick"}, 4
    if args.changed_files > settings.quick_max_files or args.modules > 1:
        return {**base, "decision": "escalate",
                "reason": f"{args.changed_files} files / {args.modules} modules exceeds quick limits "
                          f"({settings.quick_max_files} files, 1 module); use the full lifecycle"}, 3
    return {**base, "decision": "allowed", "reason": "within quick limits"}, 0


def _call(handler, args: argparse.Namespace) -> tuple[dict[str, Any], int]:
    try:
        args.start = Path(args.repository) if args.repository is not None else Path.cwd()
        args.repository = workspace.repository_root(args.repository)
        return handler(args)
    except (ConfigValidationError, workspace.WorkspaceError) as error:
        return {"status": "error", "message": str(error)}, 2


def main(arguments: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if arguments is None else arguments)
    if not argv:
        print("usage: gin {state,unblock,record,quick-check} ...", file=sys.stderr)
        return 2

    command = argv[0]
    if command not in ("state", "unblock", "record", "quick-check"):
        print(f"unknown command: {command}", file=sys.stderr)
        return 2

    parser = argparse.ArgumentParser(prog=f"gin {command}")
    parser.add_argument("--repository", type=Path, default=None)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--workflow-id", default="default-workflow")
    parser.add_argument("--scope-hash")

    if command == "state":
        try:
            args = parser.parse_args(argv[1:])
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 2
        payload, exit_code = _call(_state_command, args)
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        elif exit_code == 2 and payload.get("status") == "error":
            print(f"error: {payload['message']}", file=sys.stderr)
        else:
            print(f"Lifecycle Stage: {payload.get('stage')}")
            print(f"Routing Decision: {payload.get('decision')}")
            if payload.get("is_session_harness_override"):
                print(f"Main Harness: {payload.get('harness')} (Session Override, Configured: {payload.get('original_harness')})")
            else:
                print(f"Main Harness: {payload.get('harness')}")
            print("\nGates:")

            for gate, status in payload.get("gates", {}).items():
                print(f"  - {gate}: {status}")
            print("\nEvidence:")
            for ev in payload.get("evidence", []):
                print(f"  - {ev}")
            print("\nRemedies:")
            for rem in payload.get("remedies", []):
                print(f"  - {rem}")
            for warn in payload.get("warnings", []):
                print(f"Warning: {warn}")
        return exit_code

    if command == "quick-check":
        parser.add_argument("--changed-files", type=int, required=True)
        parser.add_argument("--modules", type=int, default=1,
                            help="source modules the change touches; a module's tests and docs count as that module")
        try:
            args = parser.parse_args(argv[1:])
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 2
        payload, exit_code = _call(_quick_check_command, args)
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        elif exit_code == 2 and payload.get("status") == "error":
            print(f"error: {payload['message']}", file=sys.stderr)
        else:
            print(f"{payload['decision']}: {payload['reason']}")
            print(f"Rigor: {payload['rigor']}; review: {payload['review']}")
            for name, command_line in payload["verify_commands"].items():
                print(f"  - {name}: {command_line}")
        return exit_code

    if command == "unblock":
        parser.add_argument("--gate")
        parser.add_argument("--reason", required=True)
        parser.add_argument("--actor", default="", help="required unless team mode derives it from git user.email")
        parser.add_argument("--follow-up", dest="follow_up")
        parser.add_argument("--clear-blocker", action="store_true")

        try:
            args = parser.parse_args(argv[1:])
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 2

        payload, exit_code = _call(_unblock_command, args)
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            if exit_code == 0:
                print(payload.get("message", "Success"))
                if payload.get("warning"):
                    print(f"warning: {payload['warning']}", file=sys.stderr)
            else:
                print(f"error: {payload.get('message', 'Failed')}", file=sys.stderr)
        return exit_code

    if command == "record":
        if argv[1:2] == ["verification-passed"]:
            print(f"error: {REMOVED_VERIFY_MESSAGE}", file=sys.stderr)
            return 2
        parser.add_argument("gate", choices=tuple(_RECORDABLE_GATES))
        parser.add_argument("--evidence", required=True, action="append",
                            help="repeatable for shipped: one pull request URL per repository")
        parser.add_argument("--actor", default="", help="required unless team mode derives it from git user.email")
        parser.add_argument("--plan", help="team mode: the plan file a plan-approved PR approves")
        parser.add_argument("--spec", help="team mode: the spec file a requirement-confirmed PR approves")
        parser.add_argument("--epic", default="", help="parent bead whose closed children prove implementation_complete")
        try:
            args = parser.parse_args(argv[1:])
        except SystemExit as e:
            return e.code if isinstance(e.code, int) else 2
        payload, exit_code = _call(_record_command, args)
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        elif exit_code:
            print(f"error: {payload['message']}", file=sys.stderr)
        else:
            print(payload["message"])
            if payload.get("warning"):
                print(f"warning: {payload['warning']}", file=sys.stderr)
        return exit_code

    return 2
