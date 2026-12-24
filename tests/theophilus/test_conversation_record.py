"""The conversation record kept level with the memory: its fill, what the
App then reads, the writes that follow the memory's, and what becomes of
each when the record cannot take it. Over a real memory and a real file,
with a record that fails where a test arranges it."""

import shutil
import sys
import threading
from datetime import timedelta
from pathlib import Path

import pytest

import theophilus.conversation_record as conversation_record
from conversation_support import (  # noqa: F401
    AT,
    NAMES,
    Kept,
    _conversed,
    converse,
    ended,
    exchanged,
    file,
    kept,
    read_by_the_app,
    said,
    unfilled,
)
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from test_sqlite_conversation import CAUSES
from theophilus.conversation_record import (
    UNREACHABLE,
    KeptMemory,
    Levelled,
    ShownConversation,
)
from theophilus.ports.conversation import (
    Conversation,
    ConversationUnavailable,
)
from theophilus.ports.memory import (
    AttachmentRefused,
    ConversationIdTaken,
    Memory,
    MemoryUnavailable,
    Parties,
    SessionClosed,
)
from theophilus.user_settings import SettingsUnreadable

WRITES = ("add_messages", "add_waiting", "forget_attachment", "save_update")


class Failing:
    """A record whose operations named in failing raise, for reason."""

    def __init__(self, record, *failing, reason="disk_full"):
        self._record = record
        self.failing = set(failing)
        self.reason = reason
        self.tried = []

    def __getattr__(self, name):
        if name in self.failing:
            self.tried.append(name)

            def refused(*args):
                raise ConversationUnavailable("refused", reason=self.reason)
            return refused
        return getattr(self._record, name)


def failing(kept, *names, **given):
    """kept, with a record in front of its own whose operations named
    fail."""
    record = Failing(kept.record, *names, **given)
    kept.memory = KeptMemory(kept.palace, record, names=lambda: kept.names)
    kept.shown = ShownConversation(record, kept.palace)
    return record


def by_the_memory(kept):
    return read_by_the_app(kept.palace, kept.palace)


def by_the_record(kept):
    assert kept.record.filled()
    return read_by_the_app(kept.record, kept.palace)


def by_the_app(kept):
    return read_by_the_app(kept.shown, kept.palace)


def ids(kept):
    return [(message.id, message.place, message.name, message.text)
            for message in kept.record.read_messages(1000)]


# The fill.


def test_all_that_the_app_reads_is_the_same_before_the_fill_and_after(
        unfilled):
    before = by_the_app(unfilled)
    assert "s-failed" in before and "At once 1." in before
    assert not unfilled.file.exists()
    done = unfilled.memory.bring_level()
    assert done == Levelled(True, len(unfilled.palace.read_messages(1000)))
    assert by_the_record(unfilled) == before
    # The memory is asked for nothing the record holds.
    unfilled.palace.close()
    assert unfilled.shown.read_messages(1000)
    assert unfilled.shown.shows_a_conversation()


def test_more_messages_than_one_read_gives_are_filled(tmp_path):
    made = Kept(tmp_path / "theo")
    converse(made.palace, more=1300)
    before = by_the_app(made)
    assert made.memory.bring_level().added > 1300
    assert by_the_record(made) == before
    made.close()


def test_the_fill_only_reads_the_memory(unfilled):
    class ReadAlone:
        def __getattr__(self, name):
            if name not in ("read_messages", "unattached_attachments",
                            "consolidation_state", "consolidation_begun",
                            "consolidation_requested_by"):
                raise AssertionError(name)
            return getattr(unfilled.palace, name)

    before = by_the_memory(unfilled)
    held = (unfilled.root / "palace.db").read_bytes()
    memory = KeptMemory(ReadAlone(), unfilled.record, names=lambda: NAMES)
    assert memory.bring_level().filled
    assert by_the_record(unfilled) == before
    assert (unfilled.root / "palace.db").read_bytes() == held


def test_filled_twice_each_message_has_the_same_id_place_and_name(unfilled):
    unfilled.memory.bring_level()
    first = ids(unfilled)
    assert len({id for id, *_ in first}) == len(first)
    unfilled.file.unlink()
    again = unfilled.again()
    again.memory.bring_level()
    assert ids(again) == first
    again.close()


