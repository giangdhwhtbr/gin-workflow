# Ship checks and options in the CLI

Epic: gin-workflow-cli-ship
Kind: technical
Points: 8 (four options, a close subcommand, and the checks of every mode; same size as gin-workflow-ch2v = 8)
Status: draft for user review.

Paths below are relative to the repository root; a bare `SKILL.md` is `plugins/gin-workflow/src/skills/ship/SKILL.md`. Markers `D-n`, `E-n`, and `A-n` point to the sections "Decisions", "Evidence", and "Assumptions" at the end. The spec was drafted by an agent from the repository and the Claude Code docs, its citations were checked by a second agent, and the maintainer answered the open questions on 2026-11-29 (a shadow run for `gin-workflow-batch-discuss`).

## Goal and scope

Shipping takes two or three model turns: the user sees the checks, picks an option, and the tool runs it (A-1 says how a turn is counted).

Today the ship skill is 8,895 characters and its stage chain is 11,945 of 12,000. The model runs every step by hand: three to six checks, a workspace detection snippet in bash, and per option a chain of ledger cleanup, the suite, the merge, worktree and branch cleanup, and a close-out of six tracker calls. Each step is a model request that carries the whole session context. The brief puts ship at 15% of main-session prompt tokens.

Platform check (roadmap constraint "Platform first"). Claude Code has a bundled `/ship`, which needs Claude Code v2.1.330 or later; part of its behaviour needs v2.1.331. It commits, pushes, opens a GitHub pull request, reviews the change with `/code-review`, then watches the pull request and pushes fixes; `/steward` is the same watch without the review (E-13). It starts only from a line the user types, never from a skill or a program (E-14). It knows nothing of gates, the review ledger, Beads, lanes, or workspaces, and it opens no pull request outside GitHub. So it replaces none of the ship checks or the close-out. gin keeps opening the pull request, and the handoff may point to `/steward` (D-2).

In scope:

- `gin ship check`: the checks the skill lists today, in one read-only call (D-4).
- `gin ship merge`, `gin ship pr`, `gin ship keep`, `gin ship discard`: the approved option, in one call, stopping at the first failure with its cause.
- `gin ship close`: cleanup and close-out after a merge that happened on the host (D-5).
- The close-out (beads, `[gin ship]` comments, `record shipped`) as the last part of `merge` and of `close`.
- Solo, team, workspace, SDD, standalone-bead, and markdown-backend behaviour of those commands.
- A thin ship skill that keeps the options, the approval, the knowledge step, and failure handling.
- The stage keeps the name `ship` (D-1).
- Docs in both languages, and the tests that pin skill phrases moved to CLI behaviour.

Out of scope:

- Approval rules: who must approve what, and where it is recorded, stay as `references/stage-contract.md` has them (E-5).
- Review policy, including one branch review at ship for `low` tracks: `gin-workflow-review-by-risk` (E-15).
- The preflight and the mode text of the skill as a `gin stage ship` brief: `gin-workflow-stage-brief`. This epic leaves the mode sentences the tests require in the skill (E-15).
- Starting ship without a typed command, and the `/gin` router: `gin-workflow-one-entry` (E-15).
- `specs lint`, `specs trace`, `specs archive`, `gin-qa cases check`, `review-ledger.py`, `gin evidence run`, `gin worktree cleanup`, `gin team check`, `gin team complete`, `gin team sync`: called, not changed.
- Pushing the base branch after a local merge: the skill does not do it today (E-20).
- `bd ship <capability>` for cross-repository epics: not part of the ship skill today.
- The JSON of `gin state`: no key changes (E-17).
- Verifying the Codex, OpenCode, Copilot, and Antigravity builds. They are built from the same `src/`, so they receive the thinner skill and the new CLI; this epic verifies Claude Code only. This departs from the wording of `.planning/roadmap.md:43` ("get no new behaviour") by the maintainer's decision of 2026-11-29, the same decision as for `gin-workflow-cli-orchestrate` (D-6, E-12).

## Approach

### Command surface

```
gin ship check   [--workflow-id ID] [--base BRANCH] [--lane NAME] [--format text|json] [--repository PATH]
gin ship merge   [same flags] [--actor ID]
gin ship pr      [same flags] [--branch NAME] [--title TEXT] [--body-file PATH]
gin ship keep    [same flags]
gin ship discard [same flags] [--confirm discard]
gin ship close   [same flags] [--actor ID] [--evidence <merge commit|pr-url>]
```

`ship` joins `TOP_COMMANDS` in `workflow_core/cli.py` and lives in a new module `workflow_core/ship.py`. It calls the existing `workflow_core` functions in process where they exist (`state_payload`, `hooks.status_report`, `verification.run`, `worktrees.cleanup`, `tasks`, the `record` path, `team_host`), and runs `gin-qa` as a subprocess. The review ledger is not part of `workflow_core`: its commands (`validate --in-history`, `render --check`, `cleanup`) are in the standalone script `plugins/gin-workflow/src/scripts/review-ledger.py`, which the skill runs with `python3` today. `gin ship` runs that script as a subprocess with the same arguments; whether it calls the sibling `review_ledger` package in process instead, as `close_guard.py:14` does for one function, is left to plan (TQ-2).

Shared rules:

