"""`gin-qa cases`, `gin-qa e2e`, `gin-qa tests`, `gin-qa parity`, `gin-qa runs`, and `gin-qa report`: exit 0 ok, 1 findings, 2 usage or environment error."""

from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any, Sequence

from . import cases as tc
from . import bugs, e2e, numbering, parity, report, runs, tests
from .reqs import Effective, QaError, current_hashes, locate, specs_reqs

VERSION = "3.6.2"


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin-qa cases")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("plan", parents=[common])
    scope = item.add_mutually_exclusive_group(required=True)
    scope.add_argument("capability", nargs="?")
    scope.add_argument("--change")
    sub.add_parser("next-id", parents=[common]).add_argument("capability")
    sub.add_parser("pin", parents=[common]).add_argument("ids", nargs="+")
    item = sub.add_parser("result", parents=[common])
    item.add_argument("id")
    item.add_argument("status")
    item.add_argument("--run")
    item.add_argument("--bug")
    item.add_argument("--actor")
    item.add_argument("--evidence", action="append", default=[])
    item = sub.add_parser("bug", parents=[common])
    item.add_argument("id")
    item.add_argument("--actual", required=True)
    item.add_argument("--evidence", action="append", default=[])
    item.add_argument("--external-ref")
    item.add_argument("--discovered-from")
    item.add_argument("--run")
    item.add_argument("--actor")
    item = sub.add_parser("bug-close", parents=[common])
    item.add_argument("bead")
    outcome = item.add_mutually_exclusive_group(required=True)
    outcome.add_argument("--fixed", dest="outcome", action="store_const", const="fixed")
    outcome.add_argument("--not-bug", dest="outcome", action="store_const", const="not-bug")
    outcome.add_argument("--cancel", dest="outcome", action="store_const", const="cancel")
    item.add_argument("--reason", required=True)
    item = sub.add_parser("to-manual", parents=[common])
    item.add_argument("id")
    item.add_argument("--reason", required=True)
    item = sub.add_parser("new", parents=[common])
    item.add_argument("capability")
    item.add_argument("--type", dest="kind", required=True)
    item.add_argument("--title", required=True)
    item.add_argument("--req", action="append", default=[])
    item.add_argument("--source")
    sub.add_parser("split", parents=[common]).add_argument("capability")
    item = sub.add_parser("renumber", parents=[common])
    item.add_argument("capability")
    item.add_argument("--dry-run", action="store_true")
    sub.add_parser("check", parents=[common]).add_argument("--change")
    sub.add_parser("export", parents=[common])
    item = sub.add_parser("due", parents=[common])
    item.add_argument("capability")
    item.add_argument("--change")
    item.add_argument("--all", dest="everything", action="store_true")
    return parser


def _e2e_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin-qa e2e")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("init", parents=[common])
    item.add_argument("--base-url")
    item.add_argument("--install", action="store_true")
    sub.add_parser("plan", parents=[common]).add_argument("capability", nargs="?")
    sub.add_parser("pin", parents=[common]).add_argument("ids", nargs="+")
    item = sub.add_parser("run", parents=[common])
    item.add_argument("targets", nargs="*", metavar="TC-ID|capability")
    item.add_argument("--actor")
    sub.add_parser("check", parents=[common]).add_argument("--run", dest="folder")
    sub.add_parser("export", parents=[common]).add_argument("--run", dest="folder", required=True)
    return parser


def _tests_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin-qa tests")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("plan", parents=[common])
    item.add_argument("capability", nargs="?")
    item.add_argument("--type", dest="kind")
    sub.add_parser("pin", parents=[common]).add_argument("ids", nargs="+")
    sub.add_parser("check", parents=[common]).add_argument("--type", dest="kind")
    item = sub.add_parser("run", parents=[common])
    item.add_argument("--type", dest="kind", required=True)
    item.add_argument("targets", nargs="*", metavar="TC-ID|capability")
    item.add_argument("--actor")
    return parser


def _emit(payload: dict[str, Any], output_format: str, text: str) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True) if output_format == "json" else text)


def _scope(root: Path, eff: Effective, capability: str | None, change: str | None) -> tuple[set[str], set[str]]:
    """REQ-IDs to cover and REQ-IDs removed, for a capability, a change, or everything."""
    if change:
        rows = specs_reqs(eff.project_root, change)["requirements"]
        gone = ("REMOVED", "RETIRED")
        return ({row["id"] for row in rows if row["section"] not in gone},
                {row["id"] for row in rows if row["section"] in gone})
    if capability:
        return ({req for req, row in eff.reqs.items() if row["capability"] == capability},
                {req for req in [*eff.removed, *eff.retired]
                 if req.split("-")[1:-1] == capability.upper().split("-")})
    return set(eff.reqs), set(eff.removed) | set(eff.retired)


