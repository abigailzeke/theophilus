"""Guardrails: decides each permission request Claude Code sends.

It decides from the user's grants, which it reads and saves through User
settings. It decides which of the agent's tool calls run, not what a
program the agent started does. Claude Code sends each request through
the Tool server's permission tool, with the call's tool_name and input.
Guardrails cannot tell such a request from one a program of the agent's
sends, so no answer gives a request more than the same request from
Claude Code would get. A subagent's request has the form of the agent's
own and names no subagent, so it is decided as the agent's own is, but for
a change in a module, where whose the call is counts, by the call's ID. A
grant is made from the request's tool_name and input as received, by a
fixed table, and never taken from the request. It is matched by equality:
never as a pattern, and never by comparing serialised text.

A request is answered in this order:

  0. Guardrails has stopped, or the open turn's run is being ended:
     denied, whatever covers it.
  1. A tool of the Tool server itself: one of the tools it is told the
     agent calls unasked, the search tool, the present tool and the work
     queue's, is allowed; any other denied.
  2. An operation of a module, a service installed with Theophilus, by
     what the module declares of it and never by its name: one that reads
     alone is allowed. One that changes nothing outside the module is
     allowed at the agent's own call while a message's turn runs, and any
     other call of it is denied: while no turn runs, and one of a
     subagent's or of a caller that cannot be told. Any other goes on.
  3. A Write or an Edit of a file under the Workspace's OUTPUTS folder,
     as outputs_write decides it: allowed.
  4. A shell request of a run started with every-shell-command on: no
     grant answers it, and it goes on to 6 with no grant on offer.
  5. Covered by saved grants: allowed.
  6. A message's turn runs and fewer than WAITING_LIMIT requests wait:
     put to the user, and it waits.
  7. Otherwise: denied.

Whose a module's change is may be waited for, until the run's stream tells
it. No other request waits meanwhile, and the turn is looked at again
after.

A Write or an Edit is allowed under OUTPUTS only when its file_path passes
the rule a grant's path is held to, absolute and normalised, its input
holds only the fields KNOWN_FIELDS knows for its tool, and its real path,
read as the request arrives, lies under the Workspace's real path
followed by /outputs/: computed from the Workspace, and never from the
folder OUTPUTS itself, so that a link put in its place, or anywhere on
the path, leads out of it and asks. Anything else, a relative path among
them, is decided as before. A known limit: a link swapped in between the
decision and the write, or a file under OUTPUTS that is a hard link to
one elsewhere, which already needs rights in the Workspace that reach
every file the account can.

Every-shell-command is read once, by run_starts, which the provider's
adapter calls before it starts a message's run. The value is tied to the
open turn's run, and when it is on the adapter starts the run with the
provider's own rule that allows its shell tool. The provider's checks
then still send a request for a plain write to a file such as .zshrc, or
a plain removal of the working directory or a folder above it. The same
act through another program, such as python or sh, runs unasked. A
program the agent started can also send a shell request of its own,
which Guardrails cannot tell from the provider's. So each shell request
of such a run is put to the user with "Allow" and "Deny" only, listed
with run_under_setting, and neither a grant nor the setting answers it.
A shell request is decided by what its run was started with, never by
the setting when the request arrives. One tied to no run (outside any
turn, or before the turn's run has started) is decided as with the
setting off. Turning the setting on or off changes nothing for a run
already started, and settles no waiting request.

What a grant names, by the request's tool:

  Bash       A family: a command's program, as written. A line reads
             as plain commands joined by &&, ||, ;, | or a line feed,
             each command's program its first word (families_of): a
             bare name, or an absolute path with no . or .. part, and
             none of NO_FAMILY. One grant is offered for each family of
             the line not yet granted. Saved families cover a line only
             when every command of it is of one.
  Write,     The tool and the file at one path, when file_path is
  Edit       absolute and normalised.
  Read       The file at one path, the same.
  WebFetch   One host, when the URL is http or https, with no user
             information, no backslash and no IP literal, and the host
             is not localhost or under it: in lower case, with no
             trailing dot, in ASCII.
  WebSearch  The tool.
  mcp__<s>   The tool's full name, with any input. "Always allow" only
  __<t>      when the name holds no * and the tool is in the run's own
             tool list.
  any other  Nothing.

No grant covers, and no "Always allow" is offered for:

- an input with a field the table does not know for its tool
  (KNOWN_FIELDS);
- a shell request whose dangerouslyDisableSandbox is anything but false
  (false is read as absent);
- a subject that holds a control or format character, a lone surrogate
  or a line separator, or is longer than SUBJECT_LIMIT characters;
- a family or host with a character outside ASCII.

Nothing is normalised: the subject saved is the subject shown.

Requests are put to the user only while a message's turn runs, inside
turn(), which the composition root binds round the Chat turn. Its window
closes TURN_MARGIN seconds before the turn's own limit, so the user's
time to answer counts against that limit, and a request still waiting
then is withdrawn. The margin leaves the agent time to go on without the
call, a refused subagent to end first, and still to answer.

Once a turn's run is being ended, run_ends has every request of that turn
refused, those that wait and those that come after, until the turn ends: a
run that is ended sends its waiting call again as a new one, and the user
is not asked about a reply that is over.

A waiting request has an ID of 128 random bits from secrets, which never
reaches Claude Code. It is listed for whoever asks, with the tool, the
input as received, the grants on offer and when it will be withdrawn.
Every watcher gets an event when it starts to wait, and when it is
settled or withdrawn. The first answer settles it, under one lock:

- "allow" allows it and saves nothing;
- "always", taken only when grants are on offer, saves those grants
  alone and allows it. Every other waiting request the saved grants now
  cover is then allowed at once, settled by "grant", except a shell
  request of a run started under the setting;
- "deny" refuses it and saves nothing.

A second answer, and an answer to a withdrawn request, each raise an
error of their own and save nothing. A request is withdrawn, saving
nothing, when its connection closes, when its run is being ended, when its
turn ends, when Guardrails or the Tool server stops, and at its time limit.

Every deny carries a fixed message that is not empty and holds no ID:
an empty one would break the session's conversation for good.

Each watcher has its own queue and thread, so one that blocks, as a
stream whose reader has stopped does, holds up nothing else: no listing,
answer, request, turn's end or stop. Its events are queued in the order
things happened, without waiting, and delivered in that order. A watcher
whose queue holds WATCHER_QUEUE undelivered events is dropped and logged;
it then learns what waits by listing.

A request decided at once, without the user, is a Decided, whose by
says why in one word of DECIDED_BY, so the composition root can record
the decision. Guardrails' own log entries, when it has a log: a watcher
dropped, a watcher failed (by the error's class), settings unreadable,
each run's tool list (by its count), and the setting each run read.

clock, a monotonic clock in seconds, measures the time limits; now, the
date and time, gives the time a request is listed as withdrawn at."""

