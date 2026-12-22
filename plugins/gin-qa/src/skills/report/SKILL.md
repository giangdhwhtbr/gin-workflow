---
name: report
description: Write an offline HTML report of the test cases, with charts, filters, and per-step e2e screenshots, into one folder to zip and share.
---

# QA Report

Writes an offline HTML report folder of the cases and their evidence. `/gin-qa:report [capability]`.

1. When `gin-qa` is not on `PATH`, stop and name `install.sh --plugin gin-qa`.
2. Run `gin-qa report [capability] --format json`. On exit 2 (no test cases in scope, wrong usage, or a missing tool), show stderr and stop.
3. Tell the user the `report` path (`index.html`), the number of cases and screenshots, and each run in `missing_evidence`: its folder is gone or unreadable, so those cases show their result without steps.
4. To share the report, run `gin-qa report [capability] --zip`: it also writes `<folder>.zip`, with every screenshot the page shows. Do not commit the report; it lives in the git-ignored `evidence/` of the QA home. Publish it where the reviewer can open it: with CI, the job that runs the tests uploads the zip as an artifact, also when the tests fail, and the approval comment gives the artifact URL; without CI, attach the zip to a pull request comment and give that comment's link.
5. Do not open a browser, and do not change any case file.
