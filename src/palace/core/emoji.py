"""The emoji that are written with characters that show nothing by
themselves, as Unicode's Technical Standard 51 has them: which such a
character is part of an emoji, and which is by itself.

An emoji may be followed by the selector of its coloured form, and several be
joined into one; and the flags of England, Scotland and Wales, the three of
their kind that Unicode recommends, are a black flag and letters that show
nothing. Others of that kind are drawn as a black flag alone, whatever their
letters say, and are none here.

Unicode lists the characters that have two forms, one of text and one of an
emoji, each with a selector of its own: signs such as a heart, and the digits
and two signs that a keycap is made of. A selector after any other character
chooses nothing, but that of the coloured form after an emoji."""

import re

# The characters with the property Extended_Pictographic, by emoji-data.txt
# of Unicode 18.0, since Python has no word for it: those of its first plane,
# and with them all the others. The places that Unicode keeps for the emoji to
# come have it already, so that an emoji of a later version is one here,
# though this table and this Python do not know it.
_FIRST_PLANE = (
    "\xa9\xae\u203c\u2049\u2122\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b"
    "\u2328\u23cf\u23e9-\u23f3\u23f8-\u23fa\u24c2\u25aa\u25ab\u25b6\u25c0"
    "\u25fb-\u25fe\u2600-\u2604\u260e\u2611\u2614\u2615\u2618\u261d\u2620"
    "\u2622\u2623\u2626\u262a\u262e\u262f\u2638-\u263a\u2640\u2642"
    "\u2648-\u2653\u265f\u2660\u2663\u2665\u2666\u2668\u267b\u267e\u267f"
    "\u2692-\u2697\u2699\u269b\u269c\u26a0\u26a1\u26a7\u26aa\u26ab\u26b0\u26b1"
    "\u26bd\u26be\u26c4\u26c5\u26c8\u26ce\u26cf\u26d1\u26d3\u26d4\u26e9\u26ea"
    "\u26f0-\u26f5\u26f7-\u26fa\u26fd\u2702\u2705\u2708-\u270d\u270f\u2712"
    "\u2714\u2716\u271d\u2721\u2728\u2733\u2734\u2744\u2747\u274c\u274e"
    "\u2753-\u2755\u2757\u2763\u2764\u2795-\u2797\u27a1\u27b0\u27bf"
    "\u2934\u2935\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55\u3030\u303d"
    "\u3297\u3299")

_PICTURE = _FIRST_PLANE + (
    "\U0001f004\U0001f02c-\U0001f02f\U0001f094-\U0001f09f\U0001f0af\U0001f0b0"
    "\U0001f0c0\U0001f0cf\U0001f0d0\U0001f0f6-\U0001f0ff\U0001f170\U0001f171"
    "\U0001f17e\U0001f17f\U0001f18e\U0001f191-\U0001f19a\U0001f1af-\U0001f1e5"
    "\U0001f201-\U0001f20f\U0001f21a\U0001f22f\U0001f232-\U0001f23a"
    "\U0001f23c-\U0001f23f\U0001f249-\U0001f25f\U0001f266-\U0001f321"
    "\U0001f324-\U0001f393\U0001f396\U0001f397\U0001f399-\U0001f39b"
    "\U0001f39e-\U0001f3f0\U0001f3f3-\U0001f3f5\U0001f3f7-\U0001f3fa"
    "\U0001f400-\U0001f4fd\U0001f4ff-\U0001f53d\U0001f549-\U0001f54e"
    "\U0001f550-\U0001f567\U0001f56f\U0001f570\U0001f573-\U0001f57a\U0001f587"
    "\U0001f58a-\U0001f58d\U0001f590\U0001f595\U0001f596\U0001f5a4\U0001f5a5"
    "\U0001f5a8\U0001f5b1\U0001f5b2\U0001f5bc\U0001f5c2-\U0001f5c4"
    "\U0001f5d1-\U0001f5d3\U0001f5dc-\U0001f5de\U0001f5e1\U0001f5e3\U0001f5e8"
    "\U0001f5ef\U0001f5f3\U0001f5fa-\U0001f64f\U0001f680-\U0001f6c5"
    "\U0001f6cb-\U0001f6d2\U0001f6d5-\U0001f6e5\U0001f6e9\U0001f6eb-\U0001f6f0"
    "\U0001f6f3-\U0001f6ff\U0001f7dc-\U0001f7f0\U0001f80c-\U0001f80f"
    "\U0001f848-\U0001f84f\U0001f85a-\U0001f85f\U0001f888-\U0001f88f"
    "\U0001f8ae\U0001f8af\U0001f8bc-\U0001f8bf\U0001f8c2-\U0001f8cf"
    "\U0001f8d9-\U0001f8ff\U0001f90c-\U0001f93a\U0001f93c-\U0001f945"
    "\U0001f947-\U0001f9ff\U0001fa58-\U0001fa5f\U0001fa6e-\U0001faff"
    "\U0001fc00-\U0001fffd")

