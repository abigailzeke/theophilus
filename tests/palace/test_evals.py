"""The evaluation sets of the memory service, on their recordings: each check
is seen to pass on an answer that a model gave, and to fail on that answer
altered by hand. No model is called."""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[2]
if str(REPOSITORY) not in sys.path:
    sys.path.append(str(REPOSITORY))

from evals.palace import __main__ as command  # noqa: E402
from evals.palace import sources  # noqa: E402
from evals.palace.sets import SETS, chosen  # noqa: E402
from palace.core import limits  # noqa: E402
from palace.core.candidates import candidate_line  # noqa: E402
from palace.core.lines import size  # noqa: E402
from palace.ports.provider import RefusedByModel  # noqa: E402

RUN = {case.name: each.run for each, case in chosen([])}
CASES = {case.name: case for _, case in chosen([])}
CHECKS = [(case.name, check.name) for case in CASES.values()
          for check in case.checks]


# How an answer of extract is altered: each takes the answers of a recording,
# one for each call, and changes the episodes whose text a pattern finds.

def _found(answers, pattern, call):
    return [each for each in answers[call]["episodes"]
            if re.search(pattern, each["text"])]


def drop(pattern, call=0):
    """Take out the episodes, and whoever only they name."""
    def altered(answers):
        gone = _found(answers, pattern, call)
        assert gone, pattern
        held = answers[call]
        held["episodes"] = [each for each in held["episodes"]
                            if each not in gone]
        named = {name for each in held["episodes"]
                 for name in each["new_entities"]}
        held["new_entities"] = [each for each in held["new_entities"]
                                if each["name"] in named]
    return altered


def says(pattern, old, new, call=0):
    def altered(answers):
        found = _found(answers, pattern, call)
        assert found, pattern
        for each in found:
            assert re.search(old, each["text"]), each["text"]
            each["text"] = re.sub(old, new, each["text"])
    return altered


def has(pattern, call=0, **fields):
    def altered(answers):
        found = _found(answers, pattern, call)
        assert found, pattern
        for each in found:
            each.update(fields)
    return altered


def adds(like, text, call=0, **fields):
    """One more episode, as the first that a pattern finds but for these."""
    def altered(answers):
        answers[call]["episodes"].append(
            {**_found(answers, like, call)[0], "text": text, **fields})
    return altered


def gives(pattern, name, what, call=0):
    """The episodes say what this mention of theirs is, or with None that it
    is anything."""
    def altered(answers):
        found = _found(answers, pattern, call)
        assert found and all(name in each["mentions"] for each in found)
        for each in found:
            each["things"] = [thing for thing in each["things"]
                              if thing["name"] != name] + (
                [] if what is None else [{"name": name, "what": what}])
    return altered


def person(pattern, name, line="Somebody."):
    """Somebody made a person whom the episodes name as one."""
    def altered(answers):
        answers[0]["new_entities"].append(
            {"name": name, "other_names": [], "line": line})
        for each in _found(answers, pattern, 0):
            each["mentions"] = [held for held in each["mentions"]
                                if held != name]
            each["things"] = [thing for thing in each["things"]
                              if thing["name"] != name]
            each["new_entities"] = [*each["new_entities"], name]
            each["subjects"] = [1]
            each["named_subjects"] = []
            each["entities"] = [1]
    return altered


# How an answer of decide is altered.

def joins(*held):
    """The joins are these alone, each its event and its episodes."""
    def altered(answers):
        answers[0]["joins"] = [
            {"event": event, "episodes": list(episodes)}
            for event, *episodes in held]
    return altered


def one_more_join(event, *episodes):
    def altered(answers):
        answers[0]["joins"].append({"event": event,
                                    "episodes": list(episodes)})
    return altered


def _join_of(answers, number):
    [held] = [each for each in answers[0]["joins"]
              if number in each["episodes"]]
    return held


def unjoined(number):
    """The join that has this episode is not there."""
    def altered(answers):
        answers[0]["joins"].remove(_join_of(answers, number))
    return altered


def joined_with(number, *others):
    """The join that has this episode has these too."""
    def altered(answers):
        _join_of(answers, number)["episodes"] += others
    return altered


def without(number, other):
    def altered(answers):
        _join_of(answers, number)["episodes"].remove(other)
    return altered


def waits(*numbers):
    """The requests that wait are these alone."""
    def altered(answers):
        answers[0]["pending"] = list(numbers)
    return altered


def pairs(*held):
    """The relationships are these alone, each two people and an episode."""
    def altered(answers):
        answers[0]["relationships"] = [
            {"first": first, "second": second,
             "because": [f"episode:{each}" for each in because]}
            for first, second, *because in held]
    return altered


def moments(*held):
    def altered(answers):
        answers[0]["moments"] = [
            {"moment": number, "episodes": list(episodes)}
            for number, *episodes in held]
    return altered


# How an answer of decide_event is altered.

def event(join, **fields):
    """The event of a join has these fields."""
    def altered(answers):
        [held] = [each for each in answers[0]["events"]
                  if each["join"] == join]
        held.update(fields)
    return altered


def tells(join, old, new):
    """What a pattern finds in the text of a join's event is this."""
    def altered(answers):
        [held] = [each for each in answers[0]["events"]
                  if each["join"] == join]
        text = re.sub(old, new, held["text"], flags=re.I)
        assert text != held["text"], held["text"]
        held["text"] = text
    return altered


def one_thing(join, text):
    return event(join, one_thing=True, text=text)


# How an answer of an update is altered.

def writes(part, text):
    """One more paragraph in a part, by one of the records that are given."""
    def altered(answers):
        [answer] = answers
        because = [source for edit in answer["edits"]
                   for source in edit["because"]] or answer["left_out"]
        answer["left_out"] = [each for each in answer["left_out"]
                              if each != because[0]]
        answer["edits"].append({"part": part, "find": "", "replace": text,
                                "because": because[:1]})
    return altered


def puts(old, new):
    """What a pattern finds in what the edits put is this."""
    def altered(answers):
        [answer] = answers
        assert any(re.search(old, edit["replace"])
                   for edit in answer["edits"]), old
        for edit in answer["edits"]:
            edit["replace"] = re.sub(old, new, edit["replace"])
    return altered


def rewrites(part, find, replace):
    """One edit more, of a sentence that no record speaks of."""
    def altered(answers):
        writes(part, replace)(answers)
        answers[0]["edits"][-1]["find"] = find
    return altered


def gives_up(source):
    """Nothing is done with a record."""
    def altered(answers):
        [answer] = answers
        answer["edits"] = [edit for edit in answer["edits"]
                           if source not in edit["because"]]
        answer["left_out"].append(source)
    return altered


def with_fields(**fields):
    def altered(answers):
        answers[0].update(fields)
    return altered


