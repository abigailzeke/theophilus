"""The work queue: what the agent asks the user to answer, to review or to
comment on, in a pile the user takes from when it suits, and the file it is
kept in.

An item has nine fields and three times. The fields:

  id              its number, one more than the highest there is
  kind            one of KINDS: a question to answer, or a file to review
                  or to comment on
  question        what is asked, one line
  recommendation  the answer the agent recommends, in one line, or None
  why             why the agent recommends it, in one line, or None
  file            the file it is about, by its path under OUTPUTS, or None
                  for a question about none
  outcome         what came of it, in one line, once it is settled
  revision        1 as it is added, and one more each time the agent
                  replaces it, whatever changed: the server's own
  answered_by     the conversation ID of the message that answered it, or
                  None while none has: the server's own too

The times are asked, answered and settled, the last two None until they
happen. An item with no settled time is unsettled, answered or not, and at
most MOST_OPEN are. The user answers in the conversation, by a message, and
the queue keeps when an item was first answered and by which message, and
never the answer. An answer names the revision it was given on, and is taken
only for the item as that one has it, so that the answer to a question the
agent has replaced meanwhile is none to the new one. To replace an item
clears its answer, since it asks again. An answer is never a permission:
nothing that decides a permission reads the queue.

An answer takes effect with its message, as a change does with its
transaction: it stands while that message is being answered, and once that
message has a reply. An item whose message has ended with none waits again,
at the revision it had, as if it had not been answered. Whether a message
has a reply is the memory's to say, and is not kept here: whoever calls
wait_again brings what says it, as a message ends with none; as the server
starts, before anything reads the queue, for one that a crash cut off; and
as each message is heard, before it answers anything, for one that ended
while the queue or the memory could not be used.

The file is FILE_NAME in the directory it is given, the Settings file's.
It is JSON, {"version": 2, "items": [...]}, each item an object of its
fields and its times, in the order they were asked. One of version 1, whose
items have no revision and nothing of an answer, is read as one in which
each is at revision 1 and none has been answered, and is written as
version 2 by the next change. What it holds may repeat what the user said,
and is not encrypted: it is readable by its owner only, as the settings are.
It is written whole and atomically (theophilus.whole_file), so a reader
never finds half of one, and holds every unsettled item and the SETTLED_KEPT
settled last.

A file that cannot be read may hold unsettled items, so it is never written
over, and each read and each change of it raises QueueUnread. One that is
broken, a link or anything else that is no regular file, one over LIMIT
bytes, or one that does not hold what this module writes, is set aside by
the next item added, under a name of its own beside it, and the queue
begins again; where that item cannot be written, it is put back, or is left
under that name, with nothing said of it, where it cannot be put back. One
that may only be out of reach stays in its place, and nothing is added: one
the system cannot read now, and one of a newer version."""

import contextlib
import itertools
import json
import os
import threading
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import asdict, dataclass, fields, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from theophilus.file_types import is_utf8
from theophilus.panel_blocks import MOST_ITEMS, is_number
from theophilus.plain_text import is_line
from theophilus.ports.files import is_output
from theophilus.whole_file import (
    NOT_A_FILE,
    TOO_LARGE,
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)

# The file's name, in the directory it is kept in; the version of its shape
# that this module writes; and each that it reads, with what an item of that
# version does not hold, as it is read.
FILE_NAME = "work_queue.json"
VERSION = 2
_NOT_HELD: Mapping[int, Mapping[str, Any]] = {
    1: {"revision": 1, "answered": None, "answered_by": None}, VERSION: {}}

# The most bytes read of it: several times what every item at its longest
# takes.
LIMIT = 4 * 1024 * 1024

# What a broken file is named once it is set aside: its own name, this, and
# the first number that is free.
_ASIDE = ".broken-"

# The kinds of item, and those that are about a file.
ANSWER = "answer"
REVIEW = "review"
COMMENT = "comment"
KINDS = (ANSWER, REVIEW, COMMENT)
ABOUT_A_FILE = frozenset({REVIEW, COMMENT})

