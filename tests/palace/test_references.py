"""How a stored text names somebody: a reference, what puts one into a text and
what shows it; that everything which gives a stored text gives it with the
names of the day, each row of a tool and each line of a prompt, but for a
message, which is given as it was sent; and that neither of a reference's two
characters is taken in anything that a model writes."""

import json
import re
import unicodedata
from collections import deque
from dataclasses import replace
from datetime import date
from types import SimpleNamespace

import pytest

from palace.core import limits, updating
from palace.core.answers import (
    Given,
    Numbers,
    wrong_with,
    wrong_with_decision,
    wrong_with_events,
    wrong_with_update,
)
from palace.core.failures import Failure
from palace.core.lines import (
    day_line,
    day_passed_line,
    entity_line,
    episode_line,
    event_line,
    is_now_line,
    join_lines,
    kept_with_line,
    mention_line,
    message_line,
    moment_line,
    new_episode_line,
    person_line,
    relationship_line,
    standing_line,
    taken_in_line,
    was_line,
)
from palace.core.reasons import Reason
from palace.core.references import (
    CLOSES,
    OPENS,
    kept_for_references,
    shown,
    with_references,
)
from palace.core.running import Refused, Running
from palace.outbound.sqlite import characters, schema
from palace.ports.db import (
    NewMoment,
    Person,
    Profile,
    RelationshipProfile,
    Source,
)
from palace.ports.provider import Completion
from records import event, episode, moment, somebody
from runs import (
    Model,
    answered,
    decision,
    edit,
    new,
    taken_in,
    told_in,
)
from support import (
    MADE,
    MAKING,
    Lines,
    added,
    ended,
    joined,
    person,
    record,
    told,
)
from test_given import _message

NAMES = {1: "Ines", 2: "Leo", 3: "Mara", 4: "Joan"}


def to(number):
    """A reference to somebody, by the letters that it is of."""
    return f"\ue2fb{number}\ue2fc"


# The form.

def test_the_two_characters_are_for_private_use_and_nobody_elses():
    """Of the first plane, and neither the mark of Apple's nor what divides
    the search's indexes, which take a reference for one word."""
    assert (OPENS, CLOSES) == ("\ue2fb", "\ue2fc")
    for each in (OPENS, CLOSES):
        assert unicodedata.category(each) == "Co" and ord(each) < 0xf8ff
        assert each != characters.DIVIDER


@pytest.mark.parametrize("rules", [schema.TOKENIZE, characters.TOKENIZE])
def test_an_index_of_the_search_takes_a_reference_for_one_word(database,
                                                               rules):
    connection = database._connection
    connection.execute(
        f"CREATE VIRTUAL TABLE temp.seen USING fts5(a, {rules})")
    connection.execute("INSERT INTO temp.seen VALUES (?)",
                       (f"{to(13)}'s boat",))
    for word, found in ((to(13), 1), ("13", 0), (to(1), 0), (to(3), 0),
                        ("boat", 1)):
        assert connection.execute(
            "SELECT count(*) FROM temp.seen WHERE seen MATCH ?",
            (f'"{word}"',)).fetchone() == (found,), word


@pytest.mark.parametrize("text, given", [
    (f"{to(3)} rows.", "Mara rows."), (f"{to(3)}'s boat", "Mara's boat"),
    (f"{to(3)}{to(4)}{to(3)}", "MaraJoanMara"),
    ("Nobody rows.", "Nobody rows."), ("", ""),
    # What only looks like one is nobody's.
    *((each, each) for each in (
        to(9), to(0), to("03"), to(""), to("3 "), to("\u0663"),
        to("9" * 5_000), OPENS, CLOSES, f"{OPENS}3", f"3{CLOSES}",
        f"{CLOSES}3{OPENS}", "3"))])
def test_a_text_is_shown_with_the_names_of_the_day(text, given):
    assert shown(text, NAMES) == given


def test_a_name_that_reads_as_a_reference_is_not_read_again():
    """The user and the agent are called whatever their host says."""
    assert shown(f"{to(1)} rows.", {1: to(2), 2: "Leo"}) == f"{to(2)} rows."


