"""`gin specs delivery` subcommands: exit 0 ok, 1 findings, 2 usage or configuration error."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Mapping


def add_parser(sub: Any, common: argparse.ArgumentParser) -> None:
    delivery = sub.add_parser("delivery").add_subparsers(dest="delivery_command", required=True)
    delivery.add_parser("collect", parents=[common]).add_argument("--ref")


def run(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], args: argparse.Namespace) -> int:
    from .specs_delivery import collect

    result = collect(root, config, cfg, args.ref)
    if args.format == "json":
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        lines = [f"{unit['id']} {unit['kind']} {unit['status']} {unit['source_hash'][:8]}" for unit in result["units"]]
        print("\n".join([*lines, *result["leaks"]]))
    return 1 if result["leaks"] else 0
