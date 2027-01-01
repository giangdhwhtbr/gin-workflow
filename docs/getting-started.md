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
   A member of a team repository runs one bootstrap script instead of the steps above: `gin-team.ps1` in PowerShell on Windows, or `gin-team.sh` in WSL Ubuntu. It installs Python, Git, `bd`, the host CLI, Claude Code, and the plugin. See [Join it (member)](guides/team.md#join-it-member), then run `/gin:team-setup`. The lead of a team runs `gin team init`, which also writes `.claude/settings.json`.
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

Type `/gin` followed by what you want, and Claude takes the request through the stages:

```text
/gin Add an export-to-csv button on the user list
```

Claude stops only where a person decides. You make three decisions: confirm the specification, approve the plan, and choose how to ship.

1. Discuss: Claude reads the existing code, asks clarifying questions one at a time, and writes a specification to `.planning/specs/<date>-<topic>-design.md` (or `docs/changes/` in SDD mode). Your confirmation passes the `requirement_confirmed` gate.
2. Plan: a subagent drafts the tracks in `.planning/plans/` in a fresh context, and Claude shows you the track summary. Your approval passes the `plan_approved` gate, and [`gin orchestrate`](reference/cli.md#gin-orchestrate) then creates the epic and the track tasks.
3. Execute: Claude runs the ready tracks, each test first and independently reviewed.
4. Ship: Claude offers four options: merge locally, push and open a pull request, keep the branch, or discard. See [`gin ship`](reference/cli.md#gin-ship) for what each one runs.

By default `/gin` goes on into execution right after orchestration. To stop there and review first, set `project.auto_execute: false` ([configuration](reference/config.md)).

Quality checks do not need a stage: `pre-commit` runs lint and typecheck, `pre-push` runs the tests (plus the build at `standard` and `strict`, and e2e at `strict`), and CI is the backstop (`gin hooks install`, see the [CLI reference](reference/cli.md#gin-hooks)).

When `/gin` stops, its last line is `Next: /clear, then /gin`. Clear the session and type `/gin` to go on with a fresh context.

---

## Use cases

### A new feature

Type `/gin <request>`, as in the previous section. Claude sizes the request first and picks the path.

### A small change

Type the same `/gin <request>`. When the change is small enough, Claude hands it to `quick`, which implements and verifies it without a spec or tasks (by default up to 5 files in one module). A change that is too large for `quick` goes to discuss instead.

### Continuing after a break

Type `/gin` alone to continue the workflow of the current session, or `/gin <id>` to pick up an epic or workflow by its id. A bead that is not an epic is refused, and the answer names `/gin:execute <id>`.

### A team member at a pull request gate

In team mode, a spec or plan pull request ends the run with its URL. After it merges, type `/gin <url>`. Claude checks the pull request and records the gate. See [team mode](guides/team.md).

---

## Stage commands

Each stage is also a command of its own, and each does one stage and stops.

- `/gin:discuss <request>`: clarify the requirement and write the spec.
- `/gin:plan <topic>`: turn the confirmed spec into tracks and approve them.
- `/gin:execute`: run the ready tracks; with a bead id, run that one.
- `/gin:ship`: merge, open a pull request, keep, or discard.
- `/gin:quick <change>`: make a small change without a spec or tasks.
- `/gin:workflow`: read the state and run the next stage.
- `/gin:progress`: show active, ready, and blocked tasks.

---

## Starters and guides

- New project: the [greenfield starter](starters/greenfield.md).
- Legacy codebase: the [brownfield starter](starters/brownfield.md).
- Team: [team roles](roles.md).
