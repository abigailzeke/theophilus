"""The dashboard's routes, over real HTTP: GET /api/dashboard, which gives
the panels as the Dashboard joins them; PUT /api/dashboard/<id>, which
shows, hides or resizes one; and PUT /api/dashboard, which puts them in an
order, each refusal by its own case; all held to the checks of every other
route, and none with a word of a panel in the log. The Dashboard is the
real one, over the definitions that ship, tools made up here, and a file of
its own."""

import json
import os
import re
from functools import partial
from urllib.parse import quote

import pytest

from fakes import FakeLog
from log_support import eventually, requests_logged
from test_api_server import World
from theophilus.adapters.inbound.api_server import (
    DASHBOARD,
    NOTICE_HEADER,
    NOTICED_READS,
    PANEL,
    ROUTES,
)
from theophilus.dashboard import Dashboard, fill, no_modules
from theophilus.dashboard_file import FILE_NAME, DashboardFile
from theophilus.notices import NoticeBoard
from theophilus.panel_blocks import Given, NotFilled
from theophilus.panel_definitions import SIZES, shipped
from theophilus.ports.log import refused
from theophilus.recording import Recorder
from theophilus.tool_registry import (
    ACCOUNT,
    CONNECTED,
    Entry,
    kind_and_name,
)
from theophilus.tool_sources import unseen
from theophilus.user_settings import SettingsUnreadable

MAIL = "account:claude.ai Example Mail"
# A word of a panel, which no log entry may hold.
WORD = "Zanzibar"
LINE = {"kind": "text", "text": f"{WORD} at nine."}


class Panels(World):
    """The API server with a real Dashboard, whose file is in folder."""

    def __init__(self, folder):
        self.log = FakeLog()
        self.folder = folder
        self.tools = [Entry(MAIL, ACCOUNT, "Example Mail", CONNECTED)]
        recorder = Recorder(self.log)
        super().__init__([], log=self.log, notices=NoticeBoard(first=0),
                         dashboard=Dashboard(
            shipped(kind_and_name), registry=lambda: self.tools,
            unseen=unseen,
            choices=recorder.proxy(DashboardFile(folder), "api_server",
                                   "dashboard"),
            modules=no_modules, fill=recorder.filling(partial(fill, {
                "own": lambda definition, tool: self.own(definition),
                "tool": lambda definition, tool: Given([])}))))

    def own(self, definition):
        return Given([LINE] if definition.id != "memory" else [],
                     34 if definition.count else None)

    def panels(self):
        status, _, body = self.request("GET", "/api/dashboard")
        assert status == 200, body
        return body["panels"]

    def show(self, panel, shown, **given):
        return self.request("PUT", f"/api/dashboard/{quote(panel, safe='')}",
                            {"shown": shown}, **given)

    def resize(self, panel, size, **given):
        return self.request("PUT", f"/api/dashboard/{quote(panel, safe='')}",
                            {"size": size}, **given)

    def arrange(self, *order, **given):
        return self.request("PUT", "/api/dashboard", {"order": order},
                            **given)

    def logged(self, name):
        return [entry for entry in self.log.entries
                if (entry.component, entry.name) == ("dashboard", name)]


@pytest.fixture
def world(tmp_path):
    made = Panels(tmp_path)
    yield made
    made.server.stop()
    assert made.log.refused == []


def test_the_dashboard_is_read_again_on_a_notice_as_the_other_reads_are(
        world):
    assert ROUTES[DASHBOARD] == ("GET", "PUT")
    assert ROUTES[PANEL] == ("PUT",)
    assert DASHBOARD in NOTICED_READS
    world.server.notices.announce("panels")
    _, headers, _ = world.request("GET", "/api/dashboard")
    assert headers[NOTICE_HEADER] == "1"
    assert headers["Content-Type"] == "application/json"
    assert headers["Cache-Control"] == "no-store"


