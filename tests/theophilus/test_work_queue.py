"""The work queue (theophilus.work_queue): what an item is, each change of
it and each one refused, and the file it is kept in beside the settings,
written whole; and each thing in the file's place that is never written
over. Every item is made up."""

import json
import os
import stat
import threading
from dataclasses import fields
from datetime import datetime, timedelta, timezone

import pytest

from theophilus.panel_blocks import MOST_ITEMS
from theophilus.work_queue import (
    BROKEN,
    CANNOT_READ,
    FILE_NAME,
    LIMIT,
    MOST_OPEN,
    NEWER_VERSION,
    NOT_A_FILE,
    NOT_A_QUEUE,
    SETTLED_KEPT,
    TOO_LARGE,
    Asked,
    Changed,
    Item,
    QueueRefused,
    QueueUnread,
    WorkQueue,
)

AT = datetime(2026, 12, 12, 9, 30, tzinfo=timezone(timedelta(hours=1)))
DINNER = Asked("answer", "Which night suits dinner with Nina?",
               "Tuesday at 20:00", "Wednesday is before the early train.")
MAP = Asked("review", "Is this map ready to print?", "Yes, print it", None,
            "outputs/florence/oltrarno-map.png")
PACKING = Asked("comment", "What is missing from the packing list?",
                file="outputs/packing-list.md")
ASIDE = f"{FILE_NAME}.broken-1"


@pytest.fixture
def queue(tmp_path):
    return WorkQueue(tmp_path)


def later(minutes):
    return AT + timedelta(minutes=minutes)


def held(queue):
    """The file's items, as JSON."""
    return json.loads(queue.path.read_text())["items"]


def given(queue, number, **values):
    """Give the item numbered number the values given, in the file itself,
    as a later version's answer is."""
    data = json.loads(queue.path.read_text())
    [item] = [each for each in data["items"] if each["id"] == number]
    item.update(values)
    queue.path.write_text(json.dumps(data))


ANSWER_GIVEN = {"answer": "Thursday,\nafter seven.",
                "answered": later(5).isoformat()}


# An item.


def test_an_item_is_eight_fields_and_four_times_and_its_state_is_none(queue):
    queue.add(DINNER, AT)
    assert [field.name for field in fields(Item)] == [
        "id", "kind", "question", "recommendation", "why", "file", "answer",
        "outcome", "asked", "answered", "sent", "settled"]
    assert held(queue) == [{
        "id": 1, "kind": "answer",
        "question": "Which night suits dinner with Nina?",
        "recommendation": "Tuesday at 20:00",
        "why": "Wednesday is before the early train.", "file": None,
        "answer": None, "outcome": None,
        "asked": "2026-12-12T09:30:00+01:00", "answered": None, "sent": None,
        "settled": None}]


@pytest.mark.parametrize("values, state", [
    ({}, "open"),
    (ANSWER_GIVEN, "answered"),
    ({**ANSWER_GIVEN, "sent": later(6).isoformat()}, "with the agent"),
    ({"outcome": "Booked.", "settled": later(9).isoformat()}, "settled"),
    ({**ANSWER_GIVEN, "sent": later(6).isoformat(), "outcome": "Booked.",
      "settled": later(9).isoformat()}, "settled")],
    ids=["open", "answered", "sent", "settled unanswered", "settled"])
def test_how_it_stands_is_told_by_the_times_it_has(queue, values, state):
    queue.add(DINNER, AT)
    given(queue, 1, **values)
    [item] = queue.unsettled() or queue.settled(1)
    assert item.state == state


def test_items_are_numbered_from_one_in_the_order_asked(queue):
    made = [queue.add(asked, later(at))
            for at, asked in enumerate((DINNER, MAP, PACKING))]
    assert [each.item.id for each in made] == [1, 2, 3]
    assert queue.unsettled() == tuple(each.item for each in made)
    assert made[-1] == Changed(made[-1].item, queue.unsettled())
    assert [(item.kind, item.file) for item in queue.unsettled()] == [
        ("answer", None), ("review", "outputs/florence/oltrarno-map.png"),
        ("comment", "outputs/packing-list.md")]


