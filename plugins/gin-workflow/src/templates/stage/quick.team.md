In team mode, `--epic <id>` or `--milestone <id>` only names where the run is recorded.

With `project.team.enabled`, after the commit of step 7 on a new `quick/<slug>`:

1. Propose the capabilities the changed files touch (the Capability Map of `13-CAPABILITIES.md`, else the folders of `docs/specs/`) and let the member confirm them. List the covering cases per the Covering cases section of the `qa-track` skill.
2. Push `quick/<slug>` to `origin`, then open the pull request with the `team.host` command of `references/hosts.md` in the `team` skill, passing the description with the CLI's body or description option (for example `--body` for `gh`, `--description` for `glab`; check the CLI's `--help` for others), in a workspace child against its default branch. The description holds the summary, each verify command with its result, the covering cases, and `Needs ship approval: run gin team check --gate ship <pr-url> before merging.` A failed push or pull request stops here: report it; the commit stays.
3. Record the run with `gin task comment <id> "<text>"` on the `--epic` or `--milestone` id, else the only milestone whose `status` is `active` in `gin milestone list --json` (none or several: no comment; say so). A failed comment is reported and the run continues. The text, labels never translated:
   ```
   [gin quick] <branch> <pr-url>
   Summary: <one line>
   Files: <count>
   Author: <git email>
   Cases: <case-id>, <case-id> | none
   ```
4. With `team.beads_sync` set, `gin team sync`.

With `project.team.enabled`, the report of step 9 also names the pull request URL and where the run was recorded.