def test_a_message_with_no_id_has_its_instant_and_place_for_one(kept):
    named = {id: (place, name) for id, place, name, text in ids(kept)
             if text.startswith(("At once", "And at once", "Once more"))}
    assert named == {
        "i-0": (1, "Ilse Maran"), "2026-12-03T02:00:00.000Z/2": (2, "Wren"),
        "j-0": (3, "Ilse Maran"), "i-1": (4, "Ilse Maran"),
        "2026-12-03T02:00:00.000Z/5": (5, "Wren"),
        "j-1": (6, "Ilse Maran")}
    # And the App is given none for it.
    replies = [message for message in kept.shown.read_messages(1000)
               if message.sender == "agent" and message.job is None]
    assert len(replies) > 40
    assert {message.conversation_id for message in replies} == {None}


def test_a_message_recorded_later_has_the_id_a_fill_gives_it(kept):
    for number in range(3):
        kept.memory.record_message(said("s-open", 500, f"{number}",
                                        sender="agent"))
    recorded = ids(kept)
    kept.file.unlink()
    again = kept.again()
    again.memory.bring_level()
    assert ids(again) == recorded
    again.close()


def test_a_memory_with_no_message_fills_a_record_with_none(tmp_path):
    made = Kept(tmp_path / "theo", names=None)
    assert made.memory.bring_level() == Levelled(True, 0)
    assert made.shown.read_messages(10) == ()
    assert not made.shown.shows_a_conversation()
    made.close()


def test_with_no_names_the_fill_waits_for_them(unfilled):
    unfilled.names = None
    assert unfilled.memory.bring_level() is None
    assert not unfilled.file.exists()
    assert by_the_app(unfilled) == by_the_memory(unfilled)
    unfilled.names = NAMES
    assert unfilled.memory.bring_level().filled


def test_a_name_is_kept_as_it_was_when_the_message_was_recorded(kept):
    kept.names = Parties("Wren", "Ilse Maran-Holt")
    exchanged(kept.memory, "s-open", 600, "Under another name.")
    names = [name for _, _, name, _ in ids(kept)]
    assert names[:4] == ["Wren", "Ilse Maran-Holt", "Wren", "Ilse Maran"]


def test_a_fill_that_fails_keeps_nothing_and_waits_for_the_next_start(
        unfilled):
    before = by_the_app(unfilled)
    record = failing(unfilled, "fill")
    assert unfilled.memory.bring_level() is None
    assert by_the_app(unfilled) == before
    # Messages go on as before there was a record, with no other try.
    for number in range(3):
        assert unfilled.memory.bring_level() is None
        exchanged(unfilled.memory, "s-open", 700 + number, "All the same.")
    assert by_the_app(unfilled) == by_the_memory(unfilled) != before
    assert record.tried == ["fill"]
    assert not unfilled.file.exists()
    again = unfilled.again()
    assert again.memory.bring_level().filled
    assert by_the_record(again) == by_the_memory(again)
    again.close()


def test_a_fill_broken_off_part_way_keeps_nothing(unfilled, monkeypatch):
    before = by_the_app(unfilled)
    seen = []

    def breaking(session):
        seen.append(session)
        if len(seen) == 3:
            raise RuntimeError("broken off")
        return "done"

    monkeypatch.setattr(unfilled.palace, "consolidation_state", breaking)
    assert unfilled.memory.bring_level() is None
    monkeypatch.undo()
    assert unfilled.record.filled() is False
    assert by_the_app(unfilled) == before


def test_a_memory_that_cannot_be_reached_fills_nothing_and_is_tried_again(
        unfilled, monkeypatch):
    def unreachable(*args):
        raise MemoryUnavailable("away", reason="wrong_key")

    monkeypatch.setattr(unfilled.palace, "consolidation_state", unreachable)
    with pytest.raises(UNREACHABLE):
        unfilled.memory.bring_level()
    monkeypatch.undo()
    assert unfilled.memory.bring_level().filled


