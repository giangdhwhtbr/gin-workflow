---
name: tests
description: Write, run, and check automated tests for declared case types other than e2e in the project's own test style, traced to the cases.
---

# Automated Tests

Ends with a test per case of the chosen type, run, with each result recorded. `/gin-qa:tests <capability> --type <type>` or `/gin-qa:tests <TC-ID>... --type <type>`. Commands are `gin-qa tests <command>`; exit 1 means findings to fix, exit 2 means wrong usage, a missing tool, or an invalid `## Automated types` section (which `check` lists as findings with exit 1).

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa`. When a command says `gin setup is required`, tell the user to run `/gin:setup` and stop. For `e2e` use `/gin-qa:e2e`; `manual` cases have no tests.
2. Read the guidelines file (`plan --format json` names it under `guidelines`; `/gin-qa:cases` creates it); its rules override this skill.
3. When its `## Automated types` section has no `### <type>`: find the project's test runner and where tests of this kind live (existing tests, `pyproject.toml`, `package.json`), propose the subsection to the user, and write it only after they confirm:
   ```markdown
   ### <type>
   - Tests: `<glob>`, `<glob>`
   - Run: `<runner> {files} <JUnit option>{junit}`
   ```
   The `Tests:` globs are relative to the repository root and may not be absolute or contain `..`. `{junit}` is required: it becomes the path of the JUnit XML file the runner must write (`pytest --junitxml={junit}`, `vitest run --reporter=junit --outputFile={junit}`). `{files}` is optional and a whole argument: it becomes the test files of the cases being run, relative to the repository root, where the command runs without a shell. A runner option that changes folder (`uv run --directory`, `pnpm -C`) breaks `{files}`: point the runner at the project instead (`uv run --project backend pytest {files} --junitxml={junit}`) or leave `{files}` out. Then `check --type <type>` must show no declaration error.
4. `plan <capability> --type <type> --format json` gives the work: `missing`, `stale`, `orphan`. With TC-IDs, run `plan` for each one's capability (`TC-AUTH-004` is in `auth`) and keep only their rows.
5. `missing` and `stale`: take an existing test in the type's globs as the pattern (imports, fixtures, fakes, naming). For each case write, or update, a test that performs its steps with its test data and asserts its expected results:
   - its name contains the TC-ID (`test_tc_auth_004_locks_after_five_failures`, `it('TC-AUTH-004 locks the account')`): the JUnit name maps the result to the case;
   - a comment line right above it holds `TC: <TC-ID>@<hash8>` with the plan row's `hash8` (`# TC: TC-AUTH-004@1a2b3c4d`);
   - several cases may share a file, and a case may have several tests; its result is the worst of them.
   After updating a stale case's test, `pin <TC-ID>...`.
6. `orphan`: list the tests and delete only those the user chooses.
7. `run --type <type> <capability|TC-ID...> --format json`. When a test you wrote fails, fix the test if it is wrong; if the product is wrong, keep the test and report the case as a product defect with the failing assertion. `blocked` means the test was skipped or did not run under a name holding the TC-ID: fix the name. Repeat until each case is `passed` or a reported defect.
8. `check --type <type>` must print `ok`, or list only findings outside this scope, which you report without fixing.
9. Bugs: ask the user which product defects to file, and file only those, the way steps 4 and 6 of [run](../run/SKILL.md) file and report a `failed` case, with `--actual "<failing assertion>"`, `--evidence "<JUnit file or test id from the run output>"`, and `--run "<run folder>"`.
10. Report the tests added and changed, the run folder, each case's result, the defects and bugs, and any guidelines change. Never edit `Result`, `Run`, or `Bug` lines yourself: `run` and `cases bug` write them.
11. After the user reviews, ask whether to save. On a yes, run `gin commit <paths> -m "<capability>: <what was written>"` with the test files written and the files that step 7 of [run](../run/SKILL.md) names, and show what it prints; on exit 2, change nothing.
