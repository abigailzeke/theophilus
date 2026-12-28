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
from palace.core.candidates import SEARCHED, Found, Sought, chosen, sought
from palace.core.decided import EVENTS, FUNCTION, Decided, due
from palace.core.deciding import Day, ToDecide, beside, the_day
from palace.core.episodes import place_of
from palace.core.joins import Join, LeftOut, Stated, earlier_given
from palace.core.lines import fitting, moment_line, names_of_the_parties
from palace.core.running import Running, due_again
from palace.core.standing import joins_that_stand
from palace.ports.db import Episode, Moment, Unit


def decided(running: Running) -> Decided:
    """The episodes of the run, and what is decided of them so far; and those
    that wait since they were refused."""
    run, episodes, after = running.run, [], None
    while found := running.read(lambda unit: unit.episodes_of_run(
            run.number, most=limits.RUN_EPISODES, after=after)):
        episodes += found
        after = place_of(found[-1])
    *held, refused = running.read(lambda unit: (
        unit.covered(run.number, segments.FUNCTION),
        unit.stored(run.number, FUNCTION),
        unit.stored(run.number, EVENTS), unit.refused_episodes()))
    beside = [each for message in dict.fromkeys(
        each.place.message for each in due(refused, run.provider, run.model))
        for each in running.read(lambda unit: unit.episodes_at(message))]
    return Decided(run, episodes, *held, refused, beside)


def to_decide(running: Running, so_far: Decided, batch: Batch) -> ToDecide:
    """What a call of decide is given of a batch. What was not taken is given
    beside none: an episode, or a moment that was refused by itself, which is
    asked about so again."""
    read = running.read
    people = read(lambda unit: unit.people())
    named = {number for each in batch for number in each.entities}
    related = read(lambda unit: unit.relationships(named))
    moments, refused, instructions = read(lambda unit: (
        unit.open_moments(so_far.read_to), unit.refused_moments(),
        unit.instructions()))
    numbers = {each.number for each in batch}
    around = beside(
        batch, people, related,
        [each for each in moments if each.number not in refused and
         so_far.goes_with(each) in numbers],
        instructions.text if instructions else "")
    before = read(lambda unit: unit.episodes_of_days(
        {each.day for each in batch}, place_of(batch[0])))
    day = the_day(around, [each for each in before
                           if not so_far.is_left(each.number) and
                           each.number not in so_far.not_taken])
    loose, events = day.no_candidates(read(lambda unit: {
        number: unit.event(number).episodes for number in day.events}))
    to_come = so_far.to_come()
    left_out = loose | to_come.numbers | so_far.not_taken
    found = [read(lambda unit: _found(
        unit, each, to_come.places, events, left_out))
        for each in (sought(episode, people) for episode in batch)]
    return ToDecide(around, day, chosen(found, day.room))


def due_moments(unit: Unit, read_to: int, not_taken: Collection[int],
                provider: str, model: str | None, run: int | None = None
                ) -> tuple[list[Moment], list[Moment]]:
    """The moments that a run which calls this provider and this model asks
    about, of those that were kept by the message read_to: those that nobody
    has asked about by themselves, and those that were refused so and are
    asked about again. run is the run's number, once it is there. One before
    which no episode stands, but for those that were not taken, is not asked
    about."""
    refused = unit.refused_moments()
    moments = [each for each in unit.open_moments(read_to)
               if unit.episodes_before(each.last_message, most=1,
                                       without=not_taken)]
    return ([each for each in moments if each.number not in refused],
            [each for each in moments
             if (last := refused.get(each.number)) and last.run != run and
             due_again(last, provider, model)])


def about_moments(running: Running, so_far: Decided
                  ) -> list[tuple[ToDecide, int]]:
    """What the calls are given that ask about moments alone, each with how
    often its answer is asked for: those that no batch which is still to come
    goes with, as many in each call as have room, beside the episodes that
    stand nearest before them, whichever run made these, but for those that
    were not taken. One that was refused before is asked about again once, in
    a call of its own, so that none of them is why another is refused."""
    run = running.run
    new, again = ([each for each in moments
                   if not so_far.is_left(so_far.goes_with(each))]
                  for moments in running.read(lambda unit: due_moments(
                      unit, so_far.read_to, so_far.not_taken, run.provider,
                      run.model, run.number)))
    together = []
    while new:
        count = fitting(map(moment_line, new), limits.MOMENTS_GIVEN)
        together.append((new[:count], limits.ATTEMPTS))
        new = new[count:]
    together += [([each], 1) for each in again]
    people = running.read(lambda unit: unit.people()) if together else []
    asked = []
    for moments, attempts in together:
        nearest = [running.read(lambda unit: unit.episodes_before(
            each.last_message, most=limits.BATCH, without=so_far.not_taken))
            for each in moments]
        around = beside(_in_turn(nearest), people, (), moments, "")
        asked.append((ToDecide(around, Day((), False, 0), ()), attempts))
    return asked


def parties(running: Running) -> dict[str, str]:
    """What the user and the agent are called, by their roles."""
    return names_of_the_parties(running.read(lambda unit: unit.entities()))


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


def _found(unit: Unit, by: Sought, to_come: Mapping, events: Collection[int],
           episodes: Collection[int]) -> Found:
    """What the three searches for one episode find, but for these events and
    these episodes, and for those to come."""
    return Found(
        unit.events_by_words(by.words, most=SEARCHED, without=events),
        unit.episodes_by_words(by.words, most=SEARCHED, to_come=to_come,
                               without=episodes),
        unit.by_name(by.people, by.mentions, most=SEARCHED, to_come=to_come,
                     without_events=events, without_episodes=episodes))


def _in_turn(nearest: Sequence[Sequence[Episode]]) -> Batch:
    """The nearest of each, then the second nearest of each, and so on, as
    many as a batch has, in the order of the log."""
    held = {each.number: each for together in zip_longest(*nearest)
            for each in together if each is not None}
    return tuple(sorted([*held.values()][:limits.BATCH], key=place_of))
