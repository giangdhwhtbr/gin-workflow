# gin ship: the ship checks and options in the CLI

**Context**
Epic `gin-workflow-cli-ship` (2026-11-29, spec `.planning/specs/2026-11-29-cli-ship-design.md`). The ship skill was 8,895 characters and the model ran every check, the merge, the cleanup, and the close-out by hand, one request per step. Claude Code's bundled `/ship` knows nothing of gates, the review ledger, Beads, lanes, or workspaces, so it replaces none of this.

**Decision/Solution**
- `workflow_core/ship.py` holds `gin ship check|merge|pr|keep|discard|close`. `check` runs every ship check in one read-only call; `merge` and `close` end with the close-out (beads, `[gin ship]` comments, `record shipped`). The skill keeps the options, the approval, the knowledge step, and failure handling.
- Flags: `--actor` exists only on `merge` and `close`; `--workflow-id`, `--lane`, `--base`, `--format`, `--repository` are on every subcommand. A skill or doc that names a flag must match `_parser()` in `ship.py`.
- The feature branch comes from the `orchestration.ready` evidence (`<beads>; <worktree>; <branch>`, read by `feature_branch.recorded_branch`), the only record of it that does not depend on the checked-out branch, so `close` never trusts HEAD. The spec and approved plan paths come from `prime.artifact_paths(events, workflow_id)`; callers read the events themselves because `state_payload` does not return them.
- "The feature tip is an ancestor of the base" does not prove a merge: a feature branch with no commits of its own satisfies it. `merge` always runs the gate and requires every owned track branch on the base before it treats the merge as done.
- `merge_commit` uses `git rev-list --first-parent --ancestry-path --reverse <tip>..<base>`; its first line is the merge commit that brought `<tip>` into `<base>` (git 2.43).
- `workflow_core/feature_branch.py` holds the branch lookup that `gin ship check` and `gin reviewer --branch` share. It is its own module because `ship.py` imports `reviewer.py`. `gin reviewer record --branch` records the tip of the workflow's feature branch, not HEAD of the checkout, so the `branch review` step can be satisfied from the base after the merge; an explicit `--worktree` still records that worktree's HEAD.
- After a merge commit `<base>...<feature>` is an empty diff, so the `branch review` step's `next:` starts the range at the first parent of the merge commit (`gin-workflow-o9ts`).
- A deleted feature branch is proved by the reflog of the base only when the entry's commit contains every `<feature>-t<N>` branch that still exists (`_reflog_merge` in `ship.py`). A fast-forward of the plan alone therefore merges no track. `merge` and `close` name every track branch the commit lacks.
- The ledger step's path rule judges `git log -c --name-only HEAD <pending track branches> --not <approved commits>`. A waiver's `head` (`close_guard._track_commit`: the track branch tip, else the track worktree HEAD, else none) counts as approved; a waiver without one leaves its commits judged (spec TQ-1).
- `close` proves a host merge with `git fetch <remote> <ref>:refs/heads/<base>`: it fast-forwards a base that no worktree holds and refuses otherwise, so no checkout moves before the proof.
- A child repository's worktrees live under the parent's `.planning/worktrees/`, and `checkout.worktrees(repo)` returns only worktrees inside the repository's folder, so `ship.py` lists them with `_listed_worktrees`.

