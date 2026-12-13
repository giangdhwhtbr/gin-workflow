"""JSON schemas for the results of the execute workflow: developer, reviewer, and the returned summary."""

from __future__ import annotations

from typing import Any

from .schemas import validate_instance

STATES = ("approved", "needs_clarification", "changes_requested", "failed", "blocked")

_SHA = {"type": "string", "pattern": "^[0-9a-f]{7,40}$"}
_VERDICT = {"enum": ["approved", "changes_requested"]}
_FACT = {"type": "object", "additionalProperties": False, "required": ["fact", "evidence"],
         "properties": {"fact": {"type": "string"}, "evidence": {"type": "string"}}}


def _strings() -> dict[str, Any]:
    return {"type": "array", "items": {"type": "string"}}


DEVELOPER_RESULT: dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["status", "task_id", "summary", "base", "changed_files", "commits", "tests", "evidence",
                 "question", "blockers", "self_check"],
    "properties": {
        "status": {"enum": ["done", "needs_clarification", "failed", "blocked"]},
        "task_id": {"type": "string"},
        "summary": {"type": "string", "maxLength": 600},
        "base": _SHA,
        "changed_files": _strings(),
        "commits": {"type": "array", "items": _SHA},
        "tests": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["command", "status"],
            "properties": {"command": {"type": "string"}, "status": {"enum": ["passed", "failed", "not_run"]}}}},
        "evidence": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["command", "output"],
            "properties": {"command": {"type": "string"}, "output": {"type": "string", "maxLength": 400}}}},
        "question": {"type": ["string", "null"]},
        "blockers": _strings(),
        "self_check": {"enum": ["recorded", "skipped"]},
        "knowledge_candidates": {"type": "array", "items": _FACT},
    },
}

REVIEWER_RESULT: dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["task_id", "spec", "code", "findings", "notes", "recorded", "head"],
    "properties": {
        "task_id": {"type": "string"},
        "spec": _VERDICT,
        "code": _VERDICT,
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "severity", "summary", "location", "fix"],
            "properties": {"id": {"type": "string"}, "severity": {"enum": ["CRITICAL", "IMPORTANT"]},
                           "summary": {"type": "string"}, "location": {"type": "string"}, "fix": {"type": "string"}}}},
        "notes": _strings(),
        "recorded": {"type": "boolean"},
        "head": _SHA,
    },
}

SUMMARY: dict[str, Any] = {
    "type": "object", "additionalProperties": False, "required": ["workflow_id", "epic", "tracks"],
    "properties": {
        "workflow_id": {"type": "string"},
        "epic": {"type": "string"},
        "tracks": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["id", "state", "commits", "tests", "review", "question", "blocker", "cause",
                         "open_findings", "learn"],
            "properties": {
                "id": {"type": "string"},
                "state": {"enum": list(STATES)},
                "commits": _strings(),
                "tests": {"type": "array", "items": {
                    "type": "object", "required": ["command", "status"],
                    "properties": {"command": {"type": "string"}, "status": {"type": "string"}}}},
                "review": {
                    "type": "object", "additionalProperties": False,
                    "required": ["mode", "spec", "code", "cycles", "actor"],
                    "properties": {"mode": {"enum": ["self_check", "independent", None]},
                                   "spec": {"enum": ["approved", "changes_requested", None]},
                                   "code": {"enum": ["approved", "changes_requested", None]},
                                   "cycles": {"type": "integer", "minimum": 0},
                                   "actor": {"type": ["string", "null"]}}},
                "question": {"type": ["string", "null"]},
                "blocker": {"type": ["string", "null"]},
                "cause": {"type": ["string", "null"]},
                "open_findings": {"type": "array", "items": {
                    "type": "object", "required": ["id", "summary", "location"],
                    "properties": {"id": {"type": "string"}, "summary": {"type": "string"},
                                   "location": {"type": "string"}}}},
                "learn": {"type": "array", "items": {
                    "type": "object", "required": ["fact", "evidence"],
                    "properties": {"fact": {"type": "string"}, "evidence": {"type": "string"}}}},
            }}},
    },
}


def validate_developer(value: object) -> None:
    validate_instance(value, DEVELOPER_RESULT, label="developer result")  # type: ignore[arg-type]


def validate_reviewer(value: object) -> None:
    validate_instance(value, REVIEWER_RESULT, label="reviewer result")  # type: ignore[arg-type]


def validate_summary(value: object) -> None:
    validate_instance(value, SUMMARY, label="execute summary")  # type: ignore[arg-type]
