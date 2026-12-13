# Plan: Effort and model matched to the stage

Spec: `.planning/specs/2026-11-30-stage-routes-design.md`
Epic: gin-workflow-stage-routes

## Objective

On Claude Code each of the nine stage skills sets the effort of the turn that runs it, and `gin:agent-researcher` runs on `haiku` at `low` unless the caller passes a stronger model. The builds that `install.sh` and `install.ps1` write for Antigravity, OpenCode, Copilot, and a project's `.codex` receive none of these keys. A test pins the Claude catalog names to the aliases Claude Code accepts, and a one-off script measures the cost per closed track of each developer route from this repository's transcripts.

Architecture: frontmatter keys in the plugin source, which the marketplace serves as they are; one strip step in `install.sh` and `install.ps1` for every installer build except Claude Code, limited to the files the plugin installs; a source test and a build test; a script under `scripts/benchmark/` beside `summarize_usage.py`; one knowledge note and two guide pages.

Tech stack: Markdown frontmatter, bash, PowerShell, Python 3 with PyYAML (already a dependency of the scripts), pytest.

## Global Constraints

From the spec and the roadmap; they bind every track.

- No stage skill declares `model`. The user's session model is untouched (spec, "Out of scope").
- The developer's and the reviewer's default routes do not change; the comparison informs a later decision only.
- The installer builds for Antigravity, OpenCode, Copilot, and a project's `.codex` stay as they are today for these files: no `effort` key in any skill, no `model` or `effort` key in any agent.
- The global Codex install is a marketplace install of `plugins/gin-workflow/src` (`install.sh:1023-1029`, `.claude-plugin/marketplace.json`), with no build step, as Claude Code's is. It receives the source as it is and so gets the new keys, as it already gets the Claude-only `tools:` line (`~/.codex/plugins/cache/gin-workflow-marketplace/gin/3.5.4/agents/agent-researcher.md`). Track 2 checks that Codex still loads the changed skills and agent; the spec's "the other builds drop these keys" holds for the installer builds only.
- Nothing differs in team mode.
- Skill files keep the character caps the tests enforce, and no cap changes. `effort: high` adds 13 characters to the discuss, plan, and review chains. On master of 2026-11-30 the plan chain is 11,993 of 12,000. This epic starts only after `gin-workflow-stage-brief` is merged, which removes the preflight block and the forced read of `references/stage-contract.md` from every chain (roadmap order: stage-brief, lean-plans, stage-routes). Track 1 checks this first.
- Line ranges are against master of 2026-11-30. `gin-workflow-stage-brief` and `gin-workflow-lean-plans` change the stage skills first: locate each edit by the quoted text, not by the number.
- Text written into skills, docs, and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. The developer works test first: it writes each named test, sees it fail, writes the change, and sees it pass, then commits. Tracks on the weakest model also hold exact steps.

## Route Rubric

- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis

- Problem statement: every skill declares only `name` and `description` and every agent only `name`, `description`, and `tools`, so each stage inherits the session's effort and the researcher inherits the session's model. The rule that lookups go to the weakest model lives only as prose in the discuss and plan skills.
- Success criteria: each bullet of the spec's "Testing" section, with a test or a recorded result named below.
- Constraints: the section above.
- Non-goals: the spec's "Out of scope" list.

## Approach Options

### Option 1: keys in the source, stripped by the installers for their other builds

- Summary: the source carries the Claude Code keys; `install.sh` and `install.ps1` remove them from the skill and agent files they install for every harness except Claude Code.
- Pros: the marketplace install reads `plugins/gin-workflow/src` directly, so Claude Code gets the keys with no build step; the installer builds already template agents (`template_agents_for_*`).
- Cons: two installers carry the same rule; the global Codex install, which also reads the marketplace, gets the keys.

### Option 2: keys added by the installer for Claude Code only

