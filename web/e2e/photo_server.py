"""API server for e2e/photo.mjs and e2e/photo-edges.mjs, the agent's photo.

Runs the ApiServer of src/theophilus/adapters/inbound/api_server.py on the
built app_files. Its real parts: Naming and Guardrails over User settings,
and AgentPhoto, both in the settings folder of the folder it is given. The
photo is behind the recording proxy the composition root puts before it,
logging to memory, where the API server records its requests as well.
Also real: the models' routes, with Claude Code's own choices over the
same User settings, First words and a notice board. The memory is the
project's fake. Every other part is a stand-in from
tests/theophilus/api_server_support.py that holds nothing. No model and no
Claude Code is started: the first words and each reply are one plain
sentence.

Listens on 127.0.0.1 on a port the system picks, and prints one line of
JSON with its address. Serves until standard input closes, then prints one
more line of JSON: the photo's log entries, each with its name, level and
fields. Run it with PYTHONPATH set to the repository's src and
tests/theophilus.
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
from fakes import FakeLog, FakeMemory, FakeProvider
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.adapters.outbound.claude_code import CHOICES
from theophilus.agent_photo import AgentPhoto
from theophilus.guardrails import Guardrails
from theophilus.notices import NoticeBoard
from theophilus.ports.provider import ROLES, Reply
from theophilus.recording import Recorder
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
from theophilus.use_cases.naming import naming
from theophilus.connections import Connections
from theophilus.user_settings import UserSettings

ROOT = Path(__file__).resolve().parents[2]
APP_FILES = ROOT / "src" / "theophilus" / "app_files"

# The agent's first words, with a context bar of its own, below a reply's.
FIRST_WORDS = Reply("Good evening. I keep what you tell me.",
                    context_tokens=12000, context_window=200000)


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
    """Claude Code's stand-in: one plain sentence, streamed whole."""

    def submit(self, submission, on_text=None):
        text = "Noted."
        if on_text is not None:
            on_text(text)
        return Reply(text, context_tokens=24000, context_window=200000)


def main():
    folder = Path(sys.argv[1])
    settings_dir = folder / "settings"
    settings_dir.mkdir(mode=0o700, exist_ok=True)
    settings = UserSettings(settings_dir)
    memory = Locked(FakeMemory())
    log = FakeLog()
    photo = Recorder(log).proxy(AgentPhoto(settings_dir), "api_server",
                                "agent_photo")
    names = lambda: settings.read().names
    guardrails = Guardrails(settings, own_tools="mcp__theophilus__",
                            unasked=("mcp__theophilus__search_memory",),
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    notices = NoticeBoard()
    server = ApiServer(
        chat=partial(chat_turn, memory=memory, provider=Provider(),
                     names=names, new_session=lambda: str(uuid.uuid4()),
                     clock=lambda: datetime.now().astimezone()),
        naming=partial(naming, memory=memory, save_names=settings.save_names,
                       names=names),
        names=names, default_agent_name="Theo",
        open_session=memory.open_session, read_messages=memory.read_messages,
        app_files=APP_FILES, address="127.0.0.1", port=0,
        **parts(
            # The connections over the same User settings, none
            # offered from Claude Code, and no run of a message yet.
            connections=Connections(settings),
            mcp_servers=lambda: None,
            usage=lambda: None,
            failed_consolidations=memory.failed_consolidations,
            retry_consolidation=memory.retry_consolidation,
            consolidation_state=memory.consolidation_state,
            consolidation_begun=memory.consolidation_begun,
            consolidation_requested_by=memory.consolidation_requested_by,
            agent_profile=memory.agent_profile,
            day_start_hour=memory.day_start_hour,
            first_words=partial(
                first_words, memory=memory,
                provider=FakeProvider([FIRST_WORDS]), names=names,
                new_session=lambda: str(uuid.uuid4()),
                clock=lambda: datetime.now().astimezone(), notices=notices),
            permissions=guardrails, agent_photo=photo,
            model_choices={role: lambda: CHOICES for role in ROLES},
            chosen_models=lambda: settings.read().models,
            choose_model=settings.set_model,
            log=log, notices=notices))
    server.start()
    print(json.dumps({"address": list(server.address)}), flush=True)
    sys.stdin.read()
    server.stop()
    print(json.dumps({"entries": [
        {"name": entry.name, "level": entry.level, "outcome": entry.outcome,
         "fields": dict(entry.fields)}
        for entry in log.entries if entry.component == "agent_photo"],
        "refused": len(log.refused)}), flush=True)


if __name__ == "__main__":
    main()
