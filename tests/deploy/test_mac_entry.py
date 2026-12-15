"""The two commands a person runs, install.py and remove.py: each tells a
Python older than 3.11 which Python it needs, in a file that an older
Python can read, before it reads the rest of the install."""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from mac_support import DEPLOY
from install import too_old

COMMANDS = ["install.py", "remove.py"]


def test_a_python_older_than_3_11_is_told_which_python_it_needs():
    assert too_old((3, 10, 12)) == (
        "Theophilus needs Python 3.11 or later, and this is Python 3.10. Run "
        "this with a newer python3, such as Homebrew's or python.org's.")
    assert too_old((3, 9, 6, "final", 0)) is not None
    assert too_old((3, 11, 0)) is None
    assert too_old((3, 14, 10)) is None


@pytest.mark.parametrize("name", COMMANDS)
def test_each_command_is_read_by_a_python_as_old_as_3_7(name):
    source = Path(DEPLOY, name).read_text()
    ast.parse(source, feature_version=(3, 7))


@pytest.mark.parametrize("name", COMMANDS)
def test_each_command_says_its_flags_and_changes_nothing(name, tmp_path):
    done = subprocess.run(
        [sys.executable, os.path.join(DEPLOY, name), "--help"],
        env={**os.environ, "HOME": str(tmp_path)}, capture_output=True,
        text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    assert done.stdout.startswith(f"usage: python3 deploy/mac/{name}")
    assert "--dry-run" in done.stdout
    assert os.listdir(tmp_path) == []
