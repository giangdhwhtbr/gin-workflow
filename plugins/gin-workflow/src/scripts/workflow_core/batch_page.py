"""The answers page of a batch run: the question list of `gin batch close --json` rendered as one HTML page, and the
answers the page saved read back as the reply lines `<epic>-<n>: <option or text>` of the question list.

Pure functions over data the caller has read; ValueError names the first invalid input."""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
import json
import re
from typing import Any, Mapping, Sequence

from . import batch, batch_schemas
from .specs_export import fill

_KEY = re.compile(r"([A-Za-z]+)-(\d+)")
FREE_TEXT = -1


def questions(close: Any) -> list[dict[str, Any]]:
    """The questions of a close result, each with its page `id` (`<epic>-<n>`, or `<epic>-TQ<n>`), `key`, `epic`, `text`
    without the rejected mark, `options`, and `rejected`. Raises ValueError for a malformed close result or one
    without questions."""
    if not isinstance(close, Mapping) or not isinstance(close.get("questions"), list):
        raise ValueError("the close JSON has no questions list")
    if close.get("stage") not in (batch.SPEC, batch.PLAN):
        raise ValueError("the close JSON has no stage spec or plan")
    found: list[dict[str, Any]] = []
    for item in close["questions"]:
        if not isinstance(item, Mapping):
            raise ValueError("a question is not an object")
        key, epic, text, options = item.get("key"), item.get("epic"), item.get("text"), item.get("options")
        match = _KEY.fullmatch(key) if isinstance(key, str) else None
        if (match is None or not isinstance(epic, str) or not epic or not isinstance(text, str)
                or not isinstance(options, list) or not all(isinstance(option, str) for option in options)
                or not isinstance(item.get("rejected"), bool)):
            raise ValueError(f"malformed question: {json.dumps(item)[:200]}")
        label = batch.Question(match.group(1), int(match.group(2)), text, tuple(options)).label
        found.append({"id": f"{epic}-{label}", "key": key, "epic": epic, "text": text.removesuffix(batch.REJECTED),
                      "options": list(options), "rejected": item["rejected"]})
    if not found:
        raise ValueError("the close JSON has no questions")
    if len({item["id"] for item in found}) != len(found):
        raise ValueError("the close JSON names a question twice")
    return found


@dataclass(frozen=True)
class Drafted:
    """What the drafter wrote for the questions on the page: `notes` by question id (`answer` and `citation`), and
    `assumed` by epic (each `text`, `answer`, and `citation`)."""
    notes: Mapping[str, Mapping[str, str | None]]
    assumed: Mapping[str, Sequence[Mapping[str, str | None]]]


NO_DRAFTS = Drafted({}, {})


def drafts(summary: Any, stage: str, listed: Sequence[Mapping[str, Any]]) -> Drafted:
    """The drafter's notes from the run's summary (`results_file`), for each drafted epic on the page. `close`
    numbers the `asked` questions without `tq` in summary order from the epic's next free number, and a drafted
    epic has no open question of the stage before, so they map in order onto the epic's `<stage>-<n>` questions.
    A question with `tq` maps onto the `TQ-<n>` question it names. Raises ValueError for a summary that fails its
    schema, is of another stage, or whose count of such questions differs from the page's for an epic."""
    batch_schemas.validate_summary(summary)
    if summary["stage"] != stage:
        raise ValueError(f"the summary is for stage {summary['stage']}, not {stage}")
    by_key = {(item["epic"], item["key"]): item for item in listed}
    notes: dict[str, dict[str, str | None]] = {}
    assumed: dict[str, list[dict[str, str | None]]] = {}
    for entry in summary["epics"]:
        epic = entry["epic"]
        if entry["state"] != "drafted" or epic not in {item["epic"] for item in listed}:
            continue
        asked = [question for question in entry["questions"] if question["class"] == "asked"]
        plain = [question for question in asked if question["tq"] is None]
        numbered = [item for item in listed if item["epic"] == epic and item["key"].startswith(f"{stage}-")]
        if numbered and len(numbered) != len(plain):
            raise ValueError(f"the summary has {len(plain)} asked questions of {epic}, the close JSON "
                             f"{len(numbered)}")
        pairs = [*zip(numbered, plain), *((by_key[(epic, question["tq"])], question) for question in asked
                                         if (epic, question["tq"]) in by_key)]
        for item, question in pairs:
            if question["answer"] or question["citation"]:
                notes[item["id"]] = {"answer": question["answer"], "citation": question["citation"]}
        found = [{key: question[key] for key in ("text", "answer", "citation")}
                 for question in entry["questions"] if question["class"] == "assumed"]
        if found:
            assumed[epic] = found
    return Drafted(notes, assumed)


