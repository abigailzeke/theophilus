"""User settings' grants and the setting that allows every shell command:
a fixed shape for each kind of grant, checked when the file is read, a
grant of another shape covering nothing; an ID of its own for each saved
grant, by which it is removed; adding and removing under the file's lock,
so that two answers at once both survive; and the setting, off when
absent, so that a file written before it still reads."""

import json
import threading

import pytest

from theophilus.user_settings import (
    FILE_NAME,
    Grant,
    SettingsUnreadable,
    UserSettings,
    grant_of,
)

ID = "0123456789abcdef0123456789abcdef"

KNOWN = [
    ({"id": ID, "tool": "Bash", "family": "git"}, Grant("Bash", "git", ID)),
    ({"id": ID, "tool": "Write", "path": "/w/a.md"},
     Grant("Write", "/w/a.md", ID)),
    ({"id": ID, "tool": "Edit", "path": "/w/a.md"},
     Grant("Edit", "/w/a.md", ID)),
    ({"id": ID, "tool": "Read", "path": "/etc/hosts"},
     Grant("Read", "/etc/hosts", ID)),
    ({"id": ID, "tool": "WebFetch", "host": "example.com"},
     Grant("WebFetch", "example.com", ID)),
    ({"id": ID, "tool": "WebSearch"}, Grant("WebSearch", None, ID)),
    ({"id": ID, "tool": "mcp__fares__check"},
     Grant("mcp__fares__check", None, ID)),
]

UNKNOWN = {
    "no id": {"tool": "Bash", "family": "git"},
    "an id of the wrong form": {"id": "1", "tool": "Bash", "family": "git"},
    "an id in capitals": {"id": ID.upper(), "tool": "Bash", "family": "git"},
    "a tool not known": {"id": ID, "tool": "Agent"},
    "a subject under another field": {"id": ID, "tool": "Bash",
                                      "path": "git"},
    "a subject missing": {"id": ID, "tool": "Write"},
    "a subject empty": {"id": ID, "tool": "WebFetch", "host": ""},
    "a subject that is not text": {"id": ID, "tool": "Bash", "family": 7},
    "a field more": {"id": ID, "tool": "WebSearch", "allow": True},
    "a subject for a tool that takes none": {"id": ID, "tool": "WebSearch",
                                             "host": "example.com"},
    "an MCP name with no tool": {"id": ID, "tool": "mcp__fares"},
    "a tool that is not text": {"id": ID, "tool": ["Bash"]},
}


def held(directory):
    return json.loads((directory / FILE_NAME).read_text(encoding="utf-8"))


def write(directory, data):
    (directory / FILE_NAME).write_text(json.dumps(data), encoding="utf-8")


def base(**more):
    return {"version": 1, "names": None, "mcp_servers": [], "grants": [],
            **more}


@pytest.mark.parametrize("shape, grant", KNOWN,
                         ids=[shape["tool"] for shape, _ in KNOWN])
def test_each_kind_of_grant_has_its_shape_and_reads_back(tmp_path, shape,
                                                         grant):
    write(tmp_path, base(grants=[shape]))
    assert UserSettings(tmp_path).read().saved_grants == (grant,)
    assert grant.shape() == shape


@pytest.mark.parametrize("shape", UNKNOWN.values(), ids=UNKNOWN.keys())
def test_a_grant_of_a_shape_not_known_covers_nothing_and_is_kept(tmp_path,
                                                                 shape):
    write(tmp_path, base(grants=[shape]))
    settings = UserSettings(tmp_path)
    assert settings.read().saved_grants == ()
    assert grant_of(shape) is None
    settings.add_grants([Grant("WebSearch")])
    assert held(tmp_path)["grants"][0] == shape


def test_adding_grants_gives_each_an_id_of_its_own(tmp_path):
    settings = UserSettings(tmp_path)
    saved = settings.add_grants([Grant("Bash", "git"), Grant("Bash", "npm")])
    assert [grant.key for grant in saved] == [("Bash", "git"),
                                              ("Bash", "npm")]
    ids = [grant.id for grant in saved]
    assert len(set(ids)) == 2
    assert all(len(ident) == 32 and int(ident, 16) >= 0 for ident in ids)
    assert held(tmp_path)["grants"] == [
        {"id": ids[0], "tool": "Bash", "family": "git"},
        {"id": ids[1], "tool": "Bash", "family": "npm"}]
    assert settings.read().saved_grants == saved


def test_a_grant_saved_already_is_not_saved_twice(tmp_path):
    settings = UserSettings(tmp_path)
    [first] = settings.add_grants([Grant("Read", "/etc/hosts")])
    assert settings.add_grants([Grant("Read", "/etc/hosts"),
                                Grant("Read", "/etc/hosts")]) == ()
    assert settings.read().saved_grants == (first,)


