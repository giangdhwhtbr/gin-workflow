# QA add-on (`gin-qa`)

`gin-qa` is an optional plugin that writes test cases from your specs, walks a tester through the manual cases and files a bug bead for each failure, turns end-to-end cases into Playwright specs with recorded evidence, and reports on both in one offline HTML page. It needs gin-workflow and is not installed by default.

```mermaid
flowchart LR
  A["REQ-ID@hash8"] --> B["One case file per test case<br/>qa/cases/cap/"]
  B --> C["gin-qa tests, gin-qa e2e,<br/>/gin-qa:run"]
  C --> D["gin-qa cases result<br/>bug beads from gin-qa cases bug"]
  D --> E["/gin-qa:report HTML report"]
  E --> F["ship approval"]
```

## Install

From a clone of this repository, or remotely:

```bash
./install.sh --plugin gin-qa          # or --plugin all for both plugins
curl -sSL https://raw.githubusercontent.com/giangdhwhtbr/gin-workflow/master/remote-install.sh | bash -s -- --plugin gin-qa
```

This installs the plugin for each harness and links the `gin-qa` launcher into `~/.local/bin`.

## The QA home

Everything gin-qa writes lives in one folder, the QA home:

- In a [workspace](workspace.md), the QA home is the child with `shape: qa`. Its path and name are free. gin-qa finds it by shape, from that child, from a worktree of it, or from anywhere in the project. `qa.dir` is ignored there.
- In a single repository, the QA home is the `qa.dir` folder (default `qa`). `qa.dir` must be a path inside the repository.

The QA home holds `cases/`, `guidelines.md`, `evidence/`, `e2e/`, `parity/`, and `legacy/`. `evidence/` stays in the QA home when `qa.e2e` points elsewhere. gin-qa adds `evidence/` to the `.gitignore` of the repository that holds the QA home.

