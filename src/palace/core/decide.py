"""decide and decide_event, which a run comes to once its messages are read. A
model says which episodes are one thing, a batch at a time, and writes what is
known of each such thing, which is an event.

A batch is finished before the next is begun, so that this is given the events
that the one before it wrote. Its decision is stored first, with the episodes
of its moments and the requests that wait, and then the events of its joins,
each call of decide_event in a step of its own. What of these ended the
service is taken up by itself before the messages are read, and all else comes
after them.

What is refused to the end waits in the memory and is asked about again by a
later run: a batch, once this one has asked about all that nobody has asked
about yet, and beside no moment, for which no episode is to wait; then a join;
and a moment, once every batch is done. A run completes over it. It asks about
no more of the batches that wait once thirty of their episodes were refused
once more, nor of the joins once thirty of them were, so that a model which can
do nothing with them costs each run so many calls, and leaves the rest to the
next.

What was decided about long since may be why a batch is not taken, as where
only the model before took it. A batch that is taken with nothing beside it is
not cut: what stood beside is halved until the one is found, which is given
beside nothing else that this provider and this model are asked about, and the
batch is then asked about with all the rest. Where no one of them is why, as
where two are taken only apart, or where a prompt is too long for the provider,
the batch waits whole, and is looked through again only for another provider or
another model. And a join is asked about without the episodes that its event
has already, where it is not taken beside them.

A request that is not valid is an answer that was refused, where the run had
any answer to a call of these two. Where it had none, nobody can tell whether
the batch or the provider is why. So what came of such a call is held back
until one is answered, and is stored then. Where none is, the run fails, and
all of it is asked about anew by the next; but where all of it waits in the
memory already, nothing is lost by it, and the run completes. In either case it
asks about no more after the third thing in a row.

Three limits of that are known. Three things in a row that are not valid for
their own words, however they are cut, hold up what stands behind them, as good
episodes, joins and new moments, for as long as nothing else is answered: one
fixed question before the third is held back would tell them from a provider
that takes nothing, and is not asked. The user's instructions stand beside
every batch, so that where they are not taken nothing is decided. And neither
they nor the people beside a batch, nor what stands beside a moment, is looked
through for why that is not taken."""

from collections import Counter, deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from functools import partial
from itertools import chain
from typing import Any

from palace.core import gathered, limits
from palace.core.answers import DECIDE, DECIDE_EVENT
from palace.core.candidates import Candidate
from palace.core.decided import (
    EVENTS,
    FUNCTION,
    Decision,
    MomentsLeft,
    Piece,
)
from palace.core.deciding import ToDecide
from palace.core.events import written
from palace.core.ids import EPISODE, number_of
from palace.core.joins import ToJoin, calls_of
from palace.core.references import names_of
from palace.core.running import (
    NOT_VALID,
    OUTPUT_REFUSED,
    PROVIDER_UNAVAILABLE,
    Function,
    NotTaken,
    Refused,
    RunFailed,
    Running,
    Step,
    too_many,
)
from palace.core.stale import flag_stale
from palace.core.versions import Clock
from palace.core.whose import begins_to_wait
from palace.ports.db import Event, Moment, NewStep, RunFailure, Unit


class Decide(Function):
    """clock gives the time that the version of an event is made at."""

    names = (FUNCTION, EVENTS)

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def work(self, running: Running) -> None:
        _Deciding(running, self._clock).work()

    def take_up(self, running: Running) -> None:
        _Deciding(running, self._clock).take_up()

    def is_due(self, unit: Unit, provider: str, model: str | None) -> bool:
        return gathered.is_due(unit, provider, model)


