# Lanes

A lane is the tracks of one plan that one member does in one repository, delivered from one branch, one worktree, and one pull request at a time. Read this in team mode.

- Branch: `feat/<topic>-<lane>`. `<topic>` is the plan file name without its date and without `.lane-<lane>`; for an SDD plan `<change>/04-plan.md` it is the change folder name.
- Worktree: `.planning/worktrees/<epic>-<lane>`.
- A track bead without a `Lane:` line is its own lane `t<N>`, with `feat/<topic>-t<N>` and `.planning/worktrees/<bead>`.

## Plan

- Every track's Metadata has `- **Lane**: <name>`: lowercase letters, digits, and `-`, never `t<digits>`; usually the area name. The tracks of a lane share `Owner:` and `Repo:`; a lane may span areas its owner may own.
- Add `## Contracts` before `## Tasks`, with one entry per interface that a track of one lane produces and a track of another consumes. An HTTP endpoint lists method, path, request, response, and error codes; anything else lists its exact names and types. The consuming track names the entry in its Interfaces and does not depend on the producing track. An entry changed after approval goes through a new plan PR.
- A track depends on a track of another lane only when it needs that lane's merged code, such as an end-to-end QA track.
- To leave a lane's tracks to its owner, who writes them in a lane plan, add `## Lanes` before `## Contracts`, with one `### Lane <name>` per lane:
  ```markdown
  ### Lane be
  - **Owner**: em@corp.com
  - **Area**: backend
  - **Repo**: services/api
  - **Scope**: the login API and its tests
  - **Acceptance criteria**: POST /login answers 200 with a session and 401 on a wrong password
  - **Contracts**: produces `POST /login`
  ```
  Repeat `Area:` per area; `Repo:` only in a workspace; `Depends on lanes:` only when the lane's tracks need another lane's merged code. A plan with `## Lanes` needs no track. When the lead does plan a declared lane, its tracks have the lane's owner and repository.
- Answer only the technical questions that concern more than one area. Write a question for one lane as `- TQ-<n> (lane <name>): <question>` and leave it open for the lane's owner. `gin record plan-approved` accepts it only when the plan declares the lane, so pass `--plan <path>` with the PR URL. With `area_lead`, the lead of each declared lane's area approves the plan PR.

## Orchestrate

`gin orchestrate` creates every bead below; do none of it by hand.

- A track bead has the labels `track:<N>`, `area:<area>`, and `lane:<lane>`, its owner as `--assignee`, and the line `Lane: <lane>` after its `Plan:` line.
- A dependency inside a lane is `gin task dep add <blocked> <blocker>`. A dependency on a track of another lane is a bead titled `external: <plan path>#<N>` that blocks the dependent track, with and without `team.beads_sync`. `gin team deps` closes it when a merged PR lists that track.
- A declared lane without tracks gets one lane bead under the epic with `--no-inherit-labels`, titled `Lane <name>: <scope>`, with the labels `lane:<name>` and `area:<area>` per area, `--assignee <owner>`, and the description lines `Plan: <plan path>, Lane <name>` and `Lane: <name>` (in a workspace also `Repo: <path>`). It is not a track: no `track:` label and no route.
- Each lane named in `Depends on lanes:` gets one bead titled `external: <plan path>#lane-<name>`, which the dependent lane's tracks will depend on. `gin team deps` closes it when lane `<name>` has no open bead and merged PRs list every track of it.

## Lane plan

- `gin team ready` lists your lane bead. Claim it, then use the `plan` skill for the lane in the lane's worktree: record no gate and ask no other member.
- Write it next to the lead's plan as `<lead plan stem>.lane-<lane>.md`, with `Spec: <design doc path>` under its title and tracks in the schema of the `plan` skill, numbered from 1. Every track has the lane's `Lane:`, `Owner:`, and `Repo:`, one of its areas as `Area:`, and files inside that area; it uses only the `## Contracts` entries the lane's `Contracts:` names.
- Ask the user about each `- TQ-<n> (lane <lane>):` question of the design doc as the plan stage does, and write `Decision: <answer>` under it. Leave every other question alone.
- `gin team check-plan <lane plan>` must exit 0. It checks each track against the lane's declaration, and reports a lane question without a decision, a malformed question line, and a `Spec:` path outside the repository.
- Then commit the lane plan and the design doc on the lane branch; when the lane's `Repo:` is a workspace child, on the parent's `feat/<topic>` instead. The lead reviews them with the lane's PR.

## Lane orchestrate

Use the `orchestrate` skill with `gin orchestrate --plan <lane plan>` in the lane worktree. It refuses while `gin team check-plan <lane plan>` exits 1.

- It creates a bead for each track of the lane plan that has none with the line `Plan: <lane plan path>, Track <N>`: under the epic with `--no-inherit-labels`, as in Orchestrate (in a workspace also with `Repo:` and `Reads:`).
- It adds the dependencies between them, and makes each track depend on the `external: <lead plan path>#lane-<name>` beads of the lane.
- It resolves the routes of these tracks only, as `gin routes resolve` does, and merges them into the workflow's assignment manifest.
- When every track has its bead, it closes the lane bead with the reason `planned in <lane plan path>: <track bead ids>`. It records no gate. After a failure, run it again: it creates only the missing beads.

## Execute

- `gin team claim <bead>` claims the bead's lane with every open track of it, and creates or reuses the lane's worktree. Claim again at the start of each track: it renews the lease and marks that track in progress.
- Run the lane's tracks in dependency order in that worktree. The reviewed diff of a track runs from the lane branch's head when the track started to the track's last commit. After the track closes, `git push -u origin feat/<topic>-<lane>` and go on to the next one; open no PR.
- `gin goal --workflow-id <id>` covers the tracks assigned to you; `--lane <name>` picks one lane and also covers its unassigned tracks. It leaves out tracks that need a human or wait for another lane to merge. For a lane not planned yet it prints `No goal: lane <name> has no tracks yet; run /plan for it.`
- When the lane's PR has merged and tracks remain, the next `gin team claim` starts the branch again from the default branch. If the host kept the merged branch, delete it on origin before the next push. If the claim reports commits made after the merged PR, merge `origin/<default>` into the branch. Never force-push.

## Ship

- With a lane plan, `gin team check-plan <lane plan>` must exit 0 before the PR.
- Deliver the closed tracks of the lane that no merged PR lists yet; each needs its review approved or waived. Open tracks stay for a later PR of the same lane.
- `gin ship pr` writes the PR body: `Plan:` with the plan path (the lane plan path for its tracks), `Tracks:` with every delivered track number (`gin team deps` and `gin team complete` read both), `Beads:`, and one line per track under `## Tracks`. It refuses when the delivered tracks name several plans.
- A fix the PR reviewer asks for is committed on the lane branch and pushed. With `project.review_ledger: true`, first reopen the last approved track and have it reviewed again.
- `gin ship close` removes the lane worktree when the lane has no open track. Run inside that worktree, it leaves it and prints the `gin worktree cleanup` command to run from the main checkout.
