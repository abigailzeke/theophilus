"""What the wheel is made of and what it brings in, each list whole and held in
this one place. The tests of a package see only that it is in the wheel."""

import tomllib
from pathlib import Path

PROJECT = tomllib.loads((Path(__file__).resolve().parents[2] /
                         "pyproject.toml").read_text(encoding="utf-8"))


def test_the_wheel_holds_these_packages_and_no_other():
    assert PROJECT["tool"]["hatch"]["build"]["targets"]["wheel"][
        "packages"] == ["src/theophilus", "src/mindpalace", "src/palace",
                        "src/hudson"]


def test_an_install_brings_in_these_and_what_they_need():
    assert PROJECT["project"]["dependencies"] == [
        "mcp==2.4.1", "sqlcipher3==0.6.5"]
