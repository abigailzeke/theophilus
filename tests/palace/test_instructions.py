"""read_instructions and edit_instructions: what an edit does and what refuses
it, the versions it makes, and an edit that is sent twice or rests on a
version that is no longer the current one."""

import re
import sys
import unicodedata

import pytest

from palace.core import emoji, joiners
from palace.core.failures import Failure
from palace.core.texts import hidden_at
from palace.ports.words import UNSEEN
from support import Uncommitted, added, at_once


def _edit(find, replace):
    return {"find": find, "replace": replace}


def _hides(text):
    return hidden_at(text) is not None


def _text(memory, version=None):
    return memory.read_instructions(version)["instructions"]["text"]


def _written(memory, text):
    """The instructions with just this text, and their version."""
    held = memory.read_instructions()["instructions"]
    edits = added(text) if not held["text"] else [_edit(held["text"], text)]
    return memory.edit_instructions(held["version"], edits)["version"]


def _refused(memory, version, *edits):
    """What an edit that is refused is told, and that nothing changed."""
    before = memory.read_instructions()
    with pytest.raises(Failure) as failure:
        memory.edit_instructions(version, list(edits))
    assert memory.read_instructions() == before
    return failure.value.kind, failure.value.message


# Reading.

def test_before_the_first_edit_they_are_version_0_and_empty(agent):
    for asked in ({}, {"version": 0}):
        assert agent.call("read_instructions", **asked).held == {
            "instructions": {"version": 0, "text": ""},
            "pending": {"rows": [], "next": None}}


def test_every_version_is_read_as_it_was(memory):
    for number, text in enumerate(("One", "Two", "Three"), 1):
        assert _written(memory, text) == number
    assert [_text(memory, version) for version in (0, 1, 2, 3, None)] == \
        ["", "One", "Two", "Three", "Three"]
    assert memory.read_instructions(1)["instructions"]["version"] == 1


@pytest.mark.parametrize("version", [3, 2 ** 63, 10 ** 30])
def test_a_version_past_the_last_is_an_invalid_argument(memory, version):
    _written(memory, "One")
    _written(memory, "Two")
    with pytest.raises(Failure, match="past the last, which is 2") as failure:
        memory.read_instructions(version)
    assert failure.value.kind == "invalid_argument"


# An edit.

@pytest.mark.parametrize("text, edits, after", [
    ("Be brief.", [_edit("brief", "kind")], "Be kind."),
    # An empty replace removes, the line breaks only where they are named.
    ("One.\n\nTwo.", [_edit("One.\n\n", "")], "Two."),
    ("One.\n\nTwo.", [_edit("One.", "")], "\n\nTwo."),
    ("One.", [_edit("One.", "")], ""),
    # An empty find adds a paragraph, with one blank line before it.
    ("One.", [_edit("", "Two.")], "One.\n\nTwo."),
    ("One.\n", [_edit("", "Two.")], "One.\n\nTwo."),
    ("One.\n\n", [_edit("", "Two.")], "One.\n\nTwo."),
    ("One.", [_edit("", "Two."), _edit("", "Three.")],
     "One.\n\nTwo.\n\nThree."),
    # Each rests on what the one before it left.
    ("One.", [_edit("One", "Two"), _edit("Two", "Three")], "Three."),
    ("One.", [_edit("", "Two."), _edit(".\n\nTwo", " and two")],
     "One and two."),
    ("a b a", [_edit("a b", "c"), _edit("a", "d")], "c d"),
    ("One.", [_edit("One.", ""), _edit("", "Two.")], "Two."),
    # Word for word: case, accents and what looks like a pattern.
    ("Caf\xe9, caf\xe9.", [_edit("caf\xe9", "tea")], "Caf\xe9, tea."),
    ("a.c abc", [_edit("a.c", "\\1")], "\\1 abc"),
    ("Tabs\tand\nlines", [_edit("\tand\n", "\n\tor ")],
     "Tabs\n\tor lines"),
    # A line break of another kind is a line break.
    ("One.\nTwo.", [_edit("One.\r\nTwo", "Three\r\nfour")],
     "Three\nfour.")])
def test_what_edits_make_of_a_text(memory, text, edits, after):
    _written(memory, text)
    made = memory.edit_instructions(1, edits)
    assert made == {"version": 2, "characters": len(after), "limit": 8_000}
    assert _text(memory) == after and _text(memory, 1) == text


