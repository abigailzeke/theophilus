"""The Conversation port's contract, on its adapter over a real file: each
read gives what the Memory port's of the same name gives, on the same
conversation, and refuses what it refuses; then the writes, the ID that every
message has, and how the runs that were ended were."""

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
from theophilus.conversation import updates_by_messages
from theophilus.ports.conversation import (
    ConversationUnavailable,
    RecordedEnding,
    SessionUpdate,
    Unreplied,
)
from theophilus.ports.provider import (
    CAUSES,
    SERVER_STOPPED,
    SILENT,
    TIMED_OUT,
    USER_STOPPED,
    CutCall,
    Ending,
)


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


@pytest.mark.parametrize("limit", [1, 2, 3, 4, 50])
def test_the_latest_updates_are_those_that_the_messages_lead_to(kept, limit):
    """The record is asked for them alone, and the memory, which has no such
    read, for its messages."""
    given = kept.record.latest_updates(limit)
    assert given == updates_by_messages(kept.palace, limit)
    assert [update.state for update in given] == \
        ["pending", "pending", "failed", "done"][:limit]
    assert all(update.begun is not None for update in given)


def test_the_updates_of_a_conversation_put_back_are_those_of_its_messages(
        made):
    """With one session's messages between another's, one that was never
    wrapped up and is not the open one, and the newest wrapped up or not."""
    def asked():
        given = made.record.latest_updates(50)
        assert given == updates_by_messages(made.record, 50)
        return [update and update.state for update in given]
    assert asked() == []
    done = SessionUpdate("done", AT, "user")
    for session, number in (("s-1", 1), ("s-2", 2), ("s-1", 3), ("s-3", 4),
                            ("s-2", 5), ("s-4", 6), ("s-4", 7)):
        made.record.add_messages((recorded(session, number, "Hello.",
                                           id=f"m-{number}"),))
    assert asked() == [None, None, None]
    made.record.save_update("s-4", SessionUpdate("failed"))
    assert asked() == ["failed", None, None, None]
    made.record.save_update("s-3", done)
    assert asked() == ["failed", None, "done"]


def test_an_exchange_is_a_message_and_the_one_recorded_next(made):
    """While both are among the newest that are asked for, and all of those
    since are of one session."""
    for number, session in enumerate(("s-1", "s-2", "s-1", "s-1", "s-1")):
        made.record.add_messages((recorded(session, number, "Hello.",
                                           id=f"m-{number}"),))
    newest = made.record.read_messages(5)

    def asked(number, limit=1000):
        return made.record.exchange(f"m-{number}", limit)
    assert asked(4) == newest[:1]
    assert asked(3) == newest[:2]
    assert asked(2) == newest[1:3]
    # Another session's is newer than the first, and the second is that one.
    assert asked(1) == asked(0) == asked("no-message") == ()
    # Two are newer than it.
    assert (asked(2, limit=3), asked(2, limit=2)) == (newest[1:3], ())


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


# How the runs that were ended were.

STOPPED = Ending(
    USER_STOPPED, "On the \u201cquay\u201d\n\n\tat 8:12 \U0001f6a2",
    (CutCall("Bash", "make\nall"), CutCall("WebSearch")))


class Told:
    """A record that a conversation is written in: a message of the user's,
    and what became of each."""

    def __init__(self, record):
        self.record = record
        self.minutes = 0

    def _next(self, text, id=None, minutes=None, **more):
        self.minutes += 1
        return recorded("s-1", self.minutes if minutes is None else minutes,
                        text, **({"id": id} if id else {}), **more)

    def asks(self, id, **more):
        self.record.add_messages((self._next(f"Question {id}.", id, **more),))

    def replies(self, **more):
        self.record.add_messages((self._next("Done.", sender="agent",
                                             **more),))

    def ended(self, id, ending, kept=True):
        """The run of message id is ended, with a reply kept of it or not."""
        reply = self._next("On the way", sender="agent") if kept else None
        self.record.add_messages(
            () if reply is None else (reply,), (RecordedEnding(
                id, ending, None if reply is None else reply.id),))

    def how(self):
        """How each message says it was ended, the oldest first."""
        return [message.ended for message in
                reversed(self.record.read_messages(100))]


@pytest.fixture
def told(made):
    return Told(made.record)


@pytest.mark.parametrize("cause", CAUSES)
def test_a_reply_that_was_kept_says_how_it_was_ended(told, cause):
    told.asks("m-1")
    told.ended("m-1", Ending(cause))
    told.asks("m-2")
    told.replies()
    assert told.how() == [None, cause, None, None]


@pytest.mark.parametrize("cause", CAUSES)
def test_a_message_of_which_nothing_was_kept_says_it_until_it_has_a_reply(
        told, cause):
    told.asks("m-1")
    told.ended("m-1", Ending(cause), kept=False)
    assert told.how() == [cause]
    told.replies()
    assert told.how() == [None, None]


def test_the_latest_of_a_messages_runs_says_how_it_was_ended(told):
    told.asks("m-1")
    told.ended("m-1", Ending(SILENT), kept=False)
    told.ended("m-1", Ending(TIMED_OUT), kept=False)
    assert told.how() == [TIMED_OUT]
    # And once one has a reply, the reply alone does.
    told.ended("m-1", STOPPED)
    assert told.how() == [None, USER_STOPPED]


def test_the_line_stays_with_its_message_whatever_is_said_after_it(told):
    """The first words of the session after it, which no message asked for,
    are no reply to it."""
    told.asks("m-1")
    told.ended("m-1", Ending(SILENT), kept=False)
    told.replies(job="first_words")
    told.asks("m-2")
    told.replies()
    assert told.how() == [SILENT, None, None, None]


