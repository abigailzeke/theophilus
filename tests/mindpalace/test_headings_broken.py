"""A line of stored text whose first character that shows something is #
is shown with a backslash before the #, after any line break, past
spaces, tabs and characters that show nothing; a # that is not the first
thing on its line, and one a backslash already stands before, are left as
they are; and the rule applied twice gives what it gave once."""

import pytest

from mindpalace.prompts import break_structure


@pytest.mark.parametrize("text, shown", [
    ("# x", "\\# x"),
    ("    # x", "    \\# x"),
    ("\t# x", "\t\\# x"),
    ("​# x", "​\\# x"),
    (" \t⁠﻿ #x", " \t⁠﻿ \\#x"),
    ("a\r# x", "a\r\\# x"),
    ("a # x", "a \\# x"),
    ("a\n\n  ### x", "a\n\n  \\### x"),
    ("a # x", "a # x"),
    ("a\nb # x #", "a\nb # x #"),
    ("\\# x", "\\# x"),
    ("a\n\\## x", "a\n\\## x"),
    ("x\\\n# y", "x\\\n\\# y"),
])
def test_a_leading_hash_is_shown_as_text(text, shown):
    assert break_structure(text) == shown
    assert break_structure(shown) == shown


def test_a_heading_laid_out_by_code_is_kept():
    assert break_structure("## Facts\n\n- # x", laid_out=True) == \
        "## Facts\n\n- # x"
