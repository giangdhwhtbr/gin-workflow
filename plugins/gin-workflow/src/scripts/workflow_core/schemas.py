"""Versioned JSON schemas and dependency-aware validation."""

from __future__ import annotations

from typing import Any, Mapping

from . import schema_check
from .epic_kind import KINDS


SUPPORTED_SCHEMA_VERSION = "2.11"
SUPPORTED_CONFIG_VERSIONS = ("2.3", "2.4", "2.5", "2.6", "2.7", "2.8", "2.9", "2.10", "2.11")


def version_key(version: str) -> tuple[int, ...]:
    """Order dotted versions numerically, so "2.10" follows "2.9"."""
    return tuple(int(part) for part in str(version).split("."))

_SHAPES = ["frontend", "backend", "fullstack", "library"]
_ROLES = {"type": "array", "uniqueItems": True, "items": {"type": "string", "minLength": 1}}
_POLICY = {"type": "object", "properties": {"all": _ROLES, "any": _ROLES}, "additionalProperties": False,
           "minProperties": 1}
_HOST = {"const": "host"}  # the host enforces approvals; gin checks the pull request only
_GATE = {"anyOf": [_ROLES, _POLICY, _HOST]}
_KIND_MAP = {"type": "object", "required": ["capability"], "properties": {kind: _GATE for kind in KINDS},
             "additionalProperties": False}
# Accepts what anyOf [_ROLES, _POLICY, _HOST, _KIND_MAP] accepts; an object without `all`/`any` is checked as a kind map
# only, so its error names the missing `capability` or the unknown key instead of "not valid under any".
_REQUIREMENT = {"if": {"type": "object", "propertyNames": {"not": {"enum": ["all", "any"]}}}, "then": _KIND_MAP,
                "else": _GATE}
_TEAM = {
    "type": "object",
    "required": ["members"],
    "properties": {
        "host": {"enum": ["github", "gitlab", "gitea", "codecommit"]},
        "commit_convention": {"enum": ["conventional", "none"]},
        "members": {
            "type": "object",
            "minProperties": 1,
            "propertyNames": {"pattern": "^[^@\\s]+@[^@\\s]+$"},
            "additionalProperties": {
                "type": "object",
                "required": ["roles", "login"],
                "properties": {"roles": {**_ROLES, "minItems": 1}, "login": {"type": "string", "minLength": 1},
                               "aws_identity": {"type": "string", "minLength": 1},
                               "agent": {"type": "boolean"}},
                "additionalProperties": False,
            },
        },
        "areas": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["paths", "lead"],
                "properties": {"paths": {**_ROLES, "minItems": 1}, "lead": {"type": "string", "minLength": 1},
                               "roles": _ROLES},
                "additionalProperties": False,
            },
        },
        "approvals": {
            "type": "object",
            "properties": {
                "requirement_confirmed": _REQUIREMENT,
                "plan_approved": {"anyOf": [{"const": "area_lead"}, _ROLES, _POLICY, _HOST]},
                "ship": _GATE,
                "verification_passed": _GATE,  # deprecated: mapped to ship
                "roadmap": _GATE,
            },
            "additionalProperties": False,
        },
        "permissions": {"type": "object", "properties": {"milestone": _ROLES}, "additionalProperties": False},
        "beads_sync": {
            "type": "object",
            "required": ["remote"],
            "properties": {"remote": {"type": "string", "minLength": 1}},
            "additionalProperties": False,
        },
        "strict": {"type": "boolean"},
        "claim_ttl_hours": {"type": "integer", "minimum": 1},
    },
    "additionalProperties": False,
}
_CHECKS = {"type": "object", "propertyNames": {"enum": ["lint", "typecheck", "test", "build", "e2e"]},
           "additionalProperties": {"type": "string"}}

_WORKSPACE = {
    "type": "object",
    "required": ["repos"],
    "properties": {
        "repos": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["path", "url"],
                "properties": {
                    "path": {"type": "string", "minLength": 1},
                    "url": {"type": "string", "minLength": 1},
                    "shape": {"enum": ["frontend", "backend", "library", "qa", "beads"]},
                    "frozen": {"type": "boolean"},
                    "default_branch": {"type": "string", "minLength": 1},
                    "verify": {"type": "object", "properties": {"checks": _CHECKS}, "additionalProperties": False},
                    "rules": {"type": "object", "properties": {"packs": {"type": "array", "items": {"type": "string", "minLength": 1}}}, "additionalProperties": False},
                },
                "additionalProperties": False,
            },
        },
    },
    "additionalProperties": False,
}


