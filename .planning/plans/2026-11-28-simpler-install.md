# Plan: Marketplace install without extra steps

Spec: `.planning/specs/2026-11-28-simpler-install-design.md`
Epic: gin-workflow-simpler-install

## Objective

Installing the `gin` plugin (and `gin-qa`) from the marketplace is the whole Claude Code install: skills run `gin` and `gin-qa` as bare commands, the four Claude Code hooks run, and the git hooks find the CLI from a terminal commit and after a plugin update. No `install.sh`, no `pip install`, no PATH edit.

**Goal:** CLI in the plugin's `bin/`; PyYAML vendored and jsonschema optional; one `src/hooks/hooks.json`; a stable shim at `~/.local/share/gin/bin/gin` that the git hooks use; doctor findings for an older hook shim and a stale launcher; `install.sh`/`install.ps1` without a launcher for a `claude`-only install.

**Architecture:** `plugins/<plugin>/src/bin/<cli>` (POSIX `sh`) and `<cli>.cmd` pick a Python and run `scripts/<cli>`. `workflow_core/yaml_import.py` returns the system `yaml` or `scripts/_vendor/yaml`. `workflow_core/schema_check.py` stands in for jsonschema. `workflow_core/stable_shim.py` writes the stable shim (from `gin version --hook` and `gin hooks install`), finds another `gin` on `PATH`, and finds a stale launcher. `hooks._shim()` runs the stable shim, else `gin` on `PATH`. The installers copy `bin/` and `src/hooks/hooks.json`.

**Tech Stack:** Python 3.11 standard library, POSIX `sh`, cmd, bash (`install.sh`), PowerShell 7 (`install.ps1`), JSON, pytest with unittest.

**Global Constraints** (from the spec):

- Claude Code puts a plugin's `bin/` on the Bash tool's `PATH` (verified 2026-11-28 in the plugins reference: "Files here are on the Bash tool's `PATH` while the plugin is enabled"). Hooks get `CLAUDE_PLUGIN_ROOT`, not `bin/` on `PATH`, so every hook calls `"${CLAUDE_PLUGIN_ROOT}/bin/gin"` and exits 0 when the file is missing.
- A marketplace plugin root is versioned (`cache/<marketplace>/<plugin>/<version>/`) and changes on every update; the stable shim path is fixed: `~/.local/share/gin/bin/gin`.
- The vendored code is PyYAML 6.0.3 itself (sdist `pyyaml-6.0.3.tar.gz`, sha256 `d76623373421df22fb4cf8817020cbb7ef15c725b9d5e45f17e189bfc384190f`), unchanged; the system `yaml` wins when it imports.
- jsonschema is used when it imports; otherwise `schema_check` (TQ-1).
- Every `bin/` file has mode `100755` in the git index.
- `install.sh` and `install.ps1` stay for the other harnesses and change the same way.
- Out of scope: the other harnesses' bundle layout; gin-qa's Node requirement; gin-ba (no CLI).

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis
- Problem statement: a marketplace install gives skills no `gin` on `PATH`, needs `pip install PyYAML` and jsonschema, runs only the safety hook (the `SessionStart`/`PreCompact` hooks exist only in `install.sh:323-376`), and the git hooks (`hooks.py:32-36`) need `gin` on `PATH` and tell the user to run `./install.sh`.
- Success criteria: with only Python 3.11 and git, a marketplace install runs `/gin:setup`, shows the prime card, and a terminal `git commit` runs the pre-commit hook; `python3 -m pytest -n auto`, `bash tests/install_smoke_test.sh`, and `gin docs check` pass; the `windows` job of `test.yml` passes.
- Constraints: `pwsh` is not available here, so `install.ps1` and `tests/install_smoke_test.ps1` are checked by the `windows` job of `test.yml`, started by hand before ship. Tests must never write the real `~/.local/share/gin/bin/gin`.
- Non-goals: as in Global Constraints.

## Approach Options
### Option 1: plugin `bin/` wrappers, vendored YAML, built-in schema checker, stable shim
- Summary: the spec's approach plus TQ-1.
- Pros: nothing to install besides Python; the git hooks survive plugin updates; no compiled dependency.
- Cons: a second schema validator to keep in step with jsonschema; a file outside the plugin (`~/.local/share/gin/bin/gin`).

### Option 2: `SessionStart` appends `bin/` to `PATH` through `CLAUDE_ENV_FILE`
- Summary: keep the CLI where it is and extend `PATH` per session.
- Pros: no reliance on the `bin/` feature.
- Cons: `bin/` on `PATH` is documented, `CLAUDE_ENV_FILE` was not verified; the git hooks still need a fixed path.

### Recommended Approach
- Selected option: Option 1 (confirmed in /discuss; TQ-1 decided in /plan).
- Rationale: the documented `bin/` feature covers the Bash tool; the stable shim covers git hooks run from a terminal; jsonschema 4.x cannot be vendored.

## Scope
- In scope: `plugins/gin-workflow/src/bin/`, `plugins/gin-qa/src/bin/`, `plugins/gin-workflow/src/scripts/_vendor/`, `workflow_core/{yaml_import,schema_check,stable_shim}.py`, `configuration.py`, `task_markdown.py`, `schemas.py`, `bundles.py`, `setup_service.py`, `hooks.py`, `cli.py`, `version_pin.py`, `src/hooks/hooks.json`, `install.sh`, `install.ps1`, the tests named per track, and the docs of Track 7.
- Out of scope: as in Global Constraints; `.github/workflows/*` (CI keeps installing PyYAML and jsonschema for the tests).

## Execution Strategy

```yaml
execution_strategy:
  mode: worker
  workers:
    mode: parallel
  rationale: Tracks 1, 2, and 3 touch disjoint files and start together; Tracks 4 to 8 follow their dependencies, and each pair that shares a file is ordered by a dependency.
```

## Tasks

