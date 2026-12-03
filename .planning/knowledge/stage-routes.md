# Stage routes: developer route cost, the effort checks, and the Codex check

**Context**
Epic `gin-workflow-stage-routes` (2026-12-03): track 1 added the frontmatter keys, track 2 the install builds, track 3 the comparison and checks below, track 4 the guide. The stage skills now declare `effort`, and `agent-researcher` declares `model: haiku` and `effort: low`. This note records the cost comparison of developer routes and the two checks that the spec's "Risks" section asks for before the change ships. The comparison changes no default route.

**Decision/Solution**

Comparison of developer routes, from `scripts/benchmark/route_cost.py`:

| Route | Tracks closed | Tokens per closed track | USD per closed track | Review cycles per track |
|---|---|---|---|---|
| haiku/low | 34 | 1,411,718 | 0.13 | 1.1 |
| sonnet/low | 40 | 949,048 | 0.51 | 1.1 |
| sonnet/medium | 160 | 1,071,984 | 0.55 | 1.1 |
| sonnet/high | 29 | 4,206,140 | 1.46 | 1.1 |
| opus/medium | 3 | 4,217,761 | 3.16 | 1.0 |
| opus/high | 32 | 10,767,870 | 6.75 | 1.2 |
| gemini-3.8-flash-medium/medium | 13 | 397,318 | 0.26 | 1.3 |
| gemini-3.8-flash-medium/high | 2 | 622,878 | 0.37 | 1.0 |
| gemini-3.8-flash-high/medium | 3 | 6,474,731 | 4.24 | 1.0 |
| gemini-3.8-flash-high/high | 4 | 11,145,374 | 6.23 | 1.5 |

Counts: `joined runs: 709; skipped runs: 162 (no bead id: 152, no route: 10)`. Tokens are input, output, cache write, and cache read added together, summed over the developer and review runs of a track, then averaged per route.

How to read it:
- The rows differ in the tracks they ran, not only in the route, so the table orders cost and does not prove that a route does the same work for less.
- The `gemini-*` rows are manifest routes whose runs executed as Claude subagents. Each run is priced by the Claude model it used, so those rows say little about Gemini.
- Reopened beads are not compared. Review cycles are close to 1.1 on every row with more than a few tracks.
- Transcripts used: the four Claude Code project directories of this repository that hold subagent runs (`-home-gin-gin-fam-gin-workflow` and its worktree directories `--claude-worktrees-docs-site-foundation`, `--claude-worktrees-perf-checkout-cache-shim`, `--claude-worktrees-quick-roadmap-brief`). The two `--planning-worktrees-*` directories and the old `-home-gin-gin-workflow` hold no subagent runs.
- Manifests: the 170 files in the main checkout's `.agent-workflow/runtime/assignments`. Closed track ids: 529.

Prices used, USD per million tokens, from https://platform.claude.com/docs/en/about-claude/pricing (reached from https://docs.claude.com/en/docs/about-claude/pricing) on 2026-12-03:

| Alias | Model | Input | Output | Cache write (5 minutes) | Cache read |
|---|---|---|---|---|---|
| haiku | Claude Haiku 5.5, prompts up to 100,000 tokens | 0.10 | 0.50 | 0.125 | 0.01 |
| haiku | Claude Haiku 5.5, prompts over 100,000 tokens | 0.50 | 2.50 | 0.625 | 0.05 |
| sonnet | Claude Sonnet 5.5 | 2 | 10 | 2.50 | 0.10 |
| opus | Claude Opus 5.5 | 4 | 20 | 5 | 0.20 |

The table uses the first haiku tier. The transcripts do not give the size of each prompt, so the second tier is a bound: with it `haiku/low` costs 0.26 USD per closed track and no other row changes.

Headless effort check, claude 2.1.335, run with the main checkout `/home/gin/gin-fam/gin-workflow` as working directory (branch `master`, effective config), `--effort high`, and `--max-budget-usd 1`:

```bash
claude --plugin-dir <worktree>/plugins/gin-workflow/src \
  --settings '{"enabledPlugins":{"gin@gin-workflow-marketplace":false}}' \
  --effort high --max-budget-usd 1 -p "<prompt>"
```

- Case 1, prompt `/gin:progress`. The skill loaded from `<worktree>/plugins/gin-workflow/src/skills/progress`. Every assistant entry after the load has `perTurnEffort` `low`. Transcript: `~/.claude/projects/-home-gin-gin-fam-gin-workflow/15fe9d54-510d-468c-9f5c-4c6c31bccbd8.jsonl`.
- Case 2, prompt "Load the gin:progress skill with the Skill tool and follow it." with `--allowedTools "Skill(gin:progress)"`. The skill loaded from the same worktree path. The assistant entry that called the Skill tool has `perTurnEffort` `high`; the six entries after the load have `low`. Transcript: `~/.claude/projects/-home-gin-gin-fam-gin-workflow/84514dda-f21f-4b15-95a5-c28ee0f6b31a.jsonl`.
- So `effort` applies when Claude loads the skill itself, as `/gin:workflow` does, not only when the user types the stage command. Without the allow rule, a headless run denies the Skill call (`1d4b741c-5481-4253-aa58-2952342ddc02.jsonl`, same directory) and stays at `high`; that run proves nothing about effort.

