"""The agent's own profile, through the door: agent_profile gives it as it
is kept, whole and unchanged, and None while there is none, before the
parties are named, however often the memory was updated with nothing of the
agent, and after an update leaves nothing in it standing; never the user's
profile, nor the one of the agent and the user together; and a read that
writes nothing."""

import pytest
from session_fixtures import AGENT, S1, USER
from consolidation_runner import consolidate
from context_support import Happening, Joined, at, happened, profile
from shared_support import files

from mindpalace import ClosedError

KEEPS = "Quill keeps Jonah Price's diary."
WRITES = "Quill writes in short lines."
DRIVES = "Jonah Price drives for the depot."
PLAN = "Quill and Jonah Price plan each week."

# The profile as it is kept, its two empty parts said to be so.
KEPT = (f"## Facts\n\n- {KEEPS}\n- {WRITES}\n\n"
        "## State\n\nNothing recorded.\n\n"
        "## Essence\n\nNothing recorded.")


@pytest.fixture
def ready(palace):
    palace.set_parties(AGENT, USER)
    return palace


def described(palace):
    """A session that changes all three profiles, each to its own."""
    said = "Jonah Price planned the week with Quill, who keeps his diary."
    happened(palace, "s-1", [Happening(at(9, 20), said,
                                       entities=(AGENT, USER))],
             events=[Joined(said, (said,), entities=(AGENT, USER),
                            pairs=((AGENT, USER),))],
             profiles={AGENT: profile([KEEPS, WRITES], "An assistant."),
                       USER: profile([DRIVES], "A driver."),
                       f"{AGENT} & {USER}": profile(
                           [PLAN], "Assistant and user.",
                           relationship=True)})


def test_there_is_none_before_the_parties_are_named(palace):
    assert palace.agent_profile() is None


def test_there_is_none_until_an_update_writes_it(ready):
    assert ready.agent_profile() is None
    # A session wrapped up and taken in whole, of which nothing is about
    # the agent.
    consolidate(ready, S1)
    assert ready.agent_profile() is None


def test_it_is_given_as_it_is_kept(ready):
    described(ready)
    assert ready.agent_profile() == KEPT
    assert ready._query("SELECT profile FROM entities WHERE name = ?",
                        (AGENT,)) == [(KEPT,)]


def test_it_holds_neither_the_users_profile_nor_the_pairs(ready):
    described(ready)
    given = ready.agent_profile()
    assert DRIVES not in given and PLAN not in given


def test_it_is_the_agents_after_the_parties_exchange_their_names(ready):
    described(ready)
    ready.set_parties(USER, AGENT)
    assert ready.agent_profile() == KEPT


def test_there_is_none_once_nothing_in_it_stands(ready):
    described(ready)
    first = "Jonah Price planned the week with Quill, who keeps his diary."
    corrected = "Jonah Price keeps his own diary."
    happened(ready, "s-2", [Happening(at(10, 20), corrected,
                                      kind="correction",
                                      entities=(USER,))],
             events=[Joined(corrected, (corrected,), replaces=first)],
             profiles={AGENT: profile([], "An assistant.")},
             replacing={corrected: first})
    assert ready._query("SELECT profile FROM entities WHERE name = ?",
                        (AGENT,)) == [("",)]
    assert ready.agent_profile() is None


def test_the_read_writes_nothing(ready, directory):
    described(ready)
    before = files(directory)
    ready.agent_profile()
    assert files(directory) == before


def test_once_closed_it_is_refused(palace):
    palace.close()
    with pytest.raises(ClosedError):
        palace.agent_profile()
