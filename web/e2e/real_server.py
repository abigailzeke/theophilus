"""API server for e2e/real.mjs, the drive of the built App.

Runs the ApiServer of src/theophilus/adapters/inbound/api_server.py on the
built app_files, with the real Chat turn, Naming, Wrap-up and First words,
the real Guardrails over User settings in a folder of its own, the models'
routes with Claude Code's own choices over the same User settings, and a
notice board. The memory and the provider are the project's fakes, built
as the server's own tests build them. A message's files are kept by the
real Files port's adapter over a Workspace of the server's own, in the
folder it is given, and recorded in the fake memory, so that the file
routes are the server's. The real Tool server serves the present tool
over the same memory, and over the same Workspace by a Files port of its
own, as the composition gives each caller its own, so that the reads
counted are the API server's alone. The dashboard is the server's own: its
definitions, the tool registry, the server's own data and the user's choices,
joined as the composition joins them, over the same memory, Workspace and User
settings, a work queue and a usage in files beside the settings, the
subagents as the server holds them, in its process alone, and the context's
numbers as the API server holds them; what a run of Claude Code tells the
server is what a drive gives. What a message quotes is heard by the server's
own table, made as the composition makes it, over that queue and that memory.
The modules, the services installed with the server, are those of the list that
the second argument names, as an install writes one, or none without it. Their
panels are joined as the composition joins them too: each module is followed
over the server's own adapter, at the pace that ships, and what each last
offered is kept in a file beside the settings. Each file presented is
published to the real file board, which the reply's stream watches until the
Chat turn closes the turn's files once the reply is written, as the
composition wires them. Every other part is a stand-in from
tests/theophilus/api_server_support.py that holds nothing, but the log,
which the server's own requests are counted from. No model and no Claude
Code is started. The fake memory is held to the memory by the memory's
contract suite; the drives of this server are about the App and the HTTP
server, not about Mind Palace's own rules.

The provider stands in for Claude Code. It streams its reply to on_text a
word at a time. For a message that names a tool, it first sends the
request through Guardrails, as Claude Code's would arrive through the Tool
server, and waits for the answer. Told that Claude Code is unreachable, it
fails its next submission as the Claude Code adapter fails one it cannot
start. Told what to present, it streams the words it is given, then
writes each file under OUTPUTS, as Claude Code's Write leaves one, and
presents it with present_file, called on the Tool server as Claude Code
calls a tool there, so that each file reaches the reply's stream and its
record as the agent's own does: the stand-in publishes nothing itself.
Told by the submission's stop to end, while it says its words or while its
reply is held, it says no more, and its reply is what it has said; and one
that was told so before it began says nothing, as the adapter starts no
process then. How a reply was ended is kept beside the fake memory, which has
no place for it (Endings), and given with the message, as the conversation's
record gives it.
First words has its own provider, which returns FIRST_WORDS at
once, unless a drive holds them, so the agent's first message is written as
soon as the names are confirmed and announced on the board. A wrap-up's
first task fails until the user presses "Retry", so that a session that
could not be saved can be seen. That failure is the harness's, not the
server's.

Listens on 127.0.0.1 on a port the system picks, prints one line of JSON
with its address, and serves until standard input closes. Each line it
reads there before then is a command, a JSON object of one member,
answered by one line of JSON:

  conversation  Begins the server with a conversation, as a drive begins
                its stub (see conversation()): its names confirmed, the
                open session's messages and the earlier sessions', the
                newest still being taken into the memory where it says
                so, and the files they carry, each kept in the Workspace
                and recorded in the memory. A seeded file's facts, its
                type, size and sides, are the drive's own, recorded as
                given and never found from its bytes; a journey that
                proves an upload sends it through POST /api/files.
                Answers {"kept": <the messages kept>}.
  later         A day passes: the forgetting runs as the Scheduler runs it
                at a day's start, its clock a day and an hour on, so that
                every file no message has named is forgotten and a sent
                one's bytes removed. Answers {"forgot": <how many>}.
  wrapping      true: a wrap-up holds the turn, as the Scheduler's does,
                so that a message is refused by the route's own code as
                wrapping up; false: it lets go. Answers {"wrapping": <the
                same>}.
  unreachable   Claude Code is unreachable for the next submission, so
                that its message is recorded and its reply fails. Answers
                {"unreachable": true}.
  received      Answers {"uploads": <how many POST /api/files the server
                answered, by its log of requests>}.
  reads         Given a file's ID, answers {"reads": <how many times the
                server opened its bytes>}, counted at the API server's
                Files port; 0 for an ID of another form.
  presenting    Given {"words", "files", "held", "thinking"}: the next
                submission says the words, then presents each file of
                files, given by where its bytes lie, under OUTPUTS by its
                base name, in turn; held, its reply then waits for land;
                and thinking, it says nothing until speak. Answers
                {"presenting": <how many files>}.
  presented     Answers {"files": <the file objects of the files it
                presented, as its turn's record holds them, once it has
                presented every one, or null until then>}.
  speak         Lets a reply that is thinking be said. Answers
                {"speak": true}.
  land          Lets a reply held after its files be written. Answers
                {"land": true}.
  first_words   true: the agent's first words, once they are begun, say
                nothing until false, so that a message sent meanwhile waits
                for them. Answers {"first_words": <the same>}.
  paced         true or false: the pause between a reply's messages turned
                on or off, as Settings does. The server begins with it off,
                unlike a new install, so that no drive waits for a message
                unless the pause is what it holds. Answers {"paced": <the
                same>}.
  outputs       Given a list of {"path", "at", "changed", "unreadable"}:
                each file written under OUTPUTS at its path there, as the
                agent's Write leaves one, from the bytes at "at", and last
                changed at "changed", in milliseconds since 1970, so that
                GET /api/outputs lists it from the Workspace alone; and,
                where "unreadable" is given and true, with no right for
                anybody to read it. Answers {"outputs": <how many>}.
  output_gone   Given a path under OUTPUTS, removes the file there, as the
                agent or the user may. Answers {"gone": <whether it was>}.
  ran           Given {"usage", "servers"}, what a run of Claude Code tells
                the server: the account's usage, as GET /api/usage gives it,
                with "read_at", when it was read, or null; and the servers it
                named, each {"name", "status", "source", "from", "tools"}.
                Announced as a run's servers are. Answers {"ran": true}.
  memory_lost   true: the memory cannot be read, as the conversation's
                record tells the dashboard of one that is unavailable; false:
                it can again. Announced as a change of the memory. Answers
                {"memory_lost": <the same>}.
  queue         Given {"asked", "rewritten", "answered", "settled"}, each a
                list: items the agent asks, each {"kind", "question",
                "recommendation", "why", "file"}, its file by its path under
                OUTPUTS; those it puts in place of what an open item asks,
                each such an item with that one's "number"; the numbers of
                those the user has answered, each on the revision it has;
                and of those the agent has settled. Announced once, as a
                change of the queue. Answers {"open": <the numbers of the
                open items>}.
  subagents     Given the subagents of the latest reply that started any, the
                whole list at each change, as the provider hands it over, in
                the order they started, each {"title", "step", "state",
                "started_at", "ended_at"}, its step and when it ended null
                where there is none. Announced as the server announces it.
                Answers {"subagents": <how many>}.
  quoted        Answers {"quoted": <what the server read of the quotes of
                the last message that had any, each {"panel", "number",
                "revision"}, or null before one has>, "told": <what the agent
                was told of them>}.
  restart       The API server is stopped and another begun at its address,
                over the same memory, log and files: what the server held in
                its process alone, the servers of the latest run and the
                subagents among it, is gone, and the memory is there as a
                memory in a file would be. The modules are followed anew,
                with nothing known of them but what the file of their panels
                has. Answers {"restart": true}.
  clock         Given a time with its offset: the modules' panels are asked
                for by it from now on, each for the day that it is then, as
                it runs on. Until then that time is this machine's, as every
                other here stays. Answers {"clock": <the same>}.

Run it with PYTHONPATH set to the repository's src and tests/theophilus.
"""

