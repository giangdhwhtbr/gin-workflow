# Beads call costs and output shapes (bd 1.3.4)

**Context**
Measured while building the state card (track `gin-workflow-context-boundaries.2`, 2026-11-28), where every Beads call counts against a 15-second hook timeout.

**Decision/Solution**
- `bd show id1 id2 ...` costs about 1 s per id (48 ids: 50.9 s). `bd list --status closed --limit 0 --id a,b,...` answers the same 48 ids in 1.4 s. For many ids, use `bd list --id`.
- Concurrent `bd` calls in one repository serialize: 4 calls took 5.0 s together against 5.4 s summed alone (another run: about 7.5 s together against 5.1 s in a row). A per-call timeout must cover the queue, not one call; running the calls in a row on one thread is as fast and easier to bound.
- The review ledger cleanup (`review_ledger/cleanup.py`, `--all-closed`) reads every ledger's bead status in one `bd list --id` call (`gin-workflow-stage-brief.2`): `gin setup doctor` went from 92.6 s to 5.9 s on 34 ledgers. The rest was `git ls-remote origin` (about 2.6 s), so the doctor's dry run passes `remote=False` (3.3 s); ledgers that exist only as remote refs are reported by `review-ledger.py cleanup --all-closed`, not by the doctor.
- `gin state` makes one `bd` call while a track of the epic is open and two once every track is closed (`gin-workflow-stage-brief.1`). To count calls in tests, `fake_cli` (`team_fixtures.py`) answers by longest argv prefix and logs each call; append an `orchestration.ready` event with payload `{"epic": ...}` instead of running `gin record`, which calls `bd` itself.
- `bd show <ids> --include-comments` costs about 0.4 s to start plus 0.37 s per id, while `bd list --all --limit 0 --json` takes about 0.7 s and gives `comment_count` per row. Filter on list rows (`issue_type`, `comment_count`) before calling show; `gin batch report` without ids reads only epics with comments (`gin-workflow-h2uv`).
- `bd list --json --skip-labels` returns an object `{"issues": [...], "meta", "schema_version"}`, not the plain list that gin parsers expect. Do not pass `--skip-labels` through `tasks.query_result`.

**Consequences**
- Batch reads by id with `bd list --id`, or read the whole list once (see [usage-collect](usage-collect.md), [team-lanes](team-lanes.md)).
- Do not parallelize Beads calls to save time; order them by importance within one budget ([state-card](state-card.md)).

**References**
- `plugins/gin-workflow/src/scripts/workflow_core/prime.py` (`bounded`, `shipped_among`), `tasks.py` (`query_result`)
- Beads: `gin-workflow-context-boundaries.2`; epic `[gin learn]` comments on `gin-workflow-context-boundaries`

**Scope**
Any gin command that calls `bd` more than a few times, on bd 1.3.4; measure again after a bd upgrade.
