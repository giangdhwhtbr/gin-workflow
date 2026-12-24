# QA checks of the session

What a stage reports about QA comes from gin-qa, or the stage says why it was skipped. Read the section that the stage names.

## Plan coverage

With `gin-qa` on PATH, `project.layout: sdd`, and `project.qa_check` not `off`, run `gin-qa cases plan --change <epic> --format json`. Each REQ of a `missing`, `stale`, or `obsolete` row goes on the `Requirements:` line of a track with `Provider role: qa`. Once the change has an epic, `gin orchestrate` names each REQ that no such track holds: a finding under `project.qa_check: block`, a warning under `warn`. Without gin-qa or the SDD layout there is nothing to check.

## Ship check

With `gin-qa` on PATH, `project.layout: sdd`, and `project.qa_check` not `off`, run `gin-qa cases check --change <epic> --format json`. Exit 1 (missing or stale cases) stops ship with its findings under `project.qa_check: block`, the default, and only warns under `warn`. Exit 2 (usage or environment error) is reported and the check counts as skipped. Without gin-qa or the SDD layout, or with `project.qa_check: off`, ship says the QA check was skipped.

## Review coverage

With gin-qa installed, the reviewer treats `missing` or `stale` rows of `gin-qa cases plan --change <epic> --format json` for the track's REQs as missing tests.

## QA state

With `gin-qa` on PATH and `project.layout: sdd`, run from the QA home, for each epic of the report:

1. `gin-qa cases plan --change <epic> --format json` gives the `missing` and `stale` counts.
2. `gin specs reqs --change <epic> --format json` gives the REQ-IDs of the change (skip `section: REMOVED` and `section: RETIRED`). `gin-qa cases export --format json` gives the `failed` and `blocked` counts of the cases whose `reqs` ids belong to that set.
3. Show the newest non-empty `run` folder of those cases, only when gin-qa returns one.

Without gin-qa or the SDD layout, or when any command exits non-zero, report `QA state skipped: <reason>` with the command's error. Exit 2 is a usage or environment error; another exit, such as an unknown change, also counts.

## Covering cases

For a quick change in team mode, with `gin-qa` on `PATH`: run `gin-qa cases export --format json` from the QA home and keep the `id` and `title` of each case whose `capability` is one the member confirmed (`cases plan` lists missing and stale work, not covering cases). Without gin-qa, without a confirmed capability, or on a non-zero exit, the result is `no covering cases found` and why.
