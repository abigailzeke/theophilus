"""The settings: their names in order, their defaults, the overlap's
default from the segment, their ranges and the estimate of tokens."""

from types import SimpleNamespace

import pytest

from mindpalace.logic import settings
from mindpalace.logic.settings import as_dict, checked, in_force, tokens

NAMES = ("day_start_hour", "segment_tokens", "overlap_tokens",
         "agent_profile_tokens", "user_profile_tokens",
         "parties_profile_tokens", "profile_tokens", "entity_index_tokens",
         "day_summaries_tokens", "yesterday_and_today_tokens",
         "recent_messages_tokens", "rollup_max_tasks")

DEFAULTS = {
    "day_start_hour": 4, "segment_tokens": 15_000, "overlap_tokens": 1_500,
    "agent_profile_tokens": 4_000, "user_profile_tokens": 4_000,
    "parties_profile_tokens": 6_000, "profile_tokens": 2_000,
    "entity_index_tokens": 2_000, "day_summaries_tokens": 1_500,
    "yesterday_and_today_tokens": 6_000, "recent_messages_tokens": 5_000,
    "rollup_max_tasks": 30,
}

RANGES = {name: (1, 1_000_000) for name in NAMES} | {
    "day_start_hour": (0, 23), "rollup_max_tasks": (2, 1_000)}


def row(**set_):
    """A settings row as the store gives it: the hour always set, every
    other value unset unless given."""
    values = dict.fromkeys(NAMES) | {"day_start_hour": 4} | set_
    return SimpleNamespace(agent=None, user=None, **values)


def test_every_setting_is_named_in_a_fixed_order_with_the_overlap_after_the_segment():
    assert settings.NAMES == NAMES


def test_a_new_memory_has_every_setting_at_its_default():
    found = in_force(row())
    assert as_dict(found) == DEFAULTS
    assert list(as_dict(found)) == list(NAMES)
    assert (found.agent, found.user) == (None, None)


def test_a_value_that_is_set_is_in_force():
    found = in_force(row(profile_tokens=900, day_start_hour=6))
    assert found.profile_tokens == 900
    assert found.day_start_hour == 6
    assert found.user_profile_tokens == 4_000


@pytest.mark.parametrize("segment, overlap", [
    (15_000, 1_500), (100, 10), (25, 2), (19, 1), (10, 1), (9, 1), (1, 1)])
def test_an_unset_overlap_is_a_tenth_of_the_segment_rounded_down_and_at_least_one(
        segment, overlap):
    assert in_force(row(segment_tokens=segment)).overlap_tokens == overlap


def test_an_overlap_that_is_set_is_kept_whatever_the_segment():
    found = in_force(row(segment_tokens=100, overlap_tokens=70))
    assert found.overlap_tokens == 70


@pytest.mark.parametrize("name", NAMES)
def test_each_setting_takes_a_whole_number_within_its_range(name):
    low, high = RANGES[name]
    assert checked({name: low}) == {name: low}
    assert checked({name: high}) == {name: high}
    for value in (low - 1, high + 1):
        with pytest.raises(ValueError, match=name):
            checked({name: value})
    for value in (True, 2.0, "12"):
        with pytest.raises(TypeError, match=name):
            checked({name: value})


@pytest.mark.parametrize("name", NAMES)
def test_none_returns_a_setting_to_its_default(name):
    expected = 4 if name == "day_start_hour" else None
    assert checked({name: None}) == {name: expected}


def test_a_change_of_several_settings_is_checked_whole():
    assert checked({"segment_tokens": 200, "overlap_tokens": None}) == {
        "segment_tokens": 200, "overlap_tokens": None}
    assert checked({}) == {}
    with pytest.raises(ValueError, match="rollup_max_tasks"):
        checked({"segment_tokens": 200, "rollup_max_tasks": 0})


def test_an_unknown_setting_is_refused_naming_the_settings():
    with pytest.raises(ValueError) as refused:
        checked({"segment_size": 200})
    assert "segment_size" in str(refused.value)
    assert "overlap_tokens" in str(refused.value)


@pytest.mark.parametrize("changes", [None, [("segment_tokens", 200)],
                                     "segment_tokens"])
def test_changes_that_are_not_a_dict_are_refused(changes):
    with pytest.raises(TypeError):
        checked(changes)


@pytest.mark.parametrize("text, estimate", [
    ("", 0), ("abc", 1), ("abcd", 1), ("abcde", 2), ("é" * 8, 2)])
def test_a_token_is_estimated_as_four_characters_rounded_up(text, estimate):
    assert tokens(text) == estimate
