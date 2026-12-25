"""A write that is sent twice, whichever tool it is of: Once does it once, by
its caller's own ID of the call, and tells the second so, with the numbers
that the first came to and none of its words."""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier

import pytest

from hudson.core.once import Came, Once
from hudson.core.tool import Refused
from hudson.outbound.sqlite import SqliteStore
from support import STORE_KEY, as_it_lies
from test_boundaries import HUDSON

SAVE, REMOVE = "save", "remove"
TOLD = {"already": (
    "This change was made when the same call came before, and was not made "
    "again. The numbers are as it left them. Read it for what it says now.")}


@pytest.fixture
def once(store):
    return Once(store.part("a tool"))


def write(once, asked, call, operation=SAVE):
    """A write that adds a word to those there are, and gives them as they
    were."""
    def change(writing):
        was = writing.record(1)
        words = was.held["words"] if was else []
        kept = writing.put(1, {"words": [*words, asked["word"]]})
        return Came({"revision": kept.revision}, {"was": words})
    return once.write(operation, asked, call, change)


def words(once):
    with once.reading() as reading:
        record = reading.record(1)
    return record.held["words"] if record else []


def test_it_is_done_once_in_turn(once):
    assert write(once, {"word": "a"}, "toolu_1") == {"revision": 1, "was": []}
    write(once, {"word": "b"}, "toolu_2")
    for _ in range(2):
        assert write(once, {"word": "a"}, "toolu_1") == {"revision": 1,
                                                         **TOLD}
    assert words(once) == ["a", "b"]


def test_one_with_no_id_is_done_each_time(once):
    for _ in range(2):
        write(once, {"word": "a"}, None)
    assert words(once) == ["a", "a"]


@pytest.mark.parametrize("operation, asked", [
    (SAVE, {"word": "b"}), (REMOVE, {"word": "a"}), (REMOVE, {"word": "b"})])
def test_an_id_that_comes_again_for_something_else_is_refused(
        once, clock, operation, asked):
    """Other arguments or another operation, so that a client which gives one
    ID twice is not told that what it asks now was done."""
    write(once, {"word": "a"}, "toolu_1")
    with pytest.raises(Refused) as told:
        write(once, asked, "toolu_1", operation)
    assert str(told.value) == (
        "This call has the ID of an earlier one, which asked for something "
        "else and was carried out, so this one was not. Nothing was changed "
        "by it. Send it as a new call, with an ID of its own.")
    assert words(once) == ["a"]
    # The first is still known, and the other is done as what it says.
    assert "already" in write(once, {"word": "a"}, "toolu_1")
    assert "already" not in write(once, asked, "toolu_2", operation)
    # An ID counts for its ten minutes, and then it is anybody's.
    clock.pass_(minutes=10)
    assert write(once, {"word": "c"}, "toolu_1")["revision"] == 3


def test_one_that_was_refused_was_not_carried_out(once):
    def refused(writing):
        writing.put(1, {"words": ["half"]})
        raise Refused("no")
    with pytest.raises(Refused, match="no"):
        once.write(SAVE, {"word": "a"}, "toolu_1", refused)
    assert words(once) == []
    assert write(once, {"word": "a"}, "toolu_1")["revision"] == 1


class Unhurried:
    """A part of the store whose caller, once it has ended a transaction,
    lets the others go first."""

    def __init__(self, part):
        self._part = part
        self.reading = part.reading

    @contextmanager
    def writing(self):
        with self._part.writing() as writing:
            yield writing
        time.sleep(0.05)


def test_it_is_done_once_at_once(store):
    """Eight threads send it together, each through the one store."""
    once = Once(Unhurried(store.part("a tool")))
    together = Barrier(8)

    def one(_):
        together.wait()
        return write(once, {"word": "a"}, "toolu_1")
    with ThreadPoolExecutor(8) as threads:
        answers = list(threads.map(one, range(8)))
    assert sorted("already" in each for each in answers) == \
        [False] + [True] * 7
    assert words(once) == ["a"]


def test_it_is_done_once_within_ten_minutes_and_again_after(once, clock):
    write(once, {"word": "a"}, "toolu_1")
    clock.pass_(minutes=9, seconds=59)
    assert write(once, {"word": "a"}, "toolu_1")["revision"] == 1
    clock.pass_(seconds=1)
    assert write(once, {"word": "a"}, "toolu_1")["revision"] == 2
    # The ten minutes are now counted from this one.
    clock.pass_(minutes=9)
    assert write(once, {"word": "a"}, "toolu_1")["revision"] == 2


def test_what_is_kept_of_it_is_gone_with_its_ten_minutes(once, clock, path):
    """What was asked cannot be guessed at from the file any longer than the
    call is known."""
    write(once, {"word": "314159"}, "toolu_1")
    clock.pass_(minutes=9, seconds=59)
    write(once, {"word": "a"}, None)
    assert b"toolu_1" in as_it_lies(path, STORE_KEY)
    clock.pass_(seconds=1)
    write(once, {"word": "a"}, None)
    assert b"toolu_1" not in as_it_lies(path, STORE_KEY)


def test_it_is_done_once_over_a_store_that_was_opened_again(once, store, path,
                                                            clock):
    write(once, {"word": "a"}, "toolu_1")
    store.close()
    again = SqliteStore(path, lambda: STORE_KEY, clock)
    once = Once(again.part("a tool"))
    assert write(once, {"word": "a"}, "toolu_1") == {"revision": 1, **TOLD}
    clock.pass_(minutes=10)
    assert write(once, {"word": "a"}, "toolu_1")["revision"] == 2
    again.close()


def test_what_another_part_was_answered_is_its_own(store):
    one, other = (Once(store.part(tool)) for tool in ("one", "other"))
    write(one, {"word": "a"}, "toolu_1")
    assert "already" not in write(other, {"word": "b"}, "toolu_1")
    assert (words(one), words(other)) == (["a"], ["b"])


def test_the_rule_stands_in_one_place():
    """Its two sentences and its ten minutes, whichever tools there are, and
    nobody else writes to a part of the store."""
    for part in ("This change was made", "This call has the ID", "minutes=",
                 r"\.writing\(", r"\.answered\(", r"\.answer\("):
        assert [name for name, source in HUDSON.items()
                if re.search(part, source)] == ["hudson.core.once"], part