def _text(value: Any, what: str) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ValueError(f"translation of {what} is not a string")
    return value


def translations(value: Any, listed: Sequence[Mapping[str, Any]], drafted: Drafted) -> dict[str, str]:
    """The Vietnamese texts by page key, from `{"questions": {<id>: {"text", "options", "answer"}}, "assumed":
    {<epic>: [{"text", "answer"}, ...]}}`; every key but `questions` may be left out. Raises ValueError for an
    unknown question or epic, a value that is not text, a list whose length differs from the page's, or an answer
    the page does not show."""
    if not isinstance(value, Mapping) or not isinstance(value.get("questions"), Mapping):
        raise ValueError("the translations have no questions object")
    if not isinstance(value.get("assumed", {}), Mapping):
        raise ValueError("the translations' assumed is not an object")
    by_id = {item["id"]: item for item in listed}
    found: dict[str, str | None] = {}
    for ident, entry in value["questions"].items():
        if ident not in by_id or not isinstance(entry, Mapping):
            raise ValueError(f"translation of unknown question {ident}, or not an object")
        found[f"q/{ident}/text"] = _text(entry.get("text"), f"{ident} text")
        options = entry.get("options")
        if options is not None:
            if not isinstance(options, list) or len(options) != len(by_id[ident]["options"]):
                raise ValueError(f"translation of {ident}: options must be {len(by_id[ident]['options'])} strings")
            found.update({f"q/{ident}/option/{n}": _text(option, f"{ident} option {n}")
                          for n, option in enumerate(options)})
        if entry.get("answer") is not None and not (drafted.notes.get(ident) or {}).get("answer"):
            raise ValueError(f"translation of {ident}: the page shows no drafter answer")
        found[f"q/{ident}/answer"] = _text(entry.get("answer"), f"{ident} answer")
    for epic, items in value.get("assumed", {}).items():
        shown = drafted.assumed.get(epic)
        if shown is None or not isinstance(items, list) or len(items) != len(shown):
            raise ValueError(f"translation of the assumed items of {epic}: the page shows "
                             f"{len(shown or [])}")
        for n, (item, original) in enumerate(zip(items, shown)):
            if not isinstance(item, Mapping):
                raise ValueError(f"translation of assumed item {n} of {epic} is not an object")
            if item.get("answer") is not None and not original["answer"]:
                raise ValueError(f"translation of assumed item {n} of {epic}: it has no answer")
            found[f"a/{epic}/{n}/text"] = _text(item.get("text"), f"assumed item {n} of {epic}")
            found[f"a/{epic}/{n}/answer"] = _text(item.get("answer"), f"assumed item {n} of {epic}")
    return {key: text for key, text in found.items() if text is not None}


def _span(key: str, text: str) -> str:
    return f'<span data-tr="{escape(key)}">{escape(text)}</span>'


def _note(answer: str | None, citation: str | None, key: str) -> str:
    """The drafter's answer and its citation, each when present."""
    return " ".join(part for part in (_span(key, answer) if answer else "",
                                      f"<code>{escape(citation)}</code>" if citation else "") if part)


def _card(item: Mapping[str, Any], note: Mapping[str, str | None] | None) -> str:
    ident, key = escape(item["id"]), f"q/{item['id']}"
    radios = "".join(
        f'<label class="option"><input type="radio" name="{ident}" value="{number}"'
        f'{" checked" if number == 0 else ""} disabled> {_span(f"{key}/option/{number}", option)}'
        + (' <span class="badge" data-ui="recommended">recommended</span>' if number == 0 else "") + "</label>"
        for number, option in enumerate(item["options"]))
    if radios:
        radios += (f'<label class="option"><input type="radio" name="{ident}" value="{FREE_TEXT}" disabled> '
                   '<span data-ui="own">My own answer</span></label>')
    rejected = ' <span class="badge warn" data-ui="rejected">citation rejected</span>' if item["rejected"] else ""
    drafter = ('<p class="drafter"><span data-ui="drafter">Drafter\'s answer</span>: '
               + _note(note["answer"], note["citation"], f"{key}/answer") + "</p>") if note else ""
    return (f'<article class="card{" rejected" if item["rejected"] else ""}" id="q-{ident}" data-id="{ident}">'
            f'<h3 id="h-{ident}"><span class="qid">{ident}</span> {_span(f"{key}/text", item["text"])}'
            f'{rejected}</h3>{drafter}<fieldset aria-labelledby="h-{ident}">{radios}'
            '<textarea data-role="text" rows="2" aria-label="My own answer" data-ui-label="own" disabled></textarea>'
            '</fieldset><details class="ask"><summary data-ui="ask">Ask Claude about this question</summary>'
            '<textarea data-role="ask" rows="2" aria-label="Your question to Claude" data-ui-label="askLabel" '
            'disabled></textarea><button type="button" data-role="send" data-ui="send" disabled>Send</button>'
            '<p class="reply" data-role="reply"></p></details></article>')


