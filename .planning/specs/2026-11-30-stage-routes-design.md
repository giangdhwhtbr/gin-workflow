# Effort and model matched to the stage

Epic: gin-workflow-stage-routes
Kind: technical
Points: 3 (frontmatter on the stage skills, one agent default, one build step, one catalog test, one measured comparison)
Status: draft for user review.

## Goal and scope

Coordination work runs at low effort and lookups run on the cheapest model, as the AI strategy guide already recommends.

Every skill declares only `name` and `description`, and every agent only `name`, `description`, and `tools`. The stage a session runs therefore inherits whatever effort the user set, and the researcher inherits the session's model. The rule that lookups go to the weakest model exists only as prose in the plan skill.

In scope:

- The nine stage skills declare `effort`.
- `gin:agent-researcher` declares `model` and `effort`.
- The builds for the other harnesses drop these keys.
- A test that the Claude catalog names are aliases Claude Code accepts.
- One comparison of developer routes by cost per closed track, from existing transcripts.

Out of scope:

- Forcing a model on the user's session. No stage skill declares `model`.
- Budgets.
- A change to the developer's or the reviewer's default route.
- New behaviour on Codex, OpenCode, Copilot, or Antigravity.

## Approach

### Effort per stage skill

| Effort | Stage skills |
|---|---|
| `low` | orchestrate, ship, progress |
| `medium` | execute, quick, workflow |
| `high` | discuss, plan, review |

Claude Code applies a skill's `effort` to the rest of the turn that invokes the skill. It overrides the session level, but not the `CLAUDE_CODE_EFFORT_LEVEL` environment variable. The user's session model is untouched.

### Researcher default

`agents/agent-researcher.md` gains `model: haiku` and `effort: low`. A caller that needs a cross-module check still passes a stronger model for that call, because a per-call model wins over the agent's own. The discuss and plan skills keep their one line about when to do so.

### Other harness builds

`install.sh` copies skills as they are and passes unknown agent keys through. On OpenCode `model:` is a real agent key, and `haiku` may not be a valid value there. The build therefore removes `effort` from the skill frontmatter and `model` and `effort` from the agent frontmatter in every build except Claude Code. Those builds stay byte-for-byte as they are today for these files.

### Catalog

The Claude catalog already lists `haiku`, `sonnet`, `opus` (`workflow_core/catalog.py`). A test pins that each name is in the list of aliases that Claude Code documents, so a renamed alias is caught by the suite and by the upstream watch.

### Guide

`docs/guides/ai-strategy.md` and its `.vi.md` gain a row for the researcher and a sentence that the stage efforts are now set by the skills on Claude Code.

### Comparison of developer routes

A one-off script under the repository's `scripts/`, not shipped in the plugin, reads the Claude Code transcripts of this repository, joins each developer and reviewer run to its track through the route manifests (`.agent-workflow/runtime/assignments/<workflow>.yaml`) and the closed beads, and prints, per developer route (model and effort): tracks closed, tokens per closed track at list prices, and review cycles per track. The result is written to `.planning/knowledge/`. It informs a later decision; this epic changes no default from it.

### Team mode

Nothing differs in team mode. The team's members run Claude Code, so they get the same stage efforts and the same researcher default.

## Risks and rollback

- An effort set too low on a stage that needs judgement. The three `low` stages are now mostly one CLI call each. The comparison of reopened beads before and after is the check.
- The docs do not say whether `effort` applies when Claude loads a skill itself, as `/gin:workflow` does, or only when the user types the stage command. A headless run checks both cases before the change ships, and the guide states the result.
- The key reaches another harness. The build step and its packaging test prevent it.
- Rollback: remove the frontmatter keys.

## Testing

- Each of the nine stage skills declares the effort of the table; no stage skill declares `model`.
- `agent-researcher.md` declares `model: haiku` and `effort: low` in the source and in the Claude Code build.
- The Codex, OpenCode, Copilot, and Antigravity builds hold no `effort` key in any skill and no `model` or `effort` key in any agent.
- The catalog alias test.
- The headless check of `effort` for a typed stage and for a stage reached through `/gin:workflow`, recorded in the ship note.
- The comparison table, written to `.planning/knowledge/`.

## Open Technical Questions
