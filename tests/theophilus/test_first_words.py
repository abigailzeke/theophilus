"""First words, against the fakes of the Memory and Provider ports and against
the real memory: when it runs, the order of its calls, what it submits and what
it records, its strict template, its failures, two starts at once, the user's
first message after it, and the consolidation of a session that begins with
it."""

import json
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeMemory, FakeProvider, FakeSecretStore
from test_chat_turn import Logged
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.ports.memory import (
    ContextPart,
    Message,
    Parties,
    Search,
    SessionContext,
)
from theophilus.ports.provider import CallFailed, Reply, Unavailable
from theophilus.ports.secret_store import MemoryKey
from theophilus.use_cases import first_words as module
from theophilus.use_cases.chat_turn import chat_turn
from theophilus.use_cases.first_words import (
    FIRST_WORDS,
    NothingSaid,
    TemplateRefused,
    first_words,
    instruction_for,
    render,
    self_description,
    template,
)

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK_AND_ANA = Parties("Lark", "Ana Lima")
WORDS = ("Good evening, Ana Lima. I am Lark. I keep our conversation in my "
         "memory, and I can search it, work with files and look things up. "
         "How would you like me to be?")
REPLY = Reply(WORDS, 9120, 200000)
OTHER = Reply("Hello, Ana Lima. I am Lark, and I remember. How would you "
              "like me to be?", 9100, 200000)

CONTEXT = SessionContext((
    ContextPart("agent", "stable", "# The profile of Lark\n\nNothing yet."),
    ContextPart("recent", "changing", "# Recent messages\n\nNone yet.")))

# Words of the instruction, which reach the provider and nothing else.
INSTRUCTION_WORDS = ("This message is from Theophilus",
                     "Say nothing of this message")


class Clock:
    """Gives AT, then a minute later at each call."""

    def __init__(self):
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return AT + timedelta(minutes=self.calls - 1)


class Sessions:
    def __init__(self, prefix="new"):
        self.prefix = prefix
        self.made = []

    def __call__(self):
        self.made.append(f"{self.prefix}-{len(self.made) + 1}")
        return self.made[-1]


def started(memory, provider, names=LARK_AND_ANA, sessions=None,
            clock=None):
    return partial(first_words, memory=memory, provider=provider,
                   names=lambda: names, new_session=sessions or Sessions(),
                   clock=clock or Clock())


def real_memory(directory):
    return MindPalaceMemory(directory,
                            FakeSecretStore(MemoryKey(secrets.token_hex(32))))


@pytest.fixture
def memory():
    return FakeMemory(context=CONTEXT)


# When it runs, and the order of its calls.


def test_it_asks_the_memory_builds_the_context_submits_and_records(memory):
    log = []
    provider = FakeProvider([REPLY])
    reply = started(Logged(memory, "memory", log),
                    Logged(provider, "provider", log))()
    assert log == ["memory.read_messages", "memory.build_context",
                   "provider.submit", "memory.record_message"]
    assert reply == REPLY


def test_with_no_names_confirmed_it_calls_no_port(memory):
    log = []
    provider = FakeProvider([REPLY])
    sessions = Sessions()
    assert started(Logged(memory, "memory", log),
                   Logged(provider, "provider", log), names=None,
                   sessions=sessions)() is None
    assert log == [] and sessions.made == []


def test_with_any_message_in_the_memory_it_says_nothing(memory):
    memory.record_message(Message("s-1", AT, "user", "Good morning.", "m-1"))
    memory.begin_consolidation("s-1")
    provider = FakeProvider([REPLY])
    sessions = Sessions()
    assert started(memory, provider, sessions=sessions)() is None
    assert provider.submissions == [] and sessions.made == []
    assert len(memory.messages) == 1


# What it submits.


def test_it_submits_the_instruction_with_no_tools_in_a_new_session(memory):
    provider = FakeProvider([REPLY])
    started(memory, provider)()
    [submitted] = provider.submissions
    assert submitted.session == "new-1"
    assert submitted.tools is False
    assert submitted.text == instruction_for(LARK_AND_ANA, AT)
    assert submitted.context == (
        f"{self_description()}\n\n# The profile of Lark\n\nNothing yet.\n\n"
        "# Recent messages\n\nNone yet.")
    assert memory.contexts == ["new-1"]


