"""The context a session starts from: seven parts, built in code with no
model call, stored at the session's first call and given again unchanged
at every later one.

  1 the agent's profile     stable
  2 the agent and the user  stable
  3 the user's profile      stable
  4 the entity index        stable
  5 day summaries           changing
  6 yesterday and today     changing
  7 recent messages         changing

The stable parts come first, so that a provider's cache of a prompt can
reuse them from one session to the next. Each is made from profiles,
names and index lines alone, in an order fixed by ids, so its text stays
the same, byte for byte, until one of those changes; but the entity index
over its limit holds the entities most lately in the record, so that an
episode alone can change which it shows. The changing parts follow from
the day of the call and from what has been recorded since.

Each part is one heading line, a blank line and its body. A profile is
given whole, since its limit was kept when it was written. A list is cut
when it is read, within its limit in tokens: its rows are taken newest
first, whole, until the next does not fit, and are shown oldest first,
after a line that says earlier rows were left out. A row too long for its
part even alone is left out with a line in its place, which says what it
is and when it was, and the rows before it are taken on: a message by who
sent it and when, a summary by its day, a row of yesterday or today by
its time, its ID and its day. A list with no row is given whole, even
over its limit.

Today is the day the call's own clock shows, where a day starts at the
hour the settings give, and yesterday the day before it. Under today
stands that clock's offset from UTC, with its zone's name, so that the
model can write a time of day whole. The time of the call is not given,
since the session has the same text for as long as it lasts. A day's rows
are those that belong to it: a row whose range runs over several days
belongs to a week, a month or a year and to no day, and is in no day's
list or count, though it overlaps one: its profile carries what it
changed, and a retrieval by date gives it with its period.

Stored text cannot pass for a part's own words: a message or a summary
sits in a block it cannot end, and a name, an event or an episode on a
line it cannot break. Every tag that any template or any part uses is
broken in it, and a line of it that would begin with # is shown with a
backslash before the #, by prompts.break_structure; a profile keeps the
headings it was written out under. A message's attachments follow its
words in its block, each by its name and its type, as record.py lists
them.

A session's context is stored once and never written again: a call that
finds it stored gives it back and writes nothing. Every function here runs
inside a unit the caller opened, which for build() is one that writes, so
that the check and the store cannot race another writer."""

from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta
from typing import NamedTuple

from ..interface import Message, Part
from ..prompts import break_structure
from ..store.port import Episode, Event, Unit
from . import settings
from .record import (
    AGENT_ROLE,
    NO_ENTITY,
    USER_ROLE,
    Parties,
    attachment_tags,
    index_entry,
    name_of,
    parties,
    profile_text,
    relationship_entry,
)
from .text import (
    block,
    day_in_words,
    local_time,
    local_zone,
    one_line,
    short_time,
)
from .times import day_of, is_moment

STABLE, CHANGING = "stable", "changing"

AGENT_PROFILE = "the agent's profile"
PARTIES = "the relationship of the agent and the user"
USER_PROFILE = "the user's profile"
ENTITY_INDEX = "the entity index"
DAY_SUMMARIES = "day summaries"
YESTERDAY_AND_TODAY = "yesterday and today"
RECENT_MESSAGES = "recent messages"

# Each part, in order: its name, its group, and the setting that limits
# it. A profile's limit is kept when the profile is written; a list's
# when it is read.
PARTS = (
    (AGENT_PROFILE, STABLE, "agent_profile_tokens"),
    (PARTIES, STABLE, "parties_profile_tokens"),
    (USER_PROFILE, STABLE, "user_profile_tokens"),
    (ENTITY_INDEX, STABLE, "entity_index_tokens"),
    (DAY_SUMMARIES, CHANGING, "day_summaries_tokens"),
    (YESTERDAY_AND_TODAY, CHANGING, "yesterday_and_today_tokens"),
    (RECENT_MESSAGES, CHANGING, "recent_messages_tokens"),
)

# The days whose summaries are given: the five before yesterday.
SUMMARY_DAYS = 5

