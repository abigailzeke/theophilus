"""The settings: each from its variable, else the file, else its default;
what a value that cannot be used leaves standing; a file that changes while
the service runs; and the one writer of the file."""

import errno
import fcntl
import inspect
import json
import os
import stat
import threading
import time
from dataclasses import replace

import pytest

from palace import settings, whole_file
from palace.ports import settings as port
from palace.ports.db import StorageUnavailable
from palace.ports.settings import DoesNotFit, Setting, SettingsUnreadable
from palace.settings import Fault, Settings, SettingsReader
from support import at_once, state_of

NAMES = ("address", "port", "hosts", "day_start_hour", "provider", "model",
         "providers", "claude_program", "claude_config_dir",
         "segment_tokens", "agent_profile_tokens", "user_profile_tokens",
         "parties_profile_tokens", "profile_tokens")

DEFAULTS = Settings("127.0.0.1", 8643, (), 4, "claude_code", None, {},
                    "claude", None, 1500, 4000, 4000, 6000, 2000,
                    dict.fromkeys(NAMES, "default"))


def _set(by, **values):
    """The defaults but for these, which are set by the file or by their
    variables."""
    return replace(DEFAULTS, **values, set_by={
        **DEFAULTS.set_by, **dict.fromkeys(values, by)})


@pytest.fixture
def read(tmp_path):
    def read(held=None, **variables):
        path = tmp_path / "settings.json"
        if held is not None:
            path.write_text(held if isinstance(held, str) else
                            json.dumps(held, indent=2), encoding="utf-8")
        return SettingsReader(path, variables).read()
    return read


class Running:
    """A file that changes under one reader, and the faults it has told of
    those changes."""

    def __init__(self, path, **variables):
        self.path = path
        self.told = []
        self.reader = SettingsReader(path, variables, self.told.append)

    def change(self, held):
        self.path.write_text(held if isinstance(held, str) else
                             json.dumps(held, indent=2))
        return self.reader.read()


@pytest.fixture
def running(tmp_path):
    return Running(tmp_path / "settings.json")


def test_with_no_file_and_no_variable_each_is_its_default(read):
    assert read() == DEFAULTS
    assert read({}) == DEFAULTS


def test_a_variable_is_taken_before_the_file(read):
    entry = {"model": "opus", "address": "http://127.0.0.1:1/v1"}
    held = {"address": "0.0.0.0", "port": 9000, "hosts": ["palace:9000"],
            "day_start_hour": 0, "provider": "claude_code",
            "providers": {"claude_code": entry}, "claude_program": "/a b/c",
            "claude_config_dir": "/d", "segment_tokens": 500,
            "agent_profile_tokens": 500, "user_profile_tokens": 501,
            "parties_profile_tokens": 502, "profile_tokens": 503}
    values = {**held, "hosts": ("palace:9000",), "model": "opus"}
    assert read(held) == _set("file", **values)
    changed = {"address": "::1", "port": 9001, "hosts": ("a:1", "b"),
               "day_start_hour": 23, "provider": "claude_code",
               "model": "haiku", "claude_program": "claude-2",
               "claude_config_dir": "/e", "segment_tokens": 1590,
               "agent_profile_tokens": 7000, "user_profile_tokens": 6999,
               "parties_profile_tokens": 6998, "profile_tokens": 6997}
    found = read(held, **{
        **{f"PALACE_{name.upper()}": str(value)
           for name, value in changed.items()}, "PALACE_HOSTS": "a:1, b"})
    assert found == replace(
        _set("variable", **changed), providers={"claude_code": entry},
        set_by={**dict.fromkeys(NAMES, "variable"), "providers": "file"})


@pytest.mark.parametrize("name", [
    "agent_profile_tokens", "user_profile_tokens", "parties_profile_tokens",
    "profile_tokens"])
@pytest.mark.parametrize("value", [500, 7000])
def test_the_most_of_a_profile_is_taken_at_both_its_ends(read, name, value):
    """By the file and by its variable."""
    assert read({name: value}) == _set("file", **{name: value})
    assert read({}, **{f"PALACE_{name.upper()}": str(value)}) == _set(
        "variable", **{name: value})


