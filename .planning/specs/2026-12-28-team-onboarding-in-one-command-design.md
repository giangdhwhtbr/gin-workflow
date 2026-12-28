# Team onboarding in one command

Epic: gin-workflow-team-onboarding
Kind: capability
Points: 8 (6 user stories: one new command, one generated settings entry, two doctor checks, one bootstrap script with its smoke test, one docs section, three guides in two languages; same size as gin-workflow-ch2v = 8 and gin-workflow-simpler-install = 8)
Status: draft for user review.

## Goal and scope

A new team member gets from a fresh machine to a working team repository with one script and one command, and is told only what a person must do.

Today a member follows five steps by hand (`plugins/gin-workflow/src/skills/team-setup/SKILL.md:25-30`, `docs/guides/team.md:78-82`): `gin team whoami`, `gin team hooks`, a host CLI login, `bd init --remote <remote>`, and `gin setup doctor`. `install.sh` and `install.ps1` check and install no prerequisite, and the Windows guide has the member put `bd` and `dolt` on `PATH` by hand (`docs/guides/windows.md:86`). `gin team init` writes CODEOWNERS, the PR template, the commit-msg hook, and optional CI, but no Claude Code settings (`workflow_core/team_init.py:119-164`). The doctor probes the Beads remote only when it starts with `git+` (`workflow_core/team_init.py:288-295`).

In scope:

- `gin team join`: the member steps in one call, printing only the steps left for a person.
- `/gin:team-setup` calls `gin team join` for a member.
- `gin team init` writes the `.claude/settings.json` entry that registers the marketplace and enables the `gin` plugin.
- `gin setup doctor`: the `bd` version and a Dolt server remote become team checks.
- One bootstrap script for the members' platform that installs the prerequisites and the plugin at project scope, with a smoke test.
- A docs section on managed settings for an organization that installs the plugin without a command.
- The team guide, getting started, the Windows guide (both languages), and the `gin team` entry of the CLI reference.

Out of scope: logins and credentials, which stay with the person; the lead's choices in `/gin:team-setup`; a bootstrap for every operating system; the packaging of the plugin (`gin-workflow-simpler-install`, closed); gin-qa's Node requirement and the `gin-qa` plugin entry; the other harnesses.

The epic has no comments.

## Requirements

### `gin team join`

`gin team join [--repository <path>] [--format text|json]` is a new `gin team` subcommand (`workflow_core/team_cli.py:16-58`). It needs `.agent-workflow/config.yaml` with a `team:` section and refuses otherwise with the existing messages (exit 2, `team_cli.py:78-84`). It runs these steps in order, never stops at a failed step, and is safe to run again:

1. **Identity.** `current_member` (`workflow_core/team.py:197`) must find `git config user.email` in `team.members`. Otherwise the person step is `add <email> to team.members (ask the lead), or fix git config user.email`.
2. **Beads store.** Only with `team.beads_sync.remote`:
   - When the repository has no `.beads/`, join first runs `bd_version_problem` (`workflow_core/executables.py:95`); a problem becomes the person step. Otherwise it runs `bd init --remote <remote> --non-interactive --skip-agents`. `--skip-agents` keeps `bd init` from editing the tracked `AGENTS.md` and Claude settings. A failure (for example an SSH key the remote refuses) becomes a person step that quotes the `bd` error.
   - When `.beads/` exists and `bd dolt remote list` has no `origin`, join runs `bd dolt remote add origin <remote>`.
   - When `.beads/` exists and `origin` points elsewhere, join changes nothing; the person step asks the person to decide, and names `bd dolt remote remove origin` and `bd dolt remote add origin <remote>`. Join never replaces or deletes a Beads store.
