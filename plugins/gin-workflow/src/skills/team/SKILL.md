---
name: team
description: Use in a lifecycle stage when `project.team.enabled` is true — member identity, PR-proven gates, track areas and owners, claims, Beads sync.
user-invocable: false
---

# Team Mode

Each gate is proven by a merged pull request, and each lane has one owner who claims, delivers, and ships it.

Applies only when `gin state --format json` reports `project.team.enabled: true`. `project.team.me` is the member behind `git config user.email`; when it is null this clone cannot record gates or claim tracks: stop and point to `/gin:team-setup`. `team` commands run as `gin team <command>`; exit 1: findings or a rejection to report, exit 2: an identity, usage, or host problem to fix first. Tracks are delivered in lanes: read [references/lanes.md](references/lanes.md). In a workspace, also follow [references/workspace.md](references/workspace.md).

## Gates
- Ask the user for explicit approval before you open or merge a pull request, and give the PR link or the merge commit in the handoff. Commands and settings per host: [references/hosts.md](references/hosts.md).
- `record`, `unblock`, and `orchestrate` take the actor from the git email; omit `--actor`.
- A gate with a policy in `team.approvals` (roles, `{all, any}`, `area_lead`, or `host`) is recorded with `--evidence <PR/MR URL>`. `record` checks that the PR is merged (open is fine for `ship`) and approved by a member holding a listed role, never by its author; `{all, any}` needs each `all` role.
- Exit 1 lists missing approvals: report them; never switch evidence or waive a gate.
- With `host`, ask no approver: `record` and `team check` check only that the PR merged in a known repository; the host's branch protection enforces approvals.
- `team check --gate <gate> <url>` re-verifies a teammate's gate without recording it.
- With Beads, `record` mirrors the proof into the epic bead, where a teammate's `state --workflow-id <epic>` reads it. A `warning:` from `record` means the gate is recorded only locally: report it.

## discuss
When `team.approvals.requirement_confirmed` has a policy, spec review is `pr`. With `project.layout: sdd`, follow the `pr` flow of the `sdd` skill. Otherwise commit only the spec file on `spec/<topic>`, push, and open a PR; once it is merged, record `requirement-confirmed --evidence <pr-url>` (`--spec <path>` if it changes several).

When `project.team.me.technical` is false:
- Ask only business questions: purpose, users, rules, edge cases, validation, acceptance criteria, scope.
- Propose no approach or technical design, and never ask the runner to choose or confirm a technical option.
- Write each technical point as `- TQ-<n>: <question>` under `## Open Technical Questions` of the design doc (the spec, or `03-design.md` with the SDD layout), not as an assumption; plan resolves them.

## plan
- Each track's Metadata adds `Area: <area>`, `Lane: <lane>`, and `Owner: <member email>` (optional with `team.beads_sync`). Reassigning a track means a new plan PR.
- A track's files stay inside its area; split a track that crosses areas. No file is in two tracks.
- A plan may declare lanes their owners plan; leave `(lane <name>)` questions to them.
- `team check-plan <plan>` must exit 0 before you ask for approval.
- With a `plan_approved` policy, commit only the plan on `plan/<topic>`, push, and open a PR. It also carries the design doc's new `Decision:` lines and, with the SDD layout, the filled `03-design.md` sections. After it merges, record `plan-approved --evidence <pr-url>` (`--plan <path>` if it changes several).

## orchestrate
- With `team.beads_sync`, the lead runs `gin orchestrate` once for everyone, with `team sync` before and after.
- Without it, each member creates beads only for the tracks they own.

## execute
- Run `team deps` first: it closes the `external:` beads whose work has merged.
- Pick from `team ready`, which marks expired claims you may take over, and run `team claim <bead>`. Exit 1: someone else holds an unexpired lease, or you may not own the lane's areas; pick another. Without `team.beads_sync` the claim is advisory.
- Out of quota or away: the assignee or area lead runs `team handoff <bead> <email>` (or `--release` to the pool) from the main checkout, and the new owner `team takeover <bead>` in theirs. Both move the lane; the plan's `Owner:` stays.
- In the lane worktree, `team deps --bead <bead>` must exit 0 before each track; exit 1 names the merge commit to merge in.
- Commits follow `team.commit_convention`.
- With `team.beads_sync`, run `team sync` after closing a bead.

## review
A track is reviewed as outside team mode, by the agent `gin reviewer` picks: no PR and no other member. With `project.review_ledger: true`, `init` takes `--actor-id` from `team whoami` and `start-review` the `actor_id` of `gin reviewer`, so the ledger refuses the owner. A member with a `team.approvals.ship` role reviews the lane's PR at ship; the owner answers there (`review-response`).

## ship
- Ship delivers one lane in one PR and needs only the tracks it delivers closed, not `implementation_complete`. A member ships only their own lanes.
- With a `team.approvals.ship` policy, `gin ship` offers only the PR and keep options.
- After `gin ship pr`, ask for approval of the latest commit (with roles, from that role). A later push needs a new approval.
- Before merging, run `gin team check --gate ship <pr-url>` (a child PR: from its lane worktree). Stop if it reports reasons; on `approvals still syncing`, retry. Merge per host rules (CODEOWNERS, branch protection).
- After the merge, run `gin ship close`; it closes no bead.
- Once merged PRs list every track, an area lead runs `gin team complete <epic>`. Exit 1 lists what is missing: report it and wait.
