"""extract, the first function of a run: a model reads the messages, a segment
at a time, and writes down the episodes in them, with the people it meets for
the first time."""

from collections import deque
from collections.abc import Iterator, Sequence
from dataclasses import replace
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.answers import EXTRACT, wrong_with
from palace.core.episodes import written
from palace.core.known import Known, known
from palace.core.lines import end_line, message_line, part_line, size
from palace.core.quoting import on_one_line
from palace.core.running import (
    OUTPUT_REFUSED,
    PROVIDER_UNAVAILABLE,
    Function,
    Refused,
    RunFailed,
    Running,
    Unanswered,
)
from palace.core.segments import Read, Segment, parts_of, tried_again
from palace.core.templates import Template
from palace.core.times import as_told
from palace.core.versions import Clock, made_now
from palace.ports.db import (
    Aside,
    At,
    Message,
    NewEpisode,
    NewStep,
    Person,
    Profile,
    RunFailure,
    Unit,
)
from palace.ports.names import alike


class _Given(NamedTuple):
    """What a call is given of a segment: its messages, a part as a message
    of that text; the lines of these, and of those before them; what the
    memory knows that fits beside them; and everybody that it knows."""

    messages: tuple[Message, ...]
    lines: tuple[str, ...]
    before: tuple[str, ...]
    known: Known
    people: tuple[Person, ...]


class Extract(Function):
    """segment_tokens is the most tokens of a segment, by the text of its
    messages alone. clock gives the time that a person's profile is made
    at."""

    name = "extract"

    def __init__(self, segment_tokens: int, clock: Clock) -> None:
        self._most = segment_tokens
        self._clock = clock
        self._template = Template(self.name)

    def work(self, running: Running) -> None:
        # A stop may have come just after the last that was set aside.
        _see_whether_to_go_on(running)
        left = deque(self._segments(running))
        while left:
            segment = left.popleft()
            running.begin(
                At(self.name, segment.first, segment.part), len(left) + 1,
                running.at is None or segment.holds(running.at))
            left.extendleft(reversed(self._read(running, segment)))

    def _segments(self, running: Running) -> list[Segment]:
        """What the run has to read, in its order: what completed runs set
        aside and is due another try, what the failed runs before it did, and
        the rest; and then what of the first two was late, so that it holds up
        nothing. The step at which the service failed or ended comes before
        them all, so that nothing else is counted, and nothing done, between
        two tries at it."""
        run = running.run
        covered, aside = running.read(lambda unit: (
            unit.covered(run.number, self.name), unit.left_aside()))
        read = Read(run.number, run.begins_after, covered)
        own = [each for each in covered if each.run == run.number]
        segments = [*tried_again(aside, run.provider, run.model, own),
                    *read.again, *read.rest(_messages(running), self._most)]
        segments.sort(key=lambda each: each.late)
        if running.before and running.at is not None:
            segments.sort(key=lambda each: not each.holds(running.at))
        return segments

    def _read(self, running: Running,
              segment: Segment) -> Sequence[Segment]:
        """Have a segment read, and store what came of it. Returns the halves
        that are to be read in its place, where its answer was refused and it
        has more than one message."""
        hour = running.run.day_start.hour
        given = running.read(lambda unit: _given(unit, segment))
        try:
            answer = running.ask(
                self.name, lambda reasons: self._prompt(given, hour, reasons),
                EXTRACT, lambda answer, numbers: wrong_with(
                    answer, given.messages, given.known.numbers | numbers,
                    given.people, hour),
                segment.attempts, cut_when_too_much=True)
        except Refused as error:
            halves = segment.halves()
            if not halves:
                self._put_aside(running, segment,
                                isinstance(error, Unanswered))
            return halves
        running.store(_step(segment, answer), lambda unit: self._write(
            unit, running, segment, given.messages, answer))
        return ()

    def _prompt(self, given: _Given, hour: int, reasons: str) -> str:
        names = {each.entity.role: on_one_line(each.entity.profile.name)
                 for each in given.people if each.entity.role}
        return self._template.filled(
            # A party that has said nothing yet has no name.
            user=names.get("user", "the user"),
            agent=names.get("agent", "the agent"),
            day_start=f"{hour:02d}:00",
            entities="\n".join(given.known.entities),
            mentions="\n".join(given.known.mentions),
            before="\n".join(given.before), messages="\n".join(given.lines),
            reasons=reasons)

    def _write(self, unit: Unit, running: Running, segment: Segment,
               messages: Sequence[Message], answer: Any) -> None:
        """Write the people that are new, and then the episodes."""
        making = made_now(unit, self._clock, self.name, None)
        ids = {alike(each["name"]): unit.add_entity(None, _profile(each),
                                                    making)
               for each in answer["new_entities"]}
        times = {each.number: each.time for each in messages}
        for each in answer["episodes"]:
            written(unit, _episode(each, running.run.number, ids, times,
                                   running.run.day_start.hour),
                    lambda: running.run.day_start)
        if segment.first == segment.last:
            unit.take_back(segment.first, segment.part)

    def _put_aside(self, running: Running, segment: Segment,
                   unanswered: bool) -> None:
        """Set aside a message, or a part of one, that no answer could be
        kept of, or, where it is unanswered, that there was none about, which
        is no try of it and leaves it late. Raises RunFailed where the run is
        not to go on."""
        run, again = running.run, segment.again

        def write(unit: Unit) -> None:
            if unanswered:
                unit.tell_unanswered(run.number, segment.late)
            if again is None:
                unit.put_aside(run.number, Aside(
                    segment.first, segment.part, segment.cut_by,
                    0 if unanswered else 1, run.provider, run.model,
                    unanswered))
            else:
                unit.tried_again(replace(again, late=True) if unanswered else
                                 replace(again, tries=again.tries + 1,
                                         provider=run.provider,
                                         model=run.model, late=False))

        running.store(_step(segment, None), write)
        _see_whether_to_go_on(running)