### Track 1: Vendored PyYAML
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/_vendor/__init__.py`
  - Create `plugins/gin-workflow/src/scripts/_vendor/README.md`
  - Create `plugins/gin-workflow/src/scripts/_vendor/yaml/` (the 17 files of `pyyaml-6.0.3/lib/yaml/` and `LICENSE`)
  - Create `plugins/gin-workflow/src/scripts/workflow_core/yaml_import.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/configuration.py:85-93` (`require_yaml`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/task_markdown.py:15` (module import)
  - Test `tests/workflow_core/test_vendored_yaml.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** copying a pinned release plus a ten-line import helper; the subprocess test that blocks the system module needs care but no design.
- **Interfaces**:
  - Produces `workflow_core.yaml_import.module() -> types.ModuleType` (system `yaml`, else `_vendor.yaml`).
  - `configuration.require_yaml()` keeps its name and return type and no longer raises.
- **Acceptance criteria**:
  - With `sys.modules["yaml"] = None`, `require_yaml()` returns `_vendor.yaml` and every YAML file under `tests/fixtures`, `plugins/gin-workflow/src/examples`, and `.agent-workflow/` loads to the same value as the system PyYAML.
  - The vendored files are byte for byte those of the pinned sdist.
  - No `PyYAML` message remains in `workflow_core`.
- **Estimated complexity**: low

Steps:

1. Write the failing test `tests/workflow_core/test_vendored_yaml.py`:

   ```python
   """The CLI loads YAML with the vendored PyYAML when the system has none."""

   from __future__ import annotations

   import json
   from pathlib import Path
   import subprocess
   import sys
   import unittest

   import yaml

   ROOT = Path(__file__).resolve().parents[2]
   SCRIPTS = ROOT / "plugins/gin-workflow/src/scripts"
   SOURCES = [*sorted((ROOT / "tests/fixtures").rglob("*.yaml")), *sorted((ROOT / "tests/fixtures").rglob("*.yml")),
              *sorted((ROOT / "plugins/gin-workflow/src/examples").rglob("*.yaml")),
              *sorted((ROOT / ".agent-workflow").glob("*.yaml"))]
   BLOCKED = (
       "import json, sys\n"
       "sys.modules['yaml'] = None\n"
       f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
       "from workflow_core.configuration import require_yaml\n"
       "yaml = require_yaml()\n"
       "out = {'module': yaml.__name__, 'docs': {}}\n"
       "for path in sys.argv[1:]:\n"
       "    with open(path, encoding='utf-8') as handle:\n"
       "        out['docs'][path] = list(yaml.safe_load_all(handle))\n"
       "print(json.dumps(out, default=str, sort_keys=True))\n"
   )


   class VendoredYamlTest(unittest.TestCase):
       def test_vendored_module_loads_every_config_like_the_system_one(self):
           self.assertTrue(SOURCES)
           done = subprocess.run([sys.executable, "-I", "-c", BLOCKED, *map(str, SOURCES)],
                                 capture_output=True, text=True, check=False)
           self.assertEqual(0, done.returncode, done.stderr)
           out = json.loads(done.stdout)
           self.assertEqual("_vendor.yaml", out["module"])
           for path in SOURCES:
               with self.subTest(path=path.relative_to(ROOT).as_posix()), open(path, encoding="utf-8") as handle:
                   expected = json.loads(json.dumps(list(yaml.safe_load_all(handle)), default=str, sort_keys=True))
                   self.assertEqual(expected, out["docs"][str(path)])

       def test_vendored_release_is_pinned_and_licensed(self):
           vendor = SCRIPTS / "_vendor"
           self.assertIn("6.0.3", (vendor / "README.md").read_text(encoding="utf-8"))
           self.assertTrue((vendor / "yaml/LICENSE").is_file())
           self.assertIn('__version__ = "6.0.3"', (vendor / "yaml/__init__.py").read_text(encoding="utf-8"))

       def test_no_pip_install_message_for_yaml(self):
           text = (SCRIPTS / "workflow_core/configuration.py").read_text(encoding="utf-8")
           self.assertNotIn("PyYAML", text)
   ```

2. Run: `python3 -m pytest tests/workflow_core/test_vendored_yaml.py -q`. Expected: 3 failures (`No module named 'yaml'` raised as `DependencyUnavailableError`; `_vendor/README.md` missing; `PyYAML` in `configuration.py`).

3. Vendor the release:

   ```bash
   d=$(mktemp -d) && pip download --no-binary :all: --no-deps --no-build-isolation PyYAML==6.0.3 -d "$d" -q
   echo "d76623373421df22fb4cf8817020cbb7ef15c725b9d5e45f17e189bfc384190f  $d/pyyaml-6.0.3.tar.gz" | sha256sum -c -
   tar xzf "$d/pyyaml-6.0.3.tar.gz" -C "$d"
   mkdir -p plugins/gin-workflow/src/scripts/_vendor/yaml
   cp -f "$d"/pyyaml-6.0.3/lib/yaml/*.py plugins/gin-workflow/src/scripts/_vendor/yaml/
   cp -f "$d/pyyaml-6.0.3/LICENSE" plugins/gin-workflow/src/scripts/_vendor/yaml/LICENSE
   ```

   Expected: `sha256sum` prints `OK`; 17 `.py` files copied. Write `_vendor/__init__.py` as `"""Third-party packages the CLI ships with; see README.md."""` and `_vendor/README.md`:

   ```markdown
   # Vendored packages

   | Package | Version | Source | License |
   |---|---|---|---|
   | PyYAML (`yaml/`) | 6.0.3 | `lib/yaml/` of the sdist `pyyaml-6.0.3.tar.gz` on PyPI, sha256 `d76623373421df22fb4cf8817020cbb7ef15c725b9d5e45f17e189bfc384190f` | MIT, `yaml/LICENSE` |

   The files are unchanged. `workflow_core/yaml_import.py` uses them only when `import yaml` fails.
   ```

4. Create `workflow_core/yaml_import.py`:

   ```python
   """The YAML module: the system PyYAML when it imports, else the copy vendored under scripts/_vendor."""

   from __future__ import annotations

   import types


   def module() -> types.ModuleType:
       try:
           import yaml
       except ImportError:
           from _vendor import yaml
       return yaml
   ```

   Replace `require_yaml` in `configuration.py:85-93` with:

   ```python
   def require_yaml():
       from .yaml_import import module

       return module()
   ```

   Replace `import yaml` at `task_markdown.py:15` with `from .yaml_import import module as _yaml_module` (in the `from .` import group) and, after the imports, `yaml = _yaml_module()`. Remove the `DependencyUnavailableError` import from `configuration.py` only if nothing else in the file uses it (line 226 does, so it stays).

5. Run: `python3 -m pytest tests/workflow_core/test_vendored_yaml.py tests/workflow_core/test_configuration.py -q`. Expected: all pass.

6. Commit: `feat(cli): vendor PyYAML 6.0.3 for a marketplace install (gin-workflow-simpler-install)`.

### Track 2: Built-in schema checker
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/schema_check.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schemas.py:426-444` (`require_jsonschema`, `validate_instance`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/setup_service.py:42` (import) and `:96-98` (`_dependencies`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/bundles.py:13` (import), `:145`, `:199` (`require_jsonschema()` calls)
  - Test `tests/workflow_core/test_schema_check.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** bounded module with an exact keyword list, but JSON Schema edge cases (booleans are not numbers, `1.0` is an integer, `True` differs from `1` in `enum`/`uniqueItems`) must match jsonschema.
- **Interfaces**:
  - Produces `schema_check.iter_errors(instance: Any, schema: Mapping | bool, path: tuple = ()) -> Iterator[tuple[tuple, str]]` yielding `(absolute path, message)`.
  - Produces `schema_check.KEYWORDS: frozenset[str]`.
  - `schemas.validate_instance(instance, schema, *, label)` keeps its signature and `ValueError` text shape `"{label} validation failed at {location}: {message}"`.
  - Removes `schemas.require_jsonschema`.
- **Acceptance criteria**:
  - Every keyword in every `*_SCHEMA` of `schemas.py` is in `KEYWORDS`.
  - On a corpus of valid and invalid instances of each schema, `schema_check` and `jsonschema.Draft202012Validator` agree on validity and on the path of the first error (sorted as `validate_instance` sorts).
  - With `sys.modules["jsonschema"] = None`, `gin state` in this repository exits 0.
- **Estimated complexity**: medium

Steps:

1. Write the failing test `tests/workflow_core/test_schema_check.py`:

   ```python
   """schema_check stands in for jsonschema on the keywords gin's schemas use."""

   from __future__ import annotations

   import copy
   from pathlib import Path
   import subprocess
   import sys
   import unittest

   from workflow_core import schema_check, schemas

   ROOT = Path(__file__).resolve().parents[2]
   SCHEMAS = {name: getattr(schemas, name) for name in dir(schemas) if name.endswith("_SCHEMA")}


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
               11: [True, False], 12: [True, True, False], 13: [False, True], 14: [True, False, False, True],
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

       def test_gin_state_runs_without_jsonschema(self):
           code = ("import runpy, sys\nsys.modules['jsonschema'] = None\n"
                   f"sys.path.insert(0, {str(ROOT / 'plugins/gin-workflow/src/scripts')!r})\n"
                   "sys.argv = ['gin', 'state']\n"
                   f"runpy.run_path({str(ROOT / 'plugins/gin-workflow/src/scripts/gin')!r}, run_name='__main__')\n")
           done = subprocess.run([sys.executable, "-I", "-c", code], cwd=ROOT, capture_output=True, text=True)
           self.assertEqual(0, done.returncode, done.stderr)
           self.assertIn("Lifecycle Stage", done.stdout)
   ```

   If `test_agrees_with_jsonschema` shows that one of the `base` mutations is valid for jsonschema, keep it: the test asserts agreement, not invalidity.

2. Run: `python3 -m pytest tests/workflow_core/test_schema_check.py -q`. Expected: fails with `ImportError: cannot import name 'schema_check'`.

3. Create `workflow_core/schema_check.py`:

   ```python
   """JSON Schema (draft 2020-12) check for the keywords gin's schemas use, so gin runs without jsonschema.

   schemas.validate_instance uses jsonschema when it imports; tests/workflow_core/test_schema_check.py keeps
   the two in agreement and fails when a schema uses a keyword missing from KEYWORDS."""

   from __future__ import annotations

   import re
   from typing import Any, Iterator, Mapping

   KEYWORDS = frozenset({
       "$schema", "type", "properties", "required", "additionalProperties", "minProperties", "propertyNames",
       "enum", "const", "items", "minItems", "uniqueItems", "minLength", "pattern", "minimum", "exclusiveMinimum",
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
               yield path, f"Additional properties are not allowed ({', '.join(repr(key) for key in others)} unexpected)"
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
   ```


4. In `schemas.py`, delete `require_jsonschema` (lines 426-434) and replace `validate_instance` with:

   ```python
   def validate_instance(instance: Mapping[str, Any], schema: Mapping[str, Any], *, label: str) -> None:
       try:
           import jsonschema
       except ImportError:
           found = [(list(path), message) for path, message in schema_check.iter_errors(instance, schema)]
       else:
           found = [(list(error.absolute_path), error.message)
                    for error in jsonschema.Draft202012Validator(schema).iter_errors(instance)]
       if found:
           path, message = sorted(found, key=lambda item: item[0])[0]
           location = ".".join(str(part) for part in path) or "<root>"
           raise ValueError(f"{label} validation failed at {location}: {message}")
   ```

   with `from . import schema_check` at the top. Drop `DependencyUnavailableError` from the `schemas.py` imports when nothing else uses it. In `setup_service.py` remove `require_jsonschema` from the line-42 import and from `_dependencies` (keep `require_yaml()`); in `bundles.py` remove it from the line-13 import and delete the calls at lines 145 and 199. Run `git grep -n require_jsonschema` and fix any other caller, tests included.

5. Run: `python3 -m pytest tests/workflow_core/test_schema_check.py tests/workflow_core/test_bundles.py tests/workflow_core/test_setup_cli.py tests/workflow_core/test_configuration.py -q`. Expected: all pass.

6. Commit: `feat(cli): built-in schema check when jsonschema is missing (gin-workflow-simpler-install)`.

### Track 3: CLI in the plugin's `bin/` and one `hooks.json`
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/bin/gin`, `plugins/gin-workflow/src/bin/gin.cmd`
  - Create `plugins/gin-qa/src/bin/gin-qa`, `plugins/gin-qa/src/bin/gin-qa.cmd`
  - Modify `plugins/gin-workflow/src/hooks/hooks.json` (adds `SessionStart` and `PreCompact`)
  - Test `tests/workflow_core/test_plugin_bin.py`
  - Test `tests/workflow_core/test_harness_packaging.py:239-258` (marketplace hook test gains the gin hooks)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** four small wrapper scripts and a JSON file with exact commands; the tests run them from a temporary copy.
- **Interfaces**:
  - Produces `<plugin root>/bin/gin` and `bin/gin-qa`: `sh` scripts that `exec <python> -X utf8 <plugin root>/scripts/<cli> "$@"`.
  - Produces the hook command form `g="${CLAUDE_PLUGIN_ROOT}/bin/gin"; if [ ! -f "$g" ]; then exit 0; fi; sh "$g" <args>; exit 0`, which Track 6 copies.
- **Acceptance criteria**:
  - From a copy of `src/` in a temporary directory, run by `sh` with `PATH` holding only `dirname` and a `python` (or `python3`) link to `sys.executable`, `bin/gin --version` prints `gin <CLI_VERSION>` and `bin/gin-qa --version` prints `gin-qa <version>`; with no Python it exits 127 with `Python 3.11 or later not found`.
  - `git ls-files -s plugins/*/src/bin` shows `100755` for `gin` and `gin-qa`.
  - The three gin hook commands exit 0 with no output when `CLAUDE_PLUGIN_ROOT` is unset, and run `bin/gin` with their arguments when it is set.
- **Estimated complexity**: low

Steps:

1. Write the failing test `tests/workflow_core/test_plugin_bin.py`:

   ```python
   """The plugin's bin/ runs the CLI with whichever Python is on PATH, and the gin hooks skip without it."""

   from __future__ import annotations

   import json
   import os
   from pathlib import Path
   import shutil
   import subprocess
   import sys
   import tempfile
   import unittest

   ROOT = Path(__file__).resolve().parents[2]
   PLUGINS = {"gin": ROOT / "plugins/gin-workflow/src", "gin-qa": ROOT / "plugins/gin-qa/src"}
   SH = shutil.which("sh")


   @unittest.skipIf(os.name == "nt" or SH is None, "POSIX sh wrapper")
   class PluginBinTest(unittest.TestCase):
       def setUp(self):
           self.tmp = Path(tempfile.mkdtemp())
           self.addCleanup(shutil.rmtree, self.tmp)
           self.path = self.tmp / "path"
           self.path.mkdir()
           for tool in ("dirname",):
               os.symlink(shutil.which(tool), self.path / tool)

       def run_bin(self, cli, python_name):
           os.symlink(sys.executable, self.path / python_name)
           copy = self.tmp / cli
           shutil.copytree(PLUGINS[cli], copy, ignore=shutil.ignore_patterns("__pycache__"))
           return subprocess.run([SH, str(copy / "bin" / cli), "--version"], capture_output=True, text=True,
                                 env={"PATH": str(self.path), "HOME": str(self.tmp)})

       def test_gin_runs_with_only_python_on_path(self):
           from workflow_core.cli import CLI_VERSION
           done = self.run_bin("gin", "python")
           self.assertEqual((0, f"gin {CLI_VERSION}"), (done.returncode, done.stdout.strip()), done.stderr)

       def test_gin_qa_runs_with_python3(self):
           done = self.run_bin("gin-qa", "python3")
           self.assertEqual(0, done.returncode, done.stderr)
           self.assertTrue(done.stdout.startswith("gin-qa "), done.stdout)

       def test_no_python_says_so(self):
           copy = self.tmp / "gin"
           shutil.copytree(PLUGINS["gin"], copy, ignore=shutil.ignore_patterns("__pycache__"))
           done = subprocess.run([SH, str(copy / "bin/gin"), "--version"], capture_output=True, text=True,
                                 env={"PATH": str(self.path)})
           self.assertEqual(127, done.returncode)
           self.assertIn("Python 3.11 or later not found", done.stderr)


   class PluginBinModesTest(unittest.TestCase):
       def test_bin_files_are_executable_in_the_index(self):
           listed = subprocess.run(["git", "ls-files", "-s", "plugins/gin-workflow/src/bin", "plugins/gin-qa/src/bin"],
                                   cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
           modes = {line.split("\t")[1]: line.split()[0] for line in listed}
           self.assertEqual("100755", modes["plugins/gin-workflow/src/bin/gin"])
           self.assertEqual("100755", modes["plugins/gin-qa/src/bin/gin-qa"])
           self.assertIn("plugins/gin-workflow/src/bin/gin.cmd", modes)
           self.assertIn("plugins/gin-qa/src/bin/gin-qa.cmd", modes)


   @unittest.skipIf(os.name == "nt", "runs the hook commands through bash")
   class GinHooksTest(unittest.TestCase):
       def commands(self):
           hooks = json.loads((PLUGINS["gin"] / "hooks/hooks.json").read_text(encoding="utf-8"))["hooks"]
           version, card = hooks["SessionStart"]
           self.assertNotIn("matcher", version)
           self.assertEqual("startup|resume|clear|compact", card["matcher"])
           return {"version --hook": version["hooks"][0], "prime --hook": card["hooks"][0],
                   "prime --pre-compact": hooks["PreCompact"][0]["hooks"][0]}

       def test_each_gin_hook_calls_the_plugin_bin_and_skips_without_it(self):
           base = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT")}
           with tempfile.TemporaryDirectory() as root:
               (Path(root) / "bin").mkdir()
               (Path(root) / "bin/gin").write_text('#!/bin/sh\necho "ran $*"\n', encoding="utf-8")
               for args, hook in self.commands().items():
                   with self.subTest(hook=args):
                       self.assertIn('"${CLAUDE_PLUGIN_ROOT}/bin/gin"', hook["command"])
                       missing = subprocess.run(["bash", "-c", hook["command"]], capture_output=True, text=True, env=base)
                       self.assertEqual((0, ""), (missing.returncode, missing.stdout + missing.stderr))
                       ran = subprocess.run(["bash", "-c", hook["command"]], capture_output=True, text=True,
                                            env={**base, "CLAUDE_PLUGIN_ROOT": root})
                       self.assertEqual((0, f"ran {args}\n"), (ran.returncode, ran.stdout), ran.stderr)
   ```

2. Run: `python3 -m pytest tests/workflow_core/test_plugin_bin.py -q`. Expected: failures (`bin/gin` missing; `KeyError: 'SessionStart'`).

3. Create `plugins/gin-workflow/src/bin/gin`:

   ```sh
   #!/bin/sh
   # gin CLI of a Claude Code plugin install: Claude Code puts this bin/ on the Bash tool's PATH.
   here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
   script="$here/../scripts/gin"
   for python in python3 python; do
     if command -v "$python" >/dev/null 2>&1; then exec "$python" -X utf8 "$script" "$@"; fi
   done
   if command -v py >/dev/null 2>&1; then exec py -3 -X utf8 "$script" "$@"; fi
   echo "gin: Python 3.11 or later not found (python3, python, or py -3)" >&2
   exit 127
   ```

   and `plugins/gin-workflow/src/bin/gin.cmd` (CRLF via `.gitattributes`):

   ```bat
   @echo off
   setlocal
   set "GIN_SCRIPT=%~dp0..\scripts\gin"
   where py >nul 2>nul
   if %errorlevel%==0 (py -3 -X utf8 "%GIN_SCRIPT%" %*) else (python -X utf8 "%GIN_SCRIPT%" %*)
   exit /b
   ```

   Create `plugins/gin-qa/src/bin/gin-qa` and `gin-qa.cmd` the same way, with `gin-qa` in the comment, `scripts/gin-qa` as the script, `gin-qa:` in the error line, and `GIN_QA_SCRIPT` as the variable. Then:

   ```bash
   chmod 755 plugins/gin-workflow/src/bin/gin plugins/gin-qa/src/bin/gin-qa
   git add plugins/gin-workflow/src/bin plugins/gin-qa/src/bin
   git update-index --chmod=+x plugins/gin-workflow/src/bin/gin plugins/gin-qa/src/bin/gin-qa
   ```

4. Replace `plugins/gin-workflow/src/hooks/hooks.json` with (the `PreToolUse` entry unchanged):

   ```json
   {
     "description": "Gin workflow hooks: safety check, version check, and the prime card.",
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Bash|run_command",
           "hooks": [
             {
               "type": "command",
               "command": "s=\"${CLAUDE_PLUGIN_ROOT:-$PLUGIN_ROOT}/scripts/safety_check.py\"; if [ ! -f \"$s\" ]; then echo \"gin: $s not found, hook skipped\" >&2; exit 0; fi; if command -v python3 >/dev/null 2>&1; then exec python3 \"$s\"; fi; exec python \"$s\"",
               "timeout": 30
             }
           ]
         }
       ],
       "SessionStart": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "g=\"${CLAUDE_PLUGIN_ROOT}/bin/gin\"; if [ ! -f \"$g\" ]; then exit 0; fi; sh \"$g\" version --hook; exit 0",
               "timeout": 10
             }
           ]
         },
         {
           "matcher": "startup|resume|clear|compact",
           "hooks": [
             {
               "type": "command",
               "command": "g=\"${CLAUDE_PLUGIN_ROOT}/bin/gin\"; if [ ! -f \"$g\" ]; then exit 0; fi; sh \"$g\" prime --hook; exit 0",
               "timeout": 15
             }
           ]
         }
       ],
       "PreCompact": [
         {
           "hooks": [
             {
               "type": "command",
               "command": "g=\"${CLAUDE_PLUGIN_ROOT}/bin/gin\"; if [ ! -f \"$g\" ]; then exit 0; fi; sh \"$g\" prime --pre-compact; exit 0",
               "timeout": 15
             }
           ]
         }
       ]
     }
   }
   ```

   `sh "$g"` keeps the hooks working when a checkout drops the exec bit.

5. Run: `python3 -m pytest tests/workflow_core/test_plugin_bin.py tests/workflow_core/test_harness_packaging.py -q`. Expected: `test_plugin_bin.py` passes; `test_marketplace_hook_finds_the_script_under_claude_code_and_codex` still passes (it reads `PreToolUse[0]`). `test_only_the_claude_hooks_file_has_session_start_and_pre_compact_hooks` reads the generated dist and is updated in Track 6.

6. Commit: `feat(plugin): gin and gin-qa in bin/, gin hooks in src/hooks/hooks.json (gin-workflow-simpler-install)`.

### Track 4: Stable shim and the git hook lookup
- **Dependencies**: Track 3
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/stable_shim.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/version_pin.py:103-107` (adds `version_of`, `qa_version` uses it)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/cli.py:106-113` (`gin version --hook` writes the shim and warns on a mismatch)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/hooks.py:20-120` (`_shim`, detection, `chain_hint`, `findings`, `install`) and `:374-386` (`main` install output)
  - Modify `tests/conftest.py` (points the stable shim at a temporary path)
  - Test `tests/workflow_core/test_stable_shim.py`
  - Test `tests/workflow_core/test_hooks.py:113-216` (shim text, outdated state)
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** crosses the CLI entry, the git hook generator, and a file outside the repository; shell quoting, atomic writes, Windows paths, and test isolation from the real home directory all have to hold.
- **Interfaces**:
  - Produces `stable_shim.shim_path() -> Path` (`$GIN_STABLE_SHIM` when set, which only the tests set, else `~/.local/share/gin/bin/gin`).
  - Produces `stable_shim.plugin_root() -> Path | None` (the `src` root when `bin/gin` sits next to `scripts/`).
  - Produces `stable_shim.content(root: Path) -> str`, `stable_shim.write(root: Path | None = None) -> str` (`"written" | "unchanged" | "skipped"`).
  - Produces `stable_shim.other_gin(installed: str) -> tuple[str, str] | None` (path and version of a different `gin` on `PATH`).
  - Produces `version_pin.version_of(executable: str, name: str) -> str | None`.
  - Produces `hooks.STABLE: str` and hook state `"outdated"` (a gin shim without `STABLE`), consumed by Track 5.
