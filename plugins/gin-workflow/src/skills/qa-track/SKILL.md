---
name: qa-track
description: Use in /execute for a track routed to the `qa` provider role, to write or update gin-qa cases, automated tests, or e2e specs, validate them with gin-qa, and commit them like any track.
user-invocable: false
---

# QA track

A track whose plan entry has `Provider role: qa` changes QA files in the QA home (gin-qa's `cases/`, test globs, or `e2e/`). Execute dispatches it like any track; these rules add to execute, they do not replace it.

1. Dispatch `gin:developer` at the track's route. Its instructions are the gin-qa skill that matches the track's files: `gin-qa:cases` for case files, `gin-qa:tests` for automated tests, `gin-qa:e2e` for Playwright specs. Pass `gin rules --files <case and test files>` as for any track.
2. The track runs in its worktree: the `qa` child's worktree in a workspace, else the feature worktree. gin-qa finds the QA home from there.
3. Validate before review: `gin-qa cases check --change <epic>`; add `gin-qa tests check` when the track changed tests and `gin-qa e2e check` when it changed e2e specs. Exit 1 lists findings: fix them before review.
4. gin-qa skills never commit. The developer commits the track's files on the track branch with the track's bead in the message, as execute requires: one `gin commit` per repository when the files lie in more than one, run from the repository that holds the QA home (gin-qa prints paths relative to it) or with absolute paths. On exit 2, stop and report any commit already made.
5. Review and close follow execute's Complete steps.

## Ship check

With `gin-qa` on PATH, `project.layout: sdd`, and `project.qa_check` not `off`, run `gin-qa cases check --change <epic> --format json`. Exit 1 (missing or stale cases) stops ship with its findings under `project.qa_check: block`, the default, and only warns under `warn`; exit 2 (usage or environment error) is reported and the check counts as skipped. Without gin-qa or the SDD layout, or with `project.qa_check: off`, ship says the QA check was skipped.

## Review coverage

With gin-qa installed, the reviewer treats `missing` or `stale` rows of `gin-qa cases plan --change <epic> --format json` for the track's REQs as missing tests.

## QA state

With `gin-qa` on PATH and `project.layout: sdd`, run from the QA home, for each epic of the report:

1. `gin-qa cases plan --change <epic> --format json` gives the `missing` and `stale` counts.
2. `gin specs reqs --change <epic> --format json` gives the REQ-IDs of the change (skip `section: REMOVED` and `section: RETIRED`). `gin-qa cases export --format json` gives the `failed` and `blocked` counts of the cases whose `reqs` ids belong to that set.
3. Show the newest non-empty `run` folder of those cases, only when gin-qa returns one.

Without gin-qa or the SDD layout, or when any command exits non-zero (exit 2 is a usage or environment error; another exit, such as an unknown change, also counts), report `QA state skipped: <reason>` with the command's error.

## Covering cases
For a quick change in team mode: with `gin-qa` on `PATH`, run `gin-qa cases export --format json` from the QA home and keep the `id` and `title` of each case whose `capability` is one the member confirmed (`cases plan` lists missing and stale work, not covering cases). Without gin-qa, without a confirmed capability, or on a non-zero exit, the result is `no covering cases found` and why.