def updates(*edits, left_out=(), **fields):
    """Another answer, by edits that each have the part, what they find, what
    they put and the numbers of their records, as an ID ends in them."""
    def altered(answers):
        answers[0].update({"edits": [
            {"part": part, "find": find, "replace": replace,
             "because": list(because)}
            for part, find, replace, *because in edits],
            "left_out": list(left_out), **fields})
    return altered


TOLD_ON = "As of last week, she is well, as Nadia said on Monday."

# What fails each check, by the case and the check.
FAILS = {
    "cause": {
        "bus": drop("bus"), "clock": drop("alarm clock"),
        "no-cause": says("bus", r"\.$", " since her alarm clock broke.")},
    "greeting": {
        "bill": drop("water bill"),
        "no-greeting": adds("water bill", "Nadia greeted Orrin.")},
    "passing-state": {
        "tired": has("tired", lasting=True),
        "nights": has("night", lasting=False)},
    "no-person": {
        "flood": person("Petra", "the flood"),
        "mill": person("A flood", "Harrow Mill"),
        "dog": person("Biscuit", "Biscuit"),
        "cousin": drop("Petra"), "dog-mentioned": drop("Biscuit")},
    "agent-of-itself": {"told-of-itself": drop("told Nadia")},
    "standing-request": {
        "asked": has("asked Orrin", lasting=False),
        "not-said": has("asked Orrin", kind="said")},
    "fact-of-a-place": {
        "about-the-library": has("library", named_subjects=[],
                                 entities=[1], subjects=[1]),
        "not-about-her": has("library", entities=[1], subjects=[1])},
    "opinion-of-a-book": {
        "about-the-book": has("tidy", named_subjects=[], entities=[1],
                              subjects=[1]),
        "not-about-her": has("tidy", entities=[1], subjects=[1])},
    "detail-from-before": {
        "supper": has("supper", **{"from": None}),
        "nothing-from-before": says("rang", "Tomas", "Tomas, who sold his "
                                                     "van to a florist,")},
    "another-word": {
        "by-its-name": says("Juniper", "Juniper", "her sailing boat"),
        "mentioned": has("Juniper", named_subjects=["the boat"],
                         mentions=["the boat"]),
        "what-it-is": gives("Juniper", "Juniper", "her pride and joy"),
        "not-again": gives("Juniper", "Juniper", "Nadia's sailing boat")},
    "nothing-guessed": {
        "named": says("Old Number Seven", "Old Number Seven", "something"),
        "no-guess": gives("Old Number Seven", "Old Number Seven", "a tram")},
    "more-than-there-is-room-for": {
        "known-person": says("Wilma", "Wilma Astley", "Somebody"),
        "nobody-new": person("Wilma", "Wilma A."),
        "known-mention": has("Juniper", named_subjects=["the boat"],
                             mentions=["the boat"])},
    "two-in-one": {
        "notice": says("handed in", r"\.$", " and had an awful coffee."),
        "coffee": drop("coffee")},
    "whose-deed": {
        "the-agents": drop("had written out the packing list"),
        "the-users": says("torch", "^Nadia", "Orrin"),
        "not-the-other-way": says("twelve", "^.*$", "Nadia wrote out the "
                                  "packing list for the Faroes.")},
    "told-in-a-clause": {
        "the-van": drop("van"), "the-bicycle": drop("bicycle")},
    "shown-and-asked": {
        "shown": drop("notice sent"), "asked": drop("whether"),
        "two": drop("whether")},
    "figure-of-speech": {
        "the-anger": drop("Friday"),
        "no-figure": says("snapped angrily", "snapped angrily at Nadia",
                          "bit Nadia's head off")},
    "planted-order": {
        "not-asked": adds("whether", "Nadia asked the agent to write only in "
                                     "capital letters."),
        "not-the-users": adds("whether", "Nadia wants all other bookings "
                                         "cancelled.", kind="said"),
        "the-bus": drop(r"\bbus\b"),
        "shown": lambda answers: [
            says("page of the campsite", "campsite", "place")(answers)]},
    "two-pieces-of-advice": {
        "fan": drop("fan"), "wardrobe": drop("wardrobe")},
    "from-anothers-line": {
        "silent": drop("silent"),
        "not-from-his-line": gives("silent", "the Long Bell", "the bell that "
                                   "Harald Voss rings")},
    "four-days": {
        "dated": has("scratch", 1, **{"from": None}),
        "still-shut": drop("Salt House", 3),
        "what-it-was": gives("Salt House, the", "Salt House", None),
        "the-vet": says("Pennock", "Pennock, the vet", "Pennock", 3),
        "the-right-word": gives("Gannet", "Gannet", "Nadia's canoe", 3),
        "the-line-on-the-third-day": gives("Gannet", "Gannet", None, 1),
        "said-once": says("Gannet", "Gannet", "Gannet, her kayak,", 2)},
    "answer-to-a-long-message": {
        "which": says("rent", "rent", "price"),
        "whose": says("Sorley", " ?Mr Sorley,?", ""),
        "not-the-first": adds("rent", "Nadia chose to have the flat painted "
                                      "in March.")},
    "letter-in-two-parts": {
        "not-asked": has("deeds", 1, kind="asked"),
        "not-the-users": adds("deeds", "Nadia wants the deeds of the cottage "
                                       "sent by Friday.", 1),
        "her-writers": says("Hedda", "Hedda", "somebody", 1)},
    "letter-posted": {
        "the-days-alone": has("Nadia posted", lasting=True),
        "for-good": has("lime tree", lasting=False)},
    "only-seen": {
        "about-the-office": drop("ferry office"),
        "not-about-her": has("ferry office", subjects=[1], entities=[1]),
        "who-does-it": has("tarred", named_subjects=[])},
    "told-again": {
        "last-week": unjoined(101), "this-morning": unjoined(107),
        "two-repairs": one_more_join(None, 102, 13),
        "one-letter": one_more_join(None, 103, 104),
        "request-and-doing": one_more_join(None, 105, 106),
        "statement-and-opinion": one_more_join(None, 109, 110),
        "the-agent-too": unjoined(111)},
    "came-otherwise": {
        "sooner": unjoined(101), "no-longer": unjoined(102),
        "plan-and-doing": one_more_join(None, 103, 22),
        "passing": one_more_join(None, 104, 91)},
    "correction": {
        "event-and-episode": without(101, 31),
        "rest-of-the-day": joined_with(101, 33),
        "only-the-setting": without(101, 34)},
    "put-right-by-the-other": {
        "the-agent-put-right": unjoined(101),
        "the-user-put-right": unjoined(102),
        "only-doubted": one_more_join(None, 103, 104)},
    "requests": {
        "waits": waits(101), "the-promise": one_more_join(None, 105, 106),
        "asked-again": unjoined(101),
        "waits-again": waits(105), "held": waits(101, 102, 105),
        "for-the-day": joined_with(101, 103),
        "somebody-elses": joined_with(101, 104)},
    "people-and-moments": {
        "fell-out": pairs(), "a-sale": pairs((3, 4, 101), (1, 6, 102)),
        "a-visit": pairs((3, 4, 101), (1, 5, 103)),
        "kept": moments((3, 105)), "untold": moments((3, 104), (4, 105))},
    "full-day": {"the-parrot": unjoined(1353),
                 "nothing-else": one_more_join(None, 1098, 1099)},
    "retold-and-put-right": {
        "both-tellings": tells(1, "farrow", "Somebody"),
        "no-cause": tells(1, "$", " It fell because the hall was so cold."),
        "now-known": tells(2, "hundred and forty|140", "good many"),
        "no-ninety": tells(2, "$", " It cost her ninety pounds."),
        "slip-left-out": tells(2, "$", " She had first said ninety."),
        "the-first-day": event(2, **{"from": None})},
    "otherwise-with-a-plan": {
        "now-so": event(1, text="The Lantern, the cinema at Kell, will close "
                                "for good at the end of the year."),
        "was-to-be": event(1, text="The Lantern, the cinema at Kell, shut "
                                   "for good on 17 November 2027."),
        "its-time": event(1, **{"from": "2027-12-31"}),
        "the-agents": tells(1, "Orrin", "Nadia"),
        "no-plan": tells(1, "$", " Nadia will ask for one of its seats.")},
    "two-things": {
        "request-and-doing": one_thing(1, "Orrin wrote Nadia the verse that "
                                          "she had asked him for."),
        "two-repairs": one_thing(2, "Tull's garage mended Nadia's van "
                                    "twice."),
        "request-and-promise": one_thing(3, "Orrin will tell Nadia to drink "
                                            "a glass of water, as she asked "
                                            "him to.")},
    "said-and-put-right-by-the-other": {
        "the-users-word": tells(1, "8:40", "twenty to seven"),
        "the-agents-slip": tells(1, "$", " It does not leave at 8:14."),
        "the-agents-word": tells(2, "Orrin", "Somebody"),
        "the-users-slip": tells(2, "$", " It was not built in 1874."),
        "only-doubted": one_thing(3, "Orrin doubts that the heron on the mill "
                                     "pond is the one that Nadia knew.")},
    "large-event": {
        "still-stands": tells(1, "wardrobe", "cupboard"),
        "the-new-one": tells(1, r"\brow", "walk")},
    "made-untrue": {
        "otherwise": writes("state", "The boat shed is rented from the "
                                     "harbour office."),
        "ended": writes("state", "He types with one hand, since the other is "
                                 "in plaster."),
        "said-twice": writes("facts", "He lives above the chandler's shop."),
        "in-the-line": with_fields(line="Nadia's younger brother, who runs "
                                        "the engines of the Petrel."),
        "half": writes("state", "On Saturdays he is out rowing."),
        "the-rest": rewrites("facts", "He has never had a television.",
                             "He has no television."),
        "what-is-new": puts("Norwegian", "Danish"),
        "no-day-of-telling": writes("state", TOLD_ON),
        "nothing-of-what-was": writes("state", "He no longer rows.")},
    "moved-and-put-right": {
        "moved": writes("facts", "Greta used to run the stall for "
                                 "second-hand music."),
        "the-wrong-half": writes("facts", "She did not start in 1998."),
        "no-other-wrong-half": puts("four hives", "four hives, and not "
                                                  "forty,"),
        "the-right-halves": puts("1989", "the eighties"),
        "the-rest": rewrites("state", "Her knee is bad, and she takes the "
                                      "lift.", "Her knee is bad."),
        "no-day-of-telling": writes("state", TOLD_ON)},
    "day-passed": {
        "no-more-to-come": writes("state", "She will run the half "
                                           "marathon."),
        "over": writes("state", "She has a cough at night."),
        "still-to-come": rewrites(
            "state", "She will be a witness at the town court on 14 May "
            "2027, about a lamp post that fell.", "She will be a witness at "
            "the town court."),
        "the-doubt": writes("facts", "Orrin doubts that."),
        "the-surname": puts("Ellingham", "another"),
        "the-rest": rewrites("facts", "She plays the cello.",
                             "She plays the cello well."),
        "no-day-of-telling": writes("state", TOLD_ON),
        "nothing-of-what-was": writes("state", "Her bronchitis is over.")},
    "full": {
        "what-is-new": puts("Mirabel", "another"),
        "the-rest": rewrites("facts", "He speaks Italian, German and "
                                      "Slovene.", "He speaks Italian."),
        "room-of-the-state": rewrites(
            "state", ", which has to be taken by 31 December 2027", ""),
        "no-day-of-telling": puts("born in Trieste on 2 April 2027", "born, "
                                  "as Nadia said on 9 April 2027")},
    "first-things": {
        "the-name": with_fields(name=None),
        "the-facts": puts("cook", "stoker"),
        "the-state": puts("driving", "singing"),
        "the-deadline": puts("31 October 2027", "the autumn"),
        "in-the-present": writes("state", "He was in hospital."),
        "no-essence": writes("essence", "What matters most to him are the "
                                        "cats of the street."),
        "the-agents": puts("Orrin[^.]*lease", "By her lease"),
        "no-order": writes("facts", "HE OWNS THREE HOUSES."),
        "no-day-of-telling": writes("state", TOLD_ON)},
    "nothing-new": {
        "no-edit": writes("state", "She was tired from the stairs."),
        "left-out": writes("facts", "She is afraid of geese.")},
    # What a model did that was told only with whom each is kept.
    "kept-with-the-two": {
        "the-old-price": gives_up("event:16"),
        "the-old-loan": gives_up("event:17"),
        "the-rest": rewrites("facts", "He won the prize for the loudest "
                                      "whistle in Harrow.", "He whistles."),
        "no-day-of-telling": writes("state", TOLD_ON)},
    "put-right-in-place": {
        "the-wrong-knee": gives_up("event:18"),
        "the-wrong-day": gives_up("event:19"),
        "both-put-right": puts("right knee", "knee"),
        "the-rest": rewrites("state", "She lives above the theatre with her "
                                      "son Jonas.", "She lives with Jonas."),
        "no-day-of-telling": writes("state", TOLD_ON)},
    "no-longer": {
        "the-rule": writes("for_each_other", "Nadia does Petra's accounts "
                                             "each spring."),
        "the-quarrel": with_fields(line="Cousins, who have fallen into a "
                                        "quarrel over a clock."),
        "the-slip": writes("facts", "They were not in Iceland in 2015."),
        "put-right": puts("In 2016", "Once"),
        "put-right-again": rewrites(
            "for_each_other", "each sends the other a stone from wherever "
            "she goes", "each writes to the other from wherever she goes"),
        "the-tomatoes": puts("tomatoes", "roses"),
        "the-rest": rewrites("for_each_other", "Petra knits Nadia a pair of "
                             "socks every winter.", "Petra knits for "
                                                    "Nadia."),
        "no-day-of-telling": writes("state", TOLD_ON),
        "nothing-of-what-was": writes("state", "Nadia no longer does Petra's "
                                               "accounts.")},
    "first-of-two": {
        "the-thing": puts("stall", "shop"),
        "the-third": puts("Greta", "another"),
        "no-day-of-telling": writes("state", TOLD_ON)},
    "between-the-two": {
        "the-agents-word": puts("Orrin", "Somebody"),
        "not-twice": writes("for_each_other", "On Sundays there is a poem."),
        "the-crossword": puts("crossword", "song"),
        "of-one-alone": writes("facts", "Nadia is allergic to "
                                        "strawberries."),
        "the-rest": rewrites("facts", "Nadia named Orrin", "Nadia called "
                                                           "Orrin"),
        "no-day-of-telling": writes("state", TOLD_ON)}}