- **Acceptance criteria**:
  - The stable shim holds the absolute root (POSIX form, single-quoted), runs `sh "$root/bin/gin" "$@"`, and prints `gin: plugin not found at <root>; reinstall the gin plugin or run gin hooks install` with exit 1 when the root is gone.
  - `write` is atomic, mode 755, returns `unchanged` for identical content, `skipped` outside a plugin root.
  - `gin version --hook` from a plugin root writes the shim; when `gin` on `PATH` is another file with another version, it prints one line naming both paths; it always exits 0.
  - A git hook written by `gin hooks install` runs the stable shim when executable, else `gin` on `PATH`, else prints `gin not found; open Claude Code once or run gin hooks install` and exits 1; `install` replaces an older shim and reports `installed`; `status` reports an older gin shim as `outdated`.
  - No test writes the real `~/.local/share/gin/bin/gin`.
- **Estimated complexity**: high

Steps:

1. Isolate the tests first. Append to `tests/conftest.py`:

   ```python
   import tempfile
   from pathlib import Path

   # gin version --hook and gin hooks install write the stable shim; tests and their subprocesses write a temporary one.
   os.environ["GIN_STABLE_SHIM"] = str(Path(tempfile.mkdtemp(prefix="gin-stable-shim-")) / "gin")
   ```