@pytest.mark.parametrize("text, find, why", [
    ("One.", "Two", "not in the text"), ("One.", "one", "not in the text"),
    ("One.", "One. ", "not in the text"),
    ("One.", "One\r.", "not in the text"),
    ("One, One", "One", "more than once"),
    # Two places that overlap are two.
    ("aaa", "aa", "more than once"),
    ("One.\n\n\nTwo.", "\n\n", "more than once")])
def test_a_passage_that_is_not_there_exactly_once_refuses_the_edit(
        memory, text, find, why):
    _written(memory, text)
    kind, told = _refused(memory, 1, _edit(find, "x"))
    assert kind == "invalid_argument"
    assert told.startswith("edits[0].find") and why in told


@pytest.mark.parametrize("replace", ["", " \n"])
def test_an_edit_that_finds_nothing_and_adds_nothing_is_refused(memory,
                                                               replace):
    _written(memory, "One.")
    kind, told = _refused(memory, 1, _edit("", replace))
    assert kind == "invalid_argument" and "nothing to add" in told


def test_one_edit_that_cannot_be_made_refuses_them_all(memory, log):
    _written(memory, "One.")
    del log.lines[:]
    edits = [_edit("", f"Line {place}.") for place in range(4)]
    kind, told = _refused(memory, 1, *edits, _edit("Two", "x"))
    assert kind == "invalid_argument"
    assert told.startswith("edits[4].find") and "None of the edits" in told
    # One that rests on an edit after it is refused too.
    _refused(memory, 1, _edit("Two", "x"), _edit("", "Two"))
    assert log.lines == []


def test_a_call_makes_twenty_edits_and_no_more(agent):
    def edits(count):
        return [_edit("", f"Line {place}.") for place in range(count)]

    told = agent.call("edit_instructions", version=0, edits=edits(21))
    assert "edits holds at most 20 items" in told.failure
    assert agent.call("edit_instructions", version=0,
                      edits=edits(20)).held["version"] == 1
    text = agent.call("read_instructions").held["instructions"]["text"]
    assert text.split("\n\n") == [f"Line {place}." for place in range(20)]


@pytest.mark.parametrize("character", [
    "\x00", "\x08", "\x0b", "\x1f", "\x7f", "\x85", "\x9f", "\r"])
def test_a_control_character_is_refused(memory, character):
    """But for a tab and a line break, since JSON writes any other as six
    characters and the instructions could then pass a result's limit."""
    kind, told = _refused(memory, 0, _edit("", "a"),
                          _edit("", f"a{character}b"))
    assert kind == "invalid_argument"
    assert told.startswith("edits[1].replace holds a control character")
    # A carriage return before a line break is none, twice in a row it is.
    _refused(memory, 0, _edit("", "a\r\r\nb"))
    memory.edit_instructions(0, added("a\r\n\tb"))
    assert _text(memory) == "a\n\tb"


# What the user is asked to approve is what they see.

def _flag(letters, end="\U000e007f"):
    """A black flag, and letters that show nothing."""
    return "\U0001f3f4" + "".join(
        chr(0xE0000 + ord(each)) for each in letters) + end


@pytest.mark.parametrize("hidden", [
    # A letter, a joiner, a space and a mark that show nothing; an order of
    # writing; the fillers of Korean; the two line breaks few programs show.
    "\U000e0041", "\u200b", "\u200c", "\u200d", "\u2060", "\ufeff", "\u00ad",
    "\u034f", "\u200e", "\u202e", "\u2066", "\u3164", "\u115f", "\uffa0",
    "\u180b", "\u2028", "\u2029",
    # What is for private use, in each of its places, and what is not
    # assigned: a letter, a symbol that is to be no emoji, by itself and
    # after one, and what never will be.
    "\ue000", "\uf8ff", "\U000f0000", "\U0010fffd", "\u0378", "\U0001fbff",
    "\u2600\ufe0f\U0001fbff", "\uffff",
    # What is drawn as a blank: of Braille, of an annotation, of an object,
    # of hieroglyphs, of Khitan and of music.
    "\u2800", "\ufff9", "\ufffa", "\ufffb", "\ufffc", "\U00013430",
    "\U00013441", "\U00016fe4", "\U0001d159",
    # The choice of how a character is drawn, where there is none by Unicode's
    # list. A star was a picture to Unicode once, and is none; and an emoji
    # that is newer than the list has no form of text.
    "\ufe0f", "\ufe0e", "\u845b\U000e0100", "a\ufe0f", "a\ufe0e",
    "\u2605\ufe0f", "\u2605\ufe0e", "\U0001f923\ufe0e", "\u0661\ufe0e",
    # What is no whole emoji, or is more than one, or chooses twice.
    "\U0001f469\u200d", "\u200d\U0001f680", "a\u200d\U0001f680",
    "\U0001f469\u200d\u200d\U0001f680", "\u2600\ufe0f\ufe0f",
    "\u2714\ufe0e\ufe0f", "\u2764\ufe0e\u200d\U0001f525",
    # A flag whose letters say something else, and one with no end.
    _flag("obey"), _flag("usca"), _flag("gbeng", ""),
    _flag("gbeng") + "\U000e0061", "\U0001f600" + _flag("gbeng")[1:]])
