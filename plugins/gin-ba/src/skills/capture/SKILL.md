---
name: capture
description: Describe an existing feature from screenshots in a dated asset folder (per-screen fields, rules, open questions) and mark it confirmed by the BA so SDD discuss starts the rebuild from it.
---

# Legacy Capture

Ends with a dated asset folder that describes an existing feature: the BA's screenshots under `legacy/` and a confirmed `description.md` with `Kind: legacy`, from which `/gin:discuss` starts the requirements of a rebuild. `/gin-ba:capture <capability> [--date YYYY-MM-DD] [code paths...]`.

1. When `gin` is not on `PATH`, stop and name `./install.sh --plugin gin-workflow` (Windows: `.\install.ps1 -Plugin gin-workflow`) from a gin-workflow clone.
2. Ask the BA for the screenshot paths when no files are named and none are in the `legacy/` folder of that date. Ask once who gave them, for `Source:`. Then run `gin specs assets add <cap> <files...> --legacy --date <date>`, with `<cap>` in the form `[a-z][a-z0-9-]*` and `<date>` from `--date` or today. It copies the files (`.png`, `.jpg`, `.jpeg`, `.webp`, or `.gif`), writes a missing `description.md`, and prints the folder. On exit 2 it wrote nothing; act on its message:
   - the layout is not `sdd`: say the BA skills need the SDD layout (`/gin:migrate-specs` moves a project to it) and stop;
   - no such capability: use an existing one that nearly matches (`order`, `orders`) and say so; otherwise ask the user to confirm the new name, then add `--new-capability`;
   - the folder is confirmed and frozen: ask for a new date, and never edit it;
   - anything else: report it and stop.
3. Read each screenshot in name order. Read the code paths the user named, and only those, to confirm a field's type, whether it is required, or a rule. In a workspace, run `gin workspace status --json`; for each row with `frozen: true` and `present: false`, print `gin workspace clone <path>` and continue without it; when the command fails, say the state of the frozen entries is unknown, give the error, and continue.
4. Write `description.md` per [references/legacy-description.md](references/legacy-description.md).
5. Show the description and revise it on the BA's feedback. Edit only this dated folder.
6. Only when the BA explicitly confirms the description, ask who else agreed (business owner, PM) and run `gin specs assets confirm <cap> --date <date> --agreed-with "<names>"`, omitting the flag when no one else agreed. Report the path and the next commands: `/gin-ba:mockup <cap>` for a redesign, or `/gin:discuss`.
7. Do not commit: `/gin:discuss` commits the confirmed folder with the change folder that cites it. The exception is a BA who wants the folder saved before then: on their yes, run `gin commit <folder> -m "<capability>: capture <date>"`.