def test_every_setting_is_told_by_its_name_with_what_set_it(read):
    held = read({"port": 9000, "providers": {"claude_code": {
        "model": "haiku"}}}, PALACE_DAY_START_HOUR="5")
    assert held.setting("port") == Setting(9000, 8643, "file")
    assert held.setting("model") == Setting("haiku", None, "file")
    assert held.setting("day_start_hour") == Setting(5, 4, "variable")
    assert held.setting("provider") == Setting("claude_code", "claude_code",
                                               "default")
    assert all(held.setting(name) for name in NAMES)
    for name in ("dir", "faults", "set_by", "setting", "", "claude_code"):
        assert held.setting(name) is None


def test_a_variable_set_to_nothing_is_not_set(read):
    assert read({"port": 9000}, PALACE_PORT="", PALACE_HOSTS=" ").port == 9000


@pytest.mark.parametrize("name, value", [
    ("address", "palace"), ("address", 5), ("address", ""),
    ("port", 0), ("port", 65536), ("port", "8643"), ("port", True),
    ("port", 86.5), ("port", None), ("hosts", "palace:8643"),
    ("hosts", [5]), ("hosts", ["http://palace"]), ("hosts", [""]),
    ("day_start_hour", 24), ("day_start_hour", -1), ("model", "small"),
    ("hosts", ["\ud800"]), ("provider", "other"), ("provider", None),
    ("provider", ["claude_code"]), ("providers", []), ("providers", None),
    ("claude_program", ""), ("claude_program", "bin/claude"),
    ("claude_program", "~/claude"), ("claude_program", "--version"),
    ("claude_program", "/a\0"), ("claude_program", "claude --version"),
    ("claude_program", None), ("claude_config_dir", "sign-in"),
    ("claude_config_dir", ""), ("claude_config_dir", None),
    ("claude_config_dir", "/a\ud800"), ("claude_config_dir", "/a\udc80"),
    ("segment_tokens", 499), ("segment_tokens", 1591),
    ("segment_tokens", 1500.0), ("claude_code", {}),
    *((name, value) for name in NAMES if name.endswith("profile_tokens")
      for value in (499, 7001, "2000", None))])
def test_a_value_that_does_not_fit_leaves_its_default_and_the_others(
        read, name, value):
    other = {"port": 9000} if name != "port" else {"day_start_hour": 5}
    found = read({**other, name: value})
    [fault] = found.faults
    # A model has its place with its provider alone.
    known = name in NAMES and name != "model"
    assert (fault.why, fault.line, fault.setting) == (
        ("does_not_fit", 3, name) if known else ("unknown_name", 3, None))
    assert fault.said.startswith("settings.json, line 3: ")
    assert name in fault.said
    [(kept, held)] = other.items()
    assert getattr(found, kept) == held
    if known:
        assert getattr(found, name) == getattr(DEFAULTS, name)


@pytest.mark.parametrize("name, text", [
    ("PORT", "eighty"), ("PORT", "8_643"), ("PORT", "-1"),
    ("ADDRESS", "localhost"), ("HOSTS", "a b"), ("DAY_START_HOUR", "4.5"),
    ("PROVIDER", "other"), ("MODEL", "--model"), ("MODEL", "a b"),
    ("CLAUDE_PROGRAM", "bin/claude"), ("CLAUDE_CONFIG_DIR", "sign-in"),
    ("SEGMENT_TOKENS", "499"), ("SEGMENT_TOKENS", "1591"),
    *((name.upper(), text) for name in NAMES
      if name.endswith("profile_tokens") for text in ("499", "7001"))])
def test_a_variable_that_does_not_fit_leaves_what_the_file_says(read, name,
                                                                text):
    held = {"address": "::1", "port": 9000, "hosts": ["c"],
            "day_start_hour": 5, "provider": "claude_code",
            "providers": {"claude_code": {"model": "haiku"}},
            "claude_program": "/c", "claude_config_dir": "/d",
            "segment_tokens": 1590, "agent_profile_tokens": 510,
            "user_profile_tokens": 520, "parties_profile_tokens": 530,
            "profile_tokens": 540}
    found = read(held, **{f"PALACE_{name}": text})
    [fault] = found.faults
    assert fault.said.startswith(f"PALACE_{name} is not ")
    assert (fault.why, fault.line, fault.setting) == \
        ("does_not_fit", None, name.lower())
    assert replace(found, faults=()) == _set("file", **{
        **held, "hosts": ("c",), "model": "haiku"})


