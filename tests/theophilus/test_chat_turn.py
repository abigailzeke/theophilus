"""The Chat turn, against the fakes of the Memory and Provider ports: the
order of its calls, the session it chooses, names first, the clock, the
conversation ID, the stream, and each failure."""

from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeMemory, FakeProvider
from theophilus.ports.memory import (
    ContextPart,
    ConversationIdTaken,
    MemoryUnavailable,
    Message,
    Parties,
    SessionClosed,
    SessionContext,
)
from theophilus.ports.provider import CallFailed, Reply, Submission, \
    Unavailable
from theophilus.use_cases.chat_turn import (
    AlreadySent,
    MessageRefused,
    NoNames,
    chat_turn,
    self_description,
)

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")

CONTEXT = SessionContext((
    ContextPart("agent", "stable", "# The profile of Lark\n\nLark is calm."),
    ContextPart("user", "stable", "# The profile of Ana Lima\n\nAna Lima "
                                  "likes old maps."),
    ContextPart("recent", "changing", "# Recent messages\n\nNone yet.")))
JOINED = (f"{self_description()}\n\n"
          "# The profile of Lark\n\nLark is calm.\n\n# The profile of Ana "
          "Lima\n\nAna Lima likes old maps.\n\n# Recent messages\n\nNone "
          "yet.")

REPLY = Reply("The 08:12 from Pisa is booked.", 21588, 1000000)


class Clock:
    """Gives AT, then a minute later at each call."""

    def __init__(self):
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return AT + timedelta(minutes=self.calls - 1)


class Sessions:
    """Gives new-1, new-2 and so on, at each call."""

    def __init__(self):
        self.made = []

    def __call__(self):
        self.made.append(f"new-{len(self.made) + 1}")
        return self.made[-1]


class Logged:
    """The object given, with each call of its operations logged as
    "<name>.<operation>" in log."""

    def __init__(self, target, name, log):
        self._target, self._name, self._log = target, name, log

    def __getattr__(self, attribute):
        value = getattr(self._target, attribute)
        if not callable(value):
            return value

        def logged(*arguments, **keywords):
            self._log.append(f"{self._name}.{attribute}")
            return value(*arguments, **keywords)
        return logged


@pytest.fixture
def memory():
    return FakeMemory(context=CONTEXT)


def turn(memory, provider, names=LARK_AND_ANA, sessions=None, clock=None):
    return partial(chat_turn, memory=memory, provider=provider,
                   names=lambda: names, new_session=sessions or Sessions(),
                   clock=clock or Clock())


def said(session, text, sender="user", conversation_id=None, time=AT):
    return Message(session, time, sender, text, conversation_id)


# The order of the calls.


def test_it_requests_the_context_records_submits_and_records_the_reply(
        memory):
    log = []
    provider = FakeProvider([REPLY])
    reply = turn(Logged(memory, "memory", log), Logged(provider, "provider",
                                                       log))(
        "Book the train to Florence.", "m-1")
    assert log == ["memory.open_session", "memory.build_context",
                   "memory.record_message", "memory.turn_attachments",
                   "provider.submit", "memory.turn_attachments",
                   "memory.record_message"]
    assert reply == REPLY
    assert memory.messages == [
        said("new-1", "Book the train to Florence.", conversation_id="m-1"),
        said("new-1", REPLY.text, "agent", time=AT + timedelta(minutes=1))]


def test_recorded_is_told_each_message_once_the_memory_holds_it(memory):
    log, told = [], []

    def recorded(message):
        log.append("recorded")
        told.append(message)
        assert memory.messages[-1] == message
    turn(Logged(memory, "memory", log), Logged(
        FakeProvider([REPLY]), "provider", log))(
        "Book the train to Florence.", "m-1", recorded=recorded)
    # The user's before it is submitted, and the reply after.
    assert log[2:5] == ["memory.record_message", "recorded",
                        "memory.turn_attachments"]
    assert log[-2:] == ["memory.record_message", "recorded"]
    assert [(message.sender, message.time) for message in told] == [
        ("user", AT), ("agent", AT + timedelta(minutes=1))]


