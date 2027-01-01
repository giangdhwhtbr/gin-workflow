"""`gin specs delivery release`: the revision manifests of a customer delivery and the release that writes the next one.

A release refuses before anything is written, builds every output in memory, and then writes the outputs and the
manifest in one `atomic_write_many`. It runs no git command that writes and never rewrites an earlier manifest."""

from __future__ import annotations

from datetime import date
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from . import specs
from .atomic import atomic_write_many
from .specs_delivery import collect, delivery_config, snapshot, units as collect_units
from .specs_delivery_items import check, load_items, sort_key

_REVISION = re.compile(r"^(\d{3})\.json$")


def _folder(root: Path, cfg: Mapping[str, Any]) -> Path:
    folder = (Path(root).resolve() / str(cfg["delivery"]) / "releases").resolve()
    if not folder.is_relative_to(Path(root).resolve()):
        raise specs.SpecsError(f"artifacts.delivery must stay inside the repository: {cfg['delivery']}")
    return folder


def _files(root: Path, cfg: Mapping[str, Any]) -> list[Path]:
    folder = _folder(root, cfg)
    return sorted(path for path in folder.iterdir() if _REVISION.match(path.name)) if folder.is_dir() else []


def manifests(root: Path, cfg: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Every `releases/<NNN>.json` under `artifacts.delivery`, oldest first; a file that is no JSON object with a
    `revision` and a list of `units` raises `SpecsError`."""
    found: list[dict[str, Any]] = []
    for path in _files(root, cfg):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise specs.SpecsError(f"cannot read {path}: {error}") from error
        if not (isinstance(data, dict) and isinstance(data.get("revision"), str)
                and isinstance(data.get("units"), list)):
            raise specs.SpecsError(f"{path} is not a release manifest")
        found.append(data)
    return found


def diff(previous: Mapping[str, Any] | None, units: Sequence[Mapping[str, Any]]) -> dict[str, list[str]]:
    """The unit ids `added` and `changed` (a different `source_hash`) in `units` against a previous manifest, in
    `units` order, and `removed` from it, in its order. Without a previous manifest every unit is added."""
    before = {row["id"]: row["source_hash"] for row in (previous or {}).get("units", [])}
    now = {row["id"]: row["source_hash"] for row in units}
    return {"added": [unit for unit in now if unit not in before],
            "changed": [unit for unit, digest in now.items() if unit in before and before[unit] != digest],
            "removed": [unit for unit in before if unit not in now]}


def body_hash(body: Any) -> str:
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def release(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], out: str | None, note: str | None,
            ref: str | None = None, today: date | None = None) -> dict[str, Any]:
    """Build the delivery with its decks and, with no finding, write it and the next manifest. `manifest` is the
    manifest written (null when a finding kept it from being written), `outputs` the files written relative to the
    repository (the manifest last), and `findings` every reason for a refusal: a leak, an item that is a draft, stale,
    invalid, or missing, a text not translated, or an image not embedded."""
    from .specs_delivery_render import Build, _usable, build

    root = Path(root).resolve()
    dcfg = delivery_config(config)
    languages = list(dcfg["languages"])
    stamp = (today or date.today()).isoformat()
    with snapshot(root, cfg, ref) as snap:
        kept, _ = collect_units(snap, cfg, dcfg)
    commit = snap.commit
    by_id = {unit.id: unit for unit in kept}
    stored, file_lines = load_items(root, cfg)
    findings = [*collect(root, config, cfg, commit)["leaks"], *file_lines, *check(stored, by_id, languages)]
    refused: dict[str, Any] = {"manifest": None, "outputs": [], "findings": findings, "left_out": []}
    if findings:
        return refused
    last = max((int(_REVISION.match(path.name)[1]) for path in _files(root, cfg)), default=0)
    revision = f"{last + 1:03d}"
    folder = _folder(root, cfg)
    if (folder / f"{revision}.json").exists():
        raise specs.SpecsError(f"release {revision} already exists")
    built: Build = build(root, config, cfg, out, ref=commit, decks=True, today=today,
                         pending={"revision": revision, "date": stamp, "note": note})
    findings = [*built.leaks, *(f"not translated: {line}" for line in built.untranslated),
                *(f"missing image: {line}" for line in built.missing)]
    if findings:
        return {**refused, "findings": findings, "left_out": built.left_out}
    items = sorted(_usable(stored, by_id, languages).values(), key=lambda i: sort_key(by_id, languages)(
        i.unit, i.kind, i.lang))
    manifest = {
        "revision": revision, "date": stamp, "source_commit": commit, "languages": languages, "note": note,
        "units": [{"id": unit.id, "status": unit.status, "source_hash": unit.source_hash} for unit in kept],
        "items": [{"id": item.id, "source_hash": item.source_hash, "body_hash": body_hash(item.body)}
                  for item in items],
        "outputs": [{"path": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(data).hexdigest()}
                    for path, data in built.files.items()]}
    manifest_path = folder / f"{revision}.json"
    files = {**built.files,
             manifest_path: (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")}
    try:
        atomic_write_many(files, mode=0o644)
    except OSError as error:
        raise specs.SpecsError(f"cannot write the release: {error}") from error
    return {"manifest": manifest, "outputs": [path.relative_to(root).as_posix() for path in files],
            "findings": [], "left_out": built.left_out}
