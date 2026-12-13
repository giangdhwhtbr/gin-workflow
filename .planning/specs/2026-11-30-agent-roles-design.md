# Team roles run by agents

Epic: gin-workflow-agent-roles
Kind: technical
Points: 5 (one guide and one contract page in two languages, one member field, two JSON keys, one doctor warning)
Status: draft for user review.

## Goal and scope

A team can give a role to an agent under the same gates and the same approval record as for a person.

Team mode already identifies a member by the git email of the session and an approver by the host login (`workflow_core/team.py`). Nothing in it knows whether a member is a person or an agent, and two facts make that matter:

- A gate without a policy is recorded on the git email alone. The defaults of `requirement_confirmed` and `ship` are `[]`, which is no policy.
- `gin team pending --format json` reports what is still missing as text (`"missing approval from one of be_lead"`), which a program cannot act on.

In scope:

- An optional `agent: true` on a team member.
- A `gin team doctor` warning for gates that an agent could pass alone.
- A `missing_roles` key in the rows of `gin team pending --format json`.
- A contract page for the JSON of `gin state`, `gin milestone`, and `gin team`.
- A guide on agents as team members.

Out of scope:

- A control plane or a scheduler of agents.
- New policy values, and any change to a default policy.
- Refusing a gate because the actor is an agent. The team sets that with its policies.
- Dispatch to other harnesses.

## Approach

### Member field

`team.members[]` accepts `agent: true`; the default is false. `gin team whoami --format json` adds the key `agent`. No gate reads the field.

### Doctor warning

`gin team doctor` warns, and never fails, when the team has at least one agent member and one of these holds for `requirement_confirmed` of a `capability` epic or for `ship`:

- the gate has no policy, or
- every holder of the roles its policy names is an agent.

The warning names the gate and points to the guide.

### Missing roles as ids

Each row of `gin team pending --format json` gains `missing_roles`: a list of objects `{"roles": [<role id>, ...], "area": <area id or null>}`. One object means one approval is still needed from a holder of any of the listed roles, for that area when one is set. The key is an empty list when nothing is missing or when the row has no gate. The `missing` text stays as it is.

### JSON contract page

`docs/reference/json.md`, with `docs/reference/json.vi.md`, lists the keys of `gin state --format json`, `gin milestone list --json`, `gin milestone show --json`, and the `gin team` subcommands that print JSON (`check`, `pending`, `whoami`, `ready`). It states the rule: keys are added, never renamed or removed. The page is linked from the docs navigation, the README table, and `docs/reference/cli.md`.

### Guide

`docs/guides/agent-members.md`, with its `.vi.md`, covers:

- One host account per agent, added to `team.members` with its `login` and `agent: true`. gin reads no token; the agent's session uses its own login of the host CLI (`gh`, `glab`, `gt`, or `aws`).
- A git identity per session: the session's `user.email` is the member's email, set for that checkout or worktree and not globally.
- A policy for every gate. The guide shows a config in which `requirement_confirmed` of a capability epic and `ship` name roles held by people, and explains why a gate without a policy is open to any member.
- Which gates suit an agent: plan approval by an area lead agent, the per-track review, and lane work.
- Unattended lane runs: `gin team claim`, then `gin goal --lane` in a Claude Code session.
- Scheduled Claude Code sessions: only what is verified while building this epic. Scheduled tasks run as cloud sessions that clone the repository and use the skills committed to it. Whether an installed plugin and the `gin` CLI are available there is checked first; when they are not, the guide says so and names a session on a machine the team controls as the way to run a lane.

### Compatibility

- `agent` is optional, so existing team configs stay valid.
- `missing_roles` and `agent` are added keys. gin-console and the team's own tools keep reading the old ones.
- Solo projects are not affected: every change is under team mode or in the docs.

## Risks and rollback

- The guide is read as leave for agents to approve product decisions. It opens with the two gates that stay with people and with the config that enforces it.
- A git email is self-declared, so a session can still record a gate that has no policy. The doctor warning makes that visible; closing it is a policy the team sets.
- The contract page drifts from the output. A test compares the documented keys with real output.
- The change is checked on the team's project before the release that carries it.
- Rollback: revert the merge. A config that already holds `agent: true` would then fail validation, so the release note says to remove the field first.

## Testing

- Schema: a member with and without `agent`; a value that is not a boolean is refused.
- `gin team whoami --format json` holds `agent`.
- `gin team doctor`: no warning without agents; a warning for a gate without a policy; a warning when only agents hold the policy's roles; no warning when a person holds one of them; exit code unchanged.
- `gin team pending --format json`: `missing_roles` for a role list, an `any` and `all` policy, an area lead, a `host` policy, and a track row; the existing `missing` assertions stay green.
- Contract test: every key the page lists for a command appears in that command's output on a fixture, and every key in the output is on the page.
- Docs: both new pages and their `.vi.md` are in the navigation and the README table; `gin docs check` passes.
- The team test suite stays green.

## Open Technical Questions
