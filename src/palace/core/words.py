"""The words of a search.

What a word is, ports.words says. One that holds punctuation, as well-known
does, is looked for whole, its parts side by side, and not each part by
itself. A final 's is no part of the word: Ines's looks for Ines, and so
finds both."""

from palace.core import limits
from palace.core.failures import invalid
from palace.ports.words import INSIDE, words_in

_POSSESSIVES = ("'s", "\u2019s")


def words(text: str) -> tuple[str, ...]:
    """The words of a text, each once whatever its case, in the order they
    first appear. A text with no letter and no digit has none. Raises a
    Failure for a word of more than WORD_PARTS parts, since the time it
    takes to find a word grows with them."""
    once: dict[str, str] = {}
    for _, word in words_in(text):
        if word.casefold().endswith(_POSSESSIVES):
            word = word[:-2]
        if sum(map(word.count, INSIDE)) >= limits.WORD_PARTS:
            raise invalid(f"words holds a word with more than "
                          f"{limits.WORD_PARTS} parts, as well-known has "
                          f"two. Give its parts with spaces between them.")
        once.setdefault(word.casefold(), word)
    return tuple(once.values())
