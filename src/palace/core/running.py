"""One run of the consolidation while it works: what its functions are given
to do their steps with.

A function goes through its steps by itself. Each step begins by begin, which
counts it in the database before anything of it is done: what a start still
finds counted is a step that ended the service, and its function takes it up
before any function does anything else, by take_up. It asks a model by ask,
and what it makes is written by store, in one transaction with the step
itself, so that a run that is cut off anywhere goes on at the first step that
is not stored, and nothing is there twice.

No transaction is open while a model is called."""

import json
import time
from collections.abc import (
    Callable,
    Collection,
    Iterable,
    Iterator,
    Mapping,
)
from typing import Any, Protocol, TypeVar

from palace.core import limits
from palace.core.access import Access
from palace.core.limits import tokens
from palace.core.quoting import on_one_line
from palace.core.reasons import Reason, told
from palace.core.texts import not_to_be_written
from palace.core.times import shown_time
from palace.ports.db import (
    Aside,
    At,
    NewStep,
    Refusal,
    Run,
    RunFailure,
    Unit,
)
from palace.ports.log import Log
from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    Completion,
    DeadlinePassed,
    ModelUnavailable,
    Provider,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    RequestInvalid,
    TooMuch,
    Usage,
)

# The kinds of a run's failure. The schema of the database has the same.
PROVIDER_UNAVAILABLE = "provider_unavailable"
MODEL_UNAVAILABLE = "model_unavailable"
PROVIDER_LIMITED = "provider_limited"
OUTPUT_REFUSED = "output_refused"
SETTINGS_UNREADABLE = "settings_unreadable"
STORAGE_FAILED = "storage_failed"
SERVICE_FAULT = "service_fault"
FAILURES = (PROVIDER_UNAVAILABLE, MODEL_UNAVAILABLE, PROVIDER_LIMITED,
            OUTPUT_REFUSED, SETTINGS_UNREADABLE, STORAGE_FAILED,
            SERVICE_FAULT)

# What a provider did that gave no answer in time, and one that took no request
# for a valid one, for the sentence of a failure.
LATE = "did not answer in time"
NOT_VALID = "took what it was asked for a request that is not valid"

_NO_ANSWER = Reason("There was no answer in the form that was asked for.")
_CUT_OFF = Reason(f"The answer was cut off for its length, and may be "
                  f"{limits.ANSWER:,} tokens long at most.")


class RunFailed(Exception):
    """The run ends here, for this failure."""

    def __init__(self, failure: RunFailure) -> None:
        super().__init__(failure.kind)
        self.failure = failure


class Refused(Exception):
    """Every answer that was asked for was refused."""


class Unanswered(Refused):
    """There was none: the call came to its deadline, and is not made
    again."""


class NotTaken(Refused):
    """What was asked was not taken: the model declined it, or, as NotValid
    says, the provider did not let it through. What it was about, or something
    that stood beside that, would be refused again wherever it is given."""


class NotValid(NotTaken):
    """The provider took the request for one that is not valid, and it is not
    made again as it is."""


class _NoOutput(Exception):
    """A call gave nothing that can be looked at, for this reason, and may be
    made again as one whose answer is refused is. Where it was the last,
    refused is how it ends."""

    def __init__(self, reason: Reason, refused: Refused) -> None:
        super().__init__(reason.text)
        self.reason = reason
        self.refused = refused


class Step(Protocol):
    """A step of a function, as a run comes to it."""

    @property
    def at(self) -> At:
        """Where it is, which the state of the run is to say."""
        ...

    def holds(self, at: At) -> bool:
        """Whether it is the step that a run was at, or has that in it."""
        ...


_Step = TypeVar("_Step", bound=Step)


class Function(Protocol):
    """A function of the consolidation, which works through a run after the
    ones before it."""

    # What its steps are called, by which the state of the run, its prompts
    # and the log name them.
    names: tuple[str, ...]

    def work(self, running: "Running") -> None:
        """Do every step of the run's that is this function's and is not
        stored yet. Raises RunFailed, and lets through whatever running
        raises, but Refused."""
        ...

    def take_up(self, running: "Running") -> None:
        """Do the step alone that has ended the service, which is this
        function's, with all that comes of it. It is called before any
        function works, and does nothing where the run has that step no more.
        Raises what work does."""
        ...

    def is_due(self, unit: Unit, provider: str, model: str | None) -> bool:
        """Whether a run that calls this provider and this model would have
        something to do here, though nothing is new and the last run has
        completed."""
        ...


