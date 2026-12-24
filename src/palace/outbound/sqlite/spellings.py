"""What is one word in two spellings, in the scripts of India and their like.

A spelling is brought to another only in a script where the words that differ
in it alone are one word, but for a few, and each script is asked by itself.
That one is so is read from Lucene's published normalisers, from public word
lists of the languages, and from counts in their Wikipedias. Of the few that
are two words a search for either finds both, since it had better find one word
too many than miss the one that was meant.

A sign that makes no other word. The second sign of a nasal is the first: in
Devanagari and Telugu by Lucene, and in Punjabi, Gujarati and Tibetan by the
lists. In Bengali, Assamese and Odia the two are two sounds, and stay as they
are.

The dot below a letter is none: in Devanagari by Lucene, in Gujarati and
Kannada by the lists, and in Punjabi and Odia by the counts. In Odia it parts
few words, as a dumpling and a body. In Punjabi writers leave it out as often
as they write it, and it parts two words in one pair of sixteen, as in Hindi in
one of nineteen, so that generous is also friend there. But Punjabi's s with
the dot is sh, and half of its pairs are two words, as a shawl and a year are:
it keeps its dot, which some write after the vowel. In Bengali and Assamese a
letter with a dot below is another letter, and stays as it is.

A nasal consonant that has lost its vowel. Before a consonant of its own row
it is written as the letter or as the sign of a nasal alike, in Devanagari,
Gujarati, Odia, Telugu, Kannada, Malayalam and Sinhala. In Devanagari,
Gujarati and Sinhala so is n before any consonant that is no nasal, but not
before y, since in Hindi dhanya, grain, is another word than dhamy, a bang;
and in the first two so is m before v and h. In Bengali and Assamese ng alone
is, before any consonant and at a word's end, where it is the very sound of
the sign.

A last consonant. Bengali's last t is the letter t without its vowel.
Malayalam has six letters for a consonant that ends a word. In older texts
each is the consonant, the mark that takes its vowel and a joiner, and without
the joiner it is another word, as to him is not he. Before a consonant the
letter and the two characters are one spelling."""

import re

# What stands for a sign that makes no other word, and for Bengali's last t.
# Punjabi's dot below has a rule of its own.
SIGNS = str.maketrans({
    "\u0901": "\u0902", "\u093c": "",         # Devanagari
    "\u09ce": "\u09a4\u09cd",                 # Bengali
    "\u0a70": "\u0a02",                       # Gurmukhi, Punjabi's
    "\u0a81": "\u0a82", "\u0abc": "",         # Gujarati
    "\u0b3c": "",                             # Odia
    "\u0c00": "\u0c02", "\u0c01": "\u0c02",   # Telugu
    "\u0cbc": "",                             # Kannada
    "\u0f83": "\u0f7e"})                      # Tibetan

# The sign of a nasal in each script, the mark that takes a letter's vowel,
# and the nasal consonants, each of which Unicode has right after the four
# others of its row.
_NASALS = (
    ("\u0902", "\u094d", "\u0919\u091e\u0923\u0928\u092e"),   # Devanagari
    ("\u0a82", "\u0acd", "\u0a99\u0a9e\u0aa3\u0aa8\u0aae"),   # Gujarati
    ("\u0b02", "\u0b4d", "\u0b19\u0b1e\u0b23\u0b28\u0b2e"),   # Odia
    ("\u0c02", "\u0c4d", "\u0c19\u0c1e\u0c23\u0c28\u0c2e"),   # Telugu
    ("\u0c82", "\u0ccd", "\u0c99\u0c9e\u0ca3\u0ca8\u0cae"),   # Kannada
    ("\u0d02", "\u0d4d", "\u0d19\u0d1e\u0d23\u0d28\u0d2e"),   # Malayalam
    ("\u0d82", "\u0dca", "\u0d9e\u0da4\u0dab\u0db1\u0db8"))   # Sinhala

# What some of them are written as the sign before beside their own row: n,
# in Devanagari and Gujarati m, and in Malayalam ng before the last k.
_BESIDE = {
    "\u0928": "\u0915-\u0918\u091a-\u091d\u091f-\u0922\u092a-\u092d"
              "\u0930-\u0939",
    "\u092e": "\u0935\u0939",
    "\u0aa8": "\u0a95-\u0a98\u0a9a-\u0a9d\u0a9f-\u0aa2\u0aaa-\u0aad"
              "\u0ab0-\u0ab9",
    "\u0aae": "\u0ab5\u0ab9",
    "\u0d19": "\u0d7f",
    "\u0db1": "\u0d9a-\u0d9d\u0da0-\u0da3\u0da7-\u0daa\u0db4-\u0db7"
              "\u0dbb-\u0dc6"}

# Punjabi's dot below, with the s that it is written to, if it is one, and the
# signs of a vowel and of a nasal that were typed between the two.
_DOT = re.compile("(?:(\u0a38)([\u0a02\u0a3e-\u0a4c]*))?\u0a3c")

_SIGN = {nasal: sign for sign, _, nasals in _NASALS for nasal in nasals}

_BEFORE_ITS_ROW = re.compile("|".join(
    f"{nasal}{mark}(?=[{chr(ord(nasal) - 4)}-{chr(ord(nasal) - 1)}"
    f"{_BESIDE.get(nasal, '')}])"
    for _, mark, nasals in _NASALS for nasal in nasals))

# Bengali's ng, with the mark or where no other of its characters follows.
_NG = re.compile("\u0999(?:\u09cd|(?![\u0980-\u09ff]))")

# Malayalam's letters for a last consonant, by the consonant.
_LAST = {"\u0d15": "\u0d7f", "\u0d23": "\u0d7a", "\u0d28": "\u0d7b",
         "\u0d30": "\u0d7c", "\u0d32": "\u0d7d", "\u0d33": "\u0d7e"}
_CONSONANT = {last: consonant for consonant, last in _LAST.items()}

_WITH_A_JOINER = re.compile(f"([{''.join(_LAST)}])\u0d4d\u200d")
_NOT_LAST = re.compile(f"([{''.join(_CONSONANT)}])\u0d4d?"
                       f"(?=[\u0d15-\u0d3a{''.join(_CONSONANT)}])")


def with_last_letters(word: str) -> str:
    """The word with Malayalam's own letter for each last consonant that is
    written with a joiner. It is asked for while the joiner is there."""
    return _WITH_A_JOINER.sub(lambda found: _LAST[found[1]], word)


def in_one_spelling(word: str) -> str:
    """A word in the one of its spellings that stands for the others. It is
    given in Unicode's composed form, once SIGNS were brought to each other in
    it and what shows nothing was left out."""
    word = _DOT.sub(lambda found: f"{found[1]}\u0a3c{found[2]}"
                    if found[1] else "", word)
    word = _NOT_LAST.sub(lambda found: f"{_CONSONANT[found[1]]}\u0d4d", word)
    word = _BEFORE_ITS_ROW.sub(lambda found: _SIGN[found[0][0]], word)
    return _NG.sub("\u0982", word)