2. Write the failing test `tests/workflow_core/test_stable_shim.py`:

   ```python
   """The stable shim lets git hooks run the plugin's gin after an update moves the plugin root."""

   from __future__ import annotations

   import contextlib
   import io
   import os
   from pathlib import Path
   import shutil
   import subprocess
   import tempfile
   import unittest
   from unittest import mock

   from workflow_core import cli, stable_shim


   class StableShimTest(unittest.TestCase):
       def setUp(self):
           self.tmp = Path(tempfile.mkdtemp())
           self.addCleanup(shutil.rmtree, self.tmp)
           self.target = self.tmp / "share/gin/bin/gin"
           patcher = mock.patch.dict(os.environ, {"GIN_STABLE_SHIM": str(self.target)})
           patcher.start()
           self.addCleanup(patcher.stop)
           self.root = self.tmp / "plugin it's"
           (self.root / "bin").mkdir(parents=True)
           (self.root / "bin/gin").write_text('#!/bin/sh\necho "plugin gin $*"\n', encoding="utf-8")

       def test_write_is_atomic_executable_and_idempotent(self):
           self.assertEqual("written", stable_shim.write(self.root))
           self.assertEqual(stable_shim.content(self.root), self.target.read_text(encoding="utf-8"))
           if os.name != "nt":
               self.assertEqual(0o755, self.target.stat().st_mode & 0o777)
           with mock.patch("workflow_core.stable_shim.atomic_write_many") as write:
               self.assertEqual("unchanged", stable_shim.write(self.root))
               write.assert_not_called()
           self.assertEqual([], [p for p in self.target.parent.iterdir() if p != self.target])

       def test_outside_a_plugin_root_nothing_is_written(self):
           with mock.patch("workflow_core.stable_shim.plugin_root", return_value=None):
               self.assertEqual("skipped", stable_shim.write())
           self.assertFalse(self.target.exists())

       @unittest.skipIf(os.name == "nt", "runs the shim through sh")
       def test_shim_runs_the_plugin_gin_and_names_a_missing_root(self):
           stable_shim.write(self.root)
           ran = subprocess.run(["sh", str(self.target), "hooks", "run"], capture_output=True, text=True)
           self.assertEqual((0, "plugin gin hooks run\n"), (ran.returncode, ran.stdout), ran.stderr)
           shutil.rmtree(self.root)
           gone = subprocess.run(["sh", str(self.target)], capture_output=True, text=True)
           self.assertEqual(1, gone.returncode)
           self.assertIn(f"gin: plugin not found at {self.root.as_posix()}; reinstall the gin plugin or run gin hooks install",
                         gone.stderr)

       def test_plugin_root_is_the_src_tree_once_bin_gin_exists(self):
           src = Path(stable_shim.__file__).resolve().parents[2]
           self.assertEqual(src if (src / "bin/gin").is_file() else None, stable_shim.plugin_root())

       def test_other_gin_reports_a_different_version(self):
           other = self.tmp / "other/gin"
           with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
                mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(other)), \
                mock.patch("workflow_core.version_pin.version_of", return_value="3.0.0"):
               self.assertEqual((str(other), "3.0.0"), stable_shim.other_gin("3.5.4"))
           with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
                mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(other)), \
                mock.patch("workflow_core.version_pin.version_of", return_value="3.5.4"):
               self.assertIsNone(stable_shim.other_gin("3.5.4"))
           with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
                mock.patch("workflow_core.stable_shim.shutil.which", return_value=str(self.root / "bin/gin")):
               self.assertIsNone(stable_shim.other_gin("3.5.4"))

       def test_version_hook_writes_the_shim_and_warns_once(self):
           with mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
                mock.patch("workflow_core.stable_shim.other_gin", return_value=("/usr/local/bin/gin", "3.0.0")), \
                contextlib.redirect_stdout(io.StringIO()) as out:
               self.assertEqual(0, cli.main(["version", "--hook", "--repository", str(self.tmp)]))
           self.assertTrue(self.target.is_file())
           lines = out.getvalue().splitlines()
           self.assertEqual(1, len(lines), lines)
           self.assertIn("/usr/local/bin/gin", lines[0])
           self.assertIn(str(self.root / "bin/gin"), lines[0])

       def test_version_hook_survives_an_unwritable_shim(self):
           with mock.patch("workflow_core.stable_shim.write", side_effect=OSError("read-only")), \
                contextlib.redirect_stdout(io.StringIO()) as out:
               self.assertEqual(0, cli.main(["version", "--hook", "--repository", str(self.tmp)]))
           self.assertEqual("", out.getvalue())
   ```

