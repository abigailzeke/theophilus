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
that does not know it says none. Beside them, and for the log alone, is how
long it took, where the source was asked before the panel is filled and so is
the one to know. The kinds of block:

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
  schedule   the things of one day, in    number, title, and any of time,
             groups                       until and done

A block is a JSON object of its kind, under "kind", and its fields; those of
a list and of a block of questions hold items under "items", and a pairs its
pairs under "pairs", each an object of its own fields. A schedule holds
groups under "groups", each with its things under "items" and, where it has
one, its title, a line; and it has two members of its own: day, the date it
is of, and total, how many things that day has. Both come with the kind, as
a group's title does, and no definition names them. A field is one of twelve
things:

  a line      one line of plain text, as theophilus.plain_text has it
  a time      ISO 8601 with its offset, to the nanosecond at the finest, or
              a date alone for a whole day
  a date      a date alone, and no time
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

Of a thing of a schedule, number is what tells it from every other of the
block, time is when it begins and until when it ends, and done is that it is
done. Neither time is held to the block's day, since a thing of several days
began on another; nor is total to the things that are there, since it is the
source's own count, and a day may have more than a block holds. Nothing in a
schedule says what is under way, nor which day is today: no clock is read
here, and that is for whoever draws it to say, at the minute it is drawn.

The first block of a panel is the one a glance at it shows. That is a rule
of the order in which a source gives its blocks, which fitted keeps, and no
field says it.

