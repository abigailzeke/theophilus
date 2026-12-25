"""The model provider port: what the core asks of a model, and what it is
given.

A call is one completion: a prompt and a JSON Schema go in, and one object
that fits the schema comes out. It has no tool and leaves no conversation.
Calls may be under way side by side. The model is named as each call is made,
so that whoever makes several keeps the one they began with, whatever is
chosen meanwhile.

A call that gives no output raises one of the five below. Each says why in a
sentence of ours, and none holds what was sent, what came back or what a
program printed."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class Model:
    """A model that may be chosen: the name that a call takes, and what the
    user reads."""

    name: str
    label: str


@dataclass(frozen=True)
class Tokens:
    """What a call used, as the provider counts it: all that the model read,
    and all that it wrote, its thinking among it."""

    read: int
    written: int


@dataclass(frozen=True)
class Usage:
    """How much of a window of time the account has used: the window's
    length, the share used, which is 1 for the whole of it and may be more,
    and when it starts again, an aware time."""

    window_seconds: int
    used: float
    resets_at: datetime


@dataclass(frozen=True)
class Completion:
    """What a call gave: its output, the model it ran on, its tokens and the
    account's usage, each but the output None where the provider did not tell
    it. A name that is blank, or that UTF-8 cannot hold, is none that was
    told."""

    output: dict[str, Any]
    model: str | None
    tokens: Tokens | None
    usage: Usage | None


class NoCompletion(Exception):
    """A call gave no output. What is raised is one of the five that
    follow."""


class ProviderUnavailable(NoCompletion):
    """Nothing was sent, or the provider took nothing. To try again may mend
    it."""


class CallFailed(NoCompletion):
    """The call was sent and ended without an answer, at a stop of the
    service among others. The four that follow say more of why."""


class TooMuch(CallFailed):
    """What was asked was more than one call can do, so that less of it may
    have an answer. What is raised is one of the two that follow."""


class DeadlinePassed(TooMuch):
    """The call came to its deadline: there was too little time for what was
    asked, of this model at this hour."""


class AnswerCutOff(TooMuch):
    """The model answered, and the provider cut its answer off for its
    length."""


class RequestInvalid(CallFailed):
    """The provider took the request for one that is not valid, as it would
    the same request again."""


class ModelUnavailable(NoCompletion):
    """The provider does not have this model for this account."""


class ProviderLimited(NoCompletion):
    """The account cannot be used until its limit ends, at until, an aware
    time; or for None, where no time was told, until its user mends what the
    sentence says, as by signing in."""

    def __init__(self, message: str, until: datetime | None = None) -> None:
        super().__init__(message)
        self.until = until


class RefusedByModel(NoCompletion):
    """The model declined, or gave no answer that fits the schema. It counts
    as an output that was refused."""


class Provider(Protocol):
    """A provider of models, by one adapter. label is what the user reads."""

    label: str

    def ready(self) -> bool:
        """Whether it has all that a call needs of the settings, such as an
        address."""
        ...

    def models(self) -> Sequence[Model]:
        """The models that may be chosen, none where a name is typed. Starts
        no program and calls no model."""
        ...

    def complete(self, function: str, prompt: str, schema: Mapping[str, Any],
                 deadline: float, model: str | None) -> Completion:
        """Make one call, and return what it gave. function names what asks,
        for a provider that has its schema named. The call is ended deadline
        seconds after it began, and raises DeadlinePassed. model is the name of
        one, or None for the provider's own. Raises one of the five."""
        ...

    def stop(self) -> None:
        """End every call under way, each of which has then failed, and
        return once they are over. Every later one is unavailable."""
        ...
