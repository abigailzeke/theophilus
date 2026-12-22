"""retrieve: what the agent looks up in the memory in the middle of a
session, when its starting context is not enough, and the tool's own
description and schema, which the host gives the model. It only reads:
nothing here writes, queues a task or calls a model.

One key is given, and gives one list of rows, coarse before fine:

  entity  the entity with its
          profile, its relation-
          ships as index lines,
          then its events, newest
          first
  date    a day: its summary, its
          events, then its
          episodes of no event
          a month: its summary, its
          own rows, then its weeks
          a year: its summary, its
          own rows, then its months
          (a week is opened with of:
          its own rows, then its
          days)
  words   the entities, relation-
          ships, events and
          episodes that hold any
          of the words
  of      a row given earlier, one
          level finer

A name is matched by its key, exactly, never stemmed. Each row of the
record is given as it was recorded, and a replaced episode or event never
is: an episode belongs to the live event at the end of its event's
replacements. A day, a week, a month and a year are rows too, whether or
not a summary is written for them, each named by its date, so that each
can be opened. An event or an episode is given with the one period it
belongs to, the finest that contains its range: a row of a week, a month
or a year is that period's own, given after its summary and before its
days, weeks or months, and with no finer period. An episode opens to the
message it was said in, as one row: its time, its sender by name and its
text, then a line for each of its attachments, as record.py lists them,
with the tag of an attachment broken in the text, so that no words of a
message can pass for one. Nothing is finer than a message.

A call gives at most limit rows of its list, from its start, or after the
row that before names: a more row, or by entity, date or of an ordinary
row of an earlier page. When more rows remain than fit, the page holds one
row fewer and ends with a more row (cursors.py); a page with no more row
ends the list. A list by entity, date or of is in an order of keys its rows
hold themselves, section by section: the row the list is of, then
relationships by id, then events, then episodes, each by the start of its
range, then by its end and its id, an entity's events newest first, then
periods by their first day, then an opened episode's message. A more row
goes on from its place in that order, whatever has become of the row that
marked it.

By words, each source is ranked by its own index, since the ranks of two
indexes do not compare. A page is shared among the sources one row to
each in turn, entities first, until it is full or every source is spent,
so that no source crowds out the others and no room is left while one has
more; the page then gives its rows source by source, each in its rank:

  sources   entities 1, relationships 0,
            events 9, episodes 9
  limit 6   [e1] [v1 v2] [p1 p2]
            and a more row

Every argument is checked before the memory is read. A refusal is a
TypeError or a ValueError worded for the model that sent it, and an ID
that no row has is NotFoundError. Runs inside a unit the caller opened,
which reads."""

import re
from datetime import date as Date
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

from ..errors import NotFoundError
from ..interface import Row
from ..prompts import break_structure
from ..store.port import Entity, Event, Owner, Summary, Unit
from . import cursors
from .names import name_key
from .periods import KINDS as PERIODS
from .periods import Period, kept_under, lineage
from .record import (
    ATTACHMENT,
    attachment_tags,
    current_event,
    index_entry,
    name_of,
    parties,
    profile_text,
    relationship_entry,
)
from .text import day_in_words, month_in_words, range_in_words
from .times import is_moment
from .words import words as words_of

# The most rows one call gives, and the fewest: a page that leaves rows
# unread holds at least one row and its more row.
LIMIT = 30
LEAST = 2

# The longest words a call may search for, in characters.
WORDS_LENGTH = 1_000

# The rows of the record, in the order words gives its sources, and the
# message an episode opens to, which no other key gives.
RECORDS = ("entity", "relationship", "event", "episode")
MESSAGE = "message"
KINDS = RECORDS + (MESSAGE,) + PERIODS
KEYS = cursors.KEYS

# A period's number is its first day as YYYYMMDD, a month's as YYYYMM, and
# a year's as YYYY.
_DIGITS = {"day": 8, "week": 8, "month": 6, "year": 4}
_FORMS = {"day": "YYYYMMDD", "week": "YYYYMMDD, the date of its Monday",
          "month": "YYYYMM", "year": "YYYY"}