class _Deciding:
    """The work on what is left of a run, by what is stored of it."""

    def __init__(self, running: Running, clock: Clock) -> None:
        self._running = running
        self._clock = clock
        self._decided = gathered.decided(running)
        self._left = deque(self._decided.left())
        # What came of the calls that were not taken while none was answered,
        # by what each was about: a batch, a join or moments; and whether any
        # of it is nowhere but here.
        self._held: dict[Any, list[tuple[NewStep, Callable[[Unit], None]]]
                         ] = {}
        self._here_alone = False
        # Of how many of what stood beside each batch it was found that they
        # are why that was not taken.
        self._found: Counter[tuple[int, ...]] = Counter()

    def work(self) -> None:
        # A stop may have come just after the last that was refused.
        self._see_whether_to_go_on()
        for each in self._decided.unwritten():
            self._write_events(each)
            self._see_whether_to_go_on()
        self._decide_all()
        for each in self._decided.unwritten(again=True):
            self._write_events(each, again=True)
        self._see_to_moments()
        self._see_whether_to_go_on(at_the_end=True)

    def take_up(self) -> None:
        """Do the step that has ended the service: a batch, with its halves
        and its events, the events that are left of a decision, or those that
        are asked about again, or the moments. What is held back of it is asked
        about again in its turn, once the messages are read."""
        counted = self._running.is_counted
        for again in (False, True):
            for each in self._decided.unwritten(again):
                if counted(self._decided.next_call(each, ())):
                    self._write_events(each, again)
        if counted(MomentsLeft()):
            self._see_to_moments()
        self._left = deque(self._running.counted_first(self._left))
        if self._left and counted(self._left[0]):
            self._decide_all(len(self._left) - 1)

    def _decide_all(self, until: int = 0) -> None:
        """Have the batches that are left decided about, the first first, until
        no more than so many are. Those that are asked about again stand last,
        and are left for the next run once too many of their episodes were
        refused once more."""
        while len(self._left) > until and not self._takes_none and not (
                self._left[0].again and
                self._decided.refused_again() >= limits.AGAIN):
            piece = self._left.popleft()
            self._begin(piece, 1)
            self._left.extendleft(reversed(self._decide(piece)))

    def _decide(self, piece: Piece) -> Sequence[Piece]:
        """Have a batch decided about, and store what came of it, its events
        too. Returns the halves that are to be asked about in its place, where
        every answer was refused and it can be cut.

        One that is taken with nothing beside it is not cut: the one of that
        which is why is looked for, and it is asked about again without it.
        Once so many were found for one batch it waits for the next run, which
        goes on from there: one that waits already is due as it was. Where no
        one of them is why, it waits as it is, and is looked through no more by
        a run that calls the same."""
        asked, answer, not_taken = self._ask(piece)
        in_vain = self._decided.is_looked_through(piece)
        while not_taken and not in_vain and \
                self._found[piece.batch] < limits.BESIDE and \
                self._is_taken_alone(asked):
            if why := self._why(asked):
                self._leave_out(piece.batch, why)
                asked, answer, not_taken = self._ask(piece)
            else:
                in_vain = True
        crowded = not_taken and self._found[piece.batch] == limits.BESIDE
        in_vain = not_taken and in_vain
        whole = crowded or in_vain
        if answer is None and not whole and (halves := piece.halves()):
            return halves
        decision = self._store(
            piece.decided(answer, asked.stands(answer),
                          not_taken and not whole, in_vain),
            # Where a batch is refused, the episodes of the moments beside it
            # were not looked for.
            () if answer is None else asked.around.moments, piece.batch,
            waits=piece.again, as_it_was=piece.again and crowded)
        self._see_whether_to_go_on()
        self._write_events(decision)
        return ()

    def _ask(self, piece: Piece) -> tuple[ToDecide, Any, bool]:
        """What a call about a batch is given by now, and what _answer has for
        it."""
        asked = gathered.to_decide(self._running, self._decided, piece)
        return asked, *self._answer(FUNCTION, asked, DECIDE, piece.attempts)

    def _is_taken_alone(self, asked: ToDecide) -> bool:
        """Whether something stands beside a batch that was not taken, and it
        is taken with nothing beside it."""
        return bool(asked.beside) and \
            not self._is_not_taken(asked.beside_only(0, 0))

    def _why(self, asked: ToDecide) -> Candidate | None:
        """The one of what stands beside a batch for which that was not taken,
        found by halves, or None where no one of them is why. An answer that
        comes on the way is not kept, since what it was not given may be one
        thing with the batch."""
        stood = asked.beside
        first, end, seen = 0, len(stood), True
        while end - first > 1:
            middle = (first + end) // 2
            seen = self._is_not_taken(asked.beside_only(first, middle))
            first, end = (first, middle) if seen else (middle, end)
        # A half was not asked about itself where the one before it was taken.
        return stood[first] if seen or self._is_not_taken(
            asked.beside_only(first, end)) else None

    def _leave_out(self, batch: tuple[int, ...], why: Candidate) -> None:
        """Give what was found to be why a batch is not taken beside no other
        from now on, and say so at once."""
        self._found[batch] += 1
        event = isinstance(why, Event)
        self._running.leave_out([] if event else [why.number],
                                [why.number] if event else [])
        self._decided.leave_out(why)

    def _is_not_taken(self, asked: ToDecide) -> bool:
        _, not_taken = self._answer(FUNCTION, asked, DECIDE, 1)
        return not_taken

    def _see_to_moments(self) -> None:
        """Ask about the moments that no batch settled and that none to come
        goes with."""
        left = deque(gathered.about_moments(self._running, self._decided))
        while left and not self._takes_none:
            asked, attempts = left.popleft()
            self._begin(MomentsLeft(), len(left) + 1)
            answer, _ = self._answer(FUNCTION, asked, DECIDE, attempts)
            moments = asked.around.moments
            self._store(MomentsLeft().decided(answer, asked.stands(answer)),
                        moments, moments, waits=attempts == 1)

    def _begin(self, step: Step, left: int) -> None:
        """Begin a step, with so many calls left of what it is about, its own
        among them, beside the batches and what is to be stored yet. Of the
        batches that are asked about again only this one is known to be."""
        self._running.begin(step, left + sum(
            not each.again for each in self._left) + sum(
            map(len, self._held.values())))

    def _answer(self, function: str, asked: ToDecide | ToJoin,
                schema: Mapping[str, Any], attempts: int = limits.ATTEMPTS
                ) -> tuple[Any, bool]:
        """The model's answer, or None where every one was refused; and
        whether it is none since what was asked was not taken."""
        try:
            return self._running.ask(
                function, asked.prompt, schema,
                lambda answer, _: asked.wrong_with(answer), attempts,
                cut_when_too_much=False), False
        except Refused as error:
            return None, isinstance(error, NotTaken)

    def _store(self, decision: Decision, moments: Sequence[Moment],
               about: Any, waits: bool, as_it_was: bool = False) -> Decision:
        """Store a decision, and return it as it is stored."""
        decision = replace(decision, number=self._keep(decision.step, partial(
            _write, run=self._running.run.number, decision=decision,
            moments=moments, as_it_was=as_it_was), about, waits))
        self._decided.add(decision)
        return decision

    def _keep(self, step: NewStep, write: Callable[[Unit], None],
              about: Any, waits: bool) -> int | None:
        """Store what came of a call, and before it what was held back, and
        return the number of its step; or hold it back itself while no call
        was answered. waits is whether what it is about waits in the memory
        already."""
        if not self._running.had_answer(Decide.names):
            self._held.setdefault(about, []).append((step, write))
            self._here_alone |= not waits
            return None
        for held, writes in chain.from_iterable(self._held.values()):
            self._running.store(self._decided.numbered(held), writes)
        self._held.clear()
        self._here_alone = False
        return self._running.store(self._decided.numbered(step), write)

    @property
    def _takes_none(self) -> bool:
        """Whether the provider is taken for one that takes no request: so
        many things in a row were asked about, and nothing was answered."""
        return len(self._held) >= limits.UNANSWERED

    def _write_events(self, decision: Decision, again: bool = False) -> None:
        """Have the events of a decision's joins written, all together or in
        as many calls as they need. A join that is refused with others is
        asked about once more by itself, and one that is refused by itself
        waits. again is whether they are those that wait already, which are
        left for the next run once too many of them were refused once more."""
        def goes_on() -> bool:
            return not self._takes_none and not (
                again and self._decided.joins_refused_again() >= limits.AGAIN)

        while goes_on() and (joins := gathered.to_join(
                self._running, self._decided.joins_left(decision, again))):
            everybody = gathered.everybody(self._running)
            left = deque((call, limits.ATTEMPTS) for call in calls_of(
                [join for join, _ in joins.values()], names_of(everybody)))
            while left and goes_on():
                together, attempts = left.popleft()
                step = self._decided.next_call(
                    decision, [each.number for each in together])
                self._begin(step, len(left) + 1)
                asked, answer = self._ask_of_joins(ToJoin(
                    together, everybody, self._running.run.day_start.hour),
                    attempts)
                if answer is None and len(together) > 1:
                    left.extendleft(((each,), 1)
                                    for each in reversed(together))
                    continue
                stored = step.answered(answer)
                self._keep(stored, partial(
                    self._join, decision=decision.number, asked=asked,
                    answer=answer, events={number: event for number, (
                        _, event) in joins.items()}), step, waits=again)
                (self._decided.add_events_again if again else
                 self._decided.add_events)(stored)

    def _ask_of_joins(self, asked: ToJoin, attempts: int
                      ) -> tuple[ToJoin, Any]:
        """What a call about joins was given, and the answer about it. Where
        one join by itself was not taken, an episode that its event has may be
        why: so it is asked about once more without these, by what the event
        states and by what is to join it."""
        answer, not_taken = self._answer(EVENTS, asked, DECIDE_EVENT, attempts)
        if not_taken and len(asked.joins) == 1 and asked.joins[0].earlier:
            asked = replace(asked, joins=(asked.joins[0].without_earlier(),))
            answer, _ = self._answer(EVENTS, asked, DECIDE_EVENT, 1)
        return asked, answer

    def _join(self, unit: Unit, decision: int, asked: ToJoin, answer: Any,
              events: dict[int, int | None]) -> None:
        """Write what an answer states of each join that is one thing, as the
        next version of its event, or as a new one, which marks what rests on
        it and waits for a profile to take it in; and of the joins of the
        decision, by the number of its step, that those which were refused
        wait, and that those which were answered do no more."""
        stated = {} if answer is None else asked.stated(answer)
        for join in asked.joins:
            if answer is None:
                unit.refuse_join(self._running.run.number, decision,
                                 join.number)
                continue
            unit.answer_join(decision, join.number)
            if states := stated[join.number]:
                event, version = written(
                    unit, self._clock, EVENTS, *states,
                    [each.number for each in join.joining],
                    events[join.number])
                flag_stale(unit, event, version, self._running.run.number)
                begins_to_wait(unit, unit.event(event))

    def _see_whether_to_go_on(self, at_the_end: bool = False) -> None:
        """Raises RunFailed where the provider takes no request, by what is
        held back, of which nothing may be left at the end that is nowhere
        else; and, by what is stored, where the batches are too many, of those
        that are asked about for the first time, that nothing could be kept
        of."""
        if self._here_alone and (self._takes_none or at_the_end):
            raise RunFailed(RunFailure(
                PROVIDER_UNAVAILABLE,
                f"The provider {NOT_VALID}, as often as it was asked which of "
                f"the things in the conversation are the same."))
        refused, batches = self._decided.refused(self._left)
        if too_many(refused, batches):
            raise RunFailed(RunFailure(
                OUTPUT_REFUSED,
                f"{self._running.model_named()} could not tell which of the "
                f"things in the conversation are the same: about {refused} "
                f"of {batches:,} groups of them it gave nothing that "
                f"can be kept, so that another model may be needed."))


