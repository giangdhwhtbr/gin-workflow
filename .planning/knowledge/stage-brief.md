# Stage brief: `gin stage <name>` and mode fragments

**Context**
Epic `gin-workflow-stage-brief` (2026-11-30, spec `.planning/specs/2026-11-30-stage-brief-design.md`). Each of the nine stage skills opened with a preflight block and a forced read of `references/stage-contract.md`, then ran `gin state`, and carried about 8,700 characters of team, workspace, SDD, review ledger, and harness text that a solo project read on every run. The plan chain was at 11,993 of its 12,000 cap.

**Decision/Solution**
- `gin stage <name>` (`workflow_core/stage_brief.py`) prints a text brief: state lines from one `state_payload` call, the `##` sections of `references/stage-contract.md` listed in `SECTIONS[stage]`, then `templates/stage/<stage>.<mode>.md` for each mode that is on (`MODES`: `team`, `workspace`, `sdd`, `ledger`, `native`, `in-session`). A missing fragment adds nothing. It exits 0 for every project state and 2 only for an unknown stage or bad arguments, because an inline command that exits non-zero aborts the skill on Claude Code.
- Each stage skill inlines it with `` !`gin stage <name> || true` `` and `allowed-tools: Bash(gin stage *)`, plus a numbered fallback step for harnesses where the inline line is literal text.
- With no workflow bound to the session (after `/clear`), the brief uses the newest binding made in this folder whose workflow has no local `delivery.shipped` event; that lookup reads only the event log.
- Every rule that left a skill has an entry in `tests/fixtures/stage_brief/moved.json`; `test_stage_brief.py` checks it is gone from the skill, present in the brief of its mode, and absent from the solo brief.
- The brief has its own caps in `test_token_budget.py` (`TestBriefCaps`): solo with harness `claude` 4,500 (largest 3,797, execute), every mode on 6,000 (largest 5,408, quick), measured 2026-12-01 without the `Warnings:` and `Remedies:` lines.

**Consequences**
- A sentence moved into a fragment must not point back at the skill ("that list", "the check"): the brief prints above the skill, so anchor it to a named step ("Select and review step 2").
- A clause cut from a mixed sentence becomes a full sentence that starts with its condition ("With `project.team.enabled`, ..."), and the skill sentence left behind keeps its general rule.
- Tests outside `test_skill_routing.py` and `test_token_budget.py` pin skill wording (`test_role_aware_skills.py`, `test_assignments.py`); grep `tests/` for each phrase before moving it. `test_skill_routing.py::test_execute_excludes_prep_tasks` indexes `execute/SKILL.md` by line number, so a head change shifts it.
- A brief can be measured without git or `setup init`: a temp directory with an empty `.agent-workflow/generated/effective-config.yaml` and a patched `workflow_core.lifecycle_cli.state_payload` (`_brief_chars` in `test_token_budget.py`). A real team brief renders from a `make_team_repo` repository after `configuration.resolve_effective_config(root, write=True)`.
- `_src()` picks the CLI lib directory (`~/.local/lib/gin/<version>/`) whenever `templates/` exists there, so every directory `stage_brief` reads must be copied by the launcher blocks of both installers. `references/` was missing at first and `gin stage` crashed after `./install.sh`; the smoke test now runs the installed `gin stage progress`. An unreadable contract or fragment prints `Shared rules unavailable:` or `Mode rules unavailable:` in the brief and still exits 0.
- Since epic `gin-workflow-one-entry` (2026-12-20) the `gin` router is a tenth stage (`STAGES`, `SECTIONS["gin"] = ("Handoff",)`, `PROJECT_KEYS["gin"] = ("team", "auto_execute")`, team fragment `templates/stage/gin.team.md`). `stage-contract.md` is in no stage chain: `budget.stage_chain` follows only links and `references/` paths, so a contract sentence costs characters in every brief instead. Measured 2026-12-20: execute solo brief 4,430 of 4,500, quick all modes 5,663 of 6,000; the next contract sentence overflows the solo cap.
- Budget chains after the epic: discuss 7,658, plan 7,851, orchestrate 1,426, execute 6,006, ship 3,557, review 6,661, workflow 1,630, progress 2,763, quick 2,204.

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/stage_brief.py`, `plugins/gin-workflow/src/templates/stage/`, `docs/reference/cli.md` (`gin stage`)
- Tests: `tests/workflow_core/test_stage_brief.py`, `test_token_budget.py`, `tests/fixtures/stage_brief/moved.json`
- Beads: `gin-workflow-stage-brief.3` to `.6`, `gin-workflow-one-entry.2`, `.3`; related [skill-authoring-limits](skill-authoring-limits.md), [state-card](state-card.md)

**Scope**
The nine stage skills, their fragments, and any new mode or stage rule.