def test_a_read_of_the_apps_fills_nothing_and_waits_for_no_write(unfilled):
    assert unfilled.memory.bring_level(fill=False) is None
    assert not unfilled.file.exists()
    unfilled.memory.bring_level()
    held, let_go = threading.Event(), threading.Event()

    def under_way(message):
        held.set()
        let_go.wait(60)
        raise MemoryUnavailable("away")

    unfilled.palace.record_message = under_way
    writing = threading.Thread(target=lambda: pytest.raises(
        MemoryUnavailable, reply, unfilled.memory))
    writing.start()
    assert held.wait(60)
    done = []
    reading = threading.Thread(target=lambda: done.append(
        unfilled.memory.bring_level(fill=False)))
    reading.start()
    reading.join(5)
    assert done == [None]
    let_go.set()
    writing.join(60)
    reading.join(60)


# The writes that follow the memory's.


def user_message(memory):
    memory.record_message(said("s-open", 800, "One more.", "last",
                               attachments=(file(6, minutes=230),)))


def reply(memory):
    reply_at(memory, 801)


def reply_at(memory, minutes):
    memory.record_message(said("s-open", minutes, "Gladly.", sender="agent"))


def first_words(memory):
    memory.record_message(said("s-new", 802, "Hello again.", "hello",
                               "agent", job="first_words"))


def upload(memory):
    memory.record_attachment(file(11, minutes=240))


def presented(memory):
    memory.record_attachment(file(12, "presented", "last", 241,
                                  path="outputs/12.png"))


def forgetting(memory):
    assert memory.forget_attachment(file(6).id)


def wrap_up(memory):
    memory.begin_consolidation("s-open", "user")


def retried_and_done(memory):
    assert memory.retry_consolidation("s-failed")
    while (task := memory.next_task()) is not None:
        assert memory.complete_task(task.id, NOTHING_FOUND)


def retried(memory):
    assert memory.retry_consolidation("s-failed")


STEPS = [user_message, reply, first_words, upload, presented, forgetting,
         wrap_up, retried_and_done, retried]
each_step = pytest.mark.parametrize("step", STEPS,
                                    ids=[step.__name__ for step in STEPS])


def waits(reads):
    """The files that wait, as the memory lists them."""
    return sorted(held.id for held in reads)


def level(kept):
    """Whether the record holds all that the memory does."""
    return by_the_record(kept) == by_the_memory(kept) and \
        waits(kept.record.waiting()) == waits(
            kept.palace.unattached_attachments(AT + timedelta(days=9)))


@each_step
def test_what_the_memory_takes_is_in_the_record_as_the_call_returns(kept,
                                                                    step):
    before = by_the_record(kept)
    step(kept.memory)
    assert level(kept)
    assert step in (upload, presented, forgetting) or \
        by_the_record(kept) != before


@each_step
def test_what_the_record_does_not_take_is_the_memorys_and_added_after(
        kept, step):
    record = failing(kept, *WRITES)
    record.failing.clear()
    kept.memory.bring_level()
    before = by_the_app(kept)
    record.failing.update(WRITES)
    # What is under way goes on, and raises nothing.
    step(kept.memory)
    assert record.tried
    assert not level(kept)
    # The App reads the record, without what it lacks, and never the
    # memory again.
    assert by_the_app(kept) == before
    with pytest.raises(ConversationUnavailable) as raised:
        kept.memory.bring_level()
    assert raised.value.reason == "disk_full"
    record.failing.clear()
    kept.memory.bring_level()
    assert level(kept)


@each_step
def test_what_was_stopped_between_the_two_writes_is_added_at_the_next_start(
        kept, step):
    # As a stop there leaves it: the memory's write alone.
    step(kept.palace)
    assert not level(kept)
    again = kept.again()
    again.memory.bring_level()
    assert level(again)
    assert again.memory.bring_level() is None
    again.close()


def test_an_update_that_fails_again_is_failed_in_the_record(kept):
    retried(kept.memory)
    assert kept.record.consolidation_state("s-failed") == "pending"
    fails_for_good(kept.memory, kept.memory.next_task())
    assert kept.record.consolidation_state("s-failed") == "failed"
    assert level(kept)


def test_a_reply_under_way_as_the_record_fails_is_in_it_with_the_next_write(
        kept):
    record = failing(kept)
    kept.memory.bring_level()
    kept.memory.record_message(said("s-open", 800, "One more.", "last"))
    record.failing.update(("add_messages",))
    reply(kept.memory)
    assert kept.palace.read_messages(1)[0].text == "Gladly."
    assert kept.shown.read_messages(1)[0].text == "One more."
    # The disk has room again: the next write brings it all, unasked.
    record.failing.clear()
    upload(kept.memory)
    assert kept.shown.read_messages(1)[0].text == "Gladly."
    assert level(kept)


