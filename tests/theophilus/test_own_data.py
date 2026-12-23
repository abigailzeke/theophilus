"""The server's own data for the dashboard (theophilus.own_data): what each
of its four panels holds, what each says when the server has nothing yet,
and what the generic panel says of a tool. Every block is held to its
panel's definition as it ships. Every file and time is made up."""

from datetime import datetime, timedelta, timezone

import pytest

from fakes import DAY_START, FakeFiles, FakeMemory
from test_api_server_earlier import Conversation
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from theophilus.conversation import memory_update
from theophilus.outputs import Outputs
from theophilus.own_data import FILES_SHOWN, OwnData, tool_blocks
from theophilus.panel_blocks import NotFilled, fitted
from theophilus.panel_definitions import OWN, shipped
from theophilus.ports.memory import MemoryUnavailable, Parties
from theophilus.ports.provider import Usage
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.tool_registry import (
    CONNECTED,
    CONNECTION,
    NOT_SEEN,
    Entry,
    Tool,
)
from theophilus.work_queue import Asked, QueueUnread, WorkQueue

AT_FOUR = datetime(2026, 12, 13, 4, 0,
                   tzinfo=timezone(timedelta(hours=8)))
NEXT = {"name": "Next update", "time": "2026-12-14T04:00:00+08:00"}
RESETS = datetime(2026, 12, 21, 1, tzinfo=timezone.utc)


class Reads:
    """The memory's reads that memory_update makes, over the fake."""

    def __init__(self, memory):
        self._memory = memory

    def __getattr__(self, name):
        return getattr(self._memory, name)

    def next_day_start(self, hour):
        return AT_FOUR + timedelta(days=1)


@pytest.fixture
def memory():
    made = FakeMemory()
    made.clock = lambda: AT_FOUR
    made.set_parties(Parties("Rowan", "Ines"))
    return made


@pytest.fixture
def files():
    return FakeFiles()


@pytest.fixture
def queue(tmp_path):
    return WorkQueue(tmp_path)


@pytest.fixture
def own(memory, files, queue):
    made = OwnData(queue=queue.unsettled,
                   update=lambda: memory_update(Reads(memory)),
                   usage=lambda: made.held, newest=Outputs(files).newest)
    made.held = None
    return made


def read(own, panel):
    """A panel's blocks, once every one is found to fit its definition."""
    [definition] = [each for each in shipped().panels if each.id == panel]
    blocks = own.read(panel)
    found = fitted(blocks, definition.blocks)
    assert (list(found.blocks), found.dropped) == (blocks, 0)
    return blocks


def test_it_fills_every_panel_that_ships_as_its_own(own):
    for definition in shipped().panels:
        assert definition.source == OWN
        assert read(own, definition.id)


# The work queue.


def test_with_nothing_asked_the_queue_says_so(own):
    assert read(own, "queue") == [
        {"kind": "text", "text": "Nothing to answer."}]


def test_each_open_item_is_a_row_in_the_order_asked(own, queue):
    for minutes, asked in enumerate((
            Asked("answer", "Which night suits dinner with Nina?",
                  "Tuesday at 20:00", "Wednesday is before the early train."),
            Asked("review", "Is this map ready to print?", "Yes, print it",
                  file="outputs/florence/oltrarno-map.png"),
            Asked("comment", "What is missing from the packing list?",
                  file="outputs/packing-list.md"),
            Asked("answer", "Is the last page right?",
                  file="outputs/plan.pdf"))):
        queue.add(asked, AT_FOUR + timedelta(minutes=minutes))
    rows = [
        {"title": "Which night suits dinner with Nina?",
         "note": "Tuesday at 20:00", "detail": "To answer",
         "time": "2026-12-13T04:00:00+08:00"},
        {"title": "Is this map ready to print?", "note": "Yes, print it",
         "detail": "To review: oltrarno-map.png",
         "time": "2026-12-13T04:01:00+08:00"},
        {"title": "What is missing from the packing list?", "note": None,
         "detail": "To comment on: packing-list.md",
         "time": "2026-12-13T04:02:00+08:00"},
        {"title": "Is the last page right?", "note": None,
         "detail": "To answer: plan.pdf",
         "time": "2026-12-13T04:03:00+08:00"}]
    assert own.read("queue") == [{"kind": "list", "items": rows}]
    queue.settle(2, "Printed.", AT_FOUR)
    [block] = own.read("queue")
    assert block["items"] == rows[:1] + rows[2:]


def test_a_full_queue_at_its_longest_is_shown_whole(own, queue):
    line, name = "x" * 200, "y" * 251 + ".md"
    for _ in range(10):
        queue.add(Asked("comment", line, line, line, f"outputs/{name}"),
                  AT_FOUR)
    [block] = read(own, "queue")
    assert len(block["items"]) == 10
    detail = block["items"][0]["detail"]
    assert detail.startswith("To comment on: yyy")
    assert detail.endswith("y….md") and len(detail) == 200


def test_a_file_whose_name_leaves_nothing_leaves_what_is_asked(own, queue):
    queue.add(Asked("review", "Ready?", file="outputs/ \n"), AT_FOUR)
    [block] = own.read("queue")
    assert block["items"][0]["detail"] == "To review:"


def test_a_queue_that_cannot_be_read_is_said_by_a_word(files):
    def broken():
        raise QueueUnread("not_a_queue")
    own = OwnData(queue=broken, update=dict, usage=lambda: None,
                  newest=lambda most: ())
    with pytest.raises(NotFilled) as raised:
        own.read("queue")
    assert (raised.value.reason, str(raised.value)) == \
        ("queue_unread", "queue_unread")
    assert own.read("usage") and own.read("files")


