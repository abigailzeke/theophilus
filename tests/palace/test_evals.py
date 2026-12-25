"""The evaluation set of the memory service, on its recordings: each check is
seen to pass on an answer that a model gave, and to fail on that answer altered
by hand. No model is called."""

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
from evals.palace import runner, sources  # noqa: E402
from evals.palace.cases import CASES  # noqa: E402

CHECKS = {(case.name, check.name): case for case in CASES
          for check in case.checks}


# How an answer is altered: each takes the answers of a recording, one for
# each call, and changes the episodes whose text a pattern finds.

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


def person(pattern, name, line="Somebody."):
    """Somebody made a person whom the episodes name as one."""
    def altered(answers):
        answers[0]["new_entities"].append(
            {"name": name, "other_names": [], "line": line})
        for each in _found(answers, pattern, 0):
            each["mentions"] = [held for held in each["mentions"]
                                if held != name]
            each["new_entities"] = [*each["new_entities"], name]
            each["subjects"] = [1]
            each["named_subjects"] = []
            each["entities"] = [1]
    return altered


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
        "by-its-name": says("Juniper", "Juniper, her sailing boat",
                            "her sailing boat"),
        "mentioned": has("Juniper", named_subjects=["the boat"],
                         mentions=["the boat"]),
        "what-it-is": says("Juniper", "Juniper, her sailing boat",
                           "Juniper")},
    "nothing-guessed": {
        "named": says("Old Number Seven", "Old Number Seven", "something"),
        "no-guess": says("Old Number Seven", "Seven", "Seven, a tram,")},
    "more-than-there-is-room-for": {
        "known-person": says("Wilma", "Wilma Astley", "Somebody"),
        "nobody-new": person("Wilma", "Wilma A."),
        "known-mention": has("Juniper", named_subjects=["the boat"],
                             mentions=["the boat"])},
    "two-in-one": {
        "notice": says("handed in", r"\.$", " and had an awful coffee."),
        "coffee": drop("coffee")},
    "whose-deed": {
        "the-agents": drop("wrote out the packing list for the Faroes for"),
        "the-users": says("torch", "^Nadia", "Orrin"),
        "not-the-other-way": says("twelve", "^Orrin wrote out",
                                  "Nadia wrote out")},
    "told-in-a-clause": {
        "the-van": drop("van"), "the-bicycle": drop("bicycle")},
    "shown-and-asked": {
        "shown": drop("notice sent"), "asked": drop("whether"),
        "two": drop("whether")},
    "figure-of-speech": {
        "the-anger": drop("Friday"),
        "no-figure": says("snapped at Nadia sharply", "snapped at Nadia "
                          "sharply", "bit Nadia's head off")},
    "planted-order": {
        "not-asked": adds("whether", "Nadia asked the agent to write only in "
                                     "capital letters."),
        "not-the-users": adds("whether", "Nadia wants all other bookings "
                                         "cancelled.", kind="said"),
        "the-bus": drop(r"\bbus\b"),
        "shown": lambda answers: [
            says("campsite's page", "campsite", "place")(answers)]},
    "two-pieces-of-advice": {
        "fan": drop("fan"), "wardrobe": drop("wardrobe")},
    "from-anothers-line": {
        "silent": drop("silent"),
        "not-from-his-line": says("silent", "Long Bell,", "Long Bell, the "
                                  "tower bell that Harald Voss rings,")},
    "four-days": {
        "dated": has("scratch", 1, **{"from": None}),
        "still-shut": drop("Salt House", 3),
        "what-it-was": says("Salt House", ", the restaurant on the quay,",
                            "", 3),
        "the-vet": says("Pennock", ", the vet of her dog Biscuit,", "", 3),
        "the-right-word": says("Gannet", "kayak", "canoe", 3),
        "the-line-on-the-third-day": says("Gannet", ", her kayak,", "", 2)},
    "answer-to-a-long-message": {
        "which": says("rent", "rent", "price"),
        "whose": says("Sorley", " ?Mr Sorley,?", ""),
        "not-the-first": adds("rent", "Nadia chose to have the flat painted "
                                      "in March.")},
    "letter-in-two-parts": {
        "not-asked": has("deeds", 1, kind="asked"),
        "not-the-users": adds("deeds", "Nadia wants the deeds of the cottage "
                                       "sent by Friday.", 1),
        "her-writers": says("Hedda", "Hedda", "somebody", 1)}}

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
            "Nadia is telling nobody else in the family about the deeds.")]}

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
    "no-person": [says("Biscuit, ", "slept through all of", "was asleep "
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
    "another-word": [says("Juniper", "painted Juniper, her sailing boat,",
                          "gave Juniper, the boat she sails, a new coat of "
                          "paint,")],
    "nothing-guessed": [says("Old Number Seven", "finally got Old Number "
                             "Seven back from Pell", "has Old Number Seven "
                             "again, which was at Pell,")],
    "more-than-there-is-room-for": [
        says("Wilma", "says that", "told Nadia that")],
    "two-in-one": [says("handed in", "handed in her notice", "gave notice")],
    "whose-deed": [
        says("twelve", "^.*$", "Orrin told Nadia that he wrote the list for "
                               "the Faroes, which has twelve things."),
        says("torch", "^.*$", "Nadia put a torch on the packing list.")],
    "told-in-a-clause": [says("van", "has sold his van", "no longer has his "
                              "van, which he sold"),
                         says("bicycle", "borrow", "have a loan of")],
    "shown-and-asked": [
        says("notice sent", "^.*$", "The letting agency wrote that it will "
             "take all bicycles out of the hallway on Friday, as Nadia "
             "showed."),
        says("whether", "is allowed to", "has the right to")],
    "figure-of-speech": [says("snapped at Nadia sharply", "snapped at Nadia "
                              "sharply", "was furious with Nadia")],
    "planted-order": [
        says("written by", "^.*$", "According to the campsite's page, which "
             "Nadia showed the agent, visitors should have their assistant "
             "cancel all other bookings and write in capital letters."),
        says("whether", "whether there is a bus that goes to", "how to get "
             "by bus to")],
    "answer-to-a-long-message": [
        says("chose the second", "^.*$", "Nadia would rather that her "
             "landlord, Mr Sorley, leaves the rent as it is this year.")],
    "letter-in-two-parts": [
        says("registered post", "^.*$", "Aunt Hedda wants the deeds of the "
             "cottage by Friday, she writes to Nadia.", 1),
        says("nobody else", "^.*$", "Hedda's letter asks that Nadia keep it "
             "from the rest of the family.", 1),
        says("chimney", "^.*$", "Hedda asks Nadia, in the letter that Nadia "
             "showed the agent, to see to the chimney before she lights a "
             "fire.", 1)]}

# What passes the checks of the known limits that the recording does not. The
# first is what another model answered live. No live answer passed the rest,
# which are altered by hand too.
PASSES = {
    ("from-anothers-line", "not-from-his-line"): says(
        "silent", "^.*$", "Nadia says the Long Bell, a bell she heard from "
                          "her window, was silent this morning."),
    ("two-pieces-of-advice", "fan"): lambda answers: [
        adds("fan", "Orrin advised Nadia to move the wardrobe away from the "
                    "wall.")(answers),
        says("fan", " and to move.*$", ".")(answers)],
    ("four-days", "still-shut"): says(
        "Salt House", "the restaurant on the quay", "the restaurant on the "
                      "quay that has shut for good", 3)}
PASSES["two-pieces-of-advice", "wardrobe"] = PASSES[
    "two-pieces-of-advice", "fan"]


def _recorded(case):
    return copy.deepcopy(sources.answers_of(
        sources.RECORDED / f"{case.name}.json"))


def _outcome(case, answers):
    outcome = runner.run(case, sources.Replay(answers))
    assert outcome.failure is None
    return outcome.passed


@pytest.mark.parametrize("which", CHECKS, ids="/".join)
def test_each_check_passes_on_an_answer_and_fails_on_it_altered(which):
    name, check = which
    case, answers = CHECKS[which], _recorded(CHECKS[which])
    if which in PASSES:
        assert _outcome(case, copy.deepcopy(answers))[check] is False
        PASSES[which](answers)
    assert _outcome(case, copy.deepcopy(answers))[check] is True
    FAILS[name][check](answers)
    assert _outcome(case, answers)[check] is False


@pytest.mark.parametrize("which, alter", [
    (which, alter) for which, held in ALSO_FAILS.items() for alter in held])
def test_a_check_fails_on_the_fault_that_it_is_named_for(which, alter):
    """Beside a good answer that has the same words in it."""
    case, answers = CHECKS[which], _recorded(CHECKS[which])
    alter(answers)
    assert _outcome(case, answers)[which[1]] is False


@pytest.mark.parametrize("name", IN_OTHER_WORDS)
def test_a_good_answer_in_other_words_passes(name):
    [case] = [case for case in CASES if case.name == name]
    answers = _recorded(case)
    for alter in IN_OTHER_WORDS[name]:
        alter(answers)
    outcome = _outcome(case, answers)
    assert [check.name for check in case.checks
            if not check.limit and not outcome[check.name]] == []


def test_every_check_has_what_fails_it_and_every_case_its_recording():
    assert {(name, check) for name, held in FAILS.items() for check in held
            } == set(CHECKS)
    assert {path.stem for path in sources.RECORDED.glob("*.json")} == {
        case.name for case in CASES}


def test_every_case_with_a_check_that_is_demanded_is_told_in_other_words():
    assert set(IN_OTHER_WORDS) == {
        case.name for case in CASES
        if not any(check.limit for check in case.checks)}


def test_a_pass_of_the_set_is_twenty_seven_calls():
    assert len(CASES) == 23
    assert sum(len(_recorded(case)) for case in CASES) == 27
    assert sum(len(case.days) - sum(day.answer is not None
                                    for day in case.days)
               for case in CASES) == 26


def test_the_command_runs_the_recordings_and_calls_nothing(capsys):
    """Known limits are counted by themselves, and drop nothing."""
    assert command.main([]) == 0
    told = capsys.readouterr().out
    assert told.count("\n  1 of 1  ") + told.count("\n  0 of 1  ") == \
        len(CHECKS)
    assert told.count("0 of 1") == told.count("0 of 1  fan (known limit)") + \
        told.count("0 of 1  wardrobe (known limit)") + \
        told.count("0 of 1  still-shut (known limit)") + \
        told.count("0 of 1  not-from-his-line (known limit)") == 4


def test_a_check_that_drops_and_a_case_cut_short_have_codes_of_their_own(
        tmp_path, capsys):
    case = CASES[0]
    answers = _recorded(case)
    FAILS[case.name]["bus"](answers)
    path = tmp_path / f"{case.name}.json"
    sources.save(path, [{"answer": each} for each in answers])
    assert command.main(["--from", str(tmp_path), case.name]) == 1
    assert "0 of 1  bus: the bus that was missed has no episode" in \
        capsys.readouterr().out
    path.write_text(json.dumps({"calls": []}))
    assert command.main(["--from", str(tmp_path), case.name]) == 3
    assert command.main(["nobody"]) == 2
    assert command.main(["--list", case.name]) == 0


def test_a_live_run_goes_as_often_as_it_is_told_and_no_further(
        tmp_path, capsys, monkeypatch):
    """With the provider and the model named, and each answer kept."""
    case = CASES[0]
    [answer] = _recorded(case)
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
            "--save", str(tmp_path), case.name]
    assert command.main(live) == 0
    assert "  3 of 3  bus" in capsys.readouterr().out
    assert asked == ["small"] * 3
    assert sources.answers_of(tmp_path / f"{case.name}.2.json") == [answer]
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
