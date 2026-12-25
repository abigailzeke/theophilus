"""What one run of Claude Code tells of itself, read from the events it
prints, one JSON object a line, and from nothing else.

  system, subtype init   it began, and on which model
  assistant              a message, with an error's word when a request was
                         refused, and why the model stopped
  rate_limit_event       the account's limits
  result                 how it ended, and the output

A line that is no event is passed over, and so is whatever of an event is not
of the kind it should be, so that nothing a program prints is a fault of this
service's. No sentence here repeats a word of what was printed.

The words are Claude Code's own (code.claude.com/docs/en/agent-sdk/typescript,
SDKAssistantMessage, SDKResultMessage and SDKRateLimitInfo), as version
2.1.357 has them."""

import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    Completion,
    ModelUnavailable,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    RequestInvalid,
    Tokens,
    Usage,
)

# The word of an error for a model that this account does not have.
_NO_MODEL = "model_not_found"

# The words and the statuses of an account at its limit, and of a provider
# that has too much to do.
_AT_LIMIT = ("rate_limit", 429)
_BUSY = ("overloaded", 529)

# Those of an account that only its user can mend, each with what is wrong.
_SIGNED_OUT = ("Claude Code is signed out, or its sign-in is no longer "
               "accepted. Sign in to it again.")
_SHUT = {
    "authentication_failed": _SIGNED_OUT, 401: _SIGNED_OUT,
    "billing_error": "The account of Claude Code cannot pay for the call. "
                     "Look at its billing.",
    "account_on_hold": "The account of Claude Code is on hold.",
    "oauth_org_not_allowed": "The organisation of the account does not allow "
                             "this sign-in to Claude Code.",
    "cloud_credential_error": "The cloud account that Claude Code is set up "
                              "with does not accept its credentials.",
    403: "The account of Claude Code is not allowed to make this call."}

_REFUSALS = {_NO_MODEL, *_AT_LIMIT, *_BUSY, *_SHUT}

# How a result says that the model's answer never fitted the schema, however
# often the program asked for it again.
_NEVER_FITTED = "error_max_structured_output_retries"

# The word of an error for an answer that was cut off at the most that the
# model may write, and why the model then stopped; and the word and the status
# of a request that is refused as it stands.
_CUT_OFF = "max_output_tokens"
_AT_ITS_MOST = "max_tokens"
_INVALID = ("invalid_request", 400)

# The window of an account's usage that is told, and its length.
_WEEK = "seven_day"
_WEEK_SECONDS = 7 * 24 * 60 * 60

# How far this machine's clock may be behind the account's, in seconds, by
# which a week that has just begun ends later than a week from now.
_CLOCK_SKEW = 5 * 60


