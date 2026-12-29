"""update_entity_profile and update_relationship_profile, which a run comes to
once all is decided about. A model brings each profile up to date with what
lasts, by edits of single passages, a profile at a time.

A profile that takes something in is told of it in as many calls as that needs,
each from the version that the one before it wrote: people first, by their
numbers, and then pairs. What was refused to a run before is asked about after
all of that, with nothing new beside it. Then the profiles are made again that
have nothing to take in, and that something has changed under, so many in one
run, the one first that rests on what was said last. The others stay marked,
and are left for the next.

Each call is a step. In one transaction with it go the version, with what this
rests on, and that what it was told of waits no more. The first version of two
makes their relationship. No version is written where nothing changes, unless
the profile was marked: the next version has no mark, but for what is not
answered for yet. A name that an answer gives a person is written in their own
row, and makes no version by itself.

What is refused to the end is asked about in halves, as a batch of the deciding
is. What is refused still waits in the memory, and marks the profile, where it
has one: the next run asks about it once more, down to one thing by itself, and
from then on each other provider or model does once. A run completes over it,
and asks about no more of it once thirty such things were refused once more.

A run fails where too many of the profiles that it asks about for the first
time are refused something, so that its user is told of a model that cannot do
it. But that is said once. The next run that calls the same model counts none
of them and completes, whatever it is refused: what waits does so all the
same, and four profiles that no model can bring up to date keep no other from
what is new.

A call that came to its deadline is not made again as it is, since less may be
answered in time; and neither is one that is not valid. But one slow profile is
to end no run, and a provider that answers nothing to hold up none for long. So
what had no answer is cut only once something else has had one, which shows
that the provider gives them, or once nothing else is left to ask about. Where
three profiles in a row had none the run fails, and nothing is said of them, so
that the next asks about them as new; but where all of these waited already,
nothing is lost by it, and the run completes. What is not valid in a run of
which no call was answered is taken so too, whatever is left to ask about.

What was late though it was asked about by itself is asked about at every run,
until there is an answer: that it was says nothing of it, and a provider that
hung may answer by now. It comes after all else, so that it neither holds up
nor ends anything, that of one profile in one call, which is not cut where it
is late again, and that first which was tried longest ago. So a profile that is
always late costs each run one call."""

from collections import deque
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import chain
from typing import Any

from palace.core import limits, owed
from palace.core.limits import ProfileTokens
from palace.core.owed import (
    NAMES,
    By,
    Thing,
    in_order,
    plans_passed,
    source_of,
    what_waits,
)
from palace.core.running import (
    LATE,
    NOT_VALID,
    OUTPUT_REFUSED,
    PROVIDER_UNAVAILABLE,
    Function,
    NotValid,
    Refused,
    RunFailed,
    Running,
    Unanswered,
    too_many,
)
from palace.core.times import day_of
from palace.core.updating import ToUpdate, Updated, renamed, to_update
from palace.core.versions import Clock, made_now
from palace.ports.db import (
    At,
    Entity,
    NewStep,
    Pair,
    Person,
    Run,
    RunFailure,
    Unit,
    Whose,
)

# The answer of an update that changes nothing.
_NOTHING = {"edits": [], "name": None, "other_names": None, "line": None,
            "left_out": []}


