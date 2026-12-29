"""The text that the agent writes to be kept.

Its line breaks are line feeds: a carriage return before one is dropped. It
holds no control character but a line feed and a tab, since JSON writes any
other as six characters, and a text within its own limit could then pass a
result's. And it holds neither of the two characters that a reference is made
with. No answer of a model's may hold either, which running.py looks for in
whatever it is given.

The instructions, which the user is asked to approve and a moment is not,
hold beside that no character that shows nothing by itself, or of which nobody
can say what it shows, but in an emoji, in a word that is spelled with one, or
as the choice between two forms that Unicode lists for the one before it.
Unicode's properties say which those are:

  Default_Ignorable_Code_Point   what is shown by nothing of its own
  General_Category
    Zl, Zp                       line breaks that few programs show as one
    Cf                           what controls the text round it, but for the
                                 signs of Prepended_Concatenation_Mark
    Co, Cn                       what is for private use, and what is not
                                 assigned, by the Unicode of this Python, but
                                 for an emoji that is newer than it

It has no property for the few others that are drawn as a blank, which are
named here. A space of any width is a space, and is kept."""

import unicodedata

from palace.core.emoji import SEQUENCES, in_an_emoji
from palace.core.failures import invalid
from palace.core.joiners import JOINERS, in_a_word
from palace.core.references import kept_for_references
from palace.ports.words import UNSEEN

_TAKEN = "\n\t"

_HIDDEN = ("Zl", "Zp", "Cf", "Co", "Cn")

# The characters with the property Prepended_Concatenation_Mark, by
# PropList.txt of Unicode 16.0: signs that are drawn round a number or before
# it.
_SIGNS = ("\u0600\u0601\u0602\u0603\u0604\u0605\u06dd\u070f\u0890\u0891"
          "\u08e2\U000110bd\U000110cd")

# Braille's blank, what stands in the place of an object, the two blanks of
# hieroglyphs, the filler of Khitan and the null notehead of music.
_BLANKS = "\u2800\ufffc\U00013441\U00013442\U00016fe4\U0001d159"


def with_line_feeds(text: str) -> str:
    return text.replace("\r\n", "\n")


def kept_text(text: str, name: str) -> str:
    """The text as it is kept. name is the argument's, for the failure that
    a control character in it is, or one of a reference."""
    text = with_line_feeds(text)
    if any(unicodedata.category(character) == "Cc" and
           character not in _TAKEN for character in text):
        raise invalid(f"{name} holds a control character. Leave it out: a "
                      f"text may hold line breaks and tabs, and no other.")
    if slip := not_to_be_written(text, name):
        raise invalid(slip)
    return text


def not_to_be_written(text: str, name: str) -> str | None:
    """That a text which a model wrote holds a character that the memory keeps
    for its references, as a sentence to the model, or None where it holds
    none. name is what the text is called."""
    place = kept_for_references(text)
    return None if place is None else (
        f"{name} holds {named(text, place)} of it, which the memory keeps for "
        f"itself. Give the same words without it.")


def seen_text(text: str, name: str) -> str:
    """The text, every character of which the user sees who is asked to
    approve it. name is the argument's, for the failure that one which shows
    nothing is."""
    place = hidden_at(text)
    if place is not None:
        raise invalid(f"{name} holds {named(text, place)} of it, which shows "
                      f"nothing by itself, as a zero-width space does, or may "
                      f"show as anything, as one for private use does, and "
                      f"the user would approve what they cannot see. Give the "
                      f"same words without it{_or_whole(text, place)}.")
    return text


def hidden_at(text: str) -> int | None:
    """Where the first character of the text is that shows nothing, and is in
    no emoji and no word that is spelled with it. None when there is none."""
    # Spaces for each emoji, so that nothing stands beside what it did not.
    seen = SEQUENCES.sub(lambda found: " " * len(found[0]), text)
    return next((place for place, character in enumerate(seen)
                 if _shows_nothing(character) and not in_a_word(seen, place)),
                None)


def named(text: str, place: int) -> str:
    """The character at place, for whoever cannot see it: its code point, and
    which it is of the text's, counted from 1, where a line break is one."""
    return f"U+{ord(text[place]):04X}, character number {place + 1}"


def _or_whole(text: str, place: int) -> str:
    """What may be given with the character at place in it, where it belongs
    to an emoji or is one that words are spelled with."""
    if in_an_emoji(text, place):
        return ", or the whole of the emoji that it belongs to"
    if text[place] in JOINERS:
        return ", or the whole of a word that is spelled with it"
    return ""


def _shows_nothing(character: str) -> bool:
    return (unicodedata.category(character) in _HIDDEN
            and character not in _SIGNS or character in _BLANKS
            or UNSEEN.match(character) is not None)