3. Update `tests/workflow_core/test_hooks.py`:
   - In `test_install_rewrites_a_legacy_hook`, replace `self.assertIn('exec gin hooks run pre-commit "$@"', text)` with `self.assertIn('exec "$gin" hooks run pre-commit "$@"', text)` and add `self.assertIn(hooks.STABLE, text)`.
   - Add to `TestHooksInstall`:

     ```python
     def test_install_replaces_an_older_gin_shim(self):
         hook = self.root / ".git/hooks/pre-commit"
         hook.write_text("#!/bin/sh\n# generated by gin hooks install: pre-commit\n"
                         'command -v gin >/dev/null 2>&1 || { echo "gin is not on PATH; run ./install.sh" >&2; exit 1; }\n'
                         'exec gin hooks run pre-commit "$@"\n', encoding="utf-8")
         self.assertEqual("outdated", hooks.status(self.root)["pre-commit"])
         self.assertEqual("installed", hooks.install(self.root)["hooks"]["pre-commit"])
         self.assertEqual("ok", hooks.status(self.root)["pre-commit"])

     def test_a_hook_chaining_the_stable_lookup_counts_as_ok(self):
         (self.root / ".git/hooks/pre-push").write_text(
             f'#!/bin/sh\nmy-tool\n{hooks.chain_line("pre-push")}\n', encoding="utf-8")
         self.assertEqual("ok", hooks.status(self.root)["pre-push"])
         self.assertEqual("chained", hooks.install(self.root)["hooks"]["pre-push"])

     @unittest.skipIf(os.name == "nt", "runs the hook through sh")
     def test_hook_prefers_the_stable_shim_then_path_then_fails(self):
         hooks.install(self.root)
         hook = self.root / ".git/hooks/pre-commit"
         home = Path(self.tmp.name) / "home"
         stable = home / ".local/share/gin/bin/gin"
         stable.parent.mkdir(parents=True)
         stable.write_text('#!/bin/sh\necho "stable $*"\n', encoding="utf-8")
         stable.chmod(0o755)
         bindir = Path(self.tmp.name) / "pathbin"
         bindir.mkdir()
         (bindir / "gin").write_text('#!/bin/sh\necho "path $*"\n', encoding="utf-8")
         (bindir / "gin").chmod(0o755)
         env = {"HOME": str(home), "PATH": f"{bindir}:/usr/bin:/bin"}
         run = lambda: subprocess.run(["sh", str(hook)], capture_output=True, text=True, env=env)
         self.assertEqual("stable hooks run pre-commit\n", run().stdout)
         stable.unlink()
         self.assertEqual("path hooks run pre-commit\n", run().stdout)
         (bindir / "gin").unlink()
         failed = run()
         self.assertEqual(1, failed.returncode)
         self.assertIn("gin not found; open Claude Code once or run gin hooks install", failed.stderr)
     ```

4. Run: `python3 -m pytest tests/workflow_core/test_stable_shim.py tests/workflow_core/test_hooks.py -q`. Expected: `test_stable_shim.py` fails on import; the new `test_hooks.py` tests fail (`'ok' != 'outdated'`, no `chain_line`).

5. Create `workflow_core/stable_shim.py`:

   ```python
   """The stable shim at ~/.local/share/gin/bin/gin: git hooks run a plugin install's gin through it.

   A marketplace plugin root changes with every update, and no Claude Code variable reaches a git hook
   run from a terminal, so gin version --hook (each SessionStart) and gin hooks install rewrite this
   fixed file to point at the running plugin root."""

   from __future__ import annotations

   import os
   from pathlib import Path
   import shutil

   from .atomic import atomic_write_many
   from . import version_pin


   def shim_path() -> Path:
       override = os.environ.get("GIN_STABLE_SHIM")  # set by tests/conftest.py only
       return Path(override) if override else Path.home() / ".local/share/gin/bin/gin"


   def plugin_root() -> Path | None:
       root = Path(__file__).resolve().parents[2]
       return root if (root / "bin/gin").is_file() else None


   def _quote(text: str) -> str:
       return "'" + text.replace("'", "'\\''") + "'"


   def content(root: Path) -> str:
       return ("#!/bin/sh\n# gin stable shim: written by gin version --hook and gin hooks install\n"
               f"root={_quote(Path(root).as_posix())}\n"
               '[ -f "$root/bin/gin" ] || { echo "gin: plugin not found at $root; '
               'reinstall the gin plugin or run gin hooks install" >&2; exit 1; }\n'
               'exec sh "$root/bin/gin" "$@"\n')


   def write(root: Path | None = None) -> str:
       """'written', 'unchanged', or 'skipped' when gin does not run from a plugin root."""
       root = plugin_root() if root is None else Path(root)
       if root is None:
           return "skipped"
       target, text = shim_path(), content(root)
       if target.is_file() and target.read_text(encoding="utf-8", errors="replace") == text:
           return "unchanged"
       target.parent.mkdir(parents=True, exist_ok=True)
       atomic_write_many({target: text.encode("utf-8")}, mode=0o755)
       return "written"


   def other_gin(installed: str) -> tuple[str, str] | None:
       """The `gin` on PATH and its version, when it is not this plugin's and reports another version."""
       root = plugin_root()
       found = shutil.which("gin")
       if root is None or found is None:
           return None
       if Path(found).resolve() in {(root / "bin/gin").resolve(), shim_path().resolve()}:
           return None
       version = version_pin.version_of(found, "gin")
       return (found, version) if version and version != installed else None
   ```

   In `version_pin.py`, replace `qa_version` with:

   ```python
   def version_of(executable: str, name: str) -> str | None:
       """The version `<executable> --version` prints as `<name> X.Y.Z`, or None."""
       out = _output([executable, "--version"])
       parts = out.split() if out else []
       return parts[1] if len(parts) == 2 and parts[0] == name else None


   def qa_version() -> str | None:
       """The version the QA extension's `--version` prints, or None when it is missing or fails."""
       return version_of(QA, QA)
   ```

