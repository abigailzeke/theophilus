"""EXTRACT: one segment of a session's messages, read with the entity index
as the segments before it left it, returned as episodes, each with its
sentence, its kind, the entities it concerns, the message it was said in
and when it happened, and as the new entities those episodes name. Its
prompt is prompts/extract.txt.

Its input is {"segment": n, "segments": [[message ids], …]}: the number of
its segment, from 1, and every segment of the session, so that what
follows it can be queued from its input alone.

Each segment after the first is read with the last whole messages of the
segment before it, worked out from its input when the prompt is built, so
that a name or a pronoun at the start of the segment can be understood.
They are given for context only, rendered as the segment's are, and
nothing is recorded from them: no episode is said in one, and they are
not the segment's messages wherever a check reads those. The first
segment is told that nothing comes before it, and a segment whose segment
before ends with a message too long to repeat is told so:

  segment 2
    context only   m38 … m40
    extract from   m41 …

Every episode names the message it was said in, one of the segment's own,
which the record keeps. When it happened is written in one of four ways,
which code expands to a range, the start it holds and the end it does
not. With a day starting at 06:00:

  null                  a moment at its
                        message's time
  "2026-12-07T18:15"    a moment at 18:15
                        on 7 December 2026
  "2026-12-06"          06:00 on 6 December
                        to 06:00 on 7 December
  "2026-03"             06:00 on 1 March to
                        06:00 on 1 April 2026
  "2019"                06:00 on 1 January
                        2019 to 06:00 on
                        1 January 2020
  {"from": "2026-11-28",
   "to": "2026-11-29"}  06:00 on 28 November
                        to 06:00 on 30 November

A date is a day, a month or a year, as the length of its text says. A
range starts at the first instant of its date, or of its "from", and ends
at the first instant after its date, or after its "to", each at the hour a
day starts, with the UTC offset of the episode's own message; a stated
clock time is read on that offset too. No range starts after its message,
by the day that message belongs to on its own clock: a date that names the
day, the month or the year its message falls in is kept whole, a from-to
pair ends no later than its message's day, and a stated clock time is no
later than its message. A thing still to come is refused: it is recorded
as it was stated, at its message, with its date in its sentence. A message
given for context only is no episode's message.

Every ID an output names must have been in the prompt; code checks the
output's structure, its IDs, its times and its lengths, and never its
wording."""

import re
from calendar import monthrange
from datetime import date, datetime, timedelta, timezone
from typing import NamedTuple

from ..interface import Message
from ..prompts import render
from ..store.port import Unit
from .checking import (
    INDEX_LINE_LENGTH,
    NUL,
    Reasons,
    a_list,
    a_text,
    index_line,
    is_id,
    is_text,
    marked,
    no_nul,
    quoted,
    same_keys,
    shown,
)
from .consolidation import EXTRACT, after_extract
from .names import has_line_break, name_key, shows_nothing
from .periods import of_range
from .record import Parties, entity_index, parties, render_message
from .segments import Before, before
from .staleness import mark_stale
from .tasks import Kind, KindError
from .text import day_in_words
from .times import day_of, start_of

KINDS_OF_EPISODE = ("happening", "correction")

# What the prompt gives as context when nothing of the segment before is
# repeated: for the first segment of a session, and for a segment whose
# segment before ends with a message larger than a segment.
FIRST_PART = "(None: this is the first part of the session.)"
TOO_LONG_BEFORE = "(None: the part before is too long to repeat.)"

# A date as EXTRACT gives it, a day, a month or a year, and a stated clock
# time, a day with a time of day to the minute, as the JSON Schema and the
# checks each read them.
_DATE_PATTERN = "[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?"
_CLOCK_PATTERN = "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
_DATE = re.compile(_DATE_PATTERN, re.ASCII)
_CLOCK = re.compile(_CLOCK_PATTERN, re.ASCII)

# The keys of a from-to pair of dates.
_PAIR = ("from", "to")

# How each form of "when" is written, as a reason gives it.
_DATE_FORMS = "YYYY-MM-DD, YYYY-MM or YYYY"


class Segment(NamedTuple):
    """A segment's messages in the order of the conversation, and by
    id."""
    messages: tuple[Message, ...]
    by_id: dict[int, Message]


