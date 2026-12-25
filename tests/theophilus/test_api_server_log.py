"""The API server's own log entries: one api_server · request for every
request it answers, by the route's form and never by what was sent, with
its method, its status and the kind of a refusal. The routes are walked
from ROUTES, so a route added later is covered with no change here. The
log's own routes are recorded never, refused or not."""

import time

import pytest

from fakes import FakeMemory, FakeProvider
from log_support import eventually, fake_log  # noqa: F401
from test_api_server import REPLY, World, exchange
from theophilus.adapters.inbound.api_server import (
    APP_FILE,
    LOG,
    LOG_MESSAGE,
    NOTICES,
    ROUTES,
)
from theophilus.guardrails import Guardrails
from theophilus.user_settings import UserSettings

# A body for each route that takes one.
BODIES = {"/api/names": {"agent": "Lark", "user": "Ana Lima"},
          "/api/messages": {"id": "m-1", "text": "Good morning."},
          "/api/messages/<id>/stop": {},
          "/api/new-session": {},
          "/api/permissions/<id>": {"answer": "allow"},
          "/api/every-shell-command": {"on": False},
          "/api/paced-bubbles": {"on": False},
          "/api/unsaved-sessions/<id>/retry": {}}


@pytest.fixture
def served(tmp_path, fake_log):
    """An API server with every route it has, and the log."""
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "index.html").write_text("<!doctype html>")
    memory = FakeMemory()
    guardrails = Guardrails(UserSettings(tmp_path), own_tools="mcp__t__",
                            unasked=("mcp__t__search",), turn_limit=600)
    world = World(FakeProvider([REPLY] * 9), memory=memory,
                  permissions=guardrails, new_session=lambda: None,
                  failed_consolidations=memory.failed_consolidations,
                  retry_consolidation=memory.retry_consolidation,
                  app_files=tmp_path / "app", log=fake_log)
    yield world
    world.server.stop()


def requests(log):
    return [entry for entry in log.entries
            if (entry.component, entry.name) == ("api_server", "request")]


def recorded(log, count):
    """The request entries, once there are count of them: each is recorded
    once its answer is sent."""
    return eventually(lambda: len(requests(log)) >= count and
                      requests(log)) or requests(log)


# The stream of notices is held open while its caller is: its entry, once
# it ends, is held with the stream's own tests. The log's own routes are
# never recorded, as their own tests hold.
CASES = [(route, method) for route, methods in sorted(ROUTES.items())
         for method in methods if route not in (NOTICES, LOG, LOG_MESSAGE)]


@pytest.mark.parametrize("route, method", CASES,
                         ids=[f"{method} {route}" for route, method in CASES])
def test_every_route_records_exactly_one_request_entry(served, fake_log,
                                                       route, method):
    status, _, _ = served.request(method, route.replace("<id>", "x-1"),
                                  BODIES.get(route))
    [entry] = recorded(fake_log, 1)
    time.sleep(0.05)
    assert len(requests(fake_log)) == 1
    assert (entry.fields["method"], entry.fields["route"],
            entry.fields["status"]) == (method, route, status)
    assert entry.duration_ms is not None
    assert entry.level == ("debug" if method == "GET" and status < 400 else
                           "info" if status < 400 else
                           "warning" if status < 500 else "error")
    assert entry.outcome == ("ok" if status < 400 else
                             "refused" if status < 500 else "failed")


@pytest.mark.parametrize("method, path, headers, raw, wanted", [
    ("GET", "/", {}, None, ("GET", APP_FILE, 200, None)),
    ("GET", "/api/nothing/here", {}, None, ("GET", "-", 404, "not_found")),
    ("PATCH", "/api/names", {}, None,
     ("PATCH", "/api/names", 405, "method_not_allowed")),
    ("PUT", "/api/names", {"Origin": "http://evil.example"}, b"{}",
     ("PUT", "/api/names", 403, "origin_refused")),
    ("PUT", "/api/names", {"Content-Length": str(2 * 1024 * 1024)}, b"",
     ("PUT", "/api/names", 413, "too_large")),
    ("PUT", "/api/names", {}, b"{not json",
     ("PUT", "/api/names", 400, "not_json")),
], ids=["an app file", "an unknown route", "405", "403", "413", "not json"])
def test_every_refusal_records_one_request_entry(served, fake_log, method,
                                                 path, headers, raw, wanted):
    served.request(method, path, headers=headers, raw=raw)
    [entry] = recorded(fake_log, 1)
    assert (entry.fields["method"], entry.fields["route"],
            entry.fields["status"], entry.fields.get("kind")) == wanted
    assert entry.outcome == ("ok" if wanted[2] < 400 else "refused")


def test_a_host_refused_records_one_request_entry_and_not_the_host(
        served, fake_log):
    status, _ = exchange(served.server, "GET", "/api/names",
                         [("Host", "SENTINEL.example")])
    assert status == 421
    [entry] = recorded(fake_log, 1)
    assert (entry.fields["route"], entry.fields["status"],
            entry.fields["kind"]) == ("/api/names", 421, "host_refused")
    assert "SENTINEL" not in repr(fake_log.entries)


@pytest.mark.parametrize("method, path, headers", [
    ("GET", "/api/log", []),
    ("HEAD", "/api/log", []),
    ("GET", "/api/log?level=loud", []),
    ("GET", "/api/log/messages/m-1", []),
    ("GET", "/api/log/messages/", []),
    ("GET", "/api/log/nothing", []),
    ("POST", "/api/log", []),
    ("GET", "/api/log", [("Host", "evil.example")]),
], ids=["read", "head", "refused", "a message", "no id", "unknown", "405",
        "421"])
def test_the_logs_own_routes_record_nothing(served, fake_log, method, path,
                                            headers):
    if not headers:
        headers = [("Host", f"127.0.0.1:{served.server.address[1]}")]
    exchange(served.server, method, path, headers)
    served.request("GET", "/api/names")
    entries = recorded(fake_log, 1)
    time.sleep(0.05)
    assert [entry.fields["route"] for entry in requests(fake_log)] == \
        ["/api/names"]
    assert len(entries) == 1
