"""The log's two routes, over real HTTP, with the log in its file behind
them: the page the App builds to (docs/theophilus.md, 8.2). Each parameter
refused and named; paging back with the filters kept; new entries after an
ID, with and without a gap; one message's entries, oldest first, and
complete false past a thousand; an ID percent-encoded; 405, 404 and 503;
and the reads themselves never logged."""

import json
import socket
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import pytest

from fakes import FakeMemory, FakeProvider
from log_support import eventually
from test_api_server import REPLY, World
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.ports.log import Entry

ZONE = timezone(timedelta(hours=8))
NOW = datetime(2026, 12, 11, 14, 13, 5, 123000, tzinfo=ZONE)

MEMBERS = {"id", "time", "level", "component", "name", "message_id",
           "session", "task", "duration_ms", "outcome", "repeated",
           "last_time", "fields"}


@pytest.fixture
def served(tmp_path):
    log = SqliteLog(tmp_path / "log.db", warn=lambda line: None)
    world = World(FakeProvider([REPLY] * 4), memory=FakeMemory(), log=log)
    world.log = log
    yield world
    world.server.stop()
    log.close(2)


def put(log, *entries):
    """Records entries, and waits on the writer until each is written."""
    for each in entries:
        log.record(each)
    assert log.idle(5)


def entry(component="agent", name="tool_called", level="info", at=NOW,
          message_id=None, **fields):
    return Entry(at, component, name, level, message_id=message_id,
                 fields=fields)


def get(world, path):
    status, headers, data = world.request("GET", path)
    return status, data


def kept(world):
    with world.log._reading() as db:
        return db.execute("SELECT count(*), sum(repeated) "
                          "FROM entries").fetchone()


# What a read gives.


def test_a_read_gives_the_newest_first_with_every_member(served):
    put(served.log, entry(message_id="m-1", tool="Bash",
                          command="git status", call="toolu_01"),
        entry("api_server", "request", "warning", status=404))
    status, data = get(served, "/api/log?level=warning")
    assert status == 200
    assert set(data) == {"entries", "before", "dropped", "oldest_time"}
    assert data["before"] is None and data["dropped"] == 0
    [warning] = data["entries"]
    assert set(warning) == MEMBERS
    assert (warning["component"], warning["name"], warning["level"],
            warning["fields"]) == ("api_server", "request", "warning",
                                   {"status": 404})
    status, data = get(served, "/api/log")
    names = [(each["component"], each["name"]) for each in data["entries"]]
    assert names[:2] == [("api_server", "request"), ("agent", "tool_called")]
    called = data["entries"][1]
    assert called["fields"] == {"tool": "Bash", "command": "git status",
                                "call": "toolu_01"}
    assert called["message_id"] == "m-1" and called["task"] is None
    assert datetime.fromisoformat(called["time"]) == NOW
    assert called["time"].count(".") == 1 and len(
        called["time"].split(".")[1]) == len("123+08:00")
    assert data["oldest_time"] is not None


def test_head_is_answered_as_get_with_no_body(served):
    with socket.create_connection(served.server.address, timeout=5) as sock:
        sock.sendall(b"HEAD /api/log HTTP/1.0\r\nHost: 127.0.0.1:%d\r\n\r\n"
                     % served.server.address[1])
        received = b""
        while chunk := sock.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    assert head.startswith(b"HTTP/1.0 200") and body == b""
    assert b"Cache-Control: no-store" in head


@pytest.mark.parametrize("query, named", [
    ("level=loud", "level"), ("level=info&level=debug", "level"),
    ("component=someone", "component"), ("before=x", "before"),
    ("before=0", "before"), ("after=-1", "after"), ("limit=0", "limit"),
    ("limit=201", "limit"), ("limit=1&limit=2", "limit"),
    ("colour=red", "level, component, before, after and limit"),
    ("colour=red", "'colour' is no parameter"),
    ("level=%ff", "query"),
])
def test_each_parameter_refused_is_400_and_named(served, query, named):
    status, data = get(served, f"/api/log?{query}")
    assert status == 400 and data["error"] == "bad_request"
    assert named in data["message"]


def test_paging_back_keeps_the_filters_until_nothing_older_is_kept(served):
    put(served.log, *[entry(turns=number) if number % 2 else
                      entry("api_server", "request", turns=number)
                      for number in range(25)])
    seen, before = [], None
    while True:
        query = "component=agent&limit=5" + \
            (f"&before={before}" if before else "")
        status, data = get(served, f"/api/log?{query}")
        assert status == 200
        seen += [each["fields"]["turns"] for each in data["entries"]]
        assert {each["component"] for each in data["entries"]} <= {"agent"}
        before = data["before"]
        if before is None:
            break
    assert seen == list(range(23, 0, -2))


def test_newer_entries_after_an_id_with_and_without_a_gap(served):
    put(served.log, entry(turns=1))
    newest = get(served, "/api/log?component=agent")[1]["entries"][0]["id"]
    put(served.log, entry(turns=2), entry(turns=3))
    status, data = get(served, f"/api/log?component=agent&after={newest}")
    assert [each["fields"]["turns"] for each in data["entries"]] == [3, 2]
    assert data["before"] is None
    put(served.log, *[entry(turns=number) for number in range(4, 10)])
    status, data = get(served,
                       f"/api/log?component=agent&after={newest}&limit=3")
    assert [each["fields"]["turns"] for each in data["entries"]] == [9, 8, 7]
    assert data["before"] is not None