@pytest.mark.parametrize("name", ["find", "replace"])
def test_a_character_that_shows_nothing_is_refused(memory, log, name,
                                                   hidden):
    _written(memory, "Be brief.")
    del log.lines[:]
    kind, told = _refused(memory, 1, _edit("", "Be kind."), {
        "find": "brief", "replace": "kind", name: f"brief{hidden}"})
    assert kind == "invalid_argument" and log.lines == []
    # Which it is, wherever in the text: the first that shows nothing.
    code, number = re.match(
        rf"edits\[1\]\.{name} holds U\+([0-9A-F]{{4,6}}), character number "
        rf"(\d+) of it, which shows nothing by itself", told).groups()
    before, which = f"brief{hidden}"[:int(number)][:-1], int(code, 16)
    assert f"brief{hidden}".startswith(f"{before}{chr(which)}")
    assert not _hides(before)
    assert "Give the same words without it" in told


@pytest.mark.parametrize("text, which, told", [
    # What belongs to no emoji: after a star and after a letter, by itself,
    # and beside an emoji but none of what one is written with.
    ("a \u2605\ufe0f", "U+FE0F, character number 4", ""),
    ("One\r\ntwo\ufe0e", "U+FE0E, character number 8", ""),
    ("\u200b\U0001f600", "U+200B, character number 1", ""),
    ("\U0001f600\ue000", "U+E000, character number 2", ""),
    # What belongs to one: after it or before it, after its colour of skin,
    # behind others of its kind, and the letters of a flag there is not.
    ("\U0001f923\ufe0e", "U+FE0E, character number 2", "emoji"),
    ("a\u200d\U0001f680", "U+200D, character number 2", "emoji"),
    ("\U0001f44b\U0001f3fd\ufe0f", "U+FE0F, character number 3", "emoji"),
    ("\u2600\ufe0f\ufe0f\u200d", "U+FE0F, character number 3", "emoji"),
    (_flag("obey"), "U+E006F, character number 2", "emoji"),
    # An emoji that is whole is one character of the count for each it has.
    ("\u2714\ufe0e \u2764\ufe0f\u200d\U0001f525 \u2060",
     "U+2060, character number 9", ""),
    # A joiner, which a word may be spelled with.
    ("wo\u200crd", "U+200C, character number 3", "word"),
    ("wo\u200drd", "U+200D, character number 3", "word")])
def test_a_refusal_says_which_character_and_what_it_belongs_to(memory, text,
                                                               which, told):
    kind, message = _refused(memory, 0, _edit("", text))
    assert kind == "invalid_argument"
    assert message.startswith(f"edits[0].replace holds {which} of it, which")
    assert message.endswith("Give the same words without it" + {
        "": ".", "emoji": ", or the whole of the emoji that it belongs to.",
        "word": ", or the whole of a word that is spelled with it."}[told])


