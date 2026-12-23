"""The Memory port's contract: one body of tests, run twice, against the
fake memory and against the adapter for Mind Palace over a real memory, in
a temporary directory, with a key made for the test. It exercises every
operation of the port. It calls no model: an answer to one of the memory's
tasks is written here.

Where the two are arranged differently, a Subject says how: an entity
besides the parties is made in the fake by naming it, and in Mind Palace by
the wrap-up of a session that names it; and the agent's profile is given to
the fake, and written in Mind Palace by the wrap-up of a session in which
the user says what it holds, and emptied by one in which the user takes it
back."""

import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeMemory, FakeSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import (
    Attachment,
    AttachmentRefused,
    ContextPart,
    ConversationIdTaken,
    Memory,
    MemoryUnavailable,
    Message,
    NameTaken,
    Parties,
    Row,
    Search,
    SearchRefused,
    SessionClosed,
    SessionContext,
    Task,
    TaskNotRunning,
)
from theophilus.ports.secret_store import MemoryKey

AT = datetime(2026, 12, 10, 9, 30, tzinfo=timezone(timedelta(hours=8)))

LARK_AND_ANA = Parties("Lark", "Ana Lima")

# The answer to a wrap-up's first task that finds nothing: no episode and
# no new entity.
NOTHING_FOUND = json.dumps({"new_entities": [], "episodes": []})

SEARCH_KEYS = {"entity", "date", "words", "of", "before"}

# What the user says of the agent, and the profile the memory then keeps of
# it; and what the user says that takes it back.
OF_THE_AGENT = "Lark keeps Ana Lima's diary."
TAKEN_BACK = "Ana Lima keeps her own diary."
AGENT_PROFILE = (f"## Facts\n\n- {OF_THE_AGENT}\n\n"
                 "## State\n\nNothing recorded.\n\n"
                 "## Essence\n\nNothing recorded.")


@dataclass
class Subject:
    """The memory under test; how to make an entity besides the parties
    hold a name, and how to have it keep AGENT_PROFILE of the agent, each
    once the parties are named; and how to leave nothing standing in that
    profile."""
    memory: Memory
    hold: Callable[[str], None]
    describe: Callable[[], None]
    empty: Callable[[], None]


def faked() -> Subject:
    memory = FakeMemory()
    return Subject(memory, memory.entities.append,
                   lambda: setattr(memory, "profile", AGENT_PROFILE),
                   lambda: setattr(memory, "profile", ""))


def only(task, rows, field):
    """The one ID a task's schema takes in a field of its rows."""
    place = task.schema["properties"][rows]["items"]["properties"][field]
    [id] = place.get("items", place)["enum"]
    return id


def taken_in(memory, sentence, answers):
    """Has Mind Palace take in a session in which the user says sentence,
    each of whose tasks is answered by its kind."""
    memory.record_message(said(sentence, sentence))
    memory.begin_consolidation(sentence)
    while (task := memory.next_task()) is not None:
        assert memory.complete_task(task.id,
                                    json.dumps(answers[task.kind](task)))


def describe_the_agent(memory: Memory) -> None:
    """Has Mind Palace keep AGENT_PROFILE of the agent, entity 1, by one
    episode, the event it makes, and the profile the event changes."""
    taken_in(memory, OF_THE_AGENT, {
        "extract": lambda task: {"new_entities": [], "episodes": [{
            "sentence": OF_THE_AGENT, "kind": "happening", "entities": [1],
            "message": only(task, "episodes", "message"), "when": None}]},
        "decide": lambda task: {"events": [{
            "text": OF_THE_AGENT, "entities": [1], "pairs": [],
            "episodes": [only(task, "events", "episodes")]}]},
        "update": lambda task: {
            "facts": [OF_THE_AGENT], "state": [], "essence": [],
            "index_line": "The assistant."}})