@pytest.mark.parametrize("text, stored", [
    ("Mara rows.", f"{to(3)} rows."), ("Mara's boat", f"{to(3)}'s boat"),
    ("Mara and Joan, and Mara", f"{to(3)} and {to(4)}, and {to(3)}"),
    # A name is whole, and is what is written.
    ("Maranello, Tamara and MARA", "Maranello, Tamara and MARA"),
    ("(Mara)", f"({to(3)})"), ("", ""), ("Nobody rows.", "Nobody rows."),
    # Of two that overlap it is the longer.
    ("Mara Ro and Mara Roe", f"{to(5)} and {to(3)} Roe"),
    ("Ro Mara Ro", f"Ro {to(5)}"),
    # A script written without spaces shows nowhere where a word ends.
    ("\u6e2f\u5b50\u306f", f"{to(6)}\u306f"),
    # A name of digits is none of a reference's.
    ("Mara is 3", f"{to(3)} is {to(7)}")])
def test_a_reference_is_put_in_the_place_of_a_whole_name(text, stored):
    """And shown is the text again, to the letter."""
    names = {**NAMES, 5: "Mara Ro", 6: "\u6e2f\u5b50", 7: "3"}
    assert with_references(text, names) == stored
    assert shown(stored, names) == text


# Each line of a prompt.

THREE = f"{to(3)} and {to(4)}"
RECORD = event(5, THREE, names={3: "Mara"})
THING = episode(31, THREE, mentions=(to(3),))
OF_THINGS = {"mentions": (to(3),), "what": {to(3): f"{to(4)}'s"}}


@pytest.mark.parametrize("line", [
    lambda names: entity_line(somebody(9, "Al", THREE).entity, names),
    lambda names: person_line(somebody(9, "Al", THREE).entity, names),
    lambda names: mention_line(to(3), to(4), THREE, names),
    lambda names: relationship_line(3, 4, THREE, names),
    lambda names: moment_line(moment(3, THREE, THREE), names),
    lambda names: episode_line(THING, names),
    lambda names: new_episode_line(THING, names),
    lambda names: day_line(THING, True, names),
    lambda names: event_line(RECORD, names),
    lambda names: standing_line(None, None, THREE, names),
    lambda names: join_lines(1, None, 0, [THING], names),
    lambda names: taken_in_line(THING, names),
    lambda names: taken_in_line(replace(RECORD, **OF_THINGS), names),
    lambda names: is_now_line(replace(RECORD, **OF_THINGS), names),
    lambda names: was_line(RECORD, THREE, names),
    lambda names: day_passed_line(RECORD, names),
    lambda names: kept_with_line(RECORD, (3, 4), names)])
def test_each_line_of_a_record_has_the_names_of_the_day(line):
    before = line(NAMES)
    assert "Mara" in before and "Joan" in before
    assert kept_for_references(before) is None
    assert line({**NAMES, 3: "Zoe", 4: "Al\n# b"}) == before.replace(
        "Mara", "Zoe").replace("Joan", "Al # b")


# All that is given of a memory.

MESSAGE = f"Not {to(1)}, but his boat."


