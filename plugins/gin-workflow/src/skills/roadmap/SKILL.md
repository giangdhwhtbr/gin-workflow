---
name: roadmap
description: Turn the tech-doc set or a product brief into a confirmed roadmap file and dependent Beads epics, optionally under a dated milestone; reconcile both on re-run.
disable-model-invocation: true
---

# Roadmap

This ends with a roadmap file the PM has confirmed and Beads epics that match it. Run only on `/gin:roadmap`; it is outside the lifecycle and records no gate. One question per message. Never write the roadmap file or touch Beads before the PM explicitly confirms the roadmap.

## Before you start
1. Run `gin milestone list --json`. When it says `gin setup is required`, tell the user to run `/gin:setup` once and stop. When it says milestones need Beads, go on.
2. `gin state --format json` gives `project.stage`, `project.layout`, and `project.max_questions`. The roadmap file is `.planning/roadmap.md`, or `docs/roadmap.md` with `project.layout: sdd`.
3. `brownfield` or `legacy` prefers the tech-doc folder (`.planning/codebase/`, or `artifacts.codebase`, default `docs/codebase/`, with the SDD layout). If it is missing, recommend `/gin:tech-doc` once in one sentence, then ask for a product brief (a path or the text). `greenfield` needs a brief too.

## With --milestone <id>
1. Before anything else run `gin milestone show <id> --json`; the steps below read it. A non-zero exit or `status: closed` stops the skill: report the message. In team mode, also stop when `project.team.permissions.milestone` lists roles and none is in `project.team.me.roles` (`me` is null for a non-member); name the roles.
2. In step 4, score `Points:` for every epic of the milestone per the Estimates block of [milestone plan](references/milestone-plan.md). Before the adoption, ask the milestone's `Outcome:` and `Demo:`, or propose both from the epics' capabilities. Propose for adoption the epics the demo needs; name each one left out and why. Ask the sprint's lanes (streams of work that each run one epic at a time), default the number that starts the `AI capacity:` line. The Load block of [way of working](references/way-of-working.md) bounds the adoption.
3. Adoption: take the beads of `gin task list --label roadmap --type epic --limit 0 --json` with status `open` or `in_progress` and no `parent`, never a closed one.
   - Propose which join, each with an estimate (the remaining working days for `in_progress`). The PM may add or drop epics and change points.
   - Go by dependency layer: epics with no open blocker first; an epic with an open blocker only when that blocker is proposed too; stop when the sum of estimates reaches the bound.
   - Name the epics left out and why (blocked, or over capacity), and each adopted epic with the warning `oversized`, with a proposed split.
   - Never change an adopted epic's title, description, or dependencies.
4. In step 5, the file groups epics under `## Milestone: <title>`, opened by `Outcome:`, `Demo:`, and the Milestone block of the way of working, with `Milestone: <id>`, `Points: <n>`, and `Estimate: <days>` per epic. Name each adopted epic whose `spec_confirmed` is false. Epics without a milestone go under `## Unassigned`. A file without these lines is still valid input.
5. In step 6, after the sync (and after the roadmap PR merges when `team.approvals.roadmap` has a policy), set membership with `gin milestone move <epic>... --to <id>`, points with `gin points`, and lanes, when they differ from `lanes`, with `gin milestone update <id> --lanes <n>`; set them no other way. When `move` or `points` exits non-zero, stop and report its message (a denied role, a failed pull, a partial move, or a write that was not pushed) and which epics were already set. A re-run continues.
6. On a re-run, Beads wins for membership and points: report each difference from the file (for example "E1 points: file 5, Beads 8") without writing Beads.

## Steps
1. **Read** every file of the tech-doc folder, subsystem subfolders included, yourself (no subagent summaries: epic dependencies come from reading across files), or the product brief; then living specs (or `.planning/specs/`), the roadmap file if it exists, and `gin task list --label roadmap --type epic --all --json` (`--type epic` keeps out tracks, which inherit the label). With `.codegraph/`, check load-bearing claims with `codegraph explore`.
2. **Clarify** with the PM: business goals, deadline, fixed constraints (downtime, data migration), non-goals, cutover.
   - At most `project.max_questions` questions (default 8). It is a ceiling: ask only what changes the roadmap, and do not number questions against it (no `2/8`). At the cap, say the scope is too large or unclear and propose splitting it into smaller epics, or list the rest as assumptions.
   - Ask about AI capacity: whether the team builds with AI agents, how many AI accounts it has, and each member's quota. Ask for the project deadline (a date, or none). When `## Constraints` of the roadmap file already has the `AI capacity:` or `Deadline:` line, show it for confirmation or correction instead. Step 5 writes both: `AI capacity:` starts with the number of lanes, and `- Deadline: YYYY-MM-DD` may stay empty; `gin milestone list` reads them.
   - Never ask the team composition: team mode reads `team.members`, otherwise the lanes apply.
   - On a plain run, ask the [milestone plan](references/milestone-plan.md).