def _work(root: Path, eff: Effective, cases: list[tc.Case], capability: str | None,
          change: str | None) -> dict[str, list[dict[str, Any]]]:
    wanted, removed = _scope(root, eff, capability, change)
    covered = {req for case in cases for req, _ in case.reqs}
    missing = [{"req": req, "title": row["title"], "capability": row["capability"], "hash8": row["hash"][:8],
                "source": row["source"], "scenarios": row["scenarios"]}
               for req, row in eff.reqs.items() if req in wanted and req not in covered]
    stale: list[dict[str, Any]] = []
    obsolete: list[dict[str, Any]] = []
    for case in cases:
        for req, pinned in case.reqs:
            everything = not capability and not change
            if not (everything or req in wanted or req in removed or (capability and case.cap == capability)):
                continue
            where = {"tc": case.id, "file": str(case.path), "line": case.line, "req": req}
            if req in eff.reqs:
                current = eff.reqs[req]["hash"][:8]
                if pinned != current:
                    stale.append({**where, "pinned": pinned, "current": current, "source": eff.reqs[req]["source"]})
            else:
                reason = (f"retired: {eff.retired[req]}" if req in eff.retired
                          else f"removed by {eff.removed[req]}" if req in eff.removed else "does not exist")
                obsolete.append({**where, "reason": reason})
    return {"missing": missing, "stale": stale, "obsolete": obsolete}


def _check(root: Path, eff: Effective, change: str | None) -> list[str]:
    cases, errors = tc.load(root, eff.cases_dir)
    types, problems = tc.declared_types(root, eff.guidelines)
    errors += problems
    errors += tc.regression_level(root, eff.guidelines)[1]
    errors += parity.case_findings(cases)
    if types is not None:
        errors += [f"{case.path}:{case.line}: {case.id}: type '{case.type}' is not listed under "
                   f"'{tc.TYPES_SECTION}' in {eff.guidelines}" for case in cases if case.type and case.type not in types]
    errors += tests.unrunnable(root, eff, cases)
    files = [f"{eff.cases_dir}/probe.md", *(path.relative_to(root).as_posix()
                                            for path in tc.case_files(root, eff.cases_dir))]
    for pattern in eff.test_globs:
        hit = next((path for path in files if tc.glob_regex(pattern).match(path)), None)
        if hit is not None:
            shown = eff.cases_dir if hit == files[0] else hit
            errors.append(f"{shown}: matches artifacts.test_globs pattern {pattern!r}; test cases would count as "
                          "executed tests in specs trace")
    needed = "REQ" if eff.layout == "sdd" else "Source"
    errors += [f"{case.path}:{case.line}: {case.id}: needs a {needed}: field" for case in cases
               if needed not in case.fields]
    if eff.layout != "sdd":
        return errors
    errors += eff.conflicts
    work = _work(root, eff, cases, None, change)
    errors += [f"{row['source']}: {row['req']} has no test case" for row in work["missing"]]
    errors += [f"{row['file']}:{row['line']}: {row['tc']}: {row['req']} changed (pinned {row['pinned']}, now "
               f"{row['current']}); update the case, then `gin-qa cases pin {row['tc']}`" for row in work["stale"]]
    errors += [f"{row['file']}:{row['line']}: {row['tc']}: {row['req']} {row['reason']}" for row in work["obsolete"]]
    return errors


def _pin(root: Path, eff: Effective, ids: list[str]) -> list[str]:
    cases, _ = tc.load(root, eff.cases_dir)
    by_id = {case.id: case for case in cases}
    errors: list[str] = []
    edits: dict[Path, dict[int, str]] = {}
    for case_id in ids:
        case = by_id.get(case_id)
        if case is None:
            errors.append(f"{case_id}: no such test case")
            continue
        if not case.reqs:
            errors.append(f"{case.path}:{case.line}: {case_id}: has no valid REQ entries")
            continue
        unknown = [req for req, _ in case.reqs if req not in eff.reqs]
        if unknown:
            errors.append(f"{case.path}:{case.line}: {case_id}: {', '.join(unknown)} not found; delete or fix the case")
            continue
        value = ", ".join(f"{req}@{eff.reqs[req]['hash'][:8]}" for req, _ in case.reqs)
        edits.setdefault(root / case.path, {})[case.field_lines["REQ"]] = value
    if errors:
        return errors
    for path, values in edits.items():
        text = path.read_text(encoding="utf-8").split("\n")
        for number, value in values.items():
            text[number - 1] = tc.field_line(text[number - 1], "REQ", value)
        tc.write_atomic(path, "\n".join(text))
    return []


