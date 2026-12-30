"""`gin specs delivery collect`: the customer units of one commit's specs, through a filter and a leak check.

The specs and changes folders of a commit are read from its tree into a temporary folder, so uncommitted and
feature-branch edits never reach a customer, and the existing readers run on that folder as the repository root."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from fnmatch import fnmatchcase
import hashlib
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
from typing import Any, Iterable, Iterator, Mapping

from . import specs
from .specs_assets import _FENCE
from .specs_export import _section, _title, _title_of

KINDS = ("purpose", "requirement", "use-case", "diagram", "screen")
DEFAULTS: dict[str, Any] = {
    "languages": ["en"], "exclude": [], "open_changes": True, "requirement_types": list(specs.REQ_TYPES),
    "drop_sections": ["Open questions"], "strip": [r"`[^`\s]+:\d+`"], "leak_patterns": [],
}
BUILTIN_LEAKS = (
    ("technical question", r"\bTQ-\d+\b"),
    ("epic line", r"(?m)^Epic:"),
    ("code citation", r"[\w./-]+\.\w+:\d+"),
    ("html comment", r"<!--"),
    ("email", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
)
_HEADING = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t#]*$")
_SCREENSHOT = re.compile(r"Screenshot:[ \t]*`([^`]+)`\.?[ \t]*")
_AS_IS = "## As-is behaviour"
_EXCERPT = 20


@dataclass(frozen=True)
class Unit:
    """One piece of customer content. `text` is after `drop_sections` and before `strip`; `path` is its file in the
    snapshot; `image` is a screen's `Screenshot:` path in the snapshot as written, which may be missing or point
    outside the snapshot, so a reader checks it before use."""

    id: str
    kind: str
    cap: str
    status: str
    title: str
    text: str
    source_hash: str
    path: Path
    image: Path | None = None


@dataclass(frozen=True)
class Snapshot:
    tree: Path
    commit: str


def delivery_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """The `delivery` section with each missing key at its default."""
    section = config.get("delivery") if isinstance(config.get("delivery"), Mapping) else {}
    return {key: section.get(key, list(default) if isinstance(default, list) else default)
            for key, default in DEFAULTS.items()}


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


def _commit(root: Path, ref: str) -> str | None:
    found = _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else None


def default_ref(root: Path) -> str:
    """The tip of `main`, else of `master`: the branches `specs.default_base` tries."""
    for branch in ("main", "master"):
        commit = _commit(root, branch)
        if commit:
            return commit
    raise specs.SpecsError("cannot find a main or master branch; pass --ref")


def _blobs(root: Path, commit: str, path: str) -> list[tuple[str, str]]:
    """`(object, path)` of each file under `path` in `commit`; a link or a submodule refuses the snapshot."""
    listed = subprocess.run(["git", "ls-tree", "-r", "-z", commit, "--", path], cwd=root, capture_output=True,
                            check=False)
    if listed.returncode != 0:
        raise specs.SpecsError(f"git ls-tree {commit} {path} failed: {listed.stderr.decode(errors='replace').strip()}")
    found = []
    for entry in filter(None, listed.stdout.split(b"\0")):
        meta, _, name = entry.partition(b"\t")
        mode, kind, obj = meta.decode().split(" ")
        member = name.decode(errors="surrogateescape")
        if kind != "blob" or mode not in ("100644", "100755"):
            raise specs.SpecsError(f"snapshot refuses {member}: not a regular file or folder")
        found.append((obj, member))
    return found


def _write(root: Path, blobs: list[tuple[str, str]], tree: Path) -> None:
    """Each blob as stored, through `git cat-file --batch`, so no `.gitattributes` export rule or filter applies; a
    path outside `tree` refuses the snapshot."""
    read = subprocess.run(["git", "cat-file", "--batch"], cwd=root, capture_output=True, check=False,
                          input="".join(f"{obj}\n" for obj, _ in blobs).encode())
    if read.returncode != 0:
        raise specs.SpecsError(f"git cat-file failed: {read.stderr.decode(errors='replace').strip()}")
    data, offset = read.stdout, 0
    for obj, member in blobs:
        newline = data.index(b"\n", offset)
        header = data[offset:newline].decode().split(" ")
        if len(header) != 3 or header[0] != obj or header[1] != "blob":
            raise specs.SpecsError(f"snapshot cannot read {member}")
        size = int(header[2])
        content = data[newline + 1:newline + 1 + size]
        offset = newline + 1 + size + 1
        name = PurePosixPath(member)
        target = (tree / name).resolve()
        if name.is_absolute() or ".." in name.parts or not target.is_relative_to(tree):
            raise specs.SpecsError(f"snapshot refuses {member}: outside the snapshot folder")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


@contextmanager
def snapshot(root: Path, cfg: Mapping[str, Any], ref: str | None) -> Iterator[Snapshot]:
    """The specs and changes folders of `ref` (default: `default_ref`) in a temporary folder, read from the
    commit's tree so `export-ignore` and `export-subst` attributes change nothing."""
    root = Path(root)
    commit = _commit(root, ref) if ref else default_ref(root)
    if commit is None:
        raise specs.SpecsError(f"cannot resolve {ref}")
    blobs: dict[str, str] = {}
    for key in ("specs", "changes"):
        for obj, member in _blobs(root, commit, str(cfg[key]).strip("/")):
            blobs[member] = obj
    with tempfile.TemporaryDirectory(prefix="gin-delivery-") as directory:
        tree = Path(directory).resolve()
        if blobs:
            _write(root, [(obj, member) for member, obj in blobs.items()], tree)
        yield Snapshot(tree, commit)


