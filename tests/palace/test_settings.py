"""The settings: each from its variable, else the file, else its default,
and what a value that cannot be used leaves standing."""

import json

import pytest

from palace.settings import Settings, SettingsReader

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
    assert fault.startswith("settings.json, line 3: ") and name in fault
    [(kept, held)] = other.items()
    assert getattr(found, kept) == held
    if hasattr(DEFAULTS, name):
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
    assert fault.startswith(f"PALACE_{name} is not ")
    assert (found.address, found.port, found.hosts, found.day_start_hour) \
        == ("::1", 9000, ("c",), 5)


@pytest.mark.parametrize("text, line", [
    ('{\n  "port": 9000\n  "hosts": []\n}', 3), ("", 1), ("[]", 1),
    ('"port"', 1)])
def test_a_damaged_file_leaves_the_variables_and_the_defaults(read, text,
                                                              line):
    found = read(text, PALACE_DAY_START_HOUR="6")
    [fault] = found.faults
    assert f"line {line}:" in fault
    assert (found.port, found.day_start_hour) == (8643, 6)


def test_a_file_that_cannot_be_read_is_a_fault(tmp_path):
    (tmp_path / "settings.json").mkdir()
    [fault] = SettingsReader(tmp_path / "settings.json", {}).read().faults
    assert "cannot be read" in fault
    (tmp_path / "other.json").write_bytes(b'{"port": "\xe9"}')
    [fault] = SettingsReader(tmp_path / "other.json", {}).read().faults
    assert "UTF-8" in fault


def test_the_file_is_read_again_each_time(tmp_path):
    path = tmp_path / "settings.json"
    settings = SettingsReader(path, {})
    path.write_text('{"day_start_hour": 5}')
    assert settings.read().day_start_hour == 5
    path.write_text('{"day_start_hour": 6}')
    assert settings.read().day_start_hour == 6