def test_a_message_sent_again_leaves_the_record_level(kept):
    kept.memory.bring_level()
    again = kept.memory.record_message(
        said("s-open", 991, "Question 3.", "s-open-203"))
    assert again.created is False
    # A second write of it would have failed, and left the record behind.
    assert kept.memory.bring_level() is None


def test_an_update_is_written_only_as_it_moves_and_its_time_asked_once(
        kept, monkeypatch):
    """The time is the memory's dearest read, and never changes."""
    record = Failing(kept.record)
    kept.memory = KeptMemory(kept.palace, record, names=lambda: NAMES)
    kept.memory.bring_level()
    asked = []
    for name in ("consolidation_begun", "consolidation_requested_by"):
        real = getattr(kept.palace, name)
        monkeypatch.setattr(
            kept.palace, name, lambda session, real=real, name=name:
            asked.append((name, session)) or real(session))
    wrap_up(kept.memory)
    assert asked == [("consolidation_begun", "s-open"),
                     ("consolidation_requested_by", "s-open")]
    # Two sessions wait behind the failed one: nothing of them moves.
    record.failing.add("save_update")
    task = kept.memory.next_task()
    kept.memory.fail_task(task.id, "again")
    assert record.tried == []
    assert len(asked) == 2
    assert kept.memory.bring_level() is None


def test_two_messages_at_once_are_in_the_record_in_the_memorys_order(kept):
    """Of one instant, so that their order is their place: the second waits
    for the first to be in both, however long that takes."""
    between, second = threading.Event(), threading.Event()
    real = kept.record.count_at

    def count_at(instant):
        if not between.is_set():
            between.set()
            second.wait(0.5)
        return real(instant)

    kept.record.count_at = count_at
    first = threading.Thread(target=lambda: kept.memory.record_message(
        said("s-open", 900, "First.", sender="agent")))
    first.start()
    assert between.wait(60)
    kept.memory.record_message(said("s-open", 900, "Second.",
                                    sender="agent"))
    second.set()
    first.join(60)
    assert [text for *_, text in ids(kept)[:2]] == ["Second.", "First."]
    assert level(kept)


def test_messages_of_one_instant_are_told_apart_after_a_failed_write(kept):
    record = failing(kept, "add_messages")
    kept.memory.record_message(said("s-open", 900, "A.", sender="agent"))
    record.failing.clear()
    # The memory has two of the instant and the record none.
    kept.memory.record_message(said("s-open", 900, "B.", sender="agent"))
    kept.memory.bring_level()
    assert [(id[-2:], text) for id, _, _, text in ids(kept)[:2]] == \
        [("/2", "B."), ("/1", "A.")]
    assert level(kept)


def test_an_error_of_the_keepers_own_is_told_once_and_leaves_it_behind(
        kept, monkeypatch):
    told = []
    kept.memory = KeptMemory(kept.palace, kept.record, names=lambda: NAMES,
                             fell_behind=lambda error: told.append(
                                 type(error).__name__))
    kept.memory.bring_level()
    failing = RuntimeError("SENTINEL")

    def broken(message, place, names):
        raise failing

    monkeypatch.setattr(conversation_record, "_recorded", broken)
    # What is under way is taken by the memory all the same.
    reply(kept.memory)
    upload(kept.memory)
    assert kept.palace.read_messages(1)[0].text == "Gladly."
    for _ in range(3):
        with pytest.raises(ConversationUnavailable) as raised:
            kept.memory.bring_level()
        assert raised.value.reason == "failed"
        assert "SENTINEL" not in str(raised.value)
    assert told == ["RuntimeError"]
    failing = KeyError("SENTINEL")
    with pytest.raises(ConversationUnavailable):
        kept.memory.bring_level()
    assert told == ["RuntimeError", "KeyError"]
    monkeypatch.undo()
    assert kept.memory.bring_level() == Levelled(False, 1)
    assert level(kept)
    # Level again, the next is told, as the first was.
    monkeypatch.setattr(conversation_record, "_recorded", broken)
    reply_at(kept.memory, 805)
    assert told == ["RuntimeError", "KeyError", "KeyError"]


