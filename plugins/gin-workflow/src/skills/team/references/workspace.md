# Team mode in a workspace

Each lane is delivered in its own repository, and the parent's `feat/<topic>` holds the shared records. Read this when `gin state --format json` reports `workspace` and `project.team.enabled` is true. Facts of each command: `docs/reference/cli.md` (`gin team`), `docs/concepts/state-model.md`.

## Branches

- A lane branch starts from `origin/<default_branch>` of the lane's repository: the child its tracks' `Repo:` names, else the parent (`Repo: .` or none). Its PR targets that branch and is approved by the `team.approvals.ship` roles.
- Orchestrate creates no child `feat/<topic>`. It creates the parent's from the parent's default branch and pushes it. That branch holds the epic's knowledge records and, with `project.review_ledger: true`, its review ledgers.
- Spec and plan reach the default branch through their own PRs first; lanes start after both merge.

## Worktrees

- `gin team claim <bead>` creates the lane worktree under the checkout where it runs: run it from a parent checkout, or a worktree of it, on `feat/<topic>`.
- A repository not cloned stops the claim with `gin workspace clone <path>`. After a git failure the lease stays: run the claim again.

## Ledgers

Only with `project.review_ledger: true`.

- A child track's ledger is in the parent's `.planning/reviews/<bead>/` on `feat/<topic>`; `review-ledger.py` finds it from the track worktree. Checkpoint commits and the review ref stay in the child.
- Every ledger session, implementer or reviewer, starts with `git pull --rebase` on `feat/<topic>` and ends with a commit of `.planning/reviews/<bead>/` and a push. The tools do not do this.
- For a child track, `team handoff` pushes the parent's `feat/<topic>` when it has unpushed ledger commits (it refuses another branch with such commits), and `team takeover` pulls it when it has an upstream.

## Closing

Ship opens the parent's `feat/<topic>` PR, targeting the parent's default branch. `gin team complete <epic>` runs after that PR and every lane's PR have merged.
