"""The server's own data for the dashboard (theophilus.own_data): what each
of its five panels holds, what each says when the server has nothing yet,
how many things wait for the user, and what the generic panel says of a
tool. Every block is held to its panel's definition as it ships, and so is
which panel counts. Every file and time is made up."""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fakes import DAY_START, FakeFiles, FakeMemory
from files_support import png, png_of
from test_api_server_earlier import Conversation
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from test_outputs import opened_of, read_of
from theophilus.conversation import memory_update, next_update_at
from theophilus.outputs import Outputs
from theophilus.own_data import (
    FILES_SHOWN,
    NO_READING,
    PANEL_PICTURE_BYTES,
    PANEL_PICTURE_SIDE,
    UPDATE_RESETS,
    OwnData,
    tool_given,
)
from theophilus.panel_blocks import Fitted, Given, NotFilled, fitted
from theophilus.panel_definitions import OWN, shipped
from theophilus.ports.conversation import ConversationUnavailable
from theophilus.ports.memory import MemoryUnavailable, Parties
from theophilus.ports.provider import Usage
from theophilus.ports.secret_store import MemoryKeyUnavailable
from theophilus.tool_registry import (
    CONNECTED,
    CONNECTION,
    NOT_SEEN,
    Entry,
    Tool,
    kind_and_name,
)
from theophilus.work_queue import Asked, QueueUnread, WorkQueue

# The definitions that ship.
SHIPPED = shipped(kind_and_name)

# The App's words.
WORDS = Path(__file__).resolve().parents[2] / "web/src/lib/words.ts"

# The App's words.
WORDS = Path(__file__).resolve().parents[2] / "web/src/lib/words.ts"

AT_FOUR = datetime(2026, 12, 13, 4, 0,
                   tzinfo=timezone(timedelta(hours=8)))
NEXT = {"note": "Next update", "time": "2026-12-14T04:00:00+08:00"}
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
    outputs = Outputs(files)
    made = OwnData(queue=queue.unsettled,
                   update=lambda: memory_update(Reads(memory)),
                   context=lambda: made.numbers,
                   next_update=lambda: next_update_at(Reads(memory)),
                   usage=lambda: made.held, newest=outputs.newest,
                   file_at=outputs.at, is_picture=outputs.is_picture)
    made.held, made.numbers = None, (None, None)
    return made


def alone(**given):
    """The server's own data with nothing in it, but for what is given."""
    return OwnData(**{
        "queue": lambda: (), "update": dict, "context": lambda: (None, None),
        "next_update": lambda: None, "usage": lambda: None,
        "newest": lambda most: (), "file_at": None, "is_picture": None,
        **given})


def read(own, panel):
    """A panel's blocks, once every one is found to fit its definition."""
    [definition] = [each for each in SHIPPED.panels if each.id == panel]
    given = own.read(panel)
    found = fitted(given.blocks, definition.blocks)
    assert (list(found.blocks), found.dropped) == (given.blocks, 0)
    # A number is given only where the definition asks for one.
    assert definition.count or given.count is None
    return given.blocks


def test_it_fills_every_panel_that_ships_as_its_own(own):
    for definition in SHIPPED.panels:
        assert definition.source == OWN
        assert read(own, definition.id)


# The work queue.


def test_with_nothing_asked_the_queue_says_so(own):
    assert read(own, "queue") == [
        {"kind": "text", "text": "Nothing waiting."}]


def test_each_open_item_is_a_question_in_the_order_asked(own, queue):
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
    asked = [
        {"number": 1, "asks": "answer",
         "question": "Which night suits dinner with Nina?",
         "suggestion": "Tuesday at 20:00",
         "why": "Wednesday is before the early train.",
         "time": "2026-12-13T04:00:00+08:00"},
        # Of a file that is not there, as none here is: it is asked all the
        # same, with no picture.
        {"number": 2, "asks": "review",
         "question": "Is this map ready to print?",
         "suggestion": "Yes, print it", "why": None,
         "file": "florence/oltrarno-map.png",
         "file_name": "oltrarno-map.png",
         "time": "2026-12-13T04:01:00+08:00"},
        {"number": 3, "asks": "comment",
         "question": "What is missing from the packing list?",
         "suggestion": None, "why": None, "file": "packing-list.md",
         "file_name": "packing-list.md",
         "time": "2026-12-13T04:02:00+08:00"},
        {"number": 4, "asks": "answer",
         "question": "Is the last page right?", "suggestion": None,
         "why": None, "file": "plan.pdf", "file_name": "plan.pdf",
         "time": "2026-12-13T04:03:00+08:00"}]
    assert own.read("queue").blocks == [{"kind": "questions",
                                         "items": asked}]
    # Each keeps its number as others are settled.
    queue.settle(2, "Printed.", AT_FOUR)
    [block] = own.read("queue").blocks
    assert block["items"] == asked[:1] + asked[2:]


