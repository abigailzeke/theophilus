"""The memory: the functions the tools call, over the db port.

Each takes its tool's arguments, already held to the tool's schema, by their
names, and returns the tool's result, or raises Failure. What a schema
cannot say of an argument is checked here.

A function that reads is also given gone, which says whether its caller has
gone, and is ended when it has. It has READING seconds from when it asks for
its turn to read, and is OUT_OF_TIME after them, with a sentence of its own
on what to do then.

A function that writes reads what it rests on in the unit that writes, so
that a call sent twice, one after the other or at once, writes once. The log
is told of a version once it is on disk, and of nothing that was not
written.

Of the hour a day starts the memory also answers whatever shows the settings
or changes them, by read_kept_hour and hold_kept_hour."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from palace.core import limits
from palace.core.cursors import cursor_of, longest, places_of
from palace.core.edits import edited
from palace.core.episodes import (
    KeptHour,
    episode_number,
    episode_row,
    kept_hour,
    no_episode,
    start_hour,
)
from palace.core.excerpts import excerpt
from palace.core.failures import (
    KEY_CONFLICT,
    LIMIT_REACHED,
    OUT_OF_TIME,
    STORAGE_UNAVAILABLE,
    UNKNOWN_MESSAGE,
    VERSION_CONFLICT,
    Failure,
    invalid,
)
from palace.core.ids import EPISODE, MESSAGE, MOMENT, number_of, shown_id
from palace.core.json_text import size
from palace.core.matches import (
    KINDS,
    Match,
    begins,
    found_in_turn,
    places_after,
)
from palace.core.moments import (
    moment_number,
    no_moment,
    no_room,
    row_of,
    said,
)
from palace.core.parties import named
from palace.core.people import meant
from palace.core.texts import kept_text, seen_text, with_line_feeds
from palace.core.times import Days, given_days, given_time, shown_time
from palace.core.versions import Clock, made_now
from palace.core.words import words as words_of
from palace.ports.db import (
    Attachment,
    Database,
    Edit,
    Gone,
    Instructions,
    Message,
    Moment,
    NewMessage,
    OutOfTime,
    StorageUnavailable,
)
from palace.ports.log import Log

# What follows a failure of the storage, for the model that reads it.
_GO_ON = (" Go on without it, tell the user that the memory cannot be read "
          "at present, and try again later.")

# The same for what the model itself wrote.
_NOT_KEPT = (" Nothing was kept. Tell the user that the memory cannot be "
             "written at present, and try again later.")

# What each function that reads says when its time ran out. Fewer words help
# a search that was slow, and not one whose time went in waiting for others.
# Every other read finds what it gives at once, so that only its wait is
# long.
_SEARCH_LATE = ("The search took too long, and was stopped. Give fewer words, "
                "or words that fewer records hold.")
_SEARCH_WAITED = ("The search could not be made in time, because the memory "
                  "was at work on something else. Ask for it again, with the "
                  "same words.")
_MESSAGE_LATE = ("The message could not be read in time, because the memory "
                 "was at work on something else. Ask for it again.")
_KEPT_LATE = ("They could not be read in time, because the memory was at "
              "work on something else. Ask for them again.")

# The same for a host that asks for the settings, or to change them.
_HOUR_LATE = ("The memory was at work on something else, and did not say in "
              "time which hour a day starts at. Nothing was changed. Ask "
              "again.")

# What the instructions are before their first version.
_NO_INSTRUCTIONS = Instructions(0, "", (), None)


def _waiting() -> bool:
    """A caller that never goes."""
    return False


class _Unheard:
    """A log that nobody reads."""

    def add(self, kind: str, **facts: Any) -> None:
        pass


class Memory:
    """The memory in database. day_start_hour gives the hour a day starts by
    the settings, and is asked each time it is needed, before a unit opens:
    it holds until the memory keeps one of its own, with the first episode.
    log is told of what the agent writes, and clock gives the time, an aware
    one."""

    def __init__(self, database: Database, day_start_hour: Callable[[], int],
                 log: Log = _Unheard(),
                 clock: Clock = lambda: datetime.now(UTC)) -> None:
        self._database = database
        self._day_start_hour = day_start_hour
        self._log = log
        self._clock = clock

    def record_message(self, key: str, time: str, sender: str, name: str,
                       text: str, attachments: Sequence[dict[str, str]] = ()
                       ) -> dict[str, Any]:
        """Append one message to the log, with what it makes of the party
        that it is of. A key that is held already returns the message as it
        was first recorded, when it is the same message whatever its time and
        its sender's name, and is refused otherwise: neither names
        anybody."""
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
        with _stored(), self._database.writing() as unit:
            held = unit.message_of_key(key)
            if held is None:
                number, created = unit.add_message(given), True
                named(unit, self._clock, sender, name)
            elif _content(held) == _content(given):
                number, created = held.number, False
            else:
                raise Failure(KEY_CONFLICT, "This key is held by a message "
                                            "with other content.")
        return {"message_id": shown_id(MESSAGE, number), "created": created}

    def search_text(self, words: str, kinds: Sequence[str] = KINDS,
                    first_day: str | None = None,
                    last_day: str | None = None, cursor: str | None = None,
                    *, gone: Gone = _waiting) -> dict[str, Any]:
        """A page of the records that hold any of the words, of those from
        first_day to last_day, both included."""
        first, last = given_days(first_day, last_day)
        search = [words, sorted(kinds), first_day, last_day]
        looked_for = words_of(words)
        places = None if cursor is None else places_of(search, kinds, cursor)
        if not looked_for:
            return {"rows": [], "next": None}
        running = self._day_start_hour()
        with _read(_SEARCH_LATE, _SEARCH_WAITED), \
                self._database.reading(limits.READING, gone) as unit:
            places = places or begins(unit, kinds)
            found = found_in_turn(unit, places, looked_for, Days(
                first, last, start_hour(unit, running)))
        # Nothing is held up while the parts to give are looked for.
        rows = _fitting(self._matches(found[:limits.PAGE], looked_for, gone),
                        kinds)
        return {"rows": rows, "next": cursor_of(search, places_after(
            places, found[:len(rows)])) if len(rows) < len(found) else None}

    def _matches(self, found: Sequence[Match], words: Sequence[str],
                 gone: Gone) -> list[dict[str, Any]]:
        """The row of each match: the record's text, or when it is long
        the part of it round the words found, or its beginning, which the row
        then says, when none was."""
        long = [match.text for match in found
                if len(match.text) > limits.MATCH]
        places = iter(self._places(long, words, gone) if long else ())
        rows = []
        for match in found:
            text, start, end = match.text, 0, len(match.text)
            beginning = False
            if end > limits.MATCH:
                where = next(places)
                start, end = excerpt(text, where, limits.MATCH)
                beginning = not where
            rows.append({
                "id": shown_id(match.kind, match.number),
                "day": match.day.isoformat(), "said_by": match.said_by,
                "text": text[start:end],
                "mentions": None if match.mentions is None else
                list(match.mentions),
                "cut": end - start < len(text), "beginning": beginning,
                "stale": False})
        return rows

    def _places(self, texts: Sequence[str], words: Sequence[str], gone: Gone
                ) -> Sequence[Sequence[tuple[int, int]]]:
        """Where the words stand in each of the texts. When that takes too
        long to find it is given for those it was found in by then, and for
        none of the rest, so that each of these is given by its beginning,
        and nothing that was found is lost for it."""
        found: list[Sequence[tuple[int, int]]] = []
        with _read(_SEARCH_LATE):
            try:
                for places in self._database.places(
                        texts, words, limits.MATCH, limits.READING, gone):
                    found.append(places)
            except OutOfTime:
                if gone():
                    raise
        return found + [()] * (len(texts) - len(found))

    def read_message(self, id: str, part: int = 1, *,
                     gone: Gone = _waiting) -> dict[str, Any]:
        """One message of the log, its text whole or, when it is long, one
        part of it. The parts put together in order are the text."""
        number = number_of(MESSAGE, id)
        if number is None:
            raise invalid(f"id is the ID of a message, such as "
                          f"{shown_id(MESSAGE, 345)}, as search_text gives "
                          f"it. Take one from its results.")
        with _read(_MESSAGE_LATE), self._database.reading(limits.READING,
                                                          gone) as unit:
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

    def list_episodes(self, about: Sequence[str] = (),
                      first_day: str | None = None,
                      last_day: str | None = None, kind: str | None = None,
                      lasting: bool | None = None, cursor: str | None = None,
                      *, gone: Gone = _waiting) -> dict[str, Any]:
        """A page of the episodes, the last in the order of the log first: of
        those that name everyone in about, that were said on a day from
        first_day to last_day, both included, or tell of one, and that are of
        the kind and lasting or not, as each of these is given."""
        first, last = given_days(first_day, last_day)
        asked = ["list_episodes", about, first_day, last_day, kind, lasting]
        before = None if cursor is None else \
            places_of(asked, (EPISODE,), cursor)[EPISODE]
        with _read(_KEPT_LATE), self._database.reading(limits.READING,
                                                       gone) as unit:
            people = unit.entities() if about else []
            newest, after = before or (unit.newest_episode(), None)
            found = unit.episodes(
                newest=newest, after=after, most=limits.PAGE + 1,
                about=[meant(people, each, f"about[{place}]")
                       for place, each in enumerate(about)],
                first=first, last=last, kind=kind, lasting=lasting)
        rows = _fitting([episode_row(episode) for episode in
                         found[:limits.PAGE]], (EPISODE,))
        return {"rows": rows, "next": cursor_of(asked, {
            EPISODE: (newest, found[len(rows) - 1].number)})
            if len(rows) < len(found) else None}

    def read_episode(self, id: str, cursor: str | None = None, *,
                     gone: Gone = _waiting) -> dict[str, Any]:
        """One episode, and a page of the messages it came from, in the order
        of the log. A long message is cut, and is read by read_message."""
        number = episode_number(id)
        asked = ["read_episode", id]
        before = None if cursor is None else \
            places_of(asked, (MESSAGE,), cursor)[MESSAGE]
        with _read(_KEPT_LATE), self._database.reading(limits.READING,
                                                       gone) as unit:
            episode = unit.episode(number)
            if episode is None:
                raise no_episode()
            newest, given = before or (episode.messages[-1], 0)
            messages = [unit.message(each) for each in
                        episode.messages[given:given + limits.PAGE]]
        held = {"episode": episode_row(episode),
                "messages": {"rows": [], "next": None}}
        rows = _quoted(messages, limits.RESULT - size(held)
                       - longest((MESSAGE,)))
        given += len(rows)
        return {**held, "messages": {"rows": rows, "next": cursor_of(
            asked, {MESSAGE: (newest, given)})
            if given < len(episode.messages) else None}}

    def read_instructions(self, version: int | None = None, *,
                          gone: Gone = _waiting) -> dict[str, Any]:
        """The instructions as they are, or as that version has them, and
        the requests that wait to be kept in them, of which there are none
        yet."""
        with _read(_KEPT_LATE), self._database.reading(limits.READING,
                                                       gone) as unit:
            held = unit.instructions() or _NO_INSTRUCTIONS
            if version is not None and version > held.version:
                raise invalid(f"version is past the last, which is "
                              f"{held.version}. Leave it out for the "
                              f"instructions as they are now.")
            if version is not None and version < held.version:
                held = unit.instructions(version) or _NO_INSTRUCTIONS
        return {"instructions": {"version": held.version, "text": held.text},
                "pending": {"rows": [], "next": None}}

    def edit_instructions(self, version: int, edits: Sequence[dict[str, str]]
                          ) -> dict[str, Any]:
        """Make edits of the current version of the instructions, which is
        version, and write what they make of it as the next. The same edits
        sent again return the version they made, as long as it is the
        current one. Edits that change nothing write nothing."""
        given = tuple(_given(each, f"edits[{place}]")
                      for place, each in enumerate(edits))
        with _stored(_NOT_KEPT), self._database.writing() as unit:
            held = unit.instructions() or _NO_INSTRUCTIONS
            written = False
            if version == held.version:
                text = edited(held.text, given)
                over = len(text) - limits.INSTRUCTIONS
                if over > 0:
                    raise Failure(
                        LIMIT_REACHED,
                        f"The instructions would be {len(text):,} characters "
                        f"long, which is {over:,} more than they may be. "
                        f"Nothing was kept. Shorten or remove what matters "
                        f"least in them by an edit more, and send them all "
                        f"again.")
                if text != held.text:
                    making = made_now(unit, self._clock, "edit_instructions",
                                      held.version or None)
                    held = Instructions(held.version + 1, text, given,
                                        making.source)
                    unit.add_instructions(held.version, text, given, making)
                    written = True
            elif (version, given) != (held.source or 0, held.edits):
                raise Failure(
                    VERSION_CONFLICT,
                    f"The version given is not the current one, which is "
                    f"{held.version}. Nothing was changed. Read the "
                    f"instructions as they are now with read_instructions, "
                    f"and make the edits on that version.")
        if written:
            self._log.add("instructions_edited", version=held.version,
                          settled=0)
        return {"version": held.version, "characters": len(held.text),
                "limit": limits.INSTRUCTIONS}

    def read_moments(self, id: str | None = None, cursor: str | None = None,
                     *, gone: Gone = _waiting) -> dict[str, Any]:
        """A page of the moments as they are now, in the order they were
        first kept, or of every version of one moment, the newest first."""
        number = None if id is None else moment_number(id, "id")
        asked = ["read_moments", id]
        before = None if cursor is None else \
            places_of(asked, (MOMENT,), cursor)[MOMENT]
        with _read(_KEPT_LATE), self._database.reading(limits.READING,
                                                       gone) as unit:
            if number is None:
                current = unit.moments()
                newest, given = before or (
                    current[-1].number if current else 0, 0)
                found = [moment for moment in current
                         if moment.number <= newest][given:]
            else:
                moment = unit.moment(number)
                if moment is None:
                    raise no_moment()
                newest, given = before or (moment.version, 0)
                found = unit.moment_versions(number, newest=newest,
                                             skip=given, most=limits.PAGE + 1)
        rows = _fitting([row_of(moment) for moment in
                         found[:limits.PAGE]], (MOMENT,))
        return {"rows": rows, "next": cursor_of(asked, {
            MOMENT: (newest, given + len(rows))})
            if len(rows) < len(found) else None}

    def keep_moment(self, what: str, note: str, replaces: str | None = None
                    ) -> dict[str, Any]:
        """Keep a moment, or with replaces write the next version of that
        one. One that is kept already in the same words is returned as it
        is. At the limit a new one is refused, with those there are."""
        number = None if replaces is None else moment_number(replaces,
                                                             "replaces")
        what, note = (said(text, name) for text, name in (
            (what, "what"), (note, "note")))
        with _stored(_NOT_KEPT), self._database.writing() as unit:
            current = unit.moments()
            replaced = next((moment for moment in current
                             if moment.number == number), None)
            if number is not None and replaced is None:
                raise no_moment()
            held = next((moment for moment in current
                         if (moment.what, moment.note) == (what, note)), None)
            written = held is None
            if held is None:
                if replaced is None and len(current) >= limits.MOMENTS:
                    raise no_room(current)
                making = made_now(unit, self._clock, "keep_moment",
                                  replaced.version if replaced else None)
                held = Moment(
                    what, note, making.time, unit.newest_message() or None,
                    replaced.number if replaced else
                    current[-1].number + 1 if current else 1,
                    replaced.version + 1 if replaced else 1)
                unit.add_moment(held.number, held.version, held, making)
        id = shown_id(MOMENT, held.number)
        if written:
            self._log.add("moment_replaced" if replaced else "moment_kept",
                          moment=id, version=held.version)
        return {"moment_id": id, "version": held.version,
                "count": len(current) + (
                    1 if written and replaced is None else 0),
                "limit": limits.MOMENTS}

    def read_kept_hour(self, *, gone: Gone = _waiting) -> KeptHour:
        """What the memory says of the hour a day starts. While it cannot be
        read nobody can say whether it keeps one, so that the hour of the
        settings is all there is, and may not change."""
        try:
            with self._database.reading(limits.READING, gone) as unit:
                return kept_hour(unit)
        except StorageUnavailable:
            return KeptHour(None, False)
        except OutOfTime as error:
            raise Failure(OUT_OF_TIME, _HOUR_LATE) from error

    @contextmanager
    def hold_kept_hour(self) -> Iterator[KeptHour]:
        """The same for whoever changes the hour of the settings, and does so
        within the block: it stays as it is said until the block ends, since
        no episode is written and no run begins meanwhile."""
        with _stored(" Nothing was changed."), \
                self._database.writing() as unit:
            yield kept_hour(unit)


@contextmanager
def _stored(then: str = "") -> Iterator[None]:
    """Give a failure of the database as the memory's own, with what to do
    then."""
    try:
        yield
    except StorageUnavailable as error:
        raise Failure(STORAGE_UNAVAILABLE,
                      f"The memory is unavailable: {error}.{then}",
                      error.reason) from error


@contextmanager
def _read(late: str, waited: str | None = None) -> Iterator[None]:
    """The same for a read, which is told late when its time ran out, or
    waited, where it is given, when that time went in waiting."""
    try:
        with _stored(_GO_ON):
            yield
    except OutOfTime as error:
        raise Failure(OUT_OF_TIME, waited if waited and error.waited
                      else late) from error


def _given(edit: dict[str, str], name: str) -> Edit:
    """An edit of the instructions as it is made, all of which the user sees
    who is asked to approve it."""
    find, replace = f"{name}.find", f"{name}.replace"
    return Edit(seen_text(with_line_feeds(edit["find"]), find),
                seen_text(kept_text(edit["replace"], replace), replace))


def _one_line(text: str, name: str) -> None:
    if text and text.splitlines() != [text]:
        raise invalid(f"{name} is one line, and holds a line break.")


def _content(message: NewMessage) -> tuple:
    """What makes a message the same as another under its key."""
    return message.sender, message.text, message.attachments


def _fitting(rows: Sequence[dict[str, Any]],
             kinds: Sequence[str]) -> list[dict[str, Any]]:
    """The rows of a page of these kinds of record, up to the one that would
    pass a result's limit, with room for its cursor."""
    room = limits.RESULT - size({"rows": [], "next": None}) - longest(kinds)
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
    return {"message": _message_row(message, text, parts > 1),
            "part": part, "parts": parts}