# The most digits of a row's number: every id the record holds has fewer.
_NUMBER_DIGITS = 20

_ID = re.compile(r"([a-z]+):([0-9]+)", re.ASCII)
_DATE = re.compile(r"([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?", re.ASCII)

_NOT_AN_ID = ("which is not an ID; an ID is a kind and a number, such as "
              "event:12 or day:20261207")

# The sections of a list, in the order every list gives them. A row's
# place in its list is its section and then its own key there.
_ITSELF, _PAIRS, _EVENTS, _EPISODES, _PERIODS, _MESSAGES = range(6)

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_MICROSECOND = timedelta(microseconds=1)


class Ref(NamedTuple):
    """A row of the record before it is read: its kind and its id, and for
    a relationship whether its profile comes with its index line."""
    kind: str
    number: int
    whole: bool = True

    @property
    def id(self) -> str:
        return f"{self.kind}:{self.number}"


class Request(NamedTuple):
    """A call's arguments, checked. key is the one key given, and value
    its value as the list needs it: a name, a Period, the words, or the
    row to open. arguments is the value as text, the same for any two
    calls that give the same list. after is the ordinary row given as
    before, to go on after; from a more row, place, by entity, date or of,
    the place in the list to go on after, or given, by words, the ids of
    the rows given so far, by source."""
    key: str
    value: object
    arguments: str
    after: "Ref | Period | None"
    given: tuple[frozenset[int], ...] | None
    place: tuple[int, ...] | None
    limit: int


# The arguments.


def checked(entity, date, words, of, before, limit) -> Request:
    """The arguments as a Request, or the reason they are refused, worded
    so that the model that sent them can act on it: a TypeError for a
    value of another type, and a ValueError for the rest. Nothing here
    reads the memory."""
    given = {"entity": entity, "date": date, "words": words, "of": of,
             "before": before}
    for name, value in given.items():
        if value is not None:
            _check_text(name, value)
    if not isinstance(limit, int) or isinstance(limit, bool):
        raise TypeError(f"limit is a whole number of rows, from {LEAST} to "
                        f"{LIMIT}")
    if not LEAST <= limit <= LIMIT:
        raise ValueError(f"limit must be a number of rows from {LEAST} to "
                         f"{LIMIT}")
    keys = [key for key in KEYS if given[key] is not None]
    if len(keys) != 1:
        raise ValueError(_not_one_key(keys, before))
    [key] = keys
    if key == "entity":
        value = _name(entity)
        arguments = name_key(value)
    elif key == "date":
        value = _period_of_date(date)
        arguments = value.id
    elif key == "words":
        value = _words(words)
        # Any order of the same words gives the same list.
        arguments = "\x00".join(sorted(value))
    else:
        value = parse_id(of, "of")
        arguments = value.id
    after, found, place = None, None, None
    if before is not None:
        if before.startswith(f"{cursors.KIND}:"):
            found, place = _stopped(cursors.read(before, key, arguments),
                                    key)
        else:
            after = parse_id(before, "before")
            if key == "words":
                raise ValueError(f"before is {after.id}, a row and not a "
                                 "more row; by words, give as before the "
                                 "ID of the more row that ended the "
                                 "earlier call, with the same words")
    return Request(key, value, arguments, after, found, place, limit)


