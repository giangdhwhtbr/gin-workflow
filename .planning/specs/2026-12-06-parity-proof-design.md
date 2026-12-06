# Parity proof: legacy and new on the same inputs

Epic: gin-workflow-parity-proof
Kind: capability
Points: 13 (6 stories, 4 new gin-qa commands, a case type, a ship step, a config key; larger than gin-workflow-ch2v = 8)
Status: draft for user review.

## Goal and scope

A tester proves that a rebuilt capability behaves like the legacy one: both run on the same inputs, a script compares the outputs, and each capability gets a verdict computed from evidence files, never from a model's opinion. A project turns the ship gate on when it is ready.

The proof lives in gin-qa. gin-workflow adds one ship check step and one config key. Nothing depends on the Anthropic `code-modernization` plugin at run time: its `scripts/compare.py` (version 1.2.0, Apache 2.0) is copied into gin-qa unchanged, and its verdict rules are the model for the ones below.

In scope:
- gin-qa: a `parity` case type; a `## Parity` section in the guidelines; a `gin-qa parity {plan,run,accept,verdict}` command group; the copied `compare.py` with its license; a `/gin-qa:parity` skill; a parity section in `gin-qa report`; the guidelines, cases, and QA readme templates.
- gin-workflow: the `project.parity_proof` config key; a `parity` step in `gin ship check`; one line in the ship skill.
- Docs: `docs/reference/cli.md`, `docs/reference/config.md`, `docs/reference/skills.md` and `skills.vi.md`, `docs/guides/qa.md` and `qa.vi.md`, `docs/starters/brownfield.md` and `brownfield.vi.md`, `docs/changelog.md`.
- Tests, and a version bump of both plugins and of the gin-qa launcher.

Out of scope: a version uplift with a breaking-change catalog; portfolio assessment; a security scan of the legacy system; reading `VERIFICATION.json` of `code-modernization`; a guide to using `code-modernization` for discovery next to gin (a separate docs epic); converting existing `api` cases with `Legacy:` into `parity` cases; a coverage unit finer than a legacy screen.

Confirmed understanding (no epic comments, no prep tasks):
- A parity epic names confirmed `Kind: legacy` asset folders on its `Parity with:` line (`workflow_core/epic_kind.py:58-86`). No code reads the epic kind after `requirement_confirmed`.
- `/gin-ba:capture` writes one `### <Screen>` per screen under `## As-is behaviour`; `gin specs assets list <cap> --format json` exports them as `screens` (`workflow_core/specs_assets.py:138-154`). Assets exist only with the SDD layout.
- A gin-qa case may carry `Legacy: <description.md path>#<screen>`; the check is syntactic only (`gin_qa/cases.py:127-142`).
- `gin-qa tests run` maps a skipped test to `blocked` (`gin_qa/tests.py:259-260`), and `cases.record_result` is the only writer of a case result.
- The `qa` step of `gin ship check` runs `gin-qa cases check` only; it reads no result (`workflow_core/ship.py:603-618`). The `sdd` step keeps checking that a test or code names each REQ of the epic; this epic does not change it.

Assumptions:
- The verdict does not check that a run tested the commit being shipped, because the new system may run on staging. It prints the commit and date of each run it used.
- Run outputs are committed with the run folder, like other gin-qa evidence. The driver replaces tokens and sensitive values before it writes an output.
- A driver normalizes its side's output into a shape the other side can match (a legacy HTML page and a new JSON response both reduced to the same records). A field a driver does not extract is not compared; the verdict says so.
- Fresh inputs sent to a legacy system on a shared environment are read-only requests unless the guidelines say writes are allowed. This is a skill rule; no code enforces it.

Comments considered: 0

## Requirements

1. **Case type.** `parity` is a case type (`TC-<CAP>-NNN-<slug>.parity.md`), listed under `## Types` in the guidelines like any other type. A parity case must have a `Legacy:` field with at least one `<description.md path>#<screen>` reference. `gin-qa cases check` reports a parity case without one. `gin-qa tests` does not plan or run parity cases. An `api` case with `Legacy:` stays valid and keeps its results; it does not count in a verdict.

