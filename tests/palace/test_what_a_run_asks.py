"""What a run asks of the database as it decides which episodes are one thing,
each asked of a memory that is made for it: where it stands and what it has
stored, what it has to decide about, what may be one thing with it, and what
it writes of a moment and of a request."""

from dataclasses import astuple, replace
from datetime import date

import pytest

from palace.core.segments import set_aside
from palace.outbound.sqlite import driver
from palace.ports.db import (
    Aside,
    At,
    Event,
    NewStep,
    Place,
    Refusal,
    Relationship,
    RelationshipProfile,
    RunFailure,
    Source,
    Stored,
)
from support import MAKING, RUN, joined, person, record, said, told

TOKYO = "\u6771\u4eac"


def _asked(database, name, *given, **more):
    with database.reading(60, lambda: False) as unit:
        return getattr(unit, name)(*given, **more)


def _run(database):
    return _asked(database, "last_run")


def _shown(records):
    """Which events and episodes these are, each by its ID."""
    return [f"{'event' if isinstance(each, Event) else 'episode'}:"
            f"{each.number}" for each in records]


def _ended(database, completed=True, through=RUN.through):
    """End the run there is, and begin the next, up to this message, whose
    number is returned."""
    with database.writing() as unit:
        last = unit.last_run()
        unit.end_run(last.number, RUN.started, None if completed else
                     RunFailure("service_fault", "It ended."), 0)
        return unit.add_run(replace(RUN, task=f"{last.number:032x}",
                                    through=through))


# The steps of a run.

def test_a_run_stands_at_one_of_the_calls_that_begin_at_a_message(memory,
                                                                  database):
    record(memory, "a")
    at = At("decide", 1, None, 2)
    with database.writing() as unit:
        number = unit.add_run(RUN)
        assert unit.last_run().at is None
        unit.begin_step(number, at, 1, "0.5.0", 3)
    assert _run(database).at == at
    with database.writing() as unit:
        unit.end_run(number, RUN.started, RunFailure("storage_failed", "a"),
                     1)
        # The one that finishes a failed run takes up its step.
        unit.add_run(replace(RUN, task="1" * 32, at=at))
    assert _run(database).at == at
    with database.writing() as unit:
        unit.end_run(2, RUN.started, None, 0)
    assert _run(database).at is None


@pytest.mark.parametrize("whose", [(1,), (1, 3)])
def test_a_run_stands_at_the_profile_of_one_person_or_of_two(memory, database,
                                                             whose):
    """And its step says so once it is stored. Two are named so whether or not
    they have a relationship yet."""
    record(memory, "a")
    person(database, "Mara"), person(database, "Joan")
    at = At("update", whose=whose)
    step = NewStep("update", None, None, None, None, {"given": []},
                   whose=whose)
    with database.writing() as unit:
        unit.begin_step(unit.add_run(RUN), at, 1, "0.5.0", 3)
    assert _run(database).at == at
    with database.writing() as unit:
        assert unit.add_step(1, step) == 1
        unit.end_run(1, RUN.started, RunFailure("storage_failed", "a"), 1)
        unit.add_run(replace(RUN, task="1" * 32, at=at))
    assert _asked(database, "stored", 2, "update") == [Stored(1, step, 1)]
    assert _run(database).at == at
    with database.writing() as unit:
        unit.end_run(2, RUN.started, None, 0)
    assert _run(database).at is None


def test_a_step_that_reads_no_message_sets_none_aside(memory, database):
    """A batch that no answer could be kept of is no message that could not
    be read."""
    def counted():
        with database.reading(60, lambda: False) as unit:
            run = unit.last_run()
            return set_aside(unit, run), run.done

    record(memory, "a", "b")
    with database.writing() as unit:
        number = unit.add_run(RUN)
        unit.add_step(number, NewStep("decide", 1, 2, None, None, None))
    assert counted() == (0, 1)
    with database.writing() as unit:
        unit.add_step(number, NewStep("extract", 2, 2, None, None, None))
        unit.put_aside(number, Aside(2, None, None, 1, "claude_code", None,
                                     False))
    assert counted() == (1, 2)


def test_what_a_run_has_stored_is_given_with_the_answers(memory, database):
    """Its own and that of the failed runs that it finishes, of the one
    function, in the order it was stored in."""
    record(memory, "a", "b")
    steps = [NewStep("decide", 1, 2, None, None, {"joins": [1, "\xe9"]}, 1),
             NewStep("decide", 1, 2, None, None, None, 2),
             NewStep("decide", 2, 2, None, None, [], None)]
    with database.writing() as unit:
        unit.add_step(unit.add_run(RUN), steps[0])
    _ended(database)
    with database.writing() as unit:
        unit.add_step(2, steps[1])
        unit.add_step(2, NewStep("extract", 1, 2, None, None, {}))
    _ended(database, completed=False)
    with database.writing() as unit:
        unit.add_step(3, steps[2])
    assert _asked(database, "stored", 3, "decide") == [
        Stored(2, steps[1], 2), Stored(3, steps[2], 4)]
    assert _asked(database, "stored", 2, "decide") == [Stored(2, steps[1], 2)]
    assert _asked(database, "stored", 1, "decide") == [Stored(1, steps[0], 1)]
    assert _asked(database, "stored", 3, "decide_event") == []