def test_a_grant_given_with_an_id_is_saved_with_one_of_its_own(tmp_path):
    [saved] = UserSettings(tmp_path).add_grants([Grant("WebSearch", None,
                                                       ID)])
    assert saved.id != ID


@pytest.mark.parametrize("grant", [
    Grant("Agent"), Grant("Bash"), Grant("WebSearch", "x"),
    Grant("Bash", ""), "Bash",
], ids=["a tool not known", "no subject", "a subject where none is taken",
        "an empty subject", "not a grant"])
def test_a_grant_that_would_not_read_back_is_refused_and_nothing_saved(
        tmp_path, grant):
    settings = UserSettings(tmp_path)
    with pytest.raises(ValueError):
        settings.add_grants([Grant("WebSearch"), grant])
    assert not (tmp_path / FILE_NAME).exists()


def test_a_grant_is_removed_by_its_id_and_the_others_kept(tmp_path):
    settings = UserSettings(tmp_path)
    git, npm = settings.add_grants([Grant("Bash", "git"),
                                    Grant("Bash", "npm")])
    assert settings.remove_grant(git.id) is True
    assert settings.read().saved_grants == (npm,)
    assert settings.remove_grant(git.id) is False
    assert settings.remove_grant(ID) is False
    assert settings.read().saved_grants == (npm,)


def test_removing_a_grant_that_is_not_there_writes_nothing(tmp_path):
    UserSettings(tmp_path).remove_grant(ID)
    assert not (tmp_path / FILE_NAME).exists()


def test_two_answers_given_at_once_both_survive(tmp_path, monkeypatch):
    settings = UserSettings(tmp_path)
    settings.add_grants([Grant("WebSearch")])
    reading = settings.read
    both = threading.Barrier(2, timeout=0.5)

    def read_slowly():
        found = reading()
        try:
            # Each read waits for the other, which can only meet it if the
            # lock lets both in at once.
            both.wait()
        except threading.BrokenBarrierError:
            pass
        return found

    monkeypatch.setattr(settings, "read", read_slowly)
    threads = [threading.Thread(target=settings.add_grants,
                                args=([Grant("Bash", family)],))
               for family in ("git", "npm")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    assert {grant.key for grant in reading().saved_grants} == {
        ("WebSearch", None), ("Bash", "git"), ("Bash", "npm")}


def test_the_shell_setting_is_off_when_absent(tmp_path):
    write(tmp_path, base())
    assert UserSettings(tmp_path).read().every_shell_command is False
    assert UserSettings(tmp_path / "missing").read().every_shell_command \
        is False


def test_the_shell_setting_is_written_only_while_it_is_on(tmp_path):
    settings = UserSettings(tmp_path)
    settings.set_every_shell_command(True)
    assert held(tmp_path)["every_shell_command"] is True
    assert settings.read().every_shell_command is True
    settings.add_grants([Grant("Bash", "git")])
    assert settings.read().every_shell_command is True
    settings.set_every_shell_command(False)
    assert "every_shell_command" not in held(tmp_path)
    assert settings.read().every_shell_command is False
    assert settings.read().saved_grants[0].key == ("Bash", "git")


@pytest.mark.parametrize("value", [1, "on", None])
def test_the_shell_setting_is_true_or_false(tmp_path, value):
    with pytest.raises(TypeError):
        UserSettings(tmp_path).set_every_shell_command(value)
    write(tmp_path, base(every_shell_command=value))
    with pytest.raises(SettingsUnreadable):
        UserSettings(tmp_path).read()


def test_the_shell_setting_written_false_by_hand_reads_as_off(tmp_path):
    write(tmp_path, base(every_shell_command=False))
    assert UserSettings(tmp_path).read().every_shell_command is False


def test_a_key_unknown_beside_the_shell_setting_changes_nothing_of_it(
        tmp_path):
    write(tmp_path, base(every_shell_command=True, theme="dark"))
    settings = UserSettings(tmp_path)
    assert settings.read().every_shell_command is True
    settings.set_every_shell_command(False)
    assert held(tmp_path) == base(theme="dark")


def test_a_later_version_is_refused_whatever_else_the_file_holds(tmp_path):
    """The one way a later version has to say that a key must not be passed
    over, as one that narrows what the agent may do."""
    write(tmp_path, base(version=2, every_shell_command=True,
                         no_shell_after="22:00"))
    with pytest.raises(SettingsUnreadable, match="version 2"):
        UserSettings(tmp_path).read()
    with pytest.raises(SettingsUnreadable, match="version 2"):
        UserSettings(tmp_path).set_every_shell_command(False)