**Consequences**
- `check` is read-only with one exception: `review-ledger.py validate --in-history` can fetch `refs/gin/review/<bead>` from origin (`review_ledger/git_adapter.py`). A first read on a fresh markdown task store also creates `.planning/tasks/.gitignore`.
- With parallel worktrees a track's ledger lives only on its track branch until the track merges into `feat/<topic>`, so the ledger is validated in the track worktree. Outside Beads, `review-ledger.py cleanup --bead-id` deletes nothing: it learns the bead status only from `bd show` or `.beads/issues.jsonl`.
- A standalone bead records no branch in `orchestration.ready`. After cleanup deletes a branch not named `feat/<bead>`, `close` cannot tie a commit to it and names `gin record shipped`.
- In team mode `gin ship` closes no bead and writes no `[gin ship]` comment (`_team_close_out` in `ship.py`): the epic stays open for `gin team complete`, and only `close` runs the team sync (`TEAM_CLOSE_STEPS`).
- `team_host.pr_for_branch` never fills `head_sha`; only `fetch_pr` returns the head commit.
- `gin team complete` and `gin team deps` count any merged pull request in the track's repository that carries `Plan:` and `Tracks:` as delivery, so the parent's `feat/<topic>` pull request in team mode carries no `Tracks:` line, and its `Beads:` lists only the first lane shipped (spec D-9, decision of 2026-12-14). `gin specs trace --ref` accepts only child repository paths, so lane refs apply only to team mode in a workspace.
- `WorkflowEvent.create` derives the event id from type, workflow, task, and payload: an identical later event is deduplicated and its timestamp lost.
- Anything the CLI runs by a path relative to `workflow_core` (here `review-ledger.py`) must also be copied by `install_launcher` (`install.sh`) and `Install-Launcher` (`install.ps1`); `tests/install_smoke_test.sh` and `.ps1` check the installed layout. `install.ps1` is CRLF (`*.ps1 text eol=crlf`): edit it with a tool that keeps CRLF.
- `plan-schema.md` defines no `Base` line in `## Integration` although `gin ship` reads `- **Base**:` there (open leftover of review finding F2, track 1).
- Tests:
  - A fixture with origin `git@github.com:...` and no fake host CLI reaches the real host once the code stops refusing. `ShipCheckCase.setUp` puts failing `gh`, `glab`, `gt`, `aws`, `tea` and a fake `gin-qa` first on PATH; verify with `GIT_SSH_COMMAND=false`.
  - A test that runs `reviewer.main` or `reviewer.record` on the `ShipCheckCase` fixture mocks `reviewer.load_effective_config`: the fixture has no `generated/effective-config.yaml`, and the real loader exits 2 with `setup is required` (`test_next_can_be_followed_after_the_merge`).
  - `git branch -d` accepts a branch merged into its upstream even when HEAD does not contain it, so lane cleanup tests push the lane branch with `-u`.
  - To review a ledger again after approval, release the reviewer's lease first (`release-lease --lease-id <last lease_id in review.json>`); `checkpoint` then moves it to review-requested (`review_again` helper).
  - `test_skill_routing.py` and `test_token_budget.py` pin shapes of the ship skill: a line with `may touch only` naming `.planning/knowledge/` after ``reconcile knowledge per `learn` `` and before a line starting `4. Present`; exactly one `project.team` line; at most two lowercase `sdd` lines; `--confirm discard` once after `typed`.
  - A merge rerun of a standalone bead on `feat/<bead>` after the branch is deleted finds the merge in the base's reflog and exits 0. To reach `feat/<bead> does not exist`, a test turns off `core.logAllRefUpdates` and removes `.git/logs` (`test_merge_rerun_names_close_when_the_feature_branch_is_gone`, `gin-workflow-98du.1`).
  - `ship.MERGE_STEPS` holds `before_merge`-wrapped functions, so patching `ship.merge` changes nothing. To fail one merge step, replace it in the result of `ship.steps_for`, matching `getattr(step, '__wrapped__', None) is ship.merge` (`test_ship_batch.py`, `gin-workflow-98du.3`).
  - No test pins the text of the `## ship` sections of `skills/sdd/SKILL.md` and `skills/team/SKILL.md`: the tests pin section titles, the 6,000-character limit of `sdd/SKILL.md`, and phrases of `## review`, `## discuss`, and `## plan` (`test_token_budget.py`, `test_skill_routing.py`). A change to those sections needs a reviewer to compare them with `_parser()` and the steps in `ship.py` (`gin-workflow-0v44`; references of the team skill: `gin-workflow-1ls4`).
- Tooling: `gin task update --notes` replaces the notes, `--append-notes` keeps them. A PreToolUse hook of the gin plugin blocks any Bash command whose text holds git's `--no-verify`, a heredoc that writes Python source included; write such text with the Edit or Write tool (`gin-workflow-98du.3`). `gin docs check` takes explicit paths; in zsh split an unquoted `$(git diff --name-only)` with `${=files}`.

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/ship.py`, `plugins/gin-workflow/src/skills/ship/SKILL.md`, `install.sh`, `install.ps1`
- Tests: `tests/workflow_core/test_ship_cli.py`, `tests/workflow_core/test_skill_routing.py`, `tests/workflow_core/test_token_budget.py`, `tests/install_smoke_test.sh`
- Docs: `docs/reference/cli.md` (`gin ship`)
- Spec and plan: `.planning/specs/2026-11-29-cli-ship-design.md`, `.planning/plans/2026-11-29-cli-ship.md`
- Beads: `gin-workflow-cli-ship` and tracks `.1` to `.6`; follow-ups `gin-workflow-0v44`, `gin-workflow-pjtl`, `gin-workflow-o9ts`
- Related: [team-lanes](team-lanes.md), [workspace](workspace.md), [skill-authoring-limits](skill-authoring-limits.md), [learn-comments](learn-comments.md)

**Scope**
The `gin ship` subcommands, the thin ship skill, what the installer must copy for them, and the test fixtures that keep them off the real host.
