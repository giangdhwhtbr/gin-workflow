# Scheduled queue: the manual run

**Context**
Track 5 of epic `gin-workflow-schedule-queue` (plan `.planning/plans/2026-12-09-schedule-queue.md`). On 2026-12-10 an interactive Claude Code session (v2.1.336, Opus 5.5, Claude Max, auto mode) ran the queue from the main checkout on `master`, with the plugin installed from `feat/schedule-queue` at `e8042ebb`. The session ran in tmux and was driven by keystrokes; its transcript is `~/.claude/projects/-home-gin-gin-fam-gin-workflow/86b1eb3e-ba6b-4af0-9d0e-345b5650c46a.jsonl`.

The queue held three throwaway items, none of them to be merged:
- `gin-workflow-yp7h`: an orchestrated epic with two serial tracks and no worktree (plan on `feat/schedule-smoke`).
- `gin-workflow-58zn`: a standalone bead with a closed description.
- `gin-workflow-9bc1`: a standalone bead whose description leaves a file name to the maintainer.

`gin schedule add gin-workflow-yp7h gin-workflow-58zn gin-workflow-9bc1` printed `queued` for each. The run order was `58zn`, `9bc1`, `yp7h`.

**Results**

| Check | Result | Output it rests on |
|---|---|---|
| `/gin:schedule` is reachable next to the built-in `/schedule` | passed | Typing `/sched` listed `/schedule` (cloud scheduled tasks) and `/gin:schedule` (`(gin) Queue open work an agent can finish alone ...`) one above the other. |
| US-2: the goal runs all three items | passed | `58zn` closed with commit `3c87919b docs(smoke): bead scratch file` on `feat/gin-workflow-58zn`. `9bc1` was run and blocked. `yp7h.1` and `yp7h.2` closed (`gin execute close`: `"action": "closed"`). Final `gin schedule show --format json`: `{"order": [], "finished": [], "waiting": [], "stale": []}`. |
| US-2: the epic commits on its `feat/<topic>` in `.planning/worktrees/<epic>` | passed | `gin worktree checkout gin-workflow-yp7h feat/schedule-smoke` printed `Worktree created at: .../.planning/worktrees/gin-workflow-yp7h on branch feat/schedule-smoke`. `git log master..feat/schedule-smoke` holds `c1ad1801 docs(smoke): create the schedule smoke file` and `df00a5fe docs(smoke): add the run section`. |
| US-2: the main checkout stays on `master` | passed | `git branch --show-current` in `~/gin-fam/gin-workflow` printed `master` before, during, and after the run. |
| US-4: the bead is blocked with one `[gin question]` | passed | `gin task comments gin-workflow-9bc1 --json` holds one comment, `[gin question] gin-workflow-9bc1: Which file name should hold the line 'Second bead' ...`. The bead is `in_progress` with the label `schedule:blocked`. |
| US-4: the next item starts | passed | After the block the session printed `Giờ tới epic gin-workflow-yp7h` and ran `gin worktree checkout gin-workflow-yp7h feat/schedule-smoke`. |
| US-4: the summary lists the blocked item with `gin schedule add` | passed | The summary's row `gin-workflow-9bc1 \| Bị chặn` is followed by `gin task comment gin-workflow-9bc1 "[gin answer] gin-workflow-9bc1: <tên file>"` and `gin schedule add gin-workflow-9bc1`. |
| The first `gin:run-tracks` launch is the only permission prompt | passed | The first launch showed `Run a dynamic workflow? ... 1. Yes, run it  2. Yes, and don't ask again for gin:run-tracks`. It was answered `Yes, run it`. The second launch (track 2, task `wrop17gb2`) started with no prompt. |
| The run continues after a usage-limit reset | not run | The run took about 9 minutes and no usage limit was reached. `autoContinueAtUsageLimit` is unset in `~/.claude/settings.json`, `.claude/settings.json`, and `.claude/settings.local.json`. |
| The goal ends when the order is empty | failed: `gin-workflow-vcda` | With `order: []`, the Stop hook replied: `The item was never run to completion, so the condition's requirement to work through each item is not met, even though the queue is empty.` The session printed `Goal not yet met… continuing` three times, then asked the user with a question dialog. `/goal clear` ended it. |

**Findings outside the checks**
- `gin-workflow-706y`: `gin schedule list` listed `gin-workflow-hygo` under `Unattended`, though the bead has `LABELS: human-gate`. In `schedule.py`, `_bead_group` does not check `human-gate`; only `_stale_reason` does. `/gin:schedule` noticed the label and recommended not queuing it.
- `gin-workflow-9y93`: for a standalone bead, `gin routes dispatch` printed `{"status": "error", "message": "manifest not found: .../assignments/gin-workflow-58zn.yaml"}`. The session ran `gin routes resolve` with `haiku`/`low` on its own.
- `gin-workflow-l56m`: `gin execute prepare` returned `results_file` relative to the main checkout while the epic ran in its own worktree. Writing it from the worktree made `gin execute close` exit 2 with `error: cannot read results file /home/gin/gin-fam/gin-workflow/.agent-workflow/runtime/execute/gin-workflow-yp7h.results.json`.

**Fixes before ship**
All four beads were fixed on `feat/schedule-queue` before the merge: `gin-workflow-vcda` (`dd5c188e`, the goal says a blocked item counts as handled), `gin-workflow-706y` (`64a8bc2d`, `34c3ffa1`), `gin-workflow-9y93` (`03f68727`), and `gin-workflow-l56m` (`67d880ee`). The live run was not repeated after the fixes.

**Children of a container epic (2026-12-26, epic `gin-workflow-10c9`)**
- A child bead of an epic that only groups work is a standalone item. This replaces the rule of the 2026-12-08 spec that a standalone bead has no parent. `schedule._is_container` holds the rule, and `schedule._not_an_item` gives the one reason that `add` prints and `show` lists under `stale`.
- An epic with a track among its children, open or closed, is no container. Events are local to a machine, so on another machine the track children and the `gates` metadata are the only signs that the epic was orchestrated.
- Beads does not report a child ready while a bead blocks its parent, so the schedule adds the parent's blockers to those of the child (`schedule._depends_on`). Beads refuses a descendant as a blocker of its own epic.
- A child recorded as its own epic keeps its reviews and waivers in its own workflow (`close_guard.review_workflow`). Written to the parent, they gave the container a workflow.
- A bug found during an orchestrated epic is not an item: a run would branch it from the base, and the code it is about may exist only on the epic's branch. It is run with `/gin:execute <bead>`.

**References**
- Beads: `gin-workflow-schedule-queue.5`, the queue `gin-workflow-yp7h`, `gin-workflow-58zn`, `gin-workflow-9bc1`, the bugs `gin-workflow-vcda`, `gin-workflow-706y`, `gin-workflow-9y93`, `gin-workflow-l56m`
- `plugins/gin-workflow/src/skills/schedule/SKILL.md`, `plugins/gin-workflow/src/skills/execute/scheduled.md`, `plugins/gin-workflow/src/scripts/workflow_core/schedule.py`
- Specs: `.planning/specs/2026-12-08-schedule-queue-design.md`, and the container rule in `.planning/specs/2026-12-26-schedule-container-children-design.md`

**Scope**
`gin schedule`, `/gin:schedule`, and `/gin:execute --scheduled` on Claude Code.
