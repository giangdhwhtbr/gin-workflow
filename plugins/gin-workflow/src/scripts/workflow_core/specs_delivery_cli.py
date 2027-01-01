"""`gin specs delivery` subcommands: exit 0 ok, 1 findings, 2 usage or configuration error."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Mapping

from . import specs
from .models import DependencyUnavailableError
from .specs_delivery_items import KINDS, STATES


def add_parser(sub: Any, common: argparse.ArgumentParser) -> None:
    delivery = sub.add_parser("delivery").add_subparsers(dest="delivery_command", required=True)
    delivery.add_parser("collect", parents=[common]).add_argument("--ref")
    items = delivery.add_parser("items").add_subparsers(dest="items_command", required=True)
    item = items.add_parser("set", parents=[common])
    item.add_argument("unit")
    item.add_argument("--kind", choices=KINDS, required=True)
    item.add_argument("--lang")
    item.add_argument("--file", type=Path, required=True)
    item = items.add_parser("approve", parents=[common])
    item.add_argument("ids", nargs="+")
    item.add_argument("--by", required=True)
    item = items.add_parser("list", parents=[common])
    item.add_argument("--status", choices=STATES)
    item.add_argument("--lang")
    items.add_parser("check", parents=[common])
    for name in ("set", "approve", "list", "check"):
        items.choices[name].add_argument("--ref")
    item = delivery.add_parser("review", parents=[common])
    item.add_argument("--out")
    item.add_argument("--ref")
    item = delivery.add_parser("render", parents=[common])
    item.add_argument("--out")
    item.add_argument("--ref")
    item.add_argument("--decks", action="store_true")
    item = delivery.add_parser("release", parents=[common])
    item.add_argument("--note")
    item.add_argument("--out")
    item.add_argument("--ref")


def _emit(payload: Any, output_format: str, text: str) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) if output_format == "json" else text)


def _collect(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from .specs_delivery import collect

    result = collect(root, config, cfg, args.ref)
    if args.format == "json":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        lines = [f"{unit['id']} {unit['kind']} {unit['status']} {unit['source_hash'][:8]}" for unit in result["units"]]
        print("\n".join([*lines, *result["leaks"]]))
    return 1 if result["leaks"] else 0


def _body(kind: str, file: Path) -> Any:
    try:
        text = file.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise specs.SpecsError(f"cannot read {file}: {error}") from error
    if kind == "annotation":
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise specs.SpecsError(f"{file} is not JSON: {error}") from error
    return text.strip() if kind == "link" else text


def _items(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from . import specs_delivery_items as store
    from .specs_delivery import delivery_config, snapshot, units

    dcfg = delivery_config(config)
    languages = list(dcfg["languages"])
    with snapshot(root, cfg, args.ref) as snap:
        by_id = {unit.id: unit for unit in units(snap, cfg, dcfg)[0]}
    command = args.items_command
    if command == "set":
        if args.unit not in by_id:
            raise specs.SpecsError(f"unknown unit: {args.unit}")
        item = store.set_item(root, cfg, by_id[args.unit], args.kind, args.lang, _body(args.kind, args.file), languages)
        _emit(store.as_dict(item, by_id), args.format, item.id)
        return 0
    if command == "approve":
        approved, refused = store.approve(root, cfg, args.ids, args.by, by_id, languages)
        _emit({"approved": [item.id for item in approved], "refused": refused}, args.format,
              "\n".join(refused or [item.id for item in approved]))
        return 1 if refused else 0
    stored, file_lines = store.load_items(root, cfg)
    if command == "list":
        key = store.sort_key(by_id, languages)
        rows = [store.as_dict(item, by_id) for item in sorted(stored, key=lambda i: key(i.unit, i.kind, i.lang))
                if (not args.lang or item.lang == args.lang)
                and (not args.status or store.state(item, by_id) == args.status)]
        _emit(rows, args.format, "\n".join(f"{row['id']} {row['state']}" for row in rows))
        return 0
    findings = file_lines + store.check(stored, by_id, languages)
    _emit({"status": "findings" if findings else "ok", "findings": findings}, args.format,
          "\n".join(findings) if findings else "ok")
    return 1 if findings else 0


def _review(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from .specs_delivery_review import review

    result = review(root, config, cfg, args.out, args.ref)
    missing = [f"missing image: {line}" for line in result["missing"]]
    _emit(result, args.format, "\n".join([result["path"], *missing]))
    return 1 if missing else 0


def _render(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from .specs_delivery_render import render

    try:
        result = render(root, config, cfg, args.out, ref=args.ref, decks=args.decks)
    except DependencyUnavailableError as error:
        print(f"specs error: {error}", file=sys.stderr)
        return 2
    for line in result.get("left_out", []):
        print(f"diagram left out of the deck: {line}", file=sys.stderr)
    findings = [*(f"not translated: {line}" for line in result["untranslated"]),
                *(f"missing image: {line}" for line in result["missing"]), *result["leaks"]]
    _emit(result, args.format, "\n".join([result["path"]] if result["path"] else findings))
    return 1 if findings else 0


def _release(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from .specs_delivery_release import release

    try:
        result = release(root, config, cfg, args.out, args.note, args.ref)
    except DependencyUnavailableError as error:
        print(f"specs error: {error}", file=sys.stderr)
        return 2
    for line in result["left_out"]:
        print(f"diagram left out of the deck: {line}", file=sys.stderr)
    _emit(result, args.format, "\n".join(result["findings"] or result["outputs"]))
    return 1 if result["findings"] else 0


def run(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    if args.delivery_command == "items":
        return _items(root, config, cfg, args)
    if args.delivery_command == "review":
        return _review(root, config, cfg, args)
    if args.delivery_command == "render":
        return _render(root, config, cfg, args)
    if args.delivery_command == "release":
        return _release(root, config, cfg, args)
    return _collect(root, config, cfg, args)