- Summary: the source stays free of the keys; the Claude Code build adds them.
- Pros: no other build changes.
- Cons: the marketplace install has no build step, so Claude Code users installing from the marketplace would never get the keys.

### Recommended Approach

- Selected option: Option 1.
- Rationale: the marketplace is the main Claude Code install path since `gin-workflow-simpler-install`; only the source reaches it. Codex already ignores the Claude-only `tools:` line it receives the same way; track 2 confirms it ignores `effort` and `model` too.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list; a build step for the Codex marketplace install.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Track 2 strips the keys that track 1 adds, track 3 checks both, and track 4 writes the result of that check into the guide
```

## Tasks

### Track 1: Stage efforts and the researcher route in the source

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/skills/discuss/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/plan/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/orchestrate/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/execute/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/ship/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/review/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/workflow/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/progress/SKILL.md:1-4`, `plugins/gin-workflow/src/skills/quick/SKILL.md:1-4` (frontmatter)
  - Modify `plugins/gin-workflow/src/agents/agent-researcher.md:1-5` (frontmatter)
  - Modify `tests/workflow_core/test_agent_files.py:38-50` (`test_no_agent_has_model_in_frontmatter`)
  - Create `tests/workflow_core/test_stage_routes.py`
- **Provider role**: `backend`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** one frontmatter line in nine files, two in one agent, and small source tests, all given below.
- **Acceptance criteria**: the first two bullets and the catalog bullet of the spec's "Testing" section; the tests below pass; `test_each_stage_chain_within_budget` stays green.
- **Estimated complexity**: low

Steps:

1. Precondition. Run `git log --oneline master | grep -c stage-brief` and, from `plugins/gin-workflow/src/scripts`, `python3 -m workflow_core.budget --report`. If `gin-workflow-stage-brief` is not merged into the branch's base, or the `plan` row is above 11,987, stop and report `blocked`: the new line would push the plan chain over its 12,000-character cap. Keep the report output for step 7.
2. Run `gin rules --files <the eleven files of this track>` and follow its output.
3. Create `tests/workflow_core/test_stage_routes.py`:

   ```python
   """Stage skills set their effort; the researcher runs on the weakest Claude model."""

   from pathlib import Path
   import sys
   import unittest

   import yaml

   ROOT = Path(__file__).resolve().parents[2]
   SRC = ROOT / "plugins/gin-workflow/src"
   sys.path.insert(0, str(SRC / "scripts"))

   from workflow_core.catalog import DEFAULT_CATALOGS  # noqa: E402

   EFFORTS = {
       "orchestrate": "low", "ship": "low", "progress": "low",
       "execute": "medium", "quick": "medium", "workflow": "medium",
       "discuss": "high", "plan": "high", "review": "high",
   }
   # Model aliases Claude Code accepts: https://code.claude.com/docs/en/model-config
   CLAUDE_CODE_ALIASES = {"default", "best", "sonnet", "opus", "haiku", "sonnet[1m]", "opus[1m]", "opusplan"}


   def frontmatter(path: Path) -> dict:
       return yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])


   class StageRoutesTests(unittest.TestCase):
       def test_each_stage_skill_declares_its_effort(self):
           for stage, effort in EFFORTS.items():
               with self.subTest(stage=stage):
                   self.assertEqual(effort, frontmatter(SRC / f"skills/{stage}/SKILL.md").get("effort"))

       def test_no_skill_declares_a_model(self):
           for path in sorted(ROOT.glob("plugins/*/src/skills/*/SKILL.md")):
               with self.subTest(skill=path.relative_to(ROOT).as_posix()):
                   self.assertNotIn("model", frontmatter(path))

       def test_researcher_runs_on_the_weakest_model_at_low(self):
           meta = frontmatter(SRC / "agents/agent-researcher.md")
           self.assertEqual(("haiku", "low"), (meta.get("model"), meta.get("effort")))

       def test_claude_catalog_names_are_claude_code_aliases(self):
           self.assertLessEqual(set(DEFAULT_CATALOGS["claude"].models), CLAUDE_CODE_ALIASES)


   if __name__ == "__main__":
       unittest.main()
   ```