@pytest.fixture
def referring(memory, database):
    """A memory whose every stored text refers to Ines, who is the user, Leo,
    the agent, Mara and Joan, entities 1 to 4. Mara and Joan are relationship
    2. Of six episodes the first two are event 1, by which Mara is known; the
    third is a request that waits, and the fourth, which names a thing, is
    loose, as are the last two. One message holds what looks like a
    reference."""
    record(memory, "a", "b", "c", MESSAGE)
    record(memory, "e", sender="agent", name="Leo")
    person(database, "Mara", "Mum", line=f"{to(1)}'s mother.")
    person(database, "Joan", line=f"{to(3)}'s friend.")
    with database.writing() as unit:
        unit.add_relationship(3, 4, RelationshipProfile(
            f"{to(3)} and {to(4)}."), MAKING)
        unit.add_moment(1, 1, NewMoment(f"{to(1)} sang.", f"As {to(2)} asked.",
                                        MADE, 5), MAKING)
        unit.add_instructions(1, f"Call {to(1)} by her name.", (), MAKING)
    lasts = {"lasting": True, "kind": "said"}
    first = told(database, f"{to(3)} rents.", about=(3,), **lasts)
    second = told(database, f"{to(3)} buys.", messages=(2,), about=(3,),
                  **lasts)
    told(database, f"{to(1)} wants to be called {to(1)}.", messages=(3,),
         lasting=True, kind="asked")
    told(database, f"{to(4)} sails.", messages=(4,), about=(4,),
         mentions=(f"{to(4)}'s boat",), things={
             f"{to(4)}'s boat": f"a gift of {to(3)}'s"})
    for text in (f"{to(3)} and {to(4)} met.", f"{to(3)} left {to(4)}."):
        told(database, text, messages=(4,), about=(3, 4), **lasts)
    joined(database, first, second, text=f"{to(3)} bought a flat.")
    with database.writing() as unit:
        unit.leave_pending(3)
        for number, whom in ((1, 2), (3, 4), (4, 3)):
            unit.add_profile(number, 2, Profile(
                unit.entity(number).profile.line, f"Knows {to(whom)}.",
                f"Near {to(whom)}.", f"Loves {to(whom)}."), replace(
                    MAKING, source=1, by="update_entity_profile"))
        unit.add_sources((3,), 2, [Source(1, 1)])
        unit.add_relationship_profile(2, 2, RelationshipProfile(
            f"{to(3)} and {to(4)}.", *(
                f"{part}: {to(3)}, {to(4)}." for part in "abcd")), replace(
                    MAKING, source=1, by="update_relationship_profile"))
        # The run that made all this had read the messages.
        unit.connection.execute("UPDATE runs SET through = 5")
    ended(database)
    return memory


def _given(memory):
    """What every tool that reads gives of it, but for the messages, each
    beside how it was asked. The names are asked for by their IDs."""
    asked = [
        ("read_profile", {"names": names, "version": version})
        for names in (["entity:1"], ["entity:3"], ["entity:4"],
                      ["relationship:2"]) for version in (None, 1)] + [
        ("read_event", {"id": "event:1"}), ("list_what_happened", {}),
        ("list_what_happened", {"about": ["entity:3"]}),
        ("list_episodes", {"joined": True}), ("read_moments", {}),
        ("read_moments", {"id": "moment:1"}), ("read_instructions", {}),
        *(("read_episode", {"id": f"episode:{number}"})
          for number in range(1, 7)),
        *(("search_text", {"words": words, "kinds": [
            "moment", "event", "episode"]}) for words in (
                "sang asked", "flat", "sails", "met left", "rents buys"))]
    given = [(name, more, getattr(memory, name)(**more))
             for name, more in asked]
    for _, _, held in given:
        held.pop("messages", None)
    return json.dumps(given, ensure_ascii=False)


def _rename(memory, **names):
    with memory._database.writing() as unit:
        for each in unit.entities():
            unit.rename(each.number, names.get(each.name, each.name),
                        each.other_names)


def test_every_row_of_a_tool_has_the_names_of_the_day(referring):
    """Once all four are called otherwise each row is as it was, with the new
    name wherever the old one stood."""
    before = _given(referring)
    assert kept_for_references(before) is None
    names = {"Ines": "Zelda", "Leo": "Otto", "Mara": "Ruth", "Joan": "Kay"}
    # A row has each text of the fixture: none was passed over.
    for text in (
            "Ines's mother.", "Mara's friend.", "Mara and Joan.",
            "Ines sang.", "As Leo asked.", "Call Ines by her name.",
            "Mara rents.", "Mara buys.", "Ines wants to be called Ines.",
            "Joan sails.", "Joan's boat", "a gift of Mara's",
            "Mara and Joan met.", "Mara left Joan.", "Mara bought a flat.",
            "Knows Leo.", "Near Joan.", "Loves Mara.",
            *(f"{part}: Mara, Joan." for part in "abcd")):
        assert text in before, text
    _rename(referring, **names)
    for name, now in names.items():
        before = before.replace(name, now)
    assert _given(referring) == before


def test_what_is_said_where_a_call_is_refused_has_them_too(referring,
                                                           database):
    """The lines of two people who bear one name, and the moments there are
    where there is room for no more."""
    person(database, "Joan", line=f"{to(3)}'s cousin.")
    with pytest.raises(Failure) as failure:
        referring.read_profile(["Joan"])
    assert '("Mara\'s friend."), entity:5 ("Mara\'s cousin.")' in \
        failure.value.message
    for number in range(limits.MOMENTS - 1):
        referring.keep_moment(f"One {number}", "Why")
    with pytest.raises(Failure) as failure:
        referring.keep_moment("One more", "Why")
    assert "moment:1: Ines sang. (As Leo asked.)" in failure.value.message


