"""The work queue (theophilus.work_queue): what an item is, each change of
it and each one refused, what an answer of the user's is taken for and when
it stands, and the file it is kept in beside the settings, written whole; a
file of the version before, read and written as this one's; and each thing in
the file's place that is never written over. Every item is made up."""

import json
import os
import stat
import threading
import time
from dataclasses import fields, replace
from datetime import datetime, timedelta, timezone
from functools import partial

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
    Answered,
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


def at_once(*changes):
    """Make each change on a thread of its own, all at once."""
    makers = [threading.Thread(target=change) for change in changes]
    for maker in makers:
        maker.start()
    for maker in makers:
        maker.join()


# An item.


def test_an_item_is_nine_fields_and_three_times_and_none_is_an_answer(
        queue):
    queue.add(DINNER, AT)
    assert [field.name for field in fields(Item)] == [
        "id", "kind", "question", "recommendation", "why", "file", "outcome",
        "revision", "answered_by", "asked", "answered", "settled"]
    assert held(queue) == [{
        "id": 1, "kind": "answer",
        "question": "Which night suits dinner with Nina?",
        "recommendation": "Tuesday at 20:00",
        "why": "Wednesday is before the early train.", "file": None,
        "outcome": None, "revision": 1, "answered_by": None,
        "asked": "2026-12-12T09:30:00+01:00", "answered": None,
        "settled": None}]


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


def test_each_replacement_is_the_next_revision_whatever_it_changed(queue):
    queue.add(MAP, AT)
    made = [queue.change(1, asked).item.revision for asked in (
        replace(MAP, question="Is this map ready now?"),
        replace(MAP, question="Is this map ready now?",
                recommendation="Yes, on A3"),
        replace(MAP, question="Is this map ready now?",
                recommendation="Yes, on A3", file="outputs/map-2.png"),
        replace(MAP, question="Is this map ready now?",
                recommendation="Yes, on A3", file="outputs/map-2.png"))]
    assert made == [2, 3, 4, 5]
    # It is each item's own, and neither an answer nor a settling is one.
    assert queue.add(DINNER, AT).item.revision == 1
    queue.answer({1: 5}, "m-1", later(1))
    assert queue.settle(1, "Printed.", later(2)).item.revision == 5


# The user's answers.


def test_an_answer_leaves_when_it_was_first_given_and_the_item_open(queue):
    for asked in (DINNER, MAP, PACKING):
        queue.add(asked, AT)
    given = later(5).replace(microsecond=250)
    assert queue.answer({3: 1, 1: 1}, "m-1", given) == \
        Answered({1: True, 3: True}, (1, 3))
    assert [(item.id, item.answered) for item in queue.unsettled()] == [
        (1, later(5)), (2, None), (3, later(5))]
    assert [item["answered"] for item in held(queue)] == [
        later(5).isoformat(), None, later(5).isoformat()]


def test_an_answered_item_is_one_of_the_ten_until_it_is_settled(queue):
    for at in range(MOST_OPEN):
        queue.add(DINNER, later(at))
    queue.answer({number: 1 for number in range(1, 11)}, "m-1", later(20))
    assert refused(lambda: queue.add(MAP, later(21))) == "full"
    queue.settle(4, "Booked for two.", later(22))
    assert queue.add(MAP, later(23)).item.id == 11


def test_a_second_answer_and_a_settling_leave_the_time_of_the_first(queue):
    queue.add(DINNER, AT)
    queue.answer({1: 1}, "m-1", later(5))
    before = queue.path.read_bytes()
    assert queue.answer({1: 1}, "m-1", later(9)) == Answered({1: True}, ())
    assert queue.path.read_bytes() == before
    settled = queue.settle(1, "Booked for two.", later(12)).item
    assert (settled.answered, settled.settled) == (later(5), later(12))


@pytest.mark.parametrize("asked", [
    replace(MAP, question="Is this map ready now?"),
    replace(MAP, recommendation="Yes, on A3"),
    replace(MAP, file="outputs/florence/map-2.png"), MAP],
    ids=["question", "suggestion", "file", "nothing"])
def test_an_item_replaced_asks_again_whatever_was_replaced(queue, asked):
    queue.add(MAP, AT)
    queue.answer({1: 1}, "m-1", later(5))
    assert queue.change(1, asked).item.answered is None
    assert queue.unsettled()[0].answered is None
    # And the answer to what it asks now is another first one.
    assert queue.answer({1: 2}, "m-1", later(7)) == Answered({1: True}, (1,))
    assert queue.unsettled()[0].answered == later(7)


@pytest.mark.parametrize("quoted, taken", [
    ({1: 1}, {1: False}), ({1: 3}, {1: False}), ({2: 1}, {}), ({9: 1}, {}),
    ({1: 1, 2: 1, 9: 1}, {1: False})],
    ids=["earlier", "later", "settled", "never", "all"])