import ipaddress
import os
import queue
import re
import secrets
import threading
import time
import unicodedata
from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from theophilus.claude_code_tools import (
    BASH,
    EDIT,
    FILE_TOOLS,
    KNOWN_FIELDS,
    MCP_PREFIX,
    PLAIN_MCP_TOOL,
    WEB_FETCH,
    WEB_SEARCH,
    WRITE,
)
from theophilus.ports.files import OUTPUTS
from theophilus.ports.log import Entry, Log
from theophilus.ports.module_server import Operation
from theophilus.user_settings import (
    Grant,
    Settings,
    SettingsUnreadable,
    UserSettings,
)

# How many requests may wait for the user at once; one more is denied.
# Subagents work side by side, so several may each be asking. Every watcher
# is given two events of a request and every open App two notices, one as
# it is raised and one as it is settled, so twice this many stay under
# WATCHER_QUEUE and under notices.HELD.
WAITING_LIMIT = 32

# Seconds before the turn's own limit at which a waiting request is
# withdrawn.
TURN_MARGIN = 120

# Most characters a subject, family, path, host or tool name may hold and
# be offered.
SUBJECT_LIMIT = 500

# How many settled and withdrawn requests are remembered, so that a late
# answer learns which it was.
REMEMBERED = 1000

# Undelivered events a watcher may hold; one more drops it.
WATCHER_QUEUE = 256

# What the Model is told of each deny.
REFUSED = "The user refused this call."
TIMED_OUT = "The user did not answer in time, so this call was refused."
NO_TURN = "Nobody can be asked for permission now, so this call was refused."
TOO_MANY = ("Too many permission requests are waiting, so this call was "
            "refused.")
ENDED = ("The message's turn ended before the user answered, so this call "
         "was refused.")
NOT_CALLABLE = "This tool cannot be called."
UNREADABLE = ("This permission request could not be read, so this call was "
              "refused.")

# What the Model is told of each change in a module that is refused.
UNCHANGED = "Nothing was changed: "
NO_CHANGE_NOW = UNCHANGED + ("no message is being answered. This can be "
                             "changed only while you reply to one.")
FROM_SUBAGENT = UNCHANGED + ("only the agent changes this, and a subagent "
                             "made this call. Put what is to be changed in "
                             "your answer to the agent.")
UNKNOWN_CALLER = UNCHANGED + ("only the agent changes this, and who made this "
                              "call could not be told. If you are a subagent, "
                              "put what is to be changed in your answer to "
                              "the agent. If you are the agent, make the call "
                              "once more.")

# The answers a waiting request takes.
ANSWERS = ("allow", "always", "deny")

# Why a waiting request was withdrawn, and why one that came after was
# refused: its turn's run is being ended.
RUN_ENDING = "run_ending"

# Why a waiting request was withdrawn.
CONNECTION_CLOSED = "connection_closed"
TURN_ENDED = "turn_ended"
STOPPING = "stopping"
TIME_LIMIT = "timed_out"

# What settled a waiting request that was not withdrawn: the user's answer,
# or a grant that another answer saved.
BY_USER = "user"
BY_GRANT = "grant"

# Why a request was decided at once, without the user: one of the Tool
# server's tools the agent calls unasked (allowed); another Tool server
# tool (cannot be called); an operation of a module (allowed), or a change in
# one that is not the agent's to make then (refused); a Write or an Edit under
# OUTPUTS (allowed); the saved grants; Guardrails stopped; an unreadable
# request; no message's turn running; too many waiting; no time left in the
# turn; and RUN_ENDING.
OWN_TOOL = "own_tool"
NOT_CALLABLE_TOOL = "not_callable"
MODULE_CALL = "module"
MODULE_REFUSED = "module_refused"
OUTPUTS_WRITE = "outputs"
BY_GRANT_AT_ONCE = "grant"
STOPPED = "stopped"
UNREADABLE_REQUEST = "unreadable"
NO_TURN_RUNNING = "no_turn"
TOO_MANY_WAITING = "too_many"
NO_TIME_LEFT = "timed_out"
DECIDED_BY = (OWN_TOOL, NOT_CALLABLE_TOOL, MODULE_CALL, MODULE_REFUSED,
              OUTPUTS_WRITE, BY_GRANT_AT_ONCE, STOPPED, UNREADABLE_REQUEST,
              NO_TURN_RUNNING, TOO_MANY_WAITING, NO_TIME_LEFT, RUN_ENDING)