def empty_the_agent(memory: Memory) -> None:
    """Has Mind Palace leave nothing standing in the profile
    describe_the_agent wrote: a correction of the user's, entity 2,
    replaces the one episode and the one event it rests on."""
    taken_in(memory, TAKEN_BACK, {
        "extract": lambda task: {"new_entities": [], "episodes": [{
            "sentence": TAKEN_BACK, "kind": "correction", "entities": [2],
            "message": only(task, "episodes", "message"), "when": None}]},
        "select": lambda task: {"answer": task.schema["properties"][
            "answer"]["anyOf"][0]["enum"][0]},
        "decide": lambda task: {"events": [{
            "text": TAKEN_BACK, "entities": [2], "pairs": [], "replaces": 1,
            "episodes": [only(task, "events", "episodes")]}]},
        "update": lambda task: {
            "facts": [] if OF_THE_AGENT in task.prompt.rsplit(
                "<profile>", 1)[1].split("</profile>")[0] else [TAKEN_BACK],
            "state": [], "essence": [], "index_line": "A party."}})


def mind_palace(directory) -> Subject:
    key = MemoryKey(secrets.token_hex(32))
    memory = MindPalaceMemory(directory, FakeSecretStore(key))

    def hold(name):
        # The wrap-up of a session that names it, whose first task's
        # answer writes the entity and the one episode that names it.
        session = f"about {name}"
        memory.record_message(Message(session, AT, "user",
                                      f"{name} is coming to stay."))
        memory.begin_consolidation(session)
        task = memory.next_task()
        episode = task.schema["properties"]["episodes"]["items"]
        [message] = episode["properties"]["message"]["enum"]
        assert memory.complete_task(task.id, json.dumps({
            "new_entities": [{"name": name, "aliases": [],
                              "index_line": f"{name}, a friend of the user"}],
            "episodes": [{"sentence": f"{name} is coming to stay.",
                          "kind": "happening", "entities": [name],
                          "message": message, "when": None}]}))

    return Subject(memory, hold, partial(describe_the_agent, memory),
                   partial(empty_the_agent, memory))


@pytest.fixture(params=["fake", "mind palace"])
def subject(request, tmp_path):
    made = faked() if request.param == "fake" else \
        mind_palace(tmp_path / "memory")
    yield made
    made.memory.close()


@pytest.fixture
def memory(subject):
    return subject.memory


def said(session, text, sender="user", time=AT):
    return Message(session, time, sender, text)


def wrapped_up(memory) -> Task:
    """The task a wrap-up leaves, taken: the parties named, a session of
    two messages recorded and wrapped up."""
    memory.set_parties(LARK_AND_ANA)
    memory.record_message(said("s-1", "Book the train to Florence."))
    memory.record_message(said("s-1", "The 08:12 from Pisa is booked.",
                               "agent"))
    memory.begin_consolidation("s-1")
    return memory.next_task()


# Messages.


def test_a_message_recorded_is_read_back(memory):
    first = said("s-1", "Good morning.")
    reply = said("s-1", "Good morning, Ana.", "agent",
                 AT + timedelta(seconds=5))
    memory.record_message(first)
    memory.record_message(reply)
    assert memory.read_messages() == (reply, first)
    assert memory.read_messages(limit=1) == (reply,)
    assert memory.read_messages(limit=1000) == (reply, first)


def test_messages_are_read_newest_first_by_the_time_each_was_sent(memory):
    later = said("s-1", "Book the train.", time=AT + timedelta(minutes=1))
    # The same instant as AT, at another offset.
    earlier = said("s-1", "Good morning.",
                   time=datetime(2026, 12, 10, 1, 30, tzinfo=timezone.utc))
    again = said("s-1", "Good morning, again.")
    memory.record_message(later)
    memory.record_message(earlier)
    memory.record_message(again)
    assert memory.read_messages() == (later, again, earlier)


def test_a_time_is_kept_to_the_millisecond_at_its_own_offset(memory):
    sent = AT.replace(microsecond=123456)
    memory.record_message(said("s-1", "Good morning.", time=sent))
    [kept] = memory.read_messages()
    assert kept.time == AT.replace(microsecond=123000)
    assert kept.time.utcoffset() == timedelta(hours=8)


def test_each_message_carries_its_session(memory):
    memory.record_message(said("s-1", "Good morning."))
    memory.record_message(said("s-2", "Book the train.",
                               time=AT + timedelta(days=1)))
    assert [message.session for message in memory.read_messages()] == \
        ["s-2", "s-1"]


@pytest.mark.parametrize("limit, error", [
    (0, ValueError), (1001, ValueError), (True, TypeError),
    ("10", TypeError)])
