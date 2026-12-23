"""What each message's run saw, on the whole path: the
composition root on a temporary directory, a real memory, and the
provider's adapter replaying a recording of Claude Code through the fake
runner of test_claude_code.py, its system/init event given the servers a
run with the connectors on named. The servers reach GET /api/mcp-servers
with when they were seen, a notice of the kind "servers" is announced to
every open App, and the log keeps saying of the run what it said before.
The servers are held in the process alone, as the models each role last
ran on are, so a restart starts with none."""

import json

from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import (
    WAITED_FOR,
    FakeRunner,
    recorded,
    value,
)
from test_claude_code_connectors import with_servers
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import named
from theophilus.adapters.outbound.claude_code import ENVIRONMENT_SHUT

SEEN = [{"name": "theophilus", "status": "connected", "source": "dynamic"},
        {"name": "claude.ai Example Mail", "status": "connected",
         "source": "claudeai"},
        {"name": "claude.ai Example Board", "status": "needs-auth",
         "source": "claudeai"}]
# Each with its tools from the run's tool list: the
# recording's one tool of the Tool server, and none of the connectors'.
SHOWN = [{"name": "theophilus", "status": "connected", "source": "dynamic",
          "from": "tool_server", "tools": ["proof_value"]},
         {"name": "claude.ai Example Mail", "status": "connected",
          "source": "claudeai", "from": "account", "tools": []},
         {"name": "claude.ai Example Board", "status": "needs-auth",
          "source": "claudeai", "from": "account", "tools": []}]
FIRST = "Remember the made-up word quillmoss. Reply in one sentence."


def runs(*recordings):
    return WordsRefused(FakeRunner(*recordings))


def confirmed(theophilus):
    status, _ = request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana Lima"})
    assert status == 200


def sent(theophilus, text, ident):
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": ident, "text": text})
    assert status == 200
    return stream[-1]


def servers(theophilus):
    status, data = request(theophilus, "GET", "/api/mcp-servers")
    assert status == 200
    return data


def test_a_messages_run_says_what_it_saw_and_the_apps_are_told(tmp_path,
                                                                started):
    runner = runs(with_servers(recorded("message-resumed"), SEEN))
    theophilus = started(placed(tmp_path), runner=runner)
    assert servers(theophilus) == {"servers": [], "seen_at": None,
                                   "connectors": None}
    confirmed(theophilus)
    before = theophilus.notices.number()
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    data = servers(theophilus)
    assert data["servers"] == SHOWN
    assert data["seen_at"] is not None and data["seen_at"][10] == "T"
    announced = eventually(lambda: [
        entry.fields.get("kind")
        for entry in named(theophilus, "provider", "notices.announce")
        if entry.fields.get("kind") == "servers"])
    assert announced == ["servers"]
    assert theophilus.notices.number() > before


def test_the_run_is_started_with_the_connectors_waited_for(tmp_path,
                                                           started):
    runner = runs(with_servers(recorded("message-resumed"), SEEN))
    theophilus = started(placed(tmp_path), runner=runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" not in args
    assert json.loads(value(args, "--settings"))["env"] == {
        **WAITED_FOR["env"], "MCP_CONNECTION_NONBLOCKING": "0",
        "MCP_CONNECT_TIMEOUT_MS": "5000", **ENVIRONMENT_SHUT}


def test_with_the_connectors_off_the_run_waits_for_none(tmp_path, started):
    runner = runs(with_servers(recorded("message-resumed"), SEEN[:1]))
    theophilus = started(placed(tmp_path, THEOPHILUS_CONNECTORS="off"),
                         runner=runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" in args
    assert json.loads(value(args, "--settings")) == {
        "autoMemoryEnabled": False, "disableAllHooks": True,
        "autoCompactEnabled": False, "disableClaudeAiConnectors": True,
        **WAITED_FOR}
    assert servers(theophilus)["servers"] == SHOWN[:1]


def test_the_log_says_of_the_run_what_it_said_before(tmp_path, started):
    runner = runs(with_servers(recorded("message-resumed"), SEEN))
    theophilus = started(placed(tmp_path), runner=runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    [entry] = eventually(lambda: named(theophilus, "provider",
                                       "run_started"))
    assert entry.fields["servers_seen"] == (
        "theophilus:connected,claude.ai Example Mail:connected,"
        "claude.ai Example Board:needs-auth")


def test_a_restart_starts_with_none(tmp_path, started):
    config = placed(tmp_path)
    runner = runs(with_servers(recorded("message-resumed"), SEEN))
    theophilus = started(config, runner=runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert servers(theophilus)["servers"] == SHOWN
    theophilus.stop()
    again = started(config, runner=runs())
    assert servers(again) == {"servers": [], "seen_at": None,
                              "connectors": None}
