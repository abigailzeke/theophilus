"""A server named so that its tools take a connector's names, and a FIFO
to offer servers from.

- A server's name that Claude Code turns into a connector's tool names.
  Claude Code names a tool of an MCP server mcp__<server>__<tool>, with
  every character of the server's name outside A-Z, a-z, 0-9, "_" and "-"
  made "_": the account's connector "claude.ai Gmail" has tools
  mcp__claude_ai_Gmail__<tool>. A server of the list named
  "claude_ai_Gmail" passes every rule of the form and has tools of exactly
  those names. A real run of Claude Code 2.1.337 gave
  two servers "a.b" and "a_b" one prefix, mcp__a_b__, and kept one tool of
  two that shared a full name, so a server so named shadows the
  connector's tools, a grant made for one covers the other's, and the
  Connections group gives the connector's tools to the server. The name
  should be refused as one beginning "claude.ai" is, and not offered from
  Claude Code's file either.
- A Claude Code configuration file that is a FIFO: the read opens it for
  reading and waits for a writer, for ever, so GET /api/connections never
  answers and every later copy waits on the copying lock behind it. It
  should read as None, as a directory or a device does.
"""

import os
import threading

import pytest

from theophilus.adapters.outbound.claude_code_servers import (
    ClaudeCodeServers,
)
from theophilus.connections import ConnectionRefused, Connections
from theophilus.user_settings import UserSettings


def made(tmp_path, found=None):
    (tmp_path / "settings").mkdir(mode=0o700)
    settings = UserSettings(tmp_path / "settings")
    return Connections(settings, found=found,
                       deployment=True), settings


# Each a name whose tools Claude Code names as a connector's: the account's
# "claude.ai Gmail" is mcp__claude_ai_Gmail__, "claude.ai Google Calendar"
# mcp__claude_ai_Google_Calendar__.
LIKE_A_CONNECTOR = ["claude_ai_Gmail", "Claude_AI_Google_Calendar",
                    "claude_ai"]


@pytest.mark.parametrize("name", LIKE_A_CONNECTOR)
def test_a_program_whose_tools_are_named_like_a_connectors_is_refused(
        tmp_path, name):
    connections, settings = made(tmp_path)
    with pytest.raises(ConnectionRefused) as caught:
        connections.add_program(name, "uvx", ["mail-mcp"], {})
    assert caught.value.kind == "name_connector"
    assert settings.read().mcp_servers == []


@pytest.mark.parametrize("name", LIKE_A_CONNECTOR)
def test_a_url_whose_tools_are_named_like_a_connectors_is_refused(
        tmp_path, name):
    connections, settings = made(tmp_path)
    with pytest.raises(ConnectionRefused) as caught:
        connections.add_url(name, "https://mcp.example.com/mail")
    assert caught.value.kind == "name_connector"
    assert settings.read().mcp_servers == []


def test_a_found_server_whose_tools_are_named_like_a_connectors_is_not_offered(
        tmp_path):
    found = {"claude_ai_Gmail": {"command": "uvx", "args": ["mail-mcp"]},
             "recipes": {"command": "uvx", "args": ["recipes-mcp"]}}
    connections, _ = made(tmp_path, found=lambda: found)
    assert [each["name"] for each in connections.found()] == ["recipes"]
    with pytest.raises(ConnectionRefused) as caught:
        connections.copy("claude_ai_Gmail")
    assert caught.value.kind == "not_offered"


def test_a_fifo_to_offer_from_reads_as_none_and_does_not_hold_the_read(
        tmp_path):
    fifo = tmp_path / "claude.json"
    os.mkfifo(fifo)
    read = []
    reader = threading.Thread(
        target=lambda: read.append(ClaudeCodeServers(fifo).read()),
        daemon=True)
    reader.start()
    reader.join(3)
    held = reader.is_alive()
    if held:
        # Let the read go, so that the thread ends with the test.
        os.close(os.open(fifo, os.O_WRONLY | os.O_NONBLOCK))
        reader.join(3)
    assert not held, "the read of a FIFO waited for a writer"
    assert read == [None]
