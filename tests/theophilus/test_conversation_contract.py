"""The Conversation port's contract, on its adapter over a real file: each
read gives what the Memory port's of the same name gives, on the same
conversation, and refuses what it refuses; then the writes, and the ID that
every message has."""

import pytest

import theophilus.adapters.outbound.mind_palace as mind_palace
from conversation_support import (
    AT,
    NAMES,
    Kept,
    converse,
    file,
    recorded,
    said,
    shape,
)
from theophilus.ports.conversation import SessionUpdate


@pytest.fixture(scope="module")
def kept(tmp_path_factory):
    made = Kept(tmp_path_factory.mktemp("kept") / "theo")
    converse(made.palace)
    made.memory.bring_level()
    yield made
    made.close()


SESSIONS = ("s-first", "s-instant", "s-files", "s-failed", "s-behind",
            "s-later", "s-open", "s-never")


@pytest.mark.parametrize("limit", [1, 3, 30, 1000])
def test_the_newest_messages_are_the_memorys(kept, limit):
    read = kept.record.read_messages(limit)
    assert [shape(message) for message in read] == \
        list(kept.palace.read_messages(limit))


def test_the_messages_before_any_message_are_the_memorys(kept):
    named = [message.conversation_id
             for message in kept.palace.read_messages(1000)
             if message.conversation_id is not None]
    assert len(named) > 25
    for id in named:
        for limit in (1, 4, 1000):
            assert [shape(message) for message
                    in kept.record.read_messages(limit, id)] == \
                list(kept.palace.read_messages(limit, id)), id


def test_a_message_keeps_its_time_at_its_own_offset(kept):
    ours = kept.record.read_messages(1000)
    held = kept.palace.read_messages(1000)
    assert [message.time.isoformat() for message in ours] == \
        [message.time.isoformat() for message in held]


@pytest.mark.parametrize("name", [
    "consolidation_state", "consolidation_begun",
    "consolidation_requested_by"])
def test_what_is_told_of_a_session_is_the_memorys(kept, name):
    for session in SESSIONS:
        assert getattr(kept.record, name)(session) == \
            getattr(kept.palace, name)(session), session


def test_an_update_whose_time_the_memory_cannot_reach_has_none(
        tmp_path, monkeypatch):
    monkeypatch.setattr(mind_palace, "TASK_LIMIT", 1)
    made = Kept(tmp_path / "theo")
    converse(made.palace)
    made.memory.bring_level()
    begun = [made.record.consolidation_begun(session)
             for session in SESSIONS]
    assert begun == [made.palace.consolidation_begun(session)
                     for session in SESSIONS]
    assert begun[0] is None and begun[5] is not None
    assert made.record.consolidation_state("s-first") == "done"
    made.close()


def test_the_open_session_is_the_memorys(kept, tmp_path):
    assert kept.record.open_session() == "s-open" == \
        kept.palace.open_session()
    made = Kept(tmp_path / "theo")
    converse(made.palace)
    made.palace.begin_consolidation("s-open", "user")
    made.memory.bring_level()
    assert made.record.open_session() is None is made.palace.open_session()
    made.close()


def test_each_attachment_is_the_memorys_and_an_unknown_one_is_none(kept):
    for number in range(1, 9):
        id = f"{number:016x}"
        assert kept.record.attachment(id) == kept.palace.attachment(id)
    assert kept.record.attachment(f"{8:016x}") is None


@pytest.mark.parametrize("call", [
    lambda reads: reads.read_messages(0),
    lambda reads: reads.read_messages(1001),
    lambda reads: reads.read_messages(10, "no such message"),
    lambda reads: reads.read_messages(10, ""),
    lambda reads: reads.read_messages(10, "x" * 201),
    lambda reads: reads.read_messages(10, "a\0b"),
    lambda reads: reads.attachment(""),
    lambda reads: reads.consolidation_state("x" * 201),
    lambda reads: reads.consolidation_begun("a\0b"),
    lambda reads: reads.consolidation_requested_by("")])
def test_what_the_memory_refuses_is_refused_by_the_same_class(kept, call):
    refused = []
    for reads in (kept.palace, kept.record):
        with pytest.raises((KeyError, ValueError)) as raised:
            call(reads)
        refused.append(raised.type)
    assert refused[0] is refused[1]


# The writes, and the order they give.


@pytest.fixture
def made(tmp_path):
    made = Kept(tmp_path / "theo")
    made.record.fill((), (), ())
    yield made
    made.close()


def test_a_message_added_is_read_back_whole_and_undelivered(made):
    message = recorded("s-1", 1, "The *8:12*,\n\tand a “quote” 🚢.", id="m-1",
                       attachments=(file(1),))
    made.record.add_messages((message,))
    assert made.record.read_messages(1) == (message,)
    [held] = made.record.read_messages(1)
    assert (held.id, held.name, held.place, held.delivery, held.memory_id) \
        == ("m-1", NAMES.user, 1, "undelivered", None)