def parse_id(text: str, name: str) -> "Ref | Period":
    """The row an ID names, or a ValueError that says why it is not one,
    naming the argument it was given as. Whether a row of the record has
    the ID is the memory's to say; every period exists."""
    match = _ID.fullmatch(text)
    if match and match[1] == cursors.KIND:
        raise ValueError(f"{name} is the ID of a more row, which opens "
                         "nothing; give it as before, with the same "
                         "arguments as the call that returned it")
    if not match or len(match[2]) > _NUMBER_DIGITS:
        raise ValueError(f"{name} is {_shown(text)}, {_NOT_AN_ID}")
    kind, digits = match.groups()
    if kind not in KINDS:
        raise ValueError(f"{name} is {text}, and {kind} is not a kind of "
                         "row; the kinds are entity, relationship, event, "
                         "episode, message, day, week, month and year")
    if kind in RECORDS or kind == MESSAGE:
        return Ref(kind, int(digits))
    if len(digits) != _DIGITS[kind]:
        raise ValueError(f"{name} is {text}; the ID of a {kind} is "
                         f"{kind}:{_FORMS[kind]}")
    try:
        start = Date(int(digits[:4]), int(digits[4:6] or 1),
                     int(digits[6:8] or 1))
    except ValueError:
        raise ValueError(f"{name} is {text}, a {kind} that does not "
                         "exist") from None
    if kind == "week" and start.weekday():
        raise ValueError(f"{name} is {text}, and {day_in_words(start)} is "
                         "not a Monday; the ID of a week names its Monday")
    return Period(kind, start)


def _check_text(name, value):
    if not isinstance(value, str):
        raise TypeError(f"{name} is a string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(f"{name} holds half of a UTF-16 surrogate pair, "
                         "which is not text") from None


def _not_one_key(keys, before):
    if keys:
        return (f"{' and '.join(keys)} were given together; give exactly "
                "one of entity, date, words and of")
    if before is not None:
        return ("before was given alone; give it with the same entity, "
                "date, words or of as the earlier call that returned it")
    return "give exactly one of entity, date, words and of"


def _shown(text):
    """A value as a reason quotes it, cut short."""
    return repr(text if len(text) <= 40 else text[:40] + "…")


def _name(text):
    try:
        name_key(text)
    except ValueError:
        raise ValueError("entity is a name, and must hold more than white "
                         "space") from None
    return text


def _period_of_date(text):
    match = _DATE.fullmatch(text)
    if not match:
        raise ValueError(f"date is {_shown(text)}; a date is a day, "
                         "YYYY-MM-DD, a month, YYYY-MM, or a year, YYYY")
    year, month, day = match.groups()
    try:
        start = Date(int(year), int(month or 1), int(day or 1))
    except ValueError:
        raise ValueError(f"date is {text}, which is not a date that "
                         "exists") from None
    return Period("day" if day else "month" if month else "year", start)


def _words(text):
    if len(text) > WORDS_LENGTH:
        raise ValueError(f"words is {len(text):,} characters long, and may "
                         f"be at most {WORDS_LENGTH:,}; give a few "
                         "distinctive words")
    found = words_of(text)
    if not found:
        raise ValueError("words holds no word to search for; give one or "
                         "more words of letters or digits")
    return found


def _stopped(cursor, key):
    """Where a more row's page stopped: the rows given so far, by words, or
    the place in the list to go on after, by entity, date or of."""
    if key == "words":
        if cursor.given is None or len(cursor.given) != len(RECORDS):
            raise ValueError(cursors.UNREAD)
        return cursor.given, None
    return None, cursor.place


# The list of a key.


def retrieve(unit: Unit, request: Request) -> list[Row]:
    """The rows of one call: the key's list from its start, after the place
    where a more row says the earlier page stopped, or after the ordinary
    row given as before. When the rest fits in the limit it is given whole;
    otherwise the page is one row fewer, and ends with a more row."""
    memory = _Memory(unit)
    if request.key == "words":
        return _by_words(memory, request)
    listed = _listed(memory, request)
    if request.place is not None:
        rest = [(place, item) for place, item in listed
                if place > request.place]
    elif request.after is not None:
        rest = listed[_after(memory, request,
                             [item for _, item in listed]):]
    else:
        rest = listed
    if len(rest) <= request.limit:
        return [memory.row(item) for _, item in rest]
    page = rest[:request.limit - 1]
    return [memory.row(item) for _, item in page] + [cursors.row(
        request.key, request.arguments, place=page[-1][0])]