4. In `tests/workflow_core/test_agent_files.py`, replace the method `test_no_agent_has_model_in_frontmatter` (lines 38-50) with:

   ```python
       def test_only_the_researcher_declares_a_model(self):
           agent_files = list(ROOT.glob("plugins/*/src/agents/*.md"))
           self.assertTrue(len(agent_files) > 0, "Expected at least one agent file")
           for agent_file in agent_files:
               m = re.match(r"^---\n(.*?)\n---", agent_file.read_text(encoding="utf-8"), re.DOTALL)
               self.assertIsNotNone(m, f"{agent_file} missing YAML frontmatter")
               models = [line.strip() for line in m.group(1).splitlines() if re.match(r"^model:", line.strip())]
               expected = ["model: haiku"] if agent_file.name == "agent-researcher.md" else []
               self.assertEqual(expected, models, agent_file)
   ```

5. Run `python3 -m pytest tests/workflow_core/test_stage_routes.py tests/workflow_core/test_agent_files.py`; `test_each_stage_skill_declares_its_effort`, `test_researcher_runs_on_the_weakest_model_at_low`, and `test_only_the_researcher_declares_a_model` fail.
6. In each of the nine stage skills, add one line after the `description:` line of the frontmatter: `effort: low` for orchestrate, ship, progress; `effort: medium` for execute, quick, workflow; `effort: high` for discuss, plan, review. In `agents/agent-researcher.md`, add after the `tools:` line:

   ```yaml
   model: haiku
   effort: low
   ```

7. Run the two test files again (all pass), then `python3 -m pytest tests/workflow_core/test_token_budget.py tests/workflow_core/test_harness_packaging.py`, and `python3 -m workflow_core.budget --report` again. Put both reports in the track's report. Commit.

### Track 2: The strip step of the installer builds

- **Dependencies**: Track 1
- **Files**:
  - Modify `install.sh:254-320` (agent templates), `:500-578` (`install_platform`), `:622-660` (`install_opencode_bundle`)
  - Modify `install.ps1:103-114` (`Copy-PluginSource`), `:225-325` (agent converters), `:345-405` (`Install-OpenCodeBundle`), `:407-458` (`Install-PlatformLayout`)
  - Modify `tests/install_smoke_test.ps1:200-225` (linked install assertions)
  - Test `tests/workflow_core/test_harness_packaging.py`, `tests/install_smoke_test.sh`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded edits in two installers that follow the existing agent templating; the link handling differs between them, and the PowerShell half runs only on the Windows CI job.
- **Acceptance criteria**: the "other builds" bullet of the spec's "Testing" section for the installer builds; `bash install.sh --platform all --dry-run` builds every layout; `bash tests/install_smoke_test.sh` exits 0; the Windows job of `.github/workflows/test.yml` passes on the pushed branch; no file outside the plugin's own skills and agents changes in a `--project` install.
- **Estimated complexity**: medium

Interfaces:

```bash
# install.sh
strip_claude_only_keys() { ... }   # $1 build root, $2 plugin source dir, $3 agent file prefix ("" or "<plugin>-"), $4.. renamed skill pairs "from:to"
```

```powershell
# install.ps1
function Remove-ClaudeOnlyKeys {
    param([Parameter(Mandatory)][string]$Root, [Parameter(Mandatory)][string]$Source,
          [string]$AgentPrefix = '', [hashtable]$RenamedSkills = @{})
}
```

Decisions:

