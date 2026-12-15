"""The one rule breaks a tag of every name that a template or a part uses,
in every form a model could read as one: opening, closing and
self-closing; with attributes; in any case; with white space or
characters that show nothing inside it; across two lines; at the end of
the text. A name is a tag's whole name, so a word that only begins with
one, as <daydream> begins with day, is shown as it was written, and so is
anything else that only looks like a tag. The rule applied twice gives
what it gave once."""

import pytest

from mindpalace.logic.text import block
from mindpalace.prompts import TAGS, break_structure

SHOWING_NOTHING = ("\u200b", "\u200d", "\u2060", "\ufeff", "\u00ad")


def forms(tag):
    """The forms of a tag, each with the < that must be broken first."""
    upper = tag.upper()
    mixed = tag[0].upper() + tag[1:]
    middle = len(tag) // 2
    found = [f"<{tag}>", f"</{tag}>", f"<{tag}/>", f"<{tag} />",
             f'<{tag} id="7" kind="x">', f"<{upper}>", f"</{mixed}>",
             f"< {tag}>", f"</ {tag} >", f"< / {tag}>", f"<\t/{tag}>",
             f"<\n/{tag}>", f"</{tag}\n>", f"<{tag}\nid=\"1\">",
             f"text ends </{tag}", f"</{tag}-x>", f"</{tag}\x7f>"]
    for nothing in SHOWING_NOTHING:
        found += [f"<{nothing}/{tag}>", f"</{nothing}{tag}>",
                  f"</{tag[:middle]}{nothing}{tag[middle:]}>",
                  f"</{tag}{nothing}>"]
    return found


@pytest.mark.parametrize("tag", sorted(TAGS))
def test_every_form_of_every_tag_is_broken(tag):
    for text in forms(tag):
        shown = break_structure(text)
        at = text.index("<")
        assert shown == f"{text[:at + 1]}\\{text[at + 1:]}", text
        assert break_structure(shown) == shown


@pytest.mark.parametrize("tag", sorted(TAGS))
def test_a_word_that_only_begins_with_a_tags_name_is_shown_as_written(tag):
    for text in (f"<{tag}zz>", f"</{tag}zz>", f"<{tag}9 a=\"1\">",
                 f"<{tag.upper()}Q/>"):
        assert break_structure(text) == text


@pytest.mark.parametrize("text", [
    "<daydream>", "a <rowboat> and a <pageant>", "<eventually>",
    "<periodical issue=\"3\">", "</weekend>", "<monthly>", "<rowan/>",
    "<Summarys>", "<outputs>", "<examples>", "<subjects>",
    "a < b", "<3", "x<y", "<<>>", "< >", "</>", "<b>bold</b>", "<!-- x -->",
])
def test_what_only_looks_like_a_tag_is_shown_as_written(text):
    assert break_structure(text) == text


def test_a_longer_name_that_is_a_tag_is_still_broken():
    assert break_structure("<day_start> <days> </messages>") == \
        "<\\day_start> <\\days> <\\/messages>"


def test_a_block_shows_such_words_as_they_were_written():
    text = "<daydream> on the <rowboat>, then </message>"
    assert block("message", [], text) == (
        "<message>\n<daydream> on the <rowboat>, then <\\/message>\n"
        "</message>")