def test_a_read_limit_the_memory_refuses(memory, limit, error):
    with pytest.raises(error):
        memory.read_messages(limit=limit)


@pytest.mark.parametrize("message, error", [
    (said("", "Good morning."), ValueError),
    (said("s" * 201, "Good morning."), ValueError),
    (said("s-\x001", "Good morning."), ValueError),
    (said(1, "Good morning."), TypeError),
    (said("s-1", "   \n"), ValueError),
    (said("s-1", 5), TypeError),
    (said("s-1", "Good \ud800morning."), ValueError),
    (said("s-1", "Good morning.", "system"), ValueError),
    (said("s-1", "Good morning.", time=datetime(2026, 12, 10, 9, 30)),
     ValueError),
    (said("s-1", "Good morning.", time="2026-12-10T09:30+08:00"), TypeError),
    (said("s-1", "Good morning.",
          time=AT.replace(tzinfo=timezone(timedelta(seconds=30)))),
     ValueError),
], ids=lambda value: None if isinstance(value, Message) else value.__name__)
def test_a_message_the_memory_refuses(memory, message, error):
    with pytest.raises(error):
        memory.record_message(message)
    assert memory.read_messages() == ()


# Attachments.


def picture(id, time=AT, **changes):
    """A picture the user sent."""
    return replace(Attachment(id, "sent", f"uploads/2026-12-10/{id}.jpg",
                              "Quay at dusk.jpg", "image/jpeg", 48_213, time,
                              width=1600, height=1200), **changes)


def document(id, turn="c-1", path=None, time=AT):
    """A document the agent presented in a turn."""
    return Attachment(id, "presented", path or f"outputs/{id}.md",
                      f"{id}.md", "text/markdown", 912, time, turn=turn)


def asked(text="Look at these.", *attachments, conversation_id="c-1",
          session="s-1"):
    return Message(session, AT, "user", text, conversation_id,
                   attachments=attachments)


def test_an_attachment_recorded_is_read_back_by_its_id(memory):
    sent = picture("f-1", time=AT.replace(microsecond=123456))
    held = memory.record_attachment(sent)
    assert held == replace(sent, time=AT.replace(microsecond=123000))
    assert held.time.utcoffset() == timedelta(hours=8)
    assert memory.attachment("f-1") == held
    assert memory.attachment("f-2") is None
    assert memory.record_attachment(document("p-1")) == document("p-1")


def test_a_message_carries_its_attachments_in_their_order(memory):
    for id in ("f-a", "f-b", "f-c"):
        memory.record_attachment(picture(id))
    message = asked("Look at these.", picture("f-c"), picture("f-a"))
    recorded = memory.record_message(message)
    assert (recorded.created, recorded.message) == (True, message)
    bare = said("s-1", "And nothing else.", time=AT + timedelta(minutes=1))
    memory.record_message(bare)
    assert memory.read_messages() == (bare, message)
    assert memory.unattached_attachments(AT + timedelta(days=1)) == (
        picture("f-b"),)


@pytest.mark.parametrize("text", ["", "  \n"], ids=["empty", "white-space"])
def test_a_message_with_no_words_carries_attachments_and_the_empty_text(
        memory, text):
    memory.record_attachment(picture("f-1"))
    recorded = memory.record_message(asked(text, picture("f-1")))
    assert recorded.message == asked("", picture("f-1"))
    assert memory.read_messages() == (asked("", picture("f-1")),)


def test_a_message_sent_again_carries_the_same_attachments_in_order(memory):
    for id in ("f-1", "f-2", "f-3"):
        memory.record_attachment(picture(id))
    first = memory.record_message(asked(" ", picture("f-1"), picture("f-2")))
    again = memory.record_message(asked("", picture("f-1"), picture("f-2"),
                                        session="s-2"))
    assert (again.created, again.message) == (False, first.message)
    for attachments in ((picture("f-2"), picture("f-1")), (picture("f-1"),),
                        (picture("f-1"), picture("f-2"), picture("f-3"))):
        with pytest.raises(ConversationIdTaken):
            memory.record_message(asked(" ", *attachments))
    assert memory.read_messages() == (first.message,)


