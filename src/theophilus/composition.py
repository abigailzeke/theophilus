"""The composition root: the one place that wires Theophilus's parts.

It makes an outbound adapter behind each port: Mind Palace behind the
Memory port, an SQLite file of the host's own behind the Conversation
port, Claude Code twice behind the Provider port, the key files behind the
Secret store port, the SQLite log behind the Log port, the Workspace
behind the Files port, the usage's file behind the Usage store port, the
notice board behind the Notices port, and the MCP SDK's client behind the
Module server port and behind the Panel server port, once each for each
module. It binds each use case to its ports and gives it to the API server,
the Tool server, the Scheduler or the Worker, which call it. The App's folder
is APP_FILES when it holds an index.html, and None otherwise, so that a
checkout that has not built the App still starts.

Logging. Each adapter, User settings and the agent's photo is put at once
behind a recording proxy for each caller, and no raw adapter is kept
where a consumer can reach it. KeptMemory alone holds one, to pass on the
calls that its own callers' proxies record, beside a proxy for the reads it
makes itself. Each use case, and the Worker's wake, is behind a recording
wrapper. Guardrails' immediate decisions are recorded by the wrapper round
its request, and its waits and settlements by the recorder's watcher. The
Chat turn's provider, which First words shares, hands what a run does to
the recorder. The Tool server and Guardrails get a log that stamps each
entry with the message being answered. The API server gets Guardrails with
each answer tied to its request's message; anything else the App does
through it belongs to no message. The root records the start, a run that a
server before it left, a start refused (by its class), each key of the
Settings file that this version does not know, by its name alone, a list of
modules that gives none, a module of it that is left out, and the stop.

What the parts share:

- The conversation: the memory is given to every caller as KeptMemory,
  which writes to the conversation record what the memory has taken, and
  the API server and the dashboard read the conversation through
  ShownConversation, from the record once it is filled. The start brings
  the record level with the memory before anything else is done with it, and
  so does each message and each file of the user's before it is taken, in
  front of the Chat turn and of the API server's recording of a file: where
  that cannot be done it is refused, with nothing written. A record that is
  behind is brought level by itself too, by Levelling, which no read of the
  App's waits for. As it begins to lack something, and once it has taken
  that, a message and a session are announced, so that every open App reads
  the conversation again, and says so while it lacks something, the one
  whose message brought the record level too (see
  theophilus.conversation_record).
- A reply that was ended before it was whole, and a message that was ended
  before a run of it had started: how each was is kept in that record alone.
  The Chat turn has it recorded there, with the reply where there is one,
  through KeptMemory, and asks the record, before each message is written, for
  the endings that the agent has not replied since, which endings.py words
  for the provider. The Memory port knows nothing of either.
- The turn: one lock. A message's turn holds it from before its session
  is chosen until its reply is recorded, First words while its words are
  written, every wrap-up, and the look at start for what a crash cut off.
  "Update now" during a reply is refused with 409, and the Scheduler's
  wrap-up waits for the turn. A message that is stopped while it waits for
  the turn is ended at once, and recorded by whoever holds it, before they
  let it go (see theophilus.turn).
- The limits of a message's run, MESSAGE_LIMITS, which the Chat turn's
  provider holds it to by the clock seconds. Of the ceiling are worked out,
  by whoever keeps each, Guardrails' window and the time limit of the Tool
  server's entry. The provider asks Guardrails whether a request waits,
  since a run that waits for the user is not silent, and tells it that a
  run is being ended, so that no request of it is put to the user any more.
- Guardrails' window, in which a permission request is put to the user:
  open while a message's turn runs. The user's time to answer counts
  against the ceiling. First words runs in the Chat turn's provider with no
  window, since its run has no tool.
- Each message's run's tool list, which the Chat turn's provider hands to
  Guardrails.
- Waking the Worker: whoever queues work wakes it. That is "Update now"
  and the Scheduler after a wrap-up, the Scheduler after a rollup request
  that queued anything, a retry of a failed session, and the Worker's own
  start.
- Rollups: requested by the Scheduler at start and at the start of a day
  when it wrapped nothing up, and by the Worker each time it has emptied
  the queue after running at least one task. A day holds nothing for its
  rollup until its session's consolidation has stored what was said, so
  the day is summarised the same night.
- The memory task's provider: a Claude Code provider of its own. Its
  prompts run in an empty directory made at start, each stopped after
  MEMORY_TIMEOUT seconds, so that no task is left running.
- Models: each run reads the user's choice for its role, through User
  settings, as it starts. A role left at "Default" runs on
  THEOPHILUS_MODEL, or else the provider's own default. Each provider
  reports the model each role last ran on to one record, held in the
  process only, which the API server reads.
- The usage: the account's usage of its window, as a run of either
  provider reports it, to one holder, so that the latest of the two is
  the one the API server serves, until its window starts again by the
  clock. The holder keeps each, with the time its run reported it, through
  the Usage store port, beside the Settings file, and reads it back once, as
  it is made, so that a restart loses none and makes none newer. Neither
  what it says nor its time is ever logged. Whether either provider
  reports one, as each declares, is applied here alone: the API server is
  told it, and where neither does, the API server and the dashboard are
  both given none, whatever is kept.
- Servers seen: the MCP servers each message's run names as it starts,
  with the time, each server's tools and whether the run had the
  account's connectors on. Held in the process only, and announced as
  "servers" each time it is kept. The first words' and memory runs leave
  it alone.
- The subagents: those a message's run starts, as the Chat turn's provider
  hands them over, held by LatestSubagents and announced as "subagents".
- Connections: the user's MCP servers and the account's connectors, read
  and changed through Connections, over User settings, and the servers
  THEOPHILUS_OFFER_SERVERS_FROM offers to copy. The Chat turn's provider
  reads whether the connectors are on as each message's run starts: the
  user's choice or, until there is one, THEOPHILUS_CONNECTORS.
- The modules: the services installed with Theophilus, each with an MCP
  server of its own, as the install lists them in the file that
  THEOPHILUS_MODULES names, which is read once, here. A run's servers hold
  each module's key, and with no THEOPHILUS_RUN_DIR they would be an argument,
  which every account can read, so there is then no module. Modules looks for
  all of them as each message's run starts, for the Chat turn's provider, each
  through its adapter behind a proxy, and what it found last is what
  Guardrails decides their operations by, and what the tool registry has of
  one that was missed. Their IDs are kept from the user's own servers, by the
  provider, by Connections and by the registry's sources, from this one list.
- The modules' panels: those that each module offers to Theophilus itself, by
  a key of its own beside the agent's, each through an adapter of its own
  behind a proxy. ModulePanels has them for the dashboard, with a file beside
  the dashboard's of what each last offered. Each adapter follows its module
  on a thread of its own, from the end of the start until the stop, and
  whatever may have changed is announced as "panels". No start and no other
  module's panel waits for one.
- A message's files: kept in the Workspace through the Files port, which
  the API server stores and serves them through, and recorded in the
  memory. The Chat turn has each file a message is about to carry kept,
  and the Scheduler forgets those no message named in time, at start and at
  the start of each day, by the memory's word and the conversation record's.
- A file the agent presents: the Tool server's present tool, at the
  agent's own call alone, reads it through the Files port, records it in
  the memory for the message the API server is answering, the one it names
  in "answering", and publishes it to the file board, which the stream of
  that message's reply watches until the Chat turn closes the turn's
  files, once the reply is written.
  The Tool server's tools the agent calls unasked, UNASKED, are given to
  Guardrails and to the Chat turn's provider from that one constant.
- The dashboard: the panels' definitions, the tool registry, the server's
  own data, what the modules offer and the user's choices, joined by
  Dashboard, which the API server reads. The registry's sources are the Tool
  server's table without the permission tool, which is not the agent's; the
  modules; the user's connections; the servers seen; and the Chat turn's
  built-in tools. The Tool server's table comes before the servers seen, so
  that the agent's tools of it are the table's, whatever a run lists. The own
  data is read through proxies of the dashboard's own, so the log has what it
  reads under "dashboard",
  but for two things: the context's two numbers, which the API server holds,
  with the time of the reply that gave them, reading the open session for
  them as it does for GET /api/messages; and the files under outputs/,
  which one Outputs reads for the dashboard, the Files view and the queue's
  tools alike, under "theophilus".
  What fills a panel is bound to its sources here, each by its word in a
  definition, but for the modules', which comes with what they offer at each
  read; and no source is the provider's: no run is started for a panel.
- The work queue: what the agent asks the user, in a file beside the
  Settings file, behind a proxy for each caller: the Tool server, whose
  tools for it change it while the API server is answering a message, at
  the agent's own call alone, and are told by the dashboard whether its
  panel is shown; the dashboard, whose panel shows it; and the Chat turn,
  which gives the provider the open items to open a conversation with,
  while that panel is shown, and by whose messages the user answers. Each
  change is announced to the notice board by whoever made it. An answer
  stands only with its message: where one has ended with no reply, which the
  memory's record alone says, the items it answered wait again. That is read
  as a message ends with none; as the next is heard, for one that ended while
  the queue or the memory could not be used; and at start, for one that a
  crash cut off, behind proxies of the root's own, since no Chat turn runs
  then. That is before the API server serves, or, for a start that went on
  without the memory, once that is back, and with the turn held.
- What a message quotes: the table of what hears it, a row for each panel
  whose things may be quoted, the work queue's alone today. The API server
  reads a message's quotes by it before the message is recorded, and the
  Chat turn has each heard once it is, before the message is submitted, and
  has the rows told where the message then ends with no reply. Neither knows
  what a quote is of. The panels' definitions, made once here, give the
  dashboard its panels and the agent the title of each quoted.
- Whose a tool call is: the Chat turn's provider reports each call of a
  message's run by its ID, with the subagent that made it, if one did.
  Callers is told first, and then the log; and the present tool, the queue's
  tools and Guardrails, for a change in a module, ask it by the ID the call
  came to the Tool server with.
- The Workspace's outputs/: Guardrails is given the Workspace, and allows
  a Write or an Edit under its outputs/ unasked. Nothing here makes the
  folder: the agent's first Write there does, as Claude Code's Write makes
  the folders a file's path needs, so that it is the agent's own folder,
  made only once the agent has something to put in it.

The environment:

  THEOPHILUS_SETTINGS_DIR        the Settings' directory; required
  THEOPHILUS_MEMORY_DIR          the memory's directory; required
  THEOPHILUS_MEMORY_KEY_FILE     the Memory key's file; required
  THEOPHILUS_WORKSPACE           the Workspace; required
  THEOPHILUS_CONVERSATION_DIR    the conversation record's directory; the
                                 Settings'
  THEOPHILUS_CONVERSATION_KEY_FILE
                                 the Conversation key's file;
                                 conversation.key beside the Memory key's
  THEOPHILUS_ADDRESS             the API server's address; 127.0.0.1
  THEOPHILUS_PORT                its port; 8642
  THEOPHILUS_HOSTS               the names a request's Host may carry
                                 besides the loopback names, each a host
                                 or a host:port, separated by commas; none
  THEOPHILUS_PROVIDER_COMMAND    the provider's program, as a command
                                 line; claude
  THEOPHILUS_MODEL               the model for a role left at "Default";
                                 the provider's own when unset
  THEOPHILUS_CONNECTORS          on or off: whether the account's
                                 connectors are available until the user
                                 chooses; on
  THEOPHILUS_OFFER_SERVERS_FROM  a Claude Code configuration file whose
                                 MCP servers the settings screen offers
                                 to copy; none
  THEOPHILUS_LOG_DIR             the log's directory; the Settings'
  THEOPHILUS_RUN_DIR             the folder for a message's run's MCP
                                 servers and session context files (see
                                 claude_code.RUN_FILES); with none, they
                                 are passed as arguments
  THEOPHILUS_MODULES             the install's list of the modules, the
                                 services installed with Theophilus
                                 (module_list.py); none. It needs
                                 THEOPHILUS_RUN_DIR

A required variable that is missing or empty, or a variable that cannot
be read, refuses the start with a message that names it. A missing
directory is made, its parents included, each readable by its owner
only.

The start, in order:

1. The keys: create_memory_key makes the Memory key when its file is
   missing and no memory database exists, and create_conversation_key the
   Conversation key, in the same way, for the conversation record. When a
   key is missing and its database exists, no new one is made. For the
   Memory key the start is then refused, unless the conversation can be
   shown without the memory. Nor is a key made for a memory that is gone
   (see below). The record never refuses a start: where one that is there
   cannot be opened, the App says why.
2. The API server's port is bound, so that a second start on the same
   port fails before it touches the first one's memory.
3. LOCK_FILE in the memory's directory is locked by flock for the life
   of the process; the system releases it when the process ends, a crash
   included. A second start on the same memory is refused, with a
   message that names the directory.
4. The runs of a server that died before this one are waited for, since
   two at once would split a conversation. The keeper of each run
   (run_keeper.py) holds RUNS_LOCK, beside LOCK_FILE, until its run has
   ended; the start takes it whole, and lets it go at once. After
   RUNS_WAIT seconds it goes on all the same, and records "theophilus ·
   run_left".
5. The files a crashed run left in THEOPHILUS_RUN_DIR are removed, and in
   the Workspace the temporary files of the uploads that were cut off,
   before any is received and whether or not the memory can be used.
6. The Tool server's port is bound on the loopback address, at a port
   the system picks, and the Chat turn's provider is given its address.
7. The orchestrator's start: the conversation record is filled from the
   memory, at its first start, or brought level with it; the memory is
   given the saved names, if any, by set_parties; the Worker starts and
   recovers the tasks left running; Levelling starts; each item of the work
   queue whose answer a crash cut off waits again; the Scheduler does what
   is due at start, the forgetting of files among it; the Tool server
   serves; and the API server serves. What follows each module's panels
   begins after that, and holds nothing up.

A memory whose database is missing or empty, while the conversation record
holds a message or cannot be read, is gone, and cannot be used: none is made
anew, in which the agent would remember nothing of what the App shows. Where
the user means to begin again, the record's file goes too.

A memory that cannot be opened or used refuses the start, unless the
record holds a conversation to show. Then the start goes on without the
memory: the App shows the conversation, a message is refused as
memory_unavailable, and what of the start is left to do with the memory is
tried again every MEMORY_RETRY seconds until it is done. A try that fails as
the one before it did is not logged again. A message may be sent as soon as
the memory is back, and holds the turn while it is answered: only the look for
answers and the Scheduler wait for it. So the log and every open App are told
that the memory is back before those two, and again where it goes down while
they wait, once it is back again.

The stop, on SIGINT or SIGTERM, in order: the API server takes no more
requests; Guardrails withdraws every waiting permission request and
denies every later one; every message that is being answered, or waits for
the first words, is ended by the cause SERVER_STOPPED, every run in flight is
stopped, and each such message's end is waited for, and then the turn; the
Tool server stops; the Scheduler is stopped, and what is left of a
start that went on without the memory is given up; Levelling and the Worker
are stopped, the Worker's call with it; what looks for the modules is ended,
and what follows their panels; the memory and the conversation record are
closed; "theophilus · stopped" is recorded; and the log is closed
last, so that a start refused in Theophilus's own making is recorded too.

Standard error keeps what the log cannot:

- the API server's and the Tool server's listening lines, and "stopped";
- a start refused, with its message;
- the log's own failures to open or to write;
- last, how many log entries could not be kept, when any could not."""

