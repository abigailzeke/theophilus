"""Carried. A request for rollups queues at most rollup_max_tasks tasks, a
setting, 30 by default."""


def test_the_cap_is_a_setting_thirty_by_default(palace):
    assert palace.settings()["rollup_max_tasks"] == 30
    palace.set_settings({"rollup_max_tasks": 2})
    assert palace.settings()["rollup_max_tasks"] == 2