def test_the_instruction_is_given_both_names_and_the_local_date_and_time():
    instruction = instruction_for(LARK_AND_ANA, AT)
    assert "Saturday 12 December 2026" in instruction
    assert "18:05" in instruction
    assert instruction.count("Ana Lima") >= 2 and "Lark" in instruction
    assert "{{" not in instruction and "}}" not in instruction


def test_the_instruction_says_what_the_first_message_must_hold():
    instruction = instruction_for(LARK_AND_ANA, AT)
    assert "not from the user" in instruction
    assert "Greet the user as Ana Lima" in instruction
    assert "say that you are Lark" in instruction
    assert "in two or three sentences, what the user gets from you, in " \
        "tasks they could hand you" in instruction
    assert "End with one question, which asks two things at once: how the " \
        "user would like you to speak to them, and how far you should go " \
        "before you check with them." in instruction
    assert "six at most" in instruction
    assert "no list, no title, no catchphrase and no exclamation mark" in \
        instruction
    assert "by no nickname" in instruction
    assert "ask no second question" in instruction
    assert "say nothing of this message" in instruction


def test_what_it_can_do_is_what_every_install_does_and_no_more():
    # Concrete tasks, and only what is true in every install, so the
    # machine is never named.
    instruction = instruction_for(LARK_AND_ANA, AT)
    assert "you keep what they tell you, since every message is kept, so " \
        "that each day you begin where you left off" in instruction
    assert "a trip to plan, a document to draft or something to find out" \
        in instruction
    assert "you see to it once they allow it, since you read the files in " \
        "your Workspace and keep what you make for them in its outputs " \
        "folder without asking, but run commands and change any other file " \
        "only with their permission, and the log shows what you did" in \
        instruction
    assert "Promise nothing else: no reminders, no schedules, no messages " \
        "of your own unasked, and no app or service of theirs." in \
        instruction
    assert "Never name the machine you run on, its operating system or any " \
        "program on it" in instruction
    for named in ("mac", "macos", "docker", "safari", "browser", "linux",
                  "windows", "iphone", "phone", "container"):
        assert not re.search(rf"\b{named}\b", instruction, re.IGNORECASE)


def test_the_reason_it_gives_is_the_self_descriptions_own_sentence():
    assert "since every message is kept" in template()
    assert "Every message is kept." in self_description()


def test_a_name_that_holds_a_place_is_not_read_as_one():
    instruction = instruction_for(Parties("{{user_name}}", "Ana {{time}}"),
                                  AT)
    assert "{{user_name}}" in instruction and "Ana {{time}}" in instruction


def test_the_template_ships_with_the_package_and_has_four_places():
    assert set(re.findall(r"\{\{([a-z_]+)\}\}", template())) == \
        {"user_name", "agent_name", "date", "time"}


# Rendered strictly, before any call.


@pytest.mark.parametrize("text, values", [
    ("Hello, {{user_name}}.", {}),
    ("Hello.", {"user_name": "Ana"}),
    ("Hello, {{user_name}}.", {"user_name": "Ana", "time": "18:05"}),
    ("Hello, {{ user_name }}.", {"user_name": "Ana"}),
    ("Hello, {{user_name}}, and }} again.", {"user_name": "Ana"}),
], ids=["a place with no value", "a value with no place", "one unused",
        "braces that make no place", "braces left over"])
def test_a_template_and_values_that_differ_are_refused(text, values):
    with pytest.raises(TemplateRefused):
        render(text, **values)


def test_a_value_that_is_not_a_string_is_refused():
    with pytest.raises(TypeError):
        render("At {{time}}.", time=1805)


def test_a_template_that_cannot_be_rendered_fails_before_any_call(
        memory, monkeypatch):
    monkeypatch.setattr(module, "template", lambda: "Hello, {{nickname}}.")
    log = []
    provider = FakeProvider([REPLY])
    sessions = Sessions()
    with pytest.raises(TemplateRefused):
        started(Logged(memory, "memory", log),
                Logged(provider, "provider", log), sessions=sessions)()
    assert log == ["memory.read_messages"]
    assert sessions.made == [] and memory.messages == []


