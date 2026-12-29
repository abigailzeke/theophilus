"""How a stored text names somebody: a reference, what puts one into a text and
what shows it; and that neither of its two characters is taken in anything that
a model writes."""

import unicodedata

import pytest

from palace.core import answers
from palace.core.answers import (
    Given,
    Numbers,
    wrong_with,
    wrong_with_decision,
    wrong_with_events,
    wrong_with_update,
)
from palace.core.failures import Failure
from palace.core.references import CLOSES, OPENS, shown, with_references
from palace.outbound.sqlite import characters, schema
from records import somebody
from runs import Model, answered, decision, edit, new, told_in
from support import MADE, added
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


# What a model writes.

UPDATE = Given("Someone.", {"facts": "", "state": "", "essence": ""}, 2_000,
               [["episode:31"]], somebody(3, "Mara").entity, ())
OF_TWO = UPDATE._replace(parts={**UPDATE.parts, "for_each_other": ""},
                         entity=None)
EDIT = edit("", "She rows.", "episode:31")
# A good answer of each output there is, that has a text in every place that
# may have one, and what checks it.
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


def _spoiled(held, character, name="The answer"):
    """The answer with the character in one of its texts, for each of these in
    turn, beside what that is called."""
    if isinstance(held, str):
        yield f"{held}{character}", name, len(held) + 1
    for key, each in held.items() if isinstance(held, dict) else \
            enumerate(held) if isinstance(held, list) else ():
        inside = f"{name}.{key}" if isinstance(held, dict) else \
            f"{name}[{key}]"
        for spoiled, *where in _spoiled(each, character, inside):
            whole = held.copy()
            whole[key] = spoiled
            yield whole, *where


def test_there_is_an_answer_here_of_every_output_that_is_built():
    """Each is a schema of answers, so that one more is one more here."""
    assert {*OUTPUTS} == {name for name, held in vars(answers).items()
                          if name.isupper() and not name.startswith("_") and
                          isinstance(held, dict) and "properties" in held}


@pytest.mark.parametrize("character", [OPENS, CLOSES])
@pytest.mark.parametrize("output", OUTPUTS)
def test_neither_character_is_taken_in_any_text_of_an_answer(output,
                                                             character):
    """And the model is told where it stands, so that the next is without
    it."""
    answer, wrong = OUTPUTS[output]
    assert wrong(answer) == []
    spoiled = [*_spoiled(answer, character)]
    assert spoiled
    for each, name, place in spoiled:
        assert (f"{name} holds U+{ord(character):04X}, character number "
                f"{place} of it, which the memory keeps for itself. Give the "
                f"same words without it.") in [
            reason.text for reason in wrong(each)], name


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
