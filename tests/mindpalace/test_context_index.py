"""The entity index of a session's context: the parties first, then every
other entity by id, then the relationships by id; and over its limit, the
entities whose latest live episode is oldest left out with their
relationships, an entity no live episode concerns before any, the parties
never, and the index saying so."""

import pytest
from session_fixtures import AGENT, USER
from context_support import (
    Happening,
    Joined,
    New,
    at,
    happened,
    made_round,
    profile,
)

from mindpalace.logic.settings import tokens

NOW = at(10, 23, 30)

INDEX_HEADING = (
    "# The entity index: every person, place and thing the memory knows, "
    "with its ID in square brackets, then the relationships between them, "
    "one line each")
LEFT_OUT = ("Entities whose latest episode is oldest, and their "
            "relationships, are left out here for length; retrieve them by "
            "name.")

TREE = "A tree by the north gate of the walled garden in Fenwick."
WALKER = "A walker in the walled garden."

# The profiles of the trees' relationships with Jonah Price.
NEIGHBOURS = {f"{USER} & {name}": profile(
    [f"Jonah Price knows {name}."], "Neighbours.", relationship=True)
    for name in ("Alder", "Birch", "Elm")}


def index(palace, session):
    return palace.build_context(session, NOW)[3].text


@pytest.fixture
def ready(palace):
    palace.set_parties(AGENT, USER)
    return palace


def test_the_index_lists_the_parties_then_the_rest_by_id(palace, key):
    # Two entities the host made before the parties were named.
    made_round(palace, key, [New("Fenwick", "A town."),
                             New("Marta Kovač", "", ("Marta",))])
    palace.set_parties(AGENT, USER)
    made_round(palace, key, pairs=[(1, 4)])
    assert index(palace, "s-1") == (
        f"{INDEX_HEADING}\n\nEntities:\n[3] Quill, the agent\n[4] Jonah "
        "Price, the user\n[1] Fenwick — A town.\n[2] Marta Kovač (also: "
        "Marta)\n\nRelationships:\nQuill [3] and Jonah Price [4]\nFenwick "
        "[1] and Jonah Price [4]")


def test_an_empty_index_is_given_whole_over_its_limit(palace):
    palace.set_settings({"entity_index_tokens": 1})
    assert index(palace, "s-1") == (
        f"{INDEX_HEADING}\n\n(The memory knows no entity yet.)")


def trees(palace):
    """Five trees, made in the order Alder, Birch, Cedar, Damson and Elm,
    whose latest live episodes come in another: Cedar on Thursday, Alder
    on Wednesday, Damson on Sunday and Birch on Friday, each a day of
    December; Elm, whose only episode a later correction replaced, has
    none. Jonah Price has a relationship with Alder, Birch and Elm, and an
    index line of his own once the corrections rewrite his profile."""
    came_to_know = "Jonah Price came to know Alder, Birch and Elm."
    happened(palace, "s-trees", [
        Happening(at(3), "Jonah Price saw Elm.", entities=(USER, "Elm")),
        Happening(at(4), "Jonah Price saw Birch.",
                  entities=(USER, "Birch")),
        Happening(at(6), "Jonah Price saw Damson.",
                  entities=(USER, "Damson")),
        Happening(at(8), "Jonah Price saw Cedar.",
                  entities=(USER, "Cedar")),
        Happening(at(9), "Jonah Price saw Alder.",
                  entities=(USER, "Alder")),
        Happening(at(10, 9), "Jonah Price saw Birch again.",
                  entities=("Birch",)),
    ], events=[Joined(came_to_know,
                      ("Jonah Price saw Alder.", "Jonah Price saw Birch.",
                       "Jonah Price saw Elm."),
                      entities=(), pairs=((USER, "Alder"), (USER, "Birch"),
                                          (USER, "Elm")))],
        profiles=NEIGHBOURS,
        new=[New(name, TREE) for name in ("Alder", "Birch", "Cedar",
                                           "Damson", "Elm")])
    # A replaced episode is no one's latest. The second correction
    # replaces an episode of the event, which a new event replaces.
    happened(palace, "s-corrections", [
        Happening(at(10, 10), "Jonah Price saw Cedar, not Birch.",
                  kind="correction", entities=("Cedar",)),
        Happening(at(10, 11), "Jonah Price saw no Elm after all.",
                  kind="correction", entities=(USER,)),
    ], events=[Joined("Jonah Price came to know Alder and Birch.",
                      ("Jonah Price saw no Elm after all.",), entities=(),
                      pairs=((USER, "Alder"), (USER, "Birch")),
                      replaces=came_to_know)],
        profiles=NEIGHBOURS | {
            USER: profile(["Jonah Price walks in the walled garden."],
                          WALKER),
            "Birch": profile(["Birch is a tree."], TREE),
            "Elm": profile(["Elm is a tree."], TREE)},
        replacing={
            "Jonah Price saw Cedar, not Birch.": "Jonah Price saw Birch "
                                                 "again.",
            "Jonah Price saw no Elm after all.": "Jonah Price saw Elm."})


