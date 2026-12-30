"""For the whole-path tests of what else a message's run is given: each run of
one has a line of the time that the message was taken at, which is another at
every run of a test and is test_composition.py's to hold."""

import re

LINE = re.compile(
    r"(?:^|\n\n)Added by Theophilus, not written by the user\. The local time "
    r"of this message is [A-Z][a-z]+ \d{1,2} [A-Z][a-z]+ \d{4}, \d\d:\d\d, "
    r"UTC[+-]\d\d:\d\d\.")


def without_time(given):
    """What a message's run was given, without that line, which it has
    once."""
    left, times = LINE.subn("", given)
    assert times == 1, given
    return left
