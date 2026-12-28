"""The readme's figures are what the script beside them draws, so that a
word changed in the script, or in a figure by hand, is not left in one of
the two alone. The script is run as docs/how_it_works.py says to run it, on
a copy of itself, since it writes beside where it stands."""

import shutil
import subprocess
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"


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