def test_what_the_record_had_lacked_is_told_as_it_is_added(unfilled):
    told = []
    record = Failing(unfilled.record)
    unfilled.memory = KeptMemory(unfilled.palace, record,
                                 names=lambda: NAMES,
                                 added=lambda: told.append(
                                     unfilled.shown.read_messages(1)[0].text))
    unfilled.memory.bring_level()
    assert told == ["Reply to: Question 19."]
    # What is recorded in both is announced by whoever recorded it.
    unfilled.memory.record_message(said("s-open", 800, "One more.", "last"))
    record.failing.add("add_messages")
    reply(unfilled.memory)
    assert len(told) == 1
    # By the next message's check, or by any write that finds it behind.
    record.failing.clear()
    unfilled.memory.bring_level()
    record.failing.add("add_messages")
    reply_at(unfilled.memory, 805)
    record.failing.clear()
    upload(unfilled.memory)
    assert told[1:] == ["Gladly."] * 2
    unfilled.memory.bring_level()
    unfilled.record._drop()
    unfilled.memory.bring_level()
    assert len(told) == 3


# What is known to wait for its message.


def test_a_file_is_known_to_wait_only_where_both_say_so_and_are_level(kept):
    record = failing(kept)
    assert not kept.memory.waits_in_both(file(6).id)
    kept.memory.bring_level()
    assert [number for number in range(1, 9)
            if kept.memory.waits_in_both(file(number).id)] == [6, 7]
    record.failing.add("add_messages")
    reply(kept.memory)
    assert not kept.memory.waits_in_both(file(6).id)
    record.failing.clear()
    kept.memory.bring_level()
    assert kept.memory.waits_in_both(file(6).id)
    record.failing.add("waiting")
    assert not kept.memory.waits_in_both(file(6).id)
    record.failing.clear()
    kept.memory.record_message(said("s-open", 806, "", "with-it",
                                    attachments=(file(6, minutes=230),)))
    assert not kept.memory.waits_in_both(file(6).id)
    kept.file.unlink()
    assert not kept.memory.waits_in_both(file(7).id)


@pytest.mark.parametrize("since", ["sent with a message", "never sent"])
def test_nothing_is_known_to_wait_beside_an_older_memory(kept, tmp_path,
                                                         since):
    """The record has a message that the memory lacks, whatever became of the
    file: and no later message changes that."""
    kept.close()
    older = shutil.copy(kept.root / "palace.db", tmp_path / "older.db")
    kept = Kept(kept.root)
    kept.memory.bring_level()
    kept.memory.record_message(said(
        "s-open", 800, "Later.", "later", attachments=(
            file(6, minutes=230),) if since == "sent with a message" else ()))
    kept.close()
    shutil.copy(older, kept.root / "palace.db")
    kept = Kept(kept.root)
    kept.memory.bring_level()
    exchanged(kept.memory, "s-open", 900, "And on.")
    assert kept.memory.bring_level() is None
    assert file(6).id in waits(
        kept.palace.unattached_attachments(AT + timedelta(days=9)))
    for number in (6, 7):
        assert not kept.memory.waits_in_both(file(number).id)
    kept.close()


def test_what_a_port_raises_is_its_own_and_is_not_told_again(kept,
                                                             monkeypatch):
    told = []
    record = Failing(kept.record)
    kept.memory = KeptMemory(kept.palace, record, names=lambda: NAMES,
                             fell_behind=told.append)
    kept.memory.bring_level()
    record.failing.add("add_messages")
    reply(kept.memory)
    with pytest.raises(ConversationUnavailable) as raised:
        kept.memory.bring_level()
    assert raised.value.reason == "disk_full"

    def unreachable(*args):
        raise MemoryUnavailable("away", reason="wrong_key")

    def unreadable():
        raise SettingsUnreadable("settings.json", "is not JSON")

    record.failing.clear()
    monkeypatch.setattr(kept.palace, "read_messages", unreachable)
    with pytest.raises(MemoryUnavailable):
        kept.memory.bring_level()
    kept.memory._names = unreadable
    with pytest.raises(SettingsUnreadable):
        kept.memory.bring_level()
    assert told == []


