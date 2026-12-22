# Skill text audit for current models

Epic: gin-workflow-skill-audit
Kind: technical
Points: 13 (39 skills and 6 agents in three plugins with a rule inventory per group, two components removed, three CLI changes; same size as gin-workflow-stage-brief = 13)
Status: confirmed by the user 2026-12-22.

## Goal and scope

Every skill and agent states the outcome it wants in the fewest words that still hold the rules, measured before and after. The text stops disagreeing with itself and with the CLI, and a new session loads less at start.

Baseline, measured on 2026-12-21 at commit 59427977:

| Measure | Value |
|---|---|
| Skills and agents | 39 skills (gin-workflow 30, gin-qa 7, gin-ba 2) and 6 agents |
| `SKILL.md` characters | gin-workflow 129,763; gin-qa 28,986; gin-ba 8,942 |
| Agent file characters | gin-workflow 15,070; gin-qa 2,157 |
| `claude plugin details`, always-on | gin about 1,610 tokens; gin-qa about 391; gin-ba about 159 |
| `claude plugin details`, largest on-invoke | `tech-doc` about 4.7k tokens; `roadmap` about 4.2k; `milestone-close` about 3.2k |
| `gin prime` card in this repository | 9,040 characters, of which 8,677 are the 24 lines of Beads memories |
| Stage chains, `python3 -m workflow_core.budget --report` | largest is `plan` at 7,927 of 12,000 |

What the baseline shows:

- The skill listing is the smaller part of what a session loads at start. The memories on the `gin prime` card are the larger part.
- No two skills do the same job. Nothing dispatches the agent `qa-agent`, and no skill, fragment, or script names the skill `parallel-agents`.
- Several passages disagree with other text or with the CLI. The decisions table lists them.
- A grep for dates, bead ids, and history words found no incident history in skill, agent, or reference text. The roadmap item "incident history leaves the text" becomes a check in the rule inventory.
- The CLI already derives days from points and the `Estimate:` line. The model still computes four milestone values by hand.

In scope:

1. Measure the baseline again at the start and the result at the end, with the same commands.
2. Correct the text that the decisions table lists.
3. Remove the agent `qa-agent` and the skill `parallel-agents`.
4. Rewrite the skill, agent, sibling, and linked reference files of the three plugins against the audit criteria, with a rule inventory before and a reconciliation after.
5. Move the four milestone values from skill text into `gin milestone show --json`.
6. Shorten each memory on the `gin prime` card to its key and its first 160 characters.
7. Make `gin setup doctor` report a `bd prime` hook that runs beside the card.

Out of scope:

- The fragments under `plugins/gin-workflow/src/templates/stage/` and `plugins/gin-workflow/src/references/stage-contract.md`. They are the mode text of `gin-workflow-stage-brief`.
- The rule packs under `plugins/gin-workflow/src/rules/` and the artifact templates.
- Open work that asks for new behaviour in skill files this epic rewrites. `gin-workflow-60uw` (issue 68) edits the `plan` skill, and issue 72 touches the gin-qa skills. `gin-workflow-o9ts` edits the `ship` skill, `gin-workflow-batch-discuss` the `discuss` skill, and `gin-workflow-team-onboarding` the `team-setup` skill. Each merges before this epic starts or after it ships, never while its file group is being rewritten.
- New behaviour in a skill, beyond the rows of the decisions table. The skills `workflow` and `beads-migration` keep their job.
- An eval suite, and checks on harnesses other than Claude Code.
- Raising a cap in `tests/workflow_core/test_token_budget.py`.
- The content of the Beads memories of a project.

Assumptions:

- "The bundled prompt audit" of the roadmap entry is `/doctor prompt-audit` of Claude Code. Its documentation covers `CLAUDE.md` only. This epic applies its three checks by hand through the audit criteria: text written for older models, references to things that no longer exist, and text that contradicts other text.
- `claude plugin details` counts the typed-only skills in its always-on figure, although a session listing leaves them out. The comparison uses the tool's figure both times.
- A version bump and the changelog entry belong to the release steps of `docs/contributing.md`, after this epic.
- Removing the local `bd prime` hook on the maintainer's machine is a manual step, because `.claude/` is ignored by git.

Confirmed summary: the dependency `gin-workflow-stage-brief` shipped on 2026-12-01 (merge 571f4366). It moved the mode text out of the stage skills into 36 fragments, so this epic leaves the fragments and the stage contract alone. The pressure on caps moved with it: no stage chain is near 12,000, and the files closest to a cap are `agents/developer.md` (60 characters left of 4,000), `agents/code-reviewer.md` (84), and the `team` skill (121 left of 6,000). The roadmap counted 36 skills, and 39 exist. On 2026-12-22 the user widened the scope to items 2, 3, 6, and 7 above.