A block holds at most MOST_ITEMS items or pairs, or, of a schedule,
MOST_SCHEDULED things over all its groups; and a panel at most MOST_BLOCKS
blocks. fitted keeps what fits and drops the rest whole: a block, a group, a
thing, an item or a pair with one field that does not fit is dropped with
all it holds, so that none is shown in part. This module knows nothing of
panels but what they may hold."""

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
SCHEDULE = "schedule"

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

# The most items, or pairs, of a block; the most things of a schedule; and the
# most blocks of a panel.
MOST_ITEMS = 10
MOST_SCHEDULED = 50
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
    cause a word for why that is, or None where whoever was read gave none;
    and why is the sentence that it gave for it, or None where it gave none
    that is a line. The App is given all three in place of the blocks; the
    message holds nothing of what was read. took is how long it took to find
    that out, as Given has it."""

    def __init__(self, reason: str, cause: str | None = None,
                 why: object = None, took: float | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.cause = cause
        self.why = why if is_line(why) else None
        self.took = took


@dataclass(frozen=True)
class Given:
    """What a source gives for a panel: its blocks, each a JSON object, the
    one a glance shows first; count, how many things in it wait for the
    user, or None where the source says nothing of it; as_of, the time it is
    of, in the form of a block's time and never a date alone, or None for
    what is of now or of a time that is not known; and took, how many seconds
    it took, or None where the source says nothing of it."""
    blocks: Sequence[Mapping[str, Any]]
    count: int | None = None
    as_of: str | None = None
    took: float | None = None


@dataclass(frozen=True)
class Fitted:
    """What fits of what a source gave: the blocks, each with its known
    fields alone; how many blocks, groups, things, items, pairs, counts and
    times of the whole were dropped, a block or a group with all it holds as
    one; how many things wait for the user, or None; the time it is of, or
    None; and how long it took, as it was given."""
    blocks: tuple[dict[str, Any], ...]
    dropped: int
    count: int | None = None
    as_of: str | None = None
    took: float | None = None


def is_time(value: object) -> bool:
    """Whether value is a time with its offset, or a date alone."""
    return is_moment(value) or is_date(value)


def is_date(value: object) -> bool:
    """Whether value is a date alone."""
    return _is_read(value, _DATE, date.fromisoformat)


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
class Form:
    """What an object may hold: the check of each field; the fields it
    needs; and the fields of which it holds exactly one."""
    fields: Mapping[str, Callable[[object], bool]]
    needs: frozenset[str] = frozenset()
    one_of: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Holder:
    """An object that holds several others: the member that holds them, and
    the form of what it has beside them."""
    holds: str
    beside: Form = Form({})


@dataclass(frozen=True)
class Kind(Form):
    """One kind of block: the form of each thing in it, whose fields are
    those a definition takes; and within, what those things stand in, from
    the block inward: nothing, for a block that is itself the one thing; the
    block, for one that holds its things directly; and the block and then
    each group, for one whose things stand in groups. What a block or a group
    has of its own is said there, and no definition names it. most is how
    many things a block holds at the most, over all its groups; and unlike,
    the fields of which no two of its things have the same: a kind is not
    made with one there that it does not need."""
    within: tuple[Holder, ...] = ()
    most: int = MOST_ITEMS
    unlike: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if others := self.unlike - self.needs:
            raise ValueError(f"no two things are told apart by what they may "
                             f"be without: {', '.join(sorted(others))}")


KINDS: Mapping[str, Kind] = {
    TEXT: Kind({"text": is_line}, frozenset({"text"})),
    LIST: Kind({"title": is_line, "note": is_line, "detail": is_line,
                "time": is_time, "until": is_time, "file": is_path,
                "media_type": is_media_type, "bytes": is_size,
                "picture": is_path, "changed": is_time, "refused": is_word,
                "tone": is_tone},
               frozenset({"title"}), within=(Holder("items"),)),
    QUESTIONS: Kind({"number": is_number, "revision": is_number,
                     "asks": is_asks, "question": is_line,
                     "suggestion": is_line, "why": is_line, "file": is_path,
                     "file_name": is_line, "media_type": is_media_type,
                     "bytes": is_size, "picture": is_path,
                     "changed": is_time, "time": is_time,
                     "answered": is_true},
                    frozenset({"number", "revision", "asks", "question",
                               "time"}), within=(Holder("items"),)),
    PAIRS: Kind({"name": is_line, "value": is_line, "time": is_time},
                frozenset({"name"}), frozenset({"value", "time"}),
                within=(Holder("pairs"),)),
    METER: Kind({"label": is_line, "share": is_share, "resets_at": is_time},
                frozenset({"label", "share"})),
    STATUS: Kind({"tone": is_tone, "text": is_line, "note": is_line,
                  "time": is_time},
                 frozenset({"tone", "text"})),
    SCHEDULE: Kind({"number": is_number, "title": is_line, "time": is_time,
                    "until": is_time, "done": is_true},
                   frozenset({"number", "title"}), within=(
                       Holder("groups", Form({"day": is_date,
                                              "total": is_number},
                                             frozenset({"day", "total"}))),
                       Holder("items", Form({"title": is_line}))),
                   most=MOST_SCHEDULED, unlike=frozenset({"number"})),
}

# What fits of an object, or None, and how many were dropped of it.
_Found = tuple[dict[str, Any] | None, int]


def fitted(given: object, allowed: Mapping[str, frozenset[str]]) -> Fitted:
    """Check given, a list of blocks, and return those that fit.

    allowed holds the kinds of block taken, each with the fields taken of
    it. Dropped, and counted: a block of another kind; a block or a group
    that is not an object of its kind's own members, as one, with all that
    it holds; a block, a thing, an item or a pair with a field that is not
    taken, that does not pass its check, or that is missing; a thing with
    the number of one kept before it; and every one past the limits. A field
    that is null is as one left out. A block or a group with none left in it
    says nothing, and is left out without being counted. Never raises for
    what given holds."""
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


def _block(block: object,
           allowed: Mapping[str, frozenset[str]]) -> _Found:
    """Find what fits of a block."""
    named = block.get("kind") if isinstance(block, Mapping) else None
    if not isinstance(named, str) or named not in KINDS or \
            named not in allowed:
        return None, 1
    kind, taken = KINDS[named], allowed[named]
    kept: list[dict[str, Any]] = []

    def thing(given: object) -> _Found:
        """Find what fits of a thing, after those kept before it."""
        found = _fields(given, kind, taken)
        if found is None or len(kept) == kind.most or \
                any(each[field] == found[field]
                    for field in kind.unlike for each in kept):
            return None, 1
        kept.append(found)
        return found, 0

    fits, lost = _held({key: value for key, value in block.items()
                        if key != "kind"}, kind.within, thing)
    return None if fits is None else {"kind": named, **fits}, lost


def _held(given: object, within: Sequence[Holder],
          thing: Callable[[object], _Found]) -> _Found:
    """Find what fits of an object that is the first of within, whose
    others are each found in the same way by the rest; or, with none, is a
    thing itself, found by thing. One that is not of its form is dropped as
    one, whatever it holds."""
    if not within:
        return thing(given)
    holder, *inner = within
    several = given.get(holder.holds) if isinstance(given, Mapping) else None
    if not isinstance(several, (list, tuple)):
        return None, 1
    beside = _fields({key: value for key, value in given.items()
                      if key != holder.holds},
                     holder.beside, frozenset(holder.beside.fields))
    if beside is None:
        return None, 1
    found = [_held(each, inner, thing) for each in several]
    fit = [fits for fits, _ in found if fits is not None]
    return ({**beside, holder.holds: fit} if fit else None,
            sum(lost for _, lost in found))


def _fields(given: object, form: Form,
            taken: frozenset[str]) -> dict[str, Any] | None:
    """Return the fields of an object of form, each one of taken, in the
    order of its table, or None when one of them does not fit."""
    if not isinstance(given, Mapping):
        return None
    held = {key: value for key, value in given.items() if value is not None}
    if not set(held) <= taken or not form.needs <= set(held) or \
            (form.one_of and len(form.one_of & set(held)) != 1):
        return None
    if not all(form.fields[key](value) for key, value in held.items()):
        return None
    return {key: held[key] for key in form.fields if key in held}