def segment_of(unit: Unit, input) -> Segment:
    """The segment an EXTRACT's input names, read from the record. A
    message of it that the record does not hold is a KindError."""
    ids = input["segments"][input["segment"] - 1]
    messages = unit.messages(ids)
    if len(messages) != len(set(ids)) or not messages:
        raise KindError("a message of the segment is not in the record")
    return Segment(messages, {message.id: message for message in messages})


def context(unit: Unit, input, named: Parties) -> str:
    """What the prompt gives of the segment before the one an EXTRACT's
    input names, for context only: its last whole messages, each rendered
    as the segment's are; or the line that says nothing comes before, or
    that the part before is too long to repeat."""
    given = before(unit, input["segments"], input["segment"])
    if given.case is Before.NOTHING:
        return FIRST_PART
    if given.case is Before.TOO_LONG:
        return TOO_LONG_BEFORE
    return "\n\n".join(render_message(message, named)
                       for message in unit.messages(given.ids))


class Extract(Kind):
    """The kind of task that reads one segment into episodes."""

    name = EXTRACT

    def build(self, step):
        """The prompt, with the hour a day starts, the entity index, the
        messages before the segment given for context only and the
        segment's messages, and the schema of the IDs it may name, the
        segment's messages alone. It cannot be built until both parties
        are named, since the episodes name them."""
        named = parties(step.unit)
        if not named.named:
            raise KindError("the agent and the user are not both named yet, "
                            "and the episodes name them; set_parties names "
                            "them")
        segment = segment_of(step.unit, step.input)
        hour = step.unit.settings().day_start_hour
        prompt = render(
            "extract",
            day_start=f"{hour:02d}:00",
            entity_index=entity_index(step.unit, named),
            context_messages=context(step.unit, step.input, named),
            messages="\n\n".join(render_message(message, named)
                                 for message in segment.messages))
        known = [entity.id for entity in step.unit.entities()]
        return prompt, schema(list(segment.by_id), known)

    def check(self, step, output):
        reasons = Reasons()
        if same_keys(output, "the output", ("new_entities", "episodes"),
                     reasons):
            segment = segment_of(step.unit, step.input)
            given = before(step.unit, step.input["segments"],
                           step.input["segment"]).ids
            hour = step.unit.settings().day_start_hour
            new = _check_new_entities(step.unit, output["new_entities"],
                                      reasons)
            named = _check_episodes(step.unit, output["episodes"], segment,
                                    set(given), hour, new, reasons)
            for key, (position, name) in new.items():
                if key not in named:
                    reasons.add(
                        f"new_entities[{position}] ({quoted(name)}) is named "
                        "by no episode; name it in the entities of the "
                        "episodes about it, or leave it out")
        return reasons.as_list()

    def store(self, step, output):
        """Writes each new entity, then each episode with its entities,
        its message, its range and the period that range belongs to, marks
        stale the summaries of those periods and of every period above
        them, and queues what follows."""
        unit = step.unit
        segment = segment_of(unit, step.input)
        hour = unit.settings().day_start_hour
        new = {}
        for entity in output["new_entities"]:
            name = entity["name"].strip()
            key = name_key(name)
            new[key] = unit.add_entity(
                name, key, tuple(other.strip() for other in entity["aliases"]),
                entity["index_line"].strip(), step.id)
        written = []
        for episode in output["episodes"]:
            message = segment.by_id[episode["message"]]
            start, end = episode_range(episode["when"], message, hour)
            period = of_range(start, end, hour).key
            entities = [reference if is_id(reference)
                        else new[name_key(reference)]
                        for reference in episode["entities"]]
            unit.add_episode(start, end, period, episode["sentence"].strip(),
                             episode["kind"], message.id, step.id, entities)
            written.append(period)
        mark_stale(unit, written)
        after_extract(step, bool(written))


def episode_range(when, message: Message,
                  hour: int) -> tuple[datetime, datetime]:
    """The range a checked episode is stored with, its start and its end.
    With no "when", the moment of its message. With a stated clock time,
    the moment at that time. With a date, from the first instant of its
    day, month or year to the first instant after it; with a from-to pair,
    from the first instant of "from" to the first instant after "to". Each
    is at the hour a day starts, and each takes the UTC offset of the
    episode's message."""
    if when is None:
        return message.time, message.time
    offset = message.time.utcoffset()
    if isinstance(when, str) and _CLOCK.fullmatch(when):
        moment = _clock(when, offset)
        return moment, moment
    if isinstance(when, str):
        first, last = _days(when)
    else:
        first, last = _days(when["from"])[0], _days(when["to"])[1]
    return (start_of(first, hour, offset),
            start_of(last, hour, offset) + timedelta(days=1))


