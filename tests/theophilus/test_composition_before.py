"""The composition root's wiring of the earlier messages: the API server
reads the
earlier messages and the state of each session's consolidation through the
memory's recording proxy, and the whole path, from "New session" to the
Worker's last task, gives the session just wrapped up among the earlier
messages, pending while the Worker runs and done once it has, and a page
before it by its cursor (docs/theophilus.md, 5.1, 5.3 and 8.2)."""

from datetime import datetime
from urllib.parse import quote

from first_words_support import WordsRefused
from log_support import eventually
from test_composition import placed, request
from test_wrap_up_whole_path import (
    AGENT,
    FIRST,
    LATER,
    SECOND,
    USER,
    ModelRunner,
    said,
    settled,
)
from theophilus.composition import Theophilus
from theophilus.recording import recorded


def test_the_api_server_reads_the_state_through_the_memorys_proxy(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    try:
        assert recorded(theophilus.api.consolidation_state)
        assert recorded(theophilus.api.read_messages)
        assert theophilus.api.consolidation_state("s-1") is None
        assert eventually(lambda: [
            kept for kept in theophilus.log.read(
                level="debug", components=frozenset({"api_server"})).entries
            if kept.entry.name == "memory.consolidation_state" and
            kept.entry.fields == {"wrapped": False}])
    finally:
        theophilus.stop()


def test_the_session_wrapped_up_is_earlier_and_done_once_its_work_is(
        tmp_path):
    theophilus = Theophilus(placed(tmp_path),
                            runner=WordsRefused(ModelRunner()))
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        said(theophilus, "m-1", FIRST)
        said(theophilus, "m-2", SECOND)
        first = request(theophilus, "GET", "/api/messages")[1]["session"]
        assert request(theophilus, "POST", "/api/new-session", {})[1] == \
            {"wrapped_up": first}

        status, read = request(theophilus, "GET", "/api/messages")
        earlier = read["earlier"]
        assert (read["session"], read["messages"]) == (None, [])
        assert [(message["session"], message["sender"], message["text"])
                for message in earlier["messages"]][1::2] == \
            [(first, "user", SECOND), (first, "user", FIRST)]
        assert earlier["sessions"][first]["consolidation"] in \
            ("pending", "done")
        assert earlier["before"] is None

        assert settled(theophilus, [("extract", "done"),
                                    ("decide", "done")]) == \
            [("extract", "done"), ("decide", "done")]
        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        assert list(earlier["sessions"]) == [first]
        assert earlier["sessions"][first]["consolidation"] == "done"
        # And when it was wrapped up.
        assert datetime.fromisoformat(
            earlier["sessions"][first]["wrapped_up_at"]).utcoffset() \
            is not None

        # A new session's message: the first session is earlier still.
        said(theophilus, "m-3", LATER)
        status, read = request(theophilus, "GET", "/api/messages")
        assert read["session"] not in (None, first)
        assert [message["text"] for message in read["messages"]][1:] == \
            [LATER]
        assert {message["session"] for message in
                read["earlier"]["messages"]} == {first}
        assert all(message["text"] != LATER
                   for message in read["earlier"]["messages"])
    finally:
        theophilus.stop()


def test_a_page_before_is_read_by_its_cursor_through_the_proxy(tmp_path):
    theophilus = Theophilus(placed(tmp_path),
                            runner=WordsRefused(ModelRunner()))
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        for number in range(16):
            said(theophilus, f"m-{number}", f"{FIRST} ({number})")
        assert request(theophilus, "POST", "/api/new-session", {})[0] == 200
        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        assert len(earlier["messages"]) == 30 and earlier["before"]
        status, page = request(
            theophilus, "GET",
            f"/api/messages?before={quote(earlier['before'], safe='')}")
        assert status == 200
        # Sixteen messages and their replies: the first reply, and the
        # first message.
        assert [message["sender"] for message in page["messages"]] == \
            ["agent", "user"]
        assert page["messages"][-1]["text"] == f"{FIRST} (0)"
        assert page["before"] is None
        assert eventually(lambda: [
            kept for kept in theophilus.log.read(
                level="debug", components=frozenset({"api_server"})).entries
            if kept.entry.name == "memory.read_messages" and
            kept.entry.fields.get("next_page") is True])
    finally:
        theophilus.stop()
