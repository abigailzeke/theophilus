"""Theophilus's own tests, a root of their own: run them as
`pytest tests/theophilus`. The package is imported from the source beside
these tests, whatever copy is installed, and the fakes of the ports are in
fakes.py."""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[2] / "src")
if sys.path[:1] != [SOURCE]:
    sys.path.insert(0, SOURCE)