def test_an_attachment_a_message_cannot_name_is_refused(memory):
    for attachment in (picture("f-1"), picture("f-2"), document("p-1")):
        memory.record_attachment(attachment)
    held = memory.record_message(asked("Look.", picture("f-1"))).message
    for message in (
            asked("Again.", picture("f-1"), conversation_id="c-2"),
            asked("A ghost.", picture("f-ghost"), conversation_id="c-3"),
            asked("Theirs.", document("p-1"), conversation_id="c-4"),
            Message("s-1", AT, "agent", "Mine.",
                    attachments=(picture("f-2"),))):
        with pytest.raises(AttachmentRefused):
            memory.record_message(message)
    assert memory.read_messages() == (held,)
    assert memory.unattached_attachments(AT + timedelta(days=1)) == (
        picture("f-2"), document("p-1"))


@pytest.mark.parametrize("attachments", [
    (picture("f-1"), picture("f-1")), (picture(""),),
    (picture("f" * 201),)], ids=["twice", "empty-id", "long-id"])
def test_attachments_a_message_carries_in_a_form_refused(memory,
                                                         attachments):
    memory.record_attachment(picture("f-1"))
    with pytest.raises(ValueError):
        memory.record_message(asked("Look.", *attachments))
    assert memory.read_messages() == ()


def test_the_reply_carries_what_was_presented_in_its_turn(memory):
    memory.record_message(asked("Draw it for me."))
    chart = memory.record_attachment(document("p-chart",
                                              path="outputs/chart.png"))
    # The same path presented again in the turn is the same attachment.
    assert memory.record_attachment(document(
        "p-again", path="outputs/chart.png")) == chart
    assert memory.attachment("p-again") is None
    memory.record_attachment(document("p-notes"))
    memory.record_attachment(document("p-other", turn="c-2"))
    presented = memory.turn_attachments("c-1")
    assert presented == (chart, document("p-notes"))
    reply = memory.record_message(Message("s-1", AT, "agent", "",
                                          attachments=presented))
    assert (reply.message.text, reply.message.attachments) == (
        "", presented)
    assert memory.turn_attachments("c-1") == ()
    assert memory.turn_attachments("c-2") == (document("p-other",
                                                       turn="c-2"),)


def test_the_unattached_older_than_a_time_are_listed_and_forgotten(memory):
    memory.record_attachment(picture("f-new"))
    memory.record_attachment(picture("f-old", time=AT - timedelta(days=2)))
    memory.record_attachment(document("p-old", time=AT - timedelta(days=1)))
    memory.record_attachment(picture("f-named", time=AT - timedelta(days=3)))
    memory.record_message(asked("Look.", picture("f-named", time=AT)))
    older = AT - timedelta(hours=1)
    assert [each.id for each in memory.unattached_attachments(older)] == [
        "f-old", "p-old"]
    assert memory.forget_attachment("f-old") is True
    assert memory.forget_attachment("f-old") is False
    assert memory.forget_attachment("f-named") is False
    assert memory.forget_attachment("f-ghost") is False
    assert memory.attachment("f-old") is None
    assert [each.id for each in memory.unattached_attachments(older)] == [
        "p-old"]
    assert memory.read_messages()[0].attachments[0].id == "f-named"


def test_an_id_another_attachment_holds_is_refused(memory):
    memory.record_attachment(picture("f-1"))
    with pytest.raises(AttachmentRefused):
        memory.record_attachment(document("f-1"))
    assert memory.attachment("f-1") == picture("f-1")


