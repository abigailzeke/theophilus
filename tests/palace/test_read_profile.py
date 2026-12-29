"""read_profile: what is known of a person or of two together, as it is and
as each version had it, whoever is asked for by whichever name; and the pairs
that a person is in, in pages that never pass a result's limit."""

from dataclasses import replace

import jsonschema
import pytest

from palace.core import limits
from palace.core.cursors import cursor_of
from palace.core.failures import Failure
from palace.core.json_text import size as size_written
from palace.core.profiles import room_of_a_profile
from palace.inbound.tools import TOOLS
from palace.ports.db import Profile, RelationshipProfile, Source
from support import MAKING, person, record, said, size_of, told
from test_what_a_run_asks import _plan

[TOOL] = [tool for tool in TOOLS if tool.name == "read_profile"]


@pytest.fixture
def known(memory, database):
    """A memory whose parties are Ines and Leo, entities 1 and 2, with Mara
    and Joan beside them, who are relationship 2, and Joan and Ines, who are
    relationship 3."""
    record(memory, "1", "2")
    record(memory, "3", sender="agent", name="Leo")
    person(database, "Mara Ro", "the vet", "Mimi", line="The vet.")
    person(database, "Joan", line="A baker.")
    with database.writing() as unit:
        for one, other, line in ((4, 3, "Sisters."), (4, 1, "Neighbours.")):
            unit.add_relationship(one, other, RelationshipProfile(line),
                                  MAKING)
    return memory


def _refused(memory, *names, **given):
    with pytest.raises(Failure) as failure:
        memory.read_profile(list(names), **given)
    return failure.value.kind, failure.value.message


def _next(database, whose, **changed):
    """The next version of a profile, by whose it is, from the one before."""
    with database.writing() as unit:
        held = unit.entity(*whose) if len(whose) == 1 else unit.pair_of(
            *whose)
        (unit.add_profile if len(whose) == 1 else
         unit.add_relationship_profile)(
            held.number, held.version + 1, replace(held.profile, **changed),
            replace(MAKING, source=held.version))


def _rename(database, number, name, *others):
    with database.writing() as unit:
        unit.rename(number, name, others)


def _pages(memory, *names, **given):
    """Every page, each held to the limit and to its schema. The first alone
    has the profile."""
    pages = [memory.read_profile(list(names), **given)]
    while cursor := pages[-1]["relationships"]["next"]:
        assert len(pages) < 50
        pages.append(memory.read_profile(list(names), cursor=cursor, **given))
        assert pages[-1]["relationships"]["rows"]
    for page in pages:
        assert size_of(page) <= limits.RESULT
        jsonschema.validate(page, TOOL.result)
        assert (page["profile"] is None) == (page is not pages[0])
    return pages


def _pairs(pages):
    return [row["id"] for page in pages
            for row in page["relationships"]["rows"]]


PARTS = {"facts": "One.\n\nTwo.", "state": "Now.", "essence": "Ever."}

MARA = {"id": "entity:3", "version": 1, "name": "Mara Ro",
        "other_names": ["the vet", "Mimi"], "line": "The vet.", "facts": "",
        "state": "", "essence": "", "for_each_other": None, "stale": False}


# Who is asked for.

@pytest.mark.parametrize("name", [
    "Mara Ro", "MARA  ro", "the vet", "The Vet", "mimi", "entity:3"])
def test_a_person_is_asked_for_by_a_name_they_have_or_had_or_by_their_id(
        known, agent, name):
    """And is given with those they know, by the other of each two."""
    held = agent.call("read_profile", names=[name]).held
    assert held == {"profile": MARA, "relationships": {"rows": [{
        "id": "relationship:2", "with": {"id": "entity:4", "name": "Joan"},
        "line": "Sisters.", "stale": False}], "next": None}}
    jsonschema.validate(held, TOOL.result)


@pytest.mark.parametrize("names", [
    ["Mara Ro", "Joan"], ["joan", "Mimi"], ["entity:4", "the vet"],
    ["relationship:2"]])
