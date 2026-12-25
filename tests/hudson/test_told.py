"""Nothing is told: a marked word of the page, of an argument, of a key, of a
request or of an error stands nowhere in standard error, nor in the folder as
it lies."""

import io
import json
import logging
import sys
import warnings

import pytest

from hudson.log import Log
from support import (
    EDIT,
    READ,
    Agent,
    headers,
    message,
    send,
)
from test_operations import MadeUp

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
