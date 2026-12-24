"""Full-text search in FTS5: the words of a search as an expression, and
where they stand in one text."""

from collections.abc import Iterator, Sequence
from contextlib import closing

from palace.outbound.sqlite import driver, schema
from palace.ports.db import Gone

# How far back a part's edge looks for white space, in characters, so that a
# part does not begin or end inside a word.
_BACK = 100

# What highlight puts round a word it finds. Neither is in the text it is
# given, where each is written as a space, as the tokenizer reads it.
_OPEN, _CLOSE = "\x01", "\x02"
_SPACED = str.maketrans("\x00\x01\x02", "   ")


def expression(words: Sequence[str]) -> str:
    """The FTS5 expression that matches any of the words. Each is quoted, so
    that FTS5 reads nothing in it as its own syntax, and takes a word with
    punctuation in it as its parts, side by side."""
    return " OR ".join('"' + word.replace("\x00", " ").replace('"', '""')
                       + '"' for word in words)


def places(texts: Sequence[str], words: Sequence[str], most: int,
           seconds: float, gone: Gone) -> list[list[tuple[int, int]]]:
    """Where the words stand in each text, by the index's own tokenizer.

    A text is cut into parts that overlap by half, and the parts are
    searched as records are, in a database in this process's memory alone,
    which is made for the one call and emptied after each text."""
    found = []
    with closing(driver.scratch()) as connection, driver.translated(), \
            driver.ended_after(connection, seconds, gone):
        connection.execute(f"CREATE VIRTUAL TABLE part USING fts5 (text, "
                           f"{schema.TOKENIZE})")
        for text in texts:
            connection.execute("BEGIN")
            connection.executemany(
                "INSERT INTO part (rowid, text) VALUES (?, ?)",
                _parts(text.translate(_SPACED), most))
            best = connection.execute(
                "SELECT rowid - 1, highlight(part, 0, ?, ?) FROM part "
                "WHERE part MATCH ? ORDER BY rank, rowid LIMIT 1",
                (_OPEN, _CLOSE, expression(words))).fetchone()
            connection.execute("ROLLBACK")
            found.append([] if best is None else _marked(*best))
    return found


def _parts(text: str, most: int) -> Iterator[tuple[int, str]]:
    """The parts of a text, each of at most `most` characters, with where
    each starts, counted from 1. Each starts half a part after the one
    before it."""
    start = 0
    while True:
        end = min(start + most, len(text))
        if end < len(text):
            end = _edge(text, end, start + most // 2)
        yield start + 1, text[start:end]
        if end == len(text):
            return
        start = _edge(text, start + most // 2, start + 1)


def _edge(text: str, place: int, least: int) -> int:
    """The nearest place at or before place, and not before least, that has
    white space on either side; place itself when there is none close by."""
    for edge in range(place, max(least, place - _BACK) - 1, -1):
        if text[edge].isspace() or text[edge - 1].isspace():
            return edge
    return place


def _marked(start: int, highlighted: str) -> list[tuple[int, int]]:
    """Where the marked words of a part stand in the text the part is from,
    whose first character is at start."""
    places, place, opened = [], start, start
    for character in highlighted:
        if character == _OPEN:
            opened = place
        elif character == _CLOSE:
            places.append((opened, place))
        else:
            place += 1
    return places
