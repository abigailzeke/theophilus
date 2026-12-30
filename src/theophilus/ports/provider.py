"""The Provider port: the interface that reaches the agent, with a
provider behind it. Claude Code is the one provider.

The Chat turn submits a message through it. The Memory task reaches the
Model through background, one stateless completion with no tools.

A message is handed down with a Stop, the word to end its run before it ends
by itself: one of CAUSES, set once and for good. The user's word and the
server's come by it, and the adapter sets it itself where a limit of the run
is reached. What the run had done by then is done, and what the user read of
it is a Reply all the same, with its Ending: how it was ended, and what of it
the agent is still to be told, or that no run of the message had started.

Errors: Unavailable when the provider could not make the call;
CallFailed when the call was made and failed; ModelUnavailable, an
Unavailable that names the model, when the provider refused the model;
and TimedOut, a CallFailed, when a call that is no message's, the first
words' or a memory prompt's, was stopped at its time limit.
Each carries, besides its message, the facts the log keeps instead of
the message's words, which may quote what was sent: a word for why, the
exit code of the provider's run, and the time limit that stopped it,
each None when it does not apply.

Models are chosen for three roles, ROLES. "conversation" covers the
agent's replies and first words (submit); "memory" covers every model
call the memory makes (background); "subagents" covers the agents the
provider starts inside a conversation run. The provider lists the models
that may be chosen, each with a name to pass and a label to show,
"Default" first, whose name is None: the provider's own.

A provider declares, by reports_usage, whether its runs report the
account's Usage. One whose runs do hands each reading, with the time it is
of, to a callback its adapter takes, outside the port. A provider may also
report the Subagents a message's run starts, through another such callback;
one that reports none does nothing. The subagents are handed over as a
list, whole, each time anything of it changes, so that a change missed is
made good by the next."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

# The roles a model is chosen for, in the order they are shown.
CONVERSATION = "conversation"
MEMORY = "memory"
SUBAGENTS = "subagents"
ROLES = (CONVERSATION, MEMORY, SUBAGENTS)


@dataclass(frozen=True)
class ModelChoice:
    """A model that may be chosen for a role.

    name is what is passed to the provider, None for "Default", which
    leaves the model to the deployment or the provider's own default.
    label is what the App shows."""
    name: str | None
    label: str


# Why the run of a message is ended before it ends by itself: the provider
# has written nothing for too long; the run has taken as long as it may; the
# user asked for it; and the server was stopped in order while it went on.
# The words are the same on the wire and in the log.
SILENT = "silent"
TIMED_OUT = "timed_out"
USER_STOPPED = "stopped"
SERVER_STOPPED = "server_stopped"
CAUSES = (SILENT, TIMED_OUT, USER_STOPPED, SERVER_STOPPED)
# Of these, the two that somebody asks for. The others are a run's limits,
# which are reached only while one goes on.
ASKED_FOR = frozenset({USER_STOPPED, SERVER_STOPPED})


class Stop:
    """The word to end the run of one message: one of CAUSES, set once and
    for good, by whoever comes first, and waited for by whoever runs it."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._set = threading.Event()
        self._cause: str | None = None
        self._told: list[Callable[[], None]] = []

    @property
    def cause(self) -> str | None:
        """The cause it was set to, or None until it is."""
        return self._cause

    def set(self, cause: str) -> None:
        """Set it to cause. The first stands: once it is set, this does
        nothing."""
        if cause not in CAUSES:
            raise ValueError(f"a cause is one of {', '.join(CAUSES)}")
        with self._lock:
            if self._cause is not None:
                return
            self._cause = cause
            self._set.set()
        for told in self._told:
            told()

    def then(self, told: Callable[[], None]) -> None:
        """Have told called once it is set, by whoever sets it, or at once
        where it is set already: for one that waits for something else as
        well."""
        with self._lock:
            if self._cause is None:
                self._told.append(told)
                return
        told()

    def wait(self, seconds: float) -> str | None:
        """Wait at most seconds for it to be set. Returns its cause, or
        None."""
        self._set.wait(seconds)
        return self._cause


@dataclass(frozen=True)
class Attached:
    """A file a submitted message carries: its path, relative to the
    Workspace; its name, as the user gave it; its media type; and its size,
    in bytes."""
    path: str
    name: str
    media_type: str
    bytes: int