def test_recorded_is_not_told_of_a_reply_that_is_not_recorded(memory):
    told = []
    turn(memory, FakeProvider([Reply(" ")]))("Good morning.", "m-1",
                                             recorded=told.append)
    assert [message.sender for message in told] == ["user"]


def test_recorded_is_told_of_a_message_sent_again_that_is_submitted_again(
        memory):
    told = []
    answer = turn(memory, FakeProvider([CallFailed("exit code 1"), REPLY]))
    with pytest.raises(CallFailed):
        answer("Good morning.", "m-1", recorded=told.append)
    answer("Good morning.", "m-1", recorded=told.append)
    # Both times as it was first recorded, and then its reply.
    first, again, reply = told
    assert again == first and first.time == AT
    assert reply.sender == "agent"


def test_recorded_is_not_told_of_a_message_refused_or_answered_already(
        memory):
    told = []
    answer = turn(memory, FakeProvider([REPLY]))
    with pytest.raises(MessageRefused):
        answer(" ", "m-1", recorded=told.append)
    answer("Good morning.", "m-1")
    with pytest.raises(AlreadySent):
        answer("Good morning.", "m-1", recorded=told.append)
    assert told == []


def test_the_message_is_submitted_with_its_session_and_the_context_as_one(
        memory):
    provider = FakeProvider([REPLY])
    turn(memory, provider)("Book the train to Florence.", "m-1")
    assert provider.submissions == [
        Submission("new-1", JOINED, "Book the train to Florence.")]


def test_what_opens_a_conversation_goes_with_each_message_and_no_record(
        memory):
    said, provider = iter(("Open: item 1.", "")), FakeProvider([REPLY,
                                                                REPLY])
    answer = turn(memory, provider)
    answer("Good morning.", "m-1", opening=lambda: next(said))
    answer("And today?", "m-2", opening=lambda: next(said))
    answered = provider.submissions
    assert [(each.text, each.opening) for each in answered] == [
        ("Good morning.", "Open: item 1."), ("And today?", "")]
    # It is no part of the context, which is the same for every message of
    # the session, nor of what is recorded.
    assert {each.context for each in answered} == {JOINED}
    assert not any("item 1" in message.text for message in memory.messages)


def test_an_empty_context_is_submitted_as_the_self_description_alone():
    provider = FakeProvider([REPLY])
    turn(FakeMemory(), provider)("Good morning.", "m-1")
    assert provider.submissions[0].context == self_description()


# The session.


def test_the_open_session_is_the_memorys_to_tell(memory):
    memory.record_message(said("s-7", "Good morning."))
    sessions = Sessions()
    provider = FakeProvider([REPLY])
    turn(memory, provider, sessions=sessions)("Book the train.", "m-1")
    assert sessions.made == []
    assert memory.contexts == ["s-7"]
    assert provider.submissions[0].session == "s-7"
    assert [message.session for message in memory.messages] == ["s-7"] * 3


def test_with_no_open_session_a_new_one_is_made_once(memory):
    sessions = Sessions()
    turn(memory, FakeProvider([REPLY]), sessions=sessions)("Good morning.",
                                                           "m-1")
    assert sessions.made == ["new-1"]
    assert memory.contexts == ["new-1"]
    assert {message.session for message in memory.messages} == {"new-1"}


def test_after_a_wrap_up_the_next_message_starts_a_new_session(memory):
    memory.record_message(said("s-7", "Good morning."))
    memory.begin_consolidation("s-7")
    provider = FakeProvider([REPLY])
    turn(memory, provider)("Book the train.", "m-1")
    assert provider.submissions[0].session == "new-1"


