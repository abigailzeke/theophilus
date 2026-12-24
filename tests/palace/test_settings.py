"""The settings: each from its variable, else the file, else its default;
what a value that cannot be used leaves standing; and a file that changes
while the service runs."""

import json
import os

import pytest

from palace.settings import Fault, Settings, SettingsReader

DEFAULTS = Settings("127.0.0.1", 8643, (), 4)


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
    held = {"address": "0.0.0.0", "port": 9000, "hosts": ["palace:9000"],
            "day_start_hour": 0}
    assert read(held) == Settings("0.0.0.0", 9000, ("palace:9000",), 0)
    assert read(held, PALACE_ADDRESS="::1", PALACE_PORT="9001",
                PALACE_HOSTS="a:1, b", PALACE_DAY_START_HOUR="23") == \
        Settings("::1", 9001, ("a:1", "b"), 23)


def test_a_variable_set_to_nothing_is_not_set(read):
    assert read({"port": 9000}, PALACE_PORT="", PALACE_HOSTS=" ").port == 9000


@pytest.mark.parametrize("name, value", [
    ("address", "palace"), ("address", 5), ("address", ""),
    ("port", 0), ("port", 65536), ("port", "8643"), ("port", True),
    ("port", 86.5), ("port", None), ("hosts", "palace:8643"),
    ("hosts", [5]), ("hosts", ["http://palace"]), ("hosts", [""]),
    ("day_start_hour", 24), ("day_start_hour", -1), ("model", "small")])
def test_a_value_that_does_not_fit_leaves_its_default_and_the_others(
        read, name, value):
    other = {"port": 9000} if name != "port" else {"day_start_hour": 5}
    found = read({**other, name: value})
    [fault] = found.faults
    known = hasattr(DEFAULTS, name)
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
    ("ADDRESS", "localhost"), ("HOSTS", "a b"), ("DAY_START_HOUR", "4.5")])
def test_a_variable_that_does_not_fit_leaves_what_the_file_says(read, name,
                                                                text):
    held = {"address": "::1", "port": 9000, "hosts": ["c"],
            "day_start_hour": 5}
    found = read(held, **{f"PALACE_{name}": text})
    [fault] = found.faults
    assert fault.said.startswith(f"PALACE_{name} is not ")
    assert (fault.why, fault.line, fault.setting) == \
        ("does_not_fit", None, name.lower())
    assert (found.address, found.port, found.hosts, found.day_start_hour) \
        == ("::1", 9000, ("c",), 5)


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