def test_what_is_left_aside_is_what_completed_runs_took_in(memory, database):
    """Whichever run set it aside, each with the last step that was about it:
    but not what the last run did, while it has not completed, nor what stands
    before the message that the first to complete began after."""
    record(memory, *"abcde")

    def aside(run, message, part=None, again=False):
        given = Aside(message, part, part and 9, 0, "claude_code", None, True)
        with database.writing() as unit:
            unit.tried_again(given) if again else unit.put_aside(run, given)
            unit.add_step(run, NewStep("extract", message, message, part,
                                       part and 9, None))

    def left():
        return [(each.message, each.part, each.tried) for each in
                _asked(database, "left_aside")]

    with database.writing() as unit:
        unit.add_run(RUN)
    for message in (1, 4):
        aside(1, message)
    assert left() == []
    with database.writing() as unit:
        unit.end_run(1, RUN.started, RunFailure("storage_failed", "a"), 0)
        unit.add_run(replace(RUN, task="1" * 32, through=4, after=1))
    aside(2, 3, 2), aside(2, 3, 1)
    assert left() == []
    _ended(database, through=5)
    assert left() == [(3, 1, 4), (3, 2, 3), (4, None, 2)]
    aside(3, 3, 2, again=True), aside(3, 5)
    assert left() == [(3, 1, 4), (3, 2, 5), (4, None, 2)]
    assert [(each.first, each.number, each.late) for each in
            _asked(database, "covered", 3, "extract")] == [
        (3, 5, True), (5, 6, True)]


# What it has to decide about.

def test_the_episodes_of_a_run_are_its_own_and_of_those_it_finishes(memory,
                                                                    database):
    """In the order of the log, whichever run wrote each and whenever, and as
    many as are asked for after a place."""
    record(memory, *map(str, range(1, 7)))
    told(database, messages=(1,))
    _ended(database)
    for message in (4, 3):
        told(database, messages=(message,))
    _ended(database, completed=False)
    for message in (6, 3, 2):
        told(database, messages=(message,))
    whole = ["episode:6", "episode:3", "episode:5", "episode:2", "episode:4"]

    def of(run, **asked):
        return _shown(_asked(database, "episodes_of_run", run, **asked))

    assert of(3, most=9) == whole
    assert of(3, most=2) == whole[:2]
    assert of(3, most=9, after=Place(3, 3)) == whole[2:]
    assert of(3, most=2, after=Place(3, 4)) == whole[2:4]
    assert of(3, most=9, after=Place(6, 4)) == []
    assert of(2, most=9) == ["episode:3", "episode:2"]
    assert of(1, most=9) == ["episode:1"]
    [first] = _asked(database, "episodes_of_run", 3, most=1)
    assert (first.run, first.messages, first.event) == (3, (2,), None)


def test_the_episodes_of_some_days_are_those_before_a_place(memory, database):
    """Each with the event that holds it, in the order of the log."""
    for place, day in enumerate((6, 7, 8, 7, 7)):
        memory.record_message(**said(f"{place}", "a",
                                     time=f"2026-12-{day:02}T12:00:00Z"))
    ids = [told(database, messages=(message,))
           for message in (5, 1, 2, 3, 4, 4, 4)]
    joined(database, ids[1], ids[4])

    def of(days, *before):
        found = _asked(database, "episodes_of_days",
                       [date(2026, 12, day) for day in days], Place(*before))
        return [(each.number, each.event) for each in found]

    assert of([7], 5, 1) == [(3, None), (5, 1), (6, None), (7, None)]
    assert of([7], 4, 7) == [(3, None), (5, 1), (6, None)]
    assert of([7], 4, 5) == [(3, None)] and of([7], 2, 3) == []
    assert of([8, 6], 9, 1) == [(2, 1), (4, None)]
    assert of([9], 9, 1) == of([], 9, 1) == []


# What may be one thing with it.

def test_an_event_is_found_by_the_words_of_its_own_text_alone(memory,
                                                              database):
    """As it is now, by both indexes, the best first and the newest among
    equals."""
    record(memory, "a")
    for text in ("The boat cost 850 pounds.", f"A boat to {TOKYO}.",
                 "A boat to Oslo.", "Boat, boat."):
        joined(database, *(told(database, "The ferry was painted.",
                                mentions=("the Petrel",))
                           for _ in range(2)), text=text)
    joined(database, event="event:3", text="A trip to Oslo.")

    def found(*words, most=9, **asked):
        return _shown(_asked(database, "events_by_words", words, most=most,
                             **asked))

    assert found("boats") == ["event:4", "event:2", "event:1"]
    assert found("ferry") == found("Petrel") == found() == []
    assert found("oslo", "trip") == ["event:3"]
    assert found(TOKYO) == ["event:2"]
    assert sorted(found("\u4eac", "850")) == ["event:1", "event:2"]
    assert found("boat", most=1) == ["event:4"]
    assert found("boat", without=[4, 7]) == ["event:2", "event:1"]
    joined(database, *(told(database) for _ in range(2)),
           text=f"A boat to {TOKYO}.")
    assert found("boat", TOKYO, without=(4,))[:2] == ["event:5", "event:2"]


