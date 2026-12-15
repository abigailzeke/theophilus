"""Carried. settings and set_settings: every setting with its default, and
each change checked and written."""

import pytest

from mindpalace import MindPalace

DEFAULTS = {
    "day_start_hour": 4,
    "segment_tokens": 15_000,
    "overlap_tokens": 1_500,
    "agent_profile_tokens": 4_000,
    "user_profile_tokens": 4_000,
    "parties_profile_tokens": 6_000,
    "profile_tokens": 2_000,
    "entity_index_tokens": 2_000,
    "day_summaries_tokens": 1_500,
    "yesterday_and_today_tokens": 6_000,
    "recent_messages_tokens": 5_000,
    "rollup_max_tasks": 30,
}


def test_a_new_palace_has_every_setting_at_its_default(palace):
    assert palace.settings() == DEFAULTS
    assert list(palace.settings()) == list(DEFAULTS)


def test_a_change_is_kept_and_read_back(directory, key):
    changes = {"segment_tokens": 500, "recent_messages_tokens": 80,
               "day_start_hour": 0, "profile_tokens": 1_000_000,
               "rollup_max_tasks": 1_000}
    # The overlap, left unset, follows the segment: a tenth of it.
    expected = DEFAULTS | changes | {"overlap_tokens": 50}
    with MindPalace(directory, key) as palace:
        assert palace.set_settings(changes) is None
        assert palace.settings() == expected
    with MindPalace(directory, key) as palace:
        assert palace.settings() == expected


@pytest.mark.parametrize("changes", [[("segment_tokens", 500)], None,
                                     "segment_tokens=500"])
def test_changes_that_are_not_a_dict_are_refused(palace, changes):
    with pytest.raises(TypeError, match="a dict"):
        palace.set_settings(changes)