3. **Commit-msg hook.** When `team.commit_convention` is not `none`, join calls `install_hook` (`team_init.py:198-210`) after the Beads step, because `bd init` may set the active hooks directory to `.beads/hooks`. `active` and `installed` are done. `missing` becomes `the lead runs gin team init and commits .githooks/commit-msg`; `occupied` names the file that holds another hook. In a workspace, join also installs the hook in each child checkout, as `gin team hooks --all-repos` does (`team_cli.py:153-195`).
4. **Host CLI.** Join runs the host's sign-in check (`host.auth_check_argv`, `workflow_core/hosts/base.py:25-26`). A missing executable becomes `install <executable>` (or re-run the bootstrap script); a failed check becomes `run <host.login_fix>`. Join never runs a login.
5. **Beads sync.** With `team.beads_sync.remote` and a working store, join runs `team_beads.sync` (`workflow_core/team_beads.py:212`). A conflict becomes a person step with its message.
6. **Team checks.** Join runs `team_init.doctor_report` (`team_init.py:270`) and adds the action of each failing check that no earlier step already reported.

Output:

- Text prints only the person steps, numbered, in the order above. With none, it prints one line: `joined: <email> (<roles>); nothing left to do`.
- JSON: `{"status": "ready" | "steps_left", "member": <email or null>, "done": [<step names>], "steps": [{"check": <name>, "action": <text>}]}`.
- Exit 0 when nothing is left, 1 when a person step is left, 2 for a usage or configuration error.

Join writes no tracked file. `bd init` and `bd dolt remote add` write only under `.beads/` and git configuration.

### `/gin:team-setup` for a member

The member section of `skills/team-setup/SKILL.md` replaces its five steps with: run `gin team join`; relay its steps left to the person; for a step about an existing `.beads/` with another `origin`, ask before replacing anything; run `gin team join` again once the person has done their steps, until it exits 0. The lead section is unchanged.

### Claude Code settings from `gin team init`

`gin team init` merges two keys into `.claude/settings.json` of the repository:

```json
{
  "extraKnownMarketplaces": {
    "gin-workflow-marketplace": {"source": {"source": "github", "repo": "giangdhwhtbr/gin-workflow"}}
  },
  "enabledPlugins": {"gin@gin-workflow-marketplace": true}
}
```

The marketplace name comes from `.claude-plugin/marketplace.json:2`.

- Other keys, and other entries of these two maps, are kept. The file is written with a two-space indent and a final newline, the form Claude Code writes.
- An existing file that is not a JSON object is skipped and reported as `skipped .claude/settings.json (not a JSON object)`.
- An explicit `"gin@gin-workflow-marketplace": false` is kept and reported as skipped; `--force` sets it to `true`.
- When both entries are present, the file is reported `unchanged`.
- The file is not written when the config's `harness` names a harness other than `claude`.
- `--all-repos` writes the entry in the parent repository only, because Claude Code reads the settings of the directory it opens.

The result lists `.claude/settings.json` in `written`, `unchanged`, or `skipped`, as for the other generated files.

### Doctor checks

`team_init.doctor_report` gains two checks:

- `bd_version`: with `team.beads_sync.remote` or `providers.task_tracking: beads`, it is false when `bd_version_problem` returns a problem. Its action is that problem. Today the version problem is only an action of the executables section (`executables.py:126-131`, `setup_service.py:524-528`), so `checks.team` stays true with an old `bd`.
- `beads_remote` for a Dolt server: when the remote starts with `http://` or `https://` (DoltHub, DoltLab, or a `dolt sql-server` remotes API), the check also needs a TCP connection to its host and port (default 443 or 80) within 5 seconds. For a `file://` remote, the path must exist. Other schemes (`aws://`, `gs://`, `oci://`) are not probed and get the note `beads remote <scheme> not probed`. The action for a remote that does not answer: `the Dolt remote <url> does not answer: check that the server runs and is reachable (VPN, firewall), then gin team sync`. The `git+` probe stays as it is.

### Bootstrap script

