"""The emoji that are written with characters that show nothing by
themselves, as Unicode's Technical Standard 51 has them: which such a
character is part of an emoji, and which is by itself.

An emoji may be followed by the selector of its coloured form, and several be
joined into one; a digit is made a key by the same selector; and the flags of
England, Scotland and Wales, the three of their kind that Unicode recommends,
are a black flag and letters that show nothing. Others of that kind are drawn
as a black flag alone, whatever their letters say, and are none here."""

import re

# The characters with the property Extended_Pictographic, by emoji-data.txt
# of Unicode 16.0, since Python has no word for it. Those that it keeps for the
# emoji to come are not among them, since nobody can say what they will show.
_PICTURE = (
    "\xa9\xae\u203c\u2049\u2122\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b"
    "\u2328\u2388\u23cf\u23e9-\u23f3\u23f8-\u23fa\u24c2\u25aa\u25ab\u25b6"
    "\u25c0\u25fb-\u25fe\u2600-\u2605\u2607-\u2612\u2614-\u2685\u2690-\u2705"
    "\u2708-\u2712\u2714\u2716\u271d\u2721\u2728\u2733\u2734\u2744\u2747"
    "\u274c\u274e\u2753-\u2755\u2757\u2763-\u2767\u2795-\u2797\u27a1\u27b0"
    "\u27bf\u2934\u2935\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55\u3030\u303d"
    "\u3297\u3299\U0001f000-\U0001f02b\U0001f030-\U0001f093"
    "\U0001f0a0-\U0001f0ae\U0001f0b1-\U0001f0bf\U0001f0c1-\U0001f0cf"
    "\U0001f0d1-\U0001f0f5\U0001f10d-\U0001f10f\U0001f12f"
    "\U0001f16c-\U0001f171\U0001f17e\U0001f17f\U0001f18e\U0001f191-\U0001f19a"
    "\U0001f1ad\U0001f201\U0001f202\U0001f21a\U0001f22f\U0001f232-\U0001f23a"
    "\U0001f250\U0001f251\U0001f260-\U0001f265\U0001f300-\U0001f3fa"
    "\U0001f400-\U0001f53d\U0001f546-\U0001f64f\U0001f680-\U0001f6d7"
    "\U0001f6dc-\U0001f6ec\U0001f6f0-\U0001f6fc\U0001f774-\U0001f776"
    "\U0001f77b-\U0001f77f\U0001f7d5-\U0001f7d9\U0001f7e0-\U0001f7eb"
    "\U0001f7f0\U0001f8b0-\U0001f8bb\U0001f8c0\U0001f8c1\U0001f90c-\U0001f93a"
    "\U0001f93c-\U0001f945\U0001f947-\U0001fa53\U0001fa60-\U0001fa6d"
    "\U0001fa70-\U0001fa7c\U0001fa80-\U0001fa89\U0001fa8f-\U0001fac6"
    "\U0001face-\U0001fadc\U0001fadf-\U0001fae9\U0001faf0-\U0001faf8")

# One emoji, or a part of one that is joined: a picture, in one of the five
# colours of skin or with the selector of its coloured form.
_ELEMENT = f"[{_PICTURE}][\U0001f3fb-\U0001f3ff\ufe0f]?"

# The letters of a flag, each as far above its own place, and their end.
_FLAGS = "|".join(
    "".join(chr(0xE0000 + ord(letter)) for letter in region)
    for region in ("gbeng", "gbsct", "gbwls"))

SEQUENCES = re.compile(
    f"\U0001f3f4(?:{_FLAGS})\U000e007f"
    f"|{_ELEMENT}(?:\u200d{_ELEMENT})*"
    f"|[0-9#*]\ufe0f\u20e3")
