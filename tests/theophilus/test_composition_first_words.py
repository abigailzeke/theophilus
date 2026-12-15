"""The whole path of the agent's first words, with nothing faked but the
Model: the composition root on a temporary directory and a real memory,
the names confirmed over HTTP, First words run through the Chat turn's
provider with no tools, its words recorded as the agent's with their job,
the user's first message continuing its conversation, its entries in the
log tied to its message, and a stop while it is being written."""

import threading

from first_words_support import first_words_ended, words_run
from log_support import eventually
from test_claude_code import FakeRunner, conversation, recorded, value
from test_composition import FIRST, FIRST_REPLY, SECOND_REPLY, placed, \
    request, started  # noqa: F401
from theophilus.composition import Theophilus
from theophilus.recording import Recorded
from theophilus.recording import recorded as is_recorded
from theophilus.use_cases.first_words import FIRST_WORDS


def test_the_agent_opens_the_conversation_and_the_user_continues_it(
        tmp_path, started):
    config = placed(tmp_path)
    runner = FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-slash-unmatched"),
                        recorded("message-resumed"))
    theophilus = started(config, runner=runner)
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert first_words_ended(theophilus)
    status, read = request(theophilus, "GET", "/api/messages")
    assert read["first_words"] is False
    assert [(message["sender"], message["id"], message["text"])
            for message in read["messages"]] == \
        [("agent", FIRST_WORDS, FIRST_REPLY)]
    assert 0 < read["context_tokens"] < read["context_window"]

    status, sent = request(theophilus, "POST", "/api/messages",
                           {"id": "m-1", "text": FIRST})
    assert sent[-1][0] == "reply" and sent[-1][1]["text"] == SECOND_REPLY

    # Its runs had no tool, and began the session's conversation, which
    # the user's first message continued.
    (resume, _, _), (new, _, _), (message, _, _) = runner.starts
    assert words_run(resume) and words_run(new) and not words_run(message)
    assert "--mcp-config" not in new and "--permission-prompt-tool" not in new
    assert value(new, "--session-id") == value(message, "--resume") == \
        conversation(read["session"])
    words_context = next(arg for arg in new
                         if arg.startswith("--append-system-prompt="))
    assert words_context.startswith(
        "--append-system-prompt=# What you can do in this version of "
        "Theophilus\n\n")
    assert words_context in message

    held = theophilus.memory.read_messages()
    assert [(each.sender, each.conversation_id, each.job) for each in held] \
        == [("agent", None, None), ("user", "m-1", None),
            ("agent", FIRST_WORDS, FIRST_WORDS)]
    assert {each.session for each in held} == {read["session"]}

    entries = theophilus.log.read_message(FIRST_WORDS)
    names = [(kept.entry.component, kept.entry.name) for kept in entries]
    for wanted in [("first_words", "began"),
                   ("first_words", "memory.read_messages"),
                   ("first_words", "memory.build_context"),
                   ("provider", "conversation_started"),
                   ("first_words", "provider.submit"),
                   ("first_words", "memory.record_message"),
                   ("first_words", "ended")]:
        assert wanted in names, wanted


def test_first_words_are_wired_through_a_recording_wrapper_and_proxies(
        tmp_path, started):
    theophilus = started(placed(tmp_path), runner=FakeRunner())
    assert is_recorded(theophilus.api.first_words)
    assert isinstance(theophilus.first_words_provider, Recorded)
    assert theophilus.first_words_provider.inner is \
        theophilus.provider.inner
    assert theophilus.api.seconds is theophilus._seconds


class Held(FakeRunner):
    """A FakeRunner whose runs hold after their first line until they are
    stopped, and which says when the first has started."""

    def __init__(self, *recordings):
        super().__init__(*recordings, hold=True)
        self.begun = threading.Event()

    def start(self, args, input, cwd):
        run = super().start(args, input, cwd)
        self.begun.set()
        return run


def test_a_stop_while_it_is_written_stops_its_run_and_records_nothing(
        tmp_path):
    config = placed(tmp_path)
    runner = Held(recorded("message-resumed"))
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert runner.begun.wait(10)
    theophilus.stop()
    assert runner.runs[0].stopped.is_set()
    reopened = Theophilus(config, runner=FakeRunner())
    try:
        assert reopened.memory.read_messages() == ()
        assert eventually(lambda: any(
            kept.entry.name == "ended" and kept.entry.outcome == "CallFailed"
            for kept in reopened.log.read_message(FIRST_WORDS)))
    finally:
        reopened.memory.close()
        reopened.log.close(1)


def test_first_words_hold_the_turn_so_new_session_waits_its_end(
        tmp_path, started):
    runner = Held(recorded("message-resumed"))
    theophilus = started(placed(tmp_path), runner=runner)
    assert request(theophilus, "PUT", "/api/names",
                   {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert runner.begun.wait(10)
    status, refused = request(theophilus, "POST", "/api/new-session", {})
    assert (status, refused["error"]) == (409, "busy")
    runner.runs[0].stop()
    assert first_words_ended(theophilus)
    assert request(theophilus, "GET", "/api/messages")[1]["messages"] == []
    assert theophilus.memory.read_messages() == ()


def test_shutdown_while_good_first_words_are_written_stops_and_closes(
        tmp_path):
    # The shutdown test written before first words now passes through first
    # words that fail. Here they would succeed, and are being written as
    # Theophilus stops: their run is stopped, the watcher is told they are
    # void, nothing is recorded, the memory is closed and the port let go of.
    import socket

    import pytest

    from test_composition import request as asked
    from theophilus.adapters.inbound.api_server import TOLD_FIRST
    from theophilus.ports.memory import MemoryUnavailable

    config = placed(tmp_path)
    runner = Held(recorded("message-resumed"))
    theophilus = Theophilus(config, runner=runner)
    theophilus.start()
    assert asked(theophilus, "PUT", "/api/names",
                 {"agent": "Lark", "user": "Ana Lima"})[0] == 200
    assert runner.begun.wait(10)
    watched = []
    watching = threading.Thread(target=lambda: watched.append(asked(
        theophilus, "GET", "/api/first-words")))
    watching.start()
    # The watcher's stream has begun: its keep-alive thread runs.
    assert eventually(lambda: any(thread.name == "keep-alive"
                                  for thread in threading.enumerate()))
    address = theophilus.api.address
    theophilus.stop()
    watching.join(20)
    assert runner.runs[0].stopped.is_set()
    assert len(runner.runs) == 1
    [(status, stream)] = watched
    assert status == 200
    assert stream[-1] == ("error", {"error": "call_failed",
                                    "message": TOLD_FIRST["call_failed"]})
    with pytest.raises(MemoryUnavailable):
        theophilus.memory.read_messages()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(address, timeout=5)
    reopened = Theophilus(config, runner=FakeRunner())
    try:
        assert reopened.memory.read_messages() == ()
    finally:
        reopened.memory.close()
        reopened.log.close(1)
