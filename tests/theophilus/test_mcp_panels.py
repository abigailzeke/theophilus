"""The Panel server port's adapter, over the MCP SDK's client, against a
made-up module that is a server of the SDK's own: what a panel of it holds of
a day, and by which word it says why that could not be read; and how it
follows the module, over a stream that is held open: what it tells of a
change, of a stream that ends, breaks or falls silent, and of a panel that
could not be read and then can, each by how often it says that something has
changed; and how often it asks for a panel that several ask for at once. Every
pace is the test's own, and how long a read has, and how long one took, is by
a clock of the test's."""

import asyncio
import contextlib
import gc
import gzip
import http.server
import json
import selectors
import socket
import threading
import time
from dataclasses import replace
from datetime import date
from functools import partial
from types import SimpleNamespace

import pytest
from mcp.shared.exceptions import MCPError
from mcp_types import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    BlobResourceContents,
    TextResourceContents,
)

from module_support import (
    PANEL,
    PATIENCE,
    STORE,
    MadeUp,
    Shown,
    eventually,
    offered,
    store_lost,
)
from test_mcp_modules import KEY, SHORT, answering, silent  # noqa: F401
from theophilus.adapters.outbound import mcp_modules
from theophilus.adapters.outbound.mcp_modules import (
    MOST_ANSWER,
    McpModule,
    McpPanels,
)
from theophilus.module_list import Module
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    ModuleUnavailable,
)
from theophilus.ports.panel_server import (
    FAILED,
    MOST_PANELS,
    MOST_URI,
    REASONS,
    STORE_UNAVAILABLE,
    Held,
    Offered,
    PanelServer,
    PanelsUnavailable,
)
from theophilus.ports.secret_store import ClientKey, ClientKeyUnavailable

DAY, NEXT = date(2027, 4, 15), date(2027, 4, 16)

# A pace that no test waits for, and one that every test can.
NEVER, AT_ONCE = (PATIENCE * 10,), (0.01,)

# What a read comes to of a module that cannot use what it keeps.
FULL = "Its disk is full. Make room."
CANNOT = mcp_modules._Missed(STORE_UNAVAILABLE, FULL)


@pytest.fixture
def made(tmp_path):
    """A module with two panels."""
    module = MadeUp(tmp_path, panels=2).start()
    yield module
    module.stop()


class Told:
    """What an adapter told: how often that something has changed, how many
    panels were listed at each time that they were, how many are taken at each
    at which there were more, and why each stream that was open broke."""

    def __init__(self):
        self.changed, self.listed, self.broke = 0, [], []
        self.cut = []
        self.threads = set()

    def change(self):
        self.changed += 1
        self.threads.add(threading.current_thread().name)


@pytest.fixture
def exactly():
    """Gives a module that answers with a result, in as many bytes as a test
    says."""
    servers = []

    def make(size, result):
        class Exact(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                asked = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])))
                body = json.dumps({"jsonrpc": "2.0", "id": asked["id"],
                                   "result": result}).encode().ljust(size)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(body)

            def log_message(self, *given):
                pass
        servers.append(http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                       Exact))
        threading.Thread(target=servers[-1].serve_forever, args=(0.01,),
                         daemon=True).start()
        return Module("exactly", "Exactly", "http://127.0.0.1:"
                      f"{servers[-1].server_address[1]}/mcp", "/nowhere")
    yield make
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def flowing():
    """Gives a module that answers with a beginning, a piece as often as it is
    taken, up to 64 MiB of it, and an end, and what it was asked and sent."""
    servers = []

    def make(kind, before, piece, after, **headers):
        sent = SimpleNamespace(asked=[], bytes=0, ended=False)

        class Flow(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                sent.asked.append(self.headers)
                asked = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200)
                self.send_header("Content-Type", kind)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                pieces = 1 if headers else 1024
                try:
                    self.wfile.write(before.replace(
                        b'"ID"', json.dumps(asked["id"]).encode()))
                    for _ in range(pieces):
                        self.wfile.write(piece)
                        sent.bytes += len(piece)
                    self.wfile.write(after)
                except OSError:
                    pass
                sent.ended = True
                self.close_connection = True

            def log_message(self, *given):
                pass
        servers.append(http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                       Flow))
        threading.Thread(target=servers[-1].serve_forever, args=(0.01,),
                         daemon=True).start()
        return Module("flowing", "Flowing", "http://127.0.0.1:"
                      f"{servers[-1].server_address[1]}/mcp",
                      "/nowhere"), sent
    yield make
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.fixture
def adapter():
    """Makes adapters, each with what it told, and ends each after the
    test."""
    adapters = []

    def make(module, key=lambda: ClientKey(KEY), within=PATIENCE,
             again=NEVER):
        told = Told()
        server = McpPanels(
            module, key, within, again, told.change,
            listed=lambda: told.listed.append(len(server.panels())),
            cut=told.cut.append, broke=told.broke.append)
        server.told = told
        adapters.append(server)
        return server
    yield make
    for each in adapters:
        each.close()


def host(made):
    """What reads the host's key to a made-up module, as its file is."""
    return lambda: ClientKey(made.host_key_file.read_text())


def unread(asked, *given):
    """Why panels, or what one holds, could not be read. What was raised
    holds nothing but the word, beside the module's own sentence."""
    with pytest.raises(PanelsUnavailable) as error:
        asked(*given)
    assert str(error.value) == error.value.reason
    assert error.value.reason in REASONS
    assert error.value.__cause__ is None
    assert error.value.__context__ is None or error.value.__suppress_context__
    assert KEY not in repr(error.value)
    return error.value.module, error.value.reason, error.value.why


def came_to(read):
    """Why a panel could not be read, or None, and how long that took."""
    try:
        return None, read().took
    except PanelsUnavailable as error:
        return error.reason, error.took


# What a panel holds of a day.


def test_a_day_is_read_by_the_panels_own_template_in_one_request(
        made, adapter):
    first, other = made.panels
    server = adapter(made.module, host(made))
    assert isinstance(server, PanelServer)
    blocks = first.holds(DAY, "High tide", {
        "title": "Low tide", "time": "2027-04-15T08:00+02:00", "done": True})
    other.holds(DAY, "Paint the hull")
    assert server.read(offered(first), DAY)() == Held(tuple(blocks))
    assert made.asked_by_host == ["resources/read"]
    # A day with nothing holds no block.
    assert server.read(offered(first), NEXT)() == Held(())
    # Nothing was told of it, and the agent's key was not used.
    assert (server.told.changed, made.asked) == (0, [])


def test_the_hosts_key_is_asked_for_at_each_read(made, adapter):
    panel = offered(made.panels[0])
    server = adapter(made.module, host(made))
    assert server.read(panel, DAY)() == Held(())
    made.new_host_key()
    assert server.read(panel, DAY)() == Held(())


def test_a_key_that_the_module_refuses_is_refused(made, adapter):
    server = adapter(made.module, lambda: ClientKey(KEY))
    assert unread(server.read(offered(made.panels[0]), DAY)) == (
        made.id, KEY_REFUSED, None)


@pytest.mark.parametrize("reason", [KEY_MISSING, KEY_REFUSED])
def test_a_key_that_cannot_be_read_is_told_and_the_module_is_not_asked(
        made, adapter, reason):
    def key():
        raise ClientKeyUnavailable("where it lies", reason=reason)
    server = adapter(made.module, key)
    read = server.read(offered(made.panels[0]), DAY)
    assert unread(read) == (made.id, reason, None)
    assert made.asked_by_host == []
    # So there is no time that it took.
    assert came_to(read) == (reason, None)