@pytest.mark.parametrize("attachment, error", [
    (picture(""), ValueError), (picture(5), TypeError),
    (picture("f-1", direction="received"), ValueError),
    (picture("f-1", turn="c-1"), ValueError),
    (picture("f-1", direction="presented"), ValueError),
    (picture("f-1", path=""), ValueError),
    (picture("f-1", path="uploads/\x00.jpg"), ValueError),
    (picture("f-1", name="quay/dusk.jpg"), ValueError),
    (picture("f-1", name="quay\\dusk.jpg"), ValueError),
    (picture("f-1", name="quay\ndusk.jpg"), ValueError),
    (picture("f-1", name="N" * 256), ValueError),
    (picture("f-1", name=""), ValueError),
    (picture("f-1", media_type=""), ValueError),
    (picture("f-1", bytes=-1), ValueError),
    (picture("f-1", bytes="10"), TypeError),
    (picture("f-1", height=None), ValueError),
    (picture("f-1", width=0), ValueError),
    (picture("f-1", time=datetime(2026, 12, 10, 9, 30)), ValueError),
    (picture("f-1", time="2026-12-10T09:30+08:00"), TypeError),
], ids=["empty-id", "id-not-a-string", "direction", "sent-with-a-turn",
        "presented-with-no-turn", "empty-path", "nul-in-path", "slash",
        "backslash", "line-break", "long-name", "empty-name",
        "empty-media-type", "negative-size", "size-not-an-int",
        "width-alone", "no-width", "time-with-no-offset",
        "time-not-a-datetime"])
def test_an_attachment_the_memory_refuses(memory, attachment, error):
    with pytest.raises(error):
        memory.record_attachment(attachment)
    assert memory.unattached_attachments(AT + timedelta(days=1)) == ()


# Wrap-up.


def test_a_wrapped_up_session_takes_no_more_messages(memory):
    memory.record_message(said("s-1", "Good morning."))
    memory.begin_consolidation("s-1")
    with pytest.raises(SessionClosed):
        memory.record_message(said("s-1", "One more thing."))
    memory.record_message(said("s-2", "One more thing."))
    assert [(message.session, message.text)
            for message in memory.read_messages()] == \
        [("s-2", "One more thing."), ("s-1", "Good morning.")]


def test_a_session_with_no_message_stays_open_at_its_wrap_up(memory):
    memory.set_parties(LARK_AND_ANA)
    memory.begin_consolidation("s-1")
    assert memory.next_task() is None
    memory.record_message(said("s-1", "Good morning."))
    assert memory.read_messages()[0].session == "s-1"


# The open session.


def test_the_open_session_is_the_newest_messages_until_its_wrap_up(memory):
    assert memory.open_session() is None
    memory.record_message(said("s-1", "Good morning."))
    assert memory.open_session() == "s-1"
    memory.record_message(said("s-2", "Book the train.",
                               time=AT + timedelta(minutes=1)))
    assert memory.open_session() == "s-2"
    memory.begin_consolidation("s-2")
    assert memory.open_session() is None
    # A wrap-up asked for on a session with no message changes nothing.
    memory.begin_consolidation("s-3")
    assert memory.open_session() is None
    memory.record_message(said("s-3", "Hello again.",
                               time=AT + timedelta(minutes=2)))
    assert memory.open_session() == "s-3"
    memory.begin_consolidation("s-4")
    assert memory.open_session() == "s-3"


def test_a_wrap_up_queues_one_task_that_holds_the_sessions_messages(memory):
    memory.set_parties(LARK_AND_ANA)
    memory.record_message(said("s-1", "Book the train to Florence."))
    memory.record_message(said("s-1", "The 08:12 from Pisa is booked.",
                               "agent"))
    memory.begin_consolidation("s-1")
    memory.begin_consolidation("s-1")
    task = memory.next_task()
    assert isinstance(task, Task)
    assert task.attempt == 1
    assert "Book the train to Florence." in task.prompt
    assert "The 08:12 from Pisa is booked." in task.prompt
    assert task.schema["type"] == "object"
    assert json.loads(json.dumps(task.schema)) == task.schema
    # One task runs at a time.
    assert memory.next_task() is None
    assert memory.complete_task(task.id, NOTHING_FOUND,
                                {"output_tokens": 12}) is True
    # Requested twice, it queued one task, and nothing follows an answer
    # that found nothing.
    assert memory.next_task() is None


def test_a_wrap_up_before_the_parties_are_named_fails_its_task(memory):
    memory.record_message(said("s-1", "Good morning."))
    memory.begin_consolidation("s-1")
    assert memory.next_task() is None
    memory.set_parties(LARK_AND_ANA)
    assert memory.next_task() is None


@pytest.mark.parametrize("session, error", [
    ("", ValueError), ("s" * 201, ValueError), (None, TypeError)])
def test_a_session_the_memory_refuses_to_wrap_up_or_build(memory, session,
                                                          error):
    with pytest.raises(error):
        memory.begin_consolidation(session)
    with pytest.raises(error):
        memory.build_context(session)


