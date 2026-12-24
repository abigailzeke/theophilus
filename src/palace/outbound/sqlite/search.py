"""Full-text search in FTS5, over the two indexes that each kind of record
has: the words of a search as an expression for each, one ranking of what
the two find, and where the words stand in one text.

The first index holds a text as it is. The second holds the form that
characters.py gives it, which is empty for most of what is written with
spaces between words. A word in a script written without them is looked for
in the second alone, since the first drops the marks that tell two such words
apart, and any other word in both. For either it is in its plain form."""

from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import closing

from palace.outbound.sqlite import characters, driver, schema
from palace.ports.db import Gone

# How far back a part's edge looks for white space, in characters, so that a
# part does not begin or end inside a word.
_BACK = 100

# What highlight puts round a word it finds. Neither is in the text it is
# given, where each is written as a space, as the tokenizer reads it.
_OPEN, _CLOSE = "\x01", "\x02"
_SPACED = str.maketrans("\x00\x01\x02", "   ")

# The two indexes of the parts of a text, made as those of the records are.
_WHOLE, _BY_CHARACTER = "part_text", "part_characters"


def expressions(words: Sequence[str]) -> tuple[str, str]:
    """The FTS5 expressions that match any of the words, in the first index
    and in the second. One that no word is looked for in has an empty one,
    and is not searched."""
    words = [characters.plain(word) for word in words]
    return (_any_of(word for word in words
                    if not characters.written_without_spaces(word)),
            _any_of(map(characters.looked_for, words)))


def _any_of(words: Iterable[str]) -> str:
    """Each word is quoted, so that FTS5 reads nothing in it as its own
    syntax, and takes a word with punctuation or spaces in it as its parts,
    side by side."""
    return " OR ".join('"' + word.replace("\x00", " ").replace('"', '""')
                       + '"' for word in words)


def merged(first: Sequence[int], second: Sequence[int]) -> list[int]:
    """One ranking of the records that the two indexes found, each index's
    own the best first and each record in it once. The scores of two indexes
    are not on one scale, so a record stands at the better of its two
    places, and among equal places the first index goes first."""
    places: dict[int, tuple[int, int]] = {}
    for index, found in enumerate((first, second)):
        for place, number in enumerate(found):
            places[number] = min((place, index),
                                 places.get(number, (place, index)))
    return sorted(places, key=lambda number: places[number])


def places(texts: Sequence[str], words: Sequence[str], most: int,
           seconds: float, gone: Gone) -> list[list[tuple[int, int]]]:
    """Where the words stand in each text, by the indexes' own tokenizers.

    A text is cut into parts that overlap by half, and the parts are
    searched as records are, in a database in this process's memory alone,
    which is made for the one call and emptied after each text."""
    searched = {index: expression for index, expression in zip(
        (_WHOLE, _BY_CHARACTER), expressions(words), strict=True)
        if expression}
    found = []
    with closing(driver.scratch()) as connection, driver.translated(), \
            driver.ended_after(connection, seconds, gone):
        for index, tokenize in ((_WHOLE, schema.TOKENIZE),
                                (_BY_CHARACTER, characters.TOKENIZE)):
            connection.execute(f"CREATE VIRTUAL TABLE {index} USING fts5 ("
                               f"text, {tokenize})")
        for text in texts:
            parts = dict(_parts(text.translate(_SPACED), most))
            connection.execute("BEGIN")
            for index in searched:
                form = characters.indexed if index == _BY_CHARACTER else str
                connection.executemany(
                    f"INSERT INTO {index} (rowid, text) VALUES (?, ?)",
                    ((start, held) for start, part in parts.items()
                     if (held := form(part))))
            found.append(_in_the_best_part(connection, parts, searched))
            connection.execute("ROLLBACK")
    return found


def _in_the_best_part(connection: driver.Connection, parts: dict[int, str],
                      searched: dict[str, str]) -> list[tuple[int, int]]:
    """Where the words stand in the one of the parts that is ranked first, by
    the first of the indexes searched, each with its expression, that finds
    one. None when no part holds a word."""
    best = [start for index, expression in searched.items()
            for start, in connection.execute(
                f"SELECT rowid FROM {index} WHERE {index} MATCH ? "
                f"ORDER BY rank, rowid LIMIT 1", (expression,))]
    if not best:
        return []
    start = best[0]
    marked: set[tuple[int, int]] = set()
    for index, expression in searched.items():
        for highlighted, in connection.execute(
                f"SELECT highlight({index}, 0, ?, ?) FROM {index} "
                f"WHERE {index} MATCH ? AND rowid = ?",
                (_OPEN, _CLOSE, expression, start)):
            if index == _WHOLE:
                marked.update(_marked(highlighted, lambda character: True))
                continue
            spans = list(characters.spans(parts[start]))
            marked.update(
                (spans[first][0], spans[last][1]) for first, last in
                _marked(highlighted, lambda character: character == " "))
    return sorted((start - 1 + begin, start - 1 + end)
                  for begin, end in marked)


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


def _marked(highlighted: str, counts: Callable[[str], bool]
            ) -> Iterator[tuple[int, int]]:
    """How many of the characters that count stand before the opening of each
    mark, and before its closing."""
    count = opened = 0
    for character in highlighted:
        if character == _OPEN:
            opened = count
        elif character == _CLOSE:
            yield opened, count
        elif counts(character):
            count += 1