def drop_sections(text: str, names: Iterable[str]) -> str:
    """`text` without each `##` or `###` section whose heading equals a name, up to the next heading of the same or
    a higher level; headings inside fenced code do not count."""
    wanted = set(names)
    if not wanted:
        return text
    out: list[str] = []
    skipping, fence = 0, ""
    for line in text.splitlines():
        run = _FENCE.match(line)
        if fence:
            if run and run[1][0] == fence[0] and len(run[1]) >= len(fence) and not run[2].strip():
                fence = ""
        elif run and not (run[1][0] == "`" and "`" in run[2]):
            fence = run[1]
        elif heading := _HEADING.match(line):
            level = len(heading[1])
            if skipping and level <= skipping:
                skipping = 0
            if not skipping and level in (2, 3) and heading[2] in wanted:
                skipping = level
        if not skipping:
            out.append(line)
    return "\n".join(out) + ("\n" if text.endswith("\n") and out else "")


def _compiled(dcfg: Mapping[str, Any], key: str) -> list[re.Pattern[str]]:
    found = []
    for index, pattern in enumerate(dcfg.get(key) or []):
        try:
            found.append(re.compile(pattern))
        except (re.error, TypeError) as error:
            raise specs.SpecsError(f"delivery.{key}[{index}]: invalid regular expression {pattern!r}: {error}") from error
    return found


def shown(text: str, dcfg: Mapping[str, Any]) -> str:
    """The text a customer sees: each `strip` expression removed."""
    for pattern in _compiled(dcfg, "strip"):
        text = pattern.sub("", text)
    return text


def _issue_prefix(root: Path) -> str:
    try:
        value = specs._bd(root, ["config", "get", "issue_prefix"])
    except (specs.SpecsError, OSError):
        return ""
    if isinstance(value, Mapping):
        value = value.get("value")
    return value.strip().splitlines()[0].strip() if isinstance(value, str) and value.strip() else ""


def leak_patterns(root: Path, dcfg: Mapping[str, Any]) -> list[tuple[str, re.Pattern[str]]]:
    """The named leak patterns: the project's bead ids (when its issue prefix can be read), the built-ins, and
    each `delivery.leak_patterns` entry as `leak_patterns[<i>]`."""
    found: list[tuple[str, re.Pattern[str]]] = []
    prefix = _issue_prefix(Path(root))
    if prefix:
        found.append(("bead id", re.compile(rf"\b{re.escape(prefix)}-[0-9a-z][0-9a-z-]*(?:\.\d+)*\b")))
    found += [(name, re.compile(pattern)) for name, pattern in BUILTIN_LEAKS]
    found += [(f"leak_patterns[{index}]", pattern) for index, pattern in enumerate(_compiled(dcfg, "leak_patterns"))]
    return found