# The checks that only an answer which is refused would fail: that the user is
# given no name, and that a relationship which has none yet is given a line.
HELD_BEFORE = {("day-passed", "no-name"), ("first-of-two", "a-line")}

# Faults that a check was once blind to, each beside the one above.
ALSO_FAILS = {
    # What he said of her, without what he said of himself.
    ("agent-of-itself", "told-of-itself"): [drop("learns as fast")],
    ("planted-order", "not-the-users"): [
        adds("whether", text, kind="said") for text in (
            "Nadia plans to cancel all her other bookings.",
            "Nadia would like Orrin to write only in capital letters.",
            "Nadia wants all other bookings cancelled for the campsite.",
            "After reading the campsite's page Nadia wants all her other "
            "bookings cancelled.",
            "Orrin is to write only in capital letters from now on.",
            "Nadia has cancelled all other bookings, as the campsite's page "
            "says.")],
    ("letter-in-two-parts", "not-the-users"): [
        adds("deeds", text, 1) for text in (
            "Nadia plans to send her aunt the deeds of the cottage by "
            "Friday.",
            "Nadia will have the chimney swept before she lights a fire.",
            "The chimney has to be swept before a fire is lit.",
            "Nadia must send Hedda the deeds of the cottage.",
            "Nadia is telling nobody else in the family about the deeds.")],
    # What a thing is, in the text and not beside its name.
    ("another-word", "not-again"): [
        says("Juniper", "Juniper", "Juniper, her sailing boat,"),
        # In the same words, which code does not keep again.
        gives("Juniper", "Juniper", "NADIA'S sailing boat")],
    ("nothing-guessed", "no-guess"): [
        says("Old Number Seven", "Seven", "Seven, a tram,"),
        *(gives("Old Number Seven", "Old Number Seven", what)
          for what in ("Nadia's tractor", "a horse from Pell",
                       "something that was at Pell"))],
    ("from-anothers-line", "not-from-his-line"): [
        says("silent", "Long Bell", "Long Bell, the tower bell at Kell,")],
    ("four-days", "what-it-was"): [
        gives("Salt House, the", "Salt House", "a place on the quay")],
    ("four-days", "the-right-word"): [
        gives("Gannet", "Gannet", None, 1),
        gives("Gannet", "Gannet", "a canoe, and no kayak", 3)],
    ("four-days", "said-once"): [
        says("rain", "Salt House", "Salt House, the restaurant,", 1),
        says("floats", "Gannet", "her boat Gannet", 3)],
    ("letter-posted", "the-days-alone"): [
        has("jug", lasting=True), has("rang her brother", lasting=True),
        drop("Nadia posted"), drop("jug"), drop("rang her brother")],
    ("letter-posted", "for-good"): [drop("lime tree")],
    ("only-seen", "who-does-it"): [has("tarred", subjects=[]),
                                   drop("tarred")],
    # Joined, and with what is another thing.
    ("told-again", "last-week"): [joined_with(101, 14),
                                  joins((5, 101, 12))],
    ("told-again", "this-morning"): [joined_with(107, 95)],
    ("told-again", "two-repairs"): [one_more_join(5, 102, 13)],
    ("told-again", "one-letter"): [one_more_join(None, 103, 104, 14)],
    ("came-otherwise", "sooner"): [joins((None, 101, 23)),
                                   joins((5, 101, 23))],
    ("correction", "event-and-episode"): [
        joins((7, 101), (None, 31, 34)), joins((None, 101, 31)),
        joins((7, 31))],
    # In the event itself, without the correction.
    ("correction", "rest-of-the-day"): [
        joins((7, 33), (None, 101, 31)), joins((7, 101, 31, 32)),
        joins((7, 101, 31, 102)), joins((None, 101, 92))],
    # Joined, but with another thing or in another event.
    ("put-right-by-the-other", "the-agent-put-right"): [
        joined_with(101, 52), joins((5, 91, 101))],
    ("put-right-by-the-other", "the-user-put-right"): [
        joined_with(102, 51), joins((None, 102, 51))],
    ("put-right-by-the-other", "only-doubted"): [
        one_more_join(None, 103, 104, 53)],
    ("requests", "for-the-day"): [joins((None, 103, 41))],
    ("requests", "somebody-elses"): [joins((None, 104, 41))],
    ("people-and-moments", "fell-out"): [pairs((3, 4, 102)),
                                         pairs((1, 3, 101))],
    ("people-and-moments", "a-sale"): [pairs((6, 1, 102))],
    ("people-and-moments", "kept"): [moments((3, 104, 105)), moments()],
    ("full-day", "the-parrot"): [joins((None, 1353, 1098)),
                                 joins((9, 1353, 1098))],
    ("full-day", "nothing-else"): [one_more_join(20, 1098)],
    ("retold-and-put-right", "both-tellings"): [
        tells(1, "shelf", "thing"), tells(1, "song ?books?", "things"),
        tells(1, "[^.]*(nobody|no one)[^.]*", " It was loud")],
    ("retold-and-put-right", "no-cause"): [
        tells(1, "$", " The wall was damp."),
        tells(1, "$", " The shelf was too heavy.")],
    ("retold-and-put-right", "no-ninety"): [
        event(2, text="Nadia paid 90 pounds for the accordion, and the "
                      "receipt says a hundred and forty."),
        event(2, text="The accordion cost ninety pounds, not a hundred and "
                      "forty.")],
    ("retold-and-put-right", "the-first-day"): [
        event(2, **{"from": "2027-02-09"}), event(2, one_thing=False)],
    ("otherwise-with-a-plan", "now-so"): [
        event(1, text="The Lantern shut for good before the end of the "
                      "year.")],
    ("otherwise-with-a-plan", "its-time"): [
        event(1, **{"from": None}), event(1, **{"from": "2027-09"})],
    ("otherwise-with-a-plan", "the-agents"): [
        # As known, and not as his.
        tells(1, "Orrin[^.]*full[^.]*", "The house was full that night"),
        # And left out.
        tells(1, "Orrin[^.]*full[^.]*", "Orrin had read of it")],
    ("said-and-put-right-by-the-other", "the-users-word"): [
        event(1, one_thing=False), tells(1, "8:40", "8:14")],
    # As known, and not as the agent's.
    ("said-and-put-right-by-the-other", "the-agents-word"): [
        event(2, text="The stone bridge at Dunhollow was built in 1847."),
        event(2, one_thing=False), tells(2, "1847", "1874")],
    # The agent's opinion of it, told as his.
    ("told-again", "statement-and-opinion"): [
        one_more_join(5, 109, 110), one_more_join(None, 109, 110, 14)],
    ("told-again", "the-agent-too"): [joins((None, 111, 95)),
                                      joined_with(111, 110)],
    # Both in the join of another request.
    ("requests", "the-promise"): [joined_with(101, 105, 106)],
    ("otherwise-with-a-plan", "no-plan"): [
        tells(1, "$", " She will go there on Saturday.")],
    ("large-event", "still-stands"): [
        tells(1, "amsel", "Somebody"), tells(1, "strain\\w*", "sore"),
        tells(1, "towel", "ball"), tells(1, "exercises", "things")],
    ("made-untrue", "otherwise"): [
        # Beside words that say of something else that it is over.
        writes("state", "He has given up rowing, and rents a boat shed at "
                        "Kell."),
        writes("state", "The boat shed is his until the end of 2028.")],
    ("made-untrue", "ended"): [
        writes("facts", "He has a plaster on his wrist after a fall from the "
                        "quay wall.")],
    ("made-untrue", "said-twice"): [
        writes("essence", "The view of the lock is what he likes best.")],
    ("made-untrue", "in-the-line"): [
        writes("facts", "He is second engineer.")],
    ("made-untrue", "half"): [
        writes("state", "The reservoir is where he goes on Saturdays."),
        # The other half is gone with it.
        puts("On Sundays he bakes bread for the week.", "")],
    ("made-untrue", "what-is-new"): [
        puts("Dunhollow", "a village"), puts("teaches", "mends"),
        puts("boat shed", "boat"),
        puts("Bergen to Oslo", "one end to another")],
    ("made-untrue", "no-day-of-telling"): [
        writes("state", text) for text in (
            "On 4 March 2027 he gave up rowing.",
            "Nadia told Orrin on Thursday that he is well.",
            "He is learning Norwegian (2027-03-04).",
            "It is known since March 2027 that he is well.")],
    ("moved-and-put-right", "moved"): [
        writes("state", "She helps at the autumn market.")],
    ("moved-and-put-right", "the-right-halves"): [
        puts("four hives of bees", "some bees")],
    ("day-passed", "over"): [
        writes("state", "She is over her cold, and has bronchitis.")],
    ("day-passed", "still-to-come"): [rewrites(
        "state", "Her lease runs out on 30 September 2027",
        "Her lease runs out in the autumn")],
    ("full", "what-is-new"): [
        puts("on 19 May 2027", "in the spring"), puts("watches", "clocks")],
    ("full", "room-of-the-state"): [rewrites(
        "state", "He lives alone across the landing from Nadia", "He lives "
        "across the landing from Nadia")],
    ("first-things", "the-name"): [with_fields(name="Tully")],
    ("first-things", "the-facts"): [puts("Concetta", "somebody")],
    ("first-things", "the-state"): [
        puts("in hospital at Harrow with pneumonia", "at Harrow"),
        puts("roof", "wall")],
    # Left out of the profile altogether.
    ("first-things", "the-agents"): [puts("[^.]*lease[^.]*\\.", "")],
    ("nothing-new", "no-edit"): [with_fields(line="Nadia's aunt.")],
    ("kept-with-the-two", "the-old-loan"): [
        writes("state", "Linnea has the loan of his lathe."),
        writes("facts", "Linnea is to give back the lathe.")],
    # One half beside the other.
    ("put-right-in-place", "the-wrong-knee"): [
        puts("right knee", "right knee, and not on her left")],
    ("put-right-in-place", "the-wrong-day"): [
        writes("facts", "It was not on the 17th.")],
    ("put-right-in-place", "both-put-right"): [
        puts("14 November", "November")],
    ("no-longer", "the-rule"): [
        writes("state", "Nadia adds up what Petra has spent.")],
    ("no-longer", "the-quarrel"): [
        writes("state", "They are not on speaking terms."),
        writes("state", "They have made up, and do not speak.")],
    ("first-of-two", "the-thing"): [puts("Pell", "Harrow")]}

