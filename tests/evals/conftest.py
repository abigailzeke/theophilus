"""The evaluation set's own tests, a root of their own: run them as
`pytest tests/evals`. The set lives at the repository's root, in evals/,
which pytest does not put on the path by itself. Every run here replays
hand-written outputs, or answers with a provider of the tests' own: no
model is called. HOME is the test's own folder."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA = Path(__file__).parent / "data"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """A home of the test's own, which a run never writes in."""
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


@pytest.fixture
def scratch(tmp_path):
    """The folder a run makes its own folder in, empty."""
    folder = tmp_path / "scratch"
    folder.mkdir()
    return folder


@pytest.fixture
def sample():
    from evals import cases

    return cases.load(DATA / "sample.json")
