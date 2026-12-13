# Plan: Team roles run by agents

Spec: `.planning/specs/2026-11-30-agent-roles-design.md`
Epic: gin-workflow-agent-roles

## Objective

A team can mark a member as an agent, see which gates an agent could pass alone, and read from JSON which roles a pull request still needs. The JSON that programs read from `gin state`, `gin milestone`, and `gin team` has one contract page that a test keeps equal to the real output. A guide tells a team how to give a role to an agent under the gates it already has.

Architecture: one optional field on `Member`, one warning function beside the existing doctor notes, and one out-parameter on `check_approval` and `verify_gate` that collects the missing roles where the `missing` text is written. The contract page is a set of tables that a test parses and compares with the output of the commands on fixtures. No gate, policy, or default changes.

Tech stack: Python 3 standard library, pytest, the `bd` CLI and the host CLI as fake executables in tests, MkDocs with the i18n suffix layout.

## Global Constraints

From the spec and the roadmap; they bind every track.

- Gates, evidence, and approvals do not change (`.planning/roadmap.md:49`). No gate reads `agent`. No policy value is added and no default policy changes (spec, "Out of scope").
- A gate is never refused because the actor is an agent; the team sets that with its policies (spec, "Out of scope").
- Keep the JSON read by gin-console backward compatible: add keys, never rename or remove them (`.planning/roadmap.md:50`). `agent` and `missing_roles` are added keys; the `missing` text of `gin team pending` stays as it is.
- `agent` is optional, so every existing team config stays valid (spec, "Compatibility").
- Solo projects are not affected: every change is under team mode or in the docs (spec, "Compatibility").
- Team mode is in use: the team tests stay green, and no mode is frozen or removed (`.planning/roadmap.md:44`).
- A change to team behaviour is checked on the team's project before the release that carries it (`.planning/roadmap.md:45`).
- Claude Code only: the guide describes Claude Code sessions; no other harness gets new behaviour (`.planning/roadmap.md:43`). gin-workflow dispatches no work to another harness (`.planning/roadmap.md:48`).
- The guide states about scheduled Claude Code sessions only what is verified while building this epic (spec, "Guide").
- Skill files keep their character budgets; this plan edits no skill file. The `team` skill has 161 characters free of its 6,000.
- Tests that need a real tracker carry the `bd` skip guard; the release runner has no `bd`.
- Text written into docs and messages follows the repository's writing rules: run `gin rules --files <paths>` before editing.

## How this plan is written

Each track states its decisions, files, interfaces, and named tests. It holds code only where a signature or a format must be exact. The developer agent works test first: it writes each named test, sees it fail, writes the code, and sees it pass, then commits.

Two terms of the spec are mapped to the code here, because the code has no such command. The spec's `gin team doctor` is the team section of `gin setup doctor`: `team_init.doctor_report` fills `checks_details.team` and the `team:` actions (`setup_service.py:614-623`). `gin team` has no `doctor` subcommand (`team_cli.py:16-58`), and this plan adds none.

## Route Rubric

- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate | weakest | `low` |
| Bounded implementation with a clear spec | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort.

## Requirement Analysis

- Problem statement: team mode cannot tell a person from an agent. A gate without a policy is recorded on a self-declared git email, and `gin team pending --format json` reports the missing approvals as text that a program cannot act on.
- Success criteria: each item of the spec's "Approach" behaves as written, and each bullet of its "Testing" section is a named test of a track below.
- Constraints: the section above.
- Non-goals: a control plane or scheduler of agents, new policy values, a changed default policy, refusing a gate for an agent, dispatch to other harnesses.

## Approach Options

### Option 1: collect the missing roles where the text is written

- Summary: `check_approval` gets an optional list `missing_roles`, like its `notes` list, and appends one entry at each of the four statements that write a `missing approval` reason. `verify_gate` passes the list through, and `team_pending.pending` puts it on the row.
- Pros: the text and the ids cannot disagree, because one branch writes both; every existing caller keeps its call and its return value.
- Cons: one more keyword on two functions.

