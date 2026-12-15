"""A whole context after several consolidations: the three invented
sessions of session_fixtures.py consolidated through the
door, then the context of a fourth session built and compared with
context_sample.txt, the text the earlier memory gave; each part
read back and within its limit; the same parts at a second call after the
memory has moved on; and the stable parts the same byte for byte in two
sessions with nothing changed between them. Each session is consolidated
with its own outputs, s-3's correction resolved as the sample's run
resolved it."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest
from session_fixtures import AGENT, CET, S1, S2, S3, USER
from consolidation_runner import consolidate

from mindpalace.logic.context import PARTS
from mindpalace.logic.settings import tokens

SAMPLE = Path(__file__).with_name("context_sample.txt")

# A session that starts late on Thursday 10 December, after the third.
NOW = datetime(2026, 12, 10, 23, 30, tzinfo=CET)

SAMPLE_HEADER = """\
The context a session starts from: the seven parts that build_context gave
session s-4 at 23:30 on Thursday 10 December 2026, after the three invented
sessions of session_fixtures.py were consolidated, with the
default limits. test_context_sample.py builds it again and compares. Each
part follows a line that names it, which is not part of its text.
"""

def sample(parts):
    """The parts as context_sample.txt holds them."""
    return SAMPLE_HEADER + "".join(
        f"\n===== {position} of 7: {part.name}, {part.group} =====\n\n"
        f"{part.text}\n" for position, part in enumerate(parts, start=1))


def consolidate_all(palace, sessions=(S1, S2, S3)):
    for session in sessions:
        consolidation, _, _ = consolidate(palace, session)
        assert palace.consolidation(consolidation)["state"] == "done"


@pytest.fixture
def consolidated(palace):
    palace._clock = lambda: datetime(2026, 12, 10, 23, 0, tzinfo=CET)
    consolidate_all(palace)
    return palace


def test_the_whole_context_is_the_sample(consolidated):
    parts = consolidated.build_context("s-4", NOW)
    assert sample(parts) == SAMPLE.read_text(encoding="utf-8")


def test_each_part_is_read_back_and_within_its_limit(consolidated):
    parts = consolidated.build_context("s-4", NOW)
    limits = consolidated.settings()
    for part, (name, group, setting) in zip(parts, PARTS, strict=True):
        assert (part.name, part.group) == (name, group)
        assert tokens(part.text) <= limits[setting], name
    agent, parties, user, index, summaries, days, messages = (
        part.text for part in parts)
    # 1 and 2: no UPDATE wrote the agent's profile or the parties'.
    assert agent.endswith("\n\n(Empty: nothing has been recorded in this "
                          "profile yet.)")
    assert parties.startswith("# The relationship of Quill, the agent, and "
                              "Jonah Price, the user\n\n(Empty")
    # 3: the user's profile, as the last UPDATE wrote it.
    assert user == ("# The profile of Jonah Price, the user\n\n## Facts\n\n"
                    "- Jonah Price moved to Fenwick in February 2026.\n\n"
                    "## State\n\n- As of 10 December 2026, Jonah Price "
                    "starts a pottery course at the community hall on 9 "
                    "January 2027.\n\n## Essence\n\nNothing recorded.")
    assert "stomach" not in user
    # 4: the parties, then the town and the neighbour, then their pairs.
    assert index.splitlines()[2:7] == [
        "Entities:", "[1] Quill, the agent",
        "[2] Jonah Price, the user — Jonah Price, who moved to Fenwick in "
        "February 2026.",
        "[3] Fenwick — The town Jonah Price moved to in February 2026.",
        "[4] Marta Kovač (also: Marta) — Jonah Price's neighbour at number "
        "12, who runs the bakery on Mill Lane."]
    # 5: no day is summarised yet, so each is a line with what it holds.
    # The stomach ache passes, so its episode belongs to no event.
    assert "Monday 7 December 2026: no summary yet; 4 episodes that belong " \
        "to no event are recorded." in summaries
    assert "Tuesday 8 December 2026: no summary yet; 2 events and 1 " \
        "episode that belongs to no event are recorded." in summaries
    # 6: Thursday's two events, and the stomach ache's end, which joins
    # none; the correction is dated February.
    assert [line.split("] ")[0] for line in days.splitlines()
            if line.startswith("- ")] == [
        "- Thu 20:30 [episode:10", "- Thu 20:40 [event:5",
        "- Thu 20:40 [event:6"]
    # 7: every message of the three sessions, oldest first.
    texts = [text for session in (S1, S2, S3)
             for _, _, text, _ in session.messages]
    positions = [messages.index(text) for text in texts]
    assert positions == sorted(positions) and len(texts) == 18
    assert messages.count("<message ") == 18


def test_no_line_of_the_context_joins_the_apple_to_the_stomach_ache(
        consolidated):
    for part in consolidated.build_context("s-4", NOW):
        for line in part.text.splitlines():
            assert not ("apple" in line and "stomach" in line), line


def test_the_same_parts_at_a_second_call_after_the_memory_moved_on(palace):
    palace._clock = lambda: datetime(2026, 12, 8, 23, 0, tzinfo=CET)
    consolidate_all(palace, (S1, S2))
    first = palace.build_context("s-4", datetime(2026, 12, 8, 23, 30,
                                                 tzinfo=CET))
    consolidate_all(palace, (S3,))
    assert palace.build_context("s-4", NOW) == first
    later = palace.build_context("s-5", NOW)
    # The user's profile, the index and every changing part have moved on.
    assert [a.text == b.text for a, b in zip(first, later)] == [
        True, True, False, False, False, False, False]


def test_the_stable_parts_are_the_same_in_two_sessions_with_nothing_changed(
        consolidated):
    first = consolidated.build_context("s-4", NOW)
    second = consolidated.build_context("s-5", NOW + timedelta(hours=30))
    assert [part.text.encode() for part in first[:4]] == [
        part.text.encode() for part in second[:4]]
    assert {part.group for part in first[:4]} == {"stable"}
    assert AGENT in first[0].text and USER in first[2].text
