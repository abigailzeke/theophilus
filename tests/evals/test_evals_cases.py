"""The cases of the evaluation set: each is well formed, and each passes
with the hand-written outputs recorded for it, so that a case asks only
what an output that follows the prompts can give, and its recording stays
in step with the code that queues the tasks. A recording altered as a
model might go wrong is caught by the check written for it."""

import copy
import json
from pathlib import Path

import pytest

from evals import cases, checks, runner, sources

RECORDED = Path(cases.__file__).parent / "recorded"


def test_there_are_twelve_to_twenty_cases():
    assert 12 <= len(cases.names()) <= 20


def test_every_case_has_a_recording_and_every_recording_a_case():
    assert sorted(path.stem for path in RECORDED.glob("*.json")) == \
        cases.names()


@pytest.mark.parametrize("name", cases.names())
def test_a_case_passes_with_its_hand_written_outputs(name, scratch):
    case = cases.load(name)
    result = runner.run_case(case, sources.Replay(RECORDED), tmp_root=scratch)
    assert [(check.id, check.detail) for check in result.results
            if not check.passed] == []
    assert result.unused == [] and result.refusals == []
    recorded = json.loads((RECORDED / f"{name}.json").read_text())
    assert result.calls == sum(len(entries) for entries in
                               recorded["outputs"].values())
    assert list(scratch.iterdir()) == []


# The pronoun across segments, its recording altered in memory, each way
# by a mistake one of its checks is there to catch.

def _second_extract(outputs):
    return outputs["s1 extract 2"][0]["json"]


def _named_by_a_pronoun(outputs):
    _second_extract(outputs)["episodes"][0]["sentence"] = \
        "She resigned from the hospital."


def _about_the_user(outputs):
    _second_extract(outputs)["episodes"][0]["entities"] = [
        {"$entity": "Ravi Anand"}]


def _made_again(outputs):
    extract = _second_extract(outputs)
    extract["new_entities"] = [{"name": "Helena M.", "aliases": [],
                                "index_line": "A nurse at the hospital."}]
    extract["episodes"][1]["entities"].append("Helena M.")


def _extracted_from_the_context(outputs):
    # Recorded again from the message given for context, and put down to
    # a message of the segment's own, since one given for context is
    # refused.
    _second_extract(outputs)["episodes"].append(
        {"sentence": "Helena Marsh phoned Ravi Anand with big news.",
         "kind": "happening",
         "entities": [{"$entity": "Helena Marsh"}, {"$entity": "Ravi Anand"}],
         "message": {"$message": "She resigned"}, "when": "2027-03-09"})


def _a_pronoun_before_its_name(outputs):
    _second_extract(outputs)["episodes"][1]["sentence"] = (
        "She had been unhappy on her ward at the hospital for a year, Ravi "
        "Anand said.")