1. **Context.** Every subcommand first resolves, without changing directory: the main checkout, whether the current folder is a linked worktree, the current branch or a detached HEAD, the base branch, the workflow and its epic, and the modes (team, workspace, SDD layout, review ledger, `verify.run_at`, task backend). This replaces the bash snippet of skill step 2, so it also runs on Windows.
2. **Workflow.** `--workflow-id` is optional and defaults to `default-workflow`, exactly as in `gin state` (`workflow_core/lifecycle_cli.py:845`). The skill always passes the id. The session rule of `gin prime` is not used (D-7).
3. **Base branch.** `--base`, else the base the plan names, else the merge base with `main` or `master`. None found: exit 2 with `pass --base <branch>`; the skill then asks the user (E-2).
4. **Output.** One line per step: `ok`, `warn`, `skipped`, or `failed`, the step name, and a short detail. A failure adds `cause:`, `done:` (the steps already applied), and `next:` (the command or the decision that resolves it). `--format json` prints the same as one object; the flag is spelled as in `gin state`, and there is no `--json` (D-7). No `gin state` key changes.
5. **Exit codes.** 0: every step passed, warnings included. 1: a check failed, a gate is unmet, or a step of an option failed; the output names it. 2: usage, identity, host CLI, tracker, or version-pin problem to fix first. This is the convention of `gin team` and `gin record` (E-9).
6. **First failure.** A subcommand stops at the first failed step, changes nothing after it, and never retries (E-3).
7. **Resume.** Running the same subcommand again after the cause is fixed finishes the work: a step already applied (ledger deleted, branch merged, worktree removed, bead closed, comment written, gate recorded) is reported `ok (already done)` and skipped. Nothing is rolled back automatically (A-4).
8. **Clean tree.** `merge`, `pr`, and `close` refuse (exit 1) when `git status --porcelain` is not empty in the worktree or in the main checkout, and name the files (E-2). `discard` also refuses on a dirty main checkout, but lists the worktree's own uncommitted and untracked files as what will be lost instead of refusing on them. That exception is not in the skill, whose clean-tree rule covers every option; it is inferred from the discard step, which lists what will be deleted and then resets and cleans the tree (A-17).
9. **No approval in the CLI.** The commands record no approval and ask nothing on a terminal. The skill gets the approval in the harness before it runs `merge`, `pr`, `discard`, or `close` (E-5). `merge`, `pr`, and `close` take no confirmation flag; `discard` needs `--confirm discard` (D-3).
10. **Never** a force-push, a rebase of the base branch, a wildcard or unresolved path, or the removal of a worktree the harness owns (E-24).

### `gin ship check`

Read-only: it writes nothing, in the repository or in the tracker, and can run at any time and any number of times (D-4). Steps, in this order. Warnings never stop the run; a `failed` step ends it with exit 1.

1. `gate`: `implementation_complete` is satisfied for the workflow (from the same read as `gin state`). In team mode: every track the lane delivers is closed (see Team mode). A gate that is `unknown` exits 2 with the tracker cause.
2. `hooks` (warn only): the result of `gin hooks status`, in a workspace `--all-repos`. Names each hook that is not `ok`, or that `verify_commands` is empty, with `gin hooks install` (`--all-repos`) as the remedy (E-4).
3. `review waivers` (warn only): each entry of `review_waivers`, as a track closed without review, with reason and actor.
4. `acceptance` (warn only, Beads backend): when a team member has the role `ba` and the epic has no `[gin accept]` comment: `no BA acceptance ([gin accept]) on <epic>`.
5. `prep` (warn only): each closed `prep` bead of the epic (id, title, close reason) as closed without review; each open one as closed at close-out.
6. `ledger` (only with `project.review_ledger`): for each closed track bead of the epic that is not in `review_waivers` and not labelled `prep`: `validate --in-history`, then `render --check`. Then the paths changed between the newest approved commit and HEAD may lie only under `.planning/specs/`, `.planning/reviews/`, `.planning/knowledge/`, and the SDD spec folders; any other path fails with `next: gin task reopen <last approved track>, then review again`. With the ledger off this step is `skipped`, and the check covers only that the tracks are closed (step 1). The skill keeps today's confirmation that each track's review is approved or waived (`SKILL.md:16`), so no gate is loosened (D-8, E-18).
7. `sdd` (only with `project.layout: sdd`): `specs lint --change <epic> --against <base>` and `specs trace --change <epic>` (team mode: `--ref <repo>=<lane branch>` per unmerged lane). A `missing` REQ warns under `easy` rigor and fails under `standard` and `strict`. A duplicate base ID fails with `next: gin specs renumber, then run the check again`. The archive is not run here (D-4).
8. `qa`: with `gin-qa` on PATH and the SDD layout, `gin-qa cases check --change <epic> --format json`; exit 1 fails with its findings; exit 2 is reported and the step is `skipped`. Without gin-qa or the SDD layout: `skipped: QA check` (E-25).
9. `lane plan` (team mode with a lane plan): `gin team check-plan <lane plan>` must exit 0.
10. `pending`: what `merge` or `pr` will do before it integrates: the track branches to merge into `feat/<topic>`, in plan order, and the SDD archive (D-4).
11. `pull request`: when the branch has a pull request on the host, its URL and state (`open`, `merged`, `closed`). A merged one adds `next: gin ship close --evidence <pr-url>` (D-5). A host that cannot be asked is `skipped` with the cause.
12. `options`: the options this workflow offers, exactly as the skill presents them: four for a named branch; `pr`, `keep`, `discard` for a detached HEAD; `pr` and `keep` when `team.approvals.ship` has a policy. Plus the context: workflow, epic, branch, base, worktree path, modes.

### `gin ship merge`

Refuses (exit 1) on a detached HEAD and when `team.approvals.ship` has a policy. Runs the checks of `gin ship check` first, so a merge never runs on a stale check (A-5). Then, outside a workspace:

1. `integrate`: on `feat/<topic>`, merge each track branch that has its own worktree, in plan order. A conflict fails with the two branches and the conflicting files; the merge is aborted so the tree stays clean (D-4).
2. `archive` (SDD layout): `specs archive --change <epic>` and the commit `docs(specs): archive <epic>` on the feature branch, as `skills/sdd/SKILL.md:29` has it. Exit 1 of the archive fails with its findings (D-4).
3. `ledger cleanup` (review ledger on): `review-ledger.py cleanup --bead-id <id>` for each closed track bead that is not `prep` (a standalone bead is its own track), then one commit of the deletion on the feature branch, so it lands with the merge. A `remote_error` of the cleanup is carried to the final report.
4. `evidence` (`verify.run_at: push`): `gin evidence run` on the feature branch. A failure stops before the merge; the output names the cleanup commit and `git revert <sha>` in case the merge is abandoned (A-6). A passing record for the same tree is reused, as today (E-19).
5. `base`: in the main checkout, `git checkout <base>` and `git pull --ff-only`. A base that cannot fast-forward fails with `next: decide how to update <base>`; the command never rebases it. A base without an upstream skips the pull (A-7).
6. `merge`: `git merge <feature branch>`. A conflict fails and leaves the merge in progress for the user, naming `git merge --abort`.
7. `cleanup`: for each track worktree, `gin worktree cleanup <track-id>` from the main checkout, then `git worktree prune`, then `git branch -d <feature branch>`. A worktree the harness owns (not under `.planning/worktrees/`) is reported and left (E-24).
8. `close-out`: see below.

The command does not push the base branch (E-20).