def test_two_messages_of_one_session_are_submitted_in_it(memory):
    sessions = Sessions()
    provider = FakeProvider([REPLY, REPLY])
    answer = turn(memory, provider, sessions=sessions)
    answer("Good morning.", "m-1")
    answer("Book the train.", "m-2")
    assert sessions.made == ["new-1"]
    assert [each.session for each in provider.submissions] == ["new-1"] * 2


class ClosingMemory(FakeMemory):
    """A memory whose open session's wrap-up begins after its context is
    requested, between two steps of the Chat turn."""

    def build_context(self, session):
        context = super().build_context(session)
        if session == "s-7":
            self.begin_consolidation(session)
        return context


def test_a_wrap_up_between_two_steps_moves_the_message_to_a_new_session():
    memory = ClosingMemory(context=CONTEXT)
    memory.record_message(said("s-7", "Good morning."))
    provider = FakeProvider([REPLY])
    reply = turn(memory, provider)("Book the train.", "m-1")
    assert reply == REPLY
    assert memory.contexts == ["s-7", "new-1"]
    assert provider.submissions == [Submission("new-1", JOINED,
                                               "Book the train.")]
    assert [(message.session, message.sender)
            for message in memory.messages] == \
        [("s-7", "user"), ("new-1", "user"), ("new-1", "agent")]


class AlwaysClosed(FakeMemory):
    def record_message(self, message):
        raise SessionClosed("a session whose consolidation has begun takes "
                            "no more messages")


def test_a_message_moves_to_a_new_session_once():
    sessions = Sessions()
    provider = FakeProvider([REPLY])
    with pytest.raises(SessionClosed):
        turn(AlwaysClosed(), provider, sessions=sessions)("Good morning.",
                                                          "m-1")
    assert sessions.made == ["new-1", "new-2"]
    assert provider.submissions == []


class ClosedWhileAnswering(FakeProvider):
    """A provider during whose run the session's wrap-up begins."""

    def __init__(self, memory, replies):
        super().__init__(replies)
        self.memory = memory

    def submit(self, submission, on_text=None):
        self.memory.begin_consolidation(submission.session)
        return super().submit(submission, on_text)


def test_a_reply_whose_session_closed_meanwhile_is_recorded_in_a_new_one(
        memory):
    sessions, told = Sessions(), []
    reply = turn(memory, ClosedWhileAnswering(memory, [REPLY]),
                 sessions=sessions)("Good morning.", "m-1",
                                    recorded=told.append)
    assert reply == REPLY
    assert sessions.made == ["new-1", "new-2"]
    assert [(message.session, message.sender)
            for message in memory.messages] == \
        [("new-1", "user"), ("new-2", "agent")]
    assert told == memory.messages
    assert memory.open_session() == "new-2"


# Names first.


@pytest.mark.parametrize("text", ["Good morning.", "   "],
                         ids=["a message", "a message refused"])
def test_with_no_names_it_refuses_before_any_port_is_called(memory, text):
    log = []
    provider = FakeProvider([REPLY])
    clock, sessions = Clock(), Sessions()
    with pytest.raises(NoNames):
        turn(Logged(memory, "memory", log), Logged(provider, "provider", log),
             names=None, sessions=sessions, clock=clock)(text, "m-1")
    assert log == [] and clock.calls == 0 and sessions.made == []


def test_names_are_read_at_each_message(memory):
    confirmed = [None, LARK_AND_ANA]
    answer = partial(chat_turn, memory=memory,
                     provider=FakeProvider([REPLY]),
                     names=lambda: confirmed.pop(0), new_session=Sessions(),
                     clock=Clock())
    with pytest.raises(NoNames):
        answer("Good morning.", "m-1")
    assert answer("Good morning.", "m-1") == REPLY


# The clock.


def test_each_message_takes_its_time_from_the_clock_when_it_is_recorded(
        memory):
    clock = Clock()

    class Timed(FakeProvider):
        def submit(self, submission, on_text=None):
            assert clock.calls == 1
            return super().submit(submission, on_text)

    turn(memory, Timed([REPLY]), clock=clock)("Good morning.", "m-1")
    assert [message.time for message in memory.messages] == \
        [AT, AT + timedelta(minutes=1)]
    assert clock.calls == 2