def test_two_are_asked_for_by_both_their_names_or_by_their_own_id(
        known, database, agent, names):
    """Whichever comes first. Their name is that of both, as it is now."""
    _next(database, (3, 4), **PARTS, for_each_other="Bread and a bed.")
    assert agent.call("read_profile", names=names).held == {
        "profile": {
            "id": "relationship:2", "version": 2, "name": "Mara Ro and Joan",
            "other_names": [], "line": "Sisters.", **PARTS,
            "for_each_other": "Bread and a bed.", "stale": False},
        "relationships": {"rows": [], "next": None}}
    _rename(database, 4, "Joan Ro", "Joan")
    assert known.read_profile(names)["profile"]["name"] == \
        "Mara Ro and Joan Ro"
    assert known.read_profile(names, version=1)["profile"]["name"] == \
        "Mara Ro and Joan Ro"


def test_a_party_is_asked_for_by_the_name_of_its_newest_message(known):
    known.record_message(**said("k", "a", name="Zoe"))
    for name in ("Zoe", "Ines"):
        row = known.read_profile([name])["profile"]
        assert (row["id"], row["name"], row["other_names"], row["line"]) == (
            "entity:1", "Zoe", ["Ines"], "The user.")
    assert known.read_profile(["Leo", "Ines"])["profile"]["name"] == \
        "Zoe and Leo"


@pytest.mark.parametrize("names, kind, words", [
    (["Zelda"], "unknown_name", "names[0] is a name that no person here has"),
    (["Joan", "Marta"], "unknown_name",
     "names[1] is a name that no person here has. The nearest are: Mara Ro"),
    (["Zelda"], "unknown_name", "Only a person has a profile"),
    (["entity:9"], "unknown_record", "names[0] is the ID of a person, and"),
    (["event:1"], "unknown_name", "names[0] is a name that no person"),
    (["relationship:9"], "unknown_record", "names[0] is the ID of a relat"),
    (["relationship:2", "Joan"], "invalid_argument", "is given alone"),
    (["Joan", "relationship:2"], "invalid_argument", "is given alone"),
    (["Joan", "joan"], "invalid_argument", "the same person twice"),
    (["the vet", "entity:3"], "invalid_argument", "the same person twice"),
    (["Mara Ro", "Ines"], "unknown_record",
     "entity:3 and entity:1 have no profile together")])
def test_whoever_nobody_is_or_who_have_nothing_together_is_refused(
        known, names, kind, words):
    """In words by which the next call may be right."""
    met, message = _refused(known, *names)
    assert met == kind and words in message and message.endswith(".")


def test_two_who_have_nothing_together_are_named_by_the_profile_of_each(
        known):
    _, message = _refused(known, "Mara Ro", "Ines")
    assert "ask for entity:3, or for entity:1." in message
    for id, name in (("entity:3", "Mara Ro"), ("entity:1", "Ines")):
        assert known.read_profile([id])["profile"]["name"] == name


def test_a_name_that_several_have_is_refused_with_the_line_of_each(
        known, database):
    """As one's own name, and where nobody has it as that among those they
    had. Each is then asked for by the ID."""
    person(database, "INES", line="A sailor from the harbour")
    person(database, "Tomas", "Mimi", line="The user's uncle.")
    for names, told_of in (
            (["Ines"], 'names[0] is a name that 2 people here have: entity:1 '
                       '("The user."), entity:5 ("A sailor from the '
                       'harbour"). Give the ID'),
            (["Joan", "mimi"], 'names[1] is a name that 2 people here have: '
                               'entity:3 ("The vet."), entity:6 ("The '
                               'user\'s uncle."). Give the ID')):
        kind, message = _refused(known, *names)
        assert kind == "invalid_argument" and message.startswith(told_of)
    assert known.read_profile(["entity:5"])["profile"]["name"] == "INES"
    # Who has a name is asked for by it, though another once had it.
    person(database, "Mimi")
    assert known.read_profile(["Mimi"])["profile"]["id"] == "entity:7"


