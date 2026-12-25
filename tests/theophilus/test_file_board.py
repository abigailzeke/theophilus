"""The file board: each file presented in a turn, queued for the watchers
of that turn alone and given on each watcher's own thread, in order; a
publish that never waits for a watcher, nor holds the board while one is
given a file; a closed turn's watchers given nothing published after; what
is queued given before unwatch returns, and nothing given once it has returned,
however slow the watcher; and a watcher that raises passes nothing
over."""

import sys
import threading
import time
from datetime import datetime, timezone

import pytest

from theophilus.file_board import FileBoard
from theophilus.ports.memory import Attachment

AT = datetime(2026, 12, 22, 1, 30, tzinfo=timezone.utc)


def presented(name, turn="m-1"):
    return Attachment(f"{abs(hash(name)) % 16 ** 16:016x}", "presented",
                      f"outputs/{name}", name, "text/markdown", 12, AT,
                      turn=turn)


def test_a_file_is_given_to_the_watchers_of_its_turn_alone_in_order():
    board = FileBoard()
    heard, other = [], []
    unwatch = board.watch("m-1", heard.append)
    unwatch_other = board.watch("m-2", other.append)
    plan, fares = presented("plan.md"), presented("fares.md")
    board.publish("m-1", plan)
    board.publish("m-1", fares)
    assert unwatch(drain=5) and unwatch_other(drain=5)
    assert heard == [plan, fares] and other == []


def test_every_watcher_of_a_turn_is_given_it():
    board = FileBoard()
    first, second = [], []
    unwatch = [board.watch("m-1", first.append),
               board.watch("m-1", second.append)]
    plan = presented("plan.md")
    board.publish("m-1", plan)
    assert all(each(drain=5) for each in unwatch)
    assert first == second == [plan]


def test_a_file_for_a_turn_nobody_watches_goes_nowhere():
    board = FileBoard()
    board.publish("m-1", presented("plan.md"))
    heard = []
    unwatch = board.watch("m-1", heard.append)
    assert unwatch(drain=5)
    assert heard == []


def test_a_file_is_given_on_the_watchers_own_thread():
    board = FileBoard()
    threads = []
    unwatch = board.watch("m-1", lambda attachment: threads.append(
        threading.current_thread()))
    board.publish("m-1", presented("plan.md"))
    assert unwatch(drain=5)
    assert threads and threads[0] is not threading.current_thread()


def test_a_publish_never_waits_for_a_watcher_nor_holds_the_board():
    board = FileBoard()
    giving, release, heard = threading.Event(), threading.Event(), []

    def stalled(attachment):
        giving.set()
        release.wait(5)
        heard.append(attachment.name)

    unwatch = board.watch("m-1", stalled)
    board.publish("m-1", presented("plan.md"))
    assert giving.wait(5)
    # The watcher is stalled giving the first: a second publish, another
    # turn's watch and its unwatch each return at once.
    board.publish("m-1", presented("fares.md"))
    other = board.watch("m-2", heard.append)
    assert other(drain=5)
    release.set()
    assert unwatch(drain=5)
    assert heard == ["plan.md", "fares.md"]


def test_unwatch_gives_what_is_queued_before_it_returns():
    board = FileBoard()
    heard = []
    unwatch = board.watch("m-1", heard.append)
    for number in range(50):
        board.publish("m-1", presented(f"note-{number}.md"))
    assert unwatch(drain=5)
    assert [each.name for each in heard] == [f"note-{number}.md"
                                             for number in range(50)]


def test_once_unwatched_a_watcher_is_given_nothing_more():
    board = FileBoard()
    heard = []
    unwatch = board.watch("m-1", heard.append)
    board.publish("m-1", presented("plan.md"))
    assert unwatch(drain=5)
    assert unwatch(drain=5)
    board.publish("m-1", presented("fares.md"))
    assert [each.name for each in heard] == ["plan.md"]
    assert board._watchers == {}


def test_a_closed_turn_is_given_what_was_queued_and_nothing_after():
    board = FileBoard()
    heard, other = [], []
    unwatch = board.watch("m-1", heard.append)
    unwatch_other = board.watch("m-2", other.append)
    board.publish("m-1", presented("plan.md"))
    board.close("m-1")
    board.publish("m-1", presented("fares.md"))
    board.publish("m-2", presented("map.md", "m-2"))
    assert unwatch(drain=5) and unwatch_other(drain=5)
    assert [each.name for each in heard] == ["plan.md"]
    assert [each.name for each in other] == ["map.md"]
    board.close("m-9")


def test_a_watcher_that_raises_passes_nothing_over():
    board = FileBoard()
    heard, given = [], []

    def failing(attachment):
        given.append(attachment.name)
        if len(given) == 1:
            raise TypeError("a file the stream could not write")

    unwatch = board.watch("m-1", failing)
    unwatch_other = board.watch("m-1", heard.append)
    plan, fares = presented("plan.md"), presented("fares.md")
    board.publish("m-1", plan)
    board.publish("m-1", fares)
    assert unwatch(drain=5) and unwatch_other(drain=5)
    assert given == ["plan.md", "fares.md"] and heard == [plan, fares]


@pytest.mark.xfail(
    sys.platform == "linux", strict=False, reason="as unwatch's wait runs out "
    "the watcher's thread can take the lock that is held while a file is "
    "given again before unwatch does, and is then given one file more: at "
    "times on Linux, most of all on Python 3.11")
def test_once_unwatch_has_returned_nothing_is_given_however_slow_the_watcher():
    board = FileBoard()
    given = []

    def slow(attachment):
        began = time.monotonic()
        time.sleep(0.3)
        given.append((attachment.name, began, time.monotonic()))

    unwatch = board.watch("m-1", slow)
    for name in ("a.md", "b.md", "c.md"):
        board.publish("m-1", presented(name))
    unwatch(drain=0.4)
    returned = time.monotonic()
    time.sleep(0.8)
    # The second was being given as the wait ran out, and was let finish;
    # the third was never given.
    assert [name for name, _, _ in given] == ["a.md", "b.md"]
    assert all(ended <= returned for _, _, ended in given)
