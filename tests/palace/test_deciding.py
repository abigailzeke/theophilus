"""What one call of decide is given: who and what stands beside a batch, how
much of its day, and how the parts share the room of a prompt."""

from datetime import date

import pytest

from palace.core import limits
from palace.core.answers import DECIDE
from palace.core.candidates import Found, GivenEvent, candidate_line, chosen
from palace.core.deciding import (
    OfTheDay,
    Related,
    ToDecide,
    beside,
    the_day,
)
from palace.core.limits import tokens
from palace.core.lines import (
    day_line,
    episode_line,
    event_line,
    moment_line,
    new_episode_line,
    person_line,
    size,
)
from palace.core.schemas import faults
from palace.ports.db import Place
from records import (
    HOSTILE,
    assert_nothing_passes_for,
    episode,
    moment,
    own_words,
    part,
    somebody,
)

PARTIES = [somebody(1, "Leo", role="agent", line="The agent."),
           somebody(2, "Ines", role="user", line="The user.")]


def _beside(batch=None, people=(), related=(), moments=(), instructions=""):
    return beside(tuple(batch or [episode(900)]), [*PARTIES, *people],
                  related, moments, instructions)


def _numbers(lines):
    return [int(line[1:line.index("]")]) for line in lines]


# The people and their relationships.

def test_the_people_of_a_batch_are_given_and_nobody_else():
    """The parties first, whoever is named, then those that an episode is
    about and those that are only named, the last named first."""
    batch = [episode(900, entities=(3, 4, 5, 6, 2), subjects=(3, 6)),
             episode(901, entities=(4, 7, 6), subjects=(4,))]
    people = [somebody(3, last=(8, 1)), somebody(4, last=(9, 1)),
              somebody(5, last=(8, 7)), somebody(6, last=(8, 2)),
              somebody(7, last=(9, 1)), somebody(8, last=(99, 1))]
    held = _beside(batch, people)
    assert _numbers(held.people) == [2, 1, 4, 6, 3, 7, 5]
    assert held.numbers == {1, 2, 3, 4, 5, 6, 7}
    assert held.people[0] == "[2] Ines: The user."


def test_the_relationships_are_between_two_who_are_given():
    """Those most lately concerned first, and one that nothing concerned
    last."""
    batch = [episode(900, entities=(3, 4))]
    related = [Related(1, 2, "a", None), Related(2, 3, "b", Place(4, 9)),
               Related(3, 4, "c", Place(5, 1)), Related(3, 9, "d",
                                                        Place(9, 9))]
    assert _beside(batch, [somebody(3), somebody(4), somebody(9)], related
                   ).relationships == ("3 and 4: c", "2 and 3: b",
                                       "1 and 2: a")


def test_more_people_than_their_room_holds_are_left_out_and_every_pair():
    """Those that are only named first, and of nobody who is left out is the
    number given."""
    line = "x" * 200
    batch = [episode(900 + n, entities=tuple(range(3 + 12 * n, 15 + 12 * n)),
                     subjects=(3 + 12 * n,)) for n in range(5)]
    people = [somebody(n, line=line, last=(n, n)) for n in range(3, 63)]
    held = _beside(batch, people, [Related(1, 2, "a", None)])
    count = 2 + (limits.PEOPLE - sum(map(size, held.people[:2]))) // size(
        person_line(60, people[-1].entity.profile))
    assert len(held.people) == len(held.numbers) == count < 62
    assert _numbers(held.people)[:7] == [2, 1, 51, 39, 27, 15, 3]
    assert held.relationships == ()


@pytest.mark.parametrize("more", [0, 1])
def test_people_and_relationships_share_one_room_to_its_last_token(
        monkeypatch, more):
    whole = _beside(related=[Related(1, 2, "a", None)])
    monkeypatch.setattr(limits, "PEOPLE", sum(
        map(size, (*whole.people, *whole.relationships))) - more)
    held = _beside(related=[Related(1, 2, "a", None)])
    assert len(held.people) == 2 and len(held.relationships) == 1 - more


# The moments and the instructions.

@pytest.mark.parametrize("more", [0, 1])
def test_the_moments_that_have_no_room_are_left_for_another_call(monkeypatch,
                                                                 more):
    moments = [moment(n, "x" * 300) for n in range(1, 5)]
    monkeypatch.setattr(limits, "MOMENTS_GIVEN", 3 * size(
        moment_line(moments[0])) - more)
    held = _beside(moments=moments)
    assert (held.moments, held.left) == (tuple(moments[:3 - more]),
                                         tuple(moments[3 - more:]))
    assert _beside().moments == _beside().left == ()


