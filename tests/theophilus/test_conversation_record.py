"""The conversation record kept level with the memory: its fill, what the
App then reads, the writes that follow the memory's, and what becomes of
each when the record cannot take it. Over a real memory and a real file,
with a record that fails where a test arranges it."""

import json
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
    shape,
    unfilled,
)
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from test_sqlite_conversation import CAUSES
from theophilus.conversation_record import (
    UNREACHABLE,
    KeptMemory,
    Levelled,
    Levelling,
    ShownConversation,
)
from theophilus.ports.conversation import (
    Conversation,
    ConversationUnavailable,
    Unreplied,
)
from theophilus.ports.memory import (
    AttachmentRefused,
    ConversationIdTaken,
    Memory,
    MemoryUnavailable,
    Parties,
    SessionClosed,
)
from theophilus.ports.provider import (
    SILENT,
    USER_STOPPED,
    CutCall,
    Ending,
)
from theophilus.user_settings import SettingsUnreadable

WRITES = ("add_messages", "add_waiting", "forget_attachment", "save_update")

# How a run was ended, and what the agent is still to be told of it.
STOPPED = Ending(USER_STOPPED, "Glad", (CutCall("Bash", "make"),))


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


def test_whether_the_record_is_behind_is_told_without_a_wait_or_a_fill(
        unfilled):
    assert unfilled.memory.behind() is None
    assert not unfilled.file.exists()
    record = failing(unfilled)
    unfilled.memory.bring_level()
    record.failing.add("add_messages")
    reply(unfilled.memory)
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
    told = []
    reading = threading.Thread(
        target=lambda: told.append(unfilled.memory.behind()))
    reading.start()
    reading.join(5)
    assert told == ["disk_full"]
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


def ended_reply(memory):
    end = getattr(memory, "record_ended", None)
    given = said("s-open", 801, "Glad", sender="agent")
    # The memory alone takes it as any other.
    end("s-open-219", STOPPED, given) if end else \
        memory.record_message(given)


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