def resolve(unit: Unit, name: str) -> Entity | None:
    """The entity a name is, by its key: the entity whose name has the
    key, or else the one entity that has it as another name; None when no
    entity has it. Never through the stemmed index. A name that is another
    name of several entities, and of none's own, is refused, naming
    each."""
    key = name_key(name)
    found = unit.entity_by_key(key)
    if found is not None:
        return found
    holders = [entity for entity in unit.entities()
               if key in {_key(other) for other in entity.other_names}]
    if len(holders) > 1:
        listed = "; ".join(f"entity:{entity.id}, {name_of(entity)}"
                           for entity in holders)
        raise ValueError(f"{_shown(name)} is another name of "
                         f"{len(holders)} entities: {listed}; retrieve one "
                         "of them by its full name")
    return holders[0] if holders else None


def _key(name):
    try:
        return name_key(name)
    except (TypeError, ValueError):
        return None


def _listed(memory, request):
    """The key's list, each row with its place: by entity, date or of."""
    if request.key == "entity":
        entity = resolve(memory.unit, request.value)
        if entity is None:
            return []
        pairs = [((_PAIRS, pair.id), Ref("relationship", pair.id,
                                         whole=False))
                 for pair in sorted(memory.unit.relationships(),
                                    key=lambda pair: pair.id)
                 if entity.id in (pair.first, pair.second)]
        return ([((_ITSELF,), Ref("entity", entity.id))] + pairs
                + memory.events(Owner("entity", entity.id)))
    if request.key == "date":
        period = request.value
        summarised = [((_ITSELF,), period)] \
            if _current(memory.summary(period)) else []
        return summarised + _finer(memory, period)
    return _opened(memory, request.value)


def _opened(memory, item):
    """The rows one level finer than a row given earlier. A relationship,
    which by entity comes as its index line alone, opens to its whole
    profile, then its events. An episode opens to the message it was said
    in, and nothing is finer than a message."""
    _check_exists(memory.unit, item, "of")
    if item.kind == MESSAGE:
        raise ValueError(f"of is {item.id}, a message, and nothing is finer "
                         "than a message")
    if item.kind == "relationship":
        return [((_ITSELF,), item)] + _finer(memory, item)
    return _finer(memory, item)


def _finer(memory, item):
    if isinstance(item, Ref):
        if item.kind in ("entity", "relationship"):
            return memory.events(Owner(item.kind, item.number))
        if item.kind == "episode":
            return memory.message_of_episode(item.number)
        return memory.episodes_of_event(item.number)
    return memory.own(item) + [
        ((_PERIODS, child.start.toordinal()), child)
        for child in item.children() if memory.holds(child)]


def _after(memory, request, listed):
    """The place in listed after the row where the earlier page stopped,
    or the reason that row is no longer, or never was, a row of this
    retrieval."""
    last = request.after
    ids = [item.id for item in listed]
    if last.id in ids:
        return ids.index(last.id) + 1
    _check_exists(memory.unit, last, "before")
    raise ValueError(f"before is {last.id}, which is not a row of this "
                     "retrieval; give the ID of the more row of an earlier "
                     f"call with the same {request.key}")


def _check_exists(unit, item, name):
    """Raises NotFoundError for a row of the record that does not exist,
    and refuses a replaced one, naming the row that stands for it now.
    Every period exists."""
    if isinstance(item, Period):
        return
    if item.kind == "entity":
        found = unit.entities([item.number]) or None
    elif item.kind == "relationship":
        found = unit.relationship(item.number)
    elif item.kind == "event":
        found = unit.event(item.number)
    elif item.kind == "episode":
        found = unit.episode(item.number)
    else:
        found = unit.messages([item.number]) or None
    if found is None:
        raise NotFoundError(f"no {item.kind} has the ID {item.id}")
    if item.kind not in ("event", "episode") or found.replaced_by is None:
        return
    if item.kind == "event":
        current = Ref("event", current_event(unit, item.number).id)
    else:
        current = Ref("episode", _current_episode(unit, found).id)
    if name == "of":
        raise ValueError(f"of is {item.id}, which has been superseded by "
                         f"{current.id}; open {current.id} instead")
    raise ValueError(f"before is {item.id}, which has been superseded by "
                     f"{current.id} since the earlier call; retrieve again "
                     "without before")