class Told:
    """What a run has told so far. line takes each line as it is printed, and
    completion says what came of it once the run has ended. clock gives the
    seconds since 1970."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._began = False
        self._model: str | None = None
        # The words by which requests were refused, in their order.
        self._refused: list[str] = []
        # The error of the last message, or None where it had none.
        self._error: str | None = None
        self._declined = False
        self._by_itself = False
        # When the limit that the account is at ends, while it is at one.
        self._until: datetime | None = None
        self._usage: Usage | None = None
        self._result: dict[str, Any] | None = None

    def line(self, printed: bytes) -> None:
        try:
            event = json.loads(printed.decode("utf-8", "replace"))
        except (ValueError, RecursionError):
            return
        kind = _held(event, "type", str)
        if kind == "system" and event.get("subtype") == "init":
            self._began = True
            self._model = _name(_held(event, "model", str))
        elif kind == "assistant" and not event.get("parent_tool_use_id"):
            self._message(event)
        elif kind == "rate_limit_event":
            self._limits(_held(event, "rate_limit_info", dict))
        elif kind == "result":
            self._result = event

    def completion(self, code: int) -> Completion:
        """What the run gave, now that it has ended with this exit code.
        Raises one of the port's five when it gave no answer."""
        result = self._result
        if result is None:
            if self._began:
                raise CallFailed(f"Claude Code ended with no result, and "
                                 f"with exit code {code}.")
            raise ProviderUnavailable(f"Claude Code ended before it had "
                                      f"started, with exit code {code}.")
        if result.get("startup_failure_reason"):
            raise ProviderUnavailable("Claude Code refused to start.")
        self._raise_refusal(result)
        failed = bool(result.get("is_error"))
        if self._by_itself or not failed and result.get("num_turns") == 0:
            raise ProviderUnavailable("Claude Code answered by itself, and "
                                      "asked no model.")
        how = result.get("subtype")
        ended_well = not failed and how == "success" and code == 0
        output = _held(result, "structured_output", dict)
        if ended_well and output is not None:
            return Completion(output, self._model, _tokens(result),
                              self._usage)
        if self._declined or result.get("stop_reason") == "refusal":
            raise RefusedByModel("The model declined to answer.")
        why = self._error or _held(result, "api_error_status", int)
        if why == _CUT_OFF or result.get("stop_reason") == _AT_ITS_MOST:
            raise AnswerCutOff("The model's answer was cut off for its "
                               "length.")
        if why in _INVALID:
            raise RequestInvalid("The provider refused the request as one "
                                 "that is not valid.")
        if ended_well or how == _NEVER_FITTED:
            raise RefusedByModel("The model gave no answer in the form it "
                                 "was asked for.")
        raise CallFailed("Claude Code's call ended without an answer.")

    def _raise_refusal(self, result: dict[str, Any]) -> None:
        """Raise what a request that was refused is, if one was."""
        if _NO_MODEL in self._refused:
            raise ModelUnavailable("The account of Claude Code does not have "
                                   "the model that was asked for.")
        why = self._refused[-1] if self._refused else \
            _held(result, "api_error_status", int)
        if why in _SHUT:
            raise ProviderLimited(_SHUT[why])
        if why in _AT_LIMIT:
            raise ProviderLimited(
                "The account of Claude Code is at its limit, " + (
                    "which ends by itself." if self._until else
                    "and did not say when that ends."), self._until)
        if why in _BUSY:
            raise ProviderUnavailable("The provider of Claude Code's models "
                                      "has too much to do.")

    def _message(self, event: dict[str, Any]) -> None:
        error = _held(event, "error", str)
        if error in _REFUSALS:
            self._refused.append(error)
        message = _held(event, "message", dict)
        stopped = _held(message, "stop_reason", str)
        self._error = _CUT_OFF if stopped == _AT_ITS_MOST else error
        self._declined = stopped == "refusal"
        self._by_itself |= "local_command_outcome" in event

    def _limits(self, info: dict[str, Any] | None) -> None:
        # The account's own status alone says that requests are refused: a
        # window of it that is at its limit does not.
        self._until = _moment(info.get("resetsAt")) \
            if info and info.get("status") == "rejected" else None
        week = _held(_held(info, "unifiedWindows", dict), _WEEK, dict)
        self._usage = self._week(week or {}) or self._usage

    def _week(self, window: dict[str, Any]) -> Usage | None:
        """The usage that the week's window tells, or None where its share or
        its end is none that a week can have. An account may use more than
        the whole of its week, and is then told so."""
        used, ends = window.get("utilization"), window.get("resetsAt")
        now = self._clock()
        if _number(used) and 0 <= used <= sys.float_info.max and \
                _number(ends) and \
                now < ends <= now + _WEEK_SECONDS + _CLOCK_SKEW:
            return Usage(_WEEK_SECONDS, float(used), _moment(ends))
        return None


def _tokens(result: dict[str, Any]) -> Tokens | None:
    usage = _held(result, "usage", dict) or {}
    read = [usage.get(name) or 0 for name in (
        "input_tokens", "cache_read_input_tokens",
        "cache_creation_input_tokens")]
    written = usage.get("output_tokens")
    if not all(type(count) is int for count in (*read, written)):
        return None
    return Tokens(sum(read), written)


def _held(value: Any, name: str, kind: type) -> Any:
    """What an object holds under a name, or None where it is not of this
    kind, or where there is no object."""
    held = value.get(name) if isinstance(value, dict) else None
    return held if isinstance(held, kind) else None


def _name(told: str | None) -> str | None:
    """A name that can be kept, or None for one that says nothing, or that no
    text can hold: it is then as if it had not been told."""
    try:
        return told if told and told.strip() and told.encode("utf-8") \
            else None
    except UnicodeEncodeError:
        return None


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _moment(seconds: Any) -> datetime | None:
    """The time so many seconds after 1970 began, or None where there is no
    such time."""
    try:
        return datetime.fromtimestamp(seconds, UTC) if _number(seconds) \
            else None
    except (ValueError, OverflowError, OSError):
        return None