@pytest.fixture
def two_runs(memory, database):
    """A memory of ten messages, each with an episode of a boat but the last
    four, which are of the run that is at work: of the fifth message, which it
    read again, of the ninth and of the tenth, which has two. Those before are
    of a run that has completed, whose first and third are joined."""
    record(memory, *map(str, range(1, 11)))
    for message in (1, 2, 3, 4, 6, 7, 8):
        told(database, "A boat.", messages=(message,), about=(1,))
    joined(database, "episode:1", "episode:3", text="A ferry.")
    _ended(database)
    for message in (5, 9, 10, 10):
        told(database, "A boat.", messages=(message,), about=(1,))
    return database


@pytest.mark.parametrize("to_come, found", [
    # The run is at the message it read again: a loose one after it in the
    # log, of the run before, is a candidate, and none of its own is.
    ({2: Place(5, 8)}, [7, 6, 5, 4, 2]),
    ({2: Place(9, 9)}, [8, 7, 6, 5, 4, 2]),
    ({2: Place(10, 11)}, [10, 9, 8, 7, 6, 5, 4, 2]),
    ({}, [11, 10, 9, 8, 7, 6, 5, 4, 2]),
    # A failed run's, and its own.
    ({1: Place(6, 5), 2: Place(5, 8)}, [4, 2]),
    ({1: Place(6, 6), 2: Place(10, 10)}, [9, 8, 5, 4, 2])])
def test_what_a_run_has_still_to_decide_about_is_no_candidate(two_runs,
                                                              to_come, found):
    """By its words as by a name. Every other loose episode is one, wherever
    it stands in the log."""
    ids = [f"episode:{number}" for number in found]
    assert _shown(_asked(two_runs, "episodes_by_words", ("boat",), most=20,
                         to_come=to_come)) == ids
    named = _shown(_asked(two_runs, "by_name", [1], [], most=20,
                          to_come=to_come))
    assert sorted(each for each in named if each != "event:1") == sorted(ids)
    assert "event:1" in named


def test_a_loose_episode_is_found_by_its_text_and_by_its_mentions(memory,
                                                                  database):
    """The best first and the newest among equals, but for those that are left
    out, and never one that is joined."""
    record(memory, "a")
    for text, mentions in (
            ("A harbour and a boat, a long way down the coast.", ()),
            ("A harbour.", ()), ("Nothing.", ("the harbour",)),
            ("A harbour.", ()), ("A harbour.", ()),
            ("They met.", (TOKYO,)), ("A harbour.", ())):
        told(database, text, mentions=mentions)
    joined(database, "episode:5", "episode:7", text="A harbour.")

    def found(*words, most=9, **asked):
        return _shown(_asked(database, "episodes_by_words", words, most=most,
                             to_come={}, **asked))

    assert sorted(found("harbour")) == ["episode:1", "episode:2",
                                        "episode:3", "episode:4"]
    assert found("harbour")[-1] == "episode:1"
    assert found("harbour").index("episode:4") < found("harbour").index(
        "episode:2")
    assert found("harbour", most=2) == found("harbour")[:2]
    assert found("harbour", without=[1, 4]) == [
        each for each in found("harbour")
        if each not in ("episode:1", "episode:4")]
    assert found("\u4eac") == ["episode:6"] and found("boats") == [
        "episode:1"]
    assert found() == []


def test_what_names_a_person_or_a_thing_is_found_the_latest_first(memory,
                                                                  database):
    """Whether or not it is about it, an event by its latest episode, though
    another of them names it."""
    record(memory, *map(str, range(1, 9)))
    mara, joan = person(database, "Mara"), person(database, "Joan")
    for message, asked in (
            (1, {"names": (mara,)}), (2, {"mentions_only": ("the  Petrel",)}),
            (8, {}), (3, {"about": (mara, joan)}),
            (4, {"mentions": ("The Petrel's crew",)}), (5, {}), (6, {}),
            (7, {"names": (joan,)}), (2, {"names": (mara,)})):
        told(database, messages=(message,), **asked)
    joined(database, "episode:1", "episode:3", text="An event.")
    joined(database, "episode:6", "episode:7", text="Of nobody else.")

    def found(people, names, most=9, **asked):
        return _shown(_asked(database, "by_name", people, names, most=most,
                             to_come={}, **asked))

    assert found([mara], []) == ["event:1", "episode:4", "episode:9"]
    assert found([], ["THE PETREL"]) == ["episode:2"]
    assert found([mara], ["the petrel", "nothing"]) == [
        "event:1", "episode:4", "episode:9", "episode:2"]
    assert found([mara, joan], ["the petrel"], most=3) == [
        "event:1", "episode:8", "episode:4"]
    assert found([mara, joan], ["the petrel"], without_events=[1],
                 without_episodes=[4, 1]) == [
        "episode:8", "episode:9", "episode:2"]
    assert found([], []) == found([99], ["petrel"]) == []


