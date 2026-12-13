# Parity proof: gin-qa parity commands, verdict, and the ship step

**Context**
Epic `gin-workflow-parity-proof` (2026-12-06, spec `.planning/specs/2026-12-06-parity-proof-design.md`, released in 3.6.0). A tester had no way to prove that a rebuilt capability behaves like the legacy one: `api` cases with `Legacy:` ran, but nothing compared both systems on the same inputs or computed a verdict from evidence.

**Decision/Solution**
- `parity` is a gin-qa case type; a parity case needs at least one `Legacy:` reference. `gin-qa tests` neither plans nor runs it. An `api` case with `Legacy:` stays valid and does not count in a verdict.
- The guidelines declare the systems in `## Parity` (`New:` required, `Legacy:` optional, `Legacy environment:` required with `Legacy:`). Without `Legacy:` the legacy side comes from recorded outputs under `legacy/<capability>/`.
- The manifest is `<QA home>/parity/<cap>/cases.json`, shaped `{"cases": [...]}`. Entries carry `id` (unique, no `#`), `input`, the case pin `<TC-ID>@<hash8>`, `legacy` (recorded mode only, a bare file name), and `mask` entries `{regex|bytes, why}`. `fresh/cases.json` entries carry only `id` and `input`.
- `gin-qa parity {plan,run,accept,verdict}`: `run` records case results only on a full run (canary and fresh runs record none); `accept` is run by a person, never by the `/gin-qa:parity` skill; `verdict` stores nothing and computes six checks into `proven`, `partly proven`, or `not proven`.
- `compare.py` is copied byte-identical from the Anthropic `code-modernization` plugin 1.2.0 into `gin_qa/vendor/` with its Apache 2.0 license and a notice; a test pins its hash. Nothing depends on that plugin at run time.
- gin-workflow adds only `project.parity_proof` (`off` default, `warn`, `block`) and a `parity` step in `gin ship check` after `qa`, skipped unless the epic kind is `parity`, the key is on, the layout is SDD, and an installed gin-qa knows `parity`.

**Consequences**
- `gin-qa parity plan` missing rows carry only `tc` and `title`, no `hash8`: the pin of a missing case takes `hash8` from `gin-qa cases export --format json`; only stale rows give `current`. `hash8` ignores the TC-ID, so renumbering a case only rewrites the ID part of the pin.
- `gin specs assets list <cap> --format json` prints rows `{date, kind, confirmed, path, screens}`; outside the SDD layout it prints `[]` and exits 0, so screen coverage is empty there.
- Test lessons: gin-qa `_emit` JSON does not keep key order, so tests compare key sets; `qa_in_process` (`tests/gin_qa/qa_fixtures.py`) needs `through_files=True` for `parity run`, because the child process writes stdout to `sys.stderr` and a `StringIO` has no `fileno`; `fake_cli` `calls()` entries start with the program name (`["gin-qa", "parity", "verdict", ...]`).
- Open minor review findings, noted and not fixed: `accept` does not refuse a non-list `notCompared`; `--canary` resolves its path against the working directory, not the repository root (`.2`); the ship step's `next=` may name a malformed folder, and no test covers a malformed or missing `Parity with:` folder (`.4`).

**References**
- `plugins/gin-qa/src/scripts/gin_qa/parity.py` (`plan`, `load_manifest`, `_entry_findings`, `_bad_name`), `gin_qa/vendor/compare.py`, `gin_qa/cases.py` (`hash8`), `plugins/gin-qa/src/skills/parity/SKILL.md`, `plugins/gin-workflow/src/scripts/workflow_core/ship.py` (parity step), `workflow_core/project.py` (`parity_proof`)
- Tests: `tests/gin_qa/test_parity_{plan,run,accept,verdict}.py`, `tests/gin_qa/test_vendored_compare.py`, `tests/workflow_core/test_ship_cli.py` (`TestParityStep`)
- Beads: `gin-workflow-parity-proof.1` to `.7`
- Related: [qa-parity](qa-parity.md), [gin-qa-case-files](gin-qa-case-files.md), [gin-ship-cli](gin-ship-cli.md), [epic-kinds](epic-kinds.md)

**Scope**
gin-qa parity case type, commands, skill, and report section; gin-workflow ship check and `project.parity_proof`.
