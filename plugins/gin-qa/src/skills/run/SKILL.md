---
name: run
description: Walk the manual test cases of a capability with a tester, record each result, and file a bug bead linked to the case's epic for each failure.
---

# Manual Run

Ends with a recorded result for each manual case that is due, and a bug for each failure the tester chose. `/gin-qa:run <capability> [--change <epic>] [--all]`. The commands below write the results and bugs; never edit a case file yourself.

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa`.
2. Run `gin-qa cases due <capability> [--change <epic>] [--all] --format json` and keep its `cases` in order. None: say nothing is due, offer `--all`, and stop.
3. Ask the tester once for a run reference. The default is the `Run reference:` under `## Manual runs` in the guidelines (`gin-qa cases plan <capability> --format json` names the file under `guidelines`), filled in with today's UTC date; without one, `manual <YYYY-MM-DD>`.
4. Show one case at a time: ID and title, preconditions, test data, numbered steps, expected, its `reason` and `effective_result`, and its current `result` and `bug`. Ask for `passed`, `failed`, `blocked`, or `skip`. The tester gives every answer: never choose a result or file a bug on your own judgement. Each value is one line; ask again for an empty answer, and quote every value for the shell.
   - `passed` or `blocked`: run `gin-qa cases result <TC-ID> <status> --run "<ref>"`.
   - `skip`: write nothing.
   - `failed`: ask what happened instead, the evidence references (screenshots, logs, links; none is fine), and an external tracker reference. The reference is optional unless `## Bugs` in the guidelines says `External reference: required`; then ask again until one is given and matches the pattern, when the line names one. Then run `gin-qa cases bug <TC-ID> --actual "<text>" [--evidence "<ref>"]... [--external-ref "<ref>"] --run "<ref>" --format json`, which attaches image evidence and the failed-step screenshots of an e2e run.
   - `cases bug` exits 2 with `no epic for <TC-ID>`, `several epics for <TC-ID>: ...`, or `no such bead`: offer the epics it lists (id and title from `gin task show`), or else those of `gin task list --type epic --json`, plus another bead id. Run it again with `--discovered-from <bead>`. Any other exit 2 (no Beads, no `gin task`): show stderr and ask whether to go on with the next case.
5. End with the number of passed, failed, blocked, and skipped cases.
6. Report each bug as `<TC-ID> <bug>`, marked filed (`created: true`) or kept open (`created: false`). A kept bug got the new actual result and evidence in its notes.
7. After the tester reviews, ask whether to save. On a yes, run `gin commit <paths> -m "<capability>: <what was written>"` and show what it prints; on exit 2, change nothing. The paths are the case files whose lines changed, the `runs` folder next to the cases folder (`qa/runs` by default), which holds the run history of these results, and `.gitattributes` when `git status` lists it.