Comments considered: 1, latest 2026-12-01T12:54:31Z

## Approach

### Readers

A file is written for the reader that loads it.

| Reader | Files | How the text is written |
|---|---|---|
| The main session, on a strong Claude model | The ten stage skills and their sibling files, the eleven typed-only skills, the helper skills except `qa-track`, the gin-qa and gin-ba skills, and the reference files these link | Outcome and constraints for a judgement step, the exact command for a fragile step |
| A dispatched worker, which may run a weaker model | The agent files of gin-workflow and gin-qa, and `qa-track` | Concrete steps and exact commands stay. The audit removes repeats and fixes references |

An agent file holds the rules of its worker. Today `plugins/gin-workflow/src/agents/developer.md` line 9 sends the developer to section 2 of the `execute` skill, where lines 23 and 27 address the dispatching session. `plugins/gin-workflow/src/agents/code-reviewer.md` line 65 sends the reviewer to the `review` skill, which opens with the stage brief and the implementer's steps. After this epic neither agent reads a stage skill. Rules that do not fit under the 4,000 character cap of an agent file go into one sibling file that the agent reads by path, as `plugins/gin-workflow/src/skills/review/ledger.md` is read today.

### Audit criteria

Each file meets these six criteria:

1. It opens with its outcome: what is true when the skill or agent has finished.
2. A judgement step states the outcome and its constraints, with the reason when the reason decides an edge case. A fragile step keeps its command, flags, and order.
3. A rule has one home, in the file whose reader acts on it. Other files name the skill or the command.
4. A file has one reader. Text for the dispatching session and text for a worker do not share a file.
5. Emphasis and absolute wording go where an exception exists. The rule names the exception.
6. Every command, flag, path, skill name, and config key in the text exists. `--help` output and a grep are the proof.

A frontmatter description says what the skill does and when to use it. A helper skill names the gin stage or track that uses it.

### Rule inventory and reconciliation

The plan groups the files into tracks with separate file scopes. Each track runs these steps:

1. An agent reads the current text and writes the rule inventory: one row per rule, with the rule, its source line, and its guard. The guard is a CLI test, a text test, or none.
2. The track rewrites the files.
3. A reviewer in a fresh context gives each row one result: kept, with the new line; guarded by the CLI, with the test name; or changed by a row of the decisions table.
4. A row without a result blocks the track. When the reviewer finds a rule worth dropping that the decisions table does not list, the track stops and asks the user.

Every team, workspace, and SDD rule ends as kept or guarded by the CLI. The inventory and its results are saved under `.planning/reviews/` as the review evidence of the track.

### Decisions on text that disagrees

| Text | Decision |
|---|---|
| `review` skill, line 15 against line 20 | A self check is recorded with `gin reviewer record --mode self_check`, which `gin ship check` reads. The words "nothing else here applies" go. |
| `agents/code-reviewer.md`, line 54 against line 65 | A finding has one of four severities, as the review ledger accepts. `CRITICAL` and `IMPORTANT` block. A broken `critical` or `lean` rule and a docs finding take one of those two only when they show wrong behaviour, an unmet criterion or requirement, a security defect, or data loss; otherwise they are `MINOR` (decided by the user on 2026-12-22, at plan approval). |
| The `Next:` line in the `orchestrate`, `ship`, and `plan` skills | The stage contract wins. A stage shows the `Next:` line of its command unless the `gin` skill invoked it. |
| `learn` skill, line 16 | For an unattended workflow the `gin execute` command posts the `[gin learn]` comments. In the session path the session posts them. |
| `project.run_at: host` in `quick`, `review`, and `agents/developer.md` | Both rules stay. `quick` runs the lint and typecheck commands that the CLI returns. The developer and the reviewer run the tests of the changed code. The wording separates the two. |
| `debugging` skill, description | The trigger narrows to a bug, test failure, or build failure met in a gin stage or track. This change of behaviour is intended. |
| `discuss` skill, line 18, and `review` skill, line 14 | The rule stays and names the exception that exists: `quick` for the first, `self_check` for the second. |
| `worktrees` skill, line 42 | The command is `gin reviewer`. |
| Pointers to a stage contract section in `migrate-specs`, `worktrees`, `sdd`, and `team` | These skills do not print the contract. Each states the rule it needs or names the stage that prints it. |
| `schedule` skill, line 18 | The text tells the model to invoke the `execute` skill with `--scheduled`. |
| Slash names, about 65 bare and 22 with the plugin prefix | Text that tells the user what to type uses the form the CLI prints, `/gin:<name>`. Text that tells the model to load a skill uses the skill name. |
| Repeated passages: the setup guard in four skills, the blocking finding definition in three files | One home each, by criterion 3. |

### Removed components

`plugins/gin-workflow/src/agents/qa-agent.md` goes. Two lines of `tests/install_smoke_test.sh` assert that the file exists.