@pytest.mark.parametrize("text, line", [
    ('{\n  "port": 9000\n  "hosts": []\n}', 3), ("", 1), ("[]", 1),
    ('"port"', 1)])
def test_a_damaged_file_leaves_the_variables_and_the_defaults(read, text,
                                                              line):
    found = read(text, PALACE_DAY_START_HOUR="6")
    [fault] = found.faults
    assert (fault.why, fault.line) == ("damaged", line)
    assert f"line {line}:" in fault.said
    assert (found.port, found.day_start_hour) == (8643, 6)


def test_a_file_that_cannot_be_read_is_a_fault(tmp_path):
    (tmp_path / "settings.json").mkdir()
    [fault] = SettingsReader(tmp_path / "settings.json", {}).read().faults
    assert fault.why == "unreadable" and "cannot be read" in fault.said
    (tmp_path / "other.json").write_bytes(b'{"port": "\xe9"}')
    [fault] = SettingsReader(tmp_path / "other.json", {}).read().faults
    assert fault.why == "damaged" and "UTF-8" in fault.said


# A file that changes while the service runs.

def test_a_change_of_the_file_is_taken_at_the_next_read(running):
    assert running.change({"day_start_hour": 5}).day_start_hour == 5
    assert running.change({"day_start_hour": 6}).day_start_hour == 6
    # What is taken out of the file goes back to its default.
    assert running.change({"port": 9000}).day_start_hour == 4
    running.path.unlink()
    assert running.reader.read() == DEFAULTS
    assert running.told == []


def test_the_file_is_read_again_only_when_it_has_changed(running,
                                                         monkeypatch):
    running.change({"day_start_hour": 5})
    reads = []
    whole = type(running.path).read_text
    monkeypatch.setattr(type(running.path), "read_text",
                        lambda path, **given: reads.append(path) or
                        whole(path, **given))
    for _ in range(5):
        assert running.reader.read().day_start_hour == 5
    assert reads == []
    assert running.change({"day_start_hour": 6}).day_start_hour == 6
    assert len(reads) == 1


@pytest.mark.parametrize("held, why, line", [
    ("{", "damaged", 1), ("[]", "damaged", 1),
    ({"port": 9000, "day_start_hour": 24}, "does_not_fit", 3)])
def test_a_slip_in_the_file_leaves_what_is_running_and_is_told_once(
        running, held, why, line):
    running.change({"port": 9000, "day_start_hour": 7})
    for _ in range(3):
        found = running.change(held) if not running.told else \
            running.reader.read()
        assert (found.port, found.day_start_hour) == (9000, 7)
        # It stays a fault for as long as the file has it.
        assert [each.why for each in found.faults] == [why]
    [[fault]] = running.told
    assert (fault.why, fault.line) == (why, line)
    # That none is left is told once too.
    for hour in (8, 9):
        mended = running.change({"day_start_hour": hour})
        assert (mended.day_start_hour, mended.port) == (hour, 8643)
        assert mended.faults == () and running.told[1:] == [()]


def test_a_file_that_can_no_longer_be_read_leaves_what_is_running(running):
    running.change({"day_start_hour": 7})
    os.chmod(running.path, 0)
    if os.access(running.path, os.R_OK):
        pytest.skip("this account reads every file")
    assert running.reader.read().day_start_hour == 7
    assert [fault.why for [fault] in running.told] == ["unreadable"]
    os.chmod(running.path, 0o600)
    assert running.reader.read().faults == ()


def test_the_faults_of_the_first_read_come_with_the_settings_alone(tmp_path):
    """What starts the service has them from there. What is told is what is
    left after a change that brings a fault or takes one away, a variable's
    among it, which stays."""
    running = Running(tmp_path / "settings.json", PALACE_PORT="eighty")
    found = running.change({"day_start_hour": 24})
    assert [fault.setting for fault in found.faults] == \
        ["day_start_hour", "port"]
    assert running.told == []
    for hour in (5, 6):
        running.change({"day_start_hour": hour})
        assert [[fault.setting for fault in told]
                for told in running.told] == [["port"]]
    assert [fault.why for fault in running.change("{").faults] == \
        ["damaged", "does_not_fit"]
    assert [[fault.why for fault in told] for told in running.told] == \
        [["does_not_fit"], ["damaged", "does_not_fit"]]
    assert {type(fault) for told in running.told for fault in told} == {Fault}


