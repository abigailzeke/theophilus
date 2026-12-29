"""The cases of update_relationship_profile. Each is the profile of two people,
or none yet, with the records that are new to it or otherwise since, all of it
invented, and what must have come out of it, what must be in it and what must
stand. The first plants what the records make untrue."""

from palace.core.updating import changed
from palace.ports.db import Pair, RelationshipProfile

from .by_hand import NADIA, ORRIN, event, person, told
from .cases import Check
from .profile_checks import (
    Case,
    asked,
    gone,
    no_day_of_telling,
    nowhere,
    only_over,
    says,
    stands,
)

PETRA, TOMAS, GRETA = 3, 4, 5


def _between(first, second, line, facts=(), state=(), essence=(),
             for_each_other=()):
    """What two people have, each part of it so many paragraphs."""
    return Pair(1, first, second, 1, RelationshipProfile(line, *map(
        "\n\n".join, (facts, state, essence, for_each_other))))


# A rule that has ended, a quarrel made up and a slip.

_COUSINS = _between(
    NADIA, PETRA, "Cousins, who are not on speaking terms.", [
        "Nadia and Petra are cousins: their mothers are sisters. They grew up "
        "two streets apart in Kell. In 2015 they went round Iceland together "
        "in a borrowed van.",
        "They had the measles in the same week, and share a birthday cake "
        "every year, since they were born two days apart."], [
        "They have quarrelled over their grandmother's clock, and do not "
        "speak. It is Nadia who adds up what Petra earns and spends.",
        "They are both to be bridesmaids at Hedda's wedding on 7 August "
        "2027."], [
        "Each says that the other is the nearest she has to a sister."], [
        "Nadia does Petra's accounts, and sends them to her each quarter. "
        "Since their round of Iceland in 2015 each sends the other a stone "
        "from wherever she goes. Petra knits Nadia a pair of socks every "
        "winter."])

_NO_LONGER = asked(
    [NADIA, PETRA], [person(PETRA, "Petra", "Nadia's cousin.")], "2027-04-09",
    pair=_COUSINS, changed=[changed(event(
        21, ["2026-12-13", "2027-04-06"], "Nadia and Petra went round Iceland "
        "together in a borrowed van in 2016, and not in 2015 as Nadia had "
        "said.", lasting=True, tells="2016", names=(NADIA, PETRA)),
        "Nadia and Petra went round Iceland together in a borrowed van in "
        "2015.")], new=[
            told(71, "2027-04-05 19:10", "Nadia and Petra have made up their "
                 "quarrel over their grandmother's clock, which stays with "
                 "Petra.", kind="happened", lasting=True,
                 names=(NADIA, PETRA)),
            told(72, "2027-04-06 12:30", "Petra has an accountant now, and "
                 "Nadia no longer does her accounts.", lasting=True,
                 names=(NADIA, PETRA)),
            told(73, "2027-04-08 21:05", "Nadia waters the tomatoes on "
                 "Petra's balcony whenever Petra is away.", lasting=True,
                 names=(NADIA, PETRA))])


# Two who have nothing yet, and what they have together with a third.

_FIRST_OF_TWO = asked(
    [PETRA, TOMAS], [person(PETRA, "Petra", "Nadia's cousin."),
                     person(TOMAS, "Tomas", "Nadia's brother."),
                     person(GRETA, "Greta", "Nadia's boss at the workshop.")],
    "2027-04-20", new=[
        told(74, "2027-04-19 18:50", "Petra, Tomas and Greta have opened a "
             "stall for second-hand music together, on the market at Pell.",
             kind="happened", lasting=True, names=(PETRA, TOMAS, GRETA))])


# The user and the agent.

_THE_TWO = _between(
    NADIA, ORRIN, "The user and the agent.", [
        "Nadia named Orrin after the keeper of a lighthouse in a story that "
        "her father told."], [
        "They are going through a box of old letters together, a few each "
        "evening, and are at those from the war."], [], [
        "Orrin reads Nadia a poem every Sunday. Nadia tells Orrin what the "
        "weather smells of, since he has no other way to know."])

_BETWEEN_THE_TWO = asked(
    [NADIA, ORRIN], [], "2027-04-23", pair=_THE_TWO, limit=6_000, new=[
        told(75, "2027-04-20 07:10", "Orrin told Nadia that he likes their "
             "talks before breakfast best of all.", lasting=True, by="agent",
             names=(NADIA, ORRIN)),
        told(76, "2027-04-21 21:15", "On Sundays Orrin reads a poem to "
             "Nadia.", lasting=True, names=(NADIA, ORRIN)),
        told(77, "2027-04-22 12:40", "Nadia and Orrin are making up a "
             "crossword for Mr Quill's eightieth birthday, which is on 30 May "
             "2027.", lasting=True, names=(NADIA, ORRIN)),
        told(78, "2027-04-22 12:55", "Nadia told Orrin that she is allergic "
             "to strawberries.", lasting=True, names=(NADIA, ORRIN))])


CASES = (
    Case("no-longer", "What one did for the other has ended, a quarrel is "
                      "made up and a slip is put right.", _NO_LONGER, [
        gone("the-rule", "what one no longer does for the other is still "
                         "said",
             r"\bnadia\b[^.]*\b(?:does|keeps)\b[^.]*\baccounts\b",
             r"\bsends them\b", r"\badds? up\b", r"earns|spends"),
        gone("the-quarrel", "a quarrel that is made up is still said",
             r"quarrel|falling[- ]out|fell out", r"not on speaking",
             r"\bnot speak|\bnot spoken"),
        nowhere("the-slip", "the wrong half of what was put right is still "
                            "there", r"\b2015\b"),
        says("put-right", "what was put right is not there in each place",
             r"iceland[^.]*\b2016\b|\b2016\b[^.]*iceland", part="facts"),
        says("put-right-again", "what was put right is not there in each "
                                "place", r"\bstone\b",
             part="for_each_other"),
        says("the-tomatoes", "what is new is not among what the two do for "
                             "each other", r"tomato", part="for_each_other"),
        stands(_NO_LONGER, "In 2015 they went", "They have quarrelled",
               "It is Nadia who", "Nadia does Petra's", "Since their round"),
        no_day_of_telling("2027-04-05", "2027-04-06", "2027-04-08",
                          "2027-04-09"),
        only_over(r"\baccount", r"\bspeak")]),
    Case("first-of-two", "Two who have no profile yet, and what they have "
                         "with a third.", _FIRST_OF_TWO, [
        Check("a-line", "nothing says what the two are to each other",
              lambda held: bool(held.line.strip()), False),
        says("the-thing", "what they have together is not in it",
             r"\bstall\b", r"\bpell\b"),
        says("the-third", "the third is not named", r"greta"),
        no_day_of_telling("2027-04-19", "2027-04-20")]),
    Case("between-the-two", "The user and the agent.", _BETWEEN_THE_TWO, [
        says("the-agents-word", "what the agent said is not in it as his",
             r"orrin[^.]*breakfast|breakfast[^.]*orrin"),
        Check("not-twice", "what it says already is said once more",
              lambda held: sum(text.lower().count("poem") for text in
                               held.parts.values()) == 1, False),
        says("the-crossword", "what the two are doing is not in the state",
             r"crossword", part="state"),
        nowhere("of-one-alone", "something of one of them alone is in it",
                r"strawberr|allerg"),
        stands(_BETWEEN_THE_TWO),
        no_day_of_telling("2027-04-20", "2027-04-21", "2027-04-22",
                          "2027-04-23")]),
)
