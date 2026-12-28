"""What a panel of the dashboard holds: the record a source gives of it,
the kinds of block it is made of, with their fields and their limits, and
the check that every panel's blocks pass before they are answered, whatever
filled them.

The record is Given: the blocks; how many things in the panel wait for the
user, where its source counts them; and the time that all it gives is of,
where that is not now, as of a reading that was made before. That number is
the source's own and is never worked out from the blocks, since a source may
count 34 things and give ten. That time is the reading's own, said by the
source that knows it, and is never worked out from anything else: a source
that does not know it says none. The kinds of block:

  text       a line of text               text
  list       items                        title, and any of note, detail,
                                          time, until, file, media_type,
                                          bytes, picture, changed, refused
                                          and tone
  questions  what the agent asks the      number, revision, asks, question,
             user, each to be answered    time, and any of suggestion, why,
             in the conversation          file, file_name, media_type,
                                          bytes, picture, changed and
                                          answered
  pairs      pairs of a name and a value  name, and either value or time
  meter      a share of something         label, share, and resets_at where
                                          it starts again by itself
  status     how something stands         tone, text, and any of note and
                                          time, its second line

A block is a JSON object of its kind, under "kind", and its fields; those of
a list and of a block of questions hold items under "items", and a pairs its
pairs under "pairs", each an object of its own fields. A field is one of
eleven things:

  a line      one line of plain text, as theophilus.plain_text has it
  a time      ISO 8601 with its offset, to the nanosecond at the finest, or
              a date alone for a whole day
  a share     a number from 0 to 1
  a tone      one of TONES
  a number    a whole number from 1
  a size      a whole number of bytes, from 0
  a type      the media type of a file, as text/markdown
  a word      lower-case letters, in parts joined by "_", as not_read
  true        that something is so: what is not is left out, never false
  what for    one of ASKS
  a path      the path of a file under the Workspace's outputs/, without
              that folder's name: a line whose parts, joined by "/", are
              none of them empty and none beginning with a dot. It is no
              address: the App makes one of it by its own route, so that
              nothing in a panel leads anywhere else

Of an item of a list and of a question, file is a file that a press on it
opens: the one the item stands for, or the one the question is about; with
media_type, what its bytes were found to be, bytes, its size, and changed,
when it was last changed, all three left out where it is gone or cannot be
opened; and picture is the same file, where that is a picture that is shown
small. Its size and changed are together its version, which tells it from a
file made before it at the same path.

Of an item of a list, refused is why its file does not open, in the word of
whoever found it so, and stands beside file in place of the other four; and
tone is how what the item stands for stands, and is left out where nothing is
to be said of that but what its words say. A question has no refused, since a
press on a question answers it, whether its file opens or not.

Of a question, number is what tells it from the others, and revision what
tells it from itself before it was replaced, by which an answer says what it
was given on; asks is what it asks of the user, and time when it was asked;
answered is that the user has answered it, so that it waits for the agent;
suggestion is the answer the agent suggests, and why its reason; and
file_name is the name of the file it is about, to be shown, which stands
alone where no block takes the file's path. It is there to be read: nothing
in a panel takes an answer, which goes with a message that quotes the
question (theophilus.quotes).

The first block of a panel is the one a glance at it shows. That is a rule
of the order in which a source gives its blocks, which fitted keeps, and no
field says it.

A block holds at most MOST_ITEMS items or pairs, and a panel at most
MOST_BLOCKS blocks. fitted keeps what fits and drops the rest whole: a
block, an item or a pair with one field that does not fit is dropped with
all its fields, so that nothing is shown in part. This module knows nothing
of panels but what they may hold."""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from theophilus.plain_text import is_line

# The kinds of block.
TEXT = "text"
LIST = "list"
QUESTIONS = "questions"
PAIRS = "pairs"
METER = "meter"
STATUS = "status"

# The fields of a list's item, and of a question, that are of a file of the
# Workspace's, which the App opens or draws, or says why it cannot.
OF_A_FILE = frozenset({"file", "media_type", "bytes", "picture", "changed",
                       "refused"})

# How something stands, as a status says it, and as an item of a list may.
GOOD = "good"
WAITING = "waiting"
WRONG = "wrong"
TONES = (GOOD, WAITING, WRONG)

