# One-call stage brief

Epic: gin-workflow-stage-brief
Kind: technical
Points: 13 (nine stage skills, mode text for team, workspace, SDD, ledger, and harness, plus the tracker calls behind three commands)
Status: draft for user review.

## Goal and scope

A stage learns its state and only the rules that apply to this project in one fast call.

Today each of the nine stage skills (`STAGES` in `workflow_core/budget.py:10`: discuss, plan, orchestrate, execute, ship, review, workflow, progress, quick) opens with the same `## Before you start` block: check that the effective config exists, then read `references/stage-contract.md` (3,103 characters). Most of them then run `gin state --format json`, which makes two or three `bd` calls. Every skill also carries lines for team mode, workspaces, the SDD layout, the review ledger, and other harnesses, which a solo project reads on every run. The execute and review chains sit at about 11,950 and 11,971 of their 12,000-character budget.

In scope:

- A new command `gin stage <name>` that prints the stage brief.
- The nine stage skills inline the brief on Claude Code and drop the preflight block and the forced read of the stage contract.
- Mode text moves from the nine skills into CLI templates, with budget tests for the printed text.
- `gin state` and `gin stage` make one `bd` call each. `gin setup doctor` finishes in under 5 seconds on this repository.

Out of scope:

- Rewriting skill prose for current models (`gin-workflow-skill-audit`).
- New modes.
- The `team` and `sdd` skills and their references. They stay skills that load on demand.
- `gin task ready`: its `--json` path already makes one `bd` call when nothing is held (bead `gin-workflow-4sa5`, closed).

## Approach

### The command

`gin stage <name>` accepts one of the nine stage names and prints text, not JSON. The brief has four parts, in this order:

1. Preflight. When the effective config is missing, the brief is one line that tells the user to run `/setup` and tells the stage to stop. The command still exits 0, because a failing inline command aborts the whole skill invocation on Claude Code.
2. State. The values this stage reads from `gin state` today: workflow, gates, the decision, and the `project.*` keys the stage uses (for example `max_questions` and `layout` for discuss). Each stage has a fixed list of keys.
3. Shared rules. The text of `references/stage-contract.md`, cut to the sections the stage needs.
4. Mode rules. One fragment per mode that is on for this project: team, workspace, SDD layout, review ledger, and the session's harness when a rule differs by harness. A mode that is off adds nothing.

`gin stage <name> --workflow-id <id>` passes the id on to the state lookup. Exit 2 is kept for an unknown stage name.

### Templates

The text of parts 3 and 4 lives under `plugins/gin-workflow/src/templates/stage/`: one shared file for the contract sections, and one file per stage and mode (`<stage>.<mode>.md`). The command joins them and fills no placeholder except the state values of part 2. `references/stage-contract.md` stays in the repository as the source the shared file is built from, so other skills that link to it keep working.

### Skills

Each of the nine skills replaces its `## Before you start` block with:

- one inline line, `` !`gin stage <name>` ``, which Claude Code runs before the model reads the skill, and
- one sentence of fallback: when no brief appears above, run `gin stage <name>` first and follow it.

The fallback covers the other harness builds, which receive the same skill files and show the inline line as literal text, and a Claude Code organization that sets `disableSkillShellExecution`, where the line is replaced by `[shell command execution disabled by policy]`.

The mode-only lines leave the nine skills. A skill keeps a rule only when it applies in every mode.

### Tracker calls

- `gin state` reads the epic and its children with one `bd` call. `_bead_closed` and `_delivery_state` in `lifecycle_cli.py` share that one result.
- `gin stage` reuses the same lookup and makes no further `bd` call.
- `gin setup doctor`: measure where the 66 seconds go before changing anything. The dry run of the review ledger cleanup (`setup_service.py`, one `bd show` and several git calls per ledger) is the suspected cause, not a measured one. The fix follows the measurement. Target: under 5 seconds on this repository.

### Team mode

A team project gets every rule that the nine skills hold for team mode today, now through the `team` fragments of the brief. The `team` skill, `lanes.md`, `workspace.md`, and `hosts.md` are unchanged and still load on demand. The brief names the `team` skill where a stage has to read it.

### Compatibility

- The JSON of `gin state` gains no key and loses none. gin-console is not affected.
- The other harness builds get the same files. Their stages run `gin stage <name>` as the first command, which replaces two steps they run today.

### Alternatives not taken

- A JSON brief. The reader is the model, and text needs no second step to turn into rules.
- `context: fork` on the stage skills. A stage talks to the user, and a forked skill does not see the conversation.

## Risks and rollback

- A rule is lost when text moves. The inventory test below fails when a mode rule that left a skill is missing from the brief.
- An inline command that exits non-zero aborts the skill. `gin stage` exits 0 for every project state and reports problems in the text.
- The brief grows without a limit. Budget tests cap it.
- Rollback: revert the merge. No stored state changes format.

## Testing

- `gin stage <name>` for each of the nine stages, with a solo config and with each mode on: the brief holds the expected fragments and no fragment of a mode that is off.
- Missing effective config: one line naming `/setup`, exit 0.
- Budget tests: the brief of each stage stays under a cap for a solo project and under a higher cap with every mode on. The plan sets both numbers from the measured text. The skill chains keep their existing caps.
- Inventory test: for each mode, every rule line removed from the nine skills appears in the brief of a config with that mode.
- Each of the nine skills holds the inline line and the fallback sentence, before its first heading. The existing test that pins the old preflight strings changes with them.
- Call count: with a fake `bd` on `PATH`, `gin state --format json` and `gin stage <name>` each run it once.
- `gin setup doctor --format json` on a fixture with review ledgers stays under a fixed number of subprocess calls. The measured time before and after goes into the ship note.
- The team test suite stays green.

## Open Technical Questions

- TQ-1: How does `gin state` keep to one `bd` call, when no bd 1.x command returns the epic's status, its children's labels (`prep`), and its comments together (`bd show --include-dependents` drops labels; `bd query` has no parent field)?
  Decision: one call while any track is open (`bd list --parent <epic> --all`); once every track is closed, one more call, `bd show <epic> --include-comments`, which serves both the `shipped` gate and the learn-comment warning. At ship this is two calls instead of three. The call-count test pins at most one call with an open track and at most two with all tracks closed.
