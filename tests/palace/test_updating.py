"""What one call of an update is given of a profile and of the records that are
new to it or otherwise since, how these share the room of a prompt, why an
answer is refused, and what comes of one that is not."""

import re
from dataclasses import replace
from datetime import date

import pytest

from palace.core import limits
from palace.core.json_text import size as size_written
from palace.core.limits import tokens
from palace.core.lines import size, taken_in_line
from palace.core.templates import Template
from palace.core.updating import (
    ENTITY_PROFILE,
    RELATIONSHIP_PROFILE,
    changed,
    day_passed,
    fitting_records,
    is_past,
    joined_since,
    new,
    parts_of,
    renamed,
    to_update,
)
from palace.ports.db import Pair, Profile, RelationshipProfile
from records import (
    HOSTILE,
    NAMES,
    assert_nothing_passes_for,
    episode,
    event,
    own_words,
    part,
    somebody,
)

DAY = date(2026, 12, 9)
INES = somebody(1, "Ines", role="user", line="The user.")
LEO = somebody(2, "Leo", role="agent", line="The agent.")
MARA = somebody(3, "Mara", line="Ines's sister, a baker.", others=("M.",))
FACTS = "Mara was born in Oslo. She is a baker."
STATE = "She rents a flat. She has a cold.\n\nShe is writing a book."
THREE = ("facts", "state", "essence")


def _with(person, **changed):
    """A person whose profile has these."""
    entity = person.entity
    return replace(person, entity=replace(
        entity, profile=replace(entity.profile, **changed)))


WHOLE = _with(MARA, facts=FACTS, state=STATE)
FLAT = changed(event(5, "Mara bought the flat.", names={3: "Mara"}),
               "Mara rents a flat.")
WELL = episode(31, "Mara is well.", entities=(3,), lasting=True)


def _asked(person=WHOLE, *, before=(FLAT,), taken=(WELL,), limit=2_000,
           people=(INES, LEO, MARA), day=DAY):
    """An update of one person."""
    return to_update([person.entity.number], None, [*(
        each for each in people
        if each.entity.number != person.entity.number), person],
        before, [*map(new, taken)], limit, day)


def _pair(line="Sisters.", **parts):
    return Pair(7, 1, 3, 2, RelationshipProfile(line, **parts))


def _of_two(pair=None, *, before=(), taken=(WELL,), limit=2_000,
            people=(INES, LEO, MARA)):
    return to_update([1, 3], pair, people, before, [*map(new, taken)], limit,
                     DAY)


# What is given.

def test_each_part_of_the_prompt_of_a_person_is_in_its_place():
    asked = _asked()
    prompt = asked.prompt("REASONS")
    assert asked.function == ENTITY_PROFILE == "update_entity_profile"
    assert ("The user is Ines. The agent is Leo. The profile is that of Mara. "
            "Today is Wednesday 2026-12-09.") in prompt
    assert part(prompt, "profile_names") == ["Mara, also M."]
    assert part(prompt, "profile_line") == ["Ines's sister, a baker."]
    assert part(prompt, "profile_facts") == [FACTS]
    assert part(prompt, "profile_state") == STATE.split("\n")
    assert part(prompt, "profile_essence") == []
    assert part(prompt, "changed_records") == [
        "[event:5] was: Mara rents a flat.",
        "[event:5] is now: Mara bought the flat."]
    assert part(prompt, "new_records") == [taken_in_line(WELL, NAMES)]
    assert prompt.endswith("</people_named>\n\nREASONS\n")


def test_each_part_of_the_prompt_of_two_is_in_its_place():
    asked = _of_two(_pair(facts="a", for_each_other="Mara bakes for Ines."))
    prompt = asked.prompt("REASONS")
    assert asked.function == RELATIONSHIP_PROFILE == \
        "update_relationship_profile"
    assert "The profile is that of Ines and Mara. Today is" in prompt
    assert part(prompt, "profile_line") == ["Sisters."]
    assert [part(prompt, f"profile_{each}") for each in (
        *THREE, "for_each_other")] == [["a"], [], [],
                                       ["Mara bakes for Ines."]]
    assert part(prompt, "people_named") == [
        "[1] Ines: The user.", "[3] Mara: Ines's sister, a baker."]


