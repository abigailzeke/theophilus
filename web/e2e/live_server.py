"""API server for e2e/live.mjs and e2e/live-six-tabs.mjs, several Apps at once.

Runs the ApiServer of src/theophilus/adapters/inbound/api_server.py on the
built app_files, with the real Chat turn, Naming, Wrap-up and First words,
each bound to the real notice board as the composition root binds them,
and the real Guardrails over User settings in a folder of its own. The
memory is the project's fake. Every other part is a stand-in from
tests/theophilus/api_server_support.py that holds nothing. No model and no
Claude Code is started.

The provider stands in for Claude Code, as in e2e/real_server.py. It
streams its reply to on_text a word at a time, and reports the account's
week a hundredth further spent with each reply. For a message that names
the tests, it first sends the request through Guardrails and waits for the
answer. A message that says "slowly" waits, once begun, for a line "go" on
standard input, so that a second App can be seen while the reply is on
its way. First words has its own provider, which returns FIRST_WORDS at
once. A wrap-up's first task is done at once, standing in for the Worker,
and announced as the Memory task announces it.

Listens on 127.0.0.1 on a port the system picks, prints one line of JSON
with its address, and serves until standard input closes. LIVE_STREAMS is
the most streams of notices open at once. Run it with PYTHONPATH set to
the repository's src and tests/theophilus.
"""

import json
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

from api_server_support import parts
from fakes import FakeMemory, FakeProvider
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.inbound.scheduler import next_start
from theophilus.guardrails import Guardrails
from theophilus.notices import NoticeBoard
from theophilus.ports.notices import MEMORY
from theophilus.ports.provider import Reply, Usage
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
APP_FILES = Path(os.environ.get("LIVE_APP_FILES") or
                 ROOT / "src" / "theophilus" / "app_files")

REPLY = ("## Five days in Florence\n\nA reply in **Markdown**, streamed a "
         "word at a time as the provider's text deltas come, with a few "
         "more words to end it.")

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

    def __init__(self, guardrails, go):
        self.guardrails = guardrails
        self.go = go
        self.replies = 0
        self.usage = None

    def submit(self, submission, on_text=None):
        text = submission.text
        said = []
        if "tests" in text:
            asked = self.guardrails.request(
                "Bash", {"command": "git add . && npm test",
                         "description": "Stage, test"}, "toolu_1")
            answer = None
            for _ in range(2400):
                answer = asked.wait(0.25)
                if answer is not None:
                    break
            said.append(f"The tests call was answered: "
                        f"{answer.get('behavior') if answer else None}.")
        if "slowly" in text:
            self.go.clear()
            self.go.wait(120)
        reply = " ".join(said) or REPLY
        for piece in reply.split(" "):
            if on_text is not None:
                on_text(piece + " ")
            time.sleep(0.02)
        self.replies += 1
        self.usage = Usage(604800, self.replies / 100,
                           datetime.now().astimezone() + timedelta(days=3))
        return Reply(reply, context_tokens=182000 + 1000 * self.replies,
                     context_window=1000000)


def main():
    folder = Path(sys.argv[1])
    (folder / "settings").mkdir(mode=0o700, exist_ok=True)
    settings = UserSettings(folder / "settings")
    memory_fake = FakeMemory()
    # A wrap-up begins at the time it is made, as the memory's does.
    memory_fake.clock = lambda: datetime.now().astimezone()
    memory = Locked(memory_fake)
    notices = NoticeBoard(streams=int(os.environ.get("LIVE_STREAMS") or 16))
    guardrails = Guardrails(settings, own_tools="mcp__theophilus__",
                            unasked=("mcp__theophilus__search_memory",),
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    go = threading.Event()
    provider = Provider(guardrails, go)
    names = lambda: settings.read().names
    turn = threading.Lock()

    def chat(*args, **kwargs):
        with guardrails.turn():
            return chat_turn(*args, memory=memory, provider=provider,
                             names=names, new_session=lambda: str(uuid.uuid4()),
                             clock=lambda: datetime.now().astimezone(),
                             notices=notices, **kwargs)

    def finish():
        # The Worker's stand-in: the wrap-up's tasks are done, and the
        # Memory task's announcement made.
        while True:
            task = memory.next_task()
            if task is None:
                return
            memory.complete_task(task.id, "{}")
            notices.announce(MEMORY)

    def new_session():
        session = memory.open_session()
        if session is None:
            return None
        wrap_up(session, memory=memory, notices=notices, requested_by="user")
        threading.Timer(0.5, finish).start()
        return session

    server = ApiServer(
        chat=chat,
        naming=partial(naming, memory=memory, save_names=settings.save_names,
                       names=names, notices=notices),
        names=names, default_agent_name="Theo",
        open_session=memory.open_session, read_messages=memory.read_messages,
        app_files=APP_FILES, address="127.0.0.1", port=0,
        **parts(
            # The connections over the same User settings, none
            # offered from Claude Code, and no run of a message yet.
            connections=Connections(settings),
            mcp_servers=lambda: None,
            usage=lambda: provider.usage,
            new_session=new_session, permissions=guardrails, turn=turn,
            failed_consolidations=memory.failed_consolidations,
            retry_consolidation=memory.retry_consolidation,
            consolidation_state=memory.consolidation_state,
            consolidation_begun=memory.consolidation_begun,
            consolidation_requested_by=memory.consolidation_requested_by,
            agent_profile=memory.agent_profile,
            day_start_hour=memory.day_start_hour,
            next_day_start=next_day_start,
            first_words=partial(
                first_words, memory=memory,
                provider=FakeProvider([FIRST_WORDS]), names=names,
                new_session=lambda: str(uuid.uuid4()),
                clock=lambda: datetime.now().astimezone(), notices=notices),
            notices=notices))
    server.start()
    print(json.dumps({"address": list(server.address)}), flush=True)
    for line in sys.stdin:
        if line.strip() == "go":
            go.set()
    server.stop()


if __name__ == "__main__":
    main()
