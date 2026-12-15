"""Naming (docs/theophilus.md, 5.3): the two
confirmed names go to the memory first, by set_parties through the Memory
port, and are saved through save_names only when the memory took them, so
the Settings never hold a name the memory refused. A name is refused
before either call when it holds a control character, a line or paragraph
separator or half of a surrogate pair, or is empty, shows nothing or is
longer than 80 characters once trimmed: every single character that Mind
Palace's own check refuses in a name, Naming refuses first. Each refusal
names the party and the rule, and never repeats the name."""

import functools
import sys
from contextlib import contextmanager
from dataclasses import replace

import pytest

from fakes import FakeMemory
from mindpalace.logic import parties as palace_parties
from mindpalace.palace import MindPalace
from theophilus.ports.memory import Parties
from theophilus.use_cases.naming import naming
from theophilus.user_settings import UserSettings

NAMES = Parties(agent="Lark", user="Alex Moreau")

PARTIES = ["agent", "user"]


class NamingMemory(FakeMemory):
    """The fake memory, keeping each call of set_parties in calls, and
    raising refusal from it when one is given."""

    def __init__(self, calls, refusal=None):
        super().__init__()
        self.calls = calls
        self.refusal = refusal

    def set_parties(self, parties):
        self.calls.append(("set_parties", parties))
        if self.refusal is not None:
            raise self.refusal
        super().set_parties(parties)


def named(parties, refusal=None):
    """The calls naming makes for parties, in order."""
    calls = []
    naming(parties, memory=NamingMemory(calls, refusal),
           save_names=lambda saved: calls.append(("save_names", saved)))
    return calls


def refusal(party, name):
    """The error with which naming refuses name as the party's, before
    either call; None when it takes the name."""
    calls = []
    try:
        naming(replace(NAMES, **{party: name}), memory=NamingMemory(calls),
               save_names=lambda saved: calls.append(("save_names", saved)))
    except (TypeError, ValueError) as error:
        assert calls == []
        return error
    return None


class _Unwritten:
    """Stands for an open memory to MindPalace.set_parties, so that the
    memory's own checks of the names run and its write is a unit of
    nothing."""

    @contextmanager
    def _writing(self):
        yield None


def _palace_refuses(agent_name):
    try:
        MindPalace.set_parties(_Unwritten(), agent_name, "Lark")
    except (TypeError, ValueError):
        return True
    return False


@functools.cache
def refused_by_the_memory():
    """Every single character that Mind Palace's own set_parties refuses
    in an agent's name, inside a name and as the whole name, found by
    running its checks over every code point with its write left out."""
    characters = [chr(code) for code in range(sys.maxunicode + 1)]
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(palace_parties, "set_parties", lambda *given: None)
        inside = [character for character in characters
                  if _palace_refuses(f"Alex{character}Moreau")]
        alone = [character for character in characters
                 if _palace_refuses(character)]
    # The sweep sees what the memory is known to refuse.
    assert {"\x00", "\n", " ", " ", "\ud800"} <= set(inside)
    assert {" ", "​", "́", "⠀"} <= set(alone)
    return tuple(inside), tuple(alone)


def test_the_names_go_to_the_memory_and_then_are_saved():
    assert named(NAMES) == [("set_parties", NAMES), ("save_names", NAMES)]


def test_names_the_memory_refuses_are_not_saved():
    calls = []
    refused = ValueError("a name another entity holds")
    with pytest.raises(ValueError) as raised:
        naming(NAMES, memory=NamingMemory(calls, refused),
               save_names=lambda saved: calls.append(("save_names", saved)))
    assert raised.value is refused
    assert calls == [("set_parties", NAMES)]


def test_the_settings_hold_no_name_the_memory_refused(tmp_path):
    settings = UserSettings(tmp_path)
    with pytest.raises(ValueError):
        naming(NAMES, memory=NamingMemory([], ValueError("refused")),
               save_names=settings.save_names)
    assert settings.read().names is None
    memory = FakeMemory()
    naming(NAMES, memory=memory, save_names=settings.save_names)
    assert memory.parties == NAMES
    assert settings.read().names == NAMES


def test_the_names_are_trimmed_before_they_are_given_and_saved():
    trimmed = named(Parties(agent="  Lark ", user=" Alex Moreau　"))
    assert trimmed == [("set_parties", NAMES), ("save_names", NAMES)]


def test_a_name_of_80_characters_once_trimmed_is_taken():
    agent, user = "A" * 80, "B" * 80
    calls = named(Parties(agent=f"  {agent}  ", user=user))
    assert calls[-1] == ("save_names", Parties(agent=agent, user=user))


# The joiners and the directional marks, which some scripts need.
JOINERS_AND_MARKS = "‌‍‎‏؜‪‫‬" \
                    "‭‮⁦⁧⁨⁩"


@pytest.mark.parametrize("mark", JOINERS_AND_MARKS,
                         ids=[f"U+{ord(mark):04X}" for mark in
                              JOINERS_AND_MARKS])
def test_a_joiner_or_a_directional_mark_in_a_name_is_taken(mark):
    name = f"Alex{mark}Moreau"
    assert named(replace(NAMES, user=name))[-1] == \
        ("save_names", replace(NAMES, user=name))
    assert mark not in refused_by_the_memory()[0]


REFUSED = {
    "empty": "",
    "white space alone": "  　 ",
    "84 characters": "Moreau" * 14,
    "84 characters once trimmed": " " + "Moreau" * 14 + " ",
    "a NUL": "Alex\x00Moreau",
    "a line feed": "Alex\nMoreau",
    "a line feed at its end": "Alex Moreau\n",
    "a tab": "Alex\tMoreau",
    "a delete": "Alex Moreau\x7f",
    "a control of the C1 set": "Alex\x85Moreau",
    "a line separator": "Alex Moreau",
    "a paragraph separator": "Moreau ",
    "half of a surrogate pair": "Alex\ud800Moreau",
    "joiners alone": "‍‌",
    "a zero-width space and white space": " ​ ",
    "a combining mark alone": "́",
    "the empty cell of Braille": "⠀",
}


@pytest.mark.parametrize("name", REFUSED.values(), ids=REFUSED.keys())
@pytest.mark.parametrize("party", PARTIES)
def test_a_refused_name_reaches_neither_the_memory_nor_the_settings(party,
                                                                     name):
    error = refusal(party, name)
    assert isinstance(error, ValueError)
    assert str(error).startswith(f"the {party}'s name ")
    assert len(str(error)) > len(f"the {party}'s name ")
    assert "Moreau" not in str(error)


@pytest.mark.parametrize("party", PARTIES)
def test_a_name_that_is_not_a_string_is_refused(party):
    error = refusal(party, None)
    assert isinstance(error, TypeError)
    assert str(error).startswith(f"the {party}'s name ")


@pytest.mark.parametrize("party", PARTIES)
def test_every_character_the_memory_refuses_inside_a_name_is_refused_first(
        party):
    inside, _ = refused_by_the_memory()
    taken = [f"U+{ord(character):04X}" for character in inside
             if refusal(party, f"Alex{character}Moreau") is None]
    assert taken == []


@pytest.mark.parametrize("party", PARTIES)
def test_every_character_the_memory_refuses_as_a_name_is_refused_first(
        party):
    _, alone = refused_by_the_memory()
    taken = [f"U+{ord(character):04X}" for character in alone
             if refusal(party, character) is None]
    assert taken == []
