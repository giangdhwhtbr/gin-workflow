---
name: discuss
description: Clarify a requirement into a confirmed design spec before any planning, tasks, or code.
effort: high
allowed-tools: Bash(gin stage *)
---

!`gin stage discuss || true`

1. First: if the text above does not start with `Stage brief:`, run `gin stage discuss` and follow its output. Add `--workflow-id <id>` if the user named a workflow the brief does not show.

# Discuss

This ends with a design the user has confirmed, written as a spec and recorded as `requirement_confirmed`. The user starts with an idea, not a Beads task; never ask them to run `gin task` during discovery.

**Roadmap epic:** `/gin:discuss <epic-id>` starts from `gin task show <id> --json`, `gin task comments <id> --json`, and its roadmap entry.
- Stop if the id is missing, not an epic, or closed; warn if its dependencies are still open. Pass `--workflow-id <epic-id>` to every `state` and `record` call and never create another epic.
- With comments, before any clarifying question: read the description, then each comment in `created_at` order (`author`, `created_at`, `text`), and summarise the goal, the scope, what the comments changed, and dependencies that shipped or changed.
- Ask the user to confirm or correct that summary; this does not count against `project.max_questions`. Never ask which comments to keep.
- Write no comment except `[gin learn]` per `learn`, and leave those, `[gin batch]`, `[gin correction]`, and the `spec-*` and `plan-*` questions and answers out of the summary and of `Comments considered:`.
- When `.planning/worktrees/<id>` exists, work there. If a spec naming the epic is there, start from it and its `[gin answer] spec-*` comments, not from the first question.
- The markdown task backend has no comments: say so in one sentence and continue.
- Run `gin task list --parent <id> --label prep --all --json`: warn about each open prep task (title, assignee) and continue, and use the outputs that closed ones name in their close reason.
- Read the epic's kind (`kind:` label, default `capability`) and follow [epic kinds](../../references/epic-kinds.md).

**Hard gate:** no code, scaffolding, implementation skill, plan, or Beads task until the user explicitly confirms the design, however simple the request. A simple design can be a few sentences, but it is still presented and confirmed. The one exception is a change that goes through the `quick` skill.

## Steps

1. **Explore context** — look up code and check behavior as the brief's mode rules say; `gin:agent-researcher` runs on the weakest model at low effort, since it only locates code and returns `file:line` evidence. Read only the lines needed to confirm a claim before writing it. If the request spans several independent subsystems, say so first, help decompose it into sub-projects (each with its own spec, plan, and implementation), and discuss only the first.
2. **Clarify** — one question per message, multiple choice when possible. Without a roadmap epic, settle the kind first (capability, technical, parity; a refactor, migration, or dependency upgrade is technical) unless the request makes it obvious, then follow [epic kinds](../../references/epic-kinds.md); this question does not count against `project.max_questions`.
   `project.max_questions` (`max_questions` in the brief, default 8) caps your clarifying questions in total. It is a ceiling, not a target: ask only what changes the design, do not number questions against it (no `2/8`), and put a question with a sensible default into the spec as an assumption. At the cap, stop, say the scope is too large or unclear, and propose splitting it into smaller epics or list the remaining answers as assumptions for one review.
   Cover purpose, constraints, success criteria, edge cases, risks, dependencies, and assumptions.
3. **Propose 2–3 approaches** — trade-offs, lead with your recommendation and why. Challenge assumptions that create risk. YAGNI.
4. **Present the design** in sections scaled to complexity (a few sentences up to ~300 words); confirm each before moving on. Cover architecture, components, data flow, error handling, testing. Prefer small units with one purpose and clear interfaces; in existing code follow its patterns and include only targeted improvements that serve the goal.
5. **Write the spec** to `.planning/specs/YYYY-MM-DD-<topic>-design.md` from `gin specs template design-spec.md` (`Epic: <id>` for a roadmap epic; when it had comments, end `## Goal and scope` with the confirmed summary and the line `Comments considered: <count>, latest <created_at of the newest comment>`), with user stories from `gin specs template user-story.md` and the `Points:` line per **Points** below. Commit it on `feat/<topic>` (create it from the base branch if needed), never on `main`/`master`.
   When the codebase docs folder (`.planning/codebase/`) has `11-GLOSSARY.md`, name business concepts with its `confirmed` English terms; add a missing term there as `proposed` and list it under the spec's assumptions.
6. **Self-review the spec** and fix inline: placeholders (TBD/TODO), contradictions, scope too large for one plan, requirements readable two ways. Every user story has acceptance criteria. In the legacy layout, `gin specs lint --spec <path>` must print `ok`; `record requirement-confirmed` refuses the spec otherwise.
7. **User review** — give the spec's path and ask for a review before the plan is written. Apply changes and repeat step 6 until the user explicitly confirms.
8. **Record** — `gin record requirement-confirmed --evidence <spec-path> --actor <user-id>`; without a roadmap epic, pass `--workflow-id <topic>` where `<topic>` is the spec's topic slug, and name it in the spec as `Workflow: <topic>` for later stages.

**Points**, in every layout and in team mode: score the workflow per `../roadmap/references/story-points.md` into the `Points:` line of the spec before review; once `requirement-confirmed` is recorded and the workflow has an epic, write it with `gin points ... --stage discuss` as that file says. A refusal never blocks this stage.

## Exit

Done only when the user has explicitly confirmed the summarized understanding and the gate is recorded. Return `requirement_confirmed`; the next stage is `plan`. Do not invoke it.
