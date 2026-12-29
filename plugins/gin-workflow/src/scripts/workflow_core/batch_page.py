"""The answers page of a batch run: the question list of `gin batch close --json` rendered as one HTML page, and the
answers the page saved read back as the reply lines `<epic>-<n>: <option or text>` of the question list.

Pure functions over data the caller has read; ValueError names the first invalid input."""

from __future__ import annotations

from html import escape
import json
import re
from typing import Any, Mapping, Sequence

from . import batch
from .specs_export import fill

_KEY = re.compile(r"([A-Za-z]+)-(\d+)")
FREE_TEXT = -1


def questions(close: Any) -> list[dict[str, Any]]:
    """The questions of a close result, each with its page `id` (`<epic>-<n>`, or `<epic>-TQ<n>`), `epic`, `text`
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
        found.append({"id": f"{epic}-{label}", "epic": epic, "text": text.removesuffix(batch.REJECTED),
                      "options": list(options), "rejected": item["rejected"]})
    if not found:
        raise ValueError("the close JSON has no questions")
    if len({item["id"] for item in found}) != len(found):
        raise ValueError("the close JSON names a question twice")
    return found


def translations(value: Any, listed: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """The Vietnamese texts by question id, from `{"questions": {<id>: {"text": ..., "options": [...]}}}`; either
    key may be left out. Raises ValueError for an unknown id, a value that is not text, or an options list whose
    length differs from the question's."""
    if not isinstance(value, Mapping) or not isinstance(value.get("questions"), Mapping):
        raise ValueError("the translations have no questions object")
    by_id = {item["id"]: item for item in listed}
    found: dict[str, dict[str, Any]] = {}
    for ident, entry in value["questions"].items():
        if ident not in by_id:
            raise ValueError(f"translation of unknown question {ident}")
        if not isinstance(entry, Mapping):
            raise ValueError(f"translation of {ident} is not an object")
        text, options = entry.get("text"), entry.get("options")
        if text is not None and not isinstance(text, str):
            raise ValueError(f"translation of {ident}: text is not a string")
        if options is not None and (not isinstance(options, list) or not all(isinstance(o, str) for o in options)
                                    or len(options) != len(by_id[ident]["options"])):
            raise ValueError(f"translation of {ident}: options must be {len(by_id[ident]['options'])} strings")
        found[ident] = {key: item for key, item in (("text", text), ("options", options)) if item is not None}
    return found


def _card(item: Mapping[str, Any]) -> str:
    ident = escape(item["id"])
    radios = "".join(
        f'<label class="option"><input type="radio" name="{ident}" value="{number}"'
        f'{" checked" if number == 0 else ""} disabled> <span data-text="option-{number}">{escape(option)}</span>'
        + (' <span class="badge" data-ui="recommended">recommended</span>' if number == 0 else "") + "</label>"
        for number, option in enumerate(item["options"]))
    if radios:
        radios += (f'<label class="option"><input type="radio" name="{ident}" value="{FREE_TEXT}" disabled> '
                   '<span data-ui="own">My own answer</span></label>')
    rejected = ' <span class="badge warn" data-ui="rejected">citation rejected</span>' if item["rejected"] else ""
    return (f'<article class="card{" rejected" if item["rejected"] else ""}" id="q-{ident}" data-id="{ident}">'
            f'<h3><span class="qid">{ident}</span> <span data-text="text">{escape(item["text"])}</span>{rejected}</h3>'
            f'<fieldset>{radios}<textarea data-role="text" rows="2" disabled></textarea></fieldset>'
            '<details class="ask"><summary data-ui="ask">Ask Claude about this question</summary>'
            '<textarea data-role="ask" rows="2" disabled></textarea>'
            '<button type="button" data-role="send" data-ui="send" disabled>Send</button>'
            '<p class="reply" data-role="reply"></p></details></article>')


def render(template: str, listed: Sequence[Mapping[str, Any]], stage: str,
           vietnamese: Mapping[str, Any] | None) -> str:
    """The page: one section per epic in first-seen order, one card per question with its first option checked,
    and the translations in a JSON script with each `<` written `\\u003c`."""
    epics: dict[str, list[Mapping[str, Any]]] = {}
    for item in listed:
        epics.setdefault(item["epic"], []).append(item)
    nav = "".join(f'<a href="#epic-{escape(epic)}">{escape(epic)}</a>' for epic in epics)
    sections = "\n".join(f'<section id="epic-{escape(epic)}"><h2>{escape(epic)}</h2>\n'
                         + "\n".join(_card(item) for item in items) + "</section>" for epic, items in epics.items())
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
    if not isinstance(collections, Mapping) or not isinstance(collections.get("answers", []), list):
        raise ValueError("the db JSON needs an answers list")
    by_id = {item["id"]: item for item in listed}
    chosen: dict[str, str] = {}
    for doc in collections.get("answers", []):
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