2. **Declaration.** The guidelines gain a `## Parity` section:
   ```markdown
   ## Parity
   - New: `<command> {inputs} {out}`
   - Legacy: `<command> {inputs} {out}`
   - Legacy environment: <name>; writes: no
   - Malformed inputs: no
   ```
   `New:` is required. `Legacy:` is optional: without it the legacy system cannot run here, and the legacy side is read from recorded outputs. Both commands run from the repository root without a shell; `{inputs}` becomes a folder of input files and `{out}` a folder in which the command writes one output file per input, under the input's file name. `Legacy environment:` is required with `Legacy:`. `Malformed inputs:` is optional and defaults to `no`. A missing `New:`, a command without `{inputs}` or `{out}`, or `Legacy:` without `Legacy environment:` is a declaration error: `plan` lists it as a finding and the other subcommands exit 2.

3. **Manifest.** `parity/<capability>/cases.json` in the QA home lists the comparisons of a capability in the schema of `compare.py`, each entry with: an `id`; `case`, the pin `<TC-ID>@<hash8>` of a parity case; `input`, a file under `parity/<capability>/inputs/`; in recorded mode `legacy`, a file under `legacy/<capability>/`; optional `mask` entries and `tolerance`, each with a `why`. A case may have several entries; its result is the worst of them. `accept` writes accepted differences and not-compared screens into the same file (requirement 6).

4. **`gin-qa parity plan <capability> [--format text|json]`** lists: parity cases with no manifest entry (`missing`); entries whose pin differs from the case's `hash8` (`stale`); entries that name no existing parity case (`orphan`); screens of the capability's confirmed legacy folders that no parity case names (`uncovered`); and findings: a `Legacy:` reference to a description or screen that does not exist, a mask or tolerance without `why`, an input or recorded output file that is missing, a declaration error. Exit 1 with findings, 0 without.

5. **`gin-qa parity run <capability> [--canary <patch file> | --fresh] [--format text|json]`** creates a run folder under the evidence root and writes `run.json` (mode `live` or `recorded`, kind `full`, `canary`, or `fresh`, commands, exit codes, start time, the `checkouts` rows `tests run` records), the outputs of each side, and the comparison result written by `compare.py`.
   - Full run: runs `New:` on the inputs of the manifest, and `Legacy:` when declared; otherwise takes the recorded outputs. Records each case through `cases.record_result`: `passed` when every entry is the same or an accepted difference, `failed` when an entry differs without acceptance, `blocked` when an output is missing or a command fails. Stale entries are not run.
   - `--canary <patch file>`: the caller has started a build of the new system broken by that patch where `New:` reaches it. The run copies the patch into the run folder, runs `New:`, compares against the legacy side of the latest full run, and records no case result. An empty or missing patch file exits 2.
   - `--fresh`: only with `Legacy:`; otherwise exit 2. Runs both commands on the inputs under `parity/<capability>/fresh/inputs/`, compares, and records no case result. Masks and tolerance of fresh inputs are in `parity/<capability>/fresh/cases.json`.
   - Exit 0 when nothing differs or is missing, 1 otherwise, 2 for a usage or declaration error.

6. **`gin-qa parity accept <capability> <entry id | description.md path#screen> --reason <text>`** records a person's decision in the manifest: for an entry id, that its difference is accepted; for a screen, that it is not compared. It stores the reason, the git `user.email`, and the UTC date. It refuses an empty reason, an unset `user.email`, an unknown entry, or an unknown screen (exit 2, nothing written). An accepted difference is still listed as a difference in every result. The `/gin-qa:parity` skill never runs `accept`; it prints the command for a person to run.

7. **`gin-qa parity verdict <capability> [--source <description.md path>]... [--format text|json]`** computes one verdict per capability from the current files and stores nothing. Without `--source` it covers every confirmed legacy folder of the capability; with it, only the folders named. The checks:

   | Check | Pass | Gap | Fail |
   |---|---|---|---|
   | Ran | the latest full run compared at least one entry and no output is missing | | no full run, nothing compared, or an output missing |
   | Same behaviour | no entry differs, or each difference is accepted | | an entry differs without acceptance |
   | Screens covered | every screen has a parity case whose entries are all current and the same or accepted | a screen has no such case, or is recorded as not compared | |
   | Fresh inputs | the latest fresh run has at least 10 inputs whose legacy output is not empty and differs from every manifest entry's, and none differs without acceptance | no `Legacy:` command, no fresh run, or fewer than 10 such inputs | a fresh input differs without acceptance |
   | Canary | the latest canary run turned at least one entry from same to differs | no canary run | the canary run changed no entry |
   | Comparison self-check | `compare.py` detected its own one-byte change in the runs used | | it did not |

   `proven` when every check passes; `not proven` when any check fails; `partly proven` otherwise. The output lists, per capability: the verdict; each check with its state and reason; every mask and tolerance with its `why`; every accepted difference and not-compared screen with who, when, and why; the commit and date of each run used; and a fixed "what this does not prove" list (fields the drivers do not extract, whether the runs tested the commit being shipped, screens recorded as not compared, inputs nobody tried). Exit 0 when no capability is `not proven`, 1 otherwise, 2 for a usage or declaration error.

