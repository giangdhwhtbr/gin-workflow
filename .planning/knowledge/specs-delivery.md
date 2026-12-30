# Specs delivery build: a filtered, translated customer document beside the SRS export

**Context**
Epic `gin-workflow-dsu6` (GitHub #41, 2026-12-29 to 2026-12-30), spec `.planning/specs/2026-12-28-specs-delivery-build-for-customers-design.md`, plan `.planning/plans/2026-12-29-specs-delivery-build-for-customers.md`. `gin specs export` stays the internal SRS ([srs-export](srs-export.md)); customers need a filtered document in a second language with annotated screenshots and slide decks, where nothing reaches them that a person did not approve.

**Decision/Solution**
- `gin specs delivery collect|items|review|render|release` (`workflow_core/specs_delivery*.py`), SDD layout only; `/gin-ba:deliver` drafts items and runs the commands, and approves only on the BA's explicit word.
- Collect reads a commit, not the working tree: `snapshot` lists files with `git ls-tree -r -z` and reads them with `git cat-file --batch`. `git archive` was dropped because it follows the commit's `.gitattributes` (`export-ignore` drops files, `export-subst` rewrites them).
- Units (`purpose`, `requirement`, `use-case`, `diagram`, `screen`) carry a `source_hash` taken before `strip`; a screen's hash covers its image. Items (`translation`, `annotation`, `link`, `diagram`) store the hash they were written for, so a changed source makes them `stale`.
- The leak check runs on collected text and on approved items. Its built-in patterns include the bead id pattern and `<!--`: the `use-case.md` and `activity.md` templates start with an HTML comment, so a spec that keeps it is a finding unless the comment is deleted or `delivery.strip` lists `<!--.*?-->`.
- Render follows plan D21: any finding (leak, untranslated unit, missing image) writes nothing and exits 1; the marked page exists only in `build().files`. The spec's Render 4 says the page is written with the marked source; the plan decision was kept at ship on 2026-12-30.
- Decks need python-pptx (`require_pptx`, exit 2 with the install command); `render` without `--decks` never imports it. Diagrams in decks need `mmdc`, else they are listed as left out.
- `release` writes `releases/<NNN>.json` (units, items, output hashes) after the outputs and commits nothing.

**Consequences**
- `specs_delivery_render` imports private helpers of `specs_export` (`_header_fields`, `_template`, `_FIELD`, `_REQUIREMENT_FIELD`), as `specs_explain` does: a change to them changes three outputs.
- `specs._bd(root, ["config", "get", "issue_prefix"])` returns a dict `{key, value}` with the markdown backend and a plain stdout string with Beads; callers handle both. With the markdown backend the prefix is the main checkout's folder name, so the delivery fixture root is named `acme`.
- python-pptx is not installed in this host's python3, so the deck and release tests skip here; `pip install --target <dir> python-pptx` plus `PYTHONPATH=<dir>` runs them.
- The design hook flagged `templates/delivery.html` for a flat type hierarchy; headings use browser default sizes. Left as is.

**References**
- Code: `plugins/gin-workflow/src/scripts/workflow_core/specs_delivery.py`, `specs_delivery_items.py`, `specs_delivery_review.py`, `specs_delivery_render.py`, `specs_delivery_deck.py`, `specs_delivery_release.py`, `specs_delivery_cli.py`; templates `delivery.html`, `delivery-capability.html`; skill `plugins/gin-ba/src/skills/deliver/SKILL.md`
- Tests: `tests/workflow_core/test_specs_delivery.py`, `test_specs_delivery_deck.py`, `delivery_fixtures.py`; `tests/gin_ba/test_ba_packaging.py`
- Docs: `docs/reference/cli.md`, `docs/reference/config.md` (`delivery`), `docs/guides/sdd.md`, `docs/guides/ba.md`, `docs/guides/customizing-templates.md`
- Beads: `gin-workflow-dsu6`, tracks `.1` to `.7`

**Scope**
The customer delivery build of SDD specs: collect, items, review, render, decks, and release.