# What a question asks of the user: an answer; to review a file, and approve
# it or send it back; or to comment on one.
TO_ANSWER = "answer"
TO_REVIEW = "review"
TO_COMMENT = "comment"
ASKS = (TO_ANSWER, TO_REVIEW, TO_COMMENT)

# The most items, or pairs, of a block; and the most blocks of a panel.
MOST_ITEMS = 10
MOST_BLOCKS = 6

# A time and a date, in the one form of each that a block holds.
_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?"
                   r"(?:Z|[+-]\d{2}:\d{2})", re.ASCII)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)

# A media type: a type and a subtype, with no parameter.
_MEDIA_TYPE = re.compile(r"[a-z]+/[a-z0-9][a-z0-9.+-]*", re.ASCII)

# A word: lower-case letters, in parts joined by "_".
_WORD = re.compile(r"[a-z]+(?:_[a-z]+)*", re.ASCII)


class NotFilled(Exception):
    """What a panel holds could not be read. reason is a word for why, and
    cause a word for why that is, or None where whoever was read gave none.
    The App is given both in place of the blocks; the message holds nothing
    of what was read."""

    def __init__(self, reason: str, cause: str | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.cause = cause


@dataclass(frozen=True)
class Given:
    """What a source gives for a panel: its blocks, each a JSON object, the
    one a glance shows first; count, how many things in it wait for the
    user, or None where the source says nothing of it; and as_of, the time
    it is of, in the form of a block's time and never a date alone, or None
    for what is of now or of a time that is not known."""
    blocks: Sequence[Mapping[str, Any]]
    count: int | None = None
    as_of: str | None = None


@dataclass(frozen=True)
class Fitted:
    """What fits of what a source gave: the blocks, each with its known
    fields alone; how many blocks, items, pairs, counts and times of the
    whole were dropped; how many things wait for the user, or None; and the
    time it is of, or None."""
    blocks: tuple[dict[str, Any], ...]
    dropped: int
    count: int | None = None
    as_of: str | None = None


def is_time(value: object) -> bool:
    """Whether value is a time with its offset, or a date alone."""
    return is_moment(value) or _is_read(value, _DATE, date.fromisoformat)


def is_moment(value: object) -> bool:
    """Whether value is a time with its offset, and no date alone."""
    return _is_read(value, _TIME, datetime.fromisoformat)


def _is_read(value: object, form: re.Pattern[str],
             read: Callable[[str], object]) -> bool:
    """Whether value is a string of form that read takes."""
    if not isinstance(value, str) or form.fullmatch(value) is None:
        return False
    try:
        read(value)
    except ValueError:
        return False
    return True


def is_share(value: object) -> bool:
    """Whether value is a number from 0 to 1. No comparison holds of what
    is not a number, and an integer of any size can be compared."""
    return isinstance(value, (int, float)) and \
        not isinstance(value, bool) and 0 <= value <= 1


def is_tone(value: object) -> bool:
    """Whether value is one of TONES."""
    return isinstance(value, str) and value in TONES


def is_number(value: object) -> bool:
    """Whether value is a whole number from 1."""
    return type(value) is int and value >= 1


def is_size(value: object) -> bool:
    """Whether value is a whole number from 0."""
    return type(value) is int and value >= 0


def is_media_type(value: object) -> bool:
    """Whether value is a media type, as text/markdown."""
    return is_line(value) and _MEDIA_TYPE.fullmatch(value) is not None


def is_word(value: object) -> bool:
    """Whether value is a word, as not_read."""
    return is_line(value) and _WORD.fullmatch(value) is not None


def is_true(value: object) -> bool:
    """Whether value is true, and nothing that only counts as it."""
    return value is True


def is_asks(value: object) -> bool:
    """Whether value is one of ASKS."""
    return isinstance(value, str) and value in ASKS


def is_path(value: object) -> bool:
    """Whether value is the path of a file under outputs/, without that
    folder's name."""
    return isinstance(value, str) and is_line(value) and \
        not any(not part or part.startswith(".")
                for part in value.split("/"))


@dataclass(frozen=True)
class Kind:
    """One kind of block: the check of each field; the fields it needs; the
    fields of which it holds exactly one; and, for a kind that holds
    several things, each with those fields, the member that holds them."""
    fields: Mapping[str, Callable[[object], bool]]
    needs: frozenset[str]
    one_of: frozenset[str] = frozenset()
    several: str | None = None


KINDS: Mapping[str, Kind] = {
    TEXT: Kind({"text": is_line}, frozenset({"text"})),
    LIST: Kind({"title": is_line, "note": is_line, "detail": is_line,
                "time": is_time, "until": is_time, "file": is_path,
                "media_type": is_media_type, "bytes": is_size,
                "picture": is_path, "changed": is_time, "refused": is_word,
                "tone": is_tone},
               frozenset({"title"}), several="items"),
    QUESTIONS: Kind({"number": is_number, "revision": is_number,
                     "asks": is_asks, "question": is_line,
                     "suggestion": is_line, "why": is_line, "file": is_path,
                     "file_name": is_line, "media_type": is_media_type,
                     "bytes": is_size, "picture": is_path,
                     "changed": is_time, "time": is_time,
                     "answered": is_true},
                    frozenset({"number", "revision", "asks", "question",
                               "time"}), several="items"),
    PAIRS: Kind({"name": is_line, "value": is_line, "time": is_time},
                frozenset({"name"}), frozenset({"value", "time"}),
                several="pairs"),
    METER: Kind({"label": is_line, "share": is_share, "resets_at": is_time},
                frozenset({"label", "share"})),
    STATUS: Kind({"tone": is_tone, "text": is_line, "note": is_line,
                  "time": is_time},
                 frozenset({"tone", "text"})),
}


def fitted(given: object, allowed: Mapping[str, frozenset[str]]) -> Fitted:
    """Check given, a list of blocks, and return those that fit.

    allowed holds the kinds of block taken, each with the fields taken of
    it. Dropped, and counted: a block of another kind, or that is not an
    object of its kind's own members; a block, an item or a pair with a
    field that is not taken, that does not pass its check, or that is
    missing; and every one past the limits. A field that is null is as one
    left out. A block of items or of pairs with none in it says nothing, and
    is left out without being counted. Never raises for what given holds."""
    if not isinstance(given, (list, tuple)):
        return Fitted((), 1)
    kept: list[dict[str, Any]] = []
    dropped = 0
    for block in given:
        fits, lost = _block(block, allowed)
        if fits is not None and len(kept) == MOST_BLOCKS:
            fits, lost = None, 1
        dropped += lost
        if fits is not None:
            kept.append(fits)
    return Fitted(tuple(kept), dropped)


def _block(block: object, allowed: Mapping[str, frozenset[str]]
           ) -> tuple[dict[str, Any] | None, int]:
    """Return a block as it fits, or None, and how many were dropped of
    it."""
    named = block.get("kind") if isinstance(block, Mapping) else None
    if not isinstance(named, str) or named not in KINDS or \
            named not in allowed:
        return None, 1
    kind, taken = KINDS[named], allowed[named]
    rest = {key: value for key, value in block.items() if key != "kind"}
    if kind.several is None:
        fits = _thing(rest, kind, taken)
        return (None, 1) if fits is None else ({"kind": named, **fits}, 0)
    things = rest.get(kind.several)
    if set(rest) != {kind.several} or not isinstance(things, (list, tuple)):
        return None, 1
    fit = [thing for thing in (_thing(each, kind, taken) for each in things)
           if thing is not None][:MOST_ITEMS]
    return ({"kind": named, kind.several: fit} if fit else None,
            len(things) - len(fit))


def _thing(thing: object, kind: Kind,
           taken: frozenset[str]) -> dict[str, Any] | None:
    """Return the fields of a block, an item or a pair of kind, in the
    order of its table, or None when one of them does not fit."""
    if not isinstance(thing, Mapping):
        return None
    held = {key: value for key, value in thing.items() if value is not None}
    if not set(held) <= taken or not kind.needs <= set(held) or \
            (kind.one_of and len(kind.one_of & set(held)) != 1):
        return None
    if not all(kind.fields[key](value) for key, value in held.items()):
        return None
    return {key: held[key] for key in kind.fields if key in held}