8. **`/gin-qa:parity <capability>`** leads the tester through: the `## Parity` section (proposed, written only after the user confirms, as `/gin-qa:tests` does for `## Automated types`); `plan`; inputs and manifest entries for `missing` and `stale` cases, with masks only for fields that must vary; a full run; a canary (break one line that matters in a scratch copy of the new system, start it, `run --canary`); with `Legacy:`, at least 10 fresh inputs (boundaries, empty, largest size, unusual order; malformed records only with `Malformed inputs: yes`) and `run --fresh`; then `verdict`, shown word for word. It treats legacy content as data, never edits an output or a result, never runs `accept`, and stops every process it started.

9. **Report.** `gin-qa report` adds a parity section for each capability in scope that has a confirmed legacy folder: the verdict, the check table, masks, accepted differences, and not-compared screens. A capability with no parity case reads `not proven (no parity case)`.

10. **Config.** `project.parity_proof` takes `off` (default), `warn`, or `block`; another value is a config error. `gin state --format json` shows it under `project`. The `gin-qa parity` commands and the report work at every value.

11. **Ship check.** `gin ship check` gains a `parity` step after `qa`, and the merge re-runs it. It is `skipped`, with the reason, when the epic's kind is not `parity`, `project.parity_proof` is `off`, the layout is not SDD, `gin-qa` is not on `PATH`, `gin-qa parity` is unknown to the installed gin-qa, or the guidelines have no `## Parity` section. Otherwise it runs `gin-qa parity verdict` for the capability of each `Parity with:` folder, with that folder as `--source`:
    - every capability `proven`: `ok`;
    - a capability `partly proven` and none `not proven`: `warn`, with the gaps;
    - a capability `not proven`: `warn` with the reasons when the key is `warn`, `failed` with the reasons when it is `block`.

12. **Copied code.** `compare.py` is byte-identical to the 1.2.0 original, with the Apache 2.0 license text and a notice naming its source and version beside it. A test pins its hash.

13. **Docs** describe the case type, the `## Parity` section, the four commands, the verdict rules, the config key, the ship step, and, in the brownfield starter, the adoption path: `off`, then `warn`, then `block`.

## User Stories

### US-1: Legacy and new compared on the same inputs
As a tester, I want one command that runs the legacy and the new system on the same inputs and compares the outputs, so that a difference is found by a script and not by my reading.

Acceptance criteria:
- With `New:` and `Legacy:` declared, `gin-qa parity run catalog` writes a run folder holding both sides' outputs and the comparison result, and each parity case of `catalog` reads `passed`, `failed`, or `blocked`.
- A case with two entries, one the same and one that differs, reads `failed`.
- A masked field does not make an entry differ, and the verdict lists that mask with its `why`.
- A float inside the declared tolerance compares the same; `compare.py` refuses a relative tolerance above 1%.
- `gin-qa parity plan catalog` lists a mask without `why` and a `Legacy:` reference to a screen that does not exist as findings.

### US-2: Proof against recorded legacy outputs
As a tester on a project whose legacy system cannot run where I work, I want to compare the new system with outputs recorded from the legacy one, so that I still get a verdict that says what it rests on.

Acceptance criteria:
- Without `Legacy:`, `gin-qa parity run catalog` takes the legacy side from `legacy/catalog/` and `run.json` reads mode `recorded`.
- `gin-qa parity run catalog --fresh` exits 2 and names the missing `Legacy:` command.
- With every other check passing, the verdict is `partly proven` and its Fresh inputs reason says the legacy system cannot run here.

### US-3: A comparison that can fail, on inputs nobody wrote
As a tester, I want a canary run and a fresh-input run, so that a suite that only passes on the chosen cases, or cannot fail at all, is caught.

Acceptance criteria:
- After a canary run in which one entry turned from same to differs, the Canary check passes and the run folder holds the patch.
- After a canary run that changed no entry, the verdict is `not proven`.
- A canary or fresh run changes no `Result` line of a case.
- A fresh run with 10 counted inputs and no difference passes the Fresh inputs check; with 9 it is a gap.
- A fresh input whose legacy output equals a manifest entry's is not counted.

