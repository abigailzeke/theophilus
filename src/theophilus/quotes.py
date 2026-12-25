"""What a message of the user's quotes: things of the dashboard's panels,
each by its panel's ID and its number there, as a question the user answers.

A quote is on the wire beside the message's text, whose lines hold the words
of what is quoted for whoever reads the message; the server does not read
those lines, and the memory keeps no quote. A thing that can be answered has
a revision, a number that goes up as the thing changes, and its quote says on
which the user answered it, so that an answer to what has changed meanwhile
is not taken for an answer to what is there now (optimistic concurrency, as
If-Match is in HTTP). A thing that is only spoken of has none.

What the quotes of a panel mean is that panel's own. A table, which the
composition root makes, has a Row for each panel whose things may be quoted:
what hears for it, whether its things have a revision, and what is told that
a message may have ended with no reply, for a panel in which what a quote
did stands only with its message. This module holds what a quote is, how many a
message may have, the walk of the table and the words the agent is told, and
names no panel.

A quote that is not of the form is refused before anything is done with its
message. Any other never costs the user the message: one of a panel with no
row, and one of a thing that is gone, is passed over, and the agent is told
nothing of it. So are those of a row that fails: each row is walked by
itself, and one that raises, or that answers with what is no answer, is told
to failed and taken as one that heard nothing, and the walk goes on to the
next. One that raises as it is told that a message may have no reply had
heard its quotes, so that is told to unchecked, and is no failure to hear.

Two limits are known. The walk is over before the provider is given the
message, and nothing bounds it: a row that is slow holds the reply up, and
one that never returns holds the turn, which no limit on a run's silence
sees. And the words the agent is told stand in one text with the user's own,
who can write the same: that marks nothing in a panel, which hears the
quotes and never the text."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from theophilus.panel_blocks import is_number

# The most things a message quotes.
MOST_QUOTES = 10

# What quotes are, for whoever sent some that are not of the form.
WHAT_THEY_ARE = (
    f"quotes, if the message has any, is a list of 1 to {MOST_QUOTES} "
    "objects, no two of one panel and number, each with panel, a panel's ID, "
    "a string; number, which thing of the panel, a whole number from 1; "
    "revision, the thing's own as the user was shown it, a whole number from "
    "1, which a thing that can be answered needs and any other may leave "
    "out; and no other member.")

# What begins whatever the agent is told beside a message: who wrote the
# lines, since they stand under the user's words.
ADDED = "Added by Theophilus, not written by the user."

# What the agent is told of the things a message quotes: a line for each
# thing, by its panel's title and its number, and that it had changed where it
# had.
QUOTING = f"{ADDED} This message quotes:"
LINE = "{title}, item {number}"
CHANGED = ", which changed after it was quoted"

# What hears the quotes of a panel: given all of one message's, each thing's
# number with the revision it was quoted at, or None for a panel whose things
# have none, and the message's conversation ID and its time, returns, for each
# thing that is there, by its number, whether it was taken, or had changed
# since it was quoted. It raises nothing for a panel that cannot be read or
# written, and says nothing of its things.
Hear = Callable[[Mapping[int, Any], str, datetime], Mapping[int, bool]]


@dataclass(frozen=True)
class Quote:
    """A thing quoted: the ID of its panel, its number there, and the
    revision the user was shown, or None where it has none."""
    panel: str
    number: int
    revision: int | None = None


@dataclass(frozen=True)
class Row:
    """What the table holds of a panel: what hears its quotes; whether its
    things have a revision, which each quote of one then gives; and what is
    told that a message may have ended with no reply, which does nothing for
    a panel that undoes nothing then."""
    hear: Hear
    revised: bool
    unanswered: Callable[[], None] = lambda: None


class Quotes:
    """The quotes of messages, read and heard by table, a Row for each panel
    whose things may be quoted, by the panel's ID. titles holds the title of
    each panel of table, by which the agent is told of it: a row of a panel
    that has none raises ValueError, which names the row. failed is told of
    each row that failed as it heard its quotes, by its panel's ID, with what
    it raised; and unchecked of each that failed as it was told that a
    message may have no reply. Neither raises."""

    def __init__(self, table: Mapping[str, Row], titles: Mapping[str, str],
                 failed: Callable[[str, Exception], None] =
                 lambda panel, error: None,
                 unchecked: Callable[[str, Exception], None] =
                 lambda panel, error: None) -> None:
        for panel in table:
            if panel not in titles:
                raise ValueError(f"the table of what hears a message's "
                                 f"quotes has a row for {panel!r}, and no "
                                 f"panel of that ID is defined")
        self._table = dict(table)
        self._titles = {panel: titles[panel] for panel in table}
        self._failed = failed
        self._unchecked = unchecked

    def read(self, given: Any) -> tuple[Quote, ...] | None:
        """Return the quotes of a message, whose member for them is given, in
        its order; or None for what is not of the form WHAT_THEY_ARE says, a
        quote with no revision of a thing that has one among them. A revision
        of a thing that has none, or of a panel with no row, is held to its
        form and left out."""
        if not isinstance(given, list) or \
                not 1 <= len(given) <= MOST_QUOTES or \
                not all(self._is_quote(each) for each in given):
            return None
        quotes = tuple(
            Quote(each["panel"], each["number"],
                  each["revision"] if self._revised(each["panel"]) else None)
            for each in given)
        things = {(quote.panel, quote.number) for quote in quotes}
        return quotes if len(things) == len(quotes) else None

    def hear(self, quotes: Sequence[Quote], message: str,
             at: datetime) -> str:
        """Have each panel hear its quotes of a message, all at once, by the
        message's conversation ID and at its time, and return what the agent
        is told of them: QUOTING, and a line for each thing that is there, in
        the message's order. "" where there is none. Raises nothing that a
        row does.

        Before that, whether or not the message quotes anything, each row is
        told that a message before it may have ended with no reply: one that
        could not undo then what a quote did does so now, and hears nothing
        on top of it."""
        self.unanswered()
        quoted: dict[str, dict[int, int | None]] = {}
        for quote in quotes:
            if quote.panel in self._table:
                quoted.setdefault(quote.panel, {})[quote.number] = \
                    quote.revision
        taken = {(panel, number): each for panel, things in quoted.items()
                 for number, each in
                 self._heard(panel, things, message, at).items()}
        lines = [LINE.format(title=self._titles[quote.panel],
                             number=quote.number) +
                 ("" if taken[quote.panel, quote.number] else CHANGED)
                 for quote in quotes
                 if (quote.panel, quote.number) in taken]
        return "\n".join([QUOTING, *lines]) if lines else ""

    def unanswered(self) -> None:
        """Tell each row that a message has ended with no reply, or may have:
        as one ends with none, as the next is heard, and as the server starts,
        for one that a crash cut off. It is not told which: what it quoted is
        kept nowhere but in what a row kept of it. Raises nothing that a row
        does."""
        for panel, row in self._table.items():
            try:
                row.unanswered()
            except Exception as error:
                self._unchecked(panel, error)

    def _heard(self, panel: str, things: Mapping[int, Any], message: str,
               at: datetime) -> dict[int, bool]:
        """What the row of panel answers of its things quoted; or nothing,
        for one that failed."""
        try:
            return _answer(self._table[panel].hear(things, message, at))
        except Exception as error:
            self._failed(panel, error)
            return {}

    def _is_quote(self, given: Any) -> bool:
        """Whether given is of the form of one quote."""
        if not isinstance(given, dict) or \
                not {"panel", "number"} <= set(given) <= \
                {"panel", "number", "revision"} or \
                not isinstance(given["panel"], str) or \
                not is_number(given["number"]):
            return False
        return is_number(given["revision"]) if "revision" in given \
            else not self._revised(given["panel"])

    def _revised(self, panel: str) -> bool:
        """Whether the things of the panel whose ID is panel have a
        revision, as far as the table knows it."""
        return panel in self._table and self._table[panel].revised


def _answer(given: Any) -> dict[int, bool]:
    """What a row answered, of the form Hear says. Raises TypeError for what
    is no answer."""
    if not isinstance(given, Mapping) or \
            not all(isinstance(taken, bool) for taken in given.values()):
        raise TypeError("a row answers whether each thing was taken, by its "
                        "number")
    return dict(given)