def schema(message_ids: list[int], entity_ids: list[int]) -> dict:
    """The JSON Schema of EXTRACT's output, with the message IDs and the
    entity IDs it may name. Its alternatives are anyOf, which every
    provider's strict output takes, and never oneOf."""
    text = {"type": "string", "minLength": 1}
    reference = {"anyOf": [{"type": "integer", "enum": entity_ids}, text]}
    a_date = {"type": "string", "pattern": f"^{_DATE_PATTERN}$"}
    return {
        "type": "object",
        "properties": {
            "new_entities": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "name": text,
                    "aliases": {"type": "array", "items": text},
                    "index_line": text | {"maxLength": INDEX_LINE_LENGTH},
                },
                "required": ["name", "aliases", "index_line"],
                "additionalProperties": False}},
            "episodes": {"type": "array", "items": {
                "type": "object",
                "properties": {
                    "sentence": text,
                    "kind": {"enum": list(KINDS_OF_EPISODE)},
                    "entities": {"type": "array", "minItems": 1,
                                 "items": reference},
                    "message": {"type": "integer", "enum": message_ids},
                    "when": {"anyOf": [
                        {"type": "null"},
                        a_date,
                        {"type": "string",
                         "pattern": f"^{_CLOCK_PATTERN}$"},
                        {"type": "object",
                         "properties": {key: a_date for key in _PAIR},
                         "required": list(_PAIR),
                         "additionalProperties": False}]},
                },
                "required": ["sentence", "kind", "entities", "message",
                             "when"],
                "additionalProperties": False}},
        },
        "required": ["new_entities", "episodes"],
        "additionalProperties": False,
    }


# The checks.


def _days(text: str) -> tuple[date, date] | None:
    """The first and last days of a date's day, month or year, or None
    when it does not exist."""
    parts = [int(part) for part in text.split("-")]
    try:
        first = date(*parts, *[1] * (3 - len(parts)))
    except ValueError:
        return None
    if len(parts) == 3:
        return first, first
    if len(parts) == 2:
        return first, first.replace(
            day=monthrange(first.year, first.month)[1])
    return first, first.replace(month=12, day=31)


def _clock(text: str, offset: timedelta) -> datetime | None:
    """The moment a stated clock time names at a UTC offset, or None when
    its day or its time of day does not exist."""
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M").replace(
            tzinfo=timezone(offset))
    except ValueError:
        return None


def _key(name: str) -> str | None:
    """A name's key, or None for a name that has none."""
    try:
        return name_key(name)
    except ValueError:
        return None


def _has_something_to_show(value) -> bool:
    return isinstance(value, str) and not shows_nothing(value)


def _check_new_entities(unit, entities, reasons):
    """The new entities' names by key, each with its position and its name
    as given. A new entity has a name with something to show and no NUL,
    on one line, whose key no entity holds and no other new entity gives;
    other names on one line with something to show and no NUL; and an
    index line."""
    new = {}
    if not a_list(entities, "new_entities", reasons, "new entities"):
        return new
    for position, entity in enumerate(entities):
        path = f"new_entities[{position}]"
        if not same_keys(entity, path, ("name", "aliases", "index_line"),
                         reasons):
            continue
        name = entity["name"]
        if a_text(name, f"{path}.name", reasons,
                  f"{path}.name must be the entity's name, a string with "
                  "something to show, not only white space"):
            if has_line_break(name):
                reasons.add(f"{path}.name must be one line, with no line "
                            "break")
            key = _key(name)
            held = unit.entity_by_key(key) if key is not None else None
            if held is not None:
                reasons.add(
                    f"{path} is named {quoted(name)}, which is already the "
                    f"name of entity {held.id}, {marked(held.name)}, in the "
                    f"entity index; name entity {held.id} by its ID in the "
                    "episodes, and leave it out of new_entities")
            elif key in new:
                reasons.add(f"{path} has the same name as new_entities"
                            f"[{new[key][0]}]; give each new entity once")
            elif key is not None:
                new[key] = (position, name)
        others = entity["aliases"]
        if not isinstance(others, list) or not all(
                _has_something_to_show(other) for other in others):
            reasons.add(f"{path}.aliases must be a JSON array of the other "
                        "names it goes by, each a string with something to "
                        "show, or an empty array")
        else:
            for number, other in enumerate(others):
                if not no_nul(other, f"{path}.aliases[{number}]", reasons):
                    continue
                if has_line_break(other):
                    reasons.add(f"{path}.aliases[{number}] must be one line, "
                                "with no line break")
        index_line(entity["index_line"], f"{path}.index_line", reasons)
    return new