def _current_episode(unit, episode):
    """The live episode at the end of an episode's replacements."""
    while episode.replaced_by is not None:
        episode = unit.episode(episode.replaced_by)
    return episode


# Words.


def _by_words(memory, request):
    """A page of the rows that hold any of the words: the best of each
    source that no earlier page of the same words gave, so that a row
    written between two calls, or ranks that move, neither leave a row out
    nor give one twice."""
    sources = [memory.ranked(kind, request.value) for kind in RECORDS]
    given = request.given or (frozenset(),) * len(RECORDS)
    rest = [[ref for ref in ranked if ref.number not in done]
            for ranked, done in zip(sources, given)]
    if sum(map(len, rest)) <= request.limit:
        return [memory.row(ref) for ranked in rest for ref in ranked]
    page = _page(rest, request.limit - 1)
    taken = tuple(done | {ref.number for ref in page if ref.kind == kind}
                  for done, kind in zip(given, RECORDS))
    return [memory.row(ref) for ref in page] + [cursors.row(
        request.key, request.arguments, given=taken)]


def shares(sizes: list[int], room: int) -> list[int]:
    """How many rows each source gives to a page of room rows, the sources
    holding sizes rows: one to each in turn, the first source first, until
    the page is full or every source is spent."""
    counts = [0] * len(sizes)
    while room:
        gave = False
        for source, size in enumerate(sizes):
            if room and counts[source] < size:
                counts[source] += 1
                room -= 1
                gave = True
        if not gave:
            break
    return counts


def _page(sources, room):
    """One page of at most room rows from the start of the ranked sources,
    given source by source."""
    counts = shares([len(ranked) for ranked in sources], room)
    return [ref for ranked, count in zip(sources, counts)
            for ref in ranked[:count]]


# The memory as a retrieval reads it.


