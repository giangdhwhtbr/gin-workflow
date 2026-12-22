---
name: cases
description: Write or update test cases from gin specs, one file per case, traced to REQ-IDs and checked by the gin-qa CLI.
---

# Test Cases

Writes the test cases of a capability, one file per case, so that every case traces to a REQ-ID and `check` exits 0. `/gin-qa:cases <capability>` or `/gin-qa:cases --change <epic>`. Commands are `gin-qa cases <command>`; exit 1 means findings to fix, exit 2 wrong usage or a missing tool.

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa`. When a command says `gin setup is required`, tell the user to run `/gin:setup` and stop.
2. `plan <capability>` (or `plan --change <epic>`) `--format json` gives `cases` (the folder), `guidelines` (a file), and the work: `missing`, `stale`, `obsolete`.
3. Read the guidelines file; its rules override this skill. If it does not exist, create it from [guidelines.md](../../templates/guidelines.md) and tell the user to adapt it. Create a missing `README.md` next to it from [qa-readme.md](../../templates/qa-readme.md).
4. Before adding cases to a flat `<cases>/<capability>.md` file, run `split <capability>`. On refusal, show the findings to the user and stop.
5. One file per case, in the format of [cases.md](../../templates/cases.md): `<cases>/<capability>/<TC-ID>-<slug>.<type>.md`.
   - The slug is the title in lower-case words joined by `-`. The type is one of `## Types` in the guidelines (without that section, the suffix the guidelines name). For another type, first ask the user to confirm adding `` - `<type>`: <what it covers> `` to `## Types`.
   - `REQ` holds `REQ-<ID>@<hash8>`, several separated by `, `. `Legacy` holds the confirmed legacy screen (`<description.md path>#<screen>`) and any recorded payload (`<QA home>/legacy/<capability>/<file>`) the case compares against, comma-separated, as relative paths. Extra fields are allowed; a `Type:` line is not.
   - `**Preconditions:**` and `**Test data:**` are optional. Write `Test data` when a case needs specific records or values: each item is a literal value or a rule for producing one ("a unique 15-digit IMEI per run"). Name credentials only by environment variable; never write a secret value.
6. `missing`: read each REQ at its `source` and write at least one case per scenario, plus the boundary and error cases the requirement implies.
   - `new <capability> --type <type> --title <title> --req <REQ-ID>` creates the file with the ID and the pin; then fill it in. Never pick numbers yourself. A further REQ takes its `hash8` from the plan.
   - Then run `gin specs assets list <capability> --format json`. For each `legacy` row with a `confirmed` date, read its `path` (screens, fields, rules) and write cases, with `Legacy: <path>#<screen>`, for the behavior no case covers yet. Do not use a `legacy` row without a `confirmed` date; name it in the report. On exit 2 (unknown capability), skip this and say why.
7. `stale`: re-read the REQ at `source`, update the case to match, then `pin <TC-ID>`. Never type a hash by hand.
8. `obsolete`: list the cases with their reason and delete only those the user chooses.
9. `Result`, `Run`, and `Bug` lines are written by `result <TC-ID> <status> [--run <ref>] [--bug <id>|none]`, never by hand.
10. Repeat `check` (with `--change <epic>` when scoped to a change) until it exits 0. Then report the cases added, changed, and removed.
11. Close gaps in the numbers only when the user asks: run `renumber <capability> --dry-run`, show the mapping, and on a yes run `renumber <capability>`, then `check`, `gin-qa e2e check`, and `gin-qa tests check`. A refusal lists what to fix first.
12. After the user reviews, ask whether to save. On a yes, run `gin commit <cases>/<capability>/ -m "<capability>: <what was written>"` and show what it prints; on exit 2, change nothing. After a renumber, also name every file it printed: it changes e2e specs, test files, and evidence outside the cases folder.

Legacy layout (no REQ-IDs): cases use `Source: <spec path>#<heading>` instead of `REQ:`, and `new` takes `--source <path>`. `plan` has no work list, the asset list is empty, and `check` covers structure and IDs only.

An HTML report: `/gin-qa:report`. A manual run: `/gin-qa:run`. Other formats: build them from `export --format json`, which lists every case with its fields, `result`, `run`, `bug`, and `test_data`.
