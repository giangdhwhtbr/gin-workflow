"""JSON Schema (draft 2020-12) check for the keywords gin's schemas use, so gin runs without jsonschema.

schemas.validate_instance uses jsonschema when it imports; tests/workflow_core/test_schema_check.py keeps
the two in agreement and fails when a schema uses a keyword missing from KEYWORDS."""

from __future__ import annotations

import re
from typing import Any, Iterator, Mapping

KEYWORDS = frozenset({
    "$schema", "type", "properties", "required", "additionalProperties", "minProperties", "propertyNames",
    "enum", "const", "items", "minItems", "uniqueItems", "minLength", "maxLength", "pattern", "minimum", "exclusiveMinimum",
    "anyOf", "not", "if", "then", "else",
})


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


_TYPES = {
    "object": lambda value: isinstance(value, dict),
    "array": lambda value: isinstance(value, list),
    "string": lambda value: isinstance(value, str),
    "boolean": lambda value: isinstance(value, bool),
    "null": lambda value: value is None,
    "number": _number,
    "integer": lambda value: _number(value) and float(value).is_integer(),
}


def _equal(left: Any, right: Any) -> bool:
    """JSON equality: true is not 1, 1 equals 1.0."""
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(_equal(a, b) for a, b in zip(left, right))
    return left == right


def _valid(instance: Any, schema: Mapping[str, Any] | bool) -> bool:
    return next(iter_errors(instance, schema), None) is None


def iter_errors(instance: Any, schema: Mapping[str, Any] | bool, path: tuple = ()) -> Iterator[tuple[tuple, str]]:
    if schema is True:
        return
    if schema is False:
        yield path, f"False schema does not allow {instance!r}"
        return
    if "type" in schema:
        kinds = [schema["type"]] if isinstance(schema["type"], str) else list(schema["type"])
        if not any(_TYPES[kind](instance) for kind in kinds):
            yield path, f"{instance!r} is not of type {', '.join(repr(kind) for kind in kinds)}"
            return
    if "const" in schema and not _equal(instance, schema["const"]):
        yield path, f"{schema['const']!r} was expected"
    if "enum" in schema and not any(_equal(instance, option) for option in schema["enum"]):
        yield path, f"{instance!r} is not one of {schema['enum']!r}"
    if isinstance(instance, str):
        if len(instance) < schema.get("minLength", 0):
            yield path, f"{instance!r} is too short"
        if len(instance) > schema.get("maxLength", len(instance)):
            yield path, f"{instance!r} is too long"
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            yield path, f"{instance!r} does not match {schema['pattern']!r}"
    if _number(instance):
        if "minimum" in schema and instance < schema["minimum"]:
            yield path, f"{instance!r} is less than the minimum of {schema['minimum']!r}"
        if "exclusiveMinimum" in schema and instance <= schema["exclusiveMinimum"]:
            yield path, f"{instance!r} is less than or equal to the minimum of {schema['exclusiveMinimum']!r}"
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            yield path, f"{instance!r} is too short"
        if schema.get("uniqueItems") and any(_equal(a, b) for i, a in enumerate(instance) for b in instance[i + 1:]):
            yield path, f"{instance!r} has non-unique elements"
        if "items" in schema:
            for index, item in enumerate(instance):
                yield from iter_errors(item, schema["items"], (*path, index))
    if isinstance(instance, dict):
        for key in schema.get("required", ()):
            if key not in instance:
                yield path, f"{key!r} is a required property"
        if len(instance) < schema.get("minProperties", 0):
            yield path, f"{instance!r} does not have enough properties"
        properties = schema.get("properties", {})
        for key, value in instance.items():
            if key in properties:
                yield from iter_errors(value, properties[key], (*path, key))
        others = [key for key in instance if key not in properties]
        extra = schema.get("additionalProperties", True)
        if extra is False and others:
            names = ", ".join(repr(key) for key in others)
            yield path, f"Additional properties are not allowed ({names} {'was' if len(others) == 1 else 'were'} unexpected)"
        elif isinstance(extra, Mapping):
            for key in others:
                yield from iter_errors(instance[key], extra, (*path, key))
        if "propertyNames" in schema:
            for key in instance:
                for _, message in iter_errors(key, schema["propertyNames"]):
                    yield path, message
    if "anyOf" in schema and not any(_valid(instance, option) for option in schema["anyOf"]):
        yield path, f"{instance!r} is not valid under any of the given schemas"
    if "not" in schema and _valid(instance, schema["not"]):
        yield path, f"{instance!r} should not be valid under {schema['not']!r}"
    if "if" in schema:
        branch = schema.get("then") if _valid(instance, schema["if"]) else schema.get("else")
        if branch is not None:
            yield from iter_errors(instance, branch, path)