# Its versions, and whether it is out of date.

def test_an_earlier_version_is_as_it_was_under_the_name_of_today(known,
                                                                 database):
    _next(database, (3,), **PARTS)
    _next(database, (3,), line="A vet at sea.", facts="One.")
    _rename(database, 3, "Mara Lund", "Mara Ro")
    first = {**MARA, "name": "Mara Lund", "other_names": ["Mara Ro"]}
    second = {**first, "version": 2, **PARTS}
    assert known.read_profile(["entity:3"], version=1)["profile"] == first
    held = known.read_profile(["Mara Ro"], version=2)
    assert held["profile"] == second and _pairs([held]) == ["relationship:2"]
    assert known.read_profile(["Mara Lund"])["profile"] == {
        **second, "version": 3, "line": "A vet at sea.", "facts": "One."}
    assert known.read_profile(["Mara Lund"], version=3) == \
        known.read_profile(["Mara Lund"])
    for names, version, last in ((["entity:3"], 4, 3), (["entity:3"], 0, 3),
                                 (["Joan", "entity:3"], 2, 1),
                                 (["relationship:2"], 10 ** 30, 1)):
        kind, message = _refused(known, *names, version=version)
        assert kind == "invalid_argument" and \
            f"the last is {last}." in message


def test_the_agent_is_told_that_an_earlier_version_has_the_name_of_today():
    assert "as it was in it, under the name of today." in TOOL.arguments[
        "properties"]["version"]["description"]


def test_a_marked_profile_says_that_it_is_stale(known, database):
    """The version that was marked, of whomever it is, and among the pairs of
    either of two."""
    told(database, about=(3,))
    with database.writing() as unit:
        for whose in ((3,), (3, 4)):
            unit.mark(whose, Source(episode=1), 1)

    def stale(*names, **given):
        return known.read_profile(list(names), **given)["profile"]["stale"]

    assert stale("Mara Ro") and stale("Mara Ro", "Joan")
    assert not stale("Joan") and not stale("Joan", "Ines")
    assert [(row["id"], row["with"]["name"], row["stale"]) for row in
            known.read_profile(["Joan"])["relationships"]["rows"]] == [
        ("relationship:3", "Ines", False),
        ("relationship:2", "Mara Ro", True)]
    _next(database, (3,)), _next(database, (3, 4))
    assert not stale("Mara Ro") and stale("Mara Ro", version=1)
    assert not stale("relationship:2") and stale("relationship:2", version=1)
    assert not any(row["stale"] for row in known.read_profile(
        ["Joan"])["relationships"]["rows"])


# The pairs somebody is in.

@pytest.fixture
def many(known, database):
    """Ines knows seventy people beside Joan and Leo, of whom the first is
    named with her last. The last two of them are named with her by nobody,
    and the third and the fourth from the end by one episode. Returns their
    IDs, as the pairs are to be given."""
    record(known, *map(str, range(4, 70)))
    ids = []
    with database.writing() as unit:
        for place in range(70):
            other = unit.add_entity(None, f"P{place}", (), Profile("One."),
                                    MAKING)
            ids.append((unit.add_relationship(1, other, RelationshipProfile(
                f"Friend {place}."), MAKING), other))
    for place, (_, other) in enumerate(ids[:67]):
        told(database, messages=(69 - place,), about=(other,), names=(1,))
        # What names one of the two alone does not count.
        told(database, messages=(69,), about=(other,))
        told(database, messages=(69,), about=(1,))
    told(database, messages=(3,), about=(1, ids[66][1], ids[67][1]))
    order = [*ids[:67]]
    order.insert(66, ids[67])
    return [f"relationship:{number}" for number, _ in (
        *order, *reversed(ids[68:]), (3, 4), (1, 2))]


