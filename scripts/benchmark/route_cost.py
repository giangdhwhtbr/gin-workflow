"""Compare developer routes by cost per closed track, from Claude Code transcripts and route manifests."""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import importlib.util
import json
from pathlib import Path
import re
import sys

import yaml

_spec = importlib.util.spec_from_file_location("summarize_usage", Path(__file__).with_name("summarize_usage.py"))
summarize_usage = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(summarize_usage)

DEVELOPER = {"gin:developer", "gin-workflow:developer"}
REVIEWER = {"gin:code-reviewer", "gin-workflow:code-reviewer"}
BEAD_ID = re.compile(r"\b([a-z][a-z0-9]*(?:-[a-z0-9]+)+\.\d+)\b")
ALIASES = ("haiku", "sonnet", "opus")


@dataclass
class Report:
    rows: list[dict] = field(default_factory=list)
    joined: int = 0
    no_bead: int = 0
    no_route: int = 0


class MissingPrice(Exception):
    pass


def alias_of(model: str | None) -> str | None:
    lowered = (model or "").lower()
    return next((alias for alias in ALIASES if alias in lowered), None)


def first_prompt(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("type") == "user":
            content = (entry.get("message") or {}).get("content")
            if isinstance(content, list):
                content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
            return content or ""
    return ""


def transcript_model(path: Path) -> str | None:
    for line in path.read_text(encoding="utf-8").split("\n"):
        if line.strip():
            model = (json.loads(line).get("message") or {}).get("model")
            if alias_of(model):
                return model
    return None


def manifest_routes(directory: Path) -> dict[str, str]:
    routes: dict[str, str] = {}
    for path in sorted(directory.glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        for entry in (data.get("assignments") if isinstance(data, dict) else None) or []:
            resolved, requested = entry.get("resolved") or {}, entry.get("requested") or {}
            effort = resolved.get("effort") or requested.get("effort") or requested.get("reasoning")
            if entry.get("task_id") and resolved.get("model") and effort:
                routes.setdefault(entry["task_id"], f"{resolved['model']}/{effort}")
    return routes


def agent_runs(directories: list[Path]):
    for directory in directories:
        for meta_path in sorted(directory.glob("*/subagents/agent-*.meta.json")):
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            kind = "dev" if meta.get("agentType") in DEVELOPER else "review" if meta.get("agentType") in REVIEWER else None
            transcript = meta_path.with_name(meta_path.name.removesuffix(".meta.json") + ".jsonl")
            if kind and transcript.exists():  # a meta.json can outlive its transcript
                yield kind, meta, transcript


def run_cost(path: Path, meta: dict, prices: dict[str, tuple[float, ...]]) -> tuple[int, float]:
    usage = summarize_usage.summarize(path)
    model = meta.get("model") or transcript_model(path)
    alias = alias_of(model)
    if alias not in prices:
        raise MissingPrice(alias or str(model))
    values = [usage[f] for f in summarize_usage.FIELDS]
    return int(sum(values)), sum(v * p for v, p in zip(values, prices[alias])) / 1_000_000


def build(transcripts: list[Path], manifests: Path, closed: set[str], prices: dict[str, tuple[float, ...]]) -> Report:
    report, manifest = Report(), manifest_routes(manifests)
    tracks: dict[str, dict] = {}
    for kind, meta, path in agent_runs(transcripts):
        match = BEAD_ID.search(first_prompt(path))
        if not match:
            report.no_bead += 1
            continue
        track = match.group(1)
        if track not in closed:
            continue
        entry = tracks.setdefault(track, {"route": manifest.get(track), "runs": []})
        if kind == "dev" and not entry["route"] and meta.get("model") and meta.get("effort"):
            entry["route"] = f"{meta['model']}/{meta['effort']}"
        entry["runs"].append((kind, meta, path))
    groups: dict[str, list[dict]] = {}
    for entry in tracks.values():
        if not entry["route"]:
            report.no_route += len(entry["runs"])
            continue
        tokens, usd = 0, 0.0
        for _, meta, path in entry["runs"]:
            run_tokens, run_usd = run_cost(path, meta, prices)
            tokens, usd = tokens + run_tokens, usd + run_usd
        report.joined += len(entry["runs"])
        groups.setdefault(entry["route"], []).append(
            {"tokens": tokens, "usd": usd, "reviews": sum(1 for r in entry["runs"] if r[0] == "review")})
    for route, items in sorted(groups.items()):
        n = len(items)
        report.rows.append({"route": route, "tracks": n, "tokens": sum(i["tokens"] for i in items) / n,
                            "usd": sum(i["usd"] for i in items) / n,
                            "review_cycles": sum(i["reviews"] for i in items) / n})
    return report


def render(report: Report) -> str:
    lines = ["| Route | Tracks closed | Tokens per closed track | USD per closed track | Review cycles per track |",
             "|---|---|---|---|---|"]
    for r in report.rows:
        lines.append(f"| {r['route']} | {r['tracks']} | {r['tokens']:,.0f} | {r['usd']:.2f} | {r['review_cycles']:.1f} |")
    skipped = report.no_bead + report.no_route
    lines += ["", f"joined runs: {report.joined}; skipped runs: {skipped} "
                  f"(no bead id: {report.no_bead}, no route: {report.no_route})"]
    return "\n".join(lines)


def parse_price(text: str) -> tuple[str, tuple[float, ...]]:
    alias, _, values = text.partition("=")
    numbers = tuple(float(v) for v in values.split(","))
    if alias not in ALIASES or len(numbers) != 4:
        raise argparse.ArgumentTypeError(f"--price expects <haiku|sonnet|opus>=<input>,<output>,<cache_write>,<cache_read>: {text}")
    return alias, numbers


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transcripts", type=Path, action="append", required=True)
    parser.add_argument("--manifests", type=Path, required=True)
    parser.add_argument("--closed", type=Path, required=True)
    parser.add_argument("--price", type=parse_price, action="append", required=True)
    args = parser.parse_args(argv)
    closed = set(args.closed.read_text(encoding="utf-8").split())
    try:
        report = build(args.transcripts, args.manifests, closed, dict(args.price))
    except MissingPrice as error:
        print(f"no --price for model: {error}", file=sys.stderr)
        return 2
    print(render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