STEPS = [user_message, reply, ended_reply, first_words, upload, presented, forgetting,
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


def newest_and_all(kept, text):
    """Whether an exchange that began with text is the newest the record
    holds, whatever its time, with every message of the memory's."""
    ours = kept.record.read_messages(1000)
    return [message.text for message in ours[:2]] == \
        [f"Reply to: {text}", text] and \
        sorted(repr(shape(message)) for message in ours) == \
        sorted(repr(shape(message))
               for message in kept.palace.read_messages(1000))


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


def how(kept):
    """What the record says of the newest message and the one before it, and
    of what has had no reply since."""
    return ([message.ended for message in kept.record.read_messages(2)],
            kept.record.unreplied())


def test_a_reply_that_was_ended_is_in_the_record_with_its_ending(kept):
    before = by_the_memory(kept)
    ended_reply(kept.memory)
    assert how(kept) == ([USER_STOPPED, None], Unreplied((STOPPED,)))
    # The memory took a reply as any other, and was told nothing of it.
    assert by_the_memory(kept) != before
    assert [shape(message) for message in kept.palace.read_messages(1000)] \
        == [shape(message) for message in kept.record.read_messages(1000)]
    assert "stopped" not in repr(kept.palace.read_messages(1))


def test_an_ending_of_which_nothing_was_kept_is_written_alone(kept):
    kept.memory.record_message(said("s-open", 800, "One more.", "last"))
    held = by_the_memory(kept)
    assert kept.memory.record_ended("last", STOPPED) is None
    assert how(kept) == ([USER_STOPPED, None], Unreplied((STOPPED,)))
    assert by_the_memory(kept) == held
    assert kept.memory.bring_level() is None


@pytest.mark.parametrize("words", ["words", "nothing"])
def test_an_ending_the_record_did_not_take_goes_in_as_it_is_brought_level(
        kept, words):
    record = failing(kept)
    kept.memory.bring_level()
    kept.memory.record_message(said("s-open", 800, "One more.", "last"))
    told = []
    kept.memory._changed = lambda: told.append(kept.memory.behind())
    record.failing.add("add_messages")
    given = said("s-open", 801, "Glad", sender="agent") \
        if words == "words" else None
    # Nothing of the record's is raised once the memory has taken the reply.
    held = kept.memory.record_ended("last", STOPPED, given)
    assert (held is None) == (given is None)
    assert kept.memory.behind() == "disk_full" and told == ["disk_full"]
    assert how(kept)[0][0] is None
    record.failing.clear()
    assert kept.memory.bring_level() == Levelled(False, int(held is not None))
    # Another reply finds it already told of, and every App has read it.
    assert how(kept) == ([USER_STOPPED, None], Unreplied((STOPPED,)))
    assert told == ["disk_full", None] and level(kept)
    kept.memory.record_message(said("s-open", 802, "And?", "after"))
    reply_at(kept.memory, 803)
    kept.record._drop()
    kept.memory.bring_level()
    assert kept.record.unreplied() == Unreplied()


def test_the_endings_that_wait_go_in_each_with_its_own_reply(kept):
    """In the order they were given, though the record has neither message
    of theirs, and though the first try fails too."""
    record = failing(kept)
    kept.memory.bring_level()
    record.failing.add("add_messages")
    for number, id in enumerate(("a", "b")):
        kept.memory.record_message(said("s-open", 800, f"{id}?", id))
        # Of one instant, so that the ID each reply takes is by its place.
        kept.memory.record_ended(id, Ending(SILENT, id), said(
            "s-open", 800, f"{id}!", sender="agent"))
    kept.memory.record_message(said("s-open", 801, "c?", "c"))
    kept.memory.record_ended("c", STOPPED)
    with pytest.raises(ConversationUnavailable):
        kept.memory.bring_level()
    record.failing.clear()
    assert kept.memory.bring_level() == Levelled(False, 5)
    assert [(message.text, message.ended) for message in
            reversed(kept.record.read_messages(5))] == [
        ("a?", None), ("a!", SILENT), ("b?", None), ("b!", SILENT),
        ("c?", USER_STOPPED)]
    assert kept.record.unreplied() == Unreplied(
        (Ending(SILENT, "b"), STOPPED))
    assert level(kept) and kept.memory.bring_level() is None


def test_a_reply_whose_session_was_closed_is_recorded_by_whoever_asks_again(
        kept):
    kept.memory.begin_consolidation("s-open", "user")
    with pytest.raises(SessionClosed):
        ended_reply(kept.memory)
    assert kept.record.unreplied() == Unreplied()
    kept.memory.record_ended("s-open-219", STOPPED, said(
        "s-new", 802, "Glad", sender="agent"))
    [message] = kept.record.read_messages(1)
    assert (message.session, message.ended) == ("s-new", USER_STOPPED)
    assert kept.memory.bring_level() is None


def test_with_no_record_there_is_nowhere_to_keep_an_ending(unfilled):
    ended_reply(unfilled.memory)
    assert unfilled.palace.read_messages(1)[0].text == "Glad"
    assert not unfilled.file.exists()
    unfilled.memory.bring_level()
    assert unfilled.record.unreplied() == Unreplied()
    assert unfilled.record.read_messages(1)[0].ended is None


def test_an_update_that_fails_again_is_failed_in_the_record(kept):
    retried(kept.memory)
    assert kept.record.consolidation_state("s-failed") == "pending"
    fails_for_good(kept.memory, kept.memory.next_task())
    assert kept.record.consolidation_state("s-failed") == "failed"
    assert level(kept)


def test_what_is_taken_while_the_record_is_behind_is_added_with_the_rest(
        kept):
    """A write under way tries nothing itself, and waits for no record."""
    record = failing(kept)
    kept.memory.bring_level()
    kept.memory.record_message(said("s-open", 800, "One more.", "last"))
    record.failing.update(("add_messages",))
    reply(kept.memory)
    assert kept.palace.read_messages(1)[0].text == "Gladly."
    assert kept.shown.read_messages(1)[0].text == "One more."
    tried = list(record.tried)
    upload(kept.memory)
    reply_at(kept.memory, 805)
    assert record.tried == tried and kept.memory.behind()
    record.failing.clear()
    assert kept.memory.bring_level() == Levelled(False, 2)
    assert level(kept) and not kept.memory.behind()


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


def test_the_app_is_told_as_the_record_begins_to_lack_something_and_ends(
        unfilled):
    told = []
    record = Failing(unfilled.record)
    unfilled.memory = KeptMemory(
        unfilled.palace, record, names=lambda: NAMES,
        changed=lambda: told.append((
            unfilled.memory.behind(),
            unfilled.shown.read_messages(1)[0].text)))
    unfilled.memory.bring_level()
    assert told.pop() == (None, "Reply to: Question 19.")
    # What is recorded in both is announced by whoever recorded it.
    unfilled.memory.record_message(said("s-open", 800, "One more.", "last"))
    assert told == []
    record.failing.add("add_messages")
    reply(unfilled.memory)
    assert told.pop() == ("disk_full", "One more.")
    # Once, however much it lacks and however often it is tried.
    reply_at(unfilled.memory, 805)
    for _ in range(3):
        with pytest.raises(ConversationUnavailable):
            unfilled.memory.bring_level()
    assert told == []
    # But for another cause, which the App says in place of the first.
    record.reason = "in_use"
    for _ in range(3):
        with pytest.raises(ConversationUnavailable):
            unfilled.memory.bring_level()
    assert told == [("in_use", "One more.")]
    told.clear()
    record.failing.clear()
    unfilled.memory.bring_level()
    assert told.pop() == (None, "Gladly.")
    # An update is told of as a message is.
    record.failing.add("save_update")
    wrap_up(unfilled.memory)
    assert told.pop() == ("in_use", "Gladly.")
    record.failing.clear()
    unfilled.memory.bring_level()
    assert told.pop() == (None, "Gladly.")
    # So is what was found missing and taken at once, an update alone too.
    exchanged(unfilled.memory, "s-more", 900, "And then?")
    unfilled.palace.begin_consolidation("s-more", "user")
    unfilled.record._drop()
    unfilled.memory.bring_level()
    assert told.pop() == (None, "Reply to: And then?") and told == []
    # Another opening of the file may lack something, and here does not.
    unfilled.record._drop()
    assert unfilled.memory.behind() is None
    unfilled.memory.bring_level()
    assert told == []


def test_a_record_only_waiting_to_be_brought_level_gives_no_cause(kept):
    """What is taken before that is lacked, and nothing has failed since the
    record was last level."""
    told = []
    record = Failing(kept.record, "add_messages")
    kept.memory = KeptMemory(kept.palace, record, names=lambda: NAMES,
                             changed=lambda: told.append(
                                 kept.memory.behind()))
    kept.memory.bring_level()
    user_message(kept.memory)
    record.failing.clear()
    kept.memory.bring_level()
    assert told == ["disk_full", None]
    told.clear()
    kept.record._drop()
    reply(kept.memory)
    assert told == ["pending"]
    # Nor is a memory that is away a cause of the record's.
    read = kept.palace.read_messages

    def away(*args):
        raise MemoryUnavailable("away")

    kept.palace.read_messages = away
    with pytest.raises(MemoryUnavailable):
        kept.memory.bring_level()
    assert kept.memory.behind() == "pending" and told == ["pending"]
    kept.palace.read_messages = read
    kept.memory.bring_level()
    assert told == ["pending", None] and level(kept)


@pytest.mark.parametrize("missed", ["a message", "an update"])
def test_what_is_found_missing_and_not_taken_is_told_of(kept, missed):
    """As after an older copy was put back while another program holds it."""
    told, asked = [], []
    record = Failing(kept.record, *WRITES)
    kept.memory = KeptMemory(kept.palace, record, names=lambda: NAMES,
                             changed=lambda: told.append(kept.memory.behind()),
                             wanted=asked.append)
    (reply if missed == "a message" else wrap_up)(kept.palace)
    # Nobody knows yet: a try is asked for at once, and nothing said.
    assert kept.memory.behind() is None
    assert asked == [True] and told == []
    asked.clear()
    with pytest.raises(ConversationUnavailable):
        kept.memory.bring_level()
    # The next try waits its turn, or one that fails would ask for another.
    assert kept.memory.behind() == "disk_full"
    assert told == ["disk_full"] and asked == [True, False, True]
    record.failing.clear()
    kept.memory.bring_level()
    assert told == ["disk_full", None] and level(kept)


def test_an_app_that_could_not_read_the_record_is_told_once_it_can(kept):
    told, asked = [], []
    kept.memory = KeptMemory(kept.palace, kept.record, names=lambda: NAMES,
                             changed=lambda: told.append(kept.memory.behind()),
                             wanted=asked.append)
    kept.memory.bring_level()
    kept.file.chmod(0)
    kept.record._drop()
    with pytest.raises(ConversationUnavailable):
        kept.memory.behind()
    assert asked == [False] and told == []
    kept.file.chmod(0o600)
    kept.memory.bring_level()
    # Nothing was missed meanwhile, and nothing is said to have been.
    assert told == [None]


def test_one_try_is_made_for_all_who_ask_at_once(kept):
    """Six wait for a try that is under way, and are refused by it."""
    record = failing(kept)
    kept.memory.bring_level()
    record.failing.add("add_messages")
    reply(kept.memory)
    asking, let_go = threading.Event(), threading.Event()
    real = kept.palace.read_messages
    looked = []

    def slow(*args, **kwargs):
        looked.append(args)
        asking.set()
        let_go.wait(60)
        return real(*args, **kwargs)

    kept.palace.read_messages = slow
    refused = []

    def ask():
        with pytest.raises(ConversationUnavailable) as raised:
            kept.memory.bring_level()
        refused.append(raised.value.reason)

    first = threading.Thread(target=ask)
    first.start()
    assert asking.wait(60)
    lock = kept.memory._lock
    waiting = threading.Semaphore(0)
    kept.memory._lock = Announced(lock, waiting)
    others = [threading.Thread(target=ask) for _ in range(6)]
    for each in others:
        each.start()
    for each in others:
        assert waiting.acquire(timeout=60)
    before = len(looked)
    let_go.set()
    for each in (first, *others):
        each.join(60)
    assert refused == ["disk_full"] * 7
    assert len(looked) == before
    # The next to ask makes a try of its own.
    record.failing.clear()
    kept.memory.bring_level()
    assert level(kept)


class Announced:
    """A lock that says of each caller that it is about to wait for it."""

    def __init__(self, lock, about_to):
        self._lock = lock
        self._about_to = about_to

    def __enter__(self):
        self._about_to.release()
        return self._lock.__enter__()

    def __exit__(self, *raised):
        return self._lock.__exit__(*raised)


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
                    "bring_level", "behind", "waits_in_both",
                    "record_ended"}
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

    def broken(messages, endings):
        def some():
            for number, message in enumerate(messages):
                if number == 600:
                    raise RuntimeError("broken off")
                yield message
        real(some(), endings)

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
    assert newest_and_all(made, "Is it still November?")
    made.close()