# The fewest characters a message's block holds, its tags and time
# included, or the line in its place, so that the messages read for part 7
# are always more than its limit can hold.
_SHORTEST_MESSAGE = 40


def build(unit: Unit, session: str, now: datetime) -> list[Part]:
    """The session's parts: those stored at its first call, given back
    unchanged whatever the memory has learned since; or, at that call, the
    parts as the memory gives them at now, stored with now as the time
    they were built. A session that is resumed therefore starts from the
    same text, and nothing but a first call's parts is ever written."""
    stored = unit.context(session)
    if stored is not None:
        return list(stored)
    parts = assemble(unit, session, now)
    unit.save_context(session, parts, now)
    return parts


def assemble(unit: Unit, session: str, now: datetime) -> list[Part]:
    """The seven parts as the memory gives them now, for a session that
    starts at the time now, whose own messages are left out. A time so
    early in the calendar that the five days before yesterday are not in
    it is a ValueError."""
    named = parties(unit)
    limits = settings.in_force(unit.settings())
    first, today = _days(now, limits.day_start_hour)
    held = _by_day(unit.period_rows([
        ("day", first + timedelta(days=later))
        for later in range((today - first).days + 1)]))
    agent = _called(named.agent, named.agent_name, AGENT_ROLE)
    user = _called(named.user, named.user_name, USER_ROLE)
    texts = {
        AGENT_PROFILE: _profile(f"The profile of {agent}, which is you",
                                _entity_profile(unit, named.agent)),
        PARTIES: _profile(_parties_heading(named),
                          _parties_profile(unit, named)),
        USER_PROFILE: _profile(f"The profile of {user}",
                               _entity_profile(unit, named.user)),
        ENTITY_INDEX: _entity_index(unit, named,
                                    limits.entity_index_tokens),
        DAY_SUMMARIES: _day_summaries(unit, today, held,
                                      limits.day_summaries_tokens),
        YESTERDAY_AND_TODAY: _yesterday_and_today(
            today, now, held, limits.yesterday_and_today_tokens),
        RECENT_MESSAGES: _recent_messages(unit, session, named,
                                          limits.recent_messages_tokens),
    }
    return [Part(name, group, texts[name]) for name, group, _ in PARTS]


def cut(limit: int, ordered: Sequence, render: Callable[[Sequence, bool],
                                                         str],
        more: bool = False, shortened: Callable | None = None) -> str:
    """A list's text within limit tokens. ordered holds its rows in the
    order they are kept, newest first, and more says whether the list has
    rows beyond them; render(kept, left_out) writes the part from the rows
    kept, saying whether earlier rows were left out. Whole rows only: they
    are taken until the next does not fit, so the rows kept are always the
    newest, and it may be that none fits. A row too long for a part that
    holds it alone is no reason to stop: shortened(row) gives the line that
    stands in its place, or None when it has none, and the rows before it
    are taken on. A list with no row is given whole, even over its
    limit."""
    if not more:
        whole = render(ordered, False)
        if not ordered or settings.tokens(whole) <= limit:
            return whole
    kept = []
    for place, row in enumerate(ordered):
        earlier = more or place + 1 < len(ordered)
        if shortened is not None and not _fits(limit, render, [row],
                                               earlier):
            instead = shortened(row)
            if instead is not None:
                row = instead
        if not _fits(limit, render, kept + [row], earlier):
            return render(kept, True)
        kept.append(row)
    return render(kept, more)


def _fits(limit, render, rows, left_out) -> bool:
    return settings.tokens(render(rows, left_out)) <= limit


class _Shown(NamedTuple):
    """A row of a list as its part shows it: its text; the line that
    stands in its place when it is too long to show, or None; and, for a
    row of yesterday or today, the day it is listed under."""
    text: str
    instead: str | None = None
    day: date | None = None


def _instead(row: _Shown) -> _Shown | None:
    """The row that stands in the place of one too long to show."""
    if row.instead is None:
        return None
    return row._replace(text=row.instead, instead=None)


