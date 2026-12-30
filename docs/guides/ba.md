# Business analyst

A business analyst (BA) turns what the customer wants into confirmed requirements before any developer plans work. This page follows one capability from install to a merged spec pull request, using the optional `gin-ba` plugin for screenshots and mockups.

```mermaid
flowchart LR
  A["Screenshots in<br/>assets/date/legacy/"] --> B["/gin-ba:capture<br/>description.md"]
  B --> C["/gin-ba:mockup<br/>mockup/index.html"]
  C --> D["BA confirms<br/>Confirmed: date"]
  D --> E["/gin:discuss<br/>Source: lines"]
  E --> F["diagrams, archive,<br/>specs export"]
```

## Your role

The BA owns the specs and the `requirement_confirmed` gate. The table lists what the role uses; [roles](../roles.md) shows how it fits with the other roles.

| Item | Value |
|---|---|
| Skills | `/gin-ba:capture`, `/gin-ba:mockup`, `/gin:discuss`, `/gin:explain`, `/gin:tech-doc`, `/gin:progress` |
| Files | `docs/specs/` and `docs/changes/` with the [SDD layout](sdd.md) |
| Branch | `spec/<epic>-<slug>` |
| Gate | `requirement_confirmed` |

In [team mode](team.md) the gate takes the roles listed in `team.approvals`. A member with a listed role, who is not the pull request author, must approve the spec pull request before the gate is recorded. The policy depends on the epic's [kind](../concepts/lifecycle.md#epic-kinds): a `technical` epic may need no BA, and a `parity` epic cites your confirmed `Kind: legacy` folders on a `Parity with:` line ([policy per epic kind](team.md#policy-per-epic-kind)).

## Steps

### Install gin-ba

The legacy layout has no dated asset folders, so `gin-ba` needs gin-workflow and a project on the SDD layout. Move a legacy project with `/gin:migrate-specs`; the skills stop and say so otherwise.

From a clone of this repository, or remotely:

```bash
./install.sh --plugin gin-ba          # or --plugin all for every plugin
curl -sSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/master/remote-install.sh | bash -s -- --plugin gin-ba
```