6. In `cli.py` `_version`, replace the `if options.hook:` block with:

   ```python
       if options.hook:
           from . import stable_shim

           try:
               stable_shim.write()
               other = stable_shim.other_gin(CLI_VERSION)
           except OSError:
               other = None
           if other is not None:
               print(f"gin: {other[0]} is gin {other[1]}, but this plugin runs gin {CLI_VERSION} "
                     f"({stable_shim.plugin_root() / 'bin/gin'}); remove {other[0]} or re-run the installer that put it there.")
           try:
               found = version_pin.verdict(CLI_VERSION, options.repository or Path.cwd())
           except OSError:
               return 0
           if found.status in ("older", "newer_major") or (found.status == "invalid" and found.reason is None):
               print(f"{version_pin.message(found, CLI_VERSION)} Tell the user before any other work.")
           return 0
   ```

7. In `hooks.py`:
   - After `_RUN, _LEGACY_RUN = ...` add:

     ```python
     STABLE = 'gin="$HOME/.local/share/gin/bin/gin"'  # the stable shim stable_shim.write() keeps current
     _STABLE_RUN = '"$gin" hooks run'
     ```

   - Replace `_shim` and `chain_hint` with:

     ```python
     def _shim(hook: str) -> str:
         return (f"#!/bin/sh\n# {MARKER}: {hook}\n{STABLE}\n"
                 '[ -x "$gin" ] || gin=$(command -v gin) || '
                 '{ echo "gin not found; open Claude Code once or run gin hooks install" >&2; exit 1; }\n'
                 f'exec "$gin" hooks run {hook} "$@"\n')


     def chain_line(hook: str) -> str:
         return f'{STABLE}; [ -x "$gin" ] || gin=gin; exec "$gin" hooks run {hook} "$@"'


     def _runs(text: str) -> bool:
         return _RUN in text or _STABLE_RUN in text


     def chain_hint(hook: str, hook_file: Path) -> str:
         return f"add `{chain_line(hook)}` to {hook_file} to chain it"
     ```

   - In `install` and `uninstall`, replace `_RUN in current` with `_runs(current)`. At the start of `install`, after the `missing` return, add:

     ```python
         from . import stable_shim

         try:
             shim = stable_shim.write()
         except OSError:
             shim = "failed"
     ```

     and add `"stable_shim": shim` to the returned dict.
   - In `status`, replace the `if MARKER in text or _RUN in text:` branch with:

     ```python
             if MARKER in text:
                 out[hook] = "ok" if STABLE in text else "outdated"
             elif _runs(text):
                 out[hook] = "ok"
     ```

   - In `findings`, add the case `f"{name} is an older gin shim that finds gin only on PATH; run {install}" if state == "outdated" else` before the `stale` case, and use `chain_line(name)` in the `occupied` action: ``f"{name} is occupied; chain `{chain_line(name)}` into {active / name}"``.
   - In `main` `install`, after the `ssh_keepalive` lines add:

     ```python
             if result.get("stable_shim") == "written":
                 from .stable_shim import shim_path
                 print(f"stable shim: {shim_path()} (the git hooks run the plugin's gin through it)")
     ```

     and change the occupied message to `print(f"add `{chain_line('<hook>')}` to the existing hook to chain it", file=sys.stderr)`.

8. Run: `python3 -m pytest tests/workflow_core/test_stable_shim.py tests/workflow_core/test_hooks.py tests/test_version_pins.py tests/workflow_core/test_prime.py -q`. Expected: all pass. Then `ls ~/.local/share/gin/bin/gin 2>&1` shows no file newer than the test run (`find ~/.local/share/gin -newer tests/conftest.py` prints nothing).

9. Commit: `feat(hooks): stable shim so git hooks find a plugin install's gin (gin-workflow-simpler-install)`.

### Track 5: Doctor findings for the plugin install
- **Dependencies**: Track 2, Track 4
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/stable_shim.py` (adds `stale_launcher`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/setup_service.py:633-644` (launcher finding; gin-qa message)
  - Test `tests/workflow_core/test_stable_shim.py` (stale launcher)
  - Test `tests/workflow_core/test_hooks.py` (doctor action for an outdated hook)
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** two findings with exact texts on top of Track 4's helpers; one function to add.
- **Interfaces**:
  - Consumes `stable_shim.plugin_root`, `version_pin.version_of`, hook state `"outdated"` (Track 4).
  - Produces `stable_shim.stale_launcher(installed: str) -> tuple[Path, str] | None`.
- **Acceptance criteria**:
  - `gin setup doctor` lists `hooks: pre-commit is an older gin shim that finds gin only on PATH; run gin hooks install` for an older shim.
  - From a plugin root, with `~/.local/bin` on `PATH` holding `gin` (or `gin.cmd`) of another version, doctor lists `install: <path> is gin <v>, the plugin is gin <installed>; remove it, or re-run the installer of the other harness that uses it`.
  - From a plugin root, the gin-qa mismatch action says `update the gin-qa plugin`, not `./install.sh`.
- **Estimated complexity**: low

Steps:

1. Add the failing tests. In `test_hooks.py` `TestHooksInstall`:

   ```python
   def test_doctor_tells_how_to_fix_an_outdated_hook(self):
       (self.root / ".git/hooks/pre-commit").write_text(
           "#!/bin/sh\n# generated by gin hooks install: pre-commit\nexec gin hooks run pre-commit \"$@\"\n", encoding="utf-8")
       actions = setup_service.doctor(repository=self.root)["actions"]
       self.assertIn("hooks: pre-commit is an older gin shim that finds gin only on PATH; run gin hooks install", actions)

   def test_doctor_names_a_stale_launcher(self):
       with mock.patch("workflow_core.stable_shim.stale_launcher", return_value=(Path("/h/.local/bin/gin"), "3.0.0")):
           actions = setup_service.doctor(repository=self.root)["actions"]
       self.assertTrue(any(a.startswith("install: /h/.local/bin/gin is gin 3.0.0, the plugin is gin ")
                           and a.endswith("; remove it, or re-run the installer of the other harness that uses it")
                           for a in actions), actions)
   ```

   In `test_stable_shim.py` `StableShimTest`:

   ```python
   def test_stale_launcher_on_path_is_reported(self):
       home = self.tmp / "home"
       (home / ".local/bin").mkdir(parents=True)
       (home / ".local/bin/gin").write_text("", encoding="utf-8")
       env = {"HOME": str(home), "USERPROFILE": str(home), "PATH": str(home / ".local/bin")}
       with mock.patch.dict(os.environ, env), \
            mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root), \
            mock.patch("workflow_core.version_pin.version_of", return_value="3.0.0"):
           self.assertEqual((home / ".local/bin/gin", "3.0.0"), stable_shim.stale_launcher("3.5.4"))
       with mock.patch.dict(os.environ, {**env, "PATH": "/usr/bin"}), \
            mock.patch("workflow_core.stable_shim.plugin_root", return_value=self.root):
           self.assertIsNone(stable_shim.stale_launcher("3.5.4"))
       with mock.patch.dict(os.environ, env), mock.patch("workflow_core.stable_shim.plugin_root", return_value=None):
           self.assertIsNone(stable_shim.stale_launcher("3.5.4"))

   ```

2. Run: `python3 -m pytest tests/workflow_core/test_stable_shim.py tests/workflow_core/test_hooks.py -q`. Expected: the outdated-hook test passes (Track 4 wrote that action); the two launcher tests fail (`no attribute 'stale_launcher'`).

