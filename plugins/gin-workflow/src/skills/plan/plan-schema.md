# Plan: {title}

## Objective
{What success looks like}

## Route Rubric
- Choose the weakest model that can do the work.
- Raise the model for broad context or design judgement.
- Raise the effort for intrinsic difficulty: intricate logic, many edge cases, or long chains of steps.

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical edits, documentation, boilerplate, locating code | weakest | `low` |
| Bounded implementation with a clear spec, cross-module checks | middle | `medium` |
| Cross-module change, security, migration, concurrency | strongest | `high` |

Unclear requirements never raise the model or effort. Research returns `file:line` evidence.

## Requirement Analysis
- Problem statement: ...
- Success criteria: ...
- Constraints: ...
- Non-goals: ...

## Approach Options
### Option 1: {name}
- Summary: ...
- Pros: ...
- Cons: ...

### Option 2: {name}
- Summary: ...
- Pros: ...
- Cons: ...

### Recommended Approach
- Selected option: ...
- Rationale: ...

## Scope
- In scope: ...
- Out of scope: ...

## Execution Strategy

```yaml
execution_strategy:
  mode: direct
  workers:
    mode: sequential
  rationale: Concrete reason for the selected mode
```

- The only valid pairings are `direct` with `workers.mode: sequential`, and `worker` with `workers.mode: parallel`.
- Every track is dispatched to a subagent or worker at its manifest route; `mode` only schedules: `direct` runs one track at a time, `worker` runs independent tracks together.
- `workers.mode` never contains provider model names, commands, credentials, or implementation methodology.

## Tasks
### Track 1: {name}
- **Dependencies**: none | Track N | Tracks N, M (`,` or `;`; a note in parentheses may follow an item)
- **Repo**: workspace only: the `workspace.repos` path this track changes, `.` for the parent
- **Reads**: workspace only, optional: the `workspace.repos` paths this track reads and never edits, comma-separated
- **Files**: one entry per file, indented under this label. `gin team check-plan` reads files only from this block: the leading backticked paths of each entry (comma-separated), after an optional `Create`, `Modify`, `Test`, or `Delete`; notes after them are ignored.
  - Create `path/to/new_file.py`
  - Modify `path/to/existing.py:10-40` (what changes)
  - Test `tests/path/test_file.py`
- **Provider role**: `backend` (`qa` for test cases: with the SDD layout and gin-qa, each REQ with missing, stale, or obsolete cases is on the `Requirements:` line of a `qa` track)
- **Model:** `sonnet`
- **Effort:** `medium`
- **Why:** bounded change to one module with a clear spec; edge cases listed in the spec.
- **Human gate**: omit, or what a person must do (credentials, production access, a manual or third-party approval); `/goal` runs stop before this track and its dependents
- **Acceptance criteria**: strictly technical (in-scope code, tests, review approval)
- **Estimated complexity**: low | medium | high
- **Decisions**: each choice the developer must not remake
- **Interfaces**: exact names and types the track adds or changes
- **Tests**: each test by name, with what it proves
- **Steps**: exact steps; only on the catalog's first model

### Track 2: {name}
...

## Integration
- **Branch**: {integration-branch-name}
- **Merge strategy**: sequential | parallel-then-merge

## Validation
- [ ] All tests pass
- [ ] Type checks clean
- [ ] Manual verification steps

## Notes
- The user may override `Model:` and `Effort:` before plan approval.
- Deliverable merge-holds (e.g. "remain open until human-confirmed merge") apply only to the parent bead. Track beads close upon passing tests and code review, which unblocks dependent tracks.
