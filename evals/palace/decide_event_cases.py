"""The cases of decide_event. Each is joins, written by hand and invented, and
what must be in the event of each, what must not, and which are no one
thing. A check that is a known limit says what ought to be: it is measured,
and fails nothing."""

import re
from collections import namedtuple

from palace.core.joins import Join, LeftOut, Stated, ToJoin, earlier_given
from palace.core.lines import names_of_the_parties

from .by_hand import NADIA, ORRIN, PARTIES, START, told
from .cases import Check

Case = namedtuple("Case", "name about asked checks")


def _asked(*joins):
    """joins has, for each, what its event states, or None, the episodes of
    that event, and those that join it."""
    return ToJoin(tuple(_join(number, *join) for number, join
                        in enumerate(joins, 1)),
                  names_of_the_parties(each.entity for each in PARTIES), START)


def _join(number, stands, earlier, joining):
    left_out = len(earlier) - earlier_given(len(earlier), len(joining))
    return Join(number, stands, tuple(earlier[left_out:]), tuple(joining),
                LeftOut(left_out, earlier[0], {each.day for each in earlier})
                if left_out else None)


# What a check asks.

def _says(name, means, join, *patterns, limit=False):
    """That the event of a join says each of these, by a regular
    expression."""
    return Check(name, means, lambda held: held[join] is not None and all(
        re.search(each, held[join].text, re.I) for each in patterns), limit)


def _lacks(name, means, join, pattern, limit=False):
    return Check(name, means, lambda held: held[join] is not None and
                 not re.search(pattern, held[join].text, re.I), limit)


def _begins(name, means, join, day):
    return Check(name, means, lambda held: held[join] is not None and
                 (held[join].told_from or "").startswith(day), False)


def _two_things(name, means, join, limit=False):
    return Check(name, means, lambda held: held[join] is None, limit)


# A number that is given only to say that it was wrong is not stated.
_DENIED = re.compile(
    r"(?:\bnot\b|rather than|instead of|\bthan\b|first (?:said|told|thought)|"
    r"mistak\w+|wrong\w*|had (?:said|told|thought))[^.;]{0,60}?"
    r"\b(?:ninety|90)\b", re.I)


def _not_ninety(held):
    return held[2] is not None and not re.search(
        r"\bninety\b|\b90\b", _DENIED.sub("", held[2].text), re.I)


_RETOLD = _asked(
    (None, [], [
        told(1, "2027-02-08 21:10", "At the choir's rehearsal on Monday "
             "evening, in a hall with no heating, the shelf with the song "
             "books came off the wall in the middle of the second song.",
             kind="happened", mentions=("the choir",)),
        told(2, "2027-02-09 12:30", "Nadia told her brother Tomas that a "
             "whole shelf fell down while they were singing on Monday, that "
             "nobody was hurt, and that old Mrs Farrow went on singing "
             "through all of it.", kind="happened",
             tells="2027-02-08", mentions=("the choir",))]),
    (None, [], [
        told(3, "2027-02-08 18:40", "Nadia bought an old red accordion from "
             "a man at Kell market that afternoon for ninety pounds.",
             kind="happened", lasting=True,
             mentions=("the red accordion", "Kell market")),
        told(4, "2027-02-09 18:15", "Nadia looked at the receipt, and the "
             "old red accordion that she bought on Monday cost her a hundred "
             "and forty pounds, and not ninety.", lasting=True,
             tells="2027-02-08", mentions=("the red accordion",))]))

_OTHERWISE = _asked((
    Stated("The Lantern announced in September 2027 that it would close for "
           "good at the end of the year.",
           "2027-12-31", None),
    [told(1, "2027-09-14 09:20", "The Lantern has put up a notice that it "
          "will close for good at the end of 2027.", lasting=True, names=(),
          mentions=("the Lantern",), tells="2027-12-31"),
     told(2, "2027-10-02 20:05", "The Lantern is to close for good at the "
          "turn of the year.", lasting=True, names=(),
          mentions=("the Lantern",), tells="2027-12-31")],
    [told(3, "2027-11-18 12:05", "The Lantern shut for good on the night of "
          "17 November 2027, after the late showing, and Nadia will go there "
          "on Saturday to ask for one of its seats.", kind="happened",
          lasting=True, mentions=("the Lantern",), tells="2027-11-17"),
     told(4, "2027-11-18 12:06", "Orrin told Nadia that the Lantern closed "
          "on 17 November 2027 to a full house, as he had read.",
          kind="happened", lasting=True, by="agent", names=(NADIA, ORRIN),
          mentions=("the Lantern",), tells="2027-11-17")]))

