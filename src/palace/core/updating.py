"""What one call of an update is asked about and given: the profile of a
person, or of a pair of people, whole as it stands, and the records that are
new to it or that say something else since; and what is made of its answer.

The prompt has room for so much. The profile takes what it takes, within its
own limit. What the people are called, with the lines that say who they are,
has a room of its own, and the records what is then left, up to theirs. The
first that does not fit ends them, and what is left of them is for another
call, from the version that this one makes."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, fields, replace
from datetime import date
from functools import partial
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.answers import (
    UPDATE_ENTITY_PROFILE,
    UPDATE_RELATIONSHIP_PROFILE,
    Given,
    wrong_with_update,
)
from palace.core.episodes import last_first
from palace.core.lines import (
    day_named,
    day_passed_line,
    fitting,
    id_of,
    is_now_line,
    kept_with_line,
    names_line,
    names_of_the_parties,
    person_line,
    size,
    taken_in_line,
    was_line,
)
from palace.core.parties import ROLES
from palace.core.passages import edited
from palace.core.quoting import on_one_line, quoted, unquoted
from palace.core.reasons import Reason
from palace.core.references import Names, names_of, profile_shown
from palace.core.templates import Template
from palace.core.times import days_told_of
from palace.ports.db import (
    Entity,
    Episode,
    Event,
    Pair,
    Person,
    Profile,
    RelationshipProfile,
    Whose,
)
from palace.ports.names import in_turn

# The two functions, the one for a person and the one for a pair.
ENTITY_PROFILE = "update_entity_profile"
RELATIONSHIP_PROFILE = "update_relationship_profile"

_TEMPLATES = {name: Template(name)
              for name in (ENTITY_PROFILE, RELATIONSHIP_PROFILE)}

# What a prompt says of a party, whose profile it is, behind the name.
_PARTY = (", the {}, whose messages alone give their names: `name` and "
          "`other_names` are null here, whatever a record says")


class Record(NamedTuple):
    """What an update is given of one thing: the thing as it is now, which
    whatever is made of it rests on; its lines, each by the names of the day
    that the call is made on; and the IDs that these begin with, by any of
    which an answer names it."""

    source: Episode | Event
    lines: tuple[Callable[[Names], str], ...]
    ids: tuple[str, ...]


def new(record: Episode | Event) -> Record:
    """Something that the profile has not taken in yet."""
    return Record(record, (partial(taken_in_line, record),),
                  (id_of(record),))


def changed(event: Event, was: str,
            kept_with: Whose | None = None) -> Record:
    """An event that the profile rests on, and that has another version since
    it said was, which the profile took in. kept_with are those in whose
    profile it is kept by now, where that is another, or none where it is kept
    in no profile. What holds now is told then too, since the profile may say
    of it what never was so."""
    return Record(event, (partial(was_line, event, was),
                          partial(is_now_line, event),
                          *_kept(event, kept_with)), (id_of(event),))


def joined_since(episode: Episode, event: Event,
                 kept_with: Whose | None = None) -> Record:
    """A loose episode that the profile rests on, and the event that has
    joined it since, which stands in its place."""
    return Record(event, (partial(was_line, episode, episode.text),
                          partial(taken_in_line, event),
                          *_kept(event, kept_with)),
                  (id_of(event), id_of(episode)))


def _kept(event: Event, kept_with: Whose | None
          ) -> tuple[Callable[[Names], str], ...]:
    return () if kept_with is None else (
        partial(kept_with_line, event, kept_with),)


def day_passed(record: Episode | Event) -> Record:
    """A plan that the profile rests on, for a day that has passed since."""
    return Record(record, (partial(day_passed_line, record),),
                  (id_of(record),))


def is_past(record: Episode | Event, made: date, today: date,
            start_hour: int) -> bool:
    """Whether a record that a profile rests on is a plan whose day has passed
    since the day on which its current version was made: a statement, or an
    event with no happening in it, that told of a later day than the last one
    it was said on. It is so for one version alone, so that it is given
    once."""
    if isinstance(record, Event):
        told, said = record.told_days, max(record.days)
        states = not record.happened
    else:
        told, said = days_told_of(record.told_from, record.told_to,
                                  record.day, start_hour), record.day
        states = record.kind == "said"
    return states and told is not None and said < told[1] and \
        made <= told[1] < today


class Updated(NamedTuple):
    """What an answer makes of a profile: its next version, and what that
    rests on, each thing once."""

    profile: Profile | RelationshipProfile
    sources: tuple[Episode | Event, ...]


@dataclass(frozen=True)
class ToUpdate:
    """All that a call of an update is asked about and given, and what is made
    of its answer. of is the person whose profile it is, or the two. profile
    is the current version, or one with no line where the two have none yet.
    limit is the most tokens that it may be. changed are the records under it
    that are otherwise since, and new those that it takes in, as many of both
    as there is room for. people are the lines of those whom they name, and
    everybody all whom the memory knows. day is the day it is asked on."""

    of: tuple[Entity, ...]
    profile: Profile | RelationshipProfile
    limit: int
    changed: tuple[Record, ...]
    new: tuple[Record, ...]
    people: tuple[str, ...]
    everybody: tuple[Entity, ...]
    day: date

    @property
    def function(self) -> str:
        return ENTITY_PROFILE if len(self.of) == 1 else RELATIONSHIP_PROFILE

    @property
    def schema(self) -> Mapping[str, Any]:
        return UPDATE_ENTITY_PROFILE if len(self.of) == 1 else \
            UPDATE_RELATIONSHIP_PROFILE

    @property
    def records(self) -> tuple[Record, ...]:
        """All that is given, first what is otherwise since."""
        return *self.changed, *self.new

    def prompt(self, reasons: str) -> str:
        """The prompt, with the reasons for which the answer before was
        refused, or nothing."""
        names = names_of(self.everybody)
        given = profile_shown(self.profile, names)
        most, has = self.limit * limits.TOKEN, _length(given)
        called = {} if len(self.of) > 1 else {"names": names_line(*self.of)}
        return _TEMPLATES[self.function].filled(
            **names_of_the_parties(self.everybody), **called,
            name=" and ".join(on_one_line(each.name) for each in self.of),
            role=_PARTY.format(self.of[0].role) if self.of[0].role else "",
            day=day_named(self.day), limit=f"{most:,}", size=f"{has:,}",
            room=f"{max(most - has, 0):,}",
            line=on_one_line(given.line),
            **{name: quoted(text) for name, text in parts_of(given).items()},
            changed=_lines(self.changed, names), new=_lines(self.new, names),
            people="\n".join(self.people), reasons=reasons)

    def wrong_with(self, answer: Any) -> list[Reason]:
        """Why an answer is refused, or nothing."""
        return wrong_with_update(answer, Given(
            self.profile.line or None, parts_of(self.profile), self.limit,
            [each.ids for each in self.records],
            self.of[0] if len(self.of) == 1 else None, self.everybody))

    def made(self, answer: Any) -> Updated | None:
        """What an answer that was not refused makes of the profile, or None
        where it changes nothing of it, as where it gives a name alone. A pair
        that has none yet is given none for a line alone, since nothing went
        to it."""
        made = replace(self.profile, **edited(
            parts_of(self.profile), answer["edits"]).parts)
        if not (made.line or answer["edits"]):
            return None
        if answer["line"] is not None:
            made = replace(made, line=unquoted(answer["line"])[0])
        because = {source for edit in answer["edits"]
                   for source in edit["because"]}
        return None if made == self.profile else Updated(made, tuple(
            each.source for each in self.records
            if not because.isdisjoint(each.ids)))


def to_update(of: Sequence[int], pair: Pair | None, people: Sequence[Person],
              changed: Sequence[Record], new: Sequence[Record], limit: int,
              day: date) -> ToUpdate:
    """What a call is given of the profile of a person, or of two, by their
    numbers. pair is the relationship of the two, or None for one person and
    for two who have none yet. people are all whom the memory knows, and
    changed and new all that the profile has to take in, each in the order of
    the log."""
    known = {each.entity.number: each for each in people}
    names = names_of(each.entity for each in people)
    entities = tuple(known[number].entity for number in of)
    if len(entities) == 1:
        profile = entities[0].profile
    else:
        profile = pair.profile if pair else RelationshipProfile("")
    records = [*changed, *new]
    count = fitting_records(records, profile_shown(profile, names), names)
    given = [person_line(each.entity, names)
             for each in _named_in(records[:count], entities, known)]
    room = limits.NAMED - sum(map(size, _own_names(entities)))
    return ToUpdate(
        entities, profile, limit, tuple(records[:min(count, len(changed))]),
        tuple(records[len(changed):count]), tuple(given[:fitting(
            given, room)]), tuple(each.entity for each in people), day)


def fitting_records(records: Sequence[Record],
                    profile: Profile | RelationshipProfile,
                    names: Names) -> int:
    """How many of the records one call has room for beside a profile as it is
    given, up to the first that does not fit."""
    room = limits.PROMPT - limits.OWN_WORDS - limits.REASONS - limits.NAMED \
        - sum(size(quoted(text)) for text in (
            profile.line, *parts_of(profile).values()))
    return fitting((_text(each, names) for each in records),
                   min(room, limits.RECORDS))


def parts_of(profile: Profile | RelationshipProfile) -> dict[str, str]:
    """The parts of a profile, by their names, in their order."""
    return {each.name: getattr(profile, each.name)
            for each in fields(profile) if each.name != "line"}


def _length(profile: Profile | RelationshipProfile) -> int:
    """The characters of a profile, which are those of its line and its
    parts."""
    return len(profile.line) + sum(map(len, parts_of(profile).values()))


def renamed(person: Entity, answer: Any
            ) -> tuple[str, tuple[str, ...]] | None:
    """What a person is called, by the name and the others, once an answer that
    was not refused has given either, or None where that changes neither. A
    name that another takes the place of stays among the others, as the last of
    them, and of more than there may be the last are kept."""
    name, others = answer["name"], answer["other_names"]
    if name is None and others is None:
        return None
    *before, now = in_turn(unquoted(each)[0] for each in (
        *(person.other_names if others is None else others), person.name,
        *([] if name is None else [name])))
    called = now, tuple(before[-limits.OTHER_NAMES:])
    return None if called == (person.name, person.other_names) else called


def _named_in(records: Sequence[Record], of: Sequence[Entity],
              known: Mapping[int, Person]) -> list[Person]:
    """Those whose lines are given: the two of a pair, then the parties, and
    then whoever else the records name, those that were named last first. Of
    one person the line stands with the profile."""
    named = {number for each in records for number in each.source.names}

    def rank(person: Person) -> tuple[int, ...]:
        number, role = person.entity.number, person.entity.role
        first = 0 if person.entity in of else 1 if role else 2
        return (first, ROLES.index(role) if role else 0,
                *last_first(person.last), number)

    whom = named | {each.number for each in of} if len(of) > 1 else \
        named - {each.number for each in of}
    return sorted((known[each] for each in whom), key=rank)


def _own_names(of: Sequence[Entity]) -> list[str]:
    return [*map(names_line, of)] if len(of) == 1 else []


def _lines(records: Sequence[Record], names: Names) -> str:
    return "\n".join(_text(each, names) for each in records)


def _text(record: Record, names: Names) -> str:
    return "\n".join(line(names) for line in record.lines)

