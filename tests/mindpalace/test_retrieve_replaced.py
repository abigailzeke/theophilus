"""Replaced rows: a replaced episode or event is never given and counted
nowhere; an episode belongs to the live event at the end of its event's
replacements; and a replaced row given to of or before is refused, naming
the row that stands for it now. Each replacement is a correction
consolidated through the door."""

import pytest
from session_fixtures import USER
from retrieval_support import (  # noqa: F401
    CLAY,
    RIGHT,
    TUESDAYS,
    WEDNESDAYS,
    WRONG,
    at,
    correct,
    corrected,
    crowd,
    ids,
    world,
)


def test_a_replaced_row_is_never_given(corrected):
    palace = corrected.palace
    replaced = {f"event:{corrected.tuesdays}", f"episode:{corrected.wrong}"}
    for arguments in [{"entity": USER}, {"date": "2026-12-10"},
                      {"words": "Tuesdays pottery"}, {"of": "entity:2"},
                      {"of": "day:20261210"},
                      {"of": f"event:{corrected.wednesdays}"}]:
        found = set(ids(palace.retrieve(**arguments)))
        assert found and not found & replaced, arguments
    assert f"event:{corrected.wednesdays}" in ids(palace.retrieve(
        entity=USER))
    assert set(ids(palace.retrieve(words="Tuesdays"))) == {
        f"event:{corrected.wednesdays}", f"episode:{corrected.right}"}


def test_a_replaced_row_is_counted_nowhere(corrected):
    # The week's events are the world's three and the replacement, not the
    # event it replaced; its episodes of no event are the world's four.
    [week] = corrected.palace.retrieve(date="2026-12")
    assert week.text.endswith(": no summary yet; 4 events and 4 episodes "
                              "that belong to no event are recorded.")


def test_an_episodes_event_is_its_current_one(corrected):
    # The clay joined the replaced event, and follows it to its
    # replacement; the correction joined the replacement itself.
    assert ids(corrected.palace.retrieve(
        of=f"event:{corrected.wednesdays}")) == [
        f"episode:{corrected.clay}", f"episode:{corrected.right}"]


def test_a_replaced_row_opened_or_given_as_before_names_the_current_one(
        corrected):
    palace = corrected.palace
    tuesdays, wednesdays = corrected.tuesdays, corrected.wednesdays
    for call, reason in [
            (lambda: palace.retrieve(of=f"event:{tuesdays}"),
             f"of is event:{tuesdays}, which has been superseded by "
             f"event:{wednesdays}; open event:{wednesdays} instead"),
            (lambda: palace.retrieve(entity=USER,
                                     before=f"event:{tuesdays}"),
             f"before is event:{tuesdays}, which has been superseded by "
             f"event:{wednesdays} since the earlier call; retrieve again "
             "without before"),
            (lambda: palace.retrieve(date="2026-12-10",
                                     before=f"episode:{corrected.wrong}"),
             f"before is episode:{corrected.wrong}, which has been superseded "
             f"by episode:{corrected.right} since the earlier call; "
             "retrieve again without before"),
            # A replaced episode opens to nothing, as a replaced event
            # does: the correction stands for it, and opens to its own
            # message.
            (lambda: palace.retrieve(of=f"episode:{corrected.wrong}"),
             f"of is episode:{corrected.wrong}, which has been superseded by "
             f"episode:{corrected.right}; open episode:{corrected.right} "
             "instead")]:
        with pytest.raises(ValueError) as raised:
            call()
        assert str(raised.value) == reason


def test_a_row_replaced_twice_names_the_end_of_its_replacements(corrected):
    palace = corrected.palace
    again, thursdays = correct(
        corrected, "Wednesdays, not Tuesdays", "Jonah Price goes to the "
        "pottery course on Thursdays after all.", "Jonah Price's pottery "
        "course is on Thursdays.")
    with pytest.raises(ValueError, match=(
            f"of is event:{corrected.tuesdays}, which has been superseded by "
            f"event:{thursdays}; open event:{thursdays} instead")):
        palace.retrieve(of=f"event:{corrected.tuesdays}")
    with pytest.raises(ValueError, match=(
            f"superseded by episode:{again} since the earlier call")):
        palace.retrieve(entity=USER, before=f"episode:{corrected.wrong}")
    # The clay follows its event along the whole line.
    assert ids(palace.retrieve(of=f"event:{thursdays}")) == [
        f"episode:{corrected.clay}", f"episode:{again}"]


def test_a_more_row_whose_last_row_was_since_replaced_goes_on_after_it(
        world):
    palace = world.palace
    [_, _], [tuesdays] = crowd(palace, [WRONG, CLAY], start=at(10, 20, 45),
                               events=[(TUESDAYS, [WRONG, CLAY])])
    first = palace.retrieve(entity=USER, limit=6)
    assert first[4].id == f"event:{tuesdays}"
    older = ids(palace.retrieve(entity=USER))[5:]
    assert older == [f"event:{world.pottery_event}",
                     f"event:{world.moved_event}"]
    # The replacement is newer than the place where the page stopped, so
    # it is not among the rows after it.
    _, wednesdays = correct(world, "course on Tuesdays", RIGHT, WEDNESDAYS)
    assert ids(palace.retrieve(entity=USER, before=first[-1].id,
                               limit=6)) == older