def test_a_number_is_never_given_twice(queue):
    for at in range(3):
        queue.add(DINNER, later(at))
    queue.settle(3, "No longer needed.", later(4))
    assert queue.add(MAP, later(5)).item.id == 4


def test_another_start_reads_what_was_kept(queue, tmp_path):
    queue.add(DINNER, AT.replace(microsecond=250))
    queue.settle(queue.add(MAP, later(1)).item.id, "Printed.", later(2))
    again = WorkQueue(tmp_path)
    assert again.unsettled() == queue.unsettled()
    assert again.settled(10) == queue.settled(10)
    assert again.unsettled()[0].asked == AT


# Its changes.


def test_a_change_keeps_the_number_the_place_and_the_time_it_was_asked(
        queue):
    for at, asked in enumerate((DINNER, MAP)):
        queue.add(asked, later(at))
    made = queue.change(1, PACKING)
    assert [item.id for item in queue.unsettled()] == [1, 2]
    assert made == Changed(queue.unsettled()[0], queue.unsettled())
    assert (made.item.question, made.item.file, made.item.recommendation,
            made.item.why, made.item.asked) == (
        PACKING.question, PACKING.file, None, None, AT)


def test_a_settled_item_leaves_the_open_ones_with_what_came_of_it(queue):
    for at, asked in enumerate((DINNER, MAP)):
        queue.add(asked, later(at))
    made = queue.settle(1, "Booked for two.", later(30))
    assert [item.id for item in queue.unsettled()] == [2]
    assert made == Changed(queue.settled(1)[0], queue.unsettled())
    assert (made.item.outcome, made.item.settled) == ("Booked for two.",
                                                      later(30))


def test_the_settled_are_read_the_latest_first(queue):
    for at in range(3):
        queue.add(DINNER, later(at))
    for number, minutes in ((2, 10), (3, 11), (1, 12)):
        queue.settle(number, "Done.", later(minutes))
    assert [item.id for item in queue.settled(10)] == [1, 3, 2]
    assert [item.id for item in queue.settled(2)] == [1, 3]
    assert queue.settled(0) == ()


def refused(call):
    """The word a change is refused by."""
    with pytest.raises(QueueRefused) as raised:
        call()
    assert str(raised.value) == raised.value.reason
    return raised.value.reason


def test_ten_items_are_open_at_most_and_a_settled_one_makes_room(queue):
    assert MOST_OPEN == MOST_ITEMS == 10
    for at in range(MOST_OPEN):
        queue.add(DINNER, later(at))
    before = queue.path.read_bytes()
    assert refused(lambda: queue.add(MAP, later(20))) == "full"
    assert queue.path.read_bytes() == before
    queue.change(4, MAP)
    queue.settle(4, "Printed.", later(21))
    assert queue.add(PACKING, later(22)).item.id == 11


def test_an_item_the_user_has_answered_is_not_changed_and_can_be_settled(
        queue):
    queue.add(DINNER, AT)
    given(queue, 1, **ANSWER_GIVEN)
    before = queue.path.read_bytes()
    assert refused(lambda: queue.change(1, MAP)) == "has_answer"
    assert queue.path.read_bytes() == before
    settled = queue.settle(1, "Booked for Thursday.", later(9)).item
    assert (settled.answer, settled.question) == (ANSWER_GIVEN["answer"],
                                                  DINNER.question)


@pytest.mark.parametrize("number", [0, 2, 3, -1])
def test_a_number_no_open_item_has_changes_nothing(queue, number):
    queue.add(DINNER, AT)
    queue.settle(queue.add(MAP, later(1)).item.id, "Printed.", later(2))
    before = queue.path.read_bytes()
    assert refused(lambda: queue.change(number, MAP)) == "no_item"
    assert refused(lambda: queue.settle(number, "Done.", AT)) == "no_item"
    assert queue.path.read_bytes() == before


