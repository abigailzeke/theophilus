"""The consents job's script (docs/theophilus.md, 7.1.5), for the folders:
it lists each folder it is asked for, keeps nothing of what is in it, and
writes what came of each, whole. It is run here with a home folder of its
own. Safari is not asked for here: that would send Safari an Apple event,
and raise macOS's own dialog."""

import json
import os
import subprocess
import sys

from mac_support import DEPLOY


def ask(home, result, *items):
    return subprocess.run(
        [sys.executable, "-I", os.path.join(DEPLOY, "consents.py"),
         str(result), *items],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
        capture_output=True, text=True, timeout=30)


def test_each_folder_asked_for_is_written_with_what_came_of_it(tmp_path):
    home = tmp_path / "home"
    (home / "Desktop").mkdir(parents=True)
    (home / "Desktop" / "private.txt").write_text("never read")
    (home / "Documents").mkdir(mode=0o000)
    result = tmp_path / "consents.json"
    try:
        done = ask(home, result, "desktop", "documents", "downloads",
                   "something else")
    finally:
        (home / "Documents").chmod(0o755)
    assert done.returncode == 0, done.stderr
    assert done.stdout == ""
    assert json.loads(result.read_text()) == {
        "desktop": "allowed", "documents": "not allowed",
        "downloads": "missing"}
    assert sorted(os.listdir(tmp_path)) == ["consents.json", "home"]


def test_nothing_asked_for_writes_an_empty_answer(tmp_path):
    result = tmp_path / "consents.json"
    assert ask(tmp_path, result).returncode == 0
    assert json.loads(result.read_text()) == {}
