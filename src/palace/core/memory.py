"""The memory: the functions the tools call, over the db port.

Each takes its tool's arguments, already held to the tool's schema, by their
names, and returns the tool's result, or raises Failure. What a schema
cannot say of an argument is checked here."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager, contextmanager
from typing import Any

from palace.core import limits
from palace.core.cursors import LONGEST, cursor_of, places_of
from palace.core.excerpts import excerpt
from palace.core.failures import (
    KEY_CONFLICT,
    STORAGE_UNAVAILABLE,
    UNKNOWN_MESSAGE,
    Failure,
    invalid,
)
from palace.core.ids import MESSAGE, number_of, shown_id
from palace.core.json_text import size
from palace.core.times import given_day, given_time, shown_time
from palace.core.words import words as words_of
from palace.ports.db import (
    Attachment,
    Database,
    Found,
    Message,
    NewMessage,
    StorageUnavailable,
    Unit,
)

# The kinds of record a search covers.
KINDS = (MESSAGE,)

# What follows a failure of the storage, for the model that reads it.
_GO_ON = (" Go on without it, tell the user that the memory cannot be read "
          "at present, and try again later.")


class Memory:
    """The memory in database. day_start_hour gives the hour a day starts,
    and is asked each time it is needed."""

    def __init__(self, database: Database,
                 day_start_hour: Callable[[], int]) -> None:
        self._database = database
        self._day_start_hour = day_start_hour

    def record_message(self, key: str, time: str, sender: str, name: str,
                       text: str, attachments: Sequence[dict[str, str]] = ()
                       ) -> dict[str, Any]:
        """Append one message to the log. A key that is held already returns
        the message as it was first recorded, when it is the same message
        whatever its time and its sender's name, and is refused otherwise."""
        moment = given_time(time, "time")
        _one_line(name, "name")
        for place, each in enumerate(attachments):
            _one_line(each["name"], f"attachments[{place}].name")
        if not text and not attachments:
            raise invalid("text is empty, which it may be only with an "
                          "attachment.")
        given = NewMessage(key, moment, sender, name, text, tuple(
            Attachment(each["name"], each["media_type"])
            for each in attachments))
        with _stored(self._database.writing) as unit:
            held = unit.message_of_key(key)
            if held is None:
                number, created = unit.add_message(given), True
            elif _content(held) == _content(given):
                number, created = held.number, False
            else:
                raise Failure(KEY_CONFLICT, "This key is held by a message "
                                            "with other content.")
        return {"message_id": shown_id(MESSAGE, number), "created": created}

    def search_text(self, words: str, kinds: Sequence[str] = KINDS,
                    cursor: str | None = None, **days: str
                    ) -> dict[str, Any]:
        """A page of the records that hold any of the words. days may hold
        from and to, the first and the last day looked at."""
        first, last = (given_day(days[name], name) if name in days else None
                       for name in ("from", "to"))
        if first and last and first > last:
            raise invalid("from is a day after to. Give the earlier of the "
                          "two as from.")
        search = [words, sorted(kinds), days.get("from"), days.get("to")]
        looked_for = words_of(words)
        before = None if cursor is None else places_of(search, cursor)
        if not looked_for:
            return {"rows": [], "next": None}
        with _stored(self._database.reading, _GO_ON) as unit:
            newest, given = before[MESSAGE] if before else (
                unit.newest_message(), 0)
            found = unit.search_messages(
                looked_for, newest=newest, skip=given, most=limits.PAGE + 1,
                first=first, last=last,
                day_start_hour=self._day_start_hour())
            rows = _fitting(
                (_match(unit, each, looked_for)
                 for each in found[:limits.PAGE]),
                limits.RESULT - LONGEST - size({"rows": [], "next": None}))
        more = len(rows) < len(found)
        return {"rows": rows, "next": cursor_of(
            search, {MESSAGE: (newest, given + len(rows))}) if more else None}

    def read_message(self, id: str, part: int = 1) -> dict[str, Any]:
        """One message of the log, its text whole or, when it is long, one
        part of it. The parts put together in order are the text."""
        number = number_of(MESSAGE, id)
        if number is None:
            raise invalid(f"id is the ID of a message, such as "
                          f"{shown_id(MESSAGE, 345)}, as search_text gives "
                          f"it. Take one from its results.")
        with _stored(self._database.reading, _GO_ON) as unit:
            message = unit.message(number)
        if message is None:
            raise Failure(UNKNOWN_MESSAGE, "There is no message with this "
                                           "ID. Find the message with "
                                           "search_text, and take its ID "
                                           "from there.")
        room = limits.RESULT - size(_part(message, "", limits.TEXT,
                                          limits.TEXT))
        parts = _parts(message.text, limits.PART, room)
        if part > len(parts):
            raise invalid(f"part is past the last: this message has "
                          f"{len(parts)}. Ask for one from 1 to "
                          f"{len(parts)}.")
        return _part(message, parts[part - 1], part, len(parts))


@contextmanager
def _stored(unit: Callable[[], AbstractContextManager[Unit]],
            then: str = "") -> Iterator[Unit]:
    """A unit of the database, whose failure is the memory's own, with what
    to do then."""
    try:
        with unit() as opened:
            yield opened
    except StorageUnavailable as error:
        raise Failure(STORAGE_UNAVAILABLE,
                      f"The memory is unavailable: {error}.{then}") from error


def _one_line(text: str, name: str) -> None:
    if text and text.splitlines() != [text]:
        raise invalid(f"{name} is one line, and holds a line break.")


def _content(message: NewMessage) -> tuple:
    """What makes a message the same as another under its key."""
    return message.sender, message.text, message.attachments


def _match(unit: Unit, found: Found, words: Sequence[str]) -> dict[str, Any]:
    """The row of a match: the message's text, or the part of it round the
    words found."""
    message, text = found.message, found.message.text
    start, end = 0, len(text)
    if end > limits.MATCH:
        start, end = excerpt(text, unit.places(text, words, limits.MATCH),
                             limits.MATCH)
    return {"id": shown_id(MESSAGE, message.number),
            "day": found.day.isoformat(), "said_by": message.sender,
            "text": text[start:end],
            "cut": end - start < len(text), "stale": False}


def _fitting(rows: Iterator[dict[str, Any]], room: int
             ) -> list[dict[str, Any]]:
    """The rows, up to the one that would take more than room is left."""
    kept: list[dict[str, Any]] = []
    for row in rows:
        room -= size(row) + 1
        if room < 0:
            break
        kept.append(row)
    return kept


def _part(message: Message, text: str, part: int,
          parts: int) -> dict[str, Any]:
    """The result of read_message: the message's row, with this text."""
    return {
        "message": {
            "id": shown_id(MESSAGE, message.number),
            "time": shown_time(message.time), "sender": message.sender,
            "name": message.name, "text": text, "cut": parts > 1,
            "attachments": [{"name": each.name, "media_type":
                             each.media_type} for each in
                            message.attachments]},
        "part": part, "parts": parts}


def _parts(text: str, most: int, room: int) -> list[str]:
    """The text cut into parts, each of at most `most` characters, and of
    fewer where it would otherwise take more than room as it is written."""
    parts, start = [], 0
    while start < len(text) or not parts:
        length = min(most, len(text) - start)
        if size(text[start:start + length]) - 2 > room:
            # The longest that fits, by halves: a longer part never takes
            # less room.
            fits, over = 1, length
            while over - fits > 1:
                middle = (fits + over) // 2
                if size(text[start:start + middle]) - 2 > room:
                    over = middle
                else:
                    fits = middle
            length = fits
        parts.append(text[start:start + length])
        start += length
    return parts
