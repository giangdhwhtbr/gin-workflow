# Stage fragments

This folder holds the mode rules that `gin stage <name>` appends to a stage brief.

A fragment is one file named `<stage>.<mode>.md`. The stage is a name that `gin stage` accepts. The mode is `team`, `workspace`, `sdd`, `ledger`, `native`, or `in-session`.

The command reads a fragment as it is and fills in nothing. A stage and mode pair without a file adds nothing to the brief, so a mode with no rule for a stage needs no file.