def test_the_queue_counts_the_items_that_are_not_settled(own, queue):
    assert own.read("queue").count is None  # Nothing waits.
    for _ in range(3):
        queue.add(Asked("answer", "Which night?"), AT_FOUR)
    assert own.read("queue").count == 3
    queue.settle(2, "Thursday.", AT_FOUR)
    assert own.read("queue").count == 2


def test_a_full_queue_at_its_longest_is_shown_whole(own, queue, files):
    line, path = "x" * 200, f"{'y' * 100}/{'z' * 95}.png"
    files.put(f"outputs/{path}", png(), changed=RESETS)
    for _ in range(10):
        queue.add(Asked("comment", line, line, line, f"outputs/{path}"),
                  AT_FOUR)
    [block] = own.read("queue").blocks
    [definition] = [each for each in SHIPPED.panels if each.id == "queue"]
    assert fitted([block], definition.blocks) == Fitted((block,), 0)
    assert [item["number"] for item in block["items"]] == [*range(1, 11)]
    assert block["items"][0] == {
        "number": 1, "asks": "comment", "question": line, "suggestion": line,
        "why": line, "file": path, "file_name": f"{'z' * 95}.png",
        "picture": path, "changed": "2026-12-21T01:00:00.000000000+00:00",
        "time": "2026-12-13T04:00:00+08:00"}


@pytest.mark.parametrize("path, name", [
    (f"{'x' * 197}.png", f"{'x' * 195}….png"),
    (f"{'long/' * 40}map.png", "map.png"), ("two\nlines/map.png", "map.png"),
    ("map.png ", "map.png"), ("map\u202egnp.png", "map gnp.png"),
    (" \n", None)], ids=ascii)
def test_a_question_whose_files_path_no_block_takes_has_its_name_alone(
        own, queue, files, path, name):
    # Each is a file the user can open, so the queue takes it.
    files.put(f"outputs/{path}", png())
    queue.add(Asked("review", "Ready?", file=f"outputs/{path}"), AT_FOUR)
    opened = opened_of(files)
    [block] = own.read("queue").blocks
    assert block["items"] == [
        {"number": 1, "asks": "review", "question": "Ready?",
         "suggestion": None, "why": None,
         **({"file_name": name} if name else {}),
         "time": "2026-12-13T04:00:00+08:00"}]
    assert opened == []


def picture_asked(own):
    """The picture of the one question asked, or None."""
    [block] = own.read("queue").blocks
    [item] = block["items"]
    assert item["file"] == "trips/map.png"
    return item.get("picture")


def test_a_question_has_its_files_picture_told_by_its_bytes_read_once(
        own, queue, files):
    path = "outputs/trips/map.png"
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    assert picture_asked(own) is None  # Gone, or not made yet.
    read = read_of(files)
    files.put(path, png(), changed=RESETS)
    for _ in range(3):
        assert picture_asked(own) == "trips/map.png"
    assert read == {path: 12 + len(png())}
    # The files' panel is told of the same version with nothing read again.
    [block] = own.read("files").blocks
    assert block["items"][0]["picture"] == "trips/map.png"
    assert read == {path: 12 + len(png())}
    # Another version of it is another file: a text, by its bytes.
    files.put(path, b"# No picture", changed=RESETS + timedelta(minutes=1))
    assert picture_asked(own) is None
    files.remove_output(path)
    assert picture_asked(own) is None