# The conversation ID.


def test_the_users_message_carries_its_id_and_the_reply_none(memory):
    turn(memory, FakeProvider([REPLY]))("Good morning.", "m-1")
    assert [message.conversation_id for message in memory.messages] == \
        ["m-1", None]


def test_a_message_sent_twice_is_recorded_once_and_submitted_once(memory):
    provider = FakeProvider([REPLY, REPLY])
    answer = turn(memory, provider)
    answer("Good morning.", "m-1")
    with pytest.raises(AlreadySent) as sent:
        answer("Good morning.", "m-1")
    assert sent.value.session == "new-1"
    assert len(provider.submissions) == 1
    assert [message.text for message in memory.messages] == \
        ["Good morning.", REPLY.text]


@pytest.mark.parametrize("failure", [
    Unavailable("the provider is not signed in"),
    CallFailed("Claude Code's call failed: error_max_turns")],
    ids=["unavailable", "call failed"])
def test_a_message_sent_again_after_a_failure_is_submitted_again_not_recorded(
        memory, failure):
    provider = FakeProvider([failure, REPLY])
    answer = turn(memory, provider)
    with pytest.raises(type(failure)):
        answer("Good morning.", "m-1")
    assert answer("Good morning.", "m-1") == REPLY
    assert provider.submissions == [
        Submission("new-1", JOINED, "Good morning.")] * 2
    assert [(message.session, message.sender, message.conversation_id)
            for message in memory.messages] == \
        [("new-1", "user", "m-1"), ("new-1", "agent", None)]


def test_a_message_answered_after_a_resend_is_not_sent_again(memory):
    provider = FakeProvider([Unavailable("the provider is not signed in"),
                             REPLY, REPLY])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Good morning.", "m-1")
    answer("Good morning.", "m-1")
    with pytest.raises(AlreadySent):
        answer("Good morning.", "m-1")
    assert len(provider.submissions) == 2


def test_a_failed_message_with_a_later_one_after_it_is_not_sent_again(
        memory):
    provider = FakeProvider([Unavailable("the provider is not signed in"),
                             REPLY, REPLY])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Good morning.", "m-1")
    answer("Book the train.", "m-2")
    with pytest.raises(AlreadySent):
        answer("Good morning.", "m-1")
    assert [submission.text for submission in provider.submissions] == \
        ["Good morning.", "Book the train."]


def test_a_failed_message_whose_session_was_wrapped_up_is_not_sent_again(
        memory):
    provider = FakeProvider([Unavailable("the provider is not signed in"),
                             REPLY])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Good morning.", "m-1")
    memory.begin_consolidation("new-1")
    with pytest.raises(AlreadySent) as sent:
        answer("Good morning.", "m-1")
    assert sent.value.session == "new-1"
    assert len(provider.submissions) == 1
    assert len(memory.messages) == 1


def test_a_failed_message_sent_again_with_another_text_is_taken(memory):
    provider = FakeProvider([Unavailable("the provider is not signed in"),
                             REPLY])
    answer = turn(memory, provider)
    with pytest.raises(Unavailable):
        answer("Good morning.", "m-1")
    with pytest.raises(ConversationIdTaken):
        answer("Good evening.", "m-1")
    assert len(provider.submissions) == 1


def test_a_message_sent_twice_across_a_wrap_up_is_not_sent_again(memory):
    answer = turn(memory, FakeProvider([REPLY, REPLY]))
    answer("Good morning.", "m-1")
    memory.begin_consolidation("new-1")
    with pytest.raises(AlreadySent) as sent:
        answer("Good morning.", "m-1")
    assert sent.value.session == "new-1"


def test_an_id_another_message_holds_is_raised_and_nothing_submitted(memory):
    provider = FakeProvider([REPLY, REPLY])
    answer = turn(memory, provider)
    answer("Good morning.", "m-1")
    with pytest.raises(ConversationIdTaken):
        answer("Book the train.", "m-1")
    assert len(provider.submissions) == 1