import http.client
import json
import os
import re
import shutil
import sys
import threading
import time
import uuid
from collections import Counter
from dataclasses import fields
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from api_server_support import parts
from fakes import FakeLog, FakeMemory, FakeProvider
from theophilus import (
    own_data,
    panel_definitions,
    queue_tools,
    tool_registry,
    tool_sources,
)
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.inbound.scheduler import next_start
from theophilus.adapters.outbound.claude_code import (
    CHOICES,
    FROM_ACCOUNT,
    FROM_MODULE,
    FROM_SERVER_LIST,
    FROM_TOOL_SERVER,
    TOOLS,
)
from theophilus.adapters.outbound.key_file import KeyFileSecretStore
from theophilus.adapters.outbound.mcp_modules import McpPanels
from theophilus.adapters.outbound.usage_file import UsageFile
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.callers import Callers
from theophilus.composition import (
    AGAIN,
    HOST_KEY,
    PANEL_WITHIN,
    _LatestUsage,
)
from theophilus.conversation import (
    file_shown,
    memory_update,
    next_update_at,
    updates_by_messages,
    with_reply,
)
from theophilus.dashboard import Dashboard, fill
from theophilus.dashboard_file import DashboardFile
from theophilus.file_board import FileBoard
from theophilus.file_types import EXTENSIONS
from theophilus.guardrails import Guardrails
from theophilus.module_list import modules_in
from theophilus.module_panels import ModulePanels
from theophilus.notices import NoticeBoard
from theophilus.offered_file import OfferedFile
from theophilus.outputs import Outputs
from theophilus.ports.conversation import RecordedMessage
from theophilus.ports.files import OUTPUTS, UPLOADS, is_id
from theophilus.ports.memory import (
    Attachment,
    MemoryUnavailable,
    Message,
    Parties,
)
from theophilus.ports.notices import MEMORY, PANELS, QUEUE, SERVERS
from theophilus.ports.provider import (
    ROLES,
    Ending,
    Reply,
    Subagent,
    Unavailable,
    Usage,
)
from theophilus.quotes import Quotes, Row
from theophilus.recording import Recorder
from theophilus.subagents import LatestSubagents
from theophilus.tool_server import CALL_ID, PRESENT_TOOL, ToolServer
from theophilus.turn import Turn
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
from theophilus.use_cases.forgetting import KEPT_FOR, forgetting
from theophilus.use_cases.naming import naming
from theophilus.use_cases.wrap_up import wrap_up
from theophilus.connections import Connections
from theophilus.user_settings import UserSettings
from theophilus.work_queue import Asked, WorkQueue