# The most unsettled items: as many as a block of a panel shows. And how many
# settled ones are kept.
MOST_OPEN = MOST_ITEMS
SETTLED_KEPT = 100

# Why the file is not read, each a word the log keeps, beside NOT_A_FILE and
# TOO_LARGE; and those of a file that is broken, and not only out of reach.
CANNOT_READ = "cannot_read"
NOT_A_QUEUE = "not_a_queue"
NEWER_VERSION = "newer_version"
BROKEN = frozenset({NOT_A_FILE, TOO_LARGE, NOT_A_QUEUE})

# Why a change is refused, each a word the log keeps: MOST_OPEN items are
# unsettled; and no unsettled item has the number.
FULL = "full"
NO_ITEM = "no_item"


class QueueUnread(Exception):
    """The file could not be read, and nothing was changed. reason is a
    word above, and the message holds nothing of the file."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class QueueRefused(Exception):
    """A change the queue does not make, with everything as it was. reason
    is a word above."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Asked:
    """What the agent asks: the fields of an item that are the agent's."""
    kind: str
    question: str
    recommendation: str | None = None
    why: str | None = None
    file: str | None = None


@dataclass(frozen=True)
class Item:
    """An item of the queue: its nine fields and its three times, each time
    an aware datetime, as the module's docstring says."""
    id: int
    kind: str
    question: str
    recommendation: str | None
    why: str | None
    file: str | None
    outcome: str | None
    revision: int
    answered_by: str | None
    asked: datetime
    answered: datetime | None
    settled: datetime | None


@dataclass(frozen=True)
class Changed:
    """What a change made: the item it was made to, as it is now; the
    unsettled items it left, in the order asked; and why the file there
    before it was set aside, one of BROKEN, or None when it was not."""
    item: Item
    unsettled: tuple[Item, ...]
    set_aside: str | None = None


@dataclass(frozen=True)
class Answered:
    """What came of answers: taken, for each of them whose number an
    unsettled item has, by that number, whether it was taken for the item,
    or was given on another revision of it; and newly, the numbers of the
    items that had not been answered before."""
    taken: Mapping[int, bool]
    newly: tuple[int, ...]


# An item's times, and all of its members.
TIMES = ("asked", "answered", "settled")
_MEMBERS = frozenset(field.name for field in fields(Item))


