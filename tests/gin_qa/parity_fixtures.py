"""Shared helpers for the gin-qa parity tests: an SDD repository with a confirmed legacy folder, a `## Parity`
declaration, parity cases, manifests, and an `echo-system` stand-in for both systems."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import textwrap
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from qa_fixtures import (AUTH_SPEC, case_file, commit_all, gin_workflow_bin, hash8,  # noqa: E402,F401
                         make_repo, python_stub, write, write_activity)
from gin_qa import cases as tc  # noqa: E402
from gin_qa.cases import hash8 as case_hash8, parse_case_file  # noqa: E402

CAP = "auth"
LEGACY_DESCRIPTION = "docs/specs/auth/assets/2026-10-01/description.md"
HOME = "qa"

DESCRIPTION = textwrap.dedent("""\
    # Auth as-is

    Kind: legacy
    Previous: none
    Confirmed: 2026-10-02

    ## As-is behaviour

    ### Sign in
    The old sign-in page.

    ### Help
    A static help page.

    ## Notes

    ### Not a screen
    """)

GUIDELINES = textwrap.dedent("""\
    # Test case guidelines

    ## Types

    - `parity`: cases that compare the legacy and the new system.
    - `manual`: cases a tester walks through.

    ## Parity
    - New: `echo-system new {inputs} {out}`
    """)

LEGACY_LINES = ("- Legacy: `echo-system legacy {inputs} {out}`\n"
                "- Legacy environment: staging; writes: no\n")

# `echo-system <side> {inputs} {out}`: for each input file it writes to {out} the content of
# .fake/<side>/<name> when that file exists, else the input's bytes; a name listed in .fake/<side>.skip is not
# written; it exits with the number in .fake/<side>.exit, 0 without that file.
ECHO_SYSTEM = textwrap.dedent('''\
    #!{python}
    import pathlib, shutil, sys
    side, inputs, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    fake = pathlib.Path.cwd() / ".fake"
    skip = fake / (side + ".skip")
    skipped = set(skip.read_text().split()) if skip.exists() else set()
    out.mkdir(parents=True, exist_ok=True)
    for source in sorted(inputs.iterdir()):
        if source.name in skipped:
            continue
        canned = fake / side / source.name
        (out / source.name).write_bytes((canned if canned.exists() else source).read_bytes())
    code = fake / (side + ".exit")
    sys.exit(int(code.read_text()) if code.exists() else 0)
''').format(python=sys.executable)


def make_parity_repo(base: Path, *, legacy: bool = True) -> tuple[Path, Path]:
    """(root, bin_dir): an SDD repository with the `auth` spec, a confirmed legacy folder whose
    `## As-is behaviour` has `### Sign in` and `### Help`, and guidelines with a `## Parity` section (the
    `Legacy:` command only when `legacy`). Committed."""
    base = Path(base)
    bin_dir = gin_workflow_bin(base)
    python_stub(bin_dir, "echo-system", ECHO_SYSTEM)
    root = make_repo(base / "repo")
    write(root, "docs/specs/auth/spec.md", AUTH_SPEC)
    write_activity(root)
    write(root, LEGACY_DESCRIPTION, DESCRIPTION)
    write(root, "qa/guidelines.md", GUIDELINES + (LEGACY_LINES if legacy else ""))
    commit_all(root)
    return root, bin_dir


def parity_case(root: Path, bin_dir: Path, tc_id: str, screen: str) -> str:
    """Writes a `.parity.md` case whose `Legacy:` names `screen` of the legacy folder; returns its pin."""
    ref = f"REQ: REQ-AUTH-001@{hash8(root, bin_dir, 'REQ-AUTH-001')}"
    path = write(root, f"qa/cases/{CAP}/{tc_id}-x.parity.md",
                 case_file(tc_id, ref, title=f"Parity {tc_id}", extra=f"Legacy: {LEGACY_DESCRIPTION}#{screen}\n"))
    found, errors = parse_case_file(path, path.relative_to(root).as_posix())
    assert errors == [], errors
    return f"{tc_id}@{case_hash8(found[0])}"


def entry(entry_id: str, pin: str | None = None, *, input: str | None = None, legacy: str | None = None,
          **extra: Any) -> dict[str, Any]:
    """A manifest entry; `input` defaults to `<id>.json`. A fresh entry has no `pin`."""
    row: dict[str, Any] = {"id": entry_id}
    if pin is not None:
        row["case"] = pin
    row["input"] = input or f"{entry_id}.json"
    if legacy is not None:
        row["legacy"] = legacy
    row.update(extra)
    return row


def write_manifest(root: Path, cases: list[dict[str, Any]], fresh: bool = False, capability: str = CAP,
                   **top: Any) -> Path:
    """`qa/parity/<cap>/cases.json` (or `fresh/cases.json`) holding `cases` and the top-level keys `top`."""
    where = f"{HOME}/parity/{capability}/" + ("fresh/" if fresh else "") + "cases.json"
    return write(root, where, json.dumps({"system": capability, **top, "cases": cases}, indent=2) + "\n")


def put_input(root: Path, name: str, data: str, *, fresh: bool = False, capability: str = CAP) -> Path:
    return write(root, f"{HOME}/parity/{capability}/" + ("fresh/" if fresh else "") + f"inputs/{name}", data)


def put_legacy(root: Path, name: str, data: str, capability: str = CAP) -> Path:
    return write(root, f"{HOME}/legacy/{capability}/{name}", data)


# Helpers of the run and accept tests.

def seed(root: Path, bin_dir: Path, *names: str, tc_id: str = "TC-AUTH-001", data: str = "{}\n",
         screen: str = "Sign in", legacy: bool = True, **top: Any) -> str:
    """One parity case `tc_id` with an entry, an input, and (recorded mode) a legacy output per name; the
    manifest is written and the pin returned."""
    pin = parity_case(root, bin_dir, tc_id, screen)
    for name in names:
        put_input(root, f"{name}.json", data)
        if legacy:
            put_legacy(root, f"{name}.json", data)
    write_manifest(root, [entry(name, pin, legacy=f"{name}.json" if legacy else None) for name in names], **top)
    return pin


def fake(root: Path, side: str, name: str, data: str) -> None:
    """What the `echo-system` stand-in writes for `name` on `side` instead of the input's bytes."""
    write(root, f".fake/{side}/{name}", data)


def fake_exit(root: Path, side: str, code: int) -> None:
    write(root, f".fake/{side}.exit", str(code))


def fake_skip(root: Path, side: str, *names: str) -> None:
    write(root, f".fake/{side}.skip", "\n".join(names))


def result_of(root: Path, tc_id: str) -> str:
    """The `Result` field of a case, `not run` without one."""
    cases, _ = tc.load(root, "qa/cases")
    return next(case for case in cases if case.id == tc_id).fields.get("Result", "not run")


def run_json(root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    return json.loads((root / payload["run"] / "run.json").read_text(encoding="utf-8"))


def equivalence_of(root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    return json.loads((root / payload["run"] / "EQUIVALENCE.json").read_text(encoding="utf-8"))