def test_a_module_that_is_stopped_does_not_answer_until_it_is_started_again(
        made, adapter):
    panel = offered(made.panels[0])
    server = adapter(made.module, host(made))
    made.stop()
    assert unread(server.read(panel, DAY)) == (made.id, NO_ANSWER, None)
    made.start()
    assert server.read(panel, DAY)() == Held(())


def test_a_module_that_says_nothing_is_missed_by_its_time(
        silent, adapter, caplog):  # noqa: F811
    server = adapter(silent, within=SHORT)
    for _ in range(3):
        assert unread(server.read(offered(Shown()), DAY)) == (
            "silent", NO_ANSWER, None)
    server.close()
    gc.collect()
    assert caplog.records == []


def test_an_answer_that_is_later_than_its_time_is_none(made, adapter):
    late, other = made.panels
    late.late = True
    server = adapter(made.module, host(made), within=SHORT)
    assert unread(server.read(offered(late), DAY)) == (
        made.id, NO_ANSWER, None)
    # What is left of it is given up, and holds no connection.
    assert eventually(lambda: late.let_go) == 1
    assert adapter(made.module, host(made)).read(
        offered(other), DAY)() == Held(())


def test_several_are_asked_for_side_by_side(tmp_path, adapter):
    """Each answers only once all of them are asked for."""
    made = MadeUp(tmp_path, panels=5)
    asked, all_are = [], threading.Event()

    def together(panel, read):
        async def reading(uri):
            asked.append(panel.id)
            if len(asked) == 5:
                all_are.set()
            while not all_are.is_set():
                await asyncio.sleep(0.001)
            return await read(uri)
        return reading
    for panel in made.panels:
        panel.holds(DAY, panel.title)
        panel.read = together(panel, panel.read)
    made.start()
    try:
        server = adapter(made.module, host(made))
        reads = [server.read(offered(panel), DAY) for panel in made.panels]
        assert [read() for read in reads] == [
            Held(tuple(panel.of(DAY))) for panel in made.panels]
    finally:
        made.stop()


def test_one_that_hangs_costs_those_beside_it_nothing(tmp_path, adapter):
    made = MadeUp(tmp_path, panels=3).start()
    try:
        made.panels[0].late = True
        # A read has longer here than the module takes to answer the late one
        # after all, so that whoever waited for that would find it answered.
        server = adapter(made.module, host(made), within=PATIENCE * 10)
        hangs, *others = [server.read(offered(panel), DAY)
                          for panel in made.panels]
        assert [read() for read in others] == [Held(()), Held(())]
        # It is under way still, and nobody here waits for it.
        assert made.panels[0].let_go == 0
        server.close()
        assert unread(hangs) == (made.id, NO_ANSWER, None)
    finally:
        made.stop()