def test_an_event_that_let_an_episode_go_is_found_by_what_it_has(memory,
                                                                 database):
    """The episode is loose again, and is found by itself."""
    record(memory, "a")
    mara = person(database, "Mara")
    ids = [told(database), told(database),
           told(database, "A boat.", names=(mara,))]
    joined(database, *ids)
    with database.writing() as unit:
        unit.add_event(1, 2, replace(unit.event(1), episodes=(1, 2)),
                       replace(MAKING, source=1))
    assert _shown(_asked(database, "by_name", [mara], [], most=9,
                         to_come={})) == ["episode:3"]
    assert _shown(_asked(database, "episodes_by_words", ["boat"], most=9,
                         to_come={})) == ["episode:3"]


# The lines beside it.

def test_the_relationships_of_some_people_are_those_between_two_of_them(
        memory, database):
    """Each with the last episode that names both, by the order of the log."""
    record(memory, "1", "2", "3")
    record(memory, "4", sender="agent", name="Leo")
    mara, joan = person(database, "Mara"), person(database, "Joan")
    with database.writing() as unit:
        assert unit.add_relationship(joan, 1, RelationshipProfile(
            "Joan is Ines's aunt."), MAKING) == 2
        unit.add_relationship(mara, joan, RelationshipProfile("Sisters."),
                              MAKING)
    for messages, names in (((3,), (joan,)), ((1,), (joan,)), ((4,), ()),
                            ((2,), (joan, mara))):
        told(database, messages=messages, about=(1,), names=names)
    parties = Relationship(1, 1, 2, "The user and the agent.", None)
    aunt = Relationship(2, 1, joan, "Joan is Ines's aunt.", Place(3, 1))
    sisters = Relationship(3, mara, joan, "Sisters.", Place(2, 4))
    assert _asked(database, "relationships", [joan, mara, 1, 2]) == [
        parties, aunt, sisters]
    assert _asked(database, "relationships", (1, joan)) == [aunt]
    assert _asked(database, "relationships", {mara, 1}) == []
    assert _asked(database, "relationships", []) == []


def test_the_moments_to_look_for_are_those_that_no_run_was_given(memory,
                                                                 database):
    """As they are now, in the order of the messages that were the newest as
    they were kept, and none that was kept before anything was said."""
    memory.keep_moment("Before all", "Why")
    record(memory, "1", "2")
    memory.keep_moment("At two", "Why")
    memory.keep_moment("Also at two", "Why")
    record(memory, "3", "4")
    memory.keep_moment("At four", "Why", "moment:2")
    memory.keep_moment("Late", "Why")

    def left(through):
        return [(each.number, each.version) for each in
                _asked(database, "open_moments", through)]

    assert left(9) == [(3, 1), (2, 2), (4, 1)]
    assert (left(3), left(1)) == ([(3, 1)], [])
    told(database, messages=(2,))
    with database.writing() as unit:
        unit.give_moment(3, 1)
        unit.link_moment(4, 1, [1])
    assert left(9) == [(2, 2)]
    with pytest.raises(driver.Error, match="UNIQUE"):
        with database.writing() as unit:
            unit.give_moment(3, 1)


@pytest.mark.parametrize("again, given", [
    (("Words", "Why"), True), (("Words", "Why not"), False),
    (("Other words", "Why"), False)])
@pytest.mark.parametrize("since", [0, 1])
def test_a_moment_is_the_one_that_was_given_by_its_words_and_its_message(
        memory, database, again, given, since):
    """Whichever version of it a run was given, and of that moment alone."""
    record(memory, "1")
    memory.keep_moment("Words", "Why")
    memory.keep_moment("Words", "Why, too")
    with database.writing() as unit:
        unit.give_moment(1, 1)
    memory.keep_moment("Between", "Why", "moment:1")
    record(memory, *["2"] * since)
    memory.keep_moment(*again, "moment:1")
    left = [each.number for each in _asked(database, "open_moments", 9)]
    assert (1 in left) is not (given and not since) and 2 in left


def test_the_episodes_before_a_message_are_the_nearest_of_all_there_are(
        memory, database):
    """That one's own among them, joined or not, the last in the log first,
    whichever run wrote each and whenever."""
    record(memory, *map(str, range(1, 6)))
    for message in (1, 2, 4):
        told(database, messages=(message,))
    joined(database, "episode:1", "episode:2")
    _ended(database)
    for message in (5, 2, 1):
        told(database, messages={message, 5})

    def before(message, most=9):
        return [each.number for each in _asked(
            database, "episodes_before", message, most=most)]

    assert before(4) == [3, 5, 2, 6, 1] and before(3) == before(2) == [
        5, 2, 6, 1]
    assert before(5, 2) == [4, 3] and before(0) == []


