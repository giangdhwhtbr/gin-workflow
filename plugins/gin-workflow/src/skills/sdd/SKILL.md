---
name: sdd
description: Use in a lifecycle stage when `project.layout` is `sdd` — change folders, REQ-IDs, trace, spec review, archive.
user-invocable: false
---

# SDD Layout

A change's requirements carry REQ-IDs, are confirmed in spec review, trace to tests, and reach the living specs at ship.

Applies only when `gin state --format json` reports `project.layout: sdd`. `<specs>` is `artifacts.specs` (default `docs/specs`), `<changes>` is `artifacts.changes` (default `docs/changes`). Pass `--workflow-id <epic>` to every `state` and `record` call for a change. `specs` commands run as `gin specs <command>`; exit 1: findings to fix, exit 2: wrong usage or layout. `specs export <cap>` (or `--all`) writes the living specs to one SRS HTML file.

## discuss
1. The confirmed design has a *Capabilities affected* table: per requirement group, the capability (a folder under `<specs>`, or `(new)`), what goes there, and its assets as `<specs>/<cap>/assets/<YYYY-MM-DD>/<file>`.
   - Sources, in order: the epic's `Capabilities:` line, `<specs>/README.md`, tech-doc `02-FEATURES.md`; ask only if none exist.
   - A feature's requirements, its UI included, go to the feature's capability; `ui` holds only design system, layout, navigation, and shared components. A rule in `<specs>/README.md` wins.
   - Names match `[a-z][a-z0-9-]*`. When a `(new)` name nearly matches an existing capability, use that one and say so.
   - Changing a capability after `specs next-id` means renumbering.
2. After the user confirms the design: `gin task create --type epic --title "<title>" --labels kind:<kind>` (reuse a roadmap epic), then `specs new <slug> --epic <epic> --kind <kind>` creates `<changes>/<epic>-<slug>/`.
3. Write `01-proposal.md`, `02-spec-delta.md`, `03-design.md` there.
   - `01-proposal.md`: `## User Stories` from `specs template user-story.md`, each with `REQ:`; `## Capabilities Affected` with each capability's REQ-IDs, asset paths, diagrams, and use cases.
   - Inputs: `specs assets add <cap> <files...> [--date <YYYY-MM-DD>]` copies each batch to a new dated folder and writes `description.md`; `--legacy` puts screenshots of an existing feature under `legacy/`. Keep the originals unless the user asks. Never edit an older dated folder; lint reports it.
   - Before writing requirements, read every `description.md` and `mockup/index.html` of the affected capabilities. Cite only a folder with `Confirmed: <date>`; with `Confirmed: no` or no such line, ask the user to confirm it or leave it out. Its `## Open questions` become questions or listed assumptions.
   - A requirement from an input gets a `Source:` line after its statement, with backticked paths (`#<screen-id>` for a mockup screen).
   - New IDs come from `specs next-id <cap>`. Write `MODIFIED`, `REMOVED`, and `RETIRED` blocks as the comment in `02-spec-delta.md` says. A dropped requirement that no living spec holds moves to `## RETIRED` with `Reason:`; never renumber to close a gap. Old gaps: `specs gaps <cap> --into <change>`, then write the empty reasons.
   - An architecture decision gets `docs/adr/NNNN-<slug>.md` from `specs template adr.md`.

   Unless the kind is `technical`:
   - Each feature gets `<specs>/<cap>/diagrams/<feature>-activity.md` from `specs template activity.md`.
   - An entity with three or more states or a conditional transition gets `<entity>-state.md` from `specs template state.md`.
   - A feature an actor uses, or one the user asks for, gets `<specs>/<cap>/use-cases/<slug>.md` from `specs template use-case.md`; its `Requirements:` names the REQ-IDs it covers. One with an alternative or exception flow gets an activity diagram with `Use case: <slug>`, lanes, and a label on each decision branch.
   - Cite diagrams in `03-design.md` `## Data Flow`. Link diagrams and use cases from `## Diagrams` and `## Use Cases` of an existing `spec.md`.
4. `specs lint --change <epic> --against <base>` must exit 0. A taken ID: `specs renumber`. An untracked cited file (ADR, mockup, asset folder): commit it with the change folder, lint again.
5. Review per `project.spec_review`:
   - `chat`: the user confirms, then `gin record requirement-confirmed --workflow-id <epic> --evidence <change folder> --actor <id>`.
   - `pr`: commit only the change folder and the files it cites on `spec/<epic>-<slug>` and push. Ask the user for explicit approval, open the PR (`references/hosts.md` of the `team` skill), and give its link in the handoff. Return `awaiting_spec_review` without recording. Later, `specs status --change <epic>`:
     - `merged`: record `requirement-confirmed` with evidence `<pr url>` (no team mode: `<pr url> <merge commit>`). Implementation branches from the updated base.
     - `open`: report and stop.
     - `closed` or `none`: ask the user.

## plan
Write `<change>/04-plan.md`. Each track's Metadata adds `Requirements: REQ-…`; every `ADDED` or `MODIFIED` REQ of the delta is in at least one track. Record `plan-approved`.

## orchestrate
`gin orchestrate` sets `--spec-id <epic>-<slug>` and the `req:<REQ-ID>` labels of each track bead from its `Requirements:`.

## execute and review
New or changed tests carry the REQ-ID in their name or a comment (`# REQ-AUTH-003`). The reviewer checks that each scenario of the track's REQs has a test, and counts missing or stale rows of the `qa-track` skill (Review coverage) as missing tests.

## ship
`gin ship check` lints and traces the change; a `missing` REQ warns under `easy` rigor and fails under `standard` and `strict`. `gin ship merge` and `gin ship pr` commit the archived change on the feature branch; `gin ship keep` leaves it unarchived.

## quick
Never creates a change folder. A change to behavior a living-spec REQ describes: stop and recommend the full lifecycle.
