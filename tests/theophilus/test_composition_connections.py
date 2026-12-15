"""The connections on the whole path: the composition root on a temporary
directory, a real memory, the API server over real HTTP, and the provider's
adapter replaying a recording of Claude Code through the fake runner of
test_claude_code.py.

- THEOPHILUS_OFFER_SERVERS_FROM names a Claude Code configuration file, of
  the test's own, whose user's servers are offered and copied
  whole; and the copied server reaches the next message's run.
- The account's connectors, the user's choice through the App,
  hold from the next message, with no restart; until there is one, the
  deployment's THEOPHILUS_CONNECTORS stands.
- The servers the latest run named carry their tools, as their
  servers name them, from the tool list the run reported, and whether the
  run had the account's connectors on.
- A marker planted as an environment variable's value, and as an
  argument, reaches the provider's run, and no answer of the API server
  and no entry of the log.
"""

import json

from first_words_support import WordsRefused
from test_claude_code import FakeRunner, recorded, value
from test_claude_code_connectors import with_servers
from test_composition import placed, started  # noqa: F401
from test_composition import request as composition_request
from test_log_whole_path import entries
from theophilus.composition import configuration

MARKER = "WHOLE-PATH-MARKER-0c41e7"
FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
MAIL = {"type": "stdio", "command": "uvx",
        "args": ["workspace-mcp", f"--key={MARKER}"],
        "env": {"GOOGLE_OAUTH_CLIENT_SECRET": MARKER}}
SEEN = [{"name": "theophilus", "status": "connected", "source": "dynamic"},
        {"name": "personal-mail", "status": "connected",
         "source": "dynamic"},
        {"name": "claude.ai Example Mail", "status": "connected",
         "source": "claudeai"},
        {"name": "claude.ai Example Board", "status": "needs-auth",
         "source": "claudeai"}]
TOOLS = ["Bash", "Read", "mcp__theophilus__search_memory",
         "mcp__personal-mail__send_message",
         "mcp__personal-mail__search_messages",
         "mcp__claude_ai_Example_Mail__search_threads",
         "mcp__claude_ai_Example_Mail__get_thread"]


def with_tools(recording, servers, tools):
    """recording, its system/init event naming servers and tools."""
    lines = []
    for line in with_servers(recording, servers)["stdout"]:
        event = json.loads(line)
        if event.get("type") == "system" and event.get("subtype") == "init":
            event["tools"] = tools
            line = json.dumps(event)
        lines.append(line)
    return {**recording, "stdout": lines}


class Answers:
    """Every answer of the API server the test asked for, kept."""

    def __init__(self, theophilus):
        self.theophilus = theophilus
        self.kept = []

    def __call__(self, method, path, body=None):
        status, data = composition_request(self.theophilus, method, path,
                                           body)
        self.kept.append(json.dumps(data))
        return status, data


def offered(tmp_path):
    path = tmp_path / "user" / ".claude.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"mcpServers": {"personal-mail": MAIL}}))
    return path


def runs(count):
    return WordsRefused(FakeRunner(*[with_tools(recorded("message-resumed"),
                                                SEEN, TOOLS)] * count))


def test_the_file_to_offer_from_is_the_deployments_to_name(tmp_path):
    from test_composition import environment
    assert configuration(environment(tmp_path)).offer_servers_from is None
    assert configuration(environment(
        tmp_path, THEOPHILUS_OFFER_SERVERS_FROM="")).offer_servers_from \
        is None
    given = configuration(environment(
        tmp_path, THEOPHILUS_OFFER_SERVERS_FROM=str(tmp_path / "c.json")))
    assert given.offer_servers_from == tmp_path / "c.json"


def test_with_no_file_named_nothing_is_offered_and_nothing_fails(tmp_path,
                                                                 started):
    theophilus = started(placed(tmp_path), runner=runs(0))
    status, data = composition_request(theophilus, "GET", "/api/connections")
    assert (status, data["found"]) == (200, None)


def test_a_file_that_is_missing_offers_nothing(tmp_path, started):
    theophilus = started(placed(
        tmp_path, THEOPHILUS_OFFER_SERVERS_FROM=str(tmp_path / "none.json")),
        runner=runs(0))
    status, data = composition_request(theophilus, "GET", "/api/connections")
    assert (status, data["found"]) == (200, None)


