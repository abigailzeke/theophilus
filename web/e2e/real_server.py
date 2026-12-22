"""API server for e2e/real.mjs, the drive of the built App.

Runs the ApiServer of src/theophilus/adapters/inbound/api_server.py on the
built app_files, with the real Chat turn, Naming, Wrap-up and First words,
the real Guardrails over User settings in a folder of its own, the models'
routes with Claude Code's own choices over the same User settings, and a
notice board. The memory and the provider are the project's fakes, built
as the server's own tests build them. A message's files are kept by the
real Files port's adapter over a Workspace of the server's own, in the
folder it is given, and recorded in the fake memory, so that the file
routes are the server's. Every other part is a stand-in from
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
start. First words has its own provider, which returns FIRST_WORDS at
once, so the agent's first message is written as soon as the names are
confirmed and announced on the board. A wrap-up's
first task fails until the user presses "Retry", so that a session that
could not be saved can be seen. That failure is the harness's, not the
server's.

Listens on 127.0.0.1 on a port the system picks, prints one line of JSON
with its address, and serves until standard input closes. Each line it
reads there before then is a command, a JSON object of one member,
answered by one line of JSON:

  conversation  Begins the server with a conversation, as a drive begins
                its stub (see conversation()): its names confirmed, the
                open session's messages and an earlier session's, and the
                files they carry, each kept in the Workspace and recorded
                in the memory. A seeded file's facts, its type, size and
                sides, are the drive's own, recorded as given and never
                found from its bytes; a journey that proves an upload sends
                it through POST /api/files. Answers {"kept": <the messages
                kept>}.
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
                server opened its bytes>}, counted at the Files port; 0
                for an ID of another form.

Run it with PYTHONPATH set to the repository's src and tests/theophilus.
"""

import json
import shutil
import sys
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

from api_server_support import parts
from fakes import FakeLog, FakeMemory, FakeProvider
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.inbound.scheduler import next_start
from theophilus.adapters.outbound.claude_code import CHOICES
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.file_types import EXTENSIONS
from theophilus.guardrails import Guardrails
from theophilus.notices import NoticeBoard
from theophilus.ports.files import OUTPUTS, UPLOADS, is_id
from theophilus.ports.memory import Attachment, Message, Parties
from theophilus.ports.provider import ROLES, Reply, Unavailable
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
from theophilus.use_cases.forgetting import KEPT_FOR, forgetting
from theophilus.use_cases.naming import naming
from theophilus.use_cases.wrap_up import wrap_up
from theophilus.connections import Connections
from theophilus.user_settings import UserSettings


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


class Provider:
    """Claude Code's stand-in. unreachable is set to fail the next
    submission."""

    def __init__(self, guardrails):
        self.guardrails = guardrails
        self.replies = 0
        self.unreachable = threading.Event()

    def submit(self, submission, on_text=None):
        if self.unreachable.is_set():
            self.unreachable.clear()
            raise Unavailable("Claude Code could not be started.",
                              reason="not_started")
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
        for piece in reply.split(" "):
            if on_text is not None:
                on_text(piece + " ")
            time.sleep(0.02)
        self.replies += 1
        return Reply(reply, context_tokens=182000 + 1000 * self.replies,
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
    up by the user, its update done."""
    name(Parties(**given["names"]))
    earlier = {}
    for each in sorted(given.get("earlier", ()), key=lambda each: each["time"]):
        earlier.setdefault(each["session"], []).append(each)
    for session, messages in earlier.items():
        _kept(messages, session, given["files"], memory, workspace)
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


def main():
    folder = Path(sys.argv[1])
    (folder / "settings").mkdir(mode=0o700, exist_ok=True)
    (folder / "workspace").mkdir(mode=0o700, exist_ok=True)
    settings = UserSettings(folder / "settings")
    memory_fake = FakeMemory()
    # A wrap-up begins at the time it is made, as the memory's does.
    memory_fake.clock = lambda: datetime.now().astimezone()
    memory = Locked(memory_fake)
    guardrails = Guardrails(settings, own_tools="mcp__theophilus__",
                            unasked=("mcp__theophilus__search_memory",),
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    provider = Provider(guardrails)
    names = lambda: settings.read().names
    turn = threading.Lock()
    wrapping = threading.Event()
    log = FakeLog()
    retried = threading.Event()
    notices = NoticeBoard()

    def chat(*args, **kwargs):
        with guardrails.turn():
            return chat_turn(*args, memory=memory, provider=provider,
                             names=names, new_session=lambda: str(uuid.uuid4()),
                             clock=lambda: datetime.now().astimezone(), **kwargs)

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
    files = CountedFiles(folder / "workspace")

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

    def reads(id):
        # An ID of another form names no file, and is never looked up.
        held = memory.attachment(id) if is_id(id) else None
        return {"reads": 0 if held is None else files.opened[held.path]}

    commands = {
        "conversation": lambda given: {"kept": conversation(
            given, memory=memory, name=name, workspace=folder / "workspace")},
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
    }
    server = ApiServer(
        chat=chat,
        naming=name,
        names=names, default_agent_name="Theo",
        open_session=memory.open_session, read_messages=memory.read_messages,
        app_files=APP_FILES, address="127.0.0.1", port=0,
        files=files,
        record_attachment=memory.record_attachment,
        attachment=memory.attachment,
        clock=lambda: datetime.now().astimezone(),
        **parts(
            # The connections over the same User settings, none
            # offered from Claude Code, and no run of a message yet.
            connections=Connections(settings),
            mcp_servers=lambda: None,
            usage=lambda: None,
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
                provider=FakeProvider([FIRST_WORDS]), names=names,
                new_session=lambda: str(uuid.uuid4()),
                clock=lambda: datetime.now().astimezone(), notices=notices),
            model_choices={role: lambda: CHOICES for role in ROLES},
            chosen_models=lambda: settings.read().models,
            choose_model=settings.set_model,
            notices=notices))
    server.start()
    print(json.dumps({"address": list(server.address)}), flush=True)
    for line in sys.stdin:
        (command, given), = json.loads(line).items()
        print(json.dumps(commands[command](given)), flush=True)
    server.stop()


if __name__ == "__main__":
    main()
