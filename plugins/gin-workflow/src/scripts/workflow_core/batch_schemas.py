"""JSON schemas of the batch-draft workflow: the drafter result, the checker result, and the returned summary."""

from __future__ import annotations

from typing import Any

from .schemas import validate_instance

_NULLABLE_STRING = {"type": ["string", "null"]}
_CLASSES = ["evidence", "assumed", "asked"]

_QUESTION: dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["id", "text", "class", "answer", "citation", "options", "tq"],
    "properties": {
        "id": {"type": "string"},
        "text": {"type": "string"},
        "class": {"enum": list(_CLASSES)},
        "answer": _NULLABLE_STRING,
        "citation": _NULLABLE_STRING,
        "options": {"type": "array", "minItems": 2, "items": {"type": "string"}},
        "tq": _NULLABLE_STRING,
    },
}

_SHOWN_QUESTION: dict[str, Any] = {
    **_QUESTION,
    "required": [*_QUESTION["required"], "rejected"],
    "properties": {**_QUESTION["properties"], "rejected": {"type": "boolean"}},
}


def _strings() -> dict[str, Any]:
    return {"type": "array", "items": {"type": "string"}}


DRAFT_RESULT: dict[str, Any] = {
    "type": "object", "additionalProperties": False,
    "required": ["status", "epic", "file", "commits", "points", "check", "questions", "cause"],
    "properties": {
        "status": {"enum": ["done", "failed"]},
        "epic": {"type": "string"},
        "file": _NULLABLE_STRING,
        "commits": _strings(),
        "points": _NULLABLE_STRING,
        "check": {"type": "object", "additionalProperties": False, "required": ["command", "passed"],
                  "properties": {"command": {"type": "string"}, "passed": {"type": "boolean"}}},
        "questions": {"type": "array", "items": _QUESTION},
        "cause": _NULLABLE_STRING,
    },
}

CHECK_RESULT: dict[str, Any] = {
    "type": "object", "additionalProperties": False, "required": ["epic", "verdicts"],
    "properties": {
        "epic": {"type": "string"},
        "verdicts": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["id", "supported"],
            "properties": {"id": {"type": "string"}, "supported": {"type": "boolean"}}}},
    },
}

SUMMARY: dict[str, Any] = {
    "type": "object", "additionalProperties": False, "required": ["stage", "epics", "pending"],
    "properties": {
        "stage": {"enum": ["spec", "plan"]},
        "epics": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["epic", "state", "cause", "file", "commits", "points", "questions"],
            "properties": {
                "epic": {"type": "string"},
                "state": {"enum": ["drafted", "failed"]},
                "cause": _NULLABLE_STRING,
                "file": _NULLABLE_STRING,
                "commits": _strings(),
                "points": _NULLABLE_STRING,
                "questions": {"type": "array", "items": _SHOWN_QUESTION},
            }}},
        "pending": _strings(),
    },
}


def validate_draft(value: object) -> None:
    validate_instance(value, DRAFT_RESULT, label="draft result")  # type: ignore[arg-type]


def validate_check(value: object) -> None:
    validate_instance(value, CHECK_RESULT, label="check result")  # type: ignore[arg-type]


def validate_summary(value: object) -> None:
    validate_instance(value, SUMMARY, label="batch summary")  # type: ignore[arg-type]