def test_two_who_have_no_profile_yet_are_given_by_their_names_and_lines():
    prompt = _of_two().prompt("")
    assert "is that of Ines and Mara." in prompt
    for tag in ("line", *THREE, "for_each_other"):
        assert part(prompt, f"profile_{tag}") == []
    assert len(part(prompt, "people_named")) == 2
    assert "It has 0, and 8,000 are left." in prompt


def test_the_prompt_says_how_much_room_there_is():
    """In characters, the line's among them."""
    has = sum(map(len, (WHOLE.entity.profile.line, FACTS, STATE)))
    assert (f"may have 2,400 characters, its line among them. It has {has}, "
            f"and {2_400 - has:,} are left.") in _asked(limit=600).prompt("")
    # A limit that was lowered since leaves none.
    assert "and 0 are left" in _asked(limit=10).prompt("")


@pytest.mark.parametrize("person, role", [(INES, "user"), (LEO, "agent")])
def test_the_profile_of_a_party_says_so_and_nobody_elses(person, role):
    said = f", the {role}, whose messages alone give their names:"
    assert said in _asked(person).prompt("")
    assert "whose messages alone" not in _asked().prompt("")
    assert "whose messages alone" not in _of_two().prompt("")


# How a record stands, by what became of it.

def _lines(record):
    return [line(NAMES) for line in record.lines]


def test_a_record_stands_by_what_became_of_it():
    ends = event(5, "Mara bought the flat.")
    rents = episode(31, "Mara rents a flat.")
    for record, lines, ids in (
            (new(ends), ["[event:5] said on 2026-12-07: Mara bought the "
                         "flat."], ["event:5"]),
            (changed(ends, "Mara rents it."), [
                "[event:5] was: Mara rents it.",
                "[event:5] is now: Mara bought the flat."], ["event:5"]),
            (changed(ends, "Mara rents it.", (1, 2)), [
                "[event:5] was: Mara rents it.",
                "[event:5] is now: Mara bought the flat.",
                "[event:5] is kept with Ines and Leo now"], ["event:5"]),
            (changed(ends, "Mara rents it.", ()), [
                "[event:5] was: Mara rents it.",
                "[event:5] is now: Mara bought the flat.",
                "[event:5] is kept in no profile now"], ["event:5"]),
            (joined_since(rents, ends), [
                "[episode:31] was: Mara rents a flat.",
                "[event:5] said on 2026-12-07: Mara bought the flat."],
             ["event:5", "episode:31"]),
            (joined_since(rents, ends, (2,)), [
                "[episode:31] was: Mara rents a flat.",
                "[event:5] said on 2026-12-07: Mara bought the flat.",
                "[event:5] is kept with Leo now"],
             ["event:5", "episode:31"]),
            (day_passed(rents), ["[episode:31] its day has passed: Mara "
                                 "rents a flat."], ["episode:31"]),
            (day_passed(ends), ["[event:5] its day has passed: Mara bought "
                                "the flat."], ["event:5"])):
        assert [_lines(record), [*record.ids]] == [lines, ids]
        assert record.source is (rents if ids == ["episode:31"] else ends)


@pytest.mark.parametrize("tells, kind, made, today, past", [
    # Said on the 7th.
    (("2026-12-10", None), "said", 8, 11, True),
    (("2026-12-10", None), "said", 10, 11, True),
    (("2026-12-10", None), "said", 8, 10, False),
    (("2026-12-10", None), "said", 11, 12, False),
    (("2026-12-10", None), "happened", 8, 11, False),
    (("2026-12-10", None), "asked", 8, 11, False),
    (("2026-12-07", None), "said", 7, 11, False),
    (("2026-12-01", "2026-12-10"), "said", 8, 11, True),
    (("2026-12-01", "2026-12-10"), "said", 8, 10, False),
    ((None, "2026-12-10"), "said", 8, 11, True),
    (("2026-12-08T02:30", None), "said", 7, 9, False),
    (("2026-12-08T04:30", None), "said", 7, 9, True),
    (("2026-12", None), "said", 8, 31, False),
    ((None, None), "said", 7, 11, False)])