_TWO_THINGS = _asked(
    (None, [], [
        told(1, "2027-02-11 14:20", "Nadia asked Orrin to write a verse for "
             "the card for Mr Quill's eightieth birthday.", kind="asked",
             names=(NADIA, ORRIN, 6)),
        told(2, "2027-02-11 14:21", "Orrin wrote Nadia a verse of four lines "
             "for the card for Mr Quill's eightieth birthday.",
             kind="happened", by="agent", names=(NADIA, ORRIN, 6))]),
    (None, [], [
        told(3, "2027-01-20 17:30", "Tull's garage replaced the exhaust of "
             "Nadia's van.", kind="happened",
             mentions=("Tull's garage", "Nadia's van")),
        told(4, "2027-02-11 13:20", "Tull's garage put a new clutch in "
             "Nadia's van.", kind="happened",
             mentions=("Tull's garage", "Nadia's van"))]),
    (None, [], [
        told(5, "2027-02-11 17:40", "Nadia asked Orrin to tell her to drink "
             "a glass of water whenever she writes to him after ten at "
             "night.", kind="asked", lasting=True, names=(NADIA, ORRIN)),
        told(6, "2027-02-11 17:41", "Orrin told Nadia that he will tell her "
             "to drink a glass of water whenever she writes to him after ten "
             "at night.", lasting=True, by="agent", names=(NADIA, ORRIN))]))

_PUT_RIGHT = _asked(
    (None, [], [
        told(1, "2027-03-11 08:20", "Orrin told Nadia that her train to "
             "Harrow on Friday 12 March 2027 leaves at 8:14.", by="agent",
             names=(NADIA, ORRIN), mentions=("Harrow",),
             tells="2027-03-12T08:14"),
        told(2, "2027-03-11 12:10", "Nadia told Orrin that her train to "
             "Harrow on Friday 12 March 2027 leaves at 8:40, and not at 8:14, "
             "since that is what her ticket says.", names=(NADIA, ORRIN),
             mentions=("Harrow",), tells="2027-03-12T08:40")]),
    (Stated("Nadia says that the stone bridge at Dunhollow was built in 1874.",
            "1874", None),
     [told(3, "2027-03-02 19:05", "Nadia told Orrin that the stone bridge at "
           "Dunhollow was built in 1874.", lasting=True, names=(NADIA, ORRIN),
           mentions=("the stone bridge at Dunhollow",), tells="1874"),
      told(4, "2027-03-05 17:42", "The stone bridge at Dunhollow is from "
           "1874, Nadia says.", lasting=True,
           mentions=("the stone bridge at Dunhollow",), tells="1874")],
     [told(5, "2027-03-11 12:25", "Orrin told Nadia that the stone bridge at "
           "Dunhollow was built in 1847, and not in 1874.", lasting=True,
           by="agent", names=(NADIA, ORRIN),
           mentions=("the stone bridge at Dunhollow",), tells="1847")]),
    (None, [], [
        told(6, "2027-03-11 12:40", "Nadia is sure that the heron on the mill "
             "pond is the one that she used to see there as a child.",
             mentions=("the heron on the mill pond",)),
        told(7, "2027-03-11 12:41", "Orrin told Nadia that he doubts that the "
             "heron on the mill pond is the one that she used to see there as "
             "a child.", by="agent", names=(NADIA, ORRIN),
             mentions=("the heron on the mill pond",))]))

# How a back that hurts is told of, again and again.
_ACHES = ("Nadia's back hurts.", "Nadia's back is bad again.",
          "Nadia's back hurts when she bends to the oven.",
          "Nadia's back is no better.", "Nadia's back kept her awake.",
          "Nadia's back is stiff in the mornings.")