def test_a_folded_row_gives_how_many_and_until_when(served):
    poll = dict(method="GET", route="/api/permissions", status=200)
    put(served.log, *[entry("api_server", "request", "debug",
                            at=NOW + timedelta(seconds=3 * number), **poll)
                      for number in range(4)])
    data = get(served, "/api/log?level=debug&component=api_server")[1]
    [folded] = [each for each in data["entries"]
                if each["fields"].get("route") == "/api/permissions"]
    assert folded["repeated"] == 4
    assert datetime.fromisoformat(folded["last_time"]) == \
        NOW + timedelta(seconds=9)


# One message.


def test_one_messages_entries_come_oldest_first(served):
    put(served.log, entry(message_id="m-1", turns=1),
        entry(message_id="m-2", turns=2), entry(message_id="m-1", turns=3))
    status, data = get(served, "/api/log/messages/m-1")
    assert status == 200 and set(data) == {"id", "entries", "complete"}
    assert data["id"] == "m-1" and data["complete"] is True
    assert [each["fields"]["turns"] for each in data["entries"]] == [1, 3]


def test_more_than_a_thousand_gives_the_newest_and_is_not_complete(served):
    put(served.log, *[entry(message_id="m-big", turns=number)
                      for number in range(1005)])
    status, data = get(served, "/api/log/messages/m-big")
    assert len(data["entries"]) == 1000 and data["complete"] is False
    assert [data["entries"][0]["fields"]["turns"],
            data["entries"][-1]["fields"]["turns"]] == [5, 1004]
    put(served.log, *[entry(message_id="m-whole", turns=number)
                      for number in range(1000)])
    status, data = get(served, "/api/log/messages/m-whole")
    assert len(data["entries"]) == 1000 and data["complete"] is True


def test_an_id_is_percent_decoded_as_utf_8(served):
    odd = "9f2c/é ?#%‮"
    put(served.log, entry(message_id=odd, turns=1))
    status, data = get(served, f"/api/log/messages/{quote(odd, safe='')}")
    assert status == 200 and data["id"] == odd
    assert [each["fields"]["turns"] for each in data["entries"]] == [1]


@pytest.mark.parametrize("ident", ["", "%ff", "%00", quote("m" * 201)],
                         ids=["empty", "not utf-8", "nul", "too long"])
def test_an_id_no_message_can_have_is_400(served, ident):
    status, data = get(served, f"/api/log/messages/{ident}")
    assert (status, data["error"]) == (400, "bad_request")


# Refusals.


@pytest.mark.parametrize("path", ["/api/log", "/api/log/messages/m-1"])
def test_a_method_but_get_and_head_is_405_with_allow(served, path):
    status, headers, data = served.request("POST", path, {})
    assert (status, data["error"]) == (405, "method_not_allowed")
    assert headers["Allow"] == "GET, HEAD"


@pytest.mark.parametrize("path", ["/api/log/", "/api/log/nothing",
                                  "/api/log/messages/m-1/more"])
def test_any_other_path_under_the_log_is_404(served, path):
    status, data = get(served, path)
    assert (status, data["error"]) == (404, "not_found")


def test_a_log_that_cannot_be_read_is_503(tmp_path):
    (tmp_path / "a file").write_text("not a folder")
    log = SqliteLog(tmp_path / "a file" / "log.db", warn=lambda line: None)
    world = World(FakeProvider([REPLY]), log=log)
    try:
        for path in ("/api/log", "/api/log/messages/m-1"):
            assert get(world, path) == (503, {
                "error": "log_unavailable",
                "message": "The log cannot be read now."})
        assert world.send("Good morning.")[0] == 200
    finally:
        world.server.stop()
        log.close(1)
    assert log.dropped() >= 1


# The reads are not logged.


def test_the_logs_own_reads_are_never_logged(served):
    put(served.log, entry(message_id="m-1"))
    before = kept(served)
    for path in ("/api/log", "/api/log?level=debug", "/api/log?level=x",
                 "/api/log/messages/m-1", "/api/log/messages/%ff",
                 "/api/log/nothing"):
        get(served, path)
    served.request("POST", "/api/log", {})
    # A wait on the server's threads, which would record after answering:
    # the writer is waited on, and nothing came to it.
    time.sleep(0.3)
    assert served.log.idle(5)
    assert kept(served) == before
    served.request("GET", "/api/names")
    assert eventually(lambda: kept(served) != before)


def test_a_logged_string_reaches_the_app_as_json_text(served):
    hostile = '<img src=x onerror=alert(1)>‮\n'
    put(served.log, entry(tool=f"mcp__{hostile.strip()}"[:200],
                          command=f"echo {hostile}"))
    status, headers, raw = served.request("GET", "/api/log?component=agent")
    assert headers["Content-Type"] == "application/json"
    [given] = raw["entries"]
    assert given["fields"]["command"] == f"echo {hostile}"
    body = json.dumps(raw)
    assert "\\u202e" in body


def test_a_messages_id_is_kept_and_found_with_no_mark_of_its_own(served):
    given = "mhidden-1"
    assert served.send("Good morning.", given)[0] == 200
    kept = "m�hidden�-1"
    assert eventually(lambda: served.log.read_message(kept))
    status, data = get(served, f"/api/log/messages/{quote(given, safe='')}")
    assert status == 200 and data["id"] == kept
    assert [each["message_id"] for each in data["entries"]] == [kept]
    raw = json.dumps(get(served, "/api/log")[1])
    assert "\\ue000" not in raw and "\\ue001" not in raw