3. Add to `stable_shim.py`:

   ```python
   def stale_launcher(installed: str) -> tuple[Path, str] | None:
       """An installer's launcher (~/.local/bin/gin or gin.cmd) on PATH with a version other than this plugin's."""
       if plugin_root() is None:
           return None
       bin_dir = Path.home() / ".local/bin"
       entries = [Path(entry).expanduser() for entry in os.environ.get("PATH", "").split(os.pathsep) if entry]
       if bin_dir not in entries:
           return None
       for name in ("gin", "gin.cmd"):
           candidate = bin_dir / name
           if candidate.exists():
               version = version_pin.version_of(str(candidate), "gin")
               if version and version != installed:
                   return candidate, version
       return None
   ```

4. In `setup_service.doctor`, replace the gin-qa loop at line 637-639 and add the launcher check after it:

   ```python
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
   ```

5. Run: `python3 -m pytest tests/workflow_core/test_stable_shim.py tests/workflow_core/test_hooks.py tests/workflow_core/test_setup_cli.py -q`. Expected: all pass.

6. Commit: `feat(doctor): report an older hook shim and a stale launcher (gin-workflow-simpler-install)`.

### Track 6: Installers for the plugin layout
- **Dependencies**: Track 1, Track 3
- **Files**:
  - Modify `install.sh:323-376` (`template_hooks_for_claude` copies the source), `:431-500` (`copy_src` copies `bin/`), `:538-545` (call), `:739` (`_vendor` in the launcher), `:1100-1105` (launcher only when needed)
  - Modify `install.ps1:103-114` (`Copy-PluginSource` copies `bin`), `:136-206` (`New-HooksFile` claude branch copies the source), `:442` (call), `:723` (`_vendor`), `:1176-1183` (launcher only when needed)
  - Test `tests/install_smoke_test.sh:136-142`, `:198-205`, `:342-372`, `:477-495`, `:563-575`
  - Test `tests/install_smoke_test.ps1:60-90`, `:160-170`, `:230-240`
  - Test `tests/workflow_core/test_harness_packaging.py:170-188`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** two installers in two shells, a long smoke test with many launcher assertions to move, and a PowerShell side that can only be checked in CI.
- **Interfaces**:
  - Consumes `plugins/*/src/bin/*` and `src/hooks/hooks.json` (Track 3), `scripts/_vendor/` (Track 1).
  - Produces bash `needs_launcher` (exit 0 when `--project` is set or a selected platform other than `claude` is) and PowerShell `Test-NeedsLauncher`.
  - Changes bash `template_hooks_for_claude <src> <dest> <root_var>` (was `<dest> <root_var>`) and PowerShell `New-HooksFile -SourcePath`.
- **Acceptance criteria**:
  - `./install.sh --platform claude --dry-run` prints `Skipping the gin launcher: the Claude Code plugin runs gin from its bin/` and no `would install gin launcher`; `--platform both`, any other platform, and `--project` still install it.
  - `plugins/gin-workflow/dist/claude-code/hooks/hooks.json` is byte for byte `src/hooks/hooks.json`; `dist/claude-code/bin/gin` exists and is executable.
  - A `--project` Claude install writes `.claude/hooks/hooks.json` with `${CLAUDE_PROJECT_DIR}/.claude` in place of both `${CLAUDE_PLUGIN_ROOT:-$PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_ROOT}`, and copies `.claude/bin/gin`.
  - The launcher directory `~/.local/lib/gin/<version>/` holds `_vendor/yaml/__init__.py`.
  - `bash tests/install_smoke_test.sh` exits 0; `tests/install_smoke_test.ps1` passes in the `windows` job.
- **Estimated complexity**: medium

Steps:

1. Update the tests first.
   - `test_harness_packaging.py` `test_only_the_claude_hooks_file_has_session_start_and_pre_compact_hooks`: replace the assertions on the claude file (lines 171-183) with

     ```python
     source = ROOT / "plugins/gin-workflow/src/hooks/hooks.json"
     self.assertEqual(source.read_bytes(), (self.dist / "claude-code/hooks/hooks.json").read_bytes())
     self.assertTrue(os.access(self.dist / "claude-code/bin/gin", os.X_OK) or os.name == "nt")
     ```

     keeping the loop over the codex, antigravity, and copilot files.
   - `tests/install_smoke_test.sh`:
     - lines 141-142: replace with `assert_contains "$output_file" "Skipping the gin launcher: the Claude Code plugin runs gin from its bin/"` and `assert_not_contains "$output_file" "would install gin launcher"`; add a run `./install.sh --platform both --dry-run >"$output_file"` asserting the two old launcher lines.
     - line 198: `--platform claude --plugin gin-qa` becomes `--platform both --plugin gin-qa` (the warning and the launcher line still apply).
     - lines 342-372: after the claude install, replace line 349 with `cmp plugins/gin-workflow/src/hooks/hooks.json "$MOCK_HOME/.claude/skills/gin/hooks/hooks.json"`, keep the `SessionStart`/`PreCompact` greps, add `[ -x "$MOCK_HOME/.claude/skills/gin/bin/gin" ]` and `assert_not_exists "$MOCK_HOME/.local/bin/gin"`; then run `HOME="$MOCK_HOME" ./install.sh --platform codex >/dev/null` before the launcher assertions at lines 365-372, and add `assert_exists "$MOCK_HOME/.local/lib/gin/$RELEASE_VERSION/_vendor/yaml/__init__.py"`.
     - line 477 (`--project`): add `assert_exists "$report_project/.claude/bin/gin"` and `assert_contains "$report_project/.claude/hooks/hooks.json" '${CLAUDE_PROJECT_DIR}/.claude/bin/gin'` and `assert_not_contains "$report_project/.claude/hooks/hooks.json" 'CLAUDE_PLUGIN_ROOT'`.
     - line 482 and line 572: `--platform claude` becomes `--platform codex`.
   - `tests/install_smoke_test.ps1`: every `Invoke-Installer` with `Platform = 'claude'` and no `Project` whose block asserts a launcher moves to `Platform = 'codex'`; add one `Platform = 'claude'` dry run asserting `Skipping the gin launcher`; at line 164-166 compare `.claude/hooks/hooks.json` with the source after replacing `${CLAUDE_PLUGIN_ROOT:-$PLUGIN_ROOT}` and `${CLAUDE_PLUGIN_ROOT}` by the project hooks root, and assert `.claude/bin/gin` exists.

2. Run: `python3 -m pytest tests/workflow_core/test_harness_packaging.py -q` and `bash tests/install_smoke_test.sh`. Expected: both fail (dist hooks differ from source; `Skipping the gin launcher` missing).

3. `install.sh`:
   - Replace `template_hooks_for_claude` (lines 323-376) with:

     ```bash
     # The Claude Code hooks are src/hooks/hooks.json: copied for a plugin, with the project root for --project.
     template_hooks_for_claude() {
       local src="$1" dest="$2" root_var="$3"
       if [ "$root_var" = '${CLAUDE_PLUGIN_ROOT}' ]; then
         cp -f "$src" "$dest"
         return
       fi
       sed -e "s|\${CLAUDE_PLUGIN_ROOT:-\$PLUGIN_ROOT}|$root_var|g" -e "s|\${CLAUDE_PLUGIN_ROOT}|$root_var|g" "$src" > "$dest"
     }
     ```

     and the call at line 541 with `claude) template_hooks_for_claude "$SCRIPT_DIR/plugins/$p_name/src/hooks/hooks.json" "$target_dir/hooks/hooks.json" "$hooks_root" ;;`.
   - In `copy_src`, add `"$target/bin"` to the `mkdir -p` line and a block for `bin` like the `scripts` block (`cp -rsf` with `--link`, else `cp -rf`).
   - Line 739: `gin-workflow) packages="workflow_core review_ledger _vendor" ;;`.
   - Before the final `for p_name` loop add:

     ```bash
     # Claude Code runs gin from the plugin's bin/; a project install and the other harnesses need the launcher.
     needs_launcher() {
       [ -n "$PROJECT_DIR" ] && return 0
       local platform
       for platform in antigravity codex opencode copilot; do
         matches_platform "$platform" && return 0
       done
       return 1
     }
     ```

     and in the loop:

     ```bash
       case "$p_name" in
         gin-workflow|gin-qa)
           if needs_launcher; then
             if [ "$p_name" = gin-workflow ]; then install_launcher "$p_name" "$LAUNCHER_VERSION"
             else install_launcher "$p_name" "$QA_LAUNCHER_VERSION"; fi
           else
             echo "Skipping the $(plugin_id "$p_name") launcher: the Claude Code plugin runs $(plugin_id "$p_name") from its bin/"
           fi ;;
         gin-ba) warn_if_gin_missing gin-ba ;;
       esac
     ```