# The task queue.


def test_a_released_task_counts_no_attempt_and_a_failed_one_does(memory):
    task = wrapped_up(memory)
    memory.release_task(task.id, "the provider is not signed in")
    again = memory.next_task()
    assert (again.id, again.attempt, again.prompt, again.schema) == \
        (task.id, 1, task.prompt, task.schema)
    # A failed call with the usage the provider gave, and one without.
    memory.fail_task(again.id, "the call timed out", {"output_tokens": 3})
    second = memory.next_task()
    assert (second.id, second.attempt) == (task.id, 2)
    memory.fail_task(second.id, "the call timed out")
    # Failed at its second attempt, it waits.
    assert memory.next_task() is None


def test_a_task_left_running_is_recovered(memory):
    task = wrapped_up(memory)
    assert memory.recover_tasks() == 1
    assert memory.recover_tasks() == 0
    again = memory.next_task()
    assert (again.id, again.attempt) == (task.id, 1)


def test_a_refused_answer_counts_an_attempt(memory):
    task = wrapped_up(memory)
    assert memory.complete_task(task.id, "Here are the episodes.",
                                {"output_tokens": 7}) is False
    second = memory.next_task()
    assert (second.id, second.attempt) == (task.id, 2)
    assert memory.complete_task(second.id, "Still no JSON.") is False
    assert memory.next_task() is None


def test_a_fenced_answer_is_taken(memory):
    task = wrapped_up(memory)
    assert memory.complete_task(task.id,
                                f"```json\n{NOTHING_FOUND}\n```") is True


def test_a_task_not_running_is_refused(memory):
    task = wrapped_up(memory)
    memory.release_task(task.id, "the provider is not signed in")
    with pytest.raises(TaskNotRunning):
        memory.complete_task(task.id, NOTHING_FOUND)
    with pytest.raises(TaskNotRunning):
        memory.fail_task(task.id, "the call timed out")
    with pytest.raises(TaskNotRunning):
        memory.release_task(task.id, "the provider is not signed in")
    # A task that does not exist.
    with pytest.raises(TaskNotRunning):
        memory.complete_task(task.id + 100, NOTHING_FOUND)
    with pytest.raises(TaskNotRunning):
        memory.fail_task(task.id + 100, "the call timed out")
    with pytest.raises(TaskNotRunning):
        memory.release_task(task.id + 100, "the provider is not signed in")
    memory.next_task()
    assert memory.complete_task(task.id, NOTHING_FOUND) is True
    with pytest.raises(TaskNotRunning):
        memory.fail_task(task.id, "the call timed out")


@pytest.mark.parametrize("call, error", [
    (lambda memory, task: memory.complete_task(task, 5), TypeError),
    (lambda memory, task: memory.complete_task(str(task), "{}"), TypeError),
    (lambda memory, task: memory.complete_task(task, "{}", "12 tokens"),
     TypeError),
    (lambda memory, task: memory.complete_task(
        task, "{}", {"output_tokens": float("nan")}), ValueError),
    (lambda memory, task: memory.fail_task(task, None), TypeError),
    (lambda memory, task: memory.fail_task(task, "timed out", "3 tokens"),
     TypeError),
    (lambda memory, task: memory.fail_task(
        task, "timed out", {"output_tokens": float("inf")}), ValueError),
    (lambda memory, task: memory.release_task(task, 404), TypeError),
    # The wrap-up's task is task 1, and True is no task's ID.
    (lambda memory, task: memory.complete_task(True, NOTHING_FOUND),
     TypeError),
    (lambda memory, task: memory.fail_task(True, "timed out"), TypeError),
    (lambda memory, task: memory.release_task(True, "released"), TypeError),
], ids=["text", "task", "usage", "nan", "fail", "fail usage", "fail inf",
        "release", "complete true", "fail true", "release true"])
def test_a_task_argument_the_memory_refuses(memory, call, error):
    task = wrapped_up(memory)
    with pytest.raises(error):
        call(memory, task.id)
    # Refused before anything was written: the task is still running.
    assert memory.complete_task(task.id, NOTHING_FOUND) is True


# The parties.


