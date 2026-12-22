---
name: setup
description: Use when a repository needs first-time gin-workflow configuration or explicitly requested setup maintenance.
disable-model-invocation: true
---

# Setup Skill

The repository has a configuration the user approved, written in one session outside the lifecycle. Before initial setup, require no generated configuration, context manifest, or durable approval record: none exists yet. CLI: `gin setup <subcommand>`.

## Quick setup (default)

Setup runs with one main harness. Ask exactly one question at a time and wait for its answer; never infer a required answer.

1. **Project type** — Show the `project` block of `gin setup detect --format json` (stage, shape, monorepo, stack, packages); confirm or edit. Never propose `legacy` unless the user says so.
2. **Rigor** — Suggest `suggested_rigor`. `easy`: no worktree, self-check review; `standard`: worktree for parallel work, independent review; `strict`: always a worktree, independent review with a review ledger.
3. **Verify commands** — Confirm the detected lint, typecheck, test, build, and e2e commands; the user may edit any. On greenfield, ask for `stack_intent` instead.
4. **Code index** — Brownfield or legacy only. When `codegraph.installed` is true and it is not `indexed`: offer `codegraph init`, and run it only on approval. When `codegraph.installed` is false: print one line suggesting CodeGraph with https://github.com/giangdhwhtbr/gin-workflow/blob/master/docs/guides/recommended-tools.md; do not ask, install, or wait.
5. **Task tracking** — `markdown` (default) or `beads` (needs Beads), passed as `--task-tracking`.
6. **Workspace** — Ask whether this repository is the parent of several repositories (services, apps, a frozen legacy, shared Beads). On yes pass `--workspace` to `preset` and `init`; it writes an empty `workspace.repos` and the parent `.gitignore` lines. Then ask for each repository its `path`, `url`, `shape`, whether it is frozen, its default branch, and its checks, run `gin workspace add` for each, and run `gin workspace clone --all`, which installs the hooks. In team mode, after `/gin:team-setup` run `gin team init --all-repos`, then commit and open a pull request in each child.
7. **Host CI**: Ask whether the host runs CI on pull requests. On yes add `--set verify.run_at=host`: the host CI runs the test suite and the pre-push hook runs none. On no, the rigor decides (`push`, or `track` under `strict`).

Each answer becomes a `--set` assignment in `.agent-workflow/config.yaml`. Then:
1. `gin setup preset --project-stage S --project-shape X --rigor R --task-tracking T [--monorepo] [--workspace] [--stack-intent TEXT] --format json` returns the assignments; add any user edits as extra `--set` assignments.
2. Run `init --dry-run` with the harness and every assignment. Present `configuration`, the proposed `rule_packs` (the user may add or remove packs as an extra `--set rules.packs=[...]`), each `rule_tool_checks` item with its `suggest` snippet (suggestions only; setup never edits lint or type configs), the exact files/actions, and any validation error. Do not write on dry-run.
3. Get the user's explicit approval of the proposal in the harness.
4. Run one approved `init` with the same harness and same assignments; it validates before it writes.
5. When `verify.checks` is configured, run `gin hooks install` (quality checks run in `pre-commit`/`pre-push`). If it reports `occupied` or `missing`, show the user the printed instruction; never overwrite a hook.
6. Claude Code main harness only: when `~/.claude/settings.json` has no `autoCompactWindow`, propose `200000` in one sentence: a session then compacts near 200K tokens instead of near its 1M window, and the `gin prime` card brings the workflow state back after it. Write the key only on yes, keep the file's other keys, never change an existing value, and never write project settings.
7. Report the structured result and stop; invoke no lifecycle stage.

One `/gin:setup` completes initial setup. Repeated identical `init` calls are idempotent; lifecycle stages never call setup.

## Explicit maintenance

On an initialized repository, run only the maintenance action the user requested: `detect`, `preset`, `configure`, `refresh`, `update`, `doctor` (reports missing git hooks and missing verify commands, a stale codegraph index, and a greenfield stage that now has sources), `status`, `diff`, `rollback`, `export-bundle`, or `verify-bundle`. Present dry-run output before user-authored configuration changes, upgrades, rollback, or data movement. After bootstrap, protected mutations use the approval and evidence capabilities.

The CLI must not prompt, choose policy, or manufacture approval.
