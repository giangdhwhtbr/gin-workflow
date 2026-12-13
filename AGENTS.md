# Agent Instructions

On Claude Code, the `gin prime` card at session start carries the Beads memories. Run `bd prime --no-memories` for the Beads command reference. Run `bd prime` when Beads context is missing or stale elsewhere.

This repository separates responsibilities intentionally:

- `README.md` is human-facing product and workflow documentation.
- `AGENTS.md` and `CLAUDE.md` define only repo operating policy and entry-point pointers.
- `docs/concepts/architecture.md` shows how the components fit, with flow diagrams.
- `docs/concepts/lifecycle.md` is the canonical lifecycle, gate, verification, and handoff spec.
- `docs/concepts/state-model.md` is the canonical state ownership model.
- `docs/concepts/providers.md` defines capability boundaries, the main harness, and the evidence policy.
- `docs/reference/config.md` is the canonical setup, versioning, and migration reference; `docs/reference/cli.md` documents every command.
- `docs/contributing.md` covers build, install, tests (including running one file), the invariants the tests enforce, and release.
- Plugin command and skill files under `plugins/gin-workflow/src/` contain the actionable execution rules.

## Response Language

- Reply to the user in Vietnamese, including when they write in English. The
  language of their message is not a request to switch; only an explicit
  instruction is.
- Do not translate the things that have to stay verbatim: code, identifiers,
  file paths, commands, log and test output, commit messages, and the content
  written into tracked files. Those stay as they are, and the prose around them
  is Vietnamese.

## Required Defaults

- Use the task-tracking capability for durable task tracking; Beads remains its durable state owner in this repository.
- Do not create markdown TODO lists or ad hoc memory files.
- Use `bd remember` for durable project memory when needed.
- Commit and push freely on feature/worktree branches; never commit directly to `main`/`master`. Creating a PR, merging into the base branch, or force-pushing requires explicit user approval (canonical: the Git section of `plugins/gin-workflow/src/references/stage-contract.md`).
- Before ending work, follow the verification and handoff rules in `docs/concepts/lifecycle.md`.
- After a ship (merge, release, or a bead closed by ship), sync Beads: `bd dolt pull`, then `bd dolt push`. Pull first so another machine's writes are not overwritten; report a conflict instead of forcing.
- Cross-repo epics with gin-console live in `../gin-harness` (see its `AGENTS.md`).

## Non-Interactive Shell Commands

Use non-interactive flags for commands that may prompt:

```bash
cp -f source dest
mv -f source dest
rm -f file
rm -rf directory
cp -rf source dest
scp -o BatchMode=yes ...
ssh -o BatchMode=yes ...
apt-get -y ...
HOMEBREW_NO_AUTO_UPDATE=1 brew ...
```
