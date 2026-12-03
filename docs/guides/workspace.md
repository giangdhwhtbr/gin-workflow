# Workspace

A workspace is a parent repository that lists several child repositories in its configuration. The parent keeps the specs, plans, configuration, runtime state, and Beads; each child keeps its own code, hooks, branches, and worktrees. Use it when a product spans several repositories (services, apps, a legacy system, an automation repository) and you want one workflow over all of them without git submodules. A single-repository project needs none of this: without a `workspace` key every command behaves as before.

This page says which directory each role opens and which commands it runs at each stage. For a worked example, see the [brownfield starter](../starters/brownfield.md); for the keys, see [configuration](../reference/config.md#workspace) and the [CLI reference](../reference/cli.md#gin-workspace).

## Layout

The parent holds `docs/` and `.planning/`. Every child is a plain clone at the path the manifest gives it, and each path is listed in the parent `.gitignore`, so the parent tracks no child.

```yaml
workspace:
  repos:
    - {path: legacy/shop-portal, url: git@github.com:acme/shop-portal.git, frozen: true}
    - path: services/order-api
      url: git@github.com:acme/order-api.git
      shape: backend
      verify: {checks: {test: mvn -q test, build: mvn -q package}}
    - {path: apps/web-shop, url: git@github.com:acme/web-shop.git, shape: frontend,
       verify: {checks: {lint: npm run lint, test: npm test, build: npm run build}}}
    - {path: qa, url: git@github.com:acme/qa.git, shape: qa}
    - {path: .beads, url: git@github.com:acme/beads.git, shape: beads}
```

- `frozen: true` marks a read-only repository. It is cloned shallow and never gets hooks, tracks, or worktrees.
- `shape: qa` marks the automation repository. It is the [QA home](qa.md#the-qa-home): `gin-qa` writes `cases/`, `e2e/`, and `evidence/` into it.
- `shape: beads` at `.beads` holds the shared Beads database.
- `verify.checks` are the commands the hooks of that repository run, in that repository.

`gin workspace clone` also accepts a new, empty repository: it points `HEAD` at `default_branch`, and the first commit you push creates that branch.

```mermaid
flowchart TD
  P["Parent: config, specs, plans, runtime, beads"] --> S["services/order-api"]
  P --> A["apps/web-shop"]
  P --> Q["qa"]
  P --> L["legacy/shop-portal (frozen)"]
  P --> W[".planning/worktrees/track-id"]
  W -.->|"worktree of one child"| S
```

## Per-entry settings

Each entry's `shape`, `verify.checks`, and `rules.packs` apply inside that repository. From a child or its worktree, `gin state` reports the entry as `workspace.current`. `gin evidence run` runs the entry's checks, `gin rules` adds its packs to the parent's, and `gin setup doctor` reports on its checks and rules. The execute and worktrees skills read the shape and the test command from `workspace.current`. The keys are in [configuration](../reference/config.md#workspace) and the commands in the [CLI reference](../reference/cli.md).

## Setup once

The tech lead does this.

1. Create the parent repository with `docs/` and `.planning/`.
2. Run `/gin:setup` in the parent and answer `workspace`.
3. Register each repository with `gin workspace add <path> --url <url>` (setup asks for them, and the flags are in the [CLI reference](../reference/cli.md#gin-workspace)).
4. Run `gin workspace clone --all`. It installs the verify hooks of entries that have checks and, in team mode, the commit-msg hook.
5. In team mode, run `/gin:team-setup` and define one area per repository, for example `services/order-api/**` with lead `be_lead`. Then run `gin team init --all-repos` and commit and open a pull request in each child.
6. Run `gin setup doctor`. Its `workspace:` actions name a missing clone, a `frontend`, `backend`, or `qa` repository with no checks, a cloned repository with `verify.checks` whose hook is missing, stale, or occupied, a path missing from `.gitignore`, or a path that is still a git submodule. A hook owned by another tool (husky, lefthook) stays as it is: add `gin="$HOME/.local/share/gin/bin/gin"; [ -x "$gin" ] || gin=gin; exec "$gin" hooks run <hook> "$@"` to the file the action names, and `gin` runs after it.

Run `/gin:setup` only in the parent, never in a child.

## Onboarding

Every engineer does this.

1. Clone the parent.
2. Run `gin workspace clone <path>` for the repositories you work on. A backend engineer clones one or two services; the frozen legacy only when they need to read it.
3. Open the IDE on the directory the work needs. For a track, that is its worktree `<parent>/.planning/worktrees/<track-id>`. In team mode `<track-id>` is `<epic>-<lane>`, the lane worktree. For setup, roadmap, discuss, plan, orchestrate, and ship, it is the parent. For `/gin:quick` in a child, for QA, and for a repository that another track reads, it is that child's main checkout.

The clone installs the verify hooks of entries that have checks and, in team mode, the commit-msg hook. Beyond the parent, each role clones:

- A developer: the children they work on.
- QA: the `shape: qa` entry.
- A PM: nothing more, or `.beads` when the workspace has a `shape: beads` entry.
- A BA: what the PM clones, plus the frozen legacy entries that tech-doc, capture, and explain read.

## PM and BA

Open: the parent checkout. Everything happens there; `/gin:roadmap` creates its own `roadmap/<topic>` branch.

| Stage | Command |
|---|---|
| Roadmap and milestones | `/gin:roadmap`, `/gin:roadmap --milestone` |
| Requirements | `/gin:discuss` |
| Documenting the current system | `/gin:tech-doc` (reads `legacy/shop-portal` when it is present; otherwise it prints `gin workspace clone <path>`) |
| Spec review | the review of the spec pull request |
| Progress | `/gin:progress` |
| Questions during build | answer `[gin question]` comments; see [during the build](ba.md#during-the-build) |
| Acceptance | `[gin accept]` per epic |

Who runs discuss for which kind of epic is in [who owns what](../roles.md#who-owns-what).

Specs and plans are committed to the parent. Requirements and their REQ-IDs live only in the parent's specs; children reference them in tests, and `gin specs trace` scans every cloned child ([REQ-IDs](sdd.md#requirements)). From a linked worktree of the parent, a child that is not cloned there is read from the parent's main checkout. `gin specs trace --change <change> --ref <repo>=<branch>` reads an unmerged lane branch of that child.

## Tech lead

Open: the parent for setup, plan, orchestrate, and ship.

| Stage | Command |
|---|---|
| Plan | `/gin:plan` writes tracks that each carry `Repo: <path>`; `gin record plan-approved` refuses a track whose `Repo:` is unknown, frozen, or the beads repository, or whose files lie outside it. A track with `Repo: .` or no `Repo:` belongs to the parent and is refused only for a file inside a child. A track may also carry `Reads: <paths>`, the repositories it reads and never edits. `gin team check-plan` and `gin record plan-approved` refuse a path that is not in `workspace.repos`, the beads entry, or the track's own `Repo:`. A `frozen` repository is accepted, and whether it is cloned is not checked there |
| Orchestrate | `gin orchestrate` (`/gin:orchestrate` in team mode) creates each child track's worktree at `.planning/worktrees/<bead>` in the checkout the command runs in, whatever `project.worktree` says; a missing clone stops with the exact `gin workspace clone <path>` command. It puts `Reads: <paths>` in the track bead and, outside team mode, stops the same way when a `Reads:` repository is not cloned. In [team mode](team.md) it creates no child branch or worktree and pushes the parent's `feat/<topic>`; each member's `gin team claim` creates the worktree of their lane |
| Ship | `/gin:ship` from the parent integrates one repository at a time, the parent last (in team mode, each lane and the parent's `feat/<topic>` go through pull requests, then an area lead runs `gin team complete <epic>`); `gin ship close` takes `--evidence <repo>:<merge commit>` once per child and `--evidence parent:<merge commit>` ([steps](../reference/cli.md#repositories-of-a-workspace)); `team check --gate ship` and `record shipped` accept a child's pull request, and `team check --gate ship` compares it with the HEAD of the child checkout or track worktree you run it from, else the child's main checkout; `gin team deps` finds a child's track pull request in the repository its `Repo:` names; the parent's integration carries the archive into the living spec, and by team convention the BA reviews that diff |

For a standalone bead in team mode with a `ship` policy, repeat `gin record shipped --evidence <pull request URL>`, one per repository: gin checks each pull request and records them together. Without a `ship` policy the evidence is free text, such as one merge commit per repository, and gin does not check it. An epic is shipped when its parent bead is closed after the human-confirmed merges.

## Backend and frontend engineers

Open: `<parent>/.planning/worktrees/<track-id>`. In team mode `<track-id>` is `<epic>-<lane>`, the lane worktree. It is a worktree of one service or one app, nothing else.

| Stage | Command |
|---|---|
| Find a track | `gin task` or `/gin:progress` from anywhere in the workspace lists ready tracks; the worktree of a track is `<parent>/.planning/worktrees/<track-id>` (`<epic>-<lane>` in team mode) |
| Implement | `/gin:execute` in the worktree; commit and push to that repository. In team mode, run `gin team claim <bead>` from a parent checkout (or a worktree of it) on `feat/<topic>`; it creates the lane worktree `.planning/worktrees/<epic>-<lane>` |
| Review | `/gin:review` in the worktree. With the review ledger on, it is written to the parent's `.planning/reviews/<bead>/`; in team mode, `git pull --rebase` before and a commit and push of that folder after each ledger session (a convention of the `team` skill) |
| Small change | `/gin:quick` inside the child; it commits on a branch of the child and runs that child's checks |

Read the spec and plan from the parent path the bead links. A track edits nothing in the parent except its review ledger when that is on. Hooks in the child run that repository's `verify.checks` only.

### Reading another repository

A track that needs to read a repository it does not edit names it in `Reads:` in the plan. When you run `/gin:execute`, the skill has the agent take each named repository's row from `gin workspace status --json`. If a repository is not cloned on this machine, the agent stops with `gin workspace clone <path>`. Otherwise the developer receives that row's `checkout`, `branch`, and `commit` as read-only context.

The checkout is read as it is. No gin command switches or pulls it, and the developer is told not to; pull it yourself when the track needs a newer state. Read-only is an instruction to the developer: gin does not block a write to it. A harness that limits reads to its working directory asks for access to the path.

## Running a track's dependencies

gin has no command and no configuration for services, a database, compose, or environments, and it starts nothing. These are team conventions:

- Each repository documents its own run command.
- The combination of services and a database runs with the team's own tool: a compose file in the parent, or the host's preview environment for a pull request.
- The plan track names the commands it needs as its validation commands.

## QA

Open: the `qa` child, the QA home. Config, specs, and Beads stay in the parent; gin-qa reads them through `gin specs reqs`. If the child is not cloned, run `gin workspace clone <path>`.

To test a track, check out its branch in each child under test. Start the combination with the team's tool, or use the preview environment, as in [running a track's dependencies](#running-a-tracks-dependencies). In a workspace, `run.json` of `gin-qa e2e run` and `gin-qa tests run` records `checkouts`: the checkout state of the machine that ran the tests, not what a preview environment deployed. The fields are in the [CLI reference](../reference/cli.md#gin-qa-cases-export-and-gin-qa-e2e-run). By convention, a tester who tests a preview environment names each repository's pull request URL in the approval comment.

| Stage | Command |
|---|---|
| Setup | `/gin-qa:setup` once |
| Test cases | `/gin-qa:cases` |
| Automated tests | `/gin-qa:tests` |
| End-to-end | `/gin-qa:e2e`, `/gin-qa:run` |
| Report | `/gin-qa:report` |

## Contract

The spec of a capability's epic is its API contract. The business part is frozen at `requirement_confirmed`. In [team mode](team.md), when the discuss runner has no technical role, `/gin:discuss` writes each contract detail (path, method, fields, error codes) as `- TQ-<n>:` under `## Open Technical Questions`. `/gin:plan` answers each with a `Decision:` line, and `plan_approved` freezes those details; the lead of each area the plan touches approves the plan (`plan_approved: area_lead`), so the providing and the consuming area both approve them. Otherwise the runner settles the contract details in discuss, and `requirement_confirmed` freezes them with the rest of the spec. When the contract uses an OpenAPI file, the file lives in the parent repository and the spec links it. The service track and the app track of the epic read the same spec; the app track generates its mocks from it. A contract change after plan approval goes back through `/discuss`, so the spec, the plan, and both tracks change together. The roadmap adds one `<capability> integration` epic per capability, blocked by the build epics, for the day the flag turns on.

## Shared packages

A shared package is a `shape: library` entry of `workspace.repos`. A change to it is a track in that repository, inside the capability epic that needs it. Each app that adopts the change does so in its own track, which depends on the library track (`gin task dep add <blocked> <blocker>`). Publishing the package and bumping its version in the apps follow the team's release practice, a convention gin does not enforce. gin pins no child versions; see [Limits](#limits).

## Commands

| Command | Does |
|---|---|
| `gin workspace clone [PATH ...\|--all]` | Clones the named entries or all of them at their manifest paths; a frozen entry is cloned shallow; adds each path to the parent `.gitignore`; entries already present are reported as `present` |
| `gin workspace status` | Prints one line per entry: path, present or missing, branch, clean or dirty, frozen. Add `--json` for scripts |
| `gin hooks install --all-repos` | Installs the hooks in every cloned repository except frozen and beads entries; an occupied hook is kept and the file to chain into is named; a missing hooks directory is reported |
| `gin hooks status --all-repos` | Prints the hook states and check names of every cloned repository that has `verify.checks`, except frozen and beads entries, as JSON; exits 1 when one is not ok |
| `gin worktree create --repository <repo> <track-id> <branch> [base]` | Creates the track worktree of one child under the parent `.planning/worktrees/` |
| `gin worktree cleanup --repository <repo> <track-id>` | Removes it |
| `gin state --format json` | The `workspace` key is `null` outside a workspace; otherwise it holds `root`, `current_repo`, `current` (the entry you run from, or `null` in the parent), and `repos[]` with `path`, `shape`, `frozen`, `present`, and `branch` |

All of them run from anywhere inside the workspace, including a child. `gin state` inside a child prints the same gates and epic as in the parent. See the [CLI reference](../reference/cli.md#gin-workspace).

## Limits

- A capability epic has at least one track in each repository it changes, and a track never spans two repositories; one repository may hold several tracks of the epic. QA work for the capability is one or more tracks in the `shape: qa` repository inside the same epic, not a separate epic.
- `project.packages` is ignored for workspace entries.
- There is no version pinning: the parent does not record which commit of a child it expects.
- A child cloned outside its manifest path, or a repository not in the manifest, is standalone. `gin` treats it as an ordinary repository and `gin workspace status` shows the entry as missing.
