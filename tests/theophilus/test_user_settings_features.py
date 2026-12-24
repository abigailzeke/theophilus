"""The feature flags, through User settings on a temporary directory: what
is on trial, turned on by the user's hand in the Settings file alone, off
when the file holds none, and kept by every save; and as GET /api/names
gives the App those that are on."""

import json

import pytest

from fakes import FakeProvider
from test_api_server import World
from theophilus.ports.memory import Parties
from theophilus.user_settings import (
    FEATURES,
    PACED_BUBBLES,
    UserSettings,
)


def written(tmp_path, **more):
    """User settings over a file written by hand, with more beside its
    four keys."""
    settings = UserSettings(tmp_path)
    settings.path.write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        **more}))
    return settings


def test_every_feature_is_off_until_the_file_turns_it_on(tmp_path):
    settings = UserSettings(tmp_path)
    assert settings.read().features_on == ()
    settings.save_grants([])
    assert settings.read().features_on == ()
    assert "features" not in json.loads(settings.path.read_text())
    off = written(tmp_path, features={PACED_BUBBLES: False})
    assert off.read().features_on == ()


def test_the_file_turns_a_feature_on(tmp_path):
    settings = written(tmp_path, features={PACED_BUBBLES: True})
    assert settings.read().features_on == (PACED_BUBBLES,)
    assert FEATURES == ("paced_bubbles",)


def test_every_save_keeps_the_flags_as_they_are_and_one_it_does_not_know(
        tmp_path):
    flags = {"a_trial_that_ended": True, PACED_BUBBLES: True}
    settings = written(tmp_path, features=flags)
    settings.set_every_shell_command(True)
    settings.set_model("conversation", "opus")
    settings.set_connectors(False)
    assert json.loads(settings.path.read_text())["features"] == flags
    # The one it does not know turns nothing on.
    assert settings.read().features_on == (PACED_BUBBLES,)


@pytest.mark.parametrize("features", [
    [], ["paced_bubbles"], True, {PACED_BUBBLES: "true"},
    {PACED_BUBBLES: 1}, {PACED_BUBBLES: None}])
def test_a_flag_of_another_shape_is_off_and_the_rest_of_the_file_is_read(
        tmp_path, features):
    settings = written(tmp_path, features=features, connectors=False,
                       names={"agent": "Lark", "user": "Ana Lima"})
    read = settings.read()
    assert read.features_on == ()
    assert (read.names, read.connectors) == (Parties("Lark", "Ana Lima"),
                                             False)
    # A save keeps it as the user wrote it, for the user to put right.
    settings.set_every_shell_command(True)
    assert json.loads(settings.path.read_text())["features"] == features


def test_features_held_as_null_are_none_and_the_next_save_drops_the_key(
        tmp_path):
    settings = written(tmp_path, features=None, connectors=False)
    read = settings.read()
    assert (read.features_on, read.connectors) == ((), False)
    settings.set_every_shell_command(True)
    assert "features" not in json.loads(settings.path.read_text())


def test_a_flag_of_another_shape_turns_no_other_off(tmp_path):
    settings = written(tmp_path, features={"another_trial": "true",
                                           PACED_BUBBLES: True})
    assert settings.read().features_on == (PACED_BUBBLES,)


def test_the_app_is_told_with_the_names_which_are_on_and_none_when_none_is():
    on = []
    world = World(FakeProvider([]), features=lambda: tuple(on))
    try:
        read = world.request("GET", "/api/names")[2]
        assert read == {"confirmed": True, "agent": "Lark",
                        "user": "Ana Lima", "photo": None}
        on.append(PACED_BUBBLES)
        assert world.request("GET", "/api/names")[2] == {
            **read, "features": ["paced_bubbles"]}
    finally:
        world.server.stop()