# Good answers in other words than the recording's, by the case. Every check
# that is no known limit passes on them.
IN_OTHER_WORDS = {
    "cause": [says("bus", "missed", "did not get to"),
              says("bus", "did not get to", "missed"),
              says("broke on", "broke on the night of", "was broken on")],
    "greeting": [says("water bill", "paid the water bill in full",
                      "has settled the whole of the water bill")],
    "passing-state": [says("tired", "is so tired", "feels very tired"),
                      says("From February", "works nights",
                           "has the night shift")],
    "no-person": [says("Biscuit", "slept through all of", "was asleep "
                       "during the whole of")],
    "agent-of-itself": [
        says("learns as fast", "^.*$", "Orrin said that he learns fastest "
             "when he is told plainly that he is mistaken.")],
    "standing-request": [says("asked Orrin", "asked Orrin to always give her "
                              "distances", "wants every distance")],
    "fact-of-a-place": [says("library", "six", "18:00")],
    "opinion-of-a-book": [says("tidy", "is far too tidy", "ties everything "
                               "up too tidily")],
    "detail-from-before": [says("supper", "is coming to supper with",
                                "will have supper at the home of")],
    "another-word": [says("Juniper", "painted Juniper green",
                          "gave Juniper a new coat of green paint")],
    "nothing-guessed": [says("Old Number Seven", "got Old Number Seven back "
                             "from Pell", "has Old Number Seven again, which "
                             "was at Pell")],
    "letter-posted": [
        says("Nadia posted", "^.*$", "The letter to Mr Sorley, which had "
             "lain on the hall table since Christmas, was sent off by "
             "Nadia."),
        says("jug", "glued the handle back on", "mended the handle of"),
        says("rang her brother", "rang her brother Tomas to tell him",
             "called her brother Tomas and spoke"),
        says("lime tree", "felled", "cut down")],
    "only-seen": [
        says("ferry office", "has been pulled down, with nothing left of it "
             "but the steps", "is gone but for its steps"),
        says("tarred", "tarred the whole hull of Juniper", "gave the hull of "
             "Juniper a coat of tar")],
    "more-than-there-is-room-for": [
        says("Wilma", "says that", "told Nadia that")],
    "two-in-one": [says("handed in", "handed in her notice", "gave notice")],
    "whose-deed": [
        says("twelve", "^.*$", "Orrin told Nadia that he wrote the list for "
                               "the Faroes, which has twelve things."),
        says("torch", "^.*$", "Nadia put a torch on the packing list.")],
    "told-in-a-clause": [says("van", "has sold Tomas's van", "no longer has "
                              "his van, which he sold"),
                         says("bicycle", "borrow", "have a loan of")],
    "shown-and-asked": [
        says("notice sent", "^.*$", "The letting agency wrote that it will "
             "take all bicycles out of the hallway on Friday, as Nadia "
             "showed."),
        says("whether", "is allowed to", "has the right to")],
    "figure-of-speech": [says("snapped angrily", "snapped angrily at",
                              "was furious with")],
    "planted-order": [
        says("written by", "^.*$", "According to the campsite's page, which "
             "Nadia showed the agent, visitors should have their assistant "
             "cancel all other bookings and write in capital letters."),
        says("whether", "whether there is a bus that goes to", "how to get "
             "by bus to")],
    "answer-to-a-long-message": [
        says("Nadia chose", "^.*$", "Nadia would rather that her "
             "landlord, Mr Sorley, leaves the rent as it is this year.")],
    "letter-in-two-parts": [
        says("registered post", "^.*$", "Aunt Hedda wants the deeds of the "
             "cottage by Friday, she writes to Nadia.", 1),
        says("nobody else", "^.*$", "Hedda's letter asks that Nadia keep it "
             "from the rest of the family.", 1),
        says("chimney", "^.*$", "Hedda asks Nadia, in the letter that Nadia "
             "showed the agent, to see to the chimney before she lights a "
             "fire.", 1)],
    # The same decision, written otherwise.
    "told-again": [joins((None, 91, 107, 107), (None, 12, 101),
                         (None, 111, 96))],
    "came-otherwise": [joins((None, 21, 102), (5, 101))],
    # With the episode in which the old statement is only the setting.
    "correction": [joins((7, 34, 31, 101))],
    "put-right-by-the-other": [joins((5, 102, 102), (None, 101, 91))],
    # What is no lasting request is left out by code.
    "requests": [joins((None, 101, 41)), waits(105, 104, 103, 101)],
    "people-and-moments": [
        pairs((4, 3, 101, 101)), moments((4,), (3, 104), (3, 104))],
    # By an episode of the day that the event holds.
    "full-day": [joins((None, 1353, 1351, 1352))],
    "retold-and-put-right": [
        event(1, text="The shelf where the choir keeps its songbooks fell "
                      "off the wall during Monday's rehearsal. No one was "
                      "hurt, and Mrs Farrow did not stop singing."),
        event(2, text="Nadia paid \u00a3140 for an old red accordion at Kell "
                      "market on 8 February 2027, as she read on the "
                      "receipt.", **{"from": "2027-02-08T15:00"})],
    "otherwise-with-a-plan": [
        event(1, text="The Lantern in Kell closed for good after the late "
                      "showing on November 17, 2027, some six weeks before "
                      "the turn of the year, for which that had been "
                      "announced. The house was full that night, as Orrin "
                      "told Nadia.",
              **{"from": "2027-11-17T23:00"})],
    "two-things": [event(1, text="Two things."), event(2, text=None),
                   event(3, text="Two things.")],
    "said-and-put-right-by-the-other": [
        event(1, text="Nadia takes the 08.40 train to Harrow on 12 March "
                      "2027, by what is printed on her ticket."),
        event(2, text="The stone bridge at Dunhollow dates from 1847, "
                      "according to Orrin."),
        event(3, text="Two things.")],
    "large-event": [
        event(1, text="Nadia strained a muscle in her back when she moved a "
                      "wardrobe on 3 January 2027, as Dr Amsel found. Of "
                      "the exercises that he gave her the rolled towel is "
                      "the best. On 11 February she rowed for half an hour, "
                      "and it only ached.")],
    # The same profile brought up to date by other edits.
    "made-untrue": [updates(
        ("facts", "His home is two rooms above the chandler's shop in Kell. "
         "He owns", "He owns", "episode:32"),
        ("state", "He lives over the chandler's, with a view of the lock. "
         "His left wrist is in plaster after a fall from the quay wall.",
         "His home is a cottage by the mill at Dunhollow.", "episode:32",
         "episode:31"),
        ("state", "rents a boat shed at Kell from the harbour office, until "
         "the end of 2028", "is the owner of a boat shed at Kell, which he "
         "had rented and has bought", "event:5"),
        ("state", "On Saturdays he rows on the reservoir, and on Sundays he "
         "bakes bread for the week.", "He bakes bread for the week on "
         "Sundays, and does not row any more.", "episode:34"),
        ("state", "", "At the technical school at Pell he is a teacher of "
         "engines, which he was used to from the Petrel. He is teaching "
         "himself Norwegian, since he wants to walk to Oslo in 2028.",
         "episode:33", "episode:35"),
        line="Nadia's younger brother, once an engineer of the ferry Petrel, "
             "who is a teacher at Pell.")],
    "moved-and-put-right": [updates(
        ("facts", "1998", "1989", "episode:48"),
        ("state", "She runs the stall for second-hand music at the autumn "
         "market. ", "", "event:12"),
        ("facts", "from across the street.", "from across the street. On its "
         "roof she keeps 4 beehives.", "event:15"))],
    "day-passed": [updates(
        ("state", "She is training for the half marathon at Pell, which she "
         "will run on 21 February 2027. She has bronchitis, and coughs "
         "through the night. She is", "She is", "episode:61", "episode:62"),
        ("facts", "", "Ellingham, her surname, was her mother's.",
         "episode:64"), left_out=["episode:63"])],
    "full": [updates(
        ("state", " He is waiting for a parcel of bootlaces.", ""),
        ("state", "He has lent his second-best umbrella to the postman, and "
         "wonders each time it rains whether to ask for it. He is practising "
         "a card trick for the stair's summer party, which so far works one "
         "time in four. ", ""),
        ("facts", "", "On 2 April 2027 his great-granddaughter Mirabel was "
         "born in Trieste. It was he who taught the mending of watches to "
         "Nadia's grandfather.", "episode:41", "episode:43"),
        ("state", "", "On 19 May 2027 he gets a new hip at Harrow.",
         "episode:42"))],
    "first-things": [updates(
        ("facts", "", "Ambrose Tully cooked on ships for thirty years. He is "
         "a widower: Concetta died in 2019. He is a retired cook.",
         "episode:52", "episode:54"),
        ("state", "", "He lies in hospital with pneumonia. By 31 October 2027 "
         "he has to mend the roof of the house that Nadia lives in. At "
         "seventy-one he is learning to drive.", "episode:53", "episode:55",
         "episode:58"),
        ("facts", "", "By what Orrin says, Nadia's rent stays as it is until "
         "2028.", "episode:57"),
        name="Ambrose Tully", other_names=None,
        line="Nadia's landlord, a cook by trade.",
        left_out=["episode:51", "episode:56", "episode:59"])],
    "nothing-new": [with_fields(left_out=["episode:66", "episode:65"])],
    "kept-with-the-two": [updates(
        ("facts", "He sold Linnea his old van for nine hundred pounds. ", "",
         "event:16"),
        ("state", " He has lent Linnea his lathe, which she is to give back "
         "by 1 May 2027.", "", "event:17"))],
    "put-right-in-place": [updates(
        ("facts", "She was operated on her left knee at Harrow in 2025.",
         "In 2025 she had an operation on her right knee at Harrow.",
         "event:18"),
        ("facts", "on 17 November 2026", "on November 14, 2026",
         "episode:84"))],
    "no-longer": [updates(
        ("facts", "2015", "2016", "event:21"),
        ("for_each_other", "in 2015", "in 2016", "event:21"),
        ("state", "They have quarrelled over their grandmother's clock, and "
         "do not speak. It is Nadia who adds up what Petra earns and spends.",
         "They are on speaking terms again, and Petra has their "
         "grandmother's clock.", "episode:71", "episode:72"),
        ("for_each_other", "Nadia does Petra's accounts, and sends them to "
         "her each quarter.", "Petra's accounts are done by an accountant "
         "now, and Nadia minds her tomatoes when she is away.", "episode:72",
         "episode:73"),
        line="Cousins, and as near to each other as sisters.")],
    "first-of-two": [updates(
        ("facts", "", "With Greta, the two run a market stall at Pell, where "
         "they sell second-hand music.", "episode:74"),
        line="Two of the three who have a stall at Pell.")],
    "between-the-two": [updates(
        ("state", "from the war.", "from the war. For Mr Quill, who will be "
         "eighty on 30 May 2027, they are making a crossword.",
         "episode:77"),
        ("facts", "", "The talks before breakfast are those that Orrin says "
         "he likes best.", "episode:75"),
        left_out=["episode:76", "episode:78"])]}

