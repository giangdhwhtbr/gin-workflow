"""`task close` guard: with `project.review_ledger` on, a track closes only after its review ledger holds a
live approval, or with `--waive-review <reason> --actor <id>`, which records a `review.waived` event."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Mapping, Sequence

REVIEW_WAIVED = "review.waived"


def _review_state(root: Path, bead: str) -> str | None:
    """None when the bead's ledger holds a live approval, else why it does not."""
    from review_ledger.cli import load_ledger
    from review_ledger.events import WorkflowIntegrityError

    try:
        _, projection = load_ledger(bead, str(root))
    except FileNotFoundError:
        return "no review ledger"
    except (WorkflowIntegrityError, OSError, ValueError) as error:
        return f"invalid review ledger: {error}"
    return None if projection.active_approval is not None else projection.review_state


def _commit(cwd: Path, ref: str) -> str:
    """The commit `ref` names in `cwd`; "" when it names none or git cannot run there."""
    import subprocess

    try:
        found = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=cwd, text=True,
                               capture_output=True, check=False)
    except OSError:
        return ""
    return found.stdout.strip() if found.returncode == 0 else ""


def _track_commit(root: Path, record: Mapping, bead: str) -> str:
    """The commit a waiver of `bead` records: the tip of its track branch `feat/<topic>-t<N>` when that branch exists,
    else the HEAD of its worktree (`bead_worktree`); "" when neither is found."""
    from .team_beads import SyncConflict, track_of, track_repo

    track = track_of(record)
    if track is not None and track[1]:
        try:
            if tip := _commit(track_repo(root, track[2])[0], f"refs/heads/feat/{track[0]}-t{track[1]}"):
                return tip
        except SyncConflict:
            pass  # the child repository is not workable: try the worktree
    tree = bead_worktree(root, bead)
    return _commit(tree, "HEAD") if tree is not None else ""


def bead_worktree(root: Path, bead: str) -> Path | None:
    """`.planning/worktrees/<bead>` when that path is the top of a worktree, else None. A plain folder there is no
    worktree: git would answer with the enclosing checkout's HEAD."""
    from . import worktrees
    from .orchestrate import _worktree_branch

    try:
        tree = worktrees._target(root, bead)
        return tree if tree.is_dir() and _worktree_branch(tree) is not None else None
    except (ValueError, RuntimeError, OSError):  # OSError: git is not on PATH
        return None


def review_workflow(events: Sequence["WorkflowEvent"], bead: str, epic: str) -> str:
    """Workflow of the latest `orchestration.ready` event whose `epic` is the bead or `epic`, else `epic`."""
    return next((event.workflow_id for event in reversed(events)
                 if event.event_type == "orchestration.ready" and isinstance(event.payload, Mapping)
                 and event.payload.get("epic") in (bead, epic)), epic)


def _record_waiver(root: Path, bead: str, epic: str, reason: str, actor: str, head: str) -> None:
    from .events import WorkflowEvent
    from .lifecycle_cli import _get_event_store

    store = _get_event_store(root)
    with store.transaction() as tx:
        workflow = review_workflow(tx.events, bead, epic)
        tx.append(WorkflowEvent.create(event_type=REVIEW_WAIVED, workflow_id=workflow, task_id=bead,
                                       actor=actor, payload={"reason": reason, **({"head": head} if head else {})},
                                       idempotency_key=f"{bead}:{REVIEW_WAIVED}:{reason}"))


# Options of `bd close`, the global flags and the markdown parser that take a value in the next token.
_VALUE_FLAGS = frozenset({"-r", "--reason", "--reason-file", "--session", "--actor", "--db", "-C", "--directory",
                          "--dolt-auto-commit"})


def _split(argv: Sequence[str], waiving: bool) -> tuple[list[str], list[str], str | None, str | None]:
    """Bead ids, argv to forward, `--waive-review` value and `--actor` value; other tokens stay untouched.
    `--waive-review` (and `--actor` with it) are the only tokens removed; flag names are exact, never abbreviated."""
    ids, forward, waive, actor = [], ["close"], None, None
    tokens, i = list(argv[1:]), 0
    while i < len(tokens):
        token, i = tokens[i], i + 1
        name, eq, inline = token.partition("=")
        if name == "--waive-review" or (waiving and name == "--actor"):
            value = inline
            if not eq and i < len(tokens):
                value, i = tokens[i], i + 1
            if name == "--actor":
                actor = value
            else:
                waive = value
        elif token.startswith("-"):
            forward.append(token)
            if not eq and token in _VALUE_FLAGS and i < len(tokens):
                forward.append(tokens[i])
                i += 1
        else:
            ids.append(token)
            forward.append(token)
    return ids, forward, waive, actor


def _has_review_ledger(root: Path, bead: str) -> bool:
    from .checkout import main_checkout, worktrees

    main = main_checkout(root)
    roots = [root, main] + [tree.path for tree in worktrees(main)]
    seen: set[Path] = set()
    for base in roots:
        if base in seen:
            continue
        seen.add(base)
        for relative in (f".planning/reviews/{bead}/review.json", f".planning/{bead}/review.json"):
            try:
                if (base / relative).is_file():
                    return True
            except OSError:
                return True
    return False


def check(root: Path, argv: Sequence[str], ledger_base: Path | None = None) -> tuple[list[str], str | None]:
    """Return the `close` argv to forward to the backend, or the error that refuses the whole close.
    `ledger_base` is where `.planning/reviews/` lives (`workspace.ledger_root`); it defaults to `root`."""
    from .checkout import main_checkout
    from .configuration import resolve_effective_config
    from .events import EventPersistenceError
    from .prep import is_prep
    from .project import project_settings
    from .tasks import query_result

    waiving = any(t == "--waive-review" or t.startswith("--waive-review=") for t in argv)
    main = main_checkout(root)
    ledger = project_settings(resolve_effective_config(main, write=False).config.to_dict()).review_ledger
    if not waiving and not ledger:
        return list(argv), None
    ids, forward, waive, actor = _split(argv, waiving)
    if waiving and not (waive and waive.strip() and actor):
        return forward, "--waive-review needs a non-empty reason and --actor"
    if not ledger:
        return forward, None
    unreviewed = []
    for bead in ids:
        shown, cause = query_result(root, ["show", bead])
        if cause:
            return forward, f"{bead}: tracker unavailable: {cause}"
        record = shown[0] if isinstance(shown, list) and len(shown) == 1 else shown
        if isinstance(record, Mapping) and is_prep(record):
            if not _has_review_ledger(root, bead):
                continue
        if isinstance(record, Mapping) and record.get("parent"):
            state = _review_state(ledger_base or root, bead)
            if state:
                unreviewed.append((bead, str(record["parent"]), state, record))
    if unreviewed and waive is None:
        return forward, "\n".join(f'{bead}: review ledger not approved ({state}); '
                                  f'pass --waive-review "<reason>" --actor <id>' for bead, _, state, _ in unreviewed)
    try:
        for bead, epic, _, record in unreviewed:
            head = _track_commit(root, record, bead)
            if not head:
                print(f"note: the waiver of {bead} records no commit: no track branch or worktree was found, or git "
                      "failed; the ship ledger path rule still judges its commits", file=sys.stderr)
            _record_waiver(root, bead, epic, waive, actor, head)
    except (EventPersistenceError, OSError) as error:
        return forward, f"review waiver not recorded: {error}"
    return forward, None
