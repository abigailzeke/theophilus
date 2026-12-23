"""The work queue: what the agent asks the user to answer, to review or to
comment on, in a pile the user takes from when it suits, and the file it is
kept in.

An item has eight fields and four times. The fields:

  id              its number, one more than the highest there is
  kind            one of KINDS: a question to answer, or a file to review
                  or to comment on
  question        what is asked, one line
  recommendation  the answer the agent recommends, in one line, or None
  why             why the agent recommends it, in one line, or None
  file            the file it is about, by its path under OUTPUTS, or None
                  for a question about none
  answer          the user's answer, in one line or several, or None
  outcome         what came of it, in one line, once it is settled

The times are asked, answered, sent and settled, each None until it
happens, but the first. How an item stands is not kept: state tells it by
the times it has. An item with no settled time is unsettled, and at most
MOST_OPEN are. An answer is the user's words, and never a permission:
nothing that decides a permission reads the queue.

The file is FILE_NAME in the directory it is given, the Settings file's.
It is JSON, {"version": 1, "items": [...]}, each item an object of its
fields and its times, in the order they were asked. It holds the user's
words and is not encrypted: it is readable by its owner only, as the
settings are. It is written whole and atomically (theophilus.whole_file),
so a reader never finds half of one, and holds every unsettled item and the
SETTLED_KEPT settled last.

A file that cannot be read may hold the user's words, so it is never
written over, and each read and each change of it raises QueueUnread. One
that is broken, a link or anything else that is no regular file, one over
LIMIT bytes, or one that does not hold what this module writes, is set
aside by the next item added, under a name of its own beside it, and the
queue begins again. One that may only be out of reach stays in its place,
and nothing is added: one the system cannot read now, and one of a newer
version."""

import contextlib
import itertools
import json
import os
import threading
from collections.abc import Sequence
from dataclasses import asdict, dataclass, fields, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from theophilus.file_types import is_utf8
from theophilus.panel_blocks import MOST_ITEMS, is_line
from theophilus.ports.files import is_output
from theophilus.whole_file import (
    NOT_A_FILE,
    TOO_LARGE,
    NotFlushed,
    NotRead,
    read_whole,
    write_whole,
)

# The file's name, in the directory it is kept in, and the version of its
# shape that this module reads and writes.
FILE_NAME = "work_queue.json"
VERSION = 1

# The most bytes read of it: several times what every item at its longest
# takes, but for the answers.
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

# How an item stands, as its times tell it.
OPEN = "open"
ANSWERED = "answered"
WITH_THE_AGENT = "with the agent"
SETTLED = "settled"

# The most unsettled items: as many as a panel's list shows. And how many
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
# unsettled; no unsettled item has the number; and the user has answered it.
FULL = "full"
NO_ITEM = "no_item"
HAS_ANSWER = "has_answer"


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
    """An item of the queue: its eight fields and its four times, each time
    an aware datetime, as the module's docstring says."""
    id: int
    kind: str
    question: str
    recommendation: str | None
    why: str | None
    file: str | None
    answer: str | None
    outcome: str | None
    asked: datetime
    answered: datetime | None
    sent: datetime | None
    settled: datetime | None

    @property
    def state(self) -> str:
        """How the item stands, by the times it has."""
        if self.settled is not None:
            return SETTLED
        if self.sent is not None:
            return WITH_THE_AGENT
        return OPEN if self.answered is None else ANSWERED


@dataclass(frozen=True)
class Changed:
    """What a change made: the item it was made to, as it is now; the
    unsettled items it left, in the order asked; and why the file there
    before it was set aside, one of BROKEN, or None when it was not."""
    item: Item
    unsettled: tuple[Item, ...]
    set_aside: str | None = None


# An item's times, and all of its members.
TIMES = ("asked", "answered", "sent", "settled")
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
        """Add an item, asked at at. A broken file is set aside first.
        Raises QueueRefused, FULL, with MOST_OPEN items unsettled;
        QueueUnread for a file that is out of reach; and OSError when the
        file cannot be written."""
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
                        **asdict(asked), answer=None, outcome=None,
                        asked=_to_the_second(at), answered=None, sent=None,
                        settled=None)
            _held_to_the_form(item)
            if broken is not None:
                self._set_aside()
            items = [*items, item]
            self._write(items)
        return Changed(item, _not_settled(items), broken)

    def change(self, id: int, asked: Asked) -> Changed:
        """Put asked in place of what the unsettled item whose number is id
        asks: its number, its place and the time it was asked stay. Raises
        QueueRefused, NO_ITEM, or HAS_ANSWER for one the user has answered;
        QueueUnread; and OSError when the file cannot be written."""
        with self._lock:
            items = self._read()
            item = _unsettled(items, id)
            if item.answered is not None:
                raise QueueRefused(HAS_ANSWER)
            return self._put(items, replace(item, **asdict(asked)))

    def settle(self, id: int, outcome: str, at: datetime) -> Changed:
        """Settle the unsettled item whose number is id, at at, answered or
        not, with outcome, what came of it. Raises QueueRefused, NO_ITEM;
        QueueUnread; and OSError when the file cannot be written."""
        with self._lock:
            items = self._read()
            return self._put(items, replace(
                _unsettled(items, id), outcome=outcome,
                settled=_to_the_second(at)))

    def _put(self, items: Sequence[Item], item: Item) -> Changed:
        """Write items with item in place of the one of its number."""
        _held_to_the_form(item)
        items = [item if each.id == item.id else each for each in items]
        self._write(items)
        return Changed(item, _not_settled(items))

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
            if type(version) is not int or version != VERSION or \
                    set(data) != {"version", "items"}:
                raise ValueError("not an object of this version")
            items = [_item_of(each) for each in data["items"]]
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

    def _set_aside(self) -> None:
        """Name what is in the file's place by the first name of _ASIDE's
        that nothing has."""
        for number in itertools.count(1):
            aside = self.path.with_name(f"{FILE_NAME}{_ASIDE}{number}")
            if not os.path.lexists(aside):
                os.rename(self.path, aside)
                return


def _not_settled(items: Sequence[Item]) -> tuple[Item, ...]:
    """The items that are not settled, in their order."""
    return tuple(item for item in items if item.settled is None)


def _unsettled(items: Sequence[Item], id: int) -> Item:
    """The unsettled item whose number is id. Raises QueueRefused."""
    for item in _not_settled(items):
        if item.id == id:
            return item
    raise QueueRefused(NO_ITEM)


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


def _item_of(data: Any) -> Item:
    """The item the file holds as data. Raises ValueError or TypeError for
    one that is not of the form."""
    if not isinstance(data, dict) or set(data) != _MEMBERS:
        raise ValueError("not an object of an item's members")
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
    if not (type(item.id) is int and item.id >= 1 and
            item.kind in KINDS and is_line(item.question) and
            all(line is None or is_line(line) for line in
                (item.recommendation, item.why, item.outcome)) and
            (item.file is None and item.kind not in ABOUT_A_FILE or
             is_output(item.file) and is_utf8(item.file)) and
            (item.answer is None or isinstance(item.answer, str) and
             item.answer.strip() and is_utf8(item.answer)) and
            item.asked is not None and
            all(at is None or at.utcoffset() is not None for at in times) and
            (item.answer is None) == (item.answered is None) and
            (item.sent is None or item.answered is not None) and
            (item.outcome is None) == (item.settled is None)):
        raise ValueError("not an item of the form")