def test_a_store_that_cannot_be_used_is_told_with_the_modules_own_sentence(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost("Its disk is full. Make room.", "disk_full")
    server = adapter(made.module, host(made))
    assert unread(server.read(offered(panel), DAY)) == (
        made.id, STORE_UNAVAILABLE, "Its disk is full. Make room.")


def test_the_sentence_is_given_on_as_it_came_and_is_held_to_a_line_elsewhere(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost("Its disk is full.\nMake room.")
    server = adapter(made.module, host(made))
    assert unread(server.read(offered(panel), DAY)) == (
        made.id, STORE_UNAVAILABLE, "Its disk is full.\nMake room.")


@pytest.mark.parametrize("fails", [
    MCPError(INTERNAL_ERROR, "It failed."),
    MCPError(INTERNAL_ERROR, "It failed.", ""),
    MCPError(INTERNAL_ERROR, "It failed.", "key_missing"),
    MCPError(INTERNAL_ERROR, "It failed.", {"store": "key_missing"}),
    MCPError(INTERNAL_ERROR, "It failed.", {STORE: 3}),
    MCPError(INTERNAL_ERROR, "It failed.", {STORE: ""}),
    MCPError(INVALID_PARAMS, "There is no such day."),
    MCPError(INVALID_PARAMS, "It failed.", {STORE: "key_missing"}),
    MCPError(-31999, "It failed."), ValueError("a fault of the code")],
    ids=repr)
def test_any_other_error_of_the_modules_is_a_fault_of_its_own(
        made, adapter, fails):
    """What an error has beside its message is the SDK's own but for the one
    word, and is no reason."""
    panel = made.panels[0]
    panel.fails = fails
    server = adapter(made.module, host(made))
    assert unread(server.read(offered(panel), DAY)) == (
        made.id, FAILED, None)


def text(held):
    return TextResourceContents(uri="made:up", text=held)


@pytest.mark.parametrize("answers", [
    BlobResourceContents(uri="made:up", blob="AAAA"), text(""), text("{"),
    text("[]"), text("3"), text("{}"), text('{"blocks": null}'),
    text('{"blocks": {}}'), text('{"block": []}'), text("[" * 100_000)],
    ids=lambda answers: repr(answers)[-40:])
def test_an_answer_that_is_no_json_of_the_form_is_not_understood(
        made, adapter, answers):
    panel = made.panels[0]
    panel.answers = answers
    server = adapter(made.module, host(made))
    assert unread(server.read(offered(panel), DAY)) == (
        made.id, NOT_UNDERSTOOD, None)


@pytest.mark.parametrize("day", [None, 3, "{", "made:up{+day,day}"], ids=repr)
def test_a_template_that_no_day_fills_is_not_understood(made, adapter, day):
    panel = made.panels[0]
    panel.says["day"] = day
    server = adapter(made.module, host(made))
    assert unread(server.read(offered(panel), DAY)) == (
        made.id, NOT_UNDERSTOOD, None)


@pytest.mark.parametrize("status, kind, body", [
    (200, "text/html", b"<p>KEY</p>"), (200, "application/json", b"{}"),
    (200, "application/json", b'{"KEY"'), (500, "text/plain", b"KEY"),
    (404, "text/plain", b"KEY"),
    (404, "application/json", json.dumps(
        {"jsonrpc": "2.0", "id": "ID", "error": {
            "code": -32601, "message": "KEY"}}).encode()),
    (200, "application/json", json.dumps(
        {"jsonrpc": "2.0", "id": "ID", "result": {"KEY": 1}}).encode())],
    ids=["a page", "an object", "a cut object", "an error", "nothing there",
         "no such method", "a result of nothing known"])
def test_what_is_no_answer_of_a_module_is_not_understood_and_not_told(
        answering, adapter, caplog, status, kind, body):  # noqa: F811
    """What was answered, which here holds the key, stands in no error and in
    no log."""
    server = adapter(answering(status, kind, body))
    assert unread(server.read(offered(Shown()), DAY)) == (
        "other", NOT_UNDERSTOOD, None)
    assert caplog.records == []


def test_the_key_goes_to_the_module_and_to_no_proxy_of_the_environments(
        made, adapter, monkeypatch, silent):  # noqa: F811
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, silent.address)
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    assert adapter(made.module, host(made)).read(
        offered(made.panels[0]), DAY)() == Held(())


@pytest.mark.parametrize("kind, before, after", [
    ("application/json", b'{"jsonrpc": "2.0", "id": "ID", "result": "', b'"}'),
    ("text/event-stream", b"data: ", b"\n\n")])
def test_an_answer_of_more_than_its_most_is_not_understood_and_not_read_whole(
        flowing, adapter, kind, before, after):
    """It is let go of once it has passed what is taken, however much of it
    there is to come."""
    module, sent = flowing(kind, before, b"x" * 65536, after)
    assert unread(adapter(module).read(offered(Shown()), DAY)) == (
        "flowing", NOT_UNDERSTOOD, None)
    # What the system holds of it on the way is beside that.
    assert eventually(lambda: sent.ended)
    assert MOST_ANSWER < sent.bytes < 16 * MOST_ANSWER


def test_an_answer_that_is_within_its_most_is_read(made, adapter):
    panel = made.panels[0]
    panel.answers = text(json.dumps({"blocks": ["x" * (MOST_ANSWER // 2)]}))
    assert adapter(made.module, host(made)).read(
        offered(panel), DAY)() == Held(("x" * (MOST_ANSWER // 2),))


@pytest.mark.parametrize("more", [0, 1])
def test_an_answer_of_its_most_is_read_and_one_byte_more_is_not(
        exactly, adapter, more):
    module = exactly(MOST_ANSWER + more, {
        "contents": [{"uri": "made:up", "text": '{"blocks": ["Tide"]}'}],
        "resultType": "complete", "ttlMs": 0, "cacheScope": "private"})
    read = adapter(module).read(offered(Shown()), DAY)
    if more:
        assert unread(read) == ("exactly", NOT_UNDERSTOOD, None)
    else:
        assert read() == Held(("Tide",))


def test_nor_is_one_to_a_look_of_the_agents(flowing):
    module, sent = flowing("application/json", b"[", b" " * 65536, b"]")
    looks = McpModule(module, lambda: ClientKey(KEY), PATIENCE)
    with pytest.raises(ModuleUnavailable) as error:
        looks.reached()
    looks.close()
    assert error.value.reason == NOT_UNDERSTOOD
    assert sent.bytes < 16 * MOST_ANSWER


def test_an_answer_that_is_packed_is_not_unpacked(flowing, adapter):
    """Since a little of one can hold any size, and none was asked for."""
    module, sent = flowing("application/json", b"", gzip.compress(
        json.dumps({"jsonrpc": "2.0", "id": "listen-1", "result": {
            "contents": [], "resultType": "complete"}}).encode()), b"",
        **{"Content-Encoding": "gzip"})
    assert unread(adapter(module).read(offered(Shown()), DAY)) == (
        "flowing", NOT_UNDERSTOOD, None)
    assert sent.asked[0]["Accept-Encoding"] == "identity"


# How long a read took, by a clock that no machine is slow by.


class Leaps(selectors.DefaultSelector):
    """What an event loop waits in, and its clock with it: while anything is
    to be done that stands still, and once nothing is, it is at whatever comes
    next at once."""
    now = 0.0

    def select(self, timeout=None):
        ready = super().select(timeout and 0)
        if not ready:
            self.now += timeout or 0
        return ready


class ByItsClock(asyncio.SelectorEventLoop):
    """An event loop on which each wait is as long as it was to be, and takes
    none of the machine's time."""

    def __init__(self):
        self._leaps = Leaps()
        super().__init__(self._leaps)

    def time(self):
        return self._leaps.now


@pytest.fixture
def timed(adapter, monkeypatch):
    """Gives, of an adapter by whose clock a read has two seconds, a read of
    each of as many panels as it is called with, all begun together: each
    panel is answered after how many seconds, and with what."""
    monkeypatch.setattr(asyncio, "run",
                        partial(asyncio.run, loop_factory=ByItsClock))
    server = adapter(Module("timed", "Timed", "http://127.0.0.1:1/mcp",
                            "/nowhere"), within=2)

    def reads(*answers):
        panels = [offered(Shown()) for _ in answers]
        by_uri = dict(zip((panel.uri for panel in panels), answers))

        async def asked(connection, panel, day):
            after, found = by_uri[panel.uri]
            await asyncio.sleep(after)
            return found
        monkeypatch.setattr(server._reads, "_asked", asked)
        return [server.read(panel, DAY) for panel in panels]
    return reads


def test_each_is_given_with_the_time_that_it_took_itself(timed):
    """However many are under way with it, and in whatever order they end."""
    hangs = PATIENCE, Held(())
    reads = timed((0.5, Held(())), hangs, (0, CANNOT), hangs, (1, Held(())))
    assert [came_to(read) for read in reads] == [
        (None, 0.5), (NO_ANSWER, 2), (STORE_UNAVAILABLE, 0), (NO_ANSWER, 2),
        (None, 1)]


@pytest.mark.parametrize("after, comes_to", [
    (1.75, (None, 1.75)), (2.25, (NO_ANSWER, 2))])
def test_a_read_has_the_seconds_that_it_is_given_and_no_more(
        timed, after, comes_to):
    [read] = timed((after, Held(())))
    assert came_to(read) == comes_to


# How it follows the module.


def followed(adapter, made, **more):
    """An adapter that follows a made-up module, once its stream is open."""
    server = adapter(made.module, host(made), **more)
    server.begin()
    eventually(lambda: server.told.changed)
    return server


def test_the_panels_are_what_was_last_listed_and_there_are_none_before(
        made, adapter):
    server = adapter(made.module, host(made))
    assert unread(server.panels) == (made.id, NO_ANSWER, None)
    server.begin()
    # They came on several pages, and what one has is given on as it is said.
    assert eventually(lambda: server.told.changed) == 1
    assert server.panels() == tuple(map(offered, made.panels))
    assert (server.told.listed, server.told.broke) == ([2], [])
    assert made.asked_by_host == ["server/discover", "resources/list",
                                  "resources/list", "subscriptions/listen"]
    # What it told it told on a thread of its own, which is no look's.
    assert server.told.threads == {f"panels-{made.id}"}
    made.stop()
    eventually(lambda: server.told.broke)
    assert server.panels() == tuple(map(offered, made.panels))


@pytest.mark.parametrize("reason", [KEY_MISSING, KEY_REFUSED])
def test_why_none_was_listed_is_the_keys_own_before_anything_was_tried(
        made, adapter, reason):
    def key():
        raise ClientKeyUnavailable("where it lies", reason=reason)
    server = adapter(made.module, key)
    assert unread(server.panels) == (made.id, reason, None)
    server.begin()
    assert eventually(lambda: server.told.changed) == 1
    assert unread(server.panels) == (made.id, reason, None)
    assert made.asked_by_host == []


def test_what_is_no_panel_is_passed_over(made, adapter, monkeypatch):
    first, other = made.panels
    monkeypatch.setattr(Shown, "resource", property(
        lambda self, of=Shown.resource.fget: of(self).model_copy(
            update={"meta": None} if self is first else
            {"meta": {PANEL: "nothing"}, "icons": None})))
    server = followed(adapter, made)
    # One that says so and says nothing of itself is one all the same.
    assert server.panels() == (Offered(other.uri, other.id, other.title),)


def test_a_change_is_told_and_five_at_once_are_told_once_at_the_least(
        made, adapter):
    server = followed(adapter, made)
    made.tell(made.panels[0])
    assert eventually(lambda: server.told.changed == 2)
    made.tell(*made.panels, *made.panels, made.panels[0])
    eventually(lambda: server.told.changed > 2)
    # Whatever is told next is told after them, so none of them is to come.
    before = server.told.changed
    made.tell(made.panels[1])
    eventually(lambda: server.told.changed > before)
    assert before <= 2 + 5 and server.told.broke == []


def test_a_module_that_offers_no_panel_is_followed_all_the_same(
        tmp_path, adapter):
    made = MadeUp(tmp_path, panels=1)
    [panel], made.panels = made.panels, []
    made.start()
    try:
        server = followed(adapter, made, again=AT_ONCE)
        assert (server.panels(), server.told.listed) == ((), [0])
        made.stop()
        made.panels = [panel]
        made.start()
        eventually(lambda: server.told.listed == [0, 1])
        assert eventually(server.panels) == (offered(panel),)
    finally:
        made.stop()


# How long a listing has, and how much of one is taken.


@pytest.mark.parametrize("method", [
    "server/discover", "resources/list", "subscriptions/listen"])
def test_a_module_that_hangs_as_it_is_listed_is_told_by_the_time_of_a_request(
        made, adapter, method):
    """Which is as long as a read has, and not until its stream would be
    taken for silent."""
    made.hangs.add(method)
    server = adapter(made.module, host(made), within=SHORT)
    server.begin()
    assert eventually(lambda: server.told.changed) == 1
    assert unread(server.panels) == (made.id, NO_ANSWER, None)
    assert (server.told.listed, server.told.broke) == ([], [])


def test_one_that_hangs_later_is_told_once_the_pace_has_tried_it_again(
        made, adapter, monkeypatch):
    server = followed(adapter, made, again=(0.01, *NEVER))
    # It takes what it is asked from now on, and answers nothing.
    monkeypatch.setattr(mcp_modules, "LISTING", 0.2)
    made.hangs |= {"server/discover", "resources/list"}
    made.cut()
    assert eventually(lambda: server.told.changed == 2)
    assert server.told.broke == [NO_ANSWER]


@pytest.mark.parametrize("panels, takes", [
    (15, {"resources/list": 0.1}),
    (1, {"server/discover": 0.6, "resources/list": 0.6}),
    (1, {"resources/list": 0.6, "subscriptions/listen": 0.6})],
    ids=["each page", "the first page", "the stream"])
def test_each_request_of_a_listing_has_the_time_of_one(tmp_path, adapter,
                                                       panels, takes):
    """So that a list is taken, though all of it takes longer."""
    made = MadeUp(tmp_path, panels=panels)
    made.takes = takes
    made.start()
    try:
        server = adapter(made.module, host(made), within=1, again=AT_ONCE)
        server.begin()
        eventually(lambda: server.told.listed == [panels])
    finally:
        made.stop()


def test_a_list_without_an_end_is_told_by_the_time_of_a_listing(
        made, adapter, monkeypatch):
    monkeypatch.setattr(mcp_modules, "LISTING", 0.5)
    made.panels, made.endless = [], True
    server = adapter(made.module, host(made))
    server.begin()
    assert eventually(lambda: server.told.changed) == 1
    assert unread(server.panels) == (made.id, NO_ANSWER, None)
    assert (server.told.listed, server.told.broke) == ([], [])
    assert "subscriptions/listen" not in made.asked_by_host


def test_a_stream_that_is_open_has_no_such_limit(made, adapter, monkeypatch):
    monkeypatch.setattr(mcp_modules, "LISTING", 0.5)
    server = adapter(made.module, host(made), within=0.5, again=AT_ONCE)
    server.begin()
    eventually(lambda: server.told.listed)
    time.sleep(0.7)
    assert (server.told.listed, server.told.broke) == ([2], [])


@pytest.mark.parametrize("a_page", [1, 7, 20, 50])
def test_no_more_than_twenty_panels_are_taken_and_that_there_are_more_is_told(
        tmp_path, adapter, a_page):
    made = MadeUp(tmp_path, panels=23)
    made.a_page = a_page
    made.start()
    try:
        server = followed(adapter, made, again=(0.01, *NEVER))
        assert MOST_PANELS == 20
        assert server.panels() == tuple(map(offered, made.panels[:20]))
        assert (server.told.listed, server.told.cut) == ([20], [20])
        # Nothing is asked for past the page that has the twentieth.
        assert made.asked_by_host.count("resources/list") == -(-20 // a_page)
        # It is told once for each listing.
        made.cut()
        assert eventually(lambda: server.told.changed == 2)
        assert server.told.cut == [20, 20]
        # Exactly as many are all of them.
        made.panels = made.panels[:20]
        other = followed(adapter, made)
        assert (other.told.listed, other.told.cut) == ([20], [])
    finally:
        made.stop()


def test_one_of_too_long_an_address_is_listed_and_not_listened_for(
        tmp_path, adapter):
    """Whoever takes the list leaves it out, and the others stand: twenty
    such would make what the module says of its stream too large to take."""
    made = MadeUp(tmp_path, panels=20)
    for panel in made.panels[1:]:
        panel.uri += "x" * 60_000
    made.panels[0].uri = made.panels[0].uri.ljust(MOST_URI, "x")
    made.start()
    try:
        server = followed(adapter, made)
        assert [panel.addressed for panel in server.panels()] == [
            True, *[False] * 19]
        made.tell(made.panels[0])
        assert eventually(lambda: server.told.changed == 2)
    finally:
        made.stop()


def test_what_is_no_panel_is_not_among_the_twenty(tmp_path, adapter,
                                                  monkeypatch):
    made = MadeUp(tmp_path, panels=30)
    others = {id(panel) for panel in made.panels[::3]}
    monkeypatch.setattr(Shown, "resource", property(
        lambda self, of=Shown.resource.fget: of(self).model_copy(
            update={"meta": None}) if id(self) in others else of(self)))
    made.start()
    try:
        server = followed(adapter, made)
        assert (server.told.listed, server.told.cut) == ([20], [])
    finally:
        made.stop()


def ends(made):
    made.stop()
    made.start()


def is_cut(made):
    made.cut()


@pytest.mark.parametrize("breaks", [ends, is_cut])
def test_a_stream_that_ends_or_is_cut_is_opened_again_and_told_once(
        made, adapter, breaks):
    server = followed(adapter, made, again=(0.5, *NEVER))
    # One that is read, as each is whenever the dashboard is, changes nothing.
    assert server.read(offered(made.panels[0]), DAY)() == Held(())
    breaks(made)
    # It was not waited for: the first try found it back.
    assert eventually(lambda: server.told.changed == 2)
    assert (server.told.listed, server.told.broke) == ([2, 2], [NO_ANSWER])
    made.tell(made.panels[0])
    assert eventually(lambda: server.told.changed == 3)


def test_a_stream_that_says_nothing_for_too_long_is_opened_again(
        made, adapter, monkeypatch):
    monkeypatch.setattr(mcp_modules, "SILENCE", 0.3)
    server = followed(adapter, made, again=AT_ONCE)
    assert eventually(lambda: len(server.told.broke) > 1)
    assert set(server.told.broke) == {NO_ANSWER}
    # Each was opened, and told of once.
    assert server.told.changed - len(server.told.broke) in (0, 1)


def test_one_that_is_back_later_is_told_as_the_first_try_fails_and_once_more(
        made, adapter):
    waits = []

    class Again(tuple):
        def __iter__(self):
            for each in super().__iter__():
                waits.append(each)
                yield each
    server = followed(adapter, made, again=Again((0.01, 0.02, 0.03)))
    made.stop()
    eventually(lambda: len(waits) >= 3)
    eventually(lambda: server.told.changed == 2)
    assert waits == [0.01, 0.02, 0.03]
    # Other panels are there after a restart than before it.
    made.panels = [made.panels[1], Shown()]
    made.start()
    eventually(lambda: server.told.listed == [2, 2])
    assert eventually(lambda: server.told.changed == 3)
    assert server.panels() == tuple(map(offered, made.panels))
    # The pace begins anew at the next break.
    made.stop()
    eventually(lambda: len(waits) > 3)
    assert waits[3] == 0.01
    assert server.told.broke == [NO_ANSWER, NO_ANSWER]


def test_one_that_was_never_reached_is_told_as_the_first_try_fails(
        made, adapter):
    made.stop()
    server = adapter(made.module, host(made), again=AT_ONCE)
    server.begin()
    assert eventually(lambda: server.told.changed == 1)
    assert unread(server.panels) == (made.id, NO_ANSWER, None)
    made.start()
    assert eventually(lambda: server.told.changed == 2)
    assert (server.told.listed, server.told.broke) == ([2], [])


def test_a_stream_that_is_refused_is_asked_for_again(made, adapter):
    """As by a module that is stopping, or has as many as it can."""
    made.refuses = MCPError(INTERNAL_ERROR, "It tells of no more changes.")
    server = adapter(made.module, host(made), again=AT_ONCE)
    server.begin()
    eventually(lambda: made.asked_by_host.count("subscriptions/listen") > 2)
    assert unread(server.panels) == (made.id, FAILED, None)
    assert server.told.changed == 1
    made.refuses = None
    assert eventually(lambda: server.told.changed == 2)
    assert (server.told.listed, server.told.broke) == ([2], [])


@pytest.mark.parametrize("revision", [None, "2", 1])
def test_a_module_whose_panels_are_of_no_known_revision_is_not_understood(
        made, adapter, revision):
    """Nor is a panel of it read, though it was listed before."""
    server = followed(adapter, made, again=AT_ONCE)
    panel = server.panels()[0]
    made.stop()
    made.revision = revision
    made.asked_by_host.clear()
    made.start()
    eventually(lambda: made.asked_by_host.count("server/discover") > 1)
    read = server.read(panel, DAY)
    assert unread(read) == (made.id, NOT_UNDERSTOOD, None)
    assert "resources/read" not in made.asked_by_host
    assert came_to(read) == (NOT_UNDERSTOOD, None)
    other = adapter(made.module, host(made))
    other.begin()
    eventually(lambda: other.told.changed)
    assert unread(other.panels) == (made.id, NOT_UNDERSTOOD, None)
    made.stop()
    made.revision = "1"
    made.start()
    eventually(lambda: len(server.told.listed) == 2)
    assert server.read(panel, DAY)() == Held(())


def test_what_is_no_mcp_is_not_understood(
        answering, adapter, caplog):  # noqa: F811
    server = adapter(answering(200, "text/html", b"<p>KEY</p>"))
    server.begin()
    assert eventually(lambda: server.told.changed) == 1
    assert unread(server.panels) == ("other", NOT_UNDERSTOOD, None)
    assert (server.told.listed, server.told.broke) == ([], [])
    assert caplog.records == []


# A panel that could not be read, while the stream is open.


def test_a_store_that_can_be_used_again_is_found_with_nothing_asked(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=AT_ONCE)
    assert unread(server.read(offered(panel), DAY))[1] == \
        STORE_UNAVAILABLE
    # That it is so is told once, and for as long as it is so no more.
    eventually(lambda: made.asked_by_host.count("resources/read") > 3)
    assert server.told.changed == 2
    panel.fails = None
    assert eventually(lambda: server.told.changed == 3)
    # And it is read no more, as another's change shows, which comes after.
    reads = made.asked_by_host.count("resources/read")
    made.tell(made.panels[1])
    eventually(lambda: server.told.changed == 4)
    assert made.asked_by_host.count("resources/read") == reads


def test_a_reason_that_changes_is_told_and_what_comes_after_it(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=AT_ONCE)
    unread(server.read(offered(panel), DAY))
    assert eventually(lambda: server.told.changed == 2)
    panel.fails = store_lost("Its disk is full. Make room.", "disk_full")
    assert eventually(lambda: server.told.changed == 3)
    # For as long as that is so nothing more is told.
    reads = made.asked_by_host.count("resources/read")
    eventually(lambda: made.asked_by_host.count("resources/read") > reads + 3)
    assert server.told.changed == 3
    panel.fails = None
    assert eventually(lambda: server.told.changed == 4)


@pytest.mark.parametrize("by_turns", [
    (store_lost(), store_lost(FULL, "disk_full")),
    (store_lost(), MCPError(INTERNAL_ERROR, "It failed."))],
    ids=["two sentences", "two reasons"])
def test_a_reason_that_the_dashboard_finds_is_told_at_the_paces_next_step(
        made, adapter, by_turns):
    """And at none before it, however often it is another: a read at each
    notice would else be answered by the next."""
    panel = made.panels[0]
    server = followed(adapter, made)
    for at in range(20):
        panel.fails = by_turns[at % 2]
        unread(server.read(offered(panel), DAY))
    assert server.told.changed == 1
    # That it can be read is told at once.
    panel.fails = None
    server.read(offered(panel), DAY)()
    assert server.told.changed == 2


def test_at_that_step_it_is_told_once_though_it_is_what_was_found_last(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.5, *NEVER))
    unread(server.read(offered(panel), DAY))
    # Another App has found this, and whoever read before it has not.
    panel.fails = store_lost(FULL, "disk_full")
    unread(server.read(offered(panel), DAY))
    assert eventually(lambda: server.told.changed == 2)
    assert made.asked_by_host.count("resources/read") == 3
    unread(server.read(offered(panel), DAY))
    assert server.told.changed == 2


def test_one_that_fails_in_another_way_each_time_costs_a_read_at_each_step(
        made, adapter):
    """With an App that reads at each notice, as one does: it is told by no
    read but those that the pace has made."""
    panel, reads = made.panels[0], []

    async def in_another_way(uri):
        reads.append(uri)
        raise store_lost(f"It failed as never before, {len(reads)}.")
    panel.read = in_another_way
    server = followed(adapter, made, again=(0.05,))
    for by_the_app in range(1, 11):
        seen = server.told.changed
        unread(server.read(offered(panel), DAY))
        eventually(lambda: server.told.changed > seen)
        assert server.told.changed - 1 <= len(reads) - by_the_app


class Clock:
    """A clock that a test moves, in the event loop's place where the pace is
    kept: what is to be done after a wait is done as the clock comes to it."""

    def __init__(self):
        self.now, self.due = 0, []

    def time(self):
        return self.now

    def call_later(self, wait, do, *given):
        step = SimpleNamespace(
            at=self.now + wait, do=lambda: do(*given),
            cancel=lambda: step in self.due and self.due.remove(step))
        self.due.append(step)
        return step

    async def comes_to(self, end, then):
        """Move to end by way of each step before it, and do then after
        each, once what the step began is done."""
        while steps := [step for step in self.due if step.at <= end]:
            step = min(steps, key=lambda step: step.at)
            self.now = step.at
            step.cancel()
            step.do()
            for left in asyncio.all_tasks() - {asyncio.current_task()}:
                await left
            await then()
        self.now = end


@pytest.fixture
def kept(monkeypatch):
    """What the panels of a module hold, by a clock of the test's and the pace
    of 1, 2, 4 and 8 seconds, and when each notice of them came. Each read of
    one comes to what the test has finds return, or to what that awaits."""
    clock = Clock()
    monkeypatch.setattr(asyncio, "get_running_loop", lambda: clock)
    kept = SimpleNamespace(clock=clock, at=[], finds=None)
    kept.reads = mcp_modules._Reads(
        lambda **given: None, PATIENCE, lambda: iter((1, 2, 4, 8, 16, 30)),
        lambda: kept.at.append(clock.now))

    async def asked(connection, panel, day):
        found = kept.finds(panel)
        return await found if asyncio.isfuture(found) else found
    kept.reads._asked = asked
    return kept


def reads_by_apps(kept, panel, apps):
    """What has as many Apps read a panel one after another at each notice,
    as each open App does and at no other time."""
    seen = 0

    async def read():
        nonlocal seen
        while seen < len(kept.at):
            seen = len(kept.at)
            for _ in range(apps):
                await kept.reads.read(panel, DAY)
    return read


@pytest.mark.parametrize("apps", [1, 3])
def test_that_a_panel_cannot_be_read_is_told_once_a_second_after_it_is_found(
        kept, apps):
    """So that every other App knows it too, and at no step after that: each
    App reads at each notice, and would find it again. However many do, the
    pace of what comes is its own, so that one that can be read again is
    found as soon."""
    panel, read_at = offered(Shown()), []

    def finds(panel):
        read_at.append(kept.clock.now)
        return CANNOT
    kept.finds = finds

    async def for_a_minute():
        with kept.reads.followed([panel.uri]):
            await kept.reads.read(panel, DAY)
            await kept.clock.comes_to(60, reads_by_apps(kept, panel, apps))
    asyncio.run(for_a_minute())
    assert kept.at == [1]
    assert read_at == [0, 1, *[1] * apps, 3, 7, 15, 31]


def test_that_one_hangs_is_told_as_the_try_after_that_second_ends():
    """Two seconds later still, which that try has as every read does."""
    panel, told = offered(Shown()), []

    async def hangs(connection, panel, day):
        await asyncio.sleep(PATIENCE)
    reads = mcp_modules._Reads(
        lambda **given: None, 2, lambda: iter((1, *NEVER)),
        lambda: told.append(asyncio.get_running_loop().time()))
    reads._asked = hangs

    async def for_a_while():
        clock = asyncio.get_running_loop().time
        with reads.followed([panel.uri]):
            await reads.read(panel, DAY)
            assert (clock(), told) == (2, [])
            await asyncio.sleep(PATIENCE)
    with asyncio.Runner(loop_factory=ByItsClock) as runner:
        runner.run(for_a_while())
    assert told == [2 + 1 + 2]


def test_one_that_is_back_by_that_second_is_told_of_once(kept):
    """As one that is back: whoever found that it could not be read says so
    still."""
    panel = offered(Shown())
    kept.finds = lambda panel: Held(()) if kept.clock.now else CANNOT

    async def for_a_minute():
        with kept.reads.followed([panel.uri]):
            await kept.reads.read(panel, DAY)
            await kept.clock.comes_to(60, reads_by_apps(kept, panel, 3))
            assert (kept.reads._unsettled, kept.clock.due) == ({}, [])
    asyncio.run(for_a_minute())
    assert kept.at == [1]


@pytest.fixture
def flapping(kept):
    """A panel that can be read and cannot, by turns at each read, until it is
    said to hold; with three Apps that each read it at each notice, one after
    another."""
    told = SimpleNamespace(at=kept.at, reads=0, seen=0, holds=False)
    panel = offered(Shown())

    def by_turns(panel):
        told.reads += 1
        return Held(()) if told.holds or told.reads % 2 == 0 else CANNOT
    kept.finds = by_turns

    async def read(times=1):
        for _ in range(times):
            await kept.reads.read(panel, DAY)

    async def apps_read():
        # A loop would have no end.
        while told.seen < len(told.at) and told.reads < 1000:
            told.seen = len(told.at)
            await read(3)
    with kept.reads.followed([panel.uri]):
        yield SimpleNamespace(clock=kept.clock, told=told, read=read,
                              apps_read=apps_read)


def test_no_step_is_left_to_come_as_a_stream_ends(kept):
    panel = offered(Shown())
    kept.finds = lambda panel: CANNOT

    async def ends():
        with kept.reads.followed([panel.uri]):
            await kept.reads.read(panel, DAY)
            assert len(kept.clock.due) == 1
        assert kept.clock.due == []
    asyncio.run(ends())


def test_a_panel_that_has_gone_from_the_list_is_followed_no_longer(kept):
    """Though it was being read as the stream was opened with another list."""
    gone, other = offered(Shown()), offered(Shown())

    async def reopened():
        comes = asyncio.Future()
        kept.finds = lambda panel: comes
        with kept.reads.followed([gone.uri, other.uri]):
            reads = [asyncio.create_task(kept.reads.read(panel, DAY))
                     for panel in (gone, other)]
            await asyncio.sleep(0)
        with kept.reads.followed([other.uri]):
            comes.set_result(CANNOT)
            assert await asyncio.gather(*reads) == [CANNOT, CANNOT]
            # The one that is there still is read again.
            [step] = kept.clock.due
            assert kept.reads._unsettled.keys() == {other.uri}
    asyncio.run(reopened())


def test_one_that_can_be_read_and_cannot_by_turns_is_told_of_at_the_pace(
        flapping):
    """Whichever way it turns, and however many Apps are open."""
    clock, told = flapping.clock, flapping.told

    async def for_ten_seconds():
        await flapping.read(3)
        await flapping.apps_read()
        await clock.comes_to(10, flapping.apps_read)
    asyncio.run(for_ten_seconds())
    # At once the first time, and then at each step alone.
    assert told.at == [0, 2, 6]
    assert told.reads == 3 + 3 * len(told.at) + 2


def test_one_that_has_held_for_a_step_is_told_at_once_again(flapping):
    clock, told = flapping.clock, flapping.told

    async def nobody_reads():
        pass

    async def twice():
        await flapping.read(2)
        assert told.at == [0]
        told.holds = True
        await clock.comes_to(20, nobody_reads)
        # It is read no more by itself.
        assert (told.at, told.reads) == ([0], 2)
        told.holds = False
        await flapping.read(2)
    asyncio.run(twice())
    assert told.at == [0, 20]


def test_one_that_is_read_meanwhile_has_held_as_soon(flapping):
    """However often an App reads it, that puts off nothing."""
    clock, told = flapping.clock, flapping.told

    async def read_often():
        await flapping.read(2)
        told.holds = True
        for at in (0.5, 1, 1.5, 2, 2.5):
            await clock.comes_to(at, flapping.apps_read)
            await flapping.read()
        told.holds = False
        # It cannot be read, and then can.
        told.reads = 2
        await flapping.read(2)
    asyncio.run(read_often())
    assert told.at == [0, 2.5]


def test_that_it_cannot_be_read_again_is_told_at_the_step_as_well(flapping):
    """Of one that was just told of as read, since who reads at that is not
    who finds this."""
    clock, told = flapping.clock, flapping.told

    async def once_more():
        await flapping.read(3)
        assert told.at == [0]
        await clock.comes_to(1.9, flapping.read)
        assert told.at == [0]
        await clock.comes_to(2, flapping.read)
    asyncio.run(once_more())
    assert told.at == [0, 2]


def test_so_it_is_over_the_wire(made, adapter):
    """With three readers at each notice, and no step of the pace to come."""
    panel, reads = made.panels[0], []

    async def by_turns(uri):
        reads.append(uri)
        if len(reads) % 2:
            raise store_lost()
        return text('{"blocks": []}')
    panel.read = by_turns
    server = followed(adapter, made)
    seen = 0
    while seen < server.told.changed and len(reads) < 60:
        seen = server.told.changed
        for _ in range(3):
            try:
                server.read(offered(panel), DAY)()
            except PanelsUnavailable:
                pass
    # The stream was opened, and the panel was read again once.
    assert (server.told.changed, len(reads)) == (2, 6)


def test_it_is_read_again_for_the_day_last_asked_for(made, adapter):
    panel = made.panels[0]
    asked, read = [], panel.read

    async def kept(uri):
        asked.append(uri[-10:])
        return await read(uri)
    panel.read = kept
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.2,))
    unread(server.read(offered(panel), DAY))
    unread(server.read(offered(panel), NEXT))
    eventually(lambda: len(asked) > 3)
    assert asked[:2] == [DAY.isoformat(), NEXT.isoformat()]
    assert set(asked[2:]) == {NEXT.isoformat()}


def test_a_read_in_between_finds_it_as_one_of_these_does(made, adapter):
    """So that whoever reads first finds it, and every other is told."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made)
    unread(server.read(offered(panel), DAY))
    unread(server.read(offered(panel), DAY))
    assert server.told.changed == 1
    panel.fails = None
    assert server.read(offered(panel), DAY)() == Held(())
    assert eventually(lambda: server.told.changed) == 2
    assert server.read(offered(panel), DAY)() == Held(())
    assert server.told.changed == 2


def test_while_the_stream_is_broken_nothing_is_read_again(made, adapter):
    """Since it is told once the stream is open again."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.3, *NEVER))
    unread(server.read(offered(panel), DAY))
    assert eventually(lambda: server.told.changed == 2)
    made.stop()
    assert eventually(lambda: server.told.changed == 3)
    made.start()
    assert unread(server.read(offered(panel), DAY))[1] == \
        STORE_UNAVAILABLE
    panel.fails = None
    assert server.read(offered(panel), DAY)() == Held(())
    assert (server.told.changed, server.told.broke) == (3, [NO_ANSWER])


def test_what_could_not_be_read_before_a_break_is_nothing_after_it(
        made, adapter):
    """The opening was said, and what a read then finds is no news."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.05, *NEVER))
    unread(server.read(offered(panel), DAY))
    assert eventually(lambda: server.told.changed == 2)
    made.cut()
    assert eventually(lambda: server.told.changed == 3)
    panel.fails = None
    assert server.read(offered(panel), DAY)() == Held(())
    assert server.told.changed == 3


def test_a_key_that_is_put_back_is_found_with_nothing_asked(made, adapter):
    key = made.host_key_file.read_text()

    def read_key():
        try:
            return ClientKey(made.host_key_file.read_text())
        except FileNotFoundError:
            raise ClientKeyUnavailable(reason=KEY_MISSING) from None
    server = adapter(made.module, read_key, again=AT_ONCE)
    server.begin()
    eventually(lambda: server.told.changed)
    made.host_key_file.unlink()
    assert unread(server.read(offered(made.panels[0]), DAY))[1] == KEY_MISSING
    assert eventually(lambda: server.told.changed == 2)
    # Whole at once, as a key that is half written is another reason.
    beside = made.host_key_file.with_name("beside")
    beside.write_text(key)
    beside.rename(made.host_key_file)
    assert eventually(lambda: server.told.changed == 3)
    assert server.told.broke == []


# Several who ask for one panel at once.


@pytest.fixture
def held(kept):
    """What the panels of a module hold, by a clock of the test's, where a
    read is held until the test has its panel answer, and answered at once
    after that; and each panel that was asked for."""
    held = SimpleNamespace(clock=kept.clock, reads=kept.reads, at=kept.at,
                           asked=[], comes={})

    def finds(panel):
        held.asked.append(panel.uri)
        return held.comes.setdefault(panel.uri, asyncio.Future())
    kept.finds = finds

    async def until(is_so):
        """By the turns of the loop, however long one takes: far more than
        any read needs to begin."""
        for _ in range(100):
            if is_so():
                return
            await asyncio.sleep(0)
        raise AssertionError("it did not come")
    held.until = until

    async def until_asked(*panels):
        await until(lambda: {each.uri for each in panels} <= set(held.asked))
    held.until_asked = until_asked

    def answer(panel, found):
        held.comes[panel.uri].set_result(found)
    held.answer = answer
    return held


def test_ten_callers_at_once_are_one_read_of_each_panel(held):
    """And whoever asks once it has ended has a new one."""
    panels = [offered(Shown()) for _ in range(3)]

    def all_ask(times):
        return [asyncio.create_task(held.reads.read(panel, DAY))
                for _ in range(times) for panel in panels]

    async def at_once():
        first = all_ask(1)
        await held.until_asked(*panels)
        held.clock.now = 1.5
        callers = first + all_ask(9)
        await asyncio.sleep(0)
        for panel in panels:
            held.answer(panel, Held((panel.title,)))
        found = await asyncio.gather(*callers)
        assert found == [Held((panel.title,)) for panel in panels] * 10
        # How long it took is the read's own, whoever has its answer.
        assert {each.took for each in found} == {1.5}
        assert held.asked == [panel.uri for panel in panels]

        held.comes[panels[1].uri] = Held(("another",))
        assert await held.reads.read(panels[1], DAY) == Held(("another",))
        assert held.asked == [panel.uri for panel in (*panels, panels[1])]
    asyncio.run(at_once())


def test_a_panel_that_has_answered_is_read_anew_while_another_hangs(held):
    """So that what changed in it since is not held back by the other."""
    hangs, quick = offered(Shown()), offered(Shown())

    async def beside_one_that_hangs():
        waiting = []
        for said in ("before", "after"):
            waiting.append(asyncio.create_task(held.reads.read(hangs, DAY)))
            held.comes[quick.uri] = Held((said,))
            assert await held.reads.read(quick, DAY) == Held((said,))
        held.answer(hangs, Held(()))
        await asyncio.gather(*waiting)
        assert sorted(held.asked) == sorted([hangs.uri, quick.uri, quick.uri])
    asyncio.run(beside_one_that_hangs())


def test_who_asks_after_a_change_was_told_has_a_read_that_began_after_it(
        made, adapter):
    """While a read that found what was there before is on its way still, and
    is given to whoever asked before. The read of a panel of which nothing was
    told is shared as before."""
    first, other = made.panels
    first.holds(DAY, "before")
    found, answered = [], threading.Event()

    def slow(panel, read):
        async def reading(uri):
            has = await read(uri)
            found.append(panel)
            while not answered.is_set():
                await asyncio.sleep(0.001)
            return has
        return reading
    for panel in made.panels:
        panel.read = slow(panel, panel.read)
    server = followed(adapter, made)
    before = [server.read(offered(panel), DAY) for panel in made.panels]
    eventually(lambda: len(found) == 2)
    first.holds(DAY, "after")
    made.tell(first)
    eventually(lambda: server.told.changed == 2)
    after = [server.read(offered(panel), DAY) for panel in made.panels]
    answered.set()

    def said(read):
        return [block["groups"][0]["items"][0]["title"]
                for block in read().blocks]
    assert [said(read) for read in before] == [["before"], []]
    assert [said(read) for read in after] == [["after"], []]
    assert found.count(other) == 1


def test_who_asks_once_a_stream_is_open_has_a_read_that_began_after_it(held):
    """Since nothing of what changed before it is told later."""
    panel = offered(Shown())

    async def opened():
        before = asyncio.create_task(held.reads.read(panel, DAY))
        await held.until_asked(panel)
        old = held.comes.pop(panel.uri)
        with held.reads.followed([panel.uri]):
            held.comes[panel.uri] = Held(("after",))
            assert await held.reads.read(panel, DAY) == Held(("after",))
            old.set_result(Held(("before",)))
            assert await before == Held(("before",))
    asyncio.run(opened())


@pytest.mark.parametrize("told_at", ["its own", "one within it"])
def test_what_is_let_go_of_ends_and_leaves_the_one_after_it_shared(
        held, told_at):
    """However much later it ends; and MCP lets a change be told at an address
    within that of what was asked for."""
    panel = offered(Shown())
    address = panel.uri + {"its own": "", "one within it": "/first"}[told_at]

    async def ends_later():
        before = asyncio.create_task(held.reads.read(panel, DAY))
        await held.until_asked(panel)
        old = held.comes.pop(panel.uri)
        held.reads.let_go(address)
        after = [asyncio.create_task(held.reads.read(panel, DAY))]
        await held.until(lambda: len(held.asked) == 2)
        old.set_result(Held(("before",)))
        assert await before == Held(("before",))
        after.append(asyncio.create_task(held.reads.read(panel, DAY)))
        await asyncio.sleep(0)
        held.answer(panel, Held(("after",)))
        assert await asyncio.gather(*after) == [Held(("after",))] * 2
        assert held.asked == [panel.uri] * 2
    asyncio.run(ends_later())


def test_who_asks_as_a_panel_is_said_to_be_back_has_no_read_that_hangs(held):
    """One that began before it was, as over a connection that is dead."""
    panel = offered(Shown())

    async def back():
        with held.reads.followed([panel.uri]):
            held.comes[panel.uri] = CANNOT
            await held.reads.read(panel, DAY)
            hangs = held.comes[panel.uri] = asyncio.Future()
            before = asyncio.create_task(held.reads.read(panel, DAY))
            await held.until(lambda: len(held.asked) == 2)
            held.comes[panel.uri] = Held(())
            [step] = held.clock.due
            step.do()
            await held.until(lambda: held.at)
            assert await held.reads.read(panel, DAY) == Held(())
            hangs.set_result(CANNOT)
            assert await before == CANNOT
    asyncio.run(back())


def test_neither_another_day_nor_another_panel_is_the_same_read(held):
    """Of two at one address, each by its own template, among them, and of one
    that has been listed at another address since."""
    panel, other = offered(Shown()), offered(Shown())
    beside = replace(other, uri=panel.uri)
    moved = replace(panel, uri=other.uri)
    held.comes = {panel.uri: Held(()), moved.uri: Held(())}

    async def side_by_side():
        await asyncio.gather(*(held.reads.read(*asked) for asked in (
            (panel, DAY), (panel, NEXT), (beside, DAY), (moved, DAY)) * 2))
        assert held.asked == [panel.uri] * 3 + [moved.uri]
    asyncio.run(side_by_side())


def test_one_that_fails_three_callers_at_once_was_asked_for_once(held):
    """Each of them is told why by the one read, and the server then tries it
    again by itself, once, at the first step."""
    panel = offered(Shown())

    async def at_once():
        with held.reads.followed([panel.uri]):
            callers = [asyncio.create_task(held.reads.read(panel, DAY))
                       for _ in range(3)]
            await held.until_asked(panel)
            held.answer(panel, CANNOT)
            assert await asyncio.gather(*callers) == [CANNOT] * 3
            assert held.asked == [panel.uri]
            [step] = held.clock.due
            assert (step.at, held.at) == (1, [])
    asyncio.run(at_once())


def test_one_that_raises_is_raised_to_each_and_is_over_for_all(held):
    """So that a fault costs whoever asks at the time, and nobody after."""
    panel, made = offered(Shown()), []

    def connection(**given):
        made.append(given)
        if len(made) == 1:
            raise RuntimeError("a fault of the code")
    held.reads._connection = connection
    held.comes[panel.uri] = Held(())

    async def at_once():
        found = await asyncio.gather(
            *(held.reads.read(panel, DAY) for _ in range(3)),
            return_exceptions=True)
        assert [type(each) for each in found] == [RuntimeError] * 3
        assert await held.reads.read(panel, DAY) == Held(())
        assert len(made) == 2
    asyncio.run(at_once())


def test_who_asks_later_waits_for_no_more_than_is_left_of_the_read():
    """So that nobody waits longer than a read may take, and one that hung is
    asked for anew once it is over."""
    panel, asked = offered(Shown()), []

    async def hangs(connection, panel, day):
        asked.append(panel.uri)
        await asyncio.sleep(PATIENCE)
    reads = mcp_modules._Reads(lambda **given: None, 2, lambda: iter(NEVER),
                               lambda: None)
    reads._asked = hangs

    async def one_after_another():
        clock = asyncio.get_running_loop().time
        first = asyncio.create_task(reads.read(panel, DAY))
        await asyncio.sleep(1.5)
        second = await reads.read(panel, DAY)
        assert (second.reason, second.took, clock()) == (NO_ANSWER, 2, 2)
        assert await first == second
        await reads.read(panel, DAY)
        assert (clock(), len(asked)) == (4, 2)
    with asyncio.Runner(loop_factory=ByItsClock) as runner:
        runner.run(one_after_another())


# The end of it.


def test_nothing_is_left_once_it_is_closed(made, adapter, caplog):
    before = set(threading.enumerate())

    def of_its_own():
        return [each for each in threading.enumerate()
                if each not in before and each.name == f"panels-{made.id}"]
    panel, late = made.panels
    panel.fails, late.late = store_lost(), True
    server = adapter(made.module, host(made), within=SHORT, again=AT_ONCE)
    assert of_its_own() == []
    server.begin()
    eventually(lambda: server.told.changed)
    [thread] = of_its_own()
    # One panel is being read again, and one was never answered.
    unread(server.read(offered(panel), DAY))
    unread(server.read(offered(late), DAY))
    assert of_its_own() == [thread]
    server.close()
    assert not thread.is_alive()
    told = server.told.changed
    # The module sees its stream go, and what it tells then nobody hears.
    made.tell(panel)
    gc.collect()
    assert (server.told.changed, server.told.broke) == (told, [])
    assert caplog.records == []
    server.close()


def test_the_close_cancels_the_steps_that_were_to_come(made, adapter):
    """A loop that takes a while to end, as one does that waits for the system
    to find a name, would else take them meanwhile."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made)
    unread(server.read(offered(panel), DAY))
    step = server._reads._unsettled[panel.uri].step
    assert not step.cancelled()
    server.close()
    assert step.cancelled()


def test_it_ends_at_whatever_moment_it_is_closed(made, adapter):
    """The SDK's client can give an end that comes as it connects as a
    connection that failed, which is not to be tried again."""
    made.stop()
    for moment in range(60):
        server = adapter(made.module, host(made), again=(0.001,))
        server.begin()
        [thread] = [each for each in threading.enumerate()
                    if each.name == f"panels-{made.id}"]
        time.sleep(moment / 1000)
        server.close()
        assert not thread.is_alive(), moment
        assert server.told.broke == []


def test_a_read_that_is_under_way_as_it_is_closed_is_answered(
        made, adapter):
    panel = made.panels[0]
    panel.late = True
    server = adapter(made.module, host(made))
    found = []
    reading = threading.Thread(target=lambda: found.append(
        unread(server.read(offered(panel), DAY))))
    reading.start()
    eventually(lambda: made.asked_by_host)
    server.close()
    reading.join(PATIENCE)
    assert found == [(made.id, NO_ANSWER, None)]


def test_once_it_is_closed_nothing_starts_it_again(made, adapter):
    """Of neither adapter: a call is answered by its port's own error."""
    server = followed(adapter, made)
    looks = McpModule(made.module, lambda: ClientKey(made.key), PATIENCE)
    never = adapter(made.module, host(made))
    looks.reached()
    for each in (server, looks, never):
        each.close()
    before = set(threading.enumerate())
    panel = offered(made.panels[0])
    for each in (server, never):
        assert unread(each.read(panel, DAY)) == (
            made.id, NO_ANSWER, None)
        assert unread(each.begin) == (made.id, NO_ANSWER, None)
    with pytest.raises(ModuleUnavailable) as error:
        looks.reached()
    assert (error.value.module, error.value.reason) == (made.id, NO_ANSWER)
    assert set(threading.enumerate()) <= before


def test_a_look_that_is_under_way_as_it_is_closed_is_answered(
        silent):  # noqa: F811
    looks = McpModule(silent, lambda: ClientKey(KEY), PATIENCE)
    found = []

    def look():
        with pytest.raises(ModuleUnavailable) as error:
            looks.reached()
        found.append(error.value.reason)
    looking = threading.Thread(target=look)
    looking.start()
    eventually(lambda: looks._loop._thread)
    looks.close()
    looking.join(PATIENCE)
    assert found == [NO_ANSWER]


def test_one_that_does_not_answer_is_closed_as_it_is_looked_for(adapter):
    with socket.create_server(("127.0.0.1", 0)) as listening:
        server = adapter(Module("silent", "Silent", "http://127.0.0.1:"
                                f"{listening.getsockname()[1]}/mcp",
                                "/nowhere"))
        server.begin()
        taken, _ = listening.accept()
        with taken:
            server.close()
    assert (server.told.changed, server.told.broke) == (0, [])