class WorkQueue:
    """The work queue, in FILE_NAME in directory. It may be used from any
    thread: changes are made one at a time, so that none is lost."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()

    def unsettled(self) -> tuple[Item, ...]:
        """Return the items that are not settled, in the order asked.
        Raises QueueUnread."""
        return _not_settled(self._read())

    def settled(self, most: int) -> tuple[Item, ...]:
        """Return the items settled last, the last of them first, at most
        most. Raises QueueUnread."""
        return tuple(_by_settling(self._read())[::-1][:most])

    def add(self, asked: Asked, at: datetime) -> Changed:
        """Add an item, asked at at. A broken file is set aside first, and
        put back when the new one cannot be written. Raises QueueRefused,
        FULL, with MOST_OPEN items unsettled; QueueUnread for a file that is
        out of reach; and OSError when the file cannot be written."""
        with self._lock:
            broken = None
            try:
                items = self._read()
            except QueueUnread as unread:
                if unread.reason not in BROKEN:
                    raise
                items, broken = [], unread.reason
            if len(_not_settled(items)) >= MOST_OPEN:
                raise QueueRefused(FULL)
            item = Item(id=1 + max((each.id for each in items), default=0),
                        **asdict(asked), outcome=None, revision=1,
                        answered_by=None, asked=_to_the_second(at),
                        answered=None, settled=None)
            _held_to_the_form(item)
            items = [*items, item]
            if broken is None:
                self._write(items)
            else:
                self._begin_again(items)
        return Changed(item, _not_settled(items), broken)

    def change(self, id: int, asked: Asked) -> Changed:
        """Put asked in place of what the unsettled item whose number is id
        asks: its number, its place and the time it was asked stay, its
        revision is the next, and it has not been answered. Raises
        QueueRefused, NO_ITEM; QueueUnread; and OSError when the file cannot
        be written."""
        with self._lock:
            items = self._read()
            item = _unsettled(items, id)
            item = replace(_unanswered(item), **asdict(asked),
                           revision=item.revision + 1)
            return Changed(item, _not_settled(self._put(items, item)))

    def settle(self, id: int, outcome: str, at: datetime) -> Changed:
        """Settle the unsettled item whose number is id, at at, with
        outcome, what came of it. Raises QueueRefused, NO_ITEM; QueueUnread;
        and OSError when the file cannot be written."""
        with self._lock:
            items = self._read()
            item = replace(_unsettled(items, id), outcome=outcome,
                           settled=_to_the_second(at))
            return Changed(item, _not_settled(self._put(items, item)))

    def answer(self, quoted: Mapping[int, int], message: str,
               at: datetime) -> Answered:
        """Take the user's answers, given at at by the message whose
        conversation ID is message, each to the unsettled item of its number
        and on the revision that quoted has beside it. One given on another
        revision than the item now has leaves the item as it is, and an item
        answered already keeps its first answer's time and message. All are
        written at once, and nothing is where no item is newly answered.
        Raises QueueUnread, and OSError when the file cannot be written."""
        with self._lock:
            items = self._read()
            asked = [item for item in _not_settled(items)
                     if item.id in quoted]
            taken = {item.id: item.revision == quoted[item.id]
                     for item in asked}
            newly = [replace(item, answered_by=message,
                             answered=_to_the_second(at))
                     for item in asked
                     if taken[item.id] and item.answered is None]
            if newly:
                self._put(items, *newly)
        return Answered(taken, tuple(item.id for item in newly))

    def wait_again(self, with_reply: Callable[[Collection[str]],
                                              Collection[str]]
                   ) -> tuple[int, ...]:
        """Have each unsettled item wait again whose answer's message has no
        reply, and return their numbers. with_reply says which have one, of
        the conversation IDs it is given, and is asked only where an
        unsettled item is answered. A message that is still being answered
        has none yet, so this is called before such a one answers an item.
        Nothing is written where no item waits again. Raises QueueUnread,
        OSError when the file cannot be written, and what with_reply does."""
        with self._lock:
            items = self._read()
            answered = [item for item in _not_settled(items)
                        if item.answered_by is not None]
            if not answered:
                return ()
            replied = with_reply({item.answered_by for item in answered})
            waiting = [_unanswered(item) for item in answered
                       if item.answered_by not in replied]
            if waiting:
                self._put(items, *waiting)
        return tuple(item.id for item in waiting)

    def _put(self, items: Sequence[Item], *changed: Item) -> list[Item]:
        """Write items with each of changed in place of the one of its
        number, and return them."""
        for item in changed:
            _held_to_the_form(item)
        now = {item.id: item for item in changed}
        items = [now.get(item.id, item) for item in items]
        self._write(items)
        return items

    def _read(self) -> list[Item]:
        """Return every item the file holds, in the order asked; none when
        it is missing. Raises QueueUnread."""
        try:
            data = json.loads(read_whole(self.path, LIMIT).decode("utf-8"))
        except FileNotFoundError:
            return []
        except NotRead as unread:
            raise QueueUnread(unread.reason) from None
        except OSError:
            raise QueueUnread(CANNOT_READ) from None
        except (ValueError, RecursionError):
            raise QueueUnread(NOT_A_QUEUE) from None
        version = data.get("version") if isinstance(data, dict) else None
        if type(version) is int and version > VERSION:
            raise QueueUnread(NEWER_VERSION)
        try:
            if type(version) is not int or version not in _NOT_HELD or \
                    set(data) != {"version", "items"}:
                raise ValueError("not an object of a version read")
            items = [_item_of(each, _NOT_HELD[version])
                     for each in data["items"]]
            ids = [item.id for item in items]
            if ids != sorted(set(ids)):
                raise ValueError("the items are not in the order asked")
        except (TypeError, ValueError):
            raise QueueUnread(NOT_A_QUEUE) from None
        return items

    def _write(self, items: Sequence[Item]) -> None:
        """Write the file whole, without the settled items past
        SETTLED_KEPT. A change that is in its place is made, and is no
        failure where only its folder could not be flushed after it."""
        gone = {item.id for item in _by_settling(items)[:-SETTLED_KEPT]}
        text = json.dumps(
            {"version": VERSION, "items": [
                _data_of(item) for item in items if item.id not in gone]},
            ensure_ascii=False, indent=2) + "\n"
        with contextlib.suppress(NotFlushed):
            write_whole(self.path, text.encode("utf-8"))

    def _begin_again(self, items: Sequence[Item]) -> None:
        """Write a new file, with the broken one set aside; or put the
        broken one back, when the new one cannot be written, so that the
        next item finds it and says so."""
        aside = self._set_aside()
        try:
            self._write(items)
        except BaseException:
            os.rename(aside, self.path)
            raise

    def _set_aside(self) -> Path:
        """Name what is in the file's place by the first name of _ASIDE's
        that nothing has, and return that path."""
        for number in itertools.count(1):
            aside = self.path.with_name(f"{FILE_NAME}{_ASIDE}{number}")
            if not os.path.lexists(aside):
                os.rename(self.path, aside)
                return aside


def _not_settled(items: Sequence[Item]) -> tuple[Item, ...]:
    """The items that are not settled, in their order."""
    return tuple(item for item in items if item.settled is None)


def _unsettled(items: Sequence[Item], id: int) -> Item:
    """The unsettled item whose number is id. Raises QueueRefused."""
    for item in _not_settled(items):
        if item.id == id:
            return item
    raise QueueRefused(NO_ITEM)


def _unanswered(item: Item) -> Item:
    """item as one that has not been answered."""
    return replace(item, answered=None, answered_by=None)


def _by_settling(items: Sequence[Item]) -> list[Item]:
    """The settled items, in the order they were settled."""
    return sorted((item for item in items if item.settled is not None),
                  key=lambda item: (item.settled, item.id))


def _to_the_second(at: datetime) -> datetime:
    """at, as the file keeps a time."""
    return at.replace(microsecond=0)


def _data_of(item: Item) -> dict[str, Any]:
    """An item as the file holds it."""
    return {**asdict(item), **{
        name: None if (at := getattr(item, name)) is None
        else at.isoformat() for name in TIMES}}


def _item_of(data: Any, not_held: Mapping[str, Any]) -> Item:
    """The item the file holds as data, with not_held, what an item of the
    file's version does not hold. Raises ValueError or TypeError for one that
    is not of the form."""
    if not isinstance(data, dict) or \
            set(data) != _MEMBERS - set(not_held):
        raise ValueError("not an object of an item's members")
    data = {**data, **not_held}
    item = Item(**{**data, **{
        name: None if data[name] is None
        else datetime.fromisoformat(data[name]) for name in TIMES}})
    _held_to_the_form(item)
    return item


def _held_to_the_form(item: Item) -> None:
    """Raise ValueError for an item that is not of the form: what is
    written is held to it as what is read is, so that nothing is ever
    written that would not be read again."""
    times = [getattr(item, name) for name in TIMES]
    if not (is_number(item.id) and is_number(item.revision) and
            item.kind in KINDS and is_line(item.question) and
            all(line is None or is_line(line) for line in
                (item.recommendation, item.why, item.outcome)) and
            (item.file is None and item.kind not in ABOUT_A_FILE or
             is_output(item.file) and is_utf8(item.file)) and
            (item.answered_by is None if item.answered is None
             else _is_id(item.answered_by)) and
            item.asked is not None and
            all(at is None or at.utcoffset() is not None for at in times) and
            (item.outcome is None) == (item.settled is None)):
        raise ValueError("not an item of the form")


def _is_id(value: object) -> bool:
    """Whether value can be a message's conversation ID, as far as the file
    needs it: a string that is not empty and that the file can hold."""
    return isinstance(value, str) and value != "" and is_utf8(value)
