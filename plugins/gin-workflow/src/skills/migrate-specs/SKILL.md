---
name: migrate-specs
description: Move a legacy .planning specs/plans layout into the SDD docs/ layout, then optionally seed living specs.
disable-model-invocation: true
---

# Migrate Specs

Specs and plans are in the SDD `docs/` layout. Run only when the user invokes it.

1. Run `gin specs migrate --dry-run` and show the moves, skipped files, and refusals.
2. Uncommitted changes always stop: ask the user to commit first. An approved but unshipped workflow or an open worktree stops unless the user explicitly accepts `--force`.
3. With the user's explicit approval of the migration: `git switch -c chore/migrate-specs`, `gin specs migrate [--force]`, and commit (`chore(specs): migrate .planning to SDD layout`), never on `main`/`master`.
4. Ask whether to seed living specs now. If yes:
   - `artifacts.codebase` is empty: stop and ask for `/gin:tech-doc` first.
   - Propose a capability list from `docs/codebase` and `docs/changes/archive/*/03-design.md` (`design.md` in older folders); the user edits it.
   - One capability at a time: draft `docs/specs/<cap>/spec.md` from `gin specs template spec.md`: current behavior only, IDs `REQ-<CAP>-001…`, a GIVEN/WHEN/THEN scenario or more each; add it to `docs/specs/README.md`; run `gin specs lint`; show the draft; commit once approved.
   - Stopping midway keeps what is committed.
5. Report the branch, commits, and remaining capabilities. Ask for explicit approval before a pull request or a merge; give the PR link or merge commit.