# The providers, and the model of each.

@pytest.fixture
def two_providers(monkeypatch):
    """A second provider beside the one of this release."""
    monkeypatch.setitem(settings.PROVIDERS, "other",
                        settings.PROVIDERS["claude_code"])


HAIKU = {"providers": {"claude_code": {"model": "haiku"}}}


def test_a_model_is_that_of_the_provider_that_is_the_current_one(
        read, two_providers):
    held = {"providers": {"claude_code": {"model": "haiku"},
                          "other": {"model": "large"}}}
    assert read(held).model == "haiku"
    assert read({**held, "provider": "other"}).model == "large"
    assert read(held, PALACE_PROVIDER="other").model == "large"
    assert read({**HAIKU, "provider": "other"}).model is None
    # Its variable sets that of whichever is.
    for provider in ("claude_code", "other"):
        found = read({**held, "provider": provider}, PALACE_MODEL="sonnet")
        assert (found.model, found.set_by["model"]) == ("sonnet", "variable")
        assert found.providers == held["providers"]


def test_providers_has_no_variable(read):
    assert read(HAIKU, PALACE_PROVIDERS="x") == read()


@pytest.mark.parametrize("name", [
    "a", "a" * 200, "claude-haiku-5-5", "claude-opus-5-6[1m]", "org/model:7b",
    "us.anthropic.claude", "m\u00f6del", None])
def test_a_models_name_is_taken_as_it_is(read, name):
    found = read({"providers": {"claude_code": {"model": name}}})
    assert (found.model, found.faults) == (name, ())
    if name:
        assert read({}, PALACE_MODEL=name).model == name


@pytest.mark.parametrize("name", [
    "", "a" * 201, "-a", "--model", "a b", " a", "a\n", "a\tb", "a\u3000b",
    "a\u00a0b", "a\0", "a\x1b", "a\u2028", "\ud800", 5, ["a"], True])
def test_a_name_that_a_program_could_read_as_another_word_is_no_models(
        read, name):
    found = read({"providers": {"claude_code": {"model": name}}})
    assert found.model is None
    assert [(fault.why, fault.line, fault.setting) for fault in
            found.faults] == [("does_not_fit", 4, "providers")]


@pytest.mark.parametrize("providers, line, why, word", [
    ({"claude_code": {"address": "https://a", "model": 5}}, 5,
     "does_not_fit", "providers.claude_code.model is not the name"),
    ({"claude_code": {"model": "a", "address": "ftp://a"}}, 5,
     "does_not_fit", "providers.claude_code.address is not an address"),
    ({"claude_code": {"model": "a", "modell": "a"}}, 5, "unknown_name",
     '"modell" is no setting of providers.claude_code'),
    ({"claude_code": {}, "zelda": {}}, 4, "unknown_name",
     '"zelda" is no setting of providers'),
    ({"claude_code": "a"}, 3, "does_not_fit",
     "providers.claude_code is not an object")])
def test_a_slip_inside_the_providers_is_told_with_its_own_line(
        read, providers, line, why, word):
    """Whatever stands before it under the same name, and in what it
    says."""
    for before, more in (({}, 0), ({"address": "::1"}, 1), (
            {"claude_program": "model"}, 1), ({"hosts": [
                "model", "address"]}, 4)):
        [fault] = read({**before, "providers": providers}).faults
        assert (fault.why, fault.line) == (why, line + more)
        assert fault.said == (f"settings.json, line {line + more}: "
                              f"{fault.said.split(': ', 1)[1]}")
        assert word in fault.said
        assert fault.setting == ("providers" if why == "does_not_fit"
                                 else None)


@pytest.mark.parametrize("text, line", [
    ('{"claude_program":\n"/\\"port\\": 1",\n"port": 0}', 3),
    ('{"p\\u006frt":\n 9000,\n\n "port"\n:\n "x"}', 4),
    ('{"hosts": ["port",\n "a"],\n "port": 0}', 3),
    ('{"hosts": [],\n "p\\u006frt": 0}', 2)])
