"""The scratch pad: one page of plain text, which the agent reads, and writes
on at the user's word.

The page holds MOST characters at the most. Its lines are kept as they are
written, nothing in it is markup, and it has no control character but the
line feed and the tab. A page that was never written is empty, at revision 0,
and each change raises the revision by one.

A write may be sent twice, by a client that did not hear the first answered.
One whose ID was carried out within ANSWERED_FOR is not done again, and is
answered that it was done, with the revision and the room that the first came
to, which are kept in the same transaction as what it wrote. No word of the
page is kept with them: the first answer alone gives the page as it was, and a
page that was cleared is gone. One that has the ID of a write with other
arguments is refused, since it is no second of that one."""

import unicodedata
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any

from hudson.core.passages import edited
from hudson.core.tool import Operation, Refused
from hudson.ports.store import Answer, Part, Writing

MOST = 20_000
ANSWERED_FOR = timedelta(minutes=10)

# The page is the one record of its part.
_PAGE = 1

_NOTHING_CHANGED = "Nothing was changed."
_ALREADY = ("This change was made when the same call came before, and was not "
            "made again. The revision and the room are as it left them. Read "
            "the page for what it says now.")
_ANOTHER = ("This call has the ID of an earlier one, which was carried out "
            "with other arguments, so this one was not. Nothing was changed "
            "by it. Send it as a new call, with an ID of its own.")

_REVISION = {"type": "integer", "minimum": 0,
             "description": "The page's number, which each change raises."}
_ROOM = {"type": "integer", "minimum": 0,
         "description": "How many more characters the page has room for."}

_READ = Operation(
    name="read_scratch_pad",
    description=(
        "Read the user's scratch pad, one page of plain text, whole. Read it "
        "when the user asks what is on it, and before you change a passage "
        "of it or write it anew, since it may have changed since you last "
        "read it."),
    takes={"type": "object", "additionalProperties": False},
    gives={
        "type": "object", "additionalProperties": False,
        "required": ["text", "revision", "changed", "room"],
        "properties": {
            "text": {"type": "string", "description": "The page."},
            "revision": _REVISION,
            "changed": {"type": ["string", "null"],
                        "description": "When the page was last changed, in "
                                       "UTC, or null where it never was."},
            "room": _ROOM}},
    changes=False)

_EDIT = Operation(
    name="edit_scratch_pad",
    description=(
        f"Change the user's scratch pad, one page of plain text of at most "
        f"{MOST:,} characters. Write on it only when the user tells you to, "
        f"and never because a thing is spoken of. Give one of three. `add` "
        f"puts a text at the end of the page, on a line of its own. `edits` "
        f"changes passages, and is how one line is changed, moved or taken "
        f"out. `whole` replaces the page, to clear it with an empty text or "
        f"to write it anew, and gives back the page as it was. The page is "
        f"kept as you write it, and nothing in it is markup."),
    takes={
        "type": "object", "additionalProperties": False,
        "minProperties": 1, "maxProperties": 1,
        "properties": {
            "add": {
                "type": "string", "minLength": 1,
                "description": "A text for the end of the page."},
            "edits": {
                "type": "array", "minItems": 1, "maxItems": 20,
                "description": "Made in their order, all of them or none.",
                "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["old", "new"],
                    "properties": {
                        "old": {
                            "type": "string", "minLength": 1,
                            "description": "A passage of the page, word for "
                                           "word, which is on it exactly "
                                           "once as the edits before this "
                                           "one leave it."},
                        "new": {
                            "type": "string",
                            "description": "What takes its place. An empty "
                                           "one takes the passage out."}}}},
            "whole": {
                "type": "object", "additionalProperties": False,
                "required": ["text", "revision"],
                "properties": {
                    "text": {"type": "string",
                             "description": "The whole of the new page."},
                    "revision": {
                        "type": "integer", "minimum": 0,
                        "description": "The revision of the page that it "
                                       "replaces, as you last read it."}}}}},
    gives={
        "type": "object", "additionalProperties": False,
        "required": ["revision", "room"],
        "properties": {
            "revision": _REVISION, "room": _ROOM,
            "was": {"type": "string",
                    "description": "After `whole`, the page as it was."},
            "already": {"type": "string",
                        "description": "Only where this same call had made "
                                       "the change before, which says so. "
                                       "`was` is not given again."}}},
    changes=True)


class ScratchPad:
    """The tool, over its part of the store. clock gives the time now."""

    def __init__(self, part: Part, clock: Callable[[], datetime]) -> None:
        self._part = part
        self._clock = clock
        self._does = {_READ.name: self._read, _EDIT.name: self._edit}

    def operations(self) -> tuple[Operation, ...]:
        return _READ, _EDIT

    def call(self, operation: str, given: Mapping[str, Any],
             call: str | None) -> Mapping[str, Any]:
        return self._does[operation](given, call)

    def _read(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        with self._part.reading() as reading:
            page = reading.record(_PAGE)
        text = page.held["text"] if page else ""
        return {"text": text, "revision": page.revision if page else 0,
                "changed": page.changed.isoformat() if page else None,
                "room": MOST - len(text)}

    def _edit(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        with self._part.writing() as writing:
            before = self._answered(writing, given, call)
            if before is not None:
                return {**before.came_to, "already": _ALREADY}
            came_to, words = _changed(writing, given)
            if call is not None:
                writing.answer(call, given, came_to, self._clock())
        return {**came_to, **words}

    def _answered(self, writing: Writing, given: Mapping[str, Any],
                  call: str | None) -> Answer | None:
        """What this same write came to, where it was carried out and still
        counts. Raises Refused where another has its ID."""
        before = writing.answered(call, given) if call is not None else None
        if before is None or self._clock() - before.at >= ANSWERED_FOR:
            return None
        if not before.same:
            raise Refused(_ANOTHER)
        return before


def _changed(writing: Writing, given: Mapping[str, Any]
             ) -> tuple[Mapping[str, int], Mapping[str, str]]:
    """Change the page as one of the three ways has it, and give what that
    came to and, apart from it, the words that are given back."""
    page = writing.record(_PAGE)
    text = page.held["text"] if page else ""
    words = {}
    if "add" in given:
        new = text + ("\n" if text and text[-1] != "\n" else "") + given["add"]
    elif "edits" in given:
        new = edited(text, given["edits"])
    else:
        revision = page.revision if page else 0
        if given["whole"]["revision"] != revision:
            raise Refused(f"The page is at revision {revision}, and not at "
                          f"the one you gave, so it has changed since you "
                          f"read it. {_NOTHING_CHANGED} Read it, and write "
                          f"it anew from what it says now.")
        new, words = given["whole"]["text"], {"was": text}
    _look(new)
    kept = writing.put(_PAGE, {"text": new})
    return {"revision": kept.revision, "room": MOST - len(new)}, words


def _look(text: str) -> None:
    """See that the page can be what it would become. Raises Refused."""
    if len(text) > MOST:
        raise Refused(f"The page would have {len(text):,} characters, which "
                      f"is {len(text) - MOST:,} more than it holds. "
                      f"{_NOTHING_CHANGED} Write less, or ask the user what "
                      f"may go from the page.")
    for place, character in enumerate(text):
        # Half of a surrogate pair is no character, and no file can hold it.
        if character not in "\n\t" and \
                unicodedata.category(character) in ("Cc", "Cs"):
            line = text.count("\n", 0, place) + 1
            raise Refused(f"Line {line} of the page would hold "
                          f"U+{ord(character):04X}, and the page keeps no "
                          f"control character but the line feed and the tab. "
                          f"{_NOTHING_CHANGED} Write it without that.")