def test_what_the_memory_refuses_is_in_neither(kept):
    before = by_the_record(kept)
    for refusal, call in [
            (SessionClosed, lambda: kept.memory.record_message(
                said("s-first", 990, "Too late.", "late"))),
            (ConversationIdTaken, lambda: kept.memory.record_message(
                said("s-open", 990, "Another text.", "f-1"))),
            (AttachmentRefused, lambda: kept.memory.record_message(
                said("s-open", 990, "This?", "n-1",
                     attachments=(file(99),)))),
            (AttachmentRefused, lambda: kept.memory.record_attachment(
                file(1, minutes=2, name="other.png"))),
            (ValueError, lambda: kept.memory.record_message(
                said("s-open", 990, "  ", "n-2")))]:
        with pytest.raises(refusal):
            call()
    # And one sent again is recorded once.
    again = kept.memory.record_message(
        said("s-open", 991, "Question 3.", "s-open-203"))
    assert again.created is False
    assert by_the_record(kept) == before and level(kept)


def test_every_operation_is_followed_or_changes_nothing_the_app_reads():
    """A write of the Memory port's that is added later is decided on
    here, and not passed on unseen."""
    followed = {name for name, value in vars(KeptMemory).items()
                if callable(value) and not name.startswith("_") and
                "call" not in value.__code__.co_name} - {
                    "bring_level", "waits_in_both"}
    assert followed == {
        "record_message", "record_attachment", "forget_attachment",
        "begin_consolidation", "next_task", "complete_task", "fail_task",
        "retry_consolidation"}
    operations = {name for name, value in vars(Memory).items()
                  if callable(value) and not name.startswith("_")}
    assert operations - followed == {
        "attachment", "build_context", "close", "consolidation_begun",
        "consolidation_requested_by", "consolidation_state",
        "day_start_hour", "failed_consolidations", "open_session",
        "read_messages", "recover_tasks", "release_task", "request_rollup",
        "retrieve", "search_tool", "set_parties", "turn_attachments",
        "unattached_attachments"}
    assert operations <= set(vars(KeptMemory))


# The repair.


def older_version(kept, messages):
    """What a version from before the record writes, to the memory alone;
    and the folder as the next start of this one finds it."""
    for number in range(messages):
        kept.palace.record_message(said(
            "s-open", 1000 + number / 100, f"Meanwhile {number}.",
            f"o-{number}" if number % 2 else None,
            "user" if number % 2 else "agent"))
    ended(kept.palace, "s-open", "user", NOTHING_FOUND)
    exchanged(kept.palace, "s-older", 2000, "And in a session of its own.")
    upload(kept.palace)
    return kept.again()


@pytest.mark.parametrize("messages", [3, 1500])
def test_what_an_older_version_wrote_meanwhile_is_added(kept, messages):
    kept = older_version(kept, messages)
    assert not level(kept)
    done = kept.memory.bring_level()
    assert done == Levelled(False, messages + 2)
    assert level(kept)
    kept.close()


def test_a_repair_that_fails_part_way_adds_no_message_and_is_done_again(
        kept, monkeypatch):
    kept = older_version(kept, 700)
    before = len(ids(kept))
    add = Conversation.add_messages.__name__
    real = getattr(kept.record, add)

    def broken(messages):
        def some():
            for number, message in enumerate(messages):
                if number == 600:
                    raise RuntimeError("broken off")
                yield message
        real(some())

    monkeypatch.setattr(kept.record, add, broken)
    with pytest.raises(ConversationUnavailable) as raised:
        kept.memory.bring_level()
    assert isinstance(raised.value.__cause__, RuntimeError)
    monkeypatch.undo()
    assert len(ids(kept)) == before
    assert kept.memory.bring_level().added == 702
    assert level(kept)
    kept.close()


def test_an_exchange_missed_under_a_clock_set_back_is_found_with_no_restart(
        tmp_path):
    """With more messages after it, by their time, than a day holds."""
    made = Kept(tmp_path / "theo")
    converse(made.palace, more=620)
    record = failing(made)
    made.memory.bring_level()
    record.failing.add("add_messages")
    exchanged(made.memory, "s-back", 130, "Is it still November?")
    record.failing.clear()
    assert made.memory.bring_level() == Levelled(False, 2)
    assert level(made)
    made.close()


