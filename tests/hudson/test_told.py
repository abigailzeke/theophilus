"""Nothing is told: a marked word of the page, of an argument, of a key, of a
request or of an error stands nowhere in standard error, nor in the folder as
it lies. And standard error is the log's alone, or a command's one line."""

import asyncio
import errno
import io
import json
import logging
import os
import socket
import sys
import threading
import warnings
from contextlib import closing

import pytest

from hudson.folder import Folder
from hudson.inbound import http
from hudson.log import Log
from support import (
    EDIT,
    PATIENCE,
    READ,
    Agent,
    Listening,
    headers,
    message,
    send,
    until,
)
from test_operations import MadeUp
from test_store import WRONG, moved

MARK = "xanthippe"


def test_nothing_of_the_page_an_argument_or_a_key_is_told(service):
    agent = service.start().agent
    port, key = service.port, service.key
    agent.call(EDIT, {"add": f"the page, {MARK}"}, call=f"toolu_{MARK}")
    agent.call(EDIT, {"whole": {"text": f"{MARK}!", "revision": 1}})
    assert MARK in agent.call(READ)["text"]
    for given in ({MARK: MARK}, {"add": f"\a{MARK}"}, {"edits": MARK},
                  {"edits": [{"old": f"no {MARK}", "new": MARK}]},
                  {"whole": {"text": MARK, "revision": 0}},
                  {"whole": {"text": MARK * 9_000, "revision": 2}}):
        for mode in ("auto", "legacy"):
            assert Agent(port, key, mode).result(EDIT, given).is_error
    for mode in ("auto", "legacy"):
        with pytest.raises(Exception):
            Agent(port, key, mode).result(MARK, {MARK: MARK})

    # Requests that the SDK and its HTTP server refuse, and may log.
    asked = message("tools/call", {"name": MARK, "arguments": {MARK: MARK}})
    body = json.dumps(asked).encode()
    right = headers(port, asked, key)
    for sent, body in [
            ([("Host", MARK), *right[1:]], body),
            ([*right, ("Origin", f"https://{MARK}")], body),
            ([*right, ("Mcp-Method", MARK)], body),
            ([right[0], ("Authorization", f"Bearer {MARK}"), *right[2:]],
             body),
            (right, f'{{"{MARK}'.encode()), (right, f'"{MARK}"'.encode()),
            (right, json.dumps({**asked, "method": MARK}).encode()),
            (right, json.dumps({**asked, "id": [MARK]}).encode()),
            (right[:4], json.dumps({
                "jsonrpc": "2.0", "method": f"notifications/{MARK}",
                "params": {"x": MARK}}).encode()),
            (right[:4], json.dumps({
                "jsonrpc": "2.0", "method": "notifications/progress",
                "params": {"progressToken": [MARK]}}).encode())]:
        send(port, sent, body)
        send(port, sent, body, path=f"/{MARK}")

    # The files, while it runs, and what it wrote once it has ended.
    def held():
        return {each.name: each.read_bytes()
                for each in service.folder.rglob("*") if each.is_file()}
    lies = held()
    assert service.end() == 0
    for name, written in [*lies.items(), *held().items(),
                          ("standard error", b"".join(service.written))]:
        assert MARK.encode() not in written, name
        if not name.endswith(".key"):
            assert key.encode() not in written, name
            assert service.store_key.encode() not in written, name
    # It was told of all the same, in lines alone.
    assert {each["ended"] for each in service.lines("operation")} == \
        {"done", "refused"}
    refused = [each["place"] for each in service.lines("library")]
    assert any("transport_security" in place for place in refused)


def test_nothing_of_a_panel_of_its_day_or_of_the_hosts_key_is_told(service):
    """Read, refused or not there, and while the store cannot be used. The
    day is long past, so that no line of the log is of it."""
    day, plan = "2003-07-19", "planner"
    host, key = service.start().host, service.host_key
    service.agent.call("save_to_collection", {"collection": plan, "fields": {
        "title": f"see {MARK}", "when": day, "note": MARK}})
    [block] = host.read(plan, day)
    assert MARK in json.dumps(block)
    address = f"hudson://panels/{plan}"
    with Listening(host, plan, f"{plan}?day={day}", MARK) as listening:
        service.agent.call("save_to_collection", {
            "collection": plan, "number": 1, "fields": {"note": MARK * 2}})
        until(lambda: listening.heard)

    def refuses(uri):
        with pytest.raises(Exception) as told:
            host.ask(lambda client: client.read_resource(uri))
        assert MARK not in str(told.value) and day not in str(told.value)
    for uri in (f"{address}?day={MARK}", f"{address}?day={day}T09:00Z",
                address, f"hudson://panels/{MARK}?day={day}",
                f"https://{MARK}/{day}"):
        refuses(uri)
    with moved(service.store):
        # A write finds that the file has gone, which an open one is read past.
        with pytest.raises(Exception, match="its file is missing"):
            service.agent.call(EDIT, {"add": "x"})
        refuses(f"{address}?day={day}")
    assert host.read(plan, day) == [block]
    assert service.end() == 0
    written = b"".join(service.written)
    for word in MARK, day, key:
        assert word.encode() not in written
    assert [each["ended"] for each in service.lines("panel")] == [
        *["refused"] * 3, "unavailable"]
    assert [path.name for path in service.folder.rglob("*")
            if path.is_file() and key.encode() in path.read_bytes()] == [
        "host.key"]