def _days(now, hour) -> tuple[date, date]:
    """The first of the days the context gives, the sixth before today,
    and today: the day the call belongs to, by its own clock and the hour
    a day starts."""
    try:
        today = day_of(now, hour)
        return today - timedelta(days=SUMMARY_DAYS + 1), today
    except OverflowError:
        raise ValueError("a time from which a session starts is late enough "
                         "in the calendar for the five days before "
                         "yesterday to be in it") from None


def _by_day(rows) -> dict[date, list[Event | Episode]]:
    """The rows of days, by the day each belongs to."""
    found: dict[date, list[Event | Episode]] = {}
    for row in rows:
        found.setdefault(_day(row), []).append(row)
    return found


def _day(row: Event | Episode) -> date:
    """The day a row of a day belongs to: its period's first day."""
    return row.period[1]


# Parts 1 to 3: the profiles of the parties and of their relationship.

def _called(entity, name, role):
    """A party by its name and its role, "Quill, the agent", or by its role
    alone until set_parties names it."""
    return role if entity is None else f"{name}, {role}"


def _profile(heading, profile):
    """A profile's part: its heading, which may name a party, and the
    profile as it was written out, under headings of its own."""
    shown = break_structure(profile_text(profile), laid_out=True)
    return f"# {break_structure(heading)}\n\n{shown}"


def _entity_profile(unit, entity):
    if entity is None:
        return ""
    found = unit.entities([entity])
    return found[0].profile if found else ""


def _parties_heading(named: Parties) -> str:
    if not named.named:
        return "The relationship of the agent and the user"
    return (f"The relationship of {named.agent_name}, the agent, and "
            f"{named.user_name}, the user")


def _parties_profile(unit, named: Parties) -> str:
    if not named.named:
        return ""
    first, second = sorted((named.agent, named.user))
    for pair in unit.relationships(among=(first, second)):
        if (pair.first, pair.second) == (first, second):
            return pair.profile
    return ""


# Part 4: the entity index.

_INDEX_HEADING = ("# The entity index: every person, place and thing the "
                  "memory knows, with its ID in square brackets, then the "
                  "relationships between them, one line each")

_INDEX_LEFT_OUT = ("Entities whose latest episode is oldest, and their "
                   "relationships, are left out here for length; retrieve "
                   "them by name.")


def _entity_index(unit, named: Parties, limit: int) -> str:
    """The parties, then every other entity by id, then the relationships
    by id. Over its limit, the entities whose latest live episode is
    oldest are left out, with their relationships, an entity that no live
    episode concerns first of all; the parties never are, and an entity
    is kept before another whose latest episode is as recent when its id
    is higher."""
    entities = unit.entities()
    if not entities:
        return f"{_INDEX_HEADING}\n\n{NO_ENTITY}"
    by_id = {entity.id: entity for entity in entities}
    names = {entity.id: name_of(entity) for entity in entities}
    always = [id for id in (named.agent, named.user) if id in by_id]
    others = [id for id in by_id if id not in always]
    pairs = unit.relationships()
    ordered = _kept_order(always, _newest_first(others, unit.last_seen()),
                          pairs)

    def render(kept, left_out):
        kept = set(kept)
        lines = [_INDEX_HEADING, "", "Entities:"] + [
            break_structure(index_entry(by_id[id], named))
            for id in always + others
            if id in always or ("entity", id) in kept]
        listed = [break_structure(relationship_entry(pair, names))
                  for pair in pairs if ("relationship", pair.id) in kept]
        if listed:
            lines += ["", "Relationships:"] + listed
        if left_out:
            lines += ["", _INDEX_LEFT_OUT]
        return "\n".join(lines)

    return cut(limit, ordered, render)


def _newest_first(ids, seen) -> list[int]:
    """Entities by their latest live episode, newest first, then by id,
    highest first; those no live episode concerns after them all, by id,
    highest first."""
    recent = sorted((id for id in ids if id in seen),
                    key=lambda id: (seen[id], id), reverse=True)
    unseen = sorted((id for id in ids if id not in seen), reverse=True)
    return recent + unseen