# What it writes beside the events.

def test_the_episodes_of_a_moment_are_of_that_version_alone(memory,
                                                            database):
    """In the order of the log, and none until a run has found them."""
    record(memory, "1", "2")
    ids = [told(database, messages=(message,)) for message in (2, 1, 1)]
    memory.keep_moment("The harbour", "Why")
    memory.keep_moment("The pier", "Why", "moment:1")

    def episodes(version=None):
        return _asked(database, "moment", 1, version).episodes

    assert len(ids) == 3 and episodes() == ()
    with database.writing() as unit:
        unit.link_moment(1, 2, [1, 2])
    assert (episodes(), episodes(1)) == ((2, 1), ())
    with database.writing() as unit:
        unit.link_moment(1, 2, [3])
        unit.link_moment(1, 1, [])
    assert (episodes(), episodes(1)) == ((2, 3, 1), ())
    with pytest.raises(driver.Error, match="UNIQUE"):
        with database.writing() as unit:
            unit.link_moment(1, 2, [3])


def test_that_a_run_was_given_a_moment_is_said_for_good(memory, database):
    """Of a version that there is."""
    memory.keep_moment("The harbour", "Why")
    with database.writing() as unit:
        unit.give_moment(1, 1)
    write = database._connection.execute
    with pytest.raises(driver.Error, match="is never changed"):
        write("UPDATE moments_given SET version = 2")
    with pytest.raises(driver.Error, match="is never deleted"):
        write("DELETE FROM moments_given")
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        with database.writing() as unit:
            unit.give_moment(1, 2)


def test_a_request_is_left_to_wait_once(memory, database):
    """However often it is, and once it is settled it stays so."""
    record(memory, "a")
    told(database, kind="asked", lasting=True)
    told(database)
    for settled in (False, True):
        with database.writing() as unit:
            unit.leave_pending(1)
            unit.leave_pending(1)
        assert database._connection.execute("SELECT * FROM pending_requests"
                                            ).fetchall() == [
            (1, not settled, None)]
        with database.writing() as unit:
            assert unit.settle(1, None) == (not settled)
    for episode in (2, 9):
        with pytest.raises(driver.Error, match="lasting episode that asks"):
            with database.writing() as unit:
                unit.leave_pending(episode)


def _refused(database):
    """The episodes that wait, each with its message, its batch, whether it
    was not taken, and the refusal. None is in an event."""
    found = _asked(database, "refused_episodes")
    assert not any(each.held for each in found)
    return [(*each.place, each.batch, each.not_taken, *astuple(each.refusal))
            for each in found]


def test_what_a_batch_was_refused_waits_until_there_is_an_answer(memory,
                                                                 database):
    """In the order of the log, whichever run it was refused to, with what
    refused it last, how often it was by then, and whether its batch was looked
    through."""
    record(memory, "1", "2", "3")
    for message in (3, 1, 2, 2):
        told(database, messages=(message,))
    with database.writing() as unit:
        unit.refuse_episodes(1, 2, [2, 3], True)
        # What the run calls from then on is not what refused these.
        unit.choose(1, "claude_code", "large")
        unit.refuse_episodes(1, 1, [1], False)
    assert _refused(database) == [
        (1, 2, 2, True, 1, 1, "claude_code", RUN.model, False),
        (2, 3, 2, True, 1, 1, "claude_code", RUN.model, False),
        (3, 1, 1, False, 1, 1, "claude_code", "large", False)]
    _ended(database)
    with database.writing() as unit:
        unit.refuse_episodes(2, 2, [3], False)
        unit.decided_about([2, 4])
    assert _refused(database) == [
        (2, 3, 2, False, 2, 2, "claude_code", RUN.model, False),
        (3, 1, 1, False, 1, 1, "claude_code", "large", False)]
    for looked_through in (True, False):
        with database.writing() as unit:
            unit.refuse_episodes(2, 1, [1], False, looked_through)
        assert [each.looked_through for each in _asked(
            database, "refused_episodes")] == [False, looked_through]
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        with database.writing() as unit:
            unit.refuse_episodes(2, 1, [9], True)


def test_an_episode_that_waits_is_told_from_one_that_an_event_holds(memory,
                                                                     database):
    """By now, whether it was refused before the event took it in or since; and
    one that a run made which has not completed is undecided no more then."""
    record(memory, "1", "2", "3")
    ids = [told(database, messages=(number,)) for number in (1, 2, 3)]
    with database.writing() as unit:
        unit.refuse_episodes(1, 1, [1, 3], False)
    assert _asked(database, "unfinished_episodes") == [1, 2, 3]
    joined(database, *ids[:2])
    assert [(each.place.episode, each.held) for each in
            _asked(database, "refused_episodes")] == [(1, True), (3, False)]
    assert _asked(database, "unfinished_episodes") == [3]


