"""The scratch pad: one page of plain text, which the agent reads, and writes
on at the user's word.

The page holds MOST characters at the most. Its lines are kept as they are
written, nothing in it is markup, and it has no control character but the
line feed and the tab. A page that was never written is empty, at revision 0,
and each change raises the revision by one."""

import unicodedata
from collections.abc import Mapping
from typing import Any

from hudson.core.once import ALREADY, Came, Once
from hudson.core.passages import edited
from hudson.core.tool import Operation, Refused
from hudson.ports.store import Writing

MOST = 20_000

# The page is the one record of its part.
_PAGE = 1

_NOTHING_CHANGED = "Nothing was changed."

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
            **ALREADY}},
    changes=True)


class ScratchPad:
    """The tool, over its part of the store."""

    def __init__(self, once: Once) -> None:
        self._once = once
        self._does = {_READ.name: self._read, _EDIT.name: self._edit}

    def operations(self) -> tuple[Operation, ...]:
        return _READ, _EDIT

    def call(self, operation: str, given: Mapping[str, Any],
             call: str | None) -> Mapping[str, Any]:
        return self._does[operation](given, call)

    def _read(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        with self._once.reading() as reading:
            page = reading.record(_PAGE)
        text = page.held["text"] if page else ""
        return {"text": text, "revision": page.revision if page else 0,
                "changed": page.changed.isoformat() if page else None,
                "room": MOST - len(text)}

    def _edit(self, given: Mapping[str, Any],
              call: str | None) -> Mapping[str, Any]:
        return self._once.write(_EDIT.name, given, call,
                                lambda writing: _changed(writing, given))


def _changed(writing: Writing, given: Mapping[str, Any]) -> Came:
    """Change the page as one of the three ways has it."""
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
    return Came({"revision": kept.revision, "room": MOST - len(new)}, words)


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
