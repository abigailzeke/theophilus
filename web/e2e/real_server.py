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
tests/theophilus/api_server_support.py that holds nothing. No model and no
Claude Code is started.

The provider stands in for Claude Code. It streams its reply to on_text a
word at a time. For a message that names a tool, it first sends the
request through Guardrails, as Claude Code's would arrive through the Tool
server, and waits for the answer. First words has its own provider, which
returns FIRST_WORDS at once, so the agent's first message is written as
soon as the names are confirmed and announced on the board. A wrap-up's
first task fails until the user presses "Retry", so that a session that
could not be saved can be seen. That failure is the harness's, not the
server's.

Listens on 127.0.0.1 on a port the system picks, prints one line of JSON
with its address, and serves until standard input closes. Run it with
PYTHONPATH set to the repository's src and tests/theophilus.
"""

import json
import sys
import threading
import time
import uuid
from datetime import datetime
from functools import partial
from pathlib import Path

from api_server_support import parts
from fakes import FakeMemory, FakeProvider
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.inbound.scheduler import next_start
from theophilus.adapters.outbound.claude_code import CHOICES
from theophilus.adapters.outbound.workspace_files import WorkspaceFiles
from theophilus.guardrails import Guardrails
from theophilus.notices import NoticeBoard
from theophilus.ports.provider import ROLES, Reply
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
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


class Provider:
    """Claude Code's stand-in."""

    def __init__(self, guardrails):
        self.guardrails = guardrails
        self.replies = 0

    def submit(self, submission, on_text=None):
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
                            search_tool="mcp__theophilus__search_memory",
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    provider = Provider(guardrails)
    names = lambda: settings.read().names
    turn = threading.Lock()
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

    server = ApiServer(
        chat=chat,
        naming=partial(naming, memory=memory, save_names=settings.save_names,
                       names=names),
        names=names, default_agent_name="Theo",
        open_session=memory.open_session, read_messages=memory.read_messages,
        app_files=APP_FILES, address="127.0.0.1", port=0,
        files=WorkspaceFiles(folder / "workspace"),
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
    sys.stdin.read()
    server.stop()


if __name__ == "__main__":
    main()