- The strip step edits only the files this plugin installs: for each `skills/<name>/` directory of the plugin source, the installed `skills/<id>/SKILL.md` (the id is the renamed `gin-<name>` or `gin-qa-setup` for OpenCode, else `<name>`); for each `agents/<stem>.md` of the source, the installed `agents/<prefix><stem>.md` (prefix `<plugin>-` for OpenCode, else empty). A `--project` install writes into the project's shared `.agents`, `.codex`, or `.opencode` (`install.sh:914-922`), where the user's own skills and agents live; those are never read or written.
- In those files it removes `effort:` lines from skill frontmatter and `model:` and `effort:` lines from agent frontmatter. Frontmatter is the block between the first line `---` and the next `---`; a body line such as `model: x` stays.
- It runs for the antigravity, codex, copilot, and opencode installer builds of every plugin, after the agent templating, and never for `claude`. In `install.sh`, at the end of `install_platform` for those platforms and at the end of `install_opencode_bundle`; in `install.ps1`, at the end of `Install-PlatformLayout` for those harnesses and at the end of `Install-OpenCodeBundle`.
- Only files whose frontmatter holds one of the keys are rewritten. In bash this goes through `rewrite_file`, which replaces a link with a real file; the bash `--link` install links files (`cp -rsf`), so the source is never edited.
- In PowerShell, `Copy-PluginSource` links whole directories under `-Link` (`install.ps1:103-114`), so `skills/plan/SKILL.md` is a plain file inside a linked directory and a write would edit the source. `Copy-PluginSource` gains a `-LinkFiles` switch that it passes to `Copy-DirectoryContent` for `skills` and `agents`; `Install-PlatformLayout` sets it for antigravity and codex, as `Install-OpenCodeBundle` already does (`:372`). Claude keeps linked directories, so `tests/install_smoke_test.ps1:208-214` (`.claude/skills/setup` is a link) holds. The rewrite then removes the file link and writes a real file, as `Convert-CopilotAgents` does.

Tests:

- `test_harness_packaging.py`:
  - `test_claude_code_build_keeps_the_stage_efforts_and_the_researcher_route`: in `dist/claude-code`, `skills/plan/SKILL.md` has `effort: high` and `agents/agent-researcher.md` has `model: haiku` and `effort: low`.
  - `test_other_builds_hold_no_claude_only_keys`: for `codex`, `antigravity`, `opencode`, and `copilot/gin`, no installed `skills/*/SKILL.md` frontmatter has `effort` and no installed `agents/*.md` frontmatter has `model` or `effort`.
  - `test_other_builds_keep_the_rest_of_the_frontmatter`: in the codex build, `skills/plan/SKILL.md` frontmatter equals the source frontmatter without `effort`, and the body equals the source body byte for byte.
- `tests/install_smoke_test.sh`: a `--project` install into a scratch project that already holds `.opencode/agents/mine.md` with `model: x/y` and `.agents/skills/mine/SKILL.md` with `effort: high` leaves both files byte for byte unchanged.
- `tests/install_smoke_test.ps1`: after the linked install, `.agents/skills/plan/SKILL.md` holds no `effort:` line and is not a link, and the source `skills/plan/SKILL.md` still holds `effort: high` (byte comparison with the snapshot the test already takes); the same scratch-project check as the bash test.

### Track 3: Upstream watch, route cost comparison, and the effort checks

