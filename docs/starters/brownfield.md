# Brownfield: from a legacy JSP monolith to milestone delivery

This page follows one team from "we inherited a legacy system" to the first milestone shipped and the next one planned. Each stage lists who runs it, the prompt to paste, what to put in the prompt, what you get, the gate or approval, and the mistakes to avoid.

In an existing codebase the code is often the only specification, so preventing regressions comes first. The modernization strategy here (strangler fig, parity tests, data migration) is a convention your team follows. gin-workflow enforces only track areas (`team.areas`) and the requirement hashes that `gin-qa` test cases pin.

## The scenario

`shop-portal` is a Java 8 JSP and Struts monolith on Oracle. The team replaces it behind a facade with a Spring Boot REST API and a React SPA, under one parent repository (a workspace):

| Directory | Content |
|---|---|
| `legacy/shop-portal/` | the Struts application, a `frozen` read-only repository |
| `services/order-api/` | the Spring Boot order API and the facade |
| `services/catalog-api/` | the Spring Boot catalog API |
| `apps/web-shop/` | the React SPA for customers |
| `apps/web-admin/` | the React SPA for administrators |
| `qa/` | the automation repository: test cases, end-to-end specs, evidence |
| `.beads/` | the shared Beads database |

The team has seven people. Lan and Binh hold the two Claude Team Premium seats, so they take the work that needs the strongest model: the roadmap and milestones, the plan, reviews, and the hardest migration track. An, Em, Dung, Hoa, and Chi hold the five Standard seats and take bounded tracks. Seat allocation is a team choice, not a setting.

