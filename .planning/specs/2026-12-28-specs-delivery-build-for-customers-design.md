# Specs delivery build for customers

Epic: gin-workflow-dsu6
Kind: capability
Points: 21 (6 stories, 33 acceptance criteria, a new reviewed item store, a review page, a language switch, slide decks behind an optional python-pptx, and release manifests; larger than gin-workflow-parity-proof = 13)
Status: draft for user review.

## Goal and scope

With the SDD layout, `gin specs export` turns the living specs into one SRS HTML file (`plugins/gin-workflow/src/scripts/workflow_core/specs_export.py:522`). That file is the internal SRS: it holds every requirement, the retired ones, `Source:` paths, and code citations, in one language. A BA who sends specs to a customer copies, cleans, translates, and annotates them by hand, and has no record of what was sent.

This epic adds a delivery build beside `gin specs export`, from GitHub issue #41. It runs in four steps:

- collect: the living specs and the open changes of the default branch become units with stable ids and source hashes, through a configurable filter and a leak check;
- enrich: reviewed items per unit (screenshot annotations, use-case links, a diagram per language, translations), each `draft` or `approved`, reused while its `source_hash` matches the unit;
- render: one self-contained HTML file with a language switch, and one slide deck per language;
- release: a manifest per delivery revision, from which the HTML shows a delivery revision history.

`gin specs export` and its templates do not change. The issue's order is the track order: 1 collect, filter, leak check, and customer templates; 2 item store with status, check, and approve, annotations, and the review page; 3 translations and the language switch; 4 link and diagram items; 5 slide decks; 6 release manifests.

Out of scope: a translation that no person approved, editing specs from the review page, a PDF writer (the HTML prints from the browser, as the SRS does), and the legacy layout.

The epic has no comments.

## Requirements

### Decisions

1. The CLI lives in gin, as the subgroup `gin specs delivery` (recommended answer to Q1). gin-ba has no CLI: `plugins/gin-ba/src/` holds only `skills/`, and `/gin-ba:capture` writes through `gin specs assets add` (`plugins/gin-ba/src/skills/capture/SKILL.md:11`). The agent work of the enrich step (drafting translations, annotations, links, and translated diagrams) is a new gin-ba skill, `/gin-ba:deliver`.
2. python-pptx is an optional dependency, imported only by the deck writer, as boto3 is for the s3 attachment store (`plugins/gin-workflow/src/scripts/workflow_core/attach_s3.py:14`). The rest of the build uses the standard library.
3. A screen comes from a dated asset folder: each `### <Screen>` heading under `## As-is behaviour` of its `description.md`, which `specs_assets._screens` already reads (`plugins/gin-workflow/src/scripts/workflow_core/specs_assets.py:138`), with the image of its `Screenshot:` line (`plugins/gin-ba/src/skills/capture/references/legacy-description.md:9`).
4. The build uses a new pair of customer templates, `delivery.html` and `delivery-capability.html`, overridable per project like every template (`specs.template_text`, `plugins/gin-workflow/src/scripts/workflow_core/specs.py:251`). It reuses the Markdown converter, image embedding, one-pass `fill`, and the vendored Mermaid of the SRS export (`specs_export.py:95`, `specs_export.py:30`, `specs_export.py:495`, `specs_export.py:500`).
5. The build needs the SDD layout, as `gin specs export` does (`plugins/gin-workflow/src/scripts/workflow_core/specs_cli.py:143`).

### Collect

1. `gin specs delivery collect [--ref REF]` reads the specs folder and the changes folder at the tip of the default branch (`specs.default_base`, `specs.py:1177`), or at `--ref`, and writes nothing. Uncommitted edits and feature-branch edits never reach a customer.
2. Units and their stable ids:
   - `purpose`: `<cap>/purpose`, the `## Purpose` body of `spec.md`;
   - `requirement`: the REQ-ID, one block of `spec.md` (`specs.parse_blocks`), retired blocks left out;
   - `use-case`: `<CAP>/<slug>`, the use case id the SRS already shows;
   - `diagram`: `<cap>/diagrams/<file stem>`;
   - `screen`: `<cap>/<date>/<screen slug>`, per Decision 3;
   - a requirement added by an open change (`specs.in_flight_blocks`, `specs.py:684`) is a `requirement` unit with status `proposed`; every other unit has status `living`.
