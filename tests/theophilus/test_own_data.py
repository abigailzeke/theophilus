"""The server's own data for the dashboard (theophilus.own_data): what each
of its six panels holds, what each says when the server has nothing yet,
how many things wait for the user, which readings are of a time and which it
is, and what the generic panel says of a tool. Every block is held to its
panel's definition as it ships, and so is which panel counts. Every file and
time is made up."""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from fakes import DAY_START, FakeFiles, FakeMemory
from files_support import png, png_of
from test_api_server_earlier import Conversation
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from test_outputs import opened_of, read_of
from theophilus.conversation import (
    memory_update,
    next_update_at,
    updates_by_messages,
)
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
from theophilus.panel_blocks import (
    MOST_ITEMS,
    Given,
    NotFilled,
    fitted,
    is_moment,
)
from theophilus.panel_definitions import OWN, shipped
from theophilus.plain_text import LINE_LENGTH
from theophilus.ports.conversation import ConversationUnavailable
from theophilus.ports.files import GONE, NOT_A_FILE, NOT_READ
from theophilus.ports.memory import MemoryUnavailable, Parties
from theophilus.ports.provider import (
    DONE,
    FAILED,
    STOPPED,
    WORKING,
    Subagent,
    Usage,
)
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
READ_AT = datetime(2026, 12, 12, 22, 40, 5, 250999, tzinfo=timezone.utc)


class Reads:
    """The memory's reads that memory_update makes, over the fake."""

    def __init__(self, memory):
        self._memory = memory

    def __getattr__(self, name):
        return getattr(self._memory, name)

    def latest_updates(self, limit):
        return updates_by_messages(self, limit)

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
                   context=lambda: (*made.numbers, made.replied_at),
                   next_update=lambda: next_update_at(Reads(memory)),
                   usage=lambda: made.held,
                   subagents=lambda: ("s-1", made.started),
                   newest=outputs.newest, file_at=outputs.at,
                   found=outputs.found)
    made.held, made.numbers, made.replied_at = None, (None, None), None
    made.started = ()
    return made


def alone(**given):
    """The server's own data with nothing in it, but for what is given."""
    return OwnData(**{
        "queue": lambda: (), "update": dict,
        "context": lambda: (None, None, None),
        "next_update": lambda: None, "usage": lambda: None,
        "subagents": lambda: (None, ()), "newest": lambda most: (),
        "file_at": None, "found": None, **given})


def read(own, panel):
    """A panel's blocks, once every one is found to fit its definition."""
    [definition] = [each for each in SHIPPED.panels if each.id == panel]
    given = own.read(panel)
    found = fitted(given.blocks, definition.blocks)
    assert (list(found.blocks), found.dropped) == (given.blocks, 0)
    # A number is given only where the definition asks for one, and a time
    # only in its form.
    assert definition.count or given.count is None
    assert given.as_of is None or is_moment(given.as_of)
    return given.blocks


def read_fitted(own, panel):
    """A panel's blocks as the App is given them."""
    [definition] = [each for each in SHIPPED.panels if each.id == panel]
    found = fitted(own.read(panel).blocks, definition.blocks)
    assert found.dropped == 0
    return found.blocks


def test_it_fills_every_panel_that_ships_as_its_own(own):
    for definition in SHIPPED.panels:
        assert definition.source == OWN
        assert read(own, definition.id)


def test_the_usage_and_the_context_are_each_of_the_time_of_their_reading(
        own, files, queue):
    files.put("outputs/plan.md", b"# Plan", changed=RESETS)
    queue.add(Asked("answer", "Which night?"), AT_FOUR)
    own.held = Usage(604800, 0.42, RESETS, READ_AT)
    own.numbers, own.replied_at = (18000, 200000), AT_FOUR
    own.started = subagents(WORKING, DONE)
    # What else is read is read now, whatever times it holds.
    assert {definition.id: own.read(definition.id).as_of
            for definition in SHIPPED.panels} == {
        "queue": None, "memory": None, "subagents": None, "files": None,
        "usage": "2026-12-12T22:40:05.250+00:00",
        "context": "2026-12-13T04:00:00.000+08:00"}


def test_a_reading_whose_time_is_not_known_says_none(own):
    own.held, own.numbers = Usage(604800, 0.42, RESETS), (18000, 200000)
    for panel in ("usage", "context"):
        assert read(own, panel) != [{"kind": "text", "text": NO_READING}]
        assert own.read(panel).as_of is None