def _check_episodes(unit, episodes, segment, given, hour, new, reasons):
    """Checks every episode, and gives the keys of the new entities they
    name. given holds the ids of the messages given for context only."""
    named = set()
    if not a_list(episodes, "episodes", reasons, "episodes"):
        return named
    known = {entity.id for entity in unit.entities()}
    for position, episode in enumerate(episodes):
        path = f"episodes[{position}]"
        if not same_keys(episode, path, ("sentence", "kind", "entities",
                                         "message", "when"), reasons):
            continue
        sentence = episode["sentence"]
        if a_text(sentence, f"{path}.sentence", reasons,
                  f"{path}.sentence must be the episode's sentence, a "
                  "string that holds more than white space"):
            path += f" ({quoted(sentence)})"
        if episode["kind"] not in KINDS_OF_EPISODE:
            reasons.add(f"{path} has the kind {shown(episode['kind'])}; its "
                        'kind must be "happening" or "correction"')
        named |= _check_references(unit, episode["entities"], path, known,
                                   new, reasons)
        message = _check_message(episode["message"], f"{path}.message",
                                 segment, given, reasons)
        _check_when(episode["when"], f"{path}.when", message, hour, reasons)
    return named


def _check_references(unit, references, path, known, new, reasons):
    """Checks the entities an episode concerns, each once, by an ID of the
    index or the name of a new entity; a name the index holds is refused
    with its ID, and a name that holds a NUL is refused without being
    quoted. Gives the keys of the new entities it names."""
    named = set()
    if not isinstance(references, list) or not references:
        reasons.add(f"{path}.entities must be a JSON array of at least one "
                    "entity the episode concerns")
        return named
    seen = set()
    for reference in references:
        if is_id(reference):
            if reference not in known:
                reasons.add(
                    f"{path}.entities names {reference}, which is not the ID "
                    "of an entity in the entity index; use an ID from the "
                    "index, or the exact name of an entity in new_entities")
            key = reference
        elif is_text(reference) and NUL in reference:
            reasons.add(f"{path}.entities holds a name with a NUL character; "
                        "give the ID of an entity in the entity index, or "
                        "the exact name of an entity in new_entities")
            continue
        elif is_text(reference):
            key = _key(reference)
            if key in new:
                named.add(key)
            else:
                held = unit.entity_by_key(key) if key is not None else None
                reasons.add(
                    f"{path}.entities names {quoted(reference)}, which is "
                    + (f"entity {held.id} in the entity index; give its ID, "
                       f"{held.id}" if held is not None else
                       "neither an ID in the entity index nor the name of "
                       "an entity in new_entities"))
        else:
            reasons.add(f"{path}.entities holds {shown(reference)}; each "
                        "must be an ID from the entity index or the name of "
                        "an entity in new_entities")
            continue
        if key in seen:
            reasons.add(f"{path}.entities names {shown(reference)} twice; "
                        "name each entity once")
        seen.add(key)
    return named


def _check_message(message, path, segment, given, reasons):
    """The message an episode was said in, one of the segment's, or None
    with the reason it is refused. A message given for context only, whose
    ids given holds, is refused with a reason of its own."""
    if is_id(message) and message in segment.by_id:
        return segment.by_id[message]
    if is_id(message) and message in given:
        reasons.add(
            f"{path} is {shown(message)}, a message in <context_messages>, "
            "given for context only; give the ID of the message in "
            "<messages> the episode was said in, or leave the episode out")
    else:
        reasons.add(
            f"{path} is {shown(message)}, which is not the ID of a message "
            "in <messages>; give the ID of the message the episode happened "
            "or was said in")
    return None