3. A requirement's `source_hash` is `specs.block_hash` (`specs.py:296`). Every other unit's `source_hash` is the SHA-256 of its text, normalized as `block_hash` does, and for a screen also of its image bytes.
4. The filter comes from the `delivery` config section:
   - `exclude`: unit id globs left out;
   - `open_changes`: `true` (default) or `false`;
   - `requirement_types`: the types kept (default all of `functional`, `non-functional`, `business-rule`);
   - `drop_sections`: `##` and `###` headings whose sections are removed from unit text (default `Open questions`);
   - `strip`: regular expressions removed from unit text at render time (default: a backticked code citation `path:line`).
   The source hash is taken before `strip`, so a stale item reflects a source change.
5. The leak check runs on the text a customer sees, after the filter, for every unit and every approved item in every language. Built-in patterns: a bead id of the project's issue prefix, a `TQ-<n>` id, an `Epic:` line, a code citation `path.ext:line`, an HTML comment, and an e-mail address. `delivery.leak_patterns` adds regular expressions. Each finding is one line `<unit or item id>: <pattern>: <excerpt>`.
6. Text output lists each unit as `<id> <kind> <status> <hash prefix>`, then the leak findings. `--format json` prints `{"ref", "units": [...], "excluded": [...], "leaks": [...]}`. Exit 1 when a leak finding exists.

### Enrich: the item store

1. Items live under `artifacts.delivery` (default `docs/delivery`), one JSON file per item under `items/`, so a review is a git diff.
2. An item has `id` (`<unit id>#<kind>`, plus `@<lang>` for a language item), `unit`, `kind`, `lang` (null for a link), `source_hash`, `status` (`draft` or `approved`), `body`, `approved_by`, and `approved_at`.
3. Kinds:
   - `translation`: the unit text in one target language;
   - `annotation`: numbered callouts on a screen image, each `{n, x, y, w, h, label}` with the box in percent of the image size and the label in the item's language;
   - `link`: a screen's use case id, checked with `specs.use_case_ref` (`specs.py:553`);
   - `diagram`: the Mermaid source of a diagram in one target language, which keeps the diagram type of the source (`specs._mermaid_types`, `specs.py:487`).
4. `gin specs delivery items set <unit> --kind KIND [--lang L] --file F` writes a `draft` item with the unit's current `source_hash`. Setting an approved item again makes it `draft`.
5. `gin specs delivery items approve <item id>... --by NAME` sets `approved`, `approved_by`, and today's date. It refuses a stale item.
6. An item is `stale` when its `source_hash` differs from the unit's. A stale item is never rendered; an approved item whose hash matches is reused by every later build.
7. `gin specs delivery items list [--status S] [--lang L]` lists items with their state (`draft`, `approved`, `stale`). `gin specs delivery items check` prints one line per draft, stale, or invalid item and per missing item: a target-language translation of a text unit, a diagram per target language, an annotation per language of a screen, and a link per screen. It exits 1 when it prints a line.
8. `gin specs delivery review [--out FILE]` writes one self-contained HTML page: each unit with its source text and, per item, its state, a preview (the annotated screenshot, a translation beside its source, the translated diagram), the stale reason, and the `items approve` command to run. The page is read-only.

### Render

1. `gin specs delivery render [--out DIR] [--decks]` writes `delivery.html` into `--out` (default `.agent-workflow/runtime/delivery`), from the customer templates.
2. The page holds every language of `delivery.languages` (default `[en]`, the first is the source language). A switch at the top shows one language at a time and needs no network; with one language there is no switch.
3. A text unit shows the source text in the source language and its approved translation in a target language. A screen shows its image with the approved annotation of that language drawn over it as numbered boxes, the legend under it, and the linked use case. A diagram uses the approved diagram item of that language.
4. A unit with no approved item for a language shows the source text marked as not translated, and the command lists it and exits 1, as the SRS export does for a missing image (`specs_cli.py:214`). A proposed requirement carries a `proposed` mark.
5. A leak finding stops the render: nothing is written and the command exits 1.
6. With `--decks`, the command also writes `deck-<lang>.pptx` per language: a title slide, then per capability a purpose slide, one slide per screen (the image, its callouts as shapes, the legend, the linked use case), one slide per diagram per the answer to Q3, and requirement slides of at most six statements each.
7. `--decks` without python-pptx exits 2 with the install command and writes nothing.