@pytest.mark.parametrize("numbers", [(None, None), (18000, None),
                                     (None, 200000), (18000, 0)])
def test_with_no_reading_there_is_no_time_of_one(own, numbers):
    # As of a reply that gave no numbers.
    own.numbers, own.replied_at = numbers, AT_FOUR
    for panel in ("usage", "context"):
        assert read(own, panel) == [{"kind": "text", "text": NO_READING}]
        assert own.read(panel).as_of is None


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
        {"number": 1, "revision": 1, "asks": "answer",
         "question": "Which night suits dinner with Nina?",
         "suggestion": "Tuesday at 20:00",
         "why": "Wednesday is before the early train.",
         "time": "2026-12-13T04:00:00+08:00", "answered": None},
        # Of a file that is not there, as none here is: it is asked all the
        # same, with no picture.
        {"number": 2, "revision": 1, "asks": "review",
         "question": "Is this map ready to print?",
         "suggestion": "Yes, print it", "why": None,
         "file": "florence/oltrarno-map.png",
         "file_name": "oltrarno-map.png",
         "time": "2026-12-13T04:01:00+08:00", "answered": None},
        {"number": 3, "revision": 1, "asks": "comment",
         "question": "What is missing from the packing list?",
         "suggestion": None, "why": None, "file": "packing-list.md",
         "file_name": "packing-list.md",
         "time": "2026-12-13T04:02:00+08:00", "answered": None},
        {"number": 4, "revision": 1, "asks": "answer",
         "question": "Is the last page right?", "suggestion": None,
         "why": None, "file": "plan.pdf", "file_name": "plan.pdf",
         "time": "2026-12-13T04:03:00+08:00", "answered": None}]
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


def test_an_answered_item_is_shown_as_answered_and_no_longer_waits(own,
                                                                   queue):
    for _ in range(3):
        queue.add(Asked("answer", "Which night?"), AT_FOUR)
    queue.change(2, Asked("answer", "Which day?"))
    queue.answer({2: 2, 1: 1}, "m-1", AT_FOUR + timedelta(hours=1))
    # In the order asked, those answered among them, and never the time.
    [block] = read_fitted(own, "queue")
    assert [(item["number"], item["revision"], item.get("answered"))
            for item in block["items"]] == [(1, 1, True), (2, 2, True),
                                            (3, 1, None)]
    assert "answered" not in block["items"][2]
    assert own.read("queue").count == 1
    # With every one answered nothing waits, and each is still shown.
    queue.answer({3: 1}, "m-1", AT_FOUR)
    assert not own.read("queue").count
    assert len(read_fitted(own, "queue")[0]["items"]) == 3


def test_a_full_queue_at_its_longest_is_shown_whole(own, queue, files):
    line, path = "x" * 200, f"{'y' * 100}/{'z' * 95}.png"
    files.put(f"outputs/{path}", png(), changed=RESETS)
    for _ in range(10):
        queue.add(Asked("comment", line, line, line, f"outputs/{path}"),
                  AT_FOUR)
    queue.answer({1: 1}, "m-1", AT_FOUR)
    [block] = read_fitted(own, "queue")
    assert [item["number"] for item in block["items"]] == [*range(1, 11)]
    assert block["items"][0] == {
        "number": 1, "revision": 1, "asks": "comment", "question": line,
        "suggestion": line, "why": line, "file": path,
        "file_name": f"{'z' * 95}.png", "media_type": "image/png",
        "bytes": len(png()), "picture": path,
        "changed": "2026-12-21T01:00:00.000000000+00:00",
        "time": "2026-12-13T04:00:00+08:00", "answered": True}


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
        {"number": 1, "revision": 1, "asks": "review", "question": "Ready?",
         "suggestion": None, "why": None,
         **({"file_name": name} if name else {}),
         "time": "2026-12-13T04:00:00+08:00", "answered": None}]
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
    assert read == {path: len(png())}
    # The files' panel is told of the same version with nothing read again.
    [block] = own.read("files").blocks
    assert block["items"][0]["picture"] == "trips/map.png"
    assert read == {path: len(png())}
    # Another version of it is another file: a text, by its bytes.
    files.put(path, b"# No picture", changed=RESETS + timedelta(minutes=1))
    assert picture_asked(own) is None
    files.remove_output(path)
    assert picture_asked(own) is None


