"""The dashboard on the whole path: the composition root on a temporary
directory, a real memory, and the provider's adapter replaying a recording
of Claude Code through the fake runner of test_claude_code.py, its events
given the servers, the tools and the week's usage a run with the
connectors on names. What GET /api/dashboard gives on a server just
started, after a run, and after a restart, which keeps what was chosen and
the week's usage and forgets the servers' states; that reading it starts
no run and records nothing in the memory; that the context's panel holds
the numbers GET /api/messages gives, at every moment of a session; what time
each of these two readings is of, by its run's clock and by its reply's own
time, whatever happens to the server or its clock since; and that no word of
a panel and no key of a server reaches an answer or the log.
Every name is made up."""

import itertools
import json
import os
import threading
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from importlib import resources
from urllib.parse import quote

import pytest

from clocks import FRIDAY, running_from
from fakes import FakeLog
from files_support import png
from first_words_support import WordsRefused, first_words_ended
from log_support import eventually
from test_claude_code import (
    PROMPT,
    SCHEMA,
    FakeRunner,
    changed,
    recorded,
)
from test_claude_code_usage import carrying, week_of
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import entries, named
from test_recording_ports import members
from theophilus import panel_definitions
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.adapters.outbound.sqlite_conversation import (
    SqliteConversation,
)
from theophilus.adapters.outbound.sqlite_log import SqliteLog
from theophilus.adapters.outbound.usage_file import FILE_NAME as USAGE_FILE
from theophilus.composition import Theophilus
from theophilus.dashboard_file import FILE_NAME, DashboardFile
from theophilus.ports.conversation import ConversationUnavailable
from theophilus.ports.log import LogUnavailable
from theophilus.ports.memory import Message
from theophilus.ports.notices import PANELS, SESSION
from theophilus.recording import TABLES
from theophilus.tool_registry import KINDS, tool_id

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
MAIL = "account:claude.ai Example Mail"
BOARD = "account:claude.ai Example Board"
RESETS = int((FRIDAY + timedelta(days=3)).timestamp())

SERVERS = [
    {"name": "theophilus", "status": "connected", "source": "dynamic"},
    {"name": "fares", "status": "failed", "source": "dynamic"},
    {"name": "claude.ai Example Mail", "status": "connected",
     "source": "claudeai"},
    {"name": "claude.ai Example Board", "status": "needs-auth",
     "source": "claudeai"}]
RUN_TOOLS = ["Bash", "Read", "mcp__theophilus__approve",
             "mcp__theophilus__present_file",
             "mcp__theophilus__search_memory",
             "mcp__claude_ai_Example_Mail__get_thread",
             "mcp__claude_ai_Example_Mail__search_threads"]


def a_run(servers=SERVERS):
    """A message's run that names servers and RUN_TOOLS as it starts, the
    permission tool among them, and reports the week's usage."""
    def change(event):
        if event.get("type") == "system" and event.get("subtype") == "init":
            event.update(mcp_servers=servers, tools=RUN_TOOLS)
        if event["type"] == "rate_limit_event":
            event["rate_limit_info"] = week_of(utilization=0.37,
                                               resetsAt=RESETS)
    return changed("message-usage", change)


def begun(tmp_path, started, *runs, memory_runner=None, clock=None, **given):
    """A Theophilus started with runs to replay, on a held Friday or on
    clock, and its runner, which starts the memory's own runs too, so that
    none is started unseen, unless memory_runner is given."""
    runner = FakeRunner(*runs)
    return started(placed(tmp_path, **given),
                   held=clock or running_from(FRIDAY),
                   runner=WordsRefused(runner),
                   memory_runner=memory_runner), runner


def answered(theophilus):
    """The names confirmed, and one message sent and answered."""
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": "m-1", "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")


def panels(theophilus):
    """The dashboard's panels, by their IDs."""
    status, body = request(theophilus, "GET", "/api/dashboard")
    assert status == 200, body
    return {panel["id"]: panel for panel in body["panels"]}


def show(theophilus, panel, shown):
    status, body = request(theophilus, "PUT",
                           f"/api/dashboard/{quote(panel, safe='')}",
                           {"shown": shown})
    assert status == 200, body
    return {each["id"]: each for each in body["panels"]}


def resize(theophilus, panel, size):
    status, body = request(theophilus, "PUT",
                           f"/api/dashboard/{quote(panel, safe='')}",
                           {"size": size})
    assert status == 200, body
    return {each["id"]: each for each in body["panels"]}


def added(theophilus, name):
    assert request(theophilus, "POST", "/api/connections", {
        "name": name, "command": "/opt/hidden-place/uvx",
        "args": ["--token", "hidden-argument"],
        "env": {"HIDDEN_NAME": "hidden-value"}})[0] == 200


def output(theophilus, name, minutes=0):
    """A file the agent wrote under outputs/, `minutes` after FRIDAY."""
    folder = theophilus.configuration.workspace / "outputs"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text("# Plan")
    at = (FRIDAY + timedelta(minutes=minutes)).timestamp()
    os.utime(folder / name, (at, at))


BUILT_IN = [f"built-in:{name}" for name in (
    "Read", "Write", "Edit", "Glob", "Grep", "Bash", "WebSearch", "WebFetch",
    "ToolSearch")]