import contextlib
import errno
import fcntl
import os
import re
import shlex
import shutil
import signal
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from typing import Any

# The parts it wires.
from theophilus import (
    __version__,
    endings,
    message_time,
    own_data,
    panel_definitions,
    queue_tools,
    tool_registry,
    tool_sources,
)
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.inbound.scheduler import (
    Scheduler,
    Stopping,
    next_start,
    take_turn,
)
from theophilus.adapters.inbound.worker import Worker
from theophilus.adapters.outbound.child_process import ChildProcessRunner
from theophilus.adapters.outbound.claude_code import (
    FROM_ACCOUNT,
    FROM_MODULE,
    FROM_SERVER_LIST,
    FROM_TOOL_SERVER,
    TOOLS,
    Activity,
    ClaudeCodeProvider,
    Run,
    Runner,
    clear_run_files,
)
from theophilus.adapters.outbound.claude_code_servers import (
    ClaudeCodeServers,
)
from theophilus.adapters.outbound.key_file import (
    KeyExists,
    KeyFileSecretStore,
    create_conversation_key,
    create_memory_key,
)
from theophilus.adapters.outbound.mcp_modules import McpModule, McpPanels
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.adapters.outbound.sqlite_conversation import (
    FILE_NAME as CONVERSATION_FILE,
)
from theophilus.adapters.outbound.sqlite_conversation import (
    SqliteConversation,
)
from theophilus.adapters.outbound.sqlite_log import FILE_NAME as LOG_FILE
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.adapters.outbound.usage_file import UsageFile
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.agent_photo import AgentPhoto
from theophilus.callers import Callers
from theophilus.claude_code_tools import TOOL_SERVER, tool_prefix
from theophilus.connections import Connections, connectors_on
from theophilus.conversation import (
    memory_update,
    next_update_at,
    with_reply,
)
from theophilus.conversation_record import (
    UNREACHABLE,
    KeptMemory,
    Levelling,
    ShownConversation,
)
from theophilus.dashboard import Dashboard, fill
from theophilus.dashboard_file import DashboardFile
from theophilus.file_board import FileBoard
from theophilus.guardrails import Guardrails
from theophilus.http_guard import LOOPBACK
from theophilus.module_list import Module, ModulesRefused, modules_in
from theophilus.module_panels import ModulePanels
from theophilus.modules import Modules
from theophilus.notices import NoticeBoard
from theophilus.offered_file import OfferedFile
from theophilus.outputs import Outputs
from theophilus.ports.conversation import ConversationUnavailable
from theophilus.ports.log import NAME_LENGTH, Log, bounded, trace_of
from theophilus.ports.memory import MemoryUnavailable, NameTaken, Parties
from theophilus.ports.notices import MEMORY as MEMORY_CHANGED
from theophilus.ports.notices import MESSAGE, PANELS, SERVERS, SESSION
from theophilus.ports.provider import (
    CONVERSATION,
    MEMORY,
    SERVER_STOPPED,
    SUBAGENTS,
    Usage,
)
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.ports.usage_store import UsageStore, UsageUnavailable
from theophilus.quotes import Quotes, Row
from theophilus.recording import (
    CHAT_TURN_PART,
    FIRST_WORDS_PART,
    Recorder,
    Tries,
)
from theophilus.run_limits import Limits
from theophilus.subagents import LatestSubagents
from theophilus.tool_server import (
    PRESENT_TOOL,
    SEARCH_TOOL,
    UNASKED,
    ToolServer,
)
from theophilus.turn import Turn
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
from theophilus.use_cases.forgetting import forgetting
from theophilus.use_cases.memory_task import memory_task
from theophilus.use_cases.naming import naming
from theophilus.use_cases.wrap_up import wrap_up
from theophilus.user_settings import (
    DEFAULT_AGENT_NAME,
    SettingsUnreadable,
    UserSettings,
)
from theophilus.work_queue import WorkQueue

__all__ = ["main"]

SETTINGS_DIR = "THEOPHILUS_SETTINGS_DIR"
MEMORY_DIR = "THEOPHILUS_MEMORY_DIR"
MEMORY_KEY_FILE = "THEOPHILUS_MEMORY_KEY_FILE"
WORKSPACE = "THEOPHILUS_WORKSPACE"
CONVERSATION_DIR = "THEOPHILUS_CONVERSATION_DIR"
CONVERSATION_KEY_FILE = "THEOPHILUS_CONVERSATION_KEY_FILE"
ADDRESS = "THEOPHILUS_ADDRESS"
PORT = "THEOPHILUS_PORT"
PROVIDER_COMMAND = "THEOPHILUS_PROVIDER_COMMAND"
MODEL = "THEOPHILUS_MODEL"
CONNECTORS = "THEOPHILUS_CONNECTORS"
HOSTS = "THEOPHILUS_HOSTS"
LOG_DIR = "THEOPHILUS_LOG_DIR"
OFFER_SERVERS_FROM = "THEOPHILUS_OFFER_SERVERS_FROM"
RUN_DIR = "THEOPHILUS_RUN_DIR"
MODULES = "THEOPHILUS_MODULES"