def _findings(errors: list[str], output_format: str, ok: str) -> int:
    _emit({"status": "findings" if errors else "ok", "findings": errors}, output_format,
          "\n".join(errors) if errors else ok)
    return 1 if errors else 0


def _reference(eff: Effective, reqs: list[str], source: str | None) -> tuple[str, str]:
    """The REQ: field of an SDD case or the Source: field of a legacy case, as `(key, value)`."""
    if eff.layout != "sdd":
        if reqs or not source:
            raise ValueError("the legacy layout takes --source, not --req")
        return "Source", tc.one_line(source)
    if source or not reqs:
        raise ValueError("the SDD layout takes --req, not --source")
    reqs = list(dict.fromkeys(reqs))
    retired = [f"{req} is retired: {eff.retired[req]}" for req in reqs if req in eff.retired]
    if retired:
        raise ValueError("; ".join(retired))
    unknown = [req for req in reqs if req not in eff.reqs]
    if unknown:
        raise ValueError(f"{', '.join(unknown)}: no such requirement")
    return "REQ", ", ".join(f"{req}@{eff.reqs[req]['hash'][:8]}" for req in reqs)


def _run(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    if args.command == "next-id":
        found = tc.next_id(root, eff.cases_dir, args.capability, numbering.held(root, eff, args.capability))
        _emit({"id": found}, args.format, found)
        return 0
    if args.command == "renumber":
        row, errors = numbering.renumber(root, eff, tc.capability_arg(args.capability), args.dry_run)
        if errors:
            return _findings(errors, args.format, "ok")
        lines = [*(f"{old} -> {new}" for old, new in row["mapping"].items()), *row["files"],
                 "not rewritten: " + ", ".join(row["untouched"])]
        _emit(row, args.format, "\n".join(lines) if row["mapping"] else "nothing to renumber")
        return 0
    if args.command == "check":
        return _findings(_check(root, eff, args.change), args.format, "ok")
    if args.command == "pin":
        return _findings(_pin(root, eff, args.ids), args.format, f"pinned {' '.join(args.ids)}")
    if args.command == "result":
        row = tc.record_result(root, eff.cases_dir, args.id, args.status, args.run, args.bug, actor=args.actor,
                               evidence=args.evidence)
        _emit(row, args.format, f"{row['tc']} {row['result']}")
        return 0
    if args.command == "bug":
        row = bugs.file_bug(root, eff, args.id, args.actual, args.evidence, external_ref=args.external_ref,
                            discovered_from=args.discovered_from, run=args.run, actor=args.actor)
        _emit(row, args.format, f"{row['tc']} failed {row['bug']}")
        for warning in row["warnings"]:
            print(f"warning: {warning}", file=sys.stderr)
        return 0
    if args.command == "bug-close":
        row = bugs.close_bug(root, eff, args.bead, args.outcome, args.reason)
        _emit(row, args.format, f"{row['bug']} closed {row['label']}")
        return 0
    if args.command == "to-manual":
        row = e2e.to_manual(root, eff, args.id, args.reason)
        _emit(row, args.format, "\n".join([row["file"], row["spec"] or "no spec"]))
        return 0
    if args.command == "new":
        case_id, path = tc.new_case(root, eff.cases_dir, eff.guidelines, args.capability, args.kind, args.title,
                                    *_reference(eff, args.req, args.source),
                                    held=numbering.held(root, eff, args.capability))
        shown = path.relative_to(root).as_posix()
        _emit({"tc": case_id, "file": shown}, args.format, shown)
        return 0
    if args.command == "split":
        written, errors = tc.split(root, eff.cases_dir, args.capability)
        if errors:
            return _findings(errors, args.format, "")
        _emit({"written": written}, args.format, "\n".join(written))
        return 0
    cases, _ = tc.load(root, eff.cases_dir)
    if args.command == "due":
        level, _ = tc.regression_level(root, eff.guidelines)
        change = _scope(root, eff, None, args.change)[0] if args.change else None
        rows = tc.due(cases, args.capability, current_hashes(eff), level, change, args.everything)
        text = "\n".join(f"{row['id']} {row['reason']} {row['effective_result']} {row['title']}" for row in rows)
        _emit({"capability": args.capability, "change": args.change, "cases": rows}, args.format,
              text or "nothing due")
        return 0
    if args.command == "export":
        rows = [tc.as_dict(case, current_hashes(eff)) for case in cases]
        _emit({"cases": rows}, args.format, "\n".join(f"{row['id']} {row['title']}" for row in rows))
        return 0
    work = (_work(root, eff, cases, args.capability, args.change) if eff.layout == "sdd"
            else {"missing": [], "stale": [], "obsolete": []})
    payload = {"layout": eff.layout, "cases": eff.cases_dir, "guidelines": eff.guidelines, **work}
    lines = [f"missing {row['req']} {row['title']}" for row in work["missing"]]
    lines += [f"stale {row['tc']} ({row['req']})" for row in work["stale"]]
    lines += [f"obsolete {row['tc']} ({row['req']} {row['reason']})" for row in work["obsolete"]]
    _emit(payload, args.format, "\n".join(lines) or "nothing to do")
    return 0


def _run_e2e(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    if args.command == "init":
        done = e2e.init(root, eff, args.base_url, args.install)
        _emit({"done": done}, args.format, "\n".join(done) or "already initialized")
        return 0
    if args.command == "plan":
        work = e2e.plan(root, eff, args.capability)
        lines = [f"{kind} {row['tc']} {row['spec']}" for kind in ("missing", "stale", "orphan") for row in work[kind]]
        _emit({"e2e": eff.e2e_dir, "guidelines": eff.guidelines, **work}, args.format,
              "\n".join(lines) or "nothing to do")
        return 0
    if args.command == "pin":
        return _findings(e2e.pin(root, eff, args.ids), args.format, f"pinned {' '.join(args.ids)}")
    if args.command == "check":
        errors = e2e.check_run(root, eff, args.folder) if args.folder else e2e.check_specs(root, eff)
        return _findings(errors, args.format, "ok")
    if args.command == "export":
        payload = e2e.export(root, eff, args.folder)
        _emit(payload, args.format, "\n".join(
            f"{row['id']} {' '.join(result['status'] for result in row['results']) or 'not run'}"
            for row in payload["cases"]))
        return 0
    if args.actor is not None:
        tc.one_line(args.actor)
    folder, code, errors, recorded = e2e.run(root, eff, args.targets, args.actor)
    _emit({"run": folder, "playwright_exit": code, "findings": errors, "recorded": recorded}, args.format,
          "\n".join([*errors, *(f"{row['tc']} {row['result']}" for row in recorded), f"run: {folder}"]))
    return code or (1 if errors else 0)


def _run_tests(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    if args.command == "plan":
        work = tests.plan(root, eff, args.capability, args.kind)
        lines = [f"{kind} {row['tc']} {row['type']}" + (f" {row['file']}:{row['line']}" if "file" in row else "")
                 for kind in ("missing", "stale", "orphan") for row in work[kind]]
        _emit({"guidelines": eff.guidelines, **work}, args.format, "\n".join(lines) or "nothing to do")
        return 0
    if args.command == "pin":
        return _findings(tests.pin(root, eff, args.ids), args.format, f"pinned {' '.join(args.ids)}")
    if args.command == "check":
        return _findings(tests.check(root, eff, args.kind), args.format, "ok")
    if args.actor is not None:
        tc.one_line(args.actor)
    folder, code, errors, recorded = tests.run(root, eff, args.kind, args.targets, args.actor)
    _emit({"run": folder, "exit": code, "findings": errors, "recorded": recorded}, args.format,
          "\n".join([*errors, *(f"{row['tc']} {row['result']}" for row in recorded), f"run: {folder}"]))
    return code or (1 if errors else 0)


def _parity_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin-qa parity")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", parents=[common]).add_argument("capability")
    item = sub.add_parser("run", parents=[common])
    item.add_argument("capability")
    mode = item.add_mutually_exclusive_group()
    mode.add_argument("--canary", metavar="PATCH")
    mode.add_argument("--fresh", action="store_true")
    item = sub.add_parser("accept", parents=[common])
    item.add_argument("capability")
    item.add_argument("target")
    item.add_argument("--reason", required=True)
    item = sub.add_parser("verdict", parents=[common])
    item.add_argument("capability")
    item.add_argument("--source", action="append", default=[], metavar="PATH")
    return parser


def _verdict_lines(payload: dict) -> list[str]:
    return [f"{payload['capability']}: {payload['verdict']}",
            *(f"{row['state']} {row['check']}: {row['reason']}" for row in payload["checks"]),
            *(f"mask {row['entry'] or 'all'}: {row['mask']} ({row['why']})" for row in payload["masks"]),
            *(f"tolerance {row['entry'] or 'all'}: rel {row['rel']} abs {row['abs']} ({row['why']})"
              for row in payload["tolerances"]),
            *(f"accepted {row['entry']}: {row['reason']} ({row['by']}, {row['at']})" for row in payload["accepted"]),
            *(f"not compared {row['screen']}: {row['reason']} ({row['by']}, {row['at']})"
              for row in payload["not_compared"]),
            *(f"run {row['kind']}: {row['run']} ({row['mode']}, {row['started']}, commit {row['commit'] or 'none'})"
              for row in payload["runs"]),
            *(f"does not prove: {item}" for item in payload["does_not_prove"])]


def _run_parity(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    if args.command == "run":
        payload = parity.run(root, eff, args.capability, canary=args.canary, fresh=args.fresh)
        _emit(payload, args.format, "\n".join([*(f"{row['id']} {row['verdict']}" for row in payload["entries"]),
                                               *payload["findings"],
                                               *(f"{row['tc']} {row['result']}" for row in payload["recorded"]),
                                               f"run: {payload['run']}"]))
        return payload["exit"]
    if args.command == "accept":
        payload = parity.accept(root, eff, args.capability, args.target, args.reason)
        _emit(payload, args.format, f"accepted {payload['target']} ({payload['kind']}) in {payload['file']}")
        return 0
    if args.command == "verdict":
        declaration = parity.require(root, eff)
        payload = parity.verdict(root, eff, args.capability, args.source, declaration)
        _emit(payload, args.format, "\n".join(_verdict_lines(payload)))
        return 1 if payload["verdict"] == "not proven" else 0
    work = parity.plan(root, eff, args.capability)
    lines = [*(f"missing {row['tc']}" for row in work["missing"]),
             *(f"stale {row['id']} ({row['tc']})" for row in work["stale"]),
             *(f"orphan {row['id']}" for row in work["orphan"]),
             *(f"uncovered {row['path']}#{row['screen']}" for row in work["uncovered"]), *work["findings"]]
    _emit({"guidelines": eff.guidelines, **work}, args.format, "\n".join(lines) or "nothing to do")
    return 1 if work["findings"] else 0


def _report_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gin-qa report")
    parser.add_argument("capability", nargs="?")
    parser.add_argument("--out", help="report folder, relative to the repository; must be missing or empty")
    parser.add_argument("--zip", action="store_true", dest="archive")
    parser.add_argument("--repository", type=Path, default=None)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _run_report(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    payload = report.build(root, eff, args.capability, args.out, args.archive)
    for run in payload["missing_evidence"]:
        print(f"gin-qa: evidence not found: {run}", file=sys.stderr)
    _emit(payload, args.format, "\n".join(filter(None, (payload["report"], payload["zip"]))))
    return 0


def _since(value: str) -> str:
    """`--since`: a date as YYYY-MM-DD."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        parsed = None
    if parsed is None or parsed.isoformat() != value:
        raise argparse.ArgumentTypeError(f"{value!r} is not a date as YYYY-MM-DD")
    return value


def _runs_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin-qa runs")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("export", parents=[common])
    item.add_argument("--capability")
    item.add_argument("--case")
    item.add_argument("--since", type=_since)
    return parser


def _run_runs(args: argparse.Namespace) -> int:
    root, eff = locate(args.repository)
    payload = runs.export(root, eff.cases_dir, capability=args.capability, case=args.case, since=args.since)
    lines = [f"{row['at']} {row['case']} {row['result']} {row['actor']} {row['run']}".rstrip()
             for row in payload["runs"]]
    _emit(payload, args.format, "\n".join([*lines, *payload["problems"]]) or "no runs")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--version"]:
        print(f"gin-qa {VERSION}")
        return 0
    groups = {"cases": (_parser, _run), "e2e": (_e2e_parser, _run_e2e), "tests": (_tests_parser, _run_tests),
              "parity": (_parity_parser, _run_parity),
              "runs": (_runs_parser, _run_runs), "report": (_report_parser, _run_report)}
    if not argv or argv[0] not in groups:
        print("usage: gin-qa cases {plan,next-id,pin,result,bug,bug-close,to-manual,new,split,renumber,check,export} ...\n"
              "       gin-qa e2e {init,plan,pin,run,check,export} ...\n"
              "       gin-qa tests {plan,pin,check,run} ...\n"
              "       gin-qa parity {plan,run,accept,verdict} <capability> ...\n"
              "       gin-qa runs export [--capability CAP] [--case TC-ID] [--since YYYY-MM-DD]\n"
              "       gin-qa report [capability] [--out DIR] [--zip]", file=sys.stderr)
        return 2
    make, run = groups[argv[0]]
    try:
        args = make().parse_args(argv[1:])
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    try:
        return run(args)
    except (QaError, ValueError, OSError) as error:
        print(f"gin-qa error: {error}", file=sys.stderr)
        return 2