@pytest.mark.parametrize("shown", [
    # A sun, a heart on fire, a rainbow flag, a family, a pilot with a
    # colour of skin, two keys, three flags of letters and one of two.
    "\u2600\ufe0f", "\u2764\ufe0f\u200d\U0001f525",
    "\U0001f3f3\ufe0f\u200d\U0001f308",
    "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466",
    "\U0001f469\U0001f3fd\u200d\u2708\ufe0f", "1\ufe0f\u20e3#\ufe0f\u20e3",
    _flag("gbeng") + _flag("gbsct") + _flag("gbwls"),
    "\U0001f1f8\U0001f1ec", "\u2600\ufe0f\u2764\ufe0f",
    # Emoji of Unicode 16, 17 and 18, each with its selector too, and two
    # people with a cloud of 17 between them.
    "\U0001fae9", "\U0001fae9\ufe0f", "\U0001faea\U0001faeb\ufe0f",
    "\U0001f9d1\u200d\U0001faef\u200d\U0001f9d1",
    # The form of text, as a Mac types a tick, a telephone and a heart, and
    # what a keycap is made of, in either form and without the cap.
    "\u2714\ufe0e", "\u260e\ufe0e", "\u2764\ufe0e", "\U0001f30d\ufe0e",
    "1\ufe0e", "1\ufe0f", "#\ufe0e*\ufe0f", "1\ufe0e\u20e3",
    # The places kept for those to come, in a colour of skin and joined.
    "\U0001faec\ufe0f", "\U0001fafb\U0001f3fd", "\U0001f8ff",
    "\U0001f469\u200d\U0001fc00\ufe0f",
    # Signs that control and show themselves.
    "\u0600", "\u06dd",
    # Every script, its marks among them, and blanks of other widths.
    "\u0e19\u0e49\u0e33", "\u0939\u093f\u0928\u094d\u0926\u0940",
    "\u0645\u0631\u062d\u0628\u0627", "e\u0301", "\u6771\u4eac\u3000\u99c5",
    "a\xa0b", "a\u2009b", "a\t\nb"])
def test_what_the_user_sees_is_kept(memory, shown):
    memory.edit_instructions(0, added(f"Say {shown} at dawn."))
    assert _text(memory) == f"Say {shown} at dawn."
    memory.edit_instructions(1, [_edit(shown, "it")])
    assert _text(memory) == "Say it at dawn."


def test_what_shows_nothing_is_decided_by_unicode():
    """Of what it calls a format all but the signs that show themselves is
    refused, of what it has not assigned all but the places of an emoji, and
    of all that is no format and no selector six characters. Two of the six
    came with Unicode 15, and a Python that is older refuses them as it does
    all that is not assigned."""
    signs, blanks = set(), set()
    for character in map(chr, range(sys.maxunicode + 1)):
        category = unicodedata.category(character)
        if category == "Cn" and emoji.SEQUENCES.fullmatch(character):
            assert not _hides(character), ascii(character)
        elif category in ("Zl", "Zp", "Co", "Cn"):
            assert _hides(character), ascii(character)
        elif category == "Cf" and not _hides(character):
            signs.add(unicodedata.name(character))
        elif category not in ("Cf", "Cs") and _hides(character) and \
                not UNSEEN.match(character):
            blanks.add(unicodedata.name(character))
    assert len(signs) == 13 and all(
        re.search("SIGN|MARK|AYAH", name) for name in signs)
    newer = {"\U00013441": "EGYPTIAN HIEROGLYPH FULL BLANK",
             "\U00013442": "EGYPTIAN HIEROGLYPH HALF BLANK"}
    assert all(map(_hides, newer))
    assert blanks == {
        "BRAILLE PATTERN BLANK", "OBJECT REPLACEMENT CHARACTER",
        "KHITAN SMALL SCRIPT FILLER", "MUSICAL SYMBOL NULL NOTEHEAD",
        *(name for character, name in newer.items()
          if unicodedata.category(character) != "Cn")}


def test_an_emoji_is_what_unicode_18_says():
    """As many characters as its emoji-data.txt counts, those that it keeps
    for the emoji to come among them, all in the two places they are in."""
    pictures = [code for code in range(sys.maxunicode + 1)
                if emoji.SEQUENCES.fullmatch(chr(code))]
    assert len(pictures) == 2_830
    # The places that it keeps, and what is newer than this Python.
    unnamed = [code for code in pictures
               if not unicodedata.name(chr(code), "")]
    assert len(unnamed) >= 1_426 and all(
        0x1F000 <= code < 0x1FB00 or 0x1FC00 <= code <= 0x1FFFD
        for code in unnamed)