def test_an_answer_to_another_revision_or_to_none_there_changes_no_byte(
        queue, quoted, taken):
    for asked in (DINNER, MAP):
        queue.add(asked, AT)
    queue.change(1, PACKING)
    queue.settle(2, "Printed.", later(1))
    before = queue.path.read_bytes(), os.stat(queue.path).st_ino
    assert queue.answer(quoted, "m-1", later(5)) == Answered(taken, ())
    assert (queue.path.read_bytes(), os.stat(queue.path).st_ino) == before


def test_the_answers_of_one_message_are_written_at_once(queue, monkeypatch):
    for asked in (DINNER, MAP, PACKING):
        queue.add(asked, AT)
    queue.change(2, DINNER)
    writes = []
    writing = os.replace
    monkeypatch.setattr(os, "replace", lambda *given: writes.append(1) or
                        writing(*given))
    assert queue.answer({1: 1, 2: 1, 3: 1}, "m-1", later(5)) == \
        Answered({1: True, 2: False, 3: True}, (1, 3))
    assert writes == [1]


def slowly_read(queue, monkeypatch):
    """Have each change of queue read the file, and then be slow to go on,
    so that two that did not wait for each other would lose one."""
    read = queue._read
    monkeypatch.setattr(queue, "_read",
                        lambda: (read(), time.sleep(0.02))[0])


def test_answers_given_at_once_are_all_kept(queue, monkeypatch):
    for at in range(MOST_OPEN):
        queue.add(DINNER, later(at))
    slowly_read(queue, monkeypatch)
    at_once(*(partial(queue.answer, {number: 1}, f"m-{number}", later(20))
              for number in range(1, 11)))
    assert [(item.id, item.answered_by) for item in queue.unsettled()] == [
        (number, f"m-{number}") for number in range(1, 11)]


def test_an_answer_to_a_queue_that_is_not_there_makes_no_file(queue):
    assert queue.answer({1: 1}, "m-1", AT) == Answered({}, ())
    assert not queue.path.exists()


# An answer stands with its message.


def test_an_item_keeps_which_message_first_answered_it(queue):
    for asked in (DINNER, MAP):
        queue.add(asked, AT)
    queue.answer({1: 1}, "m-1", later(5))
    queue.answer({1: 1, 2: 1}, "m-2", later(9))
    assert [(item.answered_by, item.answered) for item in queue.unsettled()] \
        == [("m-1", later(5)), ("m-2", later(9))]
    # What is asked anew has no answer, and what is settled keeps its own.
    assert queue.change(1, DINNER).item.answered_by is None
    assert queue.settle(2, "Printed.", later(10)).item.answered_by == "m-2"


def test_an_item_whose_message_has_no_reply_waits_again_as_it_was(queue):
    for asked in (DINNER, MAP, PACKING):
        queue.add(asked, AT)
    queue.change(1, DINNER)
    queue.answer({3: 1}, "m-1", later(5))
    before, asked = queue.path.read_bytes(), []
    queue.answer({1: 2, 2: 1, 3: 1}, "m-2", later(9))
    assert queue.wait_again(lambda ids: asked.append(ids) or {"m-1"}) == \
        (1, 2)
    assert asked == [{"m-1", "m-2"}]
    # At the revision it had, and as if it had not been answered; the item
    # that an earlier message answered, which has a reply, stays so.
    assert queue.path.read_bytes() == before
    assert [(item.revision, item.answered) for item in queue.unsettled()] == [
        (2, None), (1, None), (1, later(5))]
    # The same message sent again is another first answer.
    assert queue.answer({1: 2}, "m-2", later(9)) == Answered({1: True}, (1,))


def test_nothing_is_asked_or_written_where_no_answer_has_to_go(queue):
    def unasked(ids):
        raise AssertionError("no item is answered")
    assert queue.wait_again(unasked) == ()
    assert not queue.path.exists()
    for asked in (DINNER, MAP):
        queue.add(asked, AT)
    queue.answer({2: 1}, "m-1", later(5))
    queue.settle(2, "Printed.", later(6))
    before = queue.path.read_bytes(), os.stat(queue.path).st_ino
    # One that is settled was answered, whatever became of the message.
    assert queue.wait_again(unasked) == ()
    queue.answer({1: 1}, "m-2", later(7))
    answered = queue.path.read_bytes(), os.stat(queue.path).st_ino
    assert answered != before
    assert queue.wait_again(lambda ids: ids) == ()
    assert (queue.path.read_bytes(), os.stat(queue.path).st_ino) == answered


