"""The first words greet by the names as they stand: First words reads the
names again before it records, and when either has changed since its
instruction was rendered, it records nothing and raises NamesChanged; the API
server then ends the run's stream as void, as after a failure, and writes the
words again at once, with no pause and the turn still held, with the names as
they stand. Confirming the names answers as it always does. A further test is
in test_first_words_id_and_late_names.py."""

import time
from datetime import datetime, timedelta, timezone
from functools import partial

import pytest

from fakes import FakeLog, FakeMemory, FakeProvider
from log_support import eventually
from test_api_server_first_words import Gate, made  # noqa: F401
from theophilus.adapters.inbound.api_server import TOLD_FIRST
from theophilus.ports.memory import Parties
from theophilus.ports.provider import Reply
from theophilus.recording import Recorder
from theophilus.use_cases.first_words import (
    FIRST_WORDS,
    NamesChanged,
    first_words,
)

AT = datetime(2026, 12, 12, 18, 5, tzinfo=timezone(timedelta(hours=8)))
LARK = Parties("Lark", "Ana Lima")
QUILL = Parties("Quill", "Ana Lima")
AS_LARK = Reply("Good evening, Ana Lima. I am Lark. I remember. How would "
                "you like me to be?", 9000, 200000)
AS_QUILL = Reply("Good evening, Ana Lima. I am Quill. I remember. How "
                 "would you like me to be?", 9100, 200000)


class Renaming(FakeProvider):
    """A provider during whose submit the agent is renamed, as by a second
    phone confirming the names."""

    def __init__(self, names, replies):
        super().__init__(replies)
        self.names = names

    def submit(self, submission, on_text=None):
        reply = super().submit(submission, on_text)
        self.names["now"] = QUILL
        return reply


def test_a_name_changed_during_the_run_records_nothing_and_says_so():
    memory = FakeMemory()
    names = {"now": LARK}
    provider = Renaming(names, [AS_LARK])
    sessions = iter(["s-1", "s-2"])
    with pytest.raises(NamesChanged):
        first_words(memory=memory, provider=provider,
                    names=lambda: names["now"],
                    new_session=lambda: next(sessions), clock=lambda: AT)
    assert memory.messages == []
    assert "Lark" in provider.submissions[0].text


def test_run_again_it_greets_by_the_names_as_they_stand():
    memory = FakeMemory()
    names = {"now": LARK}
    provider = Renaming(names, [AS_LARK])
    run = partial(first_words, memory=memory, names=lambda: names["now"],
                  new_session=iter(["s-1", "s-2"]).__next__,
                  clock=lambda: AT)
    with pytest.raises(NamesChanged):
        run(provider=provider)
    again = FakeProvider([AS_QUILL])
    assert run(provider=again) == AS_QUILL
    [submitted] = again.submissions
    assert "Quill" in submitted.text and "Lark" not in submitted.text
    assert [(message.session, message.text, message.job)
            for message in memory.messages] == \
        [("s-2", AS_QUILL.text, FIRST_WORDS)]


def test_its_end_is_logged_by_its_class_and_as_no_failure():
    log = FakeLog()
    names = {"now": LARK}
    run = Recorder(log, clock=lambda: AT).first_words(partial(
        first_words, memory=FakeMemory(),
        provider=Renaming(names, [AS_LARK]), names=lambda: names["now"],
        new_session=lambda: "s-1", clock=lambda: AT))
    with pytest.raises(NamesChanged):
        run()
    [ended] = log.named("first_words", "ended")
    assert (ended.level, ended.outcome) == ("info", "NamesChanged")


def test_the_second_runs_words_are_recorded_and_watchers_told_the_first_void(
        made):
    first, second = Gate(AS_LARK), Gate(AS_QUILL)
    world = made(first, second, names=None)
    assert world.names()[0] == 200
    assert first.waiting.wait(10)
    watching_first = world.later("GET", "/api/first-words")
    time.sleep(0.3)
    # A second phone cannot rename the agent, since confirmed names are
    # for good; the names change under the words all the same,
    # as when the Settings file is changed by hand.
    assert world.names(agent="Quill")[0] == 409
    world.saved.save(Parties(agent="Quill", user="Ana Lima"))
    first.open()
    _, stream = watching_first()
    # The watcher of the first run is told its pieces are void.
    assert stream[0][0] == "text" and "Lark" in stream[0][1]["text"]
    assert stream[-1] == ("error", {"error": "names_changed",
                                    "message": TOLD_FIRST["names_changed"]})
    # The words are written again at once: no pause, no second start.
    assert second.waiting.wait(10)
    assert world.messages()["first_words"] is True
    watching_second = world.later("GET", "/api/first-words")
    time.sleep(0.3)
    second.open()
    _, stream = watching_second()
    assert stream[-1] == ("reply", {"text": AS_QUILL.text,
                                    "context_tokens": 9100,
                                    "context_window": 200000})
    assert world.ended()
    assert [(message.text, message.job) for message in world.memory.messages] \
        == [(AS_QUILL.text, FIRST_WORDS)]
    lark, quill = (each.text for each in world.provider.submissions)
    assert "Lark" in lark and "Quill" in quill and "Lark" not in quill
    read = world.messages()
    assert (read["first_words"], [each["text"] for each in read["messages"]]) \
        == (False, [AS_QUILL.text])


def test_a_message_waiting_waits_through_the_words_written_again(made):
    first, second = Gate(AS_LARK), Gate(AS_QUILL)
    world = made(first, second, Reply("Calm it is."), names=None)
    assert world.names()[0] == 200
    assert first.waiting.wait(10)
    sending = world.later("POST", "/api/messages",
                          {"id": "m-1", "text": "Calm, please."})
    time.sleep(0.3)
    # The names change under the words, as by hand.
    world.saved.save(Parties(agent="Quill", user="Ana Lima"))
    first.open()
    assert second.waiting.wait(10)
    time.sleep(0.3)
    second.open()
    status, stream = sending()
    assert stream[-1][0] == "reply"
    assert [(message.sender, message.text) for message in
            world.memory.messages] == [("agent", AS_QUILL.text),
                                       ("user", "Calm, please."),
                                       ("agent", "Calm it is.")]
    assert eventually(lambda: world.server.first.writing() is None)
