# Gin Workflow (gin-workflow)

A workflow plugin for **Claude Code**, **Codex CLI**, **Antigravity CLI**, **OpenCode**, and **GitHub Copilot CLI** that takes a change from requirement to merge through recorded gates: discuss → plan → execute → ship. Tasks are tracked in local Markdown files or, optionally, in Beads. Tracks get an independent review at `standard` and `strict` rigor, and nothing is merged without your approval. A `/quick` path handles small changes.

## Documentation

Read it on the [documentation site](https://giangdhwhtbr.github.io/gin-workflow/) in English or Vietnamese, or start from the [home page](docs/index.md) in this repository:

| Start here | |
|---|---|
| [Getting started](docs/getting-started.md) | one feature from idea to merge with Claude Code |
| Starters | [greenfield](docs/starters/greenfield.md), [brownfield](docs/starters/brownfield.md) |
| [Architecture](docs/concepts/architecture.md) | how the pieces fit, with flow diagrams |
| Concepts | [lifecycle and gates](docs/concepts/lifecycle.md), [state model](docs/concepts/state-model.md), [providers and routing](docs/concepts/providers.md) |
| [Team roles](docs/roles.md) | who owns what in a team, and what each role reads |
| Guides | [use cases](docs/guides/use-cases.md), [using AI effectively](docs/guides/ai-strategy.md), [working with Claude Code](docs/guides/claude-workflow.md), [customizing templates](docs/guides/customizing-templates.md), [recommended tools](docs/guides/recommended-tools.md), [Windows](docs/guides/windows.md), [rule packs](docs/guides/rules.md), [SDD living specs](docs/guides/sdd.md), [team mode](docs/guides/team.md), [team git agreement](docs/guides/git-flow.md), [agents as team members](docs/guides/agent-members.md), [workspace](docs/guides/workspace.md), [QA add-on](docs/guides/qa.md), [business analyst](docs/guides/ba.md), [upgrading](docs/guides/upgrading.md), [leaving gin](docs/guides/leaving-gin.md) |
| Reference | [skills](docs/reference/skills.md), [CLI](docs/reference/cli.md), [JSON output](docs/reference/json.md), [configuration](docs/reference/config.md), [troubleshooting](docs/reference/troubleshooting.md) |
| [Contributing](docs/contributing.md) | build, test, release |
| [Changelog](docs/changelog.md) | what changed in each release |

## Installation

### Dependencies

| Need | For | Install |
|---|---|---|
| Python 3.11 or later | the `gin` CLI | your package manager or python.org |
| git | branches, worktrees, review checkpoints | your package manager |
| [Beads](https://github.com/gastownhall/beads) (`bd`) 1.3.4 or later, optional | task tracking; without it, `/setup` offers local Markdown tasks (`providers.task_tracking: markdown`) | `brew install beads`, `npm install -g @beads/bd`, or `curl -fsSL https://raw.githubusercontent.com/gastownhall/beads/main/scripts/install.sh \| bash` |
| A harness | running the skills | Claude Code, Codex CLI, Antigravity CLI (`agy`), OpenCode, or GitHub Copilot CLI (`copilot`) |

Optional, per feature: [CodeGraph](docs/guides/recommended-tools.md#codegraph) for faster code lookup by agents; `gh` or `glab` for [team mode](docs/guides/team.md); Node with `@playwright/test` 1.49 or later for [QA end-to-end specs](docs/guides/qa.md). Install and configuration: [recommended tools](docs/guides/recommended-tools.md).

Then, in each repository, run `/gin:setup` once ([getting started](docs/getting-started.md)); if you chose Beads, run `bd init` first.

### The plugin

In Claude Code, the marketplace install is the whole install: the plugin's `bin/` directory is on the `PATH` of the Bash tool, so skills find `gin` without a launcher. Git hooks run from a terminal find `gin` through a stable shim at `~/.local/share/gin/bin/gin` that each session start refreshes. Open Claude Code once after installing ([troubleshooting](docs/reference/troubleshooting.md#gin-not-found-open-claude-code-once-or-run-gin-hooks-install)).

The other harnesses have no `bin/` on `PATH`, so `install.sh` (or `install.ps1`) links the `gin` launcher into `~/.local/bin` and adds that folder to your shell startup file (`--no-modify-path` to opt out; [fix](docs/reference/troubleshooting.md#gin-command-not-found-after-a-marketplace-install)).

Upgrading from 2.x: see [Upgrading from gin-workflow 2.x](docs/reference/troubleshooting.md#upgrading-from-gin-workflow-2x).

**Claude Code marketplace** (the Claude Code install):

```text
/plugin marketplace add giangdhwhtbr/gin-workflow
/plugin install gin@gin-workflow-marketplace
/plugin install gin-qa@gin-workflow-marketplace
```

The last line adds the [QA add-on](docs/guides/qa.md) and is optional.

**Other harnesses, with the installer** (clones this repository and runs `install.sh`):

```bash
curl -sSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/master/remote-install.sh | bash -s -- --platform all
```

`--platform claude` also installs the Claude Code skills from a clone, but writes no launcher. Use `--platform claude`, `codex`, `antigravity`, `opencode`, or `copilot` for one harness, and `--plugin all` to add every extension. On Windows use `install.ps1` ([contributing](docs/contributing.md#windows-powershell-7)).

**Codex marketplace:**

```bash
codex plugin marketplace add giangdhwhtbr/gin-workflow --ref master
codex plugin add gin@gin-workflow-marketplace
```

Antigravity has no git-based install; use the installer above. OpenCode has no plugin marketplace either; the installer writes the skill bundle to `~/.config/opencode/skills/gin`, where OpenCode discovers it automatically. In OpenCode, invoke a skill with `@<skill>` (for example `@setup` or `@workflow`); the lifecycle stages still run through the `gin` CLI. Six generic skills carry a `gin-` prefix in OpenCode (`@gin-learn`, `@gin-sdd`, `@gin-team`, `@gin-worktrees`, `@gin-debugging` and `@gin-review-response`), so generic names do not shadow OpenCode's built-ins.

GitHub Copilot CLI: `--platform copilot` builds `dist/copilot/<plugin>` and registers it with `copilot plugin install`. Copilot loads the skills and the safety hook and can be the main harness; `gin setup` detects it from `.github/agents`. The hook runs through Copilot's `bash` hook type and finds its script only after a local install ([troubleshooting](docs/reference/troubleshooting.md#gin-pathscriptssafety_checkpy-not-found-hook-skipped)).

## Extensions

gin-workflow works alone. Two add-ons install from the same clone:

| Extension | Install | Adds |
|---|---|---|
| gin-qa | `./install.sh --plugin gin-qa` | [QA cases and end-to-end specs](docs/guides/qa.md) |
| gin-ba | `./install.sh --plugin gin-ba` | [BA mockups and legacy descriptions](docs/guides/ba.md) for spec inputs |

## Quickstart

```text
/gin:setup                  once per repository
/gin <what you want>        the request goes through the stages and stops where you decide
```

On Claude Code, `/gin` is the one command you need. The stage commands (`/gin:discuss`, `/gin:plan`, `/gin:execute`, `/gin:ship`, `/gin:quick`, `/gin:progress`) still exist; see [getting started](docs/getting-started.md). To discuss several epics at once, `/gin:batch-discuss` drafts their specs together and asks one question list. Other harnesses have no `/gin` and use the stage commands; Codex writes them as `$gin:<skill>`.

## Skills

| Skill | Purpose |
|---|---|
| `setup` | configure a repository once |
| `discuss`, `plan`, `execute`, `ship` | the lifecycle stages |
| `orchestrate` | team mode only: `gin orchestrate` as a typed stage |
| `review` | independent review in the review ledger |
| `workflow`, `progress` | route to the next stage; show status |
| `quick` | small change without plan or tasks |

All skills, including the support skills and the `gin-qa` add-on: [skills reference](docs/reference/skills.md).

## License

[MIT](LICENSE).

## Credits

The `lean` rule pack's ideas come from [ponytail](https://github.com/dietrichgebert/ponytail) (MIT).

The lifecycle skills (discuss, plan, debugging, worktrees, review response) started as forks of [superpowers](https://github.com/obra/superpowers) (MIT).

The SDD layout (living specs per capability, change folders with spec deltas, archive at ship) takes its model from [OpenSpec](https://github.com/Fission-AI/OpenSpec) (MIT).

The documentation style rules come from [technical-writer](https://github.com/riekelt/technical-writer) (MIT).