def test_a_line_is_that_of_the_name_and_of_nothing_that_looks_like_it(
        read, text, line):
    [fault] = read(text).faults
    assert (fault.line, fault.setting) == (line, "port")


def test_a_line_is_not_that_of_the_same_name_with_a_provider(read):
    """Which stands after it."""
    [fault] = read('{"address": "zelda",\n"providers": {"claude_code":\n'
                   '{"address": "http://a"}}}').faults
    assert (fault.line, fault.setting) == (1, "address")


def test_a_slip_leaves_each_provider_the_model_it_had(tmp_path,
                                                      two_providers):
    running = Running(tmp_path / "settings.json")
    running.change({"providers": {"claude_code": {"model": "haiku"},
                                  "other": {"model": "large"}}})
    found = running.change({"providers": {"claude_code": {"model": 5},
                                          "other": {"model": "small"}}})
    assert found.model == "haiku" and found.set_by["model"] == "file"
    assert found.providers["other"] == {"model": "small"}
    assert running.change({"providers": 5}).model == "haiku"
    # What is taken out goes back to the provider's own.
    assert running.change({"providers": {"claude_code": {}}}).model is None


def test_the_file_alone_refuses_a_call_and_never_a_variable(tmp_path):
    running = Running(tmp_path / "settings.json", PALACE_PORT="eighty",
                      PALACE_MODEL="a b")
    assert running.reader.read_whole().model is None
    running.change(HAIKU)
    assert running.reader.read_whole().model == "haiku"
    for held, line in (("{", 1), ({"port": 9000, "hour": 5}, 3),
                       ({"port": 0}, 2), ({"port": 9000, "hour": 5,
                                           "provider": "x"}, 3)):
        running.change(held)
        with pytest.raises(SettingsUnreadable) as raised:
            running.reader.read_whole()
        assert raised.value.line == line
    running.path.unlink()
    running.path.mkdir()
    with pytest.raises(SettingsUnreadable) as raised:
        running.reader.read_whole()
    assert raised.value.line is None


# The one writer of the file.

@pytest.fixture
def written(tmp_path):
    """Writes the file as somebody would by hand, and gives what reads and
    changes it."""
    def written(text=None, **variables):
        path = tmp_path / "settings.json"
        if text is not None:
            path.write_text(text if isinstance(text, str) else
                            json.dumps(text), "utf-8")
        reader = SettingsReader(path, variables)
        reader.path = path
        reader.held = lambda: json.loads(path.read_text("utf-8"))
        return reader
    return written


def test_a_change_is_in_the_file_and_in_force_at_the_next_read(written):
    reader = written()
    assert reader.read().day_start_hour == 4
    assert reader.change({"day_start_hour": 5, "model": "haiku",
                          "provider": "claude_code"}) == \
        ["day_start_hour", "provider", "model"]
    assert reader.held() == {"day_start_hour": 5, "provider": "claude_code",
                             **HAIKU}
    assert reader.read() == _set("file", **reader.held(), model="haiku")
    assert stat.S_IMODE(reader.path.stat().st_mode) == 0o600


def test_every_name_it_was_not_asked_about_stands_as_it_was_in_its_order(
        written):
    held = {"segment_tokens": 1590, "hosts": ["b", "\u6e2f"],
            "day_start_hour": 5, "claude_program": "/caf\u00e9/claude",
            "providers": {"claude_code": {"address": "http://a",
                                          "model": "opus"}}, "port": 9000}
    reader = written(held)
    reader.change({"model": "haiku"})
    held["providers"]["claude_code"]["model"] = "haiku"
    assert json.dumps(reader.held()) == json.dumps(held)
    # And as a person reads it.
    assert "/caf\u00e9/claude" in reader.path.read_text("utf-8")
    reader.change({"day_start_hour": None, "provider": "claude_code"})
    del held["day_start_hour"]
    held["provider"] = "claude_code"
    assert json.dumps(reader.held()) == json.dumps(held)


