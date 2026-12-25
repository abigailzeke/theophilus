"""The deadline of a request: one that has not come whole by then is ended with
its connection, and no other is. From when it counts is told to the moment, by
an event loop whose time a test moves and with no network, and that the
endpoint and the service have it, by connections to them."""

import asyncio
import contextlib
import itertools
import signal
import socket
import threading
from contextlib import closing, suppress
from functools import partial

import pytest
import uvicorn
from uvicorn.server import ServerState

from hudson.inbound.arriving import Arriving
from hudson.inbound.gate import Gate
from support import (
    AGENT_KEY,
    PATIENCE,
    READ,
    as_sent,
    message,
    until,
)
from test_operations import MadeUp

DEADLINE = 10.0
A_MOMENT = 0.001


class Stands(asyncio.SelectorEventLoop):
    """An event loop whose time stands until a test moves it on."""

    def __init__(self):
        super().__init__()
        self.now = 0.0

    def time(self):
        return self.now

    def pass_(self, seconds):
        self.settle()
        self.now += seconds
        self.settle()

    def settle(self):
        """Do whatever is to be done by now."""
        for _ in range(20):
            self.run_until_complete(asyncio.sleep(0))


class Line(asyncio.Transport):
    """A connection as uvicorn has it, with no network under it: what comes
    on it is there at once. The app behind its gate reads a request whole,
    and answers it once a test lets it, by one go for each."""

    def __init__(self, loop):
        super().__init__()
        self.loop = loop
        self.answered = b""
        self.ended = False
        self.closes = 0
        self.go = asyncio.Semaphore(0)
        config = uvicorn.Config(
            Gate({AGENT_KEY: self.app}), loop="asyncio", ws="none",
            http=partial(Arriving, deadline=DEADLINE), log_config=None,
            interface="asgi3", lifespan="off")
        config.load()
        self.protocol = config.http_protocol_class(
            config=config, server_state=ServerState(), app_state={},
            _loop=loop)
        self.protocol.connection_made(self)

    async def app(self, scope, receive, send):
        while (await receive()).get("more_body"):
            pass
        await self.go.acquire()
        await send({"type": "http.response.start", "status": 200,
                    "headers": [(b"content-length", b"4")]})
        await send({"type": "http.response.body", "body": b"done"})

    def comes(self, data):
        assert not self.ended
        self.protocol.data_received(data)
        self.loop.settle()

    def answers(self):
        """How many answers it was given."""
        return self.answered.count(b"HTTP/1.1 ")

    def write(self, data):
        self.answered += data

    def close(self):
        self.closes += 1
        if not self.ended:
            self.ended = True
            self.loop.call_soon(self.protocol.connection_lost, None)

    def is_closing(self):
        return self.ended

    def pause_reading(self):
        pass

    def resume_reading(self):
        pass


@pytest.fixture
def loop():
    with closing(Stands()) as loop:
        yield loop


@pytest.fixture
def line(loop):
    return Line(loop)


HEAD, BODY = as_sent(8644, message("tools/list"))
REFUSED, _ = as_sent(8644, message("tools/list"), key="a1" * 32)
WHOLE = HEAD + BODY


def ends_in(line, seconds):
    """That it is ended once so many seconds have passed, and no sooner."""
    line.loop.pass_(seconds - A_MOMENT)
    assert not line.ended
    line.loop.pass_(A_MOMENT)
    return line.ended


@pytest.mark.parametrize("sent", [b"", HEAD[:9], HEAD, REFUSED], ids=[
    "nothing", "half a head", "a head", "a head that is answered 401"])
def test_a_connection_on_which_nothing_more_comes_is_ended(line, sent):
    line.comes(sent) if sent else None
    assert ends_in(line, DEADLINE)
    assert line.answers() == (sent == REFUSED)


@pytest.mark.parametrize("sent, answers", [
    (HEAD[:-20], 0), (HEAD + BODY[:-20], 0), (REFUSED + BODY[:-20], 1)],
    ids=["its head", "its body", "its body after a 401"])
def test_a_request_that_trickles_has_no_longer(line, sent, answers):
    """Whatever has come of it, and whatever it was answered meanwhile."""
    for place in range(9):
        part = len(sent) // 9 + 1
        line.comes(sent[place * part:(place + 1) * part])
        line.loop.pass_(1)
    assert line.answers() == answers
    assert ends_in(line, DEADLINE - 9)
    assert line.answers() == answers


def test_an_answer_takes_as_long_as_it_takes(line):
    line.loop.pass_(DEADLINE - A_MOMENT)
    line.comes(WHOLE)
    line.loop.pass_(DEADLINE * 1_000)
    assert not line.ended and line.answered == b""
    line.go.release()
    line.loop.settle()
    assert line.answered.endswith(b"done") and not line.ended


@pytest.mark.parametrize("more", [b"", WHOLE[:9], WHOLE[:-9]],
                         ids=["nothing", "half a head", "half a body"])
def test_the_next_request_has_its_time_from_the_end_of_the_answer(line, more):
    """Also where some of it came before that."""
    line.comes(WHOLE + more)
    line.loop.pass_(DEADLINE * 3)
    line.go.release()
    assert ends_in(line, DEADLINE)
    assert line.answers() == 1


