"""The text that the agent writes to be kept.

Its line breaks are line feeds: a carriage return before one is dropped. It
holds no control character but a line feed and a tab, since JSON writes any
other as six characters, and a text within its own limit could then pass a
result's.

The instructions, which the user is asked to approve and a moment is not,
hold beside that no character that shows nothing by itself, or of which nobody
can say what it shows, but in an emoji or a word that is spelled with one.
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

from palace.core.emoji import SEQUENCES
from palace.core.failures import invalid
from palace.core.joiners import in_a_word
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
    a control character in it is."""
    text = with_line_feeds(text)
    if any(unicodedata.category(character) == "Cc" and
           character not in _TAKEN for character in text):
        raise invalid(f"{name} holds a control character. Leave it out: a "
                      f"text may hold line breaks and tabs, and no other.")
    return text


def seen_text(text: str, name: str) -> str:
    """The text, every character of which the user sees who is asked to
    approve it. name is the argument's, for the failure that one which shows
    nothing is."""
    if hides(text):
        raise invalid(f"{name} holds a character that shows nothing by "
                      f"itself, as a zero-width space does, or that may show "
                      f"as anything, as one for private use does, and the "
                      f"user would approve what they cannot see. Give the "
                      f"same words without it. Where it is a part of an "
                      f"emoji, or a joiner that a word is spelled with, give "
                      f"the whole of that emoji or word.")
    return text


def hides(text: str) -> bool:
    """Whether a character of the text shows nothing, and is in no emoji and
    no word that is spelled with it."""
    # A space for each emoji, so that nothing stands beside what it did not.
    text = SEQUENCES.sub(" ", text)
    return any(_shows_nothing(character) and not in_a_word(text, place)
               for place, character in enumerate(text))


def _shows_nothing(character: str) -> bool:
    return (unicodedata.category(character) in _HIDDEN
            and character not in _SIGNS or character in _BLANKS
            or UNSEEN.match(character) is not None)