# The day.

def _before(count, event=lambda number: None, text="Ines spoke."):
    return [OfTheDay(episode(number, text), event(number))
            for number in range(1, count + 1)]


def _given(day):
    return [each.episode.number for each in day.given]


def test_the_day_is_given_whole_where_it_has_room():
    before = _before(100, lambda number: 5 if number == 7 else None)
    day = the_day(_beside(), before)
    assert day.given == tuple(before)
    assert day.lines == tuple(day_line(each.episode, each.event, False)
                              for each in before)
    assert the_day(_beside(), []).lines == ()


def test_the_dates_are_given_where_a_batch_has_several_days():
    """By the hour a day starts: half past two is of the day before."""
    late = episode(901, said="2026-12-08 02:30")
    next_ = episode(902, said="2026-12-08 04:00")
    before = _before(1)
    assert the_day(_beside([episode(900), late]), before).lines == (
        "[1] 12:40: Ines spoke.",)
    assert the_day(_beside([episode(900), next_]), before).lines == (
        "[1] 2026-12-07 12:40: Ines spoke.",)


@pytest.mark.parametrize("fits, given", [
    (0, []), (1, [7]), (2, [1, 7]), (3, [1, 6, 7]), (4, [1, 2, 6, 7]),
    (6, [1, 2, 3, 5, 6, 7]), (7, [1, 2, 3, 4, 5, 6, 7])])
def test_what_is_left_out_of_a_day_is_its_middle(monkeypatch, fits, given):
    """Its lines are taken from its end and from its start in turn."""
    before, around = _before(7), _beside()
    line = size(day_line(before[0].episode, None, False))
    for more in (0, line - 1):
        monkeypatch.setattr(limits, "CANDIDATES_LEAST",
                            around.room - fits * line - more)
        assert _given(the_day(around, before)) == given


def test_the_first_line_that_does_not_fit_ends_the_day(monkeypatch):
    """Though one from the other end would."""
    before, around = _before(5), _beside()
    before[0] = OfTheDay(episode(1, "x" * 400), None)
    line = size(day_line(before[1].episode, None, False))
    monkeypatch.setattr(limits, "CANDIDATES_LEAST", around.room - 4 * line)
    assert _given(the_day(around, before)) == [5]


def test_what_is_given_with_the_day_is_no_candidate_beside_it():
    """A loose episode, and an event of which every episode is there."""
    held = {1: 5, 2: 6, 3: 5}
    day = the_day(_beside(), _before(4, held.get))
    assert day.events == {5, 6}
    assert day.no_candidates({5: (1, 3), 6: (2, 90)}) == ({4}, {5})


# The rooms.

def _sizes(lines):
    return sum(map(size, lines))