def _kept_order(always, entities, pairs):
    """The rows of the index in the order they are kept: the relationships
    of the entities always shown, then each other entity, each followed by
    the relationships it completes, those by id."""
    included, waiting = set(always), list(pairs)
    ordered = _completed(waiting, included)
    for id in entities:
        included.add(id)
        ordered.append(("entity", id))
        ordered += _completed(waiting, included)
    return ordered


def _completed(waiting, included):
    """The relationships of waiting whose two entities are both included,
    taken out of waiting, by id."""
    done = [pair for pair in waiting
            if pair.first in included and pair.second in included]
    for pair in done:
        waiting.remove(pair)
    return [("relationship", pair.id) for pair in done]


# Part 5: the summaries of the five days before yesterday.

_DAYS_LEFT_OUT = ("Earlier days are left out here for length; retrieve "
                  "them by date.")


def _day_summaries(unit, today: date, held, limit: int) -> str:
    """Each day's current summary, in a block; or, for a day with none, or
    whose summary is out of date, one line that names the day and what it
    holds, so that the model knows to retrieve it by date."""
    days = [today - timedelta(days=back)
            for back in range(SUMMARY_DAYS + 1, 1, -1)]
    heading = (f"# Day summaries of the five days before yesterday, "
               f"{day_in_words(days[0])} to {day_in_words(days[-1])}")
    written = {summary.first_day: summary
               for summary in unit.summaries("day", days[0], days[-1])}
    entries = [_day_entry(day, written.get(day), held.get(day, ()))
               for day in days]

    def render(kept, left_out):
        lines = [heading]
        if left_out:
            lines.append(_DAYS_LEFT_OUT)
        return "\n\n".join(lines + [entry.text for entry in reversed(kept)])

    return cut(limit, entries[::-1], render, shortened=_instead)


def _day_entry(day: date, summary, rows) -> _Shown:
    """A day's summary in a block, with the line that stands in its place
    when it is too long to show; or the line that says what the day
    holds."""
    words = day_in_words(day)
    written = summary is not None and bool(summary.text.strip())
    if written and not summary.stale:
        return _Shown(block("summary", [("day", words)], summary.text),
                      f"{words}: its summary is too long to show here; "
                      f"retrieve it by the date {day.isoformat()}.")
    return _Shown(_day_held(day, words, written, rows))


def _day_held(day: date, words: str, written: bool, rows) -> str:
    if not rows:
        return f"{words}: no summary, and nothing is recorded."
    events = sum(isinstance(row, Event) for row in rows)
    episodes = len(rows) - events
    held = " and ".join(count for count in (
        _count(events, "event", "events"),
        _count(episodes, "episode that belongs to no event",
               "episodes that belong to no event")) if count)
    one = len(rows) == 1
    missing = "its summary is out of date" if written else "no summary yet"
    return (f"{words}: {missing}; {held} {'is' if one else 'are'} "
            f"recorded. Retrieve {'it' if one else 'them'} by the date "
            f"{day.isoformat()}.")


def _count(number, one, many):
    if not number:
        return ""
    return f"1 {one}" if number == 1 else f"{number} {many}"


# Part 6: yesterday and today.

_ROWS_HEADING = ("# Yesterday and today: events, and episodes that belong "
                 "to no event, each with its ID")

_ROWS_LEFT_OUT = ("Earlier rows of these two days are left out here for "
                  "length; retrieve them by date.")


