"""What a message quotes (theophilus.quotes): what a quote is and how many a
message may have, who hears it, and what the agent is told. Two panels are
made up as the test runs, each with an ID and a title that nobody has said
and a row in the table: the things of one have a revision, as a question
has, and those of the other have none, as a book has. And a row that fails,
in each way a row can, which costs neither the message nor another row."""

import secrets
from datetime import datetime, timedelta, timezone

import pytest

from theophilus.quotes import (
    MOST_QUOTES,
    WHAT_THEY_ARE,
    Quote,
    Quotes,
    Row,
)

AT = datetime(2026, 12, 24, 9, 30, tzinfo=timezone(timedelta(hours=8)))


def drawn():
    """A word that nobody has said."""
    return f"x{secrets.token_hex(6)}"


class Panel:
    """A panel whose things may be quoted: there holds each thing that is
    there, by its number, with its revision, or with None where the panel's
    things have none. It keeps each call of hear."""

    def __init__(self, revised, there):
        self.id, self.title = drawn(), f"{drawn()} {drawn()}"
        self.revised, self.there = revised, there
        self.heard = []

    def hear(self, quoted, message, at):
        self.heard.append((dict(quoted), message, at))
        return {number: self.there[number] == revision
                for number, revision in quoted.items()
                if number in self.there}


@pytest.fixture
def asking():
    return Panel(True, {1: 1, 4: 3, 6: 2})


@pytest.fixture
def shelf():
    return Panel(False, {1: None, 12: None})


@pytest.fixture
def quotes(asking, shelf):
    # Another panel has a title, and no row: nobody hears its quotes.
    return Quotes({panel.id: Row(panel.hear, panel.revised)
                   for panel in (asking, shelf)},
                  {asking.id: asking.title, shelf.id: shelf.title,
                   "deaf": "Deaf"})


def quote(panel, number, **revision):
    """A quote as a message has it."""
    return {"panel": getattr(panel, "id", panel), "number": number,
            **revision}


# What a quote is.


def test_the_quotes_of_a_message_are_read_in_its_order(quotes, asking, shelf):
    assert quotes.read([quote(shelf, 12), quote(asking, 4, revision=3),
                        quote("deaf", 2), quote(asking, 1, revision=1)]) == (
        Quote(shelf.id, 12), Quote(asking.id, 4, 3), Quote("deaf", 2),
        Quote(asking.id, 1, 1))


def test_a_thing_that_has_a_revision_is_not_quoted_without_it(quotes, asking,
                                                              shelf):
    assert quotes.read([quote(asking, 4)]) is None
    assert quotes.read([quote(shelf, 12), quote(asking, 4)]) is None
    # One that has none is, and so is one of a panel nobody hears for.
    assert quotes.read([quote(shelf, 12)]) == (Quote(shelf.id, 12),)
    assert quotes.read([quote(drawn(), 12)]) is not None


def test_a_revision_of_a_thing_that_has_none_is_not_read(quotes, shelf):
    assert quotes.read([quote(shelf, 12, revision=7),
                        quote("deaf", 1, revision=7)]) == (
        Quote(shelf.id, 12, None), Quote("deaf", 1, None))


@pytest.mark.parametrize("value", [0, -1, 1.5, 1.0, "1", True, False, None,
                                   [1], {}], ids=repr)
@pytest.mark.parametrize("member", ["number", "revision"])
@pytest.mark.parametrize("whose", ["asking", "shelf", "deaf"])
def test_a_number_and_a_revision_are_whole_from_1_for_any_panel(
        quotes, whose, member, value, request):
    panel = whose if whose == "deaf" else request.getfixturevalue(whose)
    whole = quote(panel, 4, revision=3)
    assert quotes.read([whole]) is not None
    assert quotes.read([{**whole, member: value}]) is None


@pytest.mark.parametrize("given", [
    None, [], {}, "queue", 4, True, [None], ["queue"], [4], [[]], [{}],
    {"panel": "deaf", "number": 1}, [{"number": 1}], [{"panel": "deaf"}],
    [{"panel": None, "number": 1}], [{"panel": 4, "number": 1}],
    [{"panel": ["deaf"], "number": 1}],
    [{"panel": "deaf", "number": 1, "text": "Which night?"}],
    [{"panel": "deaf", "number": 1}, None]], ids=repr)
def test_what_is_of_any_other_shape_is_no_quotes(quotes, given):
    assert quotes.read(given) is None


def test_a_message_quotes_ten_things_at_most_and_none_of_them_twice(
        quotes, asking, shelf):
    ten = [quote(shelf, number) for number in range(1, 11)]
    assert MOST_QUOTES == 10
    assert len(quotes.read(ten)) == 10
    assert quotes.read([*ten, quote(shelf, 11)]) is None
    # Whatever the revision, and whether or not anybody hears it.
    assert quotes.read([quote(asking, 4, revision=3),
                        quote(asking, 4, revision=2)]) is None
    assert quotes.read([quote("deaf", 1), quote("deaf", 1)]) is None
    # One number of two panels is two things.
    assert quotes.read([quote(asking, 1, revision=1), quote(shelf, 1)])


def test_what_they_are_is_said_in_one_place():
    assert WHAT_THEY_ARE == (
        "quotes, if the message has any, is a list of 1 to 10 objects, no "
        "two of one panel and number, each with panel, a panel's ID, a "
        "string; number, which thing of the panel, a whole number from 1; "
        "revision, the thing's own as the user was shown it, a whole number "
        "from 1, which a thing that can be answered needs and any other may "
        "leave out; and no other member.")


# Who hears them, and what the agent is told.