def test_over_its_limit_the_index_leaves_out_the_oldest_latest_episodes(
        ready):
    trees(ready)
    whole = index(ready, "s-0")
    assert whole == (
        f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n[2] Jonah "
        f"Price, the user — {WALKER}\n[3] Alder — {TREE}\n[4] Birch — "
        f"{TREE}\n[5] "
        f"Cedar — {TREE}\n[6] Damson — {TREE}\n[7] Elm — {TREE}\n\n"
        "Relationships:\nQuill [1] and Jonah Price [2]\nJonah Price [2] and "
        "Alder [3] — Neighbours.\nJonah Price [2] and Birch [4] — "
        "Neighbours.\nJonah Price [2] and Elm [7] — Neighbours.")
    # Room for the parties and three more: Cedar, Alder and Damson, by
    # their latest episodes, and Alder's relationship, which comes with it;
    # Birch, and Elm, which no live episode concerns, are left out with
    # theirs.
    kept = (f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n[2] Jonah "
            f"Price, the user — {WALKER}\n[3] Alder — {TREE}\n[5] Cedar — "
            f"{TREE}\n[6] Damson — {TREE}\n\nRelationships:\nQuill [1] and "
            f"Jonah Price [2]\nJonah Price [2] and Alder [3] — Neighbours."
            f"\n\n{LEFT_OUT}")
    ready.set_settings({"entity_index_tokens": tokens(kept)})
    assert index(ready, "s-1") == kept
    # Room for one more: Cedar, the newest.
    one_more = (f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n[2] "
                f"Jonah Price, the user — {WALKER}\n[5] Cedar — {TREE}\n\n"
                f"Relationships:\nQuill [1] and Jonah Price [2]\n\n"
                f"{LEFT_OUT}")
    ready.set_settings({"entity_index_tokens": tokens(one_more)})
    assert index(ready, "s-2") == one_more


def test_a_limit_too_small_for_any_other_entity_keeps_the_parties(ready):
    trees(ready)
    ready.set_settings({"entity_index_tokens": 1})
    assert index(ready, "s-1") == (
        f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n"
        f"[2] Jonah Price, the user — {WALKER}\n\n{LEFT_OUT}")


def test_over_its_limit_the_index_follows_an_episode_alone(ready):
    # Over its limit, the index holds the entities most lately in the
    # record: an episode of no event about an entity left out brings it
    # in, though no profile, name or index line has changed.
    line = " ".join(["A tall tree in the walled garden."] * 5)
    happened(ready, "s-0", [
        Happening(at(8), "Jonah Price planted a yew.",
                  entities=(USER, "Yew")),
        Happening(at(9), "Jonah Price planted an ash.",
                  entities=(USER, "Ash"))],
        new=[New("Ash", line), New("Yew", line)])
    ash = (f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n[2] Jonah "
           f"Price, the user\n[3] Ash — {line}\n\nRelationships:\nQuill [1] "
           f"and Jonah Price [2]\n\n{LEFT_OUT}")
    ready.set_settings({"entity_index_tokens": tokens(ash)})
    assert index(ready, "s-1") == ash
    happened(ready, "s-2", [Happening(at(10, 9), "Jonah Price saw the yew.",
                                      entities=("Yew",))])
    assert index(ready, "s-3") == ash.replace("[3] Ash", "[4] Yew")
    # A session that began before the episode keeps what it was given.
    assert index(ready, "s-1") == ash


def test_of_two_entities_last_seen_together_the_later_made_is_kept(ready):
    happened(ready, "s-0", [
        Happening(at(8), "Jonah Price planted a yew.",
                  entities=(USER, "Yew")),
        Happening(at(9), "Jonah Price planted an ash and a rowan.",
                  entities=(USER, "Ash", "Rowan")),
    ], new=[New(name, TREE) for name in ("Ash", "Rowan", "Yew")])
    kept = (f"{INDEX_HEADING}\n\nEntities:\n[1] Quill, the agent\n[2] Jonah "
            f"Price, the user\n[4] Rowan — {TREE}\n\nRelationships:\nQuill "
            f"[1] and Jonah Price [2]\n\n{LEFT_OUT}")
    assert tokens(index(ready, "s-0")) > tokens(kept)
    ready.set_settings({"entity_index_tokens": tokens(kept)})
    assert index(ready, "s-1") == kept
