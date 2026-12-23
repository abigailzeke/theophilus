"""The memory service's own tests, a root of their own: run them as
`pytest tests/palace`. The package is imported from the source beside these
tests, whatever copy is installed. No test calls a model or the network, and
each has a folder of its own."""

import sys
from pathlib import Path

SOURCE = str(Path(__file__).resolve().parents[2] / "src")
if sys.path[:1] != [SOURCE]:
    sys.path.insert(0, SOURCE)