def next_day_start(hour):
    """The next start of a day, as the composition root reckons it."""
    return next_start(datetime.now().astimezone(), hour)


ROOT = Path(__file__).resolve().parents[2]
APP_FILES = ROOT / "src" / "theophilus" / "app_files"

# What each message that names a tool asks, as Claude Code would.
REQUESTS = {
    "tests": ("Bash", {"command": "git add . && npm test",
                       "description": "Stage, test"}),
    "fare": ("WebFetch", {"url": "https://fares.example.com/florence?from=PSA",
                          "prompt": "Find the cheapest fare."}),
}

# The agent's first words, with a context bar of its own, below a reply's.
FIRST_WORDS = Reply("Good evening. I keep what you tell me, so each day we "
                    "begin where we left off.",
                    context_tokens=120000, context_window=1000000)


class Locked:
    """The fake memory behind one lock: the API server calls it from a
    thread for each request."""

    def __init__(self, memory):
        self._memory = memory
        self._lock = threading.RLock()

    def __getattr__(self, name):
        found = getattr(self._memory, name)
        if not callable(found):
            return found

        def call(*args, **kwargs):
            with self._lock:
                return found(*args, **kwargs)
        return call


class CountedFiles(WorkspaceFiles):
    """The Files port's adapter, counting each time a file's bytes are
    opened, by its path."""

    def __init__(self, workspace):
        super().__init__(workspace)
        self.opened = Counter()

    def open(self, path):
        self.opened[path] += 1
        return super().open(path)


class Endings:
    """How the run of each message was ended, beside a memory that is told
    nothing of it: on the reply that was kept of the run, or, where nothing
    was, on the user's message until that has a reply, as the conversation's
    record gives them."""

    def __init__(self, memory):
        self._memory = memory
        # The causes, by the number of the reply or of the user's message.
        self._causes = {}
        # The number of the user's message whose turn it is.
        self._asked = None

    def recorded(self, message):
        """Told each message of a turn as it is recorded: the user's, and
        then its reply."""
        if message.sender == "user":
            self._asked = message.number
        else:
            self._causes.pop(self._asked, None)

    def record_ended(self, id, ending, reply):
        """Records a reply that was ended, or that nothing was kept of it,
        as the Chat turn does by the record's own."""
        recorded = None if reply is None else \
            self._memory.record_message(reply)
        self._causes[self._asked if recorded is None else
                     recorded.message.number] = ending.cause
        return recorded

    def read_messages(self, *args, **kwargs):
        """The memory's messages, each with how it was ended."""
        return tuple(
            RecordedMessage(**{each.name: getattr(message, each.name)
                               for each in fields(message)},
                            ended=self._causes.get(message.number))
            for message in self._memory.read_messages(*args, **kwargs))


# How long a reply held after its files waits to be let land, in seconds,
# as long as a request put to the user waits here.
LANDING = 600


class FirstWordsProvider(FakeProvider):
    """Claude Code's stand-in for the agent's first words, which say nothing
    while they are held."""

    def __init__(self):
        super().__init__([FIRST_WORDS])
        self.speaking = threading.Event()
        self.speaking.set()

    def hold(self, held):
        (self.speaking.clear if held else self.speaking.set)()
        return {"first_words": held}

    def submit(self, submission, on_text=None):
        if not self.speaking.wait(LANDING):
            raise RuntimeError("the first words held were never let speak")
        return super().submit(submission, on_text)