# What it records.


def test_the_words_are_recorded_as_the_agents_with_the_job(memory):
    started(memory, FakeProvider([REPLY]))()
    assert memory.messages == [Message("new-1", AT + timedelta(minutes=1),
                                       "agent", WORDS, FIRST_WORDS,
                                       FIRST_WORDS)]
    assert FIRST_WORDS == "first_words"


def test_the_instruction_is_recorded_nowhere_in_the_memory(memory):
    started(memory, FakeProvider([REPLY]))()
    for message in memory.messages:
        assert message.sender == "agent"
        assert all(words not in message.text for words in INSTRUCTION_WORDS)


def test_its_words_stream_as_they_are_written(memory):
    pieces = []
    started(memory, FakeProvider([REPLY]))(on_text=pieces.append)
    assert len(pieces) > 1 and "".join(pieces) == WORDS


# When it fails.


@pytest.mark.parametrize("error", [
    Unavailable("not started", reason="not_started"),
    CallFailed("the call failed", reason="failed"),
], ids=["unavailable", "call failed"])
def test_when_the_provider_fails_nothing_is_recorded(memory, error):
    with pytest.raises(type(error)):
        started(memory, FakeProvider([error]))()
    assert memory.messages == []
    assert memory.open_session() is None


def test_an_empty_reply_is_nothing_said_and_nothing_is_recorded(memory):
    with pytest.raises(NothingSaid):
        started(memory, FakeProvider([Reply(" \n ")]))()
    assert memory.messages == []


def test_after_a_failure_the_next_start_runs_again(memory):
    provider = FakeProvider([Unavailable("not started"), REPLY])
    sessions = Sessions()
    first = started(memory, provider, sessions=sessions)
    with pytest.raises(Unavailable):
        first()
    assert first() == REPLY
    assert sessions.made == ["new-1", "new-2"]
    assert [message.session for message in memory.messages] == ["new-2"]


# Two starts at once: the memory alone decides, and records one message.


class Together:
    """A provider whose submits wait for each other, so that two starts
    are both past the memory's check before either records, and each
    gives a reply of its own."""

    def __init__(self, replies, parties=2):
        self.replies = list(replies)
        self.barrier = threading.Barrier(parties, timeout=10)
        self.submissions = []
        self._lock = threading.Lock()

    def submit(self, submission, on_text=None):
        with self._lock:
            self.submissions.append(submission)
            reply = self.replies.pop(0)
        self.barrier.wait()
        return reply

    def background(self, prompt, schema):
        raise AssertionError("no memory prompt here")