def test_the_last_hundred_settled_are_kept_and_every_open_one(queue):
    first = queue.add(DINNER, AT).item
    for at in range(SETTLED_KEPT + 3):
        number = queue.add(MAP, later(at)).item.id
        queue.settle(number, "Printed.", later(at))
    assert SETTLED_KEPT == 100
    assert queue.unsettled() == (first,)
    kept = [item.id for item in queue.settled(1000)]
    assert kept == list(range(SETTLED_KEPT + 4, 4, -1))
    assert len(held(queue)) == SETTLED_KEPT + 1


@pytest.mark.parametrize("asked", [
    Asked("poll", "Which?"), Asked("answer", ""), Asked("answer", "a\nb"),
    Asked("answer", "x" * 201), Asked("answer", " Which?"),
    Asked("answer", "Which?", recommendation=""),
    Asked("answer", "Which?", why="a\u2028b"), Asked("review", "Ready?"),
    Asked("comment", "Missing?"), Asked("review", "Ready?", file="notes.md"),
    Asked("answer", "Which?", file="outputs/../notes.md")])
def test_nothing_is_written_that_would_not_be_read_again(queue, asked):
    with pytest.raises(ValueError):
        queue.add(asked, AT)
    assert not queue.path.exists()
    queue.add(DINNER, AT)
    before = queue.path.read_bytes()
    with pytest.raises(ValueError):
        queue.change(1, asked)
    with pytest.raises(ValueError):
        queue.settle(1, "two\nlines", later(1))
    assert queue.path.read_bytes() == before


# Its file.


def test_a_missing_file_is_an_empty_queue_and_reading_makes_none(queue):
    assert queue.unsettled() == queue.settled(10) == ()
    assert not queue.path.exists()


def test_the_file_is_its_owners_alone_and_nothing_is_left_beside_it(
        queue, tmp_path):
    (tmp_path / f".{FILE_NAME}.k2j3h4.new").write_bytes(b"half")
    queue.add(DINNER, AT)
    assert stat.S_IMODE(os.stat(queue.path).st_mode) == 0o600
    assert os.listdir(tmp_path) == [FILE_NAME] == ["work_queue.json"]


def test_words_in_any_script_are_kept_as_they_are_written(queue):
    queue.add(Asked("answer", "Is 晚餐 at 八点 fine? 🌊"), AT)
    assert "Is 晚餐 at 八点 fine? 🌊" in queue.path.read_text("utf-8")
    assert queue.unsettled()[0].question == "Is 晚餐 at 八点 fine? 🌊"


def test_the_longest_items_fit_in_what_is_read(queue):
    line = "🌊" * 200
    long = Asked("review", line, line, line,
                 "outputs/" + "/".join(["晚" * 80] * 16) + "/a.md")
    for at in range(SETTLED_KEPT):
        queue.settle(queue.add(long, later(at)).item.id, line, later(at))
    for at in range(MOST_OPEN):
        queue.add(long, later(at))
    assert os.stat(queue.path).st_size < LIMIT / 2
    assert len(queue.unsettled()) == MOST_OPEN


def test_a_write_that_fails_leaves_the_file_as_it_was(queue, tmp_path,
                                                      monkeypatch):
    queue.add(DINNER, AT)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    for change in (lambda: queue.add(MAP, AT), lambda: queue.change(1, MAP),
                   lambda: queue.settle(1, "Done.", AT)):
        with pytest.raises(OSError):
            change()
    monkeypatch.undo()
    assert [item.question for item in queue.unsettled()] == [DINNER.question]
    assert os.listdir(tmp_path) == [FILE_NAME]


def test_a_folder_that_cannot_be_flushed_after_it_fails_no_change(
        queue, monkeypatch):
    flushed = os.fsync

    def fails_for_a_folder(descriptor):
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError(5, "Input/output error")
        flushed(descriptor)
    monkeypatch.setattr(os, "fsync", fails_for_a_folder)
    assert queue.add(DINNER, AT).item == queue.unsettled()[0]