class Provider:
    """Claude Code's stand-in. unreachable is set to fail the next
    submission, and present() gives it the files to present in the next:
    in workspace, through the Tool server at tools, its URL, by calls that
    callers is told are the agent's own, and found again by turn_files,
    which gives the file objects of the files the turn in flight has
    presented. The submission's stop ends its reply where it says its words
    and where it is held."""

    def __init__(self, guardrails, workspace, callers):
        self.guardrails = guardrails
        self.callers = callers
        self.workspace = workspace
        self.tools = None
        self.turn_files = None
        self.replies = 0
        self.unreachable = threading.Event()
        self.presenting = None
        self.presented = None
        self.speaking = threading.Event()
        self.landing = threading.Event()

    def present(self, given):
        """The next submission says given["words"], then presents each of
        given["files"]; given["thinking"], it says nothing until speaking,
        and given["held"], its reply waits for landing."""
        self.presented = None
        self.speaking.clear()
        self.landing.clear()
        self.presenting = given
        return {"presenting": len(given["files"])}

    def submit(self, submission, on_text=None):
        stop = submission.stop
        if stop.cause is not None:
            return Reply("", ended=Ending(stop.cause, started=False))
        if self.unreachable.is_set():
            self.unreachable.clear()
            raise Unavailable("Claude Code could not be started.",
                              reason="not_started")
        presenting, self.presenting = self.presenting, None
        if presenting is not None:
            return self._presents(presenting, on_text, stop)
        text = submission.text
        said = []
        for word, request in REQUESTS.items():
            if word in text:
                asked = self.guardrails.request(*request, "toolu_1")
                answer = None
                for _ in range(2400):
                    answer = asked.wait(0.25)
                    if answer is not None:
                        break
                said.append(f"The {word} call was answered: "
                            f"{answer.get('behavior') if answer else None}.")
        reply = " ".join(said) or (
            "## A plan\n\nA reply in **Markdown**, streamed a word at a time "
            "as the provider's text deltas come, with a link to "
            "https://example.com/plan and a few more words to end it.")
        return self._replied(reply, self._said(reply, on_text, stop), stop)

    def _presents(self, given, on_text, stop):
        """Says the words, then writes each file under OUTPUTS, as Claude
        Code's Write leaves one, and presents it with the Tool server's
        present tool, as Claude Code calls it."""
        # A stop lets a reply that is held go on, to its end.
        stop.then(self.speaking.set)
        stop.then(self.landing.set)
        if given["thinking"] and not self.speaking.wait(LANDING):
            raise RuntimeError("the reply thinking was never let speak")
        said = self._said(given["words"], on_text, stop)
        (self.workspace / OUTPUTS).mkdir(exist_ok=True)
        for source in given["files"] if stop.cause is None else ():
            path = f"{OUTPUTS}/{Path(source).name}"
            shutil.copyfile(source, self.workspace / path)
            result = self._called(PRESENT_TOOL, {"path": path})
            if result.get("isError"):
                raise RuntimeError(f"{PRESENT_TOOL} refused {path}: "
                                   f"{result['content'][0]['text']}")
        self.presented = self.turn_files()
        if given["held"] and not self.landing.wait(LANDING):
            raise RuntimeError("the reply held after its files never landed")
        return self._replied(given["words"], said, stop)

    def _called(self, tool, arguments):
        """Calls a tool of the Tool server, as Claude Code calls one over
        its HTTP transport, by an ID that the run's stream has given as the
        agent's own, and gives the call's result."""
        call = f"toolu_{uuid.uuid4().hex}"
        self.callers.called(call, None)
        url = urlsplit(self.tools)
        connection = http.client.HTTPConnection(url.hostname, url.port,
                                                timeout=30)
        try:
            connection.request("POST", url.path, body=json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": tool, "arguments": arguments,
                           "_meta": {CALL_ID: call}}}),
                headers={"Content-Type": "application/json",
                         "Accept": "application/json, text/event-stream"})
            return json.loads(connection.getresponse().read())["result"]
        finally:
            connection.close()

    @staticmethod
    def _said(words, on_text, stop):
        """Streams words to on_text a word at a time, as the provider's
        text deltas come: none for no words, and none once stop is set.
        Returns what it has said."""
        said = ""
        for piece in re.findall(r"[^ ]* |[^ ]+$", words):
            if stop.cause is not None:
                break
            if on_text is not None:
                on_text(piece)
            said += piece
            stop.wait(0.02)
        return said

    def _replied(self, words, said, stop):
        """The reply of words, whole, or, once stop is set, what was said."""
        if stop.cause is not None:
            return Reply(said, ended=Ending(stop.cause))
        self.replies += 1
        return Reply(words, context_tokens=182000 + 1000 * self.replies,
                     context_window=1000000)


def conversation(given, *, memory, name, workspace):
    """Keeps a conversation as a drive gives its stub one, and returns how
    many messages it kept.

    given holds "names", {"agent", "user"}, confirmed through Naming first;
    "earlier", the messages of the sessions before the open one, newest
    first, each with its "session", and "messages", the open session's,
    oldest first, each {"id", "sender", "text", "time", "files"}, a file as
    GET /api/messages gives one; and "files", by each file's ID, the path
    its bytes lie at, or null for a file whose bytes are gone, which is
    recorded with no bytes in the Workspace. A sent file is kept under
    UPLOADS as POST /api/files keeps one, and a presented one under
    OUTPUTS, in a folder of its own ID, by its name, as the agent writes
    one, for the turn of the user's message before it. Each file and each
    message is recorded as given, and each earlier session is then wrapped
    up by the user, its update done; but, given "taking_in", the newest,
    wrapped up by the schedule, its update begun and not yet done."""
    name(Parties(**given["names"]))
    earlier = {}
    for each in sorted(given.get("earlier", ()), key=lambda each: each["time"]):
        earlier.setdefault(each["session"], []).append(each)
    newest = list(earlier)[-1:] if given.get("taking_in") else []
    for session, messages in earlier.items():
        _kept(messages, session, given["files"], memory, workspace)
        if session in newest:
            memory.begin_consolidation(session, requested_by="schedule")
            continue
        memory.begin_consolidation(session, requested_by="user")
        memory.complete_task(memory.next_task().id, "{}")
    _kept(given.get("messages", ()), str(uuid.uuid4()), given["files"],
          memory, workspace)
    return sum(len(messages) for messages in earlier.values()) + \
        len(given.get("messages", ()))