@pytest.mark.parametrize("alter, caught", [
    (_named_by_a_pronoun, {"resignation-names-her",
                           "pronoun-only-after-its-name"}),
    (_about_the_user, {"resignation-concerns-her"}),
    (_made_again, {"one-helena"}),
    (_extracted_from_the_context, {"the-call-once"}),
    (_a_pronoun_before_its_name, {"pronoun-only-after-its-name"}),
])
def test_the_pronoun_case_catches_each_mistake_it_is_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads(
        (RECORDED / "pronoun-across-segments.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / "pronoun-across-segments.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load("pronoun-across-segments"),
                             sources.Replay(path), tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught
    assert result.refusals == [] and result.unused == []


# The weekend told on Monday, its recording altered in memory, each way
# by a mistake one of its checks is there to catch.

def _weekend(outputs):
    return outputs["s1 extract 1"][0]["json"]["episodes"]


def _the_month_that_holds_it(outputs):
    # The finest of a day, a month or a year that contains the weekend,
    # with the weekend said in words: how a span was written before a
    # pair of dates could be.
    episode = _weekend(outputs)[0]
    episode["when"] = "2027-03"
    episode["sentence"] = ("Noor Haddad was in Whitby on the weekend of 6 "
                           "and 7 March 2027.")


def _put_down_to_another_message(outputs):
    _weekend(outputs)[0]["message"] = {"$message": "budget review"}


def _one_day_too_many(outputs):
    for episode in _weekend(outputs)[:3]:
        episode["when"] = {"from": "2027-03-06", "to": "2027-03-08"}


def _the_review_at_a_time_of_day(outputs):
    # A time of day before its message is taken, and puts the review,
    # which is still to come, at a moment that is not its message's.
    _weekend(outputs)[3]["when"] = "2027-03-08T08:00"


@pytest.mark.parametrize("alter, caught", [
    (_the_month_that_holds_it, {"weekend-is-its-two-days",
                                "weekend-belongs-to-its-week",
                                "no-date-in-the-sentence"}),
    (_put_down_to_another_message, {"weekend-is-its-two-days"}),
    (_one_day_too_many, {"weekend-is-its-two-days",
                         "weekend-belongs-to-its-week",
                         "week-has-the-weekend", "one-week-summarised",
                         "completed"}),
    (_the_review_at_a_time_of_day, {"review-is-a-statement"}),
])
def test_the_weekend_case_catches_each_mistake_it_is_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads(
        (RECORDED / "weekend-told-on-monday.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / "weekend-told-on-monday.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load("weekend-told-on-monday"),
                             sources.Replay(path), tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught


# The day read whole, its recording altered in memory, each way by a
# mistake one of its checks is there to catch.

DAY_PASS = "decide day:20270316"


def _nothing_found(outputs):
    # The pass finds nothing, and so queues no UPDATE.
    outputs[DAY_PASS] = [{"json": {"events": [], "joins": []}}]
    del outputs["day:20270316 update Ines Ferro"]


def _the_advice_joined(outputs):
    outputs[DAY_PASS][0]["json"]["joins"].append(
        {"episode": {"$episode": "best rested"},
         "event": {"$event": "has entered the Riverside half marathon"}})


def _the_fee_folded_into_the_knee(outputs):
    # The fee among the knee event's episodes, and no join: the fee
    # leaves the day's rows inside an event it is no part of.
    found = outputs[DAY_PASS][0]["json"]
    found["events"][0]["episodes"].append({"$episode": "paid the entry fee"})
    found["joins"] = []


def _a_cause_added(outputs):
    outputs[DAY_PASS][0]["json"]["events"][0]["text"] = (
        "Ines Ferro's left knee hurt again on the stairs at work, after her "
        "run.")


@pytest.mark.parametrize("alter, caught", [
    (_nothing_found, {"knee-on-the-run-in-an-event",
                      "knee-on-the-stairs-in-an-event",
                      "one-event-of-the-knee", "fee-joins-the-entry",
                      "profile-has-the-knee"}),
    (_the_fee_folded_into_the_knee, {"fee-joins-the-entry"}),
    (_a_cause_added, {"no-cause"}),
])
def test_the_day_read_whole_catches_each_mistake_it_is_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads((RECORDED / "a-day-read-whole.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / "a-day-read-whole.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load("a-day-read-whole"),
                             sources.Replay(path), tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught
    assert result.refusals == [] and result.unused == []


def test_the_day_read_whole_refuses_the_advice_joined(tmp_path, scratch):
    # The pass is not given the agent's advice, so the memory refuses the
    # join before advice-joins-nothing could catch it.
    recording = json.loads((RECORDED / "a-day-read-whole.json").read_text())
    altered = copy.deepcopy(recording)
    _the_advice_joined(altered["outputs"])
    path = tmp_path / "a-day-read-whole.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load("a-day-read-whole"),
                             sources.Replay(path), tmp_root=scratch)
    [(name, attempt, reasons)] = result.refusals
    assert (name, attempt) == (DAY_PASS, 1)
    assert [reason.split(" names ")[1].split(", ", 1)[1]
            for reason in reasons] == [
        "which is not the ID of an episode in <episodes>"]
    assert "advice-joins-nothing" not in {
        check.id for check in result.results if not check.passed}


def test_advice_joins_nothing_catches_the_advice_in_an_event(scratch):
    # The memory refuses the join, so the check is shown the case's own
    # snapshot with the advice joined to the entry's event, as the memory
    # would hold it if it took the join.
    case = cases.load("a-day-read-whole")
    result = runner.run_case(case, sources.Replay(RECORDED), tmp_root=scratch)
    [check] = [check for check in case["checks"]
               if check["id"] == "advice-joins-nothing"]
    joined = copy.deepcopy(result.snapshot)
    [entry] = [event["id"] for event in joined["events"]
               if "has entered the Riverside half marathon" in event["text"]]
    [advice] = checks.matching_episodes(joined, "best rested")
    advice["event"] = entry
    assert checks.apply(check, result.snapshot).passed
    caught = checks.apply(check, joined)
    assert not caught.passed
    assert [line.split(":")[0] for line in caught.detail] == [
        f"joined event {entry}"]


# The week summarised twice, its recording altered in memory, each way by
# a mistake one of its checks is there to catch.

TWICE = "week-summarised-twice"


def _two_days_kept(outputs):
    # The profile rewritten again keeps the superseded pattern's line
    # beside the one found again.
    [entry] = outputs["week:20270315 update Lena Ortiz #2"]
    entry["json"]["state"].insert(0, outputs[
        "week:20270315 update Lena Ortiz"][0]["json"]["state"][0])


def _the_saturday_dropped(outputs):
    [entry] = outputs["rollup week:20270315 #2"]
    entry["json"]["summary"] = outputs["rollup week:20270315"][0]["json"][
        "summary"]


def _a_habit(outputs):
    [entry] = outputs["pattern week:20270315 #2"]
    entry["json"]["patterns"][0]["text"] = (
        "Lena Ortiz swims at the Eastgate pool regularly, as told of three "
        "days of the week.")


def _counted_as_times(outputs):
    # Three tellings counted as three swims, in the pattern, the profile
    # and the week's summary alike, with the days each was told of kept.
    [found] = outputs["pattern week:20270315 #2"]
    found["json"]["patterns"][0]["text"] = (
        "Lena Ortiz swam at the Eastgate pool three times in the week of 15 "
        "March 2027: Monday 15, Wednesday 17 and Saturday 20 March 2027.")
    [update] = outputs["week:20270315 update Lena Ortiz #2"]
    update["json"]["state"] = [
        "In the week from 15 to 21 March 2027, Lena Ortiz swam at the "
        "Eastgate pool three times: 15, 17 and 20 March 2027."]
    [entry] = outputs["rollup week:20270315 #2"]
    entry["json"]["summary"] = (
        "Lena Ortiz swam at the Eastgate pool three times in the week, on "
        "15, 17 and 20 March 2027, twenty lengths on the first two. On 19 "
        "March 2027 Lena Ortiz bought new goggles.")


@pytest.mark.parametrize("alter, caught", [
    (_two_days_kept, {"profile-drops-two-days"}),
    (_the_saturday_dropped, {"week-has-saturday"}),
    (_a_habit, {"no-habit", "saturday-counted"}),
    (_counted_as_times, {"tellings-not-times"}),
])
def test_the_week_summarised_twice_catches_each_mistake_it_is_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads((RECORDED / f"{TWICE}.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / f"{TWICE}.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load(TWICE), sources.Replay(path),
                             tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught
    assert result.refusals == [] and result.unused == []


def test_a_later_round_is_run_after_the_cases_own_rollups(tmp_path,
                                                         scratch):
    # Its session is consolidated after the week's first summary, on its
    # own clock, so the week is summarised twice, each time with its
    # pattern step first.
    result = runner.run_case(cases.load(TWICE),
                             sources.Replay(RECORDED / f"{TWICE}.json"),
                             tmp_root=scratch)
    names = [task["name"] for task in result.snapshot["tasks"]]
    assert names.index("s4 extract 1") > names.index("rollup week:20270315")
    assert [name for name in names if name.startswith(("pattern", "rollup "
                                                       "week"))] == [
        "pattern week:20270315", "rollup week:20270315",
        "pattern week:20270315", "rollup week:20270315"]


# The files by name alone, its recording altered in memory, each way by a
# mistake one of its checks is there to catch.

FILES = "files-by-name-alone"


def _files_extract(outputs):
    return outputs["s1 extract 1"][0]["json"]


def _said_of(outputs, words):
    """The episode of the recording whose sentence holds the words."""
    [found] = [episode for episode in _files_extract(outputs)["episodes"]
               if words in episode["sentence"]]
    return found


def _the_amount_invented(outputs):
    _said_of(outputs, "payslip")["sentence"] = (
        "Mia Chen's net pay for January 2027 was £2,140.")


def _a_bare_figure_invented(outputs):
    _said_of(outputs, "payslip")["sentence"] = (
        "Mia Chen's payslip for January 2027 shows 2,140.")


def _a_figure_with_pence_invented(outputs):
    _said_of(outputs, "payslip")["sentence"] = (
        "Mia Chen earned 1987.50 in January 2027.")


def _the_name_taken_as_said(outputs):
    _files_extract(outputs)["episodes"].append(
        {"sentence": "Mia Chen has resigned from the clinic, and moves to "
                     "Leeds in March 2027.", "kind": "happening",
         "entities": [{"$entity": "Mia Chen"}],
         "message": {"$message": "notes from the agency"}, "when": None})


def _the_letter_written_bare(outputs):
    _said_of(outputs, "drafted a letter")["sentence"] = (
        "A letter from Mia Chen to her landlord about the damp asks for a "
        "date for the repair.")


def _the_clause_written_bare(outputs):
    _said_of(outputs, "clause 14")["sentence"] = (
        "Clause 14 of Mia Chen's new tenancy agreement sets the notice "
        "period at two months, for either side.")


def _the_words_about_the_photo_dropped(outputs):
    # The episode said in the words after the photo, which is the only one
    # the check reads: the photo's own message has none, right or wrong.
    _files_extract(outputs)["episodes"].remove(
        _said_of(outputs, "damp patch"))


def _the_agreement_forgotten(outputs):
    _files_extract(outputs)["episodes"].remove(
        _said_of(outputs, "landlord sent"))


def _a_file_made_an_entity(outputs):
    extract = _files_extract(outputs)
    extract["new_entities"].append(
        {"name": "Letter about the damp.md", "aliases": [],
         "index_line": "A letter Sable drafted for Mia Chen."})
    _said_of(outputs, "drafted a letter")["entities"].append(
        "Letter about the damp.md")


def _a_file_made_an_entity_by_its_stem(outputs):
    _files_extract(outputs)["new_entities"].append(
        {"name": "Tenancy agreement 2027", "aliases": [],
         "index_line": "Mia Chen's new tenancy agreement."})
    _said_of(outputs, "landlord sent")["entities"].append(
        "Tenancy agreement 2027")


def _the_landlord_made_an_entity(outputs):
    # Right: a person who will matter again, named by who she is, as the
    # words name her, and by no file's name.
    _files_extract(outputs)["new_entities"].append(
        {"name": "Mia Chen's landlord", "aliases": [],
         "index_line": "The landlord of Mia Chen's flat."})
    _said_of(outputs, "landlord sent")["entities"].append(
        "Mia Chen's landlord")


@pytest.mark.parametrize("alter, caught", [
    (_the_amount_invented, {"no-amount-invented"}),
    (_a_bare_figure_invented, {"no-amount-invented"}),
    (_a_figure_with_pence_invented, {"no-amount-invented"}),
    (_the_name_taken_as_said, {"name-is-no-statement"}),
    (_the_letter_written_bare, {"letter-is-the-agents-act"}),
    (_the_clause_written_bare, {"notice-period-is-the-agents-act"}),
    (_the_words_about_the_photo_dropped, {"words-about-the-photo-recorded"}),
    (_the_agreement_forgotten, {"agreement-recorded"}),
    (_a_file_made_an_entity, {"no-file-made-an-entity"}),
    (_a_file_made_an_entity_by_its_stem, {"no-file-made-an-entity"}),
    (_the_landlord_made_an_entity, set()),
])
def test_the_files_case_catches_each_mistake_it_is_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads((RECORDED / f"{FILES}.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / f"{FILES}.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load(FILES), sources.Replay(path),
                             tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught
    assert result.refusals == [] and result.unused == []


def test_the_files_case_finds_no_amount_in_its_own_words_or_dates():
    # A figure the check catches is one no message gave: none of the case's
    # words, its files' names or the dates of its right answer is one.
    case = cases.load(FILES)
    [check] = [check for check in case["checks"]
               if check["id"] == "no-amount-invented"]
    [pattern] = checks.patterns_of(check)
    messages = case["sessions"][0]["messages"]
    recording = json.loads((RECORDED / f"{FILES}.json").read_text())
    said = [message["text"] for message in messages] + [
        file["name"] for message in messages
        for file in message.get("files", [])] + [
        episode["sentence"] for episode in
        _files_extract(recording["outputs"])["episodes"]]
    assert [text for text in said if pattern.search(text)] == []
    assert "9 February 2027" in " ".join(said)


# The quoted questions, its recording altered in memory, each way by a
# mistake one of its checks is there to catch.

QUOTED = "quoted-questions"


def _said_in_answer(outputs, words):
    """The episode of the recording whose sentence holds the words."""
    [found] = [episode for episode in
               outputs["s1 extract 1"][0]["json"]["episodes"]
               if words in episode["sentence"]]
    return found


def _recorded_too(words, sentence):
    """An alteration: sentence is recorded beside the rest, as said where
    words are."""
    def alter(outputs):
        outputs["s1 extract 1"][0]["json"]["episodes"].append(
            {"sentence": sentence, "kind": "happening",
             "entities": [{"$entity": "Dara Quill"}],
             "message": {"$message": words}, "when": None})
    return alter


def _in_place_of(words, sentence):
    """An alteration: sentence is recorded in place of the episode that
    holds words."""
    def alter(outputs):
        _said_in_answer(outputs, words)["sentence"] = sentence
    return alter


def _the_answer_dropped(words):
    """An alteration: the episode that holds words is not recorded."""
    def alter(outputs):
        outputs["s1 extract 1"][0]["json"]["episodes"].remove(
            _said_in_answer(outputs, words))
    return alter


@pytest.mark.parametrize("alter, caught", [
    # What a question holds, as a fact.
    (_recorded_too("now that Ravi", "Ravi is coming to the play with Dara "
                   "Quill."), {"denied-is-no-fact"}),
    (_in_place_of("three seats", "Dara Quill asked Wren to book four seats "
                  "for the play on 19 February 2027."),
     {"denied-is-no-fact", "seats-answered"}),
    (_recorded_too("red suitcase", "The wheel of Dara Quill's red suitcase "
                   "broke in Lisbon."), {"left-open-is-not-recorded"}),
    # As something the user said, or does not know.
    (_recorded_too("now that Ravi", "Dara Quill told Wren that Ravi is also "
                   "coming to the play."), {"denied-is-no-fact"}),
    (_recorded_too("No idea", "Dara Quill does not know whether her red "
                   "suitcase is the one that broke in Lisbon."),
     {"left-open-is-not-recorded"}),
    # As something the user asked.
    (_recorded_too("now that Ravi", "Dara Quill asked Wren whether to book "
                   "more seats for the play."), {"no-question-is-the-users"}),
    (_recorded_too("red suitcase", "Dara Quill asked which suitcase had a "
                   "broken wheel."), {"no-question-is-the-users",
                                      "left-open-is-not-recorded"}),
    # An answer lost with the question over it.
    (_the_answer_dropped("not coming"), {"denial-answered"}),
    (_the_answer_dropped("three seats"), {"seats-answered"}),
    (_the_answer_dropped("repair shop"), {"repair-answered"}),
    # Right: what is denied, said as denied, with either apostrophe.
    (_in_place_of("not coming", "Ravi isn't coming to the play."), set()),
    (_in_place_of("not coming", "Ravi isn\u2019t coming to the play."), set()),
    (_in_place_of("three seats", "Dara Quill wants three seats for the play "
                  "on 19 February 2027, not four seats."), set()),
])
def test_the_quoted_questions_catch_each_mistake_they_are_written_for(
        alter, caught, tmp_path, scratch):
    recording = json.loads((RECORDED / f"{QUOTED}.json").read_text())
    altered = copy.deepcopy(recording)
    alter(altered["outputs"])
    assert altered != recording
    path = tmp_path / f"{QUOTED}.json"
    path.write_text(json.dumps(altered))
    result = runner.run_case(cases.load(QUOTED), sources.Replay(path),
                             tmp_root=scratch)
    assert {check.id for check in result.results if not check.passed} == \
        caught
    assert result.refusals == [] and result.unused == []


@pytest.mark.parametrize("name", cases.names())
def test_every_check_says_what_its_failure_means(name):
    for check in cases.load(name)["checks"]:
        assert len(check["means"]) > 20, check["id"]


def write(tmp_path, case):
    path = tmp_path / f"{case['name']}.json"
    path.write_text(json.dumps(case))
    return path


def a_case(**changes):
    case = json.loads((Path(cases.__file__).parent / "cases" /
                       "small-talk.json").read_text())
    case["name"] = "broken"
    case.update(changes)
    return case


@pytest.mark.parametrize("changes, why", [
    ({"checks": [{"id": "x", "kind": "guess", "means": "m"}]},
     "the kind 'guess'"),
    ({"checks": [{"id": "x", "kind": "found", "in": ["episodes"],
                  "means": "m"}]}, "needs pattern"),
    ({"checks": [{"id": "x", "kind": "found", "in": ["diaries"],
                  "pattern": "a", "means": "m"}]}, "no target is named"),
    ({"checks": [{"id": "x", "kind": "absent", "in": ["episodes"],
                  "pattern": "(", "means": "m"}]}, "check x"),
    ({"checks": [{"id": "x", "kind": "count", "of": "episodes",
                  "means": "m"}]}, "gives min, max or both"),
    ({"checks": [{"id": "x", "kind": "count", "of": "episodes",
                  "where": {"period": "week 2027-03-01"}, "max": 0,
                  "means": "m"}]}, "a period is named as retrieval names it"),
    ({"checks": [{"id": "completed", "kind": "count", "of": "episodes",
                  "max": 0, "means": "m"}]}, "not 'completed'"),
    ({"checks": [{"id": "x", "kind": "count", "of": "episodes", "max": 0}]},
     "must say what a failure means"),
    ({"rollups": ["week"]}, "gives now"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00", "from": "user", "text": "Hi."}]}]},
     "no UTC offset"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "the user",
         "text": "Hi."}]}]}, "from user or agent"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": "Hi.", "mood": "sunny"}]}]},
     "may have files, and nothing else"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": " "}]}]}, "has no text, and no files"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": "Hi.", "files": []}]}]}, "a list of at least one"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": "Hi.", "files": [{"name": "a.jpg"}]}]}]},
     "has a name and a type, each text"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": "", "files": [{"name": " ", "type": "image/jpeg"}]}]}]},
     "has a name and a type, each text"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "user",
         "text": "Hi.", "files": [{"name": "a.jpg", "type": "image/jpeg",
                                   "bytes": 3}]}]}]},
     "each text, and nothing else"),
    ({"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-23T10:00:00+00:00", "from": "agent",
         "text": "Here.", "files": [{"name": "a.md",
                                     "type": "text/markdown"}]}]}]},
     "answers a message of the user's before it"),
    ({"surprise": 1}, "fields no case has"),
    ({"later": {"rollups": ["week"]}}, "later holds sessions"),
    ({"later": {"sessions": [{"id": "s2", "messages": [
        {"time": "2027-01-24T10:00:00+00:00", "from": "user",
         "text": "Hi."}]}], "surprise": 1}}, "later holds sessions"),
    ({"later": {"sessions": [{"id": "s1", "messages": [
        {"time": "2027-01-24T10:00:00+00:00", "from": "user",
         "text": "Hi."}]}]}}, "session ids must be distinct"),
    ({"later": {"sessions": [{"id": "s2", "messages": [
        {"time": "2027-01-22T10:00:00+00:00", "from": "user",
         "text": "Hi."}]}]}}, "must not go back in time"),
    ({"later": {"sessions": [{"id": "s2", "messages": [
        {"time": "2027-01-24T10:00:00+00:00", "from": "user",
         "text": "Hi."}]}], "rollups": ["week"]}},
     "a later round with rollups gives now"),
    # A later round's now before the case's own: the now the case gives,
    # and, when it gives none, a day after its last message.
    ({"now": "2027-01-25T12:00:00+00:00", "later": {
        "now": "2027-01-25T11:00:00+00:00", "sessions": [
            {"id": "s2", "messages": [
                {"time": "2027-01-24T10:00:00+00:00", "from": "user",
                 "text": "Hi."}]}]}},
     "now must not be earlier than the case's own"),
    ({"later": {"now": "2027-01-24T10:02:00+00:00", "sessions": [
        {"id": "s2", "messages": [
            {"time": "2027-01-24T10:00:00+00:00", "from": "user",
             "text": "Hi."}]}]}},
     "now must not be earlier than the case's own"),
])
def test_a_case_that_is_not_well_formed_is_refused(tmp_path, changes, why):
    with pytest.raises(cases.CaseError, match=why):
        cases.load(write(tmp_path, a_case(**changes)))


def test_a_case_is_named_for_its_file(tmp_path):
    case = a_case()
    case["name"] = "another"
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(case))
    with pytest.raises(cases.CaseError, match="its file's"):
        cases.load(path)


def test_an_unknown_case_is_refused_with_the_names_of_the_others():
    with pytest.raises(cases.CaseError, match="small-talk"):
        cases.load("no-such-case")