def test_changes_made_at_once_are_all_kept(queue):
    makers = [threading.Thread(target=queue.add, args=(DINNER, AT))
              for _ in range(MOST_OPEN)]
    for maker in makers:
        maker.start()
    for maker in makers:
        maker.join()
    assert [item.id for item in queue.unsettled()] == list(range(1, 11))


# What is in its place and is not read.


def an_item(**values):
    return {"id": 1, "kind": "answer", "question": "Which night?",
            "recommendation": None, "why": None, "file": None,
            "answer": None, "outcome": None, "asked": AT.isoformat(),
            "answered": None, "sent": None, "settled": None, **values}


def a_file(*items, **values):
    return json.dumps({"version": 1, "items": list(items), **values}
                      ).encode()


def without(member):
    return {key: value for key, value in an_item().items() if key != member}


NOT_QUEUES = {
    "empty": b"", "cut short": b'{"version": 1, "items": [{"id"',
    "a list": b"[]", "not UTF-8": b"\xff\xfe", "too deep": b"[" * 200_000,
    "no version": b'{"items": []}', "version 0": a_file(version=0),
    "a version in words": a_file(version="1"),
    "true as a version": a_file(version=True),
    "a member more": a_file(shown=True), "no items": b'{"version": 1}',
    "items no list": a_file(items=7), "an item no object": a_file("Which?"),
    "an item's member missing": a_file(without("why")),
    "an item's member more": a_file(an_item(state="open")),
    "an ID in words": a_file(an_item(id="1")),
    "ID 0": a_file(an_item(id=0)),
    "one ID twice": a_file(an_item(), an_item()),
    "out of order": a_file(an_item(id=2), an_item(id=1)),
    "another kind": a_file(an_item(kind="poll")),
    "a kind no word": a_file(an_item(kind=["answer"])),
    "no question": a_file(an_item(question=None)),
    "a question of two lines": a_file(an_item(question="a\nb")),
    "a review of nothing": a_file(an_item(kind="review")),
    "a file elsewhere": a_file(an_item(file="uploads/a.md")),
    "no time asked": a_file(an_item(asked=None)),
    "a time of no zone": a_file(an_item(asked="2026-12-12T09:30:00")),
    "a time in words": a_file(an_item(asked="today")),
    "a time that is a number": a_file(an_item(asked=1765528200)),
    "an answer never given": a_file(an_item(answer="Yes")),
    "answered with nothing": a_file(an_item(answered=AT.isoformat())),
    "an answer of spaces": a_file(an_item(answer=" ",
                                          answered=AT.isoformat())),
    "half a pair in an answer": a_file(an_item(answer="\ud800",
                                               answered=AT.isoformat())),
    "sent and not answered": a_file(an_item(sent=AT.isoformat())),
    "settled with no outcome": a_file(an_item(settled=AT.isoformat())),
    "an outcome and not settled": a_file(an_item(outcome="Done."))}


def unread(queue):
    """The word for why the queue is not read, by each of its reads and
    each change that needs what it holds."""
    words = set()
    for call in (queue.unsettled, lambda: queue.settled(5),
                 lambda: queue.change(1, MAP),
                 lambda: queue.settle(1, "Done.", AT)):
        with pytest.raises(QueueUnread) as raised:
            call()
        assert str(raised.value) == raised.value.reason
        words.add(raised.value.reason)
    [word] = words
    return word


def test_the_form_these_files_break_is_read():
    # So that each below is refused for the one thing it breaks.
    assert json.loads(a_file(an_item())) == {"version": 1,
                                             "items": [an_item()]}


def test_a_file_of_the_form_is_read(queue):
    queue.path.write_bytes(a_file(an_item(), an_item(id=7, **ANSWER_GIVEN)))
    assert [(item.id, item.state) for item in queue.unsettled()] == [
        (1, "open"), (7, "answered")]


