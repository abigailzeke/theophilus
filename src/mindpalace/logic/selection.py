"""SELECT: one correction, read with a page of earlier episodes, answered
with the one episode it says is wrong, a request for the next page, or
none. Its prompt is prompts/select.txt.

Its input is its segment's, as DECIDE's, with "correction", the
correction's id, "page", from 1, and "shown", the ids of the candidates
the earlier pages showed: {"segment": n, "segments": [[message ids], …],
"extract": id, "correction": id, "page": n, "shown": [ids]}. The
candidates are found in code, in corrections.py, each time the prompt is
built, the output checked or stored, so a page is the same page each time.

  answer   what follows
  an ID    the correction replaces
           it; the next correction's
           SELECT, or the DECIDE
  "next"   the next page, while there
           is one; otherwise as none
  "none"   nothing is replaced; the
           next correction's SELECT,
           or the DECIDE

A SELECT whose correction can no longer be resolved, or that has no
candidate left, as when the candidates were replaced after it was queued,
is done with no call, and its chain goes on."""

from ..prompts import render
from .checking import Reasons, is_id, same_keys, shown
from .consolidation import SELECT, after_selection, next_page
from .corrections import PAGES, Page, correction, page, replace
from .record import labelled, name_of
from .tasks import Kind, Unneeded
from .text import block, range_in_words

NEXT, NONE = "next", "none"


def _found(step):
    """The correction the input names, and its page: None and an empty
    page when the correction can no longer be resolved."""
    found = correction(step.unit, step.input["correction"])
    if found is None:
        return None, Page((), False)
    return found, page(step.unit, found, step.input["shown"],
                       step.input["page"])


def _page_text(number: int, more: bool) -> str:
    """Which page this is, and whether a further page can be asked
    for."""
    text = f"Page {number} of at most {PAGES}."
    if more:
        return text + ' A further page can be asked for with "next".'
    if number < PAGES:
        return (text + " This is the last page: the memory holds no "
                "further episode to show.")
    return text + " This is the last page."


class Select(Kind):
    """The kind of task that finds the episode a correction replaces."""

    name = SELECT

    def build(self, step):
        """The prompt, with the correction, its time and the entities it
        concerns, a page of candidates and whether a further page may be
        asked for, and the schema of the answers it may give."""
        found, candidates = _found(step)
        if not candidates.candidates:
            raise Unneeded(after_selection)
        names = {entity.id: name_of(entity)
                 for entity in step.unit.entities(found.entities)}
        hour = step.unit.settings().day_start_hour
        prompt = render(
            "select",
            correction=block("episode", [
                ("id", found.id),
                ("time", range_in_words(found.start, found.end, hour)),
                ("concerns", ", ".join(labelled(entity, names)
                                       for entity in found.entities)),
            ], found.sentence),
            candidates="\n\n".join(block("episode", [
                ("id", candidate.id),
                ("time", range_in_words(candidate.start, candidate.end,
                                        hour)),
            ], candidate.sentence) for candidate in candidates.candidates),
            page=_page_text(step.input["page"], candidates.more))
        return prompt, schema(candidates.ids, candidates.more)

    def check(self, step, output):
        """The answer is the ID of one episode on the page, "next" or
        "none"; several IDs, and an ID off the page, are refused, each
        saying what it is."""
        reasons = Reasons()
        if not same_keys(output, "the output", ("answer",), reasons):
            return reasons.as_list()
        answer = output["answer"]
        if isinstance(answer, str) and answer in (NEXT, NONE):
            return []
        if isinstance(answer, list) and len(answer) > 1 and all(
                is_id(item) for item in answer):
            reasons.add(f"answer is {shown(answer)}, more than one episode; "
                        "a correction supersedes one episode, so give the ID "
                        "of the one that states what the correction says "
                        "is wrong, the latest when several do")
        elif not is_id(answer):
            reasons.add(f"answer is {shown(answer)}; it must be the ID of one "
                        'episode in <candidates>, "next" or "none"')
        elif answer not in _found(step)[1].ids:
            reasons.add(_off_the_page(step, answer))
        return reasons.as_list()

    def store(self, step, output):
        """An ID: the correction replaces that episode. "next" with a
        further page: the same correction's next page is queued. "none",
        or "next" with no page left: nothing is replaced. Then the next
        correction's SELECT, or the DECIDE, is queued."""
        found, candidates = _found(step)
        answer = output["answer"]
        if answer == NEXT and candidates.more:
            next_page(step, candidates.ids)
            return
        if is_id(answer):
            replace(step.unit, found, answer)
        after_selection(step)


def _off_the_page(step, answer):
    """Why an ID that is not on the page cannot be the answer: it is the
    correction itself, an episode recorded after it, one already replaced,
    or none on the page."""
    correction_id = step.input["correction"]
    if answer == correction_id:
        return (f"answer is {answer}, the correction itself; give the ID of "
                'the earlier episode it says is wrong, or "none"')
    held = step.unit.episode(answer)
    if held is not None and answer > correction_id:
        return (f"answer is episode {answer}, recorded after the correction; "
                "a correction supersedes only an episode recorded before it, "
                "from <candidates>")
    if held is not None and held.replaced_by is not None:
        return (f"answer is episode {answer}, which has already been "
                "superseded; give the ID of an episode in <candidates>")
    return (f"answer is {answer}, which is not the ID of an episode in "
            '<candidates>; give one of theirs, "next" or "none"')


def schema(ids: list[int], more: bool) -> dict:
    """The JSON Schema of SELECT's answer: an ID from the page, "next"
    while a further page can be read, or "none"."""
    return {
        "type": "object",
        "properties": {"answer": {"anyOf": [
            {"type": "integer", "enum": ids},
            {"type": "string", "enum": [NEXT, NONE] if more else [NONE]}]}},
        "required": ["answer"],
        "additionalProperties": False,
    }