# The memory.


def test_before_any_update_the_memory_says_so_with_the_next(own):
    assert DAY_START == 4
    assert read(own, "memory") == [
        {"kind": "status", "tone": "waiting", "text": "Not updated yet"},
        {"kind": "pairs", "pairs": [NEXT]}]


def test_an_update_going_done_and_failed_each_say_how_it_stands(own, memory):
    made = Conversation(memory).first_words("s-0")
    assert read(own, "memory") == [
        {"kind": "status", "tone": "waiting", "text": "Updating"},
        {"kind": "pairs", "pairs": [NEXT]}]
    memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    last = {"name": "Last update", "time": "2026-12-13T04:00:00+08:00"}
    assert read(own, "memory") == [
        {"kind": "status", "tone": "good", "text": "Updated"},
        {"kind": "pairs", "pairs": [last, NEXT]}]
    memory.clock = lambda: AT_FOUR + timedelta(hours=6)
    made.session("s-1", 3)
    fails_for_good(memory, memory.next_task())
    # The last update that was done keeps its time.
    assert read(own, "memory") == [
        {"kind": "status", "tone": "wrong", "text": "Update failed"},
        {"kind": "pairs", "pairs": [last, NEXT]}]


@pytest.mark.parametrize("error", [MemoryUnavailable, MemoryKeyUnavailable])
def test_a_memory_that_is_unavailable_is_said_by_a_word(files, error):
    def broken():
        raise error("palace.db at /a/secret/place")
    own = OwnData(queue=lambda: (), update=broken, usage=lambda: None,
                  newest=lambda most: ())
    with pytest.raises(NotFilled) as raised:
        own.read("memory")
    assert (raised.value.reason, str(raised.value)) == \
        ("memory_unavailable", "memory_unavailable")
    assert own.read("queue") and own.read("usage") and own.read("files")


# The usage.


def test_before_any_run_has_reported_the_usage_a_line_says_so(own):
    assert read(own, "usage") == [
        {"kind": "text", "text": "No usage reported yet."}]


def test_the_weeks_usage_is_a_meter(own):
    own.held = Usage(604800, 0.42, RESETS)
    assert read(own, "usage") == [
        {"kind": "meter", "label": "Week", "share": 0.42,
         "resets_at": "2026-12-21T01:00:00+00:00"}]


def test_a_window_of_another_length_is_not_called_a_week(own):
    own.held = Usage(18000, 1.0, RESETS)
    assert read(own, "usage")[0]["label"] == "Current period"


# The files.


def test_before_the_agent_has_made_a_file_a_line_says_so(own, files):
    files.put("uploads/2026-12-12/0123456789abcdef.txt", b"Sent.")
    files.put("notes/plan.md", b"Not under outputs.")
    assert read(own, "files") == [{"kind": "text", "text": "No files yet."}]


def test_the_newest_files_are_listed_by_their_names_and_nothing_is_opened(
        own, files):
    for at in range(FILES_SHOWN + 2):
        files.put(f"outputs/week/day-{at}.md", b"# Day",
                  changed=RESETS + timedelta(minutes=at))
    files.open_output = None
    [block] = read(own, "files")
    assert block["kind"] == "list"
    assert block["items"][0] == {"title": "day-6.md",
                                 "time": "2026-12-21T01:06:00+00:00"}
    assert [item["title"] for item in block["items"]] == [
        f"day-{at}.md" for at in (6, 5, 4, 3, 2)]


def test_a_files_name_is_made_one_line(own, files):
    files.put("outputs/two\nlines.md", b"# Plan", changed=RESETS)
    files.put(f"outputs/{'x' * 251}.md", b"# Plan",
              changed=RESETS - timedelta(minutes=1))
    files.put(f"outputs/draft.{'y' * 300}", b"# Plan",
              changed=RESETS - timedelta(minutes=2))
    [block] = read(own, "files")
    # One that is cut keeps its extension, where it has one of a length to
    # be one.
    assert [item["title"] for item in block["items"]] == [
        "two lines.md", "x" * 196 + "….md", "draft." + "y" * 193 + "…"]


def test_a_file_whose_name_leaves_nothing_is_left_out_and_none_dropped(
        own, files):
    files.put("outputs/ \n", b"# Plan", changed=RESETS)
    files.put("outputs/\u2028", b"# Plan", changed=RESETS)
    files.put("outputs/plan.md", b"# Plan",
              changed=RESETS - timedelta(minutes=1))
    # read holds the panel to nothing dropped, which would be logged.
    [block] = read(own, "files")
    assert [item["title"] for item in block["items"]] == ["plan.md"]


# A tool's generic panel.


def entry(state, tools):
    return Entry("connection:fares", CONNECTION, "fares", state, tools)


@pytest.mark.parametrize("count, said", [(0, "0"), (1, "1"),
                                         (1024, "1,024")])
def test_a_tools_panel_says_how_many_tools_it_offers(count, said):
    tool = entry(CONNECTED, (Tool("search", "mcp__fares__search"),) * count)
    blocks = tool_blocks(tool)
    assert blocks == [{"kind": "pairs", "pairs": [
        {"name": "Tools", "value": said}]}]
    assert fitted(blocks, shipped().generic.blocks).dropped == 0


@pytest.mark.parametrize("tool", [None, entry(NOT_SEEN, None)])
def test_a_tool_whose_tools_are_not_known_says_nothing_of_them(tool):
    assert tool_blocks(tool) == []