One script, `scripts/bootstrap/gin-team.ps1` in the gin-workflow repository, for the platform decided by Q-1. It is fetched by URL from a release tag, so a member without Git can run it:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/<tag>/scripts/bootstrap/gin-team.ps1))) [-Repository <path>] [-Host github|gitlab|gitea|codecommit] [-Yes] [-DryRun]
```

1. It runs under Windows PowerShell 5.1, which a fresh machine has, and under PowerShell 7.
2. It checks each prerequisite and lists the missing ones: Python 3.11 or later, Git for Windows, `bd` at `MIN_BD` or later (`executables.py:17`), `dolt` (per Q-3), the host CLI, and Claude Code (per Q-2). It asks once before installing them; `-Yes` skips the question. `-DryRun` prints what it would install and changes nothing.
3. It installs with `winget` and, for a tool without a `winget` package, from the tool's release download into a user folder added to the user `PATH`. A tool that is already present at an accepted version is skipped. An install that needs rights the member lacks stops with the tool's name and the manual command.
4. The host CLI follows `team.host` of `<repository>/.agent-workflow/config.yaml` when the script runs in a team repository or gets `-Repository`, else `-Host`. Without either, it installs no host CLI and says so.
5. In a team repository, it runs `claude plugin marketplace add giangdhwhtbr/gin-workflow` unless `claude plugin marketplace list` shows `gin-workflow-marketplace`, then `claude plugin install gin@gin-workflow-marketplace --scope project`.
6. It ends with the steps left for a person, and only those: open a new terminal (when `PATH` changed); log in to the host CLI with the host's login command; clone the team repository and run the script there (when it ran outside one); open Claude Code in the repository and run `/gin:team-setup`. `gin` is on `PATH` only inside Claude Code, so the script does not run `gin team join` itself.

Running the script again installs nothing already present and prints the same steps left.

### Managed settings

A new section of the team guide, "Install for an organization", explains how an administrator ships the plugin through Claude Code managed settings: the `extraKnownMarketplaces` and `enabledPlugins` keys of `managed-settings.json`, where the file lives on each operating system, that the member then needs no `claude plugin` command, and a pointer to the Claude Code docs "Pre-install and require plugins" and "Require plugins per repository". The section does not cover how the file is deployed (MDM, group policy).

### Docs

- `docs/guides/team.md` and `team.vi.md`: "Join it (member)" becomes the bootstrap script, then `/gin:team-setup`, which runs `gin team join`; "Enable it (lead)" names the generated `.claude/settings.json`; the new "Install for an organization" section.
- `docs/getting-started.md` and `getting-started.vi.md`: Prerequisites points a team member to the bootstrap script.
- `docs/guides/windows.md` and `windows.vi.md`: the bootstrap script replaces putting `bd` and `dolt` on `PATH` by hand for a team member.
- `docs/reference/cli.md`: `gin team join`, its output, and exit codes; `gin team init` with `.claude/settings.json`; the two doctor checks.
- `docs/changelog.md`.

## User Stories

### US-1: Join a team repository with one command
As a new team member, I want one command to do every member step it can, so that I am told only what I must do myself.

Acceptance criteria:
- In a team repository with `beads_sync.remote`, no `.beads/`, a member email, a logged-in host CLI, and `bd` at `MIN_BD`, `gin team join` creates the Beads store from the remote, installs the commit-msg hook, syncs, prints `joined: <email> (<roles>); nothing left to do`, and exits 0.
- With an email that is not in `team.members`, the output names the email and the lead, the other steps still run, and the exit code is 1.
- With a host CLI that is not logged in, the output names the host's login command and join runs no login.
- With an existing `.beads/` whose `origin` points elsewhere, join leaves the store and its remotes unchanged and prints a step that names both `bd dolt remote` commands.
- With an existing `.beads/` without a remote, join adds `origin` with the configured remote.
- With `bd` older than `MIN_BD`, join runs no `bd init` and prints the version problem.
- A second run after a successful join changes nothing and exits 0.
- `--format json` returns `status`, `member`, `done`, and `steps`.
- After join, `git status` shows no change to a tracked file.

### US-2: `/gin:team-setup` joins through the command
As a new team member, I want `/gin:team-setup` to run the join command for me, so that the skill and the command never disagree on the steps.

Acceptance criteria:
- The member section of `skills/team-setup/SKILL.md` runs `gin team join` and relays its steps left, and no longer lists `gin team whoami`, `gin team hooks`, or `bd init` as separate steps.
- The skill asks before any change to an existing `.beads/`.
- The skill-text tests and the token budget test pass.

### US-3: The repository registers the plugin
As a team lead, I want `gin team init` to write the Claude Code settings that register the marketplace and enable the plugin, so that every clone offers the plugin to the member.

Acceptance criteria:
- In a repository without `.claude/settings.json`, `gin team init` writes the two keys and reports `wrote .claude/settings.json`.
- In a repository whose `.claude/settings.json` has `permissions` and another plugin, both are kept after `gin team init`.
- A second run reports `unchanged .claude/settings.json`.
- With `"gin@gin-workflow-marketplace": false`, the value stays `false` without `--force` and becomes `true` with it.
- An existing file that is not a JSON object is left as it is and reported as skipped.
- With `harness: codex` in the config, `gin team init` does not write the file.

### US-4: The doctor flags an old `bd` and a silent Dolt server
As a team member, I want `gin setup doctor` to fail the team checks for an old `bd` or a Dolt remote that does not answer, so that I fix them before a sync fails.

Acceptance criteria:
- With `bd` older than `MIN_BD`, `checks_details.team.checks.bd_version` is false, `checks.team` is false, and the action names the found and minimum versions.
- With an `https://` remote whose host refuses the connection, `checks_details.team.checks.beads_remote` is false and the action names the remote.
- With an `https://` remote that accepts the connection and is listed by `bd dolt remote list`, `beads_remote` is true.
- With an `aws://` remote, the doctor adds the note `beads remote aws not probed` and does not fail on reachability.
- A `git+` remote is checked as before.