def test_what_waits_again_loses_no_change_made_at_once(queue, monkeypatch):
    for at in range(MOST_OPEN - 1):
        queue.add(DINNER, later(at))
    queue.answer({1: 1}, "m-1", later(20))
    slowly_read(queue, monkeypatch)
    at_once(partial(queue.wait_again, lambda ids: ()),
            partial(queue.add, MAP, later(21)))
    assert [item.answered for item in queue.unsettled()] == [None] * MOST_OPEN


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
    for asked in (DINNER, PACKING):
        queue.add(asked, AT)
    queue.answer({2: 1}, "m-1", AT)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    for change in (lambda: queue.add(MAP, AT), lambda: queue.change(1, MAP),
                   lambda: queue.settle(1, "Done.", AT),
                   lambda: queue.answer({1: 1}, "m-2", AT),
                   lambda: queue.wait_again(lambda ids: ())):
        with pytest.raises(OSError):
            change()
    monkeypatch.undo()
    assert [(item.question, item.answered) for item in queue.unsettled()] \
        == [(DINNER.question, None), (PACKING.question, AT)]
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
    at_once(*[partial(queue.add, DINNER, AT)] * MOST_OPEN)
    assert [item.id for item in queue.unsettled()] == list(range(1, 11))


# What is in its place and is not read.


def an_item(**values):
    return {"id": 1, "kind": "answer", "question": "Which night?",
            "recommendation": None, "why": None, "file": None,
            "outcome": None, "revision": 1, "answered_by": None,
            "asked": AT.isoformat(), "answered": None, "settled": None,
            **values}


def an_older_item(**values):
    """An item as a file of version 1 holds it."""
    return {key: value for key, value in an_item(**values).items()
            if key not in ("revision", "answered_by", "answered")}


def a_file(*items, **values):
    return json.dumps({"version": 2, "items": list(items), **values}
                      ).encode()


def without(member):
    return {key: value for key, value in an_item().items() if key != member}


NOT_QUEUES = {
    "empty": b"", "cut short": b'{"version": 2, "items": [{"id"',
    "a list": b"[]", "not UTF-8": b"\xff\xfe", "too deep": b"[" * 200_000,
    "no version": b'{"items": []}', "version 0": a_file(version=0),
    "a version in words": a_file(version="1"),
    "true as a version": a_file(version=True),
    "a member more": a_file(shown=True), "no items": b'{"version": 2}',
    "items no list": a_file(items=7), "an item no object": a_file("Which?"),
    "an item's member missing": a_file(without("why")),
    "an item's member more": a_file(an_item(answer=None)),
    "an ID in words": a_file(an_item(id="1")),
    "ID 0": a_file(an_item(id=0)),
    "no revision": a_file(without("revision")),
    "revision 0": a_file(an_item(revision=0)),
    "a revision in words": a_file(an_item(revision="1")),
    "a revision in parts": a_file(an_item(revision=1.5)),
    "true as a revision": a_file(an_item(revision=True)),
    "a revision of null": a_file(an_item(revision=None)),
    "nothing of an answer": a_file(without("answered")),
    "answered with no zone": a_file(an_item(
        answered="2026-12-12T09:30:00", answered_by="m-1")),
    "answered as true": a_file(an_item(answered=True, answered_by="m-1")),
    "nothing of who answered": a_file(without("answered_by")),
    "answered by none": a_file(an_item(answered=AT.isoformat())),
    "answered by a message at no time": a_file(an_item(answered_by="m-1")),
    **{f"answered by {by!r}": a_file(an_item(answered=AT.isoformat(),
                                             answered_by=by))
       for by in ("", 7, True, ["m-1"], "m-\ud800")},
    "an item of version 1": a_file(an_older_item()),
    "version 1 with an item of 2": a_file(an_item(), version=1),
    "version 1 with a revision": a_file(
        {**an_older_item(), "revision": 1}, version=1),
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
    "settled with no outcome": a_file(an_item(settled=AT.isoformat())),
    "an outcome and not settled": a_file(an_item(outcome="Done."))}


def unread(queue):
    """The word for why the queue is not read, by each of its reads and
    each change that needs what it holds."""
    words = set()
    for call in (queue.unsettled, lambda: queue.settled(5),
                 lambda: queue.change(1, MAP),
                 lambda: queue.settle(1, "Done.", AT),
                 lambda: queue.answer({1: 1}, "m-1", AT),
                 lambda: queue.wait_again(lambda ids: ids)):
        with pytest.raises(QueueUnread) as raised:
            call()
        assert str(raised.value) == raised.value.reason
        words.add(raised.value.reason)
    [word] = words
    return word


def test_the_form_these_files_break_is_read():
    # So that each below is refused for the one thing it breaks.
    assert json.loads(a_file(an_item())) == {"version": 2,
                                             "items": [an_item()]}