def test_a_connection_lasts_for_as_long_as_its_requests_come(line):
    for number in range(1, 9):
        line.go.release()
        line.loop.pass_(DEADLINE - A_MOMENT)
        line.comes(WHOLE)
        assert line.answers() == number
    assert ends_in(line, DEADLINE)


def test_two_requests_that_come_together_are_both_answered(line):
    """However long either takes."""
    line.comes(WHOLE + WHOLE)
    for number in range(1, 3):
        line.loop.pass_(DEADLINE * 3)
        assert not line.ended
        line.go.release()
        line.loop.settle()
        assert line.answers() == number
    assert ends_in(line, DEADLINE)


@pytest.mark.parametrize("more", [b"", WHOLE[:9], WHOLE[:-9]],
                         ids=["nothing", "half a head", "half a body"])
def test_a_request_after_one_that_was_refused_early_has_its_own_time(
        line, more):
    """From when the body of that one, which is read by nobody, has come."""
    line.comes(REFUSED)
    line.loop.pass_(DEADLINE - 1)
    assert line.answers() == 1
    line.comes(BODY + more)
    assert ends_in(line, DEADLINE)


def test_a_connection_that_has_gone_leaves_no_deadline(line):
    line.comes(HEAD)
    line.close()
    line.loop.settle()
    closes = line.closes
    line.loop.pass_(DEADLINE * 2)
    assert line.closes == closes


# Over the network. On a machine that is slower than the deadline a request is
# ended on its way, so a test that needs one to come sends it again.

SHORT = 0.3


def connected(port):
    return closing(socket.create_connection(("127.0.0.1", port), PATIENCE))


def is_over(line, answered):
    """Whether a connection was ended. What came on it is added to what it
    was answered."""
    line.settimeout(0.02)
    try:
        answered += (came := line.recv(65536))
    except TimeoutError:
        return False
    except ConnectionResetError:
        return True
    return not came


def ended(line, more=b""):
    """What was answered on a connection until it was ended, though more goes
    on coming on it, a byte at a time."""
    answered, more = bytearray(), iter(more)

    def is_over_by_now():
        with suppress(BrokenPipeError, ConnectionResetError):
            line.send(bytes(itertools.islice(more, 1)))
        return is_over(line, answered)
    until(is_over_by_now)
    return bytes(answered)


ENDLESS = b"X: y\r\n" * 10_000


@pytest.mark.parametrize("key, come, more, statuses", [
    (None, b"", b"", {b""}), (AGENT_KEY, b"", ENDLESS, {b""}),
    (AGENT_KEY, b"\r\n", ENDLESS, {b""}),
    ("a1" * 32, b"\r\n", ENDLESS, {b"", b"401"})],
    ids=["nothing comes", "a head trickles", "a body trickles",
         "a body trickles after a 401"])
def test_a_request_that_does_not_come_is_ended(serve, key, come, more,
                                               statuses):
    port = serve(MadeUp(), deadline=SHORT).port
    with connected(port) as line:
        if key is not None:
            head, _ = as_sent(port, message("tools/list"), key, len(ENDLESS))
            line.sendall(head[:-2] + come)
        assert ended(line, more)[9:12] in statuses


def test_a_second_request_that_stops_half_way_is_ended(serve):
    port = serve(MadeUp(), deadline=SHORT).port
    whole = b"".join(as_sent(port, message("tools/list")))
    with connected(port) as line:
        line.sendall(whole + whole[:-9])
        assert ended(line).count(b"HTTP/1.1 ") <= 1


def test_an_answer_that_takes_longer_than_the_deadline_is_given(serve):
    begun, go_on = threading.Event(), threading.Event()

    def slowly(given):
        begun.set()
        assert go_on.wait(PATIENCE)
    tool = MadeUp(slowly)
    port = serve(tool, deadline=SHORT).port
    whole = b"".join(as_sent(port, message("tools/call", {
        "name": tool.name, "arguments": {tool.takes: 1}})))
    with contextlib.ExitStack() as opened:
        lines = []

        def has_begun():
            if not lines or is_over(lines[-1], bytearray()):
                lines.append(opened.enter_context(connected(port)))
                with suppress(BrokenPipeError, ConnectionResetError):
                    lines[-1].sendall(whole)
            return begun.is_set()
        until(has_begun)
        # It has passed since, for one that was taken after it.
        assert ended(opened.enter_context(connected(port))) == b""
        go_on.set()
        lines[-1].settimeout(PATIENCE)
        assert lines[-1].recv(65536).startswith(b"HTTP/1.1 200 ")


def test_silent_connections_keep_nobody_from_an_answer(service):
    """Though there are more of them than the process may have files, all of
    them there at once, and none of them ever goes by itself."""
    service.start(by=f"""if True:
        import resource
        from hudson import composition
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        composition.DEADLINE = {SHORT}
        composition.main(["serve"])
        """)

    def answered():
        with suppress(Exception):
            return service.agent.call(READ)
    with contextlib.ExitStack() as opened:
        service.process.send_signal(signal.SIGSTOP)
        silent = [opened.enter_context(connected(service.port))
                  for _ in range(90)]
        service.process.send_signal(signal.SIGCONT)
        # It has no file left for another.
        until(lambda: [line for line in service.lines("library")
                       if line.get("error") == "OSError"])
        assert until(answered)["revision"] == 0
        assert {ended(line) for line in silent} == {b""}
