"""What GET /api/memory says, and so what the top of the conversation
says, when the latest memory update failed.

The conversation then shows "The memory update of ... failed." with Retry,
while the top, from this read, says "Memory updated 6 h ago", counted from
the failed update's own time. The two contradict each other on one
screen. The read must not give a failed update as the time the memory was
last updated."""

from datetime import timedelta

from test_api_server_memory_line import AT_FOUR, SAID_AT_FOUR, line, served
from test_api_server_earlier import Conversation
from test_failed_consolidations import NOTHING_FOUND, fails_for_good
from fakes import FakeMemory
from theophilus.ports.memory import Parties

AT_TEN = "2026-12-13T10:00:00+08:00"


def test_a_failed_update_is_not_given_as_the_last_update():
    memory = FakeMemory()
    memory.clock = lambda: AT_FOUR
    world = served(memory)
    try:
        memory.set_parties(Parties("Rowan", "Ines"))
        made = Conversation(memory).first_words()
        # The first words' session, wrapped up at four, is taken into the
        # memory whole.
        memory.complete_task(memory.next_task().id, NOTHING_FOUND)
        assert memory.consolidation_state("s-0") == "done"
        assert line(world)["updated_at"] == SAID_AT_FOUR
        # The next session, wrapped up at ten, fails for good.
        memory.clock = lambda: AT_FOUR + timedelta(hours=6)
        made.session("s-1", 3)
        fails_for_good(memory, memory.next_task())
        assert memory.consolidation_state("s-1") == "failed"
        said = line(world)
        assert said["updated_at"] != AT_TEN, (
            "the top says the memory was updated at the time of an update "
            "that failed")
    finally:
        world.server.stop()