def test_a_file_of_the_form_is_read(queue):
    queue.path.write_bytes(a_file(an_item(revision=4), an_item(
        id=7, outcome="Done.", answered=later(8).isoformat(),
        answered_by="m-1", settled=later(9).isoformat())))
    assert [(item.id, item.revision) for item in queue.unsettled()] == [
        (1, 4)]
    assert [(item.id, item.outcome, item.answered, item.settled)
            for item in queue.settled(5)] == [(7, "Done.", later(8),
                                               later(9))]


# A file of version 1, of before an item could be answered.


OLDER = a_file(an_older_item(), an_older_item(id=2, question="Which map?"),
               an_older_item(id=5, outcome="Done.",
                             settled=later(9).isoformat()), version=1)


def test_a_file_of_version_1_is_read_as_one_with_nothing_answered(queue):
    queue.path.write_bytes(OLDER)
    items = (*queue.unsettled(), *queue.settled(5))
    assert [(item.id, item.revision, item.answered, item.answered_by)
            for item in items] == [
        (1, 1, None, None), (2, 1, None, None), (5, 1, None, None)]
    assert (items[1].question, items[2].settled) == ("Which map?", later(9))
    # To read it writes nothing.
    assert queue.path.read_bytes() == OLDER


@pytest.mark.parametrize("change, item", [
    (lambda queue: queue.add(DINNER, AT),
     {"id": 6, "revision": 1, "answered": None}),
    (lambda queue: queue.change(2, DINNER),
     {"id": 2, "revision": 2, "answered": None}),
    (lambda queue: queue.settle(2, "Done.", AT),
     {"id": 2, "revision": 1, "answered": None}),
    (lambda queue: queue.answer({2: 1}, "m-1", AT),
     {"id": 2, "revision": 1, "answered": AT.isoformat()})],
    ids=["added", "replaced", "settled", "answered"])
def test_the_next_change_of_one_writes_it_as_version_2(queue, tmp_path,
                                                       change, item):
    queue.path.write_bytes(OLDER)
    change(queue)
    data = json.loads(queue.path.read_text())
    assert data["version"] == 2
    assert [{key: each[key] for key in item} for each in data["items"]
            if each["id"] == item["id"]] == [item]
    assert data["items"][0] == an_item()
    assert os.listdir(tmp_path) == [FILE_NAME]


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
    text = json.dumps({"version": 3, "piles": []})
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


def broken_file(path):
    path.write_bytes(b"broken")


def broken_link(path):
    path.symlink_to("elsewhere")


@pytest.mark.parametrize("make, reason", [
    (broken_file, NOT_A_QUEUE), (broken_link, NOT_A_FILE),
    (os.mkdir, NOT_A_FILE)], ids=["file", "link", "folder"])
def test_a_broken_file_is_put_back_when_the_new_one_cannot_be_written(
        queue, tmp_path, monkeypatch, make, reason):
    make(queue.path)
    before = os.lstat(queue.path).st_ino

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    with pytest.raises(OSError) as raised:
        queue.add(DINNER, AT)
    assert raised.value.errno == 28
    monkeypatch.undo()
    # What was there is in its own place, with nothing beside it, and the
    # next item says that it is set aside.
    assert os.listdir(tmp_path) == [FILE_NAME]
    assert os.lstat(queue.path).st_ino == before
    made = queue.add(DINNER, AT)
    assert (made.item.id, made.set_aside) == (1, reason)
    assert os.lstat(tmp_path / ASIDE).st_ino == before


def test_a_broken_file_that_cannot_be_put_back_stays_under_its_new_name(
        queue, tmp_path, monkeypatch):
    queue.path.write_bytes(b"broken")
    renamed = os.rename

    def full(*given):
        raise OSError(28, "No space left on device")

    def refusing(source, target):
        if target == queue.path:
            raise OSError(1, "Operation not permitted")
        renamed(source, target)
    monkeypatch.setattr(os, "replace", full)
    monkeypatch.setattr(os, "rename", refusing)
    with pytest.raises(OSError):
        queue.add(DINNER, AT)
    monkeypatch.undo()
    assert os.listdir(tmp_path) == [ASIDE]
    assert (tmp_path / ASIDE).read_bytes() == b"broken"
    # Nothing is in its place, so the next item finds no broken file.
    made = queue.add(DINNER, AT)
    assert (made.item.id, made.set_aside) == (1, None)
    assert (tmp_path / ASIDE).read_bytes() == b"broken"


def test_an_item_not_of_the_form_sets_nothing_aside(queue, tmp_path):
    queue.path.write_bytes(b"broken")
    with pytest.raises(ValueError):
        queue.add(Asked("answer", ""), AT)
    assert os.listdir(tmp_path) == [FILE_NAME]
