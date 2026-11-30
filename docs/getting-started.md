# Getting started

This guide takes one feature from idea to merge using Claude Code and gin-workflow.

Every change moves through recorded quality gates:

```mermaid
flowchart LR
  D["discuss"] -->|"requirement_confirmed"| P["plan"]
  P -->|"plan_approved, orchestration_ready"| E["execute"]
  E --> S["ship"]
```

---

## Prerequisites

1. Python 3.11 or later and Git.
2. Claude Code and the `gin` plugin, from the marketplace:
   ```text
   /plugin marketplace add giangdhwhtbr/gin-workflow
   /plugin install gin@gin-workflow-marketplace
   /plugin install gin-qa@gin-workflow-marketplace
   ```
   The last line is the optional [QA add-on](guides/qa.md). For Codex, Antigravity, OpenCode, or Copilot, run `install.sh`; on Windows PowerShell, see the [Windows guide](guides/windows.md) to use `install.ps1`.
3. Optional: [Beads](https://github.com/gastownhall/beads) (`bd`) 1.3.4 or later for task tracking (`brew install beads` or `npm install -g @beads/bd`, then `bd init` in your repository). Without it, tasks are local Markdown files.
4. Optional: [recommended tools](guides/recommended-tools.md) such as CodeGraph, which gives agents faster code lookup.

---

## One-time setup

Run setup inside Claude Code to configure your project:

```text
/gin:setup
```

In a team repository, only the Tech Lead runs `/gin:setup`, once, and commits `.agent-workflow/config.yaml`. Teammates follow [joining a team](guides/team.md#join-it-member) instead.

Setup asks one question at a time and generates `.agent-workflow/config.yaml`:
- Project type: stage and shape, detected from your repository.
- Rigor: setup suggests `standard` for an existing codebase (Git worktrees for parallel work and independent review) and `easy` for a new one; `strict` always uses a worktree and a review ledger.
- Verify commands: your lint, typecheck, test, build, and e2e commands (a new project is asked for its stack instead).
- Code index: for an existing codebase, an offer to run `codegraph init` when CodeGraph is installed.
- Task tracking: `markdown` (the default; local files under `.planning/tasks/`) or `beads` (needs `bd`).

Everything runs in the harness you opened.

Commit `.agent-workflow/config.yaml` to git.

---

## Feature workflow

### Discuss
```text
/gin:discuss Add an export-to-csv button on the user list
```
Claude reads the existing code, asks clarifying questions one at a time, proposes approaches, and writes a specification to `.planning/specs/<date>-<topic>-design.md` (or `docs/changes/` in SDD mode). Confirm the design to pass the `requirement_confirmed` gate.

### Plan
```text
/gin:plan export-csv-button
```
Claude breaks the confirmed spec into tracks in `.planning/plans/`, each with files, interfaces, and test-first steps. Approve the plan to pass the `plan_approved` gate. The plan stage then runs [`gin orchestrate`](reference/cli.md#gin-orchestrate), which creates an epic and the track tasks, creates the track worktrees when `project.worktree` asks for them, and passes the `orchestration_ready` gate.

### Execute
```text
/gin:execute
```
Claude claims the next ready track, writes a failing test first, implements until the tests pass, and runs an independent review in the review ledger. After approval the track closes. Repeat `/gin:execute` until all tracks are done.

Quality checks do not need a stage: `pre-commit` runs lint and typecheck, `pre-push` runs the tests (plus the build at `standard` and `strict`, and e2e at `strict`), and CI is the backstop (`gin hooks install`, see the [CLI reference](reference/cli.md#gin-hooks)).

### Ship
```text
/gin:ship
```
Claude offers four options: merge locally, push and open a pull request, keep the branch, or discard. After your approval, `gin ship merge` integrates the work, removes the worktrees, and closes the epic (`shipped`). `gin ship pr` opens the pull request, and `gin ship close` cleans up and closes the epic after it merges. With `verify.run_at: push`, `merge` and `pr` run `gin evidence run`; otherwise the git hooks and CI run the tests. Steps: [`gin ship`](reference/cli.md#gin-ship).

---

## Shortcuts

- `/gin:workflow`: detects the current state and runs the next stage.
- `/gin:quick <change>`: handles a small change (up to 5 files in one module by default) without specs or tasks.
- `/gin:progress`: shows active, ready, and blocked tasks.

---

## Starters and guides

- New project: the [greenfield starter](starters/greenfield.md).
- Legacy codebase: the [brownfield starter](starters/brownfield.md).
- Team: [team roles](roles.md).