4. `install.ps1`, the same changes:
   - `Copy-PluginSource`: add `'bin'` to the directory list.
   - `New-HooksFile`: add `[string]$SourcePath`; at the top, for `claude`:

     ```powershell
     if ($Harness -eq 'claude') {
         $text = [IO.File]::ReadAllText($SourcePath)
         if ($HooksRoot -ne '${CLAUDE_PLUGIN_ROOT}') {
             $text = $text.Replace('${CLAUDE_PLUGIN_ROOT:-$PLUGIN_ROOT}', $HooksRoot).Replace('${CLAUDE_PLUGIN_ROOT}', $HooksRoot)
         }
         Write-Utf8File -Path $OutputPath -Content $text
         return
     }
     ```

     and delete the `if ($Harness -eq 'claude')` block that built `SessionStart`/`PreCompact` (lines 156-186) and the `$preMatcher` claude case. Pass `-SourcePath (Join-Path $PluginDirectory 'src/hooks/hooks.json')` at line 442.
   - Line 723: `'gin-workflow' { @('workflow_core', 'review_ledger', '_vendor') }`.
   - Add `function Test-NeedsLauncher { if (-not [string]::IsNullOrWhiteSpace($Project)) { return $true }; foreach ($name in @('antigravity', 'codex', 'opencode', 'copilot')) { if (Test-Platform $name) { return $true } }; return $false }` and wrap `Install-Launcher -Name $name -Version $version` at line 1182 in `if (Test-NeedsLauncher) { ... } else { Write-Output "Skipping the $(Get-PluginId $name) launcher: the Claude Code plugin runs $(Get-PluginId $name) from its bin/" }`.

5. Run: `python3 -m pytest tests/workflow_core/test_harness_packaging.py tests/workflow_core/test_agent_files.py -q` and `bash tests/install_smoke_test.sh`. Expected: pass; the smoke test ends with its success line.

6. Commit: `feat(install): no launcher for a Claude-only install; hooks and bin/ from src (gin-workflow-simpler-install)`.

### Track 7: Docs for the marketplace install
- **Dependencies**: Track 4, Track 5, Track 6
- **Files**:
  - Modify `README.md:24-36` (dependencies row; "The plugin")
  - Modify `docs/getting-started.md:17-24`, `docs/getting-started.vi.md:17-24` (prerequisites)
  - Modify `docs/guides/windows.md:13-22`, `docs/guides/windows.vi.md:13-22` (Python, PyYAML, marketplace on Windows)
  - Modify `docs/reference/troubleshooting.md:3-15` (and new sections after it)
  - Modify `docs/reference/cli.md:55` (exit code 3 example)
  - Modify `docs/contributing.md:32-73` (install locally, refreshing installs, dependencies)
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `low`
- **Why:** documentation from the merged behavior, in English and Vietnamese; no design left.
- **Interfaces**:
  - Consumes the messages of Tracks 4-6 verbatim: `gin not found; open Claude Code once or run gin hooks install`; `gin: plugin not found at <root>; reinstall the gin plugin or run gin hooks install`; the `gin version --hook` mismatch line; `Skipping the gin launcher: ...`.
- **Acceptance criteria**:
  - README and getting started (both languages) give the marketplace install as the Claude Code install: `/plugin marketplace add giangdhwhtbr/gin-workflow`, then `/plugin install gin@gin-workflow-marketplace` (and `gin-qa@gin-workflow-marketplace`); Python 3.11 is the only prerequisite besides Git; `install.sh`/`install.ps1` are named for the other harnesses.
  - No page tells a Claude Code user to install PyYAML or jsonschema; `docs/contributing.md` keeps them for running the tests.
  - Troubleshooting has a section per new message: `gin not found; open Claude Code once or run gin hooks install`, `gin: plugin not found at <root>`, and the two-copies warning; the old "command not found after a marketplace install" section says to enable the plugin and restart the session.
  - `docs/reference/cli.md` exit code 3 names `boto3` (S3 attachments) as the example.
  - `docs/contributing.md` says a `--platform claude` install no longer refreshes `~/.local/bin/gin`, and that `bin/` files need mode `100755`.
  - `gin docs check README.md docs/getting-started.md docs/getting-started.vi.md docs/guides/windows.md docs/guides/windows.vi.md docs/reference/troubleshooting.md docs/reference/cli.md docs/contributing.md` exits 0, and `python3 -m pytest tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_harness_packaging.py -q` passes.
- **Estimated complexity**: low

Steps:

1. Run `gin rules --files <the files above>` and follow it. Read each page section named in Files.
2. Edit the English pages, then the Vietnamese ones with the same structure and links (the anchors change with the headings: update every link to `troubleshooting.md#gin-command-not-found-after-a-marketplace-install` that `git grep -n` finds).
3. Run the `gin docs check` command and the pytest command in the acceptance criteria. Expected: exit 0 and all pass.
4. Commit: `docs: marketplace install is the Claude Code install (gin-workflow-simpler-install)`.

### Track 8: Manual check on clean machines
- **Dependencies**: Track 7
- **Files**:
  - Modify `.planning/plans/2026-11-28-simpler-install.md` (records the result under `## Manual check results`)
- **Provider role**: `general`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** a person runs the check; the agent only writes the result down.
- **Human gate**: a person installs the plugin from the marketplace on a clean Linux machine and on Windows with Git Bash, from the pushed branch (`/plugin marketplace add giangdhwhtbr/gin-workflow@feat/simpler-install`), without `install.sh` and without PyYAML or jsonschema.
- **Acceptance criteria**: on each machine, `/gin:setup` completes, a new session shows the prime card, `gin hooks install` prints `stable shim: ...`, and a `git commit` from a terminal runs the pre-commit hook; the results are recorded with the date and the Claude Code version.
- **Estimated complexity**: low

Steps:

1. Ask the person for each machine's result: setup, prime card, `stable shim:` line, terminal commit (pass or the exact error).
2. Append `## Manual check results` to this plan with one line per machine: date, OS, Claude Code version (`claude --version`), and the four results.
3. Commit: `docs(plan): record the manual marketplace check (gin-workflow-simpler-install)`.

## Integration
- **Branch**: `feat/simpler-install`
- **Merge strategy**: parallel-then-merge (track worktrees merge into `feat/simpler-install` in dependency order)

## Validation
- [ ] `python3 -m pytest -n auto` passes
- [ ] `bash tests/install_smoke_test.sh` exits 0
- [ ] `test.yml` started by hand on the branch; its `windows` job (`tests/install_smoke_test.ps1`) passes
- [ ] `gin docs check` passes on the changed pages
- [ ] Track 8 results recorded for Linux and Windows

## Notes
- `hooks.status` reports an older gin shim as `outdated`, which `hooks status` and `/ship` count as not ok, so an existing repository is asked to run `gin hooks install` once; the older shim keeps working through `gin` on `PATH` meanwhile.
- A `--project` install keeps the launcher: a project's `.claude/` is not a plugin, so Claude Code does not put its `bin/` on `PATH`.
- The new `SessionStart`/`PreCompact` entries in `src/hooks/hooks.json` reference `${CLAUDE_PLUGIN_ROOT}` only and exit 0 when it is unset, so a Codex install that reads the source file skips them.
- On Windows, `bin/gin` tries `python3` first; a Microsoft Store `python3` stub makes it fail. The Windows guide (Track 7) says to install Python from python.org or winget, as it does today.
- The developer machine's `~/.local/bin/gin` (from `./install.sh --platform claude`) is no longer refreshed; `gin version --hook` and `gin setup doctor` report it once it falls behind.
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply exclusively to the Parent Bead (`gin-workflow-simpler-install`). Track beads close upon passing tests and code review to unblock dependents.