def test_a_change_sent_twice_changes_nothing_the_second_time(written):
    reader = written({"port": 9000})
    for changes in ({"day_start_hour": 5, "model": "haiku"},
                    {"model": None}, {"day_start_hour": None}):
        assert reader.change(changes) == list(changes)
        before = state_of(reader.path)
        assert reader.change(changes) == []
        assert state_of(reader.path) == before
    # To take out what is not there makes nothing.
    other = written()
    other.path.unlink()
    assert other.change({"model": None, "provider": None}) == []
    assert other.change({}) == [] and not other.path.exists()
    # Nor beside what is made.
    other.change({"model": None, "day_start_hour": 5})
    assert other.held() == {"day_start_hour": 5}


def test_a_provider_keeps_its_model_through_a_change_to_another(
        written, two_providers):
    reader = written({})
    reader.change({"model": "haiku"})
    reader.change({"provider": "other"})
    assert reader.read().model is None
    # A model given beside a provider is that provider's, whatever is first.
    reader.change({"model": "large", "provider": "other"})
    assert reader.read().model == "large"
    reader.change({"model": "sonnet", "provider": "claude_code"})
    assert reader.read().model == "sonnet"
    reader.change({"provider": "other"})
    assert reader.read().model == "large"
    reader.change({"provider": None})
    assert reader.read().model == "sonnet"
    # And of the provider that a variable sets, where one does.
    fixed = written(None, PALACE_PROVIDER="other")
    fixed.change({"model": "small"})
    assert fixed.read().model == "small"
    assert fixed.held()["providers"] == {"claude_code": {"model": "sonnet"},
                                         "other": {"model": "small"}}


@pytest.mark.parametrize("changes", [
    {"day_start_hour": 24}, {"day_start_hour": "5"}, {"day_start_hour": True},
    {"provider": "zelda"}, {"provider": ["claude_code"]}, {"model": "a b"},
    {"model": ""}, {"day_start_hour": 5, "model": "--zelda"},
    {"model": "haiku", "day_start_hour": 24}])
def test_a_value_that_does_not_fit_changes_nothing_at_all(written, changes):
    reader = written('{ "port":9000 }')
    before = state_of(reader.path)
    with pytest.raises(DoesNotFit) as raised:
        reader.change(changes)
    assert reader.path.read_text() == '{ "port":9000 }'
    assert state_of(reader.path) == before
    assert "zelda" not in str(raised.value)


@pytest.mark.parametrize("text, line", [
    ('{"port": 9000,', 1), ("", 1), ("[]", 1), ('{"port": 9000,\n"hour": 3}',
                                               2),
    ('{"day_start_hour":\n 24}', 1),
    ('{"providers": {\n"claude_code": {\n"model": 5}}}', 3)])
def test_nothing_writes_over_a_file_with_a_fault(written, text, line):
    """Not one that the change would mend, whatever is running."""
    reader = written("{}")
    reader.read()
    reader.path.write_text(text)
    before = state_of(reader.path)
    for changes in ({"day_start_hour": 5}, {"model": "haiku"}, {}):
        with pytest.raises(SettingsUnreadable) as raised:
            reader.change(changes)
        assert raised.value.line == line
    assert reader.path.read_text() == text and state_of(reader.path) == before


def test_a_change_goes_by_what_the_file_says_and_not_by_what_runs(written):
    """A slip that leaves a value running is not made good by a change, and
    one mended by hand is not lost to it."""
    reader = written({"day_start_hour": 7})
    reader.read()
    reader.path.write_text('{"day_start_hour": 24}')
    assert reader.read().day_start_hour == 7
    with pytest.raises(SettingsUnreadable):
        reader.change({"model": "haiku"})
    reader.path.write_text('{"day_start_hour": 8}')
    reader.change({"model": "haiku"})
    assert reader.held() == {"day_start_hour": 8, **HAIKU}


def test_changes_at_once_are_all_made(written):
    """From processes and threads alike, each by a reader of its own."""
    written({})
    readers = [written() for _ in range(8)]
    names = [{"day_start_hour": 9}, {"model": "haiku"},
             {"provider": "claude_code"}, {"day_start_hour": 9}] * 2
    ended = at_once([lambda reader=reader, name=name: reader.change(name)
                     for reader, name in zip(readers, names, strict=True)])
    assert sorted(len(each) for each in ended) == [0, 0, 0, 0, 0, 1, 1, 1]
    assert readers[0].held() == {"day_start_hour": 9, **HAIKU,
                                 "provider": "claude_code"}