def _write(unit: Unit, run: int, decision: Decision,
           moments: Sequence[Moment], as_it_was: bool) -> None:
    """Write of the moments that their episodes were looked for, and those
    that were found; the pair that each episode changes; and the requests that
    wait. Of what was refused write that it waits to be asked about again,
    unless it waits as it was, and of what was answered that it does no more,
    but may begin to wait for a profile to take it in. An episode of a join
    does so too until its event is written."""
    versions = {each.number: each.version for each in moments}
    if decision.answer is None:
        for number, version in versions.items():
            unit.refuse_moment(run, number, version)
        if decision.batch and not as_it_was:
            unit.refuse_episodes(run, decision.batch[0], decision.episodes,
                                 decision.not_taken, decision.looked_through)
    else:
        for number, version in versions.items():
            unit.give_moment(number, version)
        unit.decided_about(decision.episodes)
    for each in decision.kept["moments"]:
        unit.link_moment(each["moment"], versions[each["moment"]],
                         each["episodes"])
    for pair in decision.kept["relationships"]:
        for episode in pair["because"]:
            unit.name_pair(number_of(EPISODE, episode), pair["first"],
                           pair["second"])
    for episode in decision.kept["pending"]:
        unit.leave_pending(episode)
    if decision.answer is not None:
        # Once the pair is said of each, by which it may be theirs.
        for number in decision.episodes:
            begins_to_wait(unit, unit.episode(number))