_STRINGS: dict[str, Any] = {"type": "array", "items": {"type": "string", "minLength": 1}}


CONFIG_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["schema_version"],
    "properties": {
        "schema_version": {"enum": list(SUPPORTED_CONFIG_VERSIONS)},
        "workflow_version": {"type": "string"},
        "setup_cli_version": {"type": "string"},
        "orchestrator": {"type": "object"},
        "artifacts": {
            "type": "object",
            "properties": {
                "layout": {"enum": ["legacy", "sdd"]},
                "spec_review": {"enum": ["chat", "pr"]},
                "test_globs": {"type": "array", "uniqueItems": True, "items": {"type": "string", "minLength": 1}},
            },
            "propertyNames": {
                "enum": ["plans", "beads", "worktrees", "knowledge", "evidence", "runtime",
                         "layout", "specs", "changes", "adr", "codebase", "explain", "delivery", "spec_review",
                         "test_globs"]
            },
            "additionalProperties": {"type": "string", "minLength": 1},
        },
        "model_tiers": {
            "type": "object",
            "additionalProperties": {"type": "string", "minLength": 1},
        },
        "models": {
            "type": "object",
            "propertyNames": {"enum": ["claude", "codex", "antigravity", "opencode", "copilot"]},
            "additionalProperties": {
                "type": "object",
                "required": ["models"],
                "properties": {
                    "models": {"type": "array", "minItems": 1, "uniqueItems": True,
                               "items": {"type": "string", "minLength": 1}},
                    "efforts": {"type": "array", "uniqueItems": True,
                                "items": {"type": "string", "minLength": 1}},
                },
                "additionalProperties": False,
            },
        },
        "capabilities": {"type": "object"},
        "policy": {"type": "object"},
        "routing": {
            "type": "object",
            "properties": {
                "roles": {
                    "type": "object",
                    "additionalProperties": {
                        "type": "object",
                        "required": ["preferred"],
                        "properties": {
                            "preferred": {
                                "type": "array",
                                "minItems": 1,
                                "items": {"type": "string", "minLength": 1},
                            },
                            "fallback": {
                                "type": "array",
                                "items": {"type": "string", "minLength": 1},
                            },
                            "by_tier": {
                                "type": "object",
                                "properties": {
                                    tier: {
                                        "type": "array",
                                        "minItems": 1,
                                        "items": {"type": "string", "minLength": 1},
                                    }
                                    for tier in ("low", "medium", "high")
                                },
                                "additionalProperties": False,
                            },
                            "require_independent": {"type": "boolean"},
                        },
                        "additionalProperties": False,
                    },
                },
                "concurrency": {
                    "type": "object",
                    "additionalProperties": {"type": "integer", "minimum": 1},
                },
                "queue": {
                    "type": "object",
                    "properties": {
                        "max_wait_seconds": {"type": "number", "minimum": 0},
                    },
                    "additionalProperties": False,
                },
                "worker": {
                    "type": "object",
                    "properties": {
                        "timeout_seconds": {"type": "number", "exclusiveMinimum": 0},
                        "max_retries": {"type": "integer", "minimum": 0},
                    },
                    "additionalProperties": False,
                },
                "circuit_breaker": {
                    "type": "object",
                    "properties": {
                        "failure_threshold": {"type": "integer", "minimum": 1},
                        "cooldown_seconds": {"type": "number", "minimum": 0},
                        "half_open_max_probes": {"type": "integer", "minimum": 1},
                    },
                    "additionalProperties": False,
                },
                "review": {
                    "type": "object",
                    "properties": {
                        "role": {"type": "string", "minLength": 1},
                        "require_independent": {"type": "boolean"},
                        "allow_self_review_fallback": {"type": "boolean"},
                        "max_cycles": {"type": "integer", "minimum": 1},
                        "independence": {"enum": ["provider", "session"]},
                    },
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        },
        "project": {
            "type": "object",
            "properties": {
                "stage": {"enum": ["greenfield", "brownfield", "legacy"]},
                "shape": {"enum": _SHAPES},
                "monorepo": {"type": "boolean"},
                "rigor": {"enum": ["easy", "standard", "strict"]},
                "stack_intent": {"type": "string"},
                "worktree": {"enum": ["never", "parallel", "always"]},
                "review": {"enum": ["self_check", "independent"]},
                "review_ledger": {"type": "boolean"},
                "parity_proof": {"enum": ["off", "warn", "block", False]},
                "qa_check": {"enum": ["off", "warn", "block", False]},
                "auto_execute": {"type": "boolean"},
                "packages": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["path", "shape"],
                        "properties": {
                            "path": {"type": "string", "minLength": 1},
                            "shape": {"enum": _SHAPES},
                            "verify": {
                                "type": "object",
                                "properties": {"checks": _CHECKS},
                                "additionalProperties": False,
                            },
                        },
                        "additionalProperties": False,
                    },
                },
            },
            "additionalProperties": False,
        },
        "provider_mode": {"enum": ["single", "multi"]},
        "verify": {
            "type": "object",
            "properties": {"checks": _CHECKS, "run_at": {"enum": ["track", "push", "host"]},
                           "no_test_paths": {"type": "array", "uniqueItems": True,
                                             "items": {"type": "string", "minLength": 1}}},
            "additionalProperties": False,
        },
        "quick": {
            "type": "object",
            "properties": {"max_files": {"type": "integer", "minimum": 1}},
            "additionalProperties": False,
        },
        "clarify": {
            "type": "object",
            "properties": {"max_questions": {"type": "integer", "minimum": 1}},
            "additionalProperties": False,
        },
        "usage": {
            "type": "object",
            "properties": {"budget_usd": {"type": "number", "exclusiveMinimum": 0}},
            "additionalProperties": False,
        },
        "attachments": {
            "type": "object",
            "properties": {
                "store": {"enum": ["git-ref", "local", "s3"]},
                "max_bytes": {"type": "integer", "minimum": 1},
                "retention_days": {"type": "integer", "minimum": 1},
                "s3": {
                    "type": "object",
                    "properties": {"bucket": {"type": "string", "minLength": 1},
                                   "prefix": {"type": "string"},
                                   "endpoint_url": {"type": "string", "minLength": 1},
                                   "region": {"type": "string", "minLength": 1}},
                    "additionalProperties": False,
                },
            },
            "additionalProperties": False,
        },
        "team": _TEAM,
        "workspace": _WORKSPACE,
        "qa": {
            "type": "object",
            "properties": {"dir": {"type": "string", "minLength": 1},
                           "cases": {"type": "string", "minLength": 1},
                           "guidelines": {"type": "string", "minLength": 1},
                           "e2e": {"type": "string", "minLength": 1}},
            "additionalProperties": False,
        },
        "delivery": {
            "type": "object",
            "properties": {
                "languages": {"type": "array", "minItems": 1, "uniqueItems": True,
                              "items": {"type": "string", "pattern": "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$"}},
                "exclude": _STRINGS,
                "drop_sections": _STRINGS,
                "strip": _STRINGS,
                "leak_patterns": _STRINGS,
                "open_changes": {"type": "boolean"},
                "requirement_types": {"type": "array", "uniqueItems": True,
                                      "items": {"enum": ["functional", "non-functional", "business-rule"]}},
            },
            "additionalProperties": False,
        },
        "rules": {
            "type": "object",
            "properties": {
                "packs": {"type": "array", "uniqueItems": True, "items": {"type": "string", "minLength": 1}},
                "disabled": {"type": "array", "uniqueItems": True, "items": {"type": "string", "minLength": 1}},
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": True,
}

CONFIG_PROVENANCE_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["schema_version", "fields"],
    "properties": {
        "schema_version": {"enum": list(SUPPORTED_CONFIG_VERSIONS)},
        "fields": {
            "type": "object",
            "additionalProperties": {"type": "string", "minLength": 1},
        },
    },
    "additionalProperties": False,
}

WORKFLOW_EVENT_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["event_id", "event_type", "workflow_id", "timestamp", "task_id", "payload"],
    "properties": {
        "event_id": {"type": "string", "pattern": "^evt-[0-9a-f]{64}$"},
        "event_type": {"type": "string", "minLength": 1},
        "workflow_id": {"type": "string", "minLength": 1},
        "timestamp": {"type": "string", "minLength": 1},
        "task_id": {"type": ["string", "null"]},
        "payload": {"type": "object"},
        "actor": {"type": "string", "minLength": 1},
        "idempotency_key": {"type": "string", "minLength": 1},
        "schema_version": {"type": "integer", "minimum": 1},
    },
}

