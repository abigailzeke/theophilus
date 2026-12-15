"""The composition root's wiring of the session's end: the API server
reads when a
session's wrap-up began through the memory's recording proxy, and the
whole path, from "New session" to the Worker's last task, gives the
session just wrapped up among the earlier messages with the time its
wrap-up began, the same while the Worker runs and once it is done
(docs/theophilus.md, 5.1, 5.3 and 8.2)."""

from datetime import datetime

from first_words_support import WordsRefused
from log_support import eventually
from test_composition import placed, request
from test_wrap_up_whole_path import (
    AGENT,
    FIRST,
    USER,
    ModelRunner,
    said,
    settled,
)
from theophilus.composition import Theophilus
from theophilus.recording import recorded


def test_the_api_server_reads_when_through_the_memorys_proxy(tmp_path):
    theophilus = Theophilus(placed(tmp_path))
    theophilus.start()
    try:
        assert recorded(theophilus.api.consolidation_begun)
        assert theophilus.api.consolidation_begun("s-1") is None
        assert eventually(lambda: [
            kept for kept in theophilus.log.read(
                level="debug", components=frozenset({"api_server"})).entries
            if kept.entry.name == "memory.consolidation_begun" and
            kept.entry.fields == {"present": False} and
            kept.entry.session == "s-1"])
    finally:
        theophilus.stop()


def test_the_session_wrapped_up_says_when_from_pending_to_done(tmp_path):
    theophilus = Theophilus(placed(tmp_path),
                            runner=WordsRefused(ModelRunner()))
    theophilus.start()
    try:
        assert request(theophilus, "PUT", "/api/names",
                       {"agent": AGENT, "user": USER})[0] == 200
        said(theophilus, "m-1", FIRST)
        first = request(theophilus, "GET", "/api/messages")[1]["session"]
        pressed = datetime.now().astimezone().replace(microsecond=0)
        assert request(theophilus, "POST", "/api/new-session", {})[1] == \
            {"wrapped_up": first}
        answered = datetime.now().astimezone()

        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        standing = earlier["sessions"][first]
        assert standing["consolidation"] in ("pending", "done")
        when = datetime.fromisoformat(standing["wrapped_up_at"])
        assert pressed <= when <= answered
        assert standing["wrapped_up_at"] == theophilus.memory.\
            consolidation_begun(first).isoformat(timespec="seconds")

        assert settled(theophilus, [("extract", "done"),
                                    ("decide", "done")]) == \
            [("extract", "done"), ("decide", "done")]
        earlier = request(theophilus, "GET", "/api/messages")[1]["earlier"]
        assert earlier["sessions"] == {first: {
            "consolidation": "done",
            "wrapped_up_at": standing["wrapped_up_at"],
            "wrapped_up_by": "user"}}
    finally:
        theophilus.stop()