# Runs a command with SQLCipher's own log on standard error, where it is on
# Linux by itself, and on a Mac only when it is asked for.
AS_ON_LINUX = """if True:
    import sys
    from sqlcipher3 import dbapi2
    dbapi2.connect(":memory:").execute("PRAGMA cipher_log = stderr")
    from hudson.composition import main
    sys.exit(main(sys.argv[1:]))"""


@pytest.mark.parametrize("wrong", [
    "the key is another", "the file is noise",
    "the file's first page is damaged"])
def test_the_database_writes_nothing_beside_the_log(service, tmp_path, wrong):
    service.start().agent.call(EDIT, {"add": "x" * 20_000})
    assert service.end() == 0
    folder, copy = Folder(service.folder), tmp_path / "copy.db"
    with WRONG[wrong][1](folder):
        service.start(opened="store_unavailable", by=AS_ON_LINUX)
        with pytest.raises(Exception, match="cannot use its store"):
            service.agent.call(READ)
        # Which has the service open the store again beside its answer.
        assert service.run("check", by=AS_ON_LINUX).returncode == 3
        assert service.end() == 0
        copy.write_bytes(folder.store.read_bytes())
        restored = service.run("restore", copy, by=AS_ON_LINUX)
    assert [line["kind"] for line in service.lines()] == [
        "started", "store_unavailable", "operation", "stopped"]
    assert restored.returncode == 1 and restored.stderr.count(b"\n") == 1


@pytest.fixture
def told(capfd):
    """What the service's own log writes, with the libraries' taken too."""
    root = logging.getLogger()
    was, level = list(root.handlers), root.level
    log, written = Log(), []

    def lines():
        written.extend(capfd.readouterr().err.splitlines())
        return [json.loads(line) for line in written]
    log.take_the_libraries()
    yield log, lines
    logging.captureWarnings(False)
    root.handlers[:] = was
    root.setLevel(level)


@pytest.mark.parametrize("era", ["auto", "legacy"])
def test_nothing_of_an_error_is_told(serve, told, era):
    """But its class, and the place that raised it."""
    def fail(given):
        raise LookupError(f"no {MARK} in {given}")
    log, lines = told
    tool = MadeUp(fail)
    with pytest.raises(Exception) as raised:
        Agent(serve(tool).port, mode=era).result(tool.name, {tool.takes: 1})
    assert MARK not in str(raised.value)
    [line] = [each for each in lines() if each["kind"] == "library"]
    assert MARK not in json.dumps(lines())
    assert line["facts"]["level"] == "error"
    assert line["facts"]["error"] == "LookupError"
    assert line["facts"]["raised"].startswith("test_told:")
    assert line["facts"]["place"].startswith("mcp.")


def test_what_a_library_logs_is_told_without_its_words(told):
    log, lines = told
    logger = logging.getLogger("a.library")
    logger.info(MARK)
    logger.warning("a %s", MARK)
    warnings.warn(MARK, stacklevel=1)
    assert [each["facts"]["level"] for each in lines()] == ["warning"] * 2
    assert lines()[0]["facts"]["place"].startswith("a.library:")
    assert MARK not in json.dumps(lines())


class NoFileLeft(socket.socket):
    """A listening socket of a process that has no file left while a test
    says so. Whoever connects then is not taken, and waits to be, as on
    Linux, where whoever listens tries it over and over."""

    full = threading.Event()
    tries = 0

    def accept(self):
        if self.full.is_set():
            type(self).tries += 1
            raise OSError(errno.EMFILE, os.strerror(errno.EMFILE))
        return super().accept()


@pytest.fixture
def no_file_left(monkeypatch):
    monkeypatch.setattr(NoFileLeft, "full", threading.Event())
    monkeypatch.setattr(NoFileLeft, "tries", 0)

    def listening(address, family):
        listening = NoFileLeft(family)
        listening.bind(address)
        listening.listen()
        return listening
    monkeypatch.setattr(http.socket, "create_server", listening)
    return NoFileLeft


def test_that_no_connection_can_be_taken_is_told_once_for_as_long_as_it_is_so(
        serve, told, no_file_left):
    """However often it is tried, and again once one could be taken since."""
    _, lines = told
    tool = MadeUp()
    port = serve(tool).port
    for times in range(1, 4):
        no_file_left.full.set()
        tried = no_file_left.tries
        with socket.create_connection(("127.0.0.1", port)):
            until(lambda: no_file_left.tries > tried + 1_000)
            no_file_left.full.clear()
            Agent(port).operations()
        refused = [each["facts"] for each in lines()]
        assert len(refused) == times
        assert refused[-1]["error"] == "OSError"
        assert refused[-1]["place"].startswith("asyncio:")


def test_whatever_else_asyncio_meets_is_told_each_time(told):
    _, lines = told
    with closing(asyncio.new_event_loop()) as loop:
        loop.set_exception_handler(
            http.Endpoint({}, "127.0.0.1", 0, PATIENCE)._met)
        for _ in range(2):
            loop.call_exception_handler({"message": MARK,
                                         "exception": LookupError(MARK)})
    assert [each["facts"]["error"] for each in lines()] == ["LookupError"] * 2
    assert MARK not in json.dumps(lines())


def test_a_log_that_cannot_be_written_stops_nothing(monkeypatch):
    closed = io.StringIO()
    closed.close()
    monkeypatch.setattr(sys, "stderr", closed)
    Log().add("a kind", fact=1)


def test_a_line_is_one_line_whatever_it_holds(told):
    log, lines = told
    log.add("a kind", fact="one\ntwo\u2028\ud83e")
    [line] = lines()
    assert line["facts"] == {"fact": "one\ntwo\u2028\ud83e"}