### Release

1. `gin specs delivery release [--note TEXT] [--out DIR]` runs collect, the item check, and render with `--decks`, and refuses (exit 1, nothing written) on a leak finding, a draft, stale, or missing item, an untranslated unit, or a missing image.
2. It then writes `releases/<NNN>.json` under `artifacts.delivery`, where `<NNN>` is the next three-digit revision number: the date, the source commit, the languages, the note, each unit `{id, status, source_hash}`, each item `{id, source_hash, body_hash}`, and each output `{path, sha256}`.
3. The delivery revision history of `delivery.html` lists each manifest with its revision, date, note, and the unit ids added, changed (a different `source_hash`), and removed against the previous manifest.
4. The command writes files and commits nothing.

### Configuration and docs

1. `artifacts.delivery` joins the artifact keys (`plugins/gin-workflow/src/scripts/workflow_core/schemas.py:128`), and a new `delivery` section holds `languages`, `exclude`, `open_changes`, `requirement_types`, `drop_sections`, `strip`, and `leak_patterns`.
2. Docs: the `specs delivery` rows of `docs/reference/cli.md`, the keys of `docs/reference/config.md`, `docs/guides/ba.md` and `docs/guides/sdd.md` with their `.vi.md` pairs, `docs/guides/customizing-templates.md` with its pair for the two templates, and the changelog.

## User Stories

### US-1: Collect customer content without leaks
As a BA, I want to collect the specs a customer may see, through a filter and a leak check, so that internal content never reaches the customer.

Acceptance criteria:
- `gin specs delivery collect` lists a unit for each purpose, living requirement, use case, diagram, and screen, with the ids of Collect 2.
- A requirement added by an open change on the default branch is listed with status `proposed`; with `open_changes: false` it is not listed.
- An uncommitted edit to a living spec does not change the listed `source_hash`.
- A unit matched by an `exclude` glob, and a requirement of a type not in `requirement_types`, is listed under `excluded`, not under `units`.
- A unit text that holds a bead id, a `TQ-<n>` id, or a pattern of `delivery.leak_patterns` gives a leak finding naming the unit, and the command exits 1.
- A backticked code citation removed by the default `strip` gives no leak finding.
- With the legacy layout the command exits 2.

### US-2: Review and approve items
As a BA, I want draft items, a review page, and an approve command, so that only content a person approved reaches the customer.

Acceptance criteria:
- `items set` writes a `draft` item with the unit's current `source_hash`.
- `items approve <id> --by NAME` sets `approved`, the name, and today's date.
- After the unit's source changes, `items list` shows the item as `stale`, `items approve` refuses it, and `items check` names it and exits 1.
- An approved item whose hash still matches is used by a later render with no new approval.
- `items check` names a screen with no link and a screen with no annotation in a configured language.
- An annotation box outside 0 to 100 percent, a link to an unknown use case, and a diagram item of another Mermaid type are invalid items in `items check`.
- `review` writes one HTML file that shows each item's state, its preview, and its `items approve` command, and holds no form that writes.

### US-3: Read the delivery in each language
As a customer, I want one HTML file with a language switch, so that each reader picks their language.

Acceptance criteria:
- With `languages: [en, vi]` and every item approved, `render` writes `delivery.html`, exits 0, and the switch shows each unit in English and in Vietnamese.
- With one language the page has no switch.
- A unit with no approved Vietnamese translation shows the English text marked as not translated, is listed, and the command exits 1.
- A draft translation is never shown.
- A screen shows its approved annotation boxes, numbered as in the legend, in the selected language.
- A leak finding in an approved translation stops the render, and no file is written.
- The page opens with the network off and draws its diagrams.

### US-4: Link screens and translate diagrams
As a BA, I want each screen linked to a use case and each diagram drawn in each language, so that the customer follows a screen to its behaviour.

Acceptance criteria:
- A screen with an approved link shows the use case title as a link to that use case on the page.
- A diagram with an approved diagram item in Vietnamese draws the Vietnamese source in the Vietnamese view and the source file in the English view.
- A diagram with no approved item for a language is listed by `render` as not translated.

### US-5: Present the delivery as slides
As a BA, I want one slide deck per language, so that I present the delivery at a customer meeting.