def _kept(messages, session, served, memory, workspace):
    """Records messages, oldest first, in a session, each with its files."""
    turn = None
    for each in messages:
        when = datetime.fromisoformat(each["time"].replace("Z", "+00:00"))
        if each["sender"] == "user":
            turn = each["id"]
        held = []
        for file in each.get("files", ()):
            source = served[file["id"]]
            path = f"{UPLOADS}/{when.date()}/{file['id']}." \
                   f"{EXTENSIONS[file['media_type']]}" \
                if file["direction"] == "sent" else \
                f"{OUTPUTS}/{file['id']}/{file['name']}"
            if source is not None:
                (workspace / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, workspace / path)
            held.append(memory.record_attachment(Attachment(
                file["id"], file["direction"], path, file["name"],
                file["media_type"], file["bytes"], when,
                turn=turn if file["direction"] == "presented" else None,
                width=file["width"], height=file["height"])))
        memory.record_message(Message(
            session, when, each["sender"], each["text"], each.get("id"),
            attachments=tuple(held)))


def outputs(given, workspace):
    """Writes each file of given under OUTPUTS, and gives how many."""
    for each in given:
        where = workspace / OUTPUTS / each["path"]
        where.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(each["at"], where)
        changed = each["changed"] * 10 ** 6
        os.utime(where, ns=(changed, changed))
        if each.get("unreadable"):
            where.chmod(0)
    return {"outputs": len(given)}


def output_gone(given, workspace):
    """Removes the file under OUTPUTS at the path given."""
    where = workspace / OUTPUTS / given
    gone = where.is_file()
    where.unlink(missing_ok=True)
    return {"gone": gone}


class LastRun:
    """What the latest run of Claude Code told the server, as a drive gives
    it: the servers it named, none until then and after a restart, and the
    account's usage, kept in a file and read from it each time as the
    composition reads it at a start, none once its window has started again;
    and whether the memory is lost. announce tells every open App of a
    change."""

    def __init__(self, folder, announce):
        self._usage = UsageFile(folder)
        self._announce = announce
        self.usage = lambda: _LatestUsage(
            lambda: datetime.now().astimezone(), self._usage).read()
        self.seen = None
        self.memory_lost = False

    def ran(self, given):
        usage = given["usage"]
        if usage is not None:
            at = [datetime.fromisoformat(usage[name].replace("Z", "+00:00"))
                  for name in ("resets_at", "read_at")]
            self._usage.save(Usage(usage["window"], usage["used"], *at))
        self.seen = (datetime.now().astimezone(), tuple(given["servers"]),
                     True)
        self._announce(SERVERS)
        return {"ran": True}

    def lose_memory(self, lost):
        self.memory_lost = lost
        self._announce(MEMORY)
        return {"memory_lost": lost}


def refused(id, reason):
    """Told of a module of the list whose ID the server refuses, which here is
    a fault of the drive's."""
    raise ValueError(f"the module {id} is refused: {reason}")


class PanelsClock:
    """The time by which the modules' panels are asked for: this machine's,
    until a drive puts it to another, from which it then runs on."""

    def __init__(self):
        self._ahead, self._zone = timedelta(), None

    def put(self, given):
        at = datetime.fromisoformat(given)
        self._ahead, self._zone = \
            at - datetime.now().astimezone(), at.tzinfo
        return {"clock": given}

    def read(self):
        return datetime.now().astimezone(self._zone) + self._ahead


class InstalledPanels:
    """The panels of the modules installed, joined as the composition joins
    them (composition.py, _panels_of and _dashboard): each module followed over
    its adapter, by the host's key to it and at the pace that ships, and what
    each last offered kept in a file in folder, which is all that is known of
    them as this is made. announce tells every open App of a change, agent
    gives the agent's name, or None, and clock the time."""

    def __init__(self, installed, *, folder, recorder, announce, agent,
                 clock):
        # The memory's key is none of this server's, whose memory is a fake.
        keys = KeyFileSecretStore(
            folder / "no memory.key",
            hosts={module.id: Path(module.clients, HOST_KEY)
                   for module in installed})

        def changed():
            self._panels.take_in()
            announce(PANELS)

        def listed(module):
            self._panels.take_in()
            recorder.panels_listed(module.id, self._panels.standing(module))

        self._servers = {module: McpPanels(
            module, partial(keys.read_host_key, module.id), PANEL_WITHIN,
            AGAIN, changed, listed=partial(listed, module),
            cut=partial(recorder.panels_cut, module.id),
            broke=partial(recorder.panels_lost, module.id))
            for module in installed}
        self._panels = ModulePanels(
            self._servers, OfferedFile(folder, recorder.saved_panels_unread,
                                       recorder.saved_panels_unkept),
            clock=clock, agent=agent, left_out=recorder.panel_left_out,
            icon_refused=recorder.panel_icon_refused)
        self.offered = self._panels.offered

    def begin(self):
        for server in self._servers.values():
            server.begin()

    def close(self):
        for server in self._servers.values():
            server.close()