`plugins/gin-workflow/src/skills/parallel-agents/` goes. Its list of cases that must not run in parallel moves to `plugins/gin-workflow/src/skills/execute/workflow.md` when the inventory shows that no other file holds it. The removal also changes:

- the skill lists in `install.sh` and `install.ps1`, and both smoke tests
- `tests/workflow_core/test_token_budget.py`, `tests/workflow_core/test_skill_visibility.py`, and `tests/workflow_core/test_skill_routing.py`
- `docs/reference/skills.md`, `docs/reference/skills.vi.md`, `docs/contributing.md`, and `README.md`

The old skill id stays in the cleanup lists of the installers, so an upgrade removes the installed copy.

### Milestone values from the CLI

`gin milestone show --json` gains four values. `estimate_accuracy` and `capacity_used` keep the definitions that the `milestone-close` skill states today on lines 31 and 32. The other two are the share of closed epics as a percent, and the capacity of the milestone in days beside the sum of its estimates. The change only adds fields, because gin-console reads this JSON. The four keys join the `gin milestone show --json` table of `docs/reference/json.md` and `docs/reference/json.vi.md`, because `tests/workflow_core/test_json_contract.py` fails on a key that the page does not list.

The `milestone-close` skill and `plugins/gin-workflow/src/skills/roadmap/references/milestone-plan.md` read the values and state no formula. The tables that choose a model and an effort stay in the text: no command resolves them, and the choice is a judgement.

### The prime card

`finish()` in `plugins/gin-workflow/src/scripts/workflow_core/prime.py` prints each memory as `- key: value`, with the value cut to its first 160 characters and a `…` after a cut value. When a value was cut, one line before the reference says that `bd recall <key>` prints the full text (`bd memories <key>` cuts it too). `CARD_CAP` stays at 9,500, and the `+N more` line stays for a card that still overflows.

On the baseline card this prints about 4,760 characters of memories in place of 8,677.

### The doctor check

On the `claude` harness, `gin setup doctor` reads the three settings files that `plugins/gin-workflow/src/scripts/workflow_core/execute.py` already reads for `disableWorkflows`. A `SessionStart` hook whose command runs `bd prime` adds an entry to `checks_details` and one line to `actions`. The line says that the card already carries the memories and names `bd setup claude --remove`, with `--global` when the hook is in the user's settings file. The doctor changes no file, and its exit code stays 0, as for the other actions.

### Tests that pin text

- A test that pins a command, flag, config key, path, or JSON field stays. So does a test that bans a phrase.
- A test that pins a sentence goes when a CLI test covers the behaviour. The inventory names that CLI test.
- A test that pins a sentence stays when it is the only guard of the rule. It is updated to the new wording.

## Risks and rollback

| Risk | Mitigation | Rollback |
|---|---|---|
| A removed sentence held a rule that no test covered | The rule inventory and the reconciliation by a fresh reviewer | Each track is one commit and reverts alone |
| A weaker model on another harness reads a stage skill written for a strong Claude model | Agent files and `qa-track` keep concrete steps | Accepted. This epic runs no check on another harness |
| A cut memory hides the main clause of a lesson | The `…` mark and the line that names `bd recall <key>` | One constant in `prime.py` |
| The narrower `debugging` trigger stops loading the skill where it helped | The description names the stages and tracks that use it | Revert the description line |
| The Vietnamese pages drift from the skills | `docs/reference/skills.vi.md` and `docs/guides/claude-workflow.vi.md` change in the track that changes the English page | Revert with that commit |
| A conflict with open work on the `plan`, `ship`, `discuss`, and `team-setup` skills and the gin-qa skills | Each item merges before the epic starts or after it ships | None needed |
| An installed machine keeps the old text | The ship note names `./install.sh --platform all` | None needed |

## Testing

- New unit tests cover the milestone values, the card, and the doctor check. The definitions that leave the skill text become test cases: Monday to Friday, both ends included, no `away` days subtracted, `n/a` without lanes or estimates.
- The tests of `tests/workflow_core/test_prime.py` and `tests/workflow_core/test_prime_team.py` that pin the memory lines are rewritten for the cut form.
- `python3 -m pytest -n auto` passes. This includes the team, workspace, and SDD suites and `tests/workflow_core/test_stage_brief.py`, which the roadmap entry names as part of the acceptance.
- `bash tests/install_smoke_test.sh` passes, because the installers change.
- `mkdocs build --strict` passes.
- No cap in `tests/workflow_core/test_token_budget.py` is raised.
- Every inventory row of every track has a result.
- The measurement lists every file before and after. The always-on total of `claude plugin details`, the sum of its on-invoke figures, and the size of the `gin prime` card are each lower than the baseline. A file that grew states why.

## Open Technical Questions
