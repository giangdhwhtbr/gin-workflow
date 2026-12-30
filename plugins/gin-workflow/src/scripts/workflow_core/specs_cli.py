"""`gin specs` command line: exit 0 ok, 1 content findings, 2 usage or configuration error."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Sequence

from . import epic_kind, specs, specs_delivery_cli, workspace


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--repository", type=Path, default=None)
    common.add_argument("--format", choices=("text", "json"), default="text")
    parser = argparse.ArgumentParser(prog="gin specs")
    sub = parser.add_subparsers(dest="command", required=True)
    item = sub.add_parser("new", parents=[common])
    item.add_argument("slug")
    item.add_argument("--epic", required=True)
    item.add_argument("--title", default="")
    item.add_argument("--kind", choices=epic_kind.KINDS)
    sub.add_parser("next-id", parents=[common]).add_argument("cap")
    item = sub.add_parser("lint", parents=[common])
    item.add_argument("--change")
    item.add_argument("--against")
    item.add_argument("--spec", type=Path)
    sub.add_parser("hash", parents=[common]).add_argument("req_id")
    sub.add_parser("template", parents=[common]).add_argument("name")
    item = sub.add_parser("renumber", parents=[common])
    item.add_argument("old")
    item.add_argument("new")
    item.add_argument("--change", required=True)
    item.add_argument("--against")
    sub.add_parser("archive", parents=[common]).add_argument("--change", required=True)
    item = sub.add_parser("trace", parents=[common])
    scope = item.add_mutually_exclusive_group(required=True)
    scope.add_argument("--change")
    scope.add_argument("--all", action="store_true")
    item.add_argument("--ref", action="append", default=[], metavar="REPO=REF")
    sub.add_parser("status", parents=[common]).add_argument("--change", required=True)
    sub.add_parser("reqs", parents=[common]).add_argument("--change")
    item = sub.add_parser("gaps", parents=[common])
    item.add_argument("cap", nargs="?")
    item.add_argument("--into")
    item = sub.add_parser("export", parents=[common])
    item.add_argument("cap", nargs="?")
    item.add_argument("--all", action="store_true")
    item.add_argument("--out")
    item = sub.add_parser("explain", parents=[common])
    item.add_argument("name")
    item.add_argument("--narrative")
    item.add_argument("--out")
    item.add_argument("--legacy")
    item = sub.add_parser("migrate", parents=[common])
    item.add_argument("--dry-run", action="store_true")
    item.add_argument("--force", action="store_true")
    assets = sub.add_parser("assets").add_subparsers(dest="assets_command", required=True)
    item = assets.add_parser("add", parents=[common])
    item.add_argument("cap")
    item.add_argument("files", nargs="*", type=Path)
    item.add_argument("--date")
    item.add_argument("--legacy", action="store_true")
    item.add_argument("--new-capability", action="store_true")
    item = assets.add_parser("confirm", parents=[common])
    item.add_argument("cap")
    item.add_argument("--date", required=True)
    item.add_argument("--agreed-with")
    item = assets.add_parser("list", parents=[common])
    item.add_argument("cap")
    specs_delivery_cli.add_parser(sub, common)
    return parser


def _emit(payload: dict[str, Any], output_format: str, text: str) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True) if output_format == "json" else text)


def _findings(errors: list[str], output_format: str, ok: str) -> int:
    _emit({"status": "findings" if errors else "ok", "findings": errors}, output_format,
          "\n".join(errors) if errors else ok)
    return 1 if errors else 0


def _qa_root(root: Path) -> str | None:
    try:
        found = workspace.qa_root(root, Path.cwd())
    except workspace.WorkspaceError as error:
        raise specs.SpecsError(str(error)) from error
    return str(found) if found else None


def _run(args: argparse.Namespace) -> int:
    root = args.repository.resolve()
    if args.command == "template":
        text = specs.template_text(root, args.name)
        _emit({"name": args.name, "text": text}, args.format, text.rstrip("\n"))
        return 0
    config = specs.load_config(root)
    cfg = specs.sdd_config(config)
    if args.command == "migrate":
        from .specs_migrate import migrate

        specs.require_layout(cfg, "legacy")
        result = migrate(root, config, cfg, dry_run=args.dry_run, force=args.force)
        lines = [f"{m['from']} -> {m['to']}" for m in result["moves"]]
        lines += [f"skipped: {item}" for item in result["skipped"]] + [f"refused: {r}" for r in result["refusals"]]
        _emit(result, args.format, "\n".join([f"status: {result['status']}", *lines]))
        return 1 if result["status"] == "refused" else 0
    if args.command == "reqs":
        from .specs_reqs import find_changes, requirements

        changes = None
        if args.change:
            specs.require_layout(cfg, "sdd")
            changes = find_changes(root, cfg, args.change)
        result = requirements(root, config, cfg, changes)
        qa_root = _qa_root(root)
        e2e = result["qa"].get("e2e")
        moved = workspace.e2e_checkout(root, Path.cwd(), e2e) if qa_root is None and isinstance(e2e, str) else None
        result = {**result, "root": str(root), "qa_root": qa_root, "e2e_checkout": moved}
        _emit(result, args.format, "\n".join(f"{row['id']} {row['section']} {row['hash'][:8]} {row['title']}"
                                             for row in result["requirements"]))
        return 0
    if args.command == "trace" and args.all:
        if args.ref:
            raise specs.SpecsError("--ref needs --change")
        from .specs_trace_all import text_line, trace_all

        result = trace_all(root, cfg)
        _emit(result, args.format, "\n".join([*(text_line(row) for row in result["requirements"]),
                                              *(f"warning: {item}" for item in result["warnings"]),
                                              *(f"skipped: {item}" for item in result["skipped"])]))
        return 0
    if args.command == "lint" and args.spec:
        specs.require_layout(cfg, "legacy")
        return _findings(specs.lint_design_spec(args.spec, root), args.format, "ok")
    if args.command == "assets" and args.assets_command == "list" and cfg["layout"] != "sdd":
        if args.format == "json":
            print("[]")
        return 0
    specs.require_layout(cfg, "sdd")
    if args.command == "delivery":
        return specs_delivery_cli.run(root, config, cfg, args)
    if args.command == "assets":
        from .specs_assets import add, confirm, listing

        if args.assets_command == "list":
            rows = listing(root, cfg, args.cap)
            lines = [f"{row['date']} {row['kind'] or '-'} {row['confirmed'] or 'not confirmed'} {row['path']}"
                     for row in rows]
            if args.format == "json":
                print(json.dumps(rows, indent=2))
            elif lines:
                print("\n".join(lines))
        elif args.assets_command == "add":
            result = add(root, cfg, args.cap, args.files, day=args.date, legacy=args.legacy,
                         new_capability=args.new_capability)
            _emit(result, args.format, "\n".join([result["folder"], *result["files"]]))
        else:
            result = confirm(root, cfg, args.cap, args.date, agreed_with=args.agreed_with)
            _emit(result, args.format, f"{result['description']}: Confirmed: {result['confirmed']}")
        return 0
    if args.command == "new":
        change = specs.new_change(root, cfg, args.slug, args.epic, args.title, kind=args.kind)
        relative = change.relative_to(root).as_posix()
        _emit({"change": change.name, "path": relative}, args.format, relative)
        return 0
    if args.command == "next-id":
        req_id, warnings = specs.next_id(root, cfg, args.cap)
        for warning in warnings:
            print(f"warning: {warning}", file=sys.stderr)
        _emit({"id": req_id, "warnings": warnings}, args.format, req_id)
        return 0
    if args.command == "gaps":
        from .specs_gaps import gaps, text_line, write_into

        into = specs.find_change(root, cfg, args.into) if args.into else None
        result = gaps(root, cfg, args.cap)
        for warning in result["warnings"]:
            print(f"warning: {warning}", file=sys.stderr)
        lines = [text_line(row) for row in result["gaps"]] or ["no gaps"]
        if into:
            result["written"] = write_into(root, into, result["gaps"])
            lines.append(f"wrote {len(result['written'])} RETIRED blocks to {into.name}")
        _emit(result, args.format, "\n".join(lines))
        return 0
    if args.command == "lint":
        from .specs_assets import lint as lint_assets

        if args.change:
            errors = specs.lint_change(root, cfg, specs.find_change(root, cfg, args.change), against=args.against)
        else:
            errors = specs.lint_living(root, cfg)
        found, warnings = lint_assets(root, cfg, args.against)
        if not args.change:
            warnings += specs.technical_diagram_warnings(root, cfg)
        for warning in warnings:
            print(f"warning: {warning}", file=sys.stderr)
        return _findings(errors + found, args.format, "ok")
    if args.command == "hash":
        block, digest, source = specs.requirement_hash(root, cfg, args.req_id)
        _emit({"id": block.id, "hash": digest, "change": source.name if source else None}, args.format,
              f"<!-- base: {digest} -->")
        if source and args.format != "json":
            print(f"note: {block.id} is added by open change {source.name}; archive it first", file=sys.stderr)
        return 0
    if args.command == "export":
        from .specs_export import export

        if bool(args.cap) == args.all:
            raise specs.SpecsError("give one capability or --all")
        result = export(root, cfg, None if args.all else args.cap, args.out)
        _emit(result, args.format, "\n".join([result["path"], *(f"missing image: {m}" for m in result["missing"])]))
        return 1 if result["missing"] else 0
    if args.command == "explain":
        from .specs_explain import explain

        result = explain(root, cfg, args.name, args.narrative, args.out, legacy=args.legacy)
        _emit(result, args.format, "\n".join([result["path"], *(f"missing image: {m}" for m in result["missing"])]))
        return 1 if result["missing"] else 0
    change = specs.find_change(root, cfg, args.change)
    if args.command == "renumber":
        result = specs.renumber(root, cfg, change, args.old, args.new, against=args.against)
        _emit(result, args.format, "\n".join([f"{args.old} -> {args.new}", *result["files"], *result["beads"]]))
        return 0
    if args.command == "archive":
        from .specs_archive import ArchiveConflict, archive

        try:
            result = archive(root, cfg, change)
        except ArchiveConflict as conflict:
            return _findings(conflict.errors, args.format, "ok")
        for warning in result["warnings"]:
            print(f"warning: {warning}", file=sys.stderr)
        _emit(result, args.format, f"archived to {result['archived_to']}; updated {', '.join(result['specs'])}")
        return 0
    from .specs_trace import status, trace

    if args.command == "trace":
        result = trace(root, cfg, change, _refs(args.ref))
        lines = [f"{row['id']}: {row['status']} {' '.join(row['sources'])}".rstrip() for row in result["requirements"]]
        lines += [f"retired: {row['id']} {' '.join(row['sources'])}" for row in result["retired"]]
        lines += [f"skipped: {path}" for path in result["skipped"]]
        _emit(result, args.format, "\n".join(lines))
        return 1 if result["missing"] else 0
    result = status(root, change)
    _emit(result, args.format, " ".join(str(result.get(key, "")) for key in ("status", "url", "merge_commit")).strip())
    return 0


def _refs(values: list[str]) -> dict[str, str]:
    refs: dict[str, str] = {}
    for value in values:
        name, sep, ref = value.partition("=")
        if not sep or not name.strip("/") or not ref:
            raise specs.SpecsError(f"--ref {value!r}: expected <repo>=<ref>")
        refs[name.strip("/")] = ref
    return refs


def main(arguments: Sequence[str]) -> int:
    try:
        args = _parser().parse_args(list(arguments))
    except SystemExit as error:
        return error.code if isinstance(error.code, int) else 2
    args.repository = workspace.repository_root(args.repository)
    try:
        return _run(args)
    except (specs.SpecsError, ValueError) as error:
        print(f"specs error: {error}", file=sys.stderr)
        return 2