class Running:
    """The run, which is working, over access to the database, with the
    provider that it calls. release is the service's, which counts its
    steps."""

    def __init__(self, run: Run, provider: Provider, access: Access,
                 log: Log, release: str) -> None:
        self.run = run
        # The step that a count stands at, or None where it stands at the
        # first that the run comes to.
        self.at: At | None = run.at
        # How often that step had ended the service before it was begun, and
        # with what is under way counted.
        self.before = run.count
        self.count = run.count
        self._done, self._total = run.done, run.total
        self._answered = {*run.answered}
        # Whether a request was made again once it had been called not valid.
        self._waited = run.waited
        self._provider = provider
        self._access = access
        self._log = log
        self._release = release
        self.read = access.read

    def prepare(self) -> None:
        """Count what the run does before its first step with that step."""
        self._counted(self.at, self._total)

    def had_answer(self, names: Iterable[str]) -> bool:
        """Whether the model that the run calls now has answered any call of a
        function, by the names of its steps, in this run, whatever became of
        that answer. Where it has not, and the provider takes a request for one
        that is not valid, nobody can tell whether what was asked or the
        provider is why."""
        return not self._answered.isdisjoint(names)

    @property
    def was_answered(self) -> bool:
        """The same of any call of the run at all."""
        return bool(self._answered)

    def is_counted(self, step: Step) -> bool:
        """Whether it is this step that has ended the service."""
        return self.before > 0 and self.at is not None and \
            step.holds(self.at)

    def counted_first(self, steps: Iterable[_Step]) -> list[_Step]:
        """The steps that are left, in their order, but for the one that has
        ended the service, which comes before them all."""
        return sorted(steps, key=lambda each: not self.is_counted(each))

    def begin(self, step: Step, left: int) -> None:
        """Begin a step. left is how many calls the run is known to need from
        now on, this one's among them. The count goes on where it stands at
        this step, or at the first that the run comes to, and begins anew at
        any other."""
        self._access.go_on()
        if self.at is not None and not step.holds(self.at):
            self.before = 0
        self._counted(step.at, self._done + left)

    def _counted(self, at: At | None, total: int) -> None:
        self._access.write(lambda unit: unit.begin_step(
            self.run.number, at, self.before + 1, self._release, total))
        self.at, self.count, self._total = at, self.before + 1, total

    def put_back(self) -> None:
        """Count no more what was begun and cut off by a stop."""
        if self.count != self.before:
            self._access.write(lambda unit: unit.begin_step(
                self.run.number, self.at, self.before, self._release,
                self._total))

    def store(self, step: NewStep, write: Callable[[Unit], None]) -> int:
        """Write what a step made, by write, and the step, together or not
        at all, and return its number. It is the one way by which a function
        writes what it makes."""
        def stored(unit: Unit) -> int:
            write(unit)
            return unit.add_step(self.run.number, step)

        number = self._access.write(stored)
        self._done += 1
        self.at, self.before, self.count = None, 0, 0
        return number

    def leave_out(self, episodes: Collection[int],
                  events: Collection[int]) -> None:
        """Say that what the run calls now did not take these beside something
        else. It is no part of what a step makes, and is written at once: it
        is so whatever comes of the step, and a run that is cut off in that has
        not to find it again."""
        self._access.write(lambda unit: unit.leave_out(
            self.run.number, episodes, events))

    def ask(self, function: str, prompt: Callable[[str], str],
            schema: Mapping[str, Any],
            check: Callable[[Any, frozenset[int]], Iterable[Reason]],
            attempts: int, cut_when_too_much: bool) -> Any:
        """The model's answer, once one passes check, which is given it with
        the numbers of the people in the reasons that the prompt held, and
        says what is wrong with it. One that passes is refused all the same
        where a text in it holds a character that no text of a model's may.
        That is looked for here alone, whatever was asked, so that no check
        has to. prompt gives the prompt, with these reasons in it. One that is
        refused is asked for again, so many times in all. Where
        cut_when_too_much says that less can be asked for, an answer that is
        too long, or was cut off for that, or that did not come by the call's
        deadline, is not asked for again: it was too much. Where it does not,
        the first two are answers that are refused, and the last is a call
        that failed. Raises Refused, and by how the last of these calls ended
        Unanswered, where no answer came, NotTaken, or NotValid."""
        reasons: list[Reason] = []
        refused = Refused()
        for attempt in range(1, attempts + 1):
            text, numbers = told(reasons)
            try:
                answer = self._completed(function, prompt(text), schema,
                                         attempt, cut_when_too_much)
            except _NoOutput as none:
                reasons, refused = [none.reason], none.refused
                continue
            reasons, refused = list(check(answer, numbers)), Refused()
            size = _size(answer)
            if size > limits.ANSWER:
                if cut_when_too_much:
                    break
                reasons.insert(0, Reason(
                    f"The answer is {size:,} tokens long, and may be "
                    f"{limits.ANSWER:,} at most."))
            if not reasons:
                reasons = [*_of_its_characters(answer)]
            if not reasons:
                return answer
        raise refused

    def _completed(self, function: str, prompt: str,
                   schema: Mapping[str, Any], attempt: int,
                   cut_when_too_much: bool) -> Any:
        """What a call gave. One that fails is made again, after the waits
        there are, and any other end of one is the run's. Of the requests that
        the provider takes for ones that are not valid the first of the run
        alone is made again so, since a provider may say it in passing. Raises
        _NoOutput where the model declined, or gave nothing that fits or that
        is whole, and Refused as ask does."""
        # As it was before this request, which may be the one that is waited
        # for.
        waited = self._waited
        for again in (*limits.CALL_AGAIN, None):
            self._access.go_on()
            began = time.monotonic()
            try:
                given = self._provider.complete(function, prompt, schema,
                                                limits.CALL, self.run.model)
            except RefusedByModel as error:
                self._called(function, attempt, began)
                self._tell_answer(function)
                raise _NoOutput(_NO_ANSWER, NotTaken()) from error
            except ModelUnavailable as error:
                raise RunFailed(RunFailure(
                    MODEL_UNAVAILABLE,
                    f"{self.model_named()} cannot be used by the account that "
                    f"the memory calls it with.")) from error
            except ProviderLimited as error:
                raise RunFailed(RunFailure(PROVIDER_LIMITED, str(error),
                                           error.until)) from error
            except (ProviderUnavailable, CallFailed) as error:
                if isinstance(error, CallFailed):
                    self._called(function, attempt, began)
                # A call that a stop ended has failed too, and is no failure.
                self._access.go_on()
                if isinstance(error, AnswerCutOff):
                    self._tell_answer(function)
                if cut_when_too_much and isinstance(error, TooMuch):
                    raise (Unanswered if isinstance(error, DeadlinePassed)
                           else Refused) from error
                if isinstance(error, AnswerCutOff):
                    raise _NoOutput(_CUT_OFF, Refused()) from error
                not_valid = isinstance(error, RequestInvalid)
                if not_valid and (waited or again is None):
                    self._have_waited()
                    raise NotValid from error
                if again is None:
                    raise RunFailed(RunFailure(
                        PROVIDER_UNAVAILABLE, str(error))) from error
                self._access.pause(again)
                if not_valid:
                    self._have_waited()
            else:
                self._called(function, attempt, began, given)
                self._tell_answer(function, given.model, given.usage)
                return given.output

    def _have_waited(self) -> None:
        """Say that a request of the run which was not valid has been waited
        for, so that no later one is."""
        if not self._waited:
            self._access.write(
                lambda unit: unit.tell_waited(self.run.number))
            self._waited = True

    def _tell_answer(self, function: str, model: str | None = None,
                     usage: Usage | None = None) -> None:
        self._access.write(lambda unit: unit.tell_answer(
            self.run.number, function, model, usage))
        self._answered.add(function)

    def _called(self, function: str, attempt: int, began: float,
                given: Completion | None = None) -> None:
        used = given and given.tokens
        self._log.add(
            "model_called", function=function,
            model=given.model if given else self.run.model,
            tokens=used and {"read": used.read, "written": used.written},
            seconds=round(time.monotonic() - began, 1), attempt=attempt,
            usage=shown_usage(given and given.usage))

    def model_named(self) -> str:
        """The model that the run calls, for a sentence to its user."""
        return f"The model {self.run.model}" if self.run.model else \
            f"The model that {self._provider.label} has by default"


