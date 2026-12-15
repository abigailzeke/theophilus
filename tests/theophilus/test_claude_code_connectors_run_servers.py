"""What still comes into, or holds, a message's run with the account's
connectors on, and two behaviours no other test holds. Replayed through
the fake runner of test_claude_code.py.

The first two tests rest on runs of real Claude Code 2.1.337 under a
claude.ai sign-in:

- A plugin folder named by CLAUDE_CODE_PLUGIN_DIRS in the environment the
  run inherits is loaded with no settings source, and its .mcp.json
  servers start and are listed in the run's system/init, as source
  "plugin", once --strict-mcp-config is gone.
  Claude Code's own hint says the folder list may be unset "in the
  environment, or in the settings `env` block": the env block of the
  run's --settings setting it to "" kept the plugin out, its server never
  started, with the connectors still in. The test holds the run to that
  means; if another is chosen, such as a Runner
  that removes the variable from the environment, it is rewritten to hold
  that one.
- A server of the MCP server list whose name is a connector's, such as
  "claude.ai Gmail", takes that connector's place in the run, and the
  run's first turn is held about thirty seconds, every message, while
  Claude Code waits on the connector it disposed of (31.6 and 31.4
  seconds to system/init, against 1.4 with the same server under a name of
  its own). The test accepts either the
  list refusing such a name, as it refuses the Tool server's, or the run
  not being given it.

The last two pin behaviours that no other test holds:
at most 256 servers are kept of one run, and a subagent's system/init
never replaces what the main conversation's named."""

import json
from datetime import datetime, timezone

import pytest

from test_claude_code import LATER, FakeRunner, provider, recorded, value
from test_claude_code_connectors import SEEN, with_servers
from theophilus.composition import _ServersSeen

GMAIL_LIKE = {"name": "claude.ai Gmail", "type": "http",
              "url": "https://mail.example/mcp"}


def message_args(**settings):
    runner = FakeRunner(recorded("message-resumed"))
    provider(runner, **settings).submit(LATER)
    [(args, _, _)] = runner.starts
    return args


def settings_of(args):
    return json.loads(value(args, "--settings"))


def test_a_plugin_folder_the_environment_names_never_reaches_a_message():
    # Without --strict-mcp-config, CLAUDE_CODE_PLUGIN_DIRS in the inherited
    # environment loads a plugin, and its servers, into the run.
    args = message_args(connectors=True)
    assert "--strict-mcp-config" not in args
    assert settings_of(args).get("env", {}).get(
        "CLAUDE_CODE_PLUGIN_DIRS") == ""


def test_a_server_of_the_list_named_like_a_connector_is_not_given_to_a_run():
    runner = FakeRunner(recorded("message-resumed"))
    try:
        provider(runner, connectors=True,
                 mcp_servers=lambda: [GMAIL_LIKE]).submit(LATER)
    except ValueError:
        return
    [(args, _, _)] = runner.starts
    given = json.loads(value(args, "--mcp-config"))["mcpServers"]
    assert not [name for name in given if name.startswith("claude.ai ")]


def test_at_most_256_servers_of_one_run_are_kept():
    class Board:
        def announce(self, kind):
            pass
    seen = _ServersSeen(lambda: datetime(2026, 12, 13, tzinfo=timezone.utc),
                        Board())
    seen.ran([{"name": f"s{each}", "status": "connected", "source": "user",
               "from": "other"} for each in range(300)])
    _, kept, _ = seen.read()
    assert len(kept) == 256
    assert kept[-1]["name"] == "s255"


def test_a_subagents_init_never_replaces_the_servers_the_run_named():
    recording = with_servers(recorded("message-resumed"), SEEN)
    lines = list(recording["stdout"])
    first = next(index for index, line in enumerate(lines)
                 if json.loads(line).get("subtype") == "init")
    subagent = {**json.loads(lines[first]), "parent_tool_use_id": "toolu_1",
                "mcp_servers": [{"name": "elsewhere", "status": "failed",
                                 "source": "user"}]}
    lines.insert(first + 1, json.dumps(subagent))
    handed = []
    provider(FakeRunner({**recording, "stdout": lines}), connectors=True,
             on_servers=handed.append).submit(LATER)
    assert len(handed) == 1
    assert [server["name"] for server in handed[0]] == \
        [server["name"] for server in SEEN]


@pytest.mark.parametrize("connectors", [True, False])
def test_the_list_is_read_once_for_a_message(connectors):
    reads = []

    def listed():
        reads.append(1)
        return []
    message_args(connectors=connectors, mcp_servers=listed)
    assert len(reads) == 1
