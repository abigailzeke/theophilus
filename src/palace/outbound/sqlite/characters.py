"""The second form of a text, for the scripts that are written without
spaces between words.

The first index takes a run of letters for one word, so that in such a
script it finds a sentence and none of its words. The second index holds
each word of a text, as ports.words has it, in which there is a character of
these scripts, and gives each such character as a token of its own and every
other stretch of the word as one. A search word is looked for as its own
tokens, side by side. A divider, which is a token that is in no text, stands
after each word and for the punctuation between two such characters, so that
nothing is found across either.

The first index also drops the marks inside a word, which in these scripts
are its vowels and tones, and so takes two words that differ in them for one.
It does so with the scripts of India and their like, which are written with
spaces. The second index holds a word of those too, whole, as one token. But
the dot below a letter is often left out, and either of two signs is written
for a nasal, in one and the same word. Neither tells two words apart, as no
accent does in the first index. In Devanagari, Hindi's script, the sign also
stands for a nasal consonant that has lost its vowel, before a consonant of
its own row, and the two are one spelling.

One word may be written in several forms: its letters and digits of full
width or of half, a letter with its mark typed apart or in one, and with
something in it that shows nothing, as a joiner, a zero-width space or the
choice of how a character is drawn. The second index holds a word in its
plain form, which stands for them all, and a search word is brought to it for
both indexes. The first index holds a text as it is written, so the second
holds each word that is in another form than its plain one too, whatever its
script. A fraction and a superscript stay as they are in it, since a number
beside one would be joined to it, and 102 would find ten to the second power.

The first index is made by SQLite's own table of characters, which is an old
one, and takes every sign it does not know for a letter: a word with one of
them against it, as an emoji or the sign of a rouble, is another word there.
The second holds such a word too, by itself.

A single line break between two characters of these scripts is passed over,
since a line that is wrapped there is broken inside a word as well as after
one. Two line breaks end a paragraph, and divide."""

import re
import unicodedata
from collections.abc import Iterator

from palace.ports.words import INSIDE, UNSEEN, is_mark, words_in

# Han, Hiragana, Katakana, Bopomofo and Yi, and the scripts of Unicode's
# line-breaking class SA, by the blocks they are in: the first and the last
# code point of each. What is neither a letter, a digit nor a mark there is
# in no word. Korean is written with spaces, and is not among them.
SCRIPTS = (
    (0x0E00, 0x0E7F, "Thai"),
    (0x0E80, 0x0EFF, "Lao"),
    (0x1000, 0x109F, "Myanmar"),
    (0x1780, 0x17FF, "Khmer"),
    (0x1950, 0x197F, "Tai Le"),
    (0x1980, 0x19DF, "New Tai Lue"),
    (0x1A20, 0x1AAF, "Tai Tham"),
    (0x3005, 0x303C, "Han, its iteration mark, its zero and its numerals"),
    (0x3040, 0x309F, "Hiragana"),
    (0x30A0, 0x30FF, "Katakana"),
    (0x3100, 0x312F, "Bopomofo"),
    (0x31A0, 0x31BF, "Bopomofo, extended"),
    (0x31F0, 0x31FF, "Katakana, phonetic extensions"),
    (0x3400, 0x4DBF, "Han, extension A"),
    (0x4E00, 0x9FFF, "Han"),
    (0xA000, 0xA4CF, "Yi"),
    (0xA9E0, 0xA9FF, "Myanmar, extended B"),
    (0xAA60, 0xAA7F, "Myanmar, extended A"),
    (0xAA80, 0xAADF, "Tai Viet"),
    (0xF900, 0xFAFF, "Han, compatibility ideographs"),
    (0xFF66, 0xFF9F, "Katakana, halfwidth"),
    (0x116D0, 0x116FF, "Myanmar, extended C"),
    (0x11700, 0x1174F, "Ahom"),
    (0x1AFF0, 0x1B16F, "Kana, extended and supplement"),
    (0x20000, 0x3FFFF, "Han, the supplementary planes"),
)

# The scripts in everyday use, those that Unicode's Annex 31 recommends, that
# are written with spaces, or as Tibetan with a mark after each syllable, and
# whose vowels are marks. The points of Hebrew and Arabic are left to the
# first index, since they are seldom written.
MARKED = (
    (0x0780, 0x07BF, "Thaana"),
    (0x0900, 0x0DFF, "Devanagari, and on to Malayalam and Sinhala"),
    (0x0F00, 0x0FFF, "Tibetan"),
)

# What Unicode says of a character that is not brought to its plain form.
_LEFT = ("<fraction>", "<super>")

# The signs of a nasal in each of these scripts, those with the value Bindu of
# Unicode's Indic_Syllabic_Category, for which Python has no word. The first
# stands for them all.
_NASALS = ("\u0902\u0900\u0901", "\u0982\u0981\u09fc", "\u0a02\u0a01\u0a70",
           "\u0a82\u0a81", "\u0b02\u0b01", "\u0c02\u0c00\u0c01\u0c04",
           "\u0c82\u0c80\u0c81\u0cf3", "\u0d02\u0d00\u0d01\u0d04",
           "\u0d82\u0d81", "\u0f7e\u0f82\u0f83")

# The dot below: the marks of Unicode's combining class Nukta.
_NUKTA = 7