def test_a_file_made_again_is_told_from_the_one_before_by_when_it_changed(
        own, queue, files):
    path, asked = "outputs/trips/map.png", []
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    for data, past in ((png(), timedelta(0)), (png(), timedelta(0)),
                       (png(3, 4), timedelta(microseconds=1)),
                       (b"# No picture", timedelta(seconds=1)),
                       (b"# No pasture", timedelta(seconds=2))):
        files.put(path, data, changed=RESETS + past)
        [block] = own.read("queue").blocks
        asked += block["items"]
    # Within one second too, and with nothing else of the question changed
    # but its size; and a file that is no picture at the same size too.
    assert [item.pop("changed", None) for item in asked] == [
        "2026-12-21T01:00:00.000000000+00:00",
        "2026-12-21T01:00:00.000000000+00:00",
        "2026-12-21T01:00:00.000001000+00:00",
        "2026-12-21T01:00:01.000000000+00:00",
        "2026-12-21T01:00:02.000000000+00:00"]
    assert [(item.pop("media_type"), item.pop("bytes")) for item in asked] \
        == [("image/png", len(png())), ("image/png", len(png())),
            ("image/png", len(png(3, 4))), ("text/plain", 12),
            ("text/plain", 12)]
    assert asked[3] == asked[4]
    assert asked[0] == asked[1] == asked[2] == {**asked[3], "picture":
                                                "trips/map.png"}


@pytest.mark.parametrize("name, data, media_type", [
    ("plan.md", b"# Plan", "text/markdown"), ("days.csv", b"", "text/csv"),
    ("ticket.pdf", b"%PDF-1.4", "application/pdf"),
    ("map.png", png(), "image/png"),
    ("large.png", png_of(1024 * 1024 + 1), "image/png"),
    # Named for what it is not: its bytes tell.
    ("notes.png", b"# No picture", "text/plain")])
def test_a_file_that_a_press_opens_has_its_type_its_size_and_when_it_changed(
        own, queue, files, name, data, media_type):
    files.put(f"outputs/trips/{name}", data,
              changed=RESETS + timedelta(microseconds=250999))
    queue.add(Asked("review", "Ready?", file=f"outputs/trips/{name}"),
              AT_FOUR)
    [asked], [listed] = [read_fitted(own, panel)[0]["items"]
                         for panel in ("queue", "files")]
    # The same in a list as in a question, whatever the file is.
    for item in (asked, listed):
        assert (item["file"], item["media_type"], item["bytes"],
                item["changed"]) == (
            f"trips/{name}", media_type, len(data),
            "2026-12-21T01:00:00.250999000+00:00")
        assert "refused" not in item


@pytest.mark.parametrize("name, data, why", [
    ("archive.zip", b"PK\x03\x04\xff", "unsupported_type"),
    ("film.png", png()[:-20], "unreadable"),
    ("scan.png", png_of(8 * 1024 * 1024 + 1), "too_large"),
    ("long.png", png(4097, 1), "too_many_pixels"),
    ("back\\slash.md", b"# Plan", "bad_name"),
    ("locked.md", b"# Plan", "not_read")])
def test_a_file_that_cannot_be_opened_is_still_there_and_a_list_says_why(
        own, queue, files, name, data, why):
    files.put(f"outputs/trips/{name}", data, changed=RESETS)
    if name == "locked.md":
        files.unreadable.add(f"outputs/trips/{name}")
    queue.add(Asked("review", "Ready?", file=f"outputs/trips/{name}"),
              AT_FOUR)
    [asked], [listed] = [read_fitted(own, panel)[0]["items"]
                         for panel in ("queue", "files")]
    assert listed == {"title": name, "time": "2026-12-21T01:00:00+00:00",
                      "file": f"trips/{name}", "refused": why}
    assert asked == {
        "number": 1, "revision": 1, "asks": "review", "question": "Ready?",
        "file": f"trips/{name}", "file_name": name,
        "time": "2026-12-13T04:00:00+08:00"}
    # Gone, its question has it still, and nothing to press.
    files.remove_output(f"outputs/trips/{name}")
    [[gone]] = [read_fitted(own, "queue")[0]["items"]]
    assert gone == asked


@pytest.mark.parametrize("why", [GONE, NOT_A_FILE, NOT_READ])
def test_a_question_whose_file_went_as_it_was_read_has_its_path_and_its_name(
        own, queue, files, why):
    path = "outputs/trips/map.png"
    files.put(path, png())
    queue.add(Asked("review", "Ready?", file=path), AT_FOUR)
    # It is there as it is looked for, and no longer as its bytes are read.
    answers = [files.open_output(path), why]
    files.open_output = lambda path: answers.pop(0)
    [block] = read_fitted(own, "queue")
    assert answers == [] and block["items"] == [
        {"number": 1, "revision": 1, "asks": "review", "question": "Ready?",
         "file": "trips/map.png", "file_name": "map.png",
         "time": "2026-12-13T04:00:00+08:00"}]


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
               for each in ("queue", "usage", "subagents", "files"))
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
    own = alone(context=lambda: (18000, 200000, None))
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
    own = alone(context=lambda: (18000, 200000, None), next_update=broken)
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
    # server's are here: nothing holds the two alike but this. The bar's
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