Once the feature branch is deleted, the merge commit is the newest reflog entry of the base that records its merge. That entry counts only when its commit contains every `<feature>-t<N>` branch that still exists. A fast-forward of the plan alone is therefore no merge of its tracks. When the commit lacks one, `merge` and `close` fail and name every track branch it lacks.

### `gin ship pr`

1. On a detached HEAD: `--branch NAME` is required; `git checkout -b NAME`.
2. `integrate` and `archive` as in `merge` steps 1 and 2 (D-4).
3. `host` precheck: the CLI the option needs is on PATH and signed in (`gh` outside team mode; the `team.host` CLI in team mode). Missing: exit 2 before anything is pushed (A-8).
4. `evidence` (`verify.run_at: push`): `gin evidence run`; a failure stops before the push.
5. `push`: `git push -u origin <branch>`. Never forced.
6. `open`: outside team mode `gh pr create --fill` (`--title` and `--body-file` replace `--fill` when given); in team mode the `team.host` command of `team/references/hosts.md`. A pull request of the branch that is still open is reused. `pr_for_branch` returns the newest pull request of any state (`workflow_core/hosts/base.py:35`), so the command reuses it only when its state is `open`; a merged or closed one is reported and a new one is opened. The command prints the pull request URL.
7. `handoff`: when the host is GitHub, team mode is off, and the review ledger is off, the output ends with one line: `Optional: type /steward to have Claude watch this pull request's checks and comments.` In every other case the line is left out (D-2).
8. The worktree and the branch stay. No bead is closed: the epic closes only after the merge, with `gin ship close` (E-7, D-5).

### `gin ship keep`

Prints the branch and the worktree path. Changes nothing. Exit 0.

### `gin ship discard`

1. Without `--confirm discard`: prints what will be deleted (the branch and its commits that are on no other branch, uncommitted and untracked files, each track worktree) and exits 1 with `next: the user types discard`. Nothing changes (D-3).
2. With `--confirm discard`: `git reset --hard HEAD` and `git clean -fd` in the worktree. For a named branch: worktree cleanup as in `merge` step 7, then in the main checkout `git checkout <base>` and `git branch -D <feature branch>`. A detached HEAD is only reset; the harness owns its removal.
3. No bead is closed or changed; the output says the epic stays open (A-9).

The skill passes the flag only after the user typed the word `discard` in the chat. Refused when `team.approvals.ship` has a policy, because the skill offers only `pr` and `keep` there (E-8).

### `gin ship close`

For a merge that happened on the host: the pull request option outside team mode, and every team lane (D-5).

1. `merged`: with `--evidence <merge commit>`, the commit is on the base branch after `git pull --ff-only` in the main checkout; with `--evidence <pr-url>`, the host reports the pull request merged; without `--evidence`, the pull request of the branch is looked up and must be merged. Not merged: exit 1, nothing changes. This step is what sees a squash merge, which git alone cannot.
2. `cleanup`: as `merge` step 7. The feature branch is deleted with `git branch -d`; after a squash merge git refuses that, and the step reports the branch as left, with `git branch -D <branch>` for the user (A-18).
3. `close-out`: see below, with the merge commit or the pull request URL as evidence.

`gin ship merge` ends with the same cleanup and close-out code. In team mode `close` does the member's part only (see Team mode).

### Close-out

Runs at the end of `merge` and of `close`. Each step is idempotent.

1. Close each open `prep` bead of the epic with `--reason "not needed: <epic> shipped"` and report it.
2. Close the remaining open beads of the epic, then the epic, with the reason `shipped: <merge commit or pull request URLs>`, the form `gin team complete` already writes (E-26). Closing the epic is what marks `shipped` (E-7).
3. A standalone bead (its own epic): `record shipped --workflow-id <bead> --evidence <merge commit> --actor <id>`; in a workspace one `--evidence "<repo>:<merge commit>"` per repository and `parent:<merge commit>`; in team mode with a `ship` policy the pull request URL, the actor from the git email. `--actor` defaults to `git config user.email` (A-11).
4. For each dependent of the epic with `issue_type: epic` and status `open` or `in_progress`: the `[gin ship]` comment with the merge commit and the design doc (the `evidence` of the latest `requirement.confirmed` event, else `none`). A failed comment is a warning and never blocks. With the markdown backend: one line that there are no comments.
5. Print each entry of `warnings` of the workflow's state, the merge commit, the beads closed, and the epics commented.

In team mode steps 1, 2, and 4 do not run: the close-out never closes the epic, a `prep` bead, or a track of another lane, because "A member's ship covers only their own lanes; an area lead runs `gin team complete <epic>` once a merged PR lists every track" (`skills/team/SKILL.md:42`). The output says the epic stays open for `gin team complete`.

Branch or worktree cleanup never proves completion: `shipped` comes only from the closed epic or the recorded gate.

### Modes

**Solo (no team, no workspace).** As above. Ship runs from the `feat/<topic>` checkout.

**Team mode** (stated because the roadmap requires it of every epic; E-8, E-21).

- `gin ship check` delivers one lane: `--lane`, else the lane of the current branch `feat/<topic>-<lane>`. The `gate` step needs the closed tracks of that lane that no merged pull request lists yet, not `implementation_complete`. Open tracks stay for a later pull request of the lane.
- With a `team.approvals.ship` policy, `merge` and `discard` are refused and `options` lists `pr` and `keep`. Without a policy `merge` runs as outside team mode, but its close-out is limited as above.
- `gin ship pr` pushes the lane branch and opens or reuses the open pull request with the `team.host` command. It fills the generated template: `Plan:`, `Tracks:` with every delivered track number, `Beads:`, and one line per track under `## Tracks` from the bead titles; `--body-file` replaces that text (D-9). It ends with `Needs ship approval: run gin team check --gate ship <pr-url> before merging.`
- The step "ask for approval of the latest commit (with roles, from that role)" of `skills/team/SKILL.md:42` stays in the skill (D-9).
- `gin team check --gate ship`, the merge on the host, and `gin team complete <epic>` by an area lead stay separate commands that the skill names, as today. No approval policy changes.
- `gin ship close`, after the lane's pull request merged, does the member's part only: the lane worktree cleanup (`gin worktree cleanup <epic>-<lane>`, only when the lane has no open track), `record shipped --evidence <pr-url>` for a standalone bead, and `gin team sync` with `team.beads_sync` (D-5).
- Checked on the team's project before the release that carries it; the ship note records the result (E-21).

