"""schema_check stands in for jsonschema on the keywords gin's schemas use."""

from __future__ import annotations

import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from workflow_core import execute_schemas, schema_check, schemas

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = {name: getattr(schemas, name) for name in dir(schemas) if name.endswith("_SCHEMA")}
SCHEMAS.update({name: getattr(execute_schemas, name) for name in ("DEVELOPER_RESULT", "REVIEWER_RESULT", "SUMMARY")})


def _keywords(schema, found):
    if isinstance(schema, dict):
        for key, value in schema.items():
            found.add(key)
            if key == "properties":
                for sub in value.values():
                    _keywords(sub, found)
            elif isinstance(value, (dict, list)):
                _keywords(value, found)
    elif isinstance(schema, list):
        for item in schema:
            _keywords(item, found)
    return found


def _first(errors):
    errors = sorted(errors, key=lambda item: [str(part) for part in item])
    return errors[0] if errors else None


CASES = [
    ({"type": "integer"}, [1, 1.0, True, "1", 1.5]),
    ({"type": "number"}, [1, 2.5, False, None]),
    ({"type": ["string", "null"]}, ["a", None, 3]),
    ({"enum": [1, "a"]}, [1, True, "a", 1.0, "b"]),
    ({"const": False}, [False, 0, None]),
    ({"type": "array", "uniqueItems": True}, [[1, 2], [1, 1], [1, True], [{"a": 1}, {"a": 1}]]),
    ({"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}}, [[], ["a"], [""], [1]]),
    ({"type": "number", "minimum": 1, "exclusiveMinimum": 0}, [0, 1, 0.5, 2]),
    ({"type": "string", "pattern": "^evt-[0-9a-f]{4}$"}, ["evt-00ff", "evt-0", "xevt-00ff"]),
    ({"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}},
      "additionalProperties": False}, [{"a": "x"}, {}, {"a": 1}, {"a": "x", "b": 1}]),
    ({"type": "object", "additionalProperties": {"type": "integer"}, "minProperties": 1}, [{}, {"x": 1}, {"x": "y"}]),
    ({"type": "object", "propertyNames": {"pattern": "^[^@\\s]+@[^@\\s]+$"}}, [{"a@b": 1}, {"ab": 1}]),
    ({"anyOf": [{"type": "string"}, {"type": "integer"}]}, ["a", 1, 1.5]),
    ({"not": {"enum": ["all", "any"]}}, ["all", "one"]),
    ({"if": {"type": "object", "propertyNames": {"not": {"enum": ["all", "any"]}}},
      "then": {"additionalProperties": {"type": "string"}}, "else": {"minProperties": 2}},
     [{"x": "y"}, {"x": 1}, {"all": 1}, {"all": 1, "any": 2}]),
    ({"type": "string", "maxLength": 3}, ["abc", "abcd", "é" * 3]),
    ({"maxLength": 1}, [[1, 2], "ab"]),
]


class SchemaCheckTest(unittest.TestCase):
    def test_every_schema_keyword_is_supported(self):
        for name, schema in SCHEMAS.items():
            with self.subTest(schema=name):
                self.assertLessEqual(_keywords(schema, set()), schema_check.KEYWORDS)

    def test_cases_match_the_expected_verdicts(self):
        expected = {
            0: [True, True, False, False, False], 1: [True, True, False, False],
            2: [True, True, False], 3: [True, False, True, True, False], 4: [True, False, False],
            5: [True, False, True, False], 6: [False, True, False, False], 7: [False, True, False, True],
            8: [True, False, False], 9: [True, False, False, False], 10: [False, True, False],
            11: [True, False], 12: [True, True, False], 13: [False, True], 14: [True, False, False, True], 15: [True, False, True],
            16: [True, False],
        }
        for index, (schema, instances) in enumerate(CASES):
            for instance, valid in zip(instances, expected[index]):
                with self.subTest(schema=schema, instance=instance):
                    self.assertEqual(valid, not list(schema_check.iter_errors(instance, schema)))

    def test_agrees_with_jsonschema(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema not installed")
        corpus = [(schema, instance) for schema, instances in CASES for instance in instances]
        config = schemas.CONFIG_SCHEMA
        base = {"schema_version": "2.11", "project": {"rigor": "standard"}}
        for mutation in ({}, {"project": {"rigor": "loose"}}, {"verify": {"checks": {"lint": 3}}},
                         {"verify": {"checks": {"deploy": "x"}}}, {"unknown": 1}):
            instance = copy.deepcopy(base)
            instance.update(mutation)
            corpus.append((config, instance))
        for schema, instance in corpus:
            with self.subTest(schema=str(schema)[:60], instance=instance):
                ours = [path for path, _ in schema_check.iter_errors(instance, schema)]
                theirs = [tuple(error.absolute_path)
                          for error in jsonschema.Draft202012Validator(schema).iter_errors(instance)]
                self.assertEqual(bool(theirs), bool(ours))
                self.assertEqual(_first(theirs), _first(ours))

    def test_validate_config_schema_runs_without_jsonschema(self):
        # A fresh interpreter in an empty directory, so no repository state is involved.
        code = ("import sys\nsys.modules['jsonschema'] = None\n"
                f"sys.path.insert(0, {str(ROOT / 'plugins/gin-workflow/src/scripts')!r})\n"
                "from workflow_core import schemas\n"
                "schemas.validate_config_schema({'schema_version': '2.11', 'project': {'rigor': 'standard'}})\n"
                "try:\n"
                "    schemas.validate_config_schema({'schema_version': '2.11', 'project': {'rigor': 'loose'}})\n"
                "except ValueError as error:\n"
                "    print(error)\n")
        with tempfile.TemporaryDirectory() as directory:
            done = subprocess.run([sys.executable, "-I", "-c", code], cwd=directory, capture_output=True, text=True)
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual("configuration validation failed at project.rigor: 'loose' is not one of "
                         "['easy', 'standard', 'strict']", done.stdout.strip())

    def test_unexpected_property_message_matches_jsonschema(self):
        schema = {"type": "object", "additionalProperties": False}
        for instance, text in (({"a": 1}, "('a' was unexpected)"), ({"a": 1, "b": 2}, "('a', 'b' were unexpected)")):
            with self.subTest(instance=instance):
                [(path, message)] = schema_check.iter_errors(instance, schema)
                self.assertEqual("Additional properties are not allowed " + text, message)