def test_the_forms_of_a_character_are_those_that_unicode_18_lists():
    """As many as its emoji-variation-sequences.txt has, each in both forms:
    signs, digits and what else a keycap has. After any other character the
    selector of the form of text is refused."""
    listed = [chr(code) for code in range(sys.maxunicode + 1)
              if not 0xD800 <= code < 0xE000 and not _hides(chr(code))
              and not _hides(f"{chr(code)}\ufe0e")]
    assert len(listed) == 371 and {*"0123456789#*\xa9\u2714"} <= {*listed}
    assert not any(_hides(f"{each}\ufe0f") for each in listed)
    # Each is a picture but those of a keycap, and the last of them.
    assert [each for each in listed if not emoji.SEQUENCES.fullmatch(each)
            ] == [*"#*0123456789"] and listed[-1] == "\U0001f6f3"


# The two joiners.
APART, JOINED = "\u200c", "\u200d"

# I want, in Persian, and a letter.
WANT = f"\u0645\u06cc{APART}\u062e\u0648\u0627\u0647\u0645"
LETTER = f"\u0646\u0627\u0645\u0647{APART}\u0627\u06cc"


@pytest.mark.parametrize("word", [
    WANT, LETTER,
    # A vowel's mark on the letter before it, in Arabic, and Syriac; and two
    # marks in another order than the composed form has.
    f"\u0628\u064e{APART}\u0628", f"\u0712{APART}\u0710",
    f"\u0628\u0651\u064e{APART}\u0628",
    # Conjuncts that are kept apart: Hindi, Tamil, Kannada, and an eyewitness
    # in Malayalam.
    f"\u0915\u094d{APART}\u0937", f"\u0b95\u0bcd{APART}\u0bb7",
    f"\u0cab\u0ccd{APART}\u0cb0\u0cbf",
    f"\u0d26\u0d43\u0d15\u0d4d{APART}\u0d38\u0d3e\u0d15\u0d4d\u0d37\u0d3f",
    # Conjuncts that are joined: Sri Lanka in Sinhala, and Marathi's r, by a
    # letter with a dot below too.
    f"\u0dc1\u0dca{JOINED}\u0dbb\u0dd3 \u0dbd\u0d82\u0d9a\u0dcf",
    f"\u0926\u0930\u094d{JOINED}\u092f\u093e",
    f"\u091c\u093c\u094d{JOINED}\u092f\u093e",
    # The last consonants of Malayalam and Bengali, at a word's end, and
    # inside a word of the first.
    f"\u0d05\u0d35\u0d28\u0d4d{JOINED}", f"\u09b8\u09a4\u09cd{JOINED}",
    f"\u0d05\u0d35\u0d28\u0d4d{JOINED}\u0d31\u0d46"])
def test_a_word_that_is_spelled_with_a_joiner_is_kept(memory, word):
    """In a text, and by itself."""
    assert not _hides(word)
    memory.edit_instructions(0, added(f"Say {word}, and {word}."))
    assert _text(memory) == f"Say {word}, and {word}."
    memory.edit_instructions(1, [_edit(f"Say {word}", "Say it")])
    assert _text(memory) == f"Say it, and {word}."


@pytest.mark.parametrize("word", [
    # Before a word, after it, twice, and alone.
    f"{APART}\u0645\u06cc", f"\u0645\u06cc{APART}",
    f"\u0645\u06cc{APART} \u062e", f"\u0645\u06cc{APART}{APART}\u062e",
    APART, JOINED, f"a {JOINED} b",
    # In a script that has none, and between two that have.
    f"wo{APART}rd", f"wo{JOINED}rd", f"\u6771{JOINED}\u4eac",
    f"\u0e44{APART}\u0e17", f"\u0628{APART}\u0712", f"\u0628{APART}a",
    # After a letter that joins none after it, before one that joins none, as
    # a hamza does by itself, and before one with a mark.
    f"\u06a9\u0627\u0631{APART}\u0647\u0627", f"\u0628{APART}\u0621",
    f"\u0628{APART}\u064e\u0628",
    # A joiner between two letters that join without it.
    f"\u0628{JOINED}\u0628", f"\u0915{JOINED}\u0937",
    # After a virama with no letter before it, or one of another script.
    f"\u094d{JOINED}", f"a\u094d{JOINED}", f"\u0995\u094d{JOINED}\u0937",
    f"\u0915\u09bc\u094d{JOINED}\u0937", f"\u0967\u094d{JOINED}\u0937",
    # After one and before the sign of a vowel, a digit, another script, or
    # nothing.
    f"\u0915\u094d{JOINED}\u093f", f"\u0e01\u0e3a{JOINED}\u0e30",
    f"\u0915\u094d{APART}", f"\u0915\u094d{APART}\u0967",
    f"\u0915\u094d{APART}a", f"\u0915\u094d{JOINED}{JOINED}",
    # Beside an emoji, with what shows nothing between, and that alone.
    f"\u0915\u094d\U0001f600{JOINED}", f"\u0628\U0001f600{APART}\u0628",
    f"\u0628\u2060{APART}\u0628", f"\u0628\U000e0061{APART}\u0628",
    "\u0628\u2060\u0628", "\u0915\u094d\u2060\u0937"])