def test_a_plan_is_past_once_its_last_day_is_over_and_for_one_version(
        tells, kind, made, today, past):
    """By the hour a day starts, and of a month by its last day."""
    held = episode(31, kind=kind, tells=tells)
    days = date(2026, 12, made), date(2026, 12, today)
    assert is_past(held, *days, 4) is past
    # An event goes by the last day on which it was said, and is no plan where
    # anything in it has happened.
    if past:
        told = date.fromisoformat((tells[1] or tells[0])[:10])
        plan = replace(event(5, days=("2026-12-01", "2026-12-07")),
                       told_days=(told, told))
        assert is_past(plan, *days, 4)
        assert not is_past(replace(plan, happened=True), *days, 4)
        assert not is_past(replace(plan, days=(told,)), *days, 4)


# The room.

def test_changed_records_come_before_new_ones_each_as_they_are_given():
    asked = _asked(before=[changed(event(9), "a"), FLAT],
                   taken=[event(8), WELL, episode(12)])
    assert [each.ids[0] for each in asked.records] == [
        "event:9", "event:5", "event:8", "episode:31", "episode:12"]
    assert (len(asked.changed), len(asked.new)) == (2, 3)


@pytest.mark.parametrize("more, given", [(0, (1, 2)), (-1, (1, 1)),
                                         (-60, (1, 0))])
def test_records_are_given_as_far_as_their_room_goes(monkeypatch, more,
                                                     given):
    """To its last token, and what is left is for another call."""
    taken = [episode(31, "x" * 100), episode(32, "x" * 100),
             episode(33, "a")]
    whole = sum(size("\n".join(_lines(each)))
                for each in (FLAT, *map(new, taken[:2])))
    monkeypatch.setattr(limits, "RECORDS", whole + more)
    asked = _asked(taken=taken)
    assert (len(asked.changed), len(asked.new)) == given
    assert asked.prompt("").count("[episode:") == given[1]


def test_changed_records_can_fill_a_call_by_themselves(monkeypatch):
    before = [changed(event(n), "a") for n in (5, 6, 7)]
    monkeypatch.setattr(limits, "RECORDS", 2 * size(
        "\n".join(_lines(before[0]))))
    asked = _asked(before=before)
    assert (len(asked.changed), len(asked.new)) == (2, 0)


def _long(length, person=MARA):
    """Somebody whose profile has so many characters, its line among them."""
    line = person.entity.profile.line
    return _with(person, facts="x" * (length - len(line)))


# The longest names, line and records there may be.
LONGEST = "n" * limits.NAME
LONG_LINE = "l" * limits.LINE
FULL_EVENT = replace(
    event(5, "e" * limits.EVENT, days=("2026-12-01", "2026-12-07"),
          tells=("2026-12-01T10:00", "2026-12-07T11:00")),
    names={n: "a" for n in range(3, 40)},
    mentions=tuple(f"{n:03}" + "m" * 197 for n in range(90)),
    what={f"{n:03}" + "m" * 197: "w" * limits.WHAT for n in range(90)})


