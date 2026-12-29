"""What each profile has still to be told, asked of the database: what waits
to be taken in by it, and what is otherwise since of all that it rests on.

What waits goes to the profile that it belongs to as things are now. An
episode of a join that waits for its event is undecided still, and is passed
over until that is answered.

What is otherwise since is known by the marks of the current version, each of
which names what has changed under it: an event that the profile rests on, or
that has joined an episode which it does. It is given as it was, by what the
profile took in of it last, and as it is; and where it has gone to another
profile, with whom it is kept now is said beside. The marks are of one version,
so that a profile is told of nothing twice that it has answered for, though it
answered that nothing of it changes.

A plan whose day has passed since an update last made the profile is told of
once too, beside whatever else there is. By itself it is no reason to ask.

What was refused before is told apart from what nobody has asked about, and
what of it is due again from what is not. So is what was late as it was asked
about by itself, which says nothing of it: that is due at every run, until
there is an answer. The memory says so of each thing that waits, and of all
else that has changed under one profile together."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import chain
from typing import NamedTuple, TypeVar

from palace.core import limits
from palace.core.decided import joins_that_wait
from palace.core.episodes import place_of, start_hour
from palace.core.events import stands_at
from palace.core.lines import id_of
from palace.core.running import due_again
from palace.core.times import day_of
from palace.core.updating import (
    ENTITY_PROFILE,
    RELATIONSHIP_PROFILE,
    Record,
    changed,
    day_passed,
    is_past,
    joined_since,
    new,
)
from palace.core.whose import whose
from palace.ports.db import (
    Episode,
    Event,
    Place,
    Refusal,
    Source,
    Unit,
    Waiting,
    Whose,
)

# The functions that make a profile what it is: of one person, and of two.
NAMES = (ENTITY_PROFILE, RELATIONSHIP_PROFILE)

_Given = TypeVar("_Given")

# What work gives, in a unit that reads.
Read = Callable[[Callable[[Unit], _Given]], _Given]


class By(NamedTuple):
    """What asks: the provider and the model that it calls; the number of the
    run, or None while there is none yet; and the day that it asks on, with
    the hour that a day starts."""

    provider: str
    model: str | None
    run: int | None
    today: date
    start_hour: int

    def asks_again(self, refused: Refusal) -> bool:
        """Whether it asks about what was refused before, or was late. What
        a run was refused itself it leaves for the next."""
        return refused.run != self.run and (
            refused.late or due_again(refused, self.provider, self.model))


class Thing(NamedTuple):
    """What a profile is told of one event or of one episode: what a prompt
    gives of it; where it stands in the log; whether the profile says
    something by it already; whether it waits to be taken in by this profile;
    and by what it was refused last, or None where nobody has asked."""

    record: Record
    place: Place
    is_changed: bool
    waits: bool
    refusal: Refusal | None

    @property
    def id(self) -> str:
        return id_of(self.record.source)

    @property
    def source(self) -> Source:
        return source_of(self.record.source)


def source_of(thing: Event | Episode) -> Source:
    return Source(event=thing.number, version=thing.version) \
        if isinstance(thing, Event) else Source(episode=thing.number)


@dataclass(frozen=True)
class Owed:
    """What a profile has still to be told, what has changed first and then
    what is new, each in the order of the log: what nobody has asked about;
    what was refused, and is asked about again; what was late, and is so too,
    but after all else that a run has to do; and what is not asked about."""

    unasked: tuple[Thing, ...]
    again: tuple[Thing, ...]
    late: tuple[Thing, ...]
    left: tuple[Thing, ...]

    @property
    def things(self) -> tuple[Thing, ...]:
        return *self.unasked, *self.again, *self.late, *self.left

    @property
    def takes_in(self) -> bool:
        """Whether some of what is asked about in its turn waits to be taken
        in."""
        return any(each.waits for each in (*self.unasked, *self.again))

    @property
    def is_due(self) -> bool:
        """Whether a profile that is marked is made again in its turn: there
        is something to ask about, or nothing is left of what it was marked
        by."""
        return bool(self.unasked or self.again) or not (self.late or
                                                        self.left)


def is_due(unit: Unit, provider: str, model: str | None) -> bool:
    """Whether a run that calls this provider and this model would have a
    profile to bring up to date, though nothing is new."""
    # Whether the day of a plan has passed is no matter here.
    by = By(provider, model, None, date.max, start_hour(unit, 0))
    waiting = {_id_of(each): each for each in _waiting(unit)}
    if any(each.refusal is None or by.asks_again(each.refusal)
           for each in waiting.values()):
        return True
    refused = unit.refused_profiles()
    for of in unit.marked():
        if of in refused and not by.asks_again(refused[of]):
            continue
        causes = dict.fromkeys(map(_id_of, unit.marks(of)))
        waits = [each for each in _things(unit, (
            waiting[id] for id in causes if id in waiting))
            if whose(unit, each.record.source) == of]
        # Where all that marks it waits for it, none of that is due.
        if len(waits) < len(causes):
            told = owed(unit, of, waits, by)
            if told.is_due or told.late:
                return True
    return False


def refused_and_not_there(unit: Unit) -> int:
    """How many pairs were refused what waits for them, and have no profile
    yet that this could mark."""
    refused = [each for each in unit.waiting() if each.refusal]
    goes_to = {whose(unit, each.record.source)
               for each in _things(unit, refused)}
    return sum(of is not None and not _is_there(unit, of) for of in goes_to)


def what_waits(read: Read) -> dict[Whose, list[Thing]]:
    """What waits to be taken in, as what is new, in the order of the log, by
    whose profile it goes to: people by their numbers, and then pairs. A few
    are asked for at once, so that nobody waits long for all of them."""
    waiting = read(_waiting)
    held: dict[Whose, list[Thing]] = {}
    for start in range(0, len(waiting), limits.RUN_EPISODES):
        few = waiting[start:start + limits.RUN_EPISODES]
        for of, thing in read(lambda unit: [
                (whose(unit, each.record.source), each)
                for each in _things(unit, few)]):
            if of is not None:
                held.setdefault(of, []).append(thing)
    return {of: held[of] for of in sorted(held, key=lambda of: (len(of), of))}


def _waiting(unit: Unit) -> list[Waiting]:
    """What waits, but for what is undecided still."""
    undecided = {episode for join in joins_that_wait(
        unit, unit.refused_joins()) for episode in join["episodes"]}
    return [each for each in unit.waiting() if each.event is not None or
            each.place.episode not in undecided]


def _things(unit: Unit, waiting: Iterable[Waiting]) -> list[Thing]:
    return [Thing(new(unit.episode(each.place.episode) if each.event is None
                      else unit.event(each.event)),
                  each.place, False, True, each.refusal) for each in waiting]


def _id_of(each: Waiting | Source) -> tuple[bool, int]:
    """By what a thing that waits and the cause of a mark are one."""
    episode = each.place.episode if isinstance(each, Waiting) else \
        each.episode
    return (True, episode) if each.event is None else (False, each.event)


def owed(unit: Unit, of: Whose, waits: Iterable[Thing], by: By) -> Owed:
    """What a profile has still to be told, of which waits are what waits for
    it."""
    held = {each.id: each for each in waits}
    refused = unit.refused_profiles().get(of)
    for record in _otherwise(unit, of, by) if _is_there(unit, of) else ():
        waiting = held.get(id_of(record.source))
        thing = Thing(record, _place_of(unit, record.source), True,
                      waiting is not None,
                      waiting.refusal if waiting else refused)
        held[thing.id] = thing
    things = sorted(held.values(), key=in_order)
    before = [each for each in things if each.refusal]
    again = [each for each in before if by.asks_again(each.refusal)]
    return Owed(
        tuple(each for each in things if each.refusal is None),
        tuple(each for each in again if not each.refusal.late),
        tuple(each for each in again if each.refusal.late),
        tuple(each for each in before if not by.asks_again(each.refusal)))


def plans_passed(unit: Unit, of: Whose, by: By,
                 besides: Iterable[Thing]) -> tuple[Thing, ...]:
    """The plans that a profile rests on, each as it is told by now, whose day
    has passed since an update last made it, but for those that it is told of
    besides and those that are kept with somebody else."""
    made = unit.last_made(of, NAMES) if _is_there(unit, of) else None
    if made is None:
        return ()
    day, told = day_of(made, by.start_hour), {each.id for each in besides}
    return tuple(sorted((
        Thing(day_passed(each), _place_of(unit, each), True, False, None)
        for each in unit.told_until(of, day, by.today - timedelta(days=1))
        if id_of(each) not in told and whose(unit, each) == of and
        is_past(each, day, by.today, by.start_hour)), key=in_order))


def in_order(thing: Thing) -> tuple[bool, Place]:
    """A key by which what has changed comes before what is new, and each in
    the order of the log."""
    return not thing.is_changed, thing.place


def _is_there(unit: Unit, of: Whose) -> bool:
    """Whether the profile is there, as that of two may not be yet."""
    return len(of) == 1 or unit.pair_of(*of) is not None


def _otherwise(unit: Unit, of: Whose, by: By) -> Iterator[Record]:
    """What is otherwise since of what a profile rests on, by its marks. What
    marks it without that it rests on it waits, or has gone elsewhere since. A
    plan marks it that it was to be told of, and that is not answered for."""
    line = [source for _, source in unit.rests_on(of)]
    for id in dict.fromkeys(map(_id_of, unit.marks(of))):
        loose, number = id
        event = None if loose else unit.event(number)
        record = event and _changed(unit, of, line, event)
        if record is None and id in map(_id_of, line):
            plan = event or unit.episode(number)
            if is_past(plan, date.min, by.today, by.start_hour):
                record = day_passed(plan)
        if record is not None:
            yield record


def _changed(unit: Unit, of: Whose, line: Sequence[Source],
             event: Event) -> Record | None:
    """What a profile is told of an event by what it says of that already: as
    it took it in last, and by each episode which it took in by itself and
    that has joined the event since. None where it says the same by it still,
    or nothing. line are the sources of the profile, the last first."""
    goes_to = whose(unit, event)
    kept_with = None if goes_to == of else [
        unit.entity(number).profile.name for number in goes_to or ()]
    last = next((each.version for each in line
                 if each.event == event.number), None)
    was = None if last is None else unit.event(event.number, last)
    known = was.episodes if was else ()
    records = [joined_since(unit.episode(number), event, kept_with)
               for number in event.episodes if number not in known and
               Source(episode=number) in line]
    if was and was.version < event.version:
        records.append(changed(event, was.text, kept_with))
    return _as_one(records) if records else None


def _as_one(records: Sequence[Record]) -> Record:
    """All that is given of one event, as the last of these has that: as it
    was by each of the newest of them, and as it is."""
    newest = records[-limits.NEWEST_EPISODES:]
    return Record(newest[-1].source, (
        *(each.lines[0] for each in newest), *newest[-1].lines[1:]),
        tuple(dict.fromkeys(chain.from_iterable(
            each.ids for each in records))))


def _place_of(unit: Unit, thing: Event | Episode) -> Place:
    return place_of(unit.episode(stands_at(thing)))
