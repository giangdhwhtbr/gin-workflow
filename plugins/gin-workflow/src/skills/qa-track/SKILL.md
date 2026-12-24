---
name: qa-track
description: Use in a gin track routed to the `qa` provider role, to write or update gin-qa cases, automated tests, or e2e specs, validate them with gin-qa, and commit them like any track.
user-invocable: false
---

# QA track

The track's QA files in the QA home (gin-qa's `cases/`, test globs, or `e2e/`) are written, pass gin-qa's checks, and are committed on the track branch. These rules add to the rules of any track; they do not replace them.

1. Follow the gin-qa skill that matches the track's files: `gin-qa:cases` for case files, `gin-qa:tests` for automated tests, `gin-qa:e2e` for Playwright specs.
2. Work in the track's worktree: the `qa` child's worktree in a workspace, else the feature worktree. gin-qa finds the QA home from there.
3. Validate before review: `gin-qa cases check --change <epic>`; add `gin-qa tests check` when the track changed tests and `gin-qa e2e check` when it changed e2e specs. Exit 1 lists findings: fix them before review.
4. Commit the track's files yourself on the track branch with the track's bead in the message; gin-qa skills never commit. Run one `gin commit` per repository when the files lie in more than one, from the repository that holds the QA home (gin-qa prints paths relative to it) or with absolute paths. On exit 2, stop and report any commit already made.

For the session, not the worker: "Plan coverage", "Ship check", "Review coverage", "QA state", and "Covering cases" are sections of `session.md` in this skill's folder.