def test_a_record_opened_again_during_its_repair_is_repaired_again(
        kept, tmp_path):
    """Another copy put in its place part-way: what was added is in the
    first."""
    asked = []
    kept.memory = KeptMemory(kept.palace, kept.record, names=lambda: NAMES,
                             wanted=asked.append)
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
    # It is not level by that, and asks for the next itself.
    assert not level(kept) and asked == [False]
    assert kept.memory.bring_level() == Levelled(False, 1)
    assert level(kept) and asked == [False]


def test_an_exchange_said_under_a_clock_set_back_is_found_at_the_next_start(
        kept):
    """One stopped between the two writes, with the time of an earlier
    session."""
    exchanged(kept.palace, "s-back", 130, "Is it still November?")
    again = kept.again()
    assert again.memory.bring_level() == Levelled(False, 2)
    assert newest_and_all(again, "Is it still November?")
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


# The levelling, by itself.


class Waits:
    """An event that keeps each wait it is asked for, and returns at once."""

    def __init__(self):
        self.asked = []

    def wait(self, seconds):
        self.asked.append(seconds)

    def set(self): ...

    def clear(self): ...


def test_the_levelling_waits_longer_after_each_try_that_fails_to_a_ceiling():
    tries, done = [], threading.Event()

    def bring_level():
        tries.append(1)
        if len(tries) not in (8, 11):
            raise ConversationUnavailable("held", reason="in_use")
        done.set()

    levelling = Levelling(bring_level, first_wait=1, longest_wait=15)
    levelling._at_once = waits = Waits()
    levelling.start()
    assert done.wait(60)
    assert waits.asked == [1, 2, 4, 8, 15, 15, 15]
    # Level, it makes no try until it is woken, and then begins anew.
    done.clear()
    assert len(tries) == 8
    levelling.wake()
    assert done.wait(60)
    assert waits.asked[7:] == [1, 2]
    levelling.stop(60)
    assert not levelling._thread.is_alive()