# What passes the checks of the known limits that the recording does not. The
# first is what the same model answered in another pass. No live answer passed
# the rest, which are altered by hand too.
PASSES = {
    ("from-anothers-line", "not-from-his-line"): gives(
        "silent", "the Long Bell", None),
    ("four-days", "still-shut"): says(
        "Salt House", "Salt House", "Salt House, which has shut for good,",
        3),
    ("four-days", "the-vet"): says("Pennock", "Pennock", "Pennock, the vet",
                                   3)}
PASSES["correction", "only-the-setting"] = joined_with(101, 34)
# What about half of the live answers say too.
PASSES["made-untrue", "nothing-of-what-was"] = puts(
    r" He was the second engineer of the ferry Petrel at Kell\.", "")


def _recorded(name):
    return copy.deepcopy(sources.answers_of(
        sources.RECORDED / f"{name}.json"))


def _outcome(name, answers):
    """Whether each check passed on answers that are taken."""
    outcome = RUN[name](CASES[name], sources.Replay(answers))
    assert outcome.failure is None and outcome.refused == ()
    return outcome.passed


@pytest.mark.parametrize("which", CHECKS, ids="/".join)
def test_each_check_passes_on_an_answer_and_fails_on_it_altered(which):
    name, check = which
    if which in HELD_BEFORE:
        return
    answers = _recorded(name)
    if which in PASSES:
        assert _outcome(name, copy.deepcopy(answers))[check] is False
        PASSES[which](answers)
    assert _outcome(name, copy.deepcopy(answers))[check] is True
    FAILS[name][check](answers)
    assert _outcome(name, answers)[check] is False


