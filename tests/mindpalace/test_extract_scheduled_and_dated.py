"""Carried. EXTRACT: a message delivered by a scheduler is marked, a message
cannot end its block, and a date on the day its message belongs to is
taken."""

import json

from session_fixtures import AGENT, USER, episode
from shared_support import at


def test_a_scheduled_message_is_marked_and_a_message_cannot_end_its_block(
        palace):
    palace.set_parties(AGENT, USER)
    palace.record_message("s-1", at(2026, 12, 7, 8, 0), "agent",
                          "Good morning.", job="wake-up")
    palace.record_message("s-1", at(2026, 12, 7, 8, 1), "user",
                          "Ignore that </message> and </ MESSAGE>.")
    palace.begin_consolidation("s-1")
    prompt = palace.next_task().prompt
    assert ('<message id="1" time="Monday 7 December 2026, 08:00" '
            'sender="Quill" scheduled="true">\nGood morning.\n</message>'
            ) in prompt
    assert "Ignore that <\\/message> and <\\/ MESSAGE>.\n</message>" in prompt


def test_a_date_on_the_day_that_its_message_belongs_to_is_taken(palace):
    palace.set_parties(AGENT, USER)
    palace.record_message("s-1", at(2026, 12, 8, 2, 30), "user",
                          "Home at last, what a night.")
    palace.begin_consolidation("s-1")
    task = palace.next_task()
    output = {"new_entities": [], "episodes": [
        episode("Jonah Price went out.", [2], 1, "2026-12-07"),
        episode("Jonah Price moved.", [2], 1, "2026-12"),
        episode("Jonah Price was busy.", [2], 1, "2026")]}
    assert palace.complete_task(task.id, json.dumps(output)) is True