def test_a_wait_of_the_levellings_is_cut_short_by_a_wake_at_once_alone():
    tried = threading.Semaphore(0)

    def bring_level():
        tried.release()
        raise ConversationUnavailable("held", reason="in_use")

    levelling = Levelling(bring_level, first_wait=600, longest_wait=600)
    levelling.start()
    assert tried.acquire(timeout=60)
    levelling.wake()
    assert not tried.acquire(timeout=0.2)
    levelling.wake(at_once=True)
    assert tried.acquire(timeout=60)
    # And by a stop, with no further try.
    levelling.stop(60)
    assert not levelling._thread.is_alive()
    assert not tried.acquire(blocking=False)


@pytest.mark.parametrize("ends", ["level", "failed"])
def test_a_wake_during_a_try_has_another_made_after_it(ends):
    """What it is woken for may have come after the try looked."""
    tried, let_go = threading.Semaphore(0), threading.Event()

    def bring_level():
        tried.release()
        let_go.wait(60)
        if ends == "failed":
            raise ConversationUnavailable("held", reason="in_use")

    levelling = Levelling(bring_level, first_wait=600, longest_wait=600)
    levelling.start()
    assert tried.acquire(timeout=60)
    levelling.wake(at_once=ends == "failed")
    let_go.set()
    assert tried.acquire(timeout=10)
    levelling.stop(60)
    assert not levelling._thread.is_alive()


