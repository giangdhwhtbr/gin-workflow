# Plans record decisions; the weakest model keeps steps

**Context**
Epic `gin-workflow-lean-plans` (2026-11-30). The plan skill asked for code in every step and the execute skill told the developer to follow the steps exactly, so code was written twice: once in the plan, once by the developer.

**Decision/Solution**
- A plan track states `Decisions`, `Interfaces`, and `Tests` (`skills/plan/plan-schema.md`); code appears only for an exact signature, schema, or migration. A track whose `Model:` is the catalog's first model (`catalog.tier_of` returns `low`) also has a `Steps` block.
- The developer follows `Steps` when a track has them, else derives the steps, test first, from the acceptance criteria, `Interfaces`, and `Tests` (`skills/execute/SKILL.md`, `agents/developer.md` guideline 3).
- `plan_reader` treats `Decisions`, `Interfaces`, `Tests`, and `Steps` as multi-line block labels, so a list item nested under one of them is not read as a metadata line. `TrackSpec.steps` is true when the track section has a Steps block in any of the forms listed in the plan's Track 1 Decisions (list label, bare label, `####` to `######` heading, checkbox `**Step <digit>`), outside fences and other block values.
- `gin orchestrate --check` adds `Track <N>: Model <model> is the weakest of the catalog and the track has no Steps block; add exact steps or raise the model` to the warnings. A full run does not, the warning is never a finding, and the exit code does not change. On a one-model catalog the model is the middle tier, so no track needs `Steps`.

**Consequences**
- The plan chain is 11,987 and `agents/developer.md` 3,940 characters: exactly the maximums the plan set, so later wording there needs an equal cut.
- Known limits, noted in review, not fixed: a bare `Decisions:` paragraph line (not the list label `- **Decisions**:`) does not open a block, so a following `- Human gate: x` is still read; `Steps: none` counts as a Steps block (a missed warning only); a bare `Steps:` before `- **Steps**:` skips the list label.
- `catalog.tier_of` raises `ValueError` for a model outside the catalog; `_steps_warnings` checks `model in catalog.models` first.
- All 140 plans of `.planning/plans/` (526 tracks) read the same before and after, apart from `steps` (true for 471 tracks).

**Baseline for the measurement** (spec, Testing > Measure). Code share counts every fence `team._fence_line` sees, indented ones included; review cycles come from the track beads' close reasons.

| Plan | Characters | Fenced code | Review cycles per track |
|---|---|---|---|
| `2026-11-28-agent-tool-names.md` (`gin-workflow-d0ur`) | 18,311 | 31.9% | 1, 1 |
| `2026-11-29-cli-orchestrate.md` | 22,895 | 6.1% | 2, 2, 2, 2, 2, 2 |
| `2026-11-29-cli-ship.md` | 25,258 | 5.6% | 2, 4, 3, 3, 3, 1 |
| `2026-11-30-lean-plans.md` (written to the new rules before they shipped) | 18,672 | 4.8% | 1, 1 |

The plan quoted 1% for `agent-tool-names`; that figure counts only fences at column 0, and that plan puts its code in fences indented under steps. No plan written under the new wording existed at ship; `gin-workflow-vuex` measures the first three.

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/{plan_reader,orchestrate}.py`, `skills/plan/{SKILL,plan-schema}.md`, `skills/execute/SKILL.md`, `agents/developer.md`, `docs/reference/cli.md`
- Tests: `tests/workflow_core/test_plan_reader.py` (`StepsTests`), `test_orchestrate.py`, `test_skill_routing.py` (`LeanPlanSkillTests`)
- Commits `a7e32ef4`, `d0ae32e6`; beads `gin-workflow-lean-plans.1`, `.2`, follow-up `gin-workflow-vuex`
- Related: [plan-fence-rule.md](plan-fence-rule.md), [gin-orchestrate-cli.md](gin-orchestrate-cli.md)

**Scope**
Plan authoring, the plan reader, `gin orchestrate --check`, and the developer agent.