def too_many(refused: int, of: int) -> bool:
    """Whether a run ends since nothing could be kept of what a model gave
    about so many, of all that it is asked about."""
    return refused > limits.ASIDE and refused * limits.ASIDE_IN > of


def due_again(refused: Aside | Refusal, provider: str,
              model: str | None) -> bool:
    """Whether what no answer could be kept of is asked about again by a run
    that calls this provider and this model: once by the run after, and then
    once each time that either is another than the last that refused it."""
    return refused.tries == 1 or \
        (refused.provider, refused.model) != (provider, model)


def shown_usage(usage: Usage | None) -> dict[str, Any] | None:
    """The account's usage as a host is given it."""
    return usage and {"window_seconds": usage.window_seconds,
                      "used": usage.used,
                      "resets_at": shown_time(usage.resets_at)}


def _of_its_characters(answer: Any) -> Iterator[Reason]:
    """What is wrong with the characters of the texts in an answer, whatever
    its shape is, each by where it stands."""
    left = [("The answer", answer)]
    while left:
        name, held = left.pop()
        if isinstance(held, str):
            if slip := not_to_be_written(held, name):
                yield Reason(on_one_line(slip))
        elif isinstance(held, dict):
            for key, each in reversed(held.items()):
                left += [(f"{name}.{key}", each),
                         (f"{name} has a field whose name", key)]
        elif isinstance(held, list):
            left += [(f"{name}[{place}]", each) for place, each in reversed(
                [*enumerate(held)])]


def _size(answer: Any) -> int:
    """The tokens of an answer as its JSON is written, whatever a model put
    in it."""
    return tokens(json.dumps(answer, ensure_ascii=False,
                             separators=(",", ":")))