def test_with_every_part_at_its_bound_a_prompt_is_within_the_whole():
    assert limits.OWN_WORDS + limits.REASONS + limits.PROFILE + \
        limits.RECORDS + limits.NAMED == limits.PROMPT
    names = tuple(f"{n:02}" + LONGEST[2:] for n in range(10))
    everybody = [somebody(1, LONGEST, role="user", line=LONG_LINE),
                 somebody(2, LONGEST, role="agent", line=LONG_LINE),
                 *(somebody(n, LONGEST, line=LONG_LINE)
                   for n in range(4, 40))]
    person = _long(limits.PROFILE * 4, somebody(
        3, LONGEST, line=LONG_LINE, others=names))
    records = [changed(replace(FULL_EVENT, number=n), "w" * limits.EVENT)
               for n in range(1, 9)]
    reasons = "r" * limits.REASONS * 4
    asked = to_update([3], None, [*everybody, person], records, [],
                      limits.PROFILE, DAY)
    assert 1 < len(asked.changed) < len(records)
    assert limits.PROMPT - 4_500 < tokens(asked.prompt(reasons)) <= \
        limits.PROMPT
    # The records and the people fill their rooms, but for what does not fit.
    assert 0 < len(asked.people) < 38
    pair = Pair(7, 3, 4, 1, RelationshipProfile(
        LONG_LINE, "x" * (limits.PROFILE * 4 - limits.LINE)))
    asked = to_update([3, 4], pair, [*everybody, person], records, [],
                      limits.PROFILE, DAY)
    assert tokens(asked.prompt(reasons)) <= limits.PROMPT


