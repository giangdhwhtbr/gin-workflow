# Plans that record decisions

Epic: gin-workflow-lean-plans
Kind: capability
Points: 3 (two skills, the plan schema, the developer agent, and one check warning; the plan parser does not change)
Status: draft for user review.

## Goal and scope

A plan states decisions, files, interfaces, and named tests, and the developer agent writes the code once.

The plan skill asks for code in every step (`skills/plan/SKILL.md:12` and `:23`), and the execute skill tells the developer to follow the plan steps exactly (`skills/execute/SKILL.md:36`). The code is then written twice: once in the plan and once by the developer. The plan schema, the plan parser, and `gin orchestrate --check` do not read steps or code, so the change is in the instructions.

In scope:

- The plan skill and `plan-schema.md` describe a track by its decisions, files, interfaces, and named tests.
- A track routed to the weakest model keeps exact steps.
- The execute skill and the developer agent derive the test-first steps when a track has none.
- `gin orchestrate --check` warns about a weakest-model track without steps.

Out of scope:

- The metadata lines that orchestrate reads (`Dependencies`, `Provider role`, `Model`, `Effort`, `Why`, `Human gate`, `Acceptance criteria`, `Requirements`), the `### Track N:` headings, the `Files` block, and the `execution_strategy` fence.
- The spec format.
- Plans already written. They stay valid.

## Requirements

- A track holds: the existing metadata lines, `Files`, a `Decisions` list, an `Interfaces` list (exact names and types of what the track adds or changes), and a `Tests` list (each test by name, with what it proves).
- Code appears in a plan only where an exact signature, a schema, or a migration must be fixed in advance.
- A track whose `Model:` is the weakest model of the session's catalog also holds a `Steps` block with exact steps, as plans have today.
- `Decisions`, `Interfaces`, `Tests`, and `Steps` are optional for the parser. A plan without them reads as before.
- The plan skill's "no placeholders" rule keeps banning unfinished markers and undefined names, and no longer bans steps without code.
- The developer follows `Steps` when the track has them. Otherwise it derives its steps, test first, from the acceptance criteria, `Interfaces`, and `Tests`.
- In team mode nothing else changes: `gin team check-plan`, lanes, areas, and owners read the same lines as today.

## User Stories

### US-1: A plan without duplicated code
As a maintainer who approves plans, I want a track to state decisions, interfaces, and tests, so that I review the design and not code that will be written again.

Acceptance criteria:
- The plan skill tells the author to write `Decisions`, `Interfaces`, and `Tests` per track and to include code only for an exact signature, schema, or migration.
- `plan-schema.md` shows a track with the three lists and no step-by-step code.
- A plan written this way passes `gin orchestrate --check` with no finding caused by the missing steps.

### US-2: Exact steps for the weakest model
As a maintainer who routes a mechanical track to the weakest model, I want that track to keep exact steps, so that the cheap model does not have to design anything.

Acceptance criteria:
- The plan skill requires a `Steps` block on a track whose `Model:` is the first model of the catalog.
- `gin orchestrate --check` prints a warning that names the track when such a track has no `Steps` block, and still exits 0.
- A track on any other model produces no such warning.

### US-3: The developer derives its steps
As a developer agent, I want to know what to do when a track has no steps, so that I write the test first without waiting for instructions.

Acceptance criteria:
- The execute skill says: follow `Steps` when present; otherwise derive the steps, test first, from the acceptance criteria, `Interfaces`, and `Tests`.
- `agents/developer.md` says the same and keeps its existing test-first rule.
- Neither file says "follow the plan steps exactly" without the condition.

## Errors and compatibility

- Existing plans in `.planning/plans/` read as before; `test_every_plan_in_the_repository_reads` stays green.
- The `Steps` warning is a warning, never a finding that blocks `gin orchestrate`.
- On a harness whose catalog has one model, that model counts as the middle tier (`catalog.tier_of`), so no track there needs `Steps`.
- The other harness builds receive the same skill and agent text.

## Testing

<!-- Each acceptance criterion names an observable outcome a tester can check. -->

- Plan reader: a track with `Decisions`, `Interfaces`, and `Tests` and no code fence reads with the same metadata as today.
- `gin orchestrate --check`: one warning for a weakest-model track without `Steps`; none with `Steps`; none for a track on another model.
- Skill text: the plan skill, `plan-schema.md`, the execute skill, and `developer.md` hold the new wording; the routing tests that pin `Model:`, `Effort:`, and `Why:` stay green; the budget tests stay green.
- Measure: the size and the share of code of the first three plans written after the change, next to the three plans of 2026-11-28 and 2026-11-29 (18K to 25K characters), and the review cycles per track. Both go into the ship note.

## Open Technical Questions
