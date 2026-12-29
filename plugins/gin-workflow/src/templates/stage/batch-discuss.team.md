With `project.team.enabled`, read the `team` skill before step 2: its `discuss` rules decide the questions the drafters ask, and `gin batch prepare` gives each draft entry the runner's `technical`.

For a `requirement_confirmed` gate with a policy in `team.approvals`, the epic's branch is `spec/<topic>` and step 5 changes:
- The user's `ok` approves opening the pull request, not the gate. From the epic's worktree, commit only the spec on `spec/<topic>`, push it, and open the pull request as the `team` skill's host reference says. Then run `gin task comment <epic> "[gin batch] spec: pr <url>"`.
- At `spec_pr` (the pending entry's `pr`), run `gin record requirement-confirmed --evidence <url> --workflow-id <epic> --repository <worktree>`, without `--actor`. On exit 1 the epic stays at `spec_pr`: print the missing approvals, and never switch the evidence or waive the gate. After exit 0, run `gin points` as step 5 says.

Without a policy, follow the steps as they are, and run `gin record` without `--actor`.