**Workspace.** One integration item per `Repo:` that has tracks, then the parent (spec, plan, docs). `merge`, per child and in plan order: merge its track branches into the child's `feat/<topic>`, run `gin evidence run` in the child (`verify.run_at: push`), merge `feat/<topic>` into the child's default branch; the parent last. A failure in one repository stops the run; repositories already merged stay merged and the output lists them (A-4). Worktree cleanup uses `gin worktree cleanup --repository <repo> <track-id>` from the parent. `record shipped` carries one merge commit per repository. `pr` outside team mode pushes and opens one pull request per item, the parent last (A-14). In team mode the workspace opens the parent's `feat/<topic>` pull request, and `gin team complete <epic>` closes the epic once every pull request has merged.

**SDD layout.** Lint, trace, the QA check, and the archive are called as the `sdd` and `qa-track` skills describe; nothing in them changes. Only the place of the archive moves, from before the options to the start of `merge` and `pr` (D-4).

**Markdown task backend.** The acceptance warning and the `[gin ship]` comments are skipped with one line each.

### What the skill keeps

`skills/ship/SKILL.md` keeps:

- the setup guard and the contract read;
- one call to `gin ship check` and how to report its result;
- the confirmation that each track's review is approved or waived, which the CLI cannot read with the ledger off (D-8);
- the knowledge reconcile per `learn` and its commit on the feature branch, before the options (E-23);
- the exact option lines;
- getting the approval before a subcommand runs, the typed word `discard` before `--confirm discard`, and in team mode asking for approval of the latest commit from the listed role (D-3, D-9);
- what to do for each failure: report, never retry, `debugging` for a failed suite, reopen and review for a change after approval, ask for a base that cannot fast-forward or a conflict;
- the refresh of installed snapshots for a plugin source repository;
- the handoff list and the `Next:` line, with the `/steward` line when `gin ship pr` printed it (D-2);
- one sentence each that names the `team`, `sdd`, and `qa-track` skills, which the on-demand tests require (E-10).

It loses: the bash detection snippet, the ledger commands, the per-option command chains, the cleanup commands, and the close-out commands.

### Docs

- `docs/reference/cli.md`: a `## \`gin ship\`` section with the six subcommands, the steps, and the exit codes (the docs coverage test requires the heading, E-11).
- `docs/concepts/lifecycle.md` (Ship section and the plain-steps paragraph), `docs/concepts/state-model.md` (ledger cleanup sentence), `docs/getting-started.md`, `docs/reference/skills.md`, `docs/guides/claude-workflow.md`, `team.md`, `workspace.md`, `sdd.md`, `git-flow.md`, each with its `.vi.md`, where they describe ship's steps.
- Two sentences that are wrong today are corrected while their paragraphs are rewritten: `lifecycle.md` says ship runs `usage collect`, and `getting-started.md` says ship runs no tests (see Not verified).
- The Claude Code guide, in both languages, says (D-1): gin's stage is `/gin:ship`; `/ship` is Claude Code's own command and does not run gin's checks or close-out. With gin installed, the first `/ship` typed in a session prints `Nothing started. /ship is a command built into Claude Code` and has to be typed again to run the built-in. After a gin pull request, `/steward` can watch it (D-2).
- `docs/changelog.md`.

## Risks and rollback

- **A destructive step run by a program.** `discard` deletes a branch and untracked files. The command lists first and needs `--confirm discard`; the skill passes it only after the user typed the word (D-3). The flag does not prove a person typed it; the chat approval and the harness's permission prompt stay the human gate.
- **A half-finished merge.** Rule 7 (resume) and the `done:` line of a failure are the mitigation. One case needs a decision in plan: after `integrate`, a second run of the ledger step compares the newest approved commit with a HEAD that now holds the other tracks' commits (TQ-1).
- **A conflict found after the choice.** With a read-only check, a conflict between track branches shows only once `merge` or `pr` runs, and `keep` leaves the tracks unmerged and the change unarchived (D-4). The `pending` step names the branches beforehand.
- **Behaviour drift from the skill text.** The tests that pinned the order of the skill's sentences become behaviour tests of the same order (see Testing).
- **Team and workspace paths cannot run on the maintainer's machine.** Fixture tests cover them; the team's project is the check before release.
- **The suite inside one command.** The full suite takes 195 s on this host after the optimisation of 2026-11-14 (342 s before; `.planning/knowledge/test-suite-speed.md:16`). `merge` and `pr` therefore run longer than a default tool timeout, and the skill runs them with a long timeout or in the background (A-15).
- **The built-in `/ship`.** Whether `/gin:ship` loads and can be invoked by the model on Claude Code 2.1.330 or later is checked by hand before release. If the check fails, the fallback is to rename only what the user types and the skill folder, keeping the stage id, the gate, the config key, and `gin ship` (D-1); that rename is not planned in this spec.
- **Other harness builds get an unverified skill.** They receive the thinner skill and the CLI without a run (D-6).
- **Rollback.** Revert the merge commit and reinstall. The skill of the previous release works without `gin ship`; no event type, bead field, or config key is added.

## Testing

- `tests/workflow_core/test_ship_cli.py` (new), on temporary git repositories with the in-process CLI runner, and one subprocess test per subcommand:
  - `check`: each step's `ok`, `warn`, `skipped`, and `failed` output; exit 0, 1, 2; nothing written (HEAD, index, refs, and the tracker unchanged) even with track branches to merge and an SDD archive pending; the option list for a named branch, a detached HEAD, and a team ship policy; `--format json`; the default `default-workflow`.
  - `merge`: the order integrate, archive, ledger cleanup, evidence, base fast-forward, merge, worktree cleanup, branch deletion, close-out; a failing suite leaves the base untouched; a base that cannot fast-forward is not rebased; a conflict stops; a second run after each failure point finishes without repeating a step.
  - `pr`: evidence before the push; no push when the host CLI is missing; an open pull request is reused, a merged or closed one is not (host mocked); the `/steward` line only on GitHub, outside team mode, with the ledger off.
  - `keep`: no change.
  - `discard`: without the flag nothing changes and the list is printed; with it the branch and worktrees are gone and no bead changed; a detached HEAD is only reset; a dirty main checkout refuses.
  - `close`: an unmerged branch or pull request changes nothing; a merge commit on the base and a merged pull request both pass; a squash merge leaves the branch and names it.
  - close-out: prep beads closed with the fixed reason; the epic closed last; `record shipped` for a standalone bead with one and with several `--evidence`; `[gin ship]` comments only on open dependent epics; a failed comment is a warning; markdown backend.
  - team: the lane gate; refused `merge` and `discard` under a policy; the filled pull request text and `--body-file`; `merge` and `close` leave the epic, the prep beads, and the tracks of other lanes open. Workspace: per-repository order with the parent last, and a stop in the second repository.