def test_a_join_that_was_refused_waits_until_there_is_an_answer(memory,
                                                                database):
    """By the step that says it, which is given whole, and by its number there,
    with what refused it last."""
    record(memory, "1", "2")
    steps = [NewStep("decide", number, number, None, None, {"a": number}, None)
             for number in (1, 2)]
    with database.writing() as unit:
        unit.add_run(RUN)
        first, second = (unit.add_step(1, each) for each in steps)
        unit.refuse_join(1, second, 1)
        unit.choose(1, "claude_code", "large")
        for number in (3, 2):
            unit.refuse_join(1, first, number)

    def refused():
        return [(each.step, each.number, each.refusal)
                for each in _asked(database, "refused_joins")]

    large = Refusal(1, 1, "claude_code", "large")
    last = (Stored(1, steps[1], second), 1,
            Refusal(1, 1, "claude_code", RUN.model))
    assert refused() == [*((Stored(1, steps[0], first), number, large)
                           for number in (2, 3)), last]
    _ended(database, through=2)
    with database.writing() as unit:
        unit.refuse_join(2, first, 3)
        unit.answer_join(first, 2)
        unit.answer_join(second, 9)
    assert refused() == [(Stored(1, steps[0], first), 3, Refusal(
        2, 2, "claude_code", RUN.model)), last]
    with pytest.raises(driver.Error, match="FOREIGN KEY"):
        with database.writing() as unit:
            unit.refuse_join(2, 9, 1)


def test_what_was_left_out_is_so_for_what_did_not_take_it_and_as_it_was(
        memory, database):
    """By the last provider and model that did not take it. An event is that no
    more once it has another version, and is again once it is left out as
    that."""
    record(memory, "1", "2", "3")
    ids = [told(database, messages=(number,)) for number in (1, 2, 3)]
    joined(database, *ids[:2])

    def left_out(model=RUN.model):
        return _asked(database, "left_out", "claude_code", model)

    nothing = set(), set()
    assert left_out() == nothing
    with database.writing() as unit:
        unit.leave_out(1, [1, 3], [1])
    assert left_out() == ({1, 3}, {1}) and left_out(None) == nothing
    assert _asked(database, "left_out", "other", RUN.model) == nothing
    with database.writing() as unit:
        unit.choose(1, "claude_code", None)
        unit.leave_out(1, [3], [])
    assert left_out() == ({1}, {1}) and left_out(None) == ({3}, set())
    joined(database, ids[2], event="event:1")
    assert left_out() == ({1}, set()) and left_out(None) == ({3}, set())
    with database.writing() as unit:
        unit.leave_out(1, [], [1])
    assert left_out(None) == ({3}, {1})


def test_a_run_has_had_an_answer_of_what_it_calls_now_alone(memory, database):
    """That of the provider and the model before says nothing of the next. To
    choose the same again is no change."""
    record(memory, "a")

    def answered():
        return _run(database).answered

    with database.writing() as unit:
        unit.add_run(RUN)
        for function in ("extract", "decide"):
            unit.tell_answer(1, function, "small", None)
        unit.choose(1, RUN.provider, RUN.model)
    assert answered() == {"extract", "decide"}
    for provider, model in ((RUN.provider, None), ("other", None),
                            ("other", "large"), ("other", None)):
        with database.writing() as unit:
            unit.tell_answer(1, "extract", None, None)
            unit.choose(1, provider, model)
        assert answered() == set()


def test_a_moment_that_was_refused_waits_as_it_was_kept(memory, database):
    """Another version of it is the same one where its words, its note and
    its message are, and it waits no more once a run was given it."""
    record(memory, "1")
    memory.keep_moment("Words", "Why")
    memory.keep_moment("Others", "Why")
    told(database)

    def refused():
        return _asked(database, "refused_moments")

    with database.writing() as unit:
        unit.refuse_moment(1, 1, 1)
        unit.refuse_moment(1, 1, 1)
    held = Refusal(1, 2, "claude_code", RUN.model)
    assert refused() == {1: held}
    memory.keep_moment("Between", "Why", "moment:1")
    assert refused() == {}
    memory.keep_moment("Words", "Why", "moment:1")
    assert refused() == {1: held}
    # By the last of its versions that was.
    with database.writing() as unit:
        unit.refuse_moment(1, 1, 3)
    assert refused() == {1: replace(held, tries=1)}
    with database.writing() as unit:
        unit.give_moment(1, 3)
    assert refused() == {} and database._connection.execute(
        "SELECT count(*) FROM refused_moments").fetchone() == (0,)


def test_what_is_set_aside_of_a_message_is_given_whichever_run_it_was(
        memory, database):
    record(memory, "1", "2")
    whole = Aside(1, None, None, 1, "claude_code", None, False, True)
    parts = [Aside(2, part, 9, 0, "claude_code", None, True, part == 3)
             for part in (3, 1)]
    with database.writing() as unit:
        run = unit.add_run(RUN)
        for each in (whole, *parts):
            unit.put_aside(run, each)
    assert _asked(database, "aside_of", 1) == [replace(whole, tried=None)]
    assert _asked(database, "aside_of", 2) == [
        replace(each, tried=None) for each in reversed(parts)]
    with database.writing() as unit:
        unit.tried_again(replace(whole, tries=2, not_taken=False))
        unit.take_back(2, 3)
    assert [each.not_taken for number in (1, 2) for each in
            _asked(database, "aside_of", number)] == [False, False]


