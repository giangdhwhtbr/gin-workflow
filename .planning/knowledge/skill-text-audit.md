# Skill text audit: one reader, one home, and a rule inventory per rewrite

**Context**
Epic `gin-workflow-skill-audit` (2026-12-22) rewrote every skill, agent, and linked reference of the three plugins, removed the agent `qa-agent` and the skill `parallel-agents`, and moved four milestone values, the card cut, and a doctor check into the CLI.

**Decision/Solution**
- The six criteria for skill text are in `docs/contributing.md`. A rewrite follows the "Rewrite procedure" of the plan: a rule inventory with one row per rule, committed before the text changes, then a result per row (`kept`, `cli`, `decision`), confirmed by a fresh reviewer.
- A worker reads only its agent file. The reviewer's rules live in `agents/code-reviewer.md`, not in the `review` skill, and the developer's in `agents/developer.md`. An agent that was told to follow a stage skill also got that stage's brief and mode fragments, so the fragment rules it needs had to move too.
- `CRITICAL` and `IMPORTANT` block, and only for wrong behaviour, an unmet criterion or requirement, a security defect, or data loss. A broken `critical` or `lean` rule and a docs finding are `MINOR` otherwise (user decision).
- Text for the user writes `/gin:<name>` (`test_slash_names_carry_the_plugin_prefix`). Text for the model names the skill, except a typed-only skill such as `roadmap`, which stays `/gin:<name>` (`test_no_file_tells_the_model_to_run_a_typed_only_skill`).
- Result: `gin prime` card 9,177 to 5,345 characters, on-invoke 44,310 to 39,710 tokens, always-on 1,527 to 1,489. `claude plugin details` with `CLAUDE_CONFIG_DIR` set to a scratch folder measures any commit without touching the installed plugins; its figures are lower than those of the installed copy, so compare only like with like.

**Consequences**
- An approval is not proof of the procedure. Tracks 10 and 11 were approved at sonnet/medium without confirmed rows; one had only added outcome lines, the other had lost three rules. Require the note `inventory: <n> of <n> rows confirmed`, and compare file sizes before closing a track.
- `tests/install_smoke_test.sh` pins skill text and is not part of pytest. Grep it when wording changes, and run it.
- Stage skills may not hold mode wording ("in this session", "natively", "In team mode"); it belongs in `templates/stage` (`test_no_harness_or_workspace_wording_is_left_in_the_skills`).
- A skill need not repeat what the CLI refuses or prints itself: `gin setup is required`, the refusals of `gin specs assets add`, and the branch line of `gin commit`.
- `review-ledger.py init` needs `--review-ref` (`refs/gin/review/<bead-id>`) and `--actor-id`. The project test command is the key `verify.checks.test`; `gin state` shows it under `project.verify_commands`.
- The follow-ups outside the track files were done in `gin-workflow-jnw3` (2026-12-26). `/gin:milestone-close` now opens a pull request whenever `team.approvals.roadmap` has a policy, roles or `host`, as `/gin:roadmap` does (user decision).

**References**
- `.planning/specs/2026-12-22-skill-audit-design.md`, `.planning/plans/2026-12-22-skill-audit.md`, `.planning/reviews/gin-workflow-skill-audit/` (inventories, `measurement.md`)
- Related: [skill-authoring-limits](skill-authoring-limits.md), [stage-brief](stage-brief.md), [state-card](state-card.md), [review-by-risk](review-by-risk.md)

**Scope**
Writing, shortening, or reviewing skill, agent, and reference text.