@dataclass(frozen=True)
class Submission:
    """A message submitted to the agent.

    session is the session it belongs to; context the session context it
    starts from, one text with the stable parts first; text the message's
    text, the empty text for a message of files alone. tools is whether
    the agent has its tools for it: False for an instruction of
    Theophilus's own that the agent answers in words only, such as its
    first words. attachments are the files the message carries, in their
    order, none unless given. The next four are what the agent is told by
    Theophilus, and not by the user, each the empty text for nothing: taken
    of the time that the message was taken at, quoting of what it quotes, and
    endings of how its replies, and the messages to it, before this one were
    ended, each told with it always; and opening when the message begins the
    provider's conversation for its session, and only then. How these five
    reach the agent is the adapter's own. stop is the word to end the
    message's run, which says nothing of what the message is; an instruction
    of Theophilus's own is ended by none."""
    session: str
    context: str
    text: str
    tools: bool = True
    attachments: tuple[Attached, ...] = ()
    taken: str = ""
    quoting: str = ""
    endings: str = ""
    opening: str = ""
    stop: Stop = field(default_factory=Stop, compare=False)


@dataclass(frozen=True)
class CutCall:
    """A tool call, the agent's or a subagent's, that was cut off before it
    had finished: its tool's full name, and by what the agent knows it, its
    command, its path or its title, None for one that has none of them. All
    of it is for the agent to read, and never for the log."""
    tool: str
    what: str | None = None


@dataclass(frozen=True)
class Ending:
    """How the run of a message was ended before it ended by itself, and what
    the agent is still to be told of its reply.

    cause is one of CAUSES, or a word that this version does not know, where
    a later one recorded the ending: whoever reads it takes any. missing is
    the text of the reply that the provider's own conversation may lack, the
    empty text for none; and cut the calls that were cut off and may be half
    done, in the order they were made. started is whether a run of the
    message had started, as one does once the provider begins to give what
    the agent does: where none had, as while the message waited for its turn,
    or while the provider's program was starting, there is no reply to tell
    of."""
    cause: str
    missing: str = ""
    cut: tuple[CutCall, ...] = ()
    started: bool = True

    @property
    def called_off(self) -> bool:
        """Whether the message was ended while there was no agent to stop:
        somebody asked for it, and no run of it had started. At a limit the
        agent was running, though it may have given nothing yet."""
        return not self.started and self.cause in ASKED_FOR


@dataclass(frozen=True)
class Reply:
    """The agent's reply to a message.

    text is its text. context_tokens is how many tokens the conversation
    holds in the Model's context window after the reply, and
    context_window that window's size, which the context bar shows. Each
    number is None when the provider did not report it. ended is None for a
    whole reply. For one that was ended it says how, and text is all of it
    that was streamed, the empty text where nothing was."""
    text: str
    context_tokens: int | None = None
    context_window: int | None = None
    ended: Ending | None = None

    @property
    def context(self) -> tuple[int | None, int | None] | None:
        """The context's two numbers as the reply leaves them, or None where
        it leaves those of the reply before it: one that was ended before the
        agent gave both, since those are still the last there are."""
        numbers = self.context_tokens, self.context_window
        return numbers if self.ended is None or None not in numbers else None


@dataclass(frozen=True)
class Answer:
    """The model's answer to a memory prompt: its text, and the call's
    usage as the provider reported it, or None."""
    text: str
    usage: dict[str, Any] | None = None


@dataclass(frozen=True)
class Usage:
    """How much of the account's usage window is spent, as a run reported
    it.

    window is the window's length, in seconds; used the share of it spent,
    from 0 to 1; resets_at when the window starts again, an aware
    datetime; and read_at the time all this is of, when the provider's
    adapter read it from the run, an aware datetime too, or None for a usage
    whose time is not known."""
    window: int
    used: float
    resets_at: datetime
    read_at: datetime | None = None


# How a subagent stands: at work; ended with its work done; ended by a
# failure; and stopped before its work was done, by the provider or because
# its run ended.
WORKING = "working"
DONE = "done"
FAILED = "failed"
STOPPED = "stopped"


@dataclass(frozen=True)
class Subagent:
    """An agent that the agent started inside a message's run, to do a part
    of the work, or that another such agent did.

    id is opaque, and the same for the subagent's whole life. title is what
    the agent that started it called its task, and may be empty; step its
    latest step, in a few words, or None before it has told one. Both are
    the Model's own words: untrusted text, for the user to read and never
    for the log. state is WORKING, DONE, FAILED or STOPPED. started_at is
    when it started and ended_at when it ended, each an aware datetime, None
    while it works. parent is the id of the subagent that started it, or
    None for one the agent itself did."""
    id: str
    title: str
    step: str | None
    state: str
    started_at: datetime
    ended_at: datetime | None = None
    parent: str | None = None