@pytest.mark.parametrize("text", NOT_QUEUES.values(), ids=NOT_QUEUES)
def test_a_broken_file_is_set_aside_by_the_next_item_and_never_written_over(
        queue, tmp_path, text):
    queue.path.write_bytes(text)
    assert unread(queue) == NOT_A_QUEUE
    assert queue.path.read_bytes() == text
    assert os.listdir(tmp_path) == [FILE_NAME]
    made = queue.add(DINNER, AT)
    assert (made.item.id, made.set_aside) == (1, NOT_A_QUEUE)
    assert (tmp_path / ASIDE).read_bytes() == text
    assert queue.unsettled() == (made.item,)
    assert queue.add(MAP, AT).set_aside is None


def test_each_broken_file_is_set_aside_under_a_name_of_its_own(queue,
                                                               tmp_path):
    for text in (b"first", b"second", b"third"):
        queue.path.write_bytes(text)
        queue.add(DINNER, AT)
    assert [(tmp_path / f"{FILE_NAME}.broken-{number}").read_bytes()
            for number in (1, 2, 3)] == [b"first", b"second", b"third"]
    assert len(os.listdir(tmp_path)) == 4


def test_a_file_too_large_is_set_aside_whole(queue, tmp_path):
    queue.path.write_bytes(b" " * (LIMIT + 1))
    assert unread(queue) == TOO_LARGE
    assert queue.add(DINNER, AT).set_aside == TOO_LARGE
    assert os.stat(tmp_path / ASIDE).st_size == LIMIT + 1


def test_a_link_is_not_followed_and_is_set_aside_as_a_link(queue, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.write_bytes(a_file(an_item()))
    queue.path.symlink_to(elsewhere)
    assert unread(queue) == NOT_A_FILE
    assert queue.add(MAP, AT).set_aside == NOT_A_FILE
    assert (tmp_path / ASIDE).is_symlink() and not queue.path.is_symlink()
    assert elsewhere.read_bytes() == a_file(an_item())


@pytest.mark.parametrize("make", [os.mkdir, os.mkfifo],
                         ids=["folder", "fifo"])
def test_a_thing_that_is_no_file_is_set_aside_and_holds_nobody(
        queue, tmp_path, make):
    make(queue.path)
    assert unread(queue) == NOT_A_FILE
    assert queue.add(DINNER, AT).set_aside == NOT_A_FILE
    assert (tmp_path / ASIDE).exists() and len(queue.unsettled()) == 1


def kept_as_it_is(queue, reason):
    """That a file out of reach refuses every read and change with reason,
    an item added among them, and is not set aside."""
    assert unread(queue) == reason and reason not in BROKEN
    with pytest.raises(QueueUnread) as raised:
        queue.add(DINNER, AT)
    assert raised.value.reason == reason
    assert os.listdir(queue.path.parent) == [FILE_NAME]


def test_a_newer_versions_file_is_kept_and_nothing_is_added(queue):
    text = json.dumps({"version": 2, "piles": []})
    queue.path.write_text(text)
    kept_as_it_is(queue, NEWER_VERSION)
    assert queue.path.read_text() == text


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_a_file_the_system_cannot_read_is_kept_and_nothing_is_added(queue):
    queue.add(DINNER, AT)
    text = queue.path.read_bytes()
    queue.path.chmod(0)
    try:
        kept_as_it_is(queue, CANNOT_READ)
    finally:
        queue.path.chmod(0o600)
    assert queue.path.read_bytes() == text


def test_a_broken_file_that_cannot_be_set_aside_is_not_written_over(
        queue, monkeypatch):
    queue.path.write_bytes(b"broken")

    def refusing(*given):
        raise OSError(1, "Operation not permitted")
    monkeypatch.setattr(os, "rename", refusing)
    with pytest.raises(OSError):
        queue.add(DINNER, AT)
    assert queue.path.read_bytes() == b"broken"


def test_an_item_not_of_the_form_sets_nothing_aside(queue, tmp_path):
    queue.path.write_bytes(b"broken")
    with pytest.raises(ValueError):
        queue.add(Asked("answer", ""), AT)
    assert os.listdir(tmp_path) == [FILE_NAME]
