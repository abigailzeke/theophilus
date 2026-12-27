"""The Panel server port's adapter, over the MCP SDK's client, against a
made-up module that is a server of the SDK's own: what a panel of it holds of
a day, and by which word it says why that could not be read; and how it
follows the module, over a stream that is held open: what it tells of a
change, of a stream that ends, breaks or falls silent, and of a panel that
could not be read and then can, each by how often it says that something has
changed. Every pace is the test's own."""

import gc
import json
import socket
import threading
import time
from datetime import date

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
from theophilus.adapters.outbound.mcp_modules import McpPanels
from theophilus.module_list import Module
from theophilus.ports.module_server import (
    KEY_MISSING,
    KEY_REFUSED,
    NO_ANSWER,
    NOT_UNDERSTOOD,
)
from theophilus.ports.panel_server import (
    FAILED,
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


@pytest.fixture
def made(tmp_path):
    """A module with two panels."""
    module = MadeUp(tmp_path, panels=2).start()
    yield module
    module.stop()


class Told:
    """What an adapter told: how often that something has changed, how many
    panels were listed at each time that they were, and why each stream that
    was open broke."""

    def __init__(self):
        self.changed, self.listed, self.broke = 0, [], []
        self.threads = set()

    def change(self):
        self.changed += 1
        self.threads.add(threading.current_thread().name)


@pytest.fixture
def adapter():
    """Makes adapters, each with what it told, and ends each after the
    test."""
    adapters = []

    def make(module, key=lambda: ClientKey(KEY), within=PATIENCE,
             again=NEVER):
        told = Told()
        adapters.append(McpPanels(
            module, key, within, again, told.change,
            listed=told.listed.append, broke=told.broke.append))
        adapters[-1].told = told
        return adapters[-1]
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


# What a panel holds of a day.


def test_a_day_is_read_by_the_panels_own_template_in_one_request(
        made, adapter):
    first, other = made.panels
    server = adapter(made.module, host(made))
    assert isinstance(server, PanelServer)
    blocks = first.holds(DAY, "High tide", {
        "title": "Low tide", "time": "2027-04-15T08:00+02:00", "done": True})
    other.holds(DAY, "Paint the hull")
    assert server.read(offered(first), DAY) == Held(tuple(blocks))
    assert made.asked_by_host == ["resources/read"]
    # A day with nothing holds no block.
    assert server.read(offered(first), NEXT) == Held(())
    # Nothing was told of it, and the agent's key was not used.
    assert (server.told.changed, made.asked) == (0, [])


def test_the_hosts_key_is_asked_for_at_each_read(made, adapter):
    panel = offered(made.panels[0])
    server = adapter(made.module, host(made))
    assert server.read(panel, DAY) == Held(())
    made.new_host_key()
    assert server.read(panel, DAY) == Held(())


def test_a_key_that_the_module_refuses_is_refused(made, adapter):
    server = adapter(made.module, lambda: ClientKey(KEY))
    assert unread(server.read, offered(made.panels[0]), DAY) == (
        made.id, KEY_REFUSED, None)


@pytest.mark.parametrize("reason", [KEY_MISSING, KEY_REFUSED])
def test_a_key_that_cannot_be_read_is_told_and_the_module_is_not_asked(
        made, adapter, reason):
    def key():
        raise ClientKeyUnavailable("where it lies", reason=reason)
    assert unread(adapter(made.module, key).read, offered(made.panels[0]),
                  DAY) == (made.id, reason, None)
    assert made.asked_by_host == []


def test_a_module_that_is_stopped_does_not_answer_until_it_is_started_again(
        made, adapter):
    panel = offered(made.panels[0])
    server = adapter(made.module, host(made))
    made.stop()
    assert unread(server.read, panel, DAY) == (made.id, NO_ANSWER, None)
    made.start()
    assert server.read(panel, DAY) == Held(())


def test_a_module_that_says_nothing_is_missed_by_its_time(
        silent, adapter, caplog):  # noqa: F811
    server = adapter(silent, within=SHORT)
    for _ in range(3):
        assert unread(server.read, offered(Shown()), DAY) == (
            "silent", NO_ANSWER, None)
    server.close()
    gc.collect()
    assert caplog.records == []


def test_an_answer_that_is_later_than_its_time_is_none(made, adapter):
    late, other = made.panels
    late.late = True
    assert unread(adapter(made.module, host(made), within=SHORT).read,
                  offered(late), DAY) == (made.id, NO_ANSWER, None)
    # What is left of it is given up, and holds no connection.
    assert eventually(lambda: late.let_go) == 1
    assert adapter(made.module, host(made)).read(offered(other), DAY) == \
        Held(())


def test_a_store_that_cannot_be_used_is_told_with_the_modules_own_sentence(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost("Its disk is full. Make room.", "disk_full")
    assert unread(adapter(made.module, host(made)).read, offered(panel),
                  DAY) == (made.id, STORE_UNAVAILABLE,
                           "Its disk is full. Make room.")


def test_the_sentence_is_given_on_as_it_came_and_is_held_to_a_line_elsewhere(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost("Its disk is full.\nMake room.")
    assert unread(adapter(made.module, host(made)).read, offered(panel),
                  DAY) == (made.id, STORE_UNAVAILABLE,
                           "Its disk is full.\nMake room.")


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
    assert unread(adapter(made.module, host(made)).read, offered(panel),
                  DAY) == (made.id, FAILED, None)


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
    assert unread(adapter(made.module, host(made)).read, offered(panel),
                  DAY) == (made.id, NOT_UNDERSTOOD, None)


@pytest.mark.parametrize("day", [None, 3, "{", "made:up{+day,day}"], ids=repr)
def test_a_template_that_no_day_fills_is_not_understood(made, adapter, day):
    panel = made.panels[0]
    panel.says["day"] = day
    assert unread(adapter(made.module, host(made)).read, offered(panel),
                  DAY) == (made.id, NOT_UNDERSTOOD, None)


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
    assert unread(server.read, offered(Shown()), DAY) == (
        "other", NOT_UNDERSTOOD, None)
    assert caplog.records == []


def test_the_key_goes_to_the_module_and_to_no_proxy_of_the_environments(
        made, adapter, monkeypatch, silent):  # noqa: F811
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, silent.address)
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    assert adapter(made.module, host(made)).read(
        offered(made.panels[0]), DAY) == Held(())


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


def ends(made):
    made.stop()
    made.start()


def is_cut(made):
    made.cut()


@pytest.mark.parametrize("breaks", [ends, is_cut])
def test_a_stream_that_ends_or_is_cut_is_opened_again_and_told_once(
        made, adapter, breaks):
    server = followed(adapter, made, again=(0.5, *NEVER))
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
    assert unread(server.read, panel, DAY) == (made.id, NOT_UNDERSTOOD, None)
    assert "resources/read" not in made.asked_by_host
    other = adapter(made.module, host(made))
    other.begin()
    eventually(lambda: other.told.changed)
    assert unread(other.panels) == (made.id, NOT_UNDERSTOOD, None)
    made.stop()
    made.revision = "1"
    made.start()
    eventually(lambda: len(server.told.listed) == 2)
    assert server.read(panel, DAY) == Held(())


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
    assert unread(server.read, offered(panel), DAY)[1] == STORE_UNAVAILABLE
    # For as long as it is so nothing is told of it.
    eventually(lambda: made.asked_by_host.count("resources/read") > 3)
    assert server.told.changed == 1
    panel.fails = None
    assert eventually(lambda: server.told.changed == 2)
    # And it is read no more, as another's change shows, which comes after.
    reads = made.asked_by_host.count("resources/read")
    made.tell(made.panels[1])
    eventually(lambda: server.told.changed == 3)
    assert made.asked_by_host.count("resources/read") == reads


def test_a_reason_that_changes_is_told_and_what_comes_after_it(
        made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=AT_ONCE)
    unread(server.read, offered(panel), DAY)
    panel.fails = store_lost("Its disk is full. Make room.", "disk_full")
    assert eventually(lambda: server.told.changed == 2)
    panel.fails = None
    assert eventually(lambda: server.told.changed == 3)


def test_it_is_read_again_for_the_day_last_asked_for(made, adapter):
    panel = made.panels[0]
    asked, read = [], panel.read

    async def kept(uri):
        asked.append(uri[-10:])
        return await read(uri)
    panel.read = kept
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.2,))
    unread(server.read, offered(panel), DAY)
    unread(server.read, offered(panel), NEXT)
    eventually(lambda: len(asked) > 3)
    assert asked[:2] == [DAY.isoformat(), NEXT.isoformat()]
    assert set(asked[2:]) == {NEXT.isoformat()}