def test_every_panel_is_given_the_hidden_among_them(world):
    assert world.panels() == [
        {"id": "queue", "title": "Work queue", "mark": "queue", "lead": None,
         "size": "wide", "rows": 3, "tool": None, "kind": None,
         "state": None, "shown": True, "failure": None, "count": 34,
         "as_of": None, "blocks": [LINE]},
        {"id": "memory", "title": "Memory", "mark": "memory", "lead": None,
         "size": "small", "rows": None, "tool": None, "kind": None,
         "state": None, "shown": True, "failure": None, "count": None,
         "as_of": None, "blocks": []},
        {"id": "context", "title": "Context", "mark": "context",
         "lead": None, "size": "small", "rows": None, "tool": None,
         "kind": None, "state": None, "shown": True, "failure": None,
         "count": None, "as_of": None, "blocks": [LINE]},
        {"id": "usage", "title": "Usage", "mark": "usage", "lead": None,
         "size": "small", "rows": None, "tool": None, "kind": None,
         "state": None, "shown": True, "failure": None, "count": None,
         "as_of": None, "blocks": [LINE]},
        {"id": "subagents", "title": "Subagents", "mark": "subagents",
         "lead": "title", "size": "small", "rows": None, "tool": None,
         "kind": None, "state": None, "shown": True, "failure": None,
         "count": None, "as_of": None, "blocks": [LINE]},
        {"id": "files", "title": "Recent files", "mark": "files",
         "lead": "picture", "size": "wide", "rows": None, "tool": None,
         "kind": None, "state": None, "shown": True, "failure": None,
         "count": None, "as_of": None, "blocks": [LINE]},
        {"id": MAIL, "title": "Example Mail", "mark": "tool", "lead": None,
         "size": "small", "rows": None, "tool": MAIL, "kind": "account",
         "state": "connected", "shown": False, "failure": None,
         "count": None, "as_of": None, "blocks": []}]


def test_a_panel_is_shown_and_hidden_and_the_dashboard_given_back(world):
    status, _, body = world.show(MAIL, True)
    assert status == 200 and body == {"panels": world.panels()}
    assert [panel["shown"] for panel in body["panels"]] == [True] * 7
    status, _, body = world.show("usage", False)
    assert [(panel["shown"], panel["blocks"]) for panel in body["panels"]
            ][3] == (False, [])
    kept = json.loads((world.folder / FILE_NAME).read_text())
    assert kept["shown"] == {MAIL: True, "usage": False}


@pytest.mark.parametrize("size", SIZES)
def test_a_panel_is_resized_and_the_dashboard_given_back(world, size):
    before = world.panels()
    status, headers, body = world.resize(MAIL, size)
    assert status == 200 and body == {"panels": world.panels()}
    assert headers["Cache-Control"] == "no-store"
    assert body["panels"] == [
        {**panel, "size": size} if panel["id"] == MAIL else panel
        for panel in before]
    assert json.loads((world.folder / FILE_NAME).read_text()) == {
        "version": 1, "shown": {}, "size": {MAIL: size}}
    assert world.server.notices.number() == 1


@pytest.mark.parametrize("body", [
    None, True, [], ["size"], {}, {"shown": 1}, {"shown": None},
    {"shown": "true"}, {"on": True}, {"shown": True, "id": "memory"},
    {"size": "Wide"}, {"size": "enormous"}, {"size": ""}, {"size": None},
    {"size": 2}, {"size": True}, {"size": ["wide"]}, {"size": {}},
    {"size": "wide", "id": "memory"},
    # Two choices are two requests, so that neither is half kept.
    {"shown": True, "size": "wide"}, {"shown": True, "size": "enormous"},
    {"shown": 1, "size": "wide"}], ids=json.dumps)
def test_a_body_of_another_shape_is_refused_and_nothing_kept(world, body):
    status, _, data = world.request("PUT", "/api/dashboard/memory",
                                    raw=json.dumps(body).encode())
    assert (status, data) == (400, {
        "error": "bad_request",
        "message": "The body is a JSON object with exactly one of shown, "
                   "which is true or false, and size, which is small, wide "
                   "or tall."})
    assert not (world.folder / FILE_NAME).exists()
    assert world.server.notices.number() == 0