def test_a_levelling_that_never_started_is_stopped_at_once():
    levelling = Levelling(lambda: None, first_wait=1, longest_wait=1)
    levelling.wake()
    levelling.stop(60)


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
    reply_at(kept.memory, 805)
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


# The order of recording, whatever the clock said.


# Minutes after AT: of the last message before a wrap-up, and of the first
# after it, by a clock that was set between the two.
CLOCKS = {"fast, and put right": (600, 310), "set back": (300, 10)}


def said_as_the_clock_was_set(memory, before, after):
    """Wrap up the open session once a message was said in it before the
    clock was set, and then say three more; and return the text of each of
    the four and of its reply, the newest first."""
    texts = [f"Said {number}." for number in range(4)]
    exchanged(memory, "s-open", before, texts[0])
    memory.begin_consolidation("s-open", "user")
    for number, text in enumerate(texts[1:]):
        exchanged(memory, "s-new", after + number, text)
    return [each for text in reversed(texts)
            for each in (f"Reply to: {text}", text)]


def filled_after(kept):
    kept.file.unlink()
    return kept.palace


def repaired_after(kept):
    return kept.palace


def level_all_along(kept):
    return kept.memory


@pytest.mark.parametrize("times", CLOCKS.values(), ids=CLOCKS)
@pytest.mark.parametrize("taken_by", [filled_after, repaired_after,
                                      level_all_along])
def test_the_open_session_is_the_memorys_and_the_newest_the_last_recorded(
        kept, taken_by, times):
    kept.memory.bring_level()
    before = {text for *_, text in ids(kept)}
    texts = said_as_the_clock_was_set(taken_by(kept), *times)
    again = kept.again()
    again.memory.bring_level()
    assert again.record.open_session() == "s-new" == \
        again.palace.open_session()
    assert [text for *_, text in ids(again)][:8] == texts
    assert in_order(again.record) == in_order(again.palace)
    # And the next is the newest, and none is missing from the pages.
    exchanged(again.memory, "s-new", times[1] + 5, "And now?")
    assert [text for *_, text in ids(again)][1:3] == ["And now?", texts[0]]
    shown = by_the_record(again)
    for text in (*before, *texts, "And now?"):
        assert json.dumps(text) in shown or repr(text) in shown, text
    again.close()


def in_order(reads):
    """Every message, in the order in which reads say they were recorded."""
    return [shape(message) for message in sorted(
        reads.read_messages(1000), key=lambda message: message.number)]
