"""`gin-qa parity`: the `## Parity` declaration, the manifest of a capability, and `plan`."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import posixpath
import re
import shlex
import shutil
import signal
import subprocess
import sys
from typing import Any, Sequence

from . import cases as tc
from .reqs import Effective, QaError, workspace_checkouts
from .vendor import compare

SECTION = "## Parity"
TIMEOUT_SECONDS = 600
_ITEM = re.compile(r"^- (New|Legacy|Legacy environment|Malformed inputs): (.*)$")
_BACKTICKED = re.compile(r"`([^`]+)`")
_ENVIRONMENT = re.compile(r"^(\S.*?);\s*writes:\s*(yes|no)$")
_PIN = re.compile(r"^(TC-[A-Z][A-Z0-9-]*-\d{3,})@([0-9a-f]{8})$")
CHECKS = ("Ran", "Same behaviour", "Screens covered", "Fresh inputs", "Canary", "Comparison self-check")
MIN_FRESH = 10
DOES_NOT_PROVE = (
    "Fields the drivers do not extract are not compared.",
    "The runs may not have tested the commit being shipped; see the commit of each run.",
    "Screens recorded as not compared are not covered.",
    "Inputs nobody tried are not covered.")
_DIFFERING = ("differs", "differs-approved")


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


def runs(root: Path, eff: Effective, capability: str) -> list[dict[str, Any]]:
    """Each readable `run.json` of `capability` plus `run`: its folder, oldest first (`started`, then folder name)."""
    base = posixpath.join(folder(eff, capability), "runs")
    found: list[dict[str, Any]] = []
    for path in sorted((root / base).glob("*/run.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and isinstance(record.get("kind"), str) and isinstance(record.get("started"), str):
            found.append({**record, "run": posixpath.join(base, path.parent.name)})
    return sorted(found, key=lambda record: (record["started"], record["run"]))


def latest(root: Path, eff: Effective, capability: str, kind: str) -> dict[str, Any] | None:
    return next((record for record in reversed(runs(root, eff, capability)) if record["kind"] == kind), None)


def equivalence(root: Path, run: dict[str, Any]) -> dict[str, Any] | None:
    """The run's `EQUIVALENCE.json`; None when it is missing or unreadable."""
    try:
        data = json.loads((root / run["run"] / "EQUIVALENCE.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _program(root: Path, command: str) -> tuple[list[str], str]:
    """(argv, the resolved program) of a declared command, resolved as `gin_qa/tests.py` resolves a Run command."""
    argv = shlex.split(command)
    program = shutil.which(str(root / argv[0]) if "/" in argv[0] or "\\" in argv[0] else argv[0])
    if program is None:
        raise QaError(f"{argv[0]}: not found; check the Parity section of the guidelines")
    return argv, program


def _new_run_folder(root: Path, eff: Effective, capability: str, kind: str) -> str:
    """Creates `parity/<cap>/runs/<UTC stamp>-<kind>`, with `-2`, `-3`, ... when another run took the name."""
    base = posixpath.join(folder(eff, capability), "runs")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%S") + f"-{kind}"
    shown, number = posixpath.join(base, stamp), 2
    (root / base).mkdir(parents=True, exist_ok=True)
    while True:
        try:
            (root / shown).mkdir()
            return shown
        except FileExistsError:  # another run started in the same second
            shown, number = posixpath.join(base, f"{stamp}-{number}"), number + 1


def _kill_tree(proc: subprocess.Popen[bytes]) -> None:
    """Kills the command and everything it started, so nothing keeps the checkout busy."""
    if os.name == "nt":
        if subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                          check=False).returncode:
            proc.kill()  # at least the command itself, so the wait that follows ends
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:  # the group already exited
        pass


def _execute(root: Path, program: str, argv: list[str], side: str, record: dict[str, Any],
             findings: list[str]) -> None:
    """Runs one side without a shell; its stdout goes to stderr. Exit, timeout, and failure go to `record`.

    A timeout kills the whole process tree and waits for it before the timeout is recorded."""
    try:
        with subprocess.Popen([program, *argv[1:]], cwd=root, stdout=sys.stderr,
                              start_new_session=os.name != "nt") as proc:
            try:
                record["exits"][side] = proc.wait(timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                _kill_tree(proc)
                proc.wait()
                record["timed_out"].append(side)
                findings.append(f"{side}: timed out after {TIMEOUT_SECONDS} seconds")
                return
            except BaseException:  # an interrupt must not orphan the command tree
                _kill_tree(proc)
                proc.wait()
                raise
    except OSError as error:
        findings.append(f"{side}: {error}")
        return
    if record["exits"][side]:
        findings.append(f"{side}: exited {record['exits'][side]}")


def _head(root: Path) -> str:
    done = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def _select(root: Path, eff: Effective, capability: str, fresh: bool, declaration: Declaration, kind: str,
            ) -> tuple[list[dict[str, Any]], list[str], dict[str, tc.Case], dict[str, Any]]:
    """(entries to run, stale ids, parity cases, manifest); every unusable input is a QaError before any write."""
    cases = parity_cases(root, eff, capability)
    manifest = load_manifest(root, eff, capability, fresh)
    entries: list[dict[str, Any]] = []
    stale: list[str] = []
    for row in manifest["cases"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str):
            raise QaError(f"{capability}: a manifest entry needs an id; run gin-qa parity plan {capability}")
        pin = _PIN.match(row["case"]) if isinstance(row.get("case"), str) else None
        if not fresh and (pin is None or pin.group(1) not in cases or pin.group(2) != tc.hash8(cases[pin.group(1)])):
            stale.append(row["id"])
            continue
        entries.append(row)
    if not entries:
        raise QaError(f"no fresh entry; add inputs to {posixpath.join(folder(eff, capability), 'fresh/cases.json')}"
                      if fresh else f"no current entry; run gin-qa parity plan {capability}")
    inputs = posixpath.join(folder(eff, capability), "fresh/inputs" if fresh else "inputs")
    legacy_dir = posixpath.join(home(eff), "legacy", capability)
    for row in entries:
        for key, where in (("input", inputs), *((("legacy", legacy_dir),) if declaration.legacy is None
                                                 and kind == "full" else ())):
            if _bad_name(row.get(key)) or not (root / where / row[key]).is_file():
                raise QaError(f"{row['id']}: {key} {row.get(key)!r} is not a file name of {where}; "
                              f"run gin-qa parity plan {capability}")
    return entries, stale, cases, manifest


def _verdict_to_result(verdicts: list[str]) -> str:
    return "failed" if "differs" in verdicts else "blocked" if "missing" in verdicts else "passed"


def run(root: Path, eff: Effective, capability: str, *, canary: str | None = None,
        fresh: bool = False) -> dict[str, Any]:
    """One full, canary, or fresh run: both sides' outputs, `compare.py`'s verdicts, and (full) the case results."""
    capability = tc.capability_arg(capability)
    declaration = require(root, eff)
    if canary is not None and fresh:
        raise QaError("--canary and --fresh exclude each other")
    if fresh and declaration.legacy is None:
        raise QaError(f"--fresh needs a Legacy: command in the {SECTION} section of {eff.guidelines}; "
                      "recorded mode has none")
    kind = "canary" if canary else "fresh" if fresh else "full"
    patch = base = None
    if canary is not None:
        patch = Path(canary)
        if not patch.is_file() or patch.stat().st_size == 0:
            raise QaError(f"{canary}: the canary patch must be a non-empty file")
        base = latest(root, eff, capability, "full")
        if base is None:
            raise QaError(f"no full run of {capability} to compare a canary against; run gin-qa parity run first")
    live = (base["mode"] == "live") if base else declaration.legacy is not None
    sides = {"new": declaration.new, "legacy": declaration.legacy if live and kind != "canary" else None}
    programs = {side: _program(root, command) for side, command in sides.items() if command}
    entries, stale, cases, manifest = _select(root, eff, capability, fresh, declaration, kind)

    shown = _new_run_folder(root, eff, capability, kind)
    run_dir = root / shown
    inputs_dir = posixpath.join(folder(eff, capability), "fresh/inputs" if fresh else "inputs")
    (run_dir / "inputs").mkdir()
    for row in entries:
        shutil.copyfile(root / inputs_dir / row["input"], run_dir / "inputs" / row["input"])
    if patch is not None:
        shutil.copyfile(patch, run_dir / "canary.patch")
    legacy_source = posixpath.join(home(eff), "legacy", capability)
    if not live or kind == "canary":
        (run_dir / "legacy").mkdir()
        for row in entries:
            source = (root / base["run"] / "legacy" / row["input"]) if base else root / legacy_source / row["legacy"]
            if source.is_file():
                shutil.copyfile(source, run_dir / "legacy" / row["input"])
    out = {"new": str(run_dir / "new"), "legacy": str(run_dir / "legacy")}
    commands = {side: [token.replace("{inputs}", str(run_dir / "inputs")).replace("{out}", out[side])
                       for token in programs[side][0]] if side in programs else None for side in ("new", "legacy")}
    record: dict[str, Any] = {
        "parity": capability, "kind": kind, "mode": "live" if live else "recorded",
        "started": datetime.now(timezone.utc).isoformat(), "commit": _head(root), "commands": commands,
        "exits": {"new": None, "legacy": None}, "timed_out": [], "entries": [row["id"] for row in entries],
        "stale": stale, "base": base["run"] if base else None, "compare_exit": None}
    checkouts = workspace_checkouts(eff)
    if checkouts:
        record["checkouts"] = checkouts
    _write_json(run_dir / "run.json", record)
    findings: list[str] = []
    for side, (argv, program) in programs.items():
        _execute(root, program, commands[side], side, record, findings)
    _write_json(run_dir / "run.json", record)

    compared: dict[str, Any] = {
        "system": capability,
        "legacy": {"label": declaration.legacy_environment if live else "recorded outputs",
                   "command": declaration.legacy or ""},
        "new": {"label": "new", "command": declaration.new},
        "cases": [{"id": row["id"], "title": cases[_PIN.match(row["case"]).group(1)].title if not fresh else row["id"],
                   **{key: row[key] for key in ("case", "input", "mask", "tolerance", "approvedDifference")
                      if key in row},
                   "legacy": f"legacy/{row['input']}", "new": f"new/{row['input']}"} for row in entries]}
    if "tolerance" in manifest:
        compared["tolerance"] = manifest["tolerance"]
    _write_json(run_dir / "cases.json", compared)
    record["compare_exit"] = compare.main([str(run_dir / "cases.json"), "--out", str(run_dir / "EQUIVALENCE.json"),
                                           "--quiet"])
    _write_json(run_dir / "run.json", record)
    if record["compare_exit"] == 2:
        raise QaError(f"{shown}: compare.py refused the comparison; see its message above")
    result = equivalence(root, {"run": shown})
    if result is None:
        raise QaError(f"{shown}/EQUIVALENCE.json: not written")
    rows = [{"id": row["id"], "verdict": row["verdict"], "reason": row["reason"]} for row in result["cases"]]
    recorded: list[dict[str, str]] = []
    if kind == "full":
        by_case: dict[str, list[str]] = {}
        for row, verdict in zip(entries, rows):
            by_case.setdefault(_PIN.match(row["case"]).group(1), []).append(verdict["verdict"])
        for case_id, verdicts in by_case.items():
            status = _verdict_to_result(verdicts)
            try:
                tc.record_result(root, eff.cases_dir, case_id, status, run=shown, evidence=[shown])
            except (ValueError, OSError) as error:
                findings.append(f"{case_id}: result not recorded: {error}")
                continue
            recorded.append({"tc": case_id, "result": status})
    failed = (any(row["verdict"] in ("differs", "missing") for row in rows) or bool(record["timed_out"])
              or any(code != 0 for code in record["exits"].values() if code is not None)
              or any(side in programs and record["exits"][side] is None for side in programs)
              or record["compare_exit"] != 0)
    return {"run": shown, "kind": kind, "mode": record["mode"], "exit": 1 if failed else 0, "entries": rows,
            "recorded": recorded, "findings": findings}


def _git_email(root: Path) -> str:
    done = subprocess.run(["git", "config", "user.email"], cwd=root, capture_output=True, text=True, check=False)
    if not done.stdout.strip():
        raise QaError("git config user.email is not set; set it so the acceptance names who accepted")
    return done.stdout.strip()


def accept(root: Path, eff: Effective, capability: str, target: str, reason: str) -> dict[str, str]:
    """Records a person's acceptance: a difference of an entry, or a screen that is not compared."""
    capability = tc.capability_arg(capability)
    require(root, eff)
    tc.one_line(reason)
    by, at = _git_email(root), datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = posixpath.join(folder(eff, capability), "cases.json")
    if "#" in target:
        if not any(f"{row['path']}#{name}" == target for row in screens(eff, capability) for name in row["screens"]):
            raise QaError(f"{target}: not a screen of a confirmed legacy description of {capability}")
        manifest = load_manifest(root, eff, capability)
        if not (root / path).is_file():
            manifest = {"system": capability, "cases": []}
        rows = [row for row in manifest.get("notCompared", []) if not (isinstance(row, dict) and row.get("screen") == target)]
        manifest["notCompared"] = [*rows, {"screen": target, "reason": reason, "by": by, "at": at}]
        kind = "screen"
    else:
        kind = "entry"
        for fresh in (False, True):
            manifest = load_manifest(root, eff, capability, fresh)
            found = next((row for row in manifest["cases"] if isinstance(row, dict) and row.get("id") == target), None)
            if found is not None:
                break
        else:
            raise QaError(f"{target}: no such entry in the manifest or the fresh manifest of {capability}")
        found.update({"approvedDifference": reason, "approvedBy": by, "approvedAt": at})
        path = posixpath.join(folder(eff, capability), "fresh/cases.json" if fresh else "cases.json")
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    tc.write_atomic(root / path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    return {"capability": capability, "target": target, "kind": kind, "reason": reason, "by": by, "at": at,
            "file": path}


@dataclass
class _Used:
    """A run the verdict reads: its `run.json`, `EQUIVALENCE.json`, and what its `cases.json` pinned."""
    run: dict[str, Any]
    result: dict[str, Any] | None
    records: dict[str, dict[str, Any]]
    pins: dict[str, Any]

    @property
    def totals(self) -> dict[str, Any]:
        totals = (self.result or {}).get("totals")
        return totals if isinstance(totals, dict) else {}


def _id_rows(value: Any) -> list[dict[str, Any]]:
    return [row for row in value if isinstance(row, dict) and isinstance(row.get("id"), str)] \
        if isinstance(value, list) else []


def _used(root: Path, eff: Effective, capability: str, kind: str) -> _Used | None:
    run = latest(root, eff, capability, kind)
    if run is None:
        return None
    result = equivalence(root, run)
    try:
        compared = json.loads((root / run["run"] / "cases.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        compared = {}
    return _Used(run, result, {row["id"]: row for row in _id_rows((result or {}).get("cases"))},
                 {row["id"]: row.get("case") for row in _id_rows(compared.get("cases") if isinstance(compared, dict) else None)})


def _approved(row: dict[str, Any]) -> bool:
    return bool(str(row.get("approvedDifference") or "").strip())


def _ids(rows: Sequence[Any]) -> str:
    return ", ".join(sorted(rows))


def _is_same(row: dict[str, Any], cases: dict[str, tc.Case], full: _Used | None) -> bool:
    """The entry's pin is current, the latest full run compared that pin, and it read `same` or an accepted difference."""
    pin = row.get("case")
    match = _PIN.match(pin) if isinstance(pin, str) else None
    if match is None or match.group(1) not in cases or match.group(2) != tc.hash8(cases[match.group(1)]):
        return False
    if full is None or full.pins.get(row["id"]) != pin:
        return False
    found = full.records.get(row["id"], {}).get("verdict")
    return found == "same" or (found in _DIFFERING and _approved(row))


def _unaccepted(used: _Used | None, rows: list[dict[str, Any]]) -> list[str]:
    """Ids a run read as a difference that the manifest does not accept now."""
    accepted = {row["id"] for row in rows if _approved(row)}
    return [id_ for id_, record in (used.records if used else {}).items()
            if record.get("verdict") in _DIFFERING and id_ not in accepted]


def _ran(full: _Used | None) -> tuple[str, str]:
    if full is None:
        return "fail", "no full run"
    if full.totals.get("executed", 0) < 1:
        return "fail", "nothing was compared"
    missing = [id_ for id_, record in full.records.items() if record.get("verdict") == "missing"]
    if missing:
        return "fail", f"missing outputs: {_ids(missing)}"
    return "pass", f"{full.totals['executed']} entries compared in {full.run['run']}"


def _same_behaviour(full: _Used | None, rows: list[dict[str, Any]]) -> tuple[str, str]:
    if full is None:
        return "fail", "no full run"
    differing = _unaccepted(full, rows)
    if differing:
        return "fail", f"differs and is not accepted: {_ids(differing)}"
    accepted = [id_ for id_, record in full.records.items() if record.get("verdict") in _DIFFERING]
    return "pass", f"accepted differences: {_ids(accepted)}" if accepted else "no entry differs"


def _screens_covered(scope: list[dict[str, Any]], cases: dict[str, tc.Case], rows: list[dict[str, Any]],
                     manifest: dict[str, Any], full: _Used | None) -> tuple[str, str]:
    if not scope:
        return "gap", "no confirmed legacy folder"
    by_case: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if isinstance(row.get("case"), str):
            by_case.setdefault(row["case"].partition("@")[0], []).append(row)
    covered = {ref for case_id, case in cases.items()
               if by_case.get(case_id) and all(_is_same(row, cases, full) for row in by_case[case_id])
               for ref in tc.legacy_refs(case)}
    skipped = {row.get("screen"): row.get("reason", "") for row in manifest.get("notCompared", []) if isinstance(row, dict)}
    gaps = [f"{ref}: not compared: {skipped[ref]}" if ref in skipped else f"{ref}: no current case"
            for row in scope for screen in row["screens"] if (ref := f"{row['path']}#{screen}") not in covered]
    return ("gap", "; ".join(gaps)) if gaps else ("pass", f"{sum(len(row['screens']) for row in scope)} screens covered")


def _fresh_inputs(declaration: Declaration | None, full: _Used | None, fresh: _Used | None,
                  fresh_rows: list[dict[str, Any]]) -> tuple[str, str]:
    differing = _unaccepted(fresh, fresh_rows)
    if differing:
        return "fail", f"differs and is not accepted: {_ids(differing)}"
    if declaration is not None and declaration.legacy is None:
        return "gap", "the legacy system cannot run here (no Legacy: command)"
    if fresh is None:
        return "gap", "no fresh run"
    known = {record.get("legacySha256") for record in (full.records.values() if full else ())}
    counted = [id_ for id_, record in fresh.records.items()
               if record.get("verdict") != "missing" and record.get("bytes", {}).get("legacy", 0) > 0
               and record.get("legacySha256") not in known]
    if len(counted) < MIN_FRESH:
        return "gap", f"{len(counted)} of {MIN_FRESH} fresh inputs count in {fresh.run['run']}"
    return "pass", f"{len(counted)} fresh inputs count in {fresh.run['run']}"


def _canary(full: _Used | None, canary: _Used | None) -> tuple[str, str]:
    if canary is None:
        return "gap", "no canary run"
    turned = [id_ for id_, record in (full.records if full else {}).items()
              if record.get("verdict") == "same" and canary.records.get(id_, {}).get("verdict") in _DIFFERING]
    if turned:
        return "pass", f"{_ids(turned)} turned from same to differs in {canary.run['run']}"
    return "fail", "the canary run changed no entry"


def _self_check(used: list[_Used]) -> tuple[str, str]:
    if not used:
        return "fail", "no run to check"
    for each in used:
        check = (each.result or {}).get("selfCheck")
        check = check if isinstance(check, dict) else {}
        if check.get("passed") is not True:
            return "fail", f"{each.run['run']}: {check.get('detail') or 'EQUIVALENCE.json has no self-check'}"
    return "pass", f"{len(used)} run{'s' if len(used) != 1 else ''} detected a one-byte change to their legacy outputs"


def _masks(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    found = []
    for row in rows:
        masks = row.get("mask", [])
        for mask in masks if isinstance(masks, list) else [masks]:
            if isinstance(mask, dict) and ("regex" in mask or "bytes" in mask):
                kind = "regex" if "regex" in mask else "bytes"
                found.append({"entry": row["id"], "mask": f"{kind} {mask[kind]}", "why": str(mask.get("why") or "")})
    return found


def _tolerances(manifest: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    for entry_id, tolerance in [("", manifest.get("tolerance")), *((row["id"], row.get("tolerance")) for row in rows)]:
        if isinstance(tolerance, dict):
            found.append({"entry": entry_id, "rel": tolerance.get("rel"), "abs": tolerance.get("abs"),
                          "why": str(tolerance.get("why") or "")})
    return found


def verdict(root: Path, eff: Effective, capability: str, sources: Sequence[str] = (),
            declaration: Declaration | None = None) -> dict[str, Any]:
    """`proven`, `partly proven`, or `not proven` with the six checks, computed from the manifests, the cases, the
    screens, and the latest full, canary, and fresh run. Writes nothing. `declaration` None means it is unknown."""
    capability = tc.capability_arg(capability)
    cases = parity_cases(root, eff, capability)
    manifest = load_manifest(root, eff, capability)
    fresh_manifest = load_manifest(root, eff, capability, True)
    rows, fresh_rows = _id_rows(manifest["cases"]), _id_rows(fresh_manifest["cases"])
    scope = screens(eff, capability)
    if sources:
        unknown = [path for path in sources if path not in {row["path"] for row in scope}]
        if unknown:
            raise QaError(f"{unknown[0]}: not a confirmed legacy description of {capability}")
        scope = [row for row in scope if row["path"] in sources]
    full, canary, fresh = (_used(root, eff, capability, kind) for kind in ("full", "canary", "fresh"))
    used = [each for each in (full, canary, fresh) if each is not None]
    outcomes = (_ran(full), _same_behaviour(full, rows), _screens_covered(scope, cases, rows, manifest, full),
                _fresh_inputs(declaration, full, fresh, fresh_rows), _canary(full, canary), _self_check(used))
    states = [state for state, _ in outcomes]
    return {"capability": capability,
            "verdict": "not proven" if "fail" in states else "proven" if set(states) == {"pass"} else "partly proven",
            "checks": [{"check": check, "state": state, "reason": reason} for check, (state, reason) in zip(CHECKS, outcomes)],
            "masks": _masks(rows) + _masks(fresh_rows),
            "tolerances": _tolerances(manifest, rows) + _tolerances(fresh_manifest, fresh_rows),
            "accepted": [{"entry": row["id"], "reason": row["approvedDifference"], "by": row.get("approvedBy", ""),
                          "at": row.get("approvedAt", "")} for row in rows + fresh_rows if _approved(row)],
            "not_compared": [{"screen": row.get("screen", ""), "reason": row.get("reason", ""), "by": row.get("by", ""),
                              "at": row.get("at", "")} for row in manifest.get("notCompared", []) if isinstance(row, dict)],
            "runs": [{"kind": each.run["kind"], "run": each.run["run"], "mode": each.run.get("mode", ""),
                      "started": each.run["started"], "commit": each.run.get("commit", "")} for each in used],
            "does_not_prove": list(DOES_NOT_PROVE)}


def report_rows(root: Path, eff: Effective, capabilities: Sequence[str]) -> list[dict[str, Any]]:
    """One verdict row (plus `label`) per capability with a confirmed legacy folder; none for another layout."""
    declaration, _ = declared(root, eff)
    found = []
    for capability in capabilities:
        try:
            if not screens(eff, capability):
                continue
            row = verdict(root, eff, capability, declaration=declaration)
        except QaError:
            continue
        found.append({**row, "label": row["verdict"] if parity_cases(root, eff, capability)
                      else "not proven (no parity case)"})
    return found