_CONTEXT_CATEGORY_SCHEMA = {"type": "array", "items": {}}
CONTEXT_MANIFEST_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["schema_version", "stage", "categories"],
    "properties": {
        "schema_version": {"enum": list(SUPPORTED_CONFIG_VERSIONS)},
        "stage": {"type": "string", "minLength": 1},
        "categories": {
            "type": "object",
            "required": [
                "required",
                "conditional",
                "discoverable",
                "reference",
                "prohibited",
            ],
            "properties": {
                "required": _CONTEXT_CATEGORY_SCHEMA,
                "conditional": _CONTEXT_CATEGORY_SCHEMA,
                "discoverable": _CONTEXT_CATEGORY_SCHEMA,
                "reference": _CONTEXT_CATEGORY_SCHEMA,
                "prohibited": _CONTEXT_CATEGORY_SCHEMA,
            },
            "additionalProperties": False,
        },
    },
    "additionalProperties": False,
}

_APPROVAL_ACTIONS = [
    "commit",
    "push",
    "upgrade",
    "data_move",
    "disable_isolation",
    "current_branch_execution",
    "scope_change",
    "execution_strategy_change",
    "production_parallel_work",
]
APPROVAL_REQUEST_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["request_id", "action", "workflow_id", "reason", "details"],
    "properties": {
        "request_id": {"type": "string", "minLength": 1},
        "action": {"enum": _APPROVAL_ACTIONS},
        "workflow_id": {"type": "string", "minLength": 1},
        "reason": {"type": "string", "minLength": 1},
        "details": {"type": "object"},
        "scope_hash": {"type": "string"},
    },
    "additionalProperties": False,
}