class _Memory:
    """The unit of one retrieval, with what it reads more than once: the
    parties, the hour a day starts, the summaries of the periods it has
    asked for, and the periods that hold a row."""

    def __init__(self, unit):
        self.unit = unit
        self._parties = None
        self._hour = None
        self._summaries: dict[Period, Summary | None] = {}
        self._held = None

    def summary(self, period: Period) -> Summary | None:
        """A period's summary, written or not, current or not, or None:
        read once, by the one day it is kept under, so that a retrieval
        reads the summaries of the periods it gives and no others."""
        if period not in self._summaries:
            found = self.unit.summaries(period.kind, period.first_day,
                                        period.first_day)
            self._summaries[period] = found[0] if found else None
        return self._summaries[period]

    def held(self, period: Period) -> list:
        """The periods, as the store names them, whose rows belong to a
        period: its own, when a row is its own, and each finer period
        under it that a row belongs to. Read once."""
        if self._held is None:
            self._held = {}
            for kind, first_day in sorted(self.unit.held_periods()):
                own = kept_under(kind, first_day)
                for above in lineage(own):
                    self._held.setdefault(above, []).append(own.key)
        return self._held.get(period, [])

    def holds(self, period: Period) -> bool:
        """Whether a period is listed: it has a summary, written or not,
        current or not, or a row belongs to it."""
        return self.summary(period) is not None or bool(self.held(period))

    def counts(self, period: Period) -> tuple[int, int]:
        """A period's live events, and its live episodes of no event: its
        own, and those of every finer period under it."""
        rows = self.unit.period_rows(self.held(period))
        events = sum(isinstance(row, Event) for row in rows)
        return events, len(rows) - events

    def own(self, period: Period) -> list:
        """The rows of a period's own, which belong to it and to no finer
        period: its live events, then its live episodes of no event, each
        in the order they happened, with its place."""
        rows = self.unit.period_rows([period.key])
        return (_happened(_EVENTS, "event", (
            row for row in rows if isinstance(row, Event)))
            + _happened(_EPISODES, "episode", (
                row for row in rows if not isinstance(row, Event))))

    def events(self, owner: Owner) -> list:
        """The live events that changed an owner's profile, newest first,
        each with its place."""
        return _happened(_EVENTS, "event", (
            event for event in self.unit.events_changing(owner)
            if event.replaced_by is None), newest_first=True)

    def episodes_of_event(self, id: int) -> list:
        """The live episodes of an event and of every event it replaced,
        in the order they happened, each with its place: an episode that
        joined a replaced event belongs to the event that replaced it."""
        line, event = [id], self.unit.event(id)
        while event is not None and event.replaces is not None:
            line.append(event.replaces)
            event = self.unit.event(event.replaces)
        return _happened(_EPISODES, "episode",
                         self.unit.episodes_of_events(line))

    def message_of_episode(self, id: int) -> list:
        """The message an episode was said in, with its place."""
        message = self.unit.episode(id).message
        return [((_MESSAGES, message), Ref(MESSAGE, message))]

    def named(self):
        """The parties, read once."""
        if self._parties is None:
            self._parties = parties(self.unit)
        return self._parties

    def hour(self) -> int:
        """The hour a day starts, read once."""
        if self._hour is None:
            self._hour = self.unit.settings().day_start_hour
        return self._hour

    def ranked(self, kind: str, words: tuple[str, ...]) -> list[Ref]:
        """The rows of one source that hold any of the words, best first by
        its own index, a tie by id."""
        return [Ref(kind, match.id) for match in sorted(
            self.unit.search(kind, words),
            key=lambda match: (match.rank, match.id))]

    def row(self, item) -> Row:
        if isinstance(item, Period):
            return self._period_row(item)
        if item.kind == "entity":
            [entity] = self.unit.entities([item.number])
            return Row(item.id, item.kind, None,
                       f"{index_entry(entity, self.named())}\n\n"
                       f"{profile_text(entity.profile)}")
        if item.kind == MESSAGE:
            [message] = self.unit.messages([item.number])
            words = break_structure(message.text, (ATTACHMENT,),
                                    laid_out=True)
            return Row(item.id, item.kind, message.time, "\n".join(
                [f"{self.named().sender(message.sender)}: {words}",
                 *attachment_tags(message)]))
        if item.kind == "relationship":
            pair = self.unit.relationship(item.number)
            names = {entity.id: name_of(entity) for entity in
                     self.unit.entities([pair.first, pair.second])}
            text = relationship_entry(pair, names)
            if item.whole:
                text += f"\n\n{profile_text(pair.profile)}"
            return Row(item.id, item.kind, None, text)
        if item.kind == "event":
            event = self.unit.event(item.number)
            return _ranged(item, event, event.text, self.hour())
        episode = self.unit.episode(item.number)
        return _ranged(item, episode, episode.sentence, self.hour())

    def _period_row(self, period):
        """A period as a row: its heading and its current summary, with a
        week's live patterns, a line each, read from their own rows; or,
        with none that can be given, a line that says so and how much the
        period holds."""
        heading = _heading(period)
        summary = self.summary(period)
        if _current(summary):
            text = f"{heading}\n\n{summary.text}"
            if period.kind == "week":
                found = self.unit.patterns([period.first_day])
                if found:
                    text += "\n\nPatterns:\n" + "\n".join(
                        f"- {pattern.text}" for pattern in found)
            return Row(period.id, period.kind, None, text)
        written = summary is not None and bool(summary.text.strip())
        status = "its summary is out of date" if written else \
            "no summary yet"
        return Row(period.id, period.kind, None,
                   f"{heading}: {status}; {_held(*self.counts(period))}.")


def _happened(section, kind, rows, newest_first=False):
    """Events or episodes as Refs, each with its place in a section of a
    list, in the order they happened, or newest first: by the start of
    each one's range, then by its end, each in microseconds from 1970,
    then by id."""
    sign = -1 if newest_first else 1
    return sorted(((section, sign * _microseconds(row.start),
                    sign * _microseconds(row.end), sign * row.id),
                   Ref(kind, row.id)) for row in rows)