def test_a_copied_server_reaches_the_next_run_and_no_secret_comes_back(
        tmp_path, started):
    path = offered(tmp_path)
    before = path.read_bytes()
    runner = runs(1)
    theophilus = started(placed(
        tmp_path, THEOPHILUS_OFFER_SERVERS_FROM=str(path)), runner=runner)
    ask = Answers(theophilus)
    assert ask("PUT", "/api/names", {"agent": "Lark", "user": "Ana"})[0] \
        == 200
    status, data = ask("GET", "/api/connections")
    assert data["found"] == [{"name": "personal-mail", "kind": "program",
                             "command": "uvx", "arguments": 2,
                             "scheme": None, "host": None}]
    status, data = ask("POST", "/api/found-connections",
                       {"name": "personal-mail"})
    assert status == 200
    assert data["servers"][0]["env"] == ["GOOGLE_OAUTH_CLIENT_SECRET"]
    status, stream = ask("POST", "/api/messages", {"id": "m-1",
                                                    "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")
    [(args, _, _)] = runner.starts
    given = json.loads(value(args, "--mcp-config"))["mcpServers"]
    assert given["personal-mail"] == MAIL
    ask("GET", "/api/mcp-servers")
    ask("GET", "/api/connections")
    ask("DELETE", "/api/connections/personal-mail")
    for answer in ask.kept:
        assert MARKER not in answer
    kept = entries(theophilus)
    assert len(kept) > 20
    for each in kept:
        assert MARKER not in repr(each.entry)
    # Read when asked, and never written.
    assert path.read_bytes() == before


def test_the_users_choice_of_connectors_holds_from_the_next_message(
        tmp_path, started):
    runner = runs(3)
    theophilus = started(placed(tmp_path), runner=runner)
    composition_request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana"})
    send = [("m-1", True), ("m-2", False), ("m-3", True)]
    for ident, on in send:
        if ident != "m-1":
            status, _ = composition_request(
                theophilus, "PUT", "/api/account-connectors", {"on": on})
            assert status == 200
        status, stream = composition_request(
            theophilus, "POST", "/api/messages", {"id": ident,
                                                  "text": FIRST})
        assert stream[-1][0] == "reply"
        _, data = composition_request(theophilus, "GET", "/api/mcp-servers")
        assert data["connectors"] is on
    first, second, third = [args for args, _, _ in runner.starts]
    assert "--strict-mcp-config" not in first
    assert "--strict-mcp-config" in second
    assert json.loads(value(second, "--settings"))[
        "disableClaudeAiConnectors"] is True
    assert "--strict-mcp-config" not in third


def test_until_the_user_chooses_the_deployments_value_stands(tmp_path,
                                                             started):
    runner = runs(1)
    theophilus = started(placed(tmp_path, THEOPHILUS_CONNECTORS="off"),
                         runner=runner)
    composition_request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana"})
    _, data = composition_request(theophilus, "GET", "/api/connections")
    assert data["connectors"] == {"on": False, "chosen": None,
                                  "deployment": False}
    composition_request(theophilus, "POST", "/api/messages",
                        {"id": "m-1", "text": FIRST})
    [(args, _, _)] = runner.starts
    assert "--strict-mcp-config" in args


def test_each_server_of_the_run_carries_its_own_tools(tmp_path, started):
    theophilus = started(placed(tmp_path), runner=runs(1))
    composition_request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana"})
    composition_request(theophilus, "POST", "/api/messages",
                        {"id": "m-1", "text": FIRST})
    _, data = composition_request(theophilus, "GET", "/api/mcp-servers")
    assert {server["name"]: server["tools"] for server in data["servers"]} \
        == {"theophilus": ["search_memory"],
            "personal-mail": ["send_message", "search_messages"],
            "claude.ai Example Mail": ["search_threads", "get_thread"],
            "claude.ai Example Board": []}
    assert data["connectors"] is True


def test_a_tool_is_its_servers_whose_prefix_is_the_longest_that_fits():
    from theophilus.composition import _tools_of
    servers = [{"name": "a"}, {"name": "a__b"}, {"name": "claude.ai Mail"},
               {"name": None}]
    assert _tools_of(servers, ["mcp__a__x", "mcp__a__b__y", "mcp__a__",
                               "mcp__claude_ai_Mail__z", "Bash",
                               "mcp__other__w"]) == \
        [["x"], ["y"], ["z"], []]
    assert _tools_of(servers, None) == [None, None, None, None]