def _assumed(epic: str, items: Sequence[Mapping[str, str | None]]) -> str:
    rows = []
    for number, item in enumerate(items):
        key = f"a/{epic}/{number}"
        note = (": " + _note(item["answer"], item["citation"], f"{key}/answer")
                if item["answer"] or item["citation"] else "")
        rows.append(f"<li>{_span(f'{key}/text', str(item['text']))}{note}</li>")
    return ('<details class="assumed"><summary><span data-ui="assumed">Assumed by the drafter</span> '
            f'({len(items)})</summary><ul>{"".join(rows)}</ul></details>')


def render(template: str, listed: Sequence[Mapping[str, Any]], stage: str, drafted: Drafted,
           vietnamese: Mapping[str, str] | None) -> str:
    """The page: one section per epic in first-seen order with its assumed items, one card per question with its
    first option checked and the drafter's answer, and the translations in a JSON script with each `<` written
    `\\u003c`."""
    epics: dict[str, list[Mapping[str, Any]]] = {}
    for item in listed:
        epics.setdefault(item["epic"], []).append(item)
    nav = "".join(f'<a href="#epic-{escape(epic)}">{escape(epic)}</a>' for epic in epics)
    sections = "\n".join(
        f'<section id="epic-{escape(epic)}"><h2>{escape(epic)}</h2>\n'
        + (_assumed(epic, drafted.assumed[epic]) if epic in drafted.assumed else "")
        + "\n".join(_card(item, drafted.notes.get(item["id"])) for item in items) + "</section>"
        for epic, items in epics.items())
    strip = "".join(f'<a href="#q-{escape(item["id"])}" data-for="{escape(item["id"])}">{escape(item["id"])}</a>'
                    for item in listed)
    language = ('<div id="language" role="group" aria-label="Language"><button type="button" data-lang="en" '
                'aria-pressed="true">English</button><button type="button" data-lang="vi" '
                'aria-pressed="false">Tiếng Việt</button></div>') if vietnamese is not None else ""
    data = json.dumps({"stage": stage, "translations": vietnamese}, ensure_ascii=False).replace("<", "\\u003c")
    return fill(template, {"stage": escape(stage), "count": str(len(listed)), "nav": nav, "strip": strip,
                           "sections": sections, "language": language, "data": data})


def reply_lines(listed: Sequence[Mapping[str, Any]], collections: Any) -> list[str]:
    """The reply line of each answered question, in question order, from the `answers` collection of
    `collections` (`{<collection>: [{"id": ..., "data": {...}}, ...]}`); other collections, such as `asks`, are
    not read. A choice is the full option text at its index; `-1` is the free text, on one line, and an empty one
    is left out. Raises ValueError for an unknown id, a repeated id, or a choice out of range."""
    if not isinstance(collections, Mapping) or not isinstance(collections.get("answers"), list):
        raise ValueError("the db JSON needs an answers list")
    by_id = {item["id"]: item for item in listed}
    chosen: dict[str, str] = {}
    for doc in collections["answers"]:
        ident = doc.get("id") if isinstance(doc, Mapping) else None
        data = doc.get("data") if isinstance(doc, Mapping) else None
        if ident not in by_id:
            raise ValueError(f"answer to unknown question {ident}")
        if ident in chosen:
            raise ValueError(f"two answers to {ident}")
        if not isinstance(data, Mapping):
            raise ValueError(f"answer to {ident} has no data object")
        choice, text = data.get("choice"), data.get("text", "")
        options = by_id[ident]["options"]
        if isinstance(choice, bool) or not isinstance(choice, int) or not FREE_TEXT <= choice < len(options):
            raise ValueError(f"answer to {ident}: choice {choice!r} is not -1 or an option index below "
                             f"{len(options)}")
        if not isinstance(text, str):
            raise ValueError(f"answer to {ident}: text is not a string")
        chosen[ident] = options[choice] if choice != FREE_TEXT else " ".join(text.split())
    return [f"{item['id']}: {chosen[item['id']]}" for item in listed if chosen.get(item["id"])]