def _yesterday_and_today(today: date, now: datetime, held,
                         limit: int) -> str:
    """The two days' live events, and their live episodes that belong to
    no event, each on one line with its time, when it is a moment, and its
    ID, for retrieval; and, under today, the offset from UTC of the clock
    that now is of."""
    yesterday = today - timedelta(days=1)
    days = ((yesterday, "Yesterday"), (today, "Today"))
    found = sorted([row for day, _ in days for row in held.get(day, ())],
                   key=_newest, reverse=True)
    lines = [_Shown(_row_line(row), _row_too_long(row), _day(row))
             for row in found]

    def render(kept, left_out):
        sections = [_ROWS_HEADING]
        if left_out:
            sections.append(_ROWS_LEFT_OUT)
        for day, label in days:
            listed = [row.text for row in reversed(kept) if row.day == day]
            if not listed:
                listed = ["Left out here for length; retrieve it by date."
                          if day in held else "Nothing recorded."]
            sections.append(f"## {label}, {day_in_words(day)}")
            if day == today:
                sections.append(f"Local time is {local_zone(now)}.")
            sections.append("\n".join(listed))
        return "\n\n".join(sections)

    return cut(limit, lines, render, shortened=_instead)


def _newest(row):
    """A row's place among the two days' rows, oldest lowest: by start,
    then by end, an episode before an event of the same range, then by
    id."""
    return row.start, row.end, isinstance(row, Event), row.id


def _row_line(row: Event | Episode) -> str:
    """An event or an episode on one line: "- Mon 18:15 [event:7] Jonah
    Price moved to Fenwick." A moment is given with its weekday, so that
    a row after midnight and before the day starts, "- Fri 01:00" under
    Thursday, does not read as the morning of the day it is listed under.
    A row whose range is its whole day is given no time, since the line
    sits under its day."""
    text = row.text if isinstance(row, Event) else row.sentence
    return break_structure(f"{_row_label(row)} {one_line(text)}")


def _row_too_long(row: Event | Episode) -> str:
    """The line in the place of a row too long to show: its time, its ID,
    and the day to retrieve it by."""
    return (f"{_row_label(row)} Too long to show here; retrieve it by the "
            f"date {_day(row).isoformat()}.")


def _row_label(row: Event | Episode) -> str:
    kind = "event" if isinstance(row, Event) else "episode"
    when = f"{short_time(row.start)} " if is_moment(row.start, row.end) \
        else ""
    return f"- {when}[{kind}:{row.id}]"


# Part 7: the most recent messages.

_MESSAGES_HEADING = ("# The most recent messages of the conversation, "
                     "from the sessions before this one, oldest first")

_MESSAGES_LEFT_OUT = "Earlier messages are left out here for length."

_NO_MESSAGE = "No messages: the conversation begins with this session."


def _recent_messages(unit, session: str, named: Parties, limit: int) -> str:
    """The conversation's latest messages, of every session but this one,
    whose own messages reach the model as its turns, each in a block."""
    enough = limit * settings.CHARACTERS_PER_TOKEN // _SHORTEST_MESSAGE + 2
    found = unit.latest_messages(enough, except_session=session)
    blocks = [_message(message, named) for message in found]
    # Whether the record may hold messages older than those read.
    more = len(found) == enough

    def render(kept, left_out):
        sections = [_MESSAGES_HEADING]
        if left_out:
            sections.append(_MESSAGES_LEFT_OUT)
        if kept:
            sections += [row.text for row in reversed(kept)]
        elif not left_out:
            sections.append(_NO_MESSAGE)
        return "\n\n".join(sections)

    return cut(limit, blocks, render, more, shortened=_instead)


def _message(message: Message, named: Parties) -> _Shown:
    """A message in a block, with its local time and its sender by name,
    and scheduled="true" when it is the delivered words of a job, its
    attachments after its words; and the line that stands in its place
    when it is too long to show, which says who sent it and when, with
    every tag in the name broken."""
    sender = named.sender(message.sender)
    attributes = [("time", local_time(message.time)), ("sender", sender)]
    if message.job is not None:
        attributes.append(("scheduled", "true"))
    scheduled = "scheduled " if message.job is not None else ""
    instead = (f"A {scheduled}message from {sender}, "
               f"{local_time(message.time)}, is too long to show here.")
    return _Shown(block("message", attributes, message.text,
                        elements=attachment_tags(message)),
                  break_structure(instead))
