# Plan: Specs delivery build for customers

Epic: gin-workflow-dsu6
Spec: `.planning/specs/2026-12-28-specs-delivery-build-for-customers-design.md`

## Objective

A BA builds what a customer may see from the living specs of the default branch: `gin specs delivery collect` lists the units through the filter and the leak check, `items` stores the reviewed translations, annotations, links, and diagrams, `review` shows them for approval, `render` writes one self-contained HTML file with a language switch (and with `--decks` one slide deck per language), and `release` writes a manifest per delivery revision that the HTML lists as its revision history. `gin specs export` and its templates do not change. Every acceptance criterion of US-1 to US-6 has a passing test, and `/gin-ba:deliver` drives the commands.

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: `gin specs export` writes the internal SRS (`plugins/gin-workflow/src/scripts/workflow_core/specs_export.py:522-563`): every requirement, retired ones, `Source:` paths, and code citations, in one language. A BA who sends specs to a customer copies, cleans, translates, and annotates them by hand and keeps no record of what was sent.
- Success criteria: the 33 acceptance criteria of US-1 to US-6 of the spec, each covered by a named test below; `tests/workflow_core/test_docs_coverage.py`, `tests/workflow_core/test_token_budget.py`, and `tests/gin_ba/test_ba_packaging.py` pass.
- Constraints:
  - The build needs `artifacts.layout: sdd` (spec Decision 5), as `gin specs export` does (`specs_cli.py:143`); the legacy layout exits 2.
  - Exit codes follow the specs CLI (`specs_cli.py:1`, `specs_cli.py:259-271`): 0 ok, 1 findings, 2 usage or environment error.
  - The standard library only, except python-pptx, imported only by the deck writer, as boto3 is for the s3 store (`attach_s3.py:14-22`).
  - `plugins/gin-workflow/src` never names `gin-ba` (`tests/gin_ba/test_ba_packaging.py:111-116`), in code, docstrings, templates, or messages.
  - A config without the new keys stays valid; no `schema_version` change and no migration (spec Assumptions). The top level of the config schema already allows unknown sections (`schemas.py:325`); `artifacts` lists its keys (`schemas.py:130-133`).
- Non-goals: a translation no person approved, editing specs from the review page, a PDF writer, the legacy layout, and any change to `gin specs export`, `srs.html`, or `srs-capability.html`.

## Approach Options
### Option 1: A `gin specs delivery` subgroup over a snapshot of the default branch
- Summary: new modules beside `specs_export.py`; `collect` extracts the specs and changes folders of one commit into a temporary folder and runs the existing readers (`specs.living_blocks`, `specs.in_flight_blocks`, `specs_assets._screens`) on it; items and manifests are JSON files under `artifacts.delivery`; render reuses the converter, `Embed`, `fill`, and the vendored Mermaid of the SRS export.
- Pros: one code path for living and proposed content; uncommitted edits never reach a customer; the existing readers stay the single parser of the spec format; a review is a git diff of item files.
- Cons: one temporary extraction per command; items are read from the working tree while specs come from a commit.

### Option 2: Flags on `gin specs export`
- Summary: `--customer`, `--lang`, and `--decks` on the existing command, reading the working tree.
- Pros: fewer commands.
- Cons: mixes the internal SRS with the customer build, which the spec keeps apart; no place for the item store or releases; reads uncommitted edits.

### Recommended Approach
- Selected option: Option 1.
- Rationale: spec Decision 1 chooses the subgroup, and Collect 1 requires a committed source.

## Scope
- In scope: the six steps of the spec in the issue's order (Tracks 1 to 6), then the gin-ba skill `/gin-ba:deliver` and the guides (Track 7).
- Out of scope: the non-goals above; a version bump (the release steps of `docs/contributing.md`).

## Decisions

From the spec, kept as written:

- D1. The CLI is the subgroup `gin specs delivery` in gin; the agent work of the enrich step is the new gin-ba skill `/gin-ba:deliver` (spec Decision 1).
- D2. python-pptx is optional and imported only by the deck writer (spec Decision 2).
- D3. A screen is each `### <Screen>` heading under `## As-is behaviour` of a dated folder's `description.md`, read by `specs_assets._screens` (`specs_assets.py:138-154`), with the image of its `Screenshot:` line (`plugins/gin-ba/src/skills/capture/references/legacy-description.md:44`) (spec Decision 3).
- D4. Two new customer templates, `delivery.html` and `delivery-capability.html`, overridable through `specs.template_text` (`specs.py:251-257`); render reuses `markdown_html`, `Embed`, `fill`, `mermaid_script`, and `_template` of `specs_export.py:95`, `:29-45`, `:495-497`, `:500-508`, `:511-519` (spec Decision 4).
- D5. The build needs the SDD layout (spec Decision 5).