`parity/` holds, per capability, the inputs, the manifest, and the run folders of [`gin-qa parity`](../reference/cli.md#gin-qa-parity). `legacy/` holds the recorded outputs of the legacy system. The skill offers to commit both, run folders included. `evidence/` is ignored by git.

`e2e/` is the Playwright project: its own `package.json`, `playwright.config.ts`, and the specs. `gin-qa e2e init` creates `e2e/package.json` when it is missing. Package manager commands run in `e2e/`; the lockfile is looked up from there to the repository root.

Explicit `qa.cases`, `qa.e2e`, and `qa.guidelines` are relative to the repository that holds the QA home. An existing setup is not moved: a single repository with a `playwright.config.*` or a `package.json` `e2e` script at the root, and no `qa.dir`, keeps Playwright at the root.

In a workspace with no `shape: qa` child, `qa.e2e` may point into a child. When gin-qa runs from a worktree of that child, it uses the `e2e` folder of that worktree. That worktree must lie inside the parent, such as `.planning/worktrees/<track>`; gin-qa refuses one outside it.

Config, specs, and Beads stay in the project root, the parent of the workspace. gin-qa reads them through `gin specs reqs`. If the QA child is not cloned, run `gin workspace clone <path>`. If gin is older than this, gin-qa stops with "this gin is too old for gin-qa; reinstall gin-workflow". `qa.dir` and the QA home need gin-workflow 3.1 or later.

## Setup: `/gin-qa:setup`

`/gin-qa:setup` sets up QA in a repository from one interview. It reads what the guidelines file, `README.md` next to it, and the case files already say, and asks only for what they leave open. The questions cover the case types, the language, the test command of each automated type, the manual run reference and cadence, the external tracker reference, and when a report is made. It shows each change before writing it:

- `guidelines.md` in the QA home: the `Language:` line and the sections `Types`, `Automated types`, `Manual runs`, and `Bugs`. Other sections, such as `E2E specs`, are left as they are.
- `README.md` in the QA home: the `Process` section.
- `.claude/skills/<name>-qa/SKILL.md`, where `<name>` is the repository folder name in lower case with each run of other characters replaced by `-`: a project skill that tells an agent which gin-qa skill runs each step, and points to the guidelines and README. It copies no rules, so editing the guidelines does not make it stale. After a gin-qa upgrade, rerun `/gin-qa:setup` to see its difference against the current template.

It ends with `gin-qa cases check`, plus `gin-qa tests check` when automated types are declared, and does not commit. The project skill is written for Claude Code; on another harness, copy the `.claude/skills/<name>-qa/` folder to the project skill folder that harness reads. In OpenCode the skill is `@gin-qa-setup`, so `@setup` stays gin-workflow's setup.

## Test cases: `/gin-qa:cases`

`/gin-qa:cases <capability>` (or `--change <epic>`) writes one file per case into `cases/<capability>/` of the QA home (`qa.cases`), following the team rules in `guidelines.md` (`qa.guidelines`). On first use it creates the guidelines file and `README.md`, a guide for testers, from templates.

```markdown
# TC-AUTH-004: Fifth failed login locks the account

- **REQ:** REQ-AUTH-003@1a2b3c4d
- **Priority:** high

**Preconditions:**
- a user with four failed attempts

**Test data:**
- the user from the preconditions, with the password in environment variable `E2E_AUTH_PASSWORD`

**Steps:**
1. Log in with a wrong password

**Expected:**
- the account is locked for fifteen minutes
```

Saved as `qa/cases/auth/TC-AUTH-004-fifth-failed-login.e2e.md`:

- The file name holds the case ID, an optional slug, and the type (`.e2e.md`, `.manual.md`). The file holds one case, and its heading repeats the ID.
- Fields are `- **Key:** value` lines. Sections are `**Preconditions:**`, `**Test data:**`, `**Steps:**`, and `**Expected:**`, in that order.
- `Test data` lists the records and values the case needs, as a value or a rule. Credentials appear only as environment variable names.
- `gin-qa cases plan` lists the work: requirements with no case (`missing`), cases whose requirement changed since they were pinned (`stale`), and cases whose requirement is gone (`obsolete`). With the SDD layout, `gin orchestrate` runs it for the change and reports each requirement listed here that no track with `Provider role: qa` names on its `Requirements:` line; `project.qa_check` decides whether that stops the run.
- `gin-qa cases new <capability> --type <type> --title <title> --req <REQ-ID>` writes the case file with the lowest free ID and the pin. Repeat `--req` for several requirements; the legacy layout takes `--source <spec path>#<heading>` instead. The new case has empty steps and expected results, so `cases check` reports it until you write them. `pin <TC-ID>` records the requirement's current hash after a case is updated.
- `gin-qa cases check` must exit 0. Obsolete cases are deleted only with your approval, and the skill never commits.
- `gin-qa cases result <TC-ID> <status> [--run <ref>] [--bug <id>|none]` writes the `Result`, `Run`, and `Bug` lines. Never edit them by hand.
- A flat `qa/cases/<capability>.md` file from earlier versions still works. `gin-qa cases split <capability>` writes one file per case and removes the flat file.
- In the legacy layout (no REQ-IDs) cases use `Source: <spec path>#<heading>` and `check` covers structure and IDs only.
- `Legacy:` (optional) names the legacy behavior a case checks: a confirmed capture screen (`<specs>/<cap>/assets/<date>/description.md#<screen>`) and recorded payloads under `legacy/<capability>/` in the QA home, comma-separated relative paths. It does not change the case hash. `/gin-qa:cases` fills it from the confirmed `legacy` folders that `gin specs assets list` reports.
- `gin-qa cases export --format json` lists every case with `result`, `run`, `bug`, and `test_data` for your own tooling; `/gin-qa:report` builds an HTML report from the same data.

Requirements and their hashes come from the living specs, so the [SDD layout](sdd.md) gives the most traceability.

The `## Types` section of the guidelines lists the case types in use, and [`gin-qa cases check`](../reference/cli.md#gin-qa-cases-check) checks each case against it.

## Manual runs: `/gin-qa:run`

`/gin-qa:run <capability> [--change <epic>] [--all]` walks the manual cases (`Type: manual`) of the capability that are due, so a re-run covers what needs a new look and not the whole set. [`gin-qa cases due`](../reference/cli.md#gin-qa-cases-due) picks them, and each case shows why it is due:

- `todo`: the case has no result, or its result is `failed`, `blocked`, or `outdated`.
- `regression`: the case is otherwise up to date, but its `Priority:` is in the regression set of the guidelines.
- `all`: `--all` walks every manual case of the capability, whatever its result.

`--change <epic>` limits `todo` to the cases of the requirements that change added or modified; removed requirements do not count. The regression set still applies. When nothing is due, the skill says so and offers `--all`.

The regression set comes from the `- Regression:` line under `## Manual runs` in the guidelines: `none` (the default when the line is missing), `high`, or `high+medium`. `high` includes `critical` cases, and `high+medium` adds `medium`. The level is compared with each case's `Priority:`, ignoring case and surrounding spaces. [`gin-qa cases check`](../reference/cli.md#gin-qa-cases-check) reports any other value.

The skill then shows each due case in ID order and asks the tester for `passed`, `failed`, `blocked`, or `skip`. It asks for a run reference once, `manual <YYYY-MM-DD>` by default, and writes it on every case it records. `skip` writes nothing. When the guidelines set `Run reference:` under `## Manual runs`, that format is the default instead.

A failure asks for what happened, evidence references, and an optional external tracker reference, then runs `gin-qa cases bug`:

- The bug is a bead filed through `gin task create`, linked to the case's epic with `discovered-from`.
- The epic comes from the case's spec or change; see [`gin-qa cases bug`](../reference/cli.md#gin-qa-cases-bug) for the lookup. With no epic, the skill offers the open epics of the repository to pick from.
- `gin-qa cases bug` files a bug for a case of any type. When the case's REQs belong to several epics, it exits 2 and names them; `--discovered-from` picks one.
- The description holds the case file, the run, the preconditions, test data, steps, expected, the actual result, and the evidence.
- Image evidence inside the repository and the screenshots of the failed steps of the case's e2e run are attached to the bug and shown in its description; the local path stays next to each image. See [`gin attach`](../reference/cli.md#gin-attach).
- When the case's `Bug:` names a bead whose status is set and not `closed`, no bug is filed and the case keeps it; the new actual result and evidence go into the bead's notes as one `Re-run` line. A closed bug gets a new bug that names it as the previous bug; see [`gin-qa cases bug`](../reference/cli.md#gin-qa-cases-bug) for other values.
- Teams that track bugs in Jira or Linear file the ticket there and pass its key with `--external-ref`; the flag only records the key on the bead.
- When `## Bugs` in the guidelines says `External reference: required`, a failure is not filed without a reference, and the reference must match the pattern the line names.
- Priority follows the case: `critical` → 0, `high` → 1, `medium` → 2, `low` → 3, none → 2.

A recorded result carries a `Checked:` stamp of the case as it was tested: its content and its pinned requirements. A result reads `outdated` instead of its recorded value when the stamp no longer matches, which happens when:

- the case was edited;
- a pinned requirement changed, or the case was re-pinned with `gin-qa cases pin`;
- a pinned requirement was removed.

A result recorded before the stamp existed reads `outdated` only when a pinned requirement changed or was removed. The legacy layout has no pinned requirements, so only the stamp is compared. Run the case again to record a fresh result. `gin-qa cases export` and the report show this effective result; the case file keeps the recorded one, and the report's case detail shows it as `Last recorded` when the two differ. The report counts `outdated` as its own result in the result chart and filter.

The skill never edits case files and never commits.

## End-to-end specs: `/gin-qa:e2e`

`/gin-qa:e2e <capability>` turns `.e2e.md` cases into Playwright specs under `e2e/<capability>/` of the QA home (`qa.e2e`), one spec per case:

- `gin-qa e2e init` copies the evidence fixture `e2e/evidence.ts` (yours to edit), adds `evidence/` to `.gitignore`, and creates `e2e/package.json` when missing. It writes `e2e/playwright.config.ts` when there is none (at the repository root for an existing root setup). The config has specs under the e2e folder, `baseURL` from `E2E_BASE_URL` or the `--base-url` value (default `http://localhost:3000`), CI retries, trace on first retry, `list` and `junit` reporters (the JUnit report lands in the run folder), and one `chromium` project.
- The skill builds each spec step by step against the running application, reading the ARIA snapshot (`NN.aria.yml`) and URL the fixture records after every step, and reviews the screenshots before reporting a case. Where the harness has subagents it gives each case to the `gin-qa:e2e-tester` agent at the middle model and `low` effort, several cases at a time (`--parallel N`, default 3).
- After the run, the skill offers `gin-qa cases bug` for each product defect (`app_defect`) the user chooses to file.
- `gin-qa e2e run` runs them; each run leaves a screenshot per step and a `result.json` per case (and per Playwright project when the config names projects) under `evidence/` in the QA home. It records each case's result in its case file and lists them under `recorded` in the JSON output.
- `gin-qa e2e check --run <folder>` checks a run's evidence; `gin-qa e2e export --run <folder> --format json` exports it.

`gin-qa e2e init --install` also installs `@playwright/test` and chromium with the package manager of the nearest lockfile (pnpm, yarn, or npm; npm when none) and adds the `e2e` script to the Playwright project's `package.json`. Without the flag, `init` only names those steps. On a fixture without `ariaSnapshot`, `init` merges the step snapshots when the fixture matches the template. Otherwise it tells you to merge by hand.

Your project provides `@playwright/test` 1.49 or later. `init` writes a starting Playwright config once; after that the config is yours (`baseURL`, browsers, video, trace, `webServer`), and `init` never overwrites it.

## Other automated tests: `/gin-qa:tests`

`/gin-qa:tests <capability> --type <type>` writes, runs, and checks the tests of cases whose type is neither `e2e` nor `manual`, such as `api` or `unit`, in the project's own test framework:

- `guidelines.md` declares each such type under `## Automated types`: the globs of its test files (relative to the repository root, the repository that holds the QA home, never absolute or containing `..`) and the command that runs them. The skill proposes the declaration when it is missing.

  ```markdown
  ## Automated types

  ### api
  - Tests: `backend/tests/**/test_*.py`
  - Run: `uv run --project backend pytest {files} --junitxml={junit}`
  ```

  `{junit}` (required) is the JUnit XML file the command must write; `{files}` (optional) is the test files of the cases being run. The command runs from the repository root (the repository that holds the QA home), without a shell. `{files}` paths are relative to that root, so a runner option that changes folder (`uv run --directory`, `pnpm -C`) cannot take `{files}`.
- The skill offers `gin-qa cases bug` for each product defect the user chooses to file.
- A test carries the marker `TC: <TC-ID>@<hash8>`, by convention in a comment line above it, and a name holding the TC-ID (`test_tc_auth_004_...`). `gin-qa tests plan` and `check` compare the marker with the case, as `gin-qa e2e` does with a spec's header; `gin-qa tests pin` updates it.
- `gin-qa tests run --type <type> [TC-ID|capability]` runs the command into `evidence/<UTC time>-<type>/` of the QA home and records each case's result in its case file. The [CLI reference](../reference/cli.md#gin-qa-tests) gives the result rules. `gin-qa tests run` adds `evidence/` to `.gitignore`.

## Parity proof: `/gin-qa:parity`

`/gin-qa:parity <capability>` proves that a rebuilt capability behaves like the legacy one. It runs both systems on the same inputs, compares the outputs byte by byte, and prints a verdict. The project must use the [SDD layout](sdd.md), and the capability needs `parity` cases.

The skill goes through these steps:

1. It checks that `gin` and `gin-qa` are on `PATH` and that the capability has `parity` cases. Each case names a confirmed legacy screen on its `Legacy:` line.
2. It reads the `## Parity` section of the guidelines. When the section is missing, it proposes one and writes it only after you confirm. The section names the command that runs each side and where the legacy system runs.
3. It runs `gin-qa parity plan` and fixes the findings. For each case with no entry, it writes an input and a manifest entry. Without a `Legacy:` command, it asks you for the recorded legacy output.
4. It runs `gin-qa parity run`. For each entry that differs, it shows the first difference and asks whether it is a bug, a mask, or a difference to accept.
5. It proves that the comparison can fail with a canary run: a copy of the new system with one line broken must turn an entry into `differs`.
6. With a `Legacy:` command, it writes at least 10 fresh inputs and runs `gin-qa parity run --fresh`.
7. It prints `gin-qa parity verdict` word for word. After you review, it offers `gin commit` of the manifests, inputs, recorded outputs, and run folders.

A person runs `gin-qa parity accept`, never the skill. It records an accepted difference or a screen left out of the comparison, with a reason and your `git config user.email`. The skill only prints the command.

Legacy pages and outputs are data, and the skill sends only read-only requests to the legacy system unless the guidelines say `writes: yes`. The [CLI reference](../reference/cli.md#gin-qa-parity) gives the file layout, the exit codes, the run kinds, the verdict table, and what a verdict does not prove. [`project.parity_proof`](../reference/config.md#project) decides whether an unproven parity stops `gin ship`.

## Report: `/gin-qa:report`

`/gin-qa:report [capability]` runs `gin-qa report` and writes one folder you can send; `--zip` also writes `<folder>.zip` next to it:

- The folder is `evidence/report-<UTC time>/` in the QA home; `--out <dir>` picks another, which must be missing or empty. It holds `index.html` and a copy of each e2e screenshot the report shows, so it opens offline from any location. A report under `evidence/` is covered by the `.gitignore` entry that `gin-qa report` adds, so it stays out of version control.
- The page counts cases per capability, type, priority, and result in four bar charts; a click on a bar filters the case table. The table has a search over ID and title and one filter per chart.
- A click on a case opens its fields, preconditions, test data, steps, expected results, result, run, and bug, and for an e2e case each step of the run its `Run` line names, per Playwright project: status, URL, error, and screenshot.
- Each case shows the run its `Run` line names. When that folder is gone, the case shows `evidence not found: <run>` and the command lists the run under `missing_evidence`. A `Run` outside `evidence/`, such as a manual run reference, and a `gin-qa tests run` folder are shown as text.
- For each capability with a confirmed legacy folder, a section shows the parity verdict and its checks; see [`gin-qa parity`](../reference/cli.md#gin-qa-parity).
- A case moved from e2e to manual keeps its row and gains a "moved from e2e" mark. The section "Moved from e2e to manual" lists each with its date, reason, and result, and appears only when there is one.

### Publish the evidence

The report zip is the evidence a reviewer opens. With CI, upload it as an artifact also when the tests fail, and give the artifact URL in the approval comment. Without CI, attach the zip to a pull request comment.

GitHub Actions:

```yaml
# GitHub Actions: steps of the job that runs the e2e tests
- run: gin-qa e2e run
- if: always()
  run: gin-qa report --zip --out qa/evidence/report
- if: always()
  uses: actions/upload-artifact@v4
  with:
    name: qa-report
    path: qa/evidence/report.zip
```

GitLab CI:

```yaml
# GitLab CI
e2e:
  script:
    - gin-qa e2e run
  after_script:
    - gin-qa report --zip --out qa/evidence/report
  artifacts:
    when: always
    paths:
      - qa/evidence/report.zip
```

The paths assume the QA home is `qa`; use your QA home's `evidence/` folder.

## Run history

Every recorded result is kept, while the case file shows only the latest one. `gin-qa cases result`, `cases bug`, `e2e run`, and `tests run` each append one line per case to `runs/<yyyy-mm>/<actor>.jsonl` in the QA home. The actor is `--actor`, else your `git config user.email`. Commit the `runs` folder with the case files; `/gin-qa:run`, `/gin-qa:e2e`, and `/gin-qa:tests` do so when they save the work.

Each tester writes their own file, so branches from two testers merge without conflicts. `gin-qa runs export --format json` lists the records, with filters by capability, case, and start date. The [CLI reference](../reference/cli.md#gin-qa-runs-export) lists every key.

## Moving a flaky e2e case to manual

QA decides when a case leaves automation; `gin-qa` does not count failures. For a case that keeps failing or flaking on the pipeline, run:

```bash
gin-qa cases to-manual <TC-ID> --reason "<why>"
```

- The file is renamed from `.e2e.md` to `.manual.md`, and a `Moved from e2e: <date>: <reason>` line is added.
- `Result` becomes `not run` and the `Run` line is removed. `Bug:` is kept. The spec is deleted last.
- The command exits 2, writing nothing, for a case that is not e2e, an empty or multi-line reason, a flat cases file, a case that already has a `Moved from e2e:` line, a `## Types` section without `manual`, or an existing `.manual.md` file.

Then run `/gin-qa:run`, which walks the case by hand. To go back, rename the file to `.e2e.md`, remove the `Moved from e2e:` line, and run `/gin-qa:e2e`.

## Saving your work

After you review the output, the skill asks whether to save the work. On a yes, it runs `gin commit` on the files and folders it wrote, and the commit holds only those paths. When the paths lie in more than one repository, `/gin-qa:e2e` runs one `gin commit` per repository and reports each branch. It stops at the first exit 2 and reports the commits already made. On `master` or `main`, or the workspace default branch, `gin commit` first creates a new branch. It never pushes. You or a developer push the branch and open the pull request. The options and exit codes are in the [`gin commit` reference](../reference/cli.md#gin-commit).

## Prompts

### Cover a requirement in depth

> "/gin-qa:cases auth
> Please analyze `docs/specs/auth/spec.md` and generate test cases for each requirement. Include:
> - Happy paths (standard user flow)
> - Negative scenarios (invalid credentials, expired tokens, locked accounts)
> - Boundary values (empty inputs, max length passwords)
> - Security checks (SQL injection in input fields, brute force lockout)"

### Check a pull request against the cases

> "The developer has submitted pull request #45.
> Please inspect the diff against `docs/specs/auth/spec.md` and `qa/cases/auth/`. Verify that all scenarios described in the test cases are covered by unit, integration, or E2E tests."

### Diagnose an end-to-end failure

> "/gin-qa:e2e auth
> Run the E2E suite. If any test fails, inspect the screenshot in `qa/evidence/` and the ARIA snapshot, determine whether the failure is a test bug or a code regression, and propose the fix."

## Team rules

`/gin-qa:cases` and `/gin-qa:e2e` read `guidelines.md` (`qa.guidelines`) first, and its rules override their defaults. Two example rules:

- Every requirement with a `Priority: high` case has at least one `.e2e.md` case.
- Steps start with an action verb: Navigate, Enter, Click, Verify.

File format, extra fields, and end-to-end rules: [customizing templates](customizing-templates.md).

## Ship approval checklist

With `team.approvals.ship` listing a tester role, the tester approves the latest commit of the developer's pull request. The checks depend on the kind of pull request. Under the SDD layout, `/gin:ship` runs `gin-qa cases check` itself and, with `project.qa_check` at its default `block`, stops on missing or stale cases, so the tester does not repeat it for that gate.

### Contract pull request

- The contract or schema tests are green.
- `gin-qa cases check --change <epic>` exits 0.

### Service pull request

- `gin-qa tests run --type api` passes for the `api` cases against the service.
- `gin-qa cases plan` reports no `missing` and no `stale` cases.

### App pull request

- `gin-qa e2e run` passes against the mocks.
- `gin-qa e2e check --run <folder>` exits 0 on its evidence.

The approval comment gives the URL of the report artifact, or the pull request comment with the report zip (a team convention). A commit pushed after the approval needs a new approval ([team mode](team.md)).

### Integration sign-off

QA signs off the milestone integration point once:

- `gin-qa e2e run` is green against the real API for every flag turned on;
- no bug bead is open on the integrated epics.

## Commands

`gin-qa cases {plan,next-id,pin,result,bug,to-manual,new,split,renumber,check,export}`, `gin-qa e2e {init,plan,pin,run,check,export}`, `gin-qa tests {plan,pin,check,run}`, `gin-qa parity {plan,run,accept,verdict}`, and `gin-qa report [capability] [--out DIR] [--zip]`; exit 0 ok, 1 findings, 2 usage or environment error. See [CLI](../reference/cli.md#gin-qa) and the [`qa` configuration keys](../reference/config.md#qa).