# The tools whose write outputs_write may allow.
WRITING_TOOLS = frozenset({WRITE, EDIT})

# The shell tool, the one every-shell-command concerns.
SHELL_TOOL = BASH

# The field of a shell request's input that asks to run outside a sandbox.
NO_SANDBOX = "dangerouslyDisableSandbox"

# Programs and shell words that belong to no family, compared by name in
# lower case: those that only run what follows them, and the shell's
# builtins that change its state for what follows, such as what a later
# command's name runs. A line with one as a command's program has no
# family.
NO_FAMILY = frozenset({
    # Programs that run the command they are given, and the shells.
    "sudo", "doas", "env", "command", "exec", "eval", "xargs", "nohup",
    "time", "timeout", "nice", "watch", "source", ".",
    "sh", "bash", "zsh", "dash", "ksh", "fish", "csh", "tcsh",
    "su", "runuser", "pkexec", "setsid", "stdbuf", "chroot", "ionice",
    "caffeinate", "flock", "script", "unbuffer",
    "arch", "xcrun", "sandbox-exec", "taskpolicy", "setpriv", "unshare",
    "chrt", "taskset", "sg", "npx", "uvx",
    # The same, under the names Homebrew gives GNU's, and other runners of
    # a package.
    "genv", "gtimeout", "gnice", "gnohup", "gstdbuf", "gchroot", "bunx",
    "pnpx",
    # The shell's own words that run what follows them.
    "if", "then", "else", "elif", "fi", "case", "esac", "for", "select",
    "while", "until", "do", "done", "in", "function", "repeat", "coproc",
    "builtin", "trap", "sched", "noglob", "nocorrect", "-",
    # The shell's builtins that change its state for what follows them.
    "export", "typeset", "declare", "local", "readonly", "integer", "float",
    "set", "setopt", "unsetopt", "emulate", "shopt", "alias", "unalias",
    "hash", "rehash", "enable", "disable", "zmodload", "autoload",
    "functions", "unfunction", "unset", "let", "read", "mapfile",
    "readarray",
})

# What a line may never hold, quoted or not: command and process
# substitution, an expansion that runs or evaluates, a quoting that
# decodes, and zsh's dynamic directory names.
NEVER = ("$(", "`", "<(", ">(", "${", "$[", "$'", '$"', "~[")

# Characters a command's program may be written with: none that the shell
# expands, quotes, assigns or reads as an operator.
PROGRAM = re.compile(r"[A-Za-z0-9_./+@:,-]+")

# What may follow a $ outside single quotes: a name, a digit, or a special
# parameter.
PARAMETER = re.compile(r"[A-Za-z0-9_?#@*!$-]")

# A host that may be offered: labels of lower-case letters, digits and
# hyphens, none beginning or ending with a hyphen.
_LABEL = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
HOST = re.compile(rf"{_LABEL}(?:\.{_LABEL})*")

# A host's last label that a URL parser reads as an IPv4 number, decimal
# or hexadecimal.
NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")

# Unicode general categories no subject may hold: controls, formats,
# surrogates, and line and paragraph separators.
UNSHOWN = frozenset({"Cc", "Cf", "Cs", "Zl", "Zp"})


class UnknownRequest(Exception):
    """No request was given that ID, or it is long forgotten."""


class AlreadyAnswered(Exception):
    """The request was settled by an earlier answer."""


class Withdrawn(Exception):
    """The request was withdrawn before it was answered."""


class NotOffered(Exception):
    """The answer "always" was given to a request that offers no grant."""


class UnknownGrant(Exception):
    """No saved grant has that ID."""


@dataclass(frozen=True)
class Waiting:
    """A request waiting for the user, as it is listed.

    offered is empty when "Always allow" is not offered. withdrawn_at is
    when it will be withdrawn, and seconds_left the seconds until then.
    run_under_setting is whether it is a shell request of a run started
    with every-shell-command on: the user's to allow once or deny, with no
    grant on offer."""
    id: str
    tool: str
    input: dict[str, Any]
    offered: tuple[Grant, ...]
    withdrawn_at: datetime
    seconds_left: float
    run_under_setting: bool = False


@dataclass(frozen=True)
class Settled:
    """A waiting request, settled or withdrawn.

    answer is the answer that settled it, and by what settled it: "user",
    the user's answer, or "grant", a grant another answer saved that
    covers it. withdrawn is why it was withdrawn; answer and by are then
    None."""
    id: str
    answer: str | None = None
    withdrawn: str | None = None
    by: str | None = None


@dataclass(frozen=True)
class Answered:
    """The answer that settled a request, and the grants it saved."""
    id: str
    answer: str
    saved: tuple[Grant, ...]


def allow() -> dict[str, str]:
    """The permission tool's answer that allows a call, its input
    unchanged."""
    return {"behavior": "allow"}


def deny(message: str) -> dict[str, str]:
    """The permission tool's answer that refuses a call with message.

    The Model is told message, which is never empty."""
    if not message:
        raise ValueError("a deny's message is never empty")
    return {"behavior": "deny", "message": message}


