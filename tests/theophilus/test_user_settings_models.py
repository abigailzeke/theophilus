"""The models the user chose, in the Settings file: the member "models",
which holds a model's name for each role that has one, is written only
while it holds one, and reads as none for every role when it is absent, so
that a file written before it still reads and is not written again until
the user changes something."""

import json
import os

import pytest

from theophilus.ports.memory import Parties
from theophilus.ports.provider import CONVERSATION, MEMORY, ROLES, SUBAGENTS
from theophilus.user_settings import (
    FILE_NAME,
    SettingsUnreadable,
    UserSettings,
)

NAMES = Parties(agent="Lark", user="Alex Moreau")

# A Settings file as a build before the models wrote it.
WRITTEN_BEFORE = {"version": 1, "names": {"agent": "Lark", "user": "Ines"},
                  "mcp_servers": [], "grants": [],
                  "every_shell_command": True}


def held(directory):
    return json.loads((directory / FILE_NAME).read_text(encoding="utf-8"))


def write(directory, data):
    path = directory / FILE_NAME
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return path


def test_a_file_written_before_reads_as_no_model_for_every_role(tmp_path):
    path = write(tmp_path, WRITTEN_BEFORE)
    before = path.read_bytes(), os.stat(path).st_mtime_ns
    settings = UserSettings(tmp_path).read()
    assert settings.models == {}
    assert [settings.model(role) for role in ROLES] == [None, None, None]
    assert settings.every_shell_command is True
    assert (path.read_bytes(), os.stat(path).st_mtime_ns) == before


def test_a_missing_file_reads_as_no_model_for_every_role(tmp_path):
    assert UserSettings(tmp_path).read().models == {}


def test_another_change_writes_no_models(tmp_path):
    write(tmp_path, WRITTEN_BEFORE)
    UserSettings(tmp_path).save_names(NAMES)
    assert "models" not in held(tmp_path)


def test_a_model_is_saved_for_its_role_and_read_back(tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_model(MEMORY, "haiku")
    assert held(tmp_path)["models"] == {"memory": "haiku"}
    settings.set_model(CONVERSATION, "opus")
    settings.set_model(SUBAGENTS, "sonnet")
    assert list(held(tmp_path)["models"].items()) == [
        ("conversation", "opus"), ("memory", "haiku"),
        ("subagents", "sonnet")]
    read = settings.read()
    assert read.models == {"conversation": "opus", "memory": "haiku",
                           "subagents": "sonnet"}
    assert read.model(MEMORY) == "haiku"


def test_default_takes_the_role_out_and_none_left_takes_the_key_out(
        tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_model(CONVERSATION, "opus")
    settings.set_model(MEMORY, "haiku")
    settings.set_model(CONVERSATION, None)
    assert held(tmp_path)["models"] == {"memory": "haiku"}
    assert settings.read().model(CONVERSATION) is None
    settings.set_model(MEMORY, None)
    assert "models" not in held(tmp_path)
    assert settings.read().models == {}


def test_the_models_survive_every_other_save(tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_model(SUBAGENTS, "haiku")
    settings.save_names(NAMES)
    settings.set_every_shell_command(True)
    settings.save_mcp_servers([{"name": "fares", "command": ["fares"]}])
    settings.save_grants([])
    assert settings.read().models == {"subagents": "haiku"}
    assert settings.read().names == NAMES


def test_a_model_is_any_name_of_a_models_shape(tmp_path):
    settings = UserSettings(tmp_path)
    for name in ("claude-opus-5-5", "sonnet[1m]",
                 "arn:aws:bedrock:eu-west-1:1:inference-profile/x",
                 "claude-opus-4@20250514", "x" * 200):
        settings.set_model(CONVERSATION, name)
        assert settings.read().model(CONVERSATION) == name


@pytest.mark.parametrize("role, model", [
    ("dashboard", "opus"), ("", "opus"), (None, "opus"),
    (CONVERSATION, ""), (CONVERSATION, "-p"), (CONVERSATION, "--model"),
    (CONVERSATION, "two words"), (CONVERSATION, "opus\n"),
    (CONVERSATION, "x" * 201), (CONVERSATION, "ópus"), (CONVERSATION, 3)])
def test_a_role_or_a_model_of_another_shape_saves_nothing(tmp_path, role,
                                                          model):
    settings = UserSettings(tmp_path)
    settings.set_model(MEMORY, "haiku")
    before = (tmp_path / FILE_NAME).read_bytes()
    with pytest.raises(ValueError):
        settings.set_model(role, model)
    assert (tmp_path / FILE_NAME).read_bytes() == before


@pytest.mark.parametrize("models", [
    [], "opus", {"dashboard": "opus"}, {"conversation": False},
    {"conversation": ""}, {"conversation": "-p"}, {"memory": 4},
    {"subagents": "two words"}])
def test_a_file_whose_models_are_of_another_shape_is_unreadable(tmp_path,
                                                                models):
    path = write(tmp_path, {**WRITTEN_BEFORE, "models": models})
    before = path.read_bytes()
    with pytest.raises(SettingsUnreadable, match="models"):
        UserSettings(tmp_path).read()
    with pytest.raises(SettingsUnreadable):
        UserSettings(tmp_path).set_model(CONVERSATION, "opus")
    assert path.read_bytes() == before


def test_a_role_held_as_null_reads_as_default_and_null_is_never_written(
        tmp_path):
    """A role held as null, or missing, is "Default"."""
    write(tmp_path, {**WRITTEN_BEFORE, "models": {
        "conversation": None, "memory": "haiku", "subagents": None}})
    settings = UserSettings(tmp_path)
    assert settings.read().models == {"memory": "haiku"}
    assert settings.read().model(CONVERSATION) is None
    settings.set_model(SUBAGENTS, "sonnet")
    assert held(tmp_path)["models"] == {"memory": "haiku",
                                        "subagents": "sonnet"}


def test_an_empty_models_member_reads_as_none(tmp_path):
    write(tmp_path, {**WRITTEN_BEFORE, "models": {}})
    assert UserSettings(tmp_path).read().models == {}
