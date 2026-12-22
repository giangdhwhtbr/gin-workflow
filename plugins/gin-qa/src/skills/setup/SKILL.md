---
name: setup
description: Set up QA for a project from one interview - guidelines, README, and a project QA process skill.
---

# QA Setup

Ends with the QA guidelines, README, and project QA skill of this repository written from one interview. `/gin-qa:setup`. It writes no case, test, or spec, and edits no case file.

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa` (or `--plugin all`) from a gin-workflow clone or through `remote-install.sh`. When a command says `gin setup is required`, tell the user to run `/gin:setup` and stop. Then read `project.layout` from `gin state --format json`; when it is not `sdd`, warn that `gin-qa cases plan` then has no work list and `cases check` covers structure and IDs only, name `artifacts.layout: sdd` (`/gin:migrate-specs`) as the fix, and continue.
2. Paths: the guidelines file is `qa.guidelines` in `.agent-workflow/config.yaml` (default `guidelines.md` in the QA home: the `shape: qa` workspace child, else `qa.dir`, default `qa`), and `README.md` sits next to it. The project skill is `.claude/skills/<name>-qa/SKILL.md`. `<name>` is the repository root's folder name in lower case, with each run of characters outside `a-z0-9` replaced by `-` and leading and trailing `-` removed.
3. Read the guidelines, the README, the project skill, and `gin-qa cases export --format json`, as far as they exist, and take every answer they already give. The types come from `## Types`, from a bullet that lists this project's types, and from the `type` of each exported case; the other answers from the managed part of the same name (step 5).
4. Ask only what is still unknown, one question per message:
   - the case types and what each covers (`e2e` and `manual` are built in; others are names such as `api` or `unit`);
   - the language cases are written in;
   - for each type other than `e2e` and `manual`, its `Tests:` globs and `Run:` command, proposed from the project's test runner and existing tests under the rules of step 3 of [tests](../tests/SKILL.md);
   - the manual run reference (default `manual <YYYY-MM-DD>`) and when manual runs happen;
   - whether a bug needs an external tracker reference (`none`, `optional`, `required`) and its pattern as a regular expression;
   - when a report is made and who receives it.
5. The managed parts are the guidelines' `Language:` line, its sections `## Types`, `## Automated types`, `## Manual runs`, and `## Bugs`, and the README's `## Process`, each in the format of its template: [guidelines.md](../../templates/guidelines.md) or [qa-readme.md](../../templates/qa-readme.md). A missing file is created from its template with the answers filled in; `## Process` keeps the template's lines and gets the cadence, the bug rule, and the report expectations.
   - For each managed part, show the current and the proposed text, and write it only after the user confirms. Leave every other line of both files as it is.
   - Under the same confirmation, propose removing a bullet that lists this project's types or tells the reader to add types, now replaced by `## Types`. The template's `- Type:` bullet stays.
   - Before writing `## Types`, name the existing cases whose type it leaves out, because `cases check` will report them.
6. Write the project skill from [project-skill.md](../../templates/project-skill.md). Replace `{{name}}`, `{{guidelines}}`, and `{{readme}}` (the two paths from step 2), and change nothing else; copy no rule from the guidelines into it. When the file exists and differs, show both versions and replace it only after the user confirms.
7. Run `gin-qa cases check`, and `gin-qa tests check` when `## Automated types` declares a type, until each prints `ok` or lists only findings the user chose to keep. Fix a finding in a file you wrote. Report one in an existing case file and offer to add its type to `## Types`.
8. Report the files created and changed and the check output. The project skill is written for Claude Code only; for other harnesses, `docs/guides/qa.md` says where to copy it.
9. After the user reviews, ask whether to save. On a yes, run `gin commit <guidelines> <readme> .claude/skills/<name>-qa/ -m "qa setup: <what was written>"` and show what it prints; on exit 2, change nothing.
