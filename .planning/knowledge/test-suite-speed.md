# Test suite speed: where the time goes and how to keep it down

**Context**
Bead `gin-workflow-a21c` (2026-11-14). Every track runs the full suite at least once (`gin evidence run`), and the pre-push hook runs it again; it took 342 s on this 4-CPU host (`python3 -m pytest -n auto`), with 245,521 subtests. The user asked to drop verbose tests while every feature keeps a behaviour test, and to keep one suite (no markers that skip tests in `gin evidence run`).

**Decision/Solution**
- Measured costs on this host:
  - A `bd` call costs about 0.27 s for `list` and 0.4 to 0.5 s for a write, because each one starts embedded Dolt.
  - A `gin` call costs about 0.48 s as a subprocess and about 0.016 s in-process once warm.
  - A `gin-qa` call costs about 0.28 s, of which about 0.2 s is its nested `gin specs reqs` subprocess.
  - pytest reports every `subTest`. One subtest per scanned line in `tests/workflow_core/test_rename_sweep.py` made 243,828 subtests and about 17 s; one subtest per file (first offending line in the message) takes 0.7 s.
- Patterns now in the suite:
  - Run the CLI in-process through `team_fixtures.run_cli_in_process` and `qa_fixtures.qa_in_process`. Keep one subprocess test per CLI subcommand, so the launcher, argument parsing, and exit codes stay covered.
  - Build expensive fixtures (bd databases, Dolt remotes, git origins, approved review-ledger tracks) once per class and give each test a `shutil.copytree` copy. Do not copy a linked git worktree: `git worktree repair` on a copy rewrote the template's links. Re-point copied Dolt remotes with `bd dolt remote remove/add`.
  - To prove that a refused command wrote nothing, compare a byte snapshot of `.beads/embeddeddolt/*/.dolt/noms` instead of running `bd list` twice. Reads leave it unchanged; any write changes the manifest and journal. `temptf/dolt_embedded_metrics` changes on the first read, so it is excluded.
- Result: 342 s to 195 s wall (-43%), 2193 to 2186 tests (7 redundant tests merged or removed, each with its covering test listed in the review), 3,054 subtests. No production code changed.

**Consequences**
- What remains slow is real bd and Dolt work that no other test covers: `tests/workflow_core/test_milestone_cli.py` (about 72 s single-process) and `tests/workflow_core/test_team_beads.py` (about 85 s).
- `gin task ready` hands bd's output straight to the terminal when nothing is held, so an in-process run cannot capture it; those tests stay subprocesses.
- A new test that runs `gin` or `gin-qa` should use the in-process helpers unless it is the subcommand's one subprocess test. A new line-by-line scan should report one subtest per file.
- Wall-clock scheduler tests flaked under parallel load (`gin-workflow-2o6e`, `gin-workflow-mj2c`, `gin-workflow-el1d`); each fix widened the window a timer must hit. To prove such a fix, shift the timer delay in a scratch copy of the test: CPU-burning processes do not reproduce a race between threads of one Python process (el1d: 0/200 failures with 4 burners and 0/100 with 16, while a 40 ms later timer reproduced the failure). Loops under artificial load cost most of el1d's 42 minutes; do not use them.
- Under a host load average near 50, `test_milestone_cli.py` tests that write through bd failed with `-n 4` (4 to 6 per run, a different set each run) and passed alone; the same files then ran 153/153 at lower load (`gin-workflow-6yoq`). Rerun a failing bd-writing CLI test alone before treating it as a regression.
- To make one bd subcommand fail in a test, put a `bd` wrapper first on `PATH` that refuses it and `exec`s the real bd otherwise; `team_beads._bd` resolves bd through `PATH` (`tests/workflow_core/test_team_complete.py`, `gin-workflow-ws-branch-model.3`).
- With `verify.run_at: push` (the default for `easy` and `standard` since 2026-11-15) the suite runs once per epic, at ship; see [lean-lifecycle](lean-lifecycle.md).
- `run_cli_in_process` changes to the root and passes `--repository root`, and `fake_cli` logs argv only; a test that depends on the working directory calls `cli.main` inside `contextlib.chdir` with its own fake script (`TestTeamDepsWorkspaceChild.run_from`).
- Team fixture pitfalls (`gin-workflow-team-progress.1`):
  - `tasks.query_result` uses the markdown backend until `.agent-workflow/generated/effective-config.yaml` exists, and `team_fixtures.make_team_repo` does not write it; call `resolve_effective_config(root)` before faking bd through `query_result` or `epic_kind.lookup`.
  - The fake bd answers by argv prefix and ignores filters such as `--status` and `--all`; a test that must prove a status filter needs the filter in Python.
  - `check_approval` drops the author's own approval, and `team_fixtures.gh_pr` defaults the author to `an-ba`; a test that needs a ba approval sets another author.
  - To prove fail-first for a committed change without `git stash`, `git archive <base> pytest.ini tests plugins/gin-workflow/src` into a scratch folder, copy the new tests in, and run pytest there.
- To reuse helpers of an existing `TestCase` class in a new module, import the module (not the class) and instantiate the class, calling `setUp`/`doCleanups` by hand; subclassing it or importing the class by name makes pytest collect its tests again (`test_json_contract`: 89 tests in 209 s before, 7 tests in 33 s after; `gin-workflow-agent-roles.3`).
- By 2026-12-30 the full suite (`python3 -m pytest -n auto`) took about 21 minutes on this host (3859 passed in 1262 s, `gin-workflow-98du.3`), more than the 10-minute foreground limit of a Bash tool call: run it in the background with its output in a log file. A full `tests/workflow_core` run once hung on a worker waiting for a child `bd` process (`gin-workflow-dsu6.2`); check `pstree` before waiting longer, and for a track run its own test files plus the docs, token-budget, and config tests.
- Copied fixtures keep `core.hooksPath` and the Dolt backup URL of the template. This has no effect today, but it would matter if a test ran hooks or a Dolt backup.

**References**
- `tests/workflow_core/team_fixtures.py`, `tests/gin_qa/qa_fixtures.py`; `tests/workflow_core/test_milestone_cli.py`, `test_team_beads.py`, `test_team_gates.py`, `test_tasks.py`, `test_rename_sweep.py`; `tests/gin_qa/test_cases_cli.py`, `test_e2e_cli.py`; `tests/review_ledger/test_sequential_tracks.py`
- Beads: `gin-workflow-a21c`, `gin-workflow-el1d`

**Scope**
Writing or changing tests in this repository, and judging suite time.