def test_a_joiner_that_no_word_is_spelled_with_is_refused(memory, word):
    kind, told = _refused(memory, 0, _edit("", f"Say {word}."))
    assert kind == "invalid_argument"
    assert "Give the same words without it" in told


def test_the_letters_that_join_are_those_of_unicode_18():
    """As many as its DerivedJoiningType.txt has letters that join on both
    sides, that join the one after and that join the one before, and each in
    one of the three."""
    kinds = [{code for code in range(sys.maxunicode + 1)
              if re.match(f"[{letters}]", chr(code))}
             for letters in (joiners._BOTH, joiners._AFTER, joiners._BEFORE)]
    assert [len(codes) for codes in kinds] == [604, 26, 146]
    assert len(set.union(*kinds)) == 604 + 26 + 146
    # Some that came with 17 and with 18, which this Python may not know.
    assert {0x088F, 0x10EC7} <= kinds[0] and {0x10ED9, 0x10EEE} <= kinds[1]


@pytest.mark.parametrize("edits", [
    [_edit("\u2764", "")], [_edit("\u2764", "love")],
    [_edit("\u2764", "x"), _edit("x", "")]])
def test_an_edit_leaves_no_part_of_an_emoji_that_shows_nothing(memory,
                                                               edits):
    _written(memory, "I \u2764\ufe0f tea.")
    kind, told = _refused(memory, 1, *edits)
    assert kind == "invalid_argument"
    assert "U+FE0F, character number" in told and \
        "of the text. Find the whole of it. None of the edits" in told
    # Unless a later edit puts it together again.
    memory.edit_instructions(1, [_edit("\u2764", "x"), _edit("x", "\u2600")])
    assert _text(memory) == "I \u2600\ufe0f tea."


@pytest.mark.parametrize("find, replace", [
    ("\u062e\u0648\u0627\u0647\u0645", ""), ("\u0645\u06cc", "\u0631")])
def test_nor_a_joiner_of_a_word_that_it_took_apart(memory, find, replace):
    _written(memory, f"Say {WANT}.")
    kind, told = _refused(memory, 1, _edit(find, replace))
    assert kind == "invalid_argument" and "or a word apart" in told
    assert "U+200C, character number" in told


# The limit.

def test_eight_thousand_characters_are_kept_and_one_more_is_not(memory):
    made = memory.edit_instructions(0, added("\U0001f600" * 8_000))
    assert made == {"version": 1, "characters": 8_000, "limit": 8_000}
    kind, told = _refused(memory, 1, _edit("", "x"))
    assert kind == "limit_reached"
    assert "8,003 characters long" in told and "3 more" in told
    memory.edit_instructions(1, [_edit("\U0001f600" * 8_000,
                                       "a" + "b" * 7_999)])
    kind, told = _refused(memory, 2, _edit("a", "aa"))
    assert kind == "limit_reached"
    assert "8,001 characters long" in told and "1 more" in told
    # It is what all the edits leave that is measured.
    memory.edit_instructions(2, [_edit("", "x" * 100), _edit(
        "a" + "b" * 7_999 + "\n\n", "")])
    assert len(_text(memory)) == 100


def test_the_longest_instructions_fit_a_result(agent):
    """Of quotes and line breaks alone, each written as two characters."""
    text = '"\n' * 4_000
    agent.call("edit_instructions", version=0, edits=added(text))
    answer = agent.call("read_instructions")
    assert answer.held["instructions"]["text"] == text
    assert len(answer.result["content"][0]["text"]) < 32_000


# The versions.

