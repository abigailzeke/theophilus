"""What the runner of the first words reads, and when.

Before the split, the runner read the server's own first_words, names,
read_messages and seconds each time it ran, as the read model of the
conversation still does. Since the split it holds the ones the server was
built with, so a part set on the server afterwards reaches the read model
and not the runner."""

import threading
import time

from api_server_support import parts
from theophilus.adapters.inbound.api_server import ApiServer
from theophilus.ports.memory import Parties

LARK_AND_ANA = Parties(agent="Lark", user="Ana Lima")


def built(names=lambda: None, **given):
    return ApiServer(chat=lambda *args, **kwargs: None,
                     naming=lambda parties: None, names=names,
                     default_agent_name="Theo", open_session=lambda: None,
                     read_messages=lambda limit, before=None: (), port=0,
                     **parts(**given))


def ran_within(event, seconds=5):
    return event.wait(seconds)


def test_the_runner_reads_the_names_the_server_holds_as_it_starts():
    ran = threading.Event()
    server = built(first_words=lambda *, on_text: ran.set())
    try:
        # The names are confirmed after the server was built.
        server.names = lambda: LARK_AND_ANA
        assert server.first.start()
        assert ran_within(ran)
    finally:
        server.stop()


def test_the_runner_runs_the_first_words_the_server_holds():
    built_with, set_after = threading.Event(), threading.Event()
    server = built(first_words=lambda *, on_text: built_with.set())
    try:
        server.names = lambda: LARK_AND_ANA
        server.first_words = lambda *, on_text: set_after.set()
        assert server.first.start()
        assert ran_within(set_after)
        assert not built_with.is_set()
    finally:
        server.stop()


def test_whether_there_is_no_message_yet_is_asked_of_the_memory():
    """The App may be shown none of what the memory holds, as while the
    conversation's record lacks it: the first words were said all the
    same."""
    server = built(names=lambda: LARK_AND_ANA,
                   remembered=lambda limit: (object(),))
    try:
        assert server.read_messages(1) == ()
        assert server.first.start() is False
        assert server.first.writing() is None
    finally:
        server.stop()


def test_the_runner_and_the_read_model_read_the_same_messages():
    # The read model reads server.read_messages at call time; the runner
    # must not see an empty memory where the read model sees a message.
    server = built(names=lambda: LARK_AND_ANA)
    try:
        server.read_messages = lambda limit, before=None: (object(),)
        assert server.first.start() is False
        time.sleep(0.05)
        assert server.first.writing() is None
    finally:
        server.stop()