def dashboard_over(memory, *, run, queue, subagents, outputs, folder, tools,
                   connections, session, installed, offered):
    """The server's own dashboard, joined as the composition joins it
    (composition.py, _dashboard). session returns the open session, as the API
    server reads it; installed holds the modules, and offered gives what they
    offer for one read."""
    kinds = {FROM_TOOL_SERVER: tool_registry.OWN,
             FROM_MODULE: tool_registry.MODULE,
             FROM_SERVER_LIST: tool_registry.CONNECTION,
             FROM_ACCOUNT: tool_registry.ACCOUNT}
    registry = tool_registry.ToolRegistry((
        # This Tool server is given no permission tool.
        lambda: tool_sources.own(tools.table),
        # No run of this server's looks for a module, so none was missed.
        lambda: tool_sources.modules(
            (module.id, module.title) for module in installed),
        lambda: tool_sources.connections(
            (server["name"] for server in connections.servers()),
            [module.id for module in installed]),
        lambda: () if run.seen is None else
        tool_sources.last_run(run.seen[1], kinds),
        lambda: tool_sources.built_in(TOOLS)))

    def there(read):
        """read, as a memory that is lost refuses it."""
        def reading(*args, **kwargs):
            if run.memory_lost:
                raise MemoryUnavailable("lost by the drive")
            return read(*args, **kwargs)
        return reading

    # The messages and the sessions are the conversation's own record's,
    # which a lost memory leaves; the rest is the memory's to say.
    reads = SimpleNamespace(
        open_session=memory.open_session, read_messages=memory.read_messages,
        consolidation_state=memory.consolidation_state,
        consolidation_begun=memory.consolidation_begun,
        consolidation_requested_by=memory.consolidation_requested_by,
        failed_consolidations=there(memory.failed_consolidations),
        day_start_hour=there(memory.day_start_hour),
        next_day_start=next_day_start)
    # The memory's fake has no such read, as the memory has none: they are
    # found by its messages.
    reads.latest_updates = partial(updates_by_messages, reads)

    def context():
        held = session()
        return *held.context, held.replied_at

    data = own_data.OwnData(
        queue=queue.unsettled, update=partial(memory_update, reads),
        context=context, next_update=partial(next_update_at, reads),
        usage=run.usage, subagents=subagents.read, newest=outputs.newest,
        file_at=outputs.at, found=outputs.found)
    return Dashboard(
        panel_definitions.shipped(tool_registry.kind_and_name),
        registry=registry.read,
        unseen=tool_sources.unseen, choices=DashboardFile(folder),
        modules=offered, fill=partial(fill, {
            panel_definitions.OWN:
                lambda definition, tool: data.read(definition.id),
            panel_definitions.TOOL:
                lambda definition, tool: own_data.tool_given(tool)}))


def asked_of(given):
    """What an item of the work queue asks, as a drive gives it."""
    file = given.get("file")
    return Asked(given["kind"], given["question"],
                 given.get("recommendation"), given.get("why"),
                 None if file is None else f"{OUTPUTS}/{file}")


def queue_changed(given, queue, announce):
    """Has the agent ask and rewrite, the user answer and the agent settle
    items of the work queue, and gives the numbers of those then open."""
    now = datetime.now().astimezone()
    for each in given.get("asked", ()):
        queue.add(asked_of(each), now)
    for each in given.get("rewritten", ()):
        queue.change(each["number"], asked_of(each))
    revisions = {item.id: item.revision for item in queue.unsettled()}
    if given.get("answered"):
        queue.answer({number: revisions[number]
                      for number in given["answered"]}, "answered", now)
    for number in given.get("settled", ()):
        queue.settle(number, "Done.", now)
    announce(QUEUE)
    return {"open": [item.id for item in queue.unsettled()]}


def handed_over(given, subagents):
    """Hands the subagents given over to be held, as the provider does."""
    def at(time):
        return None if time is None else \
            datetime.fromisoformat(time.replace("Z", "+00:00"))

    subagents.hold("the drive's", [
        Subagent(f"agent-{number}", each["title"], each["step"],
                 each["state"], at(each["started_at"]), at(each["ended_at"]))
        for number, each in enumerate(given)])
    return {"subagents": len(given)}