def test_each_panel_hears_its_own_all_at_once_at_the_messages_time(
        quotes, asking, shelf):
    quotes.hear(quotes.read([
        quote(asking, 4, revision=3), quote(shelf, 12, revision=9),
        quote(asking, 1, revision=1)]), "m-1", AT)
    assert asking.heard == [({4: 3, 1: 1}, "m-1", AT)]
    assert shelf.heard == [({12: None}, "m-1", AT)]
    # A panel none of whose things is quoted hears nothing.
    quotes.hear(quotes.read([quote(shelf, 1)]), "m-2", AT)
    assert len(asking.heard) == 1 and len(shelf.heard) == 2


def test_the_agent_is_told_each_by_its_title_in_the_messages_order(
        quotes, asking, shelf):
    assert quotes.hear(quotes.read([
        quote(asking, 6, revision=1), quote(shelf, 12),
        quote(asking, 4, revision=3)]), "m-1", AT) == (
        "Added by Theophilus, not written by the user. This message quotes:\n"
        f"{asking.title}, item 6, which changed after it was quoted\n"
        f"{shelf.title}, item 12\n"
        f"{asking.title}, item 4")


def test_what_nobody_hears_and_what_is_gone_are_passed_over(quotes, asking,
                                                            shelf):
    gone = [quote("deaf", 1), quote(drawn(), 1), quote(asking, 5, revision=1),
            quote(shelf, 2)]
    told = quotes.hear(quotes.read([*gone, quote(shelf, 1)]), "m-1", AT)
    assert told.splitlines()[1:] == [f"{shelf.title}, item 1"]
    # With nothing left there is nothing to tell, not even who added it.
    assert quotes.hear(quotes.read(gone), "m-1", AT) == ""


def test_a_message_that_quotes_nothing_is_heard_by_nobody(quotes, asking,
                                                          shelf):
    assert quotes.hear((), "m-1", AT) == ""
    assert asking.heard == shelf.heard == []


def test_a_row_of_a_panel_that_is_not_defined_is_named_as_the_table_is_made():
    with pytest.raises(ValueError, match=(
            "the table of what hears a message's quotes has a row for "
            "'nobody', and no panel of that ID is defined")):
        Quotes({"nobody": Row(lambda *given: {}, False)}, {"shelf": "S"})


# A row that fails.


class Faulty(Panel):
    """A panel whose row fails: it raises what fault is, or answers with
    it."""

    def __init__(self, fault):
        super().__init__(False, {})
        self.fault = fault

    def hear(self, *given):
        super().hear(*given)
        if isinstance(self.fault, BaseException):
            raise self.fault
        return self.fault


class Unreadable(dict):
    """A mapping that cannot be read."""

    def values(self):
        raise RuntimeError("quillmoss")


@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
@pytest.mark.parametrize("fault, kind", [
    (RuntimeError("quillmoss"), RuntimeError), (KeyError(7), KeyError),
    (OSError(28, "No space left on device"), OSError),
    (AssertionError(), AssertionError), (None, TypeError), (True, TypeError),
    ([7], TypeError), ("7", TypeError), ({7: None}, TypeError),
    ({7: 1}, TypeError), ({7: "yes"}, TypeError),
    (Unreadable({7: True}), RuntimeError)], ids=repr)
def test_a_row_that_fails_is_told_of_and_costs_no_other_its_quotes(
        asking, fault, kind, first):
    faulty, told = Faulty(fault), []
    rows = [faulty, asking] if first else [asking, faulty]
    quotes = Quotes({panel.id: Row(panel.hear, panel.revised)
                     for panel in rows},
                    {panel.id: panel.title for panel in rows},
                    lambda panel, error: told.append((panel, type(error))))
    sent = {faulty.id: quote(faulty, 7), asking.id: quote(asking, 4,
                                                          revision=3)}
    assert quotes.hear(quotes.read([sent[panel.id] for panel in rows]),
                       "m-1", AT) == (
        "Added by Theophilus, not written by the user. This message quotes:\n"
        f"{asking.title}, item 4")
    assert (faulty.heard, asking.heard) == (
        [({7: None}, "m-1", AT)], [({4: 3}, "m-1", AT)])
    assert told == [(faulty.id, kind)]
    # Alone, it leaves nothing to tell.
    assert quotes.hear(quotes.read([sent[faulty.id]]), "m-1", AT) == ""


@pytest.mark.parametrize("first", [True, False], ids=["before", "after"])
def test_each_row_is_told_that_a_message_has_no_reply_whatever_another_does(
        first):
    log = []

    def failing():
        raise RuntimeError("quillmoss")

    def hears(panel):
        return lambda things, *given: log.append(f"{panel} hears") or {
            number: True for number in things}
    rows = [("faulty", Row(hears("faulty"), False, failing)),
            ("asking", Row(hears("asking"), True,
                           lambda: log.append("asking looks"))),
            # And one that has nothing to undo then.
            ("shelf", Row(hears("shelf"), False))]
    table = dict(rows if first else rows[::-1])
    quotes = Quotes(
        table, dict.fromkeys(table, "A panel"),
        failed=lambda panel, error: log.append(f"{panel} failed"),
        unchecked=lambda panel, error: log.append(
            f"{panel} unchecked: {type(error).__name__}"))
    quotes.unanswered()
    looked = {"asking looks", "faulty unchecked: RuntimeError"}
    assert set(log) == looked and len(log) == 2
    # And as each message is heard, one that quotes nothing among them.
    log.clear()
    assert quotes.hear((), "m-1", AT) == ""
    assert set(log) == looked and len(log) == 2
    # Before any row hears its quotes, which the one that failed then does.
    log.clear()
    told = quotes.hear(quotes.read([
        quote("faulty", 1), quote("asking", 1, revision=1)]), "m-1", AT)
    assert told.count("A panel, item 1") == 2
    assert set(log[:2]) == looked
    assert log[2:] == ["faulty hears", "asking hears"]