def test_the_panels_are_put_in_an_order_and_the_dashboard_given_back(world):
    status, headers, body = world.arrange("files", MAIL)
    assert status == 200 and body == {"panels": world.panels()}
    assert headers["Cache-Control"] == "no-store"
    assert [(panel["id"], panel["shown"]) for panel in body["panels"]] == [
        ("files", True), (MAIL, False), ("queue", True), ("memory", True),
        ("context", True), ("usage", True), ("subagents", True)]
    assert json.loads((world.folder / FILE_NAME).read_text()) == {
        "version": 1, "shown": {}, "order": ["files", MAIL]}
    assert world.server.notices.number() == 1
    # Showing or hiding one moves none.
    _, _, body = world.show("usage", False)
    assert [panel["id"] for panel in body["panels"]] == [
        "files", MAIL, "queue", "memory", "context", "usage", "subagents"]
    assert [panel["id"] for panel in world.arrange()[2]["panels"]] == [
        "queue", "memory", "context", "usage", "subagents", "files", MAIL]


@pytest.mark.parametrize("body", [
    None, True, [], {}, ["memory"], {"order": None}, {"order": "memory"},
    {"order": {"memory": 1}}, {"order": ["memory", 1]},
    {"order": ["memory", None]}, {"order": [["memory"]]},
    {"order": ["memory", "usage", "memory"]}, {"panels": ["memory"]},
    {"order": ["memory"], "shown": True}], ids=json.dumps)
def test_an_order_of_another_shape_is_refused_and_nothing_kept(world, body):
    status, _, data = world.request("PUT", "/api/dashboard",
                                    raw=json.dumps(body).encode())
    assert (status, data) == (400, {
        "error": "bad_request", "message": "The body is a JSON object with "
                                           "exactly order, a list of panels' "
                                           "IDs, each once."})
    assert not (world.folder / FILE_NAME).exists()
    assert world.server.notices.number() == 0


def test_an_order_with_an_id_no_panel_has_is_refused_and_not_logged(world):
    status, _, data = world.arrange("memory", f"connection:{WORD}")
    assert (status, data) == (404, {
        "error": "unknown_panel",
        "message": "No panel has one of those IDs now."})
    assert not (world.folder / FILE_NAME).exists()
    assert world.server.notices.number() == 0
    assert requests_logged(world.log) == ["PUT /api/dashboard 404"]
    assert WORD not in repr(world.log.entries)


@pytest.mark.parametrize("path", [
    f"/api/dashboard/{WORD}", "/api/dashboard/", "/api/dashboard/%FF",
    "/api/dashboard/memory%00", "/api/dashboard/Memory",
    f"/api/dashboard/account%3Aclaude.ai%20{WORD}"])
@pytest.mark.parametrize("body", [{"shown": True}, {"size": "wide"}],
                         ids=json.dumps)
def test_an_id_no_panel_has_is_refused_kept_nowhere_and_not_logged(
        world, path, body):
    status, _, data = world.request("PUT", path, body)
    assert (status, data) == (404, {"error": "unknown_panel",
                                    "message": "No panel has that ID now."})
    assert not (world.folder / FILE_NAME).exists()
    assert world.server.notices.number() == 0
    assert requests_logged(world.log) == ["PUT /api/dashboard/<id> 404"]
    assert WORD not in repr(world.log.entries)


@pytest.mark.parametrize("method, path, allowed", [
    ("DELETE", "/api/dashboard", "GET, PUT"),
    ("HEAD", "/api/dashboard", "GET, PUT"),
    ("POST", "/api/dashboard", "GET, PUT"),
    ("GET", "/api/dashboard/memory", "PUT"),
    ("DELETE", "/api/dashboard/memory", "PUT")])
def test_each_route_takes_its_own_methods_alone(world, method, path,
                                               allowed):
    status, headers, _ = world.request(method, path)
    assert (status, headers["Allow"]) == (405, allowed)


