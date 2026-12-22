---
name: mockup
description: Build an interactive, self-contained HTML mockup of a capability's screens in a dated asset folder, revise it with the BA until confirmed, and mark the folder confirmed so SDD discuss can cite it.
---

# Mockup

Ends with a dated asset folder that holds `mockup/index.html` and a confirmed `description.md`, whose screens `/gin:discuss` cites as the source of requirements. `/gin-ba:mockup <capability> [--date YYYY-MM-DD]`.

1. When `gin` is not on `PATH`, stop and name the install command in step 1 of [capture](../capture/SKILL.md).
2. When the BA says the new screens copy the legacy ones without change, write nothing: the confirmed capture folder is the input for `/gin:discuss`. Say so and stop.
3. Run `gin specs assets add <cap> --date <date>`, with `<cap>` in the form `[a-z][a-z0-9-]*` and `<date>` from `--date` or today. It creates the folder with a `description.md` of `Kind:` `new` or `change`, or keeps the unconfirmed folder already there, whose mockup you then read and continue. On exit 2, act on its message as step 2 of [capture](../capture/SKILL.md) says. Ask once who gave the inputs, for `Source:` (for example `customer workshop`).
4. Read the inputs: the BA's description in the conversation; `description.md` and `mockup/index.html` of each earlier dated folder of the capability; the images under any `legacy/` folder of the capability; and the product's existing UI (design tokens, theme, component library, stylesheets). In a workspace (`workspace` in `gin state --format json`), the UI is in the cloned `shape: frontend` child of `workspace.repos`; ask the BA which one when there are several. When it is not cloned, name `gin workspace clone <path>` and use the next visual source.
5. Pick the visual source, in order: the existing UI found in step 4 (reuse its colours, type, spacing, and components); else the `frontend-design` skill when the harness provides it (a missing one is not an error); else the default look of [references/mockup-html.md](references/mockup-html.md).
6. Write `mockup/index.html` by the rules and the skeleton of [references/mockup-html.md](references/mockup-html.md), whatever the visual source.
7. Give the BA the path and the screen ids (`mockup/index.html#<screen-id>`), then revise on each piece of feedback. Edit only this dated folder.
8. Only when the BA explicitly confirms the mockup, finish the folder:
   - `## Summary`: what the screens cover, in two or three sentences;
   - `## Changes`: for `change`, what differs from `Previous:`, one line per screen; for `new`, `none (first version)`;
   - `## Files`: one line per screen, `` `mockup/index.html#<screen-id>` `` and the screen's purpose;
   - ask the BA who else agreed (business owner, PM, area lead). In team mode, when a `team.areas` entry in `.agent-workflow/config.yaml` has a `paths` glob matching the frontend child's path (or the UI path read in step 4), ask the BA to get that area's `lead` role to agree first;
   - then run `gin specs assets confirm <cap> --date <date> --agreed-with "<names>"`, omitting the flag when no one else agreed, and report the path and the next command, `/gin:discuss`.
9. Do not commit, with the exception that step 7 of [capture](../capture/SKILL.md) names: on the BA's yes, `gin commit <folder> -m "<capability>: mockup <date>"`.