# Those of them that have a form of text too, by emoji-variation-sequences.txt
# of Unicode 18.0: the whole of the first plane, and these.
_WITH_TEXT = _FIRST_PLANE + (
    "\U0001f004\U0001f170\U0001f171\U0001f17e\U0001f17f\U0001f202\U0001f21a"
    "\U0001f22f\U0001f237\U0001f30d-\U0001f30f\U0001f315\U0001f31c\U0001f321"
    "\U0001f324-\U0001f32c\U0001f336\U0001f378\U0001f37d\U0001f393"
    "\U0001f396\U0001f397\U0001f399-\U0001f39b\U0001f39e\U0001f39f\U0001f3a7"
    "\U0001f3ac-\U0001f3ae\U0001f3c2\U0001f3c4\U0001f3c6\U0001f3ca-\U0001f3ce"
    "\U0001f3d4-\U0001f3e0\U0001f3ed\U0001f3f3\U0001f3f5\U0001f3f7\U0001f408"
    "\U0001f415\U0001f41f\U0001f426\U0001f43f\U0001f441\U0001f442"
    "\U0001f446-\U0001f449\U0001f44d\U0001f44e\U0001f453\U0001f46a\U0001f47d"
    "\U0001f4a3\U0001f4b0\U0001f4b3\U0001f4bb\U0001f4bf\U0001f4cb\U0001f4da"
    "\U0001f4df\U0001f4e4-\U0001f4e6\U0001f4ea-\U0001f4ed\U0001f4f7"
    "\U0001f4f9-\U0001f4fb\U0001f4fd\U0001f508\U0001f50d\U0001f512\U0001f513"
    "\U0001f549\U0001f54a\U0001f550-\U0001f567\U0001f56f\U0001f570"
    "\U0001f573-\U0001f579\U0001f587\U0001f58a-\U0001f58d\U0001f590\U0001f5a5"
    "\U0001f5a8\U0001f5b1\U0001f5b2\U0001f5bc\U0001f5c2-\U0001f5c4"
    "\U0001f5d1-\U0001f5d3\U0001f5dc-\U0001f5de\U0001f5e1\U0001f5e3\U0001f5e8"
    "\U0001f5ef\U0001f5f3\U0001f5fa\U0001f610\U0001f687\U0001f68d\U0001f691"
    "\U0001f694\U0001f698\U0001f6ad\U0001f6b2\U0001f6b9\U0001f6ba\U0001f6bc"
    "\U0001f6cb\U0001f6cd-\U0001f6cf\U0001f6e0-\U0001f6e5\U0001f6e9\U0001f6f0"
    "\U0001f6f3")

# What a keycap is made of, which the same list has.
_KEY = "0-9#*"

_TEXT, _COLOURED, _JOINER = "\ufe0e", "\ufe0f", "\u200d"

# One emoji, or a part of one that is joined: a picture, in one of the five
# colours of skin or with the selector of its coloured form.
_ELEMENT = f"[{_PICTURE}][\U0001f3fb-\U0001f3ff{_COLOURED}]?"

# The letters of a flag, each as far above its own place, and their end.
_FLAGS = "|".join(
    "".join(chr(0xE0000 + ord(letter)) for letter in region)
    for region in ("gbeng", "gbsct", "gbwls"))

SEQUENCES = re.compile(
    f"\U0001f3f4(?:{_FLAGS})\U000e007f"
    f"|[{_WITH_TEXT}]{_TEXT}"
    f"|{_ELEMENT}(?:{_JOINER}{_ELEMENT})*"
    f"|[{_KEY}][{_TEXT}{_COLOURED}]\u20e3?")

# What an emoji is written with beside its pictures: the selectors, the
# joiner, the colours of skin, and the letters of a flag.
_BESIDE = _TEXT + _COLOURED + _JOINER + "".join(map(chr, (
    *range(0x1F3FB, 0x1F400), *range(0xE0020, 0xE0080))))

_IS_PICTURE = re.compile(f"[{_PICTURE}]")


def in_an_emoji(text: str, place: int) -> bool:
    """Whether the character at place is one that emoji are written with, and
    is written to one, whole or not: nothing but others of its kind stands
    between it and a picture."""
    return text[place] in _BESIDE and any(map(_IS_PICTURE.match, (
        text[:place].rstrip(_BESIDE)[-1:],
        text[place:].lstrip(_BESIDE)[:1])))
