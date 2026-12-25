"""The pause between a reply's messages, as the user's own setting: kept in
the Settings file, through User settings on a temporary directory, only
once the user has chosen, and on until then; given to the App with the
names, and turned on or off by its own route. And what a trial of it left
in the file, which every save keeps and nothing reads."""

import json

import pytest

from fakes import FakeProvider
from log_support import fake_log  # noqa: F401
from test_api_server import World
from theophilus.recording import Recorder
from theophilus.user_settings import SettingsUnreadable, UserSettings


def written(tmp_path, **more):
    """User settings over a file written by hand, with more beside its
    four keys."""
    settings = UserSettings(tmp_path)
    settings.path.write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        **more}))
    return settings


def held(settings):
    return json.loads(settings.path.read_text())


def test_it_is_on_until_the_user_chooses_and_the_file_has_no_key(tmp_path):
    settings = UserSettings(tmp_path)
    assert settings.read().paces_bubbles is True
    settings.save_grants([])
    assert settings.read().paces_bubbles is True
    assert "paced_bubbles" not in held(settings)


@pytest.mark.parametrize("on", [True, False])
def test_the_choice_is_kept_and_read_back(tmp_path, on):
    settings = UserSettings(tmp_path)
    settings.set_paced_bubbles(on)
    assert settings.read().paces_bubbles is on
    assert held(settings)["paced_bubbles"] is on


def test_the_choice_survives_every_other_save(tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_paced_bubbles(False)
    settings.set_every_shell_command(True)
    settings.set_model("conversation", "opus")
    settings.set_connectors(True)
    assert settings.read().paces_bubbles is False


def test_null_reads_as_no_choice(tmp_path):
    assert written(tmp_path, paced_bubbles=None).read().paces_bubbles is True


@pytest.mark.parametrize("given", ["off", 0, [], {}])
def test_a_choice_that_is_not_true_or_false_is_unreadable(tmp_path, given):
    with pytest.raises(SettingsUnreadable):
        written(tmp_path, paced_bubbles=given).read()


@pytest.mark.parametrize("given", ["off", 0, None])
def test_only_true_or_false_is_set(tmp_path, given):
    with pytest.raises(TypeError):
        UserSettings(tmp_path).set_paced_bubbles(given)


# ------------------------------------------------- what a trial left

@pytest.mark.parametrize("features", [
    {"paced_bubbles": False}, {"paced_bubbles": True, "another": "true"},
    [], True])
def test_what_a_trial_left_turns_nothing_off_and_every_save_keeps_it(
        tmp_path, features):
    settings = written(tmp_path, features=features)
    assert settings.read().paces_bubbles is True
    settings.set_paced_bubbles(False)
    assert settings.read().paces_bubbles is False
    assert held(settings)["features"] == features


# -------------------------------------------------------- its route

@pytest.fixture
def world(tmp_path, fake_log):
    """An API server over User settings of its own, and the log."""
    settings = UserSettings(tmp_path)
    recorded = Recorder(fake_log).proxy(settings, "api_server",
                                        "user_settings")
    made = World(FakeProvider([]),
                 paced_bubbles=lambda: settings.read().paces_bubbles,
                 pace_bubbles=recorded.set_paced_bubbles)
    made.settings = settings
    yield made
    made.server.stop()


def test_the_route_turns_it_off_and_the_names_say_so(world, fake_log):
    assert world.request("GET", "/api/names")[2]["paced_bubbles"] is True
    status, _, data = world.request("PUT", "/api/paced-bubbles",
                                    {"on": False})
    assert (status, data) == (200, {"paced_bubbles": False})
    names = {"agent": "Lark", "user": "Ana Lima"}
    assert world.request("GET", "/api/names")[2]["paced_bubbles"] is False
    assert world.request("PUT", "/api/names", names)[2]["paced_bubbles"] \
        is False
    [entry] = fake_log.named("user_settings",
                             "user_settings.set_paced_bubbles")
    assert (entry.level, entry.fields) == (
        "info", {"caller": "api_server", "on": False})


@pytest.mark.parametrize("body", [
    {}, {"on": "false"}, {"on": 0}, {"on": None}, [False],
    {"on": False, "more": 1}])
def test_a_body_of_another_shape_is_refused_and_changes_nothing(world, body):
    status, _, data = world.request("PUT", "/api/paced-bubbles", body)
    assert (status, data["error"]) == (400, "bad_request")
    assert not world.settings.path.exists()