- **Dependencies**: Track 2
- **Files**:
  - Modify `scripts/upstream_surfaces.json:2-12` (`claude-code` surfaces)
  - Modify `scripts/benchmark/summarize_usage.py:13-30` (`summarize`)
  - Create `scripts/benchmark/route_cost.py`
  - Modify `tests/workflow_core/test_benchmark_summary.py`
  - Create `tests/workflow_core/test_route_cost.py`, `tests/fixtures/route_cost/` (short transcripts with `.meta.json`, one route manifest, one closed-id list)
  - Create `.planning/knowledge/stage-routes.md`
  - Modify `docs/contributing.md` (the paragraph that names `scripts/benchmark/summarize_usage.py`: one sentence for `route_cost.py`)
  - Test `tests/test_upstream_watch.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** a self-contained script whose inputs were measured on this repository's transcripts and manifests, one counting fix, and three recorded runs.
- **Acceptance criteria**: the last two bullets of the spec's "Testing" section; `.planning/knowledge/stage-routes.md` holds the comparison table, the counts of joined and skipped runs, the prices used with their source and date, the result of both headless cases, and the Codex check.
- **Estimated complexity**: medium

Interfaces:

```text
python3 scripts/benchmark/route_cost.py \
  --transcripts <dir>         # repeatable: a Claude Code project directory under ~/.claude/projects
  --manifests <dir>           # .agent-workflow/runtime/assignments
  --closed <file>             # one bead id per line: the closed track beads
  --price <alias>=<input>,<output>,<cache_write>,<cache_read>   # repeatable; USD per million tokens
