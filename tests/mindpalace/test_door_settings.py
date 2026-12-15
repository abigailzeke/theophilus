"""The settings through the door: a default given again by None, a change
refused whole, the overlap that follows the segment, and the hour a day
starts kept while a task is running and once a row has a day."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from door_support import calls_to, kinds, queued  # noqa: F401

from mindpalace import WriteRefusedError

SGT = timezone(timedelta(hours=8))


def stored(palace):
    return palace._query("SELECT * FROM settings")


def test_none_gives_a_setting_its_default_again(palace):
    defaults = palace.settings()
    palace.set_settings({"profile_tokens": 900, "day_start_hour": 6,
                         "rollup_max_tasks": 3, "overlap_tokens": 7})
    palace.set_settings({"profile_tokens": None, "day_start_hour": None,
                         "rollup_max_tasks": None, "overlap_tokens": None})
    assert palace.settings() == defaults
    # A limit at its default is held unset, so that a later default is
    # taken.
    assert palace._query("SELECT profile_tokens, overlap_tokens, "
                         "rollup_max_tasks FROM settings") == [
        (None, None, None)]


def test_the_settings_given_back_read_the_same_and_no_change_writes_nothing(
        palace):
    palace.set_settings({"profile_tokens": 900})
    given = palace.settings()
    palace.set_settings(given)
    assert palace.settings() == given
    before = stored(palace)
    palace.set_settings({})
    assert stored(palace) == before


@pytest.mark.parametrize("segment, overlap", [
    (15_000, 1_500), (500, 50), (999, 99), (5, 1), (1, 1)])
def test_an_unset_overlap_is_a_tenth_of_the_segment_and_at_least_one(
        palace, segment, overlap):
    palace.set_settings({"segment_tokens": segment})
    assert palace.settings()["overlap_tokens"] == overlap


def test_a_set_overlap_is_its_own(palace):
    palace.set_settings({"overlap_tokens": 300, "segment_tokens": 500})
    assert palace.settings()["overlap_tokens"] == 300
    assert list(palace.settings())[:3] == [
        "day_start_hour", "segment_tokens", "overlap_tokens"]


@pytest.mark.parametrize("change, error, reason", [
    ({"segment": 500}, ValueError, "no setting is named 'segment'"),
    ({"agent": 2}, ValueError, "no setting is named"),
    ({"segment_tokens": 0}, ValueError, "from 1 to 1,000,000"),
    ({"overlap_tokens": 1_000_001}, ValueError, "from 1 to 1,000,000"),
    ({"day_start_hour": 24}, ValueError, "from 0 to 23"),
    ({"day_start_hour": -1}, ValueError, "from 0 to 23"),
    ({"segment_tokens": 2.5}, TypeError, "whole number"),
    ({"overlap_tokens": "500"}, TypeError, "whole number"),
    ({"segment_tokens": True}, TypeError, "whole number"),
    ({"rollup_max_tasks": 1_001}, ValueError, "from 2 to 1,000$"),
    ({"rollup_max_tasks": 1}, ValueError, "from 2 to 1,000$"),
], ids=["unknown", "a party", "zero", "too large", "hour 24", "hour -1",
        "a fraction", "text", "true", "too many tasks",
        "fewer tasks than a day's pass and its summary"])
def test_a_change_refused_writes_nothing(palace, change, error, reason):
    before = stored(palace)
    with pytest.raises(error, match=reason):
        palace.set_settings({"profile_tokens": 900} | change)
    assert stored(palace) == before


def test_the_hour_a_day_starts_is_kept_while_a_task_is_running(
        palace, queued):
    task = queued("test-naming", {"about": "a city"})
    palace.set_settings({"day_start_hour": 5})
    palace.next_task()
    before = stored(palace)
    with pytest.raises(WriteRefusedError, match="while a task is running"):
        palace.set_settings({"day_start_hour": 6, "segment_tokens": 50})
    assert stored(palace) == before
    # The same hour given again is no change.
    palace.set_settings({"day_start_hour": 5, "segment_tokens": 50})
    palace.complete_task(task, '{"name": "York"}')
    palace.set_settings({"day_start_hour": 6})
    assert palace.settings()["day_start_hour"] == 6


def test_logic_keeps_the_hour_while_a_task_runs_before_the_store_is_asked(
        palace, queued, monkeypatch):
    queued("test-naming", {"about": "a city"})
    palace.next_task()
    changed = calls_to(monkeypatch, "change_settings")
    with pytest.raises(WriteRefusedError,
                       match="since its prompt may give the hour"):
        palace.set_settings({"day_start_hour": 6})
    assert changed == []
    palace.set_settings({"day_start_hour": 4})
    assert changed == [({"day_start_hour": 4},)]


def test_the_hour_a_day_starts_is_kept_once_a_row_has_a_day(
        palace, monkeypatch):
    # A consolidation stores an episode, known to a month, and no task is
    # running while the hour is asked to change.
    palace.set_parties("Quill", "Jonah Price")
    palace.record_message("s-1", datetime(2026, 12, 7, 18, 0, tzinfo=SGT),
                          "user", "I moved to Fenwick in March.")
    palace.begin_consolidation("s-1")
    extract = palace.next_task()
    assert palace.complete_task(extract.id, json.dumps({
        "new_entities": [], "episodes": [{
            "sentence": "Jonah Price moved to Fenwick.",
            "kind": "happening", "entities": [2], "message": 1,
            "when": "2026-03"}]})) is True
    assert palace.tasks("running") == []
    before = stored(palace)
    changed = calls_to(monkeypatch, "change_settings")
    with pytest.raises(WriteRefusedError, match="once an episode, an event "
                       "or a summary exists"):
        palace.set_settings({"day_start_hour": 6})
    assert changed == []
    assert stored(palace) == before
    # The same hour given again is no change.
    palace.set_settings({"day_start_hour": 4, "segment_tokens": 50})
    assert palace.settings()["segment_tokens"] == 50