### US-5: Set up a fresh machine with one script
As a new team member on a fresh machine, I want one script to install every prerequisite and the plugin, so that I do not install each tool by hand.

Acceptance criteria:
- On a machine without the prerequisites, the script lists what it will install and installs nothing until the member agrees, or `-Yes` is given.
- `-DryRun` prints the installs it would run and changes nothing.
- A tool already present at an accepted version is reported as present and not reinstalled.
- Run in a team repository, it installs the host CLI of `team.host` and the `gin` plugin at project scope.
- Run outside a team repository without `-Host`, it installs no host CLI and says so.
- It ends with only the person steps: new terminal when `PATH` changed, host login, clone and re-run when outside a repository, and `/gin:team-setup` in Claude Code.
- A second run installs nothing and prints the same steps.

### US-6: An organization installs the plugin without a command
As an administrator, I want a documented managed-settings entry for the plugin, so that members get it without running an install command.

Acceptance criteria:
- The team guide, in both languages, has an "Install for an organization" section with the `extraKnownMarketplaces` and `enabledPlugins` entry, the file location on each operating system, and links to the two Claude Code docs.
- `gin docs check` passes.

## Errors and compatibility

- New: the `gin team join` subcommand, the `bd_version` team check, the Dolt server probe, the `.claude/settings.json` entry of `gin team init`, and the bootstrap script. No config key or schema changes.
- `gin team init` now writes one more file. A lead who reruns it gets `wrote .claude/settings.json`, to commit with the rest.
- `checks.team` can turn false for a member whose `bd` is old or whose Dolt server remote does not answer; the doctor names the fix.
- `gin team hooks`, `gin team whoami`, and `gin team sync` keep their behavior and output; join reuses them.
- A member on an older gin has no `gin team join`; the skill text names the command, and the version pin (`docs/guides/team.md:84-86`) covers the order of updates.
- The marketplace install of the plugin is unchanged; the script uses the `claude plugin` commands Claude Code already has (`claude plugin install --scope project`, `claude plugin marketplace add`).

