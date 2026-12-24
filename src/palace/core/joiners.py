"""The two characters that say how the letters beside them are drawn, joined
or apart, and that show nothing by themselves: the zero-width joiner and
non-joiner. Some languages are spelled with them, as Persian, Marathi,
Malayalam and Sinhala are, and there one is part of its word.

Two rules say where one stands, and here it stands where both allow it: the
contexts A1, A2 and B of Unicode's Technical Standard 39, to which its Annex
31 leaves the two, and those of RFC 5892, Appendix A, which IDNA2008 calls
CONTEXTJ.

  A1  a non-joiner between two letters that would else join, the first with
      marks or without
  A2  a non-joiner between a virama, the mark that a letter loses its vowel
      by, and a letter
  B   a joiner after a virama, with no sign of a vowel after it: a letter, or
      the end of the word, where Malayalam has its last consonants

A letter stands before each virama, and all of a context is of one script.
Python has no word for a character's script, but its name begins with it.

In one thing this is looser than both. The Standard asks that a context be in
Unicode's composed form, NFC, and IDNA2008 that a whole name be, since they
serve names that are compared. A text is neither brought to that form here nor
refused for being in another, so that one of the two is also kept in a word
that is typed in another form."""

import re
import unicodedata

_JOINER, _NON_JOINER = "\u200d", "\u200c"

# The combining class of a virama.
_VIRAMA = 9

# The letters that join both the one before them and the one after, those that
# join the one after alone, and those that join the one before alone: the
# values Dual_Joining, Left_Joining and Right_Joining of Unicode's property
# Joining_Type, by DerivedJoiningType.txt of Unicode 18.0. The few others that
# it has, numbers above all, are no letters.
_BOTH = (
    "\u0620\u0626\u0628\u062a-\u062e\u0633-\u063f\u0641-\u0647\u0649\u064a"
    "\u066e\u066f\u0678-\u0687\u069a-\u06bf\u06c1\u06c2\u06cc\u06ce"
    "\u06d0\u06d1\u06fa-\u06fc\u06ff\u0712-\u0714\u071a-\u071d\u071f-\u0727"
    "\u0729\u072b\u072d\u072e\u074e-\u0758\u075c-\u076a\u076d-\u0770\u0772"
    "\u0775-\u0777\u077a-\u077f\u07ca-\u07ea\u0841-\u0845\u0848\u084a-\u0853"
    "\u0855\u0860\u0862-\u0865\u0868\u0886\u0889-\u088d\u088f\u08a0-\u08a9"
    "\u08af\u08b0\u08b3-\u08b8\u08ba-\u08c8\u1820-\u1878\u1887-\u18a8\u18aa"
    "\ua840-\ua871\U00010ac0-\U00010ac4\U00010ad3-\U00010ad6"
    "\U00010ad8-\U00010adc\U00010ade-\U00010ae0\U00010b80\U00010b82"
    "\U00010b86-\U00010b88\U00010b8a\U00010b8b\U00010b8d\U00010b90"
    "\U00010d01-\U00010d21\U00010d23\U00010ec3\U00010ec4\U00010ec6\U00010ec7"
    "\U00010f30-\U00010f32\U00010f34-\U00010f44\U00010f70-\U00010f73"
    "\U00010f76-\U00010f81\U00010fb0\U00010fb2\U00010fb3\U00010fb8"
    "\U00010fbb\U00010fbc\U00010fbe\U00010fbf\U00010fc1\U00010fc4"
    "\U0001e900-\U0001e943")

_AFTER = "\ua872\U00010acd\U00010ad7\U00010d00\U00010ed9-\U00010eee"

_BEFORE = (
    "\u0622-\u0625\u0627\u0629\u062f-\u0632\u0648\u0671-\u0673\u0675-\u0677"
    "\u0688-\u0699\u06c0\u06c3-\u06cb\u06cd\u06cf\u06d2\u06d3\u06d5"
    "\u06ee\u06ef\u0710\u0715-\u0719\u071e\u0728\u072a\u072c\u072f\u074d"
    "\u0759-\u075b\u076b\u076c\u0771\u0773\u0774\u0778\u0779\u0840"
    "\u0846\u0847\u0849\u0854\u0856-\u0858\u0867\u0869\u086a\u0870-\u0882"
    "\u088e\u08aa-\u08ac\u08ae\u08b1\u08b2\u08b9\U00010ac5\U00010ac7"
    "\U00010ac9\U00010aca\U00010ace-\U00010ad2\U00010add\U00010ae1\U00010ae4"
    "\U00010b81\U00010b83-\U00010b85\U00010b89\U00010b8c\U00010b8e\U00010b8f"
    "\U00010b91\U00010d22\U00010ec2\U00010f33\U00010f74\U00010f75"
    "\U00010fb4-\U00010fb6\U00010fb9\U00010fba\U00010fbd\U00010fc2\U00010fc3")

_JOINS_ON = re.compile(f"[{_BOTH}{_AFTER}]")
_IS_JOINED = re.compile(f"[{_BOTH}{_BEFORE}]")

# The signs of a vowel that are letters and no marks, in Thai and in Lao: the
# value Vowel_Dependent of Unicode's Indic_Syllabic_Category.
_VOWELS = re.compile("[\u0e30\u0e32\u0e33\u0e40-\u0e45\u0eb0\u0eb2\u0eb3"
                     "\u0ec0-\u0ec4]")


def in_a_word(text: str, place: int) -> bool:
    """Whether the character at place is one of the two, and part of the word
    that it stands in."""
    start = place - 1
    while start > 0 and _goes_on(text[start]):
        start -= 1
    before, after = text[max(start, 0):place], text[place + 1:place + 2]
    if text[place] not in (_JOINER, _NON_JOINER) or \
            not before[:1].isalpha() or not _of_one_script(before):
        return False
    after_virama = unicodedata.combining(before[-1]) == _VIRAMA
    if text[place] == _JOINER:
        return after_virama and not _is_vowel_sign(after)
    return _of_one_script(before + after) and (
        after_virama and after.isalpha() or
        bool(_JOINS_ON.match(before) and _IS_JOINED.match(after)))


def _goes_on(character: str) -> bool:
    """Whether a character is a mark that may stand between a letter and one
    of the two."""
    return unicodedata.category(character) == "Mn" or \
        unicodedata.combining(character) == _VIRAMA


def _is_vowel_sign(after: str) -> bool:
    """Whether what comes after a joiner, if anything does, may be the sign
    of a vowel: any mark is taken for one."""
    return after != "" and (unicodedata.category(after).startswith("M") or
                            _VOWELS.match(after) is not None)


def _of_one_script(text: str) -> bool:
    return len({unicodedata.name(each, "").partition(" ")[0]
                for each in text}) == 1