def test_a_message_is_given_as_it_was_sent(referring):
    """It is kept word for word, and is never read for references."""
    assert referring.read_message("message:4")["message"]["text"] == MESSAGE
    [quoted] = referring.read_episode("episode:4")["messages"]["rows"]
    assert quoted["text"] == MESSAGE
    [match] = referring.search_text("his boat", ["message"])["rows"]
    assert match["text"] == MESSAGE
    with referring._database.reading(60, lambda: False) as unit:
        assert message_line(unit.message(4)).endswith(f": {MESSAGE}")


def test_every_prompt_has_the_names_of_the_day(referring, database, runs):
    """Of a run that calls each of the five functions, beside all that the
    memory holds."""
    with database.writing() as unit:
        unit.begin_to_wait(episodes=(5, 6), events=(1,))
    run = runs(Model(
        answered(told_in(6, "Joan came.", entities=[4], subjects=[4]),
                 told_in(6, "Mara left the flat.", entities=[3],
                         subjects=[3], lasting=True)),
        decides=[decision((1, 8))])).start()
    run.say("The flat? Joan's boat came.")
    state = run.run()
    assert state["state"] == "completed", run.told
    assert {each.function for each in run.model.calls} == {
        "extract", "decide", "decide_event", "update_entity_profile",
        "update_relationship_profile"}
    given = {}
    for each in run.model.calls:
        lines = [line for line in each.prompt.split("\n")
                 if not line.endswith(f": {MESSAGE}")]
        assert kept_for_references("\n".join(lines)) is None
        given.setdefault(each.function, set()).update(lines)
    for function, says in {
            "extract": {
                "[3] Mara, also Mum: Ines's mother.",
                "Joan's boat (a gift of Mara's): Joan sails."},
            "decide": {
                "[3] Mara: Ines's mother.", "3 and 4: Mara and Joan.",
                "[1] Monday 2026-12-07 20:00: Ines sang. (As Leo asked.)",
                "Call Ines by her name."},
            "decide_event": {
                "The event as it stands: Mara bought a flat."},
            "update_entity_profile": {
                "Ines's mother.", "Knows Joan.", "Near Joan.", "Loves Joan.",
                "[event:1] was: Mara bought a flat."},
            "update_relationship_profile": {
                "Mara and Joan.", *(f"{part}: Mara, Joan."
                                    for part in "abcd"),
                "[4] Joan: Mara's friend."}}.items():
        assert says <= given[function], (function, says - given[function])
    everything = "\n".join(each.prompt for each in run.model.calls)
    for said_of in ("Mara and Joan met.", "Mara left Joan.", "Mara rents.",
                    "Mara buys.", "Ines wants to be called Ines."):
        assert f": {said_of}" in everything, said_of


def test_a_profile_takes_the_room_of_the_text_that_it_is_given_by():
    """With the names in it, which are longer than what is stored."""
    mara = somebody(3, "Mara").entity
    mara = replace(mara, profile=replace(mara.profile, facts=to(4) * 180))
    records = [updating.new(episode(number, "x" * 400))
               for number in range(1, 99)]
    few, many = (len(updating.to_update(
        [3], None, [somebody(1), Person(mara, None), somebody(4, name)], [],
        records, limits.PROFILE, date(2026, 12, 9)).new)
        for name in ("A" * 200, "Al"))
    assert 0 < few < many < len(records)


# What a model writes.

UPDATE = Given("Someone.", {"facts": "", "state": "", "essence": ""}, 2_000,
               [["episode:31"]], somebody(3, "Mara").entity, ())
OF_TWO = UPDATE._replace(parts={**UPDATE.parts, "for_each_other": ""},
                         entity=None)