def _check_when(when, path, message, hour, reasons):
    """Null; a date written to the day, the month or the year; a from-to
    pair of two such dates; or a stated clock time. Each must exist, and
    none may start after the episode's own message, by that message's
    clock. With no message to read, the form alone is checked, and that
    every date exists."""
    if when is None:
        return
    if isinstance(when, str) and _CLOCK.fullmatch(when):
        _check_clock(when, path, message, reasons)
    elif isinstance(when, str) and _DATE.fullmatch(when):
        days = _existing(when, path, reasons)
        if days is not None and message is not None:
            _check_begun(when, path, days[0], message, hour, reasons)
    elif isinstance(when, dict):
        _check_pair(when, path, message, hour, reasons)
    else:
        reasons.add(f"{path} is {shown(when)}; it must be null, for a "
                    f"moment at its message; a date written {_DATE_FORMS}; "
                    'a pair of two such dates, {"from": …, "to": …}; or a '
                    "stated time of day, written YYYY-MM-DDTHH:MM")


def _existing(text, path, reasons):
    """The first and last days of a date written in its form, or None with
    the reason it is refused: it does not exist, or it runs to the
    calendar's last day, after which no range can end."""
    days = _days(text)
    if days is None:
        reasons.add(f"{path} is {marked(text)}, which is not a date that "
                    "exists")
    elif days[1] == date.max:
        reasons.add(f"{path} is {marked(text)}, which runs to the last day "
                    "of the calendar, and no range can end after it")
        return None
    return days


def _check_begun(when, path, start, message, hour, reasons):
    """A date's period has begun by the day its message belongs to, so it
    is kept whole when it names the day, the month or the year its message
    falls in, and is refused when it starts after that day."""
    sent = message.time
    if start > sent.date():
        reasons.add(
            f"{path} is {marked(when)}, after its message, which was sent "
            f"on {day_in_words(sent)}; a thing still to come is recorded as "
            "it was stated, with its date in the sentence and null as its "
            "when")
    elif start > day_of(sent, hour):
        # The message was sent before the hour its day starts, so it
        # belongs to the day before, and this period, timed from that
        # hour, would begin after it.
        reasons.add(
            f"{path} is {marked(when)}, which begins at {hour:02d}:00 on "
            f"{day_in_words(sent)}, after its message, which was sent at "
            f"{sent:%H:%M} that day; in this memory a day begins at "
            f"{hour:02d}:00, so a time before {hour:02d}:00 belongs to the "
            f"day before, {day_of(sent, hour)}; give the date the thing "
            "happened on, or, for a thing still to come, null")


def _check_pair(when, path, message, hour, reasons):
    """A from-to pair: two dates, each written to the day, the month or
    the year and each existing, the first no later than the second, which
    ends no later than the day its message belongs to."""
    if not same_keys(when, path, _PAIR, reasons):
        return
    found = []
    for key in _PAIR:
        value = when[key]
        if not isinstance(value, str) or not _DATE.fullmatch(value):
            reasons.add(f"{path}.{key} is {shown(value)}; it must be a date "
                        f"written {_DATE_FORMS}")
            continue
        days = _existing(value, f"{path}.{key}", reasons)
        if days is not None:
            found.append(days)
    if len(found) < len(_PAIR):
        return
    (first, _), (_, last) = found
    if first > last:
        reasons.add(
            f"{path} runs from {marked(when['from'])} to "
            f"{marked(when['to'])}, which ends before it starts; give the "
            'earlier date as "from" and the later as "to"')
    elif message is not None and last > day_of(message.time, hour):
        reasons.add(
            f"{path}.to is {marked(when['to'])}, which ends after the day "
            "its message belongs to, "
            f"{day_in_words(day_of(message.time, hour))}; a from-to pair "
            'ends no later than the day of its message: give as "to" the '
            "last day that had come when it was said, and record a thing "
            "still to come as it was stated, with its date in the sentence "
            "and null as its when")


def _check_clock(when, path, message, reasons):
    """A stated clock time exists, and is no later than its message, read
    on that message's UTC offset."""
    offset = timedelta() if message is None else message.time.utcoffset()
    moment = _clock(when, offset)
    if moment is None:
        reasons.add(f"{path} is {marked(when)}, which is not a day and a "
                    "time of day that exist")
    elif message is not None and moment > message.time:
        sent = message.time
        reasons.add(
            f"{path} is {marked(when)}, after its message, which was sent "
            f"at {sent:%H:%M} on {day_in_words(sent)}; a thing still to come "
            "is recorded as it was stated, with its time in the sentence "
            "and null as its when")