@dataclass(frozen=True)
class Piece:
    """What a profile is told of in one call, or in as many as that needs.
    again is whether all of it was refused to a run before, was_late whether
    each thing of it was late then by itself, and is_remade whether nothing of
    it waits to be taken in. cuts is how often it was cut since it was
    refused."""

    of: Whose
    things: tuple[Thing, ...]
    again: bool = False
    was_late: bool = False
    is_remade: bool = False
    cuts: int = 0

    @property
    def at(self) -> At:
        return At(NAMES[len(self.of) - 1], whose=self.of)

    def holds(self, at: At) -> bool:
        return at == self.at

    @property
    def attempts(self) -> int:
        """How often its answer is asked for: a half's once."""
        return 1 if self.cuts else limits.ATTEMPTS

    def halves(self, why: str | None) -> tuple["Piece", ...]:
        """The two that are asked about in its place once it is refused, or
        none where it is not to be cut again. why is what the provider did
        where there was no answer, or None where there was one."""
        if len(self.things) < 2 or self.was_late and why == LATE or \
                self.cuts == limits.CUTS and not self.again:
            return ()
        middle = (len(self.things) + 1) // 2
        return tuple(replace(self, things=half, cuts=self.cuts + 1)
                     for half in (self.things[:middle], self.things[middle:]))

    def step(self, answer: Any) -> NewStep:
        """What is stored of it. answer is the model's, or None where every
        one was refused."""
        told = {name: [each.id for each in self.things
                       if each.is_changed is changed]
                for name, changed in (("changed", True), ("new", False))}
        return NewStep(self.at.function, None, None, None, None, {
            **told, "answer": answer, "again": self.again,
            "remade": self.is_remade}, whose=self.of)


class Update(Function):
    """tokens is the most of each profile, and clock gives the time that a
    version of one is made at."""

    names = NAMES

    def __init__(self, tokens: ProfileTokens, clock: Clock) -> None:
        self._tokens = tokens
        self._clock = clock

    def work(self, running: Running) -> None:
        _Updates(running, self._tokens, self._clock).work()

    def take_up(self, running: Running) -> None:
        _Updates(running, self._tokens, self._clock).take_up()

    def is_due(self, unit: Unit, provider: str, model: str | None) -> bool:
        return owed.is_due(unit, provider, model)


