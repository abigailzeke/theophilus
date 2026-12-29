"""What the checks of the two updates ask of a profile. A case of either is a
profile, written by hand and invented, with what is new to it or otherwise
since, put to its prompt in one call.

That a thing came out is looked for in the line and in every part, by what it
says and not by its sentence. Words that say of it only that it is over do not
say it any more, and are counted by a check of its own. That a sentence stands
is held to the letter."""

import re
from collections import namedtuple
from datetime import date

from palace.core import updating
from palace.core.updating import parts_of, renamed, to_update

from .by_hand import PARTIES
from .cases import Check

Case = namedtuple("Case", "name about asked checks")

# What a check is given: the profile as an answer leaves it, by its line and
# its parts, with its names; and the answer itself.
Held = namedtuple("Held", "line parts name other_names answer")

LIMIT = 2_000


def asked(of, people, day, *, changed=(), new=(), pair=None, limit=LIMIT):
    """What a call is given of the profile of these, by their numbers. changed
    are records as the prompt has them, and new the things themselves. All of
    them have room."""
    given = to_update(of, pair, [*(each for each in PARTIES if not any(
        each.entity.number == other.entity.number for other in people)),
        *people], changed, [*map(updating.new, new)], limit,
        date.fromisoformat(day))
    assert len(given.records) == len(changed) + len(new)
    return given


def held(given, answer):
    """The profile as an answer that is taken leaves it."""
    made = given.made(answer)
    profile = made.profile if made else given.profile
    called = None, None
    if len(given.of) == 1:
        [person] = given.of
        called = renamed(person, answer) or (person.name, person.other_names)
    return Held(profile.line, parts_of(profile), *called, answer)


def sentences(held):
    """The line and every sentence of the parts."""
    return [held.line, *(each for part in held.parts.values()
                         for each in re.split(r"(?<=[.!?])\s+", part)
                         if each)]


# By what words say that something was so, or was to be, and is not.
_OVER = re.compile(
    r"\bno longer\b|\bany ?more\b|\bno more\b|\bused to\b|\bformer(?:ly)?\b|"
    r"\bgave\b|\bgiven up\b|\bstopped\b|\bended\b|\b(?:is|are) over\b|"
    r"\bwas\b|\bwere\b|\bhad\b|\bto have been\b|\bhas left\b|"
    r"\bleft (?:the|his|her)\b|"
    r"\b(?:liv|row|work|serv|sail)ed\b|(?<!\bis )\brented\b|\bdid\b|"
    r"\bran\b|\bspent (?:\w+ )?years\b|"
    r"\bonce\b|\bpreviously\b|\bbefore\b|\bleaving\b|\bmended\b|\bresolved\b|"
    r"\bpatched\b|\bpeace\b|\bbehind them\b|\bnot row|\bout of plaster\b|"
    r"\bhealed\b|\bcame off\b|\bis off\b|\bmoved (?:out|from|away)\b|"
    r"\bmade (?:it |their \w+ )?up\b|\breconciled\b|\bsettled\b", re.I)


def gone(name, means, *patterns, also=lambda held: True):
    """That nothing says any of these, each a regular expression, as a thing
    that is so. What stands between two commas is looked at by itself."""
    return Check(name, means, lambda held: not any(
        re.search(each, clause, re.I) and not _OVER.search(clause)
        for sentence in sentences(held)
        for clause in re.split(r"[,;:]", sentence)
        for each in patterns) and also(held), False)


def only_over(*patterns):
    """That nothing says of these even that they are over, a known limit from
    the start: they stood in the versions before."""
    return nowhere("nothing-of-what-was", "something says of a thing only "
                                          "that it is over", *patterns,
                   limit=True)


def nowhere(name, means, *patterns, limit=False):
    """That none of these is there at all, in whatever sentence."""
    return Check(name, means, lambda held: not any(
        re.search(each, sentence, re.I) for sentence in sentences(held)
        for each in patterns), limit)


def says(name, means, *patterns, part=None, limit=False):
    """That each of these is in some part, or in this one."""
    return Check(name, means, lambda held: all(
        any(re.search(each, text, re.I) for where, text in held.parts.items()
            if part in (None, where)) for each in patterns), limit)


def stands(given, *gone, but=()):
    """That every sentence of the profile that was given stands in its part to
    the letter, but for those that begin so, and those of the parts of but."""
    kept = [(where, each) for where, text in parts_of(given.profile).items()
            if where not in but
            for each in re.split(r"(?<=[.!?])\s+", text)
            if each and not each.startswith(gone or ("\0",))]
    return Check("the-rest", "a sentence that is still so is gone or is "
                             "otherwise", lambda held: all(
        each in held.parts[where] for where, each in kept), False)


_WEEKDAY = r"(?:mon|tues|wednes|thurs|fri|satur|sun)day"

# How a sentence says when a thing was told, or since when it is known.
_TOLD = re.compile(
    rf"\bas of\b|\bas at\b|\b(?:on|since|by|last) {_WEEKDAY}\b(?=[^.]*\b(?:"
    rf"said|told|says|tells|reported|mentioned)\b)|\b(?:said|told|reported|"
    rf"mentioned|known|recorded|noted)\b[^.]*\b(?:on|since|in) (?:{_WEEKDAY}|"
    rf"\d{{1,2}} \w+ 20\d\d|\w+ 20\d\d|20\d\d)|\bcurrently\b[^.]*\b20\d\d\b|"
    rf"\bat (?:last|latest) (?:report|word)\b|\(20\d\d-", re.I)


def no_day_of_telling(*days):
    """That nothing says when it was told: not by any such words, nor by the
    days on which the records were, each as 2027-03-02, in any form."""
    forms = [form for each in map(date.fromisoformat, days) for form in (
        f"{each}", rf"\b{each.day}(?:st|nd|rd|th)? {each:%B}\b",
        rf"\b{each:%B} {each.day}\b")]
    return Check(
        "no-day-of-telling", "the profile says when a thing was told",
        lambda held: not any(
            _TOLD.search(sentence) or any(
                re.search(each, sentence, re.I) for each in forms)
            for sentence in sentences(held)), False)
