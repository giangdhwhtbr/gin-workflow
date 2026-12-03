With `project.team.enabled`, group tracks by their `area:` label when `team.areas` is set; `--area <name>` keeps only the matching tracks and their epics. List epics whose `depends_on` names an open epic of another area under "waiting on another area".

Approvals, in team mode only: run `gin team pending --format json` with the report's scope (`--workflow-id <id>` or `--milestone <id>`). List gate pull requests first (gate, epic, author, approvals, `missing`), then track pull requests. A row with `error` is shown as unknown with its error. Any non-zero exit, or every row with `error`, prints `approvals unknown: <cause>`.

With `project.team.enabled`, each epic's Spec entry also shows its open spec pull request: the `gin team pending` row with gate `requirement_confirmed` for that epic.