def test_a_record_opened_again_during_its_repair_is_repaired_again(
        kept, tmp_path):
    """Another copy put in its place part-way: what was added is in the
    first."""
    copy = shutil.copy(kept.file, tmp_path / "copy.db")
    reply(kept.palace)
    real = kept.palace.unattached_attachments

    def moved(older_than):
        if (tmp_path / "copy.db").exists():
            shutil.move(copy, kept.file)
        return real(older_than)

    kept.palace.unattached_attachments = moved
    kept.record._drop()
    assert kept.memory.bring_level() == Levelled(False, 1)
    assert not level(kept)
    assert kept.memory.bring_level() == Levelled(False, 1)
    assert level(kept)


def test_an_exchange_said_under_a_clock_set_back_is_found_at_the_next_start(
        kept):
    """One stopped between the two writes, with the time of an earlier
    session."""
    exchanged(kept.palace, "s-back", 130, "Is it still November?")
    again = kept.again()
    assert again.memory.bring_level() == Levelled(False, 2)
    assert level(again)
    again.close()


def test_a_file_that_waited_and_was_sent_or_forgotten_no_longer_waits(kept):
    kept.palace.forget_attachment(file(7).id)
    kept.palace.record_message(said("s-open", 800, "", "last",
                                    attachments=(file(6, minutes=230),)))
    upload(kept.palace)
    kept.memory.bring_level()
    again = KeptMemory(kept.palace, kept.record, names=lambda: NAMES)
    again.bring_level()
    assert waits(kept.record.waiting()) == [file(11).id]
    assert kept.record.attachment(file(7).id) is None
    assert level(kept)


def test_an_older_memory_put_back_has_its_open_session_open_in_the_record(
        kept, tmp_path):
    """Its open session was wrapped up since, and the one after it has an
    update that the memory knows nothing of."""
    kept.close()
    older = shutil.copy(kept.root / "palace.db", tmp_path / "older.db")
    kept = Kept(kept.root)
    kept.memory.bring_level()
    retried_and_done(kept.memory)
    ended(kept.memory, "s-open", "user", NOTHING_FOUND)
    exchanged(kept.memory, "s-next", 900, "A day later.")
    kept.memory.begin_consolidation("s-next", "user")
    assert (kept.record.consolidation_state("s-open"),
            kept.record.consolidation_state("s-next")) == ("done", "pending")
    kept.close()
    shutil.copy(older, kept.root / "palace.db")
    kept = Kept(kept.root)
    assert kept.palace.open_session() == "s-open"
    said_since = len(ids(kept))
    kept.memory.bring_level()
    assert kept.record.consolidation_state("s-open") is None
    assert kept.record.consolidation_begun("s-open") is None
    # No update is under way that nobody would ever end.
    assert kept.record.consolidation_state("s-next") is None
    # What was said since stays, and the session goes on.
    assert len(ids(kept)) == said_since
    exchanged(kept.memory, "s-open", 1000, "And another day.")
    assert kept.record.open_session() == "s-open"
    kept.close()


# A record that cannot be used, and one taken away or put back.


@pytest.mark.parametrize("cause, reason", CAUSES,
                         ids=[cause.__name__ for cause, _ in CAUSES])
def test_a_record_that_does_not_open_takes_no_message_and_shows_none(
        kept, cause, reason):
    kept.record.close()
    kept = kept.again()
    saved = kept.root.with_name("saved")
    shutil.copytree(kept.root, saved)
    try:
        cause(kept)
        for call in (lambda: kept.shown.read_messages(10),
                     kept.shown.open_session,
                     lambda: kept.shown.attachment(file(1).id),
                     lambda: kept.shown.consolidation_state("s-first"),
                     kept.memory.bring_level, kept.memory.bring_level):
            with pytest.raises(ConversationUnavailable) as raised:
                call()
            assert raised.value.reason == reason
        assert not kept.shown.shows_a_conversation()
        # What is under way is written to the memory all the same.
        reply(kept.memory)
        wrap_up(kept.memory)
        assert kept.palace.read_messages(1)[0].text == "Gladly."
    finally:
        kept.file.chmod(0o600)
    # What is put back is used with no restart, and brought level.
    for name in ("conversation.db", "conversation.key"):
        shutil.copy(saved / name, kept.root / name)
    assert kept.shown.read_messages(1)[0].text == "Reply to: Question 19."
    kept.memory.bring_level()
    assert level(kept)
    kept.close()