class Decided:
    """A request answered at once, without the user. by is a word of
    DECIDED_BY saying why."""

    def __init__(self, result: dict[str, str],
                 by: str | None = None) -> None:
        self.result = result
        self.by = by

    def wait(self, seconds: float) -> dict[str, str]:
        return self.result

    def withdraw(self, reason: str) -> None:
        pass


class Guardrails:
    """The permissions of the agent's tool calls, under the user's grants.

    own_tools is the prefix of the Tool server's tools' full names, such as
    "mcp__theophilus__". unasked is the full names of the Tool server's
    tools the agent calls unasked, each one of its own.
    operation gives a module's operation by its full name, as the latest
    message's run found it, or None for any other tool; and agents_own whether
    a call is the agent's own, by its ID: False for a subagent's, and None
    where it cannot be told. That may wait for the run's stream.
    workspace is the Workspace, whose OUTPUTS folder a Write or an Edit is
    allowed in unasked; with None, no Write or Edit is allowed so.
    turn_limit is the seconds a message's turn may take, and margin how
    long before it a waiting request is withdrawn. clock is a monotonic
    clock in seconds, now the date and time, and new_id makes a request's
    ID. watcher_queue is how many undelivered events a watcher may hold
    before it is dropped. log is the Log port for Guardrails' own entries;
    with None, they are not recorded."""

    def __init__(self, settings: UserSettings, *, own_tools: str,
                 unasked: Iterable[str], turn_limit: float,
                 operation: Callable[[str], Operation | None] =
                 lambda tool: None,
                 agents_own: Callable[[str | None], bool | None] =
                 lambda call: None,
                 margin: float = TURN_MARGIN,
                 waiting_limit: int = WAITING_LIMIT,
                 watcher_queue: int = WATCHER_QUEUE,
                 clock: Callable[[], float] = time.monotonic,
                 now: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 new_id: Callable[[], str] =
                 lambda: secrets.token_hex(16),
                 log: Log | None = None,
                 workspace: str | os.PathLike[str] | None = None) -> None:
        unasked = frozenset(unasked)
        if not own_tools or not all(isinstance(tool, str) and
                                    tool.startswith(own_tools)
                                    for tool in unasked):
            raise ValueError("each tool called unasked is one of the Tool "
                             "server's own tools")
        self.settings = settings
        self.own_tools = own_tools
        self.unasked = unasked
        self.operation = operation
        self.agents_own = agents_own
        self.workspace = None if workspace is None else os.fspath(workspace)
        self.turn_limit = turn_limit
        self.margin = margin
        self.waiting_limit = waiting_limit
        self.watcher_queue = watcher_queue
        self.clock = clock
        self.now = now
        self.new_id = new_id
        self.log = log
        self._lock = threading.Lock()
        # The clock time at which the open turn's window closes, or None
        # while no turn runs.
        self._closes: float | None = None
        # Whether the open turn's run started with every-shell-command on:
        # False while no turn runs, and until its run starts.
        self._shell_rule = False
        # Whether the open turn's run is being ended.
        self._run_ending = False
        self._run_tools: frozenset[str] = frozenset()
        self._waiting: dict[str, _Request] = {}
        self._past: OrderedDict[str, str] = OrderedDict()
        self._stopped = False
        self._watchers: list[_Watcher] = []

    # The turn.

    @contextmanager
    def turn(self) -> Iterator[None]:
        """Open the window in which requests are put to the user, for one
        message's turn.

        Closes it when the turn ends, withdrawing every request still
        waiting. The window also closes by itself margin seconds before
        turn_limit."""
        with self._lock:
            if self._closes is not None:
                raise RuntimeError("a turn is running already")
            self._closes = self.clock() + self.turn_limit - self.margin
            self._run_tools = frozenset()
        try:
            yield
        finally:
            with self._lock:
                self._closes = None
                self._shell_rule = False
                self._run_ending = False
                self._run_tools = frozenset()
                self._withdraw_all(TURN_ENDED, ENDED)

    def run_starts(self) -> bool:
        """Read every-shell-command for the message's run that is starting.

        Reads the setting once, ties it to the open turn's run, and returns
        it; when True, the provider's adapter starts the run with the
        provider's rule that allows its shell tool. Each shell request of
        the run is then decided by this value, whatever the setting is
        turned to later. With no turn open, or once stopped, no run can be
        tied to it: reads nothing and returns False. Only True counts as on,
        and unreadable settings as off."""
        with self._lock:
            if self._closes is None or self._stopped:
                return False
            on = self._settings().every_shell_command is True
            self._shell_rule = on
        self._record("setting_read", "info" if on else "debug",
                     {"every_shell_command": on})
        return on

    def run_tools(self, tools: Iterable[str]) -> None:
        """Take the running run's tool list, from its start: the External
        MCP servers' tools that "Always allow" may name."""
        with self._lock:
            self._run_tools = frozenset(tool for tool in tools
                                        if isinstance(tool, str))
            count = len(self._run_tools)
        self._record("run_tools", "debug", {"tools": count})

    def run_ends(self) -> None:
        """Take it that the open turn's run is being ended: withdraw every
        waiting request, and refuse every later one of the turn, whatever
        covers it. With no turn open, does nothing."""
        with self._lock:
            if self._closes is not None:
                self._run_ending = True
                self._withdraw_all(RUN_ENDING, ENDED)

    # A request.

    def request(self, tool_name: Any, input: Any,
                tool_use_id: Any = None) -> "Decided | _Request":
        """Decide a permission request as received: at once, or by putting
        it to the user.

        Returns what the permission tool waits on. tool_use_id, the call's
        ID, says whose a change in a module is, and nothing else is decided
        by it."""
        with self._lock:
            if (refused := self._refused()) is not None:
                return refused
            # What this request's run was started with: a shell request of
            # a run started under the setting is the user's to answer, and
            # no grant answers it.
            ruled = tool_name == SHELL_TOOL and self._shell_rule
        if not isinstance(tool_name, str) or not isinstance(input, dict):
            return Decided(deny(UNREADABLE), UNREADABLE_REQUEST)
        if tool_name.startswith(self.own_tools):
            if tool_name in self.unasked:
                return Decided(allow(), OWN_TOOL)
            return Decided(deny(NOT_CALLABLE), NOT_CALLABLE_TOOL)
        operation = self.operation(tool_name)
        if operation is not None and operation.reads:
            return Decided(allow(), MODULE_CALL)
        if operation is not None and operation.closed:
            return self._change(tool_use_id)
        if self.workspace is not None and \
                outputs_write(tool_name, input, self.workspace):
            return Decided(allow(), OUTPUTS_WRITE)
        subjects: tuple[Grant, ...] | None = None
        held: set[tuple[str, str | None]] = set()
        if not ruled:
            settings = self._settings()
            subjects = subjects_of(tool_name, input)
            held = {grant.key for grant in settings.saved_grants}
            if subjects and all(subject.key in held for subject in subjects):
                return Decided(allow(), BY_GRANT_AT_ONCE)
        with self._lock:
            if (refused := self._refused()) is not None:
                return refused
            if self._closes is None:
                return Decided(deny(NO_TURN), NO_TURN_RUNNING)
            self._expire()
            if len(self._waiting) >= self.waiting_limit:
                return Decided(deny(TOO_MANY), TOO_MANY_WAITING)
            left = self._closes - self.clock()
            if left <= 0:
                return Decided(deny(TIMED_OUT), NO_TIME_LEFT)
            offered: tuple[Grant, ...] = ()
            if subjects and (not tool_name.startswith(MCP_PREFIX) or
                             tool_name in self._run_tools):
                offered = tuple(subject for subject in subjects
                                if subject.key not in held)
            ident = self.new_id()
            while ident in self._waiting or ident in self._past:
                ident = self.new_id()
            request = _Request(self, ident, tool_name, input, subjects or (),
                               offered, self._closes,
                               self.now() + timedelta(seconds=left),
                               run_under_setting=ruled)
            self._waiting[ident] = request
            self._publish(request.listed(left))
        return request

    # The App.

    def waiting(self) -> tuple[Waiting, ...]:
        """Return the requests waiting for the user, oldest first."""
        with self._lock:
            self._expire()
            now = self.clock()
            return tuple(request.listed(request.closes - now)
                         for request in self._waiting.values())

    def answer(self, ident: str, answer: str) -> Answered:
        """Settle the request with the user's answer: "allow", "always" or
        "deny".

        "always" also allows every other waiting request that the grants it
        saves now cover. Raises UnknownRequest for an ID never given,
        AlreadyAnswered or Withdrawn for one settled or withdrawn before,
        and NotOffered for "always" where it was not offered; none saves
        anything. A failure to save the grants raises, and leaves the
        request waiting."""
        if answer not in ANSWERS:
            raise ValueError(f"an answer is one of {', '.join(ANSWERS)}")
        with self._lock:
            self._expire()
            known = isinstance(ident, str)
            request = self._waiting.get(ident) if known else None
            if request is None:
                past = self._past.get(ident) if known else None
                if past == "settled":
                    raise AlreadyAnswered(ident)
                if past == "withdrawn":
                    raise Withdrawn(ident)
                raise UnknownRequest(ident)
            saved: tuple[Grant, ...] = ()
            if answer == "always":
                if not request.offered:
                    raise NotOffered(ident)
                saved = self.settings.add_grants(request.offered)
            self._settle(request, deny(REFUSED) if answer == "deny"
                         else allow(), "settled",
                         Settled(ident, answer=answer, by=BY_USER))
            if answer == "always":
                self._allow_covered()
        return Answered(ident, answer, saved)

    def watch(self, watcher: Callable[[Waiting | Settled], None]
              ) -> Callable[..., bool]:
        """Deliver each request to watcher as it starts to wait, and as it is
        settled or withdrawn, in order, on a thread of its own.

        Returns unwatch(drain=None). It delivers the events already queued,
        then ends the thread, waiting at most drain seconds when drain is
        given, and returns whether the thread has ended."""
        one = _Watcher(watcher, self.watcher_queue, self._watcher_failed)
        with self._lock:
            self._watchers.append(one)

        def unwatch(drain: float | None = None) -> bool:
            with self._lock:
                if one in self._watchers:
                    self._watchers.remove(one)
                one.end()
            if drain is not None:
                one.thread.join(drain)
            return not one.thread.is_alive()
        return unwatch

    def told(self, timeout: float) -> bool:
        """Wait at most timeout seconds until every watcher has been given
        every event queued for it. Returns whether each has."""
        ends = time.monotonic() + timeout
        with self._lock:
            watchers = list(self._watchers)
        return all(one.idle(max(0.0, ends - time.monotonic()))
                   for one in watchers)

    def grants(self) -> tuple[Grant, ...]:
        """Return the saved grants of a known shape."""
        return self.settings.read().saved_grants

    def every_shell_command(self) -> bool:
        """Whether the setting that allows every shell command is on."""
        return self.settings.read().every_shell_command

    def remove_grant(self, ident: str) -> None:
        """Remove the saved grant with that ID, or raise UnknownGrant."""
        if not self.settings.remove_grant(ident):
            raise UnknownGrant(ident)

    def set_every_shell_command(self, on: bool) -> None:
        """Turn every-shell-command on or off from the next run.

        A run already started keeps what it read as it started, and no
        waiting request is settled."""
        self.settings.set_every_shell_command(on)

    def stop(self) -> None:
        """Withdraw every waiting request, and deny every later one, whatever
        covers it."""
        with self._lock:
            self._stopped = True
            self._withdraw_all(STOPPING, ENDED)

    # Within.

    def _change(self, call: Any) -> Decided:
        """Decide a call that changes something in a module alone, by the
        call's ID."""
        if (refused := self._no_change()) is not None:
            return refused
        # This may wait, and holds no lock, so that no other request does.
        own = self.agents_own(call if isinstance(call, str) else None)
        if (refused := self._no_change()) is not None:
            return refused
        if own is True:
            return Decided(allow(), MODULE_CALL)
        return Decided(deny(UNKNOWN_CALLER if own is None
                            else FROM_SUBAGENT), MODULE_REFUSED)

    def _no_change(self) -> Decided | None:
        """The refusal of any change in a module there is now, whoever makes
        it, or None."""
        with self._lock:
            if (refused := self._refused()) is None and self._closes is None:
                return Decided(deny(NO_CHANGE_NOW), NO_TURN_RUNNING)
            return refused

    def _refused(self) -> Decided | None:
        """The refusal of any request there is now, whatever covers it, or
        None. Called with the lock held."""
        if self._stopped:
            return Decided(deny(ENDED), STOPPED)
        return Decided(deny(ENDED), RUN_ENDING) if self._run_ending else None

    def _settings(self) -> Settings:
        """Read the settings. When the file cannot be read, returns settings
        with no grant and the setting off, so the request is still put to
        the user."""
        try:
            return self.settings.read()
        except SettingsUnreadable:
            self._record("settings_unreadable", "warning", {})
            return Settings()

    def _record(self, name: str, level: str, fields: dict[str, Any]) -> None:
        """Record one of Guardrails' own entries. Never raises, and never
        waits, since a log only queues."""
        if self.log is None:
            return
        try:
            self.log.record(Entry(
                time=self.now(), component="guardrails", name=name,
                level=level, fields=fields))  # type: ignore[arg-type]
        except Exception:
            pass

    def _watcher_failed(self, error: BaseException) -> None:
        self._record("watcher_failed", "warning",
                     {"error": type(error).__name__})

    def _allow_covered(self) -> None:
        """Allow every waiting request that the saved grants now cover.
        Called with the lock held."""
        held = {grant.key for grant in self._settings().saved_grants}
        self._expire()
        for request in list(self._waiting.values()):
            if request.subjects and all(subject.key in held
                                        for subject in request.subjects):
                self._settle(request, allow(), "settled",
                             Settled(request.id, answer="allow",
                                     by=BY_GRANT))

    def _withdraw(self, request: "_Request", reason: str,
                  message: str) -> None:
        """Withdraw request if it still waits. Called with the lock held."""
        if request.id in self._waiting:
            self._settle(request, deny(message), "withdrawn",
                         Settled(request.id, withdrawn=reason))

    def _withdraw_all(self, reason: str, message: str) -> None:
        for request in list(self._waiting.values()):
            self._withdraw(request, reason, message)

    def _expire(self) -> None:
        """Withdraw every request past its time limit. Called with the lock
        held."""
        now = self.clock()
        for request in list(self._waiting.values()):
            if request.closes <= now:
                self._withdraw(request, TIME_LIMIT, TIMED_OUT)

    def _settle(self, request: "_Request", result: dict[str, str],
                how: str, event: Settled) -> None:
        del self._waiting[request.id]
        self._past[request.id] = how
        while len(self._past) > REMEMBERED:
            self._past.popitem(last=False)
        request.result = result
        request.done.set()
        self._publish(event)

    def _publish(self, event: Waiting | Settled) -> None:
        """Queue event for every watcher, without waiting, dropping any whose
        queue is full. Called with the lock held, so events are queued in
        the order things happened."""
        for one in list(self._watchers):
            if not one.put(event):
                self._watchers.remove(one)
                one.drop()
                self._record("watcher_dropped", "warning", {})


