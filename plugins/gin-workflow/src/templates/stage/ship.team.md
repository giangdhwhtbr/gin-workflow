With `project.team.enabled`, ship delivers one lane, so add `--lane <name>` when no lane branch is checked out (the `team` skill).

With `project.team.enabled`, run the approved option and `gin ship close` with the same `--lane <name>` as the check.

Under a `team.approvals.ship` policy, ask the listed role to approve the latest commit of the pull request (`gin team check --gate ship <pr-url>`); once every lane has merged, close the epic with `gin team complete <epic>` (the `team` skill).

In team mode, `merge` and `discard` under a ship policy exit 1 with `choose the pr or keep option`.
