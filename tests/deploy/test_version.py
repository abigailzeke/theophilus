"""The version, held in one place: __version__ in src/theophilus, which
the wheel is named by and the log's first entry says. The App is built into
that package and is published nowhere by itself, so its package.json and
its lockfile hold no version of their own, which could be left behind."""

import json
import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WEB = REPO / "web"


def held(name):
    return json.loads((WEB / name).read_text(encoding="utf-8"))


def test_the_package_takes_its_version_from_the_one_place():
    with open(REPO / "pyproject.toml", "rb") as file:
        project = tomllib.load(file)
    assert "version" not in project["project"]
    assert project["project"]["dynamic"] == ["version"]
    path = project["tool"]["hatch"]["version"]["path"]
    assert path == "src/theophilus/__init__.py"
    assert re.findall(r'^__version__ = "\d+\.\d+\.\d+"$',
                      (REPO / path).read_text(encoding="utf-8"), re.M)


def test_the_app_is_published_nowhere_and_holds_no_version():
    assert held("package.json")["private"] is True
    assert "version" not in held("package.json")
    lockfile = held("package-lock.json")
    assert "version" not in lockfile
    assert "version" not in lockfile["packages"][""]