class HeardQuotes:
    """What messages quote, read and heard by the server's own table, as the
    composition makes it (composition.py, quotes), over the queue and the
    memory given; and what was read of the last message that quoted anything,
    and told the agent of it."""

    def __init__(self, queue, memory, announce):
        notices = SimpleNamespace(announce=announce)
        panels = panel_definitions.shipped(tool_registry.kind_and_name).panels
        self._quotes = Quotes({
            own_data.QUEUE: Row(
                partial(queue_tools.heard, queue.answer, notices),
                revised=True,
                unanswered=partial(
                    queue_tools.unanswered, queue.wait_again,
                    partial(with_reply, memory), notices))},
            titles={panel.id: panel.title for panel in panels})
        self.unanswered = self._quotes.unanswered
        self.last = {"quoted": None, "told": None}

    def read(self, given):
        quotes = self._quotes.read(given)
        if quotes:
            self.last = {"quoted": [vars(quote) for quote in quotes],
                         "told": None}
        return quotes

    def hear(self, quotes, message, at):
        told = self._quotes.hear(quotes, message, at)
        if quotes:
            self.last["told"] = told
        return told


def main():
    folder, *listed = map(Path, sys.argv[1:])
    installed = modules_in(*listed, refused) if listed else ()
    (folder / "settings").mkdir(mode=0o700, exist_ok=True)
    (folder / "workspace").mkdir(mode=0o700, exist_ok=True)
    settings = UserSettings(folder / "settings")
    settings.set_paced_bubbles(False)
    memory_fake = FakeMemory()
    # A wrap-up begins at the time it is made, as the memory's does.
    memory_fake.clock = lambda: datetime.now().astimezone()
    memory = Locked(memory_fake)
    guardrails = Guardrails(settings, own_tools="mcp__theophilus__",
                            unasked=("mcp__theophilus__search_memory",),
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    workspace = folder / "workspace"
    callers = Callers()
    provider = Provider(guardrails, workspace, callers)
    names = lambda: settings.read().names
    turn = Turn()
    wrapping = threading.Event()
    log = FakeLog()
    # What a reply leaves in the log, by which its numbers are read back after
    # a restart, as the composition root has it recorded.
    recorder = Recorder(log)
    recorded = SimpleNamespace(
        memory=recorder.proxy(memory, "chat_turn", "memory"),
        provider=recorder.proxy(provider, "chat_turn", "provider"))
    retried = threading.Event()
    notices = NoticeBoard()
    # Each file presented, published by the Tool server to the stream of
    # the reply it goes with, which watches it until the Chat turn closes
    # the turn's files.
    board = FileBoard()
    endings = Endings(memory)
    first = FirstWordsProvider()

    @recorder.chat
    def chat(*args, **kwargs):
        tell = kwargs.pop("recorded")

        def told(message):
            endings.recorded(message)
            tell(message)

        with guardrails.turn():
            return chat_turn(*args, memory=recorded.memory,
                             provider=recorded.provider, names=names,
                             new_session=lambda: str(uuid.uuid4()),
                             clock=lambda: datetime.now().astimezone(),
                             written=board.close, hear=quotes.hear,
                             unanswered=quotes.unanswered, recorded=told,
                             record_ended=endings.record_ended, **kwargs)

    def fail_or_finish():
        # The Worker's stand-in: a wrap-up's task fails, its attempts used
        # up, until the user has pressed "Retry"; then it is done.
        while True:
            task = memory.next_task()
            if task is None:
                return
            if retried.is_set():
                memory.complete_task(task.id, "{}")
            else:
                memory.fail_task(task.id, "the model could not be reached")

    def new_session():
        session = memory.open_session()
        if session is None:
            return None
        wrap_up(session, memory=memory, requested_by="user")
        fail_or_finish()
        return session

    def retry(session):
        if not memory.retry_consolidation(session):
            return False
        retried.set()
        threading.Thread(target=fail_or_finish, daemon=True).start()
        return True

    name = partial(naming, memory=memory, save_names=settings.save_names,
                   names=names)
    files = CountedFiles(workspace)
    tools = ToolServer(memory, files=WorkspaceFiles(workspace), board=board,
                       turn=lambda: server.answering,
                       agents_own=callers.agents_own)
    provider.tools = tools.url
    provider.turn_files = lambda: [
        file_shown(each) for each in memory.turn_attachments(server.answering)]

    # The notice board is the server's own, and ends with it.
    announce = lambda kind: notices.announce(kind)
    run = LastRun(folder / "settings", announce)
    queue = WorkQueue(folder / "settings")
    subagents = LatestSubagents(notices)
    panels_clock = PanelsClock()

    def agent():
        named = names()
        return None if named is None else named.agent

    following = partial(
        InstalledPanels, installed, folder=folder / "settings",
        recorder=recorder, announce=announce, agent=agent,
        clock=panels_clock.read)
    panels = following()
    quotes = HeardQuotes(queue, memory, announce)
    connections = Connections(settings)
    # One for the dashboard and for the API server, over a Files port of its
    # own, so that a file whose type is found is no read of an attachment's.
    made = Outputs(WorkspaceFiles(workspace))

    def wrapped(holds):
        # A wrap-up takes the turn and says so, or lets both go.
        if holds:
            if not turn.acquire(timeout=10):
                raise RuntimeError("the turn was not free to wrap up")
            wrapping.set()
        elif wrapping.is_set():
            wrapping.clear()
            turn.release()
        return {"wrapping": holds}

    def unreachable(given):
        provider.unreachable.set()
        return {"unreachable": True}

    def speak(given):
        provider.speaking.set()
        return {"speak": True}

    def land(given):
        provider.landing.set()
        return {"land": True}

    def paced(on):
        settings.set_paced_bubbles(on)
        return {"paced": on}

    def reads(id):
        # An ID of another form names no file, and is never looked up.
        held = memory.attachment(id) if is_id(id) else None
        return {"reads": 0 if held is None else files.opened[held.path]}

    commands = {
        "conversation": lambda given: {"kept": conversation(
            given, memory=memory, name=name, workspace=workspace)},
        "later": lambda given: {"forgot": forgetting(
            memory=memory, files=files,
            clock=lambda: datetime.now().astimezone() + KEPT_FOR +
            timedelta(hours=1))},
        "wrapping": wrapped,
        "unreachable": unreachable,
        "received": lambda given: {"uploads": sum(
            1 for entry in log.named("api_server", "request")
            if entry.fields.get("route") == "/api/files" and
            entry.fields.get("method") == "POST")},
        "reads": reads,
        "presenting": provider.present,
        "presented": lambda given: {"files": provider.presented},
        "speak": speak,
        "land": land,
        "first_words": first.hold,
        "paced": paced,
        "outputs": lambda given: outputs(given, workspace),
        "output_gone": lambda given: output_gone(given, workspace),
        "ran": run.ran,
        "memory_lost": run.lose_memory,
        "queue": lambda given: queue_changed(given, queue, announce),
        "subagents": lambda given: handed_over(given, subagents),
        "quoted": lambda given: quotes.last,
        "restart": lambda given: restart(),
        "clock": panels_clock.put,
    }

    def begun(port=0):
        """An API server on the port given, or on one the system picks."""
        return ApiServer(
            chat=chat,
            naming=name,
            names=names, default_agent_name="Theo",
            open_session=memory.open_session,
            read_messages=endings.read_messages,
            app_files=APP_FILES, address="127.0.0.1", port=port,
            files=files, outputs=made,
            record_attachment=memory.record_attachment,
            attachment=memory.attachment,
            clock=lambda: datetime.now().astimezone(),
            board=board,
            read_quotes=quotes.read,
            **parts(
                # The connections over the same User settings, none
                # offered from Claude Code.
                connections=connections,
                dashboard=dashboard_over(
                    memory, run=run, queue=queue, subagents=subagents,
                    outputs=made, folder=folder / "settings", tools=tools,
                    connections=connections,
                    session=lambda: server.read_open_session(),
                    installed=installed, offered=panels.offered),
                mcp_servers=lambda: run.seen,
                usage=run.usage, last_reply=recorder.last_reply,
                new_session=new_session, permissions=guardrails, turn=turn,
                wrapping_up=wrapping.is_set, log=log,
                failed_consolidations=memory.failed_consolidations,
                retry_consolidation=retry,
                consolidation_state=memory.consolidation_state,
                consolidation_begun=memory.consolidation_begun,
                consolidation_requested_by=memory.consolidation_requested_by,
                day_start_hour=memory.day_start_hour,
                next_day_start=next_day_start,
                first_words=partial(
                    first_words, memory=memory,
                    provider=first, names=names,
                    new_session=lambda: str(uuid.uuid4()),
                    clock=lambda: datetime.now().astimezone(),
                    notices=notices),
                model_choices={role: lambda: CHOICES for role in ROLES},
                paced_bubbles=lambda: settings.read().paces_bubbles,
                pace_bubbles=settings.set_paced_bubbles,
                chosen_models=lambda: settings.read().models,
                choose_model=settings.set_model,
                notices=notices))

    def restart():
        nonlocal server, notices, subagents, panels
        port = server.address[1]
        server.stop()
        panels.close()
        run.seen, notices = None, NoticeBoard()
        subagents = LatestSubagents(notices)
        panels = following()
        server = begun(port)
        server.start()
        panels.begin()
        return {"restart": True}

    server = begun()
    tools.start()
    server.start()
    panels.begin()
    print(json.dumps({"address": list(server.address)}), flush=True)
    for line in sys.stdin:
        (command, given), = json.loads(line).items()
        print(json.dumps(commands[command](given)), flush=True)
    # A reply or first words still held speak and land, so that their turn
    # ends with the server.
    first.hold(False)
    provider.speaking.set()
    provider.landing.set()
    server.stop()
    tools.stop()
    panels.close()


if __name__ == "__main__":
    main()
