"""API server for e2e/connections.mjs, the drive of Settings' Connections.

Runs the ApiServer of src/theophilus/adapters/inbound/api_server.py on the
built app_files. Its real parts, in the settings folder of the folder it
is given:

- Connections over User settings, behind the recording proxy the
  composition root puts before it, logging to memory, with SERVICE kept as
  the name of a service installed with Theophilus. A third argument is the
  name of a server that is in the list as it starts;
- ClaudeCodeServers, which read a Claude Code configuration file of the
  test's own in that folder. A marker is planted in its secrets, in an
  argument and in a URL's path;
- Naming and Guardrails over the same User settings;
- the models' routes, with Claude Code's own choices;
- First words and the notice board.

The memory is the project's fake. Every other part is a stand-in from
tests/theophilus/api_server_support.py that holds nothing. No model and no
Claude Code is started: the first words and each reply are one plain
sentence.

Each line on standard input is JSON, {"seen": [...servers...],
"connectors": bool}. It is kept as the latest run's servers and announced
as "servers", as the composition root does.

Listens on 127.0.0.1 on a port the system picks, and prints one line of
JSON with its address. Serves until standard input closes, then prints one
more line of JSON: every log entry, with its component, name and fields,
and the Settings file as written. Run it with PYTHONPATH set to the
repository's src and tests/theophilus.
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
from theophilus.adapters.outbound.claude_code_servers import (
    ClaudeCodeServers,
)
from theophilus.connections import Connections
from theophilus.guardrails import Guardrails
from theophilus.notices import NoticeBoard
from theophilus.ports.memory import Parties
from theophilus.ports.notices import SERVERS
from theophilus.ports.provider import ROLES, Reply
from theophilus.recording import Recorder
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import first_words
from theophilus.use_cases.naming import naming
from theophilus.user_settings import UserSettings

ROOT = Path(__file__).resolve().parents[2]
APP_FILES = ROOT / "src" / "theophilus" / "app_files"

# The ID of a service installed with Theophilus, made up.
SERVICE = "almanac"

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


class Seen:
    """What the latest message's run named, as the test says it."""

    def __init__(self):
        self.seen = None

    def __call__(self):
        return self.seen


def main():
    folder = Path(sys.argv[1])
    marker = sys.argv[2]
    settings_dir = folder / "settings"
    settings_dir.mkdir(mode=0o700, exist_ok=True)
    offered = folder / "claude.json"
    offered.write_text(json.dumps({"mcpServers": {
        "personal-mail": {
            "type": "stdio", "command": "uvx",
            "args": ["workspace-mcp", "--single-user", f"--key={marker}"],
            "env": {"GOOGLE_OAUTH_CLIENT_ID": f"id-{marker}",
                    "GOOGLE_OAUTH_CLIENT_SECRET": marker}},
        "board": {"type": "http",
                  "url": f"https://u:{marker}@board.example:9443/{marker}"
                         f"/mcp?k={marker}",
                  "headers": {"Authorization": f"Bearer {marker}"}},
        "made-elsewhere": {"type": "sdk"},
    }}))
    settings = UserSettings(settings_dir)
    settings.save_names(Parties(agent="Rowan", user="Ines"))
    for name in sys.argv[3:]:
        settings.add_mcp_server({"name": name, "type": "http",
                                 "url": "https://mcp.example.com/almanac"})
    memory = Locked(FakeMemory())
    memory.set_parties(Parties(agent="Rowan", user="Ines"))
    log = FakeLog()
    recorder = Recorder(log)
    notices = NoticeBoard()
    names = lambda: settings.read().names
    guardrails = Guardrails(settings, own_tools="mcp__theophilus__",
                            unasked=("mcp__theophilus__search_memory",),
                            turn_limit=600, clock=time.monotonic,
                            now=lambda: datetime.now().astimezone())
    connections = Connections(
        recorder.proxy(settings, "api_server", "user_settings"),
        found=ClaudeCodeServers(offered).read, deployment=True,
        reserved=(SERVICE,))
    seen = Seen()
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
            failed_consolidations=memory.failed_consolidations,
            retry_consolidation=memory.retry_consolidation,
            consolidation_state=memory.consolidation_state,
            consolidation_begun=memory.consolidation_begun,
            consolidation_requested_by=memory.consolidation_requested_by,
            day_start_hour=memory.day_start_hour,
            first_words=partial(
                first_words, memory=memory,
                provider=FakeProvider([FIRST_WORDS]), names=names,
                new_session=lambda: str(uuid.uuid4()),
                clock=lambda: datetime.now().astimezone(), notices=notices),
            permissions=guardrails,
            model_choices={role: lambda: CHOICES for role in ROLES},
            chosen_models=lambda: settings.read().models,
            choose_model=settings.set_model, mcp_servers=seen,
            usage=lambda: None,
            connections=connections, notices=notices, log=log))
    server.start()
    print(json.dumps({"address": list(server.address)}), flush=True)
    for line in sys.stdin:
        if not line.strip():
            continue
        said = json.loads(line)
        seen.seen = (datetime.now().astimezone(), tuple(said["seen"]),
                     said["connectors"])
        notices.announce(SERVERS)
        print(json.dumps({"announced": notices.number()}), flush=True)
    server.stop()
    print(json.dumps({"entries": [
        {"component": entry.component, "name": entry.name,
         "fields": dict(entry.fields)} for entry in log.entries],
        "settings": settings.path.read_text()}), flush=True)


if __name__ == "__main__":
    main()
