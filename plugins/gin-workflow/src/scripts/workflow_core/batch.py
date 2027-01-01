"""Batch discuss and plan core: comment grammar, spec steps, holds, suggestion, topic, measurement.

Pure functions over epic data the caller has already read. Nothing here runs a process,
reads a file, or calls the tracker.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import re
from typing import Any, Callable, Mapping, Sequence

SPEC = "spec"
PLAN = "plan"
DRAFTING = "batch:drafting"
TOO_LARGE = "batch:too-large"
REJECTED = " (citation rejected)"

DRAFT_STEPS = frozenset({"no_spec", "spec_redraft", "plan_draft", "plan_redraft"})

_COUNT_KEYS = ("evidence", "assumed", "asked", "citations_rejected", "corrected", "answers_changed")
_QUESTION = re.compile(r"^\[gin question\] ([a-z]+)-(\d+): (.*)$", re.DOTALL)
_ANSWER = re.compile(r"^\[gin answer\] ([a-z]+-\d+): (.*)$", re.DOTALL)
_CORRECTION = re.compile(r"^\[gin correction\] ([a-z]+): (.*)$", re.DOTALL)
_MEASURE = re.compile(r"^\[gin batch\] ([a-z]+)(?: (review))?: (.*)$", re.DOTALL)
_PR = re.compile(r"^\[gin batch\] ([a-z]+): pr (\S.*)$", re.DOTALL)
_PAIR = re.compile(r"(\w+)=(\d+)")


@dataclass(frozen=True)
class Question:
    stage: str
    n: int
    text: str
    options: tuple[str, ...]

    @property
    def key(self) -> str:
        return f"{self.stage}-{self.n}"

    @property
    def rejected(self) -> bool:
        return self.text.endswith(REJECTED)

    @property
    def label(self) -> str:
        """The number a reply names: `3`, or `TQ3` for a technical question of the spec (stage `TQ`)."""
        return f"TQ{self.n}" if self.stage == "TQ" else str(self.n)


@dataclass(frozen=True)
class EpicView:
    id: str
    title: str
    status: str
    priority: int
    labels: frozenset[str]
    in_active_milestone: bool
    container: bool
    blockers: tuple[str, ...]
    comments: tuple[Mapping[str, Any], ...]
    requirement_confirmed: bool
    plan_approved: bool
    orchestration_ready: bool
    spec: str | None
    spec_time: str | None
    plan: str | None = None
    plan_time: str | None = None
    open_tqs: tuple[str, ...] = ()


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _ordered(comments: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    return sorted(comments, key=lambda c: _time(c["created_at"]))


def _fields(body: str) -> list[str]:
    """Split on `|`; a backslash escapes the next character (`\\|` is a literal pipe, `\\\\` a backslash)."""
    fields, current, chars = [], [], iter(body)
    for char in chars:
        if char == "\\":
            current.append(next(chars, char))
        elif char == "|":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


def question_comment(stage: str, number: int, text: str, options: Sequence[str]) -> str:
    """The `[gin question]` comment; `\\` and `|` inside the text or an option are escaped, so parse_question reads them back."""
    fields = (field.replace("\\", "\\\\").replace("|", "\\|") for field in (text, *options))
    return f"[gin question] {stage}-{number}: " + " | ".join(fields)


def parse_question(text: str) -> Question | None:
    match = _QUESTION.match(text.strip())
    if not match:
        return None
    stage, n, body = match.group(1), int(match.group(2)), match.group(3)
    rejected = body.endswith(REJECTED)
    if rejected:
        body = body[: -len(REJECTED)]
    parts = [part.strip() for part in _fields(body)]
    question = parts[0] + (REJECTED if rejected else "")
    return Question(stage, n, question, tuple(part for part in parts[1:] if part))


def open_questions(comments: Sequence[Mapping[str, Any]], stage: str) -> list[Question]:
    asked: dict[str, Question] = {}
    for item in _ordered(comments):
        text = item["text"]
        question = parse_question(text)
        if question and question.stage == stage:
            asked[question.key] = question
            continue
        answer = _ANSWER.match(text.strip())
        if answer:
            asked.pop(answer.group(1), None)
    return sorted(asked.values(), key=lambda q: q.n)


def next_number(comments: Sequence[Mapping[str, Any]], stage: str) -> int:
    numbers = [q.n for q in (parse_question(c["text"]) for c in comments) if q and q.stage == stage]
    return max(numbers, default=0) + 1


def answers(comments: Sequence[Mapping[str, Any]], stage: str) -> list[dict[str, str]]:
    asked: dict[str, str] = {}
    found: list[dict[str, str]] = []
    for item in _ordered(comments):
        text = item["text"].strip()
        question = parse_question(text)
        if question:
            asked[question.key] = question.text
            continue
        answer = _ANSWER.match(text)
        if answer and answer.group(1).startswith(f"{stage}-"):
            key = answer.group(1)
            found.append({"key": key, "question": asked.get(key, ""), "answer": answer.group(2)})
    return found


def corrections(comments: Sequence[Mapping[str, Any]], stage: str) -> list[str]:
    found = []
    for item in _ordered(comments):
        match = _CORRECTION.match(item["text"].strip())
        if match and match.group(1) == stage:
            found.append(match.group(2))
    return found


def _newer_input(epic: EpicView, stage: str, since: str | None) -> bool:
    """True when a correction of the stage, or an answer of the stage that is not the first option of its question
    (the drafter's own answer, already in the draft), is newer than the draft."""
    limit = _time(since) if since else None
    drafted: dict[str, str] = {}
    for item in epic.comments:
        question = parse_question(item["text"])
        if question and question.options:
            drafted[question.key] = question.options[0]
    for item in epic.comments:
        text = item["text"].strip()
        answer = _ANSWER.match(text)
        correction = _CORRECTION.match(text)
        mine = ((answer and answer.group(1).startswith(f"{stage}-")
                 and answer.group(2).strip() != drafted.get(answer.group(1)))
                or (correction and correction.group(1) == stage))
        if mine and (limit is None or _time(item["created_at"]) > limit):
            return True
    return False


def later(time: str, than: str) -> bool:
    """True when the ISO time `time` is after `than`."""
    return _time(time) > _time(than)


def pr_url(comments: Sequence[Mapping[str, Any]], stage: str) -> str | None:
    """The url of the newest `[gin batch] <stage>: pr <url>` comment, or None when there is none."""
    found = None
    for item in _ordered(comments):
        match = _PR.match(item["text"].strip())
        if match and match.group(1) == stage:
            found = match.group(2).strip()
    return found


def spec_step(epic: EpicView) -> str:
    if epic.requirement_confirmed:
        return "confirmed"
    if pr_url(epic.comments, SPEC):
        return "spec_pr"
    if open_questions(epic.comments, SPEC):
        return "spec_questions"
    if _newer_input(epic, SPEC, epic.spec_time):
        return "spec_redraft"
    if epic.spec:
        return "spec_review"
    return "no_spec"


def waiting_on(epic: EpicView, closed: Callable[[str], bool]) -> list[str]:
    """The blockers of the epic that are not closed."""
    return [blocker for blocker in epic.blockers if not closed(blocker)]


def plan_step(epic: EpicView, closed: Callable[[str], bool]) -> str:
    if epic.orchestration_ready:
        return "orchestrated"
    if epic.plan_approved:
        return "orchestrate_pending"
    if pr_url(epic.comments, PLAN):
        return "plan_pr"
    if open_questions(epic.comments, PLAN) or epic.open_tqs:
        return "plan_questions"
    if _newer_input(epic, PLAN, epic.plan_time):
        return "plan_redraft"
    if epic.plan:
        return "plan_review"
    return "plan_draft" if not waiting_on(epic, closed) else "plan_waiting"


def hold(epic: EpicView, stage: str) -> tuple[str, str] | None:
    command = f"/gin:{'discuss' if stage == SPEC else 'plan'} {epic.id}"
    if DRAFTING in epic.labels:
        return ("held", f"held by another run; gin batch close --abandon {epic.id} if that run stopped")
    if TOO_LARGE in epic.labels:
        return ("too_large", command)
    failures = 0
    for item in _ordered(epic.comments):
        text = item["text"].strip()
        if text.startswith(f"[gin batch] {stage}: evidence="):
            failures = 0
        elif text.startswith(f"[gin batch] {stage}: failed "):
            failures += 1
    return ("failed_twice", command) if failures >= 2 else None


def suggest(epics: Sequence[EpicView], stage: str, settled: Callable[[str], bool]) -> list[EpicView]:
    """The epics ready for the stage. `settled` tells whether a blocker is closed or has its spec confirmed (spec
    stage), or is closed (plan stage, where every epic with a confirmed spec is listed at any step)."""
    if stage == PLAN:
        chosen = [e for e in epics
                  if e.status in ("open", "in_progress") and e.requirement_confirmed and not e.orchestration_ready]
    elif stage == SPEC:
        chosen = [e for e in epics
                  if e.status in ("open", "in_progress") and not e.requirement_confirmed and not e.container
                  and all(settled(blocker) for blocker in e.blockers)]
    else:
        raise ValueError(f"unknown stage {stage}")

    def group(e: EpicView) -> int:
        return 0 if e.in_active_milestone else 1 if "roadmap" in e.labels else 2

    return sorted(chosen, key=lambda e: (group(e), e.priority, e.id))


def refusal(epic: EpicView, stage: str) -> str | None:
    if stage == SPEC and epic.requirement_confirmed:
        return f"{epic.id}: spec confirmed; /gin:batch-plan {epic.id}"
    if stage == PLAN and not epic.requirement_confirmed:
        return f"{epic.id}: spec not confirmed; /gin:batch-discuss {epic.id}"
    return None


def derive_topic(title: str, taken: Callable[[str], bool]) -> str:
    topic = "-".join(re.findall(r"[a-z0-9]+", title.lower())[:5])
    candidate, n = topic, 1
    while taken(candidate):
        n += 1
        candidate = f"{topic}-{n}"
    return candidate


def measurement_comment(stage: str, counts: Mapping[str, int]) -> str:
    return (f"[gin batch] {stage}: evidence={counts['evidence']} assumed={counts['assumed']} "
            f"asked={counts['asked']} citations_rejected={counts['citations_rejected']}")


def latest_measurement(comments: Sequence[Mapping[str, Any]], stage: str) -> dict[str, int] | None:
    """The counts of the newest `[gin batch] <stage>: evidence=...` comment, or None when there is none."""
    found = None
    for item in _ordered(comments):
        match = _MEASURE.match(item["text"].strip())
        if match and match.group(1) == stage and match.group(2) is None and "evidence=" in match.group(3):
            found = {k: int(v) for k, v in _PAIR.findall(match.group(3)) if k in _COUNT_KEYS}
    return found


def question_list(questions: Sequence[tuple[str, Question]]) -> str:
    """The open questions as `(epic, question)` pairs, grouped by epic in first-seen order: each question as
    `<epic>-<n>: <text>`, then its numbered options with the first marked `(recommended)`."""
    groups: dict[str, list[Question]] = {}
    for epic, question in questions:
        groups.setdefault(epic, []).append(question)
    blocks = []
    for epic, items in groups.items():
        lines = [epic]
        for question in items:
            lines.append(f"{epic}-{question.label}: {question.text}")
            lines.extend(f"  {number}. {option}{' (recommended)' if number == 1 else ''}"
                         for number, option in enumerate(question.options, 1))
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


_COLUMNS = (("Epic", "epic"), ("Step", "step"), ("File", "file"), ("Summary", "summary"),
            ("Assumptions", "assumptions"), ("Citations", "citations"))
APPROVALS = ("production-impacting parallel work", "change of execution strategy", "skip worktrees")
_APPROVAL = re.compile(r"^- Approval needed: (.+?)\s*$")


def approvals(plan: str) -> list[str]:
    """The approvals a plan asks for: each `- Approval needed: <name>` line under `## Notes` whose name is one of
    `APPROVALS`, once, in file order."""
    found: list[str] = []
    inside = False
    for line in plan.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Notes"
            continue
        match = _APPROVAL.match(line) if inside else None
        if match and match.group(1) in APPROVALS and match.group(1) not in found:
            found.append(match.group(1))
    return found


def review_table(rows: Sequence[Mapping[str, Any]], stage: str = SPEC) -> str:
    """A markdown table, one row per epic at review; a missing value shows as `-`. The plan stage adds the
    `Approvals` column."""
    def cell(value: Any) -> str:
        if isinstance(value, (list, tuple)):
            value = ", ".join(value)
        text = "-" if value is None or value == "" else str(value)
        return " ".join(text.replace("|", "/").split())

    columns = _COLUMNS + ((("Approvals", "approvals"),) if stage == PLAN else ())
    lines = ["| " + " | ".join(title for title, _ in columns) + " |", "|" + "---|" * len(columns)]
    lines.extend("| " + " | ".join(cell(row.get(key)) for _, key in columns) + " |" for row in rows)
    return "\n".join(lines)


def _zero() -> dict[str, int]:
    return {**{key: 0 for key in _COUNT_KEYS}, "runs": 0}


def _add(target: dict[str, int], counts: Mapping[str, int]) -> None:
    for key, value in counts.items():
        target[key] += value
    target["runs"] += 1


def report(comments_by_epic: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, Any]:
    epics: dict[str, dict[str, dict[str, int]]] = {}
    stages: dict[str, dict[str, int]] = {}
    total = _zero()
    for epic_id, comments in comments_by_epic.items():
        for item in comments:
            match = _MEASURE.match(item["text"].strip())
            if not match:
                continue
            stage, _, body = match.groups()
            counts = {k: int(v) for k, v in _PAIR.findall(body) if k in _COUNT_KEYS}
            if not counts:
                continue
            _add(epics.setdefault(epic_id, {}).setdefault(stage, _zero()), counts)
            _add(stages.setdefault(stage, _zero()), counts)
            _add(total, counts)
    return {"epics": epics, "stages": stages, "total": total}