```

Output, Markdown on stdout, then one footer line `joined runs: N; skipped runs: M (no bead id: a, no route: b)`:

```text
| Route | Tracks closed | Tokens per closed track | USD per closed track | Review cycles per track |
|---|---|---|---|---|
| sonnet/medium | ... | ... | ... | ... |
```

Decisions:

- `scripts/upstream_surfaces.json` gains one `claude-code` key, `"models": ["model alias", "effort:", "skill effort"]`. `matching` (`scripts/upstream_watch.py:65-74`) matches substrings case-insensitively, so bare model names or `effort` would flag nearly every release.
- `summarize` counts each assistant message once: Claude Code writes one message as several entries that share `message.id`, and each carries the same `usage`. It sums usage over unique `message.id` (entries without an id count each), and counts tool calls over all entries as today.
- A run is a subagent transcript `<session>/subagents/agent-<id>.jsonl` whose `agent-<id>.meta.json` `agentType` is one of `gin:developer`, `gin-workflow:developer` (developer runs), `gin:code-reviewer`, or `gin-workflow:code-reviewer` (review runs).
- Its track is the first bead id in the first user message, matched by `\b([a-z][a-z0-9]*(?:-[a-z0-9]+)+\.\d+)\b` (an epic id, a dot, a number). Most runs name the bead in prose ("Implement bead gin-workflow-qa-lifecycle.2") rather than on a `Task id:` line.
- A track's route is `resolved.model` and `resolved.effort` of its `task_id` entry in any manifest under `--manifests` (YAML with anchors, read with `yaml.safe_load`); when `resolved` has no effort, `requested.effort`, then `requested.reasoning`. Without a manifest entry, the developer run's `meta.json` `model` and `effort`. A run with neither is skipped and counted.
- Tokens per run come from `summarize`, imported. Each run is priced by the alias of the model it used (`meta.json` `model`, else the transcript's `message.model` mapped by substring `haiku`, `sonnet`, `opus`). A model without a `--price` stops the script with exit 2 and names the model. Tokens per closed track sum the developer and review runs of the track; review cycles per track count its review runs.
- Only tracks in `--closed` count. The developer writes the list with `bd list --status closed --all --brief --json --limit 0` and keeps ids that end in `.<number>`; the command goes into the knowledge note.
- `route_cost.py` is not copied into any build: `scripts/` at the repository root is outside `plugins/*/src`.
- Headless effort check, from this repository's main checkout (it has an effective config), with the plugin from the branch and the installed copy turned off for the run: `claude --plugin-dir plugins/gin-workflow/src --settings '{"enabledPlugins":{"gin@gin-workflow-marketplace":false}}' --effort high -p "<prompt>"`. Case 1, the prompt `/gin:progress`. Case 2, a prompt that asks Claude to load the `gin:progress` skill with the Skill tool and follow it. In each transcript, the skill's path in the tool result shows which copy loaded (it must be under the branch), and `perTurnEffort` of the assistant entries after the skill loads is the result: `low` means the skill's `effort` applied. If the installed copy still loads, the developer reports `needs_clarification` with the transcript path.
- Codex check: register the branch as a Codex marketplace (`codex plugin marketplace add <branch checkout>` into a scratch `CODEX_HOME`), add the `gin` plugin, and run `codex exec` with a prompt that uses the `progress` skill. The note records the Codex version and whether the skill and the `agent-researcher` agent loaded without an error about frontmatter. If Codex rejects the keys, the developer reports `blocked` with the error: the global Codex install would then need a build step, which this epic does not have.
- Prices are the list prices of the Claude models on the day of the run, from the Anthropic pricing page; the note gives the URL and the date.

Tests:

- `test_benchmark_summary.py`: `test_entries_of_one_message_count_once` (two entries with the same `message.id` and usage count once); `test_table_has_one_row_per_label` stays green, or its expected numbers change only if `session-a.jsonl` repeats a message id, and the developer says which.
- `test_route_cost.py`, on the fixture:
  - `test_runs_join_the_first_bead_id_of_the_prompt`
  - `test_both_agent_type_prefixes_are_read`
  - `test_route_comes_from_the_resolved_manifest_entry`
  - `test_a_manifest_entry_without_effort_falls_back_to_reasoning`
  - `test_meta_json_gives_the_route_without_a_manifest_entry`
  - `test_only_closed_tracks_count`
  - `test_review_cycles_count_reviewer_runs`
  - `test_cost_uses_the_price_of_the_model_each_run_used`
  - `test_a_model_without_a_price_exits_2_and_names_it`
  - `test_skipped_runs_are_counted_by_cause`
- `test_upstream_watch.py` stays green with the new surface key.

### Track 4: The AI strategy guide in both languages

- **Dependencies**: Track 3
- **Files**:
  - Modify `docs/guides/ai-strategy.md:5`, `:18`, `:33` (after the table)
  - Modify `docs/guides/ai-strategy.vi.md:5`, `:18`, `:33` (after the table)
  - Modify `docs/changelog.md:24-26` (the first `### Changed` under `## [Unreleased]`)
- **Provider role**: `docs`
- **Model:** `haiku`
- **Effort:** `low`
- **Why:** text edits per page with the wording given below.
- **Acceptance criteria**: the guide states the stage efforts set by the skills, the researcher route, and the headless result recorded by track 3; `gin docs check` passes on the three files; `test_docs_coverage` and the retired-name sweeps stay green.
- **Estimated complexity**: low

Decisions:

- The `/gin:discuss` row changes its effort from `medium` to `high`, the value the skill now sets. The three `/gin:execute` rows stay: they give the developer's track route, not the effort of the stage turn, and the new paragraph says so.
- The researcher is not a stage, so it goes into a sentence after the table, not a table row.
- The `.vi.md` page carries the same changes, with the page's own terms (it writes "session", not "phiên").

Steps:

1. Run `gin rules --files docs/guides/ai-strategy.md docs/guides/ai-strategy.vi.md docs/changelog.md` and follow its output. Read `.planning/knowledge/stage-routes.md` for the headless result.
2. In `docs/guides/ai-strategy.md`, after the paragraph at line 5 that ends with `` `low`, `medium`, and `high` for efforts. ``, add a new paragraph:

   ```markdown
   On Claude Code the nine stage skills set their own effort: `low` for orchestrate, ship, and progress; `medium` for execute, quick, and workflow; `high` for discuss, plan, and review. The skill's effort replaces the session's for the turn that runs the stage; `CLAUDE_CODE_EFFORT_LEVEL` still wins over it. <RESULT> The `/gin:execute` rows below give the route of each track's developer, which runs as a subagent at the track's `Model:` and `Effort:`.
   ```

   Replace `<RESULT>` with: when both headless cases in the note showed `low`, `This holds whether you type the stage command or Claude loads the stage itself.`; when only case 1 did, `This holds when you type the stage command; a stage that Claude loads itself runs at the session's effort.`
3. In the same file, change the `/gin:discuss` row (line 18) from `` | `/gin:discuss` | `sonnet` | `medium` | `` to `` | `/gin:discuss` | `sonnet` | `high` | ``, leaving the Why cell as it is.
4. After the table (after line 31, before the paragraph that starts `Set the model for a plan track`), add:

   ```markdown
   `gin:agent-researcher` runs on `haiku` at `low`: it locates code and returns `file:line`. A caller that needs a cross-module check passes a stronger model for that call. `CLAUDE_CODE_SUBAGENT_MODEL` overrides the agent's model for every subagent.
   ```

5. Make the same changes in `docs/guides/ai-strategy.vi.md`. The paragraph after line 5:

   ```markdown
   Trên Claude Code, chín skill của các stage tự đặt effort: `low` cho orchestrate, ship, và progress; `medium` cho execute, quick, và workflow; `high` cho discuss, plan, và review. Effort của skill thay effort của session cho lượt chạy stage đó; `CLAUDE_CODE_EFFORT_LEVEL` vẫn được ưu tiên hơn. <RESULT> Các dòng `/gin:execute` bên dưới là route của developer cho mỗi track, chạy như một subagent theo `Model:` và `Effort:` của track.
   ```

   with `<RESULT>` replaced by `Điều này đúng cả khi bạn gõ lệnh của stage lẫn khi Claude tự nạp stage.` or `Điều này đúng khi bạn gõ lệnh của stage; một stage do Claude tự nạp chạy ở effort của session.` (the same case as step 2); the `/gin:discuss` row effort `high`; and after the table:

   ```markdown
   `gin:agent-researcher` chạy trên `haiku` ở `low`: nó tìm code và trả về `file:line`. Nơi gọi cần một kiểm tra liên module thì truyền model mạnh hơn cho lần gọi đó. `CLAUDE_CODE_SUBAGENT_MODEL` thay model của agent cho mọi subagent.
   ```

6. In `docs/changelog.md`, under `## [Unreleased]`, add to the first `### Changed` heading (line 24, the one followed by the SDD archive entry), as its last item:

   ```markdown
   - On Claude Code the stage skills set their effort (`low` for orchestrate, ship, progress; `medium` for execute, quick, workflow; `high` for discuss, plan, review), and `gin:agent-researcher` runs on `haiku` at `low`. The Antigravity, OpenCode, Copilot, and project `.codex` installs do not receive these keys.
   ```

7. Run `gin docs check docs/guides/ai-strategy.md docs/guides/ai-strategy.vi.md docs/changelog.md` and `python3 -m pytest -n auto tests/workflow_core/test_docs_coverage.py tests/workflow_core/test_retired_*_sweep.py`; both pass. Commit.

## Integration

- **Branch**: `feat/stage-routes`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes
- [ ] `bash tests/install_smoke_test.sh` exits 0
- [ ] The Windows job of `.github/workflows/test.yml` passes on the branch
- [ ] `gin docs check docs/guides/ai-strategy.md docs/guides/ai-strategy.vi.md docs/changelog.md` passes
- [ ] `.planning/knowledge/stage-routes.md` holds the comparison table, both headless results, and the Codex check; the ship note quotes the headless results
- [ ] After `./install.sh` from the branch, `gin orchestrate --plan .planning/plans/2026-11-30-stage-routes.md --workflow-id gin-workflow-stage-routes --check` prints `check: no findings`

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-stage-routes`; track beads close after tests and review pass.
- The spec's risk "an effort set too low on a stage that needs judgement" is checked after ship by comparing reopened beads; this plan records the baseline only through the comparison of track 3.
- An independent review of this plan on 2026-11-30 found that the global Codex install reads the source as is, that the strip must not touch a project's own files, that the PowerShell `-Link` install would write through to the source, and that most transcripts name their bead in prose; the decisions above cover each.
