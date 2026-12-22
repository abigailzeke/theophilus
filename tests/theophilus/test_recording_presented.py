"""The log of a file the agent presents: the board the Tool server is given
records each file as it is published, as tool_server · file_presented,
with its path relative to the Workspace, cut as a file tool's path is, and
nothing else of it; stamped with the message the Tool server's request
belongs to; and then publishes it."""

from datetime import datetime, timezone

from fakes import FakeLog
from theophilus.file_board import FileBoard
from theophilus.ports.log import refused
from theophilus.ports.memory import Attachment
from theophilus.recording import PATH_CUT, Recorder, mark

AT = datetime(2026, 12, 22, 1, 30, tzinfo=timezone.utc)


def presented(path, name="plan.md"):
    return Attachment("a1b2c3d4e5f60718", "presented", path, name,
                      "text/markdown", 41, AT, turn="m-1")


def test_a_file_published_is_recorded_by_its_path_then_published():
    log = FakeLog()
    board = FileBoard()
    heard = []
    unwatch = board.watch("m-1", heard.append)
    plan = presented("outputs/Kestrel plan.md", "Kestrel plan.md")
    Recorder(log).presenting(board).publish("m-1", plan)
    [entry] = log.entries
    assert (entry.component, entry.name, entry.level) == (
        "tool_server", "file_presented", "info")
    assert dict(entry.fields) == {"path": "outputs/Kestrel plan.md"}
    assert unwatch(drain=5) and heard == [plan]
    # Nothing else of the file: not its ID, its type or its size.
    assert (entry.message_id, entry.session, entry.outcome) == (None, None,
                                                                None)
    for held in ("a1b2c3d4e5f60718", "text/markdown", 41):
        assert held not in dict(entry.fields).values()


def test_its_entry_is_stamped_with_the_message_being_answered():
    log = FakeLog()
    recorder = Recorder(log)
    with _answering(recorder, "m-7", "s-1"):
        release = recorder.bound()
        try:
            recorder.presenting(FileBoard()).publish(
                "m-7", presented("outputs/plan.md"))
        finally:
            release()
    [entry] = log.entries
    assert (entry.message_id, entry.session) == ("m-7", "s-1")


def test_a_long_path_is_cut_as_a_file_tools_and_the_entry_is_kept():
    log = FakeLog()
    long = "outputs/" + "a" * 600 + ".md"
    Recorder(log).presenting(FileBoard()).publish("m-1", presented(long))
    [entry] = log.entries
    kept = entry.fields["path"]
    cut = PATH_CUT - len(mark(f"more:{len(long)}"))
    assert kept == long[:cut] + mark(f"more:{len(long) - cut}")
    assert len(kept) == PATH_CUT and refused(entry) is None


class _answering:
    """The recorder holding a message being answered, as the Chat turn's
    wrapper holds it."""

    def __init__(self, recorder, message_id, session):
        self.recorder = recorder
        self.held = (message_id, session)

    def __enter__(self):
        from theophilus.recording import Correlation
        with self.recorder._lock:
            self.recorder._current = Correlation(*self.held)

    def __exit__(self, *raised):
        with self.recorder._lock:
            self.recorder._current = None