# Ends a watcher's thread.
_END = object()


class _Watcher:
    """One watcher, with its own queue and thread, that delivers each
    queued event in order. Once dropped, it delivers nothing more."""

    def __init__(self, deliver: Callable[[Waiting | Settled], None],
                 limit: int,
                 failed: Callable[[BaseException], None] =
                 lambda error: None) -> None:
        self.deliver = deliver
        self.failed = failed
        self.queue: queue.Queue = queue.Queue(maxsize=limit)
        self.dropped = False
        self._pending = 0
        self._idle = threading.Condition()
        self.thread = threading.Thread(target=self._run,
                                       name="guardrails-watcher", daemon=True)
        self.thread.start()

    def put(self, event: Waiting | Settled) -> bool:
        """Queue event without waiting. Returns False when the queue is
        full."""
        with self._idle:
            try:
                self.queue.put_nowait(event)
            except queue.Full:
                return False
            self._pending += 1
        return True

    def end(self) -> None:
        """End the thread once the queued events are delivered."""
        try:
            self.queue.put_nowait(_END)
        except queue.Full:
            self.drop()

    def drop(self) -> None:
        """Deliver nothing more, and end the thread once a delivery in
        flight returns."""
        self.dropped = True
        while True:
            try:
                self.queue.get_nowait()
            except queue.Empty:
                break
        with self._idle:
            self._pending = 0
            self._idle.notify_all()
        try:
            self.queue.put_nowait(_END)
        except queue.Full:
            pass

    def idle(self, timeout: float) -> bool:
        """Wait at most timeout seconds until every queued event is
        delivered. Returns whether it is."""
        with self._idle:
            return self._idle.wait_for(lambda: self._pending == 0, timeout)

    def _run(self) -> None:
        while True:
            event = self.queue.get()
            if event is _END:
                return
            try:
                if not self.dropped:
                    self.deliver(event)
            except Exception as error:
                try:
                    self.failed(error)
                except Exception:
                    pass
            finally:
                with self._idle:
                    self._pending = max(0, self._pending - 1)
                    self._idle.notify_all()


