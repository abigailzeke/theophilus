"""User settings: the Settings file in the directory it is given, JSON
with a version number, written atomically and readable by its owner alone.
It holds the two confirmed names, the MCP server list and the grants. The
agent's name is filled in with a default that is never saved. A key that is
not known, as one a later version wrote, is read past and kept by every
save. A missing file reads as settings with no names, and a file that
cannot be read as settings is an error that names it and the key at fault,
and is never written over."""

import json
import os
import re
import stat
import threading
import time
from dataclasses import replace
from pathlib import Path

import pytest

from theophilus.ports.memory import Parties
from theophilus.user_settings import (
    DEFAULT_AGENT_NAME,
    FILE_NAME,
    KEYS,
    OPTIONAL_KEYS,
    Grant,
    Settings,
    SettingsUnreadable,
    UserSettings,
)

NAMES = Parties(agent="Lark", user="Alex Moreau")

SERVERS = [{"name": "rail-fares", "command": ["fares-mcp", "--stdio"],
            "env": {"TZ": "Europe/Rome"}, "enabled": True}]

GRANTS = [{"tool": "Write", "path": "/workspace/florence.md",
           "allow": True, "limit": 2.5, "note": None}]


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def held(directory):
    return json.loads((directory / FILE_NAME).read_text(encoding="utf-8"))


def test_a_missing_file_reads_as_settings_with_no_names(tmp_path):
    assert UserSettings(tmp_path).read() == Settings(None, [], [])
    assert os.listdir(tmp_path) == []


def test_the_agents_name_is_filled_in_with_a_default_until_confirmed(
        tmp_path):
    settings = UserSettings(tmp_path)
    assert DEFAULT_AGENT_NAME == "Theo"
    assert settings.read().agent_label == DEFAULT_AGENT_NAME
    settings.save_names(NAMES)
    assert settings.read().agent_label == "Lark"


def test_the_default_agent_name_is_never_saved(tmp_path):
    settings = UserSettings(tmp_path)
    settings.save_grants(GRANTS)
    assert held(tmp_path)["names"] is None
    assert DEFAULT_AGENT_NAME not in \
        (tmp_path / FILE_NAME).read_text(encoding="utf-8")
    assert settings.read().names is None


def test_the_names_are_saved_and_read_back(tmp_path):
    UserSettings(tmp_path).save_names(NAMES)
    assert UserSettings(tmp_path).read().names == NAMES


def test_the_file_is_json_with_a_version_number(tmp_path):
    UserSettings(tmp_path).save_names(NAMES)
    assert held(tmp_path) == {"version": 1,
                              "names": {"agent": "Lark",
                                        "user": "Alex Moreau"},
                              "mcp_servers": [], "grants": []}


@pytest.mark.parametrize("umask", [0o000, 0o022, 0o777])
def test_the_file_is_its_owners_alone_whatever_the_umask(tmp_path, umask):
    old = os.umask(umask)
    try:
        UserSettings(tmp_path).save_names(NAMES)
    finally:
        os.umask(old)
    assert mode(tmp_path / FILE_NAME) == 0o600
    assert UserSettings(tmp_path).read().names == NAMES


def test_the_mcp_server_list_and_the_grants_come_back_as_given(tmp_path):
    settings = UserSettings(tmp_path)
    settings.save_mcp_servers(SERVERS)
    settings.save_grants(GRANTS)
    read = UserSettings(tmp_path).read()
    assert read.mcp_servers == SERVERS
    assert read.grants == GRANTS


def test_saving_one_part_keeps_the_others(tmp_path):
    settings = UserSettings(tmp_path)
    settings.save_grants(GRANTS)
    settings.save_names(NAMES)
    assert settings.read() == Settings(NAMES, [], GRANTS)
    settings.save_mcp_servers(SERVERS)
    assert settings.read() == Settings(NAMES, SERVERS, GRANTS)
    settings.save_grants([])
    settings.save_names(replace(NAMES, agent="Wren"))
    assert settings.read() == Settings(replace(NAMES, agent="Wren"),
                                       SERVERS, [])


@pytest.mark.parametrize("value", [None, {"name": "x"}, ({"name": "x"},),
                                   [["x"]], ["x"], [None], "[]"])
