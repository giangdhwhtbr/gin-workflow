# CLI reference

The plugin ships two command-line tools that skills call and that you can run yourself:

- `gin`: repository setup, lifecycle gates, rules, specs, and team mode.
- `review-ledger.py`: the review ledger for one bead.

In Claude Code, the plugin's `bin/` directory puts `gin` on the `PATH` of the Bash tool. For the other harnesses, the local installer (`install.sh`, `install.ps1`) links `gin` into `~/.local/bin`; a `--platform claude` run does not. See [Troubleshooting](troubleshooting.md#gin-command-not-found-after-a-marketplace-install).

`gin --version` prints the CLI version. An unknown or missing command prints the command list and exits 2.

`gin` refuses to run in a project whose [`.ginrc`](config.md#ginrc) it does not satisfy. Every command except `gin --version`, `gin paths`, and `gin version` checks the file first. It looks for `.ginrc` in the `--repository` directory when given, else the current directory, then in their parent directories, as [`.ginrc`](config.md#ginrc) describes. The refusal also stops `gin hooks run`, so the git hooks fail in that project until gin or the project is updated. A refusal prints one line on stderr and exits 2:

| Case | Message |
|---|---|
| Installed version older than the pin | `error: gin <installed> is older than this project needs (<pin>, <path>); update gin: <guide>` |
| Installed major version newer than the pin | `error: gin <installed> is a newer major version than this project uses (<pin>, <path>); upgrade the project with gin setup update --approve: <guide>` |
| `.ginrc` is not one version, is not UTF-8, or cannot be read | `error: <path> must hold one version X.Y.Z`, followed by the read error in parentheses when there is one |

`<guide>` is the [upgrade guide](https://giangdhwhtbr.github.io/gin-workflow/guides/upgrading/). With a newer major version, `gin setup` commands still run, so the project can be upgraded.

Most commands accept `--repository PATH` (default: the current directory) and `--format text|json` (default `text`). JSON output is what skills parse.

## `gin setup`

```
gin setup <action> [options]
```

Configures a repository outside the lifecycle. The `setup` skill drives it one question at a time; see [Configuration](config.md). `gin setup --help` prints one line per action.

| Action | What it does | Writes |
|---|---|---|
| `detect` | Detects project stage, shape, monorepo, stack, packages, verify commands, and code-index state | no |
| `preset` | Turns `--project-stage`, `--project-shape`, `--rigor`, `--task-tracking` (plus `--monorepo`, `--workspace`, `--stack-intent`) into `--set` assignments | no |
| `init` | First setup: validates and writes `.agent-workflow/config.yaml` and generated files; `--dry-run` previews. It also writes `.agent-workflow/executables.local.yaml` and the `gin` block in `AGENTS.md` and `@AGENTS.md` in `CLAUDE.md` (a symlinked `CLAUDE.md` is left alone). On an initialized repository, `--approve` adds a missing block. A first setup also writes `.ginrc` with the installed version, unless the file exists | yes |
| `configure` | Changes repository configuration (`--set key=value`) | yes |
| `refresh` | Regenerates `.agent-workflow/generated/` from the current configuration, rewrites `executables.local.yaml`, adds any missing local-file entry to `.agent-workflow/.gitignore`, and re-renders an existing `AGENTS.md` block (never creates one) | yes |
| `update` | Proposes, then with `--approve` applies, a registered schema migration (`--to-version`). When `.ginrc` is missing or lower than the installed version, it also proposes `write .ginrc <old or none> -> <installed>` and writes it with `--approve`, with or without a migration | yes |
| `doctor` | Checks configuration, main harness executable, verify commands, rule tool checks, external CLI paths, the code index, the `AGENTS.md` block (`ok`, `stale`, `absent`, `invalid`), and the [versions](#gin-version) | no |
| `status` | Shows whether the repository is initialized and the generated files exist | no |
| `diff` | Shows how generated configuration differs from what the current inputs would produce | no |
| `rollback` | Restores a validated backup (`--backup PATH`) | yes |
| `export-bundle` / `verify-bundle` | Writes (`--output`) or checks (`--bundle`) a portable configuration bundle | export only |
| `harness-override` | Sets (`--harness`), shows, or clears (`--clear`) a session override of the main harness | runtime only |

`--workspace` (on `preset` and `init`) writes an empty `workspace.repos` list and, on `init`, the parent `.gitignore` entries.

In a workspace child, or a worktree of one, `doctor` without `--repository` checks that entry: `checks_details.entry` (`path`, `shape`), `verify_commands.missing` against the entry's `verify.checks`, its hooks, and its rules with the entry's packs added. From the parent, `checks_details.workspace.repos.<path>.proposed_packs` lists the packs each entry could add, with an action `workspace: <path>: rules.packs could add <a>, <b>`. A child whose manifest cannot be read gets `workspace: <path>: cannot detect rule packs: <error>`.

Other options: `--dry-run`, `--non-interactive`, `--approve`, `--reset`, `--harness`.

With `providers.task_tracking: beads`, `doctor` runs `bd --version` and adds a `bd:` action when bd is older than 1.3.4 or its version cannot be read; it is never a failed check. A pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part.

With the main harness `claude` and `providers.task_tracking: beads`, `doctor` reads the user, `.claude/settings.json`, and `.claude/settings.local.json` settings files. When a `hooks.SessionStart[].hooks[]` command matches `bd prime`, `checks_details.bd_prime_hook.files` lists the files and one action per command says the `gin prime` card already carries the memories: `bd setup claude --remove` for the project files, and the same with `--global` for the user file. It writes nothing and is never a failed check.

`doctor` reports versions as findings, never as a failed check. `checks_details.version` holds `installed`, `required`, and `status`. An initialized project without `.ginrc` gets `version: no .ginrc; run gin setup update --approve`; a project without `.agent-workflow/config.yaml` does not. A pin of an older major version gets `version: .ginrc <pin> is an older major version; run gin setup update --approve`. A `gin-qa`, found as `gin version` finds it, whose version differs from gin's gets `version: <name> <version> differs from gin <installed>; run ./install.sh --plugin <name>`.

Exit codes: 0 success; 2 setup, migration, bundle, or validation error; 3 a required dependency is missing (for example `boto3` for S3 attachments).

## `gin state`

```
gin state [--workflow-id ID] [--scope-hash HASH] [--format text|json]
```

Prints the current lifecycle stage, the routing decision, the main harness, every gate (`satisfied`, `unmet`, `waived(<reason>)`, or `unknown`), evidence, and remedies. In team mode with Beads, a gate the epic bead's `gates` holds as a waiver shows `waived(<reason>)`; a local waiver of that gate takes precedence. Text format prints any active warnings (`Warning: ...`). JSON adds the main harness's [model catalog](config.md#models) as `catalog` (`null` while no harness is set), `warnings`, the resolved `project` settings (including team mode), the last five `recent_quick` runs, `epic` (the epic recorded at `orchestration-ready` for the workflow id, or `null`), and `review_waivers` (`task_id`, `reason`, `actor`, `head`) for tracks closed with `task close --waive-review`. The `workspace` key is `null` outside a workspace; inside one, `workspace.current` is the entry the command runs in (`path`, `shape`, `checks`), and `null` in the parent. The keys of `--format json` are listed in [JSON output](json.md#gin-state-format-json).

A gate reads `unknown` when `state` cannot read the task tracker or the event log. The decision is then `hold`. `warnings` and `remedies` carry the cause: `tracker unavailable: <cause>` or `event log unreadable: <error>; waivers not applied`.

Inside a Claude Code session, `state` also records which session worked on the workflow. It reads `CLAUDE_CODE_SESSION_ID`, which Claude Code sets for the commands it runs, and appends a `session.bound` event to the event log each time the session moves to another workflow or folder. Its payload holds `session_id` and `cwd`, the git top level of the folder the command ran in (the folder itself outside git). A session that returns to an earlier workflow adds one more event; a command on the workflow and folder of the session's newest binding adds none. `gin record`, `gin unblock`, and `gin routes dispatch` do the same. [`gin prime`](#gin-prime) reads `cwd` to find the workflow last worked on in a folder. Nothing is recorded for `default-workflow`, without the variable, or when its value has a character other than a letter, a digit, `_`, `.`, or `-`. JSON lists the sessions of the workflow as `sessions` (`session_id`, `bound_at` of its first binding), oldest first. A binding that cannot be written prints `gin: session not bound: <cause>` on stderr and changes neither the output nor the exit code.

`--workflow-id` defaults to `default-workflow`. Use one id per feature (for example the spec's topic slug) so gates from different features do not mix.

Exit codes: 0 when the decision is `route`; 1 when the workflow is held or blocked.

## `gin stage`

```
gin stage <name> [--workflow-id ID] [--repository PATH]
```

Prints the brief of one lifecycle stage as text. `<name>` is `discuss`, `plan`, `orchestrate`, `execute`, `ship`, `review`, `workflow`, `progress`, `quick`, or `gin`. The `gin` brief is the router's, with the project values `team` and `auto_execute`. Each stage skill inlines the command as its first line, so the model reads the brief before the skill.

The brief has four parts, in this order:

- Preflight: without `.agent-workflow/generated/effective-config.yaml`, the brief is one line that tells the user to run `/setup` and stop.
- State: the workflow and how it was found, the stage and decision, the gates, the epic, the main harness, and the `project` settings this stage uses. `Warnings:` and `Remedies:` list what `gin state` reports.
- Shared rules: the sections of `references/stage-contract.md` this stage needs.
- Mode rules: one fragment from `templates/stage/` for each mode that is on (`team`, `workspace`, `sdd`, `ledger`, and `native` or `in-session` by the main harness). A mode that is off adds nothing.

`--workflow-id` names the workflow and binds the session to it, as `gin state` does. Without it, the command takes the newest workflow of this session, then the newest of this folder that has no `delivery.shipped` event, and otherwise prints `Workflow: none bound; pass --workflow-id <id>`. The command makes no tracker call beyond the ones `gin state` makes.

When the project state cannot be read, the state lines become `State unavailable: <cause>` and the shared rules still follow. A `.ginrc` that needs another version of gin adds the message of [`gin version`](#gin-version) as the first warning, because a non-zero exit would abort the skill.

Exit codes: 0 for every project state; 2 for an unknown stage name or a bad argument.

## `gin prime`

```
gin prime [--workflow-id ID] [--hook] [--pre-compact]
```

Prints the state card of one workflow for a Claude Code session. The Claude Code hooks file that `install.sh` or `install.ps1` writes runs `gin prime --hook` on `startup`, `resume`, `clear`, and `compact`, and `gin prime --pre-compact` before a compaction.

The workflow is the first that applies: `--workflow-id`; the workflow bound most recently to the running session (the `session_id` of the hook input with `--hook` or `--pre-compact`, else `CLAUDE_CODE_SESSION_ID`; an id with a character other than a letter, a digit, `_`, `.`, or `-` is ignored); the newest `session.bound` event whose `cwd` is this folder's git top level and whose workflow is not shipped. A workflow is shipped when it has a `delivery.shipped` event or the epic of its `orchestration.ready` event is closed. When the check for closed epics fails during the folder lookup, only `delivery.shipped` events count there. With none of these, the card lists up to five open workflows (a gate event, not shipped, an event in the last 14 days) with their stage and next command.

The first line says how the workflow was found: `flag`, `this session`, or `last session in this folder` with its time. Then, each line left out when empty: `Workflow:` (id, epic, kind, or `kind unknown (<cause>)` when the kind cannot be read), `Stage:` (with the remedies when it holds), `Gates:` (the values of `gin state`), `Spec:` and `Plan:` (the evidence of the workflow's requirement and plan-approval events), `Ready tracks:`, `Next:`, and `Other open workflows:`. `Next:` is `/gin:<stage> <id>`, `/gin:execute` with the ready track ids, or `/gin:workflow <id>` when the workflow holds or is at `execute` with no ready track; a complete workflow has none. `Other open workflows:` shows the stage the local event log gives, `execute or ship` once orchestration is recorded.

Between `Ready tracks:` and `Next:` come `Open questions:` and `Review cycles:`. `Open questions:` lists the `[gin question] <track>:` comments on the epic (the one recorded at orchestration-ready, else the `Epic:` line of the spec; with neither, no Beads call) with no newer `[gin answer] <track>:`, and the open `TQ-<n>` of the design doc. `Review cycles:` gives the cycles used against `max_cycles` for each in-progress track. With `project.review_ledger: true`, it lists the tracks whose ledger holds no live approval. Without it, the cycles are the `review.completed` events since the track's last approved review, and a track with none used is left out. With Beads, a `Beads memories` section follows, then the line `Beads command reference: bd prime --no-memories`. The memories are the last Beads call of the round outside team mode, and run just before the team's member and lane reads in team mode, so a call that runs past the budget, or that the round never started, turns only that section into `Beads memories: unknown (<cause>)`. A call that times out, or that the round never started for lack of time, leaves its line as `unknown (timed out after 9s); run <command>` or `unknown (not started: no round time left); run <command>`, naming the command that fills it. In team mode the card reads the workflow bead once, for the gates and the kind. The whole card is at most 9,500 characters, under Claude Code's 10,000-character cap for hook output. Each list shows at most 10 items, then `+N more`. The memories fill the room left. A value is cut to its first 160 characters followed by `…`. Then comes `+N more: bd memories` when they do not all fit, and, when any value was cut, the line `Cut memories end with …; bd recall <key> prints the full text`.

Once the workflow is found, the Beads calls run one after another within one 9-second budget, the `Stage:` and `Gates:` lines first. A call that fails, does not finish within the budget, or is never started because the budget ran out turns only its line into `unknown (<cause>)`; a call that timed out or was not started adds `; run <command>`, as described above. The kind comes from the spec's `Kind:` line without a Beads call when the spec has one. A failed check for closed epics turns the `Other open workflows:` line, or the `Open workflows:` list when no workflow is found, into `unknown (<cause>)`. The card skips the knowledge and learn-comment warnings of `gin state`, never binds the session, and writes nothing.

With `project.team.enabled`, the card adds `Member:` (login and roles, as `gin team whoami`), `Claimed lane:` (lane and branch of the `gin team ready` rows assigned to the member), and `Pull requests waiting:` (the rows of `gin team pending`). They come after the other card lines and before the memories. The member and lane reads join the Beads round. The host call starts after the round, so it makes no Beads call beside it, and gets up to 4 seconds of the time the round left; on a timeout, a call not started for lack of time, or a host failure the line reads `not checked (<cause>); run gin team pending` and the card still prints. The gates come from the same shared-gate read as `gin state`.

In a folder without `.agent-workflow/config.yaml`, it prints nothing. With `--hook` or `--pre-compact` it reads the hook input JSON on stdin (not when stdin is a terminal) and always exits 0. An internal error then prints `gin prime: <error>` on stderr and nothing on stdout. When the `.ginrc` pin refuses this gin, it prints nothing, because `gin version --hook` already warns. Without `--hook` or `--pre-compact`, a refusing pin prints the usual error and exits 2.

`--pre-compact` makes no Beads call and prints at most 1,500 characters for the compaction summary: keep the workflow id and stage; keep, word for word, the decisions and answers given in the chat that are not yet in the spec, the plan, or a bead; keep the question waiting for the user and the files being changed; drop tool output and file contents.

## `gin record`

```
gin record <gate> --evidence TEXT [--evidence TEXT]... [--actor ID] [--workflow-id ID] [--epic BEAD] [--plan PATH] [--spec PATH]
```

Appends a gate event to `.agent-workflow/runtime/events.jsonl`. Gates:

| Gate | Records | Notes |
|---|---|---|
| `requirement-confirmed` | the user confirmed the design | evidence: spec path; team mode adds `--spec`. With `artifacts.layout: legacy` and an existing `.md` evidence file, the spec is linted first (`specs lint --spec`); a failing spec exits 1 with the errors and records nothing. With `--workflow-id <epic>` it refuses a spec `Kind:` that differs from the epic's `kind:` label, and in team mode it uses the policy of that kind. With `artifacts.layout: sdd`, the event lists each requirement of the epic's open change as `requirements: [{id, hash8, op}]`, and team mode copies the list into the epic bead's `gates`. Team mode reads the change at the pull request's merge commit when that commit is fetched, else from the working tree. When neither has a change of the epic, the result carries a warning and no list; a later record with the same evidence adds the list |
| `plan-approved` | the user approved the plan | evidence: plan path; team mode adds `--plan`. Refused (exit 1, nothing recorded) while the workflow's design doc has a `- TQ-<n>:` line under `## Open Technical Questions` without an indented `Decision:` line. An open question marked `- TQ-<n> (lane <name>):` does not refuse it when the plan declares that lane under `## Lanes`. The plan is read from `--plan`, else from `--evidence` when that is a file. Without one it is refused with `questions marked for a lane need the plan file as --plan or --evidence`, and a lane the plan does not declare with `questions marked for a lane the plan does not declare`. The design doc is the legacy spec in `.planning/specs/` with `Epic: <id>` or `Workflow: <id>`, or the SDD change's `03-design.md`. Exit 2 when two legacy specs name the id, when the SDD change is ambiguous, or when the design doc cannot be read as UTF-8. In a workspace it is also refused, with the same findings as `gin team check-plan`, when a track's `Repo:` or `Reads:` is not workable or a track for the parent (`Repo: .` or none) lists a file inside a child |
| `orchestration-ready` | the plan became tracked work | [`gin orchestrate`](#gin-orchestrate) records it after it creates the beads, their dependencies, and the worktrees; `gin record` itself checks none of them. `--epic <parent-bead>` is required to derive `implementation_complete` and `shipped`, and the epic bead is set to `in_progress`, claimed as `task update --claim` would when it has no assignee (an existing assignee is kept); in team mode it is not assigned to anyone, because its tracks carry the claims; the markdown tasks backend leaves the epic unchanged; when `bd` fails the gate stays recorded with a `warning`; an epic that is a [prep task](../concepts/lifecycle.md#prep-tasks) is refused with `orchestration-ready refused: <id> is a prep task, not implementation work` |
| `quick-completed` | a `/quick` change finished | evidence: files and verify results |
| `shipped` | a standalone bead (recorded as its own epic) was merged | an epic with children ships by closing the epic instead. Team mode with a `ship` policy: evidence is the merged PR URL, approved on its head commit by a listed role other than the author (no approval under `host`); the local HEAD is not compared. Repeat `--evidence` for one PR per repository: each is checked, and two PRs of one repository or one failing PR record nothing, with each reason prefixed by its URL. The proof keeps `pr_url` and `merge_commit` of the first PR and adds `pull_requests` (`pr_url`, `merge_commit`, `repository` per PR) |

`--actor` is required unless team mode derives it from `git config user.email`. Only `shipped` takes several `--evidence` values; the event's `evidence` joins them with `, `. Recording the same gate with the same evidence twice reports `already_recorded`. Recording `shipped` for a workflow that already has a `shipped` event also reports `already_recorded`. The checks below and the write happen under one lock on the event store. In team mode with Beads, `record` also writes the gate's PR proof into the epic bead's `gates` metadata (see `docs/concepts/state-model.md`); when that write fails, the gate stays recorded, the command exits 0, and it prints `warning: ...` to stderr (`warning` in JSON).

Exit codes: 0 recorded; 1 team mode rejected the evidence, or the event could not be written; 2 usage error. Usage errors are a missing actor, several `--evidence` values on another gate, `--epic` on another gate, a process gate on a workflow that already shipped, `shipped` on anything but a standalone bead, `shipped` while the task tracker cannot be read (the message names the cause), and, in team mode, `shipped` evidence that is not a PR URL, or a team configuration or host error. The removed `verification-passed` gate also exits 2, because quality checks run in the git hooks; so does `unblock --gate verification_passed`.

## `gin orchestrate`

```
gin orchestrate --plan PATH [--workflow-id ID] [--actor ID] [--check] [--no-worktrees] [--repository DIR] [--format text|json]
```

Turns an approved plan into tracked work in one call: the epic, one track bead per `### Track <N>:` section, their dependencies, the assignment manifest, the track worktrees, and the `orchestration-ready` gate. A second run creates only what is missing, so a run that failed halfway resumes where it stopped. It never updates, closes, or deletes a bead it finds, except that a lane plan run closes its lane bead.

`--plan` is relative to the repository. `--workflow-id` defaults to `default-workflow`. `--actor` is required outside team mode, except with `--check`.

The command first checks, and writes nothing until every check passes. A workflow that already shipped exits 2 with the message `gin record` gives. Every other finding is printed in the same run, one line each, as `<scope>: <cause>`, and the command exits 1:

- `plan_approved` is neither satisfied nor waived, read as `gin state` reads it; the line names the `gin record plan-approved` command.
- The plan file is missing or has no track.
- A `Dependencies:` line cannot be read, names a track the plan does not have, or closes a cycle.
- A track's provider role, model, or effort fails the checks of [`gin routes`](#gin-routes) `resolve`, or a track has no `Effort:` line while the main harness's catalog lists efforts.
- No legacy spec in `.planning/specs/` names the workflow with `Epic: <id>` or `Workflow: <id>`, or its file name is not `<date>-<topic>-design.md`. The SDD layout and a workspace add their own checks, listed below.
- The spec's `Epic:` bead cannot be read. Without an epic to reuse, the spec needs a `# <title>` heading, and a `Kind:` line, when present, must be valid.
- When worktrees are due, the branch `feat/<topic>` does not exist, or the worktree path of an existing track bead holds another branch. A branch `feat/<topic>-t<N>` that exists without its worktree is a finding too: for a track bead it names `gin worktree checkout <bead> feat/<topic>-t<N>`, and for a track without a bead it asks to rename or delete the branch.
- With the SDD layout and `gin-qa` on PATH, unless `project.qa_check` is `off`: `gin-qa cases plan --change <epic>` lists a requirement as `missing`, `stale`, or `obsolete`, and no track with `Provider role: qa` names it on its `Requirements:` line. Each such REQ-ID gives one line. It is a finding under `block`, the default, and a `warning:` line under `warn`. In team mode a plan that declares lanes and a lane plan give warnings under `block` too, because the plan of another lane can hold the qa track. A `gin-qa` that fails, runs longer than 60 seconds, or prints no readable JSON gives one `warning:` line, and the run continues.

`--check` runs these checks except the first one, because it is meant to run before the plan is approved. It stops after them and prints `check: no findings` (status `checked`).

The command then creates, under a lock on `.agent-workflow/runtime/orchestrate-<workflow-id>.lock` in the main checkout. A second run waits at most 60 seconds for it, then exits 1. Each step reads what exists first:

- Epic: the bead of the spec's `Epic:` line, else the epic of the workflow's `orchestration-ready` record, else the epic labelled `workflow:<workflow-id>`. Otherwise it creates one, titled from the spec's first heading, with the labels `workflow:<workflow-id>` and `kind:<kind>` from the `Kind:` line. With Beads it then runs `gin points <epic> <n> --stage discuss` from the spec's `Points: <n> (<reason>)` line; a missing line or a refusal is a warning.
- Track beads: a child of the epic whose description holds `Plan: <plan path>, Track <N>` is that track's bead. A missing one is created with `--parent <epic> --no-inherit-labels` and `--acceptance` from the track's `Acceptance criteria:`. Its description comes from the `task.md` template (`gin specs template task.md`), and the command adds the `Plan:` line when a project template leaves it out. Labels: `human-gate` for a `Human gate:` line, `area:<name>` for `Area:`, and `lane:<name>` plus the description line `Lane: <name>` for `Lane:`.
- Dependencies: each `Dependencies: Track <N>` becomes a blocking dependency on the bead of track N, added only when the bead lacks it.
- Routes: resolved as `gin routes resolve` resolves them, keyed by the track bead ids, and merged into `.agent-workflow/runtime/assignments/<workflow-id>.yaml`. No tracks file is written.
- Worktrees: with `project.worktree: always`, or `parallel` when the plan's `execution_strategy` block sets `workers.mode: parallel`, each track gets `.planning/worktrees/<bead>` on a new branch `feat/<topic>-t<N>` from `feat/<topic>`. A worktree already on that branch counts as done; one on another branch stops the run. `--no-worktrees` creates none and warns `worktrees skipped: needs the approval recorded in the bead notes`.

A step that fails stops the run with exit 1, or exit 2 when the tracker is unavailable. Nothing is rolled back, and the gate is not recorded.

Last, it records `orchestration-ready` through the code of `gin record`, with `--epic <epic>` and the evidence `<bead ids>; <worktree paths or none>; feat/<topic>`. On an unchanged plan the evidence is the same, so a second run reports `already_recorded`.

A bead whose title differs from its track, or whose `Plan:` line names a track the plan no longer has, gives a `warning:` line; the run continues. With `--check`, a track on the weakest model of the catalog without a `Steps` block also gives a `warning:` line.

In team mode the command acts as the member behind `git config user.email`. It exits 2 when that address is not in `team.members`, with a pointer to `/gin:team-setup`, and when `--actor` names someone else. The steps above change as follows:

- The checks add the findings of [`gin team`](#gin-team) `check-plan` for the plan. A plan may hold declared lanes and no track, and each declared lane without tracks needs a `Scope:` line. An unmet `plan_approved` names `gin record plan-approved --evidence <plan-pr-url> --workflow-id <id>`.
- Each track bead also gets the label `track:<N>` and its `Owner:` as `--assignee`. Without `team.beads_sync` the run creates only the beads of the member who runs it. With it, the run creates every bead, whichever member runs it.
- A dependency on a track of another lane becomes a dependency on the bead titled `external: <plan path>#<N>`. That bead is found by its exact title, or created without a parent.
- A declared lane without tracks gets one lane bead under the epic, titled `Lane <name>: <scope>`. It holds the labels `lane:<name>` and `area:<area>`, the lane's owner as assignee, and the description lines `Plan: <plan path>, Lane <name>` and `Lane: <name>`. It gets no `track:` label and no route.
- Each name in a declared lane's `Depends on lanes:` gets one bead titled `external: <plan path>#lane-<name>`. It blocks each track bead of that lane the run holds; a lane without tracks gets those dependencies from its lane plan run.
- No worktree is created, and no branch outside a workspace. The `<topic>` of `feat/<topic>` in the evidence is the plan file name without its date; a lane plan takes its lead plan's.
- The gate is recorded once the beads this run creates exist. A run that has no track bead to route writes no manifest.

A lane plan `<lead plan stem>.lane-<lane>.md` plans one lane. Its checks are those of `gin team check-plan` on the lane plan, which include that the lead plan declares the lane, and the epic must exist. Without `team.beads_sync`, only the lane's owner may run it. The run creates the lane's missing track beads, their dependencies, and a dependency of each on every `external: <lead plan path>#lane-<name>` bead of the lane's `Depends on lanes:`. It resolves the routes of these tracks only. Once every track has a bead, it closes the lane bead with the reason `planned in <lane plan path>: <track bead ids>`. It records no gate.

The command never runs `gin team sync`. With `team.beads_sync`, the `team` skill runs it before and after the command.

In a workspace, a track's `Repo:` names its child repository; a track without one, or with `Repo: .`, belongs to the parent. The checks add the workspace rules that `gin record plan-approved` checks, and a `Repo:` child that is not cloned, with the line `gin workspace clone <path>`. Outside team mode each `Reads:` repository must be cloned too. A child track's bead gets the description line `Repo: <path>` and its route gets `repo`; a track with `Reads:` gets the line `Reads: <paths>`. Then, outside team mode:

- For each `Repo:` child that lacks `feat/<topic>`, the run fetches `origin` there and creates `feat/<topic>` from `origin/<default_branch>`, with the `default_branch` of its `workspace.repos` entry. A branch that exists is kept.
- Each child track gets `.planning/worktrees/<bead>` in the checkout the command runs in, on a new branch `feat/<topic>-t<N>` from the child's `feat/<topic>`. This holds whatever `project.worktree` says, and with `--no-worktrees` too.

In team mode the run creates no child branch and no worktree. It fetches the parent's `origin` and pushes the parent's `feat/<topic>` with `git push -u origin feat/<topic>`. That branch holds the knowledge records and the review ledgers. A branch that origin already has counts as done. Otherwise:

- The base is the branch `origin/HEAD` names, else `origin/main`, else `origin/master`. When origin has none of them, the run stops with exit 1 and names `git remote set-head origin -a`.
- A missing local `feat/<topic>` is created from the base. A local one is pushed only when it contains the base. Otherwise the run stops with exit 1 and asks to rename or delete the branch, or rebase it onto the base.
- A run that stops here records no gate.

With `project.layout: sdd`, the spec is the change folder's `03-design.md`, and the plan must be its `04-plan.md`, or in team mode a lane plan `04-plan.lane-<lane>.md` beside it. The epic is reused, so the design needs an `Epic:` line that names a bead that exists. The `<topic>` is the change folder name `<epic>-<slug>`. Each track bead gets `--spec-id <epic>-<slug>` and one `req:<REQ-ID>` label for each id on its `Requirements:` line.

Text output prints one line per step as it ends: the epic, each track bead with `created` or `existing`, each lane bead and `external:` bead, each dependency added, the manifest, each branch and worktree, the gate, and each warning. It ends with what `gin goal --workflow-id <id>` prints and `Next: /clear, then /gin:execute <ready ids>`. A ready track is open, is neither a prep bead nor a lane bead, and every bead that blocks it is closed, inside the epic or outside it. A blocker `external:<project>:<capability>` counts as closed once that project has a closed `provides:<capability>` bead. An error that stops the run goes to stderr as `error: <message>`. `--format json` prints one object at the end, with the keys `status`, `workflow_id`, `epic`, `tracks`, `dependencies_added`, `manifest`, `worktrees`, `branch`, `gate`, `diagnostics`, `warnings`, `goal`, and `next`. `status` is `ready`, `checked`, `findings`, or `error`, and `gate` is `recorded`, `already_recorded`, or `null`. Each `tracks` item holds `number`, `id`, and `state`; each `worktrees` item holds `track`, `path`, `branch`, and `state`; each `dependencies_added` item holds `bead` and `depends_on`.

Exit codes: 0 the gate is recorded, `--check` found nothing, or a lane plan run completed; 1 findings, a failed step, a lock held for 60 seconds, or a rejected record; 2 invalid arguments, a missing `--actor`, a `git config user.email` that is not in `team.members`, an unsafe workflow id, a configuration or event log that cannot be read, an unknown main harness, an unavailable tracker, or a workflow that already shipped.

## `gin unblock`

```
gin unblock --gate GATE --reason TEXT [--actor ID] [--follow-up BEAD]
gin unblock --clear-blocker --reason TEXT [--actor ID]
```

Waives a gate or clears a recorded blocker. A waiver is an auditable `gate.waived` event, scoped to the current source tree.

| Gate | Class | Waiver needs |
|---|---|---|
| `requirement_confirmed`, `plan_approved`, `orchestration_ready` | process | a reason |
| `review_approved` | safety | a reason and `--follow-up <bead>` |
| `implementation_complete`, `shipped` | not waivable | cannot be waived |

Exit codes: 0 success; 1 invalid or non-waivable gate, or missing reason or follow-up; 2 missing actor or team-mode refusal.

In team mode with Beads, a waiver of `requirement_confirmed` or `plan_approved` is also written to the epic bead's `gates` metadata as `{waived, reason, waived_by, at}`. Without an epic bead, when the bead already holds the gate's PR proof, or when that write fails, the waiver stays local and the command prints `warning: ...` to stderr (`warning` in JSON). `record orchestration-ready` writes each earlier local waiver of those gates that has no PR proof, locally or on the bead. A shared waiver is not bound to the source tree, and a later `record` of the gate with a PR proof replaces it.

## `gin quick-check`

```
gin quick-check --changed-files N [--modules M]
```

Decides whether a change may use the `/quick` path. `--modules` (default 1) counts the source modules the change touches; a changed module's tests and docs count as that module, not as another one. It returns the rigor, the verify commands to run, `run_at`, and the review mode from `project.review` (`self_check` under `easy`, `independent` otherwise). With `verify.run_at: host`, the verify commands are only `lint` and `typecheck`. Outside a workspace child, each package's checks from `project.packages` appear too, named `<package>:<name>`; run them in the package directory.

| Decision | Exit | When |
|---|---|---|
| `allowed` | 0 | within `quick.max_files` (default 5) and one module |
| `escalate` | 3 | more files or modules; use the full lifecycle |
| `refused` | 4 | `strict` rigor without a `requirement_confirmed` waiver |

## `gin rules`

```
gin rules --files PATH [PATH ...]
gin rules --list
```

`--files` prints the rule text for the given files: the `core` and `lean` packs, `docs` when a Markdown file is given, plus every enabled pack whose globs match. The output is trimmed to the task budget; critical bullets are never trimmed. `--list` shows each pack with its source, tier, size, and impact counts. See [Configuration](config.md#rules).

In a workspace child, or a worktree of one, without `--repository`, the entry's `rules.packs` are added to the parent's, the child's `.agent-workflow/rules` project rules load, and an absolute `--files` path inside the child is taken relative to it. `--list` uses the same merged packs.

Exit codes: 0 success; 2 invalid configuration or rule pack.

## `gin specs`

```
gin specs <command> [options]
```

Living specs for `artifacts.layout: sdd`. Every command except `template`, `migrate`, `reqs` without `--change`, `trace --all`, and `lint --spec` requires that layout; `migrate` and `lint --spec` require the `legacy` layout.

| Command | Purpose |
|---|---|
| `new SLUG --epic BEAD [--title T] [--kind capability\|technical\|parity]` | Create a change folder under `artifacts.changes`; `--kind` writes the `Kind:` line of `01-proposal.md` (default: the epic's `kind:` label, else `capability`) |
| `next-id CAP` | Next requirement id for a capability: one above the highest id that the working tree, the worktrees, the remote branches, or git history ever had on a heading, so a number is never handed out twice. A shallow clone adds the warning `shallow clone; history before <date> not scanned` |
| `gaps [CAP] [--into C]` | List each requirement id that git history or an archived change used and that no living spec, open change, or `## Retired` entry holds now. An id counts as present when a heading of it is in the working tree, a worktree, a local branch, or a remote-tracking branch (archived changes do not count); `gaps` does not fetch, unlike `next-id`. Each row shows the archived `REMOVED` change and its reason, or the last commit that deleted the heading (`deleted in`; `last changed in` when no commit deleted it), with the title from that commit or from an archived block. `--into C` appends a `## RETIRED` block per id to change C's spec delta, after any it has: the archived reason when there is one, else an empty `Reason:` that lint refuses until it is written, and in text format ends with `wrote N RETIRED blocks to C`. It never edits `spec.md`; an unknown or archived change exits 2 before the scan |
| `lint [--change C] [--against REF] [--spec FILE]` | Lint the living specs, or one change: its spec delta, and each repository path its files cite in backticks (a token with `/` or `.`, so a bare word such as `qa` is no path) that exists on disk but git neither tracks nor ignores, and each dated asset folder `<specs>/<cap>/assets/<YYYY-MM-DD>/` without a `description.md`, each `<specs>/<cap>/diagrams/*-activity.md` without a mermaid block starting with `flowchart` or `graph` and `*-state.md` without one starting with `stateDiagram`, each `<specs>/<cap>/use-cases/*.md` without a title, an `Actor:` line, a `Requirements:` line with a REQ-ID that is in a living spec or `ADDED` or `MODIFIED` in an open change (`REMOVED` is reported, and a retired id as `<REQ> is retired`), or a numbered `## Main flow` (an included use case may omit `Actor:`), each `Includes:`, `Extends:`, or `Specializes:` reference (a slug, or `<capability>/<slug>`) that names the file itself (`<key> names the use case itself`) or no use case (`<key> names unknown use case '<reference>'`), a loop of `Specializes:` (`use case generalization cycle: <capability>/<slug>, ...`), and each `Use case:` slug of an activity diagram that names no use case of the capability, an `<specs>/actors.md` without a table that has `Actor` and `Description` columns (`needs a table with Actor and Description columns`) or with a row whose actor is in no use case (`actor '<name>' is in no use case`), with an `Is a` value that is no actor (`actor '<name>' is a '<parent>', which is no actor`), or with actors that are each other's ancestors (`actor generalization cycle: <actor>, ...`), each requirement block whose `Type:` is not `functional`, `non-functional`, or `business-rule`, whose non-functional `Category:` is unknown, that has `Category:` or `Measure:` without `Type: non-functional`, or a non-functional one with neither a scenario nor a `Measure:` line (see [requirement types](../guides/sdd.md#requirement-types)), a `## RETIRED` heading in a living `spec.md` (use `## Retired`), and with `--change` each `RETIRED` block of a delta whose id is in a living spec (use `REMOVED`), is already retired, or is added by an open change, each `ADDED` block of a retired id (get a new one from `next-id`), and each capability with an `ADDED` or `MODIFIED` block but no `*-activity.md` (a non-functional block does not count); with `--change --against REF` instead each capability with an `ADDED` block and no activity diagram added or changed since REF (`no activity diagram added or changed in ... since REF`), owed only when `02-spec-delta.md` was added or changed since the merge base of REF and HEAD, each use case changed since REF with an alternative or exception flow that no activity diagram names on `Use case:` (`no activity diagram with 'Use case: <slug>'`), and each edge leaving a decision of an activity diagram changed since REF without a label (`edge from decision '<node>' has no label`); `--change` reads the kind from the epic's `kind:` label, else `Kind:` of `01-proposal.md`, and reports a mismatch (without Beads, `Kind:` decides); a `technical` change skips the activity diagram rules (per capability, per changed use case, decision labels) but its use case files are still checked, and `--against` with a ref that cannot be resolved exits 2 for any other change; `--spec` lints a legacy-layout design spec (every `### US-<n>:` story needs `Acceptance criteria:` with a bullet, no `{{`, `TBD`, or `TODO` outside code); per [epic kind](../concepts/lifecycle.md#epic-kinds), `Kind:` must be `capability`, `technical`, or `parity` (reported with file and line); `--spec` needs no user stories for `technical` and `parity`; a `parity` spec needs a `Parity with:` line that lists backticked asset folders (paths relative to the repository root), each existing, with `Kind: legacy` and a `Confirmed:` date; `--change` accepts a `technical` change with no `02-spec-delta.md` (see [SDD](../guides/sdd.md#epic-kinds)); `--spec` and `--change` also check `## Open Technical Questions` (`- TQ-<n>: <question>` or `- TQ-<n> (lane <name>): <question>` lines, unique ids, at most one non-empty indented `Decision:` line right below each); an open question is not an error; it also reports a `Confirmed:` value that is neither `no` nor a date and any change to a dated asset folder confirmed on the base, except the removal of every file of the folder, which reports only each `Source:` line of a requirement in the capability's living spec or an open change's spec delta that still cites it (`--against REF`, else the merge-base with `main` or `master`; without one it warns and skips that check), and `--against` works without `--change` for this check; without `--change` it also warns on stderr, exit code unchanged, about each `<specs>/<cap>/diagrams/*-activity.md` added with an archived technical change: the commit that added it also touched that change folder, the change cites it in backticks, no non-technical change cites it, and its `Use case:` names no use case of the capability; such a diagram was written before 3.1.2 required none and can be deleted with its `## Diagrams` link (a change's kind comes from its epic's `kind:` label, else its `Kind:` line); a shallow clone gives no such warning, because it cannot show who added a diagram |
| `assets add CAP [FILES...] [--date D] [--legacy] [--new-capability]` | Copy files into the dated asset folder `<specs>/CAP/assets/D/` (default today), or its `legacy/` folder with `--legacy` (images only), and write `description.md` when missing; `--new-capability` allows a capability without a folder; exit 2 on refusal (a confirmed folder, an existing file, a non-image with `--legacy`) |
| `assets confirm CAP --date D [--agreed-with TEXT]` | Set `Confirmed:` to today in that folder's `description.md`, add `Confirmed by:` with the git `user.email`, and add `Agreed with: TEXT` when given; exit 2 when the file is missing, already confirmed, or git `user.email` is unset |
| `assets list CAP` | List the dated asset folders of CAP, oldest first: JSON rows `{"date", "kind", "confirmed", "path", "screens"}` (`confirmed` is the date or `null`; `screens` are the `### ` headings under `## As-is behaviour`); with the legacy layout it lists nothing; exit 2 for an unknown capability |
| `hash REQ-ID` | Print the base hash of a requirement (`<!-- base: ... -->`); a requirement another open change adds gets that block's hash, and the JSON `change` names that change |
| `template NAME` | Print a spec template (`technical-design.md` is the legacy-layout design of a technical epic: `Kind: technical`, `## Goal and scope`, `## Approach`, `## Risks and rollback`, `## Testing`, `## Open Technical Questions`) |
| `renumber OLD NEW --change C [--against REF]` | Rename a requirement id in a change and its beads |
| `archive --change C` | Merge a change's spec delta into the living specs and archive the change; a new capability's `spec.md` links each file in its `diagrams/` under `## Diagrams` and in its `use-cases/` under `## Use Cases`. It then writes `06-signoff.md` into the archived folder from the sign-off of the change's epic (its bead's `gates`, else its newest local `requirement.confirmed` event, else a waiver) and stages it. Without a sign-off, or for a requirement changed after sign-off, it prints a warning on stderr. `RETIRED` and `REMOVED` blocks go under `## Retired` at the end of `spec.md`, the `REMOVED` ones without their base line, and `ADDED` blocks go before that section; the result lists the retired ids under `retired` |
| `trace --change C [--ref REPO=REF]...` | Show which tests and sources cover each requirement; in a workspace it also scans every cloned child that is neither frozen nor the Beads repository, names each source by its workspace path, and lists children it could not scan under `skipped`. From a linked worktree of the parent, a child missing there is read from the parent's main checkout. It lists under `retired` each test file that names a retired or removed id, without failing. `--ref REPO=REF` reads that child's tests from the git ref, for a lane not yet merged; a malformed `--ref`, an unknown or uncloned repository, or an unresolvable ref exits 2 |
| `trace --all` | List every requirement with its changes, sign-off, beads, gin-qa cases, and tests ([Requirement trace](#requirement-trace)) |
| `status --change C` | Show a change's review status, URL, and merge commit |
| `reqs [--change C]` | List requirements with section, `type`, `category`, hash, and the epic of the change that holds them. `--change C` takes an open change, else every archived folder `<YYYY-MM-DD>-C[-*]` under `archive/`; for an archived change each row is the current living block of a requirement of its delta, with the delta's section (`RETIRED` once the requirement has been retired since) and `change` set to the archived folder name; a `## Retired` entry of a living spec or a `## RETIRED` block of a change has section `RETIRED`, and `reason` holds the `Reason:` of `RETIRED` and `REMOVED` rows (null otherwise); the JSON also carries `root` (the project root) and `qa_root` (the `shape: qa` workspace child, or the worktree of it you run from; null without one). Its `e2e_checkout` holds the `repo` and `path` of the child worktree you run from, when that child holds `qa.e2e`; it is null otherwise, and always null with `qa_root` set |
| `export (CAP \| --all) [--out FILE]` | Write the living specs of one capability, or of every capability, into one printable SRS HTML file with each chapter's purpose, use cases (opening with a generated use case diagram), diagrams, requirements, and assets, framed by Revision history, Sign-off, Glossary, Actors (a context diagram, then a table with an `Is a` column), Non-functional requirements, and Business rules before them and a Traceability matrix (with a Type column) after them, requirements grouped under type headings when a capability has a non-functional one or a business rule, and a use case ID `<CAP>/<slug>` under each use case heading, followed by its `Actor`, `Secondary actors`, `Trigger`, `Requirements`, `Includes`, `Extends`, and `Specializes` lines as a two-column table (default `srs-CAP.html` or `srs.html` at the repository root, overwritten), from the templates `srs.html` and `srs-capability.html`; images are embedded, and a page that holds a diagram embeds the vendored Mermaid 11.4.1 library, so diagrams draw offline; a local image not found, outside the repository, or not an image is listed and exits 1 |
| `explain NAME [--narrative FILE] [--out FILE] [--legacy APP]` | Write one interactive HTML page for a capability, or for an active change found as `--change` finds it (default `<artifacts.explain>/NAME/NAME.html`, overwritten; `artifacts.explain` defaults to `.agent-workflow/runtime/explain`), from the template `explain.html`: tabs for the overview (the `--narrative` Markdown file first), the requirements with a search box, the stories, the diagrams, and the dated asset folders with an image viewer and each `mockup/index.html` in a sandboxed frame; a requirement's `Source:` path under `assets/<date>/` opens that file on the page; `--legacy APP` names a frozen workspace entry by its last path component, takes a capability only, writes `<artifacts.explain>/legacy/APP/NAME/NAME.html`, and sets the kind line to `legacy capability (APP)`; with `--legacy`, NAME is a change only when it is the whole name of a change folder, and any other name is a capability; a capability that has no living spec yet is accepted when `--narrative` is given, and the page then holds the narrative and any diagrams and dated asset folders; a narrative, `--out`, or `artifacts.explain` outside the repository, `--legacy` with a change folder name, without a workspace, or with an app that is not frozen exits 2; the page embeds the vendored Mermaid library when it holds a diagram, and a missing vendored file exits 2 naming its path; an image or a mockup not embedded is listed and exits 1 |
| `migrate [--dry-run] [--force]` | Move `legacy` layout artifacts into the SDD layout |
| `delivery collect [--ref REF]` | List the units a customer may see, read from the tip of `main` (else `master`), or from `--ref`, and never from the working tree: `<cap>/purpose` (the `## Purpose` body), each living requirement by its REQ-ID (retired ones left out), each use case `<cap>/<slug>`, each diagram `<cap>/diagrams/<stem>`, and each screen `<cap>/<date>/<slug>` (a `### ` heading under `## As-is behaviour` of a dated asset folder, its slug the heading lowercased with each other run of characters turned into `-`); a requirement an open change adds is `proposed`, every other unit `living`. A requirement's `source_hash` is its `hash`; another unit's is the SHA-256 of its text, and a screen's also covers its `Screenshot:` image. The [`delivery`](config.md#delivery) section filters the units: `exclude` globs and `requirement_types` move them to `excluded` with the reason, and `drop_sections` removes sections before the hash, `strip` after it. Text output is one line `<id> <kind> <status> <hash prefix>` per unit, then one line `<id>: <pattern>: <excerpt>` per leak found in the stripped text: `bead id` (the issue prefix of the task tracker), `technical question` (`TQ-<n>`), `epic line` (`Epic:`), `code citation` (`path.ext:line`), `html comment`, `email`, or `leak_patterns[<i>]`. JSON: `{"ref", "units", "excluded", "leaks"}`, `ref` being the full commit. A leak exits 1, and so does one in an approved item whose source is unchanged (the shown text of a translation or a diagram, each label of an annotation; the finding names the item id); an unknown ref, an invalid regular expression in `strip` or `leak_patterns`, a link in the committed specs, two screens of one folder with one slug, or a use case named `purpose` exits 2 |
| `delivery items set UNIT --kind KIND [--lang L] --file F [--ref REF]` | Write a `draft` item of a unit with the unit's current `source_hash` (read from the same commit as `collect`), replacing any item of that id, to `<artifacts.delivery>/items/<unit id>/<kind>[.<lang>].json` (default `docs/delivery`; the items come from the working tree). `KIND` is `translation` (text of a purpose, requirement, use case, or screen), `annotation` (a screen), `link` (a screen), or `diagram` (a diagram); the item id is `<unit id>#<kind>`, plus `@<lang>` for a language item. `--lang` is a `delivery.languages` entry: `translation` and `diagram` take a target language (not the first), `annotation` any configured one, `link` none. An annotation file is JSON, a list of boxes `{n, x, y, w, h, label}`; another kind reads text (a link's text is stripped). The body is not validated here, so `items check` reports an invalid one. An unknown unit, a kind that does not apply to the unit, a wrong or missing `--lang`, or an annotation file that is not JSON exits 2 |
| `delivery items approve ID... --by NAME [--ref REF]` | Set `approved`, `approved_by`, and today's date on each item. An item that is stale or invalid is refused: the command prints `stale: <id>` or `invalid: <id>: <reason>` for each, approves none of the given items, and exits 1; an item already approved stays as it is. An unknown item id or an empty `--by` exits 2 |
| `delivery items list [--status S] [--lang L] [--ref REF]` | List items in unit order with their state: `draft`, `approved`, or `stale` (the unit is gone or its `source_hash` differs, whatever the status). Text: `<item id> <state>`; JSON: a list of item objects, each with `state` |
| `delivery items check [--ref REF]` | One line per item that is not ready and per missing item, by unit order: `draft: <id>`, `stale: <id>`, `invalid: <id>: <reason>` (an item may have several reasons, each a line), `missing: <unit id>#<kind>[@<lang>]` (a translation per target language of each purpose, requirement, use case, and screen, and an annotation per configured language of each screen), and `invalid: <path>: <reason>` for an item file that cannot be read. An annotation is invalid when its body is no list of boxes, a box has `n` out of order (1, 2, ...), `x`, `y`, `w`, or `h` that is no number, `x` or `y` below 0, `w` or `h` not above 0, `x + w` or `y + h` over 100, or an empty `label`. JSON: `{"status", "findings"}`. Exit 1 when it prints a line |
| `delivery review [--out FILE] [--ref REF]` | Write one self-contained, read-only HTML page (default `.agent-workflow/runtime/delivery/review.html`, overwritten) with each unit, its source text, and each of its items: the state, a preview (an annotation drawn as numbered boxes over the screenshot with its legend, any other body as text), the reason when stale or invalid, and for a draft the `gin specs delivery items approve <id> --by NAME` command to run (with `--ref` when given). A translation is shown beside the current source text. It holds no form, input, button, or script, and lists the `items check` findings at the top. It prints the path and exits 1 when a screenshot cannot be embedded (`missing image: <unit id>: <path>`); `--out` outside the repository exits 2 |
| `delivery render [--out DIR] [--ref REF] [--decks]` | Write `delivery.html` into DIR (default `.agent-workflow/runtime/delivery`, overwritten) from the templates `delivery.html` and `delivery-capability.html`: one self-contained file, read from the same commit as `collect`, that holds every language of `delivery.languages` (the first is the source language) and draws diagrams offline with the vendored Mermaid library. With more than one language a switch at the top shows one language at a time; with one there is no switch. Each purpose, requirement, use case, and screen is written once per language: the source text in the source language, and in another language the approved translation. Only an item that is `approved` with an unchanged `source_hash` and valid is read, so a draft, stale, or invalid item is never shown, and an approved one is used by every later render with no new approval. A text with no such translation shows the source text under the label `not translated`, and the command prints `not translated: <unit id> (<lang>)`. A screen shows its `Screenshot:` image with the approved annotation of that language drawn over it as numbered boxes (percent of the image) and a legend under it; without one it shows the image alone and the command prints `not translated: <screen id>#annotation (<lang>)`. A requirement an open change adds carries the mark `proposed` in every language. The `strip` expressions of [`delivery`](config.md#delivery) apply to every shown text, a diagram shows its source file in every language, and the revision history lists the existing release manifests (see `delivery release`). The leak check of `collect` runs on every unit and approved item first. Any finding (a leak, a text or an annotation not translated, a `missing image: <unit id>: <path>` that cannot be embedded) exits 1 and writes nothing; `--out` outside the repository exits 2. JSON: `{"path", "untranslated", "missing", "leaks"}`, `path` null when nothing was written. `--decks` also writes one 16:9 slide deck per language, `deck-<lang>.pptx` beside the page, with the same approved items and fallbacks: a title slide (the document title and the date), then per capability a purpose slide, one slide per screen (the image fitted, a numbered rectangle per box, the legend, and the linked use case), one slide per diagram, and requirement slides of at most six statements. Diagrams are drawn with `mmdc -i <in> -o <out>.png` when `mmdc` resolves; a diagram it cannot draw (no `mmdc`, or a non-zero exit) is left out and named on stderr as `diagram left out of the deck: <id> (<lang>)`, with the exit code unchanged, and the JSON adds `left_out`. The decks need the optional `python-pptx` package: without it the command writes nothing and exits 2 with `Install it with: python3 -m pip install python-pptx`; without `--decks` it never imports it |
| `delivery release [--note TEXT] [--out DIR] [--ref REF]` | Write the delivery for a customer and record it as the next revision: it runs `collect`, `items check`, and `render --decks` (the files go to `--out`, default as `render`), and refuses with exit 1 and nothing written on a leak (also in `--note`), a draft, stale, invalid, or missing item, a text not translated, or a `missing image`, printing one line each (`<id>: <pattern>: <excerpt>`, the `items check` lines, `not translated: <id> (<lang>)`, `missing image: <id>: <path>`). Without `python-pptx` a clean release writes nothing and exits 2, as `render --decks`. It writes `delivery.html`, the decks, and `releases/<NNN>.json` under `artifacts.delivery` (default `docs/delivery`) in one atomic step, `<NNN>` being the next three-digit number after the highest existing file; an earlier manifest is never rewritten. The manifest holds `revision`, `date`, `source_commit` (the full commit read, the tip of `main` else `master`, or `--ref`), `languages`, `note` (null without `--note`), `units` `[{id, status, source_hash}]`, `items` `[{id, source_hash, body_hash}]` of the approved items used (`body_hash` is the SHA-256 of the body as JSON with sorted keys), and `outputs` `[{path, sha256}]` (paths relative to the repository, the SHA-256 of the file written). The revision history of `delivery.html`, in this release and in every later `render`, has one row per manifest, oldest first: Revision, Date, Note, and the unit ids Added, Changed (a different `source_hash`), and Removed against the manifest before it; the release lists its own revision. The command runs no git command that writes and commits nothing; the BA commits the manifest. JSON: `{"manifest", "outputs", "findings", "left_out"}`, `manifest` null when refused and `outputs` the files written, the manifest last. A diagram a deck could not draw is named on stderr as for `render` |

Exit codes: 0 ok; 1 findings (lint errors, untraced requirements of `trace --change`, archive conflicts, refused migration, images an export could not find, images or mockups an explain page could not embed, leaks found by `delivery collect`, findings of `delivery items check`, items refused by `delivery items approve`, images `delivery review` could not embed, leaks, untranslated texts, and images found by `delivery render`, and the refusals of `delivery release`); 2 usage or configuration error.

### Requirement trace { #requirement-trace }

`gin specs trace --all [--format text|json]` lists every requirement of the SDD layout with its changes, sign-off, beads, gin-qa cases, and tests. It is the contract the gin-console requirements view reads. It exits 0 whatever the coverage, and 2 on a usage or configuration error. With the `legacy` layout it prints an empty `requirements` list. A source that cannot be read adds a line to `warnings` and leaves its field null.

| Field | Meaning |
|---|---|
| `schema` | `1`; fields are only ever added |
| `layout` | `artifacts.layout` |
| `requirements[].id`, `title`, `capability` | The requirement id, its heading title, and its capability |
| `requirements[].state` | `living` in a living spec; `proposed` when only an open change adds it; `removed` when an archived change removed it or a living spec lists it under `## Retired` |
| `requirements[].reason` | The `Reason:` of a removed requirement; null otherwise |
| `requirements[].hash8` | The first 8 hex characters of the block hash; null for a removed requirement |
| `requirements[].source` | `<file>:<line>` of the block; null for a removed requirement |
| `requirements[].changes[]` | Each archived change, oldest first, then each open change whose spec delta names the requirement: `change`, `epic`, `op` (`added`, `modified`, `removed`, or `retired`), `archived` (the archive date, null when open), and `signoff` |
| `requirements[].changes[].signoff` | `at`, `actor`, `evidence`, `hash8` (the hash at sign-off, null when unknown), `source`, and `waived`; null without a sign-off |
| `requirements[].signoff` | The last change sign-off, plus `change` and `current`: true when its `hash8` equals the requirement's, false when it differs, null when either is null. For a living requirement whose last signed change is still open, `current` compares the signed pending text with the living text, so it stays false until archive. |
| `requirements[].beads` | `{id, title, status}` of each bead labelled `req:<id>`; null with the markdown task backend or when `bd` fails |
| `requirements[].cases` | `{id, effective_result}` of each gin-qa case that pins the requirement, from `gin-qa cases export`; null without gin-qa or when it fails |
| `requirements[].tests` | Test files that name the id, and the `05-tests.md#<case>` rows of open and archived changes whose evidence cell is filled (not empty or `-`) |
| `warnings`, `skipped` | Sources that could not be read; workspace children that could not be listed |

A change's sign-off comes from its `06-signoff.md` (`source: git`), else its epic bead's `gates` (`beads`), else the newest local `requirement.confirmed` event of the epic (`events`). A `requirement_confirmed` waiver counts only when neither holds a proof: the bead's waiver (`beads`), else the newest local one (`events`). It has `waived: true` and the reason in `evidence`. The text output prints one line per requirement: `<id> <state> signoff:<yes|stale|waived|no> beads:<n|-> cases:<n|-> tests:<n>`.

## `gin docs`

```
gin docs check <file>... [--template NAME] [--repository PATH] [--format text|json]
```

Checks Markdown pages against the mechanical rules of the `docs` rule pack. Fenced code blocks and inline code are not checked. The command reads no workflow configuration.

| Rule | Reported when |
|---|---|
| `dash` | A line has an em or en dash |
| `bold-label item` | A list item opens with bold text |
| `emoji` | A line has an emoji |
| `numbered heading` | A heading starts with a digit |
| `placeholder` | A line has `{{...}}`, or `TBD` or `TODO` as a word |
| `dead link` | A relative link points to a file that does not exist |
| `missing section` | With `--template`, a `##` heading of the template without a placeholder is not in the page |

Each finding prints as `<file>:<line>: <rule>`, or `<file>: missing section: <heading>`. `--template` resolves like `specs template`, so a project override in `.agent-workflow/templates/` applies.

Exit codes: 0 no findings; 1 findings; 2 a file does not exist or is not UTF-8, or the template is unknown.

## `gin team`

```
gin team <command> [options]
```

Opt-in team mode, active when the configuration has a `team:` section.

| Command | Purpose |
|---|---|
| `init [--ci] [--force] [--all-repos]` | Write CODEOWNERS, the pull request template, the commit-msg hook, and `.claude/settings.json` (merges `enabledPlugins` `gin@gin-workflow-marketplace` and `extraKnownMarketplaces`; skipped when the file is not a JSON object or gin is `false` there, unless `--force`; not written when `harness` is not `claude`); `--ci` adds the CI workflow; `--force` overwrites files it did not generate. With `--all-repos`, write into each workable cloned child in the workspace with re-rooted CODEOWNERS globs. On `codecommit` it writes only the commit-msg hook, and `--ci` exits 2 because CodeCommit has no CI workflow file |
| `join` | Do the member steps in one call, in order: `member` (your `git config user.email` is in `team.members`), `beads_store` (with a shared Beads remote: `bd init --remote <remote> --non-interactive --skip-agents` when `.beads` is missing, else add `origin` when it is absent; an `origin` that differs is left alone and reported), `hook` (the commit-msg hook, in each cloned workspace child too), `host_cli` (signed in), and `beads_sync` (`gin team sync`), then every failing `setup doctor` check that no step already reported. It writes no tracked file and never runs a login. Prints `joined: <email> (<roles>); nothing left to do` and exits 0, or numbers the steps left for a person and exits 1. `--format json` keys: `status` (`ready` or `steps_left`), `member`, `done`, `steps` (each `{check, action}`) |
| `codeowners [--check]` | Print CODEOWNERS, or check it is up to date. Exits 2 on `codecommit`, which has no CODEOWNERS file |
| `hooks [--all-repos]` | Install the commit-msg hook into git (exit 1 if another hook occupies it, 2 if the hook file is missing). With `--all-repos`, install into each workable cloned child in the workspace; a failed repository is reported as `error` (exit 1) and continues. The installed hook exits 0 when `.githooks/commit-msg` is absent and runs it with `sh`, so the executable bit is not needed. Rerun `gin team hooks` to upgrade a hook installed by an earlier version |
| `whoami` | Show your member entry, roles, areas, and whether you hold a technical role (an area `lead` or a role in an area's `roles`), from `git config user.email`; the JSON adds `agent`, true for a member marked `agent: true`. Its `--format json` keys are listed in [JSON output](json.md#gin-team-whoami-format-json). |
| `check URL --gate GATE [--plan P] [--spec S] [--workflow-id EPIC]` | Check a pull request of this repository against the approval policy of `GATE` (`requirement_confirmed`, `plan_approved`, `ship`, or `roadmap`). With `--workflow-id`, `requirement_confirmed` applies the policy of the epic's kind and the JSON carries `kind` ([per-kind policies](../guides/team.md#policy-per-epic-kind)). Every gate but `ship` also needs the pull request merged and changing the gate's spec, plan, or roadmap file. Under a `host` policy it checks no approver and no local HEAD, and a pass prints `ok (approvals are enforced by the host)`. Nothing is recorded. Its `--format json` keys are listed in [JSON output](json.md#gin-team-check-format-json). |
| `check-plan PLAN` | Check a plan's `Area:` and `Owner:` fields, that the paths in each track's `Files` block stay inside its area, and that no path is listed by two tracks. It also reports the findings of `gin orchestrate --check` on the plan's tracks: `Track <N>: cannot read Dependencies '<value>'`, a dependency on a track the plan lacks, a dependency cycle, a track declared twice, `Track <N>: Dependencies names a lane of another plan ...` (declare it in the lead plan's `Depends on lanes:`), and an unreadable `workers.mode`. In team mode it also checks lanes and reports `Track <N>: missing Lane:`, `Track <N>: invalid lane <name>`, `lane <name>: tracks <A> and <B> have different owners`, and `lane <name>: tracks <A> and <B> are in different repositories`. A plan with `## Lanes` needs no track. Each `### Lane <name>` declaration is checked (`lane <name>: missing Owner:`, `invalid lane name`, `declared twice`, `owner <email> is not in team.members`, `Depends on lanes: <other> is not a declared lane`). With `team.areas` configured it also reports `missing Area:`, `unknown area <area>`, and `owner <email> holds no role allowed in area <area>`. Each track is checked against the lane its `Lane:` names (`Track <N>: lane <lane> is not declared in ## Lanes`, `Owner: <email> is not the owner of lane <lane> (<owner>)`, `Repo: <path> is not the repository of lane <lane> (<repo>)`, `area <area> is not an area of lane <lane>`). A lane plan `<plan stem>.lane-<lane>.md` is checked against its lane's declaration in the plan beside it: `<path>: lead plan <lead> not found`, `<path>: lane <lane> is not declared in <lead>`, `<path>: lane <lane> has tracks in <lead>; the lead plans it there`, `Track <N>: lane <other> is not lane <lane>`, the track findings above, `<path>: missing Spec: <design doc path> line`, `<path>: Spec: <spec> is not a file`, and `<path>: Spec: <spec> is outside the repository`. For each open question of the design doc that its `Spec:` line names (relative to the top of its git repository) and that is marked for the lane, it reports `<spec>:<line>: TQ-<n> (lane <lane>) has no Decision:`. A malformed question line of that design doc is reported too. In a workspace it also checks each track's `Repo:` and its `Reads:` paths (a track with `Repo: .` or no `Repo:` is the parent's, and a file inside a child is reported as `` `<file>` is in repo <child>; set Repo: <child> ``): a `Reads:` path must be in `workspace.repos`, not the beads repository, and not the track's own `Repo:`; a frozen repository is allowed |
| `pending [--workflow-id EPIC \| --milestone ID]` | List the open pull requests of the remote `spec/*` and `plan/*` branches, of `feat/<topic>-<lane>` for each lane with an open track bead, and of `feat/<topic>` for each open or in-progress epic when `team.approvals.ship` has roles or is `host`. `<topic>` is the name of the plan file on the `Plan:` line of a track bead, without its date and without `.lane-<lane>`. For an SDD plan `<change>/04-plan.md`, `<topic>` is the change folder name `<change>`. The ship branch counts closed track beads too. `spec/` is `requirement_confirmed`, `plan/` is `plan_approved`, `feat/<topic>` is `ship`, and a lane row has `gate` null, because `pending` checks no gate for it before the merge; `gin team check --gate ship` still applies `team.approvals.ship` to a lane pull request. The epic of a spec or plan row is the value of the `Epic:` or `Workflow:` line in its file, read from the branch; other rows take the track bead's parent. Each JSON row under `pending` carries `gate`, `branch`, `url`, `author`, `epic`, `approvals`, `missing`, `missing_roles`, and `notes`. `missing_roles` lists one object `{"roles": [...], "area": ...}` per approval still needed from a holder of any listed role, with `area` null unless the policy is `area_lead`. `missing` holds the reasons `check` gives under the policy of the epic's kind, without the merge and local HEAD checks; a plan's areas are read from its branch. A row whose gate policy is `host` gets the note `approvals: host`. A track row lists its approvers only. It also lists the open pull requests of remote `quick/*` branches as `ship` rows with `epic` null, with no gate when `team.approvals.ship` has no policy; `--workflow-id` and `--milestone` leave them out. It exits 2 when the host CLI is missing or fails before any lookup succeeds, when `git ls-remote` fails, or when Beads cannot be read. A later failed lookup gives only its row `error`. Text shows one line per pull request, gate rows first, then track rows. `--workflow-id` keeps the rows of one epic, `--milestone` those of its child epics. Its `--format json` keys are listed in [JSON output](json.md#gin-team-pending-format-json). |
| `ready [--exclude-label LABEL]` | Ready beads in your areas, and beads held by another member whose claim lease has expired (`expired_claim`). A bead labelled `released` is listed for every member (`released: true`). `--exclude-label` leaves out beads with the label; repeat it or separate labels with commas. A [prep task](../concepts/lifecycle.md#prep-tasks) that `bd` blocks only through its parent epic is listed too, so the BA sees prep work of epics that wait on other epics. Each group, ready first and then expired claims, is sorted by priority and then id; this order applies to every team project. An open track whose lease has expired is listed as an expired claim. A row for a track bead carries `lane` and `branch` (`feat/<topic>-<lane>`); `lane` is `t<N>` for a bead without a `Lane:` line. A lane bead (`Plan: <plan>, Lane <name>`) is listed with its lane and branch. Text lists rows without a branch first, then one header `<branch> (<holder or unclaimed>)` per branch with that branch's rows indented. Its `--format json` keys are listed in [JSON output](json.md#gin-team-ready-format-json). |
| `claim BEAD` | Claim a bead as yourself, or renew your claim. Refused with exit 2, before any bead is touched, when `bd --version` is not installed, is older than 1.3.4, or cannot be read, because it relies on bd refusing to take a bead another member holds; a pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part. A track bead claims its whole lane (the open tracks of one plan that share a `Lane:` line): the lease covers every open track of the lane, and the named bead becomes `in_progress`. It is refused when another member holds an unexpired lease on any of them (`lane <name> is claimed by <holder> until <time> (<bead>)`). Refused when you hold no role allowed in one of its `area:` labels (unless the bead is labelled `released` by `handoff --release`), or another member's lease (`claim.expires_at`, `team.claim_ttl_hours` ahead) has not expired; an expired lease is taken over with a note. Without `team.beads_sync.remote` the claim is advisory: only this machine sees it. When the bead has a `Plan: <path>, Track <N>` line, the claim also creates the lane worktree `.planning/worktrees/<epic>-<lane>` on `feat/<topic>-<lane>`. A bead without a `Lane:` line is its own lane `t<N>`, with worktree `.planning/worktrees/<bead>` on `feat/<topic>-t<N>`. A lane bead (`Plan: <plan>, Lane <name>`, made by orchestrate for a lane the plan declares without tracks) claims its lane in the same way. The beads of a lane are the epic's children whose plan is the plan or one of its lane plans `<plan stem>.lane-<lane>.md`, with the same lane. The track's repository is the workspace child its `Repo:` line names, else this repository. An existing worktree of that repository is kept; another directory at that path is refused. Otherwise the claim checks out `feat/<topic>-<lane>` when the repository or its `origin` has it. Without that branch it runs `git fetch origin <default_branch>` and branches from `origin/<default_branch>`. `<default_branch>` is the child's `workspace.repos` entry, else the branch `origin/HEAD` names, else `main`. These are refused before the lease: a `Repo:` outside `workspace.repos`, a frozen or `shape: beads` entry, a child that is not cloned (`gin workspace clone <path>`), and a branch name `git check-ref-format` rejects. A failed fetch or worktree keeps the lease and exits 1; run the claim again. The result carries `lane` and `beads` (the claimed tracks), and gains `worktree`, `branch`, and `created`; the text adds `at <worktree> on <branch>`. When the lane has a closed track and its newest pull request has merged, a claim whose worktree sits on that pull request's head restarts the branch from `origin/<default_branch>`, unless the merged commit is already in the branch. The result then has a `note` (printed as `note: ...`) that says so, or that the branch has commits made after the merged pull request and needs `origin/<default_branch>` merged in |
| `reassign BEAD EMAIL` | Hand a track bead to another member. Refused with exit 2, before any bead is touched, when `bd --version` is not installed, is older than 1.3.4, or cannot be read, because it relies on bd refusing to take a bead another member holds; a pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part. Allowed for the bead's current assignee or the lead of one of its areas; the new assignee must be allowed to own tracks in each area (`team.areas.<name>.roles`). Sets the assignee, appends a note, writes a fresh claim lease for the new assignee, and pushes with shared Beads. It moves every open track of the bead's lane, and the new assignee must be allowed in the areas of all of them; the text appends ` (lane <name>: <beads>)` when the lane has more than one bead. A closed bead, a non-member, or a no-op is refused |
| `handoff BEAD [EMAIL] [--release] [--worktree PATH]` | Hand a track over in one step. Give exactly one of `EMAIL` or `--release`. Refused with exit 2, before any bead is touched, when `bd --version` is not installed, is older than 1.3.4, or cannot be read, because it relies on bd refusing to take a bead another member holds; a pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part. It refuses a lane worktree (`.planning/worktrees/<epic>-<lane>`, `.planning/worktrees/<bead>` for a bead without a `Lane:` line, or `--worktree`) with uncommitted or untracked files, and lists them. It also refuses a `--worktree` that is not a Git worktree. These checks, and the authority and target checks, run before any push. It then pushes the track branch to `origin`. A broken `review.json` is refused after the branch push and before the review ref push, leaving the branch on `origin` and the bead unchanged. Otherwise it pushes the review ref when the ledger exists. It records `handoff` metadata (`branch`, `from`, `to`, `at`) only after the branch is on `origin`. With `EMAIL` it reassigns the bead as `reassign` does. It acts on every open track of the lane, records `handoff` on each, and the text appends ` (lane <name>: <beads>)` when the lane has more than one bead. With `--release` the bead loses its assignee and lease, returns to status `open`, and gets the label `released`. A rejected push is reported plainly |
| `takeover BEAD [--branch NAME]` | Take a handed-off track on your machine. Run it in the main checkout only, unless the bead's `Repo:` line names a workspace child. It fetches the branch recorded by `gin team handoff` (or `--branch`) from `origin` of the track's repository: that child, else this repository. It checks the branch out at the lane worktree (`.planning/worktrees/<epic>-<lane>`, or `.planning/worktrees/<bead>` for a bead without a `Lane:` line; `gin worktree checkout`), fetches the review ref of each open track of the lane when present, then claims the bead, and with it the lane. A child that is not cloned is refused with `gin workspace clone <path>`. A branch name that starts with `-` or fails `git check-ref-format` is refused. Only a review ref under `refs/gin/review/` is fetched. If a step fails after the worktree exists, it reports `worktree left at <path>; remove it with gin worktree cleanup <bead>`. A bead labelled `released` can be claimed by any member, and the label is removed on claim |
| `deps [--bead ID]` | Without `--bead`: close placeholders whose track is listed on the `Tracks:` line of a merged PR that names the plan on its `Plan:` line, storing its merge commit; in a workspace it searches the child named by the track's `Repo:` and records it as `repo` (`.` for the parent), and a placeholder it cannot resolve (child not cloned, frozen, or not in `workspace.repos`; plan not pulled; track not in the plan) stays waiting with a reason. Outside a workspace the plan is not read. With `--bead`: exit 1 unless each external dependency's merge commit is in the current repository's `HEAD`, or, from another repository, on `origin/<default branch>` of the repository it names; a placeholder with no recorded `repo` is checked against `HEAD` of the current repository. A placeholder `external: <plan>#lane-<name>` closes when every bead of lane `<name>` of that plan, its lane bead included, is closed and merged PRs list every track of the lane, whichever lane plan names it. It waits with a reason while the lane has no bead, an open bead, or no track bead. It records the merge commit of each of those PRs, separated by spaces, and `--bead` requires each one |
| `complete EPIC` | Close an epic bead once every track bead is closed and every pull request has merged. Refused with exit 2, before any bead is touched, when `bd --version` is not installed, is older than 1.3.4, or cannot be read, because it relies on bd refusing to take a bead another member holds; a pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part. Allowed only for a member holding an area lead role (`team.areas.<name>.lead`). Checks that every child bead not labelled `prep` is closed, and that a merged pull request in each track's repository lists the track: its `Plan:` line names the track's plan and its `Tracks:` line holds the track number. A track of a lane plan is listed by a PR whose `Plan:` line names the lane plan. A track no merged pull request lists is reported as `<bead> (<plan>#<N>): no merged pull request lists it`. In a workspace, when `feat/<topic>` exists on `origin` of the parent repository, its pull request must be `merged` too. When every check passes, it closes the epic with a reason listing the merged pull request URLs, after closing each open `prep` child with the reason `not needed: <epic> shipped` (printed as `closed prep <id>`). An epic or `prep` child that another member holds is first assigned to the lead, with a note, because bd refuses to close it otherwise. It prints `next: gin team sync` when `team.beads_sync.remote` is configured. If any check fails, it lists the missing items, closes nothing, and exits 1. Refused with exit 2 when team mode is off, the member leads no area, the bead is not an epic, or the host CLI fails |
| `sync` | Sync Beads with `team.beads_sync.remote` |

Exit codes: 0 ok; 1 findings, rejection, or sync conflict; 2 usage, configuration, or host error.

When a member has `agent: true`, `setup doctor` adds a `team: warning:` action, never a failed check, for `requirement_confirmed` of a `capability` epic and for `ship` when the gate has no policy or only agent members hold its roles. A `host` policy gives no warning.

`gin setup doctor` checks the host CLI and its login for every host (`host_cli`, with the fix `gh auth login`, `glab auth login`, `gt auth login --host <instance URL>`, or `aws configure` or `aws sso login`). When the CLI is installed and its sign-in check fails, the fix names that check instead. On `gitea` the check is `gt auth status --host <instance of origin>`. On `gitea` it also checks that `gt` is Gitea's CLI (`gitea_cli`), that it is logged in to the instance of `origin` (`host_login`), and that the instance runs Gitea 28 or later (`server_version`; Gitea 1.x passes with a note). With `team.beads_sync.remote` or the Beads task tracker it also checks `bd_version`: `bd` must be 1.3.4 or later (a pre-release such as `1.4.0-rc1` counts as its `X.Y.Z` part), and the fix names the version problem. With `team.beads_sync.remote` the `beads_remote` check also probes that the Dolt server of the remote answers, and its fix says to check that the server runs and is reachable (VPN, firewall); a remote whose scheme is not probed adds the note `beads remote <scheme> not probed`. On `codecommit` it adds a note that CodeCommit does not enforce code owners and an approval rule template is needed ([guide](../guides/team.md#aws-codecommit)).

## `gin milestone`

```
gin milestone list [--all] [--json]
gin milestone show ID [--start YYYY-MM-DD] [--json]
gin milestone create TITLE --start YYYY-MM-DD --end YYYY-MM-DD [--lanes N]
gin milestone update ID [--title TITLE] [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--lanes N] [--away MEMBER:FROM[..TO]|MEMBER:none]... [--integration YYYY-MM-DD|none]
gin milestone kickstart ID [--date YYYY-MM-DD] [--recommit]
gin milestone move EPIC... --to ID|none
gin milestone estimate EPIC DAYS
gin milestone points EPIC N --reason TEXT [--stage roadmap|discuss|close]   # alias of gin points
gin milestone close ID --reason TEXT
```

Dated milestones over roadmap epics, stored in Beads; they need `providers.task_tracking: beads`. `list` reports each open milestone (every milestone with `--all`) with its status, period, epic progress, and warning count, plus the number of open `roadmap` epics without a parent. That count and the forecast leave out a `roadmap` epic that Beads holds as `deferred`; a milestone's own schedule in `list` and `show` still places it. It ends with a forecast line when any `roadmap` epic is open: when every open epic finishes against the roadmap's `Deadline:`, with the spare or overflow working days, the default lanes, and the open and unestimated counts. Open milestones are scheduled one after another in `end` order, each on its own lanes, then every open roadmap epic outside an open milestone on the default lanes. `show` reports the schedule of one milestone: each epic's planned start and end in working days (Monday to Friday) from `--start`, else the kick-off date, else the start date, and its warnings (`overflow`, `late`, `unestimated`, `external_blocker`, `spec_not_ready`). Schedules are lane-bound: a lane runs one epic at a time, so with one lane estimated epics run in sequence and independent epics overlap only with two or more lanes. A milestone's lanes come from its `lanes` metadata, else the whole number that starts the `AI capacity:` line of the roadmap file, else the number of `team.members` holding a building role (`dev`, `be_*`, `fe_*`, `*_dev`, `*_lead`), else 1. When the lanes come from those members, lane n belongs to the n-th of them and the schedule skips their `away` days on that lane. Lanes from `--lanes` or `AI capacity:` ignore `away`. The `list` forecast applies `away` to a milestone the same way. `show` lists `away` and `integration`. `after_integration` marks an open epic planned to end after the milestone's integration date. `open_bugs` counts open bug beads discovered from the epic. `oversized` marks an open epic whose planned days exceed the milestone's working days, with the excess in `days`. Malformed `away` or `integration` metadata is ignored with a warning on stderr. A milestone planned before lanes existed now shows later dates and may gain `overflow` warnings at the default of 1 lane; set `--lanes` or the `AI capacity:` number to match the team. Each epic row of `show` carries `spec_confirmed`: whether a `requirement.confirmed` event for the epic exists in `.agent-workflow/runtime/events.jsonl` of the main checkout. An open epic without one in a `scheduled` or `active` milestone gets `spec_not_ready`. An unreadable event log prints `warning: event log unreadable: ...; spec readiness unknown` on stderr, sets `spec_confirmed` to null, and the command still exits 0. A `list` entry whose schedule cannot be computed (a dependency cycle or a malformed date) carries `error` and keeps the other entries; its status then falls back to `planned`. `--start` is a read-only preview. `--json` prints `schema: 1` with the additive keys `lanes` (per milestone and on `show`), `away` and `integration` (on `show`), `spec_confirmed` (per epic on `show`), and `forecast` (`deadline`, `lanes`, `start`, `finish`, `overflow_days`, `open_epics`, `unestimated`, `error`; null without an open roadmap epic); fields are defined in the gin-console contract (`gin-harness/docs/changes/gin-harness-6s4-milestones/design.md`) and only ever added to. `list` and `show` add `days_per_point` with `value`, `measured_epics`, and `assumed`. Each milestone adds `velocity` with `committed_points`, `completed_points`, `added_points`, `say_do`, `days_per_point`, `planned_days_per_point`, and `accuracy`. Each epic row of `show` adds `points`, `points_reason`, `estimate_source` (`points`, `days`, or `assumed`), `actual_days`, and `actual_days_per_point`. `show --json` also carries `completion_percent`, `estimate_accuracy`, `capacity_used`, and `capacity` (`days`, `estimate_days`) at the top level; `list` does not. `forecast` also carries `milestones` and `epics`. `milestones` lists each open milestone in chain order with `id`, `start`, `finish`, and `overflow_days`. `start` is the working day the milestone's epics are placed from. `start` and `finish` are null when the milestone has no open roadmap epic, or when `error` stopped the chain at or before it. `epics` has one row per placed open roadmap epic, ordered by `planned_start` and then `id`. Each row has `id`, `title`, `status`, `milestone`, `lane`, `planned_start`, `planned_end`, `remaining_days`, `estimate_source`, and `warnings`. `milestone` is null for an epic outside an open milestone, and `lane` counts from 1. `warnings` use the `show` rules on these chained dates. Outside a milestone only `unestimated`, `external_blocker`, and `open_bugs` apply. The keys of `--json` are listed in [JSON output for `list`](json.md#gin-milestone-list-json) and [for `show`](json.md#gin-milestone-show-json).

An epic with story points is planned for `ceil(points * days_per_point)` working days, at least 1, recomputed on every run. `days_per_point` is the actual working days over the points of the 10 most recently closed epics with points, counted from `started_at` to `closed_at`, both included. Without such epics it is the number on the roadmap's `- Days per point:` line, else 1, and `assumed` is true. `list` prints it on a `days per point:` line; `show` prints `<points>pt/<days>d` for such an epic. `list` and `show` ignore a malformed `points` value on an open epic and warn on stderr.

`velocity` compares the kick-start snapshot with the milestone's closed epics that have points. `say_do` is completed over committed points, and null before kick-start or with 0 committed. `added_points` counts epics moved in after the kickoff date, read from `milestone_moves`. `spilled_points` and `spilled_epics` (ids) cover the epics that left the milestone after its kickoff, also read from `milestone_moves`; a milestone without a kickoff has none until it is closed. An epic that was in the milestone at the kickoff and left and came back is not in `added_points`. `list` adds `epics.moved_out` (their count), and for a closed milestone `epics.total` counts them too, so a milestone that delivered 7 of 12 epics reads 7/12. `show` adds `moved_out`, one row per such epic with `id`, `title`, `status`, `points`, and `moved_out_to`. `days_per_point` is measured over the milestone's closed epics with points. `accuracy` is `planned_days_per_point` over it: 1.00 is on plan, below 1 is slower. `list --all` returns it for closed milestones too.

Each epic row of `show` carries `estimate_days`, `remaining_days`, and `assumed_days`. An in-progress epic is placed for its remaining days. With child tracks that is the estimate times the share of open tracks, rounded up. Without tracks it is the estimate minus the working days since the epic started. It is at least 1. An open epic without an estimate is placed for the median estimate of its group, rounded up, or 1 day, shown in `assumed_days` with the `unestimated` warning. The group is the estimated, not-closed epics of the milestone, or of the unassigned pool in the forecast. `remaining_days` equals the estimate for an open epic and is null when unestimated. A closed unestimated epic takes no days. `late` means an open epic of an active milestone whose planned end is before today. `spec_due` marks an open epic without a confirmed spec in a planned milestone that starts within 5 working days, today included; `spec_not_ready` replaces it once the milestone is kicked off. A spec counts as confirmed when the epic bead's `gates` metadata holds `requirement_confirmed` that is not a waiver, or the local event log has the event. `show` also reports `deadline` from the roadmap's `Deadline:` line, null without one.

The write commands:

| Command | Effect |
|---|---|
| `create` | New milestone with a start and end date; prints its id. `--start` after `--end` is refused; `--lanes N` stores the lane count |
| `update` | Change the title, either date, or the lanes of an open milestone; `--away` records a member's days off (repeatable), `MEMBER:none` removes them; `--integration` stores or clears the integration date |
| `kickstart` | Set the kick-off date (default today) that the schedule starts from; also stores `committed_points` (the points of its epics: the open ones, and any closed on or after the scope day) and `planned_days_per_point`. Warns on stderr when an epic in scope has no points (naming it) and when a second kick-start changes the commitment. The epics are the current children, or with a past `--date` those in the milestone on that date, read from `milestone_moves`; an epic closed on or after that date always counts, whatever day the command runs. `--recommit` also works on a closed milestone: it rebuilds the scope on the stored kickoff date with the current points, writes only `committed_points`, and comments the old and new value on the milestone; it refuses `--date` and a milestone without a kickoff |
| `move` | Put epics under a milestone, or take them out with `--to none`. Refuses a non-epic, a closed target, an epic in a closed milestone, and an epic whose parent is not a milestone. Appends `{from, to, at, actor}` to each epic's `milestone_moves` metadata (a failed append prints a warning and keeps the move) |
| `estimate` | Set an epic's estimate as a positive whole number of working days (480 minutes each); refused for an epic with story points, which `gin points` changes |
| `points` | Alias of [`gin points`](#gin-points), with the same arguments, output, and exit codes |
| `close` | Close a milestone with a reason (`bd close --reason`); refused while it has open epics; `--reason` missing is a usage error |

Each write command first checks the team role. With `team.permissions.milestone` set, the git user must hold one of its roles, otherwise the command names the roles and exits 2. With `team.beads_sync.remote`, it pulls first and stops with `pull failed, nothing written` (exit 1) when the pull fails or times out. After the write it pushes; a rejected or timed-out push prints `<change> written locally but not pushed` and exits 1. The local write stays and is never reset. In team mode, the member's email is recorded as the Beads actor. See [Team mode](../guides/team.md).

Exit codes: 0 ok, warnings included; 1 unknown id, a refused change, a `--lanes` that is not a positive whole number, dependency cycle, non-Beads tracking, a failed pull or push, or a `bd` error; 2 usage error or a role that may not write milestones.

A malformed `Deadline:` line or a dependency cycle among open epics is reported in `forecast.error`; `list` still exits 0.

## `gin points`

```
gin points EPIC N --reason TEXT [--stage roadmap|discuss|close]
```

Set the story points of an open epic on the scale 1, 2, 3, 5, 8, 13, 21 with a one-line reason. Any epic is accepted, with or without the `roadmap` label. The command writes `points` and `points_reason`, appends `{from, to, at, actor, stage}` to `points_history`, and prints `points of <epic> set to <n>`. A failed append prints a warning and keeps the points. `--stage` names the step that set them: `roadmap` (default), `discuss`, or `close`. It needs `providers.task_tracking: beads`.

It refuses, writing nothing, an off-scale value, an empty `--reason`, an unknown id, a bead that is not an epic, a closed epic, and an epic of a kicked-off milestone unless `--stage close`; that message names `/milestone-close`. `gin milestone points` is an alias. In team mode it follows the role, pull, and push rules of the [milestone writes](#gin-milestone). Errors start with `points error:`.

Exit codes: 0 ok; 1 a refused value, non-Beads tracking, a failed pull or push, or a `bd` error; 2 usage error or a role that may not write.

## `gin attach`

```text
gin attach add <bead> <file>... [--caption TEXT] [--case ID] [--step N] [--format text|json] [--repository PATH]
gin attach list <bead> [--format text|json] [--repository PATH]
gin attach fetch [--bead ID --out DIR] [--repository PATH]
gin attach push [--repository PATH]
gin attach prune [--apply] [--format text|json] [--repository PATH]
```

Attaches PNG, JPEG, WebP, or GIF images to a bead and keeps them in the store set by `attachments.store`, `git-ref` by default. It needs `providers.task_tracking: beads`.

Any bead can carry attachments. The [`attachments`](config.md#attachments) config section sets the store, the size limit, and the retention.

- `add` stores each file and lists it in the bead's `metadata.attachments`. It prints one `![caption](attachment:<sha256>)` line per file, and the caption defaults to the file name. `--case` and `--step` record the QA case and step the image belongs to. A file already attached to the bead is not added twice.
- `add` accepts PNG, JPEG, WebP, and GIF by their first bytes, not by the file name. It removes EXIF and XMP metadata before hashing, and leaves GIF unchanged. A file that is not an image, is malformed, or is larger than `max_bytes` is refused with a line on stderr; the other files are still added. `--format json` prints `{"bead", "entries", "refused", "warning"}`; `warning` is the push problem as a string, or null, and also goes to stderr as `warning: <text>`. Each `refused` item is `{"name", "reason"}` and goes to stderr as `refused <name>: <reason>`.
- `list` prints `<sha256>  <mime>  <bytes>  <name>` per entry, with `(pruned)` after an entry whose blob was pruned. `--format json` prints `{"bead", "entries"}`.
- `fetch` brings the store up to date. With `--bead ID --out DIR` it also writes the bead's images to `DIR` as `<sha256>.<ext>` and prints each path; the two options go together. A blob whose bytes do not match its `sha256` stops the command.
- `push` sends the `git-ref` store to `origin`. It exits 2 when there is no `origin` or the push fails. It prints nothing on success, and does nothing for the `local` and `s3` stores, which have nothing to push. `add` pushes on its own; when that fails (including no `origin` remote) it keeps the entry, warns on stderr, and still exits 0, and `gin attach push` retries.
- `prune` lists the blobs to delete and changes nothing without `--apply`. A blob is a candidate when no bead entry references it (`orphan`), or, with `retention_days` set, when every bead that references it closed more than that many days ago (`closed <date>`). `--apply` deletes the blobs and sets `pruned_at` on the entries. Text output prints `<path> <reason>` per candidate, and a reminder to run `bd dolt pull` first when an orphan is listed without `--apply`. `--format json` prints `{"candidates": [{"path", "sha256", "reason", "beads"}], "applied"}`.

Run `bd dolt pull` before `gin attach prune --apply`. A blob whose entry has not reached this machine counts as an orphan, so the machine that added an entry must have run `bd dolt push` first. Prune stops, and deletes nothing, when a bead's `metadata.attachments` cannot be read.

An entry in `metadata.attachments` has the fields `sha256`, `name`, `mime`, `bytes`, `caption`, `case`, `step`, `added_by`, `added_at`, `store`, and `path`, plus `pruned_at` once the blob is pruned. A Markdown description or note points at an image with `![caption](attachment:<sha256>)`.

The stores:

- `git-ref` (default) keeps blobs in one commit history on `refs/gin/attachments`, at `<aa>/<sha256>` where `<aa>` is the first two hex digits. It needs git 2.29 or later. Its pushes run the repository's pre-push hooks, because gin passes no `--no-verify`.
- `local` keeps blobs under `.agent-workflow/attachments/`; see [`attachments`](config.md#attachments).
- `s3` keeps private objects at `<prefix>/<aa>/<sha256>` in a bucket, and needs `boto3`.

To read images, a read-only clone that never runs `gin attach add` fetches the ref with `git fetch origin +refs/gin/attachments:refs/gin/attachments`. It then reads a blob with `git cat-file blob refs/gin/attachments:<aa>/<sha256>`. Any clone that writes attachments runs `gin attach fetch` instead, because the forced fetch drops blobs that are not pushed yet.

Exit codes: 0 ok; 1 at least one file refused; 2 usage, a missing bead or tracker, a configuration error, or a store that cannot be reached.

## `gin hooks`

```
gin hooks install [--all-repos]
gin hooks uninstall [--all-repos]
gin hooks status [--all-repos]
gin hooks run pre-commit|pre-push
```

`install` writes marker-tagged `pre-commit` and `pre-push` shims into the active hooks directory (it honors `core.hooksPath`, so a husky repository's hooks live in `.husky`). It is idempotent and does not create a missing hooks directory. It never overwrites a hook it did not write (`occupied`: add `gin="$HOME/.local/share/gin/bin/gin"; [ -x "$gin" ] || gin=gin; exec "$gin" hooks run <hook> "$@"` to your hook to chain it); a hook that already runs it is reported as `chained`. It also sets a repo-local `core.sshCommand` of `ssh -o ServerAliveInterval=30` (`ssh_keepalive: set`), so the SSH connection git opens before `pre-push` survives a long test run. An existing `core.sshCommand`, `GIT_SSH` or `GIT_SSH_COMMAND` is left alone (`kept`); a write that fails is reported as `failed` and does not fail the install. `/setup` runs it once `verify.checks` is configured; `setup doctor` reports hooks that are missing or occupied.

`uninstall` removes the `pre-commit` and `pre-push` hooks that `install` wrote, recognised by their marker line. A hook that runs `gin hooks run` among other commands stays, and `uninstall` prints the line to remove from it; any other hook stays unchanged. It leaves `core.sshCommand` and the team `commit-msg` hook as they are. It prints each hook as `removed`, `chained`, `foreign`, or `absent`, and exits 0 when no hook still runs `gin`, 1 when a chained one does, and 2 when the hooks directory does not exist. `--all-repos` does the same in each cloned repository of a workspace. [Leaving gin](../guides/leaving-gin.md) lists what else gin leaves in a project.

`status` prints `{"hooks": {...}, "verify_commands": [...], "run_at": ..., "ok": ...}`: each hook's state (`ok`, `missing`, `occupied`), the configured check names, including `<package>:<name>` for packages, and `verify.run_at`. Under `host` only the `pre-commit` checks are listed, and an empty list is still `ok`. It exits 1 when a hook is not `ok`, or when no verify command is configured and `run_at` is not `host`; `ship` warns on that and continues.

`--all-repos` runs `install` or `status` in every cloned repository of a [workspace](#gin-workspace), skipping `frozen` and `beads` entries and entries that are not cloned; it works from anywhere inside the workspace. `install --all-repos` prints `<path>: <hook>: <state>` per hook, keeps an occupied hook and names the file to chain `gin="$HOME/.local/share/gin/bin/gin"; [ -x "$gin" ] || gin=gin; exec "$gin" hooks run <hook> "$@"` into, and reports a repository whose hooks directory does not exist; its exit code is the worst single-repository result (2 when a hooks directory is missing, else 1 when any hook is occupied, else 0). `status --all-repos` prints `{"repos": {"<path>": <status report>, ...}, "ok": ...}` for the repositories that have `verify.checks` and exits 1 when any of them is not `ok`; a child without checks has nothing for the hooks to run and is left out. `setup doctor` lists the same missing, stale, or occupied hooks as `workspace:` actions for each cloned child that has `verify.checks`, and reports a child whose `.git` cannot be read.

`run` is what the shims call. `pre-commit` runs the `lint` and `typecheck` checks. `pre-push` runs `test` under `easy` rigor, `test` and `build` under `standard`, and `test`, `build`, and `e2e` under `strict`. It runs them only when the pushed branch is the checked-out HEAD (tags and deletes are skipped). Root `verify.checks` always run, except in a `pre-push` that [`verify.no_test_paths`](config.md#verifyno_test_paths) covers. Package `verify.checks` run in the package directory, and only for the packages a change touches: the staged files for `pre-commit`, the files between the remote and local commit of each pushed branch for `pre-push`. A changed file outside every package path (a lockfile, root configuration, docs) runs every package. So does a change set git cannot name: a new branch, a remote commit missing locally, or `gin evidence run`. A known but empty change set runs no package checks. The hook prints one `gin <hook>: skipped <path>, ... (no changed files)` line naming the packages it leaves out. Commands stop at the first failure and print its output. Empty `verify.checks` exits 0 with a notice. Git's own `GIT_DIR`, `GIT_INDEX_FILE` and similar variables are removed before the commands run. `git commit/push --no-verify` is blocked by the safety hook. A passing `pre-push` on a tree with no tracked changes is recorded for [`evidence check`](#gin-evidence). When such a record for the pushed tree already covers every command the hook would run, `pre-push` prints a notice naming the record time and exits 0 without running them again. A record file it cannot read is reported and the commands run. With `verify.run_at: host`, `pre-push` prints a notice that the host CI runs the tests, runs nothing, records nothing, and exits 0. When every file between the remote and local commit of the pushed branches lies under `verify.no_test_paths`, `pre-push` prints a notice naming those paths, runs nothing, records nothing, and exits 0.

Exit codes: install 0 installed or chained, 1 occupied, 2 hooks directory missing (with `--all-repos`, the worst repository); `--all-repos` 1 outside a workspace; run 0 pass, otherwise the failing command's exit code.

## `gin evidence`

```
gin evidence run [--repository DIR]
gin evidence check [--commit SHA] [--repository DIR] [--json]
```

When every verify command it ran passes on a tree with no tracked changes, `hooks run pre-push` or `evidence run` appends a `checks.passed` event (workflow id `checks`; payload `tree`, `hook`, `commands`) to `.agent-workflow/runtime/events.jsonl` in the main checkout. `commands` lists exactly the commands that ran. `evidence run` runs the checks of every package, but the hook runs only those of the packages the push touches ([rule](#gin-hooks)), so a hook record may cover only those packages. A record that cannot be written prints a warning and never changes the exit code. `pre-commit` records nothing, because it runs no `test`.

In a workspace child, or a worktree of one, `run` and `check` without `--repository` act on that checkout and its entry's `verify.checks`. `check` reads the record from the parent's event log, where the child's `pre-push` hook writes it. An explicit `--repository` keeps its meaning.

`run` runs the `pre-push` verify commands on the checked-out commit; with `verify.run_at: host` it runs nothing and exits 0. With `verify.run_at: track`, the `review` skill runs it before each review request (with the ledger, after `checkpoint`). It refuses with exit 2 when a tracked file differs from `HEAD`. Like the hook, it exits 0 without rerunning when a record for the same tree already covers the commands.

`check` finds the newest record for the tree of `--commit`, or of `HEAD` when no tracked file differs from it, whose commands include `test` or `<package>:test`. It prints the record, or why none matches; `--json` prints `{"record": {"tree", "hook", "commands", "recorded_at"} | null, "reason"}`. The reviewer reruns the tests only when it exits 1.

Exit codes: `run` 0 pass, 2 tracked changes, otherwise the failing command's exit code; `check` 0 a record matches, 1 none does.

## `gin reviewer`

```
gin reviewer --base SHA --implementer PROVIDER --model MODEL [--effort EFFORT] [--worktree DIR] [--repository DIR] [--task-id ID] [--branch [--workflow-id ID]] [--json]
gin reviewer record (--task-id ID | --branch) --mode MODE --spec VERDICT --code VERDICT --actor ID [--workflow-id ID] [--worktree DIR] [--repository DIR]
```

Called by the `review` skill to pick the reviewer; you do not need to run it. `--model` and `--effort` are the implementer's final route, including any escalation, in the implementer's [catalog](config.md#models); a value outside that catalog exits 2. A diff since `--base` that changes anything but documentation (`*.md` or `docs/`, excluding `skills/`) raises the weakest model of a multi-model catalog to the next one. `reason` then reads `non-docs files changed`. `--worktree DIR` runs the diff since `--base` in that git worktree instead of the gin root; configuration still comes from the gin root.

`mode` is `self_check` when the diff is not empty and every changed file is documentation, or when the implementer's route is the weakest model of the catalog at effort `low`. Otherwise it is `independent`. It is always `independent` in team mode and with `project.review_ledger` on. A one-model catalog or a catalog without efforts never gives `self_check` from the route. `model` and `reason` still carry the raise rule for an independent review.

The reviewer runs on the main harness. It keeps the route when the main harness is the implementer; otherwise it gets the route mapped from the implementer's catalog: the model at the same relative position in the main harness's catalog, and the same effort when that catalog lists it, otherwise the effort at the same relative position. `actor_id` is `reviewer:<harness>`, or `reviewer:<harness>:session-<id>` (a fresh session) when the harness is also the implementer. Always prints the route document `{"model", "effort", "reason", "mode", "warnings", "routes": [{"provider", "model", "effort", "actor_id"}]}`; `--json` changes nothing. `--tier` was removed in 2.9 and exits 2 as an unknown option.

`--branch` reviews the feature branch of a workflow: it diffs `--base...<tip of the feature branch>`, read in the checkout the command runs in, so the checkout may be on another branch. Its `mode` is always `independent`, and `model` and `reason` still carry the raise rule. The workflow and the feature branch are found as `record --branch` finds them, described below. `--branch` with `--task-id` or `--worktree` exits 2 (`--branch cannot be combined with --task-id or --worktree`), and `--workflow-id` without `--branch` exits 2 (`--workflow-id applies only to --branch`). In team mode the diff ends at the HEAD of the checkout.

`--task-id ID` adds `"cycle"` to the document: the number of the next review of that track. The cycle counts the `review.completed` events of the track since its last approved review, plus one. An id without events gets cycle 1, and the call asks the tracker nothing. When the track has already used `project.max_cycles` cycles, the call prints `error: <ID> has used <n> of <max> review cycles (routing.review.max_cycles); ask the user how to continue` and exits 2. Without `--task-id` the document has no `cycle` key and no cap applies. The call only reads the event log and never creates it.

`gin reviewer record` appends one `review.completed` event to `.agent-workflow/runtime/events.jsonl` in the main checkout and prints `{"status": "recorded", "event_id", "workflow_id", "task_id", "scope", "mode", "spec", "code", "cycle", "head"}`. `--task-id` records the review of a track (`scope: track`), and `--branch` records the review of the whole branch (`scope: branch`, `task_id: null`); exactly one is required. `--mode` is `self_check` or `independent`, and `--spec` and `--code` are `approved` or `changes_requested`. The payload also holds `actor` and `head`, the `git rev-parse HEAD` of `--worktree`. Without `--worktree` and `--repository`, a command run inside a checkout of a workspace child, such as its lane worktree, reads the head and the current branch of that checkout, not of the workspace root. Otherwise, without `--worktree`, `--task-id` takes the HEAD of the worktree `.planning/worktrees/<bead>` when one is there, else the repository's. `--branch` takes the tip of the workflow's feature branch, not the HEAD of the current checkout, and `--worktree` wins: it records the HEAD of that worktree. In team mode `--branch` records the HEAD of the checkout. The cycle is computed and written in one locked step and applies no cap. A review where `spec` and `code` are both `approved` ends a run of cycles, so the next review of that track or branch is cycle 1 again.

The workflow id of a track event is `--workflow-id`, else the workflow of the latest `orchestration.ready` event for the bead or its parent epic, else the parent, or the bead when it has no parent. The workflow id of a branch event is `--workflow-id`, else the workflow of the latest `orchestration.ready` event whose evidence names the current branch. A branch with no such event exits 2 and asks for `--workflow-id`. The feature branch of a branch review is, in this order: the branch the workflow's latest `orchestration.ready` evidence names; the `Branch` of the approved plan's `## Integration` section when it starts with `feat/`, else the current branch when it does; for a standalone bead (an epic without tracks, asked of the tracker) on the base, `feat/<bead>`; else the current branch. The base is the plan's `Base`, else `main` or `master`. A feature branch that does not exist in the checkout exits 2 (`feature branch <name> does not exist in <checkout>`) and writes nothing; an unavailable tracker exits 2 as `tracker unavailable: <cause>`. The log is local to the machine, so a workflow continued elsewhere starts at cycle 1.

`record` refuses with exit 2 and writes nothing for a task id the tracker does not know, an unavailable tracker, a value outside the lists above, a missing or doubled `--task-id`/`--branch`, a `--worktree` that is not a directory, and an unreadable log or failed `git rev-parse`. `--branch --mode self_check` is refused because an agent does a branch review. `--mode self_check` is also refused in team mode (`self_check is not allowed in team mode`) and with `project.review_ledger` on (`self_check is not allowed with the review ledger`).

Exit codes: 0 routes printed or event recorded; 2 bad `--base`, an invalid config, an unknown harness, a model or effort outside the catalog, a `--worktree` that is not a directory, an unreadable event log, a track at its cycle cap, a refusal of `record`, or an unknown option.

## `gin routes`

```
gin routes resolve --workflow-id ID --tracks FILE [--repository DIR] [--json]
gin routes dispatch --workflow-id ID --task-id ID [--escalate REASON] [--repository DIR] [--json]
```

Both actions always print JSON; `--json` is accepted and changes nothing.

When the assignment manifest is missing, `dispatch` exits 2 and its message names `gin routes resolve --workflow-id ID --tracks <file>`, which writes the manifest. A standalone bead needs this before dispatch.

`resolve` resolves execution routes for plan tracks. `FILE` is a JSON list of tracks, each `{"task_id", "provider_role", "model", "effort"}`, where `model` and `effort` come from the main harness's [catalog](config.md#models) and `effort` is left out or `null` when the catalog lists no efforts. Every track goes to the main harness at its model and effort. It prints `{"workflow_id", "main_harness", "routes", "diagnostics", "warnings", "manifest"}`. `warnings` names the strongest model when two or more tracks all route to the last model of a catalog with two or more models; the exit code does not change. On success, it writes the assignment manifest to `.agent-workflow/runtime/assignments/<workflow-id>.yaml`: per track, `requested` (role, model, effort), `resolved`, `fallback`, and `escalations`.

`resolve` writes nothing, lists every diagnostic, and exits 2 when the workflow id is unsafe or any track has one of these problems:

- an unknown role;
- a missing or duplicate `task_id`;
- a model or effort outside the catalog, or an effort for a catalog without efforts;
- a `reasoning` field and no `model`; `model` and `effort` replace `reasoning`.

`dispatch` prints the current route of one track from the manifest, `{"task_id", "provider", "model", "effort", "escalated"}`, and appends a `route.dispatched` event with that route to `.agent-workflow/runtime/events.jsonl` in the main checkout. `--escalate REASON` first moves the track one step up its provider's catalog: the next model at the same effort, or the next effort at the strongest model. It writes the new route and an `escalations` entry (`from`, `to`, `reason`) to the manifest. At the strongest model and highest effort it prints `{"status": "human_decision_required", ...}`, changes nothing, and exits 2.

Exit codes: 0 all routes resolved and manifest written, or a route printed; 2 unresolved tracks, a missing or invalid manifest, a track missing from it or without a resolved route, an invalid configuration, an unknown provider, or a manifest route outside its provider's catalog on `--escalate`, nothing left to escalate to, or invalid arguments.

## `gin paths`

```
gin paths [--json]
```

Prints the path of the directory holding `workflow_core` (`{"lib_dir": "..."}`) for external tools and extension launchers. It always prints JSON; `--json` changes nothing.

Exit codes: 0 ok.

## `gin version`

```
gin version [--repository PATH] [--format text|json] [--hook]
```

Compares the installed `gin` with the project's [`.ginrc`](config.md#ginrc), found as the refusal finds it. Text output prints `gin <installed>`. When there is a `.ginrc`, it adds `project: <pin> (<path>)` and `compatible: yes` or `no`. An invalid `.ginrc` shows `project: invalid (<path>)` and `compatible: no`. Then it prints `gin-qa <version>` when it finds the companion CLI on `PATH`. A companion that is missing or fails is left out.

`--format json` prints `{"installed", "required", "path", "status", "compatible", "companions"}`. `status` is `none` (no `.ginrc`), `compatible`, `older`, `newer_major`, or `invalid`. `compatible` is `true` for `none` and `compatible`, so it is `true` without a `.ginrc`. `companions` maps each CLI found to its version.

`--hook` is for session-start hooks. It prints nothing when the versions are compatible or there is no `.ginrc`. Otherwise it prints the refusal message without `error: `, followed by ` Tell the user before any other work.`, on one line. It runs no other program, loads no configuration, and prints nothing when `.ginrc` cannot be read.

Exit codes: 0 compatible or no `.ginrc`; 1 otherwise. `--hook` always exits 0.

## `gin goal`

```
gin goal --workflow-id ID [--repository PATH] [--lane NAME]
```

Prints a Claude Code `/goal` for the epic recorded by `orchestration-ready`. The goal lists the open tracks in dependency order, leaving out every track labelled `human-gate` and every open track that depends on one. The condition is checkable from durable state the agent shows with commands: those tracks are closed in Beads (`gin task show`), `gin state --workflow-id ID --format json` shows `implementation_complete` satisfied. When a track is left out, the `implementation_complete` clause is dropped, because that gate needs every track closed. With the review ledger on (`project.review_ledger`, default only in the `strict` preset), the condition adds that each track's `python3 review-ledger.py status --bead-id <id>` shows an approved state (`review-approved` or later) or the track is listed in `review_waivers`; with it off, that clause is left out, because no ledger or waiver exists to show. It has no turn limit. A standalone bead is its own single track. When no open track is left for the agent, it prints a `No goal:` line instead, which names the human-gate tracks when any wait.

In team mode the goal covers only the tracks assigned to you. `--lane NAME` picks one lane and also covers its unassigned tracks; outside team mode it exits 1 with `--lane needs team mode`. The condition then drops the `implementation_complete` clause and requires that `git status -sb` in each lane's worktree shows the branch is not ahead of `origin`. A track that depends on an open `external:` placeholder is left out, and the goal says `Do not start <beads>: they wait for another lane to merge.` Next to the sentence `Do not start <beads>: they need a human.`, two more `No goal:` lines exist: `No goal: <member> has no open track in epic <epic>.` (or `in lane <name> of epic <epic>`), and `No goal: every open track of epic <epic> assigned to <member> waits on a human or on another lane to merge: <beads>.` A lane bead is no track: when you have a lane bead to plan and no open track, it prints `No goal: lane <name> has no tracks yet; run /plan for it.` for each such lane.

Exit codes: 0 ok; 1 no epic recorded for the workflow, or the task backend is unavailable.

## `gin batch`

```
gin batch prepare --stage spec|plan (--suggest | ID...) [--skills DIR] [--json] [--repository PATH]
gin batch close --stage spec|plan (--results FILE | --epics ID...) [--json] [--repository PATH]
gin batch close --abandon ID... [--repository PATH]
gin batch page --close FILE [--summary FILE] [--translations FILE] --out FILE
gin batch answers --close FILE --db FILE
gin batch report [--json] [ID...] [--repository PATH]
```

`prepare` gives the step of each epic in one batch run, and the input of the `batch-draft` workflow for each epic to draft.
It reads the epics, their comments and labels, the event log, and the branches of the main checkout.
It writes no state file, only the input file of each epic to draft.

It first runs these checks, in this order, and stops at the first that fails:

| Case | Message | Exit |
|---|---|---|
| `artifacts.layout` is not `legacy` | `error: batch discuss supports the legacy layout only` | 1 |
| The task backend is not Beads | `error: batch discuss needs Beads` | 1 |
| Team mode is on | `error: batch discuss in team mode comes with part 2` | 1 |
| An id is unknown, not an epic, or neither `open` nor `in_progress` | `error: <id> is not an open epic` | 1 |

### Steps and specs

The step of an epic is the first row that applies:

| Step | When |
|---|---|
| `confirmed` | `requirement_confirmed` is recorded in the event log, under the epic id as workflow, or in the `gates` metadata of the epic |
| `spec_questions` | a `[gin question] spec-<n>:` comment has no newer `[gin answer] spec-<n>:` comment |
| `spec_redraft` | a `[gin correction] spec:` comment, or a `[gin answer] spec-<n>:` comment that is not the first option of its question, is newer than the draft time of the spec |
| `spec_review` | a spec names the epic |
| `no_spec` | none of the above |

The spec of an epic is a `.planning/specs/<date>-<topic>-design.md` file with the line `Epic: <id>`.
`prepare` looks for it in the working tree of the main checkout, then at the tip of each local `feat/*`, `spec/*`, and `plan/*` branch.
The same path on several branches is one spec.
It is read from `feat/<topic>`, `spec/<topic>`, or `plan/<topic>` when one of them holds it.
Otherwise it is read from the main checkout when the file is there, else from the first branch in name order that holds it.
Two different paths fail the epic with `two specs name <id>: <path>, <path>`.
The draft time is the committer date of the last commit that changed the spec on that branch, or on `HEAD` for the main checkout.
Without a draft time, every answer and correction counts as newer.

The topic of an epic is the `<topic>` of its spec's file name.
Without a spec, it is the first five words of the title, in lower case and joined by `-`.
A suffix `-2`, `-3`, and so on is added while a branch `feat/<topic>` or `spec/<topic>` exists, locally or on `origin`, that is not the branch of the epic's worktree.

### Suggestion

`--suggest` lists the epics to discuss and writes nothing: no lock, label, worktree, or comment.
It lists each epic that is `open` or `in_progress`, has no `requirement_confirmed`, and is not a container as [`gin schedule`](#gin-schedule) defines it.
Each of its dependencies must also be closed or have `requirement_confirmed`.
The dependencies are the Beads `blocks` dependencies and the ids on the `Depends on:` line of the epic's roadmap entry.
The roadmap entry is the `### ` block of `.planning/roadmap.md` that holds the line `Epic: <id>`.

Epics of an `active` milestone come first, then epics labelled `roadmap`, then the others.
Within each group they are sorted by priority, then id.
The text output prints `<epic>: <step> (<group>) <title>` per epic.
With `--json` it prints `stage` and `suggestions`, a list of objects with `epic`, `title`, `step`, and `group` (`active`, `roadmap`, or `other`).
The step is `failed` when the spec search fails, for example when two specs name the epic; `prepare` with the id gives the cause.

### A run with ids

With ids, each epic lands in exactly one list: `draft`, `pending`, `skipped`, or `failed`.
An epic is skipped in these cases, checked in this order:

| `reason` | Case | `next` |
|---|---|---|
| `held by another run` | the epic is labelled `batch:drafting` | `gin batch close --abandon <id> if that run stopped` |
| `too_large` | the epic is labelled `batch:too-large` | `/gin:discuss <id>` |
| `failed_twice` | two `[gin batch] spec: failed <cause>` comments came after the last `[gin batch] spec: evidence=` comment, or with none | `/gin:discuss <id>` |
| `spec confirmed` | the step is `confirmed` | `/gin:batch-plan <id>` |

An epic at `no_spec` or `spec_redraft` goes to `draft`.
An epic at `spec_questions` or `spec_review` goes to `pending`, with its open questions.
Both get the worktree `.planning/worktrees/<id>` on `feat/<topic>`.
An existing worktree on that branch is reused.
Otherwise the branch is checked out when it exists locally or on `origin`, else created from the default branch (`origin/HEAD`, else `main`).
So an epic without a spec gets a new branch unless its worktree exists, because its topic skips every existing branch.
Nothing is pushed.
A worktree on another branch fails the epic with `worktree .planning/worktrees/<id> is on <branch>, not feat/<topic>`.

`prepare` takes a lock on `.agent-workflow/runtime/batch.lock` and reads the labels and comments inside it.
It then writes the input file of each epic of `draft` and labels the epic `batch:drafting`.
The input file is `.agent-workflow/runtime/batch/<id>.<stage>.json` in the main checkout, with `rules` and `input`, the epic's `draft` item.
The workflow's agents read their rules and input from it, so the workflow input stays short.
When the lock stays held for 60 seconds, it exits 1 with `error: another batch prepare or close is running`.
An epic whose spec search, worktree, input file, or label fails goes to `failed` with its `cause`; `prepare` writes no comment.
An epic whose input file cannot be written gets no label.

Drafting needs `--skills DIR`, the plugin's `skills/` folder, from which `prepare` reads `roadmap/references/story-points.md`.
When the folder has no such file, it exits 2 with `error: --skills <dir> has no roadmap/references/story-points.md`.
Without `--skills`, an epic to draft makes it exit 2 with `error: drafting needs --skills DIR`.
Neither error writes a label or a worktree.

`--json` prints one object:

| Key | Value |
|---|---|
| `stage` | `spec` or `plan` |
| `results_file` | `.agent-workflow/runtime/batch/<stage>.results.json`, relative to the main checkout |
| `in_session` | why the drafts run in the session, else `null`: the main harness is not `claude`, or Claude Code workflows are disabled as [`gin execute`](#gin-execute) describes |
| `rules` | `drafter` and `checker`, the texts of `templates/batch/spec-drafter.md` (`plan-drafter.md` for the plan stage) and `templates/batch/checker.md` of the plugin |
| `draft` | the epics to draft |
| `pending` | each epic with `epic`, `title`, `step`, `branch`, `worktree`, `file`, and `questions`, each with `key`, `text`, `options`, and `rejected` |
| `skipped` | each epic with `epic`, `reason`, and `next` |
| `failed` | each epic with `epic` and `cause` |
| `warnings` | a list of strings |
| `args` | the input of the `batch-draft` workflow: `stage`; `draft`, each draft item's `epic`, `worktree`, `drafter`, and `checker`, with `input_file`, the absolute path of its input file; and `pending`, the ids of the `pending` epics |

Each `draft` item of the spec stage holds these keys:

| Key | Value |
|---|---|
| `epic`, `title`, `text` | the epic, its title, and its description |
| `roadmap_entry` | the roadmap entry of the epic, or `null` |
| `comments` | every comment except `[gin batch]`, `[gin correction]`, `[gin learn]`, and the `spec-<n>` and `plan-<n>` questions and answers |
| `answers`, `corrections` | each `key`, `question`, and `answer` of a `spec-<n>` answer, and the text of each `spec` correction |
| `step`, `topic`, `branch`, `worktree` | the step, the topic, `feat/<topic>`, and the absolute path of the worktree |
| `file`, `output` | the spec path relative to the worktree, or `null`; and `.planning/specs/<today>-<topic>-design.md` |
| `templates` | the texts of the `design-spec.md` and `user-story.md` templates, a project override in `.agent-workflow/templates/` first |
| `points_guide` | the text of `story-points.md` |
| `next_question`, `max_questions` | the highest `spec-<n>` question number plus 1 (1 when none), and `clarify.max_questions` (default 8) |
| `technical` | `true` |
| `check` | `gin specs lint --spec <file or output>` |
| `drafter`, `checker` | the `model` and `effort` of each agent |

The drafter gets the strongest model of the main harness's catalog, with effort `high` when the catalog lists it.
The checker gets the weakest model, with effort `low` when the catalog lists it.
A harness without a catalog gives both a `null` model and effort.

Without `--json`, it prints one line per epic.
That line is `<epic>: <step>` for `draft` and `pending`, `<epic>: <reason>; <next>` for `skipped`, and `<epic>: failed <cause>` for `failed`.

Exit codes: 0 ok, also when epics are skipped or failed.
It exits 1 for a failed check, the lock, or a failed read of the tracker, event log, branches, roadmap, rule texts, or templates.
It exits 2 for a usage error, a `--skills` error, or an invalid configuration.

### Closing a run

`close --results FILE` reads the summary the `batch-draft` workflow wrote, and writes the comments of each epic in it.
The summary is checked against its schema first.
An invalid summary, or one whose `stage` differs from `--stage`, exits 2 and changes nothing.
The checks of `prepare` run next, then every epic of the summary and its `pending` list must be an open epic, else it exits 1 with `error: <id> is not an open epic`.
`close` takes the same lock as `prepare`.

For each epic of the summary, in order:

| Case | Comments written |
|---|---|
| `state` is `failed` | `[gin batch] spec: failed <cause>` |
| A commit is not on the branch of the epic's worktree | `[gin batch] spec: failed commit <sha> is not on <branch>` |
| The spec fails `gin specs lint` | `[gin batch] spec: failed spec lint: <first error>` |
| More than `clarify.max_questions` questions have class `asked` | `[gin batch] spec: too large, split`, and the epic gets the label `batch:too-large`; no question comment |
| Otherwise | one `[gin question] spec-<n>: <text> \| <option> \| ...` per `asked` question whose `tq` is `null`, then `[gin batch] spec: evidence=<n> assumed=<n> asked=<n> citations_rejected=<n>` |

The number `<n>` runs on from the highest `spec-<n>` question of the epic, answered or not.
A question whose citation the checker rejected gets the text ` (citation rejected)` after its question.
In the measurement, `evidence` counts the claims the drafter made, so it includes the rejected ones, and `asked` includes them too.
Every epic of the summary loses the label `batch:drafting`, failed or not.

`--epics ID...` writes nothing and takes no lock.
It prints the same view for those epics, which the skill uses when `prepare` returned no `draft` entries.

### What close prints

After it writes, `close` derives the step of each epic of the summary, its `pending` list, and `--epics` again from fresh reads.
When any is at `spec_questions`, it prints the question list.
Each epic is a heading line, and each question is `<epic>-<n>: <text>` followed by its options, numbered, with the first marked `(recommended)`.
Otherwise it prints the review table, a row per epic at `spec_review`:

| Column | Value |
|---|---|
| File | the spec path relative to the epic's worktree |
| Summary | the first three non-empty lines of `## Goal and scope`, each cut at 160 characters |
| Assumptions, Citations | `assumed`, and `evidence` minus `citations_rejected`, from the latest `[gin batch] spec: evidence=` comment; `-` without one |

Epics that failed or are too large are printed last, as `<epic>: failed <cause>` and `<epic>: too large, split`.
With `--json`, `close` prints `stage`, `view` (`questions` or `review`), `questions` (`epic`, `key`, `text`, `options`, `rejected`), `review` (`epic`, `step`, `file`, `summary`, `assumptions`, `citations`), `failed` (`epic`, `cause`), and `too_large` (epic ids).

### Stage plan

`--stage plan` drafts the plans of epics with a confirmed spec.
The checks and the lock are the same as for `--stage spec`, and so are the `held by another run`, `too_large`, and `failed_twice` skips, with `[gin batch] plan:` comments and `/gin:plan <id>` as the next step.
An epic without `requirement_confirmed` is skipped with `spec not confirmed` and the next step `/gin:batch-discuss <id>`.

The plan of an epic is a `.planning/plans/<date>-<topic>.md` file with the line `Epic: <id>`, found the same way as the spec.
The topic is the one of the spec, and the worktree and branch are the same.
An epic without a spec fails with `no spec names <id>`.
The open technical questions are the `- TQ-<n>:` lines of the spec that have no `Decision:` line, read from the epic's worktree when it holds the spec.

The step of an epic is the first row that applies:

| Step | When |
|---|---|
| `orchestrated` | `orchestration_ready` is recorded |
| `orchestrate_pending` | `plan_approved` is recorded |
| `plan_questions` | a `[gin question] plan-<n>:` comment has no answer, or an open technical question exists |
| `plan_redraft` | a `[gin correction] plan:` comment, or a `[gin answer] plan-<n>:` comment that is not the first option of its question, is newer than the draft time of the plan |
| `plan_review` | a plan names the epic |
| `plan_draft` | every dependency is closed |
| `plan_waiting` | a dependency is not closed |

`plan_draft` and `plan_redraft` go to `draft`.
`plan_questions`, `plan_review`, and `orchestrate_pending` go to `pending`, and the open technical questions are listed in `questions` with the key `TQ-<n>` and no options.
`orchestrated` and `plan_waiting` go to `skipped`: the reasons are `plan orchestrated` (next `/gin:execute <id>`) and `waiting on <ids>` (next `/gin:batch-plan <id>`).

`--suggest` lists each epic that is `open` or `in_progress`, has `requirement_confirmed`, and has no `orchestration_ready`, at any step.
The order is the one of the spec stage.
With `--json`, each item also has `waiting_on`, the open dependencies, and `selectable`, which is `false` at `plan_waiting`.

A draft item differs from the spec stage:

| Key | Value |
|---|---|
| `file`, `output` | the plan path relative to the worktree, or `null`; and `.planning/plans/<today>-<topic>.md` |
| `spec` | the spec path relative to the worktree |
| `templates` | `plan-schema.md`, the text of `plan/plan-schema.md` from `--skills DIR` |
| `catalog` | `models` and `efforts` of the main harness's catalog |
| `check` | `gin orchestrate --plan <file or output> --workflow-id <id> --check --repository <worktree>` |

A plan item has no `points_guide` and no `technical` key, and its `answers` and `corrections` come from `plan-<n>` and `plan` comments.
The error for a `--skills` folder without the schema is `error: --skills <dir> has no plan/plan-schema.md`.

For each epic with a confirmed spec in the run, `warnings` gets `<id>: the spec of <dependency> changed after <id> was confirmed` when the commit date of the dependency's spec is later than the epic's latest `requirement.confirmed` event.
Nothing is reopened.
This holds for `--stage spec` too.

`close --stage plan` runs `gin orchestrate --check` on the reported plan instead of spec lint.
A failed check writes `[gin batch] plan: failed orchestrate --check: <first diagnostic>`.
A question with `tq` set gets no comment.
The question list adds each open technical question as `<epic>-TQ<n>: <text>`.
The review table has the extra column `Approvals`, the names of the `- Approval needed: <name>` lines under `## Notes` of the plan, among `production-impacting parallel work`, `change of execution strategy`, and `skip worktrees`.
Its Summary column reads `## Objective`.
With `--json`, each `review` item also has `approvals`, a list.

### Abandoning a held epic

`close --abandon ID...` removes the label `batch:drafting` from each epic that has it, under the same lock, and changes nothing else.
It prints `<id>: abandoned` or `<id>: not held` per epic, and exits 1 with `error: <id> is not a bead` for an unknown id.
It needs no `--stage`.

### Answers page

`page` renders the question list of a `close --json` result as one HTML page, from the plugin template `templates/batch/answers-page.html`.
The batch skills publish it as a claude-artifacts page when the session has those tools.
It reads no repository and writes only `--out`, creating its parent folders, then prints its path.

The page has one card per question, grouped by epic, with the options as radio buttons, the first checked and marked `recommended`.
Each card also has a free-text answer and a box to ask Claude about the question.
A question whose text ends in ` (citation rejected)` shows it as a mark instead.
A technical question has no options, only the free text.
The question id is `<epic>-<n>`, or `<epic>-TQ<n>`, as in the question list.

`--summary FILE` takes the summary of the run, the `results_file` that `close --results` read, and adds what the drafter wrote.
Each card shows the drafter's `answer` and `citation` when either is set.
Each epic shows its `assumed` items, with their answer and citation, in a collapsed list.
Only epics of the summary with state `drafted` count.
Their `asked` questions without `tq` map in order onto the epic's `<stage>-<n>` questions, the order in which `close` numbered them.
A question with `tq` maps onto the `TQ-<n>` question it names, when the page has it.

`--translations FILE` adds an English and Vietnamese switch.
The file is `{"questions": {"<question id>": {"text": "...", "options": [...], "answer": "..."}}, "assumed": {"<epic>": [{"text": "...", "answer": "..."}, ...]}}`.
Every key but `questions` may be left out.
`options` must list one text per option, and `assumed` one item per assumed item of the epic, in order.
An `answer` needs a drafter answer on the page to translate.
The texts are embedded in a JSON script with each `<` written as `\u003c`, and every value is set as text, never as markup.

The page saves through the claude-artifacts database:

| Document | Value |
|---|---|
| `answers/<question id>` | `choice`, the option index or `-1` for the free text; `text`; and `at` |
| `asks/<question id>` | `text` and `at`; Claude adds `reply`, which the page shows under the question |
| `meta/status` | `done`, `at`, and `chosen`, the number of answered questions, when the user presses `I am done` |

`answers` reads the documents back as the reply lines of the question list.
`--db FILE` holds `{"answers": [{"id": "<question id>", "data": {...}}, ...]}`; other keys, such as `asks`, are not read.
It prints `<question id>: <answer>` per answered question, in the order of the question list.
A choice prints the full text of the option at that index; `-1` prints the free text with its whitespace joined into single spaces.
A free text that is empty prints no line, so the question takes its recommended option.

Both commands exit 2 with `error: <cause>` for invalid input:

- a file that cannot be read or parsed
- a close result without stage `spec` or `plan`, or without questions
- a summary that fails its schema or is of another stage, or one whose asked questions without `tq` for an epic differ in number from that epic's `<stage>-<n>` questions on the page, when it has any
- a translation of an unknown question or epic, with the wrong number of options or items, or of an answer the page does not show
- a `--db` file without an `answers` list
- an answer to an unknown question, a second answer to one question, or a choice that is neither `-1` nor an option index

`page` exits 1 when the template cannot be read or `--out` cannot be written.

### Report

`report` sums the `[gin batch]` measurement and review comments, per epic and stage, per stage, and in total.
Without ids it sums every epic, open or closed, with such a comment, and reads only the epics that have comments: `close` and the batch skills write these comments on epics only.
Each sum holds `evidence`, `assumed`, `asked`, `citations_rejected`, `corrected`, `answers_changed`, and `runs`, the number of comments summed.
The text output is one table; with `--json` it prints `epics`, `stages`, and `total`.
It runs the same checks as `prepare` and exits 1 with `error: <id> is not a bead` for an unknown id.

`close` and `report` exit 0 when epics fail, and 1 for a failed check, an unknown id, a held lock, or a failed read of the tracker.
`close` exits 2 for an invalid or unreadable summary or a usage error.

## `gin schedule`

```
gin schedule list [--format text|json] [--repository PATH]
gin schedule add ID... [--repository PATH]
gin schedule remove ID... [--repository PATH]
gin schedule block ID --cause TEXT [--repository PATH]
gin schedule show [--format text|json] [--repository PATH]
gin schedule goal [--repository PATH]
gin schedule tick [--permissions auto|allowlist] [--repository PATH]
gin schedule install [--every MINUTES] [--permissions auto|allowlist] [--remove] [--repository PATH]
gin schedule status [--format text|json] [--repository PATH]
```

Sorts the open work of a repository into what an agent can finish alone and what needs you, queues the first kind, and prints one Claude Code `/goal` that resumes the run. The schedule needs Beads, because the queue is two labels: with another task backend every subcommand exits 1 with `error: the schedule needs Beads`. It runs only on Claude Code.

An item is an epic, or a standalone bead: a bead with a description or acceptance criteria that is not an epic and is not labelled `roadmap` or `prep`, and that has no parent or a parent that is a container. A container is an epic that only groups beads: it has at least one child, no `roadmap`, `kind:*`, or `workflow:*` label, none of `requirement_confirmed`, `plan_approved`, and `orchestration_ready` recorded (in the event log or the `gates` metadata of its bead), and no child that is a track (a `track:` or `lane:` label, or a `Plan: <path>, Track <N>` line). In team mode a bead assigned to another member is in no group. `list` puts each open item in the first group that fits:

1. `blocked`: labelled `schedule:blocked`.
2. `queued`: labelled `schedule:queued`.
3. `needs_you`: an epic missing a gate (`needs a spec`, `needs a plan`, `needs orchestration`), with a track that needs you or a team lane problem, or with every track closed; or a bead with an unanswered `[gin question]`. A bead labelled `human-gate` is also here, with reason `human_gate`. Each item carries the command that resumes it in `next`.
4. `unattended`: an orchestrated epic with at least one track `gin execute prepare` would take, or a ready bead.
5. `waiting`: everything else, such as an epic whose tracks wait on open beads, a child that waits on the blockers of its parent, or a container with open children, with reason `groups <N> open bead(s): queue them, not the epic`: queue its children, not the epic.

Text output prints one heading per non-empty group (`Unattended`, `Needs you`, `Waiting`, `Queued`, `Blocked`) and one line per item with its id, kind, title, and reason, followed by ` → <next>` when set. With `--format json`, `list` prints an object with the keys `unattended`, `needs_you`, `waiting`, `queued`, and `blocked`. Each item has `id`, `title`, `kind` (`epic` or `bead`), `workflow_id`, `priority`, `reason`, `next`, and `tracks`. New keys may be added; none is removed.

`add` queues each id: it sets `schedule:queued` and clears `schedule:blocked`. In team mode it also claims a standalone bead that nobody holds. It accepts an `unattended` item, or a `blocked` item that is runnable again, and prints `queued <id>`. It prints `refused <id>: <reason>` for any other id and exits 1. For a bead that is not an item the reason is the first that fits: `labelled prep` or `labelled roadmap`; `child of <parent>, which is not an epic`; `child of <epic>, which is closed; run /gin:execute <id>`; for a child of an orchestrated epic, `child of <epic>: queue the epic` (a track) or `child of <epic>, but not in its plan; run /gin:execute <id>`; `child of <epic>, which needs <command>` (`/gin:discuss <epic>`, `/gin:plan`, or `/gin:orchestrate`); `has no description or acceptance criteria` when it refused any; the accepted ids stay queued. `remove` clears both labels. `block` swaps `schedule:queued` for `schedule:blocked` and appends `schedule blocked: <cause>` to the bead notes, without a comment; for an id that is not queued it exits 1 with `error: <id> is not queued`. A scheduled run uses `block` for work that needs you.

`show` reads the queue and changes nothing. It prints `Order` (the items to run, dependencies first, then started items, then priority), `Finished`, `Waiting` (on a bead that will not run first), and `Stale`. An item that no longer qualifies is stale, such as a queued child whose epic is no longer a container: it is never run, and each one also prints `warning: <id> no longer qualifies: <reason>` on stderr. With `--format json` it prints an object with the keys `order`, `finished`, `waiting`, and `stale`, each a list of items as above.

`goal` prints the `/goal` text alone. With a non-empty order it reads: `/goal` `gin schedule show --format json` shows an empty `order`, to work through that order one item at a time, each with `/gin:execute --scheduled <workflow_id>`, and then it names each `<workflow_id> (<id>)`. It adds that an item blocked with `gin schedule block` counts as handled. With nothing to run it prints `No goal: the schedule is empty.`, or `No goal: nothing in the schedule can run:` and each waiting, stale, or blocked item with its reason. The run stops at the weekly limit, after three automatic continuations, or when the terminal closes. Labels and bead states persist, and `gin schedule goal` resumes.

`/gin:execute --scheduled <workflow_id>` runs one queued item without asking: when the item needs you, it runs `gin schedule block` and moves on. The skill `/gin:schedule` queues the items, prints the `/goal` as a resume line, and then runs each item in the same session with this command until `order` is empty; paste the `/goal` only after the session stops.

`tick` runs the queue with no session open, one decision per call, for a timer to call. It works in the main checkout. Unless it exits with an error, its last stdout line is the first of these that applies: `skipped: a run is in progress` when another tick of the same repository holds the run lock (it never waits for it; ticks of different repositories run at the same time); `waiting: usage limit until <ISO 8601 UTC time>` while a recorded usage limit has not reset, without reading the tracker or starting a process; `idle: nothing to run` when `order` is empty; else one step for the first item of `order`, then `step <id>: <outcome> (log <path>)`. Before `idle` or the step, it takes each `finished` item of `show` out of the queue and prints `removed <id>` for it. An epic whose track selection ends in an error, such as a failed tracker read, stays in the queue when it has an open child without the `prep` label. For such an epic the tick prints `warning: <id> stays queued: <error>` on stderr and starts no step. A step is one `claude -p "/gin:execute --scheduled <workflow_id>" --output-format stream-json --verbose --settings '{"autoContinueAtUsageLimit": false}'` process (the item id when the item has no workflow), run from the main checkout with no standard input. The step does not get the variables `CLAUDECODE`, `CLAUDE_CODE_MESSAGING_SOCKET`, `CLAUDE_CODE_MESSAGING_TOKEN`, and `CLAUDE_CODE_BRIDGE_SESSION_ID` of a parent session. `--permissions auto` (the default) adds `--permission-mode auto --permission-prompts none`; `--permissions allowlist` adds `--permission-mode dontAsk --permission-prompts none`, so only the allow rules of your settings apply (a `gin:run-tracks` launch needs `Workflow(gin:run-tracks)` among them). It never passes `bypassPermissions`, `--model`, or `--effort`. When the item left `order`, the outcome is `finished` if it has no `schedule:blocked` label and its bead is closed or is an epic with no open track. A finished item that the step itself removed from the queue is still `finished`. If the tracks of an epic cannot be read, an open child without the `prep` label keeps it from being `finished`. Any other item that left `order` is `blocked`. For an item still in `order`, the outcome is `usage_limit` when the step's stream reported a usage-limit stop, and otherwise `failed` (a non-zero or zero exit, a crash, or the 4-hour step timeout, which ends the step and, on POSIX, its process group). At a usage limit the tick records the reset time of the stream, or now plus 60 minutes when the stream has none, and the step's session; the first tick after the reset resumes that session with `--resume <session_id>` and the prompt `Continue /gin:execute --scheduled <workflow_id> from where it stopped.`, and starts a fresh step instead when the session is unknown, the item is no longer first, or the resumed step ends before any assistant turn. Two `failed` steps of one item run `gin schedule block <id> --cause "runner: <detail>; see <log>"`, which prints `blocked <id>` before the `step` line. The lock is `.agent-workflow/runtime/schedule/run.lock` of the main checkout, held until the tick returns. On POSIX, SIGINT, SIGTERM, or SIGHUP during a step stops the step's process group before the lock is freed and leaves `state.json` unwritten, so the next tick runs the item again. The exit status after SIGTERM or SIGHUP is 128 plus the signal number, and SIGINT ends the tick with a `KeyboardInterrupt`. The state is `.agent-workflow/runtime/schedule/state.json` (`resets_at`, `resets_source` `stream` or `fallback`, `resume`, `failures` per item, and `last_step`); an unreadable state file prints `warning: runner state unreadable, starting empty: <path>` on stderr and is replaced. Each step writes `.agent-workflow/runtime/schedule/logs/<UTC yyyymmddTHHMMSSZ>-<id>.log`: the command with the prompt shown as `<prompt>`, the stream-json lines, and stderr under a `# stderr` line; the tick keeps the 50 newest logs.

`install` sets up the timer that calls `tick`, for the main checkout. The unit name is `gin-schedule-<name>-<hash>`: `<name>` is the folder name of the main checkout with each character outside `[A-Za-z0-9_-]` replaced by `-`, `<hash>` the first 8 hex digits of the `sha256` of its absolute path. On Linux with a systemd user manager (`systemctl --user show-environment` exits 0) it writes `<name>.service` (`Type=oneshot`, so only the tick's own 4-hour limit applies) and `<name>.timer` under `~/.config/systemd/user/`, runs `systemctl --user daemon-reload` and `systemctl --user enable --now <name>.timer`, and prints `installed <name>.timer: every <N> minutes`. The service runs the absolute `gin` found on `PATH` and sets `PATH` to the value it had at install time, so `claude` and `bd` are found; a `gin` not on `PATH` exits 1 with `error: gin not found on PATH`. The timer uses `OnUnitInactiveSec`, which counts from the end of the last tick, so ticks never overlap. `--every` is an integer from 5 up (default 15; a smaller value exits 2) and `--permissions` defaults to `auto`. A second install overwrites both files; a failing `systemctl` call exits 1 with its stderr. Unless `loginctl show-user <user> -p Linger --value` prints `yes`, it adds `note: the timer runs only while you are logged in; run loginctl enable-linger <user> to keep it running`. Without a systemd user manager it writes nothing and prints `manual: add this line with crontab -e:` and a `*/<N> * * * *` crontab line (macOS and Linux), or `manual: run in a terminal:` and a `schtasks /Create /SC MINUTE ...` line (Windows), and exits 0. `--remove` runs `systemctl --user disable --now <name>.timer` (a failure is ignored), deletes both files, runs `daemon-reload`, and prints `removed <name>.timer`; without systemd it prints the crontab line to delete or `schtasks /Delete /TN <name> /F`.

`status` reads the runner and changes nothing, not even an unreadable state file. With `--format json` it prints an object with exactly the keys `timer` (`{"unit": "<name>.timer", "every_minutes": N}` read from the installed timer file, else `null`), `running` (whether a tick holds the run lock), `resets_at`, `resets_source`, and `last_step` (the runner state, unchanged). Keys may be added; none is removed. Text prints one line each: `timer: <unit> every <N> minutes` or `timer: none`; `running: yes` or `no`; `usage limit: until <time> (<source>)` or `usage limit: none`; `last step: <item> <outcome> (<started>, log <path>)` or `last step: none`. Both subcommands need Beads like the others but never call the tracker.

Exit codes: 0 ok, including every line of `tick` and a failed or blocked step; 1 a refused id, an unqueued id for `block`, an unknown id, an unavailable task backend, a failed comment read, a backend other than Beads, `claude not found` for `tick`, or, for `install`, `gin not found on PATH` or a failing `systemctl` call (`--remove` ignores a failing `disable`); 2 usage. When the tracker reads take longer than 5 seconds, every subcommand prints `gin schedule: still reading the tracker` once on stderr.

## `gin execute`

```
gin execute prepare --workflow-id ID [--json] [--lane NAME] [--repository PATH]
gin execute close --workflow-id ID --results FILE [--json] [--repository PATH]
```

`prepare` selects the tracks of the epic recorded by `orchestration-ready` that one Claude Code workflow run can finish, and claims them.
It reads the epic only from that event, so a missing epic also means the `orchestration_ready` gate is not met.

Before it writes anything, it checks whether the run stays in the session.
It then prints `in_session` with a `reason` and changes nothing.
That happens when the main harness is not `claude` or when `project.review_ledger` is true.
It also happens when `CLAUDE_CODE_DISABLE_WORKFLOWS` is set to a value other than empty or `0`.
The last case is `"disableWorkflows": true` in one of three files.
These are `settings.json` under `$CLAUDE_CONFIG_DIR` (default `~/.claude`), and `.claude/settings.json` and `.claude/settings.local.json` of the main checkout.
A settings file that cannot be read is skipped.
A standalone bead, recorded as its own epic, also runs in the session, with the reason `a standalone bead runs in the session`.

A track is a candidate when it is `in_progress`, or when it is open and every bead that blocks it is closed.
Prep beads, lane beads, and `external:` placeholders are never tracks.
An open child of the epic without a `Plan: <path>, Track <N>` line, such as a bug logged under the epic, is not a track either: it goes to `left`.
The selected tracks come in dependency order.
Each open track that is not selected goes to `left` with a `reason` and a `next` step:

| `reason` | Why the track is left | `next` |
|---|---|---|
| `not_in_plan` | the child has no `Plan: <path>, Track <N>` line and is not a lane bead | `/gin:execute <id>` |
| `human_gate` | it is labelled `human-gate` | `/gin:execute <id>` |
| `depends_on_human_gate` | it depends on such a track | `/gin:execute <id>` |
| `open_dependency` | a bead that blocks it is still open, or the track is neither `open` nor `in_progress` | `runs after <ids>` with the open blockers; `/gin:execute <id>` when none is open |
| `question` | its latest `[gin question] <id>:` epic comment has no newer `[gin answer] <id>:` comment | `answer with gin task comment <epic> "[gin answer] <id>: ..."` |
| `review_cap` | its next review cycle would pass `routing.review.max_cycles` | `/gin:execute <id>` |
| `failed`, `blocked`, `changes_requested` | its latest `execute.held` event in the workflow names that state | `/gin:execute <id>` |

The review cycles of a track are its `review.completed` events since its last review with both verdicts `approved`.

For each selected track, `prepare` dispatches the route from the assignment manifest, as `gin routes dispatch` does, so a `route.dispatched` event is appended.
On a track's first selection in the workflow, `prepare` also appends an `execute.started` event with the track's worktree `HEAD` as `base`.
It then claims each selected track that is `open` with `gin task update <id> --claim`.
A selected `in_progress` track is not claimed again.
A track works in its worktree at `.planning/worktrees/<id>` when that exists.
Otherwise it works in the checkout `prepare` runs in, which must not be on `main`, `master`, or the workspace entry's `default_branch`.

The review mode is chosen before any diff exists, from the track's planned files.
It is `self_check` with reason `project` when `project.review` is `self_check`.
It is `self_check` with reason `route` when the developer route is the first catalog model at `low` effort.
It is `self_check` with reason `docs_only` when every planned file is documentation.
Otherwise it is `independent`.
The reviewer route is the route `gin reviewer` gives for the planned files.
For a `self_check` track it is computed as if one non-docs file changed, so a low model is raised to the next one.

In team mode `prepare` runs one lane of the member whose git `user.email` is in `team.members`.
When the epic has an open track, a git `user.email` outside `team.members` exits 1.
The lane is `--lane NAME`, else the one lane of the epic in which the member holds an unexpired claim on an open track.
Without such a lane it exits 1 with `no claimed lane in epic <epic>: run gin team ready, then gin team claim <bead>` and writes nothing.
With two or more such lanes it exits 2 and names them and `--lane`.
It first closes the `external:` placeholders whose lane or track merged, as `gin team deps` does.
A host that cannot be asked is a warning in `reason`.
So is a note of the claim about the lane branch, such as commits made after its merged pull request.
The candidates are the lane's tracks that `gin team ready` lists for the member, and the lane's `in_progress` tracks the member holds.
A track behind an open `external:` placeholder is left with `open_dependency`.
Each selected track is claimed as `gin team claim <id>` claims it, which renews the lane's lease and gives the lane worktree and branch.
A refused claim exits 1.
When `gin team deps --bead <id>` would report a missing merge for a track, the track is left with `open_dependency` and that reason as `next`.
Every selected track is reviewed `independent` with reason `null`, and `parallel` is `false`, because the tracks of a lane share one worktree.

`--json` prints one object, and with `status: ready` the same object is written to `run_file` in the main checkout.
The `text` of each track is also written to `.agent-workflow/runtime/execute/<track id>.md` there, which the workflow's agents read.
`prepare` then removes a `results_file` left from an earlier run.

| Key | Value |
|---|---|
| `status` | `ready`, `nothing_ready`, or `in_session` |
| `reason` | why, for `nothing_ready` and `in_session`; in team mode also the warnings about the host and the lane branch; else `null` |
| `workflow_id`, `epic` | the workflow and its epic |
| `parallel` | `true` only when the plan sets `workers.mode: parallel`, team mode is off, and every selected track has a worktree of its own |
| `team` | in team mode `member`, `lane`, `branch`, and `worktree` of the lane run; else `null` |
| `run_file`, `results_file` | `.agent-workflow/runtime/execute/<id>.run.json` and `.results.json`, relative to the main checkout |
| `tracks` | the selected tracks |
| `left` | the open tracks not selected, each with `id`, `title`, `reason`, and `next` |
| `args` | with `status: ready`, the input of the `run-tracks` workflow: `workflow_id`, `epic`, `parallel`, and `tracks`, each track without `text` and with `text_file`, the absolute path of its text file; else `null` |

Each `tracks` item holds these keys:

| Key | Value |
|---|---|
| `id`, `number`, `title` | the bead, its track number in the plan, and its title |
| `plan`, `text` | the plan path of the bead's `Plan:` line, and the track's section of that plan |
| `files`, `reads`, `provider_role` | the track's `Files:` paths, its `Reads:` paths in a workspace (else `[]`), and its provider role |
| `worktree`, `branch` | the absolute path the agents work in, and its branch |
| `developer` | `model` (`null` for a `provider_default` route), `effort`, and `actor` `developer:claude:<id>` |
| `review` | `mode`, `reason` (`docs_only`, `route`, `project`, or `null`), `model`, `effort`, `actor` `reviewer:claude:session-<8 hex>`, the next `cycle`, and `base`, the commit the track's first selection started from (`null` on that first selection) |
| `max_cycles` | `routing.review.max_cycles` |
| `validation`, `run_at` | the `verify.checks` commands when `run_at` is `track`, else `[]`, and `run_at` |
| `answers` | each `question` and `answer` from the epic comments of the track; `[]` on the markdown backend |

With nothing to select, `status` is `nothing_ready` and `tracks` is `[]`.
The `reason` is then `every track of epic <epic> is closed`, `open tracks wait on dependencies`, or `only tracks that need a person are left`.
Without `--json`, it prints one line per selected track and per left track, and with `status: ready` a line with a `reason` that is not `null`.

Exit codes: 0 with any of the three statuses; 1 when no epic is recorded, the tracker is unavailable, or the event log cannot be read; 1 also when a track's plan cannot be read or has no `Track <N>`, a claim is refused, a track without a worktree has no feature branch, a track's worktree `HEAD` cannot be read, or `run_file` or a text file cannot be written; 2 for a usage error, an unsafe workflow id, an invalid configuration, `--lane` outside team mode, or a selected track with no route in the manifest.
In team mode it also exits 1 when git `user.email` is not in `team.members` or the member has no claimed lane.
It exits 2 when the member holds two claimed lanes without `--lane`, or when `--lane` names a lane with no open track.

### `gin execute close`

`close` reads the summary that one workflow run returned, in `--results` (the `results_file` of `prepare`), and handles each track as its state requires.
It reads the branch, worktree, planned files, and review reason of each track from `run_file`, because the summary carries no path.
A relative `--results` path is read from the current folder when the file is there, else from the main checkout.
Before it writes anything, it reads the summary, `run_file`, the event log, and the tracker.
The summary must match the output schema of the execute workflow, name this workflow and its epic, and name each track once.
Each track must be in `run_file`.

A bead that is already closed is reported as `already_closed` and skipped before any check, so a second call with the same summary writes nothing.
For every other track the state decides:

| State | What `close` does |
|---|---|
| `approved` | closes the bead when both checks below hold, else refuses |
| `needs_clarification` | posts `[gin question] <id>: <question>` on the epic, unless the same question is still open; the bead stays `in_progress` |
| `changes_requested`, `failed`, `blocked` | the bead stays `in_progress`; `detail` is `review cycle cap reached: <finding ids>`, the summary's `cause`, or its `blocker` |

On the markdown backend a question is not posted as a comment.
It is returned in `detail` and printed in the text output.

An `approved` track is closed only when both checks hold.
The first check is git, in the repository of the track's worktree.
Each commit the summary lists must be an ancestor of the track's branch, else the refusal is `commit <sha> is not on <branch>`.
The summary may list no commit.
`close` also reads the commits from git: those after the commit where `prepare` started the track, up to the `head` of the review event.
Tracks that share a worktree share a start, so the range begins after the latest review `head` of another track, or commit that another summary entry lists, inside it.
The track needs at least one commit, listed or read, else the refusal is `no commit since its review base <sha>`.
The second check is the review.
The latest `review.completed` event of the workflow for this track with `scope: track` must have `spec` and `code` both `approved`.
Each listed commit must be an ancestor of, or equal to, the `head` of that event.
In the track's own worktree, a commit on the branch after that `head` is refused too.
When the event is a `self_check` and the track's `review.reason` in `run_file` is `docs_only`, every file of the listed and the read commits must also be documentation.
The refusal is `no approved review recorded`, `commit <sha> is newer than the approved review`, or `self check recorded on a diff with non-docs files`.

A refused track stays `in_progress`, and the other tracks of the summary are still handled.
The bead is closed as `gin task close` closes it, so the review ledger guard applies; a guard refusal is a refusal of the track.
The close reason is `commits <sha, ...>; tests <n> passed: <commands>; spec approved, code approved; cycle <n>; reviewer <actor>`.
The commits are the listed ones and those read from git.
The cycle and the actor come from the review event, not from the summary, and a self check has `self_check` in place of the actor.

For a track in `changes_requested`, `failed`, or `blocked`, `close` appends one `execute.held` event with the payload `task_id`, `state`, and `cause`, and the `idempotency_key` `<id>:<state>:<cause>`.
The next `prepare` leaves that track out with the reason of its state, so the same hold is never recorded twice.

Each `learn` entry of every open track is posted on the epic as `[gin learn] execute <id>: <fact>. Evidence: <evidence>`.
An entry without a `fact` is not posted, and a text already on the epic is not posted again.
A comment that cannot be posted, and any entry on the markdown backend, is a warning at the end of `detail`.

In team mode, when this call closed at least one bead, `push` holds the lane's `worktree` and `branch` and the `command` `git -C <worktree> push -u origin <branch>`.
`close` itself pushes nothing and opens no pull request.
With `team.beads_sync` set, it then shares the beads as `gin team sync` does.
A failed sync is put in `warning` with `run gin team sync`, and `close` still prints the result, `push` included, and exits 1.

`--json` prints one object.

| Key | Value |
|---|---|
| `status` | `ok`, or `refused` when at least one `approved` track was refused |
| `workflow_id`, `epic` | the workflow and its epic |
| `tracks` | one item per track of the summary, with `id`, `state`, `action`, and `detail` |
| `push` | in team mode the push of the lane branch when this call closed at least one bead; else `null` |
| `warning` | in team mode why the beads were closed but not shared; else `null` |
| `next` | `gin execute prepare --workflow-id <id> --json` when this call closed at least one bead, else `none` |

`action` is `closed`, `already_closed`, `question_posted`, `left_in_progress`, or `refused`.
Without `--json`, `close` prints one line per track, `<id>: <action> (<detail>)`, and a last line `warning: <warning>` when `warning` is set.

Exit codes: 0 when every track of the summary was handled as its state requires; 1 when it refused at least one `approved` track, or when the beads sync failed; 2 when the results file is missing, is not JSON, or fails validation, when `run_file` is missing, when the summary names another workflow or epic, names a track twice, or names a track that `run_file` does not hold, when the workflow id is unsafe, or when the tracker or the event log is unavailable. On exit 2 nothing is written.

## `gin commit`

```
gin commit <path>... -m <message> [--branch <name>] [--format text|json]
```

`gin commit` commits only the named files and directories without pushing.

Before any change, the command checks every input.
The message must be non-empty after trimming whitespace.
Each path must exist on disk or be tracked in the git index.
All paths must resolve inside one git repository.
A detached `HEAD` or invalid branch name exits 2 without modifying repository state.

When there are no changes under the paths, the command creates no branch and prints that there is nothing to commit.
When the current branch is `main`, `master`, or the workspace entry `default_branch`, it creates a new branch before committing.
The new branch name uses `--branch` when specified, or `gin/<slug>-<YYYY-MM-DD>` with an incrementing numeric suffix if the branch exists.
Other staged or unstaged changes outside the named paths remain in the working tree.
The command stages and commits only the named paths and never calls `git push`.

Exit codes: 0 on success or when there is nothing to commit; 2 on usage errors or failed checks. A failing git hook makes `git commit` fail. `gin commit` exits with git's exit code, not the hook's own status.

Output: text prints committed file count, branch, commit SHA, committed paths, and `Not pushed.`. JSON output returns `{"repository", "branch", "created_branch", "commit", "files", "pushed"}` or `{"repository", "branch", "created_branch", "nothing_to_commit", "files", "pushed"}`.

## `gin workspace`

```
gin workspace add PATH --url URL [--shape SHAPE] [--frozen] [--default-branch BRANCH] [--check NAME=COMMAND ...] [--repository DIR] [--json]
gin workspace clone [--repository DIR] [--json] [--all | PATH ...]
gin workspace status [--repository DIR] [--json]
```

A workspace is a parent repository whose `workspace.repos` lists child repositories ([configuration](config.md#workspace)). `add` records a repository entry in `workspace.repos` of the parent repository and writes it through setup configuration. `add` rewrites `.agent-workflow/config.yaml` without its comments. It validates the entry, refuses duplicate or nested paths, and prints the clone command to run next.

`clone` clones the named entries, or every entry with `--all`, at their manifest paths from their `url` and `default_branch`. A `frozen` entry is cloned with `--depth 1`. An entry already present is reported as `present`. When `--branch` fails because the remote has no branches yet, it clones without it, points `HEAD` at `default_branch`, and reports the row with `"empty": true` and a note that the first commit creates the branch. Each newly cloned path gets a `/<path>` line in the parent `.gitignore`.

`clone` installs the verify hooks when an entry has `verify.checks`. In team mode, it installs the commit-msg hook when the clone has `.githooks/commit-msg`. Like `gin hooks install`, it sets the local `core.sshCommand` keepalive in a clone with verify hooks. Each newly cloned row gets `hooks` with each hook's status (`installed`, `unchanged`, `chained`, `active`, `occupied`, `missing`, or `error`). Text mode prints `<path>: <hook>: <state>`. Problems are printed on stderr and never change the exit code. No `hooks` key is included for `present`, frozen, or `beads` rows or when nothing was installed.

`status` prints one line per entry: path, `present` or `missing`, branch, `clean` or `dirty`, and `frozen`. With `--json` each row has `path`, `present`, `branch`, `dirty`, `frozen`, `checkout` (the absolute checkout path, also when missing), and `commit` (the `HEAD` sha, `null` when missing or unreadable). `clone` and `status` run from anywhere inside the workspace, including a child repository.

Exit codes: 0 done; 1 outside a workspace (`clone`, `status`) or a workspace parent (`add`), an unknown path, a duplicate or invalid entry, or a git failure (message on stderr); 2 invalid arguments.

## `gin worktree`

```
gin worktree create [--repository DIR] TRACK_ID BRANCH [BASE_REF]
gin worktree cleanup [--repository DIR] TRACK_ID
gin worktree checkout [--repository DIR] TRACK_ID BRANCH
```

Creates or removes the git worktree for one track at `.planning/worktrees/<track-id>` in the repository's main checkout, also when run from one of its linked worktrees. `TRACK_ID` must match `[A-Za-z0-9._-]+` and resolve inside `.planning/worktrees`. `create` makes the new branch `BRANCH` from `BASE_REF` (default: the current branch, or `HEAD` when detached) and refuses an existing directory. `checkout` checks out an existing branch `BRANCH` at the same path; a branch that exists only on `origin` is created locally tracking it; it refuses an existing directory and an unknown branch. `cleanup` runs `git worktree remove` and succeeds without doing anything when the directory does not exist.

Exit codes: 0 created, removed, or nothing to remove; 1 invalid track id, existing directory, unknown or empty branch, or git failure (message on stderr); 2 invalid arguments.

## `gin task`

```
gin task <bd arguments>
```

The task-tracking entry point skills and agents use. With `providers.task_tracking: beads` it runs `bd` with the arguments unchanged, with one exception. `ready` also leaves out a bead of type `milestone` and a bead whose `external:<project>:<capability>` dependency is not shipped yet: no closed `provides:<capability>` bead exists in the database `external_projects.<project>` names. bd 1.0.5 reports such dependencies as resolved. `gin team ready` applies the same check. If bd cannot explain its ready list, `ready` exits 1 rather than list beads it could not check. Write `external_projects` paths as absolute paths or relative to the repo root, which is the main checkout when you run from a linked worktree; `~` is expanded. With `markdown` it serves the same subset in process from `.planning/tasks/` (git-ignored, local to this machine): `create`, `show`, `update` (`--claim` sets `in_progress` and the assignee from `BD_ACTOR`, else `git config user.email`), `close`, `reopen`, `list` (`--assignee` filters by assignee), `ready`, `blocked`, `dep add|remove|list`, `config get issue_prefix`, `remember`, `memories`, with `bd`-shaped `--json` output. `comments <id> --json` and `comment <id> "<text>"` reach `bd` with the Beads backend. They do not exist with `markdown`. `list` and `ready` take `--exclude-label <label>` on both backends; repeat it or separate labels with commas to leave out beads with any of them. Both also take `--parent <id>`; with `markdown` it keeps the direct children of that bead. The markdown `create` accepts `--no-inherit-labels` and ignores it, because it never copies labels from the parent. Epic comments are described in `docs/concepts/lifecycle.md`.

`close` has one guard of its own. With `project.review_ledger: true`, closing a bead that has a parent epic (a track) needs a review ledger with a live approval. Otherwise the command names the ledger state, closes nothing, and exits 2. `--waive-review <reason> --actor <id>` records a `review.waived` event and then closes, in the same workflow as a review of that bead. The event records the tip of the track branch `feat/<topic>-t<N>`, else the HEAD of the track worktree. When neither exists it records no commit and prints a note on stderr. `ship` lists those tracks. A bead without a parent, or `review_ledger: false`, closes as before. Running `bd close` directly skips the guard.

Exit codes: 0 ok; 1 invalid configuration, invalid request, or malformed task file (the message names the file); 2 `close` refused by the review guard or given bad arguments; 127 `beads` is configured but `bd` is not installed. Other `bd` commands exit with `bd`'s own code.

## `gin ship`

```
gin ship check   [--workflow-id ID] [--base BRANCH] [--lane NAME] [--format text|json] [--repository PATH]
gin ship merge   [same flags] [--actor ID]
gin ship pr      [same flags] [--branch NAME] [--title TEXT] [--body-file PATH]
gin ship keep    [same flags]
gin ship discard [same flags] [--confirm discard]
gin ship close   [same flags] [--actor ID] [--evidence COMMIT|PR-URL]
gin ship batch list  [--format text|json] [--repository PATH]
gin ship batch check --workflow-id ID [--workflow-id ID ...] [--base BRANCH] [--format text|json]
gin ship batch merge --workflow-id ID [--workflow-id ID ...] [--base BRANCH] [--actor ID] [--format text|json]
```

`gin ship` runs the steps of the `ship` stage for one workflow and stops at the first failed step. `--workflow-id` defaults to `default-workflow`, as in `gin state`. `--lane` names the lane to ship in [team mode](#lanes-in-team-mode); outside team mode it exits 2. It works from the main checkout or a linked worktree, without changing directory: the main checkout is the parent of `git rev-parse --path-format=absolute --git-common-dir`.

The base branch is `--base`, else the `- **Base**:` line of the `## Integration` section of the workflow's approved plan, outside fenced code. Without either, it is `main` or `master`, whichever shares history with `HEAD`. A base that is not a local branch, or no base at all, exits 2 with `next: pass --base <branch>`.

Each step prints one line: `ok`, `warn`, `skipped`, or `failed`, the step name, and a short detail; further lines are indented. A failed step adds `cause:`, `done:` (the steps that changed something or found it done, else `none`), and `next:`, and ends the run. A failed step that applied some parts first is listed in `done:` too. The text line adds those parts, as in `repositories (apps/web)`; the JSON `done` holds step names only. `--format json` prints one object: `status` (`ok` or `failed`), `subcommand`, `context` (`workflow_id`, `epic`, `branch`, `base`, `worktree`, `modes`), `steps` (each with `name`, `status`, `detail`, `cause`, `next`), `done`, and `options`. On exit 2 the JSON object is `{"status": "error", "subcommand", "cause", "next", "steps"}`; text output prints `error:` and `next:` on stderr.

Exit codes: 0 every step passed, warnings included; 1 a step failed; 2 a problem to fix before ship can run: bad arguments, no git checkout, no base branch, or invalid configuration. An unavailable tracker, an `implementation_complete` gate that is `unknown`, a `gin specs` usage error, or a missing `review-ledger.py` also exits 2.

A second run of the same subcommand finishes the work of a run that stopped. Each step that a former run applied reports `ok` with the detail `already done` and changes nothing. Nothing is rolled back.

### `gin ship check`

`check` writes no commit, file, bead, or event, so it can run at any time. The one exception is a review ref that `review-ledger.py validate` fetches from `origin` when a review base is missing locally. The steps run in this order, and a warning never stops the run:

1. `gate`: `implementation_complete`, read as `gin state` reads it. Unmet fails and names the open tracks; `unknown` exits 2 with the tracker cause. In team mode the lane gate replaces it.
2. `hooks`: warns when a hook in [`gin hooks status`](#gin-hooks) is not `ok`, or when no verify command is configured and `verify.run_at` is not `host`. `next:` names `gin hooks install` for a hook and `set verify.checks (gin setup configure)` for the missing verify command. In a workspace it also reads each cloned child that has `verify.checks`, names the child before each hook, and names `gin hooks install --all-repos`.
3. `review waivers`: warns with each `review_waivers` entry of `gin state` as a track closed without review, with its reason and actor.
4. `acceptance`: with the Beads backend and a team member with the role `ba`, warns `no BA acceptance ([gin accept]) on <epic>` when no epic comment starts with `[gin accept]`. Otherwise it is skipped.
5. `prep`: warns with each `prep` bead of the epic. A closed one is listed as closed without review, with its close reason; an open one as closed at close-out.
6. `ledger`: with `project.review_ledger` on, runs [`review-ledger.py`](#review-ledgerpy) `validate --bead-id <id> --in-history` and `render --bead-id <id> --check` for each closed track that is neither waived nor `prep`. A standalone bead is its own track.
7. `sdd`: with `artifacts.layout: sdd`, runs `gin specs lint --change <epic> --against <base>` and `gin specs trace --change <epic>`. A `missing` requirement warns under `easy` rigor and fails under `standard` and `strict`. For a lane in team mode, a missing requirement that only the `req:` labels of other lanes' tracks name does not count; it is listed as `left to other lanes`, and `archive` is skipped. The change is archived by the first lane ship whose trace has none left, so that branch, or a lane branch read with `--ref`, must hold the other lanes' tests. A lane whose tracks name no requirement counts every requirement. A standalone bead without a change folder skips the step.
8. `qa`: with the SDD layout and `gin-qa` on PATH, unless `project.qa_check` is `off`, runs `gin-qa cases check --change <epic> --format json`. Exit 1 fails with its findings under `block`, the default, and warns with them under `warn`; exit 2 skips the step with its message. Otherwise it is skipped as `QA check (<reason>)`: not the SDD layout, the key is `off`, or no `gin-qa`.
9. `parity`: runs for an epic of `Kind: parity` under the SDD layout, when `project.parity_proof` is `warn` or `block` and `gin-qa` is on PATH. It runs `gin-qa parity verdict <capability> --source <folder>/description.md ... --format json` once for each capability named by the `Parity with:` folders of the proposal, open or archived. Every capability `proven` gives `ok`. A `not proven` one warns under `warn` and fails under `block`, with each `fail` check as the cause. A `partly proven` one only warns, listing its `gap` checks. A folder that is not `<capability>/assets/<date>`, a proposal with no folder, or an exit other than 0 and 1 counts as `not proven`. Otherwise the step is skipped as `parity proof (<reason>)`: not the SDD layout, another kind, the key is `off`, no `gin-qa`, a `gin-qa` without the `parity` command, or guidelines without a `## Parity` section.
10. `lane plan`: in team mode, the lane plan check of `gin team check-plan`. It is skipped outside team mode and for a lane without a lane plan.
11. `branch review`: passes when no closed track of the epic was self-checked, and in team mode, where a person reviews the pull request. Otherwise it passes when a branch-scope `review.completed` event with two `approved` verdicts has a `head` equal to the tip of the feature branch, matched by commit and not by workflow id. It fails with one of three causes: `no branch review at <sha>`, `the last branch review is at <sha>, and the branch has moved`, or `the branch review at <sha> requested changes`. `next:` names the reviewer route, `gin reviewer --branch --base <start> --workflow-id <id> ...`, and `gin reviewer record --branch`, which run as printed from any branch. `<start>` is `<base>` while the base lacks the tip of the feature branch (not merged, or merged by squash or rebase). Once the base holds the tip through a merge commit, it is the first parent of that merge commit as a commit id. After a fast-forward it is the placeholder `<commit before the feature>`, which the reader fills in. While `pending` would list track branches, it fails first with `track branches are not merged into <feature>`, because the review must cover the commits `integrate` adds and `check` merges nothing. Any later commit on the feature branch, such as the knowledge or `archive` commit, asks for a new review. In a workspace it checks the feature branch of the checkout `gin ship` runs in, so a later commit in a child repository is not seen.
12. `pending`: what `merge` or `pr` does before it integrates. It lists each `feat/<topic>-t<N>` branch with a worktree under `.planning/worktrees/` that `HEAD` does not contain yet, by `<N>`, and the archive of the epic's SDD change. `feat/<topic>` is the `Branch` line of the plan's `## Integration` section when it has that form, else the current branch when it has it. Without one, the step warns that the topic is unknown. In a workspace outside team mode it first names the child repositories of the plan, then the parent. A child that is not cloned, or a plan that is not in the checkout, makes it warn instead of exiting 2.
13. `pull request`: the URL and state (`open`, `merged`, `closed`) of the branch's pull request on `team.host`, else GitHub. The branch is the feature branch, not the checked-out one, and the step is `skipped` on the base. When several pull requests have that head branch name, it takes the open one, else the one whose head is the local branch tip, else the newest; `ship pr` and `close` take the same one. A merged one counts only when it holds the branch head, by the rule of `close`: its merge commit contains the head, or the head of the pull request is the head. Then it adds `next: gin ship close --evidence <pr-url>`. Otherwise the step reports `none for <branch> with its current head; <url> (merged) has an older head <sha>` (`has no head commit` when the host gives none), with no `next`. When the branch head cannot be read, or the host fails to give the pull request head, the step is `skipped` with the reason.
14. `options`: the workflow, epic, branch, base, worktree, and modes, then the options to present.

A track whose branch `pending` lists still has its ledger only in its worktree, so `validate` and `render` run there. After the ledger checks pass, `ledger` judges the commits no approved commit contains: `git log -c --name-only HEAD <pending track branches> --not <approved commits>`. The tip of each pending branch of a waived or `prep` bead counts as approved. So does the commit a waiver recorded, when it is a full commit hash this repository holds; a waiver without one leaves its commits judged. In team mode only the waivers of the lane's tracks count. These commits may change only `.planning/specs/`, `.planning/reviews/`, `.planning/knowledge/`, and with the SDD layout the living specs and changes folders. Any other path fails with `next: gin task reopen <last approved track>, then review again`. A clean merge of a track branch lists no path, and an edit made inside a merge is listed. When `validate` names no approved commit, the step warns that this path rule was not applied. With the ledger off, the step is skipped.

While the newest commit since the base that touches `.planning/reviews/` is the ledger cleanup of `merge`, `ledger` validates nothing and judges only the commits after it. A revert of that commit brings back the full check. A path outside the folders above then fails with `next: git revert <cleanup commit>, gin task reopen <track>, then review again`. `sdd` is `ok` without running `gin specs` when the epic's change is already in the archive folder.

A requirement ID that `lint` finds already used on the base fails `sdd` with `next: gin specs renumber, then run the check again`. `pull request` is skipped on a detached HEAD, without an `origin` remote, or when the host CLI cannot be asked.

A standalone bead that recorded no branch ships `feat/<bead>`, whatever branch is checked out. When `HEAD` is on any other named branch, `check` prints a first step, `branch`, that fails with `HEAD is on <branch>`, the cause `check runs on feat/<bead>`, and `next: run gin ship check from <path>` when a worktree has `feat/<bead>` checked out, else `git checkout feat/<bead>, then run gin ship check again`. The steps that follow run as before. In every other case `check` has no `branch` step. `merge`, `pr`, and `discard` fail at their own `branch` step in the same way, with their own subcommand in the cause and in `next:`.

`options` lists `1. Merge back to <base> locally`, `2. Push and create a Pull Request`, `3. Keep the branch as-is`, and `4. Discard this work` on a named branch. On a detached HEAD it lists `1. Push as new branch and create a PR`, `2. Keep as-is`, and `3. Discard`. With a `team.approvals.ship` policy, only the pull request and keep options remain.

### `gin ship merge`

`merge` merges the feature branch into the base in the main checkout, removes the track worktrees and the feature branch, and closes the epic. It never pushes the base. The feature branch is the third field of the evidence of the workflow's latest `orchestration.ready` event when it is a plain branch name, else `feat/<topic>`, else the current branch. For a standalone bead that recorded no branch, it is `feat/<bead>`, whatever the current branch is. In team mode it is the lane branch. The steps run in this order:

1. `clean tree`: fails when the worktree or the main checkout has uncommitted or untracked files, and names them.
2. `branch`: fails on a detached HEAD, and when `HEAD` is not the feature branch, unless the base has already merged the feature branch. A standalone bead fails on any branch other than `feat/<bead>` and the base, with the cause `merge runs on feat/<bead>`.
3. The steps of [`gin ship check`](#gin-ship-check), in the same order, without `options`.
4. `integrate`: in the worktree, `git merge --no-edit` of each track branch that `pending` lists. A conflict runs `git merge --abort` and fails with both branches and the conflicting files.
5. `archive`: with the SDD layout, `gin specs archive --change <epic>`, then the commit `docs(specs): archive <epic>` of the living specs and changes folders. Exit 1 of the archive fails with its findings. It is skipped while `sdd` lists requirements left to other lanes.
6. `ledger cleanup`: with the review ledger on, `review-ledger.py cleanup --bead-id <id>` for each closed track that is not `prep`, then one commit `chore(reviews): remove the review ledgers of <epic>`. A ledger the script skips, or a `remote_error`, makes the step warn.
7. `evidence`: with `verify.run_at: push`, [`gin evidence run`](#gin-evidence) on the feature branch. A passing record for the same tree counts as done. The output of the checks goes to stderr.
8. `base`: in the main checkout, `git checkout <base>`, then `git pull --ff-only --no-rebase` when the base has an upstream. Without an upstream the pull is skipped.
9. `merge`: in the main checkout, `git merge --no-edit <feature branch>`.
10. `cleanup`: from the main checkout, [`gin worktree cleanup`](#gin-worktree) of each track worktree under `.planning/worktrees/`, `git worktree prune`, then `git branch -d <feature branch>`.
11. `close out`: see [Close-out](#close-out).

A failed `evidence` stops before the base changes. When the ledger cleanup is committed, its `next:` adds `git revert <cleanup commit>` for a merge that is abandoned. A base that cannot fast-forward fails with `next: decide how to update <base>`, and the command never rebases it. A conflict in `merge` leaves the merge in progress, and `next:` names `git merge --abort`.

`cleanup` leaves a track worktree outside `.planning/worktrees/`, which the harness owns, and a feature branch checked out in another worktree. It also leaves the feature branch when no merge commit is known. It names each one and warns.

The merge commit is the first commit on the base's first-parent line that contains the tip of the feature branch. After a fast-forward, it is the tip itself. Once the branch is deleted, it is the newest reflog entry of the base that records the merge. Either counts only when made no earlier than the second of the workflow's latest plan approval or orchestration. Neither counts while the base lacks a commit of the feature branch or of a track branch with a worktree under `.planning/worktrees/`. Once the merge commit is known, steps 3 to 9 report `already done`, except `gate`. A second run therefore goes on with `cleanup`. `gate` always runs, so open tracks stop `merge` before anything changes.

A reflog entry counts only when its commit contains every `<feature branch>-t<N>` branch that still exists. A fast-forward of the plan alone is therefore no merge of its tracks. When the commit lacks one, `merge` and `close` fail and name every track branch it lacks. `next:` names `git branch -D` with those branches, for when they are abandoned. Before it, `next:` names `gin worktree cleanup` for each of those branches with a worktree under `.planning/worktrees/`. When those branches are deleted too, a fast-forward cannot be told from a merge and is accepted.

Team mode and a workspace change some steps, as [Lanes in team mode](#lanes-in-team-mode) and [Repositories of a workspace](#repositories-of-a-workspace) describe. For a standalone bead, `--actor` names who records `shipped`, and defaults to `git config user.email`. Without either, `merge` and `close` exit 2 before any step runs.

### Close-out

The close-out is the last step of `merge` and of [`close`](#gin-ship-close). It uses the merge commit that `merge` found, or the evidence that `close` proved. Without a merge commit it fails, and `next:` names `gin task close <epic> --reason "shipped: <merge commit>"`, or `gin record shipped` for a standalone bead. Then:

1. Each open `prep` bead of the epic closes with the reason `not needed: <epic> shipped`.
2. Each other open bead of the epic, then the epic, closes with the reason `shipped: <merge commit>`; `close` writes the pull request URL there when the evidence is one. Each close passes the checks of `gin task close`.
3. For a standalone bead, it records `shipped` as `gin record shipped --workflow-id <id> --evidence <merge commit or URL> --actor <actor>` does.
4. With the Beads backend, each dependent of the epic with `issue_type: epic` and status `open` or `in_progress` gets a `[gin ship]` comment. With the markdown backend, the step says there are no comments.
5. The detail lists the merge commit, the beads closed, the epics commented, and each `warnings` entry of `gin state`.

The comment reads `[gin ship] <epic> <title> shipped (merge <merge commit>). Spec: <design doc>.`, followed by a sentence that names the next `/discuss` of that epic. The design doc is the evidence of the workflow's latest `requirement.confirmed` event, else `none`. A dependent that already has a comment starting `[gin ship] <epic>` gets no second one. A failed comment makes the step warn and never stops it.

A failed close stops the step with `next: fix the tracker, then run the same gin ship command again`. A second run skips each bead already closed, a `shipped` already recorded, and each comment already written.

### `gin ship pr`

`pr` pushes the branch and opens a pull request. It closes no bead and removes no branch or worktree; after the pull request merges, [`close`](#gin-ship-close) does both. The steps run in this order:

1. `clean tree`: as in `merge`.
2. `branch`: `HEAD` must be a named branch other than the base. On a detached HEAD, `--branch <name>` creates that branch with `git checkout -b`, and `done:` lists `branch`; without it the step fails with `next: run gin ship pr --branch <name>`. A `--branch` that differs from a named `HEAD` fails. A standalone bead fails on any branch other than `feat/<bead>` and the base, with the cause `pr runs on feat/<bead>`.
3. The steps of [`gin ship check`](#gin-ship-check), in the same order, without `options`.
4. `integrate` and `archive`, as in `merge`.
5. `host`: the host CLI (`gh`, in team mode the CLI of `team.host`) is on PATH, answers its sign-in check, and `origin` exists. Otherwise the command exits 2 before anything is pushed. The output of the sign-in check is not shown.
6. `evidence`, as in `merge`. A failure stops before the push.
7. `push`: `git push -u origin <branch>`, with prompts off. It never forces a push.
8. `open`: `gh pr create --fill --base=<base>`, which prints the pull request URL. The pull request targets the base, not the repository's default branch. When both `--title` and `--body-file` are given they replace `--fill`; with one of them, `--fill` fills the other. A pull request of the branch that is `open` is reused. A `merged` or `closed` one is named in the output, and a new one is opened.
9. `handoff`: when the host is GitHub, `origin` is on github.com, team mode is off, and the review ledger is off, the output ends with this line:

   `Optional: type /steward to have Claude watch this pull request's checks and comments.`

`--branch` must be a valid branch name, `--title` must not be blank, and `--body-file` must be a file of UTF-8 text; otherwise the command exits 2 before any step runs. A failed `push` or `open` names the cause, and a second run pushes again and reuses the pull request that exists.

### `gin ship keep`

`keep` changes nothing. Its one step prints the branch and the worktree path, and it exits 0.

### `gin ship discard`

Without `--confirm discard`, `discard` changes nothing: it lists what it deletes and exits 1 with `next: the user types discard`. The list holds the branch with its commits that are on no other branch, each track worktree under `.planning/worktrees/`, and the uncommitted and untracked files of the worktree.

With `--confirm discard`, `reset` runs `git reset --hard HEAD` and `git clean -fd` in the worktree. For a named branch, `remove` then removes the track worktrees as `cleanup` does, runs `git checkout <base>` in the main checkout, and runs `git branch -D <feature branch>`. On a detached HEAD only the tree is reset, because the harness owns that checkout.

`discard` fails when `HEAD` is a named branch other than the feature branch (for a standalone bead, `feat/<bead>`, with the cause `discard runs on feat/<bead>`), and when the main checkout has uncommitted files while it is not the worktree. The worktree's own changes are what it deletes. It changes no bead, and says that the epic stays open. A `--confirm` value other than `discard` exits 2.

### `gin ship close`

`close` cleans up and closes out after a merge that happened on the host. It changes no bead and removes nothing unless its `merged` step proved the merge. The steps run in this order:

1. `clean tree`: as in `merge`.
2. `branch`: `HEAD` must be the feature branch or the base. Any other branch fails with `next: run gin ship close from the <feature> checkout`; for a standalone bead the cause is `close runs on feat/<bead> or on <base>`. The feature branch is known from the lane in team mode, the workflow's record, the `Branch` line of the plan, or a standalone bead's `feat/<bead>`. The current branch alone never names it, and without a known one the step fails with `the feature branch is unknown`.
3. `gate`: as in `check`. Open tracks stop `close` before it looks at the merge.
4. `merged`: proves that the feature branch was merged, then names the commit it found. Anything else fails with exit 1.
5. `cleanup`: as in `merge`.
6. `close out`: see [Close-out](#close-out), with the commit or the pull request URL as evidence.

`merged` accepts three kinds of proof.

- `--evidence <commit>` names a commit that the base holds and that contains the tip of the feature branch. Once the branch is gone, the commit must be the merge that the reflog of the base records for the branch, as [`merge`](#gin-ship-merge) reads it, or the merge commit of the branch's merged pull request.
- `--evidence <pr-url>` must be a pull request of the feature branch (the chosen one, or any other with that head branch name), and the host must report it `merged`.
- Without `--evidence`, the chosen pull request of the feature branch (open, else the one whose head is the branch tip, else the newest) must be `merged`.

For a pull request, the host must report a head commit and a merge commit. The head commit must equal the tip of the feature branch, or the tip must be in the merge commit. While the branch is gone, only the merge commit is checked. A branch that moved on after the merge fails with `holds commits the merge does not contain`. After a squash merge, run `close --evidence <pr-url>`, because the tip is not in the squash commit. `cleanup` then leaves the branch and names `git branch -D <branch>`.

Each track branch with a worktree under `.planning/worktrees/` must be in the merge commit. When the host's head is the feature tip, the track branch may be in that tip instead. A track branch whose worktree is gone is not checked. The exception is a proof by the reflog of the base once the feature branch is gone. Then every `<feature branch>-t<N>` branch that still exists is checked, as [`merge`](#gin-ship-merge) checks it. When a checked track branch is missing, the step fails and names it. After a reflog proof, it names every missing one. Once the feature branch is gone, `next:` names `gin worktree cleanup` for the stale worktree of the first missing track branch, or of each one after a reflog proof. After a reflog proof, `next:` also names `git branch -D` for every missing track branch.

The merge commit must be on the base and made no earlier than the second of the workflow's latest plan approval or orchestration. When a worktree has the base checked out, the main checkout or a linked one, `merged` runs `git pull --ff-only --no-rebase` there. When none has, it fast-forwards the base ref from its upstream with a fetch into that ref, which git refuses unless it fast-forwards. Without an upstream it fetches nothing. No checkout moves during the proof. The main checkout switches to the base only after the proof held, and not when a linked worktree has the base. A merge that was reverted on the base later is not detected.

A failed proof changes no bead, branch, or worktree. When the commit cannot be tied to the feature branch, `next:` names `gin task close <epic> --reason "shipped: <merge commit>"`, or `gin record shipped` for a standalone bead.

`--evidence` must be one of two things. It is a hash of 7 to 64 hexadecimal digits that resolves to a commit in the main checkout, or the URL of a pull request in the repository that `origin` names. A branch name, `HEAD`, and any other URL exit 2 before any step runs. A host CLI that cannot be asked exits 2 with `next: sign in to the host CLI, then run gin ship close again`. For a standalone bead, `--actor` is required as in `merge`. `--evidence` is given once, except in a workspace, where [Repositories of a workspace](#repositories-of-a-workspace) gives its form.

### Lanes in team mode

In team mode `gin ship` delivers one lane of the epic in one pull request. The lane is `--lane`, else the lane whose branch is checked out. A branch of no lane, or a `--lane` that no track names, exits 2. A standalone bead and an epic whose tracks have no `Plan: <path>, Track <N>` line have no lane: they ship as outside team mode, and only the close-out follows the rules below.

A track's lane is its `Lane:` line, else the lane of its lane plan path `<stem>.lane-<lane>.md`, else `t<N>`. A lane branch is `feat/<topic>-<lane>`, the name `gin team claim` gives it. `<topic>` is the name of the plan file on the track's `Plan:` line without its `YYYY-MM-DD-` prefix. For a lane plan it is the topic of its lead plan, and for an SDD plan `<change>/04-plan.md` the change folder name.

- `gate` passes when the lane has a closed track that no merged pull request lists on its `Plan:` and `Tracks:` lines. Open tracks of the lane stay for a later pull request. For `close`, a closed track of the lane is enough. A host that cannot be asked exits 2.
- `ledger` and `ledger cleanup` read the tracks of the lane only, and `integrate` merges no branch: the branches of other lanes stay apart.
- `lane plan` runs when a track of the lane names a lane plan on its `Plan:` line. Any finding of the `gin team check-plan` checks fails the step.
- With a `team.approvals.ship` policy, `merge` and `discard` fail at their only step, `ship policy`, with `next: choose the pr or keep option` and exit 1.
- `pr` runs on the lane branch and opens the pull request with the CLI of `team.host`: `gh pr create --base=<base>`, `glab mr create --target-branch=<base> --yes`, `gt pr create --base=<base> --no-input`, or `aws codecommit create-pull-request --output json`. The title is `--title`, else `<epic title> (lane <lane>)`.
- The text of that pull request holds `Plan:`, `Tracks:` with the delivered track numbers, `Beads:`, and one line `<N>. <title> (<bead>)` per track under `## Tracks`. `--body-file` replaces that text. Without a lane, `--fill` fills what `--title` and `--body-file` leave out.
- In team mode `handoff` prints `Needs ship approval: run gin team check --gate ship <pr-url> before merging.` for each pull request it opened or reused, instead of the `/steward` line.
- The close-out closes no bead and writes no `[gin ship]` comment, and says that the epic stays open for `gin team complete <epic>`. `prep` lists an open prep bead as staying open for `gin team complete`. For a standalone bead the close-out still records `shipped`, with the merge commit or the pull request URL that `close` proved.
- `cleanup` removes the lane worktree `.planning/worktrees/<epic>-<lane>` only when the lane has no open track. The lane `t<N>` of a track with neither a `Lane:` line nor a lane plan uses the bead id there. The worktree `gin ship` runs in stays, and `next:` names `gin worktree cleanup`.
- While the lane has an open track, `cleanup` keeps the lane branch and names no command to delete it, because the next track is committed on it.
- `close` ends with `team sync`. With `team.beads_sync.remote` set, it pulls and pushes the shared beads as [`gin team sync`](#gin-team) does; without it the step is skipped.

With a ship policy, `close --evidence <commit>` for a standalone bead exits 2, because `shipped` then needs the pull request URL. `gin team check --gate ship`, the merge on the host, and `gin team complete` stay separate commands.

In a workspace, `pr` and `close` run in the parent, on its `feat/<topic>`, with `--lane`; `close` also runs on the base. The lane's repository is the child that its tracks' `Repo:` names, else the parent. Its lane worktree is `.planning/worktrees/<epic>-<lane>` of the parent.

- `pr` runs `lane pull request`: in the lane worktree, `host`, `evidence`, the push of the lane branch, and its pull request with the text above, in the lane's repository. `--title` and `--body-file` apply to this pull request. A missing lane worktree fails with `next: gin team claim <bead>`.
- `pr` then runs `archive` and `parent pull request`: in the parent, `host`, `evidence`, the push of `feat/<topic>`, and its pull request. Its title is always the epic's title, and its text always holds the `Plan:` and `Beads:` lines, never a `Tracks:` line, so it never counts as the delivery of a track. An open one is reused.
- `close` runs `lane close`: `merged` and `cleanup` in the lane's repository, against its default branch. For a lane in the parent the base is `--base` when given, and the parent's checkout stays on `feat/<topic>`. The close-out and `team sync` follow, as above.
- `sdd` passes `--ref <repo>=<lane branch>` to `gin specs trace` for each lane in a child whose branch is not yet in the child's default branch.

`merge` and `discard` exit 2 there, and `next:` names `gin ship pr --lane <name>`, or the reset and `gin worktree cleanup --repository` commands. `pr` and `close` exit 2 for an epic without a lane.

### Repositories of a workspace

Outside team mode, a workspace ships one item per child repository that a track of the approved plan names in `Repo:`, in track order, then the parent. For `merge`, `pr`, and `close`, each of these children must be cloned and workable, and a recorded approved plan must be in the checkout; otherwise the command exits 2. `clean tree` also checks each child.

- `merge` runs `repositories` after the checks and before the parent's `integrate`. In each child it checks out `feat/<topic>` and merges the track branches whose worktrees lie under the parent's `.planning/worktrees/`. It then runs `gin evidence run`, runs `base` and `merge` against the child's `default_branch`, and runs `cleanup`.
- A failure in a child stops the run, and the detail and the text `done:` line list the repositories already merged. They stay merged. A second run proves each child's merge as `merge` proves the parent's, and then runs only that child's `cleanup`.
- `pr` runs `pull requests` before the parent's `integrate`. In each child it merges the track branches into `feat/<topic>`, runs `host` and `evidence`, pushes, and opens the pull request against the child's `default_branch` with `gh pr create --fill --base=<default_branch>`. The parent's pull request comes last, and `--title` and `--body-file` apply to it only.
- `close` runs `repositories merged` after `gate`: it proves each child's merge as `merged` proves it in one repository, from the child's merged pull request or its `--evidence`. Nothing changes until every child and then the parent are proved.
- `close` then runs `repositories cleanup`: in each child, `base` and `cleanup`. The parent's `cleanup` and the close-out follow.
- The close-out reason is `shipped: <repo>:<merge commit>, ..., parent:<merge commit>`. For a standalone bead, `shipped` is recorded with one `--evidence` per repository and `parent:<merge commit>`.

In a workspace, `close` takes `--evidence <repo>:<merge commit>` once per child repository and `--evidence parent:<merge commit>`, each optional. A repository without one is looked up on the host. Any other value, a repeated repository, or a hash that does not resolve in that repository exits 2.

`discard` exits 2 in a workspace, and `next:` names `gin worktree cleanup --repository` and the `git checkout` and `git branch -D` commands for each repository. `check` and `keep` run in every mode.

### `gin ship batch`

`gin ship batch list`, `check`, and `merge` work on several finished workflows.

A workflow is finished when its `orchestration.ready` event is in the event log of the main checkout, all its tracks are closed (a standalone bead: the bead itself is closed), and it is not shipped (the epic is closed, or a standalone bead has a `delivery.shipped` event). `list` reads the tracker once for all workflows and writes nothing. It runs in every mode.

Each line is `<workflow_id> <epic> <branch or unknown> <checkout or none> <base>: <title>`, oldest `orchestration.ready` first; with none, the line is `no finished workflow`. The branch is the recorded one, else the `feat/` branch of the approved plan, else `feat/<bead>` for a standalone bead; the current branch is never used. The checkout is the worktree that has the branch checked out. `--format json` prints `{"status": "ok", "subcommand": "batch list", "workflows": [{"workflow_id", "epic", "title", "branch", "checkout", "base"}]}`, with `checkout` null when there is none. An unavailable tracker exits 2 with `next: fix the tracker, then run the same gin ship command again`.

`check` and `merge` take two or more `--workflow-id` values, each once, in the order the items merge. In team mode and in a workspace they exit 2 with `next: /gin:ship <id> for each workflow`. `check` writes no commit, bead, or event, and no file outside the trial worktree it removes. `merge` runs every step of `check` first, so a failure there changes nothing. The steps of `check` are:

- `items`: each id is finished, as `list` reads it, or already shipped. A shipped item is `already done`: it is listed with that status and left out of every later step. Fewer than two ids exit 2 with `next: gin ship check --workflow-id <id>`, and a repeated id exits 2. An item that is neither finished nor shipped, or whose feature branch is unknown, exits 2. A feature branch that does not exist exits 2 with `next: gin ship close --workflow-id <id> --evidence <merge commit> when it was merged`, and one checked out nowhere with `next: git worktree add .planning/worktrees/<id> <branch>`. Only the first item to merge may be checked out in the main checkout, because its `base` step checks out the base there; a later one exits 2 and `next:` names the order or the commands that move it to a linked worktree. `merge` also refuses a standalone item without an actor here, as `gin ship merge` does.
- `base`: every item resolves the same base, as `gin ship` resolves it, or `--base`. Two bases exit 2 and name each item's base.
- `checks`: `gin ship check` of each item in its checkout, in order, under a line `item <id>: <branch> in <checkout>`, its step lines indented by two spaces. The first failed item fails the step with `cause: <id>: <step>: <cause>` and that step's `next:`. An item for which `check` offers no `merge` option fails with `next: /gin:ship <id>`.
- `trial`: removes any `.planning/worktrees/ship-batch-trial-*` that a killed run left, then adds a detached worktree `.planning/worktrees/ship-batch-trial-<pid>` at the base. It merges each item's feature branch there, then that item's track branches that `gin ship merge` would integrate, in order, as `gin <gin@localhost>`. The detail names each merged branch and the trial tree. A conflict fails with `cause: <id>: merging <branch> conflicts in <files>; merged before it: <ids or none>`.
- `trial checks`: one run of the pre-push verify commands in the trial worktree, recorded nowhere; their output goes to stderr. With `verify.run_at: host` the step is `skipped`, and the trial proves only that the branches merge. A failure names the trial tree.

The trial worktree is removed after `trial checks`, on success and on failure, before any merge starts.

`merge` then runs the steps of `gin ship merge` for each item in its checkout, in order, under the same `item` lines. The `evidence` step of each item reads `ok` with `covered by the batch trial <tree>` when `trial checks` ran, and runs nothing. The first failed step stops the batch; the merges that landed stay, and nothing is rolled back.

After the steps, text output prints one line per item: `<id>: merged <commit>`, `<id>: already done`, `<id>: failed` with indented `cause:` and `next:` lines, or `<id>: not merged`. `check` prints `checked`, `failed`, `not checked`, or `already done`. `--format json` prints `{"status": "ok" | "failed", "subcommand": "batch check" | "batch merge", "steps", "items", "done"}`. `steps` holds the batch steps; each item has `workflow_id`, `branch`, `checkout`, `status`, `merge_commit`, and `steps`, its check steps then its merge steps. `done` lists the ids merged or already done. Exit 2 prints `{"status": "error", "subcommand", "cause", "next", "steps", "items"}`.

Exit codes: 0 every item checked, merged, or already done; 1 a failure at `checks`, `trial`, `trial checks`, or an item's merge; 2 team mode, a workspace, a problem at `items` or `base`, bad arguments, or an unavailable tracker.

A second run with the same ids goes on where the first stopped: the items merged before are `already done`, and the trial runs again from the new tip of the base.

## `review-ledger.py`

```
python3 review-ledger.py <command> --bead-id BEAD [options]
```

Lives in the plugin's `scripts/` directory. Each bead's ledger is stored in `.planning/reviews/<bead-id>/` (`review.json` plus the rendered `review.md`); never edit those files by hand.

| Group | Commands |
|---|---|
| Lifecycle | `init`, `checkpoint`, `transition-requested`, `start-review`, `resync-lease`, `release-lease`, `change-scope`, `approve`, `reject`, `accept-as-is`, `record-human-decision` |
| Findings | `add-finding`, `fix-finding`, `dispute-finding`, `request-clarification`, `provide-clarification`, `propose-deferral`, `withdraw-deferral`, `approve-deferral`, `require-human-decision`, `verify-finding`, `reopen-finding`, `withdraw-finding`, `waive-finding` |
| Inspection | `status`, `validate` (`--in-history` for an earlier track on a shared branch or after a squash merge), `render` (`--check` for drift) |
| Housekeeping | `push-refs` (force-pushes each repository's review ref to `origin`), `cleanup` (`--bead-id` or `--all-closed`; also deletes the bead's `refs/gin/review/` refs, locally and on `origin`) |

`init --max-cycles N` caps `start-review` to N review cycles (a cycle is one `review-started` event) until `record-human-decision`. `record-human-decision` without `--finding-id` records a decision for the review and lets one more `start-review` run. At the limit, a review whose findings are all terminal may still start as a verification pass. The init actor is stored as `owner` and may not start a review. `status --format json` adds `owner`, `max_cycles`, `cycles`.

`change-scope` and `reject` invalidate an active approval. `approve` refuses when the working source tree differs from the reviewed checkpoint.

`validate --in-history` accepts an approved source found in a commit of HEAD's history. After a squash merge, the search starts where the histories diverged. An earlier track also passes when an approved track with a later review base started from its approved source and itself passes. A review base missing locally is fetched from the ledger's review ref on `origin`.

## `gin-qa`

The optional `gin-qa` plugin adds its own CLI with `gin-qa cases {plan,next-id,pin,result,bug,to-manual,new,split,renumber,check,export,due}`, `gin-qa e2e {init,plan,pin,run,check,export}`, `gin-qa tests {plan,pin,check,run}`, `gin-qa parity {plan,run,accept,verdict}`, `gin-qa runs export [--capability CAP] [--case TC-ID] [--since YYYY-MM-DD]`, and `gin-qa report [capability] [--out DIR] [--zip]`. Exit codes: 0 ok; 1 findings; 2 usage or environment error. `gin-qa e2e init [--base-url URL] [--install]` also writes `playwright.config.ts` when the Playwright folder has none. That folder is `e2e` in the [QA home](../guides/qa.md#the-qa-home), or the repository root for an existing root setup; an invalid URL exits 2 and writes nothing. It adds the evidence folder to `.gitignore`. On an existing `evidence.ts` without `ariaSnapshot`, it merges the step snapshots when the file matches the template, and otherwise prints a line to merge by hand and leaves the file. `gin-qa cases next-id CAP` prints the lowest number free in the capability (a number an e2e spec or a test marker still names stays taken); `gin-qa cases renumber CAP [--dry-run]` closes the gaps to 001..N and rewrites the case files, e2e specs, test markers, and the e2e evidence of the renamed cases, or exits 1 and writes nothing on a flat file, a duplicate, an orphan spec or marker, an uncommitted file, or an existing target.

`--install` first reads `package.json` in the Playwright folder; a missing or invalid file, or a `scripts` that is not an object, exits 2 before anything changes. It then runs the install commands for the package manager picked by the nearest lockfile (`pnpm-lock.yaml`, `yarn.lock`, `package-lock.json`; npm when none), looked up from the Playwright folder up to the repository root and never above it. The commands run in the Playwright folder: they add `@playwright/test`, unless it is already installed, and run `playwright install chromium`. It adds `"e2e": "playwright test"` to `scripts` when missing. A manager not found or a failed command exits 2 and names the commands to run by hand. Without the flag, `init` only prints those steps. `gin-qa e2e plan` and `gin-qa tests plan` exit 2 when the capability is a TC-ID, and name its capability.

### `gin-qa cases check`

Reports problems in the case files: structure, IDs, the `REQ:` or `Source:` fields, case files that match `artifacts.test_globs`, and, in the SDD layout, missing, stale, and obsolete cases. A `Checked:` line that is not 8 hex characters, or has no `Result:` line, is a finding (`Checked must be 8 hex characters`, `Checked: needs a Result: line`). A `- Regression:` line under `## Manual runs` of the guidelines with a value other than `none`, `high`, or `high+medium` is a finding (`<guidelines>:<line>: Regression must be none, high, or high+medium`). When the guidelines file has a `## Types` section, it also reports each entry that is not `` - `<type>` `` optionally followed by `:` and a description, a section that lists no types, and each case whose type is not listed (`<file>:<line>: <TC-ID>: type '<type>' is not listed under '## Types' in <guidelines>`). Guidelines without the section accept any type. A listed type other than `e2e`, `manual`, and `parity` that has cases but no valid `### <type>` under `## Automated types` is a finding (`<guidelines>: type <type> has <n> cases but no runner under '## Automated types'; ...`). A `parity` case whose `Legacy:` line has no reference with a `#<screen>` part is a finding (`<file>:<line>: <TC-ID>: a parity case needs a Legacy: field with at least one <description.md path>#<screen>`). Exit 0 prints `ok`; exit 1 lists the findings.

### `gin-qa cases result`

`gin-qa cases result <TC-ID> <status> [--run REF] [--bug ID|none] [--actor ID] [--evidence REF]...` is the only command that writes the `Result`, `Run`, `Bug`, and `Checked` lines. `Checked` is a stamp of the case as recorded: its content and its pinned requirements (or its `Source`). Each call rewrites it. `status` is `passed`, `failed`, `blocked`, or `not run`. `--run` sets the `Run` line; without it the line is removed. `--bug` sets the `Bug` line, `--bug none` removes it, and without it the line stays.

Each call first appends a run record to the [run history](#gin-qa-runs-export), then writes the case file. `--actor` names who recorded the result (default `git config user.email`, else `unknown`); the repeatable `--evidence` lists its evidence. Both go into the run record only. A run record that cannot be written exits 2 and leaves the case file unchanged.

Exit 2, writing nothing, when the ID does not exist, the status is not one of the four, `--run`, `--bug`, `--actor`, or `--evidence` is empty or holds a non-printable character, or the case files have a finding that names the case.

Output: text `TC-AUTH-001 passed`; JSON `{"tc", "result", "run", "bug", "file"}`.

### `gin-qa cases bug`

`gin-qa cases bug <TC-ID> --actual TEXT [--evidence REF]... [--external-ref REF] [--discovered-from BEAD] [--run REF] [--actor ID]` records `failed` on a case of any type and files a bug bead for it.

- The `failed` result appends a run record whose `evidence` holds the `--evidence` values; `--actor` works as in `gin-qa cases result`.
- When the case's `Bug:` is a bead that `gin task show` reports with a `status` other than `closed`, no bead is created, the case keeps that bug, and `epic` is `null`. No epic is needed.
- When the bug is open, the new actual result is added to its notes with `gin task update --append-notes`, as one line, `Re-run <date>; Run: <ref>; Actual: <text>; Evidence: <refs>`; the `Run` and `Evidence` parts are left out when empty, and double quotes become single quotes. A failed update exits 2 and leaves the case unchanged.
- A `Bug:` value that is not a bead, or that `task show` cannot read, counts as no open bug; the new bug names it as `Previous bug`.
- Otherwise the epic is found:
  - from the spec named in `Source:`, which must be inside the repository: its `Epic:` line, or the `epic` of `gin state --workflow-id <topic>` for its `Workflow: <topic>` line;
  - or, with REQs, the distinct `epic` values of the case's REQs in `gin specs reqs`, in REQ order; it needs exactly one.
- `--discovered-from` replaces the epic found. The epic must be a bead `gin task show` can read.
- It then runs `gin task create -t bug --title "<TC-ID>: <title>" --body-file - --deps discovered-from:<epic> -p <priority> [--external-ref REF] --json` in the repository, with the description on stdin. Then it writes `Result: failed`, the run (`--run`, else the case's current `Run`), and the new bug.

Exit 2, writing nothing, when:

- the ID does not exist;
- an option value is empty or not one printable line;
- no epic is found (`no epic for <TC-ID>; pass --discovered-from <bead>`), the REQs name several (`several epics for <TC-ID>: <epic>, <epic>; pass --discovered-from <bead>`), or the epic is not a bead (`<epic>: no such bead; pass --discovered-from <bead>`);
- the spec named in `Source:` is outside the repository or cannot be read;
- `task show` on the epic fails for another reason, or `task create` fails (their stderr is passed on).

When the bead is created but the result cannot be recorded, it exits 2 and names the bead and the `cases result` command to run.

Images are attached to the bug with [`gin attach add`](#gin-attach), in the bug that is created or the open bug that is kept:

- Each `--evidence` file that exists inside the repository and has an image suffix is attached.
- When `--run` names an e2e run folder, the screenshot of each failed step of the case's results there is attached, with the case and step recorded.
- The bug's Evidence section lists each attached image as `![label](attachment:<sha256>)` followed by a `local: <path>` line. A kept bug gets `attachment:<sha256>` values in its `Re-run` line.
- A problem with an image prints `warning: ...` on stderr and never stops the bug; the local path stays in the Evidence section.
- The JSON result gains `attachments` (the `sha256` values) and `warnings`.

Output: text `TC-AUTH-001 failed gw-12`; JSON `{"tc", "bug", "epic", "created", "appended", "file"}`. `appended` is true when the result went into the notes of an open bug.

### `gin-qa cases bug-close`

`gin-qa cases bug-close <bead> (--fixed | --not-bug | --cancel) --reason TEXT` closes a bug bead that is fixed, turned out not to be a bug, or is cancelled, such as one a tester logged by hand. It reads no case file.

- `gin task show <bead>` must report `issue_type` `bug` and a `status` other than `closed`.
- It adds the label `fixed` (`--fixed`), `not:bug` (`--not-bug`), or `cancelled` (`--cancel`) with `gin task update <bead> --add-label <label>`, then runs `gin task close <bead> --reason "<label>: <reason>"`; double quotes in the reason become single quotes. List them later with `gin task list --label <label> --all`.
- The label goes on first: when the close fails, the bead stays open with its label, and running the command again closes it.

Exit 2 when no outcome or more than one is given, the reason is empty or not one printable line, the bead does not exist, is not a bug, or is already closed, or `task show`, `task update`, or `task close` fails (their stderr is passed on).

Output: text `gw-12 closed not:bug`; JSON `{"bug", "label", "reason"}`.

### `gin-qa cases new`

`gin-qa cases new <capability> --type TYPE --title TITLE (--req REQ-ID... | --source PATH#HEADING)` writes `<TC-ID>-<slug>.<type>.md` under `cases/<capability>/` of the [QA home](../guides/qa.md#the-qa-home) (default `qa/cases/<capability>/`) with the lowest free ID. The case holds the `REQ` field with the requirement's current `hash8` (SDD layout, `--req` repeated for several requirements, a repeated one pinned once) or the `Source` field (legacy layout, `--source`), `Priority: medium`, and the four sections empty. `gin-qa cases check` reports the case until its steps and expected results are written.

Exit 2, writing nothing, when `--req` is used with the legacy layout or `--source` with the SDD layout, a REQ-ID does not exist, the title or source is empty or not one line, the capability is not `[a-z][a-z0-9-]*`, the type is not listed under `## Types` in the guidelines, or `cases/<capability>.md` of the QA home is a flat file (run `cases split` first).

Output: text the file path; JSON `{"tc", "file"}`.

### `gin-qa cases to-manual`

`gin-qa cases to-manual <TC-ID> --reason TEXT` moves an e2e case to manual. Under the cases lock it writes `Moved from e2e: <UTC date>: <reason>` and `Result: not run`, removes the `Run` line, keeps `Bug:`, renames the file from `.e2e.md` to `.manual.md`, and deletes the spec last, so a failed delete leaves an orphan that `gin-qa e2e check` reports.

Exit 2, writing nothing, when the ID does not exist, the case is not `e2e`, the reason is empty or not one line, the case is in a flat cases file, it already has a `Moved from e2e:` line, `manual` is missing under `## Types` in the guidelines, or the `.manual.md` file exists.

Output: text the new file path, then the deleted spec path or `no spec`; JSON `{"tc", "file", "spec"}` (`spec` is `null` when there was none).

### `gin-qa cases split`

`gin-qa cases split <capability>` turns the flat `cases/<capability>.md` of the QA home into one file per case under `cases/<capability>/`, named `<TC-ID>-<slug>.<type>.md`, and removes the flat file. Each new file drops its `Type:` line and keeps the case's `hash8`, so e2e specs stay pinned.

Exit 1, writing nothing, when the flat file has findings, a case has no `Type:` line or an invalid type, the file holds text outside its title and case blocks, the file holds no test case, or a target file already exists. Exit 2 when the capability name is not `[a-z][a-z0-9-]*` or the flat file does not exist.

Output: text lists the files written; JSON `{"written": [...]}`.

### `gin-qa cases export` and `gin-qa e2e run`

Each case in `gin-qa cases export --format json` adds `result` (`not run` without a `Result:` line), `run` and `bug` (empty strings when absent), `moved_from_e2e` (`{"date", "reason"}`, or `null`), `test_data` (a list), `legacy` (the references of the `Legacy:` line, a list), `checked` (the `Checked:` stamp, an empty string when absent), and `effective_result`. `effective_result` equals `result` unless a recorded `passed`, `failed`, or `blocked` is `outdated`: the stamp no longer matches the case, or, in the SDD layout, a pinned requirement changed or no longer exists. A result without a stamp is outdated only by the requirement check; the legacy layout skips that check. `gin-qa report` shows `effective_result`, and `Last recorded` (`result`) when they differ.

### `gin-qa runs export`

`gin-qa runs export [--capability CAP] [--case TC-ID] [--since YYYY-MM-DD] [--format text|json]` lists the run history: one record per result that `cases result`, `cases bug`, `e2e run`, and `tests run` recorded. It exits 0 whatever it finds, and 2 on a usage error such as a `--since` that is not a date.

Each result is appended as one JSON line to `runs/<yyyy-mm>/<actor>.jsonl` next to the cases folder (`qa/runs` by default). The actor is lowercased and each run of other characters than `a-z`, `0-9`, `.`, `_`, `-` becomes `-`. One file per tester and month means two testers never write the same file. The first record adds `/<runs folder>/** merge=union` to `.gitattributes`, so one tester's appends on two branches merge in a local `git merge`. A hosted merge button may not apply that driver. `gin-qa cases renumber` leaves the records unchanged, so a record keeps the case ID it ran under.

JSON output is `{"runs": [...], "problems": [...]}`. `runs` is sorted by `at`, then file, then line; the filters combine, and `--since` keeps records on or after that UTC date. A line that is not a record adds `<file>:<line>: <reason>` to `problems` and is skipped. Text output prints one line per record, `<at> <case> <result> <actor> <run>`, then the problems, or `no runs`. Keys are added in later versions, never renamed or removed.

| Key | Meaning |
|---|---|
| `actor` | `--actor`, else `git config user.email`, else `unknown` |
| `at` | UTC time of the record, `YYYY-MM-DDTHH:MM:SSZ` |
| `bug` | the case's `Bug:` after the result, `""` when none |
| `capability` | the case's capability, as in `gin-qa cases export` |
| `case` | the TC-ID |
| `evidence` | `--evidence` values of `cases result` and `cases bug`; `<run folder>/<tc-id>` for `e2e run`, with the TC-ID in lowercase; the run folder for `tests run`; `[]` when none |
| `hash8` | the case's `hash8` when the result was recorded, as in `gin-qa cases export` |
| `result` | `passed`, `failed`, `blocked`, or `not run` |
| `run` | the case's `Run:` after the result, `""` when none |

### `gin-qa cases due`

`gin-qa cases due <capability> [--change CHANGE] [--all] [--format text|json]` lists the manual cases of the capability to run, in ID order, each with a reason:

- `todo`: the effective result is `not run`, `outdated`, `failed`, or `blocked`. With `--change`, only for cases that pin a requirement the change added or modified (removed ones do not count).
- `regression`: not `todo`, and the case's `Priority:` is in the level of the `- Regression:` line under `## Manual runs` of the guidelines: `none` (default, also when the line or file is missing) lists nothing, `high` lists `critical` and `high`, `high+medium` lists `critical`, `high`, and `medium`. The comparison ignores case and surrounding spaces.
- `all`: with `--all`, every manual case, whatever its result.

Text output prints one `<TC-ID> <reason> <effective result> <title>` line per case, or `nothing due`. JSON output is `{"capability", "change", "cases"}`, where `change` is `null` without the flag and each case is `{"id", "title", "reason", "effective_result", "priority"}`. Exit 0, also when nothing is due or the capability has no manual cases; exit 2 for a usage or environment error, such as an unknown `--change`. See [manual runs](../guides/qa.md#manual-runs-gin-qarun).

`gin-qa e2e run` records each case's result in its case file, the worst over its Playwright projects: `failed`, then `blocked`, then `passed`. `--actor ID` works as in `gin-qa cases result`; each recorded case appends a run record whose `evidence` is `<run folder>/<tc-id>`. A case with no result folder, or an invalid `result.json`, is `blocked`. Its JSON output lists them under `recorded` as `[{"tc", "result"}]`. A recording error is listed under `findings` and does not stop the other cases.

In a workspace, `run.json` of `gin-qa e2e run` and of `gin-qa tests run` also has `checkouts`: one `{"path", "branch", "commit", "dirty"}` row per cloned repository, read from `gin workspace status`. It states the checkout state of the machine that ran the tests, not what an environment deployed. When that command fails, gin-qa prints `gin-qa: checkouts not recorded: <reason>` on stderr, leaves the key out, and the run goes on. Outside a workspace the key is absent.

### `gin-qa tests`

`gin-qa tests` plans, pins, checks, and runs the tests of the automated types declared under `## Automated types` in the guidelines file (`qa.guidelines`). One `### <type>` per type, with `- Tests:` (backticked globs, relative to the repository root, never absolute or containing `..`) and `- Run:` (one backticked command that holds `{junit}` and optionally `{files}` as a whole argument). `e2e`, `manual`, and `parity` cannot be declared: `gin-qa tests` never plans or runs a parity case, and [`gin-qa parity`](#gin-qa-parity) owns it. A declaration error is a finding of `check` and makes the other subcommands exit 2.

- `plan [capability] [--type T]`: `missing` (a case of the type with no `TC: <TC-ID>@<hash8>` line in the type's test files). The other rows are `stale` (a marker whose hash8 is not the case's), and `orphan` (a marker of a case that is gone or of another type). `--format json` adds `types` and `guidelines`.
- `pin <TC-ID>...`: rewrites the hash8 of every marker of each case; writes nothing when any ID fails.
- `check [--type T]`: the declaration errors when there are any; otherwise the `plan` rows, as findings. Without `--type`, it also reports each type with cases and no runner, as [`gin-qa cases check`](#gin-qa-cases-check) does.
- `run --type T [TC-ID|capability ...]`: runs the command from the repository root, without a shell, into `evidence/<UTC stamp>-<T>/` of the QA home (`run.json`, `junit.xml`), which it adds to `.gitignore`. `{junit}` becomes the JUnit file's path and `{files}` the test files of the selected cases. A JUnit test case whose name or classname holds the TC-ID (in any case, `_` read as `-`) belongs to that case. The case records `failed` (a failure or error), `blocked` (skipped), or `passed`, the worst over its tests, and `blocked` with a finding when none ran. When `junit.xml` is missing or unreadable, every selected case records `blocked` with one finding. `--actor ID` works as in `gin-qa cases result`; each recorded case appends a run record whose `evidence` is the run folder. `--format json` prints `{"run", "exit", "findings", "recorded"}`. Exit: the command's non-zero exit, else 1 on findings, else 0; a command not found exits 2.

### `gin-qa parity`

`gin-qa parity {plan,run,accept,verdict} <capability>` compares a legacy system with its rewrite on the same inputs and reads a verdict from the outputs. Every subcommand takes `--repository PATH` and `--format text|json`. Exit codes: 0 ok; 1 findings, a difference, a failed side command, or a `not proven` verdict; 2 usage or environment error. The [`/gin-qa:parity`](../guides/qa.md#parity-proof-gin-qaparity) skill walks the flow.

`gin-qa report` shows the verdict of each capability that has a confirmed legacy folder under `Parity with the legacy system`: the six checks with their state and reason, the masks and tolerances, the accepted differences, and the screens recorded as not compared. A capability with no `parity` case reads `not proven (no parity case)`. Other layouts than SDD have no such section.

#### Declaration

The `## Parity` section of the guidelines file holds `- New:`, an optional `- Legacy:`, `- Legacy environment: <name>; writes: yes|no` (required with `Legacy:`), and an optional `- Malformed inputs: yes|no`. `New:` and `Legacy:` each hold one backticked command with `{inputs}` (a folder of input files) and `{out}` (the folder where it writes one output file per input, named like the input). The command runs from the repository root without a shell, for at most 600 seconds. Without `Legacy:`, the legacy side comes from recorded outputs. `run`, `accept`, and `verdict` exit 2 on a section with an error. `plan` lists it as a finding.

#### Files

All paths are in the [QA home](../guides/qa.md#the-qa-home).

- `parity/<capability>/inputs/`: one input file per entry.
- `parity/<capability>/cases.json`: the manifest.
- `parity/<capability>/fresh/inputs/` and `fresh/cases.json`: the inputs and manifest of the fresh run.
- `parity/<capability>/runs/<UTC stamp>-<kind>/`: one run folder, with `-2`, `-3`, ... when the name is taken. It holds `run.json`, `cases.json`, `EQUIVALENCE.json`, the copied `inputs/`, and the outputs in `legacy/` and `new/`. A canary run also holds `canary.patch`.
- `legacy/<capability>/`: the recorded legacy outputs, for the recorded mode.

#### Manifest keys

The manifest is a JSON object with a `cases` list; `system` and the keys below are optional.

| Key | Meaning |
|---|---|
| `cases[].id` | the entry id: unique across the manifest and the fresh manifest, without `#` |
| `cases[].input` | the input file name, without `/` |
| `cases[].case` | the pin `<TC-ID>@<hash8>` of a parity case; the fresh manifest has none |
| `cases[].legacy` | the recorded output file name in `legacy/<capability>/`; recorded mode only |
| `cases[].mask` | a list of `{"regex": ...}` or `{"bytes": "<from>-<to>"}`, each with a `why`, for a field that varies between runs |
| `cases[].tolerance`, `tolerance` | `{"rel", "abs", "why"}` for numbers printed a little differently, per entry or for all |
| `cases[].approvedDifference`, `approvedBy`, `approvedAt` | written by `accept` |
| `notCompared` | rows `{"screen", "reason", "by", "at"}`, written by `accept` |

#### Subcommands

- `plan <capability>`: lists `missing` (a parity case with no entry), `stale` (an entry whose pin is not the case's current `hash8`), `orphan` (an entry whose pin is missing or invalid, or whose case is gone), `uncovered` (a confirmed legacy screen that no case names and no `notCompared` row covers), and `findings`. A finding is an unreadable or incomplete manifest, a missing input or recorded output, a mask or tolerance with no `why`, a duplicate id, a `Legacy:` reference to a missing file or screen, or a missing `## Parity` section. `--format json` adds `guidelines`. Exit 1 when there is a finding; `missing`, `stale`, `orphan`, and `uncovered` alone exit 0. With no rows, text prints `nothing to do`.
- `run <capability> [--canary PATCH | --fresh]`: runs one kind of run (below). Text prints one `<id> <verdict>` line per entry, the findings, the recorded results, and `run: <folder>`; JSON prints `{"run", "kind", "mode", "exit", "entries", "recorded", "findings"}`. Exit 1 when an entry is `differs` or `missing`. Exit 1 also when a side timed out or exited non-zero, or the comparison failed. Exit 2 when the section is missing or has an error. Exit 2 also when no entry is current, an input or recorded output is not a file, or the two options are combined. Exit 2 when the comparison refuses its input. An entry with a stale pin is skipped and listed under `stale` in `run.json`.
- `accept <capability> <target> --reason TEXT`: a person records an acceptance. A `<target>` with `#` is a screen of a confirmed legacy description, added to `notCompared` with the reason, `git config user.email`, and the date. Any other target is an entry id, which gets `approvedDifference`, `approvedBy`, and `approvedAt`. It exits 2 for an unknown target, an empty or multi-line reason, or no `user.email`. Text prints `accepted <target> (entry|screen) in <manifest>`.
- `verdict <capability> [--source PATH]...`: prints the verdict and writes nothing. `--source` limits the screens to the named `description.md` files, which must be confirmed legacy descriptions of the capability. Text prints the verdict, one line per check, the masks, tolerances, accepted differences, screens not compared, the runs it read, and the lines `does not prove`. JSON has `capability`, `verdict`, `checks`, `masks`, `tolerances`, `accepted`, `not_compared`, `runs`, and `does_not_prove`. Exit 1 on `not proven`.

#### Run kinds

| Kind | What it does |
|---|---|
| `full` | runs both sides, or the new side only in recorded mode, on every current entry; records `passed`, `failed`, or `blocked` on each parity case as `gin-qa cases result` does, with the run folder as `Run` and evidence |
| `canary` | needs an earlier `full` run; runs only the new side with `canary.patch` saved, compares it with the legacy outputs of that run, and records no case result |
| `fresh` | runs both sides on `fresh/inputs/`; needs a `Legacy:` command, and records no case result |

`run.json` holds the kind, the mode (`live` or `recorded`), the start time, the HEAD commit, the commands, the exit of each side, the sides that timed out (`timed_out`), the entries, the stale entries, the base run of a canary, and the exit of the comparison (`compare_exit`). In a workspace it also holds `checkouts`, as in `gin-qa tests run`.

#### Verdict

Each check is `pass`, `fail`, or `gap`, read from the latest run of each kind.

| Check | `pass` | `fail` | `gap` |
|---|---|---|---|
| `Ran` | the full run compared at least one entry and none is `missing` | no full run, nothing compared, or an output is `missing` | none |
| `Same behaviour` | every entry is `same`, or `differs` with an acceptance | no full run, or an entry differs and no one accepted it | none |
| `Screens covered` | every confirmed legacy screen has a current case whose entries read `same` or accepted | none | a screen has no current case, or is recorded as not compared, or the capability has no confirmed folder |
| `Fresh inputs` | the fresh run has at least 10 inputs whose legacy output is non-empty and not in the full run | a fresh entry differs and no one accepted it | no `Legacy:` command, no fresh run, or fewer than 10 inputs count |
| `Canary` | the canary turned a `same` entry into `differs` | the canary changed no entry | no canary run |
| `Comparison self-check` | every run read detected a one-byte change to its legacy outputs | a run did not, or has no self-check, or there is no run | none |

| Verdict | When | Exit |
|---|---|---|
| `proven` | all six checks pass | 0 |
| `partly proven` | no check fails and at least one is a gap | 0 |
| `not proven` | at least one check fails | 1 |

A verdict does not prove four things, and `verdict` prints each as `does not prove`:

- Fields the drivers do not extract are not compared.
- The runs may not have tested the commit being shipped; the verdict lists the commit of each run.
- Screens recorded as not compared are not covered.
- Inputs nobody tried are not covered.

The `parity` step of [`gin ship check`](#gin-ship-check) reads this verdict.

### `gin-qa report`

`gin-qa report [capability] [--out DIR] [--zip] [--format text|json]` writes `index.html` and a copy of each screenshot it shows into a new folder, `evidence/report-<UTC stamp>/` of the QA home by default (`-2`, `-3`, ... when that folder exists). `--out DIR`, relative to the repository, must be missing or empty. `--zip` also writes `<folder>.zip` next to the folder. The command prints the path of `index.html`, then the zip path with `--zip`; `--format json` prints `{"report", "zip", "cases", "moved", "screenshots", "missing_evidence"}`, where `zip` is `null` without the flag and `moved` counts the cases with a `Moved from e2e:` line. A report under the evidence folder adds that folder to `.gitignore`. A run folder named by a case's `Run` line that cannot be read is listed under `missing_evidence` and on stderr, and the report is still written. No test cases in scope, an unknown capability, or a non-empty `--out` exit 2 and write nothing. A `Run` folder written by `gin-qa tests run` is shown as text, not read as e2e evidence.