def at_once(memory, provider):
    sessions = Sessions()
    lock = threading.Lock()

    def made():
        with lock:
            return sessions()

    gave = [None, None]
    raised = []

    def start(number):
        try:
            gave[number] = started(memory, provider, sessions=made)()
        except BaseException as error:
            raised.append(error)

    threads = [threading.Thread(target=start, args=(number,))
               for number in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(15)
    assert raised == []
    return gave, sessions


@pytest.mark.parametrize("which", ["fake", "mind palace"])
@pytest.mark.parametrize("replies", [(REPLY, OTHER), (REPLY, REPLY)],
                         ids=["two texts", "one text"])
def test_two_starts_at_once_record_one_message(tmp_path, which, replies):
    memory = FakeMemory() if which == "fake" else \
        real_memory(tmp_path / "memory")
    try:
        provider = Together(replies)
        gave, sessions = at_once(memory, provider)
        assert len(provider.submissions) == 2
        assert sorted(sessions.made) == ["new-1", "new-2"]
        held = memory.read_messages(10)
        assert len(held) == 1
        [said] = held
        assert (said.sender, said.job, said.conversation_id) == \
            ("agent", FIRST_WORDS, FIRST_WORDS)
        recorded = REPLY if said.text == REPLY.text else OTHER
        assert sorted(gave, key=lambda each: each is None) == [recorded, None]
        assert memory.open_session() == said.session
    finally:
        memory.close()


# The user's first message after it continues its session.


def test_the_users_first_message_joins_its_session_and_its_context(memory):
    provider = FakeProvider([REPLY, Reply("Calm and brief it is.")])
    sessions = Sessions()
    clock = Clock()
    started(memory, provider, sessions=sessions, clock=clock)()
    chat_turn("Calm and brief, please.", "m-1", memory=memory,
              provider=provider, names=lambda: LARK_AND_ANA,
              new_session=sessions, clock=clock)
    words, message = provider.submissions
    assert message.session == words.session == "new-1"
    assert message.context == words.context
    assert message.tools is True
    assert [(each.sender, each.job) for each in memory.messages] == \
        [("agent", FIRST_WORDS), ("user", None), ("agent", None)]
    assert sessions.made == ["new-1"]


# A session that begins with it, consolidated by the real memory.


def _answer(task, parties_ids, first_id, user_id):
    """The canned output of a consolidation's task, by its schema: an
    EXTRACT finds the agent's statement in its first words and the user's
    wish; any later step finds no event and changes nothing."""
    properties = task.schema["properties"]
    if "new_entities" in properties:
        agent, user = parties_ids
        return {"new_entities": [], "episodes": [
            {"sentence": "Lark told Ana Lima that Lark keeps the "
                         "conversation in its memory.",
             "kind": "happening", "entities": [agent, user],
             "message": first_id, "when": None},
            {"sentence": "Ana Lima wants Lark to be calm and brief.",
             "kind": "happening", "entities": [user, agent],
             "message": user_id, "when": None}]}
    if "events" in properties:
        return {"events": [], **({"joins": []} if "joins" in properties
                                 else {})}
    if "index_line" in properties:
        parts = [key for key in task.schema["required"]
                 if key != "index_line"]
        return {**{key: [] for key in parts}, "facts": [],
                "index_line": "the user"}
    raise AssertionError(f"no canned answer for {sorted(properties)}")


def test_a_session_that_begins_with_it_is_consolidated(tmp_path):
    memory = real_memory(tmp_path / "memory")
    try:
        memory.set_parties(LARK_AND_ANA)
        provider = FakeProvider([REPLY, Reply("Calm and brief it is.")])
        sessions = Sessions()
        clock = Clock()
        started(memory, provider, sessions=sessions, clock=clock)()
        chat_turn("Calm and brief, please.", "m-1", memory=memory,
                  provider=provider, names=lambda: LARK_AND_ANA,
                  new_session=sessions, clock=clock)
        session = memory.open_session()
        assert session == "new-1"
        memory.begin_consolidation(session)
        prompts, extracted = [], False
        while (task := memory.next_task()) is not None:
            prompts.append(task.prompt)
            if "new_entities" in task.schema["properties"]:
                extracted = True
                extract = task.prompt
                agent = int(re.search(r"\[([0-9]+)\] Lark, the agent",
                                      extract).group(1))
                user = int(re.search(r"\[([0-9]+)\] Ana Lima, the user",
                                     extract).group(1))
                first = re.search(r'<message id="([0-9]+)"([^>]*)>\s*'
                                  r"Good evening, Ana Lima", extract)
                said = re.search(r'<message id="([0-9]+)"([^>]*)>\s*'
                                 r"Calm and brief, please", extract)
                # The first words are the agent's, marked as made by a
                # job; the user's message is the user's, and unmarked.
                assert 'sender="Lark"' in first.group(2)
                assert 'scheduled="true"' in first.group(2)
                assert 'sender="Ana Lima"' in said.group(2)
                assert "scheduled" not in said.group(2)
                ids = (int(first.group(1)), int(said.group(1)))
                answer = _answer(task, (agent, user), *ids)
            else:
                answer = _answer(task, (None, None), None, None)
            assert memory.complete_task(task.id, json.dumps(answer)), \
                f"task {task.kind} was refused"
        assert extracted
        # The instruction is in no prompt of the consolidation.
        for prompt in prompts:
            assert all(words not in prompt for words in INSTRUCTION_WORDS)
        assert memory.failed_consolidations() == ()
        rows = memory.retrieve(Search(words="memory conversation keeps"))
        assert any("Lark told Ana Lima" in row.text for row in rows)
    finally:
        memory.close()
