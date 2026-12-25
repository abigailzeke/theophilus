"""What the memory holds for decide and decide_event, asked of the database
and put together into what one call is given.

A batch asks for much: three searches for each of its episodes, which in the
memory of a year come to some seconds. So a unit asks for little, for no more
than the three of one episode, and a tool that waits for its turn has it
before the next. No two units can differ in what they see, since nothing but
the run itself writes an episode or an event while it works."""

from collections.abc import Collection, Mapping, Sequence
from itertools import zip_longest
from typing import Any

from palace.core import limits, segments
from palace.core.batches import Batch
from palace.core.candidates import (
    SEARCHED,
    Found,
    GivenEvent,
    Sought,
    chosen,
    sought,
)
from palace.core.decided import EVENTS, FUNCTION, Decided, moments_of
from palace.core.deciding import (
    Day,
    OfTheDay,
    Related,
    ToDecide,
    beside,
    the_day,
)
from palace.core.episodes import place_of
from palace.core.joins import Join, LeftOut, Stated, earlier_given
from palace.core.lines import fitting, moment_line
from palace.core.running import Running
from palace.core.standing import joins_that_stand
from palace.ports.db import Episode, Event, Moment, Person, Unit


def decided(running: Running) -> Decided:
    """The episodes of the run, and what is decided of them so far."""
    run, episodes, after = running.run, [], None
    while found := running.read(lambda unit: unit.episodes_of_run(
            run.number, most=limits.RUN_EPISODES, after=after)):
        episodes += found
        after = place_of(found[-1])
    settled: set[tuple[int, int]] = set()
    for each in running.read(lambda unit: unit.completed(run.begins_after)):
        settled |= moments_of(each.number, running.read(
            lambda unit: unit.stored(each.number, FUNCTION)))
    return Decided(run, episodes, *running.read(lambda unit: (
        unit.covered(run.number, segments.FUNCTION),
        unit.stored(run.number, FUNCTION),
        unit.stored(run.number, EVENTS))), settled)


def to_decide(running: Running, so_far: Decided, batch: Batch) -> ToDecide:
    """What a call of decide is given of a batch."""
    read = running.read
    people = read(lambda unit: unit.people())
    named = {number for each in batch for number in each.entities}
    related = read(lambda unit: unit.relationships(named))
    moments, instructions = read(lambda unit: (
        _open_moments(unit, so_far), unit.instructions()))
    numbers = {each.number for each in batch}
    around = beside(
        batch, people, [Related(each.first, each.second, each.line, each.last)
                        for each in related],
        [each for each in moments if so_far.goes_with(each) in numbers],
        instructions.text if instructions else "")
    before = read(lambda unit: unit.episodes_of_days(
        {each.day for each in batch}, place_of(batch[0])))
    day = the_day(around, [OfTheDay(each, each.event) for each in before
                           if not so_far.is_left(each.number)])
    loose, events = day.no_candidates(read(lambda unit: {
        number: unit.event(number).episodes for number in day.events}))
    to_come = so_far.to_come()
    found = [read(lambda unit: _found(
        unit, each, to_come.places, events, loose | to_come.late))
        for each in (sought(episode, people) for episode in batch)]
    return ToDecide(around, day, chosen(found, day.room))


def about_moments(running: Running, so_far: Decided) -> list[ToDecide]:
    """What the calls are given that ask about moments alone: those that no
    batch which is still to come goes with, as many in each call as have room,
    beside the episodes that stand nearest before them, whichever run made
    these. One before which there is none is not asked about."""
    moments = [each for each in running.read(
        lambda unit: _open_moments(unit, so_far))
        if not so_far.is_left(so_far.goes_with(each))]
    nearest = {each.number: running.read(lambda unit: unit.episodes(
        newest=unit.newest_episode(), most=limits.BATCH,
        after=so_far.first_after(each), joined=True)) for each in moments}
    moments = [each for each in moments if nearest[each.number]]
    people = running.read(lambda unit: unit.people()) if moments else []
    asked = []
    while moments:
        count = fitting(map(moment_line, moments), limits.MOMENTS_GIVEN)
        around = beside(_in_turn([nearest[each.number]
                                  for each in moments[:count]]),
                        people, (), moments[:count], "")
        asked.append(ToDecide(around, Day((), False, 0), ()))
        moments = moments[count:]
    return asked


def parties(running: Running) -> list[Person]:
    """The user and the agent, by whose names decide_event calls them. Which
    episode named either last is not looked for, since that takes long and
    nothing there goes by it."""
    return [Person(each, None) for each in running.read(
        lambda unit: unit.entities()) if each.role]


def to_join(running: Running, joins: Mapping[int, Mapping[str, Any]]
            ) -> dict[int, tuple[Join, int | None]]:
    """What decide_event is given of each of these joins, by its number, with
    the number of its event, or None for one that is new. One that does not
    stand as things are is left out: an episode of it may be in another event
    by now, where one was restored between a run that failed and the run that
    finishes it."""
    episodes = running.read(lambda unit: {
        number: unit.episode(number) for join in joins.values()
        for number in join["episodes"]})
    held = {number: each.event for number, each in episodes.items()
            if each.event is not None}
    return {join["number"]: (running.read(lambda unit: _join(
        unit, join["number"], join["event"],
        [episodes[number] for number in join["episodes"]])), join["event"])
        for join in joins_that_stand(
            [{**join, "number": number} for number, join in joins.items()],
            episodes, held)}


def _join(unit: Unit, number: int, event: int | None,
          joining: Sequence[Episode]) -> Join:
    if event is None:
        return Join(number, None, (), tuple(joining))
    held = unit.event(event)
    has = len(held.episodes)
    given = earlier_given(has, len(joining))
    return Join(
        number, Stated(held.text, held.told_from, held.told_to),
        tuple(map(unit.episode, held.episodes[has - given:])),
        tuple(joining), LeftOut(has - given, unit.episode(held.episodes[0]),
                                held.days) if has > given else None)


def _open_moments(unit: Unit, so_far: Decided) -> list[Moment]:
    return [each for each in unit.moments_kept(*so_far.span)
            if so_far.is_open(each)]


def _found(unit: Unit, by: Sought, to_come: Mapping, events: Collection[int],
           episodes: Collection[int]) -> Found:
    """What the three searches for one episode find, but for these events and
    these episodes, and for those to come."""
    return Found(
        [_as_given(each) for each in unit.events_by_words(
            by.words, most=SEARCHED, without=events)],
        unit.episodes_by_words(by.words, most=SEARCHED, to_come=to_come,
                               without=episodes),
        [_as_given(each) if isinstance(each, Event) else each
         for each in unit.by_name(
             by.people, by.mentions, most=SEARCHED, to_come=to_come,
             without_events=events, without_episodes=episodes)])


def _as_given(event: Event) -> GivenEvent:
    return GivenEvent(event.number, event.lasting, event.days,
                      event.told_from, event.told_to, event.text)


def _in_turn(nearest: Sequence[Sequence[Episode]]) -> Batch:
    """The nearest of each, then the second nearest of each, and so on, as
    many as a batch has, in the order of the log."""
    held = {each.number: each for together in zip_longest(*nearest)
            for each in together if each is not None}
    return tuple(sorted([*held.values()][:limits.BATCH], key=place_of))