# The required variables, each with what it names.
NEEDED = {
    SETTINGS_DIR: "the Settings' directory",
    MEMORY_DIR: "the memory's directory",
    MEMORY_KEY_FILE: "the Memory key's file",
    WORKSPACE: "the Workspace",
}

DEFAULT_PORT = 8642
DEFAULT_PROVIDER_COMMAND = "claude"
SWITCH = {"on": True, "off": False}

# One entry of THEOPHILUS_HOSTS: a name, an IPv4 address or a bracketed
# IPv6 address, then an optional port.
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_HOST = re.compile(rf"(?:{_LABEL}(?:\.{_LABEL})*|\[[0-9A-Fa-f:.]+\])"
                   r"(?::([0-9]{1,5}))?")

# In the memory's directory: the memory database's file; the lock file that
# keeps a second start off one memory; and the one that the keeper of each
# run holds until its run has ended.
MEMORY_DATABASE = "palace.db"
LOCK_FILE = "theophilus.lock"
RUNS_LOCK = "runs.lock"

# The Conversation key's file, beside the Memory key's, unless the
# deployment names another.
CONVERSATION_KEY = "conversation.key"

# The file of the agent's key to a module, among the keys of its clients; the
# seconds a look at one has, which a message waits for where one does not
# answer; and why there is none where a run's servers would be an argument.
AGENT_KEY = "agent.key"
LOOK_WITHIN = 1.0
NO_RUN_DIR = "no_run_dir"

# The file of Theophilus's own key to a module, among the same; the seconds
# that a read of one of its panels has, which are the most that a read of the
# dashboard waits for all of them, since they are asked for side by side, and
# which any one request of what follows the module has too; and those after
# which that tries again what failed, once and once more, the last of them from
# there on.
HOST_KEY = "host.key"
PANEL_WITHIN = 2.0
AGAIN = (1.0, 2.0, 4.0, 8.0, 16.0, 30.0)

# Seconds between two tries at a memory that could not be used at the
# start.
MEMORY_RETRY = 30.0

# Seconds before the conversation record is tried again once it could not be
# brought level, and the most that this grows to.
LEVEL_RETRY = 1.0
LEVEL_RETRY_MOST = 15.0

# Seconds a start waits for the runs of a server before it to end: longer
# than child_process.GRACE and run_keeper.LISTED_IN_ALL together, the most
# that a keeper takes to end its run once that server has died.
RUNS_WAIT = 15

# The limits of a message's run, in seconds. The silence outlasts the longest
# step that Claude Code ends by itself, which is ten minutes, for a shell
# command as for the retry of a request with no answer, so that Claude Code
# names what was wrong and goes on: only one that is dead is silent for
# longer. The ceiling leaves room for several such steps, and gives the turn
# back within the hour. Neither is a setting: nobody has a basis to choose
# one by.
MESSAGE_LIMITS = Limits(silence=15 * 60, ceiling=60 * 60)

# Seconds before the run of the agent's first words is stopped, and a memory
# prompt's: each is one call of the Model with no tool. The first stays under
# what a message waits for the first words (api_server.FIRST_WORDS_WAIT). A
# memory answer for a whole segment of a session, 15,000 tokens by default,
# takes a minute or two on the smallest model, so five minutes means the call
# hangs.
FIRST_WORDS_TIMEOUT = 600
MEMORY_TIMEOUT = 300

# Seconds shutdown waits for every message that is being answered or waits to
# end once the runs are stopped, and for each of the Scheduler and the Worker
# to end.
STOP_WAIT = 30

# The permission tool's name on the Tool server; Claude Code knows it as
# mcp__theophilus__approve.
PERMISSION_TOOL = "approve"

# Seconds the log has to keep what is queued as it closes, and that
# Guardrails' recording watcher has to drain.
LOG_CLOSE_WAIT = 2
WATCHER_DRAIN = 1

# The folder the App is built into from web/, beside the package's own
# modules, and the page it holds once built.
APP_FILES = Path(__file__).resolve().parent / "app_files"
APP_PAGE = "index.html"


class StartRefused(Exception):
    """Theophilus did not start. The message says why, naming the variable
    or the file."""


@dataclass(frozen=True)
class Configuration:
    """Where things are, as the environment gives them."""
    settings_dir: Path
    memory_dir: Path
    memory_key_file: Path
    workspace: Path
    address: str = LOOPBACK
    port: int = DEFAULT_PORT
    provider_command: tuple[str, ...] = (DEFAULT_PROVIDER_COMMAND,)
    model: str | None = None
    connectors: bool = True
    hosts: tuple[str, ...] = ()
    log_dir: Path | None = None
    offer_servers_from: Path | None = None
    run_dir: Path | None = None
    conversation_dir: Path | None = None
    conversation_key_file: Path | None = None
    modules: Path | None = None

    @property
    def conversation_directory(self) -> Path:
        """The conversation record's directory: the one given, or the
        Settings'."""
        return self.conversation_dir if self.conversation_dir is not None \
            else self.settings_dir

    @property
    def conversation_key(self) -> Path:
        """The Conversation key's file: the one given, or CONVERSATION_KEY
        beside the Memory key's."""
        return self.conversation_key_file \
            if self.conversation_key_file is not None else \
            self.memory_key_file.with_name(CONVERSATION_KEY)

    @property
    def log_directory(self) -> Path:
        """The log's directory: the one given, or the Settings'."""
        return self.log_dir if self.log_dir is not None else \
            self.settings_dir


def configuration(environ: Mapping[str, str]) -> Configuration:
    """Read the THEOPHILUS_ variables in environ into a Configuration.

    A required variable that is missing, or any that cannot be read,
    raises StartRefused, which names it."""
    places = {}
    for name, what in NEEDED.items():
        value = environ.get(name, "")
        if not value:
            raise StartRefused(f"{name} is not set: it names {what}")
        places[name] = Path(os.path.abspath(value))
    port = environ.get(PORT) or str(DEFAULT_PORT)
    if not (port.isascii() and port.isdigit() and int(port) <= 65535):
        raise StartRefused(f"{PORT} is {port!r}, and a port is a whole "
                           f"number from 0 to 65535")
    try:
        command = tuple(shlex.split(environ.get(PROVIDER_COMMAND) or
                                    DEFAULT_PROVIDER_COMMAND))
    except ValueError as error:
        raise StartRefused(f"{PROVIDER_COMMAND} cannot be read as a command "
                           f"line: {error}") from None
    if not command:
        raise StartRefused(f"{PROVIDER_COMMAND} names no program")
    connectors = environ.get(CONNECTORS) or "on"
    if connectors not in SWITCH:
        raise StartRefused(f"{CONNECTORS} is {connectors!r}, and it is on "
                           f"or off")
    log_dir = environ.get(LOG_DIR) or None
    offer = environ.get(OFFER_SERVERS_FROM) or None
    run_dir = environ.get(RUN_DIR) or None
    conversation = environ.get(CONVERSATION_DIR) or None
    conversation_key = environ.get(CONVERSATION_KEY_FILE) or None
    modules = environ.get(MODULES) or None
    return Configuration(
        settings_dir=places[SETTINGS_DIR], memory_dir=places[MEMORY_DIR],
        memory_key_file=places[MEMORY_KEY_FILE],
        workspace=places[WORKSPACE],
        address=environ.get(ADDRESS) or LOOPBACK, port=int(port),
        provider_command=command, model=environ.get(MODEL) or None,
        connectors=SWITCH[connectors], hosts=_hosts(environ.get(HOSTS, "")),
        log_dir=None if log_dir is None else Path(os.path.abspath(log_dir)),
        offer_servers_from=None if offer is None
        else Path(os.path.abspath(offer)),
        run_dir=None if run_dir is None else Path(os.path.abspath(run_dir)),
        conversation_dir=None if conversation is None
        else Path(os.path.abspath(conversation)),
        conversation_key_file=None if conversation_key is None
        else Path(os.path.abspath(conversation_key)),
        modules=None if modules is None else Path(os.path.abspath(modules)))


def _hosts(given: str) -> tuple[str, ...]:
    """Parse THEOPHILUS_HOSTS: comma-separated hosts or host:ports, in
    lower case; none when empty. An entry that is neither stops the
    start."""
    if not given.strip():
        return ()
    hosts = []
    for entry in given.split(","):
        entry = entry.strip()
        found = _HOST.fullmatch(entry)
        if not found or (found.group(1) is not None and
                         not 1 <= int(found.group(1)) <= 65535):
            raise StartRefused(
                f"{HOSTS} holds {entry!r}, and each of its entries, "
                f"separated by commas, is a host or a host:port")
        hosts.append(entry.lower())
    return tuple(hosts)