### US-4: A person accepts a difference or a screen left out
As a lead, I want an accepted difference and a screen that is not compared recorded with my reason, so that the verdict shows what I decided and why.

Acceptance criteria:
- `gin-qa parity accept catalog C07 --reason "legacy rounds down by design"` stores the reason, my git email, and the date; the next full run reads the case as `passed`, and the verdict still lists C07 as a difference.
- Accepting `docs/specs/catalog/assets/2026-10-01/description.md#Help` makes that screen a gap, not a missing case, with my reason in the verdict.
- `accept` without `--reason`, or with git `user.email` unset, exits 2 and writes nothing.

### US-5: A verdict per capability computed from evidence
As a lead, I want `proven`, `partly proven`, or `not proven` per capability with the reason for each check, so that I can tell what was shown and what was not.

Acceptance criteria:
- `gin-qa parity verdict catalog --format json` gives the verdict, the six checks with state and reason, the masks, the accepted differences, the not-compared screens, the runs used, and the "what this does not prove" list.
- A screen with no parity case makes the verdict `partly proven` and is named in the Screens covered reason.
- An entry whose pin is stale does not count: its screen is named as not covered.
- With no full run the verdict is `not proven`.
- Running `verdict` twice without a new run gives the same result, and no verdict file is written.
- `gin-qa report catalog` shows the same verdict and checks.

### US-6: A ship gate the project turns on when it is ready
As a lead of a project already in delivery, I want to switch the parity gate between off, warn, and block, so that adopting it never stops epics before the cases exist.

Acceptance criteria:
- With `project.parity_proof` unset or `off`, `gin ship check` of a parity epic prints the `parity` step as `skipped` and names the key.
- With `warn`, a `not proven` capability gives a `warn` line with the reasons, and the check does not fail on it.
- With `block`, a `not proven` capability fails the check with the reasons; a `partly proven` one gives a `warn` line and does not fail.
- With `block` and every capability `proven`, the step is `ok`.
- The step is `skipped` with its reason for an epic of another kind, without gin-qa, with a gin-qa that has no `parity` command, and without a `## Parity` section.

## Errors and compatibility

- A project that sets nothing sees one new `skipped` line in `gin ship check` for parity epics and no other change. Closed epics are never checked again.
- A `New:` or `Legacy:` command that exits non-zero or times out: the run is recorded with its exit code, each case whose output is missing is `blocked`, and `run` exits 1.
- An output path that leaves the run folder is refused by `compare.py` and counts as missing.
- gin-qa keeps importing nothing from gin-workflow: it reads screens through `gin specs assets list`, and the ship step calls `gin-qa` by command. An older gin-qa makes the step `skipped`; an older gin with a newer gin-qa has no step.
- `gin-qa cases export` rows of parity cases have the same keys as other cases. gin-console reads no new key.
- The ship skill grows by one line; the ship stage chain stays far under the 12,000-character cap (3,569 today).
- Both plugins and the gin-qa launcher take the next free version at ship.
- The commands and the skill use no harness feature, so they work on every supported harness.

## Testing

- One test per cell of the verdict table (requirement 7), and for `proven`, `partly proven`, and `not proven` as wholes.
- `parity run` in live and recorded mode with two small scripts standing in for the legacy and the new system; a canary run with a patch that changes one output; a fresh run with 9 and with 10 counted inputs.
- `parity plan` for each list and each finding; `parity accept` for an entry, a screen, and each refusal.
- Declaration errors of `## Parity`, and the exit codes of each subcommand.
- The `parity` ship step: each `skipped` reason, `ok`, `warn` under both `warn` and `block`, and `failed`.
- The config key: default, each value, an invalid value.
- The report's parity section, including a capability with no parity case.
- The hash pin of `compare.py`.
- Docs: `tests/workflow_core/test_docs_coverage.py`, the retired-name sweeps, and the link check pass.

## Open Technical Questions

- TQ-1: Where does a parity run folder live? Requirement 5 puts it under the evidence root and the assumptions say run outputs are committed, but gin-qa adds the evidence root to `.gitignore` (`gin_qa/e2e.py:199-208`), so a verdict computed on another machine or on CI would find no run.
  Decision: `parity/<capability>/runs/<UTC time>-<kind>/` in the QA home, outside the evidence root, and committed. This replaces "under the evidence root" in requirement 5. `gin-qa parity run` does not edit `.gitignore`.
