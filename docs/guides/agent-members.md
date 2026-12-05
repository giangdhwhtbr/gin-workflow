# Agents as team members

An agent that works on your project is a team member with its own account, its own git email, and its own roles. This page shows how to add one without giving it the two gates that belong to people. It needs [team mode](team.md).

## Gates that stay with people

`requirement_confirmed` and `ship` stay with people when the config names only roles that people hold. The config below is one: `requirement_confirmed` needs a `ba`, `ship` needs a `qe`, and the only agent holds neither role.

```yaml
team:
  host: github
  members:
    an@example.com: {roles: [ba], login: an-ba}
    lan@example.com: {roles: [qe], login: lan-qe}
    binh@example.com: {roles: [be_dev], login: binh-dev}
    be-agent@example.com: {roles: [be_lead, be_dev], login: gin-be-agent, agent: true}
  areas:
    backend: {paths: ["services/**"], lead: be_lead, roles: [be_dev]}
  approvals:
    requirement_confirmed: {capability: [ba]}
    plan_approved: area_lead
    ship: [qe]
```

The key `agent: true` only labels the member. No gate reads it, and gin never refuses a gate because the actor is an agent. What an agent may approve follows from the roles you give it and the policies you write.

A gate without a policy has no approver check. gin records it on the git email of the session, and the session declares that email itself, so any member, an agent included, can record the gate. The [policy section](#a-policy-for-every-gate) shows how to close this.

## One host account per agent

Give each agent its own account on your host, and add it to `team.members` with that account as `login` and `agent: true`. On `codecommit` the member also needs `aws_identity`, and `login` stays required. The member keys are in [config](../reference/config.md#team).

gin reads no token. The agent's session uses its own login of the host CLI: `gh auth login`, `glab auth login`, `gt auth login --host <instance URL>`, or `aws configure` or `aws sso login`. Do not share a person's login with an agent, because the host then cannot tell who approved. gin refuses two members with the same `login`.

## A git identity per session

A session acts as the member whose email is its `git config user.email`. Set the agent's email inside the checkout where it works:

```bash
git config user.email be-agent@example.com
```

Do not pass `--global`, or every session on that machine acts as the agent. Git stores this setting in the repository's config, so the worktrees of one clone share it. Give an agent a clone of its own.

`gin team whoami --format json` prints `agent` for the member the session acts as, so you can check the identity before the agent starts. The key is in [JSON output](../reference/json.md#gin-team-whoami-format-json).

## A policy for every gate

Write a policy for `requirement_confirmed`, `plan_approved`, and `ship`, and name roles that people hold. The config above does this. A policy may also be `host`, which leaves approval to the host's branch protection. Under `host` any member, an agent included, may waive `requirement_confirmed` and `plan_approved`, and doctor does not warn. For the two gates meant for people, name roles ([waiver rule](team.md#approval-policies)).

When an agent is in `team.members`, `gin setup doctor` adds a warning to its actions in two cases, and fails no check:

- `requirement_confirmed` or `ship` has no policy.
- Every member who holds a role of that policy is an agent.

The warning does not cover a role list that a person and an agent both hold, such as `[lead, bot]`. The agent can approve alone there. Keep agent accounts out of the roles of `requirement_confirmed` and `ship`.

`gin team pending --format json` lists the roles each waiting pull request still needs as `missing_roles`. See [JSON output](../reference/json.md#gin-team-pending-format-json).

## Gates that suit an agent

Plan approval by an area lead agent, the per-track review, and lane work suit an agent. This is a team convention: gin enforces the policies and nothing else.

- `plan_approved: area_lead` lets an agent that holds the area's `lead` role approve the plan pull request for that area. The author of the pull request cannot approve it.
- The per-track review is done by agents in the lane. The lead or another approving role reviews the lane's pull request ([team mode](team.md#what-changes-in-each-stage)).
- Lane work is the tracks of one lane, done by one member in one worktree.

Keep a person on `requirement_confirmed` and `ship`. They decide what the product does and whether it goes out.

## Unattended lane runs

An agent runs a lane unattended with `gin team claim`, then `gin goal` in a Claude Code session. In the agent's clone, as the agent's member:

```bash
gin team claim <bead>
gin goal --workflow-id <epic> --lane <lane>
```

`gin team claim` takes a lease on the lane and creates its worktree. `gin goal` prints a Claude Code `/goal` for the lane's open tracks, with a condition the agent shows with commands. Claim again to renew the lease, which lasts `team.claim_ttl_hours`. The goal's rules are in [`gin goal`](../reference/cli.md#gin-goal), and the claim's in [`gin team`](../reference/cli.md#gin-team).

## Scheduled Claude Code sessions

Run a lane in a Claude Code session on a machine your team controls. gin has not been run in a scheduled cloud session, so this page does not call it a way that works. The facts below come from the Claude Code documentation, read on 2026-12-04.

- A scheduled task runs as a cloud session on infrastructure Anthropic manages. It clones each selected repository from the default branch at the start of every run and uses the skills committed to the repository's `.claude/` directory. See [routines](https://code.claude.com/docs/en/routines).
- A plugin installed on a member's machine, at user or local scope, is not available in a cloud session. The documentation describes adding a plugin to the claude.ai account to make it available there, and gin has not been tried that way. See [installing plugins](https://code.claude.com/docs/en/plugins/install).
- A tool that is not pre-installed, such as the `gin` CLI, is not there by default. The documentation says to install such tools with the setup script of the cloud environment, and gin has not been installed that way. See [cloud environments](https://code.claude.com/docs/en/cloud-environments).
- Scheduled tasks clone from GitHub. The Claude Code documentation says scheduled tasks need GitHub access to clone repositories, so a team on another host should not plan on one.