class Theophilus:
    """Theophilus, wired as configuration places it.

    Construction makes the Memory key at the first start; start starts
    Theophilus and stop stops it.

    runner: starts the provider's program; a ChildProcessRunner of the
        configured command when None.
    memory_runner: starts it for the memory's prompts; runner when None.
    new_session: makes a new session's ID.
    clock: the time, for the Chat turn, the Scheduler and Guardrails.
    seconds: a monotonic clock, for how long a run takes, and a permission
        request waits, and a message for the first words.
    app_files: the folder the App's files are looked for in at start.
    log: the Log port every part records into. With None, Theophilus
        opens the configured log itself, and closes it as it stops.

    A start refused, here or in start, is recorded as theophilus ·
    start_refused, by its class."""

    def __init__(self, configuration: Configuration, *,
                 runner: Runner | None = None,
                 memory_runner: Runner | None = None,
                 new_session: Callable[[], str] = lambda: str(uuid.uuid4()),
                 clock: Callable[[], datetime] =
                 lambda: datetime.now().astimezone(),
                 seconds: Callable[[], float] = time.monotonic,
                 app_files: Path = APP_FILES,
                 log: Log | None = None) -> None:
        self.configuration = configuration
        self.app_files = app_files
        self._own_log = log is None
        if log is None:
            log = open_log(configuration, clock)
        self.log = log
        self.recorder = Recorder(log, clock=clock,
                                 search_tool=tool_prefix(TOOL_SERVER) +
                                 SEARCH_TOOL,
                                 present_tool=tool_prefix(TOOL_SERVER) +
                                 PRESENT_TOOL)
        self.recorder.record("theophilus", "starting", fields={
            "version": __version__, "connectors": configuration.connectors,
            "model": configuration.model})
        try:
            self._wire(runner, memory_runner, new_session, clock, seconds)
        except START_REFUSALS as refused:
            _refused(self.recorder, refused)
            if self._own_log:
                self.log.close(LOG_CLOSE_WAIT)
            raise

    def _wire(self, runner: Runner | None, memory_runner: Runner | None,
              new_session: Callable[[], str],
              clock: Callable[[], datetime],
              seconds: Callable[[], float]) -> None:
        """Make every part, each adapter behind a recording proxy for each
        caller, and wire them."""
        configuration = self.configuration
        recorder = self.recorder
        self._seconds = seconds
        self._clock = clock
        for directory in (configuration.settings_dir,
                          configuration.memory_dir,
                          configuration.memory_key_file.parent,
                          configuration.workspace,
                          *([] if configuration.run_dir is None
                            else [configuration.run_dir])):
            _make_private(directory)

        # User settings, behind a proxy for each caller.
        settings = UserSettings(configuration.settings_dir)
        settings_of = {caller: recorder.proxy(settings, caller,
                                              "user_settings")
                       for caller in ("chat_turn", "first_words",
                                      "api_server", "naming", "provider",
                                      "dashboard", "theophilus")}
        settings_of["guardrails"] = recorder.proxy(settings, "guardrails",
                                                   "user_settings")
        self.settings = settings_of["theophilus"]
        self._names = _names_of(settings_of["naming"])

        # The agent's photo, beside the Settings file, behind a proxy for
        # its one caller, the API server. The agent is told nothing of it.
        self.agent_photo = recorder.proxy(
            AgentPhoto(configuration.settings_dir), "api_server",
            "agent_photo")

        # The notice board: every part that changes what the App reads
        # announces to it, and the API server serves it to every open App.
        self.notices = NoticeBoard()

        # The modules, read once, as the install left them before this
        # start; and the keys' files, behind a proxy for what opens the
        # memory and the record, one for what looks for the modules, and one
        # for what reads their panels, whose own entries say what came of it.
        installed = self._installed()
        kept = KeyFileSecretStore(
            configuration.memory_key_file, configuration.conversation_key,
            {module.id: Path(module.clients, AGENT_KEY)
             for module in installed},
            {module.id: Path(module.clients, HOST_KEY)
             for module in installed})
        keys = recorder.proxy(kept, "memory", "secret_store")
        # A look is on threads of its own, during a message's turn.
        client_keys = recorder.proxy(kept, "provider", "secret_store",
                                     stamp="current")
        host_keys = recorder.proxy(kept, "dashboard", "secret_store",
                                   failures_alone=True)
        del kept
        servers = {module: recorder.proxy(McpModule(
            module, partial(client_keys.read_client_key, module.id),
            LOOK_WITHIN), "provider", "module_server", stamp="current")
            for module in installed}
        self.modules = Modules(servers, recorder.operations_left_out)
        self._looked_by = tuple(servers.values())
        reserved = tuple(module.id for module in installed)

        # The panels that each module offers, which the dashboard has. Each is
        # followed from the end of the start on, on a thread of its own, which
        # tells every open App of whatever may have changed.
        dashboard_notices = recorder.proxy(self.notices, "dashboard",
                                           "notices")

        def panels_changed() -> None:
            self._module_panels.take_in()
            dashboard_notices.announce(PANELS)

        def panels_listed(module: Module) -> None:
            self._module_panels.take_in()
            recorder.panels_listed(module.id,
                                   self._module_panels.standing(module))

        self._panels_of = {module: recorder.proxy(McpPanels(
            module, partial(host_keys.read_host_key, module.id),
            PANEL_WITHIN, AGAIN, panels_changed,
            listed=partial(panels_listed, module),
            cut=partial(recorder.panels_cut, module.id),
            broke=partial(recorder.panels_lost, module.id)),
            "dashboard", "panel_server") for module in installed}

        # The conversation record, and the memory with that record kept
        # level with it, each behind a proxy for each caller.
        record = SqliteConversation(
            configuration.conversation_directory, keys,
            set_aside=lambda: recorder.record(
                "theophilus", "conversation_journal_set_aside", "warning"))
        record_of = {caller: recorder.proxy(record, caller, "conversation")
                     for caller in ("memory", "chat_turn", "api_server",
                                    "dashboard", "theophilus")}
        self.record = record_of["theophilus"]
        database = configuration.memory_dir / MEMORY_DATABASE

        def gone() -> bool:
            """Whether the memory's database is missing or empty while the
            record may hold what was said in it."""
            held = os.path.exists(database) and os.path.getsize(database)
            return not held and \
                self._conversation_of["theophilus"].may_hold_a_conversation()

        def fell_behind(error: Exception) -> None:
            recorder.record(
                "theophilus", "conversation_behind", "error",
                outcome=type(error).__name__,
                fields={"error": type(error).__name__,
                        "trace": trace_of(error)})

        def changed() -> None:
            # An App passes over the messages announced in a turn of its
            # own, which may be what brought the record level, and no
            # session's.
            for kind in (MESSAGE, SESSION):
                self.notices.announce(kind)

        palace = MindPalaceMemory(configuration.memory_dir, keys,
                                  may_open=lambda: not gone())
        memory = KeptMemory(
            palace, record_of["memory"],
            names=_names_of(settings_of["theophilus"]),
            # Each of these reads goes with a call that has its own entry.
            reads=recorder.proxy(palace, "memory", "memory",
                                 failures_alone=True),
            fell_behind=fell_behind, changed=changed,
            wanted=lambda at_once: self.levelling.wake(at_once))
        del palace
        self._kept = recorder.proxy(memory, "theophilus", "conversation")
        self._bring_level = self._kept.bring_level
        self.levelling = Levelling(self._level_again, first_wait=LEVEL_RETRY,
                                   longest_wait=LEVEL_RETRY_MOST)
        memory_of = {caller: recorder.proxy(memory, caller, "memory")
                     for caller in ("chat_turn", "first_words", "naming",
                                    "wrap_up", "memory_task", "worker",
                                    "scheduler", "api_server", "dashboard",
                                    "theophilus")}
        memory_of["tool_server"] = recorder.proxy(memory, "tool_server",
                                                  "memory", stamp="current")
        self.memory = memory_of["theophilus"]
        self._memory_of = memory_of
        # The conversation as the App reads it, for each reader.
        self._conversation_of = {
            caller: ShownConversation(record_of[caller], memory_of[caller])
            for caller in ("api_server", "dashboard", "theophilus")}
        self._shows_a_conversation = \
            self._conversation_of["theophilus"].shows_a_conversation
        if not gone() and _first_key(configuration.memory_key_file, database,
                                     self._shows_a_conversation):
            recorder.record("theophilus", "memory_key_made")
        if _record_placed(configuration):
            recorder.record("theophilus", "conversation_key_made")

        # A message's files, in the Workspace, behind a proxy for each
        # caller: the API server, which stores and serves them, the Chat
        # turn, which keeps those a message carries, the Scheduler, which
        # forgets the others, the Tool server, which presents the agent's,
        # and the root, which clears what was cut off.
        files = WorkspaceFiles(configuration.workspace)
        self._files_of = {caller: recorder.proxy(files, caller, "files")
                          for caller in ("api_server", "chat_turn",
                                         "scheduler", "tool_server",
                                         "theophilus")}
        # The files under outputs/, one read model for whatever lists or
        # opens them: the API server for the Files view, the dashboard and
        # the queue's tools. So each version of a file is read once,
        # whichever of the three comes to it first; and what is read for
        # them is nobody's own in the log, but Theophilus's.
        self.outputs = Outputs(self._files_of["theophilus"])
        # The file board: each file the agent presents, published by the
        # Tool server and watched by the stream of the reply it goes with.
        self.board = FileBoard()

        # Whose each tool call of the latest message's run is, which the
        # present tool, the queue's tools and Guardrails ask.
        self.callers = Callers()
        self.guardrails = Guardrails(
            settings_of["guardrails"], own_tools=tool_prefix(TOOL_SERVER),
            unasked=tuple(tool_prefix(TOOL_SERVER) + name
                          for name in UNASKED),
            operation=self.modules.operation,
            agents_own=self.callers.agents_own,
            workspace=configuration.workspace,
            turn_limit=MESSAGE_LIMITS.ceiling, clock=seconds, now=clock,
            log=recorder.stamped())
        if runner is None:
            runner = ChildProcessRunner(
                configuration.provider_command,
                lock=configuration.memory_dir / RUNS_LOCK)
        self.runs = _Runs(runner)
        # The model each role last ran on, held in the process only, and
        # the user's choice for each, read as each run starts.
        self.models_used = _ModelsUsed()
        chosen = _models_of(settings_of["provider"])
        # The account's usage, as the latest run of either provider
        # reported it, until its window starts again by the clock, kept
        # beside the Settings file from one start to the next.
        self.usage = _LatestUsage(clock, recorder.proxy(
            UsageFile(configuration.settings_dir), "theophilus",
            "usage_store"))
        # The MCP servers the latest message's run named, in the process
        # only, announced as they are kept.
        self.servers_seen = _ServersSeen(
            clock, recorder.proxy(self.notices, "provider", "notices"))
        self.subagents = LatestSubagents(
            recorder.proxy(self.notices, "provider", "notices"))
        # The Chat turn's provider. It gets the Tool server's address and
        # tools' names at start, once that port is bound; the proxy passes
        # them on. First words reaches the same adapter through a proxy of
        # its own. So its run is in the session's conversation, runs one at
        # a time with the session's messages, and is stopped with them.
        # connectors is read as each message's run starts: the user's
        # choice, or the deployment's until there is one. What the run had
        # is kept with the servers it names.
        def connectors() -> bool:
            on = connectors_on(settings_of["provider"],
                               configuration.connectors)
            self.servers_seen.connectors_read(on)
            return on

        def run_tools(tools: tuple[str, ...]) -> None:
            self.guardrails.run_tools(tools)
            self.servers_seen.tools(tools)

        def activity(done: Activity) -> None:
            # Whose a call is, is told before the log is told of it.
            if done.kind == "run_started":
                self.callers.run_started()
            elif done.kind == "tool_called":
                self.callers.called(done.call, done.subagent)
            recorder.activity(done)

        chat_provider = ClaudeCodeProvider(
            self.runs,
            mcp_servers=lambda: settings_of["provider"].read().mcp_servers,
            modules=self.modules.look, reserved=reserved,
            connectors=connectors,
            on_tools=run_tools,
            on_servers=self.servers_seen.ran,
            on_subagents=self.subagents.hold,
            every_shell_command=self.guardrails.run_starts,
            on_activity=activity, model=configuration.model,
            chosen_models=chosen, on_model=self.models_used.ran,
            on_usage=self.usage.hold, now=clock,
            limits=MESSAGE_LIMITS, timeout=FIRST_WORDS_TIMEOUT,
            waits=lambda: bool(self.guardrails.waiting()),
            on_ending=self.guardrails.run_ends,
            clock=seconds, workspace=str(configuration.workspace),
            run_files=None if configuration.run_dir is None
            else str(configuration.run_dir))
        self.provider = recorder.proxy(chat_provider, CHAT_TURN_PART,
                                       "provider")
        self.first_words_provider = recorder.proxy(
            chat_provider, FIRST_WORDS_PART, "provider")
        api_chat_provider = recorder.proxy(chat_provider, "api_server",
                                           "provider")
        del chat_provider
        self.memory_runs = _Runs(memory_runner if memory_runner is not None
                                 else runner)
        # Its empty directory is made at start.
        memory_provider = ClaudeCodeProvider(
            self.memory_runs, model=configuration.model,
            chosen_models=chosen, on_model=self.models_used.ran,
            on_usage=self.usage.hold, clock=seconds, now=clock,
            timeout=MEMORY_TIMEOUT)
        self.memory_provider = recorder.proxy(memory_provider, "memory_task",
                                              "provider")
        api_memory_provider = recorder.proxy(memory_provider, "api_server",
                                             "provider")
        del memory_provider
        # Whether either provider's runs report the account's usage; and the
        # usage as whatever shows it reads it, none where neither does.
        self.reports_usage = self.provider.reports_usage or \
            self.memory_provider.reports_usage
        self.usage_shown = self.usage.read if self.reports_usage else \
            lambda: None
        # The choices of each role, from the provider that runs it.
        self._model_choices = {CONVERSATION: api_chat_provider.models,
                               MEMORY: api_memory_provider.models,
                               SUBAGENTS: api_chat_provider.models}
        # The one lock that a message's turn and every wrap-up hold.
        self.turn = Turn()
        # A notice board proxy for each use case that announces; the API
        # server, which serves the streams, gets the board itself.
        notices_of = {caller: recorder.proxy(self.notices, caller, "notices")
                      for caller in ("chat_turn", "first_words", "naming",
                                     "wrap_up", "memory_task",
                                     "theophilus")}
        # The work queue, beside the Settings file, behind a proxy for each
        # caller, and the agent's tools for it, which the Tool server is
        # given at start.
        queue = WorkQueue(configuration.settings_dir)
        self._queue_of = {caller: recorder.proxy(queue, caller, "work_queue")
                          for caller in ("chat_turn", "tool_server",
                                         "dashboard", "theophilus")}

        def queue_shown() -> bool:
            return self.dashboard.shown(own_data.QUEUE)

        self.queue_tools = queue_tools.QueueTools(
            self._queue_of["tool_server"],
            turn=lambda: self.api.answering,
            agents_own=self.callers.agents_own, shown=queue_shown,
            files=self._files_of["tool_server"], outputs=self.outputs,
            notices=recorder.proxy(self.notices, "tool_server", "notices"),
            clock=clock)
        # What hears that a message quotes a thing of a panel, by the panel's
        # ID: a tool whose things are quoted has its row here. The agent is
        # told of each by its panel's title. An answer to the queue stands
        # only with its message, so its row is told where one may have no
        # reply.
        definitions = panel_definitions.shipped(tool_registry.kind_and_name)

        def quotes(caller: str) -> Quotes:
            """The quotes of messages, each row behind caller's proxies."""
            return Quotes({
                own_data.QUEUE: Row(
                    partial(queue_tools.heard,
                            self._queue_of[caller].answer,
                            notices_of[caller]), revised=True,
                    unanswered=partial(
                        queue_tools.unanswered,
                        self._queue_of[caller].wait_again,
                        partial(with_reply, memory_of[caller]),
                        notices_of[caller]))},
                titles={panel.id: panel.title
                        for panel in definitions.panels},
                failed=recorder.quotes_failed,
                unchecked=recorder.answers_unchecked)

        self.quotes = quotes("chat_turn")
        # What a start looks through, which no Chat turn does.
        self._quotes_cut_off = quotes("theophilus")
        self.chat = recorder.chat(_first(self._bring_level, _in_turn(
            partial(chat_turn, memory=memory_of["chat_turn"],
                    provider=self.provider,
                    names=_names_of(settings_of["chat_turn"]),
                    new_session=new_session, clock=clock,
                    notices=notices_of["chat_turn"],
                    keep=self._files_of["chat_turn"].keep,
                    written=self.board.close, taken=message_time.told,
                    hear=self.quotes.hear,
                    unanswered=self.quotes.unanswered,
                    opening=partial(queue_tools.opening, self._queue_of[
                        "chat_turn"].unsettled, queue_shown),
                    endings=partial(endings.told,
                                    record_of["chat_turn"].unreplied),
                    record_ended=memory_of["chat_turn"].record_ended),
            self.guardrails)))
        self.first_words = recorder.first_words(partial(
            first_words, memory=memory_of["first_words"],
            provider=self.first_words_provider,
            names=_names_of(settings_of["first_words"]),
            new_session=new_session, clock=clock,
            notices=notices_of["first_words"]))
        self.naming = recorder.naming(partial(
            naming, memory=memory_of["naming"],
            save_names=settings_of["naming"].save_names, names=self._names,
            notices=notices_of["naming"]))
        self.wrap_up = recorder.wrap_up(
            partial(wrap_up, memory=memory_of["wrap_up"],
                    notices=notices_of["wrap_up"], requested_by="user"),
            "api_server")
        self._wake = recorder.wake(lambda: self.worker.wake(), "api_server")
        self._api_names = _names_of(settings_of["api_server"])
        self._api_settings = settings_of["api_server"]
        # Connections, through the API server's own User settings; and the
        # servers the deployment's Claude Code configuration file offers,
        # read when asked and never written.
        offer = configuration.offer_servers_from
        self.connections = Connections(
            settings_of["api_server"],
            found=None if offer is None else ClaudeCodeServers(offer).read,
            deployment=configuration.connectors, reserved=reserved)
        self.dashboard = self._dashboard(settings_of["dashboard"],
                                         definitions, installed)
        self._theophilus_names = _names_of(settings_of["theophilus"])
        self.worker = Worker(
            recorder.memory_task(partial(
                memory_task, memory=memory_of["memory_task"],
                provider=self.memory_provider,
                notices=notices_of["memory_task"])),
            memory_of["worker"].recover_tasks,
            when_empty=lambda: self.scheduler.request_rollups(),
            stop_call=self.memory_runs.stop, log=self.log)
        scheduled = memory_of["scheduler"]
        self.scheduler = Scheduler(
            recorder.wrap_up(partial(wrap_up, memory=memory_of["wrap_up"],
                                     notices=notices_of["wrap_up"],
                                     requested_by="schedule"),
                             "scheduler"),
            scheduled.request_rollup, open_session=scheduled.open_session,
            day_start_hour=scheduled.day_start_hour, turn=self.turn,
            wake=recorder.wake(lambda: self.worker.wake(), "scheduler"),
            clock=clock, log=self.log,
            forget=recorder.passing(partial(
                forgetting, memory=scheduled,
                files=self._files_of["scheduler"], clock=clock,
                waits=self._kept.waits_in_both)))
        self.api: ApiServer | None = None
        self.tools: ToolServer | None = None
        self._lock_file: int | None = None
        self._empty_directory: str | None = None
        self._unwatch: Callable[..., bool] | None = None
        self._stopped = False
        # What of the start needs the memory and is left to do, in order,
        # once it has begun; the thread that tries it again while the memory
        # cannot be used; and whether it is given up, as Theophilus stops,
        # wherever it waits.
        self._memory_steps: list[Callable[[], Any]] = []
        # The last of them, from the word that it is back on. Those after the
        # word take the turn, which a message may hold once the memory is
        # back, so whatever needs no turn comes before it.
        self._once_back = (self._say_it_is_back, self._look_for_cut_off,
                           self.scheduler.start)
        self._memory_tries = Tries()
        # What the tries of Levelling record.
        self._level_tries = Tries()
        self._memory_given_up = threading.Event()
        self._memory_thread: threading.Thread | None = None
        # What the memory raised, when the start went on without it, until it
        # is said to be back.
        self.memory_down: Exception | None = None

    def _installed(self) -> tuple[Module, ...]:
        """Read the modules, as the install lists them. The log says why where
        a list that is named gives none, and of each that is left out."""
        configuration, recorder = self.configuration, self.recorder
        if configuration.modules is None:
            return ()
        if configuration.run_dir is None:
            recorder.modules_unused(NO_RUN_DIR)
            return ()
        try:
            return modules_in(configuration.modules, recorder.module_left_out)
        except ModulesRefused as refused:
            recorder.modules_unused(refused.reason)
            return ()

    def start(self) -> None:
        """Start Theophilus, in the order the module docstring gives.

        A port already taken raises OSError, and a memory another
        Theophilus holds raises StartRefused, before the memory is touched.
        """
        try:
            self._start()
        except START_REFUSALS as refused:
            _refused(self.recorder, refused)
            raise

    def _start(self) -> None:
        api = self._memory_of["api_server"]
        recorder = self.recorder
        shown = self._conversation_of["api_server"]
        self.api = ApiServer(
            chat=self.chat, naming=self.naming, names=self._api_names,
            default_agent_name=DEFAULT_AGENT_NAME,
            open_session=recorder.passing(shown.open_session),
            read_messages=recorder.passing(shown.read_messages),
            exchange=recorder.passing(shown.exchange),
            latest_updates=recorder.passing(shown.latest_updates),
            new_session=recorder.passing(self._new_session),
            permissions=recorder.answering(self.guardrails), turn=self.turn,
            wrapping_up=lambda: self.scheduler.wrapping_up,
            failed_consolidations=api.failed_consolidations,
            retry_consolidation=recorder.passing(self._retry_consolidation),
            consolidation_state=recorder.passing(shown.consolidation_state),
            consolidation_begun=recorder.passing(shown.consolidation_begun),
            consolidation_requested_by=recorder.passing(
                shown.consolidation_requested_by),
            # The memory's line at the top of the conversation: the hour a
            # day starts, and the next start of a day, reckoned as the
            # Scheduler reckons it.
            day_start_hour=api.day_start_hour,
            next_day_start=self._next_day_start,
            first_words=self.first_words, agent_photo=self.agent_photo,
            model_choices=self._model_choices,
            chosen_models=_models_of(self._api_settings),
            choose_model=self._api_settings.set_model,
            # What "Default" means on this deployment: THEOPHILUS_MODEL, if
            # set, for the conversation and the memory. The subagents get
            # nothing for "Default", whatever it holds.
            model_defaults={CONVERSATION: self.configuration.model,
                            MEMORY: self.configuration.model,
                            SUBAGENTS: None},
            models_used=self.models_used.read,
            usage=self.usage_shown, reports_usage=self.reports_usage,
            mcp_servers=self.servers_seen.read,
            subagents=self.subagents.read,
            connections=self.connections,
            dashboard=self.dashboard,
            seconds=self._seconds,
            app_files=built_app(self.app_files), log=self.log,
            last_reply=self.recorder.last_reply,
            address=self.configuration.address,
            port=self.configuration.port, hosts=self.configuration.hosts,
            notices=self.notices, files=self._files_of["api_server"],
            outputs=self.outputs,
            record_attachment=recorder.passing(
                _first(self._bring_level, api.record_attachment)),
            attachment=recorder.passing(shown.attachment),
            remembered=recorder.passing(api.read_messages),
            behind=self._kept.behind, clock=self._clock,
            board=self.board,
            paced_bubbles=_pace_of(self._api_settings),
            pace_bubbles=self._api_settings.set_paced_bubbles,
            read_quotes=self.quotes.read)
        self._lock_file = _locked(self.configuration.memory_dir)
        # No other start holds this memory, so whatever holds its runs' lock
        # is a run that a server before this one left.
        if not _runs_ended(self.configuration.memory_dir, RUNS_WAIT):
            recorder.record("theophilus", "run_left", "error",
                            fields={"wait_seconds": RUNS_WAIT})
        # Run files a killed process left, cleared once no run reads them.
        if self.configuration.run_dir is not None:
            clear_run_files(str(self.configuration.run_dir))
        # The proxy logs one that fails, and it stops nothing.
        with contextlib.suppress(Exception):
            self._files_of["theophilus"].clear_unfinished()
        self.tools = ToolServer(
            self._memory_of["tool_server"], permission_tool=PERMISSION_TOOL,
            permissions=recorder.permissions(self.guardrails.request),
            log=recorder.stamped(), begin=recorder.bound,
            files=self._files_of["tool_server"],
            board=recorder.presenting(self.board),
            turn=lambda: self.api.answering,
            agents_own=self.callers.agents_own, queue=self.queue_tools,
            clock=self._clock)
        self._unwatch = self.guardrails.watch(recorder.watcher)
        self.provider.tool_server = self.tools.url
        self.provider.permission_tool = PERMISSION_TOOL
        self.provider.unasked = UNASKED
        for key in self.settings.read().unknown:
            recorder.record("theophilus", "setting_unknown", "warning",
                            fields={"setting": bounded(key, NAME_LENGTH)})
        self._empty_directory = tempfile.mkdtemp(prefix="theophilus-memory-")
        self.memory_provider.empty_directory = self._empty_directory
        self._memory_steps += [self._level_the_record, self._name_parties,
                               self.worker.start, self.levelling.start,
                               *self._once_back]
        if not self._memory_started(first=True):
            self._memory_thread = threading.Thread(
                target=self._await_memory, name="memory-start", daemon=True)
            self._memory_thread.start()
        self.tools.start()
        self.api.start()
        for server in self._panels_of.values():
            server.begin()
        host, port = self.api.address
        recorder.record("theophilus", "started", fields={
            "address": host, "port": port,
            "tool_server_port": self.tools.address[1],
            "app_files": self.api.app_files is not None,
            "names_saved": self._theophilus_names() is not None})

    def _level_the_record(self) -> None:
        """Bring the conversation record level with the memory. A record
        that cannot be used is logged by its proxy and stops nothing."""
        with contextlib.suppress(ConversationUnavailable):
            self._bring_level()

    def _level_again(self) -> None:
        """Make one of Levelling's tries. What stops it is recorded, unless
        the try before was stopped by the same."""
        with self._level_tries.one():
            self._bring_level()

    def _name_parties(self) -> None:
        """Give the memory the saved names, if any."""
        names = self._theophilus_names()
        if names is not None:
            self.memory.set_parties(names)

    def _look_for_cut_off(self) -> None:
        """Have what hears a message's quotes told that a crash may have cut
        a message off, which has then ended with no reply. The turn is held,
        since a message may be sent as soon as the memory is back, and one
        that is being answered has no reply yet and has not ended."""
        take_turn(self.turn, self._memory_given_up)
        try:
            self._quotes_cut_off.unanswered()
        finally:
            self.turn.release()

    def _say_it_is_back(self) -> None:
        """Tell the log and every open App that the memory is back, where it
        was down."""
        if self.memory_down is None:
            return
        self.memory_down = None
        self._memory_tries.ended()
        self.recorder.record("theophilus", "memory_available")
        self.notices.announce(MEMORY_CHANGED)

    def _memory_started(self, first: bool = False) -> bool:
        """Try what is left of the start that needs the memory, and return
        whether it is done. A stop of Theophilus's leaves the rest to the
        next start. What else stops a try is recorded, unless the try
        before was stopped by the same. The first try raises it, and the
        start is refused, but for a memory that cannot be used while the
        record has a conversation to show.

        A memory that goes down once it was said to be back is first asked
        for again, by what needs no turn, and said to be back again; and the
        look is made again, since it may have found nothing to ask."""
        with self._memory_tries.one():
            try:
                while self._memory_steps:
                    self._memory_steps[0]()
                    del self._memory_steps[0]
                return True
            except Stopping:
                return False
            except Exception as error:
                down = isinstance(error, UNREACHABLE)
                if first and not (down and self._shows_a_conversation()):
                    raise
                if down and self._say_it_is_back not in self._memory_steps:
                    self._memory_steps[:] = [self._name_parties,
                                             *self._once_back]
                self.memory_down = error
                self.recorder.record(
                    "theophilus",
                    "memory_unavailable" if down else "memory_start_failed",
                    "error", outcome=type(error).__name__,
                    fields={"error": type(error).__name__,
                            "reason": getattr(error, "reason", None),
                            "trace": None if down else trace_of(error)})
                return False

    def _await_memory(self) -> None:
        """Try the rest of the memory's start again every MEMORY_RETRY
        seconds, until it is done or Theophilus stops. What stopped it for
        another cause once the memory was said to be back is over only
        then."""
        while not self._memory_given_up.wait(MEMORY_RETRY):
            if self._memory_started():
                self._say_it_is_back()
                return

    def stop(self) -> None:
        """Stop Theophilus, in order; stopping twice does nothing more.

        The API server takes no more requests. Guardrails withdraws every
        waiting permission request and denies every later one. Each message
        that is being answered, or waits for the first words, is told why it
        ends, before the runs in flight are stopped, and is waited for, at
        most STOP_WAIT seconds for all of them. The Tool
        server stops, then the Scheduler, and then what is left of a start
        that went on without the memory: after the Scheduler, in whose start
        it may wait for the turn, and before Levelling and the Worker, which
        it may be about to start. These stop next, the Worker's call with it,
        and what looks for the modules, which no run is left to need, and
        what follows their panels.
        The memory and the conversation record are closed, and the memory's
        lock file released. Then theophilus · stopped is recorded, and a log
        Theophilus opened itself is closed."""
        if self._stopped:
            return
        self._stopped = True
        began = time.monotonic()
        if self.api is not None:
            self.api.stop()
        self.guardrails.stop()
        if self.api is not None:
            self.api.end_replies(SERVER_STOPPED)
        self.runs.stop()
        in_time = None
        if self.api is not None:
            in_time = self.api.wait_for_turn(STOP_WAIT)
        if self.tools is not None:
            self.tools.stop()
        self._memory_given_up.set()
        scheduler_stopped = self.scheduler.stop(STOP_WAIT)
        if self._memory_thread is not None:
            self._memory_thread.join(STOP_WAIT)
        self.levelling.stop(STOP_WAIT)
        worker_stopped = self.worker.stop(STOP_WAIT)
        for server in (*self._looked_by, *self._panels_of.values()):
            server.close()
        self.memory.close()
        self.record.close()
        if self._lock_file is not None:
            os.close(self._lock_file)
            self._lock_file = None
        if self._empty_directory is not None:
            shutil.rmtree(self._empty_directory, ignore_errors=True)
        if self._unwatch is not None:
            self._unwatch(drain=WATCHER_DRAIN)
        self.recorder.record("theophilus", "stopped",
                             duration_ms=round((time.monotonic() - began)
                                               * 1000),
                             fields={"in_time": in_time,
                                     "scheduler_stopped": scheduler_stopped,
                                     "worker_stopped": worker_stopped})
        if self._own_log:
            self.log.close(LOG_CLOSE_WAIT)

    def stopping(self, signal_number: int | None) -> None:
        """Record that Theophilus was told to stop, by the signal's name."""
        try:
            name = signal.Signals(signal_number).name
        except (TypeError, ValueError):
            name = None
        self.recorder.record("theophilus", "stopping",
                             fields={"signal": name})

    def _dashboard(self, settings: Any,
                   definitions: panel_definitions.Definitions,
                   installed: Sequence[Module]) -> Dashboard:
        """Wire the dashboard: the panels' definitions, the registry over
        its sources, the server's own data, the panels that the modules offer,
        with a file of what each last offered, and the user's choices, in a
        file beside the Settings file, behind a recording proxy.

        settings is a User settings, read for whether the account's
        connectors are on, and for the agent's name; and installed holds the
        modules."""
        memory = self._memory_of["dashboard"]
        shown = self._conversation_of["dashboard"]
        recorder = self.recorder
        kinds = {FROM_TOOL_SERVER: tool_registry.OWN,
                 FROM_MODULE: tool_registry.MODULE,
                 FROM_SERVER_LIST: tool_registry.CONNECTION,
                 FROM_ACCOUNT: tool_registry.ACCOUNT}

        def off() -> tuple[str, ...]:
            """The kinds of tool that are turned off now."""
            return () if connectors_on(
                settings, self.configuration.connectors) \
                else (tool_registry.ACCOUNT,)

        def servers_seen() -> tuple[tool_registry.Entry, ...]:
            seen = self.servers_seen.read()
            return () if seen is None else \
                tool_sources.last_run(seen[1], kinds, off())

        registry = tool_registry.ToolRegistry((
            lambda: tool_sources.own(
                name for name in self.tools.table
                if name != PERMISSION_TOOL),
            lambda: tool_sources.modules(
                ((module.id, module.title) for module in installed),
                self.modules.last().missed),
            lambda: tool_sources.connections(
                (server["name"] for server in self.connections.servers()),
                [module.id for module in installed]),
            servers_seen,
            lambda: tool_sources.built_in(TOOLS)))
        reads = SimpleNamespace(
            open_session=shown.open_session,
            read_messages=shown.read_messages,
            consolidation_state=shown.consolidation_state,
            consolidation_begun=shown.consolidation_begun,
            consolidation_requested_by=shown.consolidation_requested_by,
            latest_updates=shown.latest_updates,
            failed_consolidations=memory.failed_consolidations,
            day_start_hour=memory.day_start_hour,
            next_day_start=self._next_day_start)

        def context() -> tuple[int | None, int | None, datetime | None]:
            # Held by the API server, which is made at start.
            numbers, replied_at = self.api.read_context()
            return *numbers, replied_at

        data = own_data.OwnData(
            queue=self._queue_of["dashboard"].unsettled,
            update=partial(memory_update, reads),
            context=context,
            next_update=partial(next_update_at, reads),
            usage=self.usage_shown, subagents=self.subagents.read,
            newest=self.outputs.newest, file_at=self.outputs.at,
            found=self.outputs.found)
        names = _names_of(settings)

        def agent() -> str | None:
            named = names()
            return None if named is None else named.agent

        self._module_panels = ModulePanels(
            self._panels_of,
            OfferedFile(self.configuration.settings_dir,
                        recorder.saved_panels_unread,
                        recorder.saved_panels_unkept),
            clock=self._clock, agent=agent,
            left_out=recorder.panel_left_out,
            icon_refused=recorder.panel_icon_refused)
        sources = {
            panel_definitions.OWN:
                lambda definition, tool: data.read(definition.id),
            panel_definitions.TOOL:
                lambda definition, tool: own_data.tool_given(tool)}
        return Dashboard(
            definitions,
            registry=registry.read,
            unseen=lambda id: tool_sources.unseen(id, off()),
            choices=recorder.proxy(
                DashboardFile(self.configuration.settings_dir,
                              recorder.order_ignored,
                              recorder.size_ignored), "api_server",
                "dashboard"),
            modules=self._module_panels.offered,
            fill=recorder.filling(partial(fill, sources)))

    def _next_day_start(self, hour: int) -> datetime:
        """The next start of a day after now, for the hour a day starts, as
        the Scheduler reckons it."""
        return next_start(self._clock(), hour)

    def _new_session(self) -> str | None:
        """The App's "Update now", called with the turn held.

        Wraps up the open session, if there is one, wakes the Worker, and
        returns the session's ID, or None."""
        session = self._memory_of["api_server"].open_session()
        if session is None:
            return None
        self.wrap_up(session)
        self._wake()
        return session

    def _retry_consolidation(self, session: str) -> bool:
        """Retry a failed session at the user's press.

        Makes its failed tasks pending again and wakes the Worker, which
        runs them, then returns True. Returns False, waking nothing, for any
        other session."""
        if not self._memory_of["api_server"].retry_consolidation(session):
            return False
        self._wake()
        return True