def _microseconds(moment: datetime) -> int:
    """An instant as a whole number, in microseconds from 1970."""
    return (moment - _EPOCH) // _MICROSECOND


def _current(summary):
    """Whether a summary can be given: written, and not out of date."""
    return summary is not None and bool(summary.text.strip()) and \
        not summary.stale


def _heading(period):
    first, last = period.span()
    if period.kind == "day":
        return day_in_words(first)
    weeks = f"{day_in_words(first)} to {day_in_words(last)}"
    if period.kind == "week":
        return f"The week from {weeks}"
    if period.kind == "month":
        return (f"{month_in_words(period.start.year, period.start.month)}, "
                f"the weeks from {weeks}")
    return f"{period.start.year}, the weeks from {weeks}"


def _held(events, episodes):
    if not events and not episodes:
        return "nothing is recorded"
    held = []
    if events:
        held.append("1 event" if events == 1 else f"{events} events")
    if episodes:
        held.append("1 episode that belongs to no event" if episodes == 1
                    else f"{episodes} episodes that belong to no event")
    verb = "is" if events + episodes == 1 else "are"
    return f"{' and '.join(held)} {verb} recorded"


def _ranged(ref, row, text: str, hour: int) -> Row:
    """An event or an episode as a row. A moment is the row's time; any
    other range is no instant, so the row has none, and its text begins
    with its range in words."""
    if is_moment(row.start, row.end):
        return Row(ref.id, ref.kind, row.start, text)
    return Row(ref.id, ref.kind, None,
               f"({range_in_words(row.start, row.end, hour)}) {text}")


# The tool's own words: what the host gives the model as the description
# and the arguments of its one tool of the memory, written for a model that
# has only its starting context and this tool.

DESCRIPTION = """\
Reads more of the memory than this session started with. Give exactly one \
of entity, date, words or of. A call returns at most 30 rows, coarse before \
fine, each with its ID: read the coarse rows first, and open a row with of \
only when they are not enough. A result with no rows means nothing is listed \
under that key.

- entity: a name, or another name, from the entity index, matched whole, as \
the index writes it, without its number in brackets: its profile, its \
relationships, then its events, newest first.
- date: a day, YYYY-MM-DD: its summary, its events, then its episodes of no \
event. A month, YYYY-MM: its summary, its own rows, then the \
weeks that start in it. A year, YYYY: its summary, its own rows, then its \
months.
- words: a few distinctive words: the profiles, then the events, then the \
episodes that hold any of them, best first.
- of: the ID of a row returned earlier, opened one level finer: an \
entity's events, a relationship's profile and its events, an event's \
episodes, an episode's message, a year's, a month's or a week's own rows, \
then its months, weeks or days, a day's events and its episodes of no \
event. Nothing is finer than a message.
- before: when a result ends with a row of kind more, call again with the \
same arguments and that row's ID as before for the rows after it; a result \
with no more row is complete.

Own rows ran over several days, so no day lists them: the finest week, \
month or year that holds them does, or the year they start in.

An ID is a kind and a number: entity:4, relationship:2, event:12, \
episode:40, message:31, day:20261207, week:20261207 (named by its Monday), \
month:202612 or year:2026."""

_AN_ID = "^[a-z]+:[0-9]+$"

SCHEMA = {
    "type": "object",
    "properties": {
        "entity": {"type": "string", "minLength": 1,
                   "description": "A name of a person, place or thing."},
        "date": {"type": "string",
                 "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$",
                 "description": "A day YYYY-MM-DD, a month YYYY-MM or a "
                                "year YYYY."},
        "words": {"type": "string", "minLength": 1,
                  "maxLength": WORDS_LENGTH,
                  "description": "A few distinctive words."},
        "of": {"type": "string", "pattern": _AN_ID,
               "description": "The ID of a row returned earlier, to open."},
        "before": {"type": "string", "pattern": _AN_ID,
                   "description": "The ID of the more row that ended an "
                                  "earlier call with the same arguments."},
    },
    "additionalProperties": False,
}
