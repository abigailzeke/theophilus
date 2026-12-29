"""The readme's Quick start gives no command of its own: each is one of the
install's on its deployment's page, to the byte and in the page's order, so
that a command changed in one of the two is not left as it was in the
other."""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PAGES = {"Docker": "docs/docker.md", "From source on macOS": "docs/macos.md"}


def part(page, heading):
    """What a page has under one of its headings, down to the next."""
    text = (REPO / page).read_text(encoding="utf-8")
    return text.split(f"\n## {heading}\n")[1].split("\n## ")[0]


# What stands before the first deployment, and each deployment's part by its
# heading.
BEFORE, *PARTS = part("README.md", "Quick start").split("\n### ")
PARTS = dict(each.split("\n", 1) for each in PARTS)


def commands(text):
    """The lines of the blocks of code of text, in order, each without the
    indentation that its block has in a list."""
    return [line.removeprefix(indent) for indent, block in
            re.findall(r"^( *)```.*?\n(.*?)^\1```", text, re.M | re.S)
            for line in block.splitlines()]


def test_every_command_is_in_the_part_of_a_deployment_with_a_page():
    assert commands(BEFORE) == []
    assert PARTS.keys() == PAGES.keys()


@pytest.mark.parametrize("heading, page", PAGES.items(), ids=PAGES)
def test_each_command_stands_on_the_page_in_the_same_order(heading, page):
    given = commands(PARTS[heading])
    assert given
    on_page = iter(commands(part(page, "Install")))
    # Each is looked for after the one before it, so the first that is
    # missing here is the one at fault.
    assert [line for line in given if line not in on_page] == []
