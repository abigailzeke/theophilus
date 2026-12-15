"""A stream of notices on a connection whose descriptor is 1024 or more,
which select() cannot take, stays open while its caller does, and ends
once it goes.

The fixture high holds every descriptor below FLOOR open, so that each
socket made after it has a higher number. It raises the soft limit of open
descriptors when it is lower than the test needs, and skips the test when
the hard limit is. The file imports only what the API server's tests had
before the check moved to http_guard.caller_gone, so that it runs on the
tree before that change too."""

import os
import resource
import time

import pytest

from test_api_server_notices import Listening, World, until
from theophilus.adapters.inbound.api_server import NOTICE_POLL

# The first descriptor select() refuses: FD_SETSIZE.
FLOOR = 1024

# The descriptors the test needs above FLOOR: the server's, the stream's
# and the files the server reads.
ABOVE = 64


@pytest.fixture
def high():
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted = FLOOR + ABOVE
    raised = soft != resource.RLIM_INFINITY and soft < wanted
    if raised:
        if hard != resource.RLIM_INFINITY and hard < wanted:
            pytest.skip(f"the hard limit of open descriptors is {hard}")
        resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
    held = []
    try:
        while not held or held[-1] < FLOOR:
            held.append(os.open(os.devnull, os.O_RDONLY))
        yield
    finally:
        for descriptor in held:
            os.close(descriptor)
        if raised:
            resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def test_a_stream_on_a_high_descriptor_stays_open_while_its_caller_does(
        high, tmp_path):
    world = World(tmp_path)
    listening = Listening(world)
    try:
        assert listening.sock.fileno() > FLOOR
        listening.head()
        listening.events(1)
        time.sleep(NOTICE_POLL * 2.5)
        assert world.board.open() == 1
        world.board.announce("names")
        assert listening.events(1)[0][1]["kind"] == "names"
        listening.close()
        assert until(lambda: world.board.open() == 0, NOTICE_POLL + 2)
    finally:
        listening.close()
        world.stop()
