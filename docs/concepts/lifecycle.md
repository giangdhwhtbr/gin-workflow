# Lifecycle

Every change moves through the same stages, each closed by a gate. The agent runs the stages; you confirm the design, approve the plan, and choose how to ship. Skills hold the actionable rules (`plugins/gin-workflow/src/skills/<stage>/SKILL.md`); this page explains the model they share. The [architecture diagram](architecture.md#lifecycle) shows it at a glance.

Before the first stage, a repository needs `/setup` once ([Configuration](../reference/config.md)). Each stage starts from the brief of [`gin stage <name>`](../reference/cli.md#gin-stage), which carries the sections of the stage contract that stage needs and the rules of each mode that is on. Without `.agent-workflow/generated/effective-config.yaml`, the brief tells the stage to stop with setup guidance; stages never run setup themselves.

## Stages and gates

| Stage | Does | Closes with | Gate recorded by |
|---|---|---|---|
| `discuss` | Clarifies the requirement one question at a time, proposes approaches, writes the design spec to `.planning/specs/` (a technical design for a technical epic, see [epic kinds](#epic-kinds)), and waits for your confirmation | `requirement_confirmed` | `gin record requirement-confirmed --evidence <spec> --actor <id>` |
| `plan` | First settles each open technical question (`TQ-<n>`) of the design doc, then writes `.planning/plans/<date>-<feature>.md`: tracks with files, interfaces, test-first steps, a provider role, and a model and effort from the model catalog each; waits for your approval, then runs [`gin orchestrate`](../reference/cli.md#gin-orchestrate): the epic, one track bead per plan track, dependencies, provider routes, and the track worktrees when `project.worktree` asks for them | `plan_approved`, then `orchestration_ready` | `record plan-approved --evidence <plan> --actor <id>`; `gin orchestrate` records `orchestration-ready` and sets the epic bead to `in_progress` |
| `execute` | Implements one ready track test-first, gets it reviewed, closes it; repeat per track | `implementation_complete` | derived: every child of the epic that is not a [prep task](#prep-tasks) is closed |
| `ship` | Offers merge, pull request, keep, or discard; runs the one you choose; cleans up; closes the epic | `shipped` | derived: the epic is closed |

Every `record` needs `--actor <id>`; in team mode the actor comes from `git config user.email`. One stage invocation does one stage and stops; it never starts the next one, except that `plan` runs `gin orchestrate` after you approve the plan. In team mode `/gin:orchestrate` stays a separate stage that runs the same command. `workflow` reads the state and runs the stage that comes next. Each feature uses its own `--workflow-id` (for example the spec's topic slug) so gates from different features do not mix; without one, `default-workflow` is used.

On Claude Code, `/gin` is a router over these stages. It reads the state, invokes one stage after another, and changes no gate or evidence rule. It stops at a decision of yours, at a hold, at a track that needs a person, and in team mode at a pull request gate or at a step that stays with the member. The [Claude Code guide](../guides/claude-workflow.md#running-a-workflow-with-gin) covers its sessions.

In a workspace, each plan track names its `Repo:` and `gin orchestrate` creates the worktree of that child repository under the parent's `.planning/worktrees/` ([workspace guide](../guides/workspace.md)).

`gin state` evaluates the gates and routes to exactly one stage, or holds at `progress` with evidence and remedies when the work is blocked, a capability is disabled, or an approval is missing. It also holds when a gate is `unknown` because the task tracker or the event log cannot be read.

`/roadmap` runs before the stages and records no gate; its epics enter `/discuss <epic-id>`. It proposes the way of working, writes the project deadline and story points per epic (days follow from the measured pace), and reports the forecast; with `--milestone <id>` it plans a dated milestone over those epics on its own lanes with a `Spec ready by:` date and an integration point; `/discuss` scores every workflow in a `Points:` line of its spec, written to the epic once the spec is confirmed, or by `gin orchestrate` when it creates the epic; see the [milestone reference](../reference/cli.md#gin-milestone) and the [roadmap skill](../reference/skills.md).

With the SDD layout, a business analyst prepares the inputs of `discuss` and uses the spec after it; none of this records a gate. Before `discuss`, `/gin-ba:capture` writes a legacy description and `/gin-ba:mockup` writes an interactive mockup into a dated asset folder. Once the BA confirms the inputs, the skill that wrote the folder runs `gin specs assets confirm`, which sets `Confirmed:` to the current date. `discuss` cites only confirmed folders. After the spec, `gin specs export` writes it as a printable SRS and `/gin:explain` writes an interactive page. See [Business analyst](../guides/ba.md).

Epic comments are advisory, and no gate reads them. When `ship` closes an epic, it adds a `[gin ship]` comment to every open or in-progress epic that depends on it. That comment names the merge commit and the design doc. When `/roadmap` re-runs and the roadmap entry of an `in_progress` or adopted epic changed, it adds a `[gin roadmap]` comment that lists the differences. Execute adds a `[gin question] <track>: <question>` comment when the spec and plan do not answer a subagent's question. It resumes the track when a newer `[gin answer] <track>: <answer>` comment exists, and `/gin:progress` lists unanswered questions. The BA adds `[gin accept] <epic>: <what was checked>` once per epic. When a team with a `ba` member ships an epic without it, ship warns and continues. The bead itself stays unchanged. `/discuss <epic-id>` reads the description, then the comments in time order, and summarises its current understanding. It asks you to confirm that summary before it continues. When the epic had comments, the spec ends its `## Goal and scope` section with `Comments considered: <count>, latest <timestamp>`. `plan` summarises the comments newer than that line and asks whether to return to discuss. The markdown task backend has no comments.

`/gin:progress` is read-only. Besides task status, blockers, and waivers, it reports the milestone forecast, epics grouped by area or repository with those waiting on another area, spec status, and QA state. In team mode it also lists open pull requests that wait for approval (`gin team pending`). It prints `approvals unknown: <cause>` when the host cannot be read.

### Standalone beads

A pre-existing bead can skip discuss and plan: claim it first (`task update <bead> --claim`, because with the beads backend `record` sets it `in_progress` and `--claim` then refuses an unassigned bead). Then record it as its own epic with `record orchestration-ready --workflow-id <bead> --epic <bead> --evidence <bead> --actor <id>`, and pass `--workflow-id <bead>` to every later call. The bead's description and acceptance criteria stand in for the spec and plan, so `requirement_confirmed` and `plan_approved` count as satisfied while the bead has no children; no waiver is needed. `implementation_complete` is then the bead itself closed, and after the merge `record shipped --workflow-id <bead> --evidence <merge commit> --actor <id>` marks it shipped.

### Epic kinds

An epic has one kind: `capability` (the default), `technical`, or `parity`. The kind decides what `discuss` writes, what `specs lint` requires, and which approval policy the `requirement_confirmed` gate uses.

| Kind | Use it for | Spec | Approval |
|---|---|---|---|
| `capability` | New or changed behavior that users see | User stories, and with the SDD layout a spec delta, use cases, and activity diagrams | The `capability` policy |
| `technical` | Work with no user-visible behavior, such as a platform or integration epic | A technical design (`gin specs template technical-design.md`) with no user stories | The `technical` policy |
| `parity` | A 1-1 port of legacy behavior that a BA already captured | A spec that cites the confirmed legacy folders on a `Parity with:` line and writes stories or REQs only for the deltas | The `parity` policy |

The epic bead's `kind:<kind>` label is the source. `/roadmap` writes a `Kind:` line per epic and the label on the epics it creates, and `discuss` asks once for an epic without the label. The spec repeats the kind on a `Kind:` line: in the design spec with the legacy layout, in `01-proposal.md` with the SDD layout. A capability spec may omit the line. An epic without a label counts as `capability`.

`gin record requirement-confirmed --workflow-id <epic>` refuses a label and a spec line that disagree, an unknown kind, and two `kind:` labels. It also refuses a tracker it cannot read, with the message `cannot read the kind of epic <id>: <cause>`. Outside team mode, a missing Beads database counts as an epic without a label. Changing the kind after the spec is confirmed needs a new `discuss`.

The spec rules per kind are in the [CLI reference](../reference/cli.md#gin-specs) and, for the SDD layout, in [SDD](../guides/sdd.md#epic-kinds). The approval policy per kind is in [Team mode](../guides/team.md#approval-policies). The discuss steps per kind are in the `epic-kinds` reference of the `discuss` skill.

## Prep tasks

A prep task is pre-discuss work on an epic: a capture, a mockup, a spike, or a question that a member finishes before the spec is written. It is a child bead of the epic with the labels `prep` and `prep:<type>`, where the type is `capture`, `mockup`, `spike`, `question`, or `other`. It is created with `--no-inherit-labels`, so it does not copy the epic's labels. `prep` is a reserved label: a bead that also has a `track:` or `req:` label counts as a track, not a prep task.

The tech lead runs `/gin:allocate <epic>`, or `/gin:allocate --milestone <id>` for every epic of a milestone. The skill proposes tasks from its prep catalog, assigns them to members who hold the matching role, and creates them once the lead confirms the table. In team mode it stops unless `team.beads_sync` is set ([team mode](../guides/team.md#prep-tasks)). Every member must update gin before the lead runs it, because an older gin treats a prep task as a track.

A prep task is not implementation work, and the stages treat it so:

- `implementation_complete` counts every child of the recorded epic that is not a prep task. An epic whose only children are prep tasks behaves as an epic without children.
- `gin record orchestration-ready --epic <prep>` is refused with `orchestration-ready refused: <id> is a prep task, not implementation work`.
- `gin goal` and the milestone forecast (`remaining_days`) ignore prep tasks.
- `execute` skips prep tasks. `discuss` warns about open ones and continues.
- `task close` needs no review ledger for a prep task that has none in the main checkout or in any worktree. One that has a ledger follows the normal rule, and a path it cannot read counts as a ledger. The guard reads `project.review_ledger` from the main checkout's configuration for every bead.
- `ship` lists closed prep tasks as closed without review. It closes open ones with `not needed: <epic> shipped` before the epic, because `bd` refuses to close an epic with an open child.

The assignee closes the task with `gin task close <id> --reason "<output>"`. Where to find prep tasks is in the [BA guide](../guides/ba.md#prep-tasks).

## Execute and review

- On Claude Code, `/gin:execute` with no id runs the ready tracks that need no person in one workflow run, then repeats until none is ready. `/gin:execute <id>` runs one track in the session. The session also runs the loop below on other harnesses, with workflows disabled, and with the review ledger on. A run leaves each track in one of five end states: `approved` (closed once `gin execute close` checks its commits and review), `needs_clarification`, `changes_requested`, `failed`, or `blocked`. The commands are in [`gin execute`](../reference/cli.md#gin-execute).
- The main session first resumes a track of the epic left `in_progress` (`gin task list --parent <epic> --status in_progress`); otherwise it picks a ready task (`gin task ready`), claims it (`task update <id> --claim`), and runs `gin rules --files <scope>`. On Claude Code and Antigravity it implements no track itself: it spawns `gin:developer` at the model and effort that `gin routes dispatch` returns. The developer gets a bounded context: track text, file scope, rules output, worktree path, and validation commands.
- The developer follows the rules output, reads the shape appendix for `project.shape`, writes the failing test first, implements, and keeps the command output as evidence. It reports `done`, `needs_clarification`, `failed`, or `blocked`.
- `failed` escalates one step with `gin routes dispatch --escalate`: the next model at the same effort, or the next effort at the strongest model. `needs_clarification` is answered from the spec or plan at the same route. At the top of both lists, on `blocked`, or on a question the spec and plan do not answer, the bead stays in progress with a note and you decide.
- On Codex, OpenCode, and Copilot the session implements the track itself; [Providers](providers.md#independent-review) lists the steps per harness. A track routed to the `qa` provider role follows the `qa-track` skill.
- Review runs inside `execute`, per track; it is not a router lifecycle stage, and `gin state` has no review gate. `ship` checks the approvals instead.
- With `project.review: independent`, review is independent of the implementer's session; [Providers](providers.md#independent-review) defines it. With `self_check` (`easy`) no reviewer runs. Findings are answered one by one with the `review-response` skill, with no silent dismissal, for at most `routing.review.max_cycles` cycles. A review blocks only on wrong behaviour, an unmet acceptance criterion or requirement, a security defect, or data loss; everything else is a note and starts no new cycle. The reviewer returns a `spec` verdict and a `code` verdict.
- Outside team mode, a track that changes only documentation, and a track on the weakest model at effort `low`, are self-checked. `ship` then reviews the whole branch once. [`gin reviewer`](../reference/cli.md#gin-reviewer) picks the mode and counts the cycles.
- Without the review ledger (`project.review_ledger: false`, the default for `easy` and `standard`), the reviewer reports the two verdicts and findings, and nothing is written under `.planning/reviews/`; the review is recorded as an event instead. The track's close reason names the verdicts, the reviewer, the cycle count, and the finding count. In team mode agents review each track, and a person reviews the lane's pull request. With the ledger on (`strict`), findings and approvals are recorded in it (the procedure is in `plugins/gin-workflow/src/skills/review/ledger.md`).
- Where a track works follows `project.worktree`: `always` gives each track a worktree, `parallel` only a plan with a parallel execution strategy (otherwise tracks commit on `feat/<topic>`), and `never` creates none. In team mode a member runs a lane, the tracks of one plan that share a `Lane:` line, on one branch `feat/<topic>-<lane>` in one worktree, which `gin team claim` creates; only team mode pushes that branch. Otherwise `ship` merges track branches into `feat/<topic>`.
- When tests pass and review approves, the agent closes the track bead. Closing a track needs no merge; it unblocks the dependent tracks. With `project.review_ledger` on, `task close` refuses a track whose ledger has no live approval unless `--waive-review` records why.
- The feature branch is committed and pushed. The agent never reports "waiting for PR merge" without a real pull request link; it offers to request a pull request or to continue with the next track.

## Quality gates and handoff

Quality checks are mechanical, so there is no separate verification step: git hooks run them without spending agent tokens (`gin hooks install`; `/setup` runs it):

1. `pre-commit` runs `lint` and `typecheck` from `verify.checks`.
2. `pre-push` runs `test`, plus `build` at `standard` rigor and `e2e` at `strict`, when the pushed branch is the checked-out HEAD. It stops at the first failure, and it reuses a passing `gin evidence run` record for the same tree.
3. CI is the backstop for large projects: nothing in `ship` proves a hook ran.

`verify.run_at` decides where the full suite runs ([config](../reference/config.md#verifyrun_at)). It defaults to `push` for `easy` and `standard` rigor and to `track` for `strict`.

- `track`: `gin evidence run` before each review request, and a baseline run in a new worktree.
- `push`: a track runs only the tests of what it changed. `ship` runs `gin evidence run` once on the feature branch before the merge or the pull request push.
- `host`: gin runs no suite, the pre-push hook runs nothing, and the host CI owns the tests. `/setup` asks whether the host runs CI on pull requests.
4. `ship` runs a few plain steps instead of re-running the suite. With the review ledger on, every closed track validates (`--in-history`), `render --check` shows no drift, and nothing but spec and review artifacts changed after the newest approval. With SDD, it runs `specs lint` and `specs trace`. A failure stops `ship` and reports; it does not retry. Failures go to `debugging`.

The agent still checks, per track during review, that each spec and plan requirement the track delivers is met in the code, not just the diff.

| Claim | Requires | Not enough |
|---|---|---|
| Tests pass | test output with 0 failures | an earlier run |
| Bug fixed | the original symptom's test passes, red then green | code changed |
| Agent completed | the diff checked | the agent says so |
| Requirements met | the checklist checked | tests passing |
| Waiting for PR merge | a pushed branch and a real PR link | uncommitted code |

At handoff the agent reports what changed, what was validated and what was not, waived gates with reasons and follow-up beads, the bead status, remaining risks, and the next commands.

## Ship

`ship` requires `implementation_complete` and a terminal review state, and runs the plain steps above. Under the SDD layout with gin-qa installed, `ship` also runs `gin-qa cases check`, stops on missing or stale cases (only warns with `project.qa_check: warn`; `off` skips the check), and otherwise reports the check as skipped. `gin orchestrate` follows the same key when it reports each requirement whose missing, stale, or obsolete cases no qa track owns. `ship` then offers four options for a named branch: merge locally, push and open a pull request, keep the branch, or discard (typed confirmation). Merging, opening a pull request, and force-pushing each need your explicit approval. The skill runs `gin ship check`, you pick an option, and one `gin ship` command runs it (steps: [`gin ship`](../reference/cli.md#gin-ship)). `gin ship merge`, or `gin ship close` after a pull request merges, cleans up and closes the epic, which marks `shipped`. In a workspace ship integrates one repository at a time, the parent last; for a standalone bead, `record shipped` carries one merge commit per repository in `--evidence`.

With the Beads backend, `state` warns when `implementation_complete` holds and the epic has `[gin learn]` comments newer than the last commit to the knowledge directory. With the markdown backend, it warns when no commit has touched that directory since `orchestration.ready`. Committing the knowledge records (see `learn`) clears it.

Every stage posts what it learns as `[gin learn] <stage> <track-id|->: <fact>. Evidence: <ref>` on the bead. Before a bead exists, it writes the line under `## Learnings` of the spec or plan. `ship` writes the knowledge records before it offers the options.

## Batch discuss

`/gin:batch-discuss` runs the discuss stage for several epics in one sitting. It needs Beads, the legacy layout, and no team mode. Each epic gets its own worktree and branch, so the epics do not share files.

A run drafts each spec in a separate agent and sorts every open point into one of three classes:

- Evidence: the agent answers it and cites a file line, a command output, or a bead id. A second agent reopens each citation, and a citation that does not show the answer turns the point into a question.
- Assumed: the agent decides it and writes the decision under the spec's assumptions.
- Asked: the agent offers two or three options with its recommendation first, and you answer it.

You get one question list for all epics. Answer with one reply, and any question you leave out takes its recommended option. The next run redrafts the epics whose corrections, or answers that are not the first option of their question, are newer than the draft. Once no question is open, a review table shows each spec, its assumptions, and its citations. You approve all, approve all except some, or correct a spec.

The gate stays with you. `requirement_confirmed` is recorded for each approved epic, from that epic's worktree, with you as the actor. An agent never records it.

`gin batch report` sums what each run measured: the points in each class, the rejected citations, and the corrections and answers you changed in review. Commands, steps, and output: [`gin batch`](../reference/cli.md#gin-batch).

### Batch plan

`/gin:batch-plan` does the same for the plans of epics whose spec is confirmed. An epic whose dependency is still open waits and cannot be chosen. Each plan is drafted in the epic's worktree, and the open technical questions of the spec are asked in the same list; your answer is written as a `Decision:` line under the question in the spec.

For each plan you approve, the run records `plan_approved` with you as the actor, then runs `gin orchestrate` from the epic's worktree. The track beads and the route manifest land in the main checkout, so `/gin:schedule` and `/gin:execute` find them there. A scheduled run reuses the epic's worktree instead of checking out the branch again. Steps: [`gin batch`](../reference/cli.md#gin-batch).

## The quick path

`/quick` is for a small, low-risk change: no spec, plan, beads, or gates. `gin quick-check --changed-files N --modules M` decides:

- `allowed`: within `quick.max_files` (default 5) and one module. The agent implements, runs the verify commands for the rigor, and reviews (self check under `easy`, independent otherwise), then records `quick-completed`.
- `escalate`: too large; use the full lifecycle.
- `refused`: `strict` rigor without a `requirement_confirmed` waiver.

`/quick` commits on the current feature branch, or on a new `quick/<slug>` when started on `main`/`master`. In solo mode it never pushes. In team mode, on a new `quick/<slug>`, it pushes, opens a pull request that needs ship approval, and records the run on the epic or the active milestone (see [Team mode](../guides/team.md)). See [Use cases](../guides/use-cases.md#small-change).

## Waivers

A gate is never removed: it is satisfied, or waived on the record with `gin unblock`. A waiver is a `gate.waived` event bound to the current scope hash.

| Class | Gates | Waiver |
|---|---|---|
| Process | `requirement_confirmed`, `plan_approved`, `orchestration_ready` | the agent may waive with a stated reason |
| Safety | `review_approved` | needs a follow-up bead (`--follow-up`); asking a person first is a convention the CLI does not check. In [team mode](../guides/team.md) the CLI requires a team member who holds the gate's approval role when `team.approvals` sets one |
| Not waivable | `implementation_complete`, `shipped` | facts, not formalities |

`review_approved` is not a routing gate; it is classified so that skipping independent review is recorded like any other waiver. `unblock --clear-blocker` clears a recorded blocker.

## Approvals

You approve the design (confirmation), the plan, production-impacting parallel work, disabling worktree isolation or running on the current branch, data moves, changes to scope or execution strategy, and every merge, pull request, or force-push. An approval is recorded before the action and stays valid while the approved scope is unchanged.

## Variations

- With the SDD layout (`artifacts.layout: sdd`), `discuss` writes a change folder with REQ-IDs instead of a dated spec, tests carry the REQ-IDs, and `ship` archives the change into the living specs. See [SDD](../guides/sdd.md).
- In team mode (`team:` configured), gates are proven by merged pull requests. The right roles approve them or, with `team.approvals.<gate>: host`, the host's branch protection does. Tracks carry `Area:` and `Owner:`, and beads are claimed per member. A member with no technical role gets business questions only in `discuss`, and `plan` settles the technical questions it leaves. See [Team mode](../guides/team.md).
- Epic kinds (`capability`, `technical`, `parity`) change the spec `discuss` writes, the lint rules, and in team mode the approval policy; see [epic kinds](#epic-kinds).
- `easy` rigor skips worktrees and uses a self check; `strict` rigor always isolates and requires a review ledger.