def test_a_picture_made_again_is_told_from_the_one_before_by_when_it_changed(
        own, queue, files):
    path, asked = "outputs/trips/map.png", []
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    for data, past in ((png(), timedelta(0)), (png(), timedelta(0)),
                       (png(3, 4), timedelta(microseconds=1)),
                       (b"# No picture", timedelta(seconds=1))):
        files.put(path, data, changed=RESETS + past)
        [block] = own.read("queue").blocks
        asked += block["items"]
    # Within one second too, and with nothing else of the question changed;
    # and a file that is no picture has no such time.
    assert [item.pop("changed", None) for item in asked] == [
        "2026-12-21T01:00:00.000000000+00:00",
        "2026-12-21T01:00:00.000000000+00:00",
        "2026-12-21T01:00:00.000001000+00:00", None]
    assert asked[0] == asked[1] == asked[2] == {**asked[3], "picture":
                                                "trips/map.png"}


@pytest.mark.parametrize("data, shown", [
    (png_of(1024 * 1024), True), (png_of(1024 * 1024 + 1), False),
    (png(2048, 2048), True), (png(2049, 1), False), (png(1, 2049), False),
    (png()[:-20], False), (b"%PDF-1.4", False)],
    ids=["full", "heavy", "square", "wide", "high", "cut short", "a pdf"])
def test_a_questions_picture_is_held_to_what_a_listed_ones_is(
        own, queue, files, data, shown):
    path = "outputs/trips/map.png"
    files.put(path, data)
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    assert (picture_asked(own) is not None) is shown


def test_a_picture_that_cannot_be_read_now_leaves_its_question(own, queue,
                                                               files):
    path = "outputs/trips/map.png"
    files.put(path, png())
    files.unreadable.add(path)
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    assert picture_asked(own) is None


def test_a_queue_that_cannot_be_read_is_said_by_a_word():
    def broken():
        raise QueueUnread("not_a_queue")
    own = alone(queue=broken)
    with pytest.raises(NotFilled) as raised:
        own.read("queue")
    assert (raised.value.reason, str(raised.value)) == \
        ("queue_unread", "queue_unread")
    assert all(own.read(each).blocks for each in ("usage", "files"))


# The memory.


def test_before_any_update_the_memory_says_so_with_the_next(own):
    assert DAY_START == 4
    assert read(own, "memory") == [
        {"kind": "status", "tone": "waiting", "text": "Not updated yet",
         **NEXT}]


def test_an_update_going_done_and_failed_each_say_how_it_stands(own, memory):
    made = Conversation(memory).first_words("s-0")
    assert read(own, "memory") == [
        {"kind": "status", "tone": "waiting", "text": "Updating", **NEXT}]
    memory.complete_task(memory.next_task().id, NOTHING_FOUND)
    last = {"name": "Last update", "time": "2026-12-13T04:00:00+08:00"}
    assert read(own, "memory") == [
        {"kind": "status", "tone": "good", "text": "Updated", **NEXT},
        {"kind": "pairs", "pairs": [last]}]
    memory.clock = lambda: AT_FOUR + timedelta(hours=6)
    made.session("s-1", 3)
    fails_for_good(memory, memory.next_task())
    # The last update that was done keeps its time.
    assert read(own, "memory") == [
        {"kind": "status", "tone": "wrong", "text": "Update failed", **NEXT},
        {"kind": "pairs", "pairs": [last]}]


def test_with_no_next_update_known_the_memory_has_no_second_line(own):
    own._update = lambda: {"latest": None, "updated_at": None,
                           "next_update_at": None}
    assert read(own, "memory") == [
        {"kind": "status", "tone": "waiting", "text": "Not updated yet"}]


PLACE = "palace.db at /a/secret/place"
UNAVAILABLE = pytest.mark.parametrize("error, word, cause", [
    (MemoryUnavailable(PLACE), "memory_unavailable", None),
    (MemoryKeyUnavailable(PLACE), "memory_unavailable", None),
    (ConversationUnavailable(PLACE, reason="key_missing"),
     "conversation_unavailable", "key_missing")], ids=lambda given:
    type(given).__name__ if isinstance(given, Exception) else "")


def not_filled(own, panel):
    """Why a panel is not filled, and why that is, with every panel that
    reads neither the memory nor the conversation filled all the same."""
    with pytest.raises(NotFilled) as raised:
        own.read(panel)
    assert str(raised.value) == raised.value.reason
    assert all(own.read(each).blocks
               for each in ("queue", "usage", "files"))
    return raised.value.reason, raised.value.cause


@UNAVAILABLE
def test_a_memory_or_a_record_that_is_unavailable_is_said_by_a_word(
        error, word, cause):
    def broken():
        raise error
    assert not_filled(alone(update=broken), "memory") == (word, cause)


