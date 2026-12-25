"""The words of a search.

What a word is, ports.words says. One that holds punctuation, as well-known
does, is looked for whole, its parts side by side, and not each part by
itself. A final 's is no part of the word: Ines's looks for Ines, and so
finds both."""

from collections.abc import Iterable, Iterator
from itertools import groupby, pairwise

from palace.core import limits
from palace.core.common_words import COMMON
from palace.core.failures import invalid
from palace.ports.words import INSIDE, is_mark, is_unspaced, words_in

_POSSESSIVES = ("'s", "\u2019s")


def words(text: str) -> tuple[str, ...]:
    """The words of a text, each once whatever its case, in the order they
    first appear. A text with no letter and no digit has none. Raises a
    Failure for a word of more than WORD_PARTS parts, since the time it
    takes to find a word grows with them."""
    once: dict[str, str] = {}
    for word in _each(text):
        if _has_too_many_parts(word):
            raise invalid(f"words holds a word with more than "
                          f"{limits.WORD_PARTS} parts, as well-known has "
                          f"two. Give its parts with spaces between them.")
        once.setdefault(word.casefold(), word)
    return tuple(once.values())


def telling_words(text: str, names: Iterable[str]) -> tuple[str, ...]:
    """The words of a text by which another that tells of the same is looked
    for, each once, in the order they first appear: those that are not common,
    and in none of these names, which are the parties'. One of more than
    WORD_PARTS parts is passed over as a common one is, since the text is a
    record's, and nobody is there to give it otherwise.

    Nothing shows where a word ends in a script written without spaces, so
    each two characters that stand side by side are a word there, as search
    engines have it, and one that stands alone is one."""
    left_out = COMMON | {_plain(word) for name in names
                         for word in _divided(name)}
    once: dict[str, str] = {}
    for word in _divided(text):
        if _plain(word) not in left_out and not _has_too_many_parts(word):
            once.setdefault(word.casefold(), word)
    return tuple(once.values())


def _each(text: str) -> Iterator[str]:
    for _, word in words_in(text):
        yield word[:-2] if word.casefold().endswith(_POSSESSIVES) else word


def _has_too_many_parts(word: str) -> bool:
    return sum(map(word.count, INSIDE)) >= limits.WORD_PARTS


def _plain(word: str) -> str:
    """A word as the common ones are written."""
    return word.casefold().replace("\u2019", "'")


def _divided(text: str) -> Iterator[str]:
    """The words of a text, each run of a script written without spaces in
    them as its characters two by two, each with the marks that go on with
    it."""
    for word in _each(text):
        characters: list[str] = []
        for character in word:
            if characters and is_mark(character):
                characters[-1] += character
            else:
                characters.append(character)
        for unspaced, run in groupby(
                characters, lambda each: is_unspaced(each[0])):
            together = list(run)
            if unspaced and len(together) > 1:
                yield from map("".join, pairwise(together))
            elif held := "".join(together).strip(INSIDE):
                yield held
