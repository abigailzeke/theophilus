"""The dashboard on the whole path: the composition root on a temporary
directory, a real memory, and the provider's adapter replaying a recording
of Claude Code through the fake runner of test_claude_code.py, its events
given the servers, the tools and the week's usage a run with the
connectors on names. What GET /api/dashboard gives on a server just
started, after a run, and after a restart; that reading it starts no run
and records nothing in the memory; and that no word of a panel and no key
of a server reaches an answer or the log. Every name is made up."""

import json
import os
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from urllib.parse import quote

import pytest

from clocks import FRIDAY, running_from
from files_support import png
from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import FakeRunner, changed
from test_claude_code_usage import week_of
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import entries, named
from test_recording_ports import members
from theophilus.dashboard_file import FILE_NAME, DashboardFile
from theophilus.ports.notices import PANELS
from theophilus.recording import TABLES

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


def begun(tmp_path, started, *runs, **given):
    """A Theophilus started with runs to replay, on a held Friday, and its
    runner."""
    runner = FakeRunner(*runs)
    return started(placed(tmp_path, **given), held=running_from(FRIDAY),
                   runner=WordsRefused(runner)), runner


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
        ["arrange", "read", "show"]


def test_a_server_just_started_has_its_own_panels_and_says_what_it_lacks(
        tmp_path, started):
    theophilus, runner = begun(tmp_path, started)
    given = panels(theophilus)
    assert list(given) == ["queue", "memory", "usage", "files",
                           "own:theophilus", *BUILT_IN]
    assert [given[id]["blocks"] for id in ("queue", "memory", "usage",
                                           "files")] == [
        [{"kind": "text", "text": "Nothing to answer."}],
        [{"kind": "status", "tone": "waiting", "text": "Not updated yet",
          "note": "Next update",
          "time": (FRIDAY.replace(hour=4) + timedelta(days=1)
                   ).isoformat(timespec="seconds")}],
        [{"kind": "text", "text": "No usage reported yet."}],
        [{"kind": "text", "text": "No files yet."}]]
    assert all(panel["failure"] is None for panel in given.values())
    assert [id for id, panel in given.items() if panel["shown"]] == [
        "queue", "memory", "usage", "files"]
    # The Tool server is registered from its own table, and no run has
    # named it yet; the built-in tools are in every run.
    assert given["own:theophilus"]["state"] == "not seen"
    assert {given[id]["state"] for id in BUILT_IN} == {"connected"}
    assert runner.starts == []


def test_a_run_gives_the_tools_their_states_and_the_usage_its_share(
        tmp_path, started):
    theophilus, _ = begun(tmp_path, started, a_run())
    added(theophilus, "fares")
    answered(theophilus)
    output(theophilus, "plan.md")
    output(theophilus, "days.md", 5)
    given = panels(theophilus)
    assert list(given) == ["queue", "memory", "usage", "files",
                           "own:theophilus", "connection:fares", MAIL, BOARD,
                           *BUILT_IN]
    assert {id: (given[id]["title"], given[id]["state"]) for id in (
        "own:theophilus", "connection:fares", MAIL, BOARD)} == {
        "own:theophilus": ("Theophilus", "connected"),
        "connection:fares": ("fares", "failed"),
        MAIL: ("Example Mail", "connected"),
        BOARD: ("Example Board", "needs sign-in")}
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


def test_a_restart_keeps_what_was_chosen_and_forgets_what_a_run_said(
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
    assert [(given[id]["title"], given[id]["state"], given[id]["shown"],
             given[id]["blocks"]) for id in (MAIL, "connection:fares")] == [
        ("Example Mail", "not seen", True, []),
        ("fares", "not seen", True, [])]
    assert (given["memory"]["shown"], given["memory"]["blocks"]) == \
        (False, [])
    assert given["usage"]["blocks"] == [
        {"kind": "text", "text": "No usage reported yet."}]


def arrange(theophilus, *order):
    """The IDs of the dashboard's panels, once they are put in order."""
    status, body = request(theophilus, "PUT", "/api/dashboard",
                           {"order": order})
    assert status == 200, body
    return [panel["id"] for panel in body["panels"]]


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
        assert list(given)[:4] == ["queue", "memory", "usage", "files"]
        assert given["usage"]["shown"] is False
    # Shown or hidden, a panel leaves the order as it is, and it is met
    # again.
    show(theophilus, "memory", False)
    eventually(lambda: named(theophilus, "dashboard", "dashboard.show"))
    [entry] = named(theophilus, "dashboard", "order_ignored")
    assert (entry.level, entry.outcome, dict(entry.fields)) == (
        "warning", None, {})
    assert named(theophilus, "dashboard", "dashboard.read") == []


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


def test_an_unavailable_memory_fails_its_own_panel_alone(tmp_path, started):
    theophilus, _ = begun(tmp_path, started)
    theophilus.memory.close()
    given = panels(theophilus)
    assert (given["memory"]["blocks"], given["memory"]["failure"]) == \
        ([], "memory_unavailable")
    assert given["usage"]["blocks"] and given["files"]["blocks"]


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
    answer = json.dumps(panels(theophilus))
    assert "Zanzibar.md" in answer and "hidden" not in answer
    def all_filled():
        found = named(theophilus, "dashboard", "panel_filled")
        return found if len({entry.fields["panel"]
                             for entry in found}) >= 5 else None
    # The answer is given before its entries are written, so the wait is
    # for all five panels, and a wait that ran out fails on what was found.
    filled = eventually(all_filled) or named(theophilus, "dashboard",
                                             "panel_filled")
    assert {entry.fields["panel"] for entry in filled} == {
        "queue", "memory", "usage", "files", "connection:fares"}
    logged = json.dumps([[kept.entry.name, dict(kept.entry.fields)]
                         for kept in entries(theophilus)], default=str)
    for word in ("Zanzibar", "hidden", "0.37", str(RESETS), "Not updated",
                 "Next update", "Recent files"):
        assert word not in logged, word
    # What the panels read is the dashboard's own in the log, and a panel
    # shown is announced as such.
    assert eventually(lambda: named(theophilus, "dashboard",
                                    "files.outputs"))
    assert eventually(lambda: named(theophilus, "dashboard",
                                    "memory.open_session"))
    [chosen] = eventually(lambda: named(theophilus, "dashboard",
                                        "dashboard.show"))
    assert dict(chosen.fields) == {"caller": "api_server",
                                   "panel": "connection:fares", "on": True}
    assert PANELS == "panels"