def open_log(configuration: Configuration,
             clock: Callable[[], datetime] =
             lambda: datetime.now().astimezone()) -> SqliteLog:
    """Open the log, LOG_FILE in the log's directory.

    The directory is made when missing, readable by its owner only. A log
    that cannot be opened is unavailable, and Theophilus starts as usual.
    """
    try:
        _make_private(configuration.log_directory)
    except OSError:
        pass
    return SqliteLog(configuration.log_directory / LOG_FILE, clock=clock)


def _names_of(settings: Any) -> Callable[[], Parties | None]:
    """Return a reader of the confirmed names, through one caller's
    settings proxy."""
    def names() -> Parties | None:
        return settings.read().names
    return names


def _pace_of(settings: Any) -> Callable[[], bool]:
    """Return a reader of whether the App pauses between a reply's
    messages, through one caller's settings proxy."""
    def paced() -> bool:
        return settings.read().paces_bubbles
    return paced


def _models_of(settings: Any) -> Callable[[], dict[str, str]]:
    """Return a reader of the user's model choice for each role that has
    one, through one caller's settings proxy."""
    def models() -> dict[str, str]:
        return settings.read().models
    return models


def _refused(recorder: Recorder, refused: BaseException) -> None:
    """Record a start refused by its class, and an OSError's errno by its
    symbolic name; never its message, which names a path."""
    number = getattr(refused, "errno", None)
    recorder.record("theophilus", "start_refused", "error",
                    outcome=type(refused).__name__,
                    fields={"error": type(refused).__name__,
                            "errno": errno.errorcode.get(number)
                            if isinstance(number, int) else None})