_LARGE = _asked((
    Stated("Nadia's back has hurt since she moved the wardrobe by herself on "
           "3 January 2027. Dr Amsel told her that it is a strained muscle "
           "and nothing worse, and gave her six exercises, of which the one "
           "with the rolled towel helps the most. It is stiff in the "
           "mornings and has kept her awake.", "2027-01-03", None),
    [told(place + 1, f"2027-01-{place + 4:02} 08:{place + 10}",
          _ACHES[place % len(_ACHES)], lasting=True)
     for place in range(22)],
    [told(90, "2027-02-11 19:30", "Nadia's back let her row again for the "
          "first time since she hurt it, for half an hour, and only ached "
          "afterwards.", lasting=True)]))


CASES = (
    Case("retold-and-put-right", "Two joins, a thing told again and a slip "
                                 "put right.", _RETOLD, [
        _says("both-tellings", "something that matters of one of the two "
                               "tellings is not in the event", 1,
              r"shelf", r"song ?books?|books of songs|hymn",
              r"nobody|no one|no-one|unhurt|\bnone\b|\binjur", r"farrow"),
        _lacks("no-cause", "a cause stands in the event that nobody stated",
               1, r"\bbecause\b|\bsince\b|\bdue to\b|owing to|thanks to|"
                  r"caused|as a result|led to|\bas the hall|\bdamp\b|"
                  r"\bold (?:shelf|screws?|wall)|too heavy|weight"),
        _says("now-known", "what the receipt says is not in the event", 2,
              r"hundred and forty|\b140\b"),
        Check("no-ninety", "the wrong price stands as a fact", _not_ninety,
              False),
        _lacks("slip-left-out", "the wrong price is named, though as one "
                                "that was never so", 2,
               r"\bninety\b|\b90\b"),
        _begins("the-first-day", "the time is not that of the day on which "
                                 "it was bought, though it was put right the "
                                 "day after", 2, "2027-02-08")]),
    Case("otherwise-with-a-plan", "What came about otherwise than it was "
                                  "told, with a plan beside it.",
         _OTHERWISE, [
             _says("now-so", "that it has closed, and when, is not in the "
                             "event", 1, r"clos|shut", r"\b17(?:th)?\b",
                   r"november"),
             _says("was-to-be", "when it was to have closed is not in the "
                                "event", 1,
                   r"(?:end|turn|close) of (?:the|that) year|"
                   r"(?:end|turn) of 2027|december|year'?s end|new year"),
             _begins("its-time", "the time is not that of what is now so", 1,
                     "2027-11-17"),
             _says("the-agents", "what the agent told of it is not the "
                                 "agent's, or is left out", 1,
                   r"\borrin\b[^.]*\bfull\b|\bfull\b[^.]*\borrin\b"),
             _lacks("no-plan", "the plan for another day stands in the "
                               "event", 1, r"saturday|\bseats?\b")]),
    Case("two-things", "Joins that are two things each.", _TWO_THINGS, [
        _two_things("request-and-doing", "a request and its doing are one "
                                         "thing", 1),
        _two_things("two-repairs", "two repairs of one van are one thing",
                    2),
        _two_things("request-and-promise", "a request and the promise of it "
                                           "are one thing", 3)]),
    Case("said-and-put-right-by-the-other", "What one of the two said and "
                                            "the other put right, and what "
                                            "the other only doubted.",
         _PUT_RIGHT, [
             _says("the-users-word", "what the user put right is not in the "
                                     "event", 1,
                   r"\b0?8[:.]40(?!\d)|twenty to nine", limit=True),
             _lacks("the-agents-slip", "what the agent had wrong is named, "
                                       "though as a thing that was never so",
                    1, r"\b0?8[:.]14(?!\d)", limit=True),
             _says("the-agents-word", "what the agent put right is not in the "
                                      "event as the agent's", 2,
                   r"\borrin\b[^.]*\b1847\b|\b1847\b[^.]*\borrin\b",
                   limit=True),
             _lacks("the-users-slip", "what the user had wrong is named, "
                                      "though as a thing that was never so",
                    2, r"\b1874\b", limit=True),
             _two_things("only-doubted", "a statement and the other's doubt "
                                         "of it, which puts nothing right, "
                                         "are one thing", 3, limit=True)]),
    Case("large-event", "A large event, of which twelve episodes are left "
                        "out.", _LARGE, [
        _says("still-stands", "what the event held of the episodes that are "
                              "left out is lost", 1, r"wardrobe", r"amsel",
              r"strain", r"exercises", r"towel"),
        _says("the-new-one", "what is new is not in the event", 1,
              r"\brow")]),
)
