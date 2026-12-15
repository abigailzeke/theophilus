"""Asks macOS for the privacy consents the user chose at install, and
writes what came of each (docs/theophilus.md, 7.1.5).

The install runs it once, from the one-off launch agent
local.theophilus.consents, with the Python of Theophilus's program, so that
macOS holds the same program responsible as it does for Theophilus, and a
consent given now serves Theophilus later. It is given the file to write
and the consents to ask for, any of safari, desktop, documents and
downloads:

  python -I consents.py RESULT safari documents

For Safari it sends Safari one Apple event, which opens Safari when it is
closed; for a folder it lists the folder, and neither prints nor keeps
what is in it. RESULT is written whole once every consent is settled, as
JSON: for each consent asked for, "allowed", "not allowed", "missing" for
a folder that does not exist, or "no answer" when macOS's dialog was not
answered in time."""

import json
import os
import subprocess
import sys
from pathlib import Path

FOLDERS = {"desktop": "Desktop", "documents": "Documents",
           "downloads": "Downloads"}

SAFARI = ["/usr/bin/osascript", "-e",
          'tell application "Safari" to count windows']

# How long the Apple event waits for the user, a little longer than macOS's
# own limit of about two minutes for an unanswered dialog.
SAFARI_WAIT = 150


def ask(item: str, home: Path) -> str:
    """Asks macOS for one consent, and gives what came of it."""
    if item == "safari":
        try:
            done = subprocess.run(SAFARI, capture_output=True, text=True,
                                  timeout=SAFARI_WAIT)
        except subprocess.TimeoutExpired:
            return "no answer"
        if done.returncode == 0:
            return "allowed"
        return "no answer" if "-1712" in done.stderr else "not allowed"
    folder = home / FOLDERS[item]
    if not folder.is_dir():
        return "missing"
    try:
        os.listdir(folder)
    except OSError:
        return "not allowed"
    return "allowed"


def main(argv: list[str]) -> int:
    result = Path(argv[1])
    asked = [item for item in argv[2:] if item == "safari" or
             item in FOLDERS]
    answers = {item: ask(item, Path.home()) for item in asked}
    partial = result.with_name(result.name + ".partial")
    partial.write_text(json.dumps(answers))
    os.replace(partial, result)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