def test_messages_are_read_in_the_order_they_were_recorded_whatever_their_time(
        made):
    """Among them one dated ahead by a clock that ran fast, and one dated
    back; and none is left out of the page before another."""
    said_at = (5, 6, 900, 7, -60, 8)
    for number, minutes in enumerate(said_at):
        made.record.add_messages((recorded(
            f"s-{number // 4}", minutes, f"{number}.", id=f"m-{number}"),))
    newest = [f"m-{number}" for number in reversed(range(len(said_at)))]
    assert [held.id for held in made.record.read_messages(10)] == newest
    for at, id in enumerate(newest):
        for limit in (1, 10):
            assert [held.id for held in made.record.read_messages(
                limit, id)] == newest[at + 1:][:limit]
    assert made.record.open_session() == "s-1"
    made.record.save_update("s-1", SessionUpdate("pending", AT, "user"))
    assert made.record.open_session() is None


def test_a_fill_is_of_messages_newest_first_and_what_is_added_is_newer(
        tmp_path):
    made = Kept(tmp_path / "theo")
    held = [recorded("s-1", minutes, f"{minutes}.", id=f"m-{minutes}",
                     number=minutes + 1) for minutes in range(5)]
    assert made.record.fill(reversed(held), (), ()) == 5
    made.record.add_messages((recorded("s-1", -9, "Before.", id="m-b"),
                              recorded("s-1", -8, "After.", id="m-a")))
    assert [held.id for held in made.record.read_messages(10)] == \
        ["m-a", "m-b", "m-4", "m-3", "m-2", "m-1", "m-0"]
    made.close()


@pytest.mark.parametrize("given", [(3, 1, 2), (1, 2, 3), (2, 3, 1)])
def test_a_fill_keeps_the_number_each_message_comes_with_in_any_order(
        tmp_path, given):
    """What is added later has the next, whatever number it comes with."""
    made = Kept(tmp_path / "theo")
    made.record.fill((recorded("s-1", minutes, f"{number}.",
                               id=f"m-{number}", number=number)
                      for minutes, number in enumerate(given)), (), ())
    for number in (4, 5):
        made.record.add_messages((recorded(
            "s-1", -number, f"{number}.", id=f"m-{number}", number=90),))
    assert [(held.text, held.number, held.place)
            for held in made.record.read_messages(10)] == [
        (f"{number}.", number, 1) for number in (5, 4, 3, 2, 1)]
    made.close()


def test_several_messages_are_added_whole_or_not_at_all(made):
    from theophilus.ports.conversation import ConversationUnavailable
    first = recorded("s-1", 1, "One.", id="m-1")
    with pytest.raises(ConversationUnavailable):
        made.record.add_messages((first, recorded("s-1", 2, "", id="m-1")))
    assert made.record.read_messages(10) == ()
    made.record.add_messages((first, recorded("s-1", 2, "Two.", id="m-2")))
    assert [message.text for message in made.record.read_messages(10)] == \
        ["Two.", "One."]


def test_a_file_waits_until_a_message_names_it_or_it_is_forgotten(made):
    for number in (1, 2, 3):
        made.record.add_waiting(file(number, minutes=number))
    made.record.add_waiting(file(2, minutes=2))
    assert [held.id[-1] for held in made.record.waiting()] == ["1", "2", "3"]
    made.record.add_messages((recorded("s-1", 5, "This one.", id="m-1",
                                       attachments=(file(2, minutes=2),)),))
    assert made.record.forget_attachment(file(1).id) is True
    assert made.record.forget_attachment(file(1).id) is False
    assert made.record.forget_attachment(file(2).id) is False
    assert [held.id[-1] for held in made.record.waiting()] == ["3"]
    assert made.record.attachment(file(2).id) == file(2, minutes=2)
    assert made.record.attachment(file(1).id) is None


def test_the_unfinished_sessions_are_those_whose_update_is_not_done(made):
    made.record.add_messages(tuple(
        recorded(f"s-{n}", n, "Hello.", id=f"m-{n}") for n in range(4)))
    pending = SessionUpdate("pending", AT, "user")
    made.record.save_update("s-1", pending)
    made.record.save_update("s-2", SessionUpdate("failed", AT, "schedule"))
    made.record.save_update("s-3", SessionUpdate("failed"))
    made.record.save_update("s-3", SessionUpdate("done"))
    assert made.record.unfinished() == {
        "s-0": None, "s-1": pending,
        "s-2": SessionUpdate("failed", AT, "schedule")}


def test_a_record_is_filled_once(made):
    with pytest.raises(ValueError):
        made.record.fill((), (), ())
    assert made.record.filled() is True


def test_messages_of_one_instant_are_counted(made):
    made.record.add_messages((recorded("s-1", 1, "One.", id="m-1"),
                              recorded("s-1", 1, "Two.", 2)))
    assert made.record.count_at(said("s-1", 1, "").time) == 2
    assert made.record.count_at(said("s-1", 2, "").time) == 0
    assert made.record.holds("m-1") and not made.record.holds("m-2")
