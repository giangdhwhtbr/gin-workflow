from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Mapping, Optional, Sequence

from review_ledger.git_adapter import GitAdapterError, _run_git
from workflow_core.executables import tool


PROTECTED_PLANNING_DIRS = frozenset({
    "plans",
    "specs",
    "codebase",
    "knowledge",
    "worktrees",
    "reviews",
    "research",
    "archive",
    "logs",
    "tasks",
    "templates",
    "temp",
    "cache",
})

_BEAD_ID_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]+$")
_REVIEW_REF_PREFIX = "refs/gin/review/"


def _load_issues_cache(repo_root: Path) -> dict[str, str]:
    cache: dict[str, str] = {}
    issues_file = repo_root / ".beads" / "issues.jsonl"
    if issues_file.is_file():
        try:
            for line in issues_file.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                item = json.loads(line)
                task_id = item.get("id") or item.get("task_id")
                status = item.get("status")
                if task_id and status:
                    cache[str(task_id)] = str(status)
        except Exception:
            pass
    return cache


def _batch_statuses(bead_ids: Sequence[str], repo_root: Path) -> dict[str, str]:
    """The status of many beads from one `bd list` call; {} when bd is missing or the call fails."""
    bd_bin = tool("bd", repo_root)
    if not bd_bin or not bead_ids:
        return {}
    try:
        res = subprocess.run(
            [bd_bin, "list", "--all", "--limit", "0", "--id", ",".join(bead_ids), "--json"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return {}
        data = json.loads(res.stdout)
    except (OSError, ValueError):
        # bd cannot run or printed no JSON: the caller falls back to one `bd show` per bead.
        return {}
    if isinstance(data, dict):
        data = data.get("issues")
    if not isinstance(data, list):
        return {}
    return {
        str(item["id"]): str(item["status"])
        for item in data
        if isinstance(item, dict) and item.get("id") and item.get("status")
    }


def _query_beads_status(
    bead_id: str,
    repo_root: Path,
    issues_cache: Optional[dict[str, str]] = None,
    batch: Optional[Mapping[str, str]] = None,
) -> tuple[Optional[str], str]:
    if batch is not None:
        # The batch call succeeded: an id it does not list is not a bead.
        if bead_id in batch:
            return batch[bead_id], f"bead status is {batch[bead_id]}"
        return None, "bead not found in beads task tracking"
    bd_bin = tool("bd", repo_root)
    if bd_bin:
        try:
            res = subprocess.run(
                [bd_bin, "show", bead_id, "--json"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                data = json.loads(res.stdout)
                if isinstance(data, list) and len(data) == 1:
                    data = data[0]
                if isinstance(data, dict) and "issue" in data and isinstance(data["issue"], dict):
                    data = data["issue"]
                if isinstance(data, dict) and "status" in data:
                    status = str(data["status"])
                    return status, f"bead status is {status}"
        except Exception:
            pass

    # Fallback to issues_cache or reading .beads/issues.jsonl
    if issues_cache is not None:
        if bead_id in issues_cache:
            status = issues_cache[bead_id]
            return status, f"bead status is {status}"
    else:
        issues_file = repo_root / ".beads" / "issues.jsonl"
        if issues_file.is_file():
            try:
                for line in issues_file.read_text(encoding="utf-8").splitlines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if item.get("id") == bead_id or item.get("task_id") == bead_id:
                        status = item.get("status")
                        if status:
                            return str(status), f"bead status is {status}"
            except Exception:
                pass

    return None, "bead not found in beads task tracking"


def _is_commit_merged_to_base(sha: str, repo_root: Path) -> bool:
    for base_ref in ("master", "main", "HEAD"):
        res = subprocess.run(
            ["git", "merge-base", "--is-ancestor", sha, base_ref],
            cwd=repo_root,
            capture_output=True,
        )
        if res.returncode == 0:
            return True
    return False


def _is_review_dir(path: Path) -> bool:
    return path.is_dir() and (
        (path / "review.json").exists() or (path / ".review.lock").exists()
    )


def is_bead_closed(
    bead_id: str,
    repo_root: Path,
    dir_path: Optional[Path] = None,
    issues_cache: Optional[dict[str, str]] = None,
    batch: Optional[Mapping[str, str]] = None,
) -> tuple[bool, str]:
    """Determine if a bead is eligible for review ledger cleanup."""
    status, reason = _query_beads_status(bead_id, repo_root, issues_cache=issues_cache, batch=batch)
    if status is not None:
        if status.lower() in ("closed", "deferred", "cancelled", "superseded"):
            return True, reason
        return False, reason

    # Fallback: check review ledger state and git merge status
    if dir_path is None:
        scoped = repo_root / ".planning" / "reviews" / bead_id
        legacy = repo_root / ".planning" / bead_id
        dir_path = scoped if scoped.exists() else legacy

    review_json = dir_path / "review.json"
    if review_json.is_file():
        try:
            data = json.loads(review_json.read_text(encoding="utf-8"))
            review_state = data.get("review_state")
            if review_state == "review-approved":
                repos = data.get("repositories", [])
                if not repos:
                    return False, "review ledger has no repositories declared"
                all_merged = True
                for repo in repos:
                    sha = repo.get("checkpoint_sha") or repo.get("reviewed_source_sha")
                    ref = repo.get("checkpoint_ref") or repo.get("review_ref")
                    repo_merged = False
                    if sha and _is_commit_merged_to_base(sha, repo_root):
                        repo_merged = True
                    elif ref:
                        res = subprocess.run(
                            ["git", "rev-parse", "--verify", ref],
                            cwd=repo_root,
                            capture_output=True,
                            text=True,
                        )
                        if res.returncode == 0:
                            ref_sha = res.stdout.strip()
                            if _is_commit_merged_to_base(ref_sha, repo_root):
                                repo_merged = True
                    if not repo_merged:
                        all_merged = False
                        break
                if all_merged:
                    return True, "review is approved and all checkpoints are merged into base branch"
        except Exception:
            pass

    return False, "bead is not closed in task tracking and not merged in git"


def _existing_review_refs(repo_root: Path) -> set[str]:
    res = subprocess.run(
        ["git", "for-each-ref", "--format=%(refname)", _REVIEW_REF_PREFIX],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    return set(res.stdout.split()) if res.returncode == 0 else set()


def _remote_review_refs(repo_root: Path) -> tuple[set[str], Optional[str]]:
    """The review refs on origin, and an error message when origin cannot be listed.

    A repository without an origin remote has no remote refs and no error.
    """
    probe = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo_root, capture_output=True)
    if probe.returncode:
        return set(), None
    try:
        listing = _run_git(str(repo_root), "ls-remote", "origin", f"{_REVIEW_REF_PREFIX}*")
    except GitAdapterError as error:
        return set(), str(error)
    return {line.split("\t")[1] for line in listing.decode("utf-8", "replace").splitlines() if "\t" in line}, None


def _ledger_refs(bead_id: str, dir_path: Optional[Path], existing: set[str]) -> list[str]:
    """The checkpoint refs a ledger created: its default ref plus any its review.json names."""
    refs = {f"{_REVIEW_REF_PREFIX}{bead_id}"}
    if dir_path is not None:
        try:
            data = json.loads((dir_path / "review.json").read_text(encoding="utf-8"))
            for repo in data.get("repositories", []):
                for key in ("checkpoint_ref", "review_ref"):
                    ref = repo.get(key)
                    if isinstance(ref, str) and ref.startswith(_REVIEW_REF_PREFIX):
                        refs.add(ref)
        except (OSError, ValueError, AttributeError):
            pass
    return sorted(refs & existing)


def cleanup_review_ledgers(
    repo_root: Path,
    *,
    bead_id: Optional[str] = None,
    all_closed: bool = False,
    dry_run: bool = False,
    remote: bool = True,
) -> dict[str, Any]:
    """Safely cleans up stale review ledgers for closed or merged beads."""
    if not bead_id and not all_closed:
        raise ValueError("Either bead_id or all_closed must be specified.")
    if bead_id and all_closed:
        raise ValueError("--bead-id and --all-closed are mutually exclusive.")

    candidates: list[tuple[str, Optional[Path]]] = []
    existing_refs = _existing_review_refs(repo_root)
    # `remote=False` skips the `git ls-remote` round trip (the doctor's dry run).
    remote_refs, listing_error = _remote_review_refs(repo_root) if remote else (set(), None)
    remote_errors = [listing_error] if listing_error else []

    def result_of(cleaned: list, skipped: list) -> dict[str, Any]:
        result: dict[str, Any] = {"cleaned": cleaned, "skipped": skipped, "dry_run": dry_run}
        if remote_errors:
            result["remote_error"] = "; ".join(remote_errors)
        return result

    if bead_id:
        if not _BEAD_ID_PATTERN.match(bead_id) or bead_id in (".", ".."):
            raise ValueError(f"Invalid bead_id: '{bead_id}'. Must be a valid identifier without path traversal.")
        if bead_id in PROTECTED_PLANNING_DIRS:
            return result_of([], [{"bead_id": bead_id, "path": "", "reason": f"'{bead_id}' is a protected directory"}])

        scoped = repo_root / ".planning" / "reviews" / bead_id
        legacy = repo_root / ".planning" / bead_id
        if _is_review_dir(scoped):
            candidates.append((bead_id, scoped))
        if _is_review_dir(legacy) and bead_id not in PROTECTED_PLANNING_DIRS:
            candidates.append((bead_id, legacy))
        if not candidates and f"{_REVIEW_REF_PREFIX}{bead_id}" in existing_refs | remote_refs:
            candidates.append((bead_id, None))
        if not candidates:
            return result_of([], [{"bead_id": bead_id, "path": "", "reason": "No review directory found"}])
    else:
        issues_cache = _load_issues_cache(repo_root)

        reviews_dir = repo_root / ".planning" / "reviews"
        if reviews_dir.is_dir():
            for child in sorted(reviews_dir.iterdir()):
                if _is_review_dir(child) and not child.name.startswith("."):
                    candidates.append((child.name, child))

        planning_dir = repo_root / ".planning"
        if planning_dir.is_dir():
            for child in sorted(planning_dir.iterdir()):
                if (
                    _is_review_dir(child)
                    and not child.name.startswith(".")
                    and child.name not in PROTECTED_PLANNING_DIRS
                ):
                    candidates.append((child.name, child))

        # Refs whose ledger directory is already gone.
        with_ledger = {b_id for b_id, _ in candidates}
        for ref in sorted(existing_refs | remote_refs):
            b_id = ref[len(_REVIEW_REF_PREFIX):]
            if b_id not in with_ledger and _BEAD_ID_PATTERN.match(b_id):
                candidates.append((b_id, None))

    cleaned: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []

    issues_cache_ref = issues_cache if not bead_id else None
    batch: Optional[dict[str, str]] = None
    if all_closed:
        ids = sorted({b_id for b_id, _ in candidates if _BEAD_ID_PATTERN.match(b_id)})
        # {} means bd is missing or failed (or knows none of them): each bead then falls back to `bd show`.
        batch = _batch_statuses(ids, repo_root) or None

    for b_id, dir_path in candidates:
        eligible, reason = is_bead_closed(b_id, repo_root, dir_path, issues_cache=issues_cache_ref, batch=batch)
        path = str(dir_path) if dir_path is not None else ""
        if eligible:
            # Several directories of one bead share its refs; the first one deletes them.
            all_refs = _ledger_refs(b_id, dir_path, existing_refs | remote_refs)
            refs = [ref for ref in all_refs if ref in existing_refs]
            remote = [ref for ref in all_refs if ref in remote_refs]
            if not dry_run:
                if dir_path is not None:
                    shutil.rmtree(dir_path)
                for ref in refs:
                    subprocess.run(["git", "update-ref", "-d", ref], cwd=repo_root, check=True, capture_output=True)
                if remote:
                    try:
                        _run_git(str(repo_root), "push", "--atomic", "origin", "--delete", *remote)
                    except GitAdapterError as error:
                        # Atomic: a failed push deleted nothing.
                        remote_errors.append(str(error))
                        remote = []
            existing_refs.difference_update(refs)
            remote_refs.difference_update(remote)
            cleaned.append({
                "bead_id": b_id,
                "path": path,
                "reason": reason,
                "refs": refs,
                "remote_refs": remote,
            })
        else:
            skipped.append({
                "bead_id": b_id,
                "path": path,
                "reason": reason,
            })

    return result_of(cleaned, skipped)
