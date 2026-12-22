# Milestone plan: allocation in one run

Read on a plain `/gin:roadmap`. With `--milestone`, read only the Estimates block.

## Estimates
Score points per [story points](story-points.md); `Estimate:` is the days `gin milestone show` derives from them. When `days_per_point` in `gin milestone list --json` has `measured_epics` 0 and the roadmap has no `- Days per point:` line yet, ask the PM once for the working days of one point (default 1; not counted against `project.max_questions`), write `- Days per point: <n> (assumed)` under `## Constraints`, and mark each `Estimate:` line `(assumed)`.

## Plan
In step 2, ask once for the milestone plan: none; the open milestones of `gin milestone list --json`; or a list from the PM with a title, a start, and an end per milestone. The question does not count against `project.max_questions`. With none, only the Estimates block applies.

## Allocation
In step 4, present one table with, per milestone: its period, its capacity, `Outcome:`, `Demo:`, its epics with their estimates, and the sum of those estimates. For an existing milestone, `capacity` of `gin milestone show <id> --json` gives the capacity (`days`) and the sum for the epics already in it (`estimate_days`). In team mode, and for a milestone this run will create, the capacity is the bound of the Load block of [way of working](way-of-working.md).

Candidates follow the adoption rule of `--milestone` step 3, plus the epics this run creates.

Fill the milestones in `end` order by dependency layer:
- Epics with no open blocker go first.
- An epic never goes into a milestone that ends before the milestone of an epic it depends on.
- Foundation epics go into the first milestone; those over its capacity go first into the next one.
- Stop filling a milestone when the sum of its estimates reaches its capacity.

When the PM states the demo of a milestone first, the epics that demo needs go into that milestone or an earlier one; name each one that does not fit. An epic that fits no milestone stays under `## Unassigned` with the reason (blocked, or over capacity). When the last milestone with epics ends after `Deadline:`, name the overflow in working days.

## Write
In step 5, after the PM confirms and before the file is written, run the team permission check of `--milestone` step 1. Then run `gin milestone create "<title>" --start <date> --end <date>` for each milestone of the plan whose title `gin milestone list --json` lacks; it prints the new id. A failure stops before the file is written. A created milestone holds no epic until step 6: a rejected roadmap PR leaves empty milestones, reused by title next run. Write each milestone block as `--milestone` step 4 describes.

In step 6, after the sync, and after the roadmap PR merges when `team.approvals.roadmap` has a policy, run per milestone `gin milestone move <epic>... --to <id>` for its epics that have no milestone in Beads, then `gin points` under the points rule of step 6. Report a failure of any command of this block as `--milestone` step 5 does.

The adopted-epic rule of step 6 covers only epics that existed before this run. An epic the sync creates gets its title, description, and `Depends on:` dependencies. An existing `open` epic the plan allocates keeps its bead unchanged.

## Re-run
Beads wins, as in `--milestone` step 6, for each milestone. Propose an allocation only for the candidates above. `/gin:roadmap --milestone <id>` changes one milestone later.
