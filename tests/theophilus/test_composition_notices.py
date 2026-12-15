"""The composition root's wiring of the notice board: one board,
behind a recording proxy for each use case that announces, given whole to
the API server, which serves it and ends its streams as it stops; and the
whole path, from a real Mind Palace and the faked provider to the stream of
notices an open App holds."""

import time

from first_words_support import WordsRefused
from test_api_server_notices import Listening
from test_composition import placed, request
from test_composition_wrap_up import named
from test_wrap_up_whole_path import (
    AGENT,
    FIRST,
    USER,
    ModelRunner,
    said,
    settled,
)
from theophilus.composition import Theophilus
from theophilus.notices import NoticeBoard


class Served:
    """What Listening needs of a world: the server and its Host."""

    def __init__(self, theophilus):
        self.server = theophilus.api
        self.host = f"127.0.0.1:{theophilus.api.address[1]}"


def started(tmp_path):
    config = placed(tmp_path)
    named(config)
    theophilus = Theophilus(config, runner=WordsRefused(ModelRunner()))
    theophilus.start()
    return theophilus


def announced(theophilus):
    """Each announcement the log holds, oldest first, by its caller and its
    fields, once the log has kept what was queued."""
    entries = []
    for _ in range(100):
        entries = theophilus.log.read(level="debug", limit=200).entries
        if any(kept.entry.name == "notices.announce" for kept in entries):
            time.sleep(0.2)
            entries = theophilus.log.read(level="debug", limit=200).entries
            break
        time.sleep(0.05)
    assert all(kept.entry.level == "debug" for kept in entries
               if kept.entry.name == "notices.announce")
    return [(kept.entry.component, kept.entry.fields)
            for kept in reversed(entries)
            if kept.entry.name == "notices.announce"]


def test_one_board_announced_to_by_each_use_case_and_served_by_the_api(
        tmp_path):
    theophilus = started(tmp_path)
    try:
        assert isinstance(theophilus.notices, NoticeBoard)
        assert theophilus.api.notices is theophilus.notices
        # The names that stand, confirmed again: they are for good.
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        assert ("naming", {"kind": "names"}) in announced(theophilus)
    finally:
        theophilus.stop()


def test_a_message_its_reply_and_new_session_reach_an_open_stream(tmp_path):
    theophilus = started(tmp_path)
    served = Served(theophilus)
    try:
        listening = Listening(served)
        assert listening.head()[0] == 200
        [(_, opened)] = listening.events(1)
        said(theophilus, "m-1", FIRST)
        # The servers the run named as it started are kept, and said, as
        # it starts.
        turn = listening.events(5)
        assert [data["kind"] for _, data in turn] == \
            ["message", "reply_begun", "servers", "message", "reply_ended"]
        assert [data["notice"] for _, data in turn] == \
            list(range(opened["notice"] + 1, opened["notice"] + 6))
        assert request(theophilus, "POST", "/api/new-session", {})[0] == 200
        assert listening.events(1)[0][1]["kind"] == "session"
        # The memory's task, run by the Worker, says where the session's
        # consolidation stands.
        settled(theophilus, [("extract", "done"), ("decide", "done")])
        assert {data["kind"] for _, data in listening.events(2)} == \
            {"memory"}
        listening.close()
        found = announced(theophilus)
        assert ("chat_turn", {"kind": "message"}) in found
        assert ("chat_turn", {"kind": "reply_begun"}) in found
        assert ("wrap_up", {"kind": "session"}) in found
        assert ("memory_task", {"kind": "memory"}) in found
    finally:
        theophilus.stop()


def test_the_stop_ends_every_stream_at_once(tmp_path):
    theophilus = started(tmp_path)
    streams = [Listening(Served(theophilus)) for _ in range(2)]
    for each in streams:
        each.head()
        each.events(1)
    began = time.monotonic()
    theophilus.stop()
    assert all(each.ends(2) for each in streams)
    assert time.monotonic() - began < 10
    for each in streams:
        each.close()
