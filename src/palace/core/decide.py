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
about yet, and a moment, once every batch is done. A run completes over it. It
asks about no more of the batches that wait once too many of them were refused
once more, so that a model which can decide about none costs each run a few of
them, and leaves the rest to the next.

A request that is not valid is an answer that was refused, where the run had
any answer to a call of these two. Where it had none, nobody can tell whether
the batch or the provider is why. So what came of such a call is held back
until one is answered, and is stored then. Where none is, the run fails, and
all of it is asked about anew by the next; but where all of it waits in the
memory already, nothing is lost by it, and the run completes."""

from collections import deque
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from typing import Any

from palace.core import gathered, limits
from palace.core.answers import DECIDE, DECIDE_EVENT
from palace.core.decided import (
    EVENTS,
    FUNCTION,
    Decision,
    MomentsLeft,
    Piece,
    due,
)
from palace.core.deciding import ToDecide
from palace.core.events import written
from palace.core.joins import ToJoin, calls_of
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
from palace.core.versions import Clock
from palace.ports.db import Moment, NewStep, RunFailure, Unit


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
        refused = unit.refused_episodes()
        return bool(due(refused, provider, model)) or any(
            gathered.due_moments(unit, unit.consolidated() or 0, {
                each.place.episode for each in refused if each.not_taken},
                provider, model))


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

    def work(self) -> None:
        # A stop may have come just after the last that was refused.
        self._see_whether_to_go_on()
        for each in self._decided.unwritten():
            self._write_events(each)
            self._see_whether_to_go_on()
        self._decide_all()
        self._see_to_moments()
        self._see_whether_to_go_on(at_the_end=True)

    def take_up(self) -> None:
        """Do the step that has ended the service: a batch, with its halves
        and its events, the events that are left of a decision, or the
        moments. What is held back of it is asked about again in its turn,
        once the messages are read."""
        counted = self._running.is_counted
        for each in self._decided.unwritten():
            if counted(self._decided.next_call(each, ())):
                self._write_events(each)
        if counted(MomentsLeft()):
            self._see_to_moments()
        self._left = deque(self._running.counted_first(self._left))
        if self._left and counted(self._left[0]):
            self._decide_all(len(self._left) - 1)

    def _decide_all(self, until: int = 0) -> None:
        """Have the batches that are left decided about, the first first, until
        no more than so many are. Those that are asked about again stand last,
        and are left for the next run once too many of them were refused once
        more."""
        while len(self._left) > until and not (
                self._left[0].again and
                too_many(*self._decided.refused(self._left, again=True))):
            piece = self._left.popleft()
            self._begin(piece, 1)
            self._left.extendleft(reversed(self._decide(piece)))

    def _decide(self, piece: Piece) -> Sequence[Piece]:
        """Have a batch decided about, and store what came of it, its events
        too. Returns the halves that are to be asked about in its place, where
        every answer was refused and it can be cut."""
        asked = gathered.to_decide(self._running, self._decided,
                                   piece.episodes)
        answer, not_taken = self._answer(FUNCTION, asked, DECIDE)
        if answer is None and (halves := piece.halves()):
            return halves
        decision = piece.decided(answer, asked.stands(answer), not_taken)
        # Where a batch is refused, what stood beside it was not looked for.
        self._store(decision, () if answer is None else asked.around.moments,
                    piece.batch, piece.again)
        self._see_whether_to_go_on()
        self._write_events(decision)
        return ()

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
               about: Any, waits: bool) -> None:
        self._keep(decision.step, partial(
            _write, run=self._running.run.number, decision=decision,
            moments=moments), about, waits)
        self._decided.add(decision)

    def _keep(self, step: NewStep, write: Callable[[Unit], None],
              about: Any, waits: bool = False) -> None:
        """Store what came of a call, and before it what was held back, or
        hold it back itself while no call was answered. waits is whether what
        it is about waits in the memory already."""
        self._held.setdefault(about, []).append((step, write))
        self._here_alone |= not waits
        if self._running.had_answer(Decide.names):
            for each in (each for held in self._held.values()
                         for each in held):
                self._running.store(*each)
            self._held.clear()
            self._here_alone = False

    @property
    def _takes_none(self) -> bool:
        """Whether the provider is taken for one that takes no request: so
        many things in a row were asked about, and nothing was answered."""
        return len(self._held) >= limits.UNANSWERED

    def _write_events(self, decision: Decision) -> None:
        """Have the events of a decision's joins written, all together or in
        as many calls as they need. A join that is refused with others is
        asked about once more by itself, and one that is refused by itself is
        left."""
        while not self._takes_none and (joins := gathered.to_join(
                self._running, self._decided.joins_left(decision))):
            names = gathered.parties(self._running)
            left = deque((call, limits.ATTEMPTS) for call in calls_of(
                [join for join, _ in joins.values()]))
            while left and not self._takes_none:
                together, attempts = left.popleft()
                step = self._decided.next_call(
                    decision, [each.number for each in together])
                self._begin(step, len(left) + 1)
                asked = ToJoin(together, names,
                               self._running.run.day_start.hour)
                answer, _ = self._answer(EVENTS, asked, DECIDE_EVENT,
                                         attempts)
                if answer is None and len(together) > 1:
                    left.extendleft(((each,), 1)
                                    for each in reversed(together))
                    continue
                stored = step.answered(answer)
                self._keep(stored, partial(
                    self._join, asked=asked, answer=answer,
                    events={number: event for number, (_, event)
                            in joins.items()}), step)
                self._decided.add_events(stored)

    def _join(self, unit: Unit, asked: ToJoin, answer: Any,
              events: dict[int, int | None]) -> None:
        """Write what an answer states of each join that is one thing, as the
        next version of its event, or as a new one."""
        if answer is None:
            return
        stated = asked.stated(answer)
        for join in asked.joins:
            if states := stated[join.number]:
                written(unit, self._clock, EVENTS, *states,
                        [each.number for each in join.joining],
                        events[join.number])

    def _see_whether_to_go_on(self, at_the_end: bool = False) -> None:
        """Raises RunFailed where the provider takes no request, by what is
        held back, of which nothing may be left at the end that is nowhere
        else; and, by what is stored, where the batches are too many, of those
        that are asked about for the first time, that nothing could be kept
        of."""
        if self._takes_none or at_the_end and self._here_alone:
            raise RunFailed(RunFailure(
                PROVIDER_UNAVAILABLE,
                f"The provider {NOT_VALID}, as often as it was asked which of "
                f"the things in the conversation are the same."))
        refused, batches = self._decided.refused(self._left, again=False)
        if too_many(refused, batches):
            raise RunFailed(RunFailure(
                OUTPUT_REFUSED,
                f"{self._running.model_named()} could not tell which of the "
                f"things in the conversation are the same: about {refused} "
                f"of {batches:,} groups of them it gave nothing that "
                f"can be kept, so that another model may be needed."))


def _write(unit: Unit, run: int, decision: Decision,
           moments: Sequence[Moment]) -> None:
    """Write of the moments that their episodes were looked for, and those
    that were found; and the requests that wait. Of what was refused write
    that it waits to be asked about again, and of what was answered that it
    does no more."""
    versions = {each.number: each.version for each in moments}
    if decision.answer is None:
        for number, version in versions.items():
            unit.refuse_moment(run, number, version)
        if decision.batch:
            unit.refuse_episodes(run, decision.batch[0], decision.episodes,
                                 decision.not_taken)
    else:
        for number, version in versions.items():
            unit.give_moment(number, version)
        unit.decided_about(decision.episodes)
    for each in decision.kept["moments"]:
        unit.link_moment(each["moment"], versions[each["moment"]],
                         each["episodes"])
    for episode in decision.kept["pending"]:
        unit.leave_pending(episode)