- Moved from skill text to behaviour: `test_token_budget.py` (`test_ship_validates_every_track_ledger_in_history`, `test_ship_cleans_ledgers_on_the_feature_branch_before_merging`, `test_ship_merge_never_rewrites_the_local_base`), `test_skill_routing.py` (`test_ship_skips_prep_tasks_in_ledger_checks_and_closes_them`, `test_ship_runs_the_suite_once_with_push`, `test_ship_merge_tests_the_feature_branch_before_the_base`, `test_ship_merges_track_branches_outside_a_workspace`, the `gin hooks status --all-repos` and `gin team complete <epic>` assertions), `test_epic_comments.py` (`TestShipCommentsDependents`).
- Kept on the skill: knowledge before the options, the `team`, `sdd`, and `qa-track` on-demand sentences, the setup guard, the handoff line, the review confirmation of D-8.
- Budget: the ship chain stays within 12,000; the ship note records the skill and chain size before (8,895 and 11,945) and after (A-16).
- `test_docs_coverage.py` finds `## \`gin ship\``; `gin docs check` passes.
- Measured and written in the ship note: model requests and main-session prompt tokens of one ship before and after, from a transcript scan (A-1).
- Manual, on Claude Code 2.1.330 or later, with gin installed by `install.sh` and by the marketplace (D-1): `/gin:ship` is in the `/` menu and runs the gin skill; the model can invoke the skill when the prime card's `Next:` line names it; typing `/ship` prints the built-in's notice once and runs the built-in on the second try. The result goes into the ship note.
- Full suite `python3 -m pytest -n auto` at push.

## Open Technical Questions

- TQ-1: After `integrate` has merged the track branches, a second `gin ship merge` or `gin ship pr` runs the ledger step again. Does "only spec, review, and knowledge paths changed since the newest approved commit" still hold when HEAD now contains the other tracks' commits, and if not, what does the step compare instead (for example each track's approved commit against the merge that brought it in)? Found by reading, not by running (see Not verified).
  Decision: The ledger step judges only the commits that no approved commit contains: `git log -c --name-only HEAD --not <approved commit of each closed track>`. Before `integrate` this is today's `<newest approved>..HEAD` for tracks on one branch; after it, the commits the track merges brought in are reachable from an approved commit and are left out. `-c` lists a merge only for paths that differ from every parent, so a clean track merge lists nothing and a hand edit inside a merge is still judged. A test covers both merges. Amended by the maintainer on 2026-12-14 (`gin-workflow-e1fg`): a waived track has no approved commit, so its commits made straight on `feat/<topic>` after the newest approval failed the path rule. The commit a waiver records now counts as an approved commit of the waived track, and commits after it are still judged. `gin task close --waive-review` records the tip of the track branch `feat/<topic>-t<N>`, else the HEAD of the track worktree, as `head` of the `review.waived` event. It records no commit when neither exists. A waiver without `head`, such as one recorded before this decision, leaves the track's commits judged.