class _Request:
    """A request waiting for the user. The permission tool waits on it, and
    withdraws it when its connection closes."""

    def __init__(self, guardrails: Guardrails, ident: str, tool: str,
                 input: dict[str, Any], subjects: tuple[Grant, ...],
                 offered: tuple[Grant, ...], closes: float,
                 withdrawn_at: datetime, *,
                 run_under_setting: bool = False) -> None:
        self.guardrails = guardrails
        self.id = ident
        self.tool = tool
        self.input = input
        self.subjects = subjects
        self.offered = offered
        self.closes = closes
        self.withdrawn_at = withdrawn_at
        self.run_under_setting = run_under_setting
        self.result: dict[str, str] | None = None
        self.done = threading.Event()

    def listed(self, left: float) -> Waiting:
        return Waiting(self.id, self.tool, self.input, self.offered,
                       self.withdrawn_at, max(0.0, left),
                       self.run_under_setting)

    def wait(self, seconds: float) -> dict[str, str] | None:
        """Wait at most seconds for the request to be settled or withdrawn,
        withdrawing it at its time limit.

        Returns the permission tool's answer, or None while it still waits."""
        if not self.done.wait(seconds):
            with self.guardrails._lock:
                self.guardrails._expire()
        return self.result

    def withdraw(self, reason: str) -> None:
        """Withdraw the request if it still waits: its connection closed, or
        the Tool server is stopping."""
        with self.guardrails._lock:
            self.guardrails._withdraw(self, reason, ENDED)