APPROVAL_DECISION_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["request_id", "status", "decided_by", "decided_at"],
    "properties": {
        "request_id": {"type": "string", "minLength": 1},
        "status": {"enum": ["approved", "denied"]},
        "decided_by": {"type": "string", "minLength": 1},
        "decided_at": {"type": "string", "minLength": 1},
        "rationale": {"type": "string"},
    },
    "additionalProperties": False,
}


def validate_instance(instance: Mapping[str, Any], schema: Mapping[str, Any], *, label: str) -> None:
    try:
        import jsonschema
    except ImportError:
        found = [(list(path), message) for path, message in schema_check.iter_errors(instance, schema)]
    else:
        found = [(list(error.absolute_path), error.message)
                 for error in jsonschema.Draft202012Validator(schema).iter_errors(instance)]
    if found:
        path, message = sorted(found, key=lambda item: [str(part) for part in item[0]])[0]
        location = ".".join(str(part) for part in path) or "<root>"
        raise ValueError(f"{label} validation failed at {location}: {message}")


def validate_config_schema(config: Mapping[str, Any]) -> None:
    validate_instance(config, CONFIG_SCHEMA, label="configuration")


def validate_config_provenance(provenance: Mapping[str, Any]) -> None:
    validate_instance(provenance, CONFIG_PROVENANCE_SCHEMA, label="config provenance")


def validate_workflow_event(event: Mapping[str, Any]) -> None:
    validate_instance(event, WORKFLOW_EVENT_SCHEMA, label="workflow event")


def validate_context_manifest(manifest: Mapping[str, Any]) -> None:
    validate_instance(manifest, CONTEXT_MANIFEST_SCHEMA, label="context manifest")


def validate_approval_request(request: Mapping[str, Any]) -> None:
    validate_instance(request, APPROVAL_REQUEST_SCHEMA, label="approval request")


def validate_approval_decision(decision: Mapping[str, Any]) -> None:
    validate_instance(decision, APPROVAL_DECISION_SCHEMA, label="approval decision")