def test_every_member_of_the_dashboards_file_has_its_describer():
    table = TABLES["dashboard"]
    assert table.interface is DashboardFile and table.own
    assert members(DashboardFile) == sorted(table.members) == \
        ["arrange", "read", "resize", "show"]


def test_a_server_just_started_has_its_own_panels_and_says_what_it_lacks(
        tmp_path, started):
    theophilus, runner = begun(tmp_path, started)
    given = panels(theophilus)
    assert list(given) == ["queue", "memory", "context", "usage",
                           "subagents", "files", "own:theophilus", *BUILT_IN]
    assert [given[id]["blocks"] for id in (
        "queue", "memory", "context", "usage", "subagents", "files")] == [
        [{"kind": "text", "text": "Nothing waiting."}],
        [{"kind": "status", "tone": "waiting", "text": "Not updated yet",
          "note": "Next update",
          "time": (FRIDAY.replace(hour=4) + timedelta(days=1)
                   ).isoformat(timespec="seconds")}],
        [{"kind": "text", "text": "No reading yet."}],
        [{"kind": "text", "text": "No reading yet."}],
        [{"kind": "text", "text": "No recent subagents."}],
        [{"kind": "text", "text": "No files yet."}]]
    assert all(panel["failure"] is None for panel in given.values())
    assert [id for id, panel in given.items() if panel["shown"]] == [
        "queue", "memory", "context", "usage", "subagents", "files"]
    # The Tool server is registered from its own table, and no run has
    # named it yet; the built-in tools are in every run.
    assert given["own:theophilus"]["state"] == "not seen"
    assert {given[id]["state"] for id in BUILT_IN} == {"connected"}
    assert runner.starts == []


def test_a_definitions_tool_has_an_id_that_the_registry_reads(
        tmp_path, started, monkeypatch):
    # The definitions that ship, the ones after the first showing a tool of
    # their own, of one kind each, that nothing names.
    file = tmp_path / "definitions.json"
    data = json.loads((resources.files("theophilus") /
                       panel_definitions.DEFINITIONS).read_text())
    monkeypatch.setattr(panel_definitions, "DEFINITIONS", str(file))
    for definition, kind in zip(data["panels"][1:1 + len(KINDS)], KINDS,
                                strict=True):
        definition["tool"] = tool_id(kind, "nowhere")
    file.write_text(json.dumps(data))
    theophilus, _ = begun(tmp_path / "one", started)
    given = [*panels(theophilus).values()][:1 + len(KINDS)]
    assert [(panel["kind"], panel["state"]) for panel in given] == [
        (None, None), *((kind, "not seen") for kind in KINDS)]
    # By an ID of no kind there is, none is made.
    data["panels"][1]["tool"] = "nowhere"
    file.write_text(json.dumps(data))
    with pytest.raises(panel_definitions.DefinitionRefused,
                       match="memory: its tool is a tool's ID"):
        Theophilus(placed(tmp_path / "two"), log=FakeLog())