def test_the_pairs_of_somebody_come_as_they_were_last_spoken_of(known, many):
    """The one first that both are named in by the last episode of the log.
    Of two of whom one episode is the last the newest comes first, and so does
    it of those that none names."""
    pages = _pages(known, "Ines")
    assert [len(page["relationships"]["rows"]) for page in pages] == [
        30, 30, 12]
    assert _pairs(pages) == many
    [last] = pages[2]["relationships"]["rows"][-1:]
    assert last == {"id": "relationship:1", "line": "The user and the agent.",
                    "with": {"id": "entity:2", "name": "Leo"},
                    "stale": False}


def test_what_is_kept_after_the_first_page_moves_nothing(known, many,
                                                         database):
    """Neither a pair that is new nor one that is spoken of again. The lines
    are those of now."""
    first = known.read_profile(["Ines"])
    told(database, messages=(69,), about=(1, 74))
    told(database, messages=(69,), about=(1, 3))
    with database.writing() as unit:
        unit.add_relationship(1, 3, RelationshipProfile("A new pair."),
                              MAKING)
    _next(database, (1, 2), line="Friends by now.")
    second = known.read_profile(
        ["Ines"], cursor=first["relationships"]["next"])
    third = known.read_profile(
        ["Ines"], cursor=second["relationships"]["next"])
    assert _pairs([first, second, third]) == many
    assert third["relationships"]["rows"][-1]["line"] == "Friends by now."
    assert _pairs([known.read_profile(["Ines"])])[:2] == [
        "relationship:74", "relationship:73"]


def test_a_cursor_goes_on_with_its_own_person_and_version_alone(known, many):
    cursor = known.read_profile(["Ines"])["relationships"]["next"]
    of_the_first = known.read_profile(["Ines"], version=1)[
        "relationships"]["next"]
    assert len(known.read_profile(["Ines"], cursor=cursor)["relationships"][
        "rows"]) == 30
    listed = cursor_of(["read_profile", ["Ines"], None], {"episode": (9, 0)})
    for names, given in ((["Leo"], {"cursor": cursor}),
                         (["entity:1"], {"cursor": cursor}),
                         (["Ines"], {"cursor": cursor, "version": 1}),
                         (["Ines"], {"cursor": of_the_first}),
                         (["Ines"], {"cursor": listed}),
                         (["Ines"], {"cursor": "abc"}),
                         (["Ines", "Joan"], {"cursor": cursor})):
        kind, message = _refused(known, *names, **given)
        assert kind == "invalid_argument" and "cursor" in message


def test_the_pairs_of_somebody_are_found_by_what_names_them(known, database):
    """Of a relationship the last episode is looked for from the end of what
    names the second of the two, and no other relationship is looked at."""
    told(database, about=(1, 4))
    given, steps = _plan(database, lambda unit: unit.pairs_of(
        1, newest=9, newest_episode=9, skip=0, most=9))
    assert [pair.number for pair in given] == [3, 1]
    for each in (
            "relationships USING COVERING INDEX "
            "sqlite_autoindex_relationships_1 (first=?)",
            "relationships USING COVERING INDEX relationships_by_the_second "
            "(second=?)",
            "one USING COVERING INDEX episode_entities_in_the_log (entity=?)",
            "SEARCH other EXISTS USING PRIMARY KEY (episode=? AND "
            "entity=?)"):
        assert any(each in step for step in steps), (each, steps)
    assert [step for step in steps if step.startswith("SCAN")] == []


# The room of a result.

