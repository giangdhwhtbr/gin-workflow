---
name: team-setup
description: Set up or join gin team mode — members, roles, areas, approvals, generated conventions, hooks, and optional shared Beads.
disable-model-invocation: true
---

# Team Setup

Team mode is configured with its generated files, or this clone has joined it. Requires `.agent-workflow/config.yaml`; if it is missing, tell the user to run `/gin:setup` once and stop. Ask one question per message, first whether the user is the lead enabling team mode or a member joining.

## Lead: enable team mode
1. Collect:
   - host (`github`, `gitlab`, `gitea`, or `codecommit`) and commit convention (`conventional` or `none`)
   - members: git email, roles, host login; on `codecommit` also each approver's `aws_identity`: the IAM user name, or `<role>/<session>` such as `Dev/alice` for an assumed role
   - areas: name, path globs that include the area's tests, `lead` role, optional `roles` allowed to own tracks
   - approvals: propose `host` for `requirement_confirmed`, `plan_approved`, `ship`, and `roadmap` (a merged pull request is the proof; the host's branch protection enforces approvals)
   - or roles per gate: a list, `{all: [..], any: [..]}` for each `all` role and one `any` role, `area_lead` for `plan_approved`, `[]` for none; `roadmap` roles approve the roadmap PR
   - `permissions.milestone`: roles that may write milestones; empty or unset for any member
   - optional shared Beads: a separate repository that already has one commit (such as a README), as `beads_sync.remote` such as `git+ssh://git@github.com/<org>/<project>-beads.git`
2. Show the `team:` YAML and get confirmation. Write it with `gin setup configure --approve --set 'team=<json>'`, adding `--set 'artifacts.spec_review="pr"'` when `requirement_confirmed` has roles or `host`. Exit 2 lists every rule the config breaks; fix them and retry.
3. `gin team init` (`--ci` adds a CI job); report the files it skipped. Commit on a branch, push, and offer to open a PR.
4. With `beads_sync`: `bd dolt remote add origin <remote>`, then `gin team sync`.
5. Tell the lead what to enable on the host: branch protection on the base branch requiring a PR with one approval, code-owner review where the host has it, and required status checks where the host runs CI; settings per host: [references/hosts.md](../team/references/hosts.md). The CI spec and CODEOWNERS step runs only when the repository variable `GIN_WORKFLOW_INSTALL` holds a command that installs gin-workflow; on GitLab also add the `include` for `.gitlab/ci/gin-workflow.yml` (see the CI section of docs/guides/team.md).

## Member: join
1. `gin team whoami` must print your entry; otherwise fix `git config user.email` or ask the lead to add you.
2. `gin team hooks` (installs the commit-msg hook without replacing Beads hooks).
3. Log in to the host CLI with the command in [references/hosts.md](../team/references/hosts.md).
4. With `beads_sync` and no `.beads/` yet: `bd init --remote <remote>`. With an existing `.beads/`, ask before replacing it.
5. `gin setup doctor --format json`: every check in `checks_details.team` must be true; follow its `team:` actions otherwise.
