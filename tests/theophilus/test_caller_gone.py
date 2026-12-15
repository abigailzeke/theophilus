"""http_guard.caller_gone, which both servers ask while a caller waits: on
a descriptor of 1024 or more, which select() cannot take, a quiet caller
has not gone, what a caller sent is dropped so that its close is seen, and
a connection closed on this side has gone.

The fixture pair gives a connected pair of sockets, the first moved to a
descriptor of FLOOR or more. It raises the soft limit of open descriptors
when it is lower than that, and skips the test when the hard limit is."""

import fcntl
import os
import resource
import socket

import pytest

from log_support import eventually
from theophilus.http_guard import caller_gone

# The first descriptor select() refuses: FD_SETSIZE.
FLOOR = 1024


@pytest.fixture
def pair():
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    wanted = FLOOR + 8
    raised = soft != resource.RLIM_INFINITY and soft < wanted
    if raised:
        if hard != resource.RLIM_INFINITY and hard < wanted:
            pytest.skip(f"the hard limit of open descriptors is {hard}")
        resource.setrlimit(resource.RLIMIT_NOFILE, (wanted, hard))
    low, theirs = socket.socketpair()
    ours = socket.socket(fileno=fcntl.fcntl(low.fileno(), fcntl.F_DUPFD,
                                            FLOOR))
    low.close()
    try:
        yield ours, theirs
    finally:
        ours.close()
        theirs.close()
        if raised:
            resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))


def test_a_quiet_caller_on_a_high_descriptor_has_not_gone(pair):
    ours, _ = pair
    assert ours.fileno() >= FLOOR
    ours.settimeout(7)
    assert caller_gone(ours) is False
    assert ours.gettimeout() == 7


def test_what_a_caller_sent_is_dropped_so_its_close_is_seen(pair):
    ours, theirs = pair
    theirs.sendall(b"more")
    assert caller_gone(ours) is False
    theirs.close()
    assert eventually(lambda: caller_gone(ours))


def test_a_connection_closed_on_our_side_has_gone(pair):
    ours, _ = pair
    ours.close()
    assert caller_gone(ours) is True