- TQ-2: Does `gin ship` reach the review ledger by running `review-ledger.py` as a subprocess (the draft's default, the same calls the skill makes), or by importing the `review_ledger` package in process, as `workflow_core/close_guard.py:14` does for `load_ledger`?
  Decision: A subprocess: `gin ship` runs `review-ledger.py` with the interpreter that runs gin and the arguments the skill passes today, so the ledger's own exit codes and messages are the ones reported.

## Decisions (maintainer, 2026-11-29)

- **D-1 (was Q-1). The stage keeps the name `ship` everywhere:** `/gin:ship`, `gin ship`, the stage id, the gate. A manual check on Claude Code 2.1.330 or later confirms that `/gin:ship` loads and can be invoked. Only if that check fails does the fallback apply: rename what the user types and the skill folder, nothing else. The docs sentence says that with gin installed the first typed `/ship` prints the built-in's notice and has to be typed again.
  Known facts behind it:
  - The reserved-name row is not limited to personal and project locations: "A skill or command of yours named `ship`, `ship-local`, or `steward`: Where `/ship` is available, the bundled `/ship` or `/steward`. Claude Code doesn't load yours" (https://code.claude.com/docs/en/skills).
  - Plugin skills are namespaced: "A plugin skill and a skill at any of the locations above: Both load, because plugin skills are namespaced as `/plugin-name:skill-name`" (same page).
  - A plugin's `ship` is named in the troubleshooting page: "Another command, such as a plugin's, has the same name. To run the built-in command, type the same line again. To run the other one, follow the message, which gives its name or says where to find it" (https://code.claude.com/docs/en/ship-command-troubleshooting), in the row of the message `Nothing started. /ship is a command built into Claude Code`.
  - `install.sh:982` installs gin under `~/.claude/skills/gin`, and the skills page says of that layout: "add a `.claude-plugin/plugin.json` to a personal or project skill folder and Claude Code can load it as a plugin named `<name>@skills-dir`" (https://code.claude.com/docs/en/skills).
  - Had option B been chosen: 20 files under `docs/` contain `gin:ship` (39 contain the word `ship`), so the rename would touch about 20 docs pages.
- **D-2 (was Q-2). gin opens the pull request; the handoff may suggest `/steward`.** `gin ship pr` pushes and opens the pull request. On GitHub, outside team mode, with the review ledger off, the handoff adds one line suggesting `/steward`.
  Known facts behind it (https://code.claude.com/docs/en/ship-command):
  - "`/ship` proceeds with no confirmation prompt"; "Before the commit, and again before the push, a line that ends `Esc to cancel` says what's about to happen. If you do nothing, `/ship` continues after a few seconds."
  - It commits only there: "In a repository on github.com that isn't a fork, `/ship` can commit your uncommitted changes, push the branch, and open the pull request before the review."
  - "Open the pull request yourself, then run `/ship`, if you want any of these: A draft pull request; Another base branch; Your repository's pull request template; A pull request on GitHub Enterprise or from a fork".
  - gin cannot start it (E-14), and its review would repeat gin's per-track review.
- **D-3 (was Q-3). `discard` needs `--confirm discard`** and prints the deletion list without it. `merge` and `pr` need no flag (`close` neither, by the same rule).
- **D-4 (was Q-4). `gin ship check` is read-only.** `merge` and `pr` start with the track merges and the SDD archive. Today both happen before the options: the archive commit at `plugins/gin-workflow/src/skills/sdd/SKILL.md:29` ("Before options ... Then on the feature branch: `specs archive --change <epic>`, commit"), the track merges at `plugins/gin-workflow/src/skills/ship/SKILL.md:22`.
- **D-5 (was Q-5). A subcommand `gin ship close [--evidence <merge commit|pr-url>]`** closes out after a merge on the host. In team mode it does the member's part only.
- **D-6 (was A-12, with E-12). Other harness builds** receive the thinner skill and the new CLI; verified on Claude Code only. This departs from the wording of `.planning/roadmap.md:43` ("get no new behaviour") by the maintainer's decision, the same as for `gin-workflow-cli-orchestrate`.
- **D-7 (was A-2 and A-3, shared with `gin-workflow-cli-orchestrate`).** `--workflow-id` is optional and defaults to `default-workflow`, exactly as in `gin state` (`plugins/gin-workflow/src/scripts/workflow_core/lifecycle_cli.py:845`); the skill always passes the id; the `gin prime` session rule is not used. Machine output is `--format json` (`lifecycle_cli.py:844`), not `--json`.
- **D-8 (was E-18 as a behaviour).** With the ledger off, `gin ship check` checks only that the tracks are closed. The skill keeps today's confirmation that each track's review is approved or waived (`plugins/gin-workflow/src/skills/ship/SKILL.md:16`). No gate is loosened.
- **D-9 (was A-13).** In team mode the CLI fills `Plan:`, `Tracks:`, `Beads:` and one line per track; `--body-file` replaces the text. The step "ask for approval of the latest commit (with roles, from that role)" of `plugins/gin-workflow/src/skills/team/SKILL.md:42` stays in the skill.
  Decision (maintainer, 2026-12-14, `gin-workflow-e1fg`): in a workspace the parent's `feat/<topic>` pull request stays as it is, with `Plan:` and `Beads:` and no `Tracks:` line. A `Tracks:` line would make `gin team complete` and `gin team deps` count that merged pull request as the delivery of the lane tracks (`team_beads.delivers`). Its `Beads:` lists only the first lane shipped, because a later lane reuses the open pull request without editing it. Listing every shipped lane would need a body edit on reuse, and that was not chosen.

## Evidence

- **E-1. Kind and points.** Technical, 8 points. Bead `gin-workflow-cli-ship`: labels `kind:technical, roadmap`, metadata `points: 8`, "points_reason: four options and the checks of every mode; same size as gin-workflow-ch2v = 8". Also `.planning/roadmap.md:168` and `.planning/roadmap.md:170`.
- **E-2. Which checks, in which order, how the base is found, and the clean tree.** `plugins/gin-workflow/src/skills/ship/SKILL.md:16-22` (gate, hooks, waivers, BA acceptance, ledger, SDD, QA, team, knowledge, track merges); `SKILL.md:29` ("Base branch: from the plan, else `git merge-base HEAD main || git merge-base HEAD master`, else ask"); `SKILL.md:33` ("Before creating a PR, merging, force-pushing, or cleanup: get approval (stage-contract Approvals), and confirm `git status --porcelain` is clean in both the worktree and `MAIN_ROOT`"). That sentence exempts no option; the discard exception of rule 8 is A-17.
- **E-3. A failed check stops; nothing retries.** `SKILL.md:16`: "Run only these plain steps and stop on the first failure, reporting it to the user without retrying". `docs/concepts/lifecycle.md:94`: "A failure stops `ship` and reports; it does not retry."
- **E-4. The hook status only warns.** `SKILL.md:16`: "and continue: it never stops ship". `gin hooks status` exits 1 when not ok: `plugins/gin-workflow/src/scripts/workflow_core/hooks.py:368-371`; the report is built at `hooks.py:159-165`.
- **E-5. Approvals do not change and are given in the harness.** `.planning/roadmap.md:49`: "Gates, evidence, and approvals do not change. A merge, a pull request, or a force-push still needs explicit approval." `plugins/gin-workflow/src/references/stage-contract.md:17`: "Get explicit user confirmation in the harness before each action below"; rows at `stage-contract.md:25-28` (pull request, merge, force-push, "Discard work (the user types `discard`)"). The epic's out of scope: "approval rules, which stay as they are" (`.planning/roadmap.md:174`).
- **E-6. Order inside the merge option.** `SKILL.md:34`: ledger cleanup and its commit, then `gin evidence run` with `project.run_at: push`, then `git checkout <base> && git pull --ff-only`, "if the base cannot fast-forward, stop and ask instead of rebasing it", then `git merge`, cleanup, `git branch -d`. Pinned by `tests/workflow_core/test_skill_routing.py:537-547` and `:567-575`, and `tests/workflow_core/test_token_budget.py:130-139`.
- **E-7. What marks `shipped`.** `stage-contract.md:9`: "`shipped` is derived: the epic itself is closed." A standalone bead needs `record shipped` (`stage-contract.md:11`); `record shipped` refuses an epic with children (`workflow_core/lifecycle_cli.py:193-195`). `docs/concepts/state-model.md:23`: "It stays open until a human-confirmed merge; closing it is what marks the workflow `shipped`."
- **E-8. Team mode at ship.** `plugins/gin-workflow/src/skills/team/SKILL.md:42`: "Ship delivers one lane in one PR and needs only the tracks it delivers closed, not `implementation_complete`. When `team.approvals.ship` has a policy: offer only the PR and keep options, push, open or reuse the PR ... before merging run `gin team check --gate ship <pr-url>`"; "A member's ship covers only their own lanes; an area lead runs `gin team complete <epic>` once a merged PR lists every track". Lane rules: `skills/team/references/lanes.md:54-58`. Host commands: `skills/team/references/hosts.md:7-12`. Workspace: `skills/team/references/workspace.md:26-27`. The epic's scope: "team mode keeps the `team.host` command and the ship approval policy" (`.planning/roadmap.md:173`). Every epic states its team behaviour: `.planning/roadmap.md:44`.
- **E-9. Exit codes.** `skills/team/SKILL.md:8`: "exit 1 means findings or a rejection to report, exit 2 means an identity, usage, or host problem to fix first". `docs/reference/cli.md:113` gives the same split for `gin record`. A version-pin refusal already exits 2 for every pinned command: `workflow_core/cli.py:142-148`.
- **E-10. Budgets and the tests that pin skill text.** `.planning/roadmap.md:52`: "Skill files keep character budgets enforced by tests. An epic that moves text into the CLI moves its budget test too." Cap: `tests/workflow_core/test_token_budget.py:76-79` (12,000 per stage chain). The ship skill must keep one `project.team` line naming the `team` skill (`test_token_budget.py:163-172`), at most two `sdd` lines naming the `sdd` skill (`:150-156`), and name `qa-track` with the word "skipped" (`:229-234`). Measured on master with `workflow_core.budget`: ship chain 11,945 characters, `skills/ship/SKILL.md` 8,895.
- **E-11. A new top-level command needs a docs heading.** `tests/workflow_core/test_docs_coverage.py:43-48` fails for a command without `## \`gin <command>` in `docs/reference/cli.md`.
- **E-12. What the roadmap says of the other builds.** `.planning/roadmap.md:43`: "the epics of this file are built and verified on Claude Code. The Codex, OpenCode, Copilot, and Antigravity builds stay as they are and get no new behaviour." D-6 departs from the last clause.
- **E-13. What the built-in `/ship` does and where.** https://code.claude.com/docs/en/commands : "`/ship [level] [pr] [+bot]` ... Commit and push your work where `/ship` can, open a GitHub pull request for your branch if it has none, then review the change. Claude then watches the pull request in this session and pushes fixes for review feedback and failing checks." https://code.claude.com/docs/en/ship-command , under prerequisites: "Claude Code v2.1.330 or later"; several behaviours are marked "Before v2.1.331" or "Requires Claude Code v2.1.331 or later" (the watch on another host, committing onto your own open pull request, `CLAUDE_CODE_DISABLE_SHIP`). Same page: "Run either command from the Claude Code CLI in a terminal, in your local clone of the repository. Cloud sessions don't have them."; "If the repository is hosted somewhere other than GitHub, `/ship` opens no pull request."; "`/steward` skips steps 1 and 2 and starts the watch."; "On native Windows, no watch starts".
- **E-14. A skill or a program cannot start the built-in.** https://code.claude.com/docs/en/ship-command-troubleshooting : "`Nothing started. /ship starts only from a line that you type` ... Type the command yourself at the Claude Code prompt. It doesn't start from `claude -p` or from a program". So a hand-over can only be a line that tells the user what to type.
- **E-15. Boundaries with the neighbours.** Review policy and "one branch review at ship": `gin-workflow-review-by-risk` (`.planning/roadmap.md:263`). Mode text into CLI templates and `gin stage <name>`: `gin-workflow-stage-brief` (`.planning/roadmap.md:188`), which runs after this epic "because they shrink the skills the brief then rewrites" (`.planning/roadmap.md:69`). The `/gin` router that "stops at the ship options": `gin-workflow-one-entry` (`.planning/roadmap.md:323`), which this epic blocks (bead: "BLOCKS ← gin-workflow-one-entry"). `gin-workflow-cli-orchestrate` is still open and is not a dependency (`.planning/roadmap.md:177`: "Depends on:" empty).
- **E-16. Where the name question belongs.** `.planning/roadmap.md:55`: "The name of the ship stage next to Claude Code's built-in `/ship` belongs to `gin-workflow-cli-ship`." It was asked and is decided in D-1.
- **E-17. gin-console.** `.planning/roadmap.md:50`: "Keep the JSON read by gin-console backward compatible (`gin state`, `gin milestone list --json`, `bd ... --json`): add keys, never rename or remove them." The draft adds a command and changes no existing JSON.
- **E-18. With the ledger off, review approval is not machine-readable.** The close guard returns without a check when `review_ledger` is off: `workflow_core/close_guard.py:103-105`. What the CLI and the skill do about it is D-8.
- **E-19. When ship runs the suite, and reuse.** `SKILL.md:34-35` ("With `project.run_at: push`, then run `gin evidence run`"); `docs/concepts/lifecycle.md:92`. `gin evidence run` goes through `verify(root, "pre-push")` (`workflow_core/verification.py:72-80`), which skips commands already passed on the same tree (`workflow_core/hooks.py:271-282`).
- **E-20. A local merge is not pushed by ship.** The merge option in `SKILL.md:34` ends with `git branch -d "$FEATURE_BRANCH"` and holds no `git push`; the only push in the skill is in the PR option (`SKILL.md:35`).
- **E-21. Team behaviour is checked on the team's project.** `.planning/roadmap.md:45`: "A change to team behaviour is checked on that team's project before the release that carries it, because no project on the maintainer's machine uses team mode."
- **E-22. Numbers go into the ship note.** `.planning/roadmap.md:64`: "An epic that targets a number records the measured value before and after in its ship note."
- **E-23. Knowledge is written before the options, by the model.** `plugins/gin-workflow/src/skills/learn/SKILL.md:18-23` ("Reconcile (ship, before the options)"); pinned by `tests/workflow_core/test_skill_routing.py:385-391`; `docs/concepts/lifecycle.md:114`.
- **E-24. Worktree cleanup rules.** `SKILL.md:38`: from `MAIN_ROOT`, "never from inside the worktree", before deleting the branch, "Never use wildcards or unresolved paths; never remove harness-owned worktrees." `gin worktree cleanup` removes only `.planning/worktrees/<track-id>`: `workflow_core/worktrees.py:24-32` and `:63-69`.
- **E-25. The QA and SDD checks.** `plugins/gin-workflow/src/skills/qa-track/SKILL.md:18` (exit 1 stops, exit 2 counts as skipped, skipped without gin-qa or the SDD layout); `plugins/gin-workflow/src/skills/sdd/SKILL.md:29` (lint, trace, rigor rule, renumber, archive and its commit).
- **E-26 (was A-10). Close reason.** `plugins/gin-workflow/src/scripts/workflow_core/team_complete.py:106`: `reason = f"shipped: {', '.join(pull_requests)}" if pull_requests else "shipped"`. The close-out uses the same form with the merge commit outside team mode.
- **E-27. `pr_for_branch` is not limited to open pull requests.** `plugins/gin-workflow/src/scripts/workflow_core/hosts/base.py:35`: `def pr_for_branch(self, branch: str, cwd: Path) -> PrInfo | None: ...   # newest PR of any state`. So reuse filters on the state.

## Assumptions

- **A-1. How a "model turn" is counted.** Default: a model request that calls a tool, on the path without failures and without learnings to reconcile: one for `gin ship check`, one for the option. The ship note records requests and prompt tokens before and after. Cheap to reverse: it is a measurement definition, no code depends on it. Alternative: count user-visible messages, which would let the skill keep many tool calls per turn.
- **A-4. No automatic rollback.** Default: a failed run stops, keeps what it applied, lists it, and a second run resumes; in a workspace, repositories already merged stay merged. This is what the skill does today by stopping. Cheap to reverse: rollback steps can be added per step later. Alternative: undo the steps of the failed run.
- **A-5. Options re-run the checks.** Default: `merge` and `pr` run the check steps first; no state file remembers an earlier pass. Cheap to reverse: add a skip when a pass is recorded for the same HEAD. Alternative: trust the earlier `gin ship check`.
- **A-6. The ledger cleanup commit after a failed suite.** Default: it stays, and the output names `git revert <sha>` for an abandoned merge, as the skill says. Cheap to reverse. Alternative: revert it automatically on every failure.
- **A-7. Base without an upstream.** Default: skip `git pull --ff-only` and say so. The skill pulls unconditionally, which fails in a repository without a remote. Cheap to reverse. Alternative: fail.
- **A-8. Host CLI precheck before the push.** Default: check `gh` (or the team host CLI) before pushing, exit 2 when missing. Cheap to reverse. Alternative: push first, as the skill's order implies, and report a pushed branch without a pull request.
- **A-9. Discard and Beads.** Default: `discard` changes no bead and says the epic stays open; the skill text names no tracker step for discard. Cheap to reverse. Alternative: reopen or close the track beads with a reason.
- **A-11. Actor.** Default: `--actor`, else `git config user.email`; team mode keeps deriving it. The precedent is stricter: `docs/reference/cli.md:111` says of `gin record` "`--actor` is required unless team mode derives it from `git config user.email`". Cheap to reverse: one argument rule. Alternative: require `--actor` outside team mode, as `gin record` does.
- **A-14. Pull request option in a workspace outside team mode.** Default: one pull request per repository with tracks, the parent last. The skill names "one integration item per `Repo:`" but spells the order only for a merge. Cheap to reverse. Alternative: refuse `pr` there and offer only merge and keep.
- **A-15. Long runs.** Default: the suite runs inside `merge` and `pr`; the skill runs them with the harness's long timeout or in the background and reads the final lines. Cheap to reverse: a separate `gin evidence run` beforehand already makes the step a reuse (E-19). Alternative: run the suite in `gin ship check`, which D-4 now rules out because the check writes nothing.
- **A-16. No new size cap for the ship skill.** Default: the 12,000 chain cap stays the only limit; sizes before and after go into the ship note. Cheap to reverse: one test line. Alternative: a lower cap for the ship chain so the room freed for `gin-workflow-one-entry` is guarded.
- **A-17. Clean tree and `discard`.** Default: `discard` refuses on a dirty main checkout but not on the worktree's own uncommitted files, which it lists as what will be lost. Inferred from `SKILL.md:37` ("list what will be deleted and require the typed word `discard`. Then `git reset --hard HEAD && git clean -fd`"): a discard that needed a clean worktree would have nothing left for that reset to remove. `SKILL.md:33` itself exempts nothing. Cheap to reverse: one condition. Alternative: `discard` requires a clean worktree too, and the user commits or deletes the files first.
- **A-18. Branch after a squash merge.** Default: `gin ship close` deletes the feature branch with `git branch -d`; when git refuses because the host squashed, the branch is left and named with `git branch -D` for the user. Cheap to reverse. Alternative: delete with `-D` once the host reports the pull request merged.

## Not verified

- **Whether `/gin:ship` loads on Claude Code 2.1.330 or later.** Not run; it is the manual check of D-1. The docs give the reserved-name row, the namespace row, the `skills-dir` plugin sentence, and the troubleshooting row for a plugin command of the same name (all quoted under D-1), but no sentence that says outright that a `skills-dir` plugin skill named `ship` loads next to the bundled one. The consequence written into the docs sentence (the first typed `/ship` prints the notice and has to be typed again) is read from the troubleshooting row, not observed.
- **The `/steward` line.** That `/steward` accepts a pull request gin opened is read from "Use it on your own open pull request" (https://code.claude.com/docs/en/ship-command); not run.
- **The product brief.** "Where the tokens go" (15%), epic 4, and open question 1 are in a private Claude Doc that was not opened; they are quoted from the roadmap and the bead.
- **The `gin-workflow-cli-orchestrate` spec.** D-6 and D-7 say they are shared with it. That spec is on its own branch `feat/cli-orchestrate`, not on master; its D-5 and D-6 carry the same two decisions.
- **TQ-1 (ledger step after the track merges).** Derived from reading `SKILL.md:17` and `SKILL.md:22`; no command was run to confirm that `git log -m --name-only <newest approved>..HEAD` lists the other tracks' files once the branches are merged.
- **Track branches after a merge.** The skill deletes only the feature branch (`SKILL.md:34`); whether `feat/<topic>-t<N>` branches are left behind today was not checked in a real repository. The draft keeps the skill's behaviour.
- **Suite duration.** 195 s is the figure of `.planning/knowledge/test-suite-speed.md:16`; the current duration was not measured, and no test or script was run for this draft.
- **How the team host commands behave when run by a program** (`gt pr create --fill`, `aws codecommit create-pull-request`): read from `hosts.md` only.
- **Size of the skill.** The roadmap and the bead say 8,922 characters; master has 8,895.
- **Docs that disagree with the skill or the code today:**
  - `docs/concepts/lifecycle.md:110` says that for a merge ship "first runs `usage collect` for the epic". The skill has no such step, and `tests/workflow_core/test_token_budget.py:133` asserts the skill does not contain "usage collect".
  - `docs/getting-started.md:85` says "Ship runs no tests; the git hooks and CI do." The skill runs `gin evidence run` at ship with `project.run_at: push` (`SKILL.md:34-35`), and `docs/concepts/lifecycle.md:92` agrees with the skill.