| Person | Role | Reads | Does |
|---|---|---|---|
| Lan | `pm` | [PM](../roles.md#pm) | Roadmap, milestones |
| An | `ba` | [BA](../roles.md#ba) | Specs and user stories |
| Binh | `be_lead` | [Tech lead](../roles.md#tech-lead) | Setup, plan, orchestrate, ship, cutover |
| Em | `be_dev` | [Developer](../roles.md#developer) | API work |
| Dung | `be_dev` | [Developer](../roles.md#developer) | API work |
| Hoa | `fe_lead`, `fe_dev` | [Frontend lead](../roles.md#who-owns-what) | React SPA work |
| Chi | `qe` | [Tester](../roles.md#tester) | Test cases, E2E |

The `team:` block in `.agent-workflow/config.yaml` (written by `/gin:team-setup`):

```yaml
team:
  host: github
  commit_convention: conventional
  members:
    lan@example.com: {roles: [pm], login: lan-pm}
    an@example.com: {roles: [ba], login: an-ba}
    binh@example.com: {roles: [be_lead], login: binh-dev}
    em@example.com: {roles: [be_dev], login: em-dev}
    dung@example.com: {roles: [be_dev], login: dung-dev}
    hoa@example.com: {roles: [fe_lead, fe_dev], login: hoa-dev}
    chi@example.com: {roles: [qe], login: chi-qe}
  areas:
    legacy: {paths: ["legacy/shop-portal/**"], lead: be_lead, roles: [be_dev]}  # read-only: for tech-doc reading, no track targets it
    api: {paths: ["services/**"], lead: be_lead, roles: [be_dev]}
    web: {paths: ["apps/**"], lead: fe_lead, roles: [fe_dev]}
    qa: {paths: ["qa/**"], lead: be_lead, roles: [qe]}
  approvals:
    requirement_confirmed: host
    plan_approved: host
    ship: host
    roadmap: host
  permissions: {milestone: [pm]}
```

The areas do not overlap, so every plan track stays inside one of them. Every gate is `host`: a merged pull request is the proof, no approver is checked, and the host's branch protection enforces the approvals ([approval policies](../guides/team.md#approval-policies)). The lead turns on required reviews, code owners, and required status checks on the base branch. A team that wants roles checked can list them instead, per gate and per [epic kind](../guides/team.md#policy-per-epic-kind). Any member may waive a `host` gate that is waivable. Only Lan, the one `pm`, may run `gin milestone` writes.

## The flow at a glance

```mermaid
flowchart LR
  R["Repository<br/>Tech Lead"] --> A["Setup<br/>Tech Lead"]
  A --> B["tech-doc<br/>Tech Lead"]
  B --> C["roadmap<br/>PM"]
  C --> D["Milestone<br/>PM"]
  D --> CA["capture + mockup<br/>BA"] --> E["discuss epic<br/>BA"]
  E --> F["plan + orchestrate<br/>Tech Lead"]
  F --> G["Test cases<br/>QE"]
  G --> H["execute<br/>Dev"]
  H --> I["e2e<br/>QE"]
  I --> J["ship<br/>Tech Lead"]
  J --> K["review + spill-over<br/>PM"]
  K -->|"next milestone"| D
```

## Repository and workspace setup

**Who:** Tech Lead, once.

**Where:** the parent repository, which holds `docs/` and `.planning/`. Its siblings are plain clones under it, not submodules.

**Prompt**
```text
/gin:setup
Repositories: legacy/shop-portal (Struts, frozen), services/order-api and services/catalog-api (Spring Boot, Maven), apps/web-shop and apps/web-admin (React, npm), qa (automation), .beads (shared Beads database).
Checks: mvn -q test and mvn -q package for the services; npm run lint, npm test and npm run build for the apps.
```
Answer `stage: brownfield`, `shape: fullstack`, and `workspace` for the repository layout. Then set `artifacts.layout: sdd`. Setup asks for each repository and records it with `gin workspace add` (run it yourself to add one later), so `.agent-workflow/config.yaml` ends up with `workspace.repos` like this:

```yaml
artifacts:
  layout: sdd
  test_globs: ["**/src/test/**", "**/test_*.py", "**/*_test.py", "**/*.test.*", "**/*.spec.*", "tests/**", "__tests__/**"]
workspace:
  repos:
    - {path: legacy/shop-portal, url: git@github.com:acme/shop-portal.git, frozen: true}
    - path: services/order-api
      url: git@github.com:acme/order-api.git
      shape: backend
      verify: {checks: {test: mvn -q test, build: mvn -q package}}
    - path: services/catalog-api
      url: git@github.com:acme/catalog-api.git
      shape: backend
      verify: {checks: {test: mvn -q test, build: mvn -q package}}
    - {path: apps/web-shop, url: git@github.com:acme/web-shop.git, shape: frontend,
       verify: {checks: {lint: npm run lint, test: npm test, build: npm run build}}}
    - {path: apps/web-admin, url: git@github.com:acme/web-admin.git, shape: frontend,
       verify: {checks: {lint: npm run lint, test: npm test, build: npm run build}}}
    - {path: qa, url: git@github.com:acme/qa.git, shape: qa}
    - {path: .beads, url: git@github.com:acme/beads.git, shape: beads}
```

The `test_globs` list is the default globs plus the Maven test tree, because a configured list replaces the defaults. This lets `gin specs trace` find the services' tests.

Then clone everything; the clone installs the hooks in each repository:

```bash
gin workspace clone --all
gin setup doctor
```

Put in the prompt: the six repositories above with the stack of each (Maven for the services, npm for the apps), and the shared Beads repository.

`legacy/shop-portal` is `frozen`: it is cloned shallow, read for the survey and the parity tests, and never gets hooks, tracks, or worktrees. `.beads` is the entry that holds the shared Beads database. `qa` is the automation repository, so it is the [QA home](../guides/qa.md#the-qa-home) and `gin-qa` keeps writing `cases/`, `e2e/`, and `evidence/` into it. Every path is added to the parent `.gitignore`, so the parent tracks no child. Each engineer clones only the repositories they work on; see the [workspace guide](../guides/workspace.md).

The alternative is one repository with the legacy code as a git subtree:

```bash
git subtree add --prefix=legacy git@github.com:acme/shop-portal.git main
mkdir -p services/api apps/web qa
```

In that variant, answer `monorepo: true` in `/gin:setup` and add a `project.packages` entry for `services/api` and one for `apps/web` yourself, each with `path`, `shape`, and `verify.checks` ([configuration](../reference/config.md#verifychecks)). Choose it when a facade change, a parity test, and a legacy removal must land in one pull request and one history, when the team is small enough to share one deploy pipeline, and when nobody needs to deploy a service on its own. Pull later vendor fixes with `git subtree pull --prefix=legacy git@github.com:acme/shop-portal.git main`. The rest of this page assumes the workspace.

**You get:** every repository cloned at its path, a pre-commit and pre-push hook in each cloned repository except frozen and beads entries that runs that repository's checks, and `.agent-workflow/config.yaml` with `workspace.repos`.

**Gate or approval:** none.

**Common mistakes:** running `/gin:setup` inside a child instead of the parent; leaving a path in `.gitmodules` while it is also in `workspace.repos` (`gin setup doctor` reports it as still a submodule); cloning a child with plain `git clone`, so it has no hooks (`gin hooks install --all-repos` adds them).

## Setup and team setup

**Who:** Tech Lead once per repository, then every member once on their own clone. Members do not register themselves: the lead lists every member, role, area, and approval in the `team:` block. Chi also runs `/gin-qa:setup` once.

**Where:** the parent.

**Prompt (Tech Lead)**
```text
/gin:team-setup
Members: lan@example.com (pm), an@example.com (ba), binh@example.com (be_lead), em@example.com and dung@example.com (be_dev), hoa@example.com (fe_lead and fe_dev), chi@example.com (qe).
Areas: legacy is legacy/shop-portal/** and read-only; api is services/**; web is apps/**; qa is qa/**. Binh leads legacy, api, and qa; Hoa leads web.
Approvals: host for every gate (the host's branch protection enforces them).
Permissions: only the pm changes milestones.
```

**Prompt (each member, after pulling the merged branch)**
```text
/gin:team-setup
I am Em (em@example.com), a be_dev. The team: block is merged on master.
```

**Prompt (Chi, once)**
```text
/gin-qa:setup
Case types: api, e2e and manual.
The api type: tests under qa/api/, run with npm test.
```

Put in the prompt: the seven members with their git emails and roles, the four areas with their paths, and `permissions: {milestone: [pm]}` so only the PM changes milestones. For `/gin-qa:setup`: the case types `api`, `e2e`, and `manual`, and the test command of the `api` type.

The lead answers `team-setup` as lead. It writes the `team:` block, runs `gin team init` (add `--ci` for a CI workflow), then you commit on a branch, push, and open a pull request. Merge it. In a workspace, then run `gin team init --all-repos`, which writes the same files into each cloned child; commit and open a pull request in each child too. A member runs the bootstrap script (`gin-team.ps1` or `gin-team.sh`, see [Join it (member)](../guides/team.md#join-it-member)), then `/gin:team-setup`, which runs `gin team join`: it checks `gin team whoami` finds your `git config user.email`, installs the commit-msg hook, sets up the shared Beads store when the team has one, checks the host login, and lists any step left for you. Nothing is written back to the repository.

`/gin-qa:setup` reads what the QA home already says and writes its `guidelines.md` (the `## Types`, `## Automated types`, `## Manual runs`, and `## Bugs` sections), `README.md`, and a project QA skill under `.claude/skills/`. See the [QA add-on](../guides/qa.md#setup-gin-qasetup).

**You get:** the `team:` block, `.github/CODEOWNERS` (`.gitlab/CODEOWNERS` on GitLab), a pull request template, a commit-msg hook on every clone, and the QA guidelines.

**Gate or approval:** none. The lead protects the base branch on the host (pull request, one approval, "Require review from Code Owners", required status checks), because `host` approvals rely on it and, for the CI job to run `team codeowners --check`, sets the repository variable `GIN_WORKFLOW_INSTALL` (see [CI](../guides/team.md#ci-optional)).

**Common mistakes:** forgetting a member or the PM in `members` (`gin milestone` writes by the PM then fail); a git email that differs from the one in `members` (`team whoami` finds nothing); skipping the host login.

## Survey the legacy system

**Who:** Tech Lead.

**Where:** the parent.

**Prompt**
```text
/gin:tech-doc whole repository
Entry points: web.xml and struts-config.xml in legacy/shop-portal.
Database: Oracle; the checkout JSPs call stored procedures.
Replace first: the catalog, then the cart and checkout.
```

Put in the prompt: the entry points you know (`web.xml`, the Struts config), the database, and the modules you plan to replace first.

**You get:** the tech-doc set under `.planning/codebase/` (or `docs/codebase/` with the SDD layout), one file per topic (`OVERVIEW`, `FEATURES`, `API`, `STACK`, `INTEGRATIONS`, `ARCHITECTURE`, `STRUCTURE`, `CONVENTIONS`, `TESTING`, `CONCERNS`, `GLOSSARY`). When the scope has a datastore, the set also holds `12-DATABASE.md`: the tables, which service reads or writes each one, and stored logic. It also holds `13-CAPABILITIES.md`: the old system's capabilities with their features, screens, endpoints, tables, and counts, each `proposed` until you confirm it.

When the legacy system uses a language other than English, the set also holds `11-GLOSSARY.md`: each business term with a proposed English term, the identifiers that carry it, and its evidence. Before the first `/gin:discuss`, set the translations you accept to `confirmed`, resolve the `Conflicts` table, and add `glossary` to `rules.packs` in `.agent-workflow/config.yaml`. Specs, plans, code, and reviews then use the same terms, and later `/gin:tech-doc` runs never change a confirmed one.

**Gate or approval:** none. Review it with the team; the roadmap is only as good as this survey.

**Common mistakes:** documenting only the parts you plan to touch first; the roadmap needs the whole as-is picture to place dependencies, such as the Oracle stored procedures the checkout JSPs call.

## Roadmap overview

**Who:** PM.

**Where:** the parent.

**Prompt**
```text
/gin:roadmap Goal: replace the catalog, cart and checkout JSP flows with the Spring Boot REST API and the React SPA.
Deadline: 2027-05-28.
Constraints: the Oracle schema stays; no downtime; each module cuts over behind the facade.
Non-goals: reporting screens.
```

Put in the prompt: the goal, the deadline, the constraints that cannot move (here the schema, zero downtime, and the facade), and the non-goals. Sequencing and the way of working are not input: the skill proposes both and the PM confirms them.

**You get:** the skill reads the tech-doc set and asks about the goal, the deadline, the constraints, and the AI capacity. The `AI capacity:` line starts with the number of lanes, the streams of work that each run one epic at a time. The skill proposes two or three ways to split the work and a way of working, then shows the roadmap, with `Points:` per epic and the `Estimate:` in working days derived from them, for your confirmation. With no closed roadmap epic to measure a pace from, it asks once for the working days of one point, writes it as `- Days per point:` under `## Constraints`, and marks the estimates `(assumed)`. A plain `/gin:roadmap` also asks for the milestone plan and proposes how the epics fill the milestones. When you give a milestone plan, the roadmap file then shows the outcome and demo of each milestone. When `13-CAPABILITIES.md` exists, it also shows the legacy coverage.

After you confirm, it writes `.planning/roadmap.md` (`docs/roadmap.md` with the SDD layout) on branch `roadmap/<topic>`. `Deadline:` and `AI capacity:` sit under `## Constraints`, and the confirmed way of working sits under `## Way of working`. After the sync it creates one epic per item with its dependencies in Beads and stores each score with `gin points`. Its report compares the forecast from `gin milestone list` with the deadline: the finish date, the spare or overflow working days, and the number of epics without an estimate. An overflow is reported and never blocks. Read the result as a graph:

```bash
gin task graph --all
```

The gin-console Dependencies page shows the same graph. Choose what goes first from it: epics with no open blocker, and the one that unblocks the most others (here the API facade).

Each roadmap entry has a `Kind:` line, and the epics get the matching `kind:<kind>` label (see [epic kinds](../concepts/lifecycle.md#epic-kinds)). Here `shop-portal-catalog-read` is `capability`, the API facade is `technical` (`Kind: technical`, no user-visible behavior), and `shop-portal-cart-parity` is `parity` (`Kind: parity`, a 1-1 port of the cart pages An already captured). Each kind has its own `requirement_confirmed` policy in the `team` block above.

**Gate or approval:** with `team.approvals.roadmap: host`, the roadmap goes through a pull request that the host's branch protection lets merge (Lan needs a reviewer other than herself). Run the prompt again with the PR URL; the skill checks it with `gin team check <url> --gate roadmap`, then creates the epics.

**Common mistakes:** editing epic ids in the roadmap file later (ids never change once written); expecting the roadmap to close or delete epics you remove from the file (it only reports them); starting with the epic that has the most users instead of the one that unblocks the rest; reading a forecast built on `(assumed)` estimates as a commitment.

## Milestone planning

**Who:** PM.

**Where:** the parent.

**Prompt**
```bash
gin milestone create "M1 Catalog read path" --start 2026-11-10 --end 2026-11-28 --lanes 3
```
```text
/gin:roadmap --milestone <id>
Milestone goal: customers browse the catalog on the new API behind the facade.
Leave out: the cart and checkout epics.
```

Use the id that `milestone create` prints. Put in the prompt: the milestone goal and the epics to leave out. The skill picks the ready epics itself.

`--lanes` is the capacity of this milestone and may differ from the project's `AI capacity:` number. Without it, the milestone uses that number, then the count of `team.members`, then 1.

Then fix the kick-off date, read the forecast, and read the schedule:

```bash
gin milestone kickstart <id> --date 2026-11-10
gin milestone list
gin milestone show <id>
```

**You get:** the chosen epics under the milestone, each with `Points:` and the `Estimate:` in working days derived from them. The roadmap file groups them under `## Milestone: <title>`, which opens with `Spec ready by:` (the kick-off date, else the start date) and an `Integration point:` block. The integration point is a date in the roadmap file only; Beads does not store it.

`gin milestone list` prints one forecast line over every open epic, assigned or not. `gin milestone show` prints the schedule and the warnings (`overflow`, `late`, `unestimated`, `external_blocker`, `spec_not_ready`). After the kick-off, `spec_not_ready` marks an open epic whose spec is not confirmed, so the BA sees which spec is due.

Repeat for each milestone. As milestones close, the open epic count in the forecast line falls and the finish date moves, because the remaining epics are scheduled again from today. A milestone is a Beads bead with a start and an end date, not a label.

**Gate or approval:** `permissions.milestone: [pm]` lets only Lan write; the roadmap pull request gate of the previous stage still applies to roadmap changes.

**Common mistakes:** picking an epic whose blocker sits in a later milestone (`external_blocker`); leaving epics without an estimate (`unestimated`); planning past the end date (`overflow`); kicking off a milestone whose epics have no confirmed spec (`spec_not_ready`).

## Capture and mockup (BA)

**Who:** BA.

**Where:** the parent.

**Prompt**
```text
/gin-ba:capture catalog --date 2026-11-12
Screenshots: the JSP catalog list and the product detail page, from the legacy system.
```
```text
/gin-ba:mockup catalog
```

Put in the prompt: the legacy screenshots of the catalog list and the product detail page. Run `/gin-ba:mockup catalog` only when the new UI differs from the legacy one.

**You get:** a dated folder under `docs/specs/catalog/assets/` with `Kind: legacy` in its `description.md`, and a mockup folder when the UI changes. The screenshots sit under `legacy/` in the dated folder. Both skills leave the folders uncommitted.

**Gate or approval:** none. The BA confirms each folder with `gin specs assets confirm catalog --date 2026-11-12`, and `--agreed-with` records who else agreed (see the [BA guide](../guides/ba.md)). `/gin:discuss` cites only confirmed folders and commits them with the change folder, as [images and mockups](../guides/sdd.md#images-and-mockups) describes. See also [living specs during a migration](../guides/sdd.md#living-specs-during-a-migration) and the [BA guide](../guides/ba.md).

**Common mistakes:** committing an asset folder on its own branch; running discuss before the folders are confirmed.

## Discuss an epic

**Who:** BA.

**Where:** the parent.

**Prompt**
```text
/gin:discuss shop-portal-catalog-read
Replace the JSP catalog list and product detail pages.
Legacy rules: hidden products never show; the price comes from the customer's price list and falls back to the list price; out-of-stock items show "Notify me".
Out of scope: search and reviews.
```

Put in the prompt: the user-visible behavior of the JSP flow you replace, its edge cases and validation rules (see [Legacy behavior and living specs](#legacy-behavior-and-living-specs)), and what is out of scope. An has no technical role, so discuss records each contract detail (path, method, fields, error codes) as a technical question for the tech lead (see [the contract](../guides/workspace.md#contract)).

**You get:** the discussion starts from the epic and its roadmap entry and reuses it (no new epic). The spec is built from the `design-spec.md` template (or `proposal.md` with the SDD layout) and has a `## User Stories` section. Every story has acceptance criteria and, with REQ-IDs, a `REQ:` line.

**Gate or approval:** the spec is committed on `spec/<topic>` and opened as a pull request. The host's branch protection decides who must approve, for example An's spec needs a lead. The gate is recorded with the PR URL after the merge. Once it is confirmed, the business part of the contract is frozen; the technical details are frozen at plan approval.

**Common mistakes:** creating a second epic by hand; stories without acceptance criteria; skipping the legacy edge cases.

### Legacy behavior and living specs

Living specs describe the new system. The legacy behavior stays in the confirmed `Kind: legacy` folders, and each requirement taken from it names its folder in a `Source:` line. See [living specs during a migration](../guides/sdd.md#living-specs-during-a-migration).

```markdown
### REQ-CATALOG-001: Hide unpublished products
The catalog API SHALL omit hidden products from the product list.
Source: `assets/2026-11-12/description.md`
```

## Plan and orchestrate

**Who:** Tech Lead.

**Where:** the parent.

**Prompt**
```text
/gin:plan shop-portal-catalog-read
Migration: the facade comes first; the catalog API reads the existing Oracle tables, so no dual-write and no backfill.
Rollback: route the facade back to the JSP pages when the parity tests fail after cutover.
Parallel: QA cases, the catalog API, and the SPA against contract mocks.
Seats: the router cutover track goes to Binh on a Premium seat.
Each track names its repository, for example Repo: services/catalog-api. A track that reads the legacy names it with Reads:, for example Reads: legacy/shop-portal.
Each track names its lane, for example Lane: catalog-api; the tracks of one member in one repository share a lane.
Answer each TQ-<n> with the contract of its endpoint.
```
```text
/gin:orchestrate shop-portal-catalog-read
Create the track beads from the approved plan.
Leave every track bead unassigned; members take their lane with gin team claim.
```

Put in the prompt: the constraints of the migration (facade first, dual-write or backfill, rollback criteria), which tracks may run in parallel, and who holds a Premium seat. Each track carries `Repo: <path>`, for example `Repo: services/order-api`. The tech lead also answers each `TQ-<n>` that discuss left, with the path, method, request, response, and error codes of the endpoint, so the new API and the SPA mocks are built from one source. Plan approval freezes those answers.

**You get:** a plan with tracks per area and owner (`gin team check-plan <plan>` must pass), then one track bead per track under the reused epic, including the QA tracks, and dependencies. Each bead carries a `Lane:` line. Orchestrate creates no worktree: lanes start from the default branch once the spec and plan pull requests have merged, and `gin team claim <bead>` creates each lane worktree.

**Gate or approval:** with `plan_approved: host`, the plan pull request merges once the host's rules are met, for example CODEOWNERS naming each area lead. `gin team check-plan <plan>` still runs.

**Common mistakes:** a track that touches two areas, for example `services/` and `apps/`; run `gin team check-plan <plan>` before asking for approval.

### Strangler Fig

Modernize one bounded context at a time behind a stable facade or router instead of an all-at-once rewrite. Traffic for modernized endpoints goes to the new implementation while unmigrated requests pass through to the legacy core. The facade or gateway is your own infrastructure; gin-workflow does not provide one. The `team.areas` above keep every track inside the modernized repositories; the frozen `legacy` area exists only so `/gin:tech-doc` can read it, and no track targets it.

In `/gin:discuss`, settle the data migration strategy (dual-write or backfill) and the rollback criteria, and in `/gin:plan` split the epic into single-area tracks. It is one epic for the capability, with tracks in each repository it changes ([workspace limits](../guides/workspace.md#limits)):

| Track | Area | Repo | Owner | Work |
|---|---|---|---|---|
| 1 | `qa` | `qa` | Chi | Test cases for the catalog capability, one file per case |
| 2 | `api` | `services/catalog-api` | Em | Spring Boot API and facade, with unit and integration tests |
| 3 | `web` | `apps/web-shop` | Hoa | React UI built against contract mocks |
| 4 | `web` | `apps/web-shop` | Hoa | Integration: replace the mocks with real API calls |
| 5 | `api` | `services/order-api` | Binh | Router cutover to the new facade, on a Premium seat with a high effort |
| 6 | `qa` | `qa` | Chi | Parity and API tests, E2E, manual runs, and the report |

```mermaid
flowchart LR
  S["requirement_confirmed"] --> T1["Track 1 qa cases"]
  S --> T2["Track 2 api"]
  S --> T3["Track 3 web mocks"]
  T2 --> T4["Track 4 web integration"]
  T3 --> T4
  T2 --> T5["Track 5 router cutover"]
  T1 --> T6["Track 6 qa E2E and report"]
  T4 --> T6
  T5 --> T6
```

Where the suite runs follows `verify.run_at` ([configuration](../reference/config.md#verifyrun_at)). With the `standard` default, `push`, a track runs only the tests of what it changed. `/gin:ship` runs each repository's `verify.checks` once on the feature branch before the push, and the `pre-push` hook reuses that record. With `host`, the host CI owns the tests. The checks come from the service's `verify.checks.test` ([configuration](../reference/config.md#verifychecks)); the parity proof runs from `qa/` with `/gin-qa:parity`.

## Test cases

**Who:** QE.

**Where:** the `qa` repository.

**Prompt**
```text
/gin-qa:cases catalog
Epic: shop-portal-catalog-read.
Legacy behaviors the new API must match: hidden products never listed; customer price list with list-price fallback; the legacy pagination; the "Notify me" button on out-of-stock items.
```
```text
/gin-qa:parity catalog
Compare the new API, built from this pull request, with the payloads recorded from the legacy system on staging under qa/legacy/catalog/.
```

Put in the prompt: the epic, and the legacy behaviors that the new API must match.

Passing unit tests does not show that the new code behaves like the old. The tester owns the parity proof (a team convention). It uses `parity` cases whose `Legacy:` line names the confirmed capture screen, and payloads recorded once from the legacy system on staging and committed under `qa/legacy/catalog/`. `/gin-qa:parity` runs the new service built from the pull request branch on the same inputs, compares its outputs with the recorded ones, and prints a verdict. See [parity proof](../guides/qa.md#parity-proof-gin-qaparity).

**You get:** one file per case under `qa/cases/catalog/`, for example `TC-CATALOG-001-list-products.api.md`, `TC-CATALOG-002-search-by-name.e2e.md`, and `TC-CATALOG-003-legacy-pagination.manual.md`, plus `.parity.md` files that together cover each legacy screen. Each case is tied to a requirement and its content hash, and `gin-qa cases pin` records the hash again after a case is updated; `gin-qa cases plan` flags cases that went stale. The types `api`, `e2e`, `manual`, and `parity` are listed under `## Types` in `qa/guidelines.md`. `/gin-qa:tests` writes and runs the `api` tests from the `Tests:` globs and the `Run:` command declared under `## Automated types`; the `## Parity` section of the guidelines declares the commands that `/gin-qa:parity` runs. A repository that still has the flat per-capability case file converts it once with `gin-qa cases split catalog`. Cases written from a confirmed legacy capture carry `Legacy:`.

**Gate or approval:** none.

**Common mistakes:** writing cases before the spec is merged, because they point at requirements that can still change; an `api` type with no `Tests:` and `Run:` declaration.

## Execute

**Who:** Developer (Em and Dung for the API tracks, Hoa for the SPA tracks).

**Where:** a parent checkout on `feat/shop-portal-catalog-read` for the claim, then the lane worktree `<parent>/.planning/worktrees/<epic>-<lane>` (one service or one app).

**Prompt**
```bash
gin team ready
gin team claim shop-portal-catalog-read.2
```
```text
/gin:execute
Track: shop-portal-catalog-read.2, the catalog API track in services/catalog-api.
Stay inside that repository and run its checks before closing the track.
```

Put in the prompt: the track bead to work on, if you want to choose it yourself.

`team ready` lists the beads in your areas. `team claim` writes a lease of `team.claim_ttl_hours` (default 48); claim again to renew it, and an expired lease lets another member take the bead. The claim covers every open track of the bead's lane. It then creates the lane worktree on `feat/<topic>-<lane>`, from `origin/<default_branch>` of the lane's repository. Run the lane's tracks there in dependency order and push the lane branch after each track. The review ledger of the track goes to the parent's `.planning/reviews/<bead>/`; commit and push it after each ledger session. If a member is away or out of quota, push the lane branch and run:

```bash
gin team reassign <bead> dung@example.com
```

The new assignee must be allowed to own tracks in the bead's areas, then checks out the pushed branch and continues.

**You get:** the tracks of one lane implemented test-first in the worktree, an independent review of each track, closed track beads, and a pushed lane branch.

**Gate or approval:** `execute` refuses a `roadmap` epic that has no confirmed spec; run [Discuss an epic](#discuss-an-epic) first. The claim fails if a teammate holds a valid lease.

**Common mistakes:** working outside the track's file scope; letting a lease expire while the work continues; closing the bead before the review finishes.

## E2E

**Who:** QE.

**Where:** the `qa` repository.

**Prompt**
```text
/gin-qa:e2e catalog
Base URL: the web-shop staging URL, read from BASE_URL.
Accounts: SHOP_USER and SHOP_PASSWORD for a customer.
Flows: browse a category, open a product page, join the "Notify me" list of an out-of-stock product.
```
```text
/gin-qa:run catalog
Manual cases only; start with TC-CATALOG-003.
```
```text
/gin-qa:report catalog
Include the evidence of this run; the report goes to the product owner as a zip.
```

Put in the prompt: the base URL of the SPA, the test accounts (as environment variable names), and the flows to cover.

**You get:**
- `gin-qa e2e init` writes `playwright.config.ts` when the repository has none, and the evidence fixture.
- `/gin-qa:e2e` writes Playwright specs under `qa/e2e/catalog/` and records evidence under `qa/evidence/`.
- `/gin-qa:run` walks the manual cases, records each result with `gin-qa cases result`, and files a bug bead per failure through `gin-qa cases bug`, linked to the epic with `discovered-from`.
- `/gin-qa:report` writes an offline HTML report folder under `qa/evidence/` that you can zip and send.

**Gate or approval:** with `ship: host`, a developer's pull request merges when the host's branch protection is satisfied, for example Chi and one lead approving its latest commit (turn on "Dismiss stale pull request approvals"). A later push needs a new approval. See the [ship approval checklist](../guides/qa.md#ship-approval-checklist).

**Common mistakes:** approving before the last commit; a push after approval silently invalidates it.

## Ship

**Who:** Tech Lead.

**Where:** the parent.

**Prompt**
```text
/gin:ship
Epic: shop-portal-catalog-read.
Open a pull request instead of merging locally; the host's required approvals come first.
```

Put in the prompt: the epic and whether to merge now or keep the branch.

**You get:** the merged deliverable. In team mode the gate's PR proof is written to the epic bead's `gates` metadata, so teammates see it in `gin state` without your local event store.

**Gate or approval:** the BA accepts each epic with an acceptance comment before ship ([during the build](../guides/ba.md#during-the-build)). Merging into the base branch needs explicit approval; the host's required approvals and status checks come first.

For an epic of `Kind: parity`, such as `shop-portal-cart-parity`, `/gin:ship` also runs the `parity` step of [`gin ship check`](../reference/cli.md#gin-ship-check), which reads the `gin-qa parity verdict`. A convention for adopting it is to set [`project.parity_proof`](../reference/config.md#project) to `off` while the parity cases are written, to `warn` once the first capability has a verdict, and to `block` when every parity epic must be proven before it ships. The tool enforces only the key's value, not this order.

**Common mistakes:** shipping one member's lane as if the feature were complete. Once the merged lane pull requests list every track and, when `feat/<topic>` exists on the parent's `origin`, its pull request have merged, an area lead runs `gin team complete <epic>`.

## Milestone review and spill-over

**Who:** PM, on the milestone's end date.

**Where:** the parent.

**Prompt**
```bash
gin milestone show <id>
gin milestone create "M2 Cart and checkout" --start 2026-12-01 --end 2026-12-18
gin milestone move <open-epic>... --to <next-id>
gin milestone close <id> --reason "Catalog read path shipped; checkout epic moved to M2"
```
```text
/gin:progress milestone <id>
Question: which epics are still open, and which tracks block them?
```
```bash
gin milestone kickstart <next-id> --date 2026-12-01
```

Put in the prompt: the milestone id and the question you need answered.

**You get:** `milestone show` lists the open epics and the warnings; `move` re-parents the unfinished epics and records `{from, to, at, actor}` in each epic's `milestone_moves` metadata, so the history of an epic that slipped stays readable; `close` stores your reason as the bead's close reason. `progress` lists the milestone's epics with `gin task list --parent <id>` and the status of each epic's tracks. Then you run `kickstart` for the next milestone, and plan it as in [Milestone planning](#milestone-planning).

**Gate or approval:** `milestone close` is refused while the milestone has open epics, and `--reason` is required.

**Common mistakes:** closing an unfinished epic so the milestone can close, when it should move; moving epics without a reason on the close.

## Customizing outputs

Every artifact starts from a template you can override; test cases follow `qa/guidelines.md`. See [customizing templates](../guides/customizing-templates.md).

## Solo variant

One person plays every role, so the flow shrinks:

- No `team-setup`, no `team:` block, no pull requests for gates: you confirm in chat.
- The `milestone` commands work the same; without a `permissions` key nothing restricts them.
- Roadmap: `/gin:roadmap` writes the file after you confirm it and creates the epics directly.
- Execute: pick work with `gin task ready` instead of `gin team ready`, and skip claims.
- Everything else is the same: `/gin:discuss <epic-id>`, `plan` (which runs `gin orchestrate`), `execute`, `ship`.
