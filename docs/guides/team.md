# Team mode

Solo use needs nothing here: without a `team:` section in `.agent-workflow/config.yaml`, every stage behaves as described in [Lifecycle](../concepts/lifecycle.md). Team mode is opt-in. It adds member identity, gates proven by approved pull requests (GitHub, Gitea, AWS CodeCommit) or merge requests (GitLab), areas with owners, per-member claims, and optionally a shared Beads database. For how a PM, a BA, developers, and testers split the work, see [Team roles](../roles.md). The rules for branches, pull requests, review, and merge are in the [team git agreement](git-flow.md).

```mermaid
flowchart TD
  L["Lead: /gin:team-setup"] --> C["team block, CODEOWNERS, hooks"]
  C --> PR["Pull request merged"]
  PR --> M["Member: /gin:team-setup"]
  M --> W["Work on a track"]
  W --> G["Gate pull request approved by a listed role"]
```

## Enable it (lead)

Run `/team-setup` and answer as the lead. It asks for:

- the host (`github`, `gitlab`, `gitea`, or `codecommit`) and the commit convention (`conventional` or `none`);
- members: git email, roles, and host login for each person (on `codecommit`, also the `aws_identity`);
- areas: a name, path globs (including the area's tests), the `lead` role, and optionally the `roles` allowed to own tracks;
- approvals: which roles approve `requirement_confirmed`, `ship`, and the `/roadmap` pull request (`roadmap`), as `host` (the host enforces approvals, see [Approval policies](#approval-policies); `/team-setup` proposes it), a role list, or an [`{all, any}` policy](#approval-policies), and `area_lead` or roles for `plan_approved` (`[]` for none);
- optionally shared Beads: a separate repository used as `team.beads_sync.remote`.

It writes the `team:` block with `gin setup configure`, then runs `gin team init` to generate CODEOWNERS, the pull request template, the commit-msg hook, and with `--ci` a CI workflow that checks commit messages against the convention and, when the repository variable `GIN_WORKFLOW_INSTALL` holds an install command, runs `team codeowners --check` and (SDD layout) `specs lint`. `gin team init` also writes `.claude/settings.json` with `enabledPlugins` (`gin@gin-workflow-marketplace` set to `true`) and `extraKnownMarketplaces` (the `giangdhwhtbr/gin-workflow` GitHub source), merged into an existing file, so that Claude Code offers the plugin to every member of the repository. It skips a file that is not a JSON object, and a file where `gin@gin-workflow-marketplace` is `false` unless you pass `--force`; it writes nothing when `harness` in the configuration names a harness other than `claude`. Commit those on a branch. On the host, protect the base branch: require a pull request with an approval and code-owner review.

```yaml
team:
  host: github
  commit_convention: conventional
  members:
    an@example.com: {roles: [ba], login: an-ba}
    lan@example.com: {roles: [pm], login: lan-pm}
    binh@example.com: {roles: [be_lead, be_dev], login: binh-dev}
  areas:
    backend: {paths: ["services/**"], lead: be_lead, roles: [be_dev]}
  approvals:
    requirement_confirmed: [ba, be_lead]
    plan_approved: area_lead
    ship: [qe]
    roadmap: [pm]
```

## Approval policies

A gate policy has four forms; `requirement_confirmed` also takes a [map per kind](#policy-per-epic-kind). A role list needs approval from one member holding a listed role. `{all: [roles], any: [roles]}` needs every `all` role and one `any` role, and needs gin-workflow 3.1 or later. `plan_approved: area_lead` needs the lead of each area the plan touches. `host` makes a merged pull request in this repository or a `workspace.repos` repository the proof: gin checks no approver, so the host's branch protection (required reviews, code owners, required status checks) must enforce approvals. Keys and checks are in [config](../reference/config.md#team). To add an agent account that cannot approve the gates people keep, see [Agents as team members](agent-members.md).

```yaml
  approvals:
    ship: {all: [qe], any: [be_lead, fe_lead]}
```

### Policy per epic kind

`requirement_confirmed` may hold one policy per [epic kind](../concepts/lifecycle.md#epic-kinds). Write a map with the key `capability` (required) and optionally `technical` and `parity`. No other key is valid.

```yaml
  approvals:
    requirement_confirmed:
      capability: {all: [ba], any: [be_lead, fe_lead]}
      technical: [be_lead, fe_lead]
      parity: [ba]
```

A kind without a key uses the `capability` policy. A single policy, as in the earlier examples, applies to every kind. The map form needs gin-workflow 3.1 or later. An older gin refuses the config at schema validation, so update every member first.

gin takes the kind from the epic bead's `kind:<kind>` label:

- `gin team check --gate requirement_confirmed <url> --workflow-id <epic>` applies the policy of the epic's kind, and its JSON output gains `kind`.
- `gin record requirement-confirmed --workflow-id <epic>` picks the same policy.
- `gin unblock --gate requirement_confirmed` accepts a holder of a role in that kind's policy. When gin cannot read the kind, it uses the `capability` policy.

The spec goes through a pull request when any kind has a policy. With the SDD layout, a technical change may have no `02-spec-delta.md`, so the pull request's `01-proposal.md` is the spec artifact the check looks for.

No gate is approved by the pull request author. When the author is the only holder of an `all` role and the policy has an `any` role, the `all` role is skipped and `team check` prints "<role> skipped: the author is its only holder"; the `any` role must still approve. Without an `any` role the check refuses: "<role> has no holder other than the author; add a holder or an `any` role". For `plan_approved: area_lead`, a sole-holder area lead is skipped when the lead of another area approved, with the note "<lead> for area <name> skipped: ...". `gin setup doctor` notes each `all` role and area lead that exactly one member holds.

When a holder is absent, the user decides for `requirement_confirmed` and `plan_approved`: a member holding a role in that gate's policy may run `gin unblock --gate <gate> --reason ...`. With Beads, the waiver is also written to the epic bead's `gates`, so other members' `gin state` shows the gate as `waived(<reason>)`. Under `host`, any member may waive a waivable gate. `ship` cannot be waived by a role policy: add a second holder of the role to `team.members`, temporarily if needed, and rerun the check.

## Join it (member)

Do not run `/gin:setup`: the lead has already configured the repository. Two steps take a member from a bare machine to a working checkout.

1. Run the bootstrap script. It installs what is missing: Python, Git, `bd` 1.3.4 or later, the host CLI (`gh`, `glab`, or `aws`), Claude Code, and the `gin` plugin at project scope. It lists what it will install and asks first, leaves a tool that is already present alone, and ends with the steps only a person can do. `<tag>` is the release tag, for example `v3.7.0`.

   - Windows, in PowerShell 5.1 or 7 (uses `winget`):

     ```powershell
     & ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) -Yes
     ```

   - WSL Ubuntu 24.04 or later, for a member who works inside WSL (uses `apt`):

     ```bash
     curl -fsSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.sh | bash -s -- --yes
     ```

   Both scripts take the same options: `-Repository <path>` or `--repository <path>` (the team repository; the current folder by default), `-Host` or `--host` (`github`, `gitlab`, `gitea`, or `codecommit`; read from `team.host` when the repository has one), `-Yes` or `--yes` (skip the question), and `-DryRun` or `--dry-run` (install nothing, only list). A member who runs Claude Code on Windows uses `gin-team.ps1`; a member who works inside WSL uses `gin-team.sh`. See the [Windows guide](windows.md#team-members).

2. In Claude Code, run `/gin:team-setup`. It runs `gin team join`, which does the member steps in one call:

   - checks that `gin team whoami` finds your `git config user.email` in `team.members`;
   - when the team shares Beads and `.beads` does not exist, runs `bd init --remote <remote> --non-interactive --skip-agents`; when `.beads` exists without an `origin` remote it adds the team remote, and when its `origin` points elsewhere it changes nothing and says how to switch;
   - installs the commit-msg hook (`gin team hooks`), including in each cloned child of a workspace;
   - checks that the host CLI is signed in;
   - runs `gin team sync` when the team shares Beads;
   - reports any other failing check of `gin setup doctor`.

   `gin team join` writes no tracked file and never logs you in. It prints `joined: <email> (<roles>); nothing left to do` and exits 0, or numbers the steps left for you (for example `gh auth login`) and exits 1; run it again after each. `--format json` prints `status` (`ready` or `steps_left`), `member`, `done`, and `steps`. `gin setup doctor` reports the same checks, including `bd_version` (`bd` must be 1.3.4 or later) and a probe that the Dolt remote of the shared Beads database answers.

## Install for an organization

An administrator can make Claude Code offer the plugin to every member without a `claude plugin` command. Put `extraKnownMarketplaces` and `enabledPlugins` in `managed-settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "gin-workflow-marketplace": {
      "source": {"source": "github", "repo": "giangdhwhtbr/gin-workflow"}
    }
  },
  "enabledPlugins": {
    "gin@gin-workflow-marketplace": true
  }
}
```

Claude Code reads the file from the system directory of each operating system:

| Operating system | Path |
|---|---|
| Windows | `C:\Program Files\ClaudeCode\managed-settings.json` |
| macOS | `/Library/Application Support/ClaudeCode/managed-settings.json` |
| Linux and WSL | `/etc/claude-code/managed-settings.json` |

A member then runs no `claude plugin` command: the marketplace and the plugin are in place when Claude Code starts. This guide does not cover how to deploy the file. For the details, see [Pre-install and require plugins](https://code.claude.com/docs/en/plugins/org#pre-install-and-require-plugins); to cover one repository instead of every machine, see [Require plugins per repository](https://code.claude.com/docs/en/plugins/org#require-plugins-per-repository), which is what the `.claude/settings.json` of `gin team init` does.

## Raise the version pin (lead)

After every member has updated gin, run `gin setup update --approve` and commit `.ginrc` with the result. From then on, a member whose gin is older than the pin is refused, and the git hooks fail for them until they update. The [upgrade guide](upgrading.md) gives the order and the messages.

## What changes in each stage

The `team` skill carries the exact steps.

| Stage | In team mode |
|---|---|
| gates | `record` and `unblock` take the actor from your git email. A gate with a policy in `team.approvals` takes `--evidence <PR url>`: `record` checks the pull request is merged (open is enough for `ship`) and, with roles, approved by a member with a listed role who is not its author. The pull request must belong to this repository, or for `ship` to a `workspace.repos` child, and change the gate's artifact (`--plan`/`--spec` pick one when it changes several); the plan gate also runs `check-plan`. A rejection lists the missing approvals; it is never worked around with other evidence or a waiver by an agent. A missing holder is handled as described in [Approval policies](#approval-policies). With Beads, `unblock` of `requirement_confirmed` or `plan_approved` also writes the waiver to the epic bead's `gates` metadata. |
| `discuss` | When `requirement_confirmed` has roles, the spec goes through a pull request (`spec/<topic>`, or the SDD `pr` flow) and the gate is recorded after it merges. A member has no technical role when they are no area's `lead` and hold no role in any area's `roles`; `gin team whoami` then shows `technical: no`. That member gets business questions only, and the `team` skill has `discuss` write each technical point as `- TQ-<n>: <question>` under the design doc's `## Open Technical Questions`. |
| `plan` | Each track adds `Area:`, `Owner:`, and `Lane:` (the lane is the group of tracks one member does in one repository; `Area:` and `Owner:` are optional only with shared Beads; reassigning a track means a new plan PR); a track's files stay inside its area. A `## Contracts` section fixes each interface that one lane produces and another consumes, so lanes do not wait on each other. A contract changed after approval needs a new plan PR. `team check-plan <plan>` must pass. With `plan_approved: area_lead`, the plan merges through a pull request approved by the area lead. `plan` first settles each open `TQ-<n>` with the member running it and writes `Decision:` under it. The plan pull request carries those lines and, with the SDD layout, the filled `03-design.md` sections. A plan may instead declare lanes under `## Lanes` (owner, areas, repository, scope, acceptance criteria, the contracts each lane produces or consumes, `Depends on lanes:`) and leave their tracks to each owner. `team check-plan` then passes without a track, and with `area_lead` the lead of each declared lane's area approves. The lead answers only the questions that cross areas. A question for one lane is written `- TQ-<n> (lane <name>): <question>` and stays open, and `record plan-approved --plan <path>` accepts it when the plan declares that lane. |
| `orchestrate` | Track beads get `track:<N>`, `lane:<lane>`, and `area:<area>` labels, a `Lane: <lane>` line, and the owner as assignee. With shared Beads the lead orchestrates once; otherwise each member creates beads only for the tracks they own, and a dependency on a track of another lane becomes an `external: <plan>#<N>` placeholder. Orchestrate creates no track worktree: tracks start from the default branch once the spec and plan pull requests have merged, and `team claim` creates the worktree. A declared lane without tracks gets one lane bead `Lane <name>: <scope>` with the line `Plan: <plan>, Lane <name>`, assigned to its owner, and each lane in its `Depends on lanes:` gets an `external: <plan>#lane-<name>` placeholder. |
| `execute` | `team deps` closes placeholders whose track has merged, finding the pull request in the repository the plan track names with `Repo:`; pick work from `team ready`, claim it with `team claim <bead>` (a lease of `team.claim_ttl_hours`, renewed by claiming again; an expired lease lets another member take the bead; so does a bead assigned without a lease or with unreadable `claim` metadata), and in the lane worktree `team deps --bead <bead>` must pass before implementation. `team claim` claims every open track of the bead's lane and creates the lane worktree `.planning/worktrees/<epic>-<lane>` on `feat/<topic>-<lane>`; claim again at the start of each track. A bead without a `Lane:` line was orchestrated before lanes: it is its own lane and keeps `feat/<topic>-t<N>` and `.planning/worktrees/<bead>`. The pull request template's `Plan:` and `Tracks:` fields are read by other members' `team deps`. A new branch starts from `origin/<default_branch>` of the lane's repository. `<default_branch>` is the child's `workspace.repos` setting. For the parent it is the branch `origin/HEAD` names, else `main`; a parent made with `git init` and `git remote add` has no `origin/HEAD` until `git remote set-head origin --auto` sets it. The [brownfield starter](../starters/brownfield.md#execute) shows claims, leases, and handing a track over. |
| `ship` | When `team.approvals.ship` has a policy, only the pull request and keep options are offered, and `gin ship merge` and `gin ship discard` are refused. With roles, that role approves the latest commit of the pull request before merge; with `host`, the host's branch protection does. Run `team check --gate ship <url>` before the merge. A later push needs a new approval. In team mode `record` also writes the gate's PR proof to the epic bead's `gates` metadata (see the [brownfield starter](../starters/brownfield.md#ship)). GitLab needs "Reset approvals on push", Gitea "Dismiss stale approvals", and CodeCommit binds approvals to the revision (see [Host settings](#host-settings)). Merging follows the host's rules (CODEOWNERS, branch protection). For a standalone bead that spans repositories, `gin record shipped --evidence <url>` takes one pull request per repository (repeat `--evidence`); an epic with tracks closes through `gin team complete`. With shared Beads, `team sync` after closing beads. The old key `verification_passed` is deprecated and maps to `ship`. |

Milestone writes and `gin points` follow `team.permissions.milestone`, and with shared Beads they pull first and push after. Details are in the [milestone command](../reference/cli.md#gin-milestone).

To hand a track over (a member runs out of quota or is away), the current assignee or the area lead runs `gin team handoff <bead> <email>` from the main checkout. It acts on the whole lane and refuses when the lane worktree has uncommitted or untracked files. Otherwise it pushes the lane branch and the review ref, records the branch on the bead, and reassigns it with a fresh lease. `gin team handoff <bead> --release` instead returns the bead to the pool: it loses its assignee and lease, reopens, and gets the label `released`. Any member then sees it in `gin team ready` and may claim it whatever their areas. The new owner runs `gin team takeover <bead>` in the main checkout of their clone (for a child track, from the parent checkout). It fetches the branch, checks it out at the lane worktree, fetches the review ref, and claims the lane. The plan's `Owner:` field is not changed.

A member runs their lane with `gin goal --workflow-id <epic>`, which covers the tracks assigned to them; `--lane <name>` picks one lane and also covers its unassigned tracks. Agents review each track; the lead or another approving role reviews the lane's pull request. On Claude Code, `/gin:execute` runs the claimed lane through [`gin execute`](../reference/cli.md#gin-execute): an agent reviews every track, the lane branch is pushed after each run that closes a track, and no pull request is opened before `ship`. Contracts are approved with the plan ([command](../reference/cli.md#gin-goal)).

The owner of a lane bead claims it with `gin team claim <bead>` and, in the lane worktree, runs `/plan` for the lane. It writes the lane plan `<plan stem>.lane-<lane>.md` beside the lead's plan, with the lane's tracks and a `Decision:` under each question marked for the lane. `gin team check-plan <lane plan>` checks the lane plan against the lane's declaration and its questions. No gate is recorded, and the lead reviews the lane plan with the lane's pull request. `/orchestrate` for the lane plan then creates the lane's track beads and routes and closes the lane bead. At ship, the lane skill tells the agent to run the same check again. Until the lane has tracks, `gin goal` prints `No goal: lane <name> has no tracks yet; run /plan for it.` ([command](../reference/cli.md#gin-team)).

`gin team check --gate <gate> <url>` re-checks a teammate's gate without recording it.

`gin team pending` lists the open pull requests that wait for approval, and `/gin:progress` shows them next to the milestone forecast, spec status, and QA state. Fields and exit codes are in the [command reference](../reference/cli.md#gin-team).

A member's ship delivers the closed tracks of their lane in one pull request, opened with `gin ship pr --lane <name>`. After it merges, `gin ship close --lane <name>` cleans up the lane. The approval, `gin team check --gate ship`, and `gin team complete` stay separate commands ([lanes](../reference/cli.md#lanes-in-team-mode)). Once merged pull requests list every track of the epic, and, when `feat/<topic>` exists on the parent's `origin`, its pull request too, an area lead runs `gin team complete <epic>`. It reads the `Tracks:` line of each merged pull request, closes any open `prep` children, then closes the epic with the merged pull request URLs as the reason. Otherwise it lists what is missing and exits 1 ([command reference](../reference/cli.md#gin-team)).

### Batch discuss and batch plan

By convention, a business analyst runs `/gin:batch-discuss` to draft and send the specs, and a developer runs `/gin:batch-plan` once the spec pull requests have merged. Neither command checks the runner's roles.

`gin batch prepare` gives each spec draft the runner's `technical` value, the one `gin team whoami` shows. For a runner without a technical role, the drafter asks business questions only. It writes each technical point as a `- TQ-<n>:` line under `## Open Technical Questions`, which `/gin:batch-plan` settles.

When `requirement_confirmed` has a policy for the epic's kind, the spec is committed on `spec/<topic>`. The user's `ok` in the review table approves opening the pull request, not the gate. The skill pushes the branch, opens the pull request, and writes `[gin batch] spec: pr <url>` on the epic. The epic then stays at step `spec_pr`. Each run tries `gin record requirement-confirmed --evidence <url>`, which exits 1 and prints the missing approvals until the pull request is merged and approved. Without a policy, the spec follows the flow outside team mode on `feat/<topic>`.

When `plan_approved` has a policy and the spec went through `spec/<topic>`, the plan is committed on `plan/<topic>`, created from `origin/<default branch>` after `git fetch origin <default branch>`. A spec worktree `.planning/worktrees/<epic>` left on `spec/<topic>` in that clone is removed first. When it has uncommitted changes, nothing is removed and the epic fails with `spec worktree .planning/worktrees/<epic> has uncommitted changes`. The plan then goes through its pull request as the spec did, with `[gin batch] plan: pr <url>`, step `plan_pr`, and `gin record plan-approved`. A spec confirmed on `feat/<topic>`, because `requirement_confirmed` has no policy for the epic's kind, keeps its plan on `feat/<topic>`: the plan pull request is opened from that branch and carries the spec as well.

The batch never orchestrates in team mode. `/gin:batch-plan` ends with `/gin:orchestrate <epic>` for each epic with an approved plan ([command reference](../reference/cli.md#gin-batch)).

## Quick in team mode

In team mode, `/gin:quick` started on the base branch pushes `quick/<slug>` and opens a pull request. Its description, passed with the host CLI's body option, lists the covering QA cases of each confirmed capability and the ship approval line. The skill records a `[gin quick]` comment on the `--epic`, the `--milestone`, or the active milestone, and runs `gin team sync` when shared Beads is set. `gin team pending` lists the open quick pull requests. The person who merges runs `gin team check --gate ship <pr-url>`.

## Prep tasks

Prep tasks (pre-discuss capture, mockup, spike, and question work; see [lifecycle](../concepts/lifecycle.md#prep-tasks)) are created by the lead's `/gin:allocate` and need `team.beads_sync`. Without it they would exist only in the lead's database and no member would see them. The skill runs `gin team sync` before and after writing, and the assignee runs it after closing a task.

A learning posted as a `[gin learn]` comment reaches other machines only after `gin team sync`: post it, then sync.

`gin team ready` lists a member's prep tasks with the rest of their ready work, in priority order ([command](../reference/cli.md#gin-team)).

## Host settings

Each host needs a logged-in CLI and branch protection on the integration branch. The login commands are `gh auth login`, `glab auth login`, `gt auth login --host <instance URL>`, and `aws configure` or `aws sso login`. The `team` skill's `references/hosts.md` lists them with the open-pull-request command and settings per host. `gin setup doctor` reports a missing CLI or login with the fix to run.

- GitHub: branch protection on the integration branch and CODEOWNERS per area (`team init`). Recommended: "Dismiss stale pull request approvals when new commits are pushed". The `ship` gate counts only approvals made on the latest commit either way.
- GitLab: "Reset approvals on push" (`reset_approvals_on_push`), required for `ship`; without it the gate rejects the approval.

### Gitea

Set `team.host: gitea`. `team init` writes `.gitea/CODEOWNERS` and `.gitea/PULL_REQUEST_TEMPLATE.md`. Protect the integration branch with required approvals and turn on "Dismiss stale approvals". The `ship` gate counts only approvals made on the head commit either way.

Gitea reads each CODEOWNERS line as a regular expression, so `team init` translates the area globs (`web/**` becomes `web/.*`, `.planning/plans/` becomes `[.]planning/plans/.*`). A glob with a space, `#`, `\`, or `^` is refused. Gitea only requests reviews from code owners; it has no setting that requires their approval. After upgrading gin, run `gin team init` again (with `--force` when you removed the generated marker line) and commit `.gitea/CODEOWNERS`; until then `gin team codeowners --check` reports drift.

`gt` is Gitea's CLI and needs Gitea 28 or later. Log in once per instance, and include any subpath in the URL:

```bash
gt auth login --host https://example.com/gitea --oauth
gt auth login --host https://example.com/gitea --with-token < token.txt
```

For an instance behind an access proxy, `gt auth login` also takes `--header` and `--client-cert`. A self-signed certificate must be trusted by the system, because gin passes no certificate option to `gt`.

`gin setup doctor` runs these Gitea checks:

- `gt` on `PATH` is Gitea's CLI. Graphite also names its CLI `gt`, and the check tells them apart by the output of `gt --version`.
- `gt` is logged in to the instance of `origin`. An https remote names the instance. For an SSH remote, gin looks for the logged-in instance with the same host name; with several matches, log in to one only or use an https remote.
- The instance runs Gitea 28 or later, the oldest release `gt` documents. Gitea 1.x, the release line before 28, passes with a note instead of failing.

Two limits apply. gin identifies a Gitea repository by host, owner, and repository name, so do not run two Gitea instances on one host with the same repository paths. `gin team deps` and `gin specs trace` scan the newest 500 pull requests and at most 100 search hits.

### AWS CodeCommit

Set `team.host: codecommit`. CodeCommit has no CODEOWNERS file, pull request template, or CI workflow, so `team init` writes only the commit-msg hook, and `team init --ci` is refused with exit 2: use CodeBuild or CodePipeline for CI.

Every member needs `login`, as on any host. Each member who holds an approving role also needs `aws_identity`, which gin matches against the approver. It is the IAM user name, or `<role>/<session>` for an assumed role (`arn:aws:sts::<account>:assumed-role/Dev/alice` matches `Dev/alice`). gin matches the role too, so a session named `alice` under another role is not alice. Anyone who may assume the same role can still pick any session name: use AWS SSO, which sets the session name, or an `sts:RoleSessionName` condition in the role trust policy. A bare session name such as `alice` matches no assumed role, so prefix it with the role. `gin team check` reports an approver without it as an error.

```yaml
team:
  host: codecommit
  members:
    alice@example.com: {roles: [be_lead], login: alice, aws_identity: Dev/alice}
```

gin calls `aws` with your environment, so it needs credentials (`aws configure` or `aws sso login`) and a region. The region comes from the `origin` remote (`codecommit::<region>://<repo>` or the https form `git-codecommit.<region>.amazonaws.com`), else from `AWS_REGION`, else from `AWS_DEFAULT_REGION`. When the remote is `codecommit://<profile>@<repo>`, set `AWS_PROFILE` to that profile, because gin does not read the profile from the remote.

CodeCommit does not enforce code owners. Create an approval rule template and associate it with the repository, so a pull request needs approvals before merge:

```bash
aws codecommit create-approval-rule-template \
  --approval-rule-template-name team-approvals \
  --approval-rule-template-content '{"Version":"2018-11-08","DestinationReferences":["refs/heads/main"],"Statements":[{"Type":"Approvers","NumberOfApprovalsNeeded":1,"ApprovalPoolMembers":["arn:aws:sts::<account>:assumed-role/Dev/*"]}]}'
aws codecommit associate-approval-rule-template-with-repository \
  --approval-rule-template-name team-approvals --repository-name <repo>
```

Approvals belong to one revision of the pull request. The `ship` gate counts only approvals of the current revision whose source commit equals your local `HEAD`.

## CI (optional)

`gin team init --ci` writes a CI job for the host. Commit it with the rest of `team init`'s files.

| Host | File | Runs on |
|---|---|---|
| GitHub Actions | `.github/workflows/gin-workflow.yml` (job `conventions`) | every pull request |
| GitLab CI | `.gitlab/ci/gin-workflow.yml` (job `gin-workflow-conventions`, stage `test`) | every merge request |
| Gitea Actions | `.gitea/workflows/gin-workflow.yml` (job `conventions`) | every pull request |

CodeCommit has no CI file. GitLab does not pick the file up by itself: add `include: { local: .gitlab/ci/gin-workflow.yml }` to the root `.gitlab-ci.yml`.

The job always checks commit messages against `team.commit_convention` (skipped for `none`). It also runs `gin team codeowners --check` and, with the SDD layout, `gin specs lint`, but only when the variable `GIN_WORKFLOW_INSTALL` holds a shell command that installs `gin` on the CI runner; without it those two checks are skipped and the job still passes.

- GitHub: Settings, Secrets and variables, Actions, tab **Variables** (a Variable, not a Secret).
- GitLab: Settings, CI/CD, Variables.
- Gitea: the repository's Settings, Actions, Variables.
- Example value: `curl -sSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/master/remote-install.sh | bash -s -- --platform claude`.

## Commands

See [`gin team`](../reference/cli.md#gin-team) and the [`team` configuration keys](../reference/config.md#team).