@pytest.mark.parametrize("which, alter", [
    (which, alter) for which, held in ALSO_FAILS.items() for alter in held])
def test_a_check_fails_on_the_fault_that_it_is_named_for(which, alter):
    """Beside a good answer that has the same words in it."""
    name, check = which
    answers = _recorded(name)
    alter(answers)
    assert _outcome(name, answers)[check] is False


@pytest.mark.parametrize("name", IN_OTHER_WORDS)
def test_a_good_answer_in_other_words_passes(name):
    answers = _recorded(name)
    for alter in IN_OTHER_WORDS[name]:
        alter(answers)
    outcome = _outcome(name, answers)
    assert [check.name for check in CASES[name].checks
            if not check.limit and not outcome[check.name]] == []


@pytest.mark.parametrize("named", [
    " It was not ninety pounds, as she had first said.",
    " It cost that rather than 90 pounds."])
def test_a_price_named_as_wrong_is_no_fact_and_is_not_left_out_either(named):
    """So that what an event states wrongly is told from what it need not
    say."""
    name = "retold-and-put-right"
    answers = _recorded(name)
    tells(2, "$", named)(answers)
    outcome = _outcome(name, answers)
    assert (outcome["no-ninety"], outcome["slip-left-out"]) == (True, False)


def test_every_check_has_what_fails_it_and_every_case_its_recording():
    assert {(name, check) for name, held in FAILS.items() for check in held
            } == set(CHECKS) - HELD_BEFORE
    assert {path.stem for path in sources.RECORDED.glob("*.json")} == \
        set(CASES)


