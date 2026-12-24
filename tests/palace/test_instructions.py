"""read_instructions and edit_instructions: what an edit does and what refuses
it, the versions it makes, and an edit that is sent twice or rests on a
version that is no longer the current one."""

import re
import sys
import unicodedata

import pytest

from palace.core.failures import Failure
from palace.core.texts import hides
from palace.ports.words import UNSEEN
from support import Uncommitted, added, at_once


def _edit(find, replace):
    return {"find": find, "replace": replace}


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
    assert "edits holds 1 to 20 items" in told.failure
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
    # assigned: a letter, an emoji to come, and what never will be.
    "\ue000", "\uf8ff", "\U000f0000", "\U0010fffd", "\u0378", "\U0001f8ff",
    "\U0001f1ad\ufe0f\U0001fc00", "\uffff",
    # What is drawn as a blank: of Braille, of an annotation, of an object,
    # of hieroglyphs, of Khitan and of music.
    "\u2800", "\ufff9", "\ufffa", "\ufffb", "\ufffc", "\U00013430",
    "\U00013441", "\U00016fe4", "\U0001d159",
    # The choice of how a character is drawn, where there is no emoji.
    "\ufe0f", "\u845b\U000e0100", "1\ufe0f", "a\ufe0f",
    # What is no whole emoji, or is more than one.
    "\U0001f469\u200d", "\u200d\U0001f680", "a\u200d\U0001f680",
    "\U0001f469\u200d\u200d\U0001f680", "\u2600\ufe0f\ufe0f", "\u2600\ufe0e",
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
    assert told.startswith(f"edits[1].{name} holds a character that shows "
                           f"nothing")
    assert "Give the same words without it" in told


@pytest.mark.parametrize("shown", [
    # A sun, a heart on fire, a rainbow flag, a family, a pilot with a
    # colour of skin, two keys, three flags of letters and one of two.
    "\u2600\ufe0f", "\u2764\ufe0f\u200d\U0001f525",
    "\U0001f3f3\ufe0f\u200d\U0001f308",
    "\U0001f468\u200d\U0001f469\u200d\U0001f467\u200d\U0001f466",
    "\U0001f469\U0001f3fd\u200d\u2708\ufe0f", "1\ufe0f\u20e3#\ufe0f\u20e3",
    _flag("gbeng") + _flag("gbsct") + _flag("gbwls"),
    "\U0001f1f8\U0001f1ec", "\u2600\ufe0f\u2764\ufe0f",
    # The newest emoji there is, and signs that control and show themselves.
    "\U0001fae9", "\u0600", "\u06dd",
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
    refused, and of all that is no format and no selector six characters."""
    signs, blanks = set(), set()
    for character in map(chr, range(sys.maxunicode + 1)):
        category = unicodedata.category(character)
        if category in ("Zl", "Zp", "Co", "Cn"):
            assert hides(character), ascii(character)
        elif category == "Cf" and not hides(character):
            signs.add(unicodedata.name(character))
        elif category not in ("Cf", "Cs") and hides(character) and \
                not UNSEEN.match(character):
            blanks.add(unicodedata.name(character))
    assert len(signs) == 13 and all(
        re.search("SIGN|MARK|AYAH", name) for name in signs)
    assert blanks == {
        "BRAILLE PATTERN BLANK", "OBJECT REPLACEMENT CHARACTER",
        "EGYPTIAN HIEROGLYPH FULL BLANK", "EGYPTIAN HIEROGLYPH HALF BLANK",
        "KHITAN SMALL SCRIPT FILLER", "MUSICAL SYMBOL NULL NOTEHEAD"}


@pytest.mark.parametrize("edits", [
    [_edit("\u2764", "")], [_edit("\u2764", "love")],
    [_edit("\u2764", "x"), _edit("x", "")]])
def test_an_edit_leaves_no_part_of_an_emoji_that_shows_nothing(memory,
                                                               edits):
    _written(memory, "I \u2764\ufe0f tea.")
    kind, told = _refused(memory, 1, *edits)
    assert kind == "invalid_argument"
    assert "Find the whole of the emoji. None of the edits" in told
    # Unless a later edit puts it together again.
    memory.edit_instructions(1, [_edit("\u2764", "x"), _edit("x", "\u2600")])
    assert _text(memory) == "I \u2600\ufe0f tea."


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
