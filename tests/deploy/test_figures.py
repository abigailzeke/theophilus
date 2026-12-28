"""The readme's figures are what the script beside them draws, so that a
word changed in the script, or in a figure by hand, is not left in one of
the two alone. The script is run as docs/how_it_works.py says to run it, on
a copy of itself, since it writes beside where it stands.

Each figure has the steps that are listed under it on its page. Those of a
question are read down the figure, so each stands there once, under the one
before it."""

import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"
PAGES = {"how-it-works": DOCS.parent / "README.md",
         "how-the-dashboard-works": DOCS / "app.md"}


def figures(folder):
    return {path.name: path.read_bytes() for path in folder.glob("*.svg")}


def test_the_figures_are_what_their_script_draws(tmp_path):
    for script in DOCS.glob("*.py"):
        shutil.copy(script, tmp_path)
    done = subprocess.run([sys.executable, tmp_path / "how_it_works.py"],
                          capture_output=True, text=True, timeout=60)
    assert (done.returncode, done.stderr) == (0, "")
    drawn, held = figures(tmp_path), figures(DOCS)
    assert drawn.keys() == held.keys()
    assert [name for name in drawn if drawn[name] != held[name]] == []


def numbers(figure):
    """The numbers of a figure's steps, from its top down, each with how far
    down it stands."""
    root = ElementTree.parse(DOCS / f"{figure}.svg").getroot()
    texts = [("".join(text.itertext()), float(text.get("y")))
             for text in root.iter("{http://www.w3.org/2000/svg}text")]
    return sorted(((int(words), y) for words, y in texts if words.isdigit()),
                  key=lambda number: number[1])


def listed(figure):
    """The numbers of the list under a figure on its page."""
    under = PAGES[figure].read_text(encoding="utf-8").split(
        f"{figure}.svg", 1)[1]
    steps = re.search(r"(?:^\d+\. .+\n)+", under, re.MULTILINE).group()
    return [int(number) for number in re.findall(r"^\d+", steps,
                                                 re.MULTILINE)]


@pytest.mark.parametrize("figure", PAGES)
def test_a_figure_has_each_step_that_its_page_lists(figure):
    steps = listed(figure)
    assert steps == list(range(1, len(steps) + 1))
    assert sorted({number for number, _ in numbers(figure)}) == steps


def test_the_steps_of_a_question_stand_once_each_in_order_down_the_figure():
    figure = "how-the-dashboard-works"
    down = numbers(figure)
    assert [number for number, _ in down] == listed(figure)
    assert len({y for _, y in down}) == len(down)