# How it is found.

def _plan(database, ask):
    """What a unit answers this with, and the steps of every statement by
    which it does."""
    said, connection = [], database._connection
    with database.reading(60, lambda: False) as unit:
        connection.set_trace_callback(said.append)
        try:
            given = ask(unit)
        finally:
            connection.set_trace_callback(None)
    return given, [row[3] for statement in said if statement.lstrip()
            .startswith(("SELECT", "WITH")) for row in connection.execute(
                f"EXPLAIN QUERY PLAN {statement}")]


def test_every_question_of_what_is_loose_or_current_goes_by_an_index(
        memory, database):
    """Whatever a run or a tool asks: the rows of a year's joins are never
    read through, nor are its episodes, or what is beside them, but for the
    lists that go through the log from its end until they are full."""
    record(memory, "a")
    ids = [told(database, "A boat.", mentions=("the Petrel",), kind="asked",
                lasting=True, things={"the Petrel": "a ferry"})
           for _ in range(4)]
    joined(database, *ids[:2], text="A boat.")
    to_come = {1: Place(1, 4)}
    held_by = "event_episodes USING COVERING INDEX event_episodes_by_episode"
    current = ("event_versions USING COVERING INDEX "
               "sqlite_autoindex_event_versions_1 (event=?)")
    its_own = "event_episodes USING PRIMARY KEY (event=? AND version=?)"
    # What a thing is, among the rows alone that say it.
    said = "said USING COVERING INDEX episode_mentions_said_to_be (alike=?"
    for ask, by in (
            (lambda unit: unit.episode(1), [held_by, current, said]),
            (lambda unit: unit.event(1), [current, its_own, said]),
            (lambda unit: unit.said_to_be("the Petrel", 1), [said]),
            (lambda unit: unit.episodes_of_run(1, most=9),
             ["episodes USING COVERING INDEX episodes_of_a_run (run"]),
            (lambda unit: unit.episodes_of_days([date(2026, 12, 7)],
                                                Place(9, 9)),
             ["episodes USING COVERING INDEX episodes_of_a_day (day=? AND "
              "first_message<?)"]),
            (lambda unit: unit.events_by_words(["boat"], most=9), [current]),
            (lambda unit: unit.episodes_by_words(
                ["boat"], most=9, to_come=to_come), [held_by, current]),
            (lambda unit: unit.by_name([1], ["the petrel"], most=9,
                                       to_come=to_come),
             [held_by, current, its_own, "episode_entities_in_the_log",
              "episode_mentions_by_name"])):
        given, steps = _plan(database, ask)
        assert given
        for each in by:
            assert any(each in step for step in steps), (each, steps)
        assert [step for step in steps if step.startswith("SCAN")
                and "VIRTUAL TABLE" not in step] == []


def test_the_last_to_mention_a_name_is_found_without_the_others(memory,
                                                                database):
    """From one name to the next, and of each from the end of what is before a
    message, so that no mention is numbered, sorted or passed over."""
    record(memory, "a")
    told(database, mentions=("the Petrel", "Oslo"))
    given, steps = _plan(database, lambda unit: unit.mentioned(2))
    assert len(given) == 2
    by = "USING COVERING INDEX episode_mentions_in_the_log"
    for each in (f"SEARCH episode_mentions {by} (alike>?)",
                 f"SEARCH every {by} (alike=? AND message<?)",
                 "SEARCH latest USING PRIMARY KEY (episode=? AND place=?)",
                 "SEARCH episodes USING INTEGER PRIMARY KEY (rowid=?)",
                 "SEARCH said USING COVERING INDEX "
                 "episode_mentions_said_to_be (alike=? AND message<?)"):
        assert each in steps, (each, steps)
    assert {step for step in steps if step.startswith(("SCAN", "USE"))} == {
        "SCAN names"}


def test_the_last_that_names_a_person_is_found_without_the_others(memory,
                                                                  database):
    """For each person from the end of the log, so that nothing is numbered,
    sorted or passed over, however often one is named."""
    record(memory, "a")
    told(database)
    person(database, "Mara")
    given, steps = _plan(database, lambda unit: unit.people())
    assert [each.last for each in given] == [Place(1, 1), None]
    for each in ("SEARCH every USING COVERING INDEX "
                 "episode_entities_in_the_log (entity=?)",
                 "SEARCH latest USING PRIMARY KEY (episode=? AND entity=?) "
                 "LEFT-JOIN"):
        assert each in steps, (each, steps)
    assert [step for step in steps if step.startswith(("SCAN", "USE"))
            and "entities" in step and "SCAN entities" != step] == []