def built_app(folder: Path) -> Path | None:
    """Return folder if it holds the App's page, so the API server serves
    the App from it; else None, as in a checkout that has not built it."""
    return folder if (folder / APP_PAGE).is_file() else None


def _in_turn(chat: Callable[..., Any],
             guardrails: Guardrails) -> Callable[..., Any]:
    """Wrap the Chat turn so Guardrails' window is open while it runs: a
    permission request is put to the user only during a message's turn."""
    def in_turn(*args: Any, **kwargs: Any) -> Any:
        with guardrails.turn():
            return chat(*args, **kwargs)
    return in_turn


def _first(step: Callable[[], Any],
           function: Callable[..., Any]) -> Callable[..., Any]:
    """Return function with step done before each call of it: what step
    raises is raised, and function is not called."""
    def called(*args: Any, **kwargs: Any) -> Any:
        step()
        return function(*args, **kwargs)
    return called


class _ModelsUsed:
    """The model each role last ran on, as its run's first event named it.

    Held in the process only: none for a role until it has run, and none
    after a restart."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._used: dict[str, str] = {}

    def ran(self, role: str, model: str) -> None:
        """Record that role last ran on model."""
        with self._lock:
            self._used[role] = model

    def read(self) -> dict[str, str]:
        """Return the model each role that has run last ran on, by role."""
        with self._lock:
            return dict(self._used)


class _LatestUsage:
    """The account's usage, as the latest run to report one reported it,
    whichever provider ran it, the latest to arrive.

    Kept in store too, which is read once, here, so that a restart starts
    with the latest: none until a run has reported one, and none once its
    window has started again by clock. A usage the store cannot read is
    none, and one it cannot keep is held in the process alone: neither
    stops a start or a run."""

    def __init__(self, clock: Callable[[], datetime],
                 store: UsageStore) -> None:
        self._clock = clock
        self._store = store
        # _saving is held while a usage is held and saved, so that the
        # latest held is the latest saved; _lock only while one is held or
        # read, so that no read waits for the store.
        self._saving = threading.Lock()
        self._lock = threading.Lock()
        try:
            self._usage = store.read()
        except UsageUnavailable:
            self._usage = None

    def hold(self, usage: Usage) -> None:
        """Keep usage as the latest."""
        with self._saving:
            with self._lock:
                self._usage = usage
            with contextlib.suppress(UsageUnavailable):
                self._store.save(usage)

    def read(self) -> Usage | None:
        """Return the latest usage, or None when there is none or its
        window has started again."""
        with self._lock:
            usage = self._usage
        if usage is None or usage.resets_at <= self._clock():
            return None
        return usage


class _ServersSeen:
    """The MCP servers the latest message's run named as it started.

    Each holds its name, state, source and where it came from, as the
    provider's adapter hands them, and its tools. Kept with when they were
    seen and whether the run had the account's connectors on, in the
    process only: none until a message's run has started, and none after a
    restart. Each keeping is announced as "servers" to every open App, and
    an announcement never fails the keeping.

    A server's tools are those of the run's tool list that are its own,
    each named as its server names it. The provider names an MCP server's
    tool mcp__<server>__<tool>, with every character of the server's name
    outside A-Z, a-z, 0-9, "_" and "-" made "_" (code.claude.com/docs/en/
    mcp; the connector "claude.ai Gmail" has mcp__claude_ai_Gmail__<tool>).
    A tool belongs to the server whose prefix is the longest that begins
    its name. The tool list and the connectors are each reported as the
    run starts, before the servers, one message's run at a time."""

    # The most servers kept of one run, and the most tools of one server.
    MOST = 256
    MOST_TOOLS = 1024

    def __init__(self, clock: Callable[[], datetime], notices: Any) -> None:
        self._clock = clock
        self._notices = notices
        self._lock = threading.Lock()
        self._seen: tuple[datetime, tuple[dict[str, Any], ...],
                          bool | None] | None = None
        self._tools: tuple[str, ...] | None = None
        self._connectors: bool | None = None

    def tools(self, tools: Sequence[str]) -> None:
        """Keep the tool list of the run about to name its servers."""
        with self._lock:
            self._tools = tuple(tool for tool in tools
                                if isinstance(tool, str))

    def connectors_read(self, on: bool) -> None:
        """Keep whether the run about to start has the account's connectors
        on."""
        with self._lock:
            self._connectors = on

    def ran(self, servers: Sequence[Mapping[str, Any]]) -> None:
        """Keep servers as the latest seen, now, each with its tools."""
        kept = [dict(server) for server in tuple(servers)[:self.MOST]]
        with self._lock:
            tools, self._tools = self._tools, None
            connectors = self._connectors
        for server, own in zip(kept, _tools_of(kept, tools)):
            server["tools"] = own
        with self._lock:
            self._seen = (self._clock(), tuple(kept), connectors)
        try:
            self._notices.announce(SERVERS)
        except Exception:
            pass

    def read(self) -> tuple[datetime, tuple[dict[str, Any], ...],
                            bool | None] | None:
        """Return (seen_at, servers, connectors) for the latest run, or
        None."""
        with self._lock:
            return self._seen


