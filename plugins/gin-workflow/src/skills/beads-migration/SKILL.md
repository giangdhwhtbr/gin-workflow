---
name: beads-migration
description: Move a repository's .beads directory into ~/gin-beads/<name> and symlink it back.
disable-model-invocation: true
---

# Beads Migration

When the run ends, `<root>/.beads` is a symlink to a database in `<target>`, the backup exists, and the checks of step 8 pass. Load only when the user invokes it.

## Inputs

- `<root>`: the absolute path of the repository root.
- `<name>`: the repository's directory name (`basename <root>`).
- `<target>`: the target directory, default `~/gin-beads/<name>`. Never place it under a directory that has its own `.beads` (such as `~/gin-harness`): bd follows the symlink and opens the parent's `.beads` instead.

## Steps

1. In `<root>`, note the issue count, database name, and project id.
   ```bash
   bd count
   bd context
   ```

2. Stop if any process holds files in the database; no output means it is free.
   ```bash
   lsof +D <root>/.beads
   ```

3. Stop if `<target>` or today's backup path already exists (`mv` and `cp -a` would nest into it). Otherwise back up:
   ```bash
   mkdir -p ~/gin-harness/backup && cp -a <root>/.beads ~/gin-harness/backup/<name>-$(date +%F)
   ```

4. Move and link.
   ```bash
   mkdir -p ~/gin-beads && mv <root>/.beads <target> && ln -s <target> <root>/.beads
   ```
   Until step 5, `git status` shows tracked `.beads` files as deleted and `.beads` as untracked.

5. If `git ls-files .beads` lists files, untrack them and ignore the symlink. Use a `.beads` line with no trailing slash; `.beads/` does not match a symlink.
   ```bash
   git rm -r --cached .beads
   ```
   Add the `.gitignore` line in the same change. Commit on a feature branch, never on main/master, and only after step 8 passes.

6. Hooks: `git config core.hooksPath` often points into `.beads/hooks`; `mkdir -p` that directory if missing, then run `gin hooks install`.

7. Cross-repo dependencies: add an `external_projects` map to `<target>/config.yaml` naming the other databases. Write absolute paths; YAML does not expand `~`.
   ```yaml
   external_projects:
     "gin-workflow": /home/<user>/gin-beads/gin-workflow
     gin-harness: /home/<user>/gin-beads/gin-harness
   ```
   A providing bead carries the label `export:<capability>`; after it closes, `bd ship <capability>` marks it shipped. A needing bead declares `bd dep add <id> external:<project>:<capability>` and stays out of `bd ready` until then. bd 1.0.5 reports every external dependency as resolved in `bd ready`; `gin task ready` holds the bead until the capability ships, so use it.

8. Verify: `bd count` and `bd context` match step 1, and `gin task ready` and `gin state` run in the main checkout and in a new worktree. If anything differs, run Rollback and stop.

The harness database follows the same rule: `~/gin-harness/.beads` links to `~/gin-beads/gin-harness`, and the harness `.gitignore` ignores `.beads` and `backup/`.

## Rollback

```bash
rm <root>/.beads && mv <target> <root>/.beads
```

Or restore the backup copy. Then undo step 5 (`git restore --staged .beads` and the `.gitignore` line) and step 6 if they ran.