def test_a_moment_is_looked_for_by_itself_and_its_episodes_from_its_message(
        memory, database):
    """No step is read for it, nor what other moments were given, and of the
    episodes no more than are given."""
    _, steps = _plan(database, lambda unit: unit.open_moments(9))
    for each in ("SEARCH moments_given USING PRIMARY KEY (moment=?",
                 "SEARCH given USING INDEX sqlite_autoindex_moment_versions_1 "
                 "(moment=?",
                 "SEARCH moment_episodes USING PRIMARY KEY (moment=? AND "
                 "version=?)"):
        assert any(each in step for step in steps), (each, steps)
    # Of the few moments that there are every version is looked at, as by all
    # that asks for the current ones.
    assert [step for step in steps if step.startswith("SCAN")] == [
        "SCAN moment_versions"]
    _, steps = _plan(database, lambda unit: unit.episodes_before(9, most=9))
    assert steps == ["SEARCH episodes USING COVERING INDEX "
                     "episodes_in_the_log (first_message<?)"]


def test_what_a_profile_rests_on_and_what_waits_is_found_by_its_indexes(
        memory, database):
    """Neither the sources nor the marks of years are read through, nor the
    versions of any profile but those on the line of one that is found."""
    record(memory, "a")
    record(memory, "b", sender="agent", name="Leo")
    joined(database, *(told(database, lasting=True) for _ in range(2)),
           told_from="2026-12-09")
    event = Source(event=1, version=1)
    with database.writing() as unit:
        for whose in ((1,), (1, 2)):
            unit.add_sources(whose, 1, [event])
            unit.mark(whose, event, 1)
            unit.refuse_profile(1, whose)
        unit.name_pair(1, 1, 2)
        unit.begin_to_wait(events=[1])
    by_event = "USING COVERING INDEX sources_by_event (event=?"
    by_episode = "USING COVERING INDEX sources_by_episode (episode=?"
    marks = ("USING COVERING INDEX stale_marks_of_a_version (entity=? AND "
             "relationship=? AND version=?)")
    line = ("SEARCH held USING INDEX sqlite_autoindex_{0}_profile_versions_1 "
            "({0}=? AND version=?)").format
    its_own = "event_episodes USING PRIMARY KEY (event=? AND version=?)"
    sources = ("sources USING INDEX sources_of_a_version (entity=? AND "
               "relationship=? AND version=?)")
    for ask, by, scans in (
            (lambda unit: unit.resting_on(1, 1),
             [by_event, by_episode, its_own, line("entity"),
              line("relationship")], {"line", "found"}),
            (lambda unit: unit.rests_on((1,)), [sources, line("entity")],
             {"line"}),
            (lambda unit: unit.rests_on((1, 2)),
             [sources, line("relationship"), "relationships USING COVERING "
              "INDEX sqlite_autoindex_relationships_1 (first=? AND "
              "second=?)"], {"line"}),
            (lambda unit: unit.last_made((1,), ["record_message"]),
             [line("entity")], {"line"}),
            (lambda unit: unit.told_until((1, 2), date(2026, 12, 9),
                                          date(2026, 12, 9)),
             [sources, line("relationship"),
              "event_versions USING INDEX sqlite_autoindex_event_versions_1 "
              "(event=? AND version=?)",
              "episodes USING INTEGER PRIMARY KEY",
              "event_episodes USING COVERING INDEX event_episodes_by_episode "
              "(episode=?)"],
             # The last reads the JSON of the event that is given.
             {"line", "rests", "json_each"}),
            (lambda unit: unit.is_marked((1,), 1), [marks], set()),
            (lambda unit: unit.marks((1, 2)), [
                "stale_marks USING INDEX stale_marks_of_a_version (entity=? "
                "AND relationship=? AND version=?)"], set()),
            (lambda unit: unit.marked(), [
                marks, sources, line("entity"), line("relationship"), its_own],
             {"entities", "relationships", "line", "rests", "each"}),
            (lambda unit: unit.pair_named([1, 2]), [
                "pairs_named USING INDEX sqlite_autoindex_pairs_named_1 "
                "(episode=?)"], set()),
            (lambda unit: unit.waiting(), [
                "event_episodes USING PRIMARY KEY (event=? AND version=?)"],
             {"to_take_in"}),
            (lambda unit: unit.pair_of(2, 1), [
                "relationships USING COVERING INDEX "
                "sqlite_autoindex_relationships_1 (first=? AND second=?)"],
             set())):
        given, steps = _plan(database, ask)
        assert given
        for each in by:
            assert any(each in step for step in steps), (each, steps)
        assert {name for step in steps if step.startswith("SCAN") and (
            name := step.split()[1])[0] != "(" and name != "CONSTANT"
                } == scans, steps


def test_when_something_was_last_tried_goes_by_an_index(memory, database):
    """And the steps of years are not read through for it."""
    _, steps = _plan(database, lambda unit: unit.left_aside())
    assert "SEARCH steps USING COVERING INDEX steps_of_what_is_set_aside " \
        "(first_message=? AND part=?)" in steps
