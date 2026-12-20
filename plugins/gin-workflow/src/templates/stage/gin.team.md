Team rules for the loop. Everything this section does not state is in the `team` skill.

Pull request gates. When a stage opens the pull request of a gate with a policy in `team.approvals` (spec on `spec/<topic>`, plan on `plan/<topic>`, a lane at ship), report its URL and stop. For the spec and the plan gate, say to continue after the merge and end with `Next: /clear, then /gin <url>`.

On entry, run `gin team pending --workflow-id <id> --format json`. It prints `{"pending": [...]}`; a row has `gate`, `url`, and `missing`.
- `gate` `requirement_confirmed` at stage `discuss`, or `plan_approved` at stage `plan`: the pull request is open. Report its `missing` and stop without invoking the stage.
- `gate` `ship`: check it with its `url`, as below.

With a URL (`/gin <url>` or the `ship` row), run `gin team check --gate <gate> <url> --workflow-id <id>`. The gate is `requirement_confirmed` at stage `discuss`, `plan_approved` at stage `plan`, and `ship` for a ship pull request.
- Exit 0: run `gin record <requirement-confirmed|plan-approved> --evidence <url> --workflow-id <id>` without `--actor`, and continue the loop. For `ship`, continue the `ship` skill's merge and `gin ship close` steps with the same `--lane`.
- Exit 1: report the reasons, record nothing, and stop.
- Exit 2: report the error and stop.

Plan hand-over. The subagent also follows the plan rules of the `team` skill and runs `gin team check-plan <path>` until it exits 0. After approval the plan goes into its pull request as the `team` skill says, and `gin orchestrate` does not run. Once `plan_approved` is recorded, invoke the `orchestrate` skill.

Three steps stay with the member. Stop at each and name the command:
- No claimed lane (`gin execute prepare` exits 1): report its message, which names `gin team ready` and `gin team claim <bead>`.
- A lane that its owner plans: `/gin:plan`.
- A finished lane while `implementation_complete` is unmet: `/gin:ship`. Start no ship before `gin state` reaches `ship`.