def test_the_parties_are_named_renamed_and_may_exchange_names(memory):
    memory.set_parties(LARK_AND_ANA)
    memory.set_parties(LARK_AND_ANA)
    memory.set_parties(Parties("Orrin", "Ana Lima"))
    memory.set_parties(Parties("Ana Lima", "Orrin"))
    memory.set_parties(Parties("Lark", "Orrin"))


def test_a_name_another_entity_holds_is_refused(subject):
    memory = subject.memory
    memory.set_parties(LARK_AND_ANA)
    subject.hold("Nina Moreau")
    with pytest.raises(NameTaken):
        memory.set_parties(Parties("Nina Moreau", "Ana Lima"))
    with pytest.raises(NameTaken):
        memory.set_parties(Parties("Lark", "nina  MOREAU"))
    memory.set_parties(Parties("Orrin", "Ana Lima"))


@pytest.mark.parametrize("parties, error", [
    (Parties("Lark", " lark "), ValueError),
    (Parties("Lark\nOrrin", "Ana Lima"), ValueError),
    (Parties("Lark", "Ana Lima"), ValueError),
    (Parties("   ", "Ana Lima"), ValueError),
    (Parties("Lark", "​⠀"), ValueError),
    (Parties("L" * 201, "Ana Lima"), ValueError),
    (Parties("La\x00rk", "Ana Lima"), ValueError),
    (Parties("Lark", "Ana \udc00Lima"), ValueError),
    (Parties(None, "Ana Lima"), TypeError),
], ids=lambda value: None if isinstance(value, Parties) else value.__name__)
def test_names_the_memory_refuses(memory, parties, error):
    with pytest.raises(error):
        memory.set_parties(parties)


# The session context.


def test_a_sessions_context_is_kept_from_its_first_call(memory):
    memory.set_parties(LARK_AND_ANA)
    memory.record_message(said("s-0", "Good morning."))
    first = memory.build_context("s-1")
    assert isinstance(first, SessionContext)
    assert all(isinstance(part, ContextPart) for part in first.parts)
    groups = [part.group for part in first.parts]
    assert groups == sorted(groups, key=("stable", "changing").index)
    memory.record_message(said("s-0", "Book the train."))
    memory.set_parties(Parties("Orrin", "Ana Lima"))
    assert memory.build_context("s-1") == first


# The search tool and retrieval.


def test_the_search_tool_takes_retrieves_keys_and_before(memory):
    tool = memory.search_tool()
    assert tool.description.strip()
    assert tool.schema["type"] == "object"
    assert set(tool.schema["properties"]) == SEARCH_KEYS
    assert tool.schema["additionalProperties"] is False
    tool.schema["properties"].clear()
    assert set(memory.search_tool().schema["properties"]) == SEARCH_KEYS


@pytest.mark.parametrize("search", [
    Search(entity="Lark"), Search(entity="Nobody Known"),
    Search(date="2026-12-10"), Search(date="2026-12"), Search(date="2026"),
    Search(words="Florence train"), Search(of="day:20261210"),
    Search(of="week:20261207"), Search(of="month:202612"),
    Search(of="year:2026")])
def test_a_search_by_one_key_gives_rows(memory, search):
    memory.set_parties(LARK_AND_ANA)
    rows = memory.retrieve(search)
    assert isinstance(rows, tuple)
    assert all(isinstance(row, Row) for row in rows)


@pytest.mark.parametrize("search", [
    Search(), Search(entity="Lark", words="Florence"),
    Search(before="event:1"), Search(words="Florence", before="event:1"),
    Search(words="Florence", before="more:12"), Search(entity="   "),
    Search(entity=5), Search(date="2026-13-01"),
    Search(date="10 December 2026"), Search(words="!?"),
    Search(words="Florence " * 112), Search(of="Lark"),
    Search(of="event:999"), Search(of="planet:3"), Search(of="more:3"),
    Search(of="week:20261210"), Search(of="day:2026121"),
    Search(entity="Lark", before="event:999")])
def test_a_search_the_memory_refuses(memory, search):
    memory.set_parties(LARK_AND_ANA)
    with pytest.raises(SearchRefused) as refused:
        memory.retrieve(search)
    assert str(refused.value).strip()


# Rollups, and closing.