Codex check, `codex-cli 0.164.0`, scratch `CODEX_HOME`, with the scratch `auth.json` deleted afterwards:
- `codex plugin marketplace add <worktree>` installs the plugin from GitHub (`.claude-plugin/marketplace.json` uses a `git-subdir` source), so that cache held the old files. The check used a scratch marketplace whose `gin` plugin is a copy of `plugins/gin-workflow/src` from this worktree, then `codex plugin add gin@gin-local`.
- The installed `skills/progress/SKILL.md` holds `effort: low` and the installed `agents/agent-researcher.md` holds `model: haiku` and `effort: low`.
- `codex exec -m gpt-5.6-luna` with a prompt that uses the `progress` skill loaded the skill and ran its `!` line. Codex printed no error about frontmatter or about the agent files.
- The run needed `-c model_provider=openai -c 'mcp_servers={}'`, because the copied `config.toml` points at a local proxy that is not running here. The `SessionStart` and `UserPromptSubmit` hooks of that config reported `Failed`; they come from that config, not from the plugin.
- `codex exec` does not list agents, so "the agent loaded" means that Codex installed the file and raised no error.

Install builds (track 2, `84a3bdc6`): `install.sh` (`strip_claude_only_keys`) and `install.ps1` (`Remove-ClaudeOnlyKeys`) drop the skill `effort` key and the agent `model` and `effort` keys from the files this plugin installed for every platform except Claude Code. They touch only this plugin's files in a shared directory, map renamed skills to their installed ids, and add the OpenCode agent prefix. `install.ps1 -Link` links whole directories, so writing a file inside `skills/` or `agents/` of a linked layout would edit the plugin source. Any post-install rewrite therefore needs `-LinkFiles` on that layout (file links, so the rewrite replaces the link and not the source), for Copilot as well as Antigravity and Codex.

**Consequences**
- The global Codex install receives the new keys as it receives the Claude-only `tools:` line, and Codex accepts them. No build step is needed for it.
- Commands to repeat the comparison, from the repository root:

```bash
bd -C <repo> list --status closed --all --brief --json --limit 0 > closed.json
python3 -c "import json,re; print('\n'.join(x['id'] for x in json.load(open('closed.json')) if re.search(r'\.\d+$', x['id'])))" > closed-tracks.txt
python3 scripts/benchmark/route_cost.py \
  --transcripts ~/.claude/projects/-home-gin-gin-fam-gin-workflow \
  --transcripts ~/.claude/projects/-home-gin-gin-fam-gin-workflow--claude-worktrees-docs-site-foundation \
  --transcripts ~/.claude/projects/-home-gin-gin-fam-gin-workflow--claude-worktrees-perf-checkout-cache-shim \
  --transcripts ~/.claude/projects/-home-gin-gin-fam-gin-workflow--claude-worktrees-quick-roadmap-brief \
  --manifests <main checkout>/.agent-workflow/runtime/assignments --closed closed-tracks.txt \
  --price haiku=0.10,0.50,0.125,0.01 --price sonnet=2,10,2.5,0.10 --price opus=4,20,5,0.20
```

- `summarize_usage.py` now counts one assistant message once and splits transcript lines on `\n` only. Before, a message written as several entries was counted several times, and a line holding U+2028 inside a string raised a JSON error.
- A transcript line splits wrongly under `str.splitlines()`; use `split("\n")` for any JSONL reader here.

**References**
- Spec `.planning/specs/2026-11-30-stage-routes-design.md`, plan `.planning/plans/2026-11-30-stage-routes.md`
- `plugins/gin-workflow/src/skills/*/SKILL.md` (`effort`), `plugins/gin-workflow/src/agents/agent-researcher.md`
- `install.sh` (`strip_claude_only_keys`), `install.ps1` (`Remove-ClaudeOnlyKeys`), `tests/workflow_core/test_harness_packaging.py`, `tests/install_smoke_test.sh` and `.ps1`
- `scripts/benchmark/route_cost.py`, `scripts/benchmark/summarize_usage.py`
- Beads: `gin-workflow-stage-routes.1` to `.4`; the `[gin learn]` comments on `gin-workflow-stage-routes`

**Scope**
Stage and agent frontmatter routes (`effort`, `model`), the installers' non-Claude builds, and repeating the developer route cost comparison.