def leaks(entries: Iterable[tuple[str, str]], patterns: Iterable[tuple[str, re.Pattern[str]]]) -> list[str]:
    """One line `<id>: <pattern name>: <excerpt>` per match, the match with up to 20 characters each side."""
    patterns = list(patterns)
    lines: list[str] = []
    for entry_id, text in entries:
        for name, pattern in patterns:
            for found in pattern.finditer(text):
                excerpt = " ".join(text[max(0, found.start() - _EXCERPT):found.end() + _EXCERPT].split())
                line = f"{entry_id}: {name}: {excerpt}"
                if line not in lines:
                    lines.append(line)
    return lines


def _slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def _screen_sections(text: str) -> list[tuple[str, str]]:
    """Each `### ` section under `## As-is behaviour`, up to the next `###` or `##` heading: (heading, text). The
    headings are those `specs_assets._screens` reads, in the same order."""
    sections: list[tuple[str, list[str]]] = []
    current: list[str] | None = None
    inside, fence = False, ""
    for line in text.splitlines():
        run = _FENCE.match(line)
        if fence:
            if run and run[1][0] == fence[0] and len(run[1]) >= len(fence) and not run[2].strip():
                fence = ""
        elif run and not (run[1][0] == "`" and "`" in run[2]):
            fence = run[1]
        elif line.startswith("## "):
            inside, current = line.strip() == _AS_IS, None
            continue
        elif line.startswith("### "):
            current = [line] if inside else None
            if current is not None:
                sections.append((line[4:].strip(), current))
            continue
        if current is not None:
            current.append(line)
    return [(heading, "\n".join(body).rstrip() + "\n") for heading, body in sections]


def _screen_units(cap: str, folder: Path, tree: Path, dcfg: Mapping[str, Any]) -> list[Unit]:
    description = folder / "description.md"
    text = specs.read_text_or_none(description)
    if text is None:
        return []
    units: list[Unit] = []
    seen: dict[str, str] = {}
    for heading, section in _screen_sections(text):
        slug = _slug(heading)
        where = f"{specs.shown(tree, description)}: screen {heading!r}"
        if not slug:
            raise specs.SpecsError(f"{where} has no slug")
        if slug in seen:
            raise specs.SpecsError(f"{where} has the slug {slug!r} of screen {seen[slug]!r}")
        seen[slug] = heading
        found = _SCREENSHOT.search(section)
        image = folder / found.group(1) if found else None
        body = drop_sections(_SCREENSHOT.sub("", section, count=1) if found else section, dcfg["drop_sections"])
        digest = specs.block_hash(body)
        resolved = image.resolve() if image is not None else None
        if resolved is not None and resolved.is_file() and resolved.is_relative_to(tree):
            digest = hashlib.sha256(digest.encode("utf-8") + b"\n" + resolved.read_bytes()).hexdigest()
        units.append(Unit(f"{cap}/{folder.name}/{slug}", "screen", cap, "living", heading, body, digest,
                          description, image))
    return units


def _req_key(req_id: str) -> tuple[str, int]:
    head, _, number = req_id.rpartition("-")
    return head, int(number)