_ACCENTS = str.maketrans(
    {sign: signs[0] for signs in _NASALS for sign in signs} |
    {chr(code): "" for first, last, _ in MARKED
     for code in range(first, last + 1)
     if unicodedata.combining(chr(code)) == _NUKTA})

# Devanagari's consonants stand in rows of five, of which the last is the
# nasal: each such nasal, with the mark that takes its vowel, before one of
# the four others of its row.
_NASAL_OF_ROW = re.compile("|".join(
    f"{nasal}\u094d(?=[{row}])" for nasal, row in (
        ("\u0919", "\u0915-\u0918"), ("\u091e", "\u091a-\u091d"),
        ("\u0923", "\u091f-\u0922"), ("\u0928", "\u0924-\u0927"),
        ("\u092e", "\u092a-\u092d"))))

# Marks are tokens here, as letters and digits are, since in Thai and its
# like they are vowels and tones. SQLite's own choice drops them.
TOKENIZE = ("tokenize = \"porter unicode61 remove_diacritics 2 "
            "categories 'L* N* Co M*'\"")

# A character for private use, which is a token and is in no word.
_DIVIDER = "\ue000"

# The categories, in Unicode 3.2, of what the first index may take for a
# letter though it is none: what that version did not have, and what is for
# private use. Python carries that version beside its own, and it is older than
# SQLite's, which has all that was in it.
_UNKNOWN = ("Cn", "Co")

_OWN, _WHOLE = ("".join(f"{chr(first)}-{chr(last)}" for first, last, _ in
                        table) for table in (SCRIPTS, MARKED))

_SERVED = re.compile(f"[{_OWN}{_WHOLE}]")
_TOKEN = re.compile(f"[{_OWN}]|[^{_OWN}\\s]+")

# A line break where a line of these scripts was wrapped.
_WRAPPED = re.compile(f"([{_OWN}]{UNSEEN.pattern}*)(\r\n|[\n\r\x85\u2028])"
                      f"(?={UNSEEN.pattern}*[{_OWN}])")


class _Forms(dict):
    """What stands for each character in a plain form, by its code point: a
    table for str.translate, filled as characters are met."""

    def __missing__(self, code: int) -> str:
        character = chr(code)
        if UNSEEN.match(character):
            form = ""
        elif unicodedata.decomposition(character).startswith(_LEFT):
            form = character
        else:
            form = unicodedata.normalize("NFKD", character).translate(
                _ACCENTS)
        self[code] = form
        return form


_FORMS = _Forms()


def served(text: str) -> bool:
    """Whether a character of these scripts, written without spaces or with
    marks for vowels, is in the text: this index alone then holds it as it
    reads."""
    return _SERVED.search(text) is not None


def plain(word: str) -> str:
    """The plain form of a word: Unicode's NFKC of what it shows, but for a
    fraction and a superscript, without the accents of these scripts, and
    with the one sign for a nasal of either spelling."""
    return _NASAL_OF_ROW.sub(_NASALS[0][0], unicodedata.normalize(
        "NFC", word.translate(_FORMS)))


def indexed(text: str) -> str:
    """What the second index holds of a text: its tokens, with a space after
    each but the last."""
    return " ".join(f"{looked_for(word)} {_DIVIDER}"
                    for _, word in _held(text))


def looked_for(word: str) -> str:
    """The tokens of a word, in whatever script it is written, with a space
    between them."""
    return " ".join(each.strip(INSIDE) or _DIVIDER
                    for each in _TOKEN.findall(plain(word)))


def spans(text: str) -> Iterator[tuple[int, int]]:
    """Where what each token of indexed stands for begins and ends in the
    text."""
    for start, word in _held(text):
        places = _places(word)
        for found in _TOKEN.finditer(plain(word)):
            yield (start + places[found.start()][0],
                   start + places[found.end() - 1][1])
        yield start + len(word), start + len(word)


def _held(text: str) -> Iterator[tuple[int, str]]:
    """The words of a text that the second index holds, each with where it
    begins. One that a line break is in has as many zero-width spaces in its
    place."""
    unknown = {character for character in set(text)
               if unicodedata.ucd_3_2_0.category(character) in _UNKNOWN}
    if unknown or _holds(text):
        for start, word in words_in(_WRAPPED.sub(
                lambda wrapped: wrapped[1] + "\u200b" * len(wrapped[2]),
                text)):
            end = start + len(word)
            if _holds(word) or not unknown.isdisjoint(
                    (text[max(start - 1, 0):start], text[end:end + 1])):
                yield start, word


def _holds(text: str) -> bool:
    """Whether a text, or a word, has what the first index does not hold as
    it is looked for."""
    form = plain(text)
    return form != text or served(form)


def _places(word: str) -> list[tuple[int, int]]:
    """For each character of the plain form of a word, where the one it is
    made of begins in the word, and where those after that end, with which
    alone it is composed."""
    places, start = [], 0
    for end in range(1, len(word) + 1):
        if end == len(word) or not _goes_on(word[start:end], word[end]):
            places += [(start, end)] * len(plain(word[start:end]))
            start = end
    return places


def _goes_on(before: str, character: str) -> bool:
    """Whether a character may be composed with those before it, or shows
    nothing: a mark, one that stands for a mark, as the voicing marks of
    half width do, or one that has another form after them than by itself,
    as the vowel of a Korean syllable has."""
    form = plain(character)
    return is_mark(form[:1] or character) or \
        plain(before + character) != plain(before) + form