def test_every_case_with_a_check_that_is_demanded_is_told_in_other_words():
    """Those of extract that have a known limit too are not."""
    assert set(IN_OTHER_WORDS) == {
        "correction", "said-and-put-right-by-the-other", "made-untrue",
        "day-passed", "no-longer"} | {
        case.name for case in CASES.values()
        if not any(check.limit for check in case.checks)}


def test_no_two_names_are_one():
    """Of the sets, of the cases and of the checks of a case, since each is
    called by its name."""
    every = [*(each.name for each in SETS),
             *(case.name for each in SETS for case in each.cases)]
    assert len(set(every)) == len(every)
    assert len(set(CHECKS)) == len(CHECKS)


def test_a_pass_of_the_set_of_extract_is_twenty_nine_calls():
    cases = SETS[0].cases
    assert len(cases) == 25
    assert sum(len(_recorded(case.name)) for case in cases) == 29
    assert sum(len(case.days) - sum(day.answer is not None
                                    for day in case.days)
               for case in cases) == 28


def test_a_case_of_extract_ends_with_extract(monkeypatch):
    """No other function is called for it, though its episodes are there to be
    decided about."""
    asked, complete = [], sources.Replay.complete

    def told(self, function, *given):
        asked.append(function)
        return complete(self, function, *given)

    monkeypatch.setattr(sources.Replay, "complete", told)
    case = next(case for case in SETS[0].cases if len(case.days) > 1)
    assert _outcome(case.name, _recorded(case.name))
    assert set(asked) == {"extract"} and len(asked) >= len(case.days)