def test_an_earlier_page_says_it_as_the_newest_does(told):
    told.asks("m-1")
    told.ended("m-1", STOPPED)
    told.asks("m-2")
    told.ended("m-2", Ending(SILENT), kept=False)
    told.asks("m-3")
    assert [message.ended for message in
            told.record.read_messages(100, "m-3")] == \
        [SILENT, USER_STOPPED, None]


def test_an_ending_is_given_whole_until_a_reply_was_recorded_after_it(told):
    assert told.record.unreplied() == Unreplied()
    told.asks("m-1")
    told.ended("m-1", STOPPED)
    # The reply that was kept of the run itself is not one after it.
    assert told.record.unreplied() == Unreplied((STOPPED,))
    told.asks("m-2")
    told.ended("m-2", Ending(SERVER_STOPPED), kept=False)
    assert told.record.unreplied() == Unreplied(
        (STOPPED, Ending(SERVER_STOPPED)))
    # One whose run never started says so.
    told.asks("m-2b")
    unstarted = Ending(USER_STOPPED, started=False)
    told.ended("m-2b", unstarted, kept=False)
    assert told.record.unreplied().endings[2:] == (unstarted,)
    # What was kept of the next is a reply after them all.
    told.ended("m-2b", Ending(SILENT))
    assert told.record.unreplied() == Unreplied((Ending(SILENT),))
    told.asks("m-3")
    told.replies()
    assert told.record.unreplied() == Unreplied()


def test_the_first_words_are_no_reply_after_an_ending(told):
    told.asks("m-1")
    told.ended("m-1", STOPPED)
    told.replies(job="first_words")
    assert told.record.unreplied() == Unreplied((STOPPED,))


def test_a_message_with_neither_a_reply_nor_an_ending_is_unfinished(told):
    told.replies(job="first_words")
    assert not told.record.unreplied().unfinished
    told.asks("m-1")
    assert told.record.unreplied() == Unreplied((), True)
    # Only the newest is asked for: nothing came of the one before it.
    told.asks("m-2")
    told.replies()
    assert told.record.unreplied() == Unreplied()
    told.asks("m-3")
    told.ended("m-3", STOPPED, kept=False)
    assert told.record.unreplied() == Unreplied((STOPPED,), False)
    told.asks("m-4")
    assert told.record.unreplied() == Unreplied((STOPPED,), True)


def test_what_has_had_no_reply_goes_by_the_order_of_recording(told):
    """A message dated ahead, by a clock that ran fast, comes before it, and
    so does its reply."""
    told.asks("m-1", minutes=900)
    told.replies(minutes=901)
    told.asks("m-2", minutes=5)
    told.ended("m-2", STOPPED)
    assert told.record.unreplied() == Unreplied((STOPPED,))
    told.asks("m-3", minutes=-60)
    assert told.record.unreplied() == Unreplied((STOPPED,), True)
    told.replies(minutes=-59)
    assert told.record.unreplied() == Unreplied()


@pytest.mark.parametrize("broken", [
    RecordedEnding("m-1", Ending("")), RecordedEnding("m-9", STOPPED)],
    ids=["no cause", "no such message"])
def test_a_reply_and_its_ending_are_added_whole_or_not_at_all(told, broken):
    told.asks("m-1")
    reply = recorded("s-1", 9, "On the way", id="r-1", sender="agent")
    with pytest.raises(ConversationUnavailable):
        told.record.add_messages((reply,), (broken,))
    assert not told.record.holds("r-1")
    assert told.record.unreplied() == Unreplied((), True)
    told.record.add_messages((reply,), (RecordedEnding(
        "m-1", STOPPED, "r-1"),))
    assert told.how() == [None, USER_STOPPED]


def test_the_ending_of_a_reply_that_has_one_is_left_as_it_is(told):
    told.asks("m-1")
    told.ended("m-1", STOPPED)
    [reply, _] = told.record.read_messages(2)
    told.record.add_messages((), (RecordedEnding(
        "m-1", Ending(SILENT), reply.id),))
    assert told.record.unreplied() == Unreplied((STOPPED,))


def test_a_message_that_no_run_began_for_is_told_once_however_often_sent(told):
    """As where two requests of one message wait for its turn, and are
    stopped together: nothing more is told for the second."""
    unstarted = Ending(USER_STOPPED, started=False)
    for id in ("m-1", "m-2"):
        told.asks(id)
        for _ in range(2):
            told.ended(id, unstarted, kept=False)
    assert told.how() == [USER_STOPPED] * 2
    assert told.record.unreplied() == Unreplied((unstarted,) * 2)
    # A run that did start is one more.
    told.ended("m-2", Ending(SILENT), kept=False)
    assert told.how() == [USER_STOPPED, SILENT]
    assert told.record.unreplied().endings[2:] == (Ending(SILENT),)


def test_a_message_ended_again_before_a_run_is_told_by_its_newest_ending(
        told):
    """It is sent again, and ended again as early, by another cause: that is
    what each device reads and what the agent is told, once."""
    told.asks("m-1")
    for cause in (USER_STOPPED, SERVER_STOPPED, USER_STOPPED):
        unstarted = Ending(cause, started=False)
        told.ended("m-1", unstarted, kept=False)
        assert told.how() == [cause]
        assert told.record.unreplied() == Unreplied((unstarted,))


def test_with_no_record_nothing_is_known_to_have_had_no_reply(tmp_path):
    made = Kept(tmp_path / "theo")
    assert made.record.unreplied() == Unreplied()
    assert not made.file.exists()
    made.close()