def test_a_change_waits_for_whoever_holds_the_files_lock(written):
    reader, waited = written({}), threading.Event()
    with open(reader.path.with_name("settings.lock"), "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        changing = threading.Thread(target=lambda: (
            reader.change({"day_start_hour": 5}), waited.set()))
        changing.start()
        assert not waited.wait(0.3) and reader.held() == {}
        # What the other wrote meanwhile stays.
        reader.path.write_text('{"port": 9000}')
    changing.join(20)
    assert reader.held() == {"port": 9000, "day_start_hour": 5}


@pytest.mark.parametrize("by_hand, ends", [
    ('{"port": 9001}', {"port": 9001, "day_start_hour": 5}),
    ('{"day_start_hour": 9, "port": 9000}', {"day_start_hour": 5,
                                             "port": 9000}),
    (None, {"day_start_hour": 5}), ('{"port": 90', None)])
def test_a_change_by_hand_at_the_same_time_is_not_lost(
        written, monkeypatch, by_hand, ends):
    """Somebody's editor writes the file when all is ready to take its
    place, and takes no lock. A file that they have only half written is one
    that nothing writes over."""
    reader, moved = written({"port": 9000}), []
    flushed = whole_file.os.fsync

    def edited(descriptor):
        flushed(descriptor)
        if not moved:
            moved.append(True)
            if by_hand is None:
                reader.path.unlink()
            else:
                reader.path.write_text(by_hand)

    monkeypatch.setattr(whole_file.os, "fsync", edited)
    if ends is None:
        with pytest.raises(SettingsUnreadable):
            reader.change({"day_start_hour": 5})
        assert reader.path.read_text() == by_hand
    else:
        assert reader.change({"day_start_hour": 5}) == ["day_start_hour"]
        assert reader.held() == ends
    assert moved
    assert sorted(each.name for each in reader.path.parent.iterdir()) == \
        ["settings.json", "settings.lock"]


@pytest.mark.parametrize("number, reason", [
    (errno.ENOSPC, "disk_full"), (errno.EDQUOT, "disk_full"),
    (errno.EACCES, "no_access"), (errno.EROFS, "no_access"),
    (errno.EIO, "failed")])
def test_a_file_that_cannot_be_written_says_why_and_is_as_it_was(
        written, monkeypatch, number, reason):
    reader = written('{"port":9000}')

    def fails(descriptor):
        raise OSError(number, os.strerror(number))

    monkeypatch.setattr(whole_file.os, "fsync", fails)
    with pytest.raises(StorageUnavailable, match="cannot be written") as \
            raised:
        reader.change({"day_start_hour": 5})
    assert raised.value.reason == reason
    assert str(reader.path) not in str(raised.value)
    assert reader.path.read_text() == '{"port":9000}'
    assert not reader.path.with_name(".settings.json.new").exists()


def test_a_folder_that_cannot_be_written_is_told_so(written):
    reader = written({})
    reader.path.parent.chmod(0o500)
    try:
        if os.access(reader.path.parent, os.W_OK):
            pytest.skip("this account writes every folder")
        with pytest.raises(StorageUnavailable) as raised:
            reader.change({"day_start_hour": 5})
        assert raised.value.reason == "no_access"
    finally:
        reader.path.parent.chmod(0o700)


def test_it_is_the_cores_settings_by_its_shape():
    """The settings import the port for its words and what it raises, and
    are held to its functions here."""
    for name in ("read", "read_whole", "change"):
        assert list(inspect.signature(getattr(SettingsReader, name)
                                      ).parameters) == \
            list(inspect.signature(getattr(port.Settings, name)).parameters)
    assert inspect.signature(Settings.setting) == \
        inspect.signature(port.Held.setting)


def test_a_file_that_is_only_read_is_as_it_was_to_these_tests(tmp_path):
    """The time at which it was last read moves with the first read after a
    write, and is no change of it. Here that read comes a second later."""
    path = tmp_path / "settings.json"
    path.write_text("{}")
    before = state_of(path)
    while int(time.time()) == int(path.stat().st_atime):
        time.sleep(0.01)
    path.read_text()
    assert state_of(path) == before
    path.write_text("{ }")
    assert state_of(path) != before
