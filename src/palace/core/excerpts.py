"""The part of a text round the words found in it."""

from collections.abc import Sequence

# How far the edge of a part moves to stand between two words.
_NUDGE = 40


def excerpt(text: str, places: Sequence[tuple[int, int]],
            most: int) -> tuple[int, int]:
    """The start and the end of the part of text, of at most `most`
    characters, that holds the places with as much before them as after.

    places are where the words stand, each a start and an end, in order,
    all of them within `most` characters of each other. With none, the part
    is the text's beginning. An edge inside a word moves in to the nearest
    white space, when there is some close by, and never past a place."""
    if len(text) <= most:
        return 0, len(text)
    first, last = (places[0][0], places[-1][1]) if places else (0, 0)
    start = max(0, first - (most - (last - first)) // 2)
    end = min(len(text), start + most)
    start = end - most
    if start and not text[start - 1].isspace():
        for place in range(start, min(first, start + _NUDGE)):
            if text[place].isspace():
                start = place + 1
                break
    if end < len(text) and not text[end].isspace():
        for place in range(end - 1, max(last, end - _NUDGE) - 1, -1):
            if text[place].isspace():
                end = place
                break
    return start, end
