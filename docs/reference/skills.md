# Skills reference

Most skills are slash commands: `/gin:<name>` (Claude Code) or the harness equivalent, `/gin-qa:<name>` for the QA add-on, `/gin-ba:<name>` for the BA add-on. On Claude Code, the supporting skills of a stage are not in the `/` menu, and the setup and one-off skills run only when you type them. Other harnesses are unchanged. In OpenCode, invoke a skill by id with `@<name>` (for example `@plan`; `learn` is `@gin-learn`, as for the other six generic skills, see [Troubleshooting](troubleshooting.md#opencode-does-not-show-the-gin-skills)); the lifecycle stages still run through the `gin` CLI. In GitHub Copilot CLI the skills register under their plain names (`setup`, `workflow`, `plan`, ...), as `copilot skill list` shows.

## gin: lifecycle stages

Run these in order for a feature. `workflow` picks the next one for you.

| Skill | Purpose | Ends with |
|---|---|---|
| `discuss` | Clarify a requirement into a confirmed design spec before any planning, tasks, or code. A change that goes through `quick` skips it | `requirement_confirmed` |
| `plan` | Turn the confirmed spec into an implementation plan with routed tracks | `plan_approved`, then `orchestration_ready` outside team mode |
| `orchestrate` | Team mode only: run `gin orchestrate` to mirror the plan into Beads tracks, resolve provider routes, and prepare an isolated workspace. Outside team mode `plan` runs it | `orchestration_ready` |
| `execute` | Implement and validate ready tracks: all unattended ones in a workflow run on Claude Code, or one track in a native subagent or in the session | track closed |
| `review` | Review a finished track, a major feature, or a branch, by an independent reviewer or a self check chosen by risk, with a `spec` and a `code` verdict and an optional review ledger. Only `CRITICAL` and `IMPORTANT` findings block | approved review |
| `ship` | Run `gin ship check`, offer merge, PR, keep, or discard, and run the chosen `gin ship` command; after a pull request merges, `gin ship close` closes out ([steps](cli.md#gin-ship)) | `shipped` |

## gin: entry points and status

| Skill | Purpose |
|---|---|
| `gin` | Start or continue a workflow from one command: size a new request, invoke each stage, and stop where a person decides (Claude Code only) |
| `workflow` | Route the current state to exactly one lifecycle stage, or diagnose a held workflow |
| `quick` | Small, low-risk change without plan or beads: confirm, implement, verify per rigor, report. In team mode, started on the base branch, it pushes `quick/<slug>`, opens a pull request with the covering cases and the ship approval line, and records a `[gin quick]` comment on an epic or the active milestone |
| `progress` | Report task status, blockers, open waivers, and next ready work without changing anything; for a milestone it lists the epics with `task list --parent <milestone-id>` |
| `schedule` | Queue open work an agent can finish alone and run it unattended in the same session on Claude Code, with a `/goal` printed to resume ([commands](cli.md#gin-schedule)) |
| `batch-discuss` | Draft the specs of several epics in one run, ask their open questions in one list, and record `requirement_confirmed` for the epics you approve; needs Beads, the legacy layout, and no team mode ([commands](cli.md#gin-batch)) |
| `batch-plan` | Draft the plans of several epics with a confirmed spec in one run, ask their open questions in one list, record `plan_approved` for the plans you approve, and orchestrate each one; same needs as `batch-discuss` ([commands](cli.md#gin-batch)) |
| `setup` | First-time repository configuration and requested setup maintenance |

## gin: supporting skills

Stages load these when needed. On Claude Code they are not in the `/` menu, so you do not invoke them yourself. `learn` is the exception and stays in the menu.

| Skill | Purpose |
|---|---|
| `debugging` | Find the root cause of a bug, test failure, or build failure met in a stage or track before fixing it |
| `review-response` | Handle review findings: verify each, then fix, dispute, defer, or clarify it (in the ledger when it is on) |
| `worktrees` | Detect or create an isolated git worktree and, with `run_at: track`, check a clean test baseline |
| `sdd` | Stage rules for `artifacts.layout: sdd`: change folders, REQ-IDs, trace, spec review, archive ([guide](../guides/sdd.md)) |
| `qa-track` | Rules for a track routed to the `qa` provider role: the matching gin-qa skill, gin-qa validation, and the commit. Its `session.md` holds the QA checks that ship, review, `progress`, and `quick` read |
| `team` | Stage rules for team mode: identity, PR-proven gates, areas and owners, claims, Beads sync ([guide](../guides/team.md)) |
| `learn` | Capture durable decisions and lessons, and reconcile project knowledge at ship |

## gin: setup and maintenance

On Claude Code these run only when you type them, and Claude does not start them on its own. The same holds for `schedule` in the entry points table, and for `explain` and `tech-doc` in the documentation table.

| Skill | Purpose |
|---|---|
| `team-setup` | Set up or join team mode: members, roles, areas, approvals, conventions, hooks, shared Beads |
| `migrate-specs` | Move a legacy `.planning` specs and plans layout into the SDD `docs/` layout |
| `beads-migration` | Move a repository's `.beads` directory into `~/gin-beads/<name>` and symlink it back |
| `roadmap` | Turn the tech-doc set or a product brief into a confirmed roadmap and dependent Beads epics, with a project deadline and story points per epic, scored by the AI and converted to working days from the measured pace. Re-runs reconcile both. It proposes the team's way of working (Foundation, Spec cadence, Build, Integration, Quality, Load) for the PM to confirm, rates each epic's complexity, and reports the `gin milestone list` forecast. The file has a `## Summary` table, `Features:` and `Legacy:` per epic, and a `## Legacy coverage` table when `13-CAPABILITIES.md` exists; with the SDD layout each epic carries `Capabilities:`. A plain run proposes the milestone plan and the `Outcome:` and `Demo:` of each milestone. `--milestone <id>` plans one dated milestone with its own lanes, a `Spec ready by:` date, and an integration point. |
| `allocate` | Propose, assign, and create prep tasks (`capture`, `mockup`, `spike`, `question`, `other`) under roadmap epics before discuss, for one epic or a milestone (`--milestone <id>`); the lead confirms one table first, and a re-run proposes only differences |
| `retro` | Record one member's retro on an open milestone as a `[gin retro]` comment on the milestone bead: the member sees their epics with estimates and actual days, answers what went well, what slowed the work, and what to change, and confirms the text; a re-run adds a comment and the newest one counts. A milestone is `active` once `gin milestone kickstart` has set its kickoff and that date has come; until then the skill asks which milestone. |
| `milestone-close` | Close a milestone in one guided run: summary of delivered and open epics, estimates, Outcome and Demo, and retros; team-level metrics (completion, estimate accuracy, capacity used, velocity, say/do, days per point) compared with the previous closed milestone; every open epic moves to the next milestone (by start date) with a reason from the retros or asked, and a decision; after confirmation it writes a `[gin close]` comment, closes the milestone, writes `Result:` and way-of-working changes to the roadmap file and lessons to knowledge records, and sets new estimates. A milestone is `active` once `gin milestone kickstart` has set its kickoff and that date has come; until then the skill asks which milestone. |

## gin: documentation

| Skill | Purpose |
|---|---|
| `write-doc` | Write or update a standalone document (README, runbook or guide, ADR, changelog) from its template, and check it with `gin docs check` |
| `tech-doc` | Write technical documentation (features, API, stack, architecture, conventions, testing, a glossary of non-English business terms, a database document `12-DATABASE.md` when the scope has a datastore, and a capability catalog `13-CAPABILITIES.md`) from repository evidence, or reground existing pages against the code, on request only |
| `explain` | Write one interactive HTML page that explains an SDD capability or an active change: a short narrative, then its requirements, stories, diagrams, and dated asset folders; with `--legacy`, the legacy code of a capability in frozen workspace apps ([guide](../guides/sdd.md#explaining-a-capability)) |

## gin-qa (optional add-on)

See [QA](../guides/qa.md).

| Skill | Purpose |
|---|---|
| `cases` | Write or update test cases from specs, one file per case under `cases/<capability>/` of the [QA home](../guides/qa.md#the-qa-home), traced to REQ-IDs |
| `e2e` | Write, run, and check Playwright specs for `e2e` cases by exploring the running application |
| `parity` | Prove a rebuilt capability behaves like the legacy one by running both on the same inputs, comparing the outputs, and reading the verdict |
| `report` | Write an offline HTML report of the test cases, with charts, filters, and per-step e2e screenshots |
| `run` | Walk the manual cases of a capability with a tester, record each result, and file a bug bead linked to the case's epic for each failure |
| `setup` | Set up QA in a repository from one interview: the guidelines, `README.md` in the QA home, and a project QA skill (`gin-qa-setup` in OpenCode) |
| `tests` | Write, run, and check tests of declared automated types other than e2e (`api`, `unit`, ...) in the project's own test framework |

Where the harness has subagents, `e2e` gives each case to the add-on's `e2e-tester` agent at the middle model and `low` effort.

## gin-ba (optional add-on)

Skills for the BA's inputs to a capability, written into its dated asset folders with the SDD layout, and `deliver` for the customer build. None has a CLI of its own. See [BA](../guides/ba.md).

| Skill | Purpose |
|---|---|
| `capture` | Describe an existing feature from screenshots under `assets/<date>/legacy/`: per-screen fields, rules, and open questions in `description.md` |
| `mockup` | Build a self-contained interactive HTML mockup at `assets/<date>/mockup/index.html`, one section per screen, revised until the BA confirms |
| `deliver` | Build the customer delivery from the living specs with `gin specs delivery`: draft translations, screenshot annotations, links, and diagrams, let the BA approve them, then render the page and decks |

`capture` and `mockup` set `Confirmed: <date>` in `description.md` only after the BA confirms; SDD discuss cites only confirmed folders. `deliver` writes no asset folder: it approves an item only on the BA's explicit word and never edits a spec or commits.

## Prompt templates

Copy a prompt, replace the placeholders in angle brackets, and run it in your harness. The examples use the seven-person `shop-portal` team of the [brownfield starter](../starters/brownfield.md#the-scenario), which defines the members, areas, and approvals.

The tracks of the migration epic depend on each other as follows. After the BA confirms the spec, QA cases, the backend API, and the frontend with mocks run in parallel.

```mermaid
flowchart LR
  A["BA discuss"] --> B["QA cases"]
  A --> C["BE API"]
  A --> D["FE with mocks"]
  C --> E["FE integration"]
  D --> E
  C --> F["Legacy router"]
  B --> G["QA E2E and report"]
  E --> G
  F --> G
```

Which model and effort each stage needs is in [Using AI effectively](../guides/ai-strategy.md#model-and-effort-by-stage).

### Setup and team

`setup` (Tech Lead, once):

```text
/gin:setup
Stage: brownfield. Shape: fullstack. Workspace: yes.
Repositories: legacy/shop-portal (Struts, frozen), services/order-api and services/catalog-api (Spring Boot, Maven), apps/web-shop and apps/web-admin (React, npm), qa (automation), .beads (shared Beads database).
```

`team-setup` as lead:

```text
/gin:team-setup
Host: github. Commit convention: conventional.
Members: lan@example.com pm; an@example.com ba; binh@example.com be_lead; em@example.com and dung@example.com be_dev; hoa@example.com fe_lead and fe_dev; chi@example.com qe.
Areas: legacy legacy/shop-portal/** (read-only), api services/** led by be_lead, web apps/** led by fe_lead, qa qa/** led by be_lead.
Approvals: requirement_confirmed {all: [ba], any: [be_lead, fe_lead]}, plan_approved area_lead, ship {all: [qe], any: [be_lead, fe_lead]}, roadmap [pm, be_lead].
Permissions: milestone [pm].
```

`team-setup` as member:

```text
/gin:team-setup
I am a member. My git email is <email>.
```

### Documentation and roadmap

`tech-doc`:

```text
/gin:tech-doc whole repository
Entry points: web.xml and the Struts config. Database: Oracle. First modules to replace: catalog, cart, checkout.
```

`roadmap` (Lan, on a Premium seat):

```text
/gin:roadmap Goal: replace the catalog, cart and checkout JSP flows with the Spring Boot REST API and the React SPA.
Deadline: 2027-05-28.
Constraints: the Oracle schema stays; no downtime; each module cuts over behind the facade.
Non-goals: reporting screens.
```

`roadmap --milestone`, after creating the milestone:

```bash
gin milestone create "M1 Catalog read path" --start 2026-11-10 --end 2026-11-28 --lanes 3
```

```text
/gin:roadmap --milestone <milestone-id>
Milestone goal: customers browse the catalog on the new API behind the facade.
Leave out: the cart and checkout epics.
```

### Spec, plan, and execution

`discuss` (An):

```text
/gin:discuss <epic-id>
Replace the catalog JSP flow. Describe the legacy edge cases and validation rules, and state what is out of scope.
```

`plan` (Binh, on a Premium seat):

```text
/gin:plan
Split the epic into single-area tracks, each with Area, Owner, Provider role, Model, Effort, and Files.
Track 1: Area qa, Repo qa, Owner chi@example.com, Provider role general, Files: Create cases/catalog/**. Cases for the catalog capability, one file per case.
Track 2: Area api, Repo services/catalog-api, Owner em@example.com, Provider role backend, Files: Create src/... Spring Boot API, facade, and parity tests.
Track 3: Area web, Repo apps/web-shop, Owner hoa@example.com, Provider role frontend, Files: Create src/... React UI against contract mocks.
Track 4: Area web, Repo apps/web-shop, Owner hoa@example.com, Dependencies: Track 2, Track 3, Files: Modify src/... Replace the mocks with real API calls.
Track 5: Area api, Repo services/order-api, Owner binh@example.com, Dependencies: Track 2, Files: Modify src/... Router cutover to the facade, opus and high.
Track 6: Area qa, Repo qa, Owner chi@example.com, Dependencies: Track 1, Track 4, Track 5, Provider role general, Files: Create e2e/catalog/... API tests, E2E, manual runs, and the HTML report.
Answer each TQ-<n> with the endpoint contract.
Bounded tracks run at sonnet and medium or haiku and low. Check the plan with gin team check-plan.
```

`orchestrate`:

```text
/gin:orchestrate
Create one track bead per track, including the QA tracks. Members claim a lane with gin team claim.
```

`execute`:

```text
/gin:execute
/gin:execute <track-bead-id>
Work test-first inside the track's Files. Stop and tell me if a change would leave the track's area.
```

### QA

`/gin-qa:setup` (Chi, once):

```text
/gin-qa:setup
Case types: api, e2e, manual. The api type runs with <test command>. Bugs go to the epic as bug beads.
```

`/gin-qa:cases`:

```text
/gin-qa:cases catalog
Cover every requirement of the catalog spec and the legacy behaviors the new API must match.
```

`/gin-qa:tests`:

```text
/gin-qa:tests catalog --type api
```

`/gin-qa:parity`:

```text
/gin-qa:parity catalog
```

`/gin-qa:run` (files a bug bead with `gin-qa cases bug` for each failed manual case):

```text
/gin-qa:run catalog
```

`/gin-qa:e2e`:

```text
/gin-qa:e2e catalog
Base URL: <url>. Accounts come from environment variables <names>. Flows: browse, search, open a product.
```

`/gin-qa:report` (writes the HTML report):

```text
/gin-qa:report catalog
```

### Close and review

`ship`:

```text
/gin:ship
Epic: <epic-id>. Open a pull request; do not merge yet.
```

```text
/gin:ship <id-1> <id-2>
```