def _tools_of(servers: Sequence[Mapping[str, Any]],
              tools: Sequence[str] | None) -> list[list[str] | None]:
    """Split a run's tool list among servers, by name.

    Each tool is named as its server names it. Returns None for each
    server when no tool list was reported."""
    if tools is None:
        return [None for _ in servers]
    prefixes = [tool_prefix(name)
                if isinstance(name := server.get("name"), str) else None
                for server in servers]
    own: list[list[str]] = [[] for _ in servers]
    for tool in tools:
        found = max((index for index, prefix in enumerate(prefixes)
                     if prefix is not None and tool.startswith(prefix) and
                     len(tool) > len(prefix)),
                    key=lambda index: len(prefixes[index]), default=None)
        if found is not None and len(own[found]) < _ServersSeen.MOST_TOOLS:
            own[found].append(tool[len(prefixes[found]):])
    return list(own)


class _Runs:
    """The Runner the providers start their program through.

    Wraps runner and keeps each run until it has ended, so stop stops
    every run in flight. A start after stop raises OSError."""

    def __init__(self, runner: Runner) -> None:
        self._runner = runner
        self._runs: set[Run] = set()
        self._lock = threading.Lock()
        self._stopping = False

    def start(self, args: Sequence[str], input: str,
              cwd: str | None) -> Run:
        with self._lock:
            if self._stopping:
                raise OSError("Theophilus is stopping")
            run = self._runner.start(args, input, cwd)
            self._runs.add(run)
        return _KeptRun(run, self)

    def stop(self) -> None:
        with self._lock:
            self._stopping = True
            runs = list(self._runs)
        for run in runs:
            run.stop()

    def ended(self, run: Run) -> None:
        with self._lock:
            self._runs.discard(run)


