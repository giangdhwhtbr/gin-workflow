# Plan and orchestrate name the gin-qa cases no track owns

Epic: gin-workflow-60uw
Kind: capability
Points: 3 (3 stories, 1 new check in gin orchestrate across its modes, 1 skill line, about 8 docs and test files; larger than gin-workflow-8s4u = 2)
Status: draft for user review.

## Goal and scope

With the SDD layout and `gin-qa` on PATH, a change whose test cases are missing, stale, or obsolete is first reported by the `qa` step of `gin ship check`, after every track is reviewed and closed. `gin orchestrate` never asks gin-qa for the cases a change needs, and the plan skill and `plan-schema.md` never mention them, so no track owns the work (GitHub #68, bead gin-workflow-a112).

This epic makes `gin orchestrate`, with and without `--check`, report each requirement of the change that has case work and no qa track. The plan stage already runs `--check` before it asks for approval, so the finding shows before the plan is approved.

Out of scope: creating the qa track automatically, any change to gin-qa, and any change to the `qa` step of `gin ship check`, its `next:` line included. That step stays the last guard for cases that go stale during the work.

The epic has no comments.

## Requirements

1. The check runs when the layout is SDD, the workflow's change folder and epic are found, `project.qa_check` is not `off`, and `gin-qa` is on PATH. It runs `gin-qa cases plan --change <epic> --format json` once, from the checkout that `gin orchestrate` runs in, and writes nothing.
2. Case work is every row of `missing`, `stale`, and `obsolete` in that output. `obsolete` counts because `gin-qa cases check` fails on it at ship too.
3. A row is owned when a track of the plan has `Provider role: qa` and names the row's REQ-ID on its `Requirements:` line. The track's `Files:` do not count: a missing case has no file name yet at plan time. A REQ-ID on a track of another role does not count.
4. Each REQ-ID with a row that is not owned gives one line in the form of the other checks (`<scope>: <cause>`). The line names the REQ-ID, its states (`missing`, `stale`, `obsolete`), and the remedy: name it on the `Requirements:` line of a track with `Provider role: qa`.
5. `project.qa_check` decides what these lines are:
   - `block` (the default): findings; the command exits 1 and creates nothing.
   - `warn`: `warning:` lines; the run continues.
   - `off`: `gin-qa` is not run.
6. In team mode, a plan that declares lanes and a lane plan give warnings under `block` too, because the qa track can be in the plan of another lane.
7. When `gin-qa` cannot start, times out, exits non-zero, or prints output that cannot be read, the check gives one warning with the cause and the run continues. Without `gin-qa` on PATH, or with the legacy layout, the command prints nothing about the check.
8. The JSON output gets no new key: findings go to `diagnostics` and warnings to `warnings`.
9. The self-review step of the plan skill says that, with the SDD layout and gin-qa, each REQ with case work belongs to a qa track. `plan-schema.md` says the same at `Provider role`. The plan stage stays inside its fixed budget of 12,000 characters.
10. Docs: the check list of `gin orchestrate` in `docs/reference/cli.md`, the `qa_check` row of `docs/reference/config.md`, the QA sentence of `docs/concepts/lifecycle.md`, and `docs/guides/qa.md` with `docs/guides/qa.vi.md`.

## User Stories

### US-1: See unowned case work before the plan is approved
As a maintainer who plans a change, I want `gin orchestrate --check` to name each requirement whose test cases no track owns, so that I add a qa track before the work starts.

Acceptance criteria:
- With `qa_check` unset or `block`, a REQ-ID that gin-qa lists as `missing`, and that no qa track names, gives a finding with that REQ-ID and the remedy, and the command exits 1.
- The same holds for a REQ-ID listed as `stale` and for one listed as `obsolete`.
- A REQ-ID with several rows gives one finding that names each state.
- A REQ-ID named only by a track of another provider role still gives the finding.
- When a qa track names every such REQ-ID, `--check` prints `check: no findings`.
- `gin orchestrate` without `--check` gives the same finding and creates no bead.

### US-2: Choose how strict the check is
As a maintainer, I want the check to follow `project.qa_check`, so that one setting governs the QA cases at orchestrate and at ship.

Acceptance criteria:
- With `qa_check: warn`, the same case work gives `warning:` lines and the exit code is 0.
- With `qa_check: off`, `gin-qa` is not run and nothing is printed about the check.
- In team mode with the default `block`, a plan that declares lanes, and a lane plan, give warnings and no finding.

### US-3: Keep working without a usable gin-qa
As a maintainer of a project without gin-qa, or with a broken one, I want `gin orchestrate` to go on, so that an optional tool never stops my plan.

Acceptance criteria:
- With the legacy layout, `gin-qa` is not run.
- Without `gin-qa` on PATH, the output is the same as before this change.
- With a `gin-qa` that exits 2 or prints no JSON, the command gives one warning with the cause, and the exit code is what it would be without the check.

## Errors and compatibility

- `block` is the default, so an SDD project with gin-qa whose plan has no qa track for its case work now stops at orchestrate instead of at ship. This includes a plan that leaves the cases to a backend or frontend track. The ways through are a qa track or `project.qa_check: warn`. The `docs/changelog.md` section of the next release, which is written at release time, needs this as an upgrade note.
- A second run of `gin orchestrate` on a plan approved before this change can stop on the new finding. The same two ways apply.
- No new config key, no migration, and no `schema_version` change.

## Testing

- `tests/workflow_core/test_orchestrate_modes.py`, beside its SDD and SDD lane plan tests: a fake `gin-qa` on PATH, as `test_ship_cli.py` uses, covers each acceptance criterion of US-1, US-2, and US-3.
- `test_token_budget`, `test_docs_coverage`, and the retired-name sweeps pass.

## Assumptions

- The check reads the plan it is given. A lane plan does not look for a qa track in the lead plan or in other lanes, so its warning can name a REQ-ID that another lane owns.

## Open Technical Questions
