"""The queue of each server's socket: the connections that come faster than
the server takes them wait there, and none is lost."""

import contextlib
import socket

import pytest

from api_server_support import parts
from fakes import FakeMemory
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.tool_server import ToolServer


def tool_server():
    return ToolServer(FakeMemory())


def api_server():
    memory = FakeMemory()
    return ApiServer(chat=None, naming=None, names=lambda: None,
                     default_agent_name="Theo",
                     open_session=memory.open_session,
                     read_messages=memory.read_messages, port=0, **parts())


@pytest.mark.parametrize("made", [tool_server, api_server])
def test_a_hundred_connections_that_come_at_once_wait_to_be_taken(made):
    # A server that is not started listens already, and takes none.
    server = made()
    with contextlib.ExitStack() as held:
        held.callback(server.stop)
        for _ in range(100):
            held.enter_context(
                socket.create_connection(server.address, timeout=5))
