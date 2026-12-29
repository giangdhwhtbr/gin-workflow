With `project.team.enabled`, read the `team` skill before step 2: its `plan` rules bind each drafted plan.

For a `plan_approved` gate with a policy in `team.approvals`, the epic's branch, the entry's `branch`, is `plan/<topic>` when the spec went through `spec/<topic>`, made from `origin/<default>` once the spec pull request has merged. A spec confirmed on `feat/<topic>`, with no `requirement_confirmed` policy for the epic's kind, keeps its plan on `feat/<topic>`, and the plan pull request carries the spec as well. Step 5 changes:
- The user's `ok` approves opening the pull request, not the gate. Run `gin team check-plan <plan>` from the epic's worktree; it must exit 0. Commit only the plan and the spec's new `Decision:` lines on the epic's branch, push it, and open the pull request as the `team` skill's host reference says. Then run `gin task comment <epic> "[gin batch] plan: pr <url>"`.
- At `plan_pr` (the pending entry's `pr`), run `gin record plan-approved --evidence <url> --workflow-id <epic> --repository <worktree>`, without `--actor`. On exit 1 the epic stays at `plan_pr`: print the missing approvals, and never switch the evidence or waive the gate.

Without a policy, record the gate as step 5 says, without `--actor`.

The batch never runs `gin orchestrate` without `--check` in team mode, at any step: for each epic with `plan_approved`, including one at `orchestrate_pending`, report `/gin:orchestrate <epic>`. Step 8 ends with `/gin:orchestrate <epic>` per epic in place of `/gin:schedule`.
