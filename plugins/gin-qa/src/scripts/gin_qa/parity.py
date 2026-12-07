"""`gin-qa parity`: the `## Parity` declaration, the manifest of a capability, and `plan`."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import posixpath
import re
import shlex
import shutil
import subprocess
from typing import Any

from . import cases as tc
from .reqs import Effective, QaError

SECTION = "## Parity"
_ITEM = re.compile(r"^- (New|Legacy|Legacy environment|Malformed inputs): (.*)$")
_BACKTICKED = re.compile(r"`([^`]+)`")
_ENVIRONMENT = re.compile(r"^(\S.*?);\s*writes:\s*(yes|no)$")
_PIN = re.compile(r"^(TC-[A-Z][A-Z0-9-]*-\d{3,})@([0-9a-f]{8})$")


@dataclass
class Declaration:
    new: str                    # the New: command
    legacy: str | None          # the Legacy: command; None means recorded mode
    legacy_environment: str     # "" without Legacy:
    legacy_writes: bool
    malformed_inputs: bool


def home(eff: Effective) -> str:
    """The QA home: the parent of the evidence folder (`.` in a QA repository)."""
    return posixpath.dirname(eff.evidence_dir) or "."


def folder(eff: Effective, capability: str) -> str:
    return posixpath.normpath(posixpath.join(home(eff), "parity", capability))


def _command(name: str, value: str, where: str) -> tuple[str | None, list[str]]:
    found = _BACKTICKED.findall(value)
    if len(found) != 1:
        return None, [f"{where}: {name}: needs one backticked command"]
    try:
        argv = shlex.split(found[0])
    except ValueError as error:
        return None, [f"{where}: {name}: {error}"]
    if not any("{inputs}" in token for token in argv) or not any("{out}" in token for token in argv):
        return None, [f"{where}: {name}: needs {{inputs}} and {{out}}"]
    return found[0], []


def declared(root: Path, eff: Effective) -> tuple[Declaration | None, list[str]]:
    """The `## Parity` section of the guidelines, and its errors; `(None, [])` when there is no declaration."""
    path = root / eff.guidelines
    if not path.is_file():
        return None, []
    items: dict[str, tuple[int, str]] = {}
    inside = False
    header = 0
    for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if line.startswith("## "):
            inside = line.rstrip() == SECTION
            header = number if inside else header
        elif inside and (item := _ITEM.match(line.rstrip())):
            items.setdefault(item.group(1), (number, item.group(2).strip()))
    if not items:
        return None, []
    errors: list[str] = []
    new = legacy = None
    if "New" not in items:
        errors.append(f"{eff.guidelines}:{header}: needs a '- New:' line with one backticked command")
    for name in ("New", "Legacy"):
        if name in items:
            number, value = items[name]
            command, problems = _command(name, value, f"{eff.guidelines}:{number}")
            errors += problems
            new, legacy = (command, legacy) if name == "New" else (new, command)
    environment, writes = "", False
    if "Legacy" in items and "Legacy environment" not in items:
        errors.append(f"{eff.guidelines}:{items['Legacy'][0]}: Legacy: needs a '- Legacy environment:' line")
    if "Legacy environment" in items:
        number, value = items["Legacy environment"]
        match = _ENVIRONMENT.match(value)
        if match:
            environment, writes = match.group(1), match.group(2) == "yes"
        else:
            errors.append(f"{eff.guidelines}:{number}: Legacy environment: is '<name>; writes: yes|no'")
    malformed = False
    if "Malformed inputs" in items:
        number, value = items["Malformed inputs"]
        if value in ("yes", "no"):
            malformed = value == "yes"
        else:
            errors.append(f"{eff.guidelines}:{number}: Malformed inputs: is yes or no")
    if errors or new is None:
        return None, errors
    return Declaration(new, legacy, environment if legacy else "", writes if legacy else False, malformed), []


def require(root: Path, eff: Effective) -> Declaration:
    found, errors = declared(root, eff)
    if errors:
        raise QaError("\n".join(errors))
    if found is None:
        raise QaError(f"{eff.guidelines}: no '{SECTION}' section; write it with /gin-qa:parity <capability>")
    return found


def load_manifest(root: Path, eff: Effective, capability: str, fresh: bool = False) -> dict[str, Any]:
    """The manifest (or the fresh manifest) of `capability`; `{"cases": []}` without the file."""
    shown = posixpath.join(folder(eff, capability), "fresh/cases.json" if fresh else "cases.json")
    path = root / shown
    if not path.is_file():
        return {"cases": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise QaError(f"{shown}: cannot be read as JSON: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("cases"), list):
        raise QaError(f"{shown}: must be a JSON object with a 'cases' list")
    return data


def parity_cases(root: Path, eff: Effective, capability: str) -> dict[str, tc.Case]:
    return {case.id: case for case in tc.load(root, eff.cases_dir)[0]
            if case.type == "parity" and case.cap == capability}


def screens(eff: Effective, capability: str) -> list[dict[str, Any]]:
    """Confirmed legacy asset folders of `capability` from `gin specs assets list`: date, kind, confirmed, path, screens."""
    if eff.layout != "sdd":
        return []
    executable = shutil.which("gin")
    if executable is None:
        raise QaError("gin is not on PATH; install gin-workflow first")
    result = subprocess.run([executable, "specs", "assets", "list", capability, "--format", "json",
                             "--repository", str(eff.project_root)], capture_output=True, text=True)
    if result.returncode != 0:
        raise QaError(result.stderr.strip() or f"gin specs assets list exited {result.returncode}")
    try:
        rows = json.loads(result.stdout)
    except ValueError as error:
        raise QaError(f"gin specs assets list printed no JSON: {error}") from error
    if not isinstance(rows, list):
        raise QaError("gin specs assets list printed no list; update gin")
    return [row for row in rows if row.get("kind") == "legacy" and row.get("confirmed")]


def case_findings(cases: list[tc.Case]) -> list[str]:
    """A parity case needs a `Legacy:` reference with a screen."""
    return [f"{case.path}:{case.line}: {case.id}: a parity case needs a Legacy: field with at least one "
            "<description.md path>#<screen>"
            for case in cases
            if case.type == "parity" and not any(ref.partition("#")[2].strip() for ref in tc.legacy_refs(case))]


def _bad_name(name: Any) -> bool:
    return not isinstance(name, str) or not name or "/" in name or "\\" in name or name in (".", "..")


def _entry_findings(root: Path, eff: Effective, capability: str, row: Any, where: str, *, fresh: bool,
                    recorded: bool, inputs: str) -> list[str]:
    """Input, output, mask, and tolerance findings of one manifest entry."""
    if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"]:
        return [f"{where}: an entry needs an id"]
    at = f"{where}: {row['id']}"
    findings = [f"{at}: an entry id has no '#'"] if "#" in row["id"] else []
    name = row.get("input")
    if _bad_name(name):
        findings.append(f"{at}: input {name} must be a file name without '/'")
    elif not (root / inputs / name).is_file():
        findings.append(f"{at}: input {name} is not a file of {inputs}")
    if recorded and not fresh:
        legacy_dir = posixpath.normpath(posixpath.join(home(eff), "legacy", capability))
        legacy = row.get("legacy")
        if _bad_name(legacy):
            findings.append(f"{at}: recorded mode needs a legacy file name without '/'"
                            if legacy is not None else f"{at}: recorded mode needs a legacy file name")
        elif not (root / legacy_dir / legacy).is_file():
            findings.append(f"{at}: legacy output {legacy} is not a file of {legacy_dir}")
    masks = row.get("mask", [])
    for mask in masks if isinstance(masks, list) else [masks]:
        if not isinstance(mask, dict):
            findings.append(f"{at}: a mask is an object")
        elif not str(mask.get("why") or "").strip():
            findings.append(f"{at}: a mask needs a why")
    if "tolerance" in row and not _has_why(row["tolerance"]):
        findings.append(f"{at}: a tolerance needs a why")
    return findings


def _has_why(tolerance: Any) -> bool:
    return isinstance(tolerance, dict) and bool(str(tolerance.get("why") or "").strip())


def plan(root: Path, eff: Effective, capability: str) -> dict[str, Any]:
    """What `gin-qa parity run` needs before it can run: missing, stale, and orphan entries, uncovered screens,
    and findings."""
    capability = tc.capability_arg(capability)
    cases = parity_cases(root, eff, capability)
    declaration, findings = declared(root, eff)
    if declaration is None and not findings:
        findings.append(f"{eff.guidelines}: no '{SECTION}' section")
    recorded = declaration is not None and declaration.legacy is None
    base = folder(eff, capability)
    named: set[str] = set()
    stale: list[dict[str, str]] = []
    orphan: list[dict[str, str]] = []
    seen: dict[str, str] = {}
    refs = {ref for case in cases.values() for ref in tc.legacy_refs(case)}
    not_compared: set[str] = set()
    for fresh in (False, True):
        shown = posixpath.join(base, "fresh/cases.json" if fresh else "cases.json")
        try:
            manifest = load_manifest(root, eff, capability, fresh)
        except QaError as error:
            findings.append(str(error))
            continue
        if "tolerance" in manifest and not _has_why(manifest["tolerance"]):
            findings.append(f"{shown}: the tolerance needs a why")
        if not fresh:
            not_compared = {row.get("screen") for row in manifest.get("notCompared", []) if isinstance(row, dict)}
        inputs = posixpath.join(base, "fresh/inputs" if fresh else "inputs")
        for row in manifest["cases"]:
            findings += _entry_findings(root, eff, capability, row, shown, fresh=fresh, recorded=recorded,
                                        inputs=inputs)
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                continue
            if row["id"] in seen:
                findings.append(f"{shown}: {row['id']}: duplicate entry id (also in {seen[row['id']]})")
            seen.setdefault(row["id"], shown)
            if fresh:
                continue
            pin = _PIN.match(row["case"]) if isinstance(row.get("case"), str) else None
            if pin is None or pin.group(1) not in cases:
                orphan.append({"id": row["id"]})
                continue
            named.add(pin.group(1))
            if pin.group(2) != tc.hash8(cases[pin.group(1)]):
                stale.append({"id": row["id"], "tc": pin.group(1), "pinned": pin.group(2),
                              "current": tc.hash8(cases[pin.group(1)])})
    rows = screens(eff, capability)
    by_path = {row["path"]: row["screens"] for row in rows}
    for case in cases.values():
        for ref in tc.legacy_refs(case):
            path, _, screen = ref.partition("#")
            at = f"{case.path}:{case.line}: {case.id}: Legacy: {ref}"
            if not screen.strip():
                continue
            if not (eff.project_root / path).is_file():
                findings.append(f"{at}: no such file")
            elif eff.layout == "sdd" and path not in by_path:
                findings.append(f"{at}: {path} is not a confirmed legacy description of {capability}")
            elif eff.layout == "sdd" and screen not in by_path[path]:
                findings.append(f"{at}: no screen '{screen}' in {path}")
    uncovered = [{"path": row["path"], "screen": screen} for row in rows for screen in row["screens"]
                 if f"{row['path']}#{screen}" not in refs | not_compared]
    return {"missing": [{"tc": case_id, "title": case.title} for case_id, case in cases.items() if case_id not in named],
            "stale": stale, "orphan": orphan, "uncovered": uncovered, "findings": findings}