EDIT = edit("", "She rows.", "episode:31")
# A good answer of each function, that has a text in every place that may have
# one, and what checks it.
OUTPUTS = {
    "EXTRACT": (
        {"new_entities": [new("Mara", "Mum")], "episodes": [told_in(
            1, "Mara rows.", new_entities=["Mara"], mentions=["the Petrel"],
            things=[{"name": "the Petrel", "what": "a boat"}],
            named_subjects=["Mara"], other_phrasings=["She rows."],
            to="2026-12-07", **{"from": "2026-12-07"})]},
        lambda answer: wrong_with(answer, [_message(1, "I row.")], [1], (),
                                  4)),
    "DECIDE": (
        decision((None, 1, 2), relationships=[
            {"first": 1, "second": 3, "because": ["episode:1"]}]),
        lambda answer: wrong_with_decision(answer, Numbers(
            {1, 2}, (), (), {1, 3}, ()))),
    "DECIDE_EVENT": (
        {"events": [{"join": 1, "one_thing": True, "text": "She rows.",
                     "from": "2026-12-07", "to": "2026-12-07"}]},
        lambda answer: wrong_with_events(answer, {1: MADE}, 4)),
    "UPDATE_ENTITY_PROFILE": (
        {"edits": [EDIT], "name": "Mara Ro", "other_names": ["Mum"],
         "line": "A rower.", "left_out": []},
        lambda answer: wrong_with_update(answer, UPDATE)),
    "UPDATE_RELATIONSHIP_PROFILE": (
        {"edits": [EDIT], "line": "Friends.", "left_out": []},
        lambda answer: wrong_with_update(answer, OF_TWO))}


def _spoiled(held, character):
    """The answer with the character in one of its texts, for each of these in
    turn."""
    if isinstance(held, str):
        yield f"{held}{character}"
    for key, each in held.items() if isinstance(held, dict) else \
            enumerate(held) if isinstance(held, list) else ():
        for spoiled in _spoiled(each, character):
            whole = held.copy()
            whole[key] = spoiled
            yield whole


class _Gives(Model):
    """A provider that gives these, one after another, whatever it is asked,
    and keeps the prompts."""

    def __init__(self, *outputs):
        super().__init__()
        self.outputs, self.prompts = [*outputs], []

    def complete(self, function, prompt, schema, deadline, model):
        self.prompts.append(prompt)
        return Completion(self.outputs.pop(0), None, None, None)


def _asked(provider, attempts, check=lambda answer: ()):
    """What a run is given by the one way that it has to a model, of a
    function that nobody knows: there is no schema and no check but this
    one."""
    beside = SimpleNamespace(read=None, write=lambda work: None,
                             go_on=lambda: None)
    run = SimpleNamespace(number=1, at=None, count=0, done=0, total=1,
                          answered=(), waited=False, model=None)
    return Running(run, provider, beside, Lines(), "0.5.0").ask(
        "a_function_to_come", lambda reasons: reasons, {},
        lambda answer, numbers: check(answer), attempts, True)


@pytest.mark.parametrize("character", [OPENS, CLOSES])
@pytest.mark.parametrize("answer, name, place", [
    ("She {}rows.", "The answer", 5),
    ({"summary": "She rows.{}"}, "The answer.summary", 10),
    (["a", "{}"], "The answer[1]", 1),
    ({"calls": None, "records": [3, True, None, 0.5, {"a": [["b", "c{}"]]}]},
     "The answer.records[4].a[0][1]", 2),
    ({"{}": 1}, "The answer has a field whose name", 1),
    ({"a": {"b{}": []}}, "The answer.a has a field whose name", 2)])
def test_neither_character_is_taken_in_an_answer_of_any_shape_to_anything(
        answer, name, place, character):
    """It is asked for again, once all else is right with it, and the model is
    told where the character stands. No output has to look for it itself."""
    spoiled = json.loads(json.dumps(answer).replace(
        "{}", json.dumps(character)[1:-1]))
    good = json.loads(json.dumps(answer).replace("{}", ""))
    provider = _Gives(spoiled, good)
    assert _asked(provider, 2) == good
    first, second = provider.prompts
    assert first == "" and second.splitlines()[1:] == [
        f"- {name} holds U+{ord(character):04X}, character number {place} of "
        f"it, which the memory keeps for itself. Give the same words without "
        f"it."]
    with pytest.raises(Refused):
        _asked(_Gives(spoiled), 1)


def test_each_text_that_holds_one_is_told_of_in_its_order():
    provider = _Gives({"a": [to(1), "b"], "c": to(2)}, "good")
    assert _asked(provider, 2) == "good"
    assert [line.split(" holds ")[0] for line in
            provider.prompts[1].splitlines()[1:]] == [
        "- The answer.a[0]", "- The answer.c"]