# The context.

RESET = {"kind": "text", "text": "Updating memory resets the context."}


def test_the_context_is_its_share_then_what_it_is_made_of(own):
    own.numbers = (18000, 200000)
    assert read(own, "context") == [
        {"kind": "meter", "label": "This session", "share": 0.09},
        {"kind": "pairs", "pairs": [
            {"name": "Used", "value": "18,000 of 200,000 tokens"},
            {"name": "Next memory update",
             "time": "2026-12-14T04:00:00+08:00"}]}, RESET]
    # The time is the one the memory's own panel gives.
    assert read(own, "memory")[0]["time"] == "2026-12-14T04:00:00+08:00"


def test_the_app_says_the_same_of_an_update_in_settings():
    # The App's words are a module of its own, in TypeScript, and the
    # server's are here: nothing holds the two alike but this.
    words = WORDS.read_text(encoding="utf-8")
    assert re.findall(r"^ *contextResets: '([^']*)',$", words, re.M) == \
        [UPDATE_RESETS]


@pytest.mark.parametrize("numbers", [
    (None, None), (18000, None), (None, 200000), (18000, 0), (18000, -1),
    (-1, 200000)])
def test_with_no_share_to_give_the_context_is_one_line(own, numbers):
    own.numbers = numbers
    assert read(own, "context") == [{"kind": "text",
                                     "text": "No reading yet."}]


@pytest.mark.parametrize("tokens, share", [(0, 0), (200000, 1),
                                           (205120, 1)])
def test_the_share_is_never_more_than_the_whole_and_the_numbers_are(
        own, tokens, share):
    own.numbers = (tokens, 200000)
    meter, pairs, _ = read(own, "context")
    assert meter["share"] == share
    assert pairs["pairs"][0]["value"] == f"{tokens:,} of 200,000 tokens"


def test_with_no_next_update_known_the_context_leaves_it_out():
    own = alone(context=lambda: (18000, 200000))
    assert read(own, "context") == [
        {"kind": "meter", "label": "This session", "share": 0.09},
        {"kind": "pairs", "pairs": [
            {"name": "Used", "value": "18,000 of 200,000 tokens"}]}, RESET]


@UNAVAILABLE
def test_a_context_that_cannot_be_read_fails_as_the_memorys_own_does(
        error, word, cause):
    def broken():
        raise error
    assert not_filled(alone(context=broken), "context") == (word, cause)


@pytest.mark.parametrize("error", [MemoryUnavailable, MemoryKeyUnavailable])
def test_an_unavailable_memory_costs_the_context_its_next_update_alone(error):
    def broken():
        raise error(PLACE)
    own = alone(context=lambda: (18000, 200000), next_update=broken)
    assert read(own, "context") == [
        {"kind": "meter", "label": "This session", "share": 0.09},
        {"kind": "pairs", "pairs": [
            {"name": "Used", "value": "18,000 of 200,000 tokens"},
            {"name": "Next memory update",
             "value": "The memory is unavailable"}]}, RESET]


def test_the_next_update_is_told_with_no_message_read(memory):
    Conversation(memory).session("s-0", 3)
    reads = Reads(memory)
    whole = memory_update(reads)["next_update_at"]
    memory.read_messages = memory.open_session = None  # Never called for it.
    assert next_update_at(reads) == whole == "2026-12-14T04:00:00+08:00"


# The usage.


def test_with_no_reading_of_the_usage_a_line_says_so(own):
    assert read(own, "usage") == [
        {"kind": "text", "text": "No reading yet."}]


def test_the_app_says_the_same_where_it_has_no_reading():
    # The App's words are a module of its own, in TypeScript, and the
    # server's are here: nothing holds the two alike but this. The ring's
    # have no stop.
    words = WORDS.read_text(encoding="utf-8")
    [said] = re.findall(r"^ *usageNone: '([^']*)',$", words, re.M)
    assert f"{said}." == NO_READING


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


def test_the_newest_files_are_listed_by_their_names(own, files):
    for at in range(FILES_SHOWN + 2):
        files.put(f"outputs/week/day-{at}.md", b"# Day",
                  changed=RESETS + timedelta(minutes=at))
    [block] = read(own, "files")
    assert block["kind"] == "list"
    assert block["items"][0] == {"title": "day-6.md",
                                 "time": "2026-12-21T01:06:00+00:00"}
    assert [item["title"] for item in block["items"]] == [
        f"day-{at}.md" for at in (6, 5, 4, 3, 2)]