def test_a_list_that_is_not_of_json_objects_is_refused(tmp_path, value):
    settings = UserSettings(tmp_path)
    with pytest.raises(TypeError):
        settings.save_mcp_servers(value)
    with pytest.raises(TypeError):
        settings.save_grants(value)
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("value", [
    [{"args": ("a", "b")}], [{1: "a"}], [{"limit": float("nan")}],
    [{"limit": float("inf")}], [{"tools": {"a", "b"}}], [{"at": object()}],
], ids=["a tuple", "a key that is not a string", "NaN", "infinity",
        "a set", "an object"])
def test_a_value_json_would_not_give_back_as_given_is_refused(tmp_path,
                                                              value):
    settings = UserSettings(tmp_path)
    with pytest.raises(ValueError):
        settings.save_mcp_servers(value)
    with pytest.raises(ValueError):
        settings.save_grants(value)
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("names", [
    ("Lark", "Alex Moreau"), {"agent": "Lark", "user": "Alex Moreau"},
    Parties(agent=None, user="Alex Moreau"), Parties(agent="Lark", user=7),
])
def test_names_that_are_not_parties_of_two_strings_are_refused(tmp_path,
                                                               names):
    with pytest.raises(TypeError):
        UserSettings(tmp_path).save_names(names)
    assert os.listdir(tmp_path) == []


def settings_file(**changes):
    data = {"version": 1, "names": None, "mcp_servers": [], "grants": []}
    data.update(changes)
    return json.dumps({key: value for key, value in data.items()
                       if value is not ...}).encode()


UNREADABLE = {
    "empty": b"",
    "not JSON": b"{version: 1}",
    "not UTF-8": b'{"version": 1, "names": "\xff"}',
    "a JSON array": b"[]",
    "no version": settings_file(version=...),
    "a version as text": settings_file(version="1"),
    "a version that is true": settings_file(version=True),
    "a later version": settings_file(version=2),
    "a key missing": settings_file(grants=...),
    "names of one party": settings_file(names={"agent": "Lark"}),
    "a name that is a number": settings_file(names={"agent": "Lark",
                                                    "user": 7}),
    "names as a list": settings_file(names=["Lark", "Alex Moreau"]),
    "an MCP server list as an object": settings_file(mcp_servers={}),
    "a grant that is text": settings_file(grants=["Write"]),
    "NaN": b'{"version": 1, "names": null, "mcp_servers": [{"a": NaN}], '
           b'"grants": []}',
}


@pytest.mark.parametrize("content", UNREADABLE.values(),
                         ids=UNREADABLE.keys())
def test_a_file_that_cannot_be_read_as_settings_is_an_error_naming_it(
        tmp_path, content):
    path = tmp_path / FILE_NAME
    path.write_bytes(content)
    with pytest.raises(SettingsUnreadable) as raised:
        UserSettings(tmp_path).read()
    assert raised.value.path == path
    assert str(path) in str(raised.value)


@pytest.mark.parametrize("content", UNREADABLE.values(),
                         ids=UNREADABLE.keys())
def test_a_file_that_cannot_be_read_as_settings_is_never_written_over(
        tmp_path, content):
    path = tmp_path / FILE_NAME
    path.write_bytes(content)
    settings = UserSettings(tmp_path)
    for save in (lambda: settings.save_names(NAMES),
                 lambda: settings.save_mcp_servers(SERVERS),
                 lambda: settings.save_grants(GRANTS)):
        with pytest.raises(SettingsUnreadable):
            save()
    assert path.read_bytes() == content
    assert os.listdir(tmp_path) == [FILE_NAME]


@pytest.mark.parametrize("fault, content", [
    ("version", settings_file(version=...)),
    ("version", settings_file(version=2)),
    *((key, settings_file(**{key: ...}))
      for key in ("names", "mcp_servers", "grants")),
    *((key, settings_file(**{key: 7}))
      for key in ("names", "mcp_servers", "grants", "models", "connectors",
                  "every_shell_command", "paced_bubbles")),
])
def test_a_refusal_names_the_key_at_fault_and_no_other(tmp_path, fault,
                                                       content):
    (tmp_path / FILE_NAME).write_bytes(content)
    with pytest.raises(SettingsUnreadable) as raised:
        UserSettings(tmp_path).read()
    reason = str(raised.value).split(f"{FILE_NAME}: ")[1]
    said = set(re.findall(r"\w+", reason.split(", and each of")[0]))
    assert said & {*KEYS, *OPTIONAL_KEYS} == {fault}


# What a later version may write beside the keys known here, of any shape.
LATER = {"theme": "dark", "quiet_hours": {"from": "22:00", "to": None},
         "voices": [], "volume": 0, "features": {"paced_bubbles": False}}