The installer adds the skills for each harness. `gin-ba` has no CLI and no launcher, and the installer warns when `gin` is missing. In a team repository, [join the team](team.md#join-it-member) first and do not run `/gin:setup`.

### Open a dated asset folder

Each round of inputs gets a folder `docs/specs/<capability>/assets/<YYYY-MM-DD>/` with a `description.md`. Both skills take the capability and `--date YYYY-MM-DD`, which defaults to today, and create the folder with `gin specs assets add`. The folder rules, including frozen folders, are in [images and mockups](sdd.md#images-and-mockups).

### Capture legacy behaviour

Run `/gin-ba:capture` when a feature already exists and you are rebuilding or changing it. It describes the feature from screenshots, so the requirements start from what the product does today.

1. Collect the screenshots (`.png`, `.jpg`, `.jpeg`, `.webp` or `.gif`). They can be anywhere on disk.
2. Run `/gin-ba:capture <capability> --date <date>` and name the files. The skill copies them to `assets/<date>/legacy/` with `gin specs assets add <capability> <files> --legacy`.
3. Name code paths that show the feature's checks, if any. The skill reads only the paths you name.
4. Review `description.md`. It has `Kind: legacy`, one `### <Screen>` per screen with a `Field | Type | Required | Rule` table and its actions, `## Rules` and `## Open questions`.

A value the evidence does not settle reads `?` and gets an open question. Skip this step for a feature with no existing version.

### Build the mockup

Run `/gin-ba:mockup <capability>` to build screens the customer can click through. The skill writes `assets/<date>/mockup/index.html`, one file with inline CSS and JavaScript, no network requests and fictional data.

Each screen is a `<section id>` that opens by URL hash. A requirement can then cite `mockup/index.html#<screen-id>`. A screen with empty, error or loading states can switch between them on the page.

The look comes from the product's existing UI, else the `frontend-design` skill when the harness provides it, else the skill's built-in skeleton. A missing `frontend-design` skill is not an error. In a workspace, the existing UI is the cloned `shape: frontend` child, so the mockup reuses its tokens and components. A 1-1 copy of the legacy screens needs no mockup. Revise the mockup in the conversation until you are satisfied.

The skill sets `Kind:` to `new` for a capability's first dated folder and `change` after that. For `change`, `## Changes` lists what differs from `Previous:`.

### Confirm the inputs

Confirming freezes a folder, so `/gin:discuss` can cite it. Say so explicitly in the conversation; the skill then runs `gin specs assets confirm <capability> --date <date>`, which sets `Confirmed:` to today. Confirm also writes `Confirmed by:` with your git `user.email`, and `Agreed with:` when you pass `--agreed-with <text>` to name who else agreed. In team mode the mockup skill asks for the frontend area lead's agreement before it confirms; `/gin-ba:capture` asks who else agreed.

The skills never confirm on your behalf and never commit. Review the folder; `/gin:discuss` commits it with the change folder that cites it ([images and mockups](sdd.md#images-and-mockups)). Discuss asks about folders you have not confirmed instead of citing them.

### Discuss the epic

Run `/gin:discuss` to turn the confirmed inputs into requirements. Discuss reads `description.md` and any `mockup/index.html` of each dated folder of the affected capabilities. It turns `## Open questions` into questions or listed assumptions.

Each requirement taken from an input gets a `Source:` line that names the file, for example `Source: assets/2026-06-02/mockup/index.html#new-order`; [the SDD guide](sdd.md#images-and-mockups) shows the full block.

Discuss also writes the [diagrams](sdd.md#diagrams), any [use cases](sdd.md#use-cases), and the change folder, and `specs lint --change <epic>` must pass. The SRS draws the use case diagram from the use cases, so write `Actor:`, `Secondary actors:`, `Includes:`, `Extends:`, and `Specializes:` instead of drawing it. In team mode a member without a technical role gets business questions only; see [what changes in each stage](team.md#what-changes-in-each-stage).

### Open the spec pull request

With `artifacts.spec_review: pr`, discuss commits the change folder and the files it cites on `spec/<epic>-<slug>` and, after you approve, opens the pull request. The gate is recorded only once `specs status --change <epic>` reports the pull request merged.

With `chat`, the gate is recorded when you confirm in the conversation. When `team.approvals` lists roles or `host` for `requirement_confirmed`, use the pull request flow. [Team mode](team.md) explains who may approve it.

### Export and explain

Two commands share the spec with people who do not read the repository. `gin specs export <capability>` writes an SRS as one HTML file, and `/gin:explain <capability>` writes an interactive page. See [exporting an SRS](sdd.md#exporting-an-srs) and [explaining a capability](sdd.md#explaining-a-capability). Either file can be sent and printed offline, diagrams included.

`/gin:explain <capability> --legacy` writes one page per frozen legacy app that has code for the capability. The page explains what that app's code does, so you can compare it with the spec page. `artifacts.explain` can name a folder in an internal repository of the workspace; committing that folder is a team convention that gin does not enforce.

### Build a delivery

To hand a customer a document in their language, run `/gin-ba:deliver <capability|--all> [--lang L]`. It builds `delivery.html` from the specs merged on `main`, so merge your spec first. The skill checks that no internal detail (a bead id, a technical question, a code citation) would leak, and stops with the unit you must fix in the specs when one would. It then drafts each translation, the numbered boxes over each screenshot, a link per screen, and each translated diagram.

You approve what the customer sees. Open the review page the skill gives you, read the drafts, and name the items you approve; the skill runs `gin specs delivery items approve` with your name only then. A translation no person approved never reaches a customer. The skill then writes the page, and the slide decks (`python3 -m pip install python-pptx`) when you ask. `release` records a numbered revision under `docs/delivery`; you commit it. See [delivering to a customer](sdd.md#delivering-to-a-customer).

### Prep tasks

The tech lead may assign you [prep tasks](../concepts/lifecycle.md#prep-tasks) before the spec, such as a capture or a mockup. In team mode, `gin team ready` lists them. Otherwise run `gin task list --label prep --status open,in_progress`.

Finish the output the task names, then close it with `gin task close <id> --reason "<output>"`. For a `spike` or `question` task, first answer on the epic with `gin task comment <epic> "[gin answer] <prep-id>: <answer>"`. In team mode, run `gin team sync` after closing.

### During the build

Execute posts a `[gin question] <track>: <question>` comment when the spec and plan do not answer a worker's question. Run `/gin:progress` to list the unanswered ones. Answer each with `gin task comment <epic> "[gin answer] <track>: <answer>"`, and execute resumes the track.

When an answer changes a requirement after plan approval, also follow [changing a requirement after plan approval](sdd.md#changing-a-requirement-after-plan-approval).

After the epic's tracks close, review the `/gin-qa:report` output. For an epic behind a feature flag, do this at the milestone integration point. Then add `gin task comment <epic> "[gin accept] <epic>: <what was checked>"`.

Acceptance is a team convention. Ship checks it with a warning only and continues without it. See [epic comments](../concepts/lifecycle.md#stages-and-gates) for all comment kinds.

## Saving your work

The `capture` and `mockup` skills offer to save the dated folder before `/gin:discuss` commits it. On a yes, they run `gin commit` on that folder, which commits only the files in it. On `master` or `main`, or the workspace default branch, `gin commit` first creates a new branch. It never pushes. You or a developer push the branch and open the pull request. The options and exit codes are in the [`gin commit` reference](../reference/cli.md#gin-commit).

## Non-functional requirements and business rules { #non-functional-requirements-and-business-rules }

Write a requirement as non-functional when it limits how well the system works, not what it does: speed, security, availability. Write it as a business rule when it states a policy of the business that the system must follow, whatever the screen. Anything else stays functional. The `Type:`, `Category:`, and `Measure:` lines and their lint messages are in [requirement types](sdd.md#requirement-types).

```markdown
### REQ-REPORTS-007: Report export time
Type: non-functional
Category: performance
Measure: the export of 10,000 rows finishes in under 5 seconds at the 95th percentile
The system SHALL export a report of 10,000 rows within the measured time.
```

```markdown
### REQ-BILLING-012: Refund window
Type: business-rule
The system SHALL refuse a refund requested more than 30 days after the purchase.

#### Scenario: late refund
- GIVEN a purchase made 31 days ago
- WHEN the customer asks for a refund
- THEN the refund is refused
```

A use case that applies a business rule cites it on its `Requirements:` line, so the SRS lists the use case beside the rule.

## Actors and glossary

Name each actor on the `Actor:` and `Secondary actors:` lines of a use case. To describe the actors in the SRS, add `<specs>/actors.md` with a table that has `Actor` and `Description` columns; names match a use case's actors without regard to case. `specs lint` reports two findings on it: `needs a table with Actor and Description columns`, and `actor '<name>' is in no use case` for a row no use case names. Cite a use case as `<capability>/<slug>`, the ID the SRS prints under its heading. When two capabilities need the same steps, write them once and have the other use case say `Includes: auth/sign-in`, instead of copying them. When one actor is a kind of another, add an `Is a` column to `actors.md` with a row such as `| Admin | Manages users | User |`. When one use case is a special case of another, give it `Specializes: sign-in`. The [use cases](sdd.md#use-cases) section has the rules and the lint findings. Only glossary terms with `Status` `confirmed` reach the SRS. The SRS sections are in [exporting an SRS](sdd.md#exporting-an-srs).

## Conventions

These are team practices, not behaviour the tool enforces.

- Capture the legacy behaviour and the REST contract before writing requirements, so the edge cases are known.
- A requirement change after plan approval goes in a new change folder; see [changing a requirement after plan approval](sdd.md#changing-a-requirement-after-plan-approval).
- A feature's requirements, its UI included, live in the feature's capability. A `ui` capability holds only what spans pages.
- Confirmed asset folders reach the base with the spec pull request; see [images and mockups](sdd.md#images-and-mockups).
- Legacy behaviour stays in `Kind: legacy` folders; see [living specs during a migration](sdd.md#living-specs-during-a-migration).

Common mistakes:

- Creating a second epic by hand. Discuss reuses the roadmap epic.
- Writing user stories without acceptance criteria.
- Leaving out the edge cases of the legacy system.

## Commands

| Command | Writes |
|---|---|
| `/gin-ba:capture <cap> [--date D] [paths]` | `assets/<D>/description.md` with `Kind: legacy` |
| `/gin-ba:mockup <cap> [--date D]` | `assets/<D>/mockup/index.html` and `assets/<D>/description.md` |
| `/gin:discuss` | the change folder, requirements and diagrams |
| `/gin:explain <cap>` | `<explain>/<cap>/<cap>.html` |
| `/gin:explain <cap> --legacy` | `<explain>/legacy/<app>/<cap>/<cap>.html` |
| `gin specs export <cap>` | `srs-<cap>.html` |

## Reading list

1. [Joining a team](team.md#join-it-member)
2. [SDD living specs](sdd.md)
3. [Customizing templates](customizing-templates.md)
4. The Discuss an epic section of the [brownfield starter](../starters/brownfield.md#discuss-an-epic)
