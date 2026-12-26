# Skill authoring limits: description budget, size caps, strict frontmatter

**Context**
Epics `gin-workflow-legacy-inventory`, `gin-workflow-sprint-retro`, and `gin-workflow-milestone-close` (2026-11-14 and 2026-11-15) each added skill text and ran into limits that tests enforce. A planned skill description failed only at test time because of its punctuation.

**Decision/Solution**
- The frontmatter of every `SKILL.md` must parse as strict YAML (`test_every_skill_frontmatter_is_strict_yaml`). A colon followed by a space inside the `description:` value breaks it; write the description without `: `.
- The sum of all frontmatter descriptions is capped by `test_descriptions_within_budget` in `tests/workflow_core/test_token_budget.py`. It was raised from 4,000 to 4,500 characters for `/milestone-close` (4,104 used after it). Every description is loaded into each session, so a raise is a deliberate choice recorded in the spec.
- `skills/roadmap/SKILL.md` is capped at 12,000 characters and had 4 left after the legacy inventory epic; new roadmap rules go into `skills/roadmap/references/` files (each capped at 4,000 by the same test file: `manager-view.md`, `milestone-plan.md`, `story-points.md`; it had 204 left after `gin-workflow-y7d6`). A stage skill can name another skill's reference without loading it into its budget chain by writing the path as inline code, not a markdown link (`discuss` does this for `../roadmap/references/story-points.md`).
- `skills/sdd/SKILL.md` is capped at 6,000 characters (`test_skill_routing.py`, `test_token_budget.py`). It had 11 left before `gin-workflow-retired-req-ids`; that epic compressed sentences and moved the MODIFIED/REMOVED/RETIRED block rules into the `templates/spec-delta.md` comment, leaving it at 5,952.
- `agents/developer.md` is capped at 4,000 characters (`test_token_budget.py`) and had 7 left after `gin-workflow-jnw3` (2026-12-26): any addition needs an equal cut.
- Since `gin-workflow-stage-brief` (2026-12-01), a stage skill's mode-only rules live in `templates/stage/<stage>.<mode>.md` fragments, outside its chain, under their own brief caps ([stage-brief](stage-brief.md)).
- A frontmatter line added to a stage skill (`effort:`, `gin-workflow-stage-routes`, 2026-12-03) shifts every line number below it. A test that reads `SKILL.md` lines by position breaks: `test_skill_routing.py` `test_execute_excludes_prep_tasks` used `lines[14]` until `2f04159f` changed it to find the line by its text. After any skill frontmatter change, run `tests/workflow_core/test_skill_routing.py`, and find lines by text in new tests.
- A stage skill (`skills/<stage>/SKILL.md`) must not contain the literal `project.layout: sdd` (`test_sdd_guidance_loads_on_demand` in `test_token_budget.py`); write "the SDD layout". This also holds for page text a plan dictates: `gin-workflow-60uw` planned the literal and the worker had to reword it.
- Before planning a new skill, measure: `cd plugins/gin-workflow/src/scripts && python3 -c "from pathlib import Path; from workflow_core.budget import description_chars; print(description_chars(Path('..')))"`.

**Consequences**
- The writing criteria and the rewrite procedure are in [skill-text-audit](skill-text-audit.md).
- A plan that quotes exact skill text should check its description for `: ` and its length against the remaining budget.
- Large rule additions to a capped skill move text into references, which the reviewer must check for lost rules.

**References**
- `tests/workflow_core/test_token_budget.py` (`test_descriptions_within_budget`, `test_roadmap_skill_within_12000`); `plugins/gin-workflow/src/scripts/workflow_core/budget.py`
- `plugins/gin-workflow/src/skills/milestone-close/SKILL.md`, `plugins/gin-workflow/src/skills/roadmap/references/`
- Beads: `gin-workflow-60uw.1`, `gin-workflow-jnw3`
- Beads: `gin-workflow-stage-routes.1`, `gin-workflow-retired-req-ids.1`, `gin-workflow-milestone-close.1` (the `[gin learn]` comment on `gin-workflow-milestone-close`), `gin-workflow-legacy-inventory.2`, `gin-workflow-4p75`

**Scope**
Writing or changing plugin skills, their descriptions, and their references.