3. **Propose 2–3 ways to split the work** (by bounded context, risk, or business value) with trade-offs; lead with your recommendation. Sequence by spec readiness and real API or data needs only, with minimal dependencies, and the foundation epics first when the project lacks CI/CD, environments, auth, flags, shell, or a contract convention. Then propose the [way of working](references/way-of-working.md) with trade-offs, each block tailored to the team and the tech-doc set, and revise until the PM confirms; on a re-run keep the confirmed `## Way of working` unless the PM asks for a change.
4. **Present the roadmap** and revise until the PM confirms; on a re-run, present only differences from the file and Beads. Each epic has a title and:
   - `Epic: <id>`: a new id is `<prefix>-<slug>` (`gin task config get issue_prefix`; slug `[a-z0-9-]`) and never changes once written; if `gin task show <id>` finds a bead, choose another slug.
   - `Goal:`, `Scope:`, `Out of scope:`, `Risks:`, `Features:`, and `Legacy:` ([manager view](references/manager-view.md)).
   - `Capabilities:`, with `project.layout: sdd`: the capabilities its requirements go to, as `[a-z][a-z0-9-]*` names from `docs/specs/README.md`, else the Capability Catalog of `13-CAPABILITIES.md`, else the Feature Catalog of `02-FEATURES.md`, else the brief; mark a name without a folder under `artifacts.specs` `(new)`. With the legacy layout, only when `13-CAPABILITIES.md` exists.
   - `Depends on:` (epic ids, acyclic) and `Evidence:` (tech-doc file and section, or the brief).
   - `Kind:` (`capability` default, `technical`, `parity`; an integration epic is `technical`) and `Complexity:` (`low`/`medium`/`high` and the main driver).
   - `Points:` and the derived `Estimate:`, on every run, per [story points](references/story-points.md).
   - `Tracks:`, with a workspace or team areas ([capability epics](references/capability-epics.md)).

   Add the summary and legacy coverage per manager view and, with a milestone plan, the allocation table.
5. **Write** the file from `gin specs template roadmap.md` (with the confirmed `## Way of working`) on branch `roadmap/<topic>` and commit. A plain run with a milestone plan creates its missing milestones first (milestone plan, Write block); without one it omits the milestone heading and the `Milestone:` lines and puts its epics, with `Points:` and `Estimate:`, under `## Unassigned`. When `team.approvals.roadmap` has a policy (roles or `host`): push, ask approval, open the pull request, and return `awaiting_roadmap_review`. On the next run, take the PR URL from the PM or `gh pr list --head roadmap/<topic>`, then `gin team check <pr-url> --gate roadmap`: exit 0 continues with the merged file on the base branch; exit 1 shows the reasons and stops. Never work around a rejection.
6. **Sync Beads** for each epic in the file, after `gin task show <id> --json` (only an explicit not-found means missing; any other failure stops the sync):
   - missing: `gin task create --id <id> --type epic --labels roadmap,kind:<kind> -d "<description>" "<title>"`;
   - existing, an epic labelled `roadmap`: `gin task update <id> --title "<title>" -d "<description>"`; if `Kind:` differs from the `kind:` label, also pass `--remove-label kind:<old> --add-label kind:<new>`, except for an epic the comment rule below covers. Never `gin task create --id` an existing id: it erases its description;
   - existing without the `roadmap` label or not an epic: an id collision; stop and report, never update it;
   - the description comes from `gin specs template epic.md`, with `Capabilities:`, `Features:`, `Legacy:`, `Kind:`, and `Complexity:` copied from the file;
   - dependencies: `gin task dep add <epic> <dependency>` for each `Depends on:` id; `gin task dep remove <epic> <dependency>` for a dependency on a `roadmap`-labelled epic that the file no longer lists (`gin task dep list <epic> --json`);
   - an epic that is `in_progress` or closed, or `open` and adopted into a milestone (in Beads, or in the confirmed roadmap, since `milestone move` runs after this sync): warn and leave its title, description, and dependencies unchanged; when it is not closed and its title, description, or `Depends on:` list differs from the file, also run `gin task comment <epic> "[gin roadmap] <roadmap path> now says: <one line per difference: title, description, dependencies added or removed>. Bead left unchanged; the next /gin:discuss <epic> reads this comment."`, unless the epic's most recent `[gin roadmap]` comment (`gin task comments <epic> --json`) has the same text; a closed epic gets no comment; a failed comment is reported and the sync continues; the markdown task backend has no comments: say so in one sentence;
   - points: per the Write block of story points;
   - with a milestone plan, membership per the Write block of milestone plan;
   - an epic labelled `roadmap` that the file no longer lists: report it and ask; never close or delete it;
   - a failing `gin task` call: stop and report the synced epics; a re-run continues.
7. **Report**: the roadmap path, epics created and updated, dependency changes, epics that received a `[gin roadmap]` comment, `gin task ready` epics, the counts of the manager view Report block, the `forecast` of `gin milestone list --json` (finish, deadline, spare or overflow working days, unestimated count; overflow never blocks), the `spec_not_ready` warnings of `gin milestone show` when the milestone has a kickoff, the next step `/gin:discuss <epic-id>`, and `gin setup refresh` to update the links in `AGENTS.md`.
