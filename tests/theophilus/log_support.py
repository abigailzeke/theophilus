"""What the tests of the log share: a FakeLog that fails the test when an
entry it was given breaks the Log port's rule, and a wait for an entry
recorded on another thread."""

import time

import pytest

from fakes import FakeLog


@pytest.fixture
def fake_log():
    """A FakeLog, which fails the test at its end when any entry recorded
    was one the port refuses."""
    log = FakeLog()
    yield log
    assert log.refused == []


def eventually(found, seconds=5.0):
    """What found gives once it gives something true, waiting at most
    seconds; its last answer otherwise."""
    ends = time.monotonic() + seconds
    while True:
        given = found()
        if given or time.monotonic() > ends:
            return given
        time.sleep(0.01)


def requests_logged(log, count=1, component="api_server"):
    """The request entries a server recorded, each as "<method> <route>
    <status>" for the API server, or "<method> <rpc> <status>" and its
    result for the Tool server, once there are count of them: each is
    recorded once its answer is sent."""
    def lines():
        found = []
        for entry in log.entries:
            if (entry.component, entry.name) != (component, "request"):
                continue
            fields = entry.fields
            middle = fields.get("route") if component == "api_server" \
                else fields.get("rpc")
            line = f"{fields.get('method')} {middle} {fields.get('status')}"
            if component == "tool_server" and fields.get("result"):
                line += f" {fields['result']}"
            found.append(line)
        return found
    return eventually(lambda: len(lines()) >= count and lines()) or lines()