Acceptance criteria:
- With python-pptx installed, `render --decks` writes `deck-en.pptx` and `deck-vi.pptx`.
- A deck holds a title slide, a purpose slide per capability, a slide per screen with its callouts and legend, and requirement slides of at most six statements.
- Without python-pptx, `render --decks` exits 2, prints the install command, and writes no file.
- `render` without `--decks` does not import python-pptx.

### US-6: Keep a delivery revision history
As a BA, I want a manifest for each delivery, so that I know what each customer revision held and what changed since the last one.

Acceptance criteria:
- `release` with a clean build writes `releases/001.json` with the source commit, the languages, the units with their hashes, the items, and the SHA-256 of each output file.
- A second `release` after one requirement changes writes `releases/002.json`, and the revision history of `delivery.html` lists that REQ-ID as changed in revision 002.
- `release` with a draft item, a stale item, an untranslated unit, or a leak finding exits 1 and writes no manifest.
- The SHA-256 in the manifest matches the output file it names.
- `release` commits nothing.

## Errors and compatibility

- `gin specs export`, `srs.html`, and `srs-capability.html` do not change; the SRS stays the internal document.
- Exit codes follow the specs CLI: 0 ok; 1 findings (leaks, draft, stale, missing, or invalid items, untranslated units, missing images, a refused release); 2 usage or environment error (legacy layout, unknown unit or item, a `--out` outside the repository, python-pptx missing for `--decks`).
- A project without a `delivery` section builds in one language, `en`, with the default filter.
- The new config keys are optional; a config without them stays valid.

## Testing

- `tests/workflow_core/test_specs_delivery.py`, beside `test_specs_export.py` and `test_specs_assets.py`: a fixture repository with two capabilities, a dated capture folder with two screens, a use case, a diagram, an open change, and a commit on `main`, covers each acceptance criterion of US-1 to US-4 and US-6.
- The deck tests of US-5 run when python-pptx imports and are skipped otherwise; the test of the missing dependency hides the module and runs always.
- A test of `/gin-ba:deliver` checks that the skill names only `gin specs delivery` commands that exist.
- `test_docs_coverage` and `test_token_budget` pass.

## Assumptions

- Collect reads the default branch tip, not the working tree; `--ref` builds from another commit.
- Items are one JSON file each under `docs/delivery/items/`, committed by the BA with the review.
- Annotation items are per language; the skill copies the boxes of the source-language item and translates the labels, and each language is approved on its own.
- A screen's `source_hash` covers its section text and its image, so a new screenshot makes its annotation stale.
- The rendered files go to `.agent-workflow/runtime/delivery` by default and are not committed; the committed manifest holds their hashes.
- The revision number is a three-digit sequence; a release never rewrites an earlier manifest.
- The bead id pattern of the leak check uses the issue prefix that `gin task config get issue_prefix` reads, and is left out when it cannot be read.
- Adding the keys needs no `schema_version` change and no migration.

## Open Questions

- Q1: Where does the command live? Recommended: a `gin specs delivery` subgroup. Other options: flags on `gin specs export`, or a top-level `gin delivery` group.
- Q2: How does a reviewer approve? Recommended: `items approve` on the CLI, run by the person or by the skill on their explicit approval. Other option: the review page downloads a decisions file that a CLI command imports.
- Q3: How do diagrams reach a slide deck? Recommended: a diagram slide only when `mmdc` (Mermaid CLI) is on PATH at render time, else the diagram is listed as left out. Other options: no diagrams in decks, or require `mmdc` for `--decks`.
- Q4: One epic or two? Recommended: one epic of 21 points, six tracks in the issue's order. Other option: split into collect, render, and release (steps 1 and 6) and enrich with decks (steps 2 to 5).

## Open Technical Questions

- TQ-1: Which commit does `gin specs delivery collect` read without `--ref`? Collect 1 says "the tip of the default branch" but cites `specs.default_base` (`plugins/gin-workflow/src/scripts/workflow_core/specs.py:1177-1182`), which returns the merge-base of HEAD with `main` or `master`; on a feature branch the two commits differ. Options: (a, recommended) the tip of `main`, else of `master`, the branches `default_base` tries, so a build on any branch holds exactly what is merged; (b) `specs.default_base`, the merge-base of HEAD and the default branch.
  Decision: option (a): the tip of `main`, else of `master`, the branches `default_base` tries, so a build on any branch holds exactly what is merged.