# The subagents.


def subagents(*states):
    """A subagent in each of states, in the order they started: the nth
    called "Part n", on the step "Page n", started n minutes after four; and,
    unless it works, ended n minutes before five."""
    return tuple(Subagent(
        f"a-{at}", f"Part {at}", f"Page {at}", state,
        AT_FOUR + timedelta(minutes=at), None if state == WORKING else
        AT_FOUR + timedelta(minutes=60 - at))
        for at, state in enumerate(states, 1))


def clock(minutes):
    """The time that many minutes after four, as the panel gives it."""
    return f"2026-12-13T04:{minutes:02}:00.000+08:00"


def test_with_no_subagent_started_a_line_says_so(own):
    assert read(own, "subagents") == [
        {"kind": "text", "text": "No recent subagents."}]


@pytest.mark.parametrize("states, status", [
    # Some at work, with no other and with some of each.
    ([WORKING, WORKING, WORKING], {"tone": "waiting", "text": "3 working"}),
    ([DONE, WORKING, STOPPED, FAILED, WORKING],
     {"tone": "waiting", "text": "2 working",
      "note": "1 failed, 1 stopped"}),
    ([WORKING, DONE, DONE],
     {"tone": "waiting", "text": "1 working", "note": "2 finished"}),
    ([WORKING, STOPPED],
     {"tone": "waiting", "text": "1 working", "note": "1 stopped"}),
    # None at work, and some that failed.
    ([FAILED], {"tone": "wrong", "text": "1 failed"}),
    ([DONE, FAILED, DONE, STOPPED, FAILED],
     {"tone": "wrong", "text": "2 failed", "note": "1 stopped, 2 finished"}),
    ([FAILED, DONE], {"tone": "wrong", "text": "1 failed",
                      "note": "1 finished"}),
    # None of those, and some that were stopped.
    ([STOPPED, STOPPED], {"tone": "waiting", "text": "2 stopped"}),
    ([STOPPED, DONE, DONE, DONE], {"tone": "waiting", "text": "1 stopped",
                                   "note": "3 finished"}),
    # All of them finished: when the last to end did, which is the first here.
    ([DONE], {"tone": "good", "text": "1 finished", "time": clock(59)}),
    ([DONE] * 5, {"tone": "good", "text": "5 finished", "time": clock(59)})],
    ids=lambda given: "-".join(given) if isinstance(given, list) else "")
def test_how_they_stand_together_leads_with_two_other_counts_at_the_most(
        own, states, status):
    own.started = subagents(*states)
    first, *_ = read_fitted(own, "subagents")
    assert first == {"kind": "status", **status}


@pytest.mark.parametrize("states, said", [
    ([DONE, WORKING, STOPPED, FAILED, DONE], ["2 finished."]),
    ([WORKING, STOPPED, FAILED], []), ([FAILED, STOPPED, DONE], []),
    ([FAILED, STOPPED, WORKING, *[DONE] * 9],
     ["9 finished.", "2 more are not listed."])],
    ids=lambda given: str(len(given)))
def test_a_count_that_the_status_has_no_room_for_is_said_under_the_list(
        own, states, said):
    own.started = subagents(*states)
    _, block, *under = read_fitted(own, "subagents")
    assert block["kind"] == "list"
    assert under == [{"kind": "text", "text": words} for words in said]


def test_one_alone_at_work_is_named_under_that(own):
    own.started = subagents(WORKING)
    assert read(own, "subagents") == [
        {"kind": "status", "tone": "waiting", "text": "1 working",
         "note": "Part 1"},
        {"kind": "list", "items": [
            {"title": "Part 1", "note": "Page 1", "detail": "Working",
             "time": clock(1), "tone": "waiting"}]}]


