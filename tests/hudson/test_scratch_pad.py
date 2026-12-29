"""The scratch pad, over a store of its own: the page, and what each way of
changing it does at its limit and one past it."""

import pytest

from hudson.core.passages import edited
from hudson.core.tool import NOTHING_CHANGED, Refused
from support import EDIT, READ, drawn, seeds


def read(pad):
    return pad.call(READ, {}, None)


def edit(pad, **given):
    return pad.call(EDIT, given, None)


def write(pad, text):
    """Make the page this text, whatever it was."""
    return edit(pad, whole={"text": text,
                            "revision": read(pad)["revision"]})


@pytest.fixture
def refused(pad):
    """Sees an edit refused, with the page left as it was in all of it, and
    gives the sentence it was refused with."""
    def refused(**given):
        before = read(pad)
        with pytest.raises(Refused) as told:
            edit(pad, **given)
        assert read(pad) == before
        return str(told.value)
    return refused


def test_a_page_never_written_is_empty_at_revision_0(pad):
    assert read(pad) == {"text": "", "revision": 0, "changed": None,
                         "room": 20_000}


def test_each_change_raises_the_revision_by_one_and_says_when(pad):
    changed = []
    for revision, given in enumerate([
            {"add": "bread"}, {"edits": [{"old": "bread", "new": "rye"}]},
            {"whole": {"text": "", "revision": 2}}], 1):
        assert edit(pad, **given)["revision"] == revision
        page = read(pad)
        assert page["revision"] == revision
        changed.append(page["changed"])
    assert changed == sorted(changed) and all(
        each.endswith("+00:00") for each in changed)


def test_what_is_added_stands_on_a_line_of_its_own(pad):
    for added, page in [("bread", "bread"), ("milk\n", "bread\nmilk\n"),
                        ("  eggs", "bread\nmilk\n  eggs"),
                        ("\n", "bread\nmilk\n  eggs\n\n")]:
        edit(pad, add=added)
        assert read(pad)["text"] == page


def test_the_page_is_kept_as_it_is_written(pad):
    """Its blank lines, the space at the ends of its lines, a tab, and what
    would be markup elsewhere."""
    page = "\n\n  # not a title  \n\t<b>&amp;</b>\\n %s {0}\n\n"
    write(pad, page)
    assert read(pad)["text"] == page


@pytest.mark.parametrize("seed", seeds(3))
def test_letters_outside_the_basic_plane_count_as_one(pad, seed):
    page = drawn(seed, 19_990) + \
        "\U0001f95b\U00020000\U0001f469\u200d\U0001f9b0"
    assert write(pad, page)["room"] == 5
    assert read(pad)["text"] == page
    assert edit(pad, edits=[{"old": "\U0001f469\u200d\U0001f9b0",
                             "new": "\U0001f468" * 8}])["room"] == 0


def test_the_page_holds_20_000_characters_and_not_one_more(pad, refused):
    assert write(pad, "é" * 20_000)["room"] == 0
    for given in ({"add": "x"}, {"edits": [{"old": "é" * 20_000,
                                            "new": "é" * 20_001}]},
                  {"whole": {"text": "é" * 20_001, "revision": 1}}):
        assert "20,00" in refused(**given)
    write(pad, "é" * 19_998)
    assert "20,001 characters, which is 1 more" in refused(add="xy")
    assert edit(pad, add="x")["room"] == 0
    assert read(pad)["text"] == "é" * 19_998 + "\nx"


def test_the_page_may_be_past_its_limit_between_two_edits(pad):
    write(pad, "a" + "b" * 19_999)
    assert edit(pad, edits=[{"old": "a", "new": "a" * 50},
                            {"old": "a" * 50, "new": "c"}])["room"] == 0


@pytest.mark.parametrize("sign", ["\0", "\a", "\r", "\x1b", "\x7f", "\x85",
                                  "\x9f", "\ud83e", "\udd5b"])
def test_a_control_character_and_half_a_pair_are_refused(pad, refused, sign):
    write(pad, "one\ntwo")
    for given in ({"add": f"x{sign}"}, {"whole": {"text": f"a\nb\nc{sign}",
                                                  "revision": 1}},
                  {"edits": [{"old": "two", "new": f"y\nz{sign}"}]}):
        assert f"Line 3 of the page would hold U+{ord(sign):04X}" in \
            refused(**given)


def test_a_line_feed_and_a_tab_are_kept(pad):
    write(pad, "a\tb\nc")
    assert read(pad)["text"] == "a\tb\nc"


def test_whole_gives_the_page_as_it_was(pad):
    write(pad, "the old page")
    assert edit(pad, whole={"text": "", "revision": 1}) == {
        "revision": 2, "room": 20_000, "was": "the old page"}
    assert read(pad)["text"] == ""


@pytest.mark.parametrize("revision", [0, 1, 3])
def test_whole_is_refused_over_a_page_at_another_revision(pad, refused,
                                                          revision):
    edit(pad, add="one")
    edit(pad, add="two")
    told = refused(whole={"text": "new", "revision": revision})
    assert "revision 2" in told and "Read it" in told
    assert edit(pad, whole={"text": "new", "revision": 2})["revision"] == 3


def test_whole_is_refused_over_a_page_never_written_but_at_0(pad, refused):
    assert "revision 0" in refused(whole={"text": "new", "revision": 1})


# An edit by passages, from the edits to what they leave.

def test_edits_are_made_in_their_order_each_on_what_the_last_left():
    assert edited("one two", [{"old": "one", "new": "two one"},
                              {"old": "two one two", "new": "three"},
                              {"old": "three", "new": "a\nb"},
                              {"old": "\n", "new": ""}]) == "ab"


@pytest.mark.parametrize("text, edits, place, why", [
    ("milk", [("bread", "rye")], 0, "is not in the text"),
    ("Milk", [("milk", "rye")], 0, "is not in the text"),
    ("e\u0301", [("\u00e9", "e")], 0, "is not in the text"),
    ("milk milk", [("milk", "rye")], 0, "more than once"),
    # Two places that overlap are two.
    ("aaa", [("aa", "b")], 0, "more than once"),
    # Once, and only until the edit before it is made.
    ("milk", [("milk", "rye"), ("milk", "oats")], 1, "is not in the text"),
    ("milk", [("milk", "milk milk"), ("milk", "rye")], 1, "more than once"),
    ("a b c", [("a", "1"), ("b", "2"), ("d", "3")], 2, "is not in the text"),
])
def test_an_edit_that_cannot_be_made_is_named_and_refuses_them_all(
        pad, refused, text, edits, place, why):
    write(pad, text)
    told = refused(edits=[{"old": old, "new": new} for old, new in edits])
    assert f"edits[{place}].old" in told and why in told
    assert NOTHING_CHANGED in told


def test_a_passage_that_is_there_once_only_after_an_earlier_edit(pad):
    write(pad, "milk, milk")
    edit(pad, edits=[{"old": "milk, ", "new": ""},
                     {"old": "milk", "new": "rye"}])
    assert read(pad)["text"] == "rye"


def test_the_page_has_no_panel_yet(pad):
    assert pad.panels() == ()