def subjects_of(tool_name: str, input: dict[str, Any]
                ) -> tuple[Grant, ...] | None:
    """Return the grants a request for tool_name with input needs, each
    without an ID, by the fixed table; None when no grant can cover it."""
    if tool_name.startswith(MCP_PREFIX):
        # An External MCP server's tool is offered only by a plain name.
        if "*" in tool_name or not PLAIN_MCP_TOOL.fullmatch(tool_name) or \
                not _shown_whole(tool_name):
            return None
        return (Grant(tool_name),)
    known = KNOWN_FIELDS.get(tool_name)
    fields = set(input)
    if tool_name == BASH and input.get(NO_SANDBOX) is False:
        fields.discard(NO_SANDBOX)
    if known is None or not fields <= known:
        return None
    if tool_name == BASH:
        families = families_of(input.get("command"))
        if families is None or not all(
                family.isascii() and _shown_whole(family)
                for family in families):
            return None
        return tuple(Grant(BASH, family) for family in families)
    if tool_name in FILE_TOOLS:
        path = input.get("file_path")
        return (Grant(tool_name, path),) if _normal_path(path) else None
    if tool_name == WEB_FETCH:
        host = host_of(input.get("url"))
        return None if host is None else (Grant(WEB_FETCH, host),)
    return (Grant(WEB_SEARCH),)


def outputs_write(tool_name: str, input: dict[str, Any],
                  workspace: str) -> bool:
    """Whether a request is a Write or an Edit of a file under the
    Workspace's OUTPUTS folder, which is allowed unasked.

    Its file_path is absolute and normalised, as a grant's path is held to;
    its input holds only the fields its tool's input has; and the file's
    real path lies under the Workspace's real path followed by
    /OUTPUTS/, both read now. The folder OUTPUTS is never resolved by
    itself, so that a link at its place leads out of it. The file need not
    exist yet. A loop of links under OUTPUTS, which a real path that need
    not exist leaves unresolved, is allowed, and its write then fails."""
    if tool_name not in WRITING_TOOLS or \
            not set(input) <= KNOWN_FIELDS[tool_name]:
        return False
    path = input.get("file_path")
    if not _normal_path(path):
        return False
    folder = os.path.join(os.path.realpath(workspace), OUTPUTS, "")
    return os.path.realpath(path).startswith(folder)


