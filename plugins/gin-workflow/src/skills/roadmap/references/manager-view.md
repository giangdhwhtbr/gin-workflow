# Manager view: summary, outcome, demo, and legacy coverage

Read when presenting, writing, and reporting the roadmap (steps 4, 5, and 7).

## Wording
Write `Goal:`, `Outcome:`, `Demo:`, and `Features:` for a manager: business words, no file paths, no code identifiers. Paths stay in `Evidence:` and `Legacy:`.

## Summary
`## Summary` has one row per `## Milestone:` block of the file, in `end` order: its period (`start` to `end`), `Outcome:`, `Demo:`, and the titles of its epics. A last row `Unassigned` lists the epics without a milestone, with an empty outcome and demo; without any milestone it is the only row.

## Outcome and Demo
`Outcome:` says what exists at the end of the milestone. `Demo:` names the user flows that can be shown to the customer, each backed by an epic of this milestone or an earlier one. Both belong to a milestone, not to an epic, and are written only under a milestone heading in the roadmap file, never in Beads. `Result:` there is written by `/gin:milestone-close`; keep it and the lines under it unchanged.

## Features and Legacy
`Features:` lists the features the epic delivers, by their names in the Capability Map of `13-CAPABILITIES.md`, else the Feature Catalog of `02-FEATURES.md`, else the brief. `Legacy:` names what the epic replaces in the old system, with counts and the tech-doc section, for example `12 screens, 31 endpoints, 9 tables (13-CAPABILITIES.md#Capability Map: orders)`; it is `none` for new behaviour.

## Legacy coverage
`## Legacy coverage` is written only when `13-CAPABILITIES.md` exists. It has one row per capability of its Capability Catalog, under the catalog name: the screen count from `Migration Inventory`, the epics that cover it, their milestone, and `Status`. An epic covers a row when its `Capabilities:` has the catalog name or a name mapped to it. `Status` is one of:
- `planned`: an epic covers the capability.
- `not migrated: <reason>`: the PM confirmed the capability is left out.
- `unplanned`: no epic covers it and the PM made no decision.

When presenting, ask the PM once, in one question, about every `unplanned` capability and, with `project.layout: sdd`, about each name of `docs/specs/README.md` that matches no catalog name, for the PM to map to one. This question does not count against `project.max_questions`.

## Report
Step 7 reports the number of capabilities and how many are `planned`, `not migrated`, and `unplanned`, and names each `unplanned` capability and each name left unmapped. Without `13-CAPABILITIES.md` it reports no counts. With a milestone plan, it also names each milestone the run created and the epics it set into each one.