def test_a_character_is_looked_for_once_all_else_is_right_with_an_answer():
    """So that what looks for one is given an answer of the shape that was
    asked for."""
    provider = _Gives(to(1), to(2), "good")
    wrong = deque([[Reason("It is too short.")], [], []])
    assert _asked(provider, 3, lambda answer: wrong.popleft()) == "good"
    assert [prompt.splitlines()[1:] for prompt in provider.prompts[:2]] == [
        [], ["- It is too short."]]
    assert provider.prompts[2].splitlines()[1].startswith(
        "- The answer holds U+E2FB")


@pytest.mark.parametrize("character", [OPENS, CLOSES])
@pytest.mark.parametrize("output", OUTPUTS)
def test_neither_character_is_taken_in_any_text_of_a_function_there_is(
        output, character):
    """Beside what its own check says of the answer, as of a time or an ID
    that is none with it."""
    answer, wrong = OUTPUTS[output]
    assert _asked(_Gives(answer), 1, wrong) == answer
    spoiled = [*_spoiled(answer, character)]
    assert spoiled
    for each in spoiled:
        with pytest.raises(Refused):
            _asked(_Gives(each), 1, wrong)


@pytest.mark.parametrize("depth", [200, 1_100, 3_000, 20_000])
def test_an_answer_of_another_type_is_refused_however_deep_it_is(depth):
    """By its schema, before anything looks for a character in it."""
    answer, wrong = OUTPUTS["DECIDE"]
    deep = []
    for _ in range(depth):
        deep = [deep]
    with pytest.raises(Refused):
        _asked(_Gives({**answer, "joins": deep}), 1, wrong)


def test_an_answer_that_holds_one_is_asked_for_again_and_nothing_is_kept(
        runs, database):
    run = runs(Model(
        answered(told_in(1, f"{to(1)} rows.")),
        answered(told_in(1, "Ines rows.")))).start()
    run.say("I row.")
    assert run.run()["state"] == "completed"
    assert [each.text for each in run.episodes()] == ["Ines rows."]
    first, second = run.model.asked
    assert first.reasons == []
    assert second.reasons[1:] == [
        "- The answer.episodes[0].text holds U+E2FB, character number 1 of "
        "it, which the memory keeps for itself. Give the same words without "
        "it."]


@pytest.mark.parametrize("before", [[], ["Ines"]])
def test_what_is_said_under_a_name_that_no_text_may_hold_is_learned(runs,
                                                                    before):
    """By a model that calls the user as the prompt does, and would be refused
    if that were such a name."""
    def by_name(asked):
        called = re.search(r"The user is (.+?)\. ", asked.prompt)[1]
        return answered(*(told_in(number, f"{called} spoke.", lasting=True)
                          for number in asked.numbers))

    run = runs(Model(otherwise=by_name, updates_otherwise=taken_in)).start()
    for name in (*before, to(1), OPENS):
        run.say("I row.", name=name)
    state = run.run()
    assert (state["state"], state["set_aside"]) == ("completed", 0)
    name = before[0] if before else "the user"
    assert {each.text for each in run.episodes()} == {f"{name} spoke."}
    assert run.memory.read_profile([name])["profile"]["facts"]


@pytest.mark.parametrize("character", [OPENS, CLOSES])
def test_neither_character_is_taken_in_what_the_agent_has_kept(memory,
                                                               character):
    """A moment, and an edit of the instructions in either half."""
    text = f"a {character}"
    memory.edit_instructions(0, added("Be brief."))
    for name, call in {
            "what": lambda: memory.keep_moment(text, "a"),
            "note": lambda: memory.keep_moment("a", text),
            "edits[0].replace": lambda: memory.edit_instructions(
                1, added(text)),
            "edits[0].find": lambda: memory.edit_instructions(
                1, [{"find": text, "replace": "b"}])}.items():
        with pytest.raises(Failure) as failure:
            call()
        assert failure.value.kind == "invalid_argument"
        assert failure.value.message.startswith(
            f"{name} holds U+{ord(character):04X}, character number 3 of it, ")
    assert memory.read_moments()["rows"] == []
    assert memory.read_instructions()["instructions"] == {
        "version": 1, "text": "Be brief."}