class _KeptRun:
    """A run, kept among the runs in flight until it has ended."""

    def __init__(self, run: Run, runs: _Runs) -> None:
        self._run = run
        self._runs = runs

    def output(self) -> Iterator[str]:
        return self._run.output()

    def wait(self) -> int:
        try:
            return self._run.wait()
        finally:
            self._runs.ended(self._run)

    def errors(self) -> str:
        return self._run.errors()

    def stop(self, gently: bool = False) -> None:
        self._run.stop(gently)


def _make_private(directory: Path) -> None:
    """Make directory, with each missing parent, readable, writable and
    searchable by its owner only. A directory that exists is left as it
    is."""
    missing = []
    while not os.path.lexists(directory):
        missing.append(directory)
        directory = directory.parent
    for made in reversed(missing):
        try:
            made.mkdir(mode=0o700)
        except FileExistsError:
            continue
        made.chmod(0o700)


def _locked(directory: Path) -> int:
    """Lock LOCK_FILE in the memory's directory and return its descriptor.

    The file is made when missing, readable by its owner only. The lock
    holds until the descriptor is closed or the process ends, a crash
    included. Raises StartRefused, which names the directory, when another
    process, or another start in this one, holds it."""
    descriptor = os.open(directory / LOCK_FILE,
                         os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        raise StartRefused(
            f"another Theophilus is running on the memory in {directory}: "
            f"one memory is used by one Theophilus at a time") from None
    except OSError:
        os.close(descriptor)
        raise
    return descriptor


def _runs_ended(directory: Path, wait: float) -> bool:
    """Wait for every run on the memory in directory to end, at most wait
    seconds, and return whether each has.

    The keeper of each holds RUNS_LOCK, shared, until its run has ended. So
    it is taken whole here, and let go at once. The file is made when
    missing, readable by its owner only."""
    ends = time.monotonic() + wait
    descriptor = os.open(directory / RUNS_LOCK,
                         os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
    try:
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                if time.monotonic() >= ends:
                    return False
            # flock itself waits without limit or not at all.
            time.sleep(0.1)
    finally:
        os.close(descriptor)


def _record_placed(configuration: Configuration) -> bool:
    """Make the conversation record's directory, and its key at the first
    start, and return whether the key was made.

    What cannot be made is left, and stops nothing: the record then says
    what it lacks as it is filled or read."""
    try:
        _make_private(configuration.conversation_directory)
        _make_private(configuration.conversation_key.parent)
        create_conversation_key(
            configuration.conversation_key,
            database=configuration.conversation_directory / CONVERSATION_FILE)
    except (KeyExists, OSError):
        return False
    return True


def _first_key(key: Path, database: Path,
               shown: Callable[[], bool]) -> bool:
    """Make the Memory key at the first start, and return whether it was
    made.

    It is made when its file is missing and no memory database exists.
    When the key is missing and a database exists, the start is refused,
    unless shown says that there is a conversation to show without the
    memory."""
    if os.path.lexists(key):
        return False
    try:
        create_memory_key(key, database=database)
        return True
    except KeyExists:
        if os.path.lexists(database) and not shown():
            raise StartRefused(
                f"the Memory key's file {key} is missing, and a memory "
                f"database is at {database}: a memory is never given a new "
                f"key, so Theophilus does not start without its own") \
                from None
        # The key's file was made meanwhile by another process, or
        # Theophilus starts without the memory.
        return False


# What stops a start, each with a message that says why.
START_REFUSALS = (StartRefused, MemoryUnavailable, MemoryKeyUnavailable,
                  SettingsUnreadable, NameTaken, OSError)

# The exit code of a refused start: a success, so that a launch agent,
# which restarts Theophilus only after a failure, does not restart it in
# a loop. The same in every deployment.
REFUSED = 0


def _caught(*numbers: int) -> int:
    """Catch each signal, and return a descriptor that gives the number of
    each that comes, as a byte.

    The handler does nothing, and Python writes the number itself. A handler
    runs on the main thread, between any two of its instructions, so one that
    waited for a lock which that thread holds, as an event's is while it is
    waited for, would wait for ever."""
    told, tell = os.pipe()
    os.set_blocking(tell, False)
    signal.set_wakeup_fd(tell)
    for number in numbers:
        signal.signal(number, lambda *_: None)
    return told


def main(environ: Mapping[str, str] | None = None) -> int:
    """Wire the parts as the environment places them, and serve.

    Opens the log, starts Theophilus, and serves until SIGINT or SIGTERM.
    Returns 0 once stopped, and 0 when the start was refused. So whatever
    restarts Theophilus after a failure, a Mac's launch agent among them,
    does not restart it in a loop for a cause only the user can mend. A
    failure outside START_REFUSALS is raised, and the process exits as
    Python does for it. The log is closed last, and a start refused once
    it is open is recorded in it. A refused configuration names where the
    log is, so it goes to standard error only."""
    told = _caught(signal.SIGINT, signal.SIGTERM)
    try:
        config = configuration(os.environ if environ is None else environ)
    except StartRefused as refused:
        print(f"theophilus: did not start: {refused}", file=sys.stderr)
        return REFUSED
    log = open_log(config)
    theophilus = None
    try:
        try:
            theophilus = Theophilus(config, log=log)
            theophilus.start()
        except START_REFUSALS as refused:
            if theophilus is not None:
                theophilus.stop()
            print(f"theophilus: did not start: {refused}", file=sys.stderr)
            return REFUSED
        host, port = theophilus.api.address
        shown = f"[{host}]" if ":" in host else host
        print(f"theophilus: listening on http://{shown}:{port}",
              file=sys.stderr, flush=True)
        print(f"theophilus: the tool server is on {theophilus.tools.url}",
              file=sys.stderr, flush=True)
        if theophilus.memory_down is not None:
            print(f"theophilus: started without the memory, which is tried "
                  f"again every {MEMORY_RETRY:.0f} seconds: "
                  f"{theophilus.memory_down}", file=sys.stderr, flush=True)
        # The first to come, since the start. Any after it is caught, and
        # changes nothing.
        [signal_number] = os.read(told, 1)
        theophilus.stopping(signal_number)
        theophilus.stop()
        print("theophilus: stopped", file=sys.stderr, flush=True)
        return 0
    finally:
        log.close(LOG_CLOSE_WAIT)
        dropped = log.dropped()
        if dropped:
            print(f"theophilus: {dropped:,} log entries could not be kept",
                  file=sys.stderr, flush=True)