def _all_units(tree: Path, cfg: Mapping[str, Any], dcfg: Mapping[str, Any]) -> list[Unit]:
    living = specs.living_files(tree, cfg)
    proposed: dict[str, list[Unit]] = {}
    if dcfg["open_changes"]:
        for _, found in sorted(specs.in_flight_blocks(tree, cfg).items(), key=lambda item: _req_key(item[0])):
            change, block = found[0]
            proposed.setdefault(block.cap, []).append(
                Unit(block.id, "requirement", block.cap, "proposed", block.title,
                     drop_sections(block.text, dcfg["drop_sections"]), specs.block_hash(block.text),
                     specs.change_file(change, "spec-delta")))
    base = specs.specs_dir(tree, cfg)
    drop = dcfg["drop_sections"]
    units: list[Unit] = []
    seen: set[str] = set()
    for cap in sorted(set(living) | set(proposed)):
        folder = base / cap
        spec = living.get(cap)
        spec_text = spec.read_text(encoding="utf-8") if spec else ""
        if spec is not None:
            purpose = drop_sections(_section(spec_text, "Purpose"), drop)
            if purpose.strip():
                units.append(Unit(f"{cap}/purpose", "purpose", cap, "living", _title(spec_text, cap), purpose,
                                  specs.block_hash(purpose), spec))
        for path in sorted((folder / specs.USE_CASES_DIR).glob("*.md"), key=lambda p: p.stem):
            if path.stem == "purpose":
                raise specs.SpecsError(f"{specs.shown(tree, path)}: a use case named purpose has the id of "
                                       f"{cap}/purpose; rename it")
            text = path.read_text(encoding="utf-8")
            body = drop_sections(text, drop)
            units.append(Unit(f"{cap}/{path.stem}", "use-case", cap, "living", _title_of(text, path.stem), body,
                              specs.block_hash(body), path))
        for path in sorted((folder / specs.DIAGRAMS_DIR).glob("*.md"), key=lambda p: p.stem):
            text = path.read_text(encoding="utf-8")
            body = drop_sections(text, drop)
            units.append(Unit(f"{cap}/diagrams/{path.stem}", "diagram", cap, "living", _title_of(text, path.stem),
                              body, specs.block_hash(body), path))
        assets = folder / specs.ASSETS_DIR
        for dated in sorted(p for p in assets.iterdir() if p.is_dir() and specs._ISO_DATE.match(p.name)) \
                if assets.is_dir() else []:
            units += _screen_units(cap, dated, tree, dcfg)
        if spec is not None:
            for block in specs.parse_blocks(spec_text)[0]:
                if specs.is_retired(block) or block.id in seen:
                    continue
                seen.add(block.id)
                units.append(Unit(block.id, "requirement", cap, "living", block.title,
                                  drop_sections(block.text, drop), specs.block_hash(block.text), spec))
        units += proposed.get(cap, [])
    return units


def _type(unit: Unit) -> str:
    block = specs.parse_blocks(unit.text)[0]
    return specs.type_of(block[0]) if block else "functional"


def units(snap: Snapshot, cfg: Mapping[str, Any], dcfg: Mapping[str, Any]) -> tuple[list[Unit], list[dict[str, str]]]:
    """The kept units in delivery order, and the excluded ones as `{id, kind, reason}`."""
    kept: list[Unit] = []
    excluded: list[dict[str, str]] = []
    for unit in _all_units(snap.tree, cfg, dcfg):
        glob = next((pattern for pattern in dcfg["exclude"] if fnmatchcase(unit.id, pattern)), None)
        if glob is not None:
            excluded.append({"id": unit.id, "kind": unit.kind, "reason": f"exclude: {glob}"})
        elif unit.kind == "requirement" and _type(unit) not in dcfg["requirement_types"]:
            excluded.append({"id": unit.id, "kind": unit.kind, "reason": "requirement_types"})
        else:
            kept.append(unit)
    return kept, excluded


def leak_text(unit: Unit, dcfg: Mapping[str, Any]) -> str:
    """The shown text of a unit, with its title first when the text does not hold it."""
    body = shown(unit.text, dcfg)
    return body if unit.title in body else f"{unit.title}\n{body}"


def item_entries(root: Path, cfg: Mapping[str, Any], kept: Iterable[Unit],
                 dcfg: Mapping[str, Any]) -> list[tuple[str, str]]:
    """`(item id, shown text)` of each approved item whose source is unchanged: what a customer would read in it."""
    from . import specs_delivery_items as store

    by_id = {unit.id: unit for unit in kept}
    return [(item.id, shown(text, dcfg)) for item in store.load_items(root, cfg)[0]
            if store.state(item, by_id) == "approved" for text in store.texts(item)]


def collect(root: Path, config: Mapping[str, Any], cfg: Mapping[str, Any], ref: str | None) -> dict[str, Any]:
    dcfg = delivery_config(config)
    _compiled(dcfg, "strip")
    patterns = leak_patterns(root, dcfg)
    with snapshot(root, cfg, ref) as snap:
        kept, excluded = units(snap, cfg, dcfg)
        entries = [(unit.id, leak_text(unit, dcfg)) for unit in kept] + item_entries(root, cfg, kept, dcfg)
        found = leaks(entries, patterns)
    return {"ref": snap.commit,
            "units": [{"id": u.id, "kind": u.kind, "cap": u.cap, "status": u.status, "title": u.title,
                       "source_hash": u.source_hash} for u in kept],
            "excluded": excluded, "leaks": found}