def test_those_at_work_are_listed_first_and_then_the_last_to_end(own):
    own.started = subagents(WORKING, FAILED, STOPPED, WORKING, DONE)
    _, block, *_ = read_fitted(own, "subagents")
    # In the order they started; and a step is said of nothing that ended,
    # nor a mark of one that was stopped.
    assert block == {"kind": "list", "items": [
        {"title": "Part 1", "note": "Page 1", "detail": "Working",
         "time": clock(1), "tone": "waiting"},
        {"title": "Part 4", "note": "Page 4", "detail": "Working",
         "time": clock(4), "tone": "waiting"},
        {"title": "Part 2", "detail": "Failed", "time": clock(58),
         "tone": "wrong"},
        {"title": "Part 3", "detail": "Stopped", "time": clock(57)},
        {"title": "Part 5", "detail": "Finished", "time": clock(55),
         "tone": "good"}]}


def test_one_with_no_title_and_no_step_yet_is_said_as_what_it_is(own):
    own.started = (Subagent("a-1", "", None, WORKING, AT_FOUR),)
    assert read_fitted(own, "subagents") == (
        {"kind": "status", "tone": "waiting", "text": "1 working",
         "note": "Subagent"},
        {"kind": "list", "items": [
            {"title": "Subagent", "detail": "Working", "time": clock(0),
             "tone": "waiting"}]})


def test_a_title_and_a_step_at_their_longest_are_shown_whole(own):
    line = "x" * LINE_LENGTH
    own.started = (Subagent("a-1", line, line, WORKING, AT_FOUR),)
    status, block = read(own, "subagents")
    assert (status["note"], block["items"][0]["title"],
            block["items"][0]["note"]) == (line, line, line)


@pytest.mark.parametrize("many, said", [
    (10, []), (11, ["1 more is not listed."]),
    (16, ["6 more are not listed."])])
def test_more_than_a_list_holds_are_all_counted_and_said_not_to_be_listed(
        own, many, said):
    own.started = subagents(*[DONE] * (many - 9), *[WORKING] * 9)
    status, block, *more = read_fitted(own, "subagents")
    assert (status["text"], status["note"]) == ("9 working",
                                                f"{many - 9} finished")
    assert len(block["items"]) == MOST_ITEMS == 10
    # Those at work, and the last that ended.
    assert [item["title"] for item in block["items"]] == [
        *(f"Part {at}" for at in range(many - 8, many + 1)), "Part 1"]
    assert more == [{"kind": "text", "text": words} for words in said]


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
    assert block["items"][0] == {
        "title": "day-6.md", "time": "2026-12-21T01:06:00+00:00",
        "file": "week/day-6.md", "media_type": "text/markdown", "bytes": 5,
        "changed": "2026-12-21T01:06:00.000000000+00:00"}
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
    assert [{key: item.get(key) for key in ("title", "time", "file",
                                            "picture")}
            for item in block["items"]] == [
        {"title": title, "time": f"2026-12-21T01:0{at}:00+00:00",
         "file": file, "picture": picture}
        for title, at, file, picture in (
            ("map 2.png", 4, *["trips/florence/map 2.png"] * 2),
            ("map.png", 3, *["map.png"] * 2),
            # One cut short, one that is text by its bytes, and a PDF.
            ("film.png", 2, "film.png", None),
            ("plan.png", 1, "plan.png", None),
            ("notes.pdf", 0, "notes.pdf", None))]


def test_a_file_whose_path_no_block_takes_is_listed_by_its_name_alone(own,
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
    assert [(item["title"], set(item)) for item in block["items"]] == [
        (title, {"title", "time"}) for title in (
            "x" * 195 + "….png", "map.png", "map.png", "map gnp.png")]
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
    # Each is opened once, for what it is, whatever its size.
    assert opened == [f"outputs/{name}.png" for name in (
        "full", "heavy", "square", "wide", "high")]


@pytest.mark.parametrize("why", [GONE, NOT_A_FILE, NOT_READ])
def test_a_file_that_went_since_it_was_listed_stands_there_with_why(
        own, files, why):
    files.put("outputs/map.png", png(), changed=RESETS)
    files.open_output = lambda path: why
    assert read(own, "files") == [{"kind": "list", "items": [
        {"title": "map.png", "time": "2026-12-21T01:00:00+00:00",
         "file": "map.png", "refused": why}]}]


def test_a_file_written_since_it_was_listed_has_the_size_it_was_read_at(
        own, files):
    files.put("outputs/plan.md", b"# Plan", changed=RESETS)
    opening = files.open_output

    def written(path):
        files.put(path, b"# The whole plan", changed=RESETS)
        return opening(path)
    files.open_output = written
    [block] = read(own, "files")
    assert [item["bytes"] for item in block["items"]] == [16]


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