@pytest.mark.parametrize("kind", ["day", "week", "month", "year"])
def test_a_rollup_requested_with_nothing_due_queues_nothing(memory, kind):
    memory.record_message(said("s-1", "Good morning."))
    assert memory.request_rollup(kind) == 0
    assert memory.request_rollup(kind) == 0


@pytest.mark.parametrize("kind, error", [
    ("fortnight", ValueError), (7, TypeError)])
def test_a_rollup_kind_the_memory_refuses(memory, kind, error):
    with pytest.raises(error):
        memory.request_rollup(kind)


def test_closing_twice_does_nothing(memory):
    memory.read_messages()
    memory.close()
    memory.close()


# The agent's own profile.


def test_the_agent_has_no_profile_before_the_parties_are_named(memory):
    assert memory.agent_profile() is None


def test_the_agent_has_no_profile_until_the_memory_has_written_one(memory):
    task = wrapped_up(memory)
    assert memory.agent_profile() is None
    assert memory.complete_task(task.id, NOTHING_FOUND)
    assert memory.consolidation_state("s-1") == "done"
    assert memory.agent_profile() is None


def test_the_agents_profile_is_read_as_it_is_kept(subject):
    subject.memory.set_parties(LARK_AND_ANA)
    subject.describe()
    assert subject.memory.agent_profile() == AGENT_PROFILE
    assert subject.memory.agent_profile() == AGENT_PROFILE


def test_the_agent_has_no_profile_once_nothing_in_it_stands(subject):
    subject.memory.set_parties(LARK_AND_ANA)
    subject.describe()
    assert subject.memory.agent_profile() is not None
    subject.empty()
    assert subject.memory.agent_profile() is None


# Every operation but close, with arguments it would otherwise take.
EVERY_OPERATION = {
    "set_parties": lambda memory: memory.set_parties(LARK_AND_ANA),
    "build_context": lambda memory: memory.build_context("s-1"),
    "agent_profile": lambda memory: memory.agent_profile(),
    "record_message": lambda memory: memory.record_message(
        said("s-2", "Good morning.")),
    "read_messages": lambda memory: memory.read_messages(),
    "record_attachment": lambda memory: memory.record_attachment(
        picture("f-9")),
    "attachment": lambda memory: memory.attachment("f-1"),
    "turn_attachments": lambda memory: memory.turn_attachments("c-1"),
    "unattached_attachments": lambda memory: memory.unattached_attachments(
        AT),
    "forget_attachment": lambda memory: memory.forget_attachment("f-1"),
    "open_session": lambda memory: memory.open_session(),
    "search_tool": lambda memory: memory.search_tool(),
    "retrieve": lambda memory: memory.retrieve(Search(words="Florence")),
    "begin_consolidation": lambda memory: memory.begin_consolidation("s-1"),
    "request_rollup": lambda memory: memory.request_rollup("day"),
    "day_start_hour": lambda memory: memory.day_start_hour(),
    "recover_tasks": lambda memory: memory.recover_tasks(),
    "next_task": lambda memory: memory.next_task(),
    "complete_task": lambda memory: memory.complete_task(1, NOTHING_FOUND),
    "fail_task": lambda memory: memory.fail_task(1, "the call timed out"),
    "release_task": lambda memory: memory.release_task(
        1, "the provider is not signed in"),
    "failed_consolidations": lambda memory: memory.failed_consolidations(),
    "consolidation_state": lambda memory: memory.consolidation_state("s-1"),
    "consolidation_begun": lambda memory: memory.consolidation_begun("s-1"),
    "consolidation_requested_by": lambda memory:
        memory.consolidation_requested_by("s-1"),
    "retry_consolidation": lambda memory: memory.retry_consolidation("s-1"),
}


def test_every_operation_but_close_is_listed():
    assert set(EVERY_OPERATION) | {"close"} == {
        name for name, value in vars(Memory).items()
        if callable(value) and not name.startswith("_")}


@pytest.mark.parametrize("operation", EVERY_OPERATION)
def test_once_closed_every_operation_is_unavailable(memory, operation):
    memory.record_message(said("s-1", "Good morning."))
    memory.close()
    with pytest.raises(MemoryUnavailable):
        EVERY_OPERATION[operation](memory)
    memory.close()