def families_of(line: Any) -> tuple[str, ...] | None:
    """Return the families of a shell command line, or None.

    The families are each command's program as written, in order, once
    each. None when the line does not read as plain commands joined by &&,
    ||, ;, | or a line feed. When in doubt, no family. A line has no
    family when it holds:

    - quoted or not, any of NEVER;
    - outside quotes, a redirection, a single &, a parenthesis, a comment,
      or a $ that does not begin a parameter;
    - a quote left open; a control character other than tab or line feed;
      a lone surrogate; or an empty command where the shell would refuse
      one;
    - a command whose program fails _family."""
    if not isinstance(line, str) or any(bad in line for bad in NEVER):
        return None
    for character in line:
        if character not in "\t\n" and \
                unicodedata.category(character) in ("Cc", "Cs"):
            return None
    commands: list[tuple[list[str], str]] = []
    words: list[str] = []
    start: int | None = None
    at = 0

    def end_word() -> None:
        nonlocal start
        if start is not None:
            words.append(line[start:at])
            start = None

    def end_command(separator: str) -> None:
        nonlocal words
        end_word()
        commands.append((words, separator))
        words = []

    while at < len(line):
        character = line[at]
        following = line[at + 1:at + 2]
        if character in " \t":
            end_word()
            at += 1
        elif character == "\n":
            end_command("\n")
            at += 1
        elif character == "&":
            if following != "&":
                return None
            end_command("&&")
            at += 2
        elif character == "|":
            if following == "&":
                return None
            if following == "|":
                end_command("||")
                at += 2
            else:
                end_command("|")
                at += 1
        elif character == ";":
            if following in (";", "&", "|"):
                return None
            end_command(";")
            at += 1
        elif character in "<>()":
            return None
        elif character == "#" and start is None:
            return None
        else:
            if start is None:
                start = at
            if character == "'":
                close = line.find("'", at + 1)
                if close < 0:
                    return None
                at = close + 1
            elif character == '"':
                ends = _double_quoted(line, at + 1)
                if ends is None:
                    return None
                at = ends
            elif character == "\\":
                if following in ("", "\n"):
                    return None
                at += 2
            elif character == "$":
                if not PARAMETER.fullmatch(following):
                    return None
                at += 1
            else:
                at += 1
    end_command("")
    families: list[str] = []
    before = None
    for command, separator in commands:
        if not command:
            # An empty command, as the shell takes one: a blank line, or
            # what follows a last ; or line feed.
            if before not in (None, ";", "\n") or \
                    separator not in ("\n", "") or \
                    (before is None and separator == ""):
                return None
        else:
            program = command[0]
            if not _family(program):
                return None
            if program not in families:
                families.append(program)
        before = separator
    return tuple(families) or None


def _family(program: str) -> bool:
    """Whether a command's program, as written, may be a family.

    It must use PROGRAM's characters only, be a bare name or an absolute
    path with no ., .. or empty part, and not be, by name in any case, one
    of NO_FAMILY. Case is ignored because a Mac's disk finds Env as env."""
    if not PROGRAM.fullmatch(program):
        return False
    if "/" in program and (not program.startswith("/") or any(
            part in ("", ".", "..") for part in program.split("/")[1:])):
        return False
    return program.rsplit("/", 1)[-1].lower() not in NO_FAMILY


def _double_quoted(line: str, at: int) -> int | None:
    """Return where a double-quoted string whose text begins at at ends,
    past its closing quote. None when it is left open, or holds a line
    continuation or a $ that does not begin a parameter."""
    while at < len(line):
        character = line[at]
        if character == '"':
            return at + 1
        if character == "\\":
            if line[at + 1:at + 2] in ("", "\n"):
                return None
            at += 2
        elif character == "$":
            if not PARAMETER.fullmatch(line[at + 1:at + 2]):
                return None
            at += 1
        else:
            at += 1
    return None


def host_of(url: Any) -> str | None:
    """Return the host a WebFetch URL names, as a grant's subject, or None.

    The host is in lower case, with no trailing dot. None when the URL is
    not http or https; holds user information, a backslash, a space or a
    character that does not show; names an IP literal, localhost or a
    host under it; or names a host not made of ASCII letters, digits and
    hyphens."""
    if not isinstance(url, str) or "\\" in url or \
            any(ord(character) <= 0x20 or not _shown(character)
                for character in url):
        return None
    found = re.match(r"(?i)https?://([^/?#]*)", url)
    if found is None:
        return None
    authority = found.group(1)
    if "@" in authority or authority.startswith("["):
        return None
    host, colon, port = authority.partition(":")
    if colon and (not re.fullmatch(r"[0-9]*", port) or
                  (port and int(port) > 65535)):
        return None
    host = host.lower()
    if host.endswith("."):
        host = host[:-1]
    if host == "localhost" or host.endswith(".localhost"):
        return None
    if not host.isascii() or not HOST.fullmatch(host) or \
            len(host) > SUBJECT_LIMIT or \
            NUMERIC_LABEL.fullmatch(host.rsplit(".", 1)[-1]):
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return host
    return None


def _normal_path(path: Any) -> bool:
    """Whether path is absolute and normalised, so it can be offered: no .
    or .. part, no //, no trailing /."""
    return isinstance(path, str) and path.startswith("/") and \
        path != "/" and "//" not in path and not path.endswith("/") and \
        all(part not in (".", "..") for part in path.split("/")[1:]) and \
        _shown_whole(path)


def _shown(character: str) -> bool:
    return unicodedata.category(character) not in UNSHOWN


def _shown_whole(subject: str) -> bool:
    """Whether subject may be shown and saved: 1 to SUBJECT_LIMIT
    characters, each of which shows."""
    return 0 < len(subject) <= SUBJECT_LIMIT and \
        all(_shown(character) for character in subject)