From the spec's recommended answers to its open questions (listed as assumed in the result):

- D6. A reviewer approves on the CLI with `items approve`, run by the person or by the skill on their explicit approval; the review page is read-only (spec Q2).
- D7. A deck has a diagram slide only when `mmdc` resolves through `executables.tool("mmdc", root)` (`executables.py:68-73`) at render time; otherwise the diagram is listed as `left out of deck-<lang>.pptx: <unit id>` on stderr, which is not a finding and does not change the exit code (spec Q3).
- D8. One epic, six tracks in the issue's order plus a closing docs and skill track (spec Q4).

Added by this plan:

- D9. Without `--ref`, collect reads the tip of `main`, else of `master` (the branches `specs.default_base` tries, `specs.py:1177-1182`), as decided in TQ-1 of the spec (option a). `--ref` takes any commit-ish. The resolved full commit hash is the `ref` of the JSON output and the `source_commit` of a manifest. A ref that does not resolve exits 2.
- D10. The snapshot: `git ls-tree` checks which of `artifacts.specs` and `artifacts.changes` exist at the commit, `git archive --format=tar <commit> -- <those paths>` streams them, and `tarfile` extracts regular files and folders into a `tempfile.TemporaryDirectory`, refusing a link or a member path outside it (no reliance on `filter="data"`). The existing readers then run with that folder as the root and the same `cfg`.
- D11. Items, manifests, and the `delivery` config are read from the working tree.
- D12. Units, in this order per capability (capabilities sorted): `purpose`, `use-case` (sorted by slug), `diagram` (sorted by stem), `screen` (folders oldest first, screens in heading order), `requirement` (living in spec order, then proposed by REQ-ID). A use case id is `<cap>/<slug>`, as the SRS shows it, confirmed by the user's answer: `<cap>` is the capability folder name and `<slug>` the use case file stem, the id `_with_id` writes (`specs_export.py:431-433`) and the section anchor `<cap>-<slug>` uses (`specs_export.py:336`); the spec's `<CAP>/<slug>` in Collect 2 means this id, not an uppercased one; a use case whose slug is `purpose` collides with the purpose unit and collect exits 2 naming the file. A screen slug is the heading lowercased with each run of characters outside `[a-z0-9]` turned into `-`, trimmed of `-`; two screens of one folder with the same slug exit 2.
- D13. Unit text: `purpose` is the `## Purpose` body (`specs_export._section`, `specs_export.py:170-172`); `requirement` is `Block.text`; `use-case` is the file text; `diagram` is the file text, Mermaid blocks included; `screen` is its `### ` section up to the next `###` or `##` heading, without the `Screenshot: \`<path>\`.` sentence. Every screen is a text unit like purpose, requirement, and use case; a diagram is not (it takes diagram items). Every dated folder with an `## As-is behaviour` section counts, confirmed or not; an `exclude` glob leaves a folder out.
- D14. `source_hash`: a requirement uses `specs.block_hash(Block.text)` (`specs.py:296-302`); every other unit uses `specs.block_hash` of its text after `drop_sections`; a screen uses `sha256(block_hash(text).encode() + b"\n" + image_bytes)`, and only the text part when the image is missing (render then lists the missing image). `strip` never enters a hash.
- D15. Leak patterns, applied to the shown text (after `drop_sections` and `strip`): bead id `\b<re.escape(prefix)>-[0-9a-z][0-9a-z-]*(?:\.\d+)*\b` with the prefix from `specs._bd(root, ["config", "get", "issue_prefix"])` (`specs.py:1154-1174`; `gin task config get issue_prefix` prints `gin-workflow` here), left out when that call raises `SpecsError`; `\bTQ-\d+\b`; `(?m)^Epic:`; code citation `[\w./-]+\.\w+:\d+`; `<!--`; e-mail `[\w.+-]+@[\w-]+(?:\.[\w-]+)+`. Pattern names in findings: `bead id`, `technical question`, `epic line`, `code citation`, `html comment`, `email`, and `leak_patterns[<i>]`. The excerpt is the match with up to 20 characters each side, whitespace joined. An invalid regular expression in `strip` or `leak_patterns` exits 2.
- D16. Item files: `<artifacts.delivery>/items/<unit id>/<kind>.json`, or `<kind>.<lang>.json` for a language item, the unit id's `/` as folders. Each file is a JSON object with the keys of spec Item store 2, written sorted with two-space indent and a trailing newline.
- D17. Item bodies: `translation` a Markdown string; `annotation` a list of `{n, x, y, w, h, label}` with `n` 1, 2, 3, ... in order, `x`, `y`, `w`, `h` numbers with `0 <= x`, `0 <= y`, `w > 0`, `h > 0`, `x + w <= 100`, `y + h <= 100`, `label` a non-empty string; `link` a use case id `<cap>/<slug>` (a bare slug means the screen's capability, `specs.use_case_ref`, `specs.py:553-560`) that names a use case unit; `diagram` the diagram file's Markdown in the target language, whose `specs._mermaid_types` (`specs.py:487-494`) equals that of the source. `items set --file F` reads JSON for `annotation` and text for the others (a link is its stripped text).
- D18. Languages: `delivery.languages[0]` is the source language. `translation` and `diagram` items take a target language (`languages[1:]`); `annotation` takes any configured language, the source one included; `link` takes none. A wrong or missing `--lang` exits 2, and so does an unknown unit or item id.
- D19. `items approve` refuses a stale or invalid item: it prints one line per refused id, approves none of the given ids, and exits 1. `approved_at` is today's ISO date.
- D20. The review page is built in code, not from a template, so the customer template pair stays the only new templates; default `--out` is `.agent-workflow/runtime/delivery/review.html`, gitignored through `.agent-workflow/.gitignore:4`. It holds no `<form>`, `<input>`, `<button>`, or `fetch(`.
- D21. Render builds every output file in memory, then writes. Any finding (leak, untranslated, missing image) or a missing dependency writes nothing. An `--out` outside the repository exits 2, as export does (`specs_export.py:534-536`).
- D22. The language switch: each translatable block is emitted once per language as `<div class="l10n" lang="<code>">`; CSS in the template hides every language but the one named by `data-lang` on `<html>`, which defaults to the source language, and a small inline script in the template sets it from the switch's buttons (one per language code, uppercased). With one language the `{{switch}}` placeholder is empty. UI labels (`not translated`, `proposed`, section headings) are template or English text, not translated.
- D23. Chapter titles and the document title (`root.name`, as export) stay in the source language in every view.
- D24. A deck slide box is the annotation box scaled to the placed image: `left = img_left + x/100 * img_width`, and so on. Requirement slides hold at most six statements, `specs.statement` (`specs.py:310`) of each block, in unit order.
- D25. `release` renders into `--out` (default as render), then writes `releases/<NNN>.json`. The pending revision (number, date, note, and its unit diff against the newest manifest) is part of the history that `delivery.html` shows, so the file named in manifest NNN lists revision NNN. Revisions are three-digit, the next after the highest existing file; a release never rewrites a manifest. `body_hash` is the SHA-256 of `json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))`. Output paths are relative to the repository root.
- D26. `delivery.html` revision history columns: Revision, Date, Note, Added, Changed, Removed; `Changed` lists unit ids whose `source_hash` differs from the previous manifest.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Each track builds on the modules and CLI wiring of the one before, and all of them edit specs_cli.py and docs/reference/cli.md.
```

## Tasks
### Track 1: Collect, filter, leak check, config, and customer templates
- **Dependencies**: none
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery.py` (snapshot, units, filter, leak check, collect)
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_cli.py` (the `delivery` subcommands)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_cli.py:14-73,143` (the `delivery` subparser group, dispatch after the layout check)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs.py:22-25` (`"delivery": "docs/delivery"` in `SDD_DEFAULTS`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schemas.py:121-133,308-315` (`artifacts.delivery`, the `delivery` section)
  - Create `plugins/gin-workflow/src/templates/delivery.html`
  - Create `plugins/gin-workflow/src/templates/delivery-capability.html`
  - Modify `docs/reference/cli.md:254-290` (the `delivery collect` row)
  - Modify `docs/reference/config.md:123-138,194-196` (`artifacts.delivery`, and a new `### delivery` section after `### qa`)
  - Create `tests/workflow_core/delivery_fixtures.py` (the fixture repository)
  - Create `tests/workflow_core/test_specs_delivery.py`
  - Test `tests/workflow_core/test_config_examples.py`
- **Provider role**: `backend`
- **Model:** `opus`
- **Effort:** `high`
- **Why:** sets the unit model every later track reads, with git plumbing, five unit kinds, a filter, and a leak check full of edge cases.
- **Acceptance criteria**: the tests below pass; `gin specs delivery collect` matches Collect 1 to 6 of the spec; `gin specs export` tests pass unchanged; review approved.
- **Estimated complexity**: high
- **Decisions**: D1, D5, D9 to D15, D21 (`--out` rule reused later). The `delivery` schema: `languages` (array, `minItems: 1`, unique, items matching `^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$`), `exclude`, `drop_sections`, `strip`, `leak_patterns` (arrays of non-empty strings), `open_changes` (boolean), `requirement_types` (unique array of `functional`, `non-functional`, `business-rule`), `additionalProperties: false`. Defaults: `languages: [en]`, `exclude: []`, `open_changes: true`, all three types, `drop_sections: [Open questions]`, `strip: ["`[^`\\s]+:\\d+`"]`, `leak_patterns: []`. `drop_sections` removes a `##` or `###` section whose heading text equals an entry, up to the next heading of the same or a higher level. `exclude` globs use `fnmatch.fnmatchcase` on unit ids; an excluded entry is `{id, kind, reason}` with reason `exclude: <glob>` or `requirement_types`. Proposed requirements are left out silently when `open_changes` is false. The templates hold the placeholders Track 3 fills (`delivery.html`: `{{title}}`, `{{date}}`, `{{switch}}`, `{{toc}}`, `{{chapters}}`, `{{history}}`, `{{mermaid}}`; `delivery-capability.html`: `{{cap}}`, `{{capability}}`, `{{purpose}}`, `{{screens}}`, `{{use_cases}}`, `{{diagrams}}`, `{{requirements}}`), the CSS of D22 and of annotation boxes, and the switch script; no network reference.
- **Interfaces**:
  - `specs_delivery.Unit` (frozen dataclass): `id: str`, `kind: str` (`purpose`, `requirement`, `use-case`, `diagram`, `screen`), `cap: str`, `status: str` (`living`, `proposed`), `title: str`, `text: str` (after `drop_sections`, before `strip`), `source_hash: str`, `path: Path` (in the snapshot), `image: Path | None`.
  - `specs_delivery.delivery_config(config: Mapping[str, Any]) -> dict[str, Any]`.
  - `specs_delivery.default_ref(root: Path) -> str`.
  - `specs_delivery.snapshot(root: Path, cfg: Mapping[str, Any], ref: str | None) -> ContextManager[Snapshot]`, `Snapshot(tree: Path, commit: str)`.
  - `specs_delivery.units(snap: Snapshot, cfg, dcfg) -> tuple[list[Unit], list[dict[str, str]]]`.
  - `specs_delivery.shown(text: str, dcfg) -> str` (applies `strip`).
  - `specs_delivery.leak_patterns(root: Path, dcfg) -> list[tuple[str, re.Pattern[str]]]`.
  - `specs_delivery.leaks(entries: Iterable[tuple[str, str]], patterns) -> list[str]`.
  - `specs_delivery.collect(root, config, cfg, ref: str | None) -> dict` with `ref`, `units` (`{id, kind, cap, status, title, source_hash}`), `excluded`, `leaks`.
  - `specs_delivery_cli.add_parser(sub, common)` and `specs_delivery_cli.run(root, config, cfg, args) -> int`.
  - CLI: `gin specs delivery collect [--ref REF] [--format text|json]`.
- **Tests** (`test_specs_delivery.py`, class `CollectTests`, on the fixture of the spec's Testing section: two capabilities, a dated capture folder with two screens and their images, a use case, a diagram, an open change, a commit on `main`):
  - `test_lists_each_unit_kind_with_stable_ids` (US-1 AC1): ids and kinds of every unit, the use case id `<cap>/<slug>` with the capability folder name as written (D12); text output lines `<id> <kind> <status> <hash prefix>`.
  - `test_open_change_requirement_is_proposed` and `test_open_changes_false_leaves_it_out` (US-1 AC2).
  - `test_uncommitted_edit_does_not_change_the_hash` (US-1 AC3), and `test_ref_reads_another_commit`.
  - `test_default_ref_is_the_tip_of_main_from_a_feature_branch` (D9).
  - `test_exclude_glob_and_requirement_types_go_to_excluded` (US-1 AC4).
  - `test_bead_id_tq_and_custom_pattern_are_leaks` (US-1 AC5): finding lines `<id>: <pattern>: <excerpt>`, exit 1.
  - `test_backticked_citation_is_stripped_and_no_leak` (US-1 AC6), and `test_hash_is_taken_before_strip`.
  - `test_drop_sections_removes_open_questions`.
  - `test_screen_hash_covers_its_image`.
  - `test_legacy_layout_exits_2` (US-1 AC7), `test_unknown_ref_exits_2`, `test_invalid_regex_exits_2`.
  - `test_snapshot_refuses_a_symlink_member`.
  - `test_json_output_keys`: exactly `ref`, `units`, `excluded`, `leaks`.
  - `test_templates_resolve_and_hold_their_placeholders`: `gin specs template delivery.html` and `delivery-capability.html` print them, with every placeholder above and no `http` reference.
  - In `test_config_examples.py` (or the schema test it uses): a config with every `delivery` key and `artifacts.delivery` validates; an unknown `delivery` key does not.

### Track 2: Item store, annotations, and the review page
- **Dependencies**: Track 1
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_items.py`
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_review.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_cli.py` (`items set`, `items approve`, `items list`, `items check`, `review`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery.py` (approved items enter the leak check)
  - Modify `docs/reference/cli.md:254-290` (the `delivery items` and `delivery review` rows)
  - Test `tests/workflow_core/test_specs_delivery.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** bounded module with a precise spec, but many states and validation edge cases (stale, invalid, refused approvals, missing items).
- **Acceptance criteria**: the tests below pass; the item store holds all four kinds generically, with `annotation` validation and missing-annotation checks; review approved.
- **Estimated complexity**: medium
- **Decisions**: D6, D11, D16 to D20. `items set` keeps no approval fields on a new draft (`approved_by` and `approved_at` null). `items list` text: `<item id> <state>`; JSON: a list of item objects plus `state`. `items check` line forms: `draft: <id>`, `stale: <id>`, `invalid: <id>: <reason>`, `missing: <unit id>#<kind>[@<lang>]`, sorted by unit order. An unreadable or malformed item file is `invalid: <path>: <reason>`. The leak check of `collect` adds each approved, not stale item: the shown text of a translation and a diagram, each label of an annotation. This track's missing lines: an annotation per configured language of each screen.
- **Interfaces**:
  - `specs_delivery_items.KINDS = ("translation", "annotation", "link", "diagram")`.
  - `specs_delivery_items.Item` (dataclass): `id`, `unit`, `kind`, `lang: str | None`, `source_hash`, `status`, `body: Any`, `approved_by: str | None`, `approved_at: str | None`.
  - `item_id(unit: str, kind: str, lang: str | None) -> str`, `item_path(root, cfg, item_id) -> Path`.
  - `load_items(root, cfg) -> tuple[list[Item], list[str]]` (items, invalid-file lines).
  - `set_item(root, cfg, unit: Unit, kind, lang, body, languages) -> Item`.
  - `approve(root, cfg, ids, by: str, units: Mapping[str, Unit], languages, today: date | None = None) -> tuple[list[Item], list[str]]`.
  - `state(item, units) -> str` (`draft`, `approved`, `stale`).
  - `invalid(item, unit, units, languages) -> list[str]`.
  - `check(items, units, languages) -> list[str]`.
  - `specs_delivery_review.review(root, config, cfg, out: str | None, ref: str | None) -> dict` with `path`.
  - CLI: `items set <unit> --kind KIND [--lang L] --file F`, `items approve <id>... --by NAME`, `items list [--status S] [--lang L]`, `items check`, `review [--out FILE]`, each with `--ref` passed to collect.
- **Tests** (class `ItemTests`):
  - `test_set_writes_a_draft_with_the_current_hash` (US-2 AC1), and `test_set_on_an_approved_item_makes_it_draft`.
  - `test_approve_sets_name_and_today` (US-2 AC2).
  - `test_changed_source_makes_the_item_stale_everywhere` (US-2 AC3): `list` shows `stale`, `approve` exits 1, `check` names it and exits 1.
  - `test_matching_approved_item_needs_no_new_approval` (US-2 AC4, the store half; Track 3 adds the render half).
  - `test_check_names_a_screen_without_an_annotation_per_language` (US-2 AC5, annotation half).
  - `test_annotation_box_outside_0_100_is_invalid` (US-2 AC6, annotation part), with `n` out of order and an empty label.
  - `test_unknown_unit_or_wrong_lang_exits_2`.
  - `test_approved_annotation_label_leak_is_a_collect_finding`.
  - `test_review_page_shows_state_preview_and_approve_command` (US-2 AC7): one HTML file, each item's state, an annotated screenshot preview, the `gin specs delivery items approve <id> --by` line, a stale reason, and none of `<form`, `<input`, `<button`, `fetch(`.

### Track 3: Translations and the language switch
- **Dependencies**: Track 2
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_render.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_items.py` (translation validation and missing translations)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_review.py` (a translation beside its source)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_cli.py` (`render`)
  - Modify `plugins/gin-workflow/src/templates/delivery.html`
  - Modify `plugins/gin-workflow/src/templates/delivery-capability.html`
  - Modify `docs/reference/cli.md:254-290` (the `delivery render` row)
  - Test `tests/workflow_core/test_specs_delivery.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** bounded rendering over existing helpers, with several rules that must hold together (no write on any finding, per-language fallback marks, offline diagrams).
- **Acceptance criteria**: the tests below pass; `render` matches Render 1 to 5 of the spec; review approved.
- **Estimated complexity**: medium
- **Decisions**: D4, D21 to D23. A text unit in a target language shows its approved translation; without one it shows the source text inside `<div class="untranslated">` with the label `not translated` and the command prints `not translated: <unit id> (<lang>)` and exits 1. A proposed requirement carries `<span class="proposed">proposed</span>` in every language. A screen shows its image (embedded through `Embed`, read from the snapshot) with the approved annotation of the view's language as absolutely positioned numbered boxes in percent and an `<ol class="legend">` under it; a screen without an approved annotation in a language shows the image without boxes and is listed as `not translated: <screen id>#annotation (<lang>)`. Missing images print `missing image: ...` and exit 1, as export (`specs_cli.py:207-214`). Shown text passes `strip` before Markdown conversion. The `history` placeholder is empty until Track 6. Missing translation lines join `items check`.
- **Interfaces**:
  - `specs_delivery_render.Build` (dataclass): `files: dict[Path, bytes]`, `untranslated: list[str]`, `missing: list[str]`, `leaks: list[str]`, `left_out: list[str]`.
  - `build(root, config, cfg, out: str | None, *, ref: str | None = None, decks: bool = False, pending: Mapping[str, Any] | None = None) -> Build`.
  - `write(build: Build) -> None`.
  - `render(root, config, cfg, out, *, ref=None, decks=False) -> dict` with `path`, `untranslated`, `missing`, `leaks`.
  - CLI: `render [--out DIR] [--decks] [--ref REF]`.
- **Tests** (class `RenderTests`):
  - `test_two_languages_all_approved_render_and_exit_0` (US-3 AC1): `delivery.html` holds each unit in an `en` and a `vi` block.
  - `test_one_language_has_no_switch` (US-3 AC2).
  - `test_missing_translation_shows_source_marked_and_exits_1` (US-3 AC3).
  - `test_draft_translation_is_never_shown` (US-3 AC4).
  - `test_screen_boxes_match_the_legend_numbers` (US-3 AC5).
  - `test_leak_in_an_approved_translation_writes_nothing` (US-3 AC6).
  - `test_page_is_offline_and_embeds_mermaid` (US-3 AC7): no `http://` or `https://` `src` or `href` to a script or style, and the vendored Mermaid is inline when a diagram is present.
  - `test_render_reuses_an_approved_item_without_new_approval` (US-2 AC4, the render half).
  - `test_proposed_requirement_is_marked`.
  - `test_out_outside_the_repository_exits_2`.
  - `test_export_output_is_unchanged`: `gin specs export --all` of the fixture is byte-identical before and after the delivery templates exist.

### Track 4: Link and diagram items
- **Dependencies**: Track 3
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_items.py` (link and diagram validation, missing links and diagrams)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_render.py` (linked use case, diagram per language)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_review.py` (the translated diagram preview)
  - Test `tests/workflow_core/test_specs_delivery.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** two more item kinds on the store and renderer that already exist; the validation rules are given.
- **Acceptance criteria**: the tests below pass; review approved.
- **Estimated complexity**: low
- **Decisions**: D17. A screen with an approved link shows `<a href="#<cap>-<slug>">` with the linked use case's title (its `# ` heading, else its slug) in each language view; the use case section carries that id. A diagram's source-language view draws the source file; a target-language view draws the approved diagram item, else the source file marked `not translated` and listed by `render`. Missing lines: a link per screen; a diagram per diagram unit per target language. `items check` reports a link to an unknown use case and a diagram item whose Mermaid types differ as invalid.
- **Interfaces**: no new public names; `invalid` and `check` cover `link` and `diagram`.
- **Tests** (class `LinkDiagramTests`):
  - `test_check_names_a_screen_without_a_link` (US-2 AC5, link half).
  - `test_link_to_unknown_use_case_and_other_mermaid_type_are_invalid` (US-2 AC6, the other two parts).
  - `test_linked_screen_shows_the_use_case_title_as_a_link` (US-4 AC1).
  - `test_vietnamese_diagram_in_vi_view_and_source_in_en_view` (US-4 AC2).
  - `test_diagram_without_approved_item_is_listed_as_not_translated` (US-4 AC3).

### Track 5: Slide decks
- **Dependencies**: Track 4
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_deck.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_render.py` (`decks=True` adds the deck bytes)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_cli.py` (exit 2 on `DependencyUnavailableError`)
  - Modify `docs/reference/cli.md:254-290` (`--decks` on the `delivery render` row)
  - Test `tests/workflow_core/test_specs_delivery_deck.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a self-contained writer over an optional library, following the boto3 pattern; the slide list and box scaling are fixed.
- **Acceptance criteria**: the tests below pass, the python-pptx ones where it imports; `render` without `--decks` never imports `pptx`; review approved.
- **Estimated complexity**: medium
- **Decisions**: D2, D7, D24. `require_pptx()` mirrors `attach_s3.require_boto3` (`attach_s3.py:14-22`) and raises `models.DependencyUnavailableError` with `Install it with: python3 -m pip install python-pptx`; `render --decks` calls it before building anything, so nothing is written, and the CLI exits 2 with that message on stderr. Decks are 16:9, saved to `BytesIO` and added to `Build.files` as `deck-<lang>.pptx`. Slide order: a title slide (document title and date), then per capability a purpose slide, one slide per screen (image fitted to the slide, a rectangle with its number per box, the legend as a text box, the linked use case title), one slide per diagram when `mmdc` resolves (the language's Mermaid source written to a temporary `.mmd` and rendered with `mmdc -i <in> -o <out>.png`; a non-zero exit lists the diagram as left out), and requirement slides of at most six statements. Text in a slide uses the same approved items and fallbacks as the HTML.
- **Interfaces**:
  - `specs_delivery_deck.require_pptx() -> ModuleType`.
  - `specs_delivery_deck.deck(lang: str, title: str, date: str, chapters: Sequence[Mapping[str, Any]], mmdc: str | None) -> tuple[bytes, list[str]]` (deck bytes, left-out diagram ids).
- **Tests** (`test_specs_delivery_deck.py`; classes needing python-pptx use `unittest.skipUnless(importlib.util.find_spec("pptx"), ...)`):
  - `test_render_decks_writes_one_deck_per_language` (US-5 AC1).
  - `test_deck_slides_title_purpose_screens_and_six_statement_requirements` (US-5 AC2), reading the deck back with python-pptx.
  - `test_missing_pptx_exits_2_with_install_command_and_writes_nothing` (US-5 AC3), with `sys.modules["pptx"] = None` patched; runs always.
  - `test_render_without_decks_does_not_import_pptx` (US-5 AC4): a subprocess runs the render and prints whether `pptx` is in `sys.modules`; runs always.
  - `test_diagram_left_out_without_mmdc`: `executables.tool` patched to return None; the stderr line names the diagram and the exit code is unchanged.

### Track 6: Release manifests and the revision history
- **Dependencies**: Track 5
- **Files**:
  - Create `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_release.py`
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_render.py` (fill `{{history}}` from the manifests and the pending revision)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery_cli.py` (`release`)
  - Modify `docs/reference/cli.md:254-290` (the `delivery release` row)
  - Test `tests/workflow_core/test_specs_delivery.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** many refusal conditions that must leave nothing written, a history that includes the revision being written, and hashes that must match the files.
- **Acceptance criteria**: the tests below pass; `release` matches Release 1 to 4 of the spec; review approved.
- **Estimated complexity**: medium
- **Decisions**: D25, D26. `release` runs collect, `items check`, and the render build with `decks=True`; it refuses with exit 1 and writes nothing on a leak, a draft, stale, invalid, or missing item, an untranslated unit, or a missing image, printing each line; without python-pptx it exits 2 (Release 1 renders with `--decks`). After the outputs are written it writes the manifest with `atomic_write_many` (`atomic.py`, as `specs_assets.confirm` does at `specs_assets.py:131`). Manifest keys: `revision` (`"001"`), `date`, `source_commit`, `languages`, `note` (null without `--note`), `units` `[{id, status, source_hash}]`, `items` `[{id, source_hash, body_hash}]` of the approved items used, `outputs` `[{path, sha256}]`. Plain `render` shows the history of the existing manifests only. It runs no git command that writes.
- **Interfaces**:
  - `specs_delivery_release.manifests(root, cfg) -> list[dict]` (oldest first).
  - `specs_delivery_release.diff(previous: Mapping | None, units: Sequence[Mapping]) -> dict[str, list[str]]` with `added`, `changed`, `removed`.
  - `specs_delivery_release.release(root, config, cfg, out: str | None, note: str | None, ref: str | None = None, today: date | None = None) -> dict` with `manifest`, `outputs`, `findings`.
  - CLI: `release [--note TEXT] [--out DIR] [--ref REF]`.
- **Tests** (class `ReleaseTests`; the clean-build ones need python-pptx and skip without it):
  - `test_first_release_writes_001_with_commit_languages_units_items_and_hashes` (US-6 AC1).
  - `test_second_release_lists_the_changed_req_in_revision_002` (US-6 AC2): a requirement changes, its translation is re-approved, `releases/002.json` exists, and `delivery.html` lists the REQ-ID under Changed for 002.
  - `test_refuses_draft_stale_untranslated_or_leak_and_writes_no_manifest` (US-6 AC3), one subtest per cause; runs without python-pptx by checking refusals before the deck build.
  - `test_manifest_sha256_matches_each_output` (US-6 AC4).
  - `test_release_commits_nothing` (US-6 AC5): `git rev-parse HEAD` and `git status --porcelain` of tracked files are unchanged except the new manifest.
  - `test_diff_added_changed_removed`: a pure test of `diff`.

### Track 7: The `/gin-ba:deliver` skill and the guides
- **Dependencies**: Track 6
- **Files**:
  - Create `plugins/gin-ba/src/skills/deliver/SKILL.md`
  - Modify `tests/gin_ba/test_ba_packaging.py:36-52` (the `deliver` skill in the expected set, its links) and add the command test
  - Modify `docs/reference/skills.md:81-89` (the `deliver` row)
  - Modify `docs/reference/skills.vi.md` (Vietnamese twin)
  - Modify `docs/guides/ba.md:87-92` (a step after Export and explain: build a delivery)
  - Modify `docs/guides/ba.vi.md` (Vietnamese twin)
  - Modify `docs/guides/sdd.md:164-188` (a section after Exporting an SRS: Delivering to a customer)
  - Modify `docs/guides/sdd.vi.md` (Vietnamese twin)
  - Modify `docs/guides/customizing-templates.md:28-29,46-47,109-127` (the two templates and their placeholders)
  - Modify `docs/guides/customizing-templates.vi.md` (Vietnamese twin)
  - Modify `docs/changelog.md:3-5` (an Unreleased entry for the delivery build and the skill)
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a new skill with approval rules plus bilingual docs under a style checker; bounded, but the skill text needs judgement about what the agent may do.
- **Acceptance criteria**: `tests/gin_ba/test_ba_packaging.py`, `tests/workflow_core/test_docs_coverage.py`, and `tests/workflow_core/test_token_budget.py` pass; review approved.
- **Estimated complexity**: medium
- **Decisions**: D1, D6. The skill: runs `gin specs delivery collect` and stops on a leak finding, telling the BA which unit to fix in the specs; runs `items check`; drafts each missing or stale item into a scratch file and writes it with `items set` (translations of text units, the source-language annotation from the screenshot, then each other language by copying its boxes and translating the labels, a link per screen, a translated diagram keeping its Mermaid type); runs `review` and gives the BA the page path; runs `items approve --by <BA>` only when the BA explicitly approves the named items; then `render`, and `release` only on the BA's request. It never edits a spec, never commits, and states that a translation no person approved never reaches a customer. Skill file at most 6,000 characters; the gin-ba descriptions stay within 1,000 (`test_ba_packaging.py:43`). No file under `plugins/gin-workflow/src` names `gin-ba`. The changelog entry names the python-pptx install command and that older gin versions reject `artifacts.delivery` (`schemas.py:130-133`), so every member updates gin before adding it.
- **Interfaces**: `/gin-ba:deliver <capability|--all> [--lang L]`.
- **Tests** (`test_ba_packaging.py`):
  - `test_skill_budget_and_links`: the expected set gains `deliver`.
  - `test_deliver_names_only_existing_delivery_commands`: every `gin specs delivery <word>` and `gin specs delivery items <word>` in the skill is a choice of the argparse parser of `specs_cli._parser()`.
  - `test_deliver_holds_the_approval_rule`: the skill holds `items approve`, `--by`, `explicitly approves`, and `Do not commit`.

## Integration
- **Branch**: feat/specs-delivery-build-for-customers
- **Merge strategy**: sequential

## Validation
- [ ] All tests pass: `python3 -m pytest -n auto`
- [ ] `tests/workflow_core/test_specs_export.py` passes unchanged
- [ ] With python-pptx installed (`python3 -m pip install python-pptx`), the deck and release tests run instead of skipping
- [ ] Manual: on a fixture repository with `languages: [en, vi]`, open `delivery.html` with the network off, switch languages, check the annotation boxes and diagrams, and open both decks

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
- TQ-1 of the spec is decided (option a, D9): collect reads the tip of `main`, else of `master`.
- python-pptx is not installed on this machine and `mmdc` is not on PATH, so the deck tests and the clean-build release tests skip here unless a track installs python-pptx in its environment; the dispatching session should run them once with it installed.
