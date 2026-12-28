"""extract, the first function of a run: a model reads the messages, a segment
at a time, and writes down the episodes in them, with the people it meets for
the first time.

What is new is read before anything that could not be read when it was asked
about before, and what came to no answer then is asked about last, and only
until too many in a row come to none again. And a message that the provider
did not take, or that the model declined, is given beside no other until it is
read, since each prompt that held it would be refused as well. So neither a
message that no model can read nor a provider that hangs keeps a run from what
is new, or from its end.

That no answer came in time says nothing of a message's words, and one that is
only late is given beside the others. A message with which every prompt that
holds it takes too long is the one that holds up what is said after it."""

from collections import deque
from collections.abc import Container, Iterable, Iterator, Sequence
from dataclasses import replace
from itertools import chain
from typing import Any, NamedTuple

from palace.core import limits
from palace.core.answers import EXTRACT, wrong_with
from palace.core.episodes import written
from palace.core.known import Known, known
from palace.core.limits import tokens
from palace.core.lines import (
    end_line,
    first_line,
    message_line,
    names_of_the_parties,
    part_line,
    size,
)
from palace.core.running import (
    NOT_VALID,
    OUTPUT_REFUSED,
    PROVIDER_UNAVAILABLE,
    Function,
    NotTaken,
    NotValid,
    Refused,
    RunFailed,
    Running,
    Unanswered,
    too_many,
)
from palace.core.segments import (
    FUNCTION,
    Read,
    Segment,
    parts_of,
    tried_again,
)
from palace.core.templates import Template
from palace.core.times import unless_repeated
from palace.core.versions import Clock, made_now
from palace.ports.db import (
    Aside,
    Message,
    NewEpisode,
    NewStep,
    Person,
    Profile,
    Run,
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

    names = (FUNCTION,)

    def __init__(self, segment_tokens: int, clock: Clock) -> None:
        self._most = segment_tokens
        self._clock = clock
        self._template = Template(FUNCTION)

    def work(self, running: Running) -> None:
        # A stop may have come just after the last that was set aside.
        _see_whether_to_go_on(running)
        self._read_all(running, deque(self._segments(running)))

    def take_up(self, running: Running) -> None:
        left = deque(running.counted_first(self._segments(running)))
        if left and running.is_counted(left[0]):
            self._read_all(running, left, len(left) - 1)

    def is_due(self, unit: Unit, provider: str, model: str | None) -> bool:
        return bool(tried_again(unit.left_aside(), provider, model))

    def _read_all(self, running: Running, left: deque[Segment],
                  until: int = 0) -> None:
        """Have what is left read, the first first, until no more than so many
        segments are. What is late stands last, and is left for the next run
        once this one asks no more about any."""
        while len(left) > until and not (
                left[0].late and _leaves_late(running)):
            segment = left.popleft()
            # Of what is late only this one is known to be asked about.
            running.begin(segment, 1 + sum(not each.late for each in left))
            left.extendleft(reversed(self._read(running, segment)))

    def _segments(self, running: Running) -> list[Segment]:
        """What the run has to read, in its order: what no run has asked
        about; what the failed runs before it set aside; what completed ones
        did, and is due another try; and then what of these two was late, that
        which was tried longest ago first. So what could not be read holds up
        nothing that is new, and of what is late nothing waits for ever behind
        the rest of it."""
        run = running.run
        covered, aside = running.read(lambda unit: (
            unit.covered(run.number, FUNCTION), unit.left_aside()))
        read = Read(run.number, run.begins_after, covered)
        own = [each for each in covered if each.run == run.number]
        segments = [*read.rest(_messages(running), self._most), *read.again,
                    *tried_again(aside, run.provider, run.model, own)]
        return sorted(segments, key=lambda each: each.late)

    def _read(self, running: Running,
              segment: Segment) -> Sequence[Segment]:
        """Have a segment read, and store what came of it. Returns the halves
        that are to be read in its place, where its answer was refused and it
        has more than one message."""
        hour = running.run.day_start.hour
        given = _given(running, segment)
        try:
            answer = running.ask(
                FUNCTION, lambda reasons: self._prompt(given, hour, reasons),
                EXTRACT, lambda answer, numbers: wrong_with(
                    answer, given.messages, given.known.numbers | numbers,
                    given.people, hour),
                segment.attempts, cut_when_too_much=True)
        except Refused as error:
            halves = segment.halves()
            if not halves:
                self._put_aside(running, segment, error)
            return halves
        running.store(_step(segment, answer), lambda unit: self._write(
            unit, running, segment, given.messages, answer))
        return ()

    def _prompt(self, given: _Given, hour: int, reasons: str) -> str:
        return self._template.filled(
            **names_of_the_parties(each.entity for each in given.people),
            day_start=f"{hour:02d}:00",
            entities="\n".join(given.known.entities),
            mentions="\n".join(given.known.mentions),
            before="\n".join(given.before), messages="\n".join(given.lines),
            reasons=reasons)

    def _write(self, unit: Unit, running: Running, segment: Segment,
               messages: Sequence[Message], answer: Any) -> None:
        """Write the people that are new, and then the episodes, in the order
        of their first messages and not as the answer lists them: what one of
        them says that a thing is, is held against what was said before it."""
        making = made_now(unit, self._clock, FUNCTION, None)
        ids = {alike(each["name"]): unit.add_entity(None, _profile(each),
                                                    making)
               for each in answer["new_entities"]}
        times = {each.number: each.time for each in messages}
        for each in sorted(answer["episodes"],
                           key=lambda each: min(each["messages"])):
            written(unit, _episode(each, running.run.number, ids, times,
                                   running.run.day_start.hour),
                    lambda: running.run.day_start)
        if segment.first == segment.last:
            unit.take_back(segment.first, segment.part)

    def _put_aside(self, running: Running, segment: Segment,
                   why: Refused) -> None:
        """Set aside a message, or a part of one, that no answer could be
        kept of, or that there was none about, which is no try of it and
        leaves it late. A request about it that is not valid is a try as any
        other is, where this function had an answer in the run. Where it had
        none, nobody can tell whether the message or the provider is why, and
        it is late. Whether it was taken is what the last call said that had
        not come to its deadline. Raises RunFailed where the run is not to go
        on."""
        run, again = running.run, segment.again
        not_valid = isinstance(why, NotValid)
        answered = running.had_answer(self.names)
        late = isinstance(why, Unanswered) or not_valid and not answered

        def write(unit: Unit) -> None:
            if late:
                _tell_unanswered(unit, run.number, not_valid,
                                 segment.late and answered)
            not_taken = isinstance(why, NotTaken) or \
                isinstance(why, Unanswered) and \
                segment.part in _not_taken(unit, segment.first)
            if again is None:
                unit.put_aside(run.number, Aside(
                    segment.first, segment.part, segment.cut_by,
                    0 if late else 1, run.provider, run.model, late,
                    not_taken))
            else:
                again_so = replace(again, late=late, not_taken=not_taken)
                unit.tried_again(again_so if late else replace(
                    again_so, tries=again.tries + 1, provider=run.provider,
                    model=run.model))

        running.store(_step(segment, None), write)
        _see_whether_to_go_on(running)


def _tell_unanswered(unit: Unit, run: int, not_valid: bool,
                     says_nothing: bool) -> None:
    """Count that a call about one message, or a part of one, came to no
    answer, or that its request was not valid. Too many such in a row end the
    run, as a provider that does not answer: but not where that one says
    nothing of the provider, since it was late before and the run had an
    answer. The run asks no more about what is late then, and goes on."""
    if _hangs(unit.tell_unanswered(run, not_valid)) and says_nothing:
        unit.leave_late(run)


def _hangs(unanswered: int) -> bool:
    """Whether the provider is taken for one that does not answer, by how many
    messages in a row it gave none about."""
    return unanswered >= limits.UNANSWERED


def _leaves_late(running: Running) -> bool:
    return running.read(
        lambda unit: unit.run(running.run.task)).leaves_late


def _see_whether_to_go_on(running: Running) -> None:
    """Raises RunFailed, by what is stored, where the provider does not
    answer, and where the messages of the run's own are too many that nothing
    could be kept of. One that a completed run set aside is not counted among
    these."""
    run, refused = running.read(lambda unit: (
        unit.run(running.run.task), unit.refused(running.run.number)))
    if _hangs(run.unanswered):
        raise RunFailed(RunFailure(
            PROVIDER_UNAVAILABLE,
            f"The provider {_why(run)}, {run.unanswered} times in a row."))
    if too_many(refused, run.messages):
        raise RunFailed(RunFailure(
            OUTPUT_REFUSED,
            f"{running.model_named()} could not read the conversation: "
            f"of {refused} of its {run.messages:,} new messages it gave "
            f"nothing that can be kept, so that another model may be "
            f"needed."))


def _why(run: Run) -> str:
    """Why the calls in a row came to no answer, as the middle of a
    sentence."""
    late = "did not answer in time"
    if not run.not_valid:
        return late
    return NOT_VALID if run.not_valid == run.unanswered else \
        f"{late}, or {NOT_VALID}"


def _messages(running: Running) -> Iterator[Message]:
    """The messages of the run's own, a few read at once, so that nobody
    waits long for them."""
    after = running.run.begins_after
    while found := running.read(lambda unit: unit.messages(
            after, running.run.through, limits.RUN_MESSAGES)):
        yield from found
        after = found[-1].number


def _given(running: Running, segment: Segment) -> _Given:
    """Everybody there is and all that was mentioned are each asked for in a
    unit of its own, since in the memory of years either takes long, and a
    tool that waits for its turn has it between the two."""
    messages, lines, before = running.read(lambda unit: _said(unit, segment))
    people = running.read(lambda unit: unit.people())
    mentioned = running.read(lambda unit: unit.mentioned(segment.first))
    return _Given(
        messages, lines, before,
        # A message's parts are read without the names of one another, since
        # what is asked for is what the messages before it named.
        known(people, mentioned, messages), tuple(people))


def _said(unit: Unit, segment: Segment
          ) -> tuple[tuple[Message, ...], tuple[str, ...], tuple[str, ...]]:
    """The messages of a segment, a part as a message of that text; the lines
    of these; and those of the messages before them. What a part is given of
    its own message, the first line and what stands before it, is of the parts
    that were taken."""
    messages = unit.messages(segment.first - 1, segment.last,
                             segment.last - segment.first + 1)
    earlier: Iterable[Message] = ()
    if segment.part is None:
        lines = tuple(map(message_line, messages))
    else:
        [whole] = messages
        texts = parts_of(whole.text, segment.cut_by)
        out = _not_taken(unit, whole.number)
        lines = (part_line(whole, texts, segment.part,
                           first_line(_joined(texts, out))),)
        messages = [_of_text(whole, texts[segment.part - 1])]
        if read := _joined(texts[:segment.part - 1], out):
            earlier = [_of_text(whole, read)]
    return tuple(messages), lines, _before(
        chain(earlier, _that_were_taken(unit, segment.first)))


def _of_text(message: Message, text: str) -> Message:
    """A message as far as this is its text, with no file."""
    return replace(message, text=text, attachments=())


def _not_taken(unit: Unit, message: int) -> dict[int | None, int | None]:
    """The parts of a message that are set aside since they were not taken, by
    their numbers, each with what the message is cut by; or None for the whole
    of one that is read whole."""
    return {each.part: each.cut_by for each in unit.aside_of(message)
            if each.not_taken}


def _joined(texts: Sequence[str], out: Container[int | None]) -> str:
    """The parts of a message put together, but for those that are out."""
    return "".join(text for part, text in enumerate(texts, 1)
                   if part not in out)


def _that_were_taken(unit: Unit, first: int) -> Iterator[Message]:
    """The messages before the first of a segment, the newest first, but for
    what of them was not taken."""
    for number in range(first - 1, 0, -1):
        if message := _as_taken(unit, unit.message(number)):
            yield message


def _as_taken(unit: Unit, message: Message) -> Message | None:
    """A message without what is set aside of it since it was not taken, or
    None where that is all of it. Of one that is read in parts the others are
    left, and its files where they came with one of these."""
    out = _not_taken(unit, message.number)
    if not out:
        return message
    if None in out:
        return None
    texts = parts_of(message.text, next(iter(out.values())))
    text = _joined(texts, out)
    files = () if len(texts) in out else message.attachments
    return replace(message, text=text, attachments=files) \
        if text or files else None


def _before(messages: Iterable[Message]) -> tuple[str, ...]:
    """The lines of the messages before a segment, of which these are all, the
    newest first: whole ones, until one does not fit. The newest, where it
    alone does not, is given as its beginning and its end. A line is never
    shorter than its text, so that one whose text alone is longer than the
    room is not made at all, and of a very long message no more is looked at
    than is given."""
    lines: list[str] = []
    room = limits.BEFORE
    for message in messages:
        line = message_line(message) if tokens(message.text) <= room else None
        if line is None or size(line) > room:
            if not lines:
                lines.append(end_line(message, room))
            break
        lines.append(line)
        room -= size(line)
    return tuple(reversed(lines))


def _step(segment: Segment, answer: Any) -> NewStep:
    return NewStep(FUNCTION, segment.first, segment.last, segment.part,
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
    begins = unless_repeated(held["from"], times[min(held["messages"])],
                             start_hour)
    return NewEpisode(
        run, held["kind"], held["lasting"], held["said_by"], held["text"],
        begins, held["to"], tuple(dict.fromkeys(held["messages"])),
        {**{number: number in subjects for number in held["entities"]},
         **{ids[name]: name in about for name in new}},
        {name: alike(name) in about for name in held["mentions"]},
        things={each["name"]: each["what"] for each in held["things"]})
