---
name: e2e
description: Write or update Playwright specs for e2e cases by exploring the running application, run them, and check the per-step evidence.
---

# E2E Specs

Gives each e2e case a passing Playwright spec with per-step evidence, then records the run. `/gin-qa:e2e <capability>` or `/gin-qa:e2e <TC-ID>...`, optionally `--parallel N` (default 3). Commands are `gin-qa e2e <command>`; exit 1 means findings to fix, exit 2 wrong usage or a missing tool.

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa`. When a command says `gin setup is required`, tell the user to run `/gin:setup` and stop. Then check the Playwright project (the e2e folder, or the root of an existing root setup):
   - No `<e2e>/evidence.ts` or no `playwright.config.*`: run `init --install`, which installs Playwright and chromium and adds the `e2e` script, and show its output. Without `--install`, `init` only names those steps. When the config is missing, first ask the user once for the application URL and add `--base-url <url>`; the config uses it when `E2E_BASE_URL` is unset.
   - `evidence.ts` without `ariaSnapshot`: run `init`, which merges the step snapshots. If it says to merge by hand, stop and ask the user to merge the block in [explore-case.md](references/explore-case.md).
   - An existing config without `baseURL`: ask for the URL and how to start the application. With one, do not ask.
2. `plan <capability> --format json` gives `e2e` (the folder), `guidelines` (a file), and the work: `missing`, `stale`, `orphan`. With TC-IDs, run `plan` and keep only those cases.
3. Read the guidelines file (`/gin-qa:cases` creates it); its rules override this skill.
4. Note `git status --porcelain`. Build each `missing` and `stale` case by [explore-case.md](references/explore-case.md), which ends with `done`, `app_defect`, or `blocked`. A failed or blocked case does not stop the others.
   - When the platform has subagents, give each case to `gin-qa:e2e-tester` at the middle model and `low` effort, at most N at a time. Send it the `plan` row, the guidelines path, and the path of `explore-case.md`; nothing else from this conversation.
   - Otherwise work through the cases one by one yourself.
5. When every case has ended, compare `git status --porcelain` with step 4: only these cases' spec files, and the `Result`, `Run`, and `Bug` lines of their case files, may have changed. Report any other change and ask the user before reverting it.
6. `orphan`: list the specs and delete only those the user chooses.
7. Rerun step 2 with the same scope, and fix until every `done` or `app_defect` case is out of `missing` and `stale`. A `blocked` case keeps its draft spec and is not retried. Then `run` the specs of the `done` and `app_defect` cases in one run: that folder is the official evidence (exploration runs stay in the git-ignored evidence root), and the run records each result in its case file.
8. Report the specs added and changed, the run folder with its results, each case's outcome line, and any `check` findings outside the scope, without fixing them.
9. Bugs: ask the user which `app_defect` cases to file, and file only those, the way steps 4 and 6 of [run](../run/SKILL.md) file and report a `failed` case, with `--actual "<step>: <error>"` and `--run "<run folder>"`. Pass `--evidence` only for images other than the failed-step screenshots, which `cases bug` attaches itself.
10. When the user decides that a case that keeps failing or flaking on the pipeline leaves automation, run `gin-qa cases to-manual <TC-ID> --reason <why>`. It renames the case to `.manual.md`, deletes the spec, and resets the result; `/gin-qa:run` then walks it.
11. After the user reviews, ask whether to save. On a yes, run `gin commit <paths> -m "<capability>: <what was written>"` once per repository: the spec files under `<e2e>/<capability>/` in the repository that holds `<e2e>`, and the files that step 7 of [run](../run/SKILL.md) names in the QA home. gin-qa prints paths relative to the repository that holds the QA home: run each commit from there, or pass absolute paths. Show what each prints; on exit 2, stop and report any commit already made.

Reports and other formats: build them from `export --run <folder> --format json`, which joins every e2e case with its `results` (one per Playwright project) and their screenshot and snapshot paths.