## Testing

- Unit tests in `tests/workflow_core/test_team_init.py`: the settings merge (new file, kept keys, unchanged, explicit `false` with and without `--force`, not a JSON object, another harness, `--all-repos`), and the two doctor checks with a fake `bd` and a local TCP listener.
- CLI tests for `gin team join` (a new `tests/workflow_core/test_team_join.py`, with `team_fixtures.py`): each step done and each person step; the order of the Beads step before the hook; a second run; text and JSON output; exit codes 0, 1, and 2; no tracked file changed. `bd` runs as a fake executable that records its arguments.
- Skill text: `test_skill_routing.py` asserts the member section names `gin team join`; `test_token_budget` passes.
- Bootstrap: `tests/bootstrap_smoke_test.ps1` runs the script with `-DryRun -Yes` against a stub `winget` and stub tools on `PATH`, and checks the install list, the skip of present tools, the host CLI choice from a fixture config, and the final person steps. It runs in the Windows CI job next to `tests/install_smoke_test.ps1`.
- Manual check, recorded in the plan: on a clean Windows machine (a VM), the script, then `/gin:team-setup` in Claude Code, reach a `gin team join` exit 0 on a throwaway team repository with a `git+` Beads remote, and a commit from a terminal passes the commit-msg hook. This is repeated on the team's project before release.
- `gin docs check` passes.

## Decisions

None confirmed yet. Open for the user, recommended option first:

- Q-1: the members' platform for the bootstrap script: Windows PowerShell with `winget` (runs in 5.1 and 7); WSL Ubuntu with a bash script and `apt`; both.
- Q-2: Claude Code when `claude` is missing: the script installs it with Anthropic's native installer; the script stops and names the install command.
- Q-3: `dolt`: the script does not install it, because `bd` 1.3.4 runs Dolt embedded (`bd dolt status` prints `Dolt engine: embedded (in-process, no server)` on a machine without `dolt`); the script installs it as the roadmap entry lists.

## Assumptions

- The bootstrap script lives in the gin-workflow repository and is fetched by URL from a release tag, because a fresh machine has no Git to clone the team repository. Writing it into the team repository would need Git first.
- The script asks once before installing system software and accepts `-Yes`; it never runs a login and never stores a credential.
- `gin team join` covers the repository it runs in, and in a workspace also the hooks of the child checkouts. It never writes a tracked file, never replaces a Beads store, and never runs a login.
- `bd init --remote <url>` clones the remote with the remote's issue prefix; the plan confirms it with `bd` `MIN_BD`. Join passes `--non-interactive --skip-agents` and keeps the Beads git hooks.
- A Dolt server remote is probed with a TCP connection only, so no credential is needed; a remote that accepts the connection but refuses the login shows up at `gin team sync`.
- `gin team init` writes the Claude Code settings unless the config names another harness; the `gin-qa` plugin is not enabled there.
- `claude plugin install --scope project` leaves `.claude/settings.json` unchanged when `gin team init` already wrote the same entries in Claude Code's own form. If the check on the team's project shows a diff, the script uses `--scope local` instead.
- The package source of each tool on the chosen platform (a `winget` id or a release download) is fixed in the plan and verified on a clean machine.

## Risks

- A script that installs system software needs the member's consent and rights; it asks first and stops with the manual command when a right is missing.
- Package names and installers differ per platform and change over time; the smoke test runs against stubs, so the manual check on a clean machine is required before release.
- The plugin's `bin/` is on `PATH` only inside Claude Code (`.planning/specs/2026-11-28-simpler-install-design.md:32`), so `gin team join` runs from a session and the script ends by sending the person there.

## Open Technical Questions
