"""The connections, through User settings on a temporary directory: the
account's
connectors as the user's own setting, kept in the Settings file with the
others, written only once the user has chosen; and the MCP server list
changed one server at a time, under the file's lock, each entry kept as it
is given."""

import json
import threading

import pytest

from theophilus.user_settings import (
    SettingsUnreadable,
    UserSettings,
    same_name,
)

PROGRAM = {"name": "notes", "type": "stdio", "command": "npx",
           "args": ["-y", "notes-mcp"], "env": {"NOTES_KEY": "s3cret"}}


def held(settings):
    return json.loads(settings.path.read_text())


# ------------------------------------------------- the connectors' setting

def test_until_the_user_chooses_there_is_no_choice_and_no_key(tmp_path):
    settings = UserSettings(tmp_path)
    settings.save_grants([])
    assert settings.read().connectors is None
    assert "connectors" not in held(settings)


@pytest.mark.parametrize("on", [True, False])
def test_the_choice_is_kept_and_read_back(tmp_path, on):
    settings = UserSettings(tmp_path)
    settings.set_connectors(on)
    assert settings.read().connectors is on
    assert held(settings)["connectors"] is on


def test_the_choice_survives_every_other_save(tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_connectors(False)
    settings.set_every_shell_command(True)
    settings.set_model("conversation", "opus")
    settings.add_mcp_server(PROGRAM)
    assert settings.read().connectors is False


def test_null_reads_as_no_choice(tmp_path):
    settings = UserSettings(tmp_path)
    settings.path.write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        "connectors": None}))
    assert settings.read().connectors is None


@pytest.mark.parametrize("given", ["on", 1, [], {}])
def test_a_choice_that_is_not_true_or_false_is_unreadable(tmp_path, given):
    settings = UserSettings(tmp_path)
    settings.path.write_text(json.dumps({
        "version": 1, "names": None, "mcp_servers": [], "grants": [],
        "connectors": given}))
    with pytest.raises(SettingsUnreadable):
        settings.read()


@pytest.mark.parametrize("given", ["on", 1, None])
def test_only_true_or_false_is_set(tmp_path, given):
    with pytest.raises(TypeError):
        UserSettings(tmp_path).set_connectors(given)


# ------------------------------------------------------ the server list

def test_a_server_is_added_at_the_end_as_it_is_given(tmp_path):
    settings = UserSettings(tmp_path)
    first = {"name": "fares", "type": "http", "url": "https://f.example"}
    assert settings.add_mcp_server(first) is True
    assert settings.add_mcp_server(PROGRAM) is True
    assert settings.read().mcp_servers == [first, PROGRAM]


@pytest.mark.parametrize("name", ["notes", "NOTES", " Notes "])
def test_a_name_another_server_has_is_not_added_twice(tmp_path, name):
    settings = UserSettings(tmp_path)
    settings.add_mcp_server(PROGRAM)
    assert settings.add_mcp_server({**PROGRAM, "name": name}) is False
    assert settings.read().mcp_servers == [PROGRAM]


@pytest.mark.parametrize("entry", [{}, {"name": ""}, {"name": "  "},
                                   {"name": 3}])
def test_a_server_with_no_name_is_refused(tmp_path, entry):
    settings = UserSettings(tmp_path)
    with pytest.raises(ValueError):
        settings.add_mcp_server({**entry, "command": "x"})
    assert settings.read().mcp_servers == []


def test_a_server_is_removed_by_its_name_as_written(tmp_path):
    settings = UserSettings(tmp_path)
    settings.add_mcp_server(PROGRAM)
    assert settings.remove_mcp_server("NOTES") is False
    assert settings.remove_mcp_server("notes") is True
    assert settings.remove_mcp_server("notes") is False
    assert settings.read().mcp_servers == []


def test_two_adds_at_once_both_survive(tmp_path):
    settings = UserSettings(tmp_path)
    names = [f"server-{number}" for number in range(12)]
    threads = [threading.Thread(target=settings.add_mcp_server,
                                args=({"name": name, "command": "x"},))
               for name in names]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(entry["name"] for entry in settings.read().mcp_servers) \
        == sorted(names)


def test_the_same_name_is_the_same_trimmed_and_in_any_case():
    assert same_name(" Notes ", "notes")
    assert not same_name("notes-2", "notes")
    assert not same_name(None, "notes")