def test_a_run_gives_the_tools_their_states_and_the_usage_its_share(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    output(theophilus, "plan.md")
    output(theophilus, "days.md", 5)
    given = panels(theophilus)
    assert list(given) == ["queue", "memory", "context", "usage",
                           "subagents", "files", "own:theophilus",
                           "connection:fares", MAIL, BOARD, *BUILT_IN]
    assert {id: (given[id]["title"], given[id]["state"]) for id in (
        "own:theophilus", "connection:fares", MAIL, BOARD)} == {
        "own:theophilus": ("Theophilus", "connected"),
        "connection:fares": ("fares", "failed"),
        MAIL: ("Example Mail", "connected"),
        BOARD: ("Example Board", "needs sign-in")}
    # Each kind of tool there is, and the server's own panel, of none.
    assert [given[id]["kind"] for id in (
        "usage", "own:theophilus", "connection:fares", MAIL,
        "built-in:Read")] == [None, "own", "connection", "account",
                              "built-in"]
    assert given["usage"]["blocks"] == [{
        "kind": "meter", "label": "Week", "share": 0.37,
        "resets_at": datetime.fromtimestamp(
            RESETS, timezone.utc).isoformat()}]
    assert [item["title"] for item in given["files"]["blocks"][0]["items"]
            ] == ["days.md", "plan.md"]


@pytest.mark.parametrize("panel, blocks", [
    (MAIL, [{"kind": "text", "text": "2 tools"}]),
    # Its tools are the agent's five, from its own table: this run lists the
    # permission tool too, which no recorded run of Claude Code does.
    ("own:theophilus", [{"kind": "text", "text": "5 tools"}]),
    ("built-in:Read", [{"kind": "text", "text": "1 tool"}]),
    # What a connector that needs a sign-in offers is not known.
    (BOARD, [])])
def test_a_tools_panel_shown_says_how_many_tools_it_offers(
        tmp_path, started, panel, blocks):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    before = theophilus.notices.number()
    given = show(theophilus, panel, True)[panel]
    assert (given["shown"], given["blocks"]) == (True, blocks)
    assert theophilus.notices.number() == before + 1


def test_a_restart_keeps_what_was_chosen_and_the_usage_and_no_servers_state(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    for panel, shown in ((MAIL, True), ("connection:fares", True),
                         ("memory", False)):
        show(theophilus, panel, shown)
    assert json.loads((theophilus.configuration.settings_dir / FILE_NAME)
                      .read_text())["shown"] == {
        MAIL: True, "connection:fares": True, "memory": False}
    theophilus.stop()
    again, _ = begun(tmp_path, started)
    given = panels(again)
    assert BOARD not in given
    assert [(given[id]["title"], given[id]["kind"], given[id]["state"],
             given[id]["shown"], given[id]["blocks"])
            for id in (MAIL, "connection:fares")] == [
        ("Example Mail", "account", "not seen", True, []),
        ("fares", "connection", "not seen", True, [])]
    assert (given["memory"]["shown"], given["memory"]["blocks"]) == \
        (False, [])
    assert given["usage"]["blocks"] == [{
        "kind": "meter", "label": "Week", "share": 0.37,
        "resets_at": datetime.fromtimestamp(
            RESETS, timezone.utc).isoformat()}]


def arrange(theophilus, *order):
    """The IDs of the dashboard's panels, once they are put in order."""
    status, body = request(theophilus, "PUT", "/api/dashboard",
                           {"order": order})
    assert status == 200, body
    return [panel["id"] for panel in body["panels"]]


def test_a_restart_keeps_every_size_that_was_chosen(tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    show(theophilus, "connection:fares", True)
    # One defined, one of a connection, and one that is hidden and that no
    # run has named after the restart.
    chosen = {"usage": "tall", "connection:fares": "wide", BOARD: "tall"}
    for panel, size in chosen.items():
        assert resize(theophilus, panel, size)[panel]["size"] == size
    theophilus.stop()
    again, _ = begun(tmp_path, started, a_run())
    given = panels(again)
    assert BOARD not in given
    assert {id: given[id]["size"] for id in (
        "queue", "usage", "connection:fares", "own:theophilus")} == {
        "queue": "wide", "usage": "tall", "connection:fares": "wide",
        "own:theophilus": "small"}
    status, stream = request(again, "POST", "/api/messages",
                             {"id": "m-2", "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")
    assert panels(again)[BOARD]["size"] == "tall"


def test_a_connectors_place_waits_for_the_run_that_names_it_again(tmp_path,
                                                                  started):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    assert arrange(theophilus, "files", BOARD, "memory")[:4] == \
        ["files", BOARD, "memory", "queue"]
    theophilus.stop()
    # It is hidden, so nothing names it after the restart. Meanwhile the
    # panels are arranged by an App that has not heard of it.
    again, _ = begun(tmp_path, started, a_run())
    assert BOARD not in panels(again)
    status, body = request(again, "PUT", "/api/dashboard",
                           {"order": ["memory", BOARD]})
    assert (status, body["error"]) == (404, "unknown_panel")
    assert arrange(again, "usage", "files", "memory")[:4] == \
        ["usage", "files", "memory", "queue"]
    status, stream = request(again, "POST", "/api/messages",
                             {"id": "m-2", "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")
    assert list(panels(again))[:5] == ["usage", "files", BOARD, "memory",
                                       "queue"]


def test_an_order_of_another_shape_leaves_one_entry_and_no_failed_read(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started)
    file = theophilus.configuration.settings_dir / FILE_NAME
    file.write_text('{"version": 1, "shown": {"usage": false}, '
                    '"order": ["Zanzibar", "Zanzibar"]}')
    for _ in range(3):
        given = panels(theophilus)
        assert list(given)[:6] == ["queue", "memory", "context", "usage",
                                   "subagents", "files"]
        assert given["usage"]["shown"] is False
    # Shown or hidden, a panel leaves the order as it is, and it is met
    # again.
    show(theophilus, "memory", False)
    eventually(lambda: named(theophilus, "dashboard", "dashboard.show"))
    [entry] = named(theophilus, "dashboard", "order_ignored")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "warning", None, {})
    assert named(theophilus, "dashboard", "dashboard.read") == []


def test_sizes_of_another_shape_leave_one_entry_and_no_failed_read(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started)
    file = theophilus.configuration.settings_dir / FILE_NAME
    file.write_text('{"version": 1, "shown": {"usage": false}, '
                    '"order": ["files"], "size": {"usage": "Zanzibar", '
                    '"files": 3}}')
    for _ in range(3):
        given = panels(theophilus)
        assert next(iter(given)) == "files"
        assert given["usage"]["shown"] is False
        assert (given["usage"]["size"], given["files"]["size"]) == \
            ("small", "wide")
    # Shown or hidden, a panel leaves the sizes as they are, and they are
    # met again.
    show(theophilus, "memory", False)
    eventually(lambda: named(theophilus, "dashboard", "dashboard.show"))
    [entry] = named(theophilus, "dashboard", "size_ignored")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "warning", None, {})
    assert named(theophilus, "dashboard", "dashboard.read") == []
    assert named(theophilus, "dashboard", "order_ignored") == []


def test_a_connector_away_as_the_order_is_reset_comes_back_to_its_default(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    default = list(panels(theophilus))
    arrange(theophilus, "files", BOARD)
    theophilus.stop()
    again, _ = begun(tmp_path, started, a_run())
    assert arrange(again) == [id for id in default if id not in (MAIL, BOARD)]
    status, stream = request(again, "POST", "/api/messages",
                             {"id": "m-2", "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")
    assert list(panels(again)) == default


def test_a_connection_removed_is_gone_at_once_and_the_connectors_off(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    show(theophilus, "connection:fares", True)
    assert request(theophilus, "DELETE", "/api/connections/fares")[0] == 200
    assert request(theophilus, "PUT", "/api/account-connectors",
                   {"on": False})[0] == 200
    given = panels(theophilus)
    assert "connection:fares" not in given
    assert {given[MAIL]["state"], given[BOARD]["state"]} == {"disabled"}


def connectors(theophilus, on):
    assert request(theophilus, "PUT", "/api/account-connectors",
                   {"on": on})[0] == 200


def test_connectors_turned_off_read_disabled_after_a_restart(tmp_path,
                                                             started):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    show(theophilus, MAIL, True)
    connectors(theophilus, False)
    theophilus.stop()
    again, _ = begun(tmp_path, started)
    assert (panels(again)[MAIL]["state"], panels(again)[MAIL]["shown"]) == \
        ("disabled", True)
    connectors(again, True)
    assert panels(again)[MAIL]["state"] == "not seen"


def test_connectors_turned_off_read_disabled_after_a_run_without_them(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run(), a_run(SERVERS[:1]))
    answered(theophilus)
    show(theophilus, MAIL, True)
    connectors(theophilus, False)
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": "m-2", "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")
    given = panels(theophilus)
    assert BOARD not in given
    assert (given[MAIL]["title"], given[MAIL]["state"]) == \
        ("Example Mail", "disabled")


def test_a_picture_is_named_by_the_path_its_own_route_takes(tmp_path,
                                                            started):
    theophilus, _ = begun(tmp_path, started)
    output(theophilus, "plan.md")
    folder = theophilus.configuration.workspace / "outputs" / "trips"
    folder.mkdir()
    (folder / "map 1.png").write_bytes(png())
    [block] = panels(theophilus)["files"]["blocks"]
    [picture] = [item["picture"] for item in block["items"]
                 if "picture" in item]
    assert picture == "trips/map 1.png"
    connection = HTTPConnection(*theophilus.api.address, timeout=20)
    connection.request("GET", f"/api/outputs/{quote(picture, safe='')}")
    answer = connection.getresponse()
    assert (answer.status, answer.getheader("Content-Type"),
            answer.read()) == (200, "image/png", png())
    connection.close()


def test_an_unavailable_memory_fails_its_own_panel_and_no_other(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    [meter, pairs, resets] = panels(theophilus)["context"]["blocks"]
    theophilus.memory.close()
    given = panels(theophilus)
    assert (given["memory"]["blocks"], given["memory"]["failure"]) == \
        ([], "memory_unavailable")
    # The context is the conversation's, which its record holds.
    [used, _] = pairs["pairs"]
    assert (given["context"]["blocks"], given["context"]["failure"]) == (
        [meter, {"kind": "pairs", "pairs": [used, {
            "name": "Next memory update",
            "value": "The memory is unavailable"}]}, resets], None)
    assert given["usage"]["blocks"] and given["files"]["blocks"]


# The context of the open session, which the API server holds.

NO_READING = [{"kind": "text", "text": "No reading yet."}]


def read_as(tokens, window, share):
    """The context's blocks for the two numbers of a reply, on FRIDAY."""
    return [
        {"kind": "meter", "label": "This session", "share": share},
        {"kind": "pairs", "pairs": [
            {"name": "Used", "value": f"{tokens:,} of {window:,} tokens"},
            {"name": "Next memory update",
             "time": (FRIDAY.replace(hour=4) + timedelta(days=1)
                      ).isoformat(timespec="seconds")}]},
        {"kind": "text", "text": "Updating memory resets the context."}]


# The numbers of the reply that a_run() gives.
A_REPLY = read_as(23995, 1000000, 0.023995)


def context(theophilus):
    """The blocks of the context's panel, filled, once GET /api/messages is
    found to give the two numbers they are made of, or not both."""
    panel = panels(theophilus)["context"]
    assert panel["failure"] is None
    status, body = request(theophilus, "GET", "/api/messages")
    assert status == 200
    numbers = body["context_tokens"], body["context_window"]
    if panel["blocks"] == NO_READING:
        assert None in numbers
    else:
        [used, *_] = panel["blocks"][1]["pairs"]
        assert used["value"] == "{:,} of {:,} tokens".format(*numbers)
    return panel["blocks"]


def sent(theophilus, ident):
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": ident, "text": FIRST})
    assert (status, stream[-1][0]) == (200, "reply")


def no_memory_run():
    """For the memory of a test that closes a session, whose update would
    take a run meant for a message."""
    return FakeRunner(refuse=OSError("no memory run here"))


def updated(theophilus):
    """"Update now", pressed, with a session to wrap up."""
    status, body = request(theophilus, "POST", "/api/new-session", {})
    assert status == 200 and body["wrapped_up"] is not None


def test_the_context_is_the_last_replys_until_the_memory_is_updated(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run(), a_run(),
                          memory_runner=no_memory_run())
    assert context(theophilus) == NO_READING
    answered(theophilus)
    assert context(theophilus) == A_REPLY
    updated(theophilus)
    assert context(theophilus) == NO_READING
    # A session begun with a message that has no reply yet has no reading.
    theophilus.memory.record_message(Message("s-next", FRIDAY, "user",
                                             "Good morning.", "m-2"))
    assert context(theophilus) == NO_READING
    sent(theophilus, "m-3")
    assert context(theophilus) == A_REPLY


def test_no_old_number_is_given_between_an_update_and_its_clearing(
        tmp_path, started, monkeypatch):
    """The notice is announced as the session closes, and the numbers are
    cleared after it, so an App can read the dashboard between the two."""
    theophilus, _ = begun(tmp_path, started, a_run(),
                          memory_runner=no_memory_run())
    answered(theophilus)
    api, between = theophilus.api, []
    announce, clear = theophilus.notices.announce, api.last_context.clear

    def look(when):
        # The numbers of the reply are held still.
        assert api.last_context.read() == ("m-1", 23995, 1000000)
        between.append((when, context(theophilus)))

    def announced(kind):
        announce(kind)
        if kind == SESSION:
            look("as it is announced")

    def cleared():
        look("before it is cleared")
        clear()
    monkeypatch.setattr(theophilus.notices, "announce", announced)
    monkeypatch.setattr(api.last_context, "clear", cleared)
    updated(theophilus)
    assert between == [("as it is announced", NO_READING),
                       ("before it is cleared", NO_READING)]
    assert context(theophilus) == NO_READING


def test_an_update_at_the_start_of_a_day_which_clears_nothing_ends_it_too(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run(),
                          memory_runner=no_memory_run())
    answered(theophilus)
    # As the Scheduler does, whose wrap-up the API server is not told of.
    theophilus.wrap_up(theophilus.memory.open_session())
    assert theophilus.api.last_context.read() == ("m-1", 23995, 1000000)
    assert context(theophilus) == NO_READING


def test_after_a_restart_the_context_is_read_back_from_the_log(tmp_path,
                                                               started):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    theophilus.stop()
    again, runner = begun(tmp_path, started)
    # The dashboard is what reads them back, before any read of the messages.
    assert panels(again)["context"]["blocks"] == A_REPLY
    assert context(again) == A_REPLY
    assert runner.starts == []


def test_after_an_update_and_a_restart_the_context_has_no_reading(tmp_path,
                                                                  started):
    theophilus, _ = begun(tmp_path, started, a_run(),
                          memory_runner=no_memory_run())
    answered(theophilus)
    updated(theophilus)
    theophilus.stop()
    again, _ = begun(tmp_path, started, memory_runner=no_memory_run())
    # The log still holds the reply's numbers, and nothing cleared them here.
    assert [entry.fields["context_tokens"] for entry in named(
        again, "chat_turn", "provider.submit")] == [23995]
    assert panels(again)["context"]["blocks"] == NO_READING
    assert context(again) == NO_READING


def test_the_first_words_numbers_are_the_contexts_before_any_reply(tmp_path,
                                                                   started):
    runner = FakeRunner(recorded("message-resume-not-found"), a_run())
    theophilus = started(placed(tmp_path), held=running_from(FRIDAY),
                         runner=runner)
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert first_words_ended(theophilus)
    status, body = request(theophilus, "GET", "/api/messages")
    assert [message["sender"] for message in body["messages"]] == ["agent"]
    assert context(theophilus) == A_REPLY


def test_during_a_reply_the_context_is_the_reply_before_its(tmp_path,
                                                            started):
    def change(event):
        if event["type"] == "result":
            for model in event["modelUsage"].values():
                model["contextWindow"] = 200000
    theophilus, runner = begun(tmp_path, started, a_run(),
                               changed("message-usage", change))
    answered(theophilus)
    start, go = runner.start, threading.Event()

    def held(*given):
        run = start(*given)
        run.gate = go
        return run
    runner.start = held
    sending = threading.Thread(target=sent, args=(theophilus, "m-2"))
    sending.start()
    try:
        # Its message is recorded, and its run has begun and says nothing.
        assert eventually(lambda: len(runner.starts) == 2)
        status, body = request(theophilus, "GET", "/api/messages")
        assert (body["answering"], body["messages"][0]["id"]) == \
            ("m-2", "m-2")
        assert context(theophilus) == A_REPLY
    finally:
        go.set()
        sending.join(20)
    assert context(theophilus) == read_as(23995, 200000, 0.119975)


def reading_back(monkeypatch, readers):
    """Holds each reading of the log for the numbers until go is set.
    Returns a wait for `readers` of them to have begun, which gives whether
    they have, and go."""
    read, go = SqliteLog.read_message, threading.Event()
    reading = threading.Semaphore(0)

    def held(self, *args, **kwargs):
        reading.release()
        go.wait(10)
        return read(self, *args, **kwargs)
    monkeypatch.setattr(SqliteLog, "read_message", held)
    return lambda: all(reading.acquire(timeout=10)
                       for _ in range(readers)), go


def test_two_that_read_the_log_back_at_once_are_given_the_same(
        tmp_path, started, monkeypatch):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    theophilus.stop()
    again, _ = begun(tmp_path, started)
    both, go = reading_back(monkeypatch, 2)
    given = []
    readers = [threading.Thread(target=lambda: given.append(
        panels(again)["context"]["blocks"])) for _ in range(2)]
    for reader in readers:
        reader.start()
    began = both()
    go.set()
    for reader in readers:
        reader.join(20)
    assert began and given == [A_REPLY, A_REPLY]
    # What they read back is held, and the log is read for it no more.
    monkeypatch.setattr(SqliteLog, "read_message", None)
    assert context(again) == A_REPLY


def test_an_update_while_the_log_is_read_back_leaves_no_reading(
        tmp_path, started, monkeypatch):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    theophilus.stop()
    again, _ = begun(tmp_path, started, memory_runner=no_memory_run())
    one, go = reading_back(monkeypatch, 1)
    given = []
    reader = threading.Thread(target=lambda: given.append(
        panels(again)["context"]["blocks"]))
    reader.start()
    began = one()
    updated(again)
    go.set()
    reader.join(20)
    # The panel had the session open, and the update came before the log.
    assert began and given == [NO_READING]
    assert context(again) == NO_READING


def test_with_a_log_that_cannot_be_read_the_context_waits_for_one_that_can(
        tmp_path, started, monkeypatch):
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    theophilus.stop()
    again, _ = begun(tmp_path, started)
    with monkeypatch.context() as held:
        def unreadable(*args, **kwargs):
            raise LogUnavailable("the log cannot be opened")
        held.setattr(SqliteLog, "read_message", unreadable)
        assert context(again) == NO_READING
    assert context(again) == A_REPLY


def test_a_conversation_that_cannot_be_read_costs_no_later_reading(
        tmp_path, started, monkeypatch):
    """The first reading after a restart, which reads the numbers back from
    the log, fails for the conversation, and has then found nothing out."""
    theophilus, _ = begun(tmp_path, started, a_run())
    answered(theophilus)
    theophilus.stop()
    again, _ = begun(tmp_path, started)
    with monkeypatch.context() as held:
        def unreadable(*args, **kwargs):
            raise ConversationUnavailable("in use", reason="in_use")
        held.setattr(SqliteConversation, "read_messages", unreadable)
        panel = panels(again)["context"]
        assert (panel["failure"], panel["reason"], panel["blocks"]) == (
            "conversation_unavailable", "in_use", [])
    assert context(again) == A_REPLY


def test_a_reply_that_gave_no_numbers_leaves_no_reading(tmp_path, started):
    def change(event):
        if event["type"] == "result":
            event["modelUsage"] = {}
    theophilus, _ = begun(tmp_path, started, a_run(),
                          changed("message-usage", change))
    answered(theophilus)
    assert context(theophilus) == A_REPLY
    # Never the reply's before it.
    sent(theophilus, "m-2")
    assert context(theophilus) == NO_READING


def test_the_context_and_the_messages_are_read_by_one_function(
        tmp_path, started, monkeypatch):
    theophilus, _ = begun(tmp_path, started)
    monkeypatch.setattr(theophilus.api, "_context",
                        lambda *given: ((18000, 200000), None))
    assert context(theophilus) == read_as(18000, 200000, 0.09)


def test_the_dashboard_reads_no_more_of_the_messages_than_the_last_reply(
        tmp_path, started, monkeypatch):
    """Of the open session's, however many there are, the last that was
    answered and its reply, for the context's panel alone; and of the
    sessions before it none, for the memory's."""
    theophilus, _ = begun(tmp_path, started, a_run(), a_run(), a_run(),
                          memory_runner=no_memory_run())
    answered(theophilus)
    updated(theophilus)
    sent(theophilus, "m-2")
    sent(theophilus, "m-3")
    made = []

    def counted(kept, name):
        read = getattr(kept, name)

        def reading(self, *args, **kwargs):
            got = read(self, *args, **kwargs)
            made.append((name, [message.conversation_id or message.sender
                                for message in got]))
            return got
        monkeypatch.setattr(kept, name, reading)
    counted(SqliteConversation, "read_messages")
    counted(SqliteConversation, "exchange")
    counted(MindPalaceMemory, "read_messages")
    given = panels(theophilus)
    assert given["context"]["blocks"] == A_REPLY
    assert given["memory"]["blocks"][0]["text"] == "Updating"
    assert made == [("exchange", ["agent", "m-3"])]
    # Nothing of it is kept for the next.
    panels(theophilus)
    assert len(made) == 2
    show(theophilus, "context", False)
    made.clear()
    panels(theophilus)
    assert made == []


# The time each of the two readings is of.


class Ticking:
    """A clock of a Friday that is a second on at each reading, so that no
    two things are of one time, and ahead of the right time by what a test
    sets."""

    def __init__(self):
        self.seconds = itertools.count()
        self.ahead = timedelta(0)

    def __call__(self):
        return FRIDAY + timedelta(seconds=next(self.seconds)) + self.ahead


@pytest.fixture
def clock():
    return Ticking()


def times(theophilus):
    """The time each panel is of, by its ID, for those that have one."""
    return {id: panel["as_of"] for id, panel in panels(theophilus).items()
            if panel["as_of"] is not None}


def said(theophilus):
    """The time of each message of the open session, as every device is
    given it, by the message's ID, and the time of the agent's last."""
    status, body = request(theophilus, "GET", "/api/messages")
    assert status == 200
    given = {message["id"]: message["time"] for message in body["messages"]}
    [last, *_] = [message["time"] for message in body["messages"]
                  if message["sender"] == "agent"]
    return given, last


def moment(time):
    return datetime.fromisoformat(time)


def test_with_no_reading_no_panel_is_of_a_time(tmp_path, started):
    theophilus, _ = begun(tmp_path, started)
    given = panels(theophilus)
    assert [given[id]["blocks"] for id in ("context", "usage")] == \
        [NO_READING] * 2
    assert {panel["as_of"] for panel in given.values()} == {None}


def test_the_usage_is_of_the_time_its_run_told_it_and_a_restart_leaves_that(
        tmp_path, started, clock):
    theophilus, _ = begun(tmp_path, started, a_run(), clock=clock)
    answered(theophilus)
    read = times(theophilus)["usage"]
    # As the event came: after the message, and before its reply.
    given, reply = said(theophilus)
    assert moment(given["m-1"]) < moment(read) < moment(reply)
    # Time goes on, and the reading is still of its own.
    clock.ahead = timedelta(hours=2)
    assert times(theophilus)["usage"] == read
    theophilus.stop()
    again, _ = begun(tmp_path, started, a_run(), recorded("message-resumed"),
                     clock=clock)
    assert times(again)["usage"] == read
    # Another device's message: its run tells it anew, for every device.
    sent(again, "m-2")
    newer = times(again)["usage"]
    given, reply = said(again)
    assert moment(given["m-2"]) < moment(newer) < moment(reply)
    # A run that tells nothing of the week leaves the reading, and its time.
    sent(again, "m-3")
    assert times(again)["usage"] == newer


def test_the_usage_is_of_the_time_of_the_memorys_run_where_that_was_the_last(
        tmp_path, started, clock):
    theophilus, _ = begun(
        tmp_path, started, a_run(), clock=clock,
        memory_runner=FakeRunner(carrying("background", week_of(
            utilization=0.52, resetsAt=RESETS))))
    answered(theophilus)
    _, reply = said(theophilus)
    before = times(theophilus)
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    after = panels(theophilus)
    assert after["usage"]["blocks"][0]["share"] == 0.52
    assert moment(after["usage"]["as_of"]) > moment(reply)
    # The context is the conversation's, which that run is no part of.
    assert after["context"]["as_of"] == before["context"] == reply
    theophilus.stop()
    again, _ = begun(tmp_path, started, clock=clock)
    assert times(again)["usage"] == after["usage"]["as_of"]


def test_a_usage_kept_by_an_earlier_version_has_no_time_until_the_next_run(
        tmp_path, started, clock):
    folder = placed(tmp_path).settings_dir
    folder.mkdir(parents=True)
    (folder / USAGE_FILE).write_text(json.dumps({
        "version": 1, "window": 604800, "used": 0.31,
        "resets_at": datetime.fromtimestamp(RESETS, timezone.utc
                                            ).isoformat()}))
    theophilus, _ = begun(tmp_path, started, a_run(), clock=clock)
    given = panels(theophilus)["usage"]
    assert (given["blocks"][0]["share"], given["as_of"]) == (0.31, None)
    answered(theophilus)
    given = panels(theophilus)["usage"]
    assert given["blocks"][0]["share"] == 0.37 and given["as_of"] is not None


def test_a_usage_whose_week_has_started_again_is_of_no_time(tmp_path, started,
                                                            clock):
    theophilus, _ = begun(tmp_path, started, a_run(), clock=clock)
    answered(theophilus)
    clock.ahead = timedelta(days=3)
    given = panels(theophilus)["usage"]
    assert (given["blocks"], given["as_of"]) == (NO_READING, None)


def test_the_context_is_of_the_time_of_the_reply_that_gave_it(tmp_path,
                                                              started, clock):
    theophilus, _ = begun(tmp_path, started, a_run(), clock=clock)
    answered(theophilus)
    _, reply = said(theophilus)
    assert times(theophilus)["context"] == reply
    theophilus.stop()
    clock.ahead = timedelta(hours=2)
    again, _ = begun(tmp_path, started, a_run(), clock=clock,
                     memory_runner=no_memory_run())
    # The dashboard is what reads the numbers back, before any read of the
    # messages.
    assert times(again)["context"] == reply
    sent(again, "m-2")
    _, newer = said(again)
    assert times(again)["context"] == newer != reply
    updated(again)
    assert "context" not in times(again)


def test_the_first_words_are_themselves_what_the_context_is_of(tmp_path,
                                                               started,
                                                               clock):
    theophilus = started(
        placed(tmp_path), held=clock,
        runner=FakeRunner(recorded("message-resume-not-found"), a_run()))
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert first_words_ended(theophilus)
    given, words = said(theophilus)
    assert list(given.values()) == [words]
    assert context(theophilus) == A_REPLY
    assert times(theophilus)["context"] == words
    theophilus.stop()
    again, _ = begun(tmp_path, started, clock=clock)
    assert times(again)["context"] == words


def test_a_reply_that_is_ended_leaves_the_context_of_the_one_before(
        tmp_path, started, clock):
    theophilus, runner = begun(tmp_path, started, a_run(), a_run(), a_run(),
                               clock=clock)
    answered(theophilus)
    _, reply = said(theophilus)
    start, go, ended = runner.start, threading.Event(), []

    def held(*given):
        run = start(*given)
        run.gate = go
        return run
    runner.start = held
    sending = threading.Thread(target=lambda: ended.append(request(
        theophilus, "POST", "/api/messages", {"id": "m-2", "text": FIRST})))
    sending.start()
    try:
        assert eventually(lambda: len(runner.starts) == 2)
        # While it is being answered, too.
        assert times(theophilus)["context"] == reply
        assert request(theophilus, "POST", "/api/messages/m-2/stop",
                       {})[0] == 202
    finally:
        go.set()
        sending.join(20)
    [(_, stream)] = ended
    assert stream[-1][1]["ended"] == "stopped"
    assert context(theophilus) == A_REPLY
    assert times(theophilus)["context"] == reply
    # The next message comes next after it, and is no reply of its.
    sent(theophilus, "m-3")
    _, newer = said(theophilus)
    assert times(theophilus)["context"] == newer != reply


def test_a_reply_that_gave_no_numbers_leaves_the_context_of_no_time(
        tmp_path, started, clock):
    def change(event):
        if event["type"] == "result":
            event["modelUsage"] = {}
    theophilus, _ = begun(tmp_path, started, a_run(),
                          changed("message-usage", change), clock=clock)
    answered(theophilus)
    assert "context" in times(theophilus)
    sent(theophilus, "m-2")
    assert context(theophilus) == NO_READING
    assert "context" not in times(theophilus)


def test_a_reply_that_was_not_recorded_leaves_the_context_of_no_time(
        tmp_path, started, clock):
    def silent(event):
        if event["type"] == "stream_event":
            event["event"].get("delta", {}).pop("text", None)
        elif event["type"] == "assistant":
            event["message"]["content"] = []
        elif event["type"] == "result":
            event["result"] = ""
    theophilus, _ = begun(tmp_path, started, a_run(),
                          changed("message-usage", silent), a_run(),
                          clock=clock)
    answered(theophilus)
    sent(theophilus, "m-2")
    status, body = request(theophilus, "GET", "/api/messages")
    assert body["messages"][0]["id"] == "m-2"
    # It gave its numbers, and said nothing.
    assert context(theophilus) == A_REPLY
    assert "context" not in times(theophilus)
    sent(theophilus, "m-3")
    assert times(theophilus)["context"] == said(theophilus)[1]


def test_a_message_dated_ahead_before_it_takes_nothing_from_the_replys_time(
        tmp_path, started, clock):
    theophilus, _ = begun(tmp_path, started, a_run(), a_run(), clock=clock)
    clock.ahead = timedelta(hours=1)
    answered(theophilus)
    _, ahead = said(theophilus)
    # One dated ahead itself is said as it is.
    assert times(theophilus)["context"] == ahead
    clock.ahead = timedelta(0)
    sent(theophilus, "m-2")
    _, reply = said(theophilus)
    assert moment(reply) < moment(ahead)
    assert times(theophilus)["context"] == reply
    theophilus.stop()
    again, _ = begun(tmp_path, started, clock=clock)
    assert times(again)["context"] == reply


def test_reading_it_starts_no_run_and_records_nothing(tmp_path, started):
    theophilus, runner = begun(tmp_path, started, a_run())
    answered(theophilus)
    before = theophilus.memory.read_messages(10)
    number = theophilus.notices.number()
    for _ in range(3):
        panels(theophilus)
    assert len(runner.starts) == 1
    assert theophilus.memory.read_messages(10) == before
    assert theophilus.notices.number() == number


def test_no_key_of_a_server_is_in_an_answer_and_no_word_of_a_panel_logged(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    output(theophilus, "Zanzibar.md")
    show(theophilus, "connection:fares", True)
    given = panels(theophilus)
    answer = json.dumps(given)
    assert "Zanzibar.md" in answer and "hidden" not in answer
    def all_filled():
        found = named(theophilus, "dashboard", "panel_filled")
        return found if len({entry.fields["panel"]
                             for entry in found}) >= 7 else None
    # The answer is given before its entries are written, so the wait is
    # for all seven panels, and a wait that ran out fails on what was found.
    filled = eventually(all_filled) or named(theophilus, "dashboard",
                                             "panel_filled")
    assert {entry.fields["panel"] for entry in filled} == {
        "queue", "memory", "context", "usage", "subagents", "files",
        "connection:fares"}
    logged = json.dumps([[kept.entry.name, dict(kept.entry.fields)]
                         for kept in entries(theophilus)], default=str)
    for word in ("Zanzibar", "hidden", "0.37", str(RESETS), "Not updated",
                 "Next update", "Recent files", "This session",
                 "23,995", "Next memory update", "resets the context",
                 given["usage"]["as_of"], given["context"]["as_of"]):
        assert word not in logged, word
    # What the panels read is the dashboard's own in the log, but for the
    # files under outputs/, which one part reads for whoever shows them; and
    # a panel shown is announced as such.
    assert eventually(lambda: named(theophilus, "theophilus",
                                    "files.outputs"))
    assert eventually(lambda: named(theophilus, "dashboard",
                                    "memory.day_start_hour"))
    [chosen] = eventually(lambda: named(theophilus, "dashboard",
                                        "dashboard.show"))
    assert dict(chosen.fields) == {"caller": "api_server",
                                   "panel": "connection:fares", "on": True}
    assert PANELS == "panels"