def test_the_candidates_have_what_the_day_leaves_from_2000_to_8000():
    around = _beside()
    assert the_day(around, []).room == limits.CANDIDATES_MOST == 8_000
    before = _before(3_000)
    some = the_day(around, before[:(around.room - 5_000) // 7])
    assert len(some.given) > 1_000
    assert 4_000 < some.room == around.room - _sizes(some.lines) < 8_000
    full = the_day(around, before)
    assert len(full.given) < 3_000
    assert 2_000 <= full.room == around.room - _sizes(full.lines) < 2_010


def _long(line, room):
    """What makes a line, of which it is the end, as long as so many
    tokens."""
    return "x" * (room * limits.TOKEN - size(line) * limits.TOKEN)


# Thirty episodes of the longest text, each with twelve people.
FULL = tuple(episode(
    10_000 + n, "x" * 500, entities=tuple(range(1_000, 1_012)),
    subjects=(1_000,), kind="happened",
    tells=("2026-12-07T10:00", "2026-12-07T11:00")) for n in range(30))


def _full(over=None):
    """All that stands beside a full batch, with each part as long as its
    room is, and that of over by one token more."""
    rooms = {"people": limits.PEOPLE, "moments": limits.MOMENTS_GIVEN,
             "instructions": limits.INSTRUCTIONS // limits.TOKEN}
    if over:
        rooms[over] += 1
    people = [*PARTIES, *(somebody(n, line="x" * 200)
                          for n in range(1_000, 1_006))]
    left = rooms["people"] - _sizes(person_line(
        each.entity.number, each.entity.profile) for each in people)
    people.append(somebody(1_006, line="x" + _long("[1006] Person 1006: x",
                                                   left)))
    moments = [moment(n, "x" * 300, "x" * 300) for n in range(1, 6)]
    left = rooms["moments"] - _sizes(map(moment_line, moments))
    moments.append(moment(6, _long(moment_line(moment(6, "", "")), left),
                          ""))
    return beside(FULL, people, [], moments,
                  "x" * (rooms["instructions"] * limits.TOKEN))


def _whole(around):
    """The tokens of a prompt with a day and candidates that more than fill
    their rooms, by its parts."""
    day = the_day(around, _before(3_000, text="x" * 100))
    given = chosen([Found([], [episode(20_000 + 7 * n + m, "x" * 100)
                               for m in range(7)]) for n in range(30)],
                   day.room)
    assert len(day.given) < 3_000 and len(given) < 210
    return {"own words": limits.OWN_WORDS, "reasons": limits.REASONS,
            "episodes": _sizes(map(new_episode_line, around.batch)),
            "people": _sizes(around.people),
            "moments": _sizes(map(moment_line, around.moments)),
            "instructions": tokens(around.instructions),
            "day": _sizes(day.lines),
            "candidates": _sizes(map(candidate_line, given))}


# No line of the day or of a candidate is longer than this.
A_LINE = 50


def test_with_every_part_at_its_bound_a_prompt_is_within_the_whole():
    sizes = _whole(_full())
    assert (sizes["people"], sizes["moments"], sizes["instructions"]) == (
        2_000, 1_000, 2_000)
    assert sizes["episodes"] > 5_000
    assert limits.CANDIDATES_LEAST - A_LINE < sizes["candidates"] < 2_100
    assert limits.PROMPT - A_LINE < sum(sizes.values()) <= limits.PROMPT


@pytest.mark.parametrize("over", ["people", "moments", "instructions"])
def test_with_one_part_a_token_over_a_prompt_is_within_the_whole(over):
    """What has a room of its own leaves its last line out. Instructions that
    are longer, as they are where something in them is broken, take it from
    the day."""
    before, sizes = _whole(_full()), _whole(_full(over))
    assert sizes[over] == 2_001 if over == "instructions" else \
        sizes[over] < before[over]
    assert limits.PROMPT - A_LINE < sum(sizes.values()) <= limits.PROMPT
    assert sizes["day"] <= before["day"] if over == "instructions" else \
        sizes["day"] > before["day"]


def test_a_batch_beside_which_nothing_has_room_has_no_day():
    """Episodes that come from more messages than any does in life."""
    batch = [episode(900 + n, messages=tuple(range(1_000, 1_450)))
             for n in range(30)]
    around = _beside(batch)
    assert around.room < 0
    day = the_day(around, _before(9))
    assert day.given == ()
    assert chosen([Found([], [episode(1)])], day.room) == ()


def test_all_that_stands_beside_a_batch_is_taken_from_the_room():
    """As it stands there: what is broken in the instructions is longer."""
    bare = _beside().room
    pair = Related(1, 2, "They row together.", None)
    assert _beside(related=[pair]).room == bare - size(
        "1 and 2: They row together.")
    assert _beside(moments=[moment(7)]).room == bare - size(
        moment_line(moment(7)))
    plain, broken = "x a\n" * 100, "# a\n" * 100
    assert _beside(instructions=plain).room == bare - 100
    assert _beside(instructions=broken).room == bare - 125


# The prompt, and what is made of its answer.

EVENT = GivenEvent(5, True, [date(2026, 12, 1)], "2026-12-01", None,
                   "The ferry sank.")
SECOND = GivenEvent(6, False, [date(2026, 12, 7)], None, None, "It rained.")


def _to_decide(**more):
    batch = [episode(31, "Mara rowed.", entities=(2, 3)),
             episode(32, "Be short from now on.", kind="asked",
                     lasting=True)]
    around = _beside(batch, [somebody(3, "Mara")],
                     [Related(2, 3, "They row together.", None)],
                     [moment(7)], **more)
    day = the_day(around, [OfTheDay(episode(21), None),
                           OfTheDay(episode(22), 6)])
    return ToDecide(around, day, chosen([
        Found([EVENT], [episode(12), episode(11)])], day.room))


def test_each_part_of_the_prompt_is_in_its_place():
    asked = _to_decide(instructions="Write dates out.\nBe brief.")
    prompt = asked.prompt("REASONS")
    assert "The user is Ines. The agent is Leo." in prompt
    assert part(prompt, "episodes") == list(
        map(new_episode_line, asked.around.batch))
    assert part(prompt, "same_day") == [
        "[21] 12:40: Ines spoke.", "[22] 12:40, event 6: Ines spoke."]
    assert part(prompt, "earlier_events") == [event_line(*EVENT)]
    assert part(prompt, "earlier_episodes") == [
        episode_line(episode(11)), episode_line(episode(12))]
    assert part(prompt, "entities") == [
        "[2] Ines: The user.", "[1] Leo: The agent.", "[3] Mara: Someone."]
    assert part(prompt, "relationships") == ["2 and 3: They row together."]
    assert part(prompt, "moments") == [
        "[7] Monday 2026-12-07 12:40: Ines laughed. (At last.)"]
    assert part(prompt, "instructions") == ["Write dates out.", "Be brief."]
    assert prompt.endswith("</instructions>\n\nREASONS\n")


def test_a_part_that_there_is_nothing_for_is_empty():
    around = beside((episode(31),), [], [], [], "")
    prompt = ToDecide(around, the_day(around, []), ()).prompt("")
    assert "The user is the user. The agent is the agent." in prompt
    for tag in ("same_day", "earlier_events", "earlier_episodes", "entities",
                "relationships", "moments", "instructions"):
        assert part(prompt, tag) == []


def test_nothing_that_is_stored_passes_for_the_prompt_round_it():
    around = beside(
        (episode(31, HOSTILE),),
        [somebody(1, HOSTILE, HOSTILE, role="user"),
         somebody(2, HOSTILE, role="agent")],
        [Related(1, 2, HOSTILE, None)], [moment(7, HOSTILE, HOSTILE)],
        HOSTILE)
    day = the_day(around, [OfTheDay(episode(21, HOSTILE), 6)])
    prompt = ToDecide(around, day, (
        EVENT._replace(text=HOSTILE), episode(11, HOSTILE))).prompt("")
    assert_nothing_passes_for(prompt, "decide")
    for tag in ("episodes", "same_day", "earlier_events", "earlier_episodes",
                "relationships", "moments"):
        assert len(part(prompt, tag)) == 1
    # The instructions keep their lines, and none reads as a record's.
    told = part(prompt, "instructions")
    assert len(told) == len(HOSTILE.splitlines())
    assert [line for line in told if line.startswith("[")] == []


def test_the_words_of_the_prompt_are_within_their_room():
    assert tokens(own_words("decide")) <= limits.OWN_WORDS


def _answer(joins=(), relationships=(), moments=(), pending=()):
    return {"joins": [{"event": event, "episodes": episodes}
                      for event, episodes in joins],
            "relationships": list(relationships),
            "moments": [{"moment": number, "episodes": [31]}
                        for number in moments], "pending": list(pending)}


@pytest.mark.parametrize("join, taken", [
    ((5, [31]), True), ((6, [31]), True), ((None, [31, 21, 11]), True),
    ((None, [31, 22]), True), ((7, [31]), False), ((None, [31, 12, 13]),
                                                   False)])
def test_an_answer_may_name_what_the_prompt_gave_and_nothing_else(join,
                                                                  taken):
    """An event of the day too, of which there is no line."""
    asked = _to_decide()
    assert (asked.wrong_with(_answer([join])) == []) is taken
    pair = {"first": 2, "second": 3, "because": ["episode:31"]}
    assert asked.wrong_with(_answer([], [pair], [7], [32])) == []
    assert len(asked.wrong_with(_answer([], [{**pair, "second": 4}], [8],
                                        [21]))) == 3


def test_what_stands_of_an_answer_goes_by_what_the_prompt_gave():
    """The event that holds an episode of the day, and the instructions."""
    asked = _to_decide(instructions="Be brief.")
    held = asked.stands(_answer([(None, [31, 22])], [], [7]))
    assert held == _answer([(6, [31])], [], [7])
    assert list(faults(held, DECIDE)) == []
    assert _to_decide().stands(_answer())["pending"] == [32]
    assert asked.stands(None) == _answer(pending=[32])
