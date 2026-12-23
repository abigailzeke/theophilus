"""Full-text search in FTS5: the words of a search as an expression, and
where they stand in one text."""

import threading
from collections.abc import Iterator, Sequence

from palace.outbound.sqlite import driver, schema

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


class Places:
    """Finds where words stand in a text, by the index's own tokenizer.

    The text is cut into parts that overlap by half, and the parts are
    searched as records are, in a database in memory that is emptied after
    each search."""

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._connection = driver.scratch()
        self._connection.execute(
            f"CREATE VIRTUAL TABLE part USING fts5 (text, "
            f"{schema.TOKENIZE})")

    def places(self, text: str, words: Sequence[str],
               most: int) -> list[tuple[int, int]]:
        execute = self._connection.execute
        with self._guard:
            execute("BEGIN")
            try:
                self._connection.executemany(
                    "INSERT INTO part (rowid, text) VALUES (?, ?)",
                    _parts(text.translate(_SPACED), most))
                best = execute(
                    "SELECT rowid - 1, highlight(part, 0, ?, ?) FROM part "
                    "WHERE part MATCH ? ORDER BY rank, rowid LIMIT 1",
                    (_OPEN, _CLOSE, expression(words))).fetchone()
            finally:
                execute("ROLLBACK")
        return [] if best is None else _marked(*best)

    def close(self) -> None:
        with self._guard:
            self._connection.close()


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