def test_all_are_held_to_the_host_and_the_writes_to_the_origin(world):
    elsewhere = {"Host": "elsewhere.example"}
    another = {"Origin": "https://attacker.example"}
    assert world.request("GET", "/api/dashboard", headers=elsewhere)[0] == 421
    assert world.show("memory", False, headers=elsewhere)[0] == 421
    assert world.show("memory", False, headers=another)[0] == 403
    assert world.resize("memory", "wide", headers=elsewhere)[0] == 421
    assert world.resize("memory", "wide", headers=another)[0] == 403
    assert world.arrange("memory", headers=elsewhere)[0] == 421
    assert world.arrange("memory", headers=another)[0] == 403
    assert not (world.folder / FILE_NAME).exists()


def test_a_settings_file_that_cannot_be_read_is_said_as_everywhere(world):
    def broken():
        raise SettingsUnreadable(world.folder / "settings.json", "is broken")
    world.server.dashboard._registry = broken
    status, _, data = world.request("GET", "/api/dashboard")
    assert (status, data["error"]) == (500, "settings_unreadable")


def test_a_choice_that_cannot_be_kept_fails_and_announces_nothing(world):
    (world.folder / FILE_NAME).mkdir()
    for status, _, data in (world.show("memory", False),
                            world.resize("memory", "wide"),
                            world.arrange("memory")):
        assert (status, data["error"]) == (500, "failed")
        assert str(world.folder) not in data["message"]
    assert world.server.notices.number() == 0


def test_a_file_that_cannot_be_read_once_is_kept_and_says_failed(
        world, monkeypatch):
    world.show("usage", False)
    kept = (world.folder / FILE_NAME).read_bytes()
    number = world.server.notices.number()
    opening = os.open

    def failing(path, flags, *given, **named):
        if path == world.folder / FILE_NAME:
            raise OSError(5, "Input/output error")
        return opening(path, flags, *given, **named)
    monkeypatch.setattr(os, "open", failing)
    status, _, data = world.show("memory", False)
    monkeypatch.undo()
    assert (status, data) == (500, {"error": "failed",
                                    "message": "Something went wrong."})
    assert (world.folder / FILE_NAME).read_bytes() == kept
    assert world.server.notices.number() == number


def test_a_file_of_a_newer_version_is_kept_and_the_choice_refused(world):
    newer = b'{"version": 2, "shown": {"usage": false}, "interval": 15}'
    (world.folder / FILE_NAME).write_bytes(newer)
    assert [panel["shown"] for panel in world.panels()][:4] == [True] * 4
    for status, _, data in (world.show("memory", False),
                            world.resize("memory", "wide"),
                            world.arrange("memory")):
        assert (status, data) == (409, {
            "error": "newer_version",
            "message": "These choices were saved by a newer version of "
                       "Theophilus, and this version cannot change them."})
    assert (world.folder / FILE_NAME).read_bytes() == newer
    assert world.server.notices.number() == 0
    for name in ("show", "resize", "arrange"):
        [entry] = world.logged(f"dashboard.{name}")
        assert (entry.level, entry.outcome, entry.fields["reason"]) == (
            "warning", "ChoiceRefused", "newer_version")


# The log.


def test_a_choice_is_logged_by_the_panels_id_and_what_was_chosen(world):
    world.show(MAIL, True)
    [entry] = world.logged("dashboard.show")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "info", "ok", {"caller": "api_server", "panel": MAIL, "on": True})
    assert requests_logged(world.log) == ["PUT /api/dashboard/<id> 200"]
    # A file that was read, or is missing, leaves no entry of its reading.
    assert world.logged("dashboard.read") == []


def test_a_size_is_logged_by_the_panels_id_and_the_size(world):
    assert world.resize(MAIL, "tall")[0] == 200
    [entry] = world.logged("dashboard.resize")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "info", "ok", {"caller": "api_server", "panel": MAIL,
                       "size": "tall"})
    assert requests_logged(world.log) == ["PUT /api/dashboard/<id> 200"]


def test_an_order_is_logged_by_how_many_it_names_and_none_of_their_ids(
        world):
    assert world.arrange(MAIL, "usage", "memory")[0] == 200
    [entry] = world.logged("dashboard.arrange")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "info", "ok", {"caller": "api_server", "count": 3})
    assert requests_logged(world.log) == ["PUT /api/dashboard 200"]
    kept = [entry for entry in world.log.entries
            if entry.name != "panel_filled"]
    assert "Example Mail" not in repr(kept) and "usage" not in repr(kept)