class _Updates:
    """The work on the profiles that is left of a run, by what waits and by
    what the run has stored of it."""

    def __init__(self, running: Running, tokens: ProfileTokens,
                 clock: Clock) -> None:
        self._running = running
        self._read = running.read
        self._tokens = tokens
        self._clock = clock
        run, hour = running.run, running.run.day_start.hour
        self._by = By(run.provider, run.model, run.number,
                      day_of(run.requested, hour), hour)
        self._may_fail = not _failed_so(self._read(
            lambda unit: unit.run_before(run.number)), run)
        self._left: deque[Piece] = deque()
        # What had no answer since something else had one, by whose profile it
        # is of, each beside what the provider did.
        self._unanswered: dict[Whose, list[tuple[Piece, str]]] = {}
        # Of each profile what marks its next version, unless it is answered
        # for by then: what has changed under it, and what was refused.
        self._marks: dict[Whose, dict[str, Thing]] = {}
        # The profiles that this run asked about for the first time, and those
        # of these that it was refused something of; those that it has made
        # again; and how many things were refused to it once more.
        self._asked: set[Whose] = set()
        self._refused: set[Whose] = set()
        self._remade: set[Whose] = set()
        self._refused_again = 0
        for name in NAMES:
            for stored in self._read(
                    lambda unit: unit.stored(run.number, name)):
                if stored.run == run.number:
                    self._count(stored.step)

    def _count(self, step: NewStep) -> None:
        held, refused = step.answer, step.answer["answer"] is None
        if held["remade"]:
            self._remade.add(step.whose)
        if held["again"]:
            self._refused_again += refused * (
                len(held["changed"]) + len(held["new"]))
            return
        self._asked.add(step.whose)
        if refused:
            self._refused.add(step.whose)

    def work(self) -> None:
        self._left.extend(self._that_take_in())
        # A stop may have come just after the last that was refused.
        self._see_whether_to_go_on()
        self._make_all()
        self._left.extend(self._to_make_again())
        self._make_all()
        self._see_to_unanswered()
        self._left.extend(self._that_were_late())
        self._make_all()
        self._see_to_unanswered()

    def take_up(self) -> None:
        """Do what is left of the profile whose update has ended the service.
        What has no answer is asked about again in its turn."""
        self._left.extend(filter(self._running.is_counted, (
            *self._that_take_in(), *self._to_make_again(),
            *self._that_were_late())))
        self._make_all()

    # What there is to ask about.

    def _that_take_in(self) -> list[Piece]:
        """What is asked about of the profiles that take something in: of each
        what nobody has asked about; and after all of that what was refused
        before."""
        new, again = [], []
        for of, waits in what_waits(self._read).items():
            told, passed = self._owed(of, waits)
            if not told.takes_in:
                continue
            if told.unasked:
                new.append(_piece(of, passed, told.unasked))
                passed = ()
            if told.again:
                again.append(_piece(of, passed, told.again, again=True))
        return new + again

    def _to_make_again(self) -> list[Piece]:
        """What has changed under the profiles that take nothing in, of as
        many as a run makes again, those among them that a stop left half
        done. One that nothing is left to be told of is written as it stands,
        since something marks it still."""
        waits, pieces = what_waits(self._read), []
        room = limits.MADE_AGAIN - len(self._remade)
        for of in self._read(lambda unit: unit.marked()):
            begun = of in self._remade
            if not (room or begun):
                continue
            told, passed = self._owed(of, waits.get(of, ()))
            if told.is_due and not told.takes_in:
                pieces.append(_piece(of, passed, told.unasked or told.again,
                                     again=bool(told.again), is_remade=True))
                room -= not begun
        return pieces

    def _that_were_late(self) -> list[Piece]:
        """What was late before as it was asked about by itself, that of each
        profile together: that first which was tried longest ago, so that none
        of it waits for ever behind the rest."""
        waits, pieces = what_waits(self._read), []
        refused = self._read(lambda unit: unit.refused_profiles())
        for of in dict.fromkeys((*waits, *refused)):
            if not any(each and each.late for each in (refused.get(of), *(
                    thing.refusal for thing in waits.get(of, ())))):
                continue
            told, passed = self._owed(of, waits.get(of, ()))
            if told.late:
                pieces.append(_piece(
                    of, passed, told.late, again=True, was_late=True,
                    is_remade=not any(each.waits for each in told.late)))
        return sorted(pieces, key=lambda piece: min(
            each.refusal.run for each in piece.things if each.refusal))

    def _owed(self, of: Whose, waits: Sequence[Thing]
              ) -> tuple[owed.Owed, tuple[Thing, ...]]:
        """What a profile has still to be told, and the plans whose day has
        passed. What of it marks the profile is kept."""
        def ask(unit: Unit) -> tuple[owed.Owed, tuple[Thing, ...]]:
            told = owed.owed(unit, of, waits, self._by)
            return told, plans_passed(unit, of, self._by, told.things)

        told, passed = self._read(ask)
        self._marks[of] = {each.id: each for each in (*passed, *told.things)
                           if each.is_changed or each.refusal}
        return told, passed

    # The calls.

    @property
    def _takes_none(self) -> bool:
        """Whether the provider is taken for one that gives no answer: so many
        profiles in a row were asked about, and there was none."""
        return len(self._unanswered) >= limits.UNANSWERED

    def _make_all(self) -> None:
        """Have all that is left asked about, the first first, and then what
        had no answer in halves. What was refused before is left for the next
        run once too much of it was refused once more."""
        while (self._left or self._cut_unanswered()) and \
                not self._takes_none:
            piece = self._left.popleft()
            if not piece.again or self._refused_again < limits.AGAIN:
                self._make(piece)

    def _make(self, piece: Piece) -> None:
        """Have the model bring a profile up to date with as much as one call
        has room for, and store what came of it."""
        asked = self._to_update(piece)
        told = len(asked.records)
        if told < len(piece.things):
            self._left.appendleft(replace(piece, things=piece.things[told:]))
            piece = replace(piece, things=piece.things[:told])
        self._running.begin(piece, 1 + sum(map(len, self._unanswered.values())
                                           ) + sum(not each.again
                                                   for each in self._left))
        if not piece.things:
            self._store(piece, asked, _NOTHING)
            return
        try:
            answer = self._ask(asked, piece.attempts)
        except Refused as error:
            if why := self._had_no_answer(error):
                self._unanswered.setdefault(piece.of, []).append((piece, why))
                return
            self._refuse(piece)
        else:
            self._store(piece, asked, answer)
        # The provider answers, and what it gave no answer about is why.
        had_none, self._unanswered = self._unanswered, {}
        for each, why in reversed([*chain.from_iterable(had_none.values())]):
            self._refuse(each, why)

    def _to_update(self, piece: Piece) -> ToUpdate:
        """What a call is given of what a profile is told, as much as it has
        room for."""
        people = self._read(lambda unit: unit.people())
        pair = self._read(lambda unit: unit.pair_of(*piece.of)) \
            if len(piece.of) > 1 else None
        changed, new = ([each.record for each in piece.things
                         if each.is_changed is changed]
                        for changed in (True, False))
        return to_update(piece.of, pair, people, changed, new,
                         self._most_of(piece.of, people), self._by.today)

    def _most_of(self, of: Whose, people: Iterable[Person]) -> int:
        """The most tokens of a profile, by whose it is."""
        roles = {each.entity.role for each in people
                 if each.entity.number in of}
        most = self._tokens
        return next((tokens for parties, tokens in (
            ({"user"}, most.user), ({"agent"}, most.agent),
            ({"user", "agent"}, most.parties)) if parties == roles),
            most.other)

    def _ask(self, asked: ToUpdate, attempts: int) -> Any:
        return self._running.ask(
            asked.function, asked.prompt, asked.schema,
            lambda answer, _: asked.wrong_with(answer), attempts,
            cut_when_too_much=True)

    def _had_no_answer(self, error: Refused) -> str | None:
        """What the provider did where a call had no answer, or None where it
        had one. A request that is not valid had none in a run of which no
        call was answered, since nobody can tell whether it or the provider is
        why."""
        if isinstance(error, Unanswered):
            return LATE
        return NOT_VALID if isinstance(error, NotValid) and \
            not self._running.was_answered else None

    def _refuse(self, piece: Piece, why: str | None = None) -> None:
        """Have what was refused asked about in halves, or say that it waits
        where it is not cut. why is as halves has it."""
        halves = piece.halves(why)
        self._left.extendleft(reversed(halves))
        if not halves:
            self._store(piece, None, None, why == LATE and (
                piece.was_late or len(piece.things) == 1))

    def _cut_unanswered(self) -> bool:
        """Have what had no answer asked about in halves, where nothing else
        is left that could show whether the provider gives any. Returns
        whether there was anything to cut."""
        held = [*chain.from_iterable(self._unanswered.values())]
        halves = [half for each, why in held for half in each.halves(why)]
        if halves:
            self._unanswered = {}
            for each, why in held:
                if not each.halves(why):
                    self._unanswered.setdefault(each.of, []).append(
                        (each, why))
            self._left.extend(halves)
        return bool(halves)

    # What comes of them.

    def _store(self, piece: Piece, asked: ToUpdate | None, answer: Any,
               late: bool = False) -> None:
        told = {each.id: each for each in piece.things}
        marks = {id: each for id, each in self._marks[piece.of].items()
                 if id not in told}
        step = piece.step(answer)
        self._running.store(step, partial(
            self._write_refused, piece=piece, late=late
            ) if answer is None else partial(
            self._write, piece=piece, asked=asked, answer=answer,
            marks=marks.values()))
        self._marks[piece.of] = {**marks, **told} if answer is None else marks
        self._count(step)
        if answer is None:
            self._see_whether_to_go_on()

    def _write(self, unit: Unit, piece: Piece, asked: ToUpdate, answer: Any,
               marks: Collection[Thing]) -> None:
        """Write what an answer makes of a profile, as the next version of
        what that is now, and that what it was told of waits no more; and what
        a person is called, where it says so. What the profile has still to be
        told marks that version. Where nothing of the profile changes there is
        none, unless it was marked."""
        unit.wait_no_more(**_that_wait(piece.things))
        of, there = piece.of, _profile_of(unit, piece.of)
        if isinstance(there, Entity) and (called := renamed(there, answer)):
            unit.rename(there.number, *called)
        stands = there.profile if there else asked.profile
        made = replace(asked, profile=stands).made(answer)
        if made is None:
            if not there or not unit.is_marked(of, there.version):
                return
            made = Updated(stands, ())
        making = made_now(unit, self._clock, asked.function,
                          there and there.version)
        version = there.version + 1 if there else 1
        if there is None:
            unit.add_relationship(*of, made.profile, making)
        else:
            (unit.add_profile if isinstance(there, Entity) else
             unit.add_relationship_profile)(there.number, version,
                                            made.profile, making)
        unit.add_sources(of, version, [*map(source_of, made.sources)])
        for each in marks:
            unit.mark(of, each.source, self._running.run.number)
        if all(each.waits for each in marks):
            unit.answer_profile(of)

    def _write_refused(self, unit: Unit, piece: Piece, late: bool) -> None:
        """Write that what was refused waits, and have it mark the profile,
        where there is one."""
        run, of = self._running.run.number, piece.of
        unit.refuse_waiting(run, late=late, **_that_wait(piece.things))
        if not all(each.waits for each in piece.things):
            unit.refuse_profile(run, of, late)
        for each in piece.things if _profile_of(unit, of) else ():
            unit.mark(of, each.source, run)

    # Whether the run goes on.

    def _see_whether_to_go_on(self) -> None:
        """Raises RunFailed where the profiles are too many, of those that are
        asked about for the first time, that something of was refused, unless
        the run before this one failed so."""
        refused, of = len(self._refused), len(self._asked.union(
            each.of for each in (*self._left, *(
                each for each, _ in chain.from_iterable(
                    self._unanswered.values()))) if not each.again))
        if self._may_fail and too_many(refused, of):
            raise RunFailed(RunFailure(
                OUTPUT_REFUSED,
                f"{self._running.model_named()} could not bring the profiles "
                f"of the people in the conversation up to date: {refused} of "
                f"{of:,} of them still lack something, about which it gave "
                f"nothing that can be kept, so that another model may be "
                f"needed."))

    def _see_to_unanswered(self) -> None:
        """See to what had no answer to the end, once nothing is asked about
        any more. What was only late is refused as any other is, but where too
        many profiles in a row had none, by which nothing is asked about after
        that: then it is said of what was late before alone. Raises RunFailed
        where some of what nothing is said of did not wait already."""
        held = [*chain.from_iterable(self._unanswered.values())]
        hangs = self._takes_none
        for each, _ in [one for one in held if one[1] == LATE and (
                one[0].was_late or not hangs)]:
            self._refuse(each, LATE)
        if not hangs:
            held = [one for one in held if one[1] != LATE]
            self._unanswered = {}
        if any(not each.again for each, _ in held):
            why = ", or ".join(dict.fromkeys(why for _, why in held))
            raise RunFailed(RunFailure(
                PROVIDER_UNAVAILABLE,
                f"The provider {why}, as often as it was asked to bring the "
                f"profile of somebody in the conversation up to date."))


def _failed_so(before: Run | None, run: Run) -> bool:
    """Whether the run before one failed since too many profiles were refused,
    by the provider and the model that this one calls."""
    return before is not None and before.failure is not None and \
        before.failure.kind == OUTPUT_REFUSED and \
        before.at.function in NAMES and \
        (before.provider, before.model) == (run.provider, run.model)


def _piece(of: Whose, passed: Iterable[Thing], told: Iterable[Thing],
           **more: bool) -> Piece:
    """What a profile is told of, with the plans whose day has passed among
    what has changed under it."""
    return Piece(of, tuple(sorted((*passed, *told), key=in_order)), **more)


def _that_wait(things: Iterable[Thing]) -> dict[str, list[int]]:
    """The numbers of those of these that wait to be taken in, as the port
    has them."""
    waits = [each.source for each in things if each.waits]
    return {"episodes": [each.episode for each in waits
                         if each.episode is not None],
            "events": [each.event for each in waits
                       if each.event is not None]}


def _profile_of(unit: Unit, of: Whose) -> Entity | Pair | None:
    """Whom a profile is of, with its current version, or None for two who
    have none yet."""
    return unit.entity(*of) if len(of) == 1 else unit.pair_of(*of)