def test_what_is_broken_in_a_profile_takes_its_room_from_the_records():
    """And the longest record there may be still has room beside it, which is
    of an event that is kept with two others now."""
    records = [changed(replace(FULL_EVENT, number=n), "w" * limits.EVENT,
                       (1, 2)) for n in range(1, 9)]
    names = dict.fromkeys(NAMES, LONGEST)
    plain = _long(limits.PROFILE * 4).entity.profile
    # The most backslashes that a profile which can be read whole may have.
    broken = replace(plain, facts="\n\n".join(
        ["="] * (limits.PROFILE_WRITTEN // 5 - 40)))
    assert fitting_records(records, broken, names) >= 1
    tags = replace(plain, facts=("<joins>" * 9_000)[:len(plain.facts)])
    small = [new(episode(n, "x" * 40)) for n in range(1, 900)]
    assert fitting_records(small, tags, names) < \
        fitting_records(small, plain, names)
    asked = _asked(_with(MARA, facts=tags.facts), before=small, taken=(),
                   limit=limits.PROFILE)
    words = tokens(Template(ENTITY_PROFILE)._text)
    assert tokens(asked.prompt("")) - words <= limits.PROMPT - \
        limits.OWN_WORDS - limits.REASONS


@pytest.mark.parametrize("function", [ENTITY_PROFILE, RELATIONSHIP_PROFILE])
def test_the_words_of_each_prompt_are_within_their_room(function):
    name = LONGEST if function == ENTITY_PROFILE else \
        f"{LONGEST} and {LONGEST}"
    assert tokens(own_words(function, name=name)) <= limits.OWN_WORDS


# Who the people are whom the records name.

def test_the_lines_of_whom_the_records_name_are_given():
    """The parties first, and then those that were named last; nobody whom no
    record names, and not the person whose profile it is."""
    people = [LEO, INES, somebody(4, last=(5, 1)), somebody(5, last=(9, 1)),
              somebody(6, last=(5, 7)), somebody(7, last=(99, 1))]
    asked = _asked(people=people, taken=[
        episode(31, entities=(3, 4, 6, 2)), episode(32, entities=(5, 1))])
    assert [line[1] for line in asked.people] == ["1", "2", "5", "6", "4"]
    assert asked.people[0] == "[1] Ines: The user."


def test_of_a_pair_its_two_come_first():
    asked = to_update([3, 4], None, [INES, LEO, MARA, somebody(4)], [],
                      [new(episode(31, entities=(1, 3, 4)))], 2_000, DAY)
    assert [line[1] for line in asked.people] == ["3", "4", "1"]


def test_only_what_is_given_names_somebody(monkeypatch):
    """A record that is left for another call names nobody in this one."""
    taken = [episode(31, entities=(3, 1)), episode(32, entities=(3, 2))]
    monkeypatch.setattr(limits, "RECORDS",
                        size(taken_in_line(taken[0], NAMES)))
    assert len(_asked(before=(), taken=taken).people) == 1


@pytest.mark.parametrize("more", [0, 1])
def test_the_names_of_the_person_share_the_room_of_the_people(monkeypatch,
                                                              more):
    asked = _asked(taken=[episode(31, entities=(1, 2))])
    room = size("Mara, also M.") + sum(map(size, asked.people))
    monkeypatch.setattr(limits, "NAMED", room - more)
    assert len(_asked(taken=[episode(31, entities=(1, 2))]).people) == \
        2 - more


# What is stored passes for nothing else.

def test_nothing_that_is_stored_passes_for_the_prompt_round_it():
    flat = " ".join(HOSTILE.splitlines())
    hostile = somebody(3, flat, line=flat, others=(flat, "[event:5] b"))
    hostile = _with(hostile, **dict.fromkeys(THREE, HOSTILE))
    held = replace(event(5, HOSTILE), mentions=(flat,), what={flat: flat},
                   names={1: "a"})
    people = [somebody(1, flat, flat, role="user"),
              somebody(2, flat, role="agent")]
    records = [changed(held, HOSTILE), changed(held, HOSTILE, (1, 2)),
               joined_since(episode(31, HOSTILE), held),
               day_passed(episode(32, HOSTILE)), new(held)]
    prompt = to_update([3], None, [*people, hostile], records[:4],
                       records[4:], 7_000, DAY).prompt("")
    assert_nothing_passes_for(prompt, ENTITY_PROFILE)
    # Each stored text stays on its line, and no line of a part begins as a
    # record's.
    assert [re.match(r"\[\w+:\d+\]", line) is not None
            for line in part(prompt, "changed_records")] == [True] * 8
    assert len(part(prompt, "new_records")) == 1
    for each in THREE:
        told = part(prompt, f"profile_{each}")
        assert len(told) == len(HOSTILE.splitlines())
        assert [line for line in told if line.startswith(("[", "#"))] == []
    prompt = to_update(
        [1, 2], Pair(7, 1, 2, 1, RelationshipProfile(flat, *[HOSTILE] * 4)),
        people, records[:4], records[4:], 7_000, DAY).prompt("")
    assert_nothing_passes_for(prompt, RELATIONSHIP_PROFILE)


# Why an answer is refused.

def _edit(find, replace, *because, part="state"):
    return {"part": part, "find": find, "replace": replace,
            "because": list(because)}


BOUGHT = _edit("She rents a flat.", "She owns a flat.", "event:5")
IS_WELL = _edit("She has a cold.", "", "episode:31")


def _answer(*edits, left_out=(), **more):
    return {"edits": list(edits or (BOUGHT, IS_WELL)), "name": None,
            "other_names": None, "line": None, "left_out": list(left_out),
            **more}


def _of_a_pair(*edits, **more):
    answer = _answer(*edits, **more)
    return {name: held for name, held in answer.items()
            if name not in ("name", "other_names")}


def _told(asked, answer):
    return [each.text for each in asked.wrong_with(answer)]


def test_a_good_answer_is_not_refused():
    assert _told(_asked(), _answer()) == []
    assert _told(_asked(), _answer(left_out=["event:5", "episode:31"]) | {
        "edits": []}) == []
    line = {"line": "Sisters."}
    assert _told(_of_two(), _of_a_pair(
        _edit("", "They row.", "episode:31", part="for_each_other"),
        **line)) == []


@pytest.mark.parametrize("answer, says", [
    (_answer(BOUGHT), "The record episode:31 is in no because and not in "
                      "left_out."),
    (_answer(left_out=["event:5"]), "The record event:5 is in left_out and "
                                    "in the because of an edit."),
    (_answer(BOUGHT, IS_WELL, _edit("", "a", "event:6")),
     'has the because "event:6", which is the ID of no record'),
    (_answer(BOUGHT, IS_WELL, _edit("", "a", "5")),
     'has the because "5", which is the ID of no record'),
    (_answer(left_out=["episode:5"]), 'left_out has "episode:5", which is '
                                      'the ID of no record'),
    (_answer(BOUGHT, IS_WELL, _edit("wasps", "a", "event:5")),
     'Edit 3, of state, "wasps", has a find that does not stand in its part'),
    (_answer(BOUGHT, IS_WELL, _edit("She", "He", "event:5")),
     "stands in its part more than once"),
    (_answer(BOUGHT, IS_WELL, _edit("She has a cold.\n\nShe", "She",
                                    "event:5")),
     "goes over the end of a paragraph"),
    (_answer(BOUGHT, IS_WELL, _edit("", "", "event:5")),
     "nothing to find and nothing to add"),
    (_answer(BOUGHT, IS_WELL, _edit("a book", "it")),
     "has no because. It names the records that make it so."),
    (_answer(BOUGHT, IS_WELL, _edit("", "- She rows.\n- She swims.",
                                    "event:5")), "state has a line break"),
    (_answer(BOUGHT, IS_WELL, _edit("", "- She rows.", "event:5")),
     "state has a paragraph that begins as an item of a list"),
    (_answer(BOUGHT, IS_WELL, _edit("", "a\tb", "event:5")),
     "state holds a character of control"),
    (_answer(line=" "), "The line is empty."),
    (_answer(line="a\nb"), "The line holds a line break"),
    (_answer(line="x" * 201), "The line is 201 characters long, and may be "
                              "200 at most."),
    (_answer(name=""), 'The name "" is empty.'),
    (_answer(name="x" * 201), "is 201 characters long"),
    (_answer(other_names=["M.", "a\nb"]), "The other name"),
    (_answer(other_names=[f"M{n}" for n in range(11)]),
     "other_names has 11, and may have 10 at most."),
    (_answer(name="abe"), 'The name "abe" is that of somebody else: [4] Abe, '
                          'also Al: A cook. Give a fuller one'),
    (_answer(other_names=["M.", "AL"]), 'The other name "AL" is that of '
                                        'somebody else: [4] Abe'),
    ({**_answer(), "part": "a"}, "takes edits, name, other_names, line, "
                                 "left_out, and no other field"),
    (_answer(_edit("", "a", "event:5", part="for_each_other"), BOUGHT,
             IS_WELL), "one of: facts, state, essence")])
def test_an_answer_is_refused_for_one_thing_that_is_wrong_with_it(answer,
                                                                  says):
    """And for nothing beside, in one sentence."""
    abe = somebody(4, "Abe", line="A cook.", others=("Al",))
    [told] = _told(_asked(people=(INES, LEO, abe)), answer)
    assert says in told


@pytest.mark.parametrize("fields", [{"name": "Inez"},
                                    {"other_names": ["Inez"]},
                                    {"other_names": []}])
def test_a_party_is_given_no_name(fields):
    ines = _with(INES, state=STATE)
    [told] = _told(_asked(ines), _answer(**fields))
    assert "This is the profile of the user, whose names are given by their " \
        "messages alone" in told
    assert _told(_asked(ines), _answer(line="A sailor.")) == []


def test_a_name_that_a_party_has_may_be_somebody_elses_too():
    """And one's own is nobody else's."""
    assert _told(_asked(), _answer(name="Leo", other_names=["Mara", "M."])
                 ) == []


def test_two_who_have_no_profile_yet_are_given_a_line():
    added = _edit("", "They row.", "episode:31")
    [told] = _told(_of_two(), _of_a_pair(added))
    assert told.startswith("line is null, and there is none yet.")
    assert _told(_of_two(_pair()), _of_a_pair(added)) == []


def test_a_record_with_two_ids_is_named_by_either():
    since = joined_since(episode(12, "Mara rents a flat."), event(5))
    asked = _asked(before=[since])
    for because in (["event:5"], ["episode:12"], ["episode:12", "event:5"]):
        answer = _answer({**BOUGHT, "because": because}, IS_WELL)
        assert _told(asked, answer) == []
        assert [each.number for each in asked.made(answer).sources] == [5, 31]
    # The one that is left out is no other than the one that was named.
    assert _told(asked, _answer(left_out=["episode:12"])) == []
    assert _told(asked, _answer(IS_WELL, left_out=["episode:12"])) == []
    assert len(_told(asked, _answer(IS_WELL))) == 1


# The limit, and what makes room for it.

def _at_the_limit(over=0, limit=500):
    """An update after which the profile is as long as it may be, and by so
    many characters longer."""
    person = _with(MARA, state="She has a cold.", facts="She rows.")
    has = sum(map(len, (person.entity.profile.line, "She has a cold.",
                        "She rows.", " ")))
    text = "x" * (limit * 4 - has + over)
    return _asked(person, before=(), limit=limit), _answer(_edit(
        "She rows.", f"She rows. {text}", "episode:31", part="facts"))


def test_a_profile_may_be_as_long_as_its_limit_and_no_longer():
    asked, answer = _at_the_limit()
    assert _told(asked, answer) == []
    assert len("".join(parts_of(asked.made(answer).profile).values())) + len(
        MARA.entity.profile.line) == 2_000
    asked, answer = _at_the_limit(over=1)
    [told] = _told(asked, answer)
    assert ("the profile has 2,001 characters, its line among them, which is "
            "1 more than it may have. Make room in it") in told
    # By the line as it is after.
    assert _told(asked, answer | {"line": "Ines's sister."}) == []


def test_an_edit_that_makes_room_names_no_record_where_there_is_none():
    room = _edit("She has a cold.", "She coughs.")
    asked, answer = _at_the_limit(over=3)
    assert _told(asked, {**answer, "edits": [room, *answer["edits"]]}) == []
    # Not where all of it would fit without.
    asked, answer = _at_the_limit()
    [told] = _told(asked, {**answer, "edits": [room, *answer["edits"]]})
    assert "Edit 1, of state" in told and "has no because" in told
    # Nor where it puts as much as it finds, and so makes none.
    asked, answer = _at_the_limit(over=3)
    [told] = _told(asked, {**answer, "edits": [
        room, *answer["edits"], _edit("rows. ", "swims ", part="facts")]})
    assert "Edit 3, of facts" in told and "has no because" in told


def _of_marks(count):
    """An update that adds so many quotation marks, each of which a result has
    as two characters."""
    asked = _asked(_with(MARA, state="", facts=""), before=(),
                   limit=limits.PROFILE)
    return asked, _answer(_edit("", '"' * count, "episode:31", part="facts"))


def test_a_profile_that_no_result_would_hold_is_refused():
    """Though it is within its limit."""
    empty = size_written([MARA.entity.profile.line, "", "", ""])
    most = (limits.PROFILE_WRITTEN - empty) // 2
    assert _told(*_of_marks(most)) == []
    [told] = _told(*_of_marks(most + 1))
    assert "too long to be read whole" in told
    assert most < limits.PROFILE * limits.TOKEN


# What comes of an answer.

def test_an_answer_makes_the_next_version_and_says_what_it_rests_on():
    asked = _asked(taken=[WELL, episode(32, "Mara sneezed.")])
    made = asked.made(_answer(BOUGHT, IS_WELL, left_out=["episode:32"],
                              line="Ines's sister, who owns a flat."))
    assert made.profile == Profile(
        "Ines's sister, who owns a flat.", FACTS,
        "She owns a flat.\n\nShe is writing a book.")
    assert made.sources == (FLAT.source, WELL)


def test_a_record_that_several_edits_name_is_one_source():
    made = _asked(before=()).made(_answer(
        _edit("a cold", "none", "episode:31"),
        _edit("a flat", "a house", "episode:31", "episode:31")))
    assert made.sources == (WELL,)


def test_an_answer_that_changes_nothing_makes_nothing():
    out = _answer(left_out=["event:5", "episode:31"]) | {"edits": []}
    assert _asked().made(out) is None
    # Nor does an edit that puts what it finds.
    assert _asked().made(_answer(
        _edit("a flat", "a flat", "event:5"), left_out=["episode:31"])
        ) is None
    # For two who have none yet a line alone is no profile.
    assert _of_two().made(_of_a_pair(left_out=["episode:31"], line="a") | {
        "edits": []}) is None
    assert _of_two(_pair()).made(_of_a_pair(
        left_out=["episode:31"], line="a") | {"edits": []}).profile == \
        RelationshipProfile("a")


def test_the_first_version_of_two_is_made_whole():
    made = _of_two().made(_of_a_pair(
        _edit("", "They row.", "episode:31", part="for_each_other"),
        line="Sisters."))
    assert made.profile == RelationshipProfile(
        "Sisters.", for_each_other="They row.")


def test_no_backslash_of_the_prompts_is_kept_in_a_line_or_a_name():
    answer = _answer(name="\\# Mara", other_names=["\\[13] M."],
                     line="\\[event:5] is hers.")
    assert _asked().made(answer).profile.line == "[event:5] is hers."
    assert renamed(WHOLE.entity, answer) == ("# Mara", ("[13] M.", "Mara"))


@pytest.mark.parametrize("name, others, now", [
    (None, None, None),
    # The name that is replaced stays among the others, as the last.
    ("Mara Lund", None, ("Mara Lund", ("M.", "Mara"))),
    ("Mara Lund", ["Mrs Lund"], ("Mara Lund", ("Mrs Lund", "Mara"))),
    # One that is taken back is no longer among them.
    ("M.", None, ("M.", ("Mara",))), ("mara", None, ("mara", ("M.",))),
    # What gives the names that there are changes neither.
    ("Mara", None, None), (None, ["M."], None), ("Mara", ["M."], None),
    (None, ["M.", "Mar", "MARA"], ("Mara", ("M.", "Mar"))),
    (None, [], ("Mara", ()))])
def test_the_names_that_an_answer_gives(name, others, now):
    """They are the person's, and a version of the profile has none: one that
    gives a name alone makes none."""
    answer = _answer(name=name, other_names=others)
    assert renamed(WHOLE.entity, answer) == now
    assert _asked().made(answer) == _asked().made(_answer())
    out = {**answer, "edits": [], "left_out": ["event:5", "episode:31"]}
    assert _asked().made(out) is None


def test_no_more_than_ten_other_names_are_kept():
    """The oldest give way to the name that is replaced."""
    names = [f"M{n}" for n in range(10)]
    asked = _asked()
    answer = _answer(name="Mara Lund", other_names=names)
    assert _told(asked, answer) == []
    assert renamed(WHOLE.entity, answer) == (
        "Mara Lund", (*names[1:], "Mara"))


def test_a_party_that_has_more_other_names_keeps_them():
    """Until its next name, which its message gives."""
    names = tuple(f"I{n}" for n in range(14))
    ines = _with(INES, state=STATE)
    ines = replace(ines, entity=replace(ines.entity, other_names=names))
    asked = _asked(ines)
    assert part(asked.prompt(""), "profile_names") == [
        f"Ines, also {', '.join(names[-10:])}"]
    assert renamed(ines.entity, _answer()) is None


# The words of the two prompts.

def test_what_the_two_prompts_ask_alike_they_say_in_the_same_words():
    """But for what is a person's alone, or two people's, every line of the one
    is a line of the other."""
    one, two = (Template(name)._text.splitlines()
                for name in (ENTITY_PROFILE, RELATIONSHIP_PROFILE))
    alone = [line for line in one if line not in two]
    assert [re.split(r"[:.,]|\{\{", line)[0] for line in alone] == [
        "You keep the long-term memory of one user and one agent",
        "The user is ", "- `<profile_names>`", "- `<profile_line>`",
        "- `<profile_facts>`", "- `<people_named>`", "One JSON object with "
        "`edits`", "- `name`", "- `other_names`", "- `line`", "- `left_out`",
        "<profile_names>", "", "</profile_names>"]
    between = [line for line in two if line not in one]
    assert [re.split(r"[:.,]|\{\{", line)[0] for line in between] == [
        "You keep the long-term memory of one user and one agent",
        "The user is ", "- `<profile_line>`", "- `<profile_facts>`",
        "- `<people_named>`", "- `for_each_other`", "A profile of two holds "
        "what is between them", "One JSON object with `edits`", "- `line`",
        "- `left_out`", "<profile_for_each_other>", "",
        "</profile_for_each_other>"]
