# Plan parsers share one fence rule

**Context**
Bug `gin-workflow-1z69` (2026-11-30). A fence opened inside another fence (a `bash` block inside a fenced Markdown sample in a track's Steps) desynchronised the fence tracking in `team.plan_tracks`, so later track lines (`Acceptance criteria:`, `Files:`) were read as fenced and skipped. `plan_reader`, `ship._integration`, and `orchestrate._lane_scopes` each copied the same loop and carried the same bug.

**Decision/Solution**
- `team._fence_line(fences, line)` is the one fence rule. It keeps a stack of open fences as (run, info string) and returns `open`, `close`, `content`, or `""` (outside).
- Inside a fence, a run of the same character at least as long closes it when nothing follows it, or, for backticks, when what follows holds a backtick (prose after the closer; an info string cannot hold one).
- A backtick run with an info string opens a nested fence only inside a backtick fence whose info string is empty, `markdown`, or `md` (`_NESTING_INFO`); elsewhere it is content, so a code sample quoting an unclosed fence does not swallow the rest of the plan.
- `plan_tracks`, `plan_lanes`, `plan_reader`, `ship._integration`, and `orchestrate._lane_scopes` all call it. A new plan parser uses `_fence_line`, not `_FENCE` directly.

**Consequences**
- Comparing 138 plans on master and the branch gave 7 differences, all fixes (for example `2026-11-07-team-handoff.md` Track 5, `2026-11-15-srs-ba-alignment.md` Track 4).
- `_fence_line` is private to `team.py` but imported by `plan_reader`, `ship`, and `orchestrate`.

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/{team,plan_reader,ship,orchestrate}.py`
- Tests: `tests/workflow_core/test_plan_reader.py`, `test_team_gates.py`, `test_ship_cli.py`, `test_orchestrate_team.py`
- Commits `1ff5bee8`, `3f45b406`, `b7ddbb97`; bead `gin-workflow-1z69`

**Scope**
Every reader of plan Markdown: tracks, lanes, Files blocks, Steps, Integration, and lane scopes.