SAVES = {
    "the names": lambda settings: settings.save_names(NAMES),
    "the MCP server list": lambda settings:
        settings.save_mcp_servers(SERVERS),
    "an MCP server": lambda settings: settings.add_mcp_server(SERVERS[0]),
    "the grants": lambda settings: settings.save_grants(GRANTS),
    "a grant": lambda settings: settings.add_grants([Grant("WebSearch")]),
    "every shell command": lambda settings:
        settings.set_every_shell_command(True),
    "a model": lambda settings: settings.set_model("memory", "haiku"),
    "the connectors": lambda settings: settings.set_connectors(False),
    "the pause": lambda settings: settings.set_paced_bubbles(False),
}


@pytest.mark.parametrize("save", SAVES.values(), ids=SAVES.keys())
def test_a_key_not_known_is_read_past_and_every_save_writes_it_back(
        tmp_path, save):
    path = tmp_path / FILE_NAME
    path.write_bytes(settings_file(**LATER))
    settings = UserSettings(tmp_path)
    assert settings.read() == Settings(unknown=LATER)
    save(settings)
    kept = held(tmp_path)
    assert {key: kept[key] for key in LATER} == LATER
    assert settings.read().unknown == LATER
    assert settings.read() != Settings(unknown=LATER)


def test_a_directory_in_the_files_place_is_an_error_naming_it(tmp_path):
    path = tmp_path / FILE_NAME
    path.mkdir()
    settings = UserSettings(tmp_path)
    with pytest.raises(SettingsUnreadable) as raised:
        settings.read()
    assert str(path) in str(raised.value)
    with pytest.raises(SettingsUnreadable):
        settings.save_names(NAMES)
    assert path.is_dir() and os.listdir(path) == []


def test_a_write_that_fails_leaves_the_file_as_it_was(tmp_path,
                                                      monkeypatch):
    settings = UserSettings(tmp_path)
    settings.save_names(NAMES)
    before = (tmp_path / FILE_NAME).read_bytes()

    def failing(descriptor):
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(os, "fsync", failing)
    with pytest.raises(OSError):
        settings.save_grants(GRANTS)
    monkeypatch.undo()
    assert (tmp_path / FILE_NAME).read_bytes() == before
    assert os.listdir(tmp_path) == [FILE_NAME]


def recorded_writing(monkeypatch):
    """The moves and syncs made from now on, in order: each move by the
    directory of the file moved and the path it is moved to, each sync by
    whether it is of a directory and the inode synced."""
    events = []
    real_replace, real_fsync = os.replace, os.fsync

    def replacing(source, target):
        events.append(("replace", Path(source).parent, Path(target)))
        real_replace(source, target)

    def syncing(descriptor):
        status = os.fstat(descriptor)
        events.append(("fsync", stat.S_ISDIR(status.st_mode), status.st_ino))
        real_fsync(descriptor)

    monkeypatch.setattr(os, "replace", replacing)
    monkeypatch.setattr(os, "fsync", syncing)
    return events


def test_the_new_file_is_made_in_the_settings_files_own_directory(
        tmp_path, monkeypatch):
    events = recorded_writing(monkeypatch)
    UserSettings(tmp_path).save_names(NAMES)
    monkeypatch.undo()
    moves = [event for event in events if event[0] == "replace"]
    assert moves == [("replace", tmp_path, tmp_path / FILE_NAME)]


def test_the_new_file_is_synced_moved_into_place_and_its_directory_synced(
        tmp_path, monkeypatch):
    events = recorded_writing(monkeypatch)
    UserSettings(tmp_path).save_names(NAMES)
    monkeypatch.undo()
    written = (tmp_path / FILE_NAME).stat().st_ino
    assert events == [("fsync", False, written),
                      ("replace", tmp_path, tmp_path / FILE_NAME),
                      ("fsync", True, tmp_path.stat().st_ino)]


def test_saves_from_two_threads_are_both_kept(tmp_path, monkeypatch):
    settings = UserSettings(tmp_path)
    read = UserSettings.read

    def slow(self):
        found = read(self)
        time.sleep(0.2)
        return found

    monkeypatch.setattr(UserSettings, "read", slow)
    threads = [threading.Thread(target=settings.save_names, args=(NAMES,)),
               threading.Thread(target=settings.save_grants, args=(GRANTS,))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    monkeypatch.undo()
    assert settings.read() == Settings(NAMES, [], GRANTS)
