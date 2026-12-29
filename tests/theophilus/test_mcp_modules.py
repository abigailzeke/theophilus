"""The Module server port's adapter, over the MCP SDK's client, against a
made-up module that is a server of the SDK's own: what it finds of a module
that answers, and by which word it says why one was missed. Where a module is
to be missed since it does not answer, the test gives the time it has; where
it is to be reached, it has as long as a slow machine may need."""

import gc
import http.server
import json
import socket
import threading

import pytest

from module_support import PATIENCE, MadeUp, eventually
from theophilus.adapters.outbound.mcp_modules import McpModule
from theophilus.module_list import Module
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
    ModuleServer,
    ModuleUnavailable,
    Operation,
)
from theophilus.ports.secret_store import ClientKey, ClientKeyUnavailable

KEY = "5e" * 32
# The time of a module that is to be missed by it.
SHORT = 0.2


@pytest.fixture
def made(tmp_path):
    module = MadeUp(tmp_path).start()
    yield module
    module.stop()


@pytest.fixture
def adapter():
    """Makes adapters, and ends each after the test."""
    adapters = []

    def make(module, key=lambda: ClientKey(KEY), within=PATIENCE):
        adapters.append(McpModule(module, key, within))
        return adapters[-1]
    yield make
    for each in adapters:
        each.close()


def missed(server):
    """Why a module was missed. What was raised holds nothing but the word,
    and nothing of what it came from is shown."""
    with pytest.raises(ModuleUnavailable) as error:
        server.reached()
    assert str(error.value) == error.value.reason
    assert error.value.__cause__ is None
    assert error.value.__context__ is None or error.value.__suppress_context__
    return error.value.module, error.value.reason


def test_a_module_that_answers_is_reached_with_all_its_operations(
        made, adapter):
    server = adapter(made.module, lambda: ClientKey(made.key))
    assert isinstance(server, ModuleServer)
    reached = server.reached()
    assert (reached.address, reached.key) == (made.address, made.key)
    # They came on several pages. One that declares nothing neither reads
    # alone nor keeps to the module.
    assert reached.operations == (
        Operation(made.named.reads, reads=True, closed=True),
        Operation(made.named.closed, reads=False, closed=True),
        Operation(made.named.open, reads=False, closed=False),
        Operation(made.named.undeclared, reads=False, closed=False),
        Operation(made.named.bare, reads=False, closed=False))
    assert made.key not in repr(reached)


def test_the_key_is_asked_for_at_each_look(made, adapter):
    server = adapter(made.module, lambda: ClientKey(made.key_file.read_text()))
    first = server.reached().key
    assert made.new_key() == server.reached().key != first


def test_a_key_that_the_module_refuses_is_refused(made, adapter):
    server = adapter(made.module, lambda: ClientKey(KEY))
    assert missed(server) == (made.id, KEY_REFUSED)


@pytest.mark.parametrize("reason", [KEY_MISSING, KEY_REFUSED])
def test_a_key_that_cannot_be_read_is_told_and_the_module_is_not_asked(
        made, adapter, reason):
    def key():
        raise ClientKeyUnavailable("where it lies", reason=reason)
    assert missed(adapter(made.module, key)) == (made.id, reason)
    assert made.asked == []


def test_a_module_that_is_stopped_does_not_answer_until_it_is_started_again(
        made, adapter):
    server = adapter(made.module, lambda: ClientKey(made.key))
    server.reached()
    made.stop()
    assert missed(server) == (made.id, NO_ANSWER)
    made.start()
    assert server.reached().key == made.key


@pytest.fixture
def silent():
    """A module that takes a connection and says nothing."""
    with socket.create_server(("127.0.0.1", 0)) as listening:
        yield Module("silent", "Silent", "http://127.0.0.1:"
                     f"{listening.getsockname()[1]}/mcp", "/nowhere")


def test_a_module_that_says_nothing_is_missed_by_its_time(
        silent, adapter, caplog):
    """And what is left of the look ends with nothing said of it."""
    server = adapter(silent, within=SHORT)
    for _ in range(5):
        assert missed(server) == ("silent", NO_ANSWER)
    server.close()
    gc.collect()
    assert caplog.records == []


def test_an_address_whose_name_is_not_found_in_time_is_missed_by_it(
        adapter, monkeypatch):
    """As in a container, where a name that has gone can take the system
    seconds to say so, which nothing can cut short."""
    found = threading.Event()
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: found.wait())
    try:
        assert missed(adapter(Module("gone", "Gone", "http://gone:1/mcp",
                                     "/nowhere"), within=SHORT)) == (
            "gone", NO_ANSWER)
    finally:
        found.set()


@pytest.fixture
def answering():
    """Gives a module that answers every request in one way."""
    servers = []

    def make(status, kind, body):
        class Answer(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                asked = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])))
                told = body.replace(
                    b"KEY", self.headers["Authorization"].encode()
                ).replace(b'"ID"', json.dumps(asked.get("id")).encode())
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(told)))
                self.end_headers()
                self.wfile.write(told)

            def log_message(self, *given):
                pass
        servers.append(http.server.ThreadingHTTPServer(("127.0.0.1", 0),
                                                       Answer))
        threading.Thread(target=servers[-1].serve_forever, args=(0.01,),
                         daemon=True).start()
        return Module("other", "Other", "http://127.0.0.1:"
                      f"{servers[-1].server_address[1]}/mcp", "/nowhere")
    yield make
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("status, kind, body", [
    (200, "text/html", b"<p>KEY</p>"), (200, "application/json", b"{}"),
    (200, "application/json", b'{"KEY"'), (500, "text/plain", b"KEY"),
    (404, "text/plain", b"KEY"),
    (200, "application/json", json.dumps(
        {"jsonrpc": "2.0", "id": "ID", "result": {"KEY": 1}}).encode())],
    ids=["a page", "an object", "a cut object", "an error", "nothing there",
         "a result of nothing known"])
def test_what_is_no_answer_of_a_module_is_not_understood_and_not_told(
        answering, adapter, caplog, status, kind, body):
    """What the module answered, which here holds the key, stands in no
    error and in no log."""
    server = adapter(answering(status, kind, body))
    assert missed(server) == ("other", NOT_UNDERSTOOD)
    assert caplog.records == []


def test_the_key_goes_to_the_module_and_to_no_proxy_of_the_environments(
        made, adapter, monkeypatch, silent):
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, silent.address)
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    server = adapter(made.module, lambda: ClientKey(made.key))
    assert server.reached().key == made.key


def test_every_look_is_on_one_thread_which_ends_with_the_adapter(
        made, adapter):
    before = set(threading.enumerate())

    def of_its_own():
        return [each for each in threading.enumerate()
                if each not in before and each.name == f"module-{made.id}"]
    server = adapter(made.module, lambda: ClientKey(made.key))
    assert of_its_own() == []
    server.reached()
    [thread] = of_its_own()
    server.reached()
    assert of_its_own() == [thread]
    server.close()
    eventually(lambda: not thread.is_alive())
    server.close()