# The stream.


def test_the_reply_streams_and_comes_back_whole_with_the_context_bar(memory):
    pieces = []
    reply = turn(memory, FakeProvider([REPLY]))("Good morning.", "m-1",
                                                on_text=pieces.append)
    assert len(pieces) > 1 and "".join(pieces) == REPLY.text
    assert (reply.context_tokens, reply.context_window) == (21588, 1000000)


def test_with_no_on_text_nothing_streams(memory):
    assert turn(memory, FakeProvider([REPLY]))("Good morning.", "m-1") == \
        REPLY


# Failures.


class StreamsThenFails(FakeProvider):
    def __init__(self, error):
        super().__init__()
        self.error = error

    def submit(self, submission, on_text=None):
        self.submissions.append(submission)
        on_text("The 08:12 ")
        raise self.error


@pytest.mark.parametrize("error", [
    Unavailable("the provider is not signed in"),
    CallFailed("Claude Code's call failed: error_max_turns", {"x": 1})],
    ids=["unavailable", "call failed"])
def test_when_the_provider_fails_its_error_is_raised_as_it_is(memory, error):
    pieces = []
    with pytest.raises(type(error)) as raised:
        turn(memory, StreamsThenFails(error))("Good morning.", "m-1",
                                              on_text=pieces.append)
    assert raised.value is error
    assert pieces == ["The 08:12 "]
    assert memory.messages == [said("new-1", "Good morning.",
                                    conversation_id="m-1")]


def test_a_memory_that_cannot_be_used_is_raised(memory):
    memory.close()
    provider = FakeProvider([REPLY])
    with pytest.raises(MemoryUnavailable):
        turn(memory, provider)("Good morning.", "m-1")
    assert provider.submissions == []


class FailsTheReply(FakeMemory):
    def record_message(self, message):
        if message.sender == "agent":
            raise MemoryUnavailable("the memory's database failed")
        return super().record_message(message)


def test_a_reply_the_memory_cannot_record_is_raised():
    memory = FailsTheReply()
    with pytest.raises(MemoryUnavailable):
        turn(memory, FakeProvider([REPLY]))("Good morning.", "m-1")
    assert [message.sender for message in memory.messages] == ["user"]


def test_a_reply_with_no_text_is_given_back_and_not_recorded(memory):
    empty = Reply("", 21000, 1000000)
    assert turn(memory, FakeProvider([empty]))("Good morning.", "m-1") == \
        empty
    assert [message.sender for message in memory.messages] == ["user"]


# A message refused for its form.


@pytest.mark.parametrize("text, conversation_id, kind", [
    ("", "m-1", "message_refused"), (" \n\t", "m-1", "message_refused"),
    (5, "m-1", "message_refused"),
    ("Good \ud800morning.", "m-1", "invalid_character"),
    ("Good morning.", "", "message_refused"),
    ("Good morning.", "m" * 201, "message_refused"),
    ("Good morning.", "m-\x001", "message_refused"),
    ("Good morning.", "m-\udc00", "invalid_character"),
    ("Good morning.", None, "message_refused")],
    ids=["empty", "white space", "not a string", "half a pair", "no id",
         "a long id", "nul", "half a pair in the id", "an id not a string"])
def test_a_message_refused_for_its_form_calls_no_port(memory, text,
                                                      conversation_id, kind):
    log = []
    provider = FakeProvider([REPLY])
    with pytest.raises(MessageRefused) as refused:
        turn(Logged(memory, "memory", log),
             Logged(provider, "provider", log))(text, conversation_id)
    assert log == []
    assert refused.value.kind == kind
    if isinstance(text, str) and text.strip():
        assert text not in str(refused.value)


def test_an_id_of_200_characters_is_taken(memory):
    assert turn(memory, FakeProvider([REPLY]))("Good morning.",
                                               "m" * 200) == REPLY
