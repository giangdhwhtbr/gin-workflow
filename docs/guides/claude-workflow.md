# Working with Claude Code

Keep your own settings in your home folder and the team's settings in the repository. Then switch context between stages and give each parallel session its own worktree. This guide covers the three habits.

## Personal customization without affecting the team

Anything you put in the repository is shared with the team once it is committed. Anything in your home folder or in a git-ignored file stays on your machine.

```mermaid
flowchart LR
  subgraph shared["Shared, committed to git"]
    A[".agent-workflow/config.yaml"]
    B["AGENTS.md and CLAUDE.md"]
    C[".planning/knowledge/"]
  end
  subgraph personal["Personal, never in a git diff"]
    D["~/.claude/CLAUDE.md"]
    E[".git/info/exclude"]
    F["/model and harness-override"]
    G["executables.local.yaml"]
  end
```

Use the personal side for these:

- `~/.claude/CLAUDE.md` holds instructions that Claude Code loads in every project, including every `.planning/worktrees/<id>` worktree, so nothing lands in the repository.
- `.git/info/exclude` ignores personal scratch files in the repository without editing the shared `.gitignore`.
- `/model` changes the model of your Claude Code session. `gin setup harness-override --harness <name>` sets a session override of the main harness, and `--clear` removes it.
- `.agent-workflow/executables.local.yaml` records where the CLIs live on your machine when they sit outside your `PATH`. The file is git-ignored. See [configuration](../reference/config.md#executableslocalyaml).

A `~/.claude/CLAUDE.md` that answers in Vietnamese and keeps technical text as written:

```markdown
## Response language

Reply in Vietnamese. Keep code, identifiers, file paths, commands, and log output verbatim.
```

Share a lesson with the team through `.planning/knowledge/` or `bd remember`, not through your personal files. Personal memory stays under `~/.claude/`.

## Context hygiene and session habits

Start each lifecycle stage with a small, relevant context. A long session carries old decisions into new work and costs more tokens per turn.

- Pick the model before you run a stage skill. See [Using AI effectively](ai-strategy.md#model-and-effort-by-stage).
- Run `/clear` between stages such as `discuss`, `plan`, and `execute`. Each stage reads the spec, plan, or beads from disk, so it loses nothing. Each stage ends with one line, `Next: /clear, then <command>`, that says what to type after the clear.
- The hooks file that `install.sh` or `install.ps1` writes runs `gin prime --hook` after a start, `/clear`, a resume, or a compaction. It adds the state card to the context: the workflow, its stage and gates, the spec and plan, the ready tracks, the open questions, the next command, and the Beads memories. A session not yet bound to a workflow gets the one last worked on in the same folder, or a list of the open ones. See [`gin prime`](../reference/cli.md#gin-prime). A plugin installed only from the marketplace has no such hook.
- Before a compaction, the `PreCompact` hook runs `gin prime --pre-compact`, which tells the summary to keep the decisions and answers given in chat word for word.
- The card carries the Beads memories, each cut to 160 characters (`bd recall <key>` prints the full text), so neither `bd prime` nor a `bd setup claude` hook is needed at session start; `bd prime --no-memories` prints the Beads command reference.
- `/gin:setup` offers `autoCompactWindow: 200000` in `~/.claude/settings.json` when the key is not set, so a session compacts near 200K tokens instead of near its 1M window.
- Run `/compact` when you continue inside one stage and the session has grown long.
- Look up code with `codegraph explore "<symbols or question>"` before you grep. See [recommended tools](recommended-tools.md).
- For tracks with no `Human gate:`, print a goal with `gin goal --workflow-id <id>` and give it to `/goal`. The goal lists the open tracks in dependency order and leaves out tracks that wait for a human.

`/model`, `/clear`, `/compact`, and `/goal` are Claude Code commands. Their behavior comes from Claude Code, not from gin-workflow.

## Running a workflow with /gin

`/gin` keeps the discuss conversation in your main session, because the questions and answers are yours. It moves the heavy work out of that session.

- The plan is drafted by a subagent in a fresh context. Your session only receives the track summary and asks for your approval.
- The tracks run in the `gin:run-tracks` workflow, which runs the tracks outside your session. See the next section.
- At each stop, `/gin` ends with `Next: /clear, then /gin`. Run `/clear` and then `/gin` to continue with a fresh context. The state is on disk, so nothing is lost.

Claude Code asks you to allow each workflow run. That prompt is expected.

With `project.auto_execute: false`, `/gin` stops once orchestration is done, so you can read the plan and the tracks before any code changes. A later `/gin` then starts at execute and runs it. The setting is described in [configuration](../reference/config.md).

## Running execute as a workflow

On Claude Code, `/gin:execute` with no argument runs the ready tracks that need no person in one workflow run. Claude Code asks you to allow the run, and that prompt is expected. A stopped or declined run is not resumed: the next `/gin:execute` starts from `gin execute prepare` and selects the claimed tracks again. The commands are in [`gin execute`](../reference/cli.md#gin-execute).

Set `"disableWorkflows": true` in a Claude Code settings file, or `CLAUDE_CODE_DISABLE_WORKFLOWS=1` in the environment, to turn the path off. `/gin:execute` then runs the in-session loop and says why. `gin goal` with `/goal` stays available.

## Running several sessions in parallel

Give every session its own worktree from its first minute. A checkout has one `HEAD`, so two sessions in one checkout commit onto whichever branch was switched to last.

These are conventions, and no workflow setting enforces them:

- Keep the main checkout on the base branch (`master` or `main`). No session switches its branch.
- Create the session's worktree before `/gin:discuss` writes the spec, then open Claude Code in that folder:
  ```bash
  git worktree add .claude/worktrees/<topic> -b feat/<topic> <base>
  ```
  `gin orchestrate` later branches each track worktree from `feat/<topic>` as usual. In a workspace the session worktree is a worktree of the parent, where specs and plans live.
- Run background or scheduled sessions that edit files in a worktree, never in place.
- Remember what worktrees still share: the branches (a branch is checked out in one worktree at a time), the stash (never run a bare `git stash pop`), the Beads database, and the installed plugins. Running `install.sh` after one epic ships changes the skills that every running session uses.
- Ship one epic at a time. Merging into the base branch needs a checkout of it, and the `pre-push` hook runs the test suite on each push.

## Ship command and Claude Code's `/ship`

gin's stage is `/gin:ship`. It runs `gin ship check`, offers the options, and runs the one you pick as a `gin ship` command (see [`gin ship`](../reference/cli.md#gin-ship)). After a gin pull request merges, `gin ship close` cleans up and closes out.

`/ship` is Claude Code's own command and runs none of gin's checks or close-out. With gin installed, the first `/ship` typed in a session prints `Nothing started. /ship is a command built into Claude Code`; type it again to run the built-in.

After a gin pull request on GitHub outside team mode, `/steward` can watch it.
