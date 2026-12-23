"""LatestSubagents: the latest list of subagents, as a provider hands it
over, held whole with its session, each title and step one line of plain
text, and each change announced once it is held, by its kind alone. And
what the module knows of the package."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeNotices
from test_boundaries import KNOWN, imports, is_standard
from theophilus.panel_blocks import LINE_LENGTH, is_line
from theophilus.ports.notices import KINDS, SUBAGENTS
from theophilus.ports.provider import DONE, STOPPED, WORKING, Subagent
from theophilus.subagents import LatestSubagents

AT = datetime(2026, 12, 23, 20, tzinfo=timezone.utc)
READING = Subagent("a-1", "Read the notes", "Reading plan.md", WORKING, AT)
READ = Subagent("a-1", "Read the notes", "Reading plan.md", DONE, AT,
                AT + timedelta(minutes=2))
NESTED = Subagent("a-2", "Count the days", None, STOPPED, AT,
                  AT + timedelta(minutes=1), parent="a-1")


@pytest.fixture
def notices():
    return FakeNotices()


@pytest.fixture
def latest(notices):
    return LatestSubagents(notices)


def test_before_any_run_has_started_one_there_is_none(latest, notices):
    assert latest.read() == (None, ())
    assert notices.kinds == []


def test_the_last_list_handed_over_is_the_one_held_whole(latest):
    latest.hold("s-1", (READING,))
    assert latest.read() == ("s-1", (READING,))
    latest.hold("s-1", (READ, NESTED))
    assert latest.read() == ("s-1", (READ, NESTED))
    latest.hold("s-2", (READING,))
    assert latest.read() == ("s-2", (READING,))


def test_each_change_is_announced_by_its_kind_once_it_is_held(latest,
                                                              notices):
    held = []
    notices.watch(lambda kind: held.append((kind, latest.read())))
    latest.hold("s-1", (READING,))
    latest.hold("s-1", (READ,))
    assert held == [(SUBAGENTS, ("s-1", (READING,))),
                    (SUBAGENTS, ("s-1", (READ,)))]
    assert SUBAGENTS == "subagents" and SUBAGENTS in KINDS


def test_an_announcement_that_fails_never_fails_the_holding():
    class Broken:
        def announce(self, kind):
            raise RuntimeError("the board has gone")

    latest = LatestSubagents(Broken())
    latest.hold("s-1", (READING,))
    assert latest.read() == ("s-1", (READING,))


@pytest.mark.parametrize("words, shown", [
    ("Read  the\nnotes\t", "Read the notes"),
    ("Read \x1b[31mthe\u202enotes\u2028", "Read [31mthe notes"),
    ("half \ud800 a pair", "half a pair"),
    ("x" * 5000, "x" * (LINE_LENGTH - 1) + "…"),
], ids=["white space", "marks that turn or colour text", "a surrogate",
        "too long"])
def test_a_title_and_a_step_are_each_one_line_of_plain_text(latest, words,
                                                            shown):
    latest.hold("s-1", (Subagent("a-1", words, words, WORKING, AT),))
    [held] = latest.read()[1]
    assert (held.title, held.step) == (shown, shown)
    assert is_line(held.title) and json.dumps(held.title)


def test_words_that_leave_nothing_to_read_are_no_title_and_no_step(latest):
    latest.hold("s-1", (Subagent("a-1", " \n", "\x00 ", WORKING, AT),))
    [held] = latest.read()[1]
    assert (held.title, held.step) == ("", None)


def test_it_knows_the_two_ports_and_what_a_line_of_plain_text_is():
    name = "theophilus.subagents"
    known = {module for module in imports(
        name, KNOWN[name].read_text(encoding="utf-8"))
        if not is_standard(module)}
    assert known == {"theophilus.ports.notices", "theophilus.ports.provider",
                     "theophilus.panel_blocks"}