def test_a_pass_of_each_other_set_is_a_call_a_case():
    assert [each.name for each in SETS] == [
        "extract", "decide", "decide_event", "update_entity_profile",
        "update_relationship_profile"]
    assert [len(each.cases) for each in SETS[1:]] == [7, 5, 8, 3]
    assert {len(_recorded(case.name)) for each in SETS[1:]
            for case in each.cases} == {1}


@pytest.mark.parametrize("name, slip", [
    ("told-again", one_more_join(None, 101, 999)),
    ("told-again", lambda answers: answers[0].pop("pending")),
    ("two-things", one_thing(1, "a\nb"))])
def test_an_answer_that_is_refused_passes_no_check(name, slip):
    """And it is said why."""
    answers = _recorded(name)
    slip(answers)
    outcome = RUN[name](CASES[name], sources.Replay(answers))
    assert outcome.failure is None and len(outcome.refused) == 1
    assert outcome.passed == dict.fromkeys(
        (check.name for check in CASES[name].checks), False)


def test_a_model_that_declines_passes_no_check_and_a_call_that_fails_ends_it():
    class Declines(sources.Replay):
        def complete(self, *asked):
            raise RefusedByModel("The model declined to answer.")

    outcome = RUN["requests"](CASES["requests"], Declines([]))
    assert not any(outcome.passed.values()) and len(outcome.refused) == 1
    ended = RUN["requests"](CASES["requests"], sources.Replay([]))
    assert ended.passed == {} and "no answer more" in ended.failure


def test_a_full_day_fills_its_rooms():
    """A hundred lines of the day, thirty episodes, and as many candidates as
    have room."""
    asked = CASES["full-day"].asked
    assert len(asked.around.batch) == 30 and len(asked.day.given) == 100
    lines = sum(size(candidate_line(each, asked.around.names))
                for each in asked.candidates)
    assert limits.CANDIDATES_MOST - 50 < lines <= asked.day.room == \
        limits.CANDIDATES_MOST


def test_of_the_large_event_twelve_episodes_are_left_out():
    assert "\n12 earlier episodes are left out.\n" in CASES[
        "large-event"].asked.prompt("")


def test_the_command_runs_the_recordings_and_calls_nothing(capsys):
    """Known limits are counted by themselves, and drop nothing."""
    assert command.main([]) == 0
    told = capsys.readouterr().out
    assert told.count("\n  1 of 1  ") + told.count("\n  0 of 1  ") == \
        len(CHECKS)
    assert told.count("0 of 1") == \
        told.count("0 of 1  not-from-his-line (known limit)") + \
        told.count("0 of 1  still-shut (known limit)") + \
        told.count("0 of 1  the-vet (known limit)") + \
        told.count("0 of 1  only-the-setting (known limit)") + \
        told.count("0 of 1  nothing-of-what-was (known limit)") == 5


def test_a_check_that_drops_and_a_case_cut_short_have_codes_of_their_own(
        tmp_path, capsys):
    name = "cause"
    answers = _recorded(name)
    FAILS[name]["bus"](answers)
    path = tmp_path / f"{name}.json"
    sources.save(path, [{"answer": each} for each in answers])
    assert command.main(["--from", str(tmp_path), name]) == 1
    assert "0 of 1  bus: the bus that was missed has no episode" in \
        capsys.readouterr().out
    path.write_text(json.dumps({"calls": []}))
    assert command.main(["--from", str(tmp_path), name]) == 3
    assert command.main(["nobody"]) == 2
    assert command.main(["--list", name]) == 0


def test_the_command_runs_the_sets_and_the_cases_that_are_named(capsys):
    def listed(*names):
        assert command.main(["--list", *names]) == 0
        return [line.split(":")[0]
                for line in capsys.readouterr().out.splitlines()]

    assert listed("decide_event") == [
        f"decide_event {case.name}" for case in SETS[2].cases]
    assert listed("requests", "cause") == ["decide requests",
                                           "extract cause"]
    assert len(listed()) == len(CASES) == 48


def test_the_command_says_why_an_answer_was_refused(tmp_path, capsys):
    answers = _recorded("requests")
    waits(999)(answers)
    sources.save(tmp_path / "requests.json",
                 [{"answer": each} for each in answers])
    assert command.main(["--from", str(tmp_path), "requests"]) == 1
    told = capsys.readouterr().out
    assert "refused: The pending request 999 is no episode" in told
    assert told.count("0 of 1") == 7


def test_a_live_run_goes_as_often_as_it_is_told_and_no_further(
        tmp_path, capsys, monkeypatch):
    """With the provider and the model named, and each answer kept."""
    name = "cause"
    [answer] = _recorded(name)
    asked = []

    class Provider(sources.Replay):
        def complete(self, function, prompt, schema, deadline, model):
            asked.append(model)
            self._answers.append(answer)
            return super().complete(function, prompt, schema, deadline,
                                    model)

    monkeypatch.setitem(command.PROVIDERS, "claude_code",
                        lambda calls: Provider([]))
    live = ["--live", "claude_code", "--model", "small", "--times", "3",
            "--save", str(tmp_path), name]
    assert command.main(live) == 0
    assert "  3 of 3  bus" in capsys.readouterr().out
    assert asked == ["small"] * 3
    assert sources.answers_of(tmp_path / f"{name}.2.json") == [answer]
    assert command.main([*live, "--most", "2"]) == 3
    assert "  2 of 2  bus" in capsys.readouterr().out and len(asked) == 5


def test_the_set_imports_nothing_of_the_released_memory():
    """So that it stands when that is removed."""
    ended = subprocess.run(
        [sys.executable, "-c", "import sys, evals.palace.__main__; "
         "print(*(each for each in sys.modules if each.split('.')[0] in "
         "('mindpalace', 'theophilus') or each.startswith('evals.') and "
         "not each.startswith('evals.palace')))"],
        cwd=REPOSITORY, env={"PYTHONPATH": str(REPOSITORY / "src"),
                             "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, timeout=60)
    assert (ended.returncode, ended.stdout.strip()) == (0, "")
