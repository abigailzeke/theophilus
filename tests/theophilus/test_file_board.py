"""The file board: each file presented in a turn, given to the watchers of
that turn alone, at once and in order; nothing after unwatch; a watcher
that raises passes nothing over to the others or to the presenting."""

import threading
from datetime import datetime, timezone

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
    board.watch("m-1", heard.append)
    board.watch("m-2", other.append)
    plan, fares = presented("plan.md"), presented("fares.md")
    board.publish("m-1", plan)
    board.publish("m-1", fares)
    assert heard == [plan, fares] and other == []


def test_every_watcher_of_a_turn_is_given_it():
    board = FileBoard()
    first, second = [], []
    board.watch("m-1", first.append)
    board.watch("m-1", second.append)
    plan = presented("plan.md")
    board.publish("m-1", plan)
    assert first == second == [plan]


def test_a_file_for_a_turn_nobody_watches_goes_nowhere():
    board = FileBoard()
    board.publish("m-1", presented("plan.md"))
    heard = []
    board.watch("m-1", heard.append)
    assert heard == []


def test_once_unwatched_a_watcher_is_given_nothing_more():
    board = FileBoard()
    heard = []
    unwatch = board.watch("m-1", heard.append)
    board.publish("m-1", presented("plan.md"))
    unwatch()
    unwatch()
    board.publish("m-1", presented("fares.md"))
    assert [each.name for each in heard] == ["plan.md"]
    assert board._watchers == {}


def test_a_watcher_that_raises_passes_nothing_over():
    board = FileBoard()
    heard = []

    def failing(attachment):
        raise OSError("the stream has gone")

    board.watch("m-1", failing)
    board.watch("m-1", heard.append)
    plan = presented("plan.md")
    board.publish("m-1", plan)
    assert heard == [plan]


def test_unwatch_waits_for_a_file_being_given():
    board = FileBoard()
    giving, release, done = threading.Event(), threading.Event(), []

    def slow(attachment):
        giving.set()
        release.wait(5)
        done.append(attachment.name)

    unwatch = board.watch("m-1", slow)
    publisher = threading.Thread(
        target=board.publish, args=("m-1", presented("plan.md")))
    publisher.start()
    assert giving.wait(5)
    unwatching = threading.Thread(target=unwatch)
    unwatching.start()
    unwatching.join(0.2)
    assert unwatching.is_alive() and done == []
    release.set()
    unwatching.join(5)
    publisher.join(5)
    assert done == ["plan.md"] and not unwatching.is_alive()