def _see_whether_to_go_on(running: Running) -> None:
    """Raises RunFailed, by what is stored, where the provider does not
    answer, and where the messages of the run's own are too many that nothing
    could be kept of. One that a completed run set aside is not counted among
    these."""
    run, refused = running.read(lambda unit: (
        unit.run(running.run.task), unit.refused(running.run.number)))
    if run.unanswered >= limits.UNANSWERED:
        raise RunFailed(RunFailure(
            PROVIDER_UNAVAILABLE,
            f"The provider did not answer in time, {run.unanswered} times in "
            f"a row."))
    if refused > limits.ASIDE and refused * limits.ASIDE_IN > run.messages:
        raise RunFailed(RunFailure(
            OUTPUT_REFUSED,
            f"{running.model_named()} could not read the conversation: "
            f"of {refused} of its {run.messages:,} new messages it gave "
            f"nothing that can be kept, so that another model may be "
            f"needed."))


def _messages(running: Running) -> Iterator[Message]:
    """The messages of the run's own, a few read at once, so that nobody
    waits long for them."""
    after = running.run.begins_after
    while found := running.read(lambda unit: unit.messages(
            after, running.run.through, limits.RUN_MESSAGES)):
        yield from found
        after = found[-1].number


def _given(unit: Unit, segment: Segment) -> _Given:
    messages = unit.messages(segment.first - 1, segment.last,
                             segment.last - segment.first + 1)
    lines = tuple(map(message_line, messages))
    read = None
    if segment.part is not None:
        [whole] = messages
        texts = parts_of(whole.text, segment.cut_by)
        lines = (part_line(whole, texts, segment.part),)
        messages = [_of_text(whole, texts[segment.part - 1])]
        if segment.part > 1:
            read = _of_text(whole, "".join(texts[:segment.part - 1]))
    people = unit.people()
    return _Given(
        tuple(messages), lines, _before(unit, segment.first, read),
        # A message's parts are read without the names of one another, since
        # what is asked for is what the messages before it named.
        known(people, unit.mentioned(segment.first), messages),
        tuple(people))


def _of_text(message: Message, text: str) -> Message:
    """A message as far as this is its text, with no file."""
    return replace(message, text=text, attachments=())


def _before(unit: Unit, first: int, read: Message | None) -> tuple[str, ...]:
    """The lines of the messages before the first of a segment, the last of
    the log before it: whole ones, the newest first, until one does not fit.
    The newest, where it alone does not, is given as its beginning and its
    end. read is what was read before of the message that a part is of, which
    is then the newest."""
    lines: list[str] = []
    room = limits.BEFORE
    message = read or unit.message(first - 1)
    while message is not None:
        line = message_line(message)
        if size(line) > room:
            if not lines:
                lines.append(end_line(message, room))
            break
        lines.append(line)
        room -= size(line)
        message = unit.message(message.number - 1)
    return tuple(reversed(lines))


def _step(segment: Segment, answer: Any) -> NewStep:
    return NewStep(Extract.name, segment.first, segment.last, segment.part,
                   segment.cut_by, answer)


def _profile(person: Any) -> Profile:
    """The first version of a person's profile, with each other name once."""
    others = {alike(name): name for name in person["other_names"]
              if alike(name) != alike(person["name"])}
    return Profile(person["name"], tuple(others.values()), person["line"])


def _episode(held: Any, run: int, ids: dict[str, int], times: dict[int, Any],
             start_hour: int) -> NewEpisode:
    """An episode of an answer as it is kept: the new people by the numbers
    they were given, and no beginning that only repeats when it was said."""
    subjects = {*held["subjects"]}
    about = {*map(alike, held["named_subjects"])}
    new = {*map(alike, held["new_entities"])}
    begins = held["from"]
    said = times[min(held["messages"])]
    if begins is not None and begins == as_told(said, start_hour, begins):
        begins = None
    return NewEpisode(
        run, held["kind"], held["lasting"], held["said_by"], held["text"],
        begins, held["to"], tuple(dict.fromkeys(held["messages"])),
        {**{number: number in subjects for number in held["entities"]},
         **{ids[name]: name in about for name in new}},
        {name: alike(name) in about for name in held["mentions"]})