class Unavailable(Exception):
    """The provider could not make the call, and nothing reached the Model.

    reason is a word for why, such as "not_started" or "refused";
    exit_code the provider's run's exit code; timed_out_after the seconds
    after which it was stopped. Each is None when it does not apply."""

    def __init__(self, message: str = "", *, reason: str | None = None,
                 exit_code: int | None = None,
                 timed_out_after: float | None = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.exit_code = exit_code
        self.timed_out_after = timed_out_after


class ModelUnavailable(Unavailable):
    """The provider refused the model the call named, and nothing reached
    the Model.

    The model does not exist, or the account cannot use it. model is its
    name, or None when the provider named none. The message is one plain
    sentence that names it and says it is not available, and reason is
    "model_unavailable"."""

    def __init__(self, model: str | None, *,
                 exit_code: int | None = None) -> None:
        said = f"The model {model} is not available." if model else \
            "The model is not available."
        super().__init__(said, reason="model_unavailable",
                         exit_code=exit_code)
        self.model = model


class CallFailed(Exception):
    """The call was made and failed.

    usage is the failed call's usage as the provider reported it, or None.
    reason, exit_code and timed_out_after are as for Unavailable."""

    def __init__(self, message: str,
                 usage: dict[str, Any] | None = None, *,
                 reason: str | None = None, exit_code: int | None = None,
                 timed_out_after: float | None = None) -> None:
        super().__init__(message)
        self.usage = usage
        self.reason = reason
        self.exit_code = exit_code
        self.timed_out_after = timed_out_after


class TimedOut(CallFailed):
    """The call was made and stopped at its time limit, which is
    timed_out_after, in seconds. What it had done by then is done. reason is
    "timed_out"."""

    def __init__(self, message: str,
                 usage: dict[str, Any] | None = None, *,
                 timed_out_after: float,
                 exit_code: int | None = None) -> None:
        super().__init__(message, usage, reason=TIMED_OUT,
                         exit_code=exit_code,
                         timed_out_after=timed_out_after)


@runtime_checkable
class Provider(Protocol):
    """The Provider port.

    reports_usage is whether the provider's runs report the account's
    Usage, and is known before any has."""

    reports_usage: bool

    def submit(self, submission: Submission,
               on_text: Callable[[str], None] | None = None) -> Reply:
        """Submit a message to the agent and return the agent's reply.

        It runs in the provider's conversation for its session. Before it
        starts the agent, the provider reads the MCP server list through
        User settings, and looks for the modules, the services installed with
        Theophilus. The agent's tools are the provider's, the Tool server's
        and theirs, and each permission request goes to Guardrails. A
        submission whose tools is False is answered with no tool at all:
        none of the provider's, the Tool server's, a module's or an External
        MCP server's, the account's own included. So it raises no permission
        request, the MCP server list is not read for it, and no module is
        looked for. It is in the session's conversation, so the next message
        continues it.

        The agent may start subagents. Each has the agent's tools, or fewer,
        under the same permissions, but that it can change nothing in a
        module, and by the time submit returns or raises every one of them has
        ended.

        The provider's conversation is named from the session's ID. So a
        session's ID must never be reused for another conversation by
        anything that shares the provider's home, as a random ID never is.
        A session's messages run one at a time: a second submit for a
        session waits until the first has ended, and two sessions never
        wait for each other.

        Whatever the user typed reaches the agent as a message. A message
        the provider's program would read as its own command may be passed
        with a mark before it, such as a space; the text itself is never
        changed. Nothing the provider says on its own account, without the
        Model, is ever a Reply: such a run raises Unavailable.

        The reply's text streams: on_text, if given, is called with each
        piece in order, and the pieces joined are the Reply's text. An
        exception on_text raises stops the agent and is raised again. When
        submit raises, the pieces already passed to on_text are void.

        The submission's Stop ends the run, whenever it is set: before the run
        has begun, none begins, as the Reply's Ending then says, and once the
        run has given its whole reply, the reply stands. Otherwise what was
        streamed by then is the reply, with its Ending, as it is where the run
        reaches a limit of its own."""
        ...

    def background(self, prompt: str, schema: dict[str, Any]) -> Answer:
        """Send a memory prompt to the Model as one stateless completion
        with no tools, and return the answer, which the JSON Schema
        describes."""
        ...

    def models(self) -> tuple[ModelChoice, ...]:
        """Return the models that may be chosen for each of ROLES, the same
        for every role: ModelChoice(None, "Default") first, then each model
        the provider accepts, by the name it takes. Nothing is started to
        list them."""
        ...
