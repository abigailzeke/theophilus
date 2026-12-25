"""The service's log: numbered lines that are never used again, and what is
dropped as it opens."""

import inspect
import json
import stat
from datetime import UTC, datetime, timedelta

import pytest

from palace import service_log
from palace.ports.log import Entries, Log
from palace.service_log import ServiceLog

NOW = datetime(2026, 12, 24, 2, 30, 0, 123456, tzinfo=UTC)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "log.jsonl"


def _log(path, days=0):
    return ServiceLog(path, clock=lambda: NOW + timedelta(days=days))


def _lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def _numbers(path):
    return [line["number"] for line in _lines(path)]


def test_a_line_is_one_object_with_its_number_and_its_time(path):
    log = _log(path)
    log.add("started", release="1.0", memory_opened=True)
    log.add("stopped")
    assert _lines(path) == [
        {"number": 1, "time": "2026-12-24T02:30:00.123Z", "kind": "started",
         "facts": {"release": "1.0", "memory_opened": True}},
        {"number": 2, "time": "2026-12-24T02:30:00.123Z", "kind": "stopped",
         "facts": {}}]
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_numbers_go_on_over_a_start(path):
    _log(path).add("a")
    _log(path).add("b")
    assert _numbers(path) == [1, 2]


def test_lines_over_ninety_days_old_are_dropped_as_it_opens(path):
    for day in (0, 1, 89):
        _log(path, day).add("a")
    _log(path, 89.9)
    assert _numbers(path) == [1, 2, 3]
    log = _log(path, 90.1)
    assert _numbers(path) == [2, 3]
    log.add("b")
    assert _numbers(path) == [2, 3, 4]


def test_the_newest_line_is_kept_however_old_and_its_number_goes_on(path):
    log = _log(path)
    for _ in range(3):
        log.add("a")
    log = _log(path, 1000)
    assert _numbers(path) == [3]
    log.add("b")
    assert _numbers(path) == [3, 4]


@pytest.mark.parametrize("cut", [
    '{"number":3,"ti', '{"number":3}', "{}", "[" * 100_000,
    '{"number":3,"time":"2026-12-24T02:30:00Z","kind":[],"facts":{}}',
    '{"number":3,"time":"2026-12-24T02:30:00Z","kind":"a","facts":[]}'])
def test_a_line_that_was_cut_off_is_passed_over(path, cut):
    log = _log(path)
    log.add("a"), log.add("b")
    with open(path, "a") as file:
        file.write(cut)
    _log(path).add("c")
    assert _numbers(path) == [1, 2, 3]


def test_a_line_after_one_cut_off_while_it_runs_starts_a_line(path,
                                                              monkeypatch):
    log = _log(path)
    log.add("a")

    class Full:
        """A file on a disk that fills in the middle of a line."""
        def __init__(self, *given, **more):
            self.file = open(*given, **more)

        def __enter__(self):
            return self

        def __exit__(self, *given):
            self.file.close()

        def write(self, data):
            return self.file.write(data[:10])

    monkeypatch.setattr(service_log, "open", Full, raising=False)
    log.add("lost")
    monkeypatch.undo()
    log.add("b")
    whole = [json.loads(line) for line in path.read_text().splitlines()
             if line.endswith("}")]
    assert [(line["number"], line["kind"]) for line in whole] == \
        [(1, "a"), (2, "b")]


def _told(path):
    return [(line["number"], line["kind"], line["facts"].get("why"))
            for line in _lines(path)]


def test_what_is_met_at_each_of_many_starts_is_written_once(path):
    """However many such things there are, and whatever other lines come
    between: until the newest line of its own kind says something else."""
    for _ in range(3):
        log = _log(path)
        for _ in range(2):
            log.add_once("settings_refused", "mended", why="damaged")
            log.add_once("key_refused", "started", why="missing")
        log.add("other")
    first = [(1, "settings_refused", "damaged"), (2, "key_refused", "missing"),
             (3, "other", None)]
    assert _told(path) == [*first, (4, "other", None), (5, "other", None)]
    for why in ("not_a_key", "missing", "missing"):
        _log(path).add_once("key_refused", "started", why=why)
    assert _told(path)[5:] == [(6, "key_refused", "not_a_key"),
                               (7, "key_refused", "missing")]


@pytest.mark.parametrize("again", [False, True])
def test_what_was_over_and_comes_back_is_written_again(path, again):
    """By the line that says it was over, whether the log was opened again
    since or not."""
    log = _log(path)

    def stands():
        return log.stands("key_refused", "started")

    log.add("started")
    assert not stands()
    for _ in range(2):
        for _ in range(3):
            log = _log(path) if again else log
            log.add_once("key_refused", "started", why="missing")
            assert stands()
        log.add("started")
        log = _log(path) if again else log
        assert not stands()
    assert _told(path) == [
        (1, "started", None), (2, "key_refused", "missing"),
        (3, "started", None), (4, "key_refused", "missing"),
        (5, "started", None)]


def test_what_is_still_met_once_its_line_was_dropped_is_written_again(path):
    """So that the file always says why."""
    for day in (0, 91, 91):
        log = _log(path, day)
        log.add_once("settings_refused", "mended", why="damaged")
        log.add_once("key_refused", "started", why="missing")
    assert _told(path) == [(3, "settings_refused", "damaged"),
                           (4, "key_refused", "missing")]


def test_it_is_the_cores_log_by_its_shape():
    """And the log that a host reads. It imports the port for an entry
    alone, so this holds its functions to it."""
    assert inspect.signature(ServiceLog.add) == inspect.signature(Log.add)
    assert list(inspect.signature(ServiceLog.entries).parameters) == \
        list(inspect.signature(Entries.entries).parameters)


def test_a_log_that_cannot_be_written_stops_nothing(tmp_path, capfd):
    log = ServiceLog(tmp_path / "none" / "log.jsonl")
    log.add("a")
    assert "cannot be written" in capfd.readouterr().err


class _Unshown:
    """Standard error with nobody to read it."""

    def write(self, text):
        raise OSError("closed")

    def flush(self):
        raise OSError("closed")


@pytest.mark.parametrize("facts, kept", [
    ({"model": "small\ud800"}, {"model": "small?"}),
    ({"model": object()}, None), ({"used": float("nan")}, None)])
def test_a_line_that_cannot_be_written_as_it_is_ends_nothing(
        tmp_path, capsys, facts, kept):
    """What no text can hold is left out of it, and one that is no JSON is
    lost, which standard error says. The lines after it go on."""
    log = ServiceLog(tmp_path / "log.jsonl")
    log.add("model_called", **facts)
    log.add_once("settings_refused", "settings_mended", **facts)
    log.add("stopped")
    told = [(entry.kind, entry.facts) for entry in log.entries(0, 9)[0]]
    assert told == [*[(kind, kept) for kind in (
        "model_called", "settings_refused") if kept], ("stopped", {})]
    assert [entry.number for entry in log.entries(0, 9)[0]] == \
        list(range(1, len(told) + 1))
    assert capsys.readouterr().err.count("cannot be written") == \
        (0 if kept else 2)


def test_a_log_that_nobody_can_be_told_of_never_raises_either(tmp_path,
                                                              monkeypatch):
    log = ServiceLog(tmp_path / "gone" / "log.jsonl")
    monkeypatch.setattr("sys.stderr", _Unshown())
    log.add("started")
    log.add("model_called", model=object())