def _full(room, **more):
    """The parts of a profile of quotation marks, which JSON writes as two
    characters each, that fill so much room with its line."""
    text = '"' * ((room - more.get("line", 0)) // 2)
    third = len(text) // 3
    return {"facts": text[:third], "state": text[third:2 * third],
            "essence": text[2 * third:]}


def _named_as_long_as_may_be(memory, database):
    """Both parties, who had ten such names before, by characters that JSON
    writes as six; and Mara, by quotation marks."""
    for place in range(12):
        for sender in ("user", "agent"):
            memory.record_message(**said(
                f"{sender} {place}", "a", sender=sender,
                name=chr(14 + place) * 200))
    _rename(database, 3, '"' * 200, *(
        f"{place}{chr(92) * 199}" for place in range(10)))


@pytest.mark.parametrize("whose", [(1,), (3,), (1, 2)])
def test_the_largest_profile_there_may_be_is_given_whole(known, database,
                                                         whose):
    """With the longest names and beside a cursor. Of the names a person had
    the oldest give way, and the pairs come on the pages after."""
    _named_as_long_as_may_be(known, database)
    with database.writing() as unit:
        for place in range(40):
            other = unit.add_entity(None, f"{place}{chr(34) * 198}", (),
                                    Profile('"' * 200), MAKING)
            for one in (1, 3):
                unit.add_relationship(one, other, RelationshipProfile(
                    '"' * 200), MAKING)
    parts = _full(room_of_a_profile() - 400)
    _next(database, whose, line='"' * 200, **parts)
    names = [f"entity:{number}" for number in whose]
    pages = _pages(known, *names)
    row = pages[0]["profile"]
    assert {name: row[name] for name in parts} == parts
    assert row["line"] == '"' * 200
    with database.reading(60, lambda: False) as unit:
        had = unit.entity(whose[0]).other_names
    given = row["other_names"]
    assert len(given) < 10 and given == [*had[10 - len(given):]] * (
        len(whose) == 1)
    assert len(_pairs(pages)) == (0 if len(whose) == 2 else 42 if
                                  whose == (1,) else 41)
    assert size_of(pages[0]) > 29_000


@pytest.mark.parametrize("whose", [(1,), (3,), (1, 2)])
def test_the_most_that_an_update_may_write_is_given_in_one_result(
        known, database, whose):
    """By the measure that an update is held to, with the longest names round
    it: what one part of the memory lets by another has room for."""
    assert limits.PROFILE_WRITTEN <= room_of_a_profile()
    _named_as_long_as_may_be(known, database)
    line, parts = '"' * 200, {"facts": "", "state": "", "essence": "", **(
        {"for_each_other": ""} if len(whose) == 2 else {})}
    marks, one_more = divmod(limits.PROFILE_WRITTEN - size_written(
        [line, *parts.values()]), 2)
    parts["facts"] = '"' * marks + "a" * one_more
    assert size_written([line, *parts.values()]) == limits.PROFILE_WRITTEN
    _next(database, whose, line=line, **parts)
    [page, *_] = _pages(known, *(f"entity:{number}" for number in whose))
    row = page["profile"]
    assert {name: row[name] for name in ("line", *parts)} == {
        "line": line, **parts}


def test_a_profile_of_an_ordinary_size_has_all_ten_names_and_its_pairs(
        known, database):
    _named_as_long_as_may_be(known, database)
    row = known.read_profile(["entity:1"])
    assert len(row["profile"]["other_names"]) == 10
    assert _pairs([row]) == ["relationship:3", "relationship:1"]


def test_of_more_names_than_ten_from_before_the_last_ten_are_given(known,
                                                                   database):
    """As every prompt gives them. Somebody is found by each all the same."""
    _rename(database, 4, "Joan", *(f"Name {place}" for place in range(15)))
    row = known.read_profile(["Name 0"])["profile"]
    assert row["other_names"] == [f"Name {place}" for place in range(5, 15)]


def test_a_profile_that_no_result_would_hold_is_told_by_its_room(known,
                                                                 database):
    """Of the two with the longest names, a character more than there is room
    for, and the result is longer than it may be."""
    _named_as_long_as_may_be(known, database)
    for over in (0, 400):
        _next(database, (1, 2), line="a", facts="a" * (
            room_of_a_profile() - 1 + over), state="", essence="")
        held = known.read_profile(["relationship:1"])
        assert (size_of(held) > limits.RESULT) == (over > 0)