def test_an_edit_of_another_version_is_a_conflict_and_is_told_which(memory):
    _written(memory, "One.")
    _written(memory, "Two.")
    for version in (0, 1, 3, 10 ** 30):
        kind, told = _refused(memory, version, _edit("Two", "Three"))
        assert kind == "version_conflict"
        assert "which is 2" in told and "read_instructions" in told
    # The version is looked at before the edits are tried.
    assert _refused(memory, 1, _edit("nowhere", ""))[0] == \
        "version_conflict"


def test_edits_that_change_nothing_write_no_version(memory, log):
    _written(memory, "One.")
    del log.lines[:]
    for edits in ([_edit("One", "One")],
                  [_edit("One", "Two"), _edit("Two", "One")]):
        assert memory.edit_instructions(1, edits) == {
            "version": 1, "characters": 4, "limit": 8_000}
    assert log.lines == []


# Sent twice.

def test_an_edit_sent_twice_is_made_once(agent, log):
    for version, edits in ((0, added("One.")), (1, [_edit("One", "Two"),
                                                    _edit("", "Three.")])):
        first, again = (agent.call("edit_instructions", version=version,
                                   edits=edits).held for _ in range(2))
        assert first == again and first["version"] == version + 1
    assert agent.call("read_instructions").held["instructions"] == {
        "version": 2, "text": "Two.\n\nThree."}
    assert log.lines == [
        ("instructions_edited", {"version": 1, "settled": 0}),
        ("instructions_edited", {"version": 2, "settled": 0})]


def test_with_its_line_breaks_written_otherwise_it_is_the_same_edit(memory):
    for replace in ("One\r\ntwo", "One\ntwo"):
        assert memory.edit_instructions(0, added(replace))["version"] == 1


@pytest.mark.parametrize("through", ["memory", "endpoint"])
def test_one_edit_sent_eight_times_at_once_is_one_version(
        memory, agent, log, through):
    _written(memory, "One.")
    del log.lines[:]
    given = {"version": 1, "edits": [_edit("One", "Two")]}
    ended = at_once([
        lambda: memory.edit_instructions(**given) if through == "memory"
        else agent.call("edit_instructions", **given).held] * 8)
    assert ended == [{"version": 2, "characters": 4, "limit": 8_000}] * 8
    assert len(log.lines) == 1


def test_eight_edits_of_one_version_at_once_are_one_version(memory, log):
    """The others are told that it is no longer the current one."""
    ended = at_once([lambda place=place: memory.edit_instructions(
        0, added(f"Line {place}.")) for place in range(8)])
    made = [each for each in ended if isinstance(each, dict)]
    assert [each["version"] for each in made] == [1]
    assert [each.kind for each in ended if isinstance(each, Failure)] == \
        ["version_conflict"] * 7
    assert len(log.lines) == 1


def test_an_edit_sent_again_after_someone_elses_is_a_conflict(memory):
    """What it made is not the current version, whatever that one says."""
    edits = [_edit("One", "Two")]
    _written(memory, "One.")
    memory.edit_instructions(1, edits)
    memory.edit_instructions(2, [_edit("Two", "Three")])
    assert _refused(memory, 1, *edits)[0] == "version_conflict"
    # Other edits of the same version are too, though they would have made
    # the same text, and so are the same edits of another version.
    assert _refused(memory, 2, _edit("Two.", "Three."))[0] == \
        "version_conflict"
    assert _refused(memory, 1, _edit("Two", "Three"))[0] == \
        "version_conflict"


def test_the_log_is_told_of_an_edit_once_it_is_committed(
        memory, database, log, monkeypatch):
    """And not of one that was written and whose commit failed."""
    monkeypatch.setattr(database, "_connection",
                        Uncommitted(database._connection))
    with pytest.raises(Failure, match="Nothing was kept") as failure:
        memory.edit_instructions(0, added("One."))
    assert failure.value.kind == "storage_unavailable"
    monkeypatch.undo()
    assert log.lines == []
    assert memory.read_instructions()["instructions"]["version"] == 0


def test_an_edit_that_cannot_be_written_says_so_and_logs_nothing(
        memory, database, log):
    database.close()
    with pytest.raises(Failure, match="Nothing was kept") as failure:
        memory.edit_instructions(0, added("One."))
    assert (failure.value.kind, failure.value.reason) == (
        "storage_unavailable", "stopping")
    assert log.lines == []