def test_a_read_in_between_counts_as_one_of_these(made, adapter):
    """So that whoever reads first finds it, and every other is told."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made)
    unread(server.read, offered(panel), DAY)
    unread(server.read, offered(panel), DAY)
    assert server.told.changed == 1
    panel.fails = None
    assert server.read(offered(panel), DAY) == Held(())
    assert eventually(lambda: server.told.changed) == 2
    assert server.read(offered(panel), DAY) == Held(())
    assert server.told.changed == 2


def test_each_read_of_it_takes_the_next_wait(made, adapter):
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(PATIENCE * 10, 0.01, *NEVER))
    unread(server.read, offered(panel), DAY)
    # The first wait is past any patience, and the second read ends it.
    unread(server.read, offered(panel), DAY)
    assert eventually(
        lambda: made.asked_by_host.count("resources/read") == 3)
    assert server.told.changed == 1


def test_while_the_stream_is_broken_nothing_is_read_again(made, adapter):
    """Since it is told once the stream is open again."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.3, *NEVER))
    unread(server.read, offered(panel), DAY)
    made.stop()
    assert eventually(lambda: server.told.changed == 2)
    made.start()
    assert unread(server.read, offered(panel), DAY)[1] == STORE_UNAVAILABLE
    panel.fails = None
    assert server.read(offered(panel), DAY) == Held(())
    assert (server.told.changed, server.told.broke) == (2, [NO_ANSWER])


def test_what_could_not_be_read_before_a_break_is_nothing_after_it(
        made, adapter):
    """The opening was said, and what a read then finds is no news."""
    panel = made.panels[0]
    panel.fails = store_lost()
    server = followed(adapter, made, again=(0.05, *NEVER))
    unread(server.read, offered(panel), DAY)
    eventually(lambda: made.asked_by_host.count("resources/read") == 2)
    made.cut()
    assert eventually(lambda: server.told.changed == 2)
    panel.fails = None
    assert server.read(offered(panel), DAY) == Held(())
    assert server.told.changed == 2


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
    assert unread(server.read, offered(made.panels[0]), DAY)[1] == KEY_MISSING
    made.host_key_file.write_text(key)
    assert eventually(lambda: server.told.changed == 2)
    assert server.told.broke == []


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
    unread(server.read, offered(panel), DAY)
    unread(server.read, offered(late), DAY)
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
    reading = threading.Thread(
        target=lambda: found.append(unread(server.read, offered(panel), DAY)))
    reading.start()
    eventually(lambda: made.asked_by_host)
    server.close()
    reading.join(PATIENCE)
    assert found == [(made.id, NO_ANSWER, None)]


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