def test_a_file_taken_away_while_the_server_runs_is_filled_again(kept):
    kept.memory.bring_level()
    kept.file.unlink()
    # Until the next message, all is as before there was a record.
    assert by_the_app(kept) == by_the_memory(kept)
    reply(kept.memory)
    assert not kept.file.exists()
    assert kept.memory.bring_level().filled
    assert level(kept)
    user_message(kept.memory)
    assert level(kept)


@pytest.mark.parametrize("put", [shutil.copy, shutil.move])
def test_an_older_copy_put_back_is_behind_until_it_is_brought_level(
        kept, tmp_path, put):
    """Written over the file that is open, or moved to its place."""
    copy = shutil.copy(kept.file, tmp_path / "copy.db")
    user_message(kept.memory)
    put(copy, kept.file)
    assert kept.shown.read_messages(1)[0].text == "Reply to: Question 19."
    assert kept.memory.bring_level() == Levelled(False, 1)
    assert level(kept)
    kept.close()


def test_with_no_names_a_record_filled_waits_for_them_behind(kept):
    kept = kept.again()
    reply(kept.palace)
    kept.names = None
    assert kept.memory.bring_level() is None
    assert not level(kept)
    kept.names = NAMES
    assert kept.memory.bring_level() == Levelled(False, 1)
    kept.close()


def test_a_memory_that_cannot_be_read_leaves_the_record_shown_and_behind(
        kept, monkeypatch):
    kept = kept.again()
    before = by_the_app(kept)

    def unreachable(*args, **kwargs):
        raise MemoryUnavailable("away", reason="wrong_key")

    monkeypatch.setattr(kept.palace, "read_messages", unreachable)
    with pytest.raises(MemoryUnavailable):
        kept.memory.bring_level()
    assert kept.shown.shows_a_conversation()
    monkeypatch.undo()
    assert by_the_app(kept) == before
    assert kept.memory.bring_level() == Levelled(False, 0)
    kept.close()


# Stops, in a process of its own that is killed.

STOP = Path(__file__).with_name("conversation_stop.py")


def killed(kept, *where):
    """Run conversation_stop.py on kept's folder, which is killed where it
    is told, and give the folder as the next start finds it."""
    import subprocess
    kept.close()
    child = subprocess.run([sys.executable, str(STOP), str(kept.root),
                            *map(str, where)], capture_output=True)
    assert child.returncode == -9, child.stderr.decode()
    return Kept(kept.root)


@pytest.mark.parametrize("where", [
    ("message", 0), ("message", 1), ("message", 20), ("message", 55),
    ("file", 0), ("file", 1), ("update", 0), ("update", 3), ("update", 5),
    ("committing", 0)], ids=lambda where: "-".join(map(str, where)))
def test_a_fill_killed_at_any_moment_keeps_nothing_and_is_done_again(
        unfilled, where):
    before = by_the_app(unfilled)
    again = killed(unfilled, "fill", *where)
    assert again.record.filled() is False
    assert by_the_app(again) == before
    assert again.memory.bring_level().filled
    assert by_the_app(again) == before and level(again)
    again.close()


def test_a_fill_killed_as_it_returns_is_kept(unfilled):
    before = by_the_app(unfilled)
    again = killed(unfilled, "fill", "returned", 0)
    assert again.record.filled() is True
    assert by_the_app(again) == before
    assert again.memory.bring_level() == Levelled(False, 0)
    again.close()


@each_step
def test_a_stop_between_the_two_writes_is_mended_by_the_next_start(kept,
                                                                   step):
    again = killed(kept, "between", step.__name__)
    assert not level(again)
    again.memory.bring_level()
    assert level(again)
    again.close()


def test_a_message_recorded_outlives_a_kill_at_once_after_it(kept):
    again = killed(kept, "after", "user_message")
    assert again.shown.read_messages(1)[0].text == "One more."
    assert level(again)
    again.close()
