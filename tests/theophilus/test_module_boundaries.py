"""What each part that knows of the modules may know of the others, read from
the source as test_dashboard_boundaries.py reads the dashboard's: the list
knows the rule of names alone."""

import pytest

from test_boundaries import KNOWN, imports, is_standard

LIST = "theophilus.module_list"
NAMES = "theophilus.claude_code_tools"

# Each part, with every module and package it may import.
MAY_KNOW = {
    LIST: {NAMES},
}


@pytest.mark.parametrize("name", sorted(MAY_KNOW))
def test_each_part_knows_only_what_it_stands_on(name):
    source = KNOWN[name].read_text(encoding="utf-8")
    known = {module for module in imports(name, source)
             if module is None or not is_standard(module)}
    assert known <= MAY_KNOW[name]