def test_a_picture_has_its_path_under_outputs_and_no_other_file_has_one(
        own, files):
    for at, (path, data) in enumerate((
            ("notes.pdf", b"%PDF-1.4"), ("plan.png", b"# No picture"),
            ("film.png", png()[:-20]), ("map.png", png()),
            ("trips/florence/map 2.png", png(7, 5)))):
        files.put(f"outputs/{path}", data,
                  changed=RESETS + timedelta(minutes=at))
    [block] = read(own, "files")
    assert block["items"] == [
        {"title": "map 2.png", "time": "2026-12-21T01:04:00+00:00",
         "picture": "trips/florence/map 2.png"},
        {"title": "map.png", "time": "2026-12-21T01:03:00+00:00",
         "picture": "map.png"},
        # One cut short, one that is text by its bytes, and a PDF.
        {"title": "film.png", "time": "2026-12-21T01:02:00+00:00"},
        {"title": "plan.png", "time": "2026-12-21T01:01:00+00:00"},
        {"title": "notes.pdf", "time": "2026-12-21T01:00:00+00:00"}]


def test_a_picture_whose_path_no_block_takes_is_listed_without_it(own,
                                                                  files):
    # Each is a picture that opens, and the App could write its address.
    for at, path in enumerate((f"{'x' * 197}.png", "two\nlines/map.png",
                               "map.png ", "map\u202egnp.png")):
        files.put(f"outputs/{path}", png(),
                  changed=RESETS - timedelta(minutes=at))
    opened = []
    opening = files.open_output
    files.open_output = lambda path: opened.append(path) or opening(path)
    [block] = read(own, "files")
    assert [(item["title"], "picture" in item)
            for item in block["items"]] == [
        ("x" * 195 + "….png", False), ("map.png", False),
        ("map.png", False), ("map gnp.png", False)]
    assert opened == []


def test_a_picture_too_large_for_a_list_is_listed_without_it(own, files):
    # The App loads each whole, for a square of 40 points.
    assert (PANEL_PICTURE_BYTES, PANEL_PICTURE_SIDE) == (1024 * 1024, 2048)
    for at, (name, data) in enumerate((
            ("full.png", png_of(1024 * 1024)),
            ("heavy.png", png_of(1024 * 1024 + 1)),
            ("square.png", png(2048, 2048)), ("wide.png", png(2049, 1)),
            ("high.png", png(1, 2049)))):
        files.put(f"outputs/{name}", data,
                  changed=RESETS - timedelta(minutes=at))
    opened = []
    opening = files.open_output
    files.open_output = lambda path: opened.append(path) or opening(path)
    for _ in range(2):
        [block] = read(own, "files")
        assert [(item["title"], item.get("picture"))
                for item in block["items"]] == [
            ("full.png", "full.png"), ("heavy.png", None),
            ("square.png", "square.png"), ("wide.png", None),
            ("high.png", None)]
    # One too large by its size is not opened to learn what it is, and each
    # other is opened once, as for any picture.
    assert opened == [f"outputs/{name}.png"
                      for name in ("full", "square", "wide", "high")]


def test_a_picture_that_cannot_be_opened_now_is_listed_without_it(own,
                                                                  files):
    files.put("outputs/map.png", png(), changed=RESETS)
    files.open_output = lambda path: "not_read"
    assert read(own, "files") == [{"kind": "list", "items": [
        {"title": "map.png", "time": "2026-12-21T01:00:00+00:00"}]}]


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


@pytest.mark.parametrize("count, said", [
    (0, "0 tools"), (1, "1 tool"), (7, "7 tools"), (1024, "1,024 tools")])
def test_a_tools_panel_says_how_many_tools_it_offers(count, said):
    tool = entry(CONNECTED, (Tool("search", "mcp__fares__search"),) * count)
    given = tool_given(tool)
    assert given == Given([{"kind": "text", "text": said}])
    assert fitted(given.blocks, SHIPPED.generic.blocks).dropped == 0


@pytest.mark.parametrize("tool", [None, entry(NOT_SEEN, None)])
def test_a_tool_whose_tools_are_not_known_says_nothing_of_them(tool):
    assert tool_given(tool) == Given([])
