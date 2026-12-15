"""The agent's photo on a Mac (docs/theophilus.md, 7.1.1 and 7.1.3): it is
kept in the Settings' folder, ~/Library/Application Support/Theophilus/
Settings/agent-photo, which the launch agent names as the Settings'
directory, so that it goes with the settings on the user's yes to removing
what Theophilus keeps, and stays, byte for byte, on a no."""

import plistlib

import pytest

from mac_support import install, put_data, remove, snapshot
from deployment import LABEL, Paths

PHOTO = b"\xff\xd8\xff\xe0" + b"the agent's photo, as kept" + b"\xff\xd9"


@pytest.fixture
def installed(home, repo, recorder):
    """Theophilus installed and run for a while, with a photo kept: gives
    the photo's place and launchd's loaded agents."""
    rec = recorder()
    assert install(rec, repo) == 0
    put_data(home)
    photo = Paths(home).settings / "agent-photo"
    photo.write_bytes(PHOTO)
    photo.chmod(0o600)
    return photo, dict(rec.loaded)


def test_the_photo_is_in_the_settings_directory_the_launch_agent_names(
        home, installed):
    photo, _ = installed
    paths = Paths(home)
    with open(paths.plist(LABEL), "rb") as file:
        variables = plistlib.load(file)["EnvironmentVariables"]
    assert variables["THEOPHILUS_SETTINGS_DIR"] == str(paths.settings) == \
        str(photo.parent)
    assert str(photo) == str(home / "Library" / "Application Support" /
                             "Theophilus" / "Settings" / "agent-photo")


def test_a_yes_for_what_theophilus_keeps_removes_the_photo_with_it(
        home, recorder, installed):
    photo, loaded = installed
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec, "--data", "yes") == 0, rec.warned
    assert not photo.exists()
    assert not photo.parent.exists()


def test_a_no_keeps_the_photo_byte_for_byte(home, recorder, installed):
    photo, loaded = installed
    before = snapshot(photo.parent)
    rec = recorder(signed_in=True, loaded=loaded)
    assert remove(rec) == 0, rec.warned
    assert snapshot(photo.parent) == before
    assert photo.read_bytes() == PHOTO
