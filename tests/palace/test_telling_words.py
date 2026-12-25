"""The words by which what tells of the same as an episode is looked for, and
the common ones, which are left out of them."""

import hashlib

import pytest

from palace.core import limits
from palace.core.common_words import COMMON, ENGLISH, WORDED_IN
from palace.core.failures import Failure
from palace.core.words import telling_words, words


@pytest.mark.parametrize("text, found", [
    ("The ferry was late, and the Ferry sank.", ["ferry", "late", "sank"]),
    # Common in whatever case, and by whichever apostrophe.
    ("HE didn\u2019t say it's that; DIDN'T he?", []),
    ("They told Mara that she'd asked", ["Mara"]),
    ("", []), ("\u2026 !", []),
    # A word by the punctuation inside it is one, and a final 's is dropped.
    ("Mara's well-known boat", ["Mara", "well-known", "boat"]),
    ("a to-do list", ["to-do", "list"])])
def test_the_words_of_an_episode_are_those_that_are_not_common(text, found):
    assert telling_words(text, ()) == tuple(found)


def test_the_names_of_the_parties_are_left_out_by_their_words():
    """The names that they had before among them."""
    names = ["Ines Marlow", "Inny", "Leo"]
    assert telling_words("INES told Leo that Inny's uncle, Mr Marlow, and "
                         "Leopold sang.", names) == (
        "uncle", "Mr", "Leopold", "sang")


def test_a_word_of_nine_parts_is_passed_over_and_refuses_nothing():
    """Where a search that somebody typed is told of it."""
    eight = "a-b-c-d-e-f-g-h"
    assert limits.WORD_PARTS == 8
    assert telling_words(f"boat {eight} sank", ()) == ("boat", eight, "sank")
    assert telling_words(f"boat {eight}-i sank", ()) == ("boat", "sank")
    with pytest.raises(Failure):
        words(f"boat {eight}-i sank")


@pytest.mark.parametrize("text, found", [
    # The cat ran up the harbour's roof, and slept.
    ("\u732b\u8dd1\u4e0a\u4e86\u6e2f\u53e3\u7684\u5c4b\u9876\uff0c\u7761\u4e86"
     "\u3002",
     ["\u732b\u8dd1", "\u8dd1\u4e0a", "\u4e0a\u4e86", "\u4e86\u6e2f",
      "\u6e2f\u53e3", "\u53e3\u7684", "\u7684\u5c4b", "\u5c4b\u9876",
      "\u7761\u4e86"]),
    # One alone, and what is written with spaces among them.
    ("\u6e2f\u3001\u732b", ["\u6e2f", "\u732b"]),
    ("\u6211\u7684iPhone 15\u5f88\u597d", ["\u6211\u7684", "iPhone", "15",
                                           "\u5f88\u597d"]),
    ("Rex-\u732b\u8dd1", ["Rex", "\u732b\u8dd1"]),
    # A mark goes with its letter, so that no word begins with one: Thai.
    ("\u0e17\u0e35\u0e48\u0e19\u0e35\u0e48", ["\u0e17\u0e35\u0e48\u0e19"
                                              "\u0e35\u0e48"]),
    # Korean has spaces.
    ("\uace0\uc591\uc774\uac00 \uc7a4\ub2e4", ["\uace0\uc591\uc774\uac00",
                                               "\uc7a4\ub2e4"])])
def test_without_spaces_each_two_characters_side_by_side_are_a_word(text,
                                                                    found):
    assert telling_words(text, ()) == tuple(found)


def test_a_name_without_spaces_is_left_out_two_by_two():
    """Of Lin Meiling, who went to the harbour, what is left holds no two
    characters of her name."""
    assert telling_words("\u6797\u7f8e\u73b2\u53bb\u6e2f\u53e3",
                         ["\u6797\u7f8e\u73b2"]) == (
        "\u73b2\u53bb", "\u53bb\u6e2f", "\u6e2f\u53e3")


def test_the_common_words_are_the_list_that_was_proved():
    """That of NLTK as its file has it, a word a line, and the words of
    saying, telling and asking."""
    assert hashlib.sha256("".join(f"{word}\n" for word in ENGLISH).encode()
                          ).hexdigest() == (
        "f6d005956f407dbc6ea32e5ff0c7e8e6f71488d3239b9023efdc7fc139d6375b")
    assert len(ENGLISH) == 198 and COMMON == {*ENGLISH, *WORDED_IN}
    assert telling_words("say says said tell tells told ask asks asked",
                         ()) == ()