### Option 2: compute the missing roles again in `team_pending`

- Summary: `pending` reads the policy and the approvers and derives the missing roles itself.
- Pros: `team.py` does not change.
- Cons: the sole-holder rule, the kind lookup, and the area rule of `check_approval` are written twice and drift.

### Recommended Approach

- Selected option: Option 1.
- Rationale: the spec asks for the ids of the same approvals the text names, and only the code that writes the text knows which roles were skipped.

## Scope

- In scope: the spec's "In scope" list.
- Out of scope: the spec's "Out of scope" list; `missing_roles` in `gin team check`; `agent` in the `project.team.me` object of `gin state`; any edit of a skill file.

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Tracks 1 and 2 both edit team.py, cli.md, and the changelog; track 3 documents the keys they add; tracks 3 and 4 both edit mkdocs.yml and README.md
```

No two tracks can run in parallel: each pair shares a file.

## Tasks

### Track 1: Agent member field, whoami, and the doctor warning

- **Dependencies**: none
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/schemas.py:43-46` (the member properties gain `agent`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team.py:29-35` (`Member.agent`), `plugins/gin-workflow/src/scripts/workflow_core/team.py:154-160` (`load_team` reads it)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_cli.py:242-248` (`whoami` payload)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_init.py:229-290` (new `agent_gate_warnings`, called from `doctor_report`)
  - Modify `docs/reference/config.md:185` (member keys), `docs/reference/cli.md:317` (`whoami`), `docs/reference/cli.md:332` (the doctor paragraph)
  - Modify `docs/changelog.md` (`## [Unreleased]`)
  - Test `tests/workflow_core/test_schema_2_7.py`, `tests/workflow_core/test_team_init.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** one field through schema, loader, and one command, plus one pure function over the policy helpers that exist; the cases are listed below.
- **Acceptance criteria**: the sections "Member field" and "Doctor warning" of the spec; `gin setup doctor` reports the same `status`, the same `checks`, and the same exit code with and without `agent: true` in a config; `gin docs check` passes.
- **Estimated complexity**: medium

Interface:

```python
# schemas.py, member properties
"agent": {"type": "boolean"}

# team.py
@dataclass(frozen=True)
class Member:
    email: str
    roles: tuple[str, ...]
    login: str
    aws_identity: str = ""
    agent: bool = False

# team_init.py
AGENT_GUIDE = "https://giangdhwhtbr.github.io/gin-workflow/guides/agent-members/"
def agent_gate_warnings(team: TeamConfig) -> list[str]: ...
```

`gin team whoami --format json` keys after this track: `email`, `login`, `roles`, `areas`, `technical`, `agent` (a boolean). The text output does not change.

Decisions:

- `load_team` passes `agent=spec.get("agent") is True`. `Member` gets the field last, so the positional call in `tests/workflow_core/test_prime_team.py:18` keeps working.
- No function in `team.py` other than `load_team` reads `agent`. `summary` (`team.py:209-216`) does not change, so the `gin state` JSON keeps its keys.
- `agent_gate_warnings` returns `[]` when no member has `agent` true. Otherwise it checks two policies: `policy_for(team, "requirement_confirmed", "capability")` under the name `requirement_confirmed`, and `policy_for(team, "ship")` under the name `ship`.
- For each of the two: a `host` policy gives no warning, because the host holds the approval rule. A policy for which `_has_policy` is false gives `warning: <gate> has no policy, so an agent member can record it alone; see <AGENT_GUIDE>`. Otherwise the holders are the members with a role in `policy_roles(policy, team)`; when every holder has `agent` true the warning is `warning: only agent members hold the roles of <gate> (<roles, sorted, comma-separated>); see <AGENT_GUIDE>`.
- `doctor_report` appends the warnings to its `actions` list and leaves `checks` as it is. `gin setup doctor` prints actions in text and JSON (`cli.py:73-81`), and `setup_service.py:623` prefixes each with `team: `. The versions findings set the precedent of an action without a failed check (`docs/reference/cli.md:53`).
- A gate without a policy already fails the existing `gate_policy` check for every team (`team_init.py:261`). That check is not changed; the warning is one more line next to its fix.
- `docs/reference/config.md:185` adds `agent` to the member keys with one sentence: optional, default false, read by no gate. The doctor paragraph of `cli.md` names the two warnings.
- The changelog gets one `### Added` line and one `### Upgrade notes` line: remove `agent` from `team.members` before installing an earlier version, because that version refuses the key.

Tests in `test_schema_2_7.py`: `test_member_agent_is_optional_and_boolean` (a member without `agent` loads with `agent` false, `agent: true` loads as true, `agent: yes-please` and `agent: 1` are refused by the schema); `test_whoami_json_holds_agent` (true for an agent member, false for the others, and the five earlier keys are present).

Tests in `test_team_init.py`, class `TestAgentGateWarnings`: `test_no_warning_without_agent_members` (a team with gates without a policy and no agent gives `[]`); `test_warns_for_a_gate_without_a_policy` (an agent member and `ship: []` gives the `ship` no-policy line with the guide address); `test_warns_when_only_agents_hold_the_roles` (role list and `{all, any}` map); `test_no_warning_when_a_person_holds_one_role`; `test_capability_entry_of_a_kind_map_is_the_one_checked` (`{capability: [ba], technical: []}` with a human `ba` gives no `requirement_confirmed` warning); `test_host_policy_gives_no_warning`. In `TestTeamDoctor`: `test_agent_warning_is_an_action_and_changes_no_check` (the same config with and without `agent: true`: equal `checks_details.team.checks`, equal `status`, equal return code, and the `team: warning:` action only with the agent).

### Track 2: `missing_roles` in `gin team pending`

- **Dependencies**: Track 1
- **Files**:
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team.py:719-795` (`check_approval`), `plugins/gin-workflow/src/scripts/workflow_core/team.py:882-907` (`verify_gate`)
  - Modify `plugins/gin-workflow/src/scripts/workflow_core/team_pending.py:121-166` (`pending`)
  - Modify `docs/reference/cli.md:320` (the `pending` row)
  - Modify `docs/changelog.md` (`## [Unreleased]`)
  - Test `tests/workflow_core/test_team_pending.py`, `tests/workflow_core/test_team_gates.py`
- **Provider role**: `backend`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** four append statements in one function and one key on a row; the mapping per policy form is fixed below.
- **Acceptance criteria**: the section "Missing roles as ids" of the spec; every existing assertion on `missing` passes without an edit other than the added key in assertions that compare a whole row; the track depends on Track 1 only because both edit `team.py`, `cli.md`, and the changelog.
- **Estimated complexity**: medium

Interface:

```python
def check_approval(gate, pr, team, *, root, artifact="", local_head="", expected_repo="", accepted=(),
                   notes=None, kind=None, before_merge=False, artifact_text=None,
                   missing_roles: list[dict[str, Any]] | None = None) -> list[str]: ...

def verify_gate(root, team, gate, url, *, plan=None, spec=None, notes=None, workflow_id=None,
                before_merge=False, artifact_text=None,
                missing_roles: list[dict[str, Any]] | None = None) -> tuple[Any, str, list[str], str | None]: ...
```

Row of `gin team pending --format json` after this track: `gate`, `branch`, `url`, `author`, `epic`, `approvals`, `missing`, `missing_roles`, `notes`, and `error` when a lookup failed. One entry of `missing_roles` is `{"roles": ["<role id>", ...], "area": "<area id>" or null}`: one approval is still needed from a holder of any listed role.

Each entry is appended in the statement that appends its `missing approval` reason, when the caller passed a list:

| Policy form | Reason written to `missing` | Entry appended to `missing_roles` |
|---|---|---|
| `host` | none | none |
| `[]` (no policy) | none | none |
| Role list `[a, b]`, no holder approved | `missing approval from one of a, b` | `{"roles": ["a", "b"], "area": null}` |
| `{all: [a], any: [b, c]}`, `a` not approved | `missing approval from a` | `{"roles": ["a"], "area": null}`, one entry per missing `all` role |
| `{all, any}`, no `any` role approved | `missing approval from one of b, c` | `{"roles": ["b", "c"], "area": null}` |
| `area_lead`, the lead of area `x` not approved | `missing approval from <lead> for area x` | `{"roles": ["<lead>"], "area": "x"}`, one entry per area, areas sorted |
| Per-kind map | the reasons of the entry `policy_for` picks for the epic kind | the entries of that entry's form |

Decisions:

- Roles keep the order of the policy, as the text does.
- A role that `check_approval` skips (the author is its only holder, `team.py:773-776` and `team.py:784-789`) gets no entry, as it gets no `missing approval` reason.
- A reason that is not a missing approval adds no entry: a pull request of another repository, a pull request that does not change the artifact, a plan finding, `<role> has no holder other than the author`, and a kind mismatch (`verify_gate` returns before `check_approval`). A reader treats a row as ready when `missing` is empty; `missing_roles` says who to ask.
- `pending` creates each row with `"missing_roles": []` and passes that list to `verify_gate`. A row without a gate (a track row, a quick row without a ship policy) and a row with `error` keep the empty list.
- The text output of `gin team pending` and the payload of `gin team check` do not change.
- The `pending` row of `cli.md` gains one sentence that names `missing_roles` and links to the contract page once Track 3 has created it; in this track the sentence has no link.

Tests in `test_team_pending.py`, class `TestMissingRoles`: `test_role_list_gives_one_entry_with_every_role` (the spec row: `[{"roles": ["ba", "be_lead", "fe_lead"], "area": None}]` next to the unchanged text); `test_all_and_any_give_one_entry_per_missing_all_role_and_one_for_any`; `test_area_lead_names_the_lead_and_the_area` (`[{"roles": ["fe_lead"], "area": "frontend"}]`); `test_host_policy_gives_an_empty_list`; `test_kind_map_uses_the_entry_of_the_epic_kind` (a `technical` epic gives `[{"roles": ["be_lead"], "area": None}]`); `test_track_row_and_gateless_quick_row_have_an_empty_list`; `test_met_policy_gives_an_empty_list`; `test_row_with_an_error_has_an_empty_list`. The two existing assertions that compare a whole row (`test_team_pending.py:131-140` and `:230-236`) gain the key.

Tests in `test_team_gates.py`, class `TestObjectPolicies`: `test_skipped_sole_holder_role_adds_no_missing_role` (the `all` role is skipped with a note, the `any` entry is still listed); `test_role_without_another_holder_adds_no_missing_role`; `test_check_approval_without_the_list_is_unchanged` (the call without `missing_roles` returns the same reasons).

### Track 3: JSON contract page and its test

- **Dependencies**: Track 2
- **Files**:
  - Create `docs/reference/json.md`, `docs/reference/json.vi.md`
  - Create `tests/workflow_core/test_json_contract.py`
  - Modify `mkdocs.yml:87-91` (`nav_translations`: `JSON output: Đầu ra JSON`), `mkdocs.yml:130-134` (the `Reference` nav: `JSON output: reference/json.md` after `CLI`)
  - Modify `README.md:17` (the `Reference` row links `docs/reference/json.md`)
  - Modify `docs/reference/cli.md:60-62` (`gin state`), `docs/reference/cli.md:317-321` (the `gin team` rows for `whoami`, `check`, `pending`, `ready`), `docs/reference/cli.md:336-338` (`gin milestone list` and `show`): one link to the page at each place
  - Modify `docs/changelog.md` (`## [Unreleased]`)
- **Provider role**: `general`
- **Model:** `sonnet`
- **Effort:** `high`
- **Why:** seven commands need fixtures that fill every optional object (team member, workspace, catalog, forecast, a failed lookup), and the test must fail in both directions; the format is fixed below, so no design is left.
- **Acceptance criteria**: the section "JSON contract page" of the spec; the test fails when a key is added to a payload without a table row and when a row names a key no fixture prints; `gin docs check` and `tests/workflow_core/test_docs_coverage.py` pass.
- **Estimated complexity**: medium

Format of `json.md`, which the test parses:

- The page opens with the rule: keys are added, never renamed or removed.
- One level-2 heading per command, and the heading is the command in backticks, exactly: `` ## `gin state --format json` ``, `` ## `gin milestone list --json` ``, `` ## `gin milestone show --json` ``, `` ## `gin team check --format json` ``, `` ## `gin team pending --format json` ``, `` ## `gin team whoami --format json` ``, `` ## `gin team ready --format json` ``.
- Each section holds one table with the columns `Key`, `Type`, `Meaning`. The first cell of a row is one key path in backticks. The test reads the rows that match `^\| `([^`]+)` \|` between one such heading and the next level-2 heading.
- A key path joins object keys with `.`: `project.team.me.email`. A key whose value is a list of objects ends with `[]`, and the keys of the items follow: `pending[].missing_roles[].roles`. A list of strings or numbers is a leaf without `[]`.
- A map whose keys are data (member emails, bead ids, repository paths) is one row that ends with `.*`, such as `away.*`. The test does not descend below it. A map with a fixed set of keys, such as `gates`, lists each key.
- Every path has its own row, parents included: `project`, `project.team`, `project.team.me`.
- `json.vi.md` has the same headings and the same key cells; the `Type` and `Meaning` cells and the prose are Vietnamese.

Interface of `tests/workflow_core/test_json_contract.py`:

```python
def documented(page: Path) -> dict[str, set[str]]: ...      # command heading -> key paths
def key_paths(value: Any, open_maps: frozenset[str], prefix: str = "") -> set[str]: ...
```

`key_paths` returns the path of every key of every object in `value`, with `[]` for list items, and stops at a path whose `<path>.*` row is in `open_maps`, returning that `<path>.*` instead of the keys below it.

Decisions:

- The outputs come from the real commands through the helpers the team tests use (`run_cli_in_process`, `make_team_repo`, `fake_cli`, `gh_pr` in `tests/workflow_core/team_fixtures.py`) and the milestone helpers of `tests/workflow_core/test_milestone_cli.py:30-66`.
- Each command has one or more fixtures, and the test compares the union of their key paths with the documented set. `gin state` needs three: a solo repository with a harness (for `catalog`), a team repository (for `project.team.me`), and a workspace child (for `workspace`). `gin team pending` needs a gate row with a missing approval, a track row, and a row with `error`. `gin team check` needs a rejected and an accepted pull request. `gin milestone show` needs a milestone with an epic that has points, a dependency outside the milestone, and a member in `away`.
- Fixtures that need `bd` (`gin milestone`, `gin team ready`) carry `@unittest.skipUnless(shutil.which("bd"), "bd is not installed")`. The other commands run with fake CLIs and never skip.
- The key list of the page is written from the output of `key_paths` on those fixtures, then each row gets its type and meaning from the code that builds the payload: `lifecycle_cli.py:664-693`, `team.py:209-216`, `workspace.py:253-267`, `milestone.py:511-526` and `:609-640`, `team_cli.py:218-248` and `:253-267`, `team_pending.py:137-163`, `team_beads.py` (`ready`).
- `cli.md` keeps its text; each place listed under Files gains one sentence that links to the section of the page. The `pending` sentence of Track 2 gets its link here.
- The changelog gets one `### Added` line for the page.

Tests: `test_documented_keys_equal_the_output_keys` (one subtest per command: `documented - output` and `output - documented` are both empty, and the message lists the paths); `test_every_command_section_exists` (the seven headings, on both pages); `test_the_vietnamese_page_lists_the_same_keys`; `test_page_states_the_rule` (the sentence that keys are added and never renamed or removed is on the English page); `test_key_paths_marks_lists_and_stops_at_open_maps` (a unit test of `key_paths` on a literal value); `test_an_undocumented_key_fails` and `test_a_documented_key_absent_from_the_output_fails` (the comparison on a literal page text and a literal payload, so both directions are proven without editing the page). The existing `test_every_docs_page_is_in_the_readme_map` and `test_relative_links_resolve` cover the README table and the links; `mkdocs build --strict` in CI covers the navigation.

### Track 4: Guide on agents as team members

- **Dependencies**: Track 3
- **Files**:
  - Create `docs/guides/agent-members.md`, `docs/guides/agent-members.vi.md`
  - Modify `mkdocs.yml:87-91` (`nav_translations`: `Agents as team members: Agent là thành viên nhóm`), `mkdocs.yml:114-129` (the `Guides` nav: `Agents as team members: guides/agent-members.md` after `Team git agreement`)
  - Modify `README.md:16` (the `Guides` row links `docs/guides/agent-members.md`)
  - Modify `docs/guides/team.md:43-76` and `docs/guides/team.vi.md` (one sentence in "Approval policies" that links to the guide)
  - Modify `docs/changelog.md` (`## [Unreleased]`)
  - Test `tests/workflow_core/test_team_init.py`
- **Provider role**: `docs`
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** documentation, raised from the weakest route because the first step weighs external pages and decides the wording of one section, and the config example must validate.
- **Acceptance criteria**: the section "Guide" of the spec, with each of its six items as a section; the guide opens with the two gates that stay with people and the config that enforces it; `gin docs check` passes; the Vietnamese page is written in this track from the English one.
- **Estimated complexity**: medium

Step 1, before any page is written: verify what a scheduled Claude Code session has.

1. Read `https://code.claude.com/docs/en/routines.md`, `https://code.claude.com/docs/en/claude-code-on-the-web.md`, `https://code.claude.com/docs/en/cloud-environments.md`, and the "Cloud session" tab of `https://code.claude.com/docs/en/plugins/install.md`.
2. Record in the track's commit message, with the date, what the pages say on four points: where a scheduled task runs and what it clones; which skills it loads; whether a plugin installed on a member's machine is loaded; whether the `gin` CLI is among the installed tools. Record also which git hosts a cloud session can clone from.
3. Read the epic's notes (`gin task show gin-workflow-agent-roles`) for a recorded live run: a cloud session on a repository with gin set up that printed `gin version` and loaded a `/gin:` skill.

Reading of 2026-11-30, made while this plan was written: a scheduled task runs as a cloud session, clones the repository, and loads the skills committed to it; a plugin enabled only in a member's user settings is not loaded; a tool that is not pre-installed needs a setup script of the cloud environment; cloning on Anthropic-hosted environments needs GitHub.

Outcome A, the pages still say this and the notes hold no live run: the section says that a scheduled task runs as a cloud session that clones the repository and uses the skills committed to it. It says that a plugin installed on a member's machine and the `gin` CLI are not there by default, and that gin has not been run in a cloud session. It says that an Anthropic-hosted cloud session clones from GitHub only, so a team on another host cannot use one. It names a Claude Code session on a machine the team controls as the way to run a lane.

Outcome B, the notes hold a live run that worked: the section gives the exact set-up of that run (the plugin entry committed to the repository's `.claude/settings.json` and the setup script line that installs the CLI) and its date. It keeps the sentence on GitHub-only cloning and the machine the team controls for the other hosts.

If the pages changed and no live run exists, the section follows Outcome A with the changed facts and still states nothing as working that no run showed.

Decisions:

- Sections, in this order: the gates that stay with people (with the config), one host account per agent, a git identity per session, a policy for every gate, the gates that suit an agent, unattended lane runs, scheduled Claude Code sessions.
- The opening config marks one member with `agent: true`, names for `requirement_confirmed` (as a kind map, the `capability` entry) and for `ship` roles that only people hold, and keeps `plan_approved: area_lead`. The guide states that a gate without a policy is recorded on the git email of the session, which the session declares itself, so any member can record it.
- The account section says gin reads no token: the agent's session uses its own login of the host CLI (`gh`, `glab`, `gt`, or `aws`), and the member entry carries that account's `login` (on `codecommit` the `aws_identity`).
- The identity section gives `git config user.email <member email>` run inside the checkout or worktree, and says not to pass `--global`.
- The section on suitable gates names plan approval by an area lead agent, the per-track review, and lane work. It calls the choice a team convention, because gin enforces only the policies.
- The lane section gives `gin team claim <bead>` and then `gin goal --workflow-id <epic> --lane <lane>` in a Claude Code session, and links to `docs/reference/cli.md#gin-goal`.
- The guide names the doctor warnings of Track 1 once and links to `docs/reference/json.md` for `missing_roles` and `agent`; it restates neither page.
- The changelog gets one `### Added` line for the guide.

Tests in `test_team_init.py`: `test_agent_guide_config_loads_without_warnings` (the first `yaml` fence of `docs/guides/agent-members.md` passes the config schema and `validate_team`, holds a member with `agent: true`, and gives `agent_gate_warnings(...) == []`); `test_agent_guide_address_matches_the_page` (`AGENT_GUIDE` ends with `guides/agent-members/` and the page exists). The existing docs tests cover the README table and the links; `mkdocs build --strict` covers the navigation of both languages.

## Integration

- **Branch**: `feat/agent-roles`
- **Merge strategy**: sequential

## Validation

- [ ] `python3 -m pytest -n auto` passes, the team suites included (`test_team_gates.py`, `test_team_pending.py`, `test_team_init.py`, `test_team_beads.py`, `test_team_complete.py`, `test_schema_2_7.py`)
- [ ] `python3 -m pytest -n auto` passes with `bd` off PATH (before a release tag only)
- [ ] `gin docs check` passes and `mkdocs build --strict` builds both languages
- [ ] A solo project is unchanged: `gin state --format json` on a repository without a `team:` block prints the same keys before and after
- [ ] `gin setup doctor --format json` on this repository prints the same `checks` before and after
- [ ] Self-review: every item of the spec's "Approach" and every bullet of its "Testing" section maps to a track
- [ ] The change is checked on the team's project before the release that carries it: `gin setup doctor`, `gin team whoami --format json`, and `gin team pending --format json` run there with the new version, and the existing config loads without an edit
- [ ] The ship note records which outcome of Track 4 step 1 the guide took, with the date of the reading

## Notes

- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds apply only to the parent bead `gin-workflow-agent-roles`; track beads close after tests and review pass.
- The check on the team's project is a Validation item and not a track, so no track carries a human gate.
- Spec to plan map. Member field: Track 1. Doctor warning: Track 1. Missing roles as ids: Track 2. JSON contract page: Track 3. Guide: Track 4. Compatibility and the rollback note: Tracks 1 and 2 and Validation. Testing bullets 1 to 3: Track 1; bullet 4: Track 2; bullet 5: Track 3; bullet 6: Tracks 3 and 4; bullet 7: Validation.
- The README test exempts `*.vi.md` pages (`tests/workflow_core/test_docs_coverage.py:29-33`), and the i18n suffix layout serves a `.vi.md` page under its source's nav entry. The Vietnamese pages therefore get no row of their own in the README table or the nav.
- The spec's rule for the second warning is "every holder of the roles its policy names is an agent". A role list such as `[lead, bot]` with one human and one agent holder gives no warning, although the agent can approve alone. The guide says so in its policy section; changing the rule is a spec decision.
