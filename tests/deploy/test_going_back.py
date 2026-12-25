"""Going back to version 0.2.5, which starts on no settings file with a key
that it does not know: the command the readme gives for it, for each of the
two deployments, run as it is written there by a shell. The Mac's runs in a
home folder of the test's own; Docker's through a stand-in for docker, which
runs what it is given to run in the container, with the container's
settings directory in the environment. Each leaves the file as 0.2.5 reads
it, and its owner's alone. No container is reached."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from theophilus.user_settings import KEYS, OPTIONAL_KEYS, UserSettings

REPO = Path(__file__).resolve().parents[2]
README = (REPO / "README.md").read_text(encoding="utf-8")
DOCKERFILE = (REPO / "deploy" / "docker" / "Dockerfile").read_text(
    encoding="utf-8")

# Each deployment's part of the readme, by its heading.
DOCKER = README.split("\n## Option 1: Docker\n")[1].split("\n## ")[0]
MAC = README.split("\n## Option 2: From source on macOS\n")[1] \
    .split("\n## ")[0]

# What a stand-in for docker takes before what it runs in the container.
EXEC = "compose -f deploy/docker/compose.yaml exec theophilus"

# The keys version 0.2.5 knows, the last three only while they are held.
KNOWN = {"version": 1, "names": {"agent": "Zoë", "user": "Ana Lima"},
         "mcp_servers": [{"name": "fares", "command": "fares-mcp",
                          "env": {"KEY": "a'b\"c"}}],
         "grants": [{"id": "0" * 32, "tool": "WebSearch"}],
         "every_shell_command": True, "models": {"memory": "haiku"},
         "connectors": False}


def command(part):
    """The one block of a part of the readme that changes the settings
    file."""
    [found] = [block for block in re.findall(r"```sh\n(.*?)```", part, re.S)
               if "settings.json" in block]
    return found


@pytest.fixture
def run(tmp_path):
    """Runs a command of the readme's by a shell, from the repository's
    root, with the home folder and the container's settings directory both
    in tmp_path."""
    programs = tmp_path / "bin"
    programs.mkdir()
    (programs / "python3").symlink_to(sys.executable)
    docker = programs / "docker"
    docker.write_text(f'#!/bin/sh\n[ "$1 $2 $3 $4 $5" = "{EXEC}" ] || '
                      f'exit 64\nshift 5\n'
                      f'THEOPHILUS_SETTINGS_DIR="$SETTINGS" exec "$@"\n')
    docker.chmod(0o755)

    def run(given, settings):
        return subprocess.run(
            ["/bin/sh", "-c", given], cwd=REPO, capture_output=True,
            text=True, timeout=60,
            env={"PATH": f"{programs}{os.pathsep}{os.defpath}",
                 "HOME": str(tmp_path), "SETTINGS": str(settings)})
    return run


PLACES = {
    "docker": (DOCKER, Path("container", "settings")),
    "a Mac": (MAC, Path("Library", "Application Support", "Theophilus",
                        "Settings")),
}


@pytest.mark.parametrize("part, place", PLACES.values(), ids=PLACES.keys())
def test_the_readmes_command_leaves_what_0_2_5_reads_and_nothing_else(
        tmp_path, run, part, place):
    directory = tmp_path / place
    directory.mkdir(parents=True)
    path = directory / "settings.json"
    path.write_text(json.dumps({**KNOWN, "theme": "dark",
                                "features": {"paced_bubbles": True}}))
    settings = UserSettings(directory)
    settings.set_paced_bubbles(False)
    assert path.stat().st_mode & 0o777 == 0o600
    done = run(command(part), directory)
    assert (done.returncode, done.stderr) == (0, "")
    assert json.loads(path.read_bytes()) == KNOWN
    assert path.stat().st_mode & 0o777 == 0o600
    # Run again on what it left, as by a user who is not sure, it changes
    # nothing, and this version still reads the file.
    before = path.read_bytes()
    assert run(command(part), directory).returncode == 0
    assert path.read_bytes() == before
    assert settings.read().names.agent == "Zoë"


@pytest.mark.parametrize("part, place", PLACES.values(), ids=PLACES.keys())
def test_a_file_that_is_not_json_is_left_as_it_was(tmp_path, run, part,
                                                   place):
    directory = tmp_path / place
    directory.mkdir(parents=True)
    path = directory / "settings.json"
    path.write_text('{"version": 1,}')
    assert run(command(part), directory).returncode != 0
    assert path.read_text() == '{"version": 1,}'


def test_the_container_says_where_its_settings_are():
    assert "THEOPHILUS_SETTINGS_DIR=/var/lib/theophilus/settings" in \
        DOCKERFILE


def test_the_one_key_this_version_adds_is_the_one_the_readme_names():
    assert {*KEYS, *OPTIONAL_KEYS} - set(KNOWN) == {"paced_bubbles"}
    assert "`paced_bubbles`" in DOCKER and "`paced_bubbles`" in MAC