def _message_row(message: Message, text: str, cut: bool) -> dict[str, Any]:
    return {
        "id": shown_id(MESSAGE, message.number),
        "time": shown_time(message.time), "sender": message.sender,
        "name": message.name, "text": text, "cut": cut,
        "attachments": [{"name": each.name, "media_type": each.media_type}
                        for each in message.attachments]}


def _quoted(messages: Sequence[Message], room: int) -> list[dict[str, Any]]:
    """The rows of the messages, each with its text up to QUOTED, up to the
    one that would pass room. The first is given all the same, with as much
    of its text as there is room for, so that every page goes on: beside the
    largest row of an episode there is some for the largest message."""
    rows: list[dict[str, Any]] = []
    for message in messages:
        text = message.text[:limits.QUOTED]
        if not rows:
            text = _within(text, room - size(_message_row(
                message, "", False)) - 1)
        row = _message_row(message, text, len(text) < len(message.text))
        room -= size(row) + 1
        if room < 0:
            break
        rows.append(row)
    return rows


def _parts(text: str, most: int, room: int) -> list[str]:
    """The text cut into parts, each of at most `most` characters, and of
    fewer where it would otherwise take more than room as it is written."""
    parts, start = [], 0
    while start < len(text) or not parts:
        parts.append(_within(text[start:start + most], room))
        start += len(parts[-1])
    return parts


def _within(text: str, room: int) -> str:
    """The text, or where it would take more than room as it is written the
    longest beginning of it that does not, of one character at the least."""
    if size(text) - 2 <= room:
        return text
    # By halves: a longer one never takes less room.
    fits, over = 1, len(text)
    while over - fits > 1:
        middle = (fits + over) // 2
        if size(text[:middle]) - 2 > room:
            over = middle
        else:
            fits = middle
    return text[:fits]
