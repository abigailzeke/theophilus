"""The notice board: each notice numbered, given to every listener open in
order and once, the limit on listeners and on what one may hold, and the
closing (src/theophilus/notices.py)."""

import threading
import time

from theophilus.notices import (
    BEHIND,
    CLOSED,
    HELD,
    REPLACED,
    STOPPING,
    STREAMS,
    NoticeBoard,
)
from theophilus.ports.notices import KINDS


def test_the_numbers_grow_by_one_from_the_first():
    board = NoticeBoard(first=41)
    assert board.number() == 41
    assert [board.announce(kind) for kind in KINDS] == \
        list(range(42, 42 + len(KINDS)))
    assert board.number() == 41 + len(KINDS)


def test_a_boards_first_number_is_the_time_it_is_made_in_milliseconds():
    assert NoticeBoard(clock=lambda: 1765555200.25).number() == 1765555200250
    earlier = NoticeBoard()
    time.sleep(0.01)
    assert NoticeBoard().number() > earlier.number()


def test_a_listener_has_every_notice_after_it_opened_in_order_once():
    board = NoticeBoard(first=0)
    board.announce("names")
    listener = board.listen()
    assert listener.since == 1
    board.announce("message")
    board.announce("reply_ended")
    assert listener.next(0) == (2, "message")
    assert listener.next(0) == (3, "reply_ended")
    assert listener.next(0.05) is None


def test_a_listener_waits_for_the_next_notice():
    board = NoticeBoard(first=0)
    listener = board.listen()
    threading.Timer(0.05, board.announce, ("session",)).start()
    began = time.monotonic()
    assert listener.next(5) == (1, "session")
    assert time.monotonic() - began < 1


def test_a_kind_the_port_does_not_name_is_not_announced_and_never_raises():
    board = NoticeBoard(first=0)
    listener = board.listen()
    assert board.announce("everything") == 0
    assert board.announce(None) == 0
    assert board.number() == 0
    assert listener.next(0) is None


def test_past_the_limit_the_oldest_listener_is_closed_as_replaced():
    board = NoticeBoard(first=0, streams=2)
    oldest, middle = board.listen(), board.listen()
    board.announce("names")
    newest = board.listen()
    assert oldest.next(0) == (1, "names")
    assert oldest.next(0) == REPLACED and oldest.ended == REPLACED
    assert middle.ended is None and newest.ended is None
    assert board.open() == 2
    board.announce("settings")
    assert newest.next(0) == (2, "settings")


def test_the_stated_limits():
    assert (STREAMS, HELD) == (16, 256)


def test_a_listener_that_falls_too_far_behind_is_closed_and_holds_nothing():
    board = NoticeBoard(first=0, held=3)
    listener = board.listen()
    other = board.listen()
    for _ in range(4):
        board.announce("memory")
    assert listener.next(0) == BEHIND
    assert board.open() == 0
    assert other.ended == BEHIND
    board.announce("names")
    assert listener.next(0) == BEHIND


def test_announcing_never_waits_on_a_listener_nobody_reads():
    board = NoticeBoard(first=0)
    listeners = [board.listen() for _ in range(STREAMS)]
    began = time.monotonic()
    for _ in range(10000):
        board.announce("memory")
    assert time.monotonic() - began < 1
    assert all(listener.ended == BEHIND for listener in listeners)


def test_closing_ends_every_listener_and_every_later_one():
    board = NoticeBoard(first=0)
    listener = board.listen()
    board.announce("names")
    board.close()
    assert listener.next(0) == (1, "names")
    assert listener.next(0) == STOPPING
    later = board.listen()
    assert later.ended == STOPPING and later.since == 1
    assert board.announce("message") == 2
    assert board.open() == 0


def test_a_listener_left_is_let_go_of():
    board = NoticeBoard(first=0)
    listener = board.listen()
    board.leave(listener)
    assert listener.ended == CLOSED and board.open() == 0
    board.announce("names")
    assert listener.next(0) == CLOSED


def test_a_waiting_listener_is_woken_as_it_is_closed():
    board = NoticeBoard(first=0)
    listener = board.listen()
    threading.Timer(0.05, board.close).start()
    began = time.monotonic()
    assert listener.next(5) == STOPPING
    assert time.monotonic() - began < 1