def test_a_file_that_counts_as_no_choice_is_logged_with_why(world):
    (world.folder / FILE_NAME).write_text(f'{{"{WORD}": 1}}')
    assert [panel["shown"] for panel in world.panels()] == [
        True, True, True, True, True, True, False]
    [entry] = world.logged("dashboard.read")
    assert (entry.level, dict(entry.fields)) == (
        "warning", {"caller": "api_server", "reason": "not_choices"})


def test_each_panel_filled_is_logged_and_never_a_word_of_it(world):
    assert WORD in json.dumps(world.panels())
    eventually(lambda: requests_logged(world.log))
    filled = world.logged("panel_filled")
    assert [(entry.level, entry.outcome, dict(entry.fields))
            for entry in filled] == [
        ("debug", "ok", {"panel": panel, "dropped": 0})
        for panel in ("queue", "memory", "context", "usage", "subagents",
                      "files")]
    assert all(entry.duration_ms is not None for entry in filled)
    assert WORD not in repr(world.log.entries)


def test_what_does_not_fit_and_what_cannot_be_filled_are_logged(world):
    def own(definition):
        if definition.id == "memory":
            raise RuntimeError(f"{WORD} is not here")
        return Given([LINE, {"kind": "text", "text": f"{WORD}\n"}, WORD])
    world.own = own
    _, first, second, *_ = world.panels()
    assert (first["blocks"], first["failure"]) == ([], "failed")
    assert (second["blocks"], second["failure"]) == ([LINE], None)
    _, memory, context, *_ = world.logged("panel_filled")
    assert (memory.level, memory.outcome, memory.fields["panel"]) == (
        "error", "RuntimeError", "memory")
    # Where it failed, as any other unexpected failure is logged: by each
    # frame's file, line and function, the last the one that raised.
    assert set(memory.fields) == {"panel", "trace"}
    assert re.fullmatch(r"(?:[\w.]+:\d+ in [\w<>]+\n?)+",
                        memory.fields["trace"])
    assert memory.fields["trace"].splitlines()[-1].startswith(
        "test_api_server_dashboard.py:")
    assert (context.level, context.outcome, dict(context.fields)) == (
        "warning", "ok", {"panel": "context", "dropped": 2})
    assert WORD not in repr(world.log.entries)


def test_a_count_that_is_dropped_is_logged_with_what_else_was(world):
    world.own = lambda definition: Given(
        [LINE, WORD], -1 if definition.count else None)
    assert world.panels()[0]["count"] is None
    asking, _, other, *_ = world.logged("panel_filled")
    assert [(entry.level, dict(entry.fields)) for entry in (asking, other)
            ] == [("warning", {"panel": "queue", "dropped": 2}),
                  ("warning", {"panel": "context", "dropped": 1})]


def test_a_panel_whose_failure_is_expected_is_logged_with_no_trace(world):
    def own(definition):
        raise NotFilled("memory_unavailable")
    world.own = own
    assert world.panels()[1]["failure"] == "memory_unavailable"
    entry = world.logged("panel_filled")[1]
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "warning", "NotFilled", {"panel": "memory",
                                 "reason": "memory_unavailable"})


def test_why_a_panel_could_not_be_filled_is_logged_with_its_cause(world):
    def own(definition):
        raise NotFilled("service_unavailable", "store_unavailable", WORD)
    world.own = own
    assert world.panels()[1]["why"] == WORD
    entry = world.logged("panel_filled")[1]
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "warning", "NotFilled", {
            "panel": "memory", "reason": "service_unavailable",
            "cause": "store_unavailable"})


def test_a_panels_id_longer_than_a_name_is_cut_in_the_log(world):
    id = f"account:claude.ai {'x' * 300}"
    world.tools = [Entry(id, ACCOUNT, "x" * 300, CONNECTED)]
    assert world.show(id, True)[0] == 200
    [entry] = world.logged("dashboard.show")
    assert len(entry.fields["panel"]) <= 200 and refused(entry) is None
    assert world.panels()[-1]["id"] == id
