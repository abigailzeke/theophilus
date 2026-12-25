"""What the model provider port asks of every adapter. Each adapter is held to
these tests by an entry of ADAPTERS, which gives it a provider to talk to that
does as the test says, and no model is called."""

import threading
from datetime import UTC, datetime, timedelta

import pytest

from palace.outbound.claude_code import ClaudeCode
from palace.ports.provider import (
    CallFailed,
    Completion,
    DeadlinePassed,
    ModelUnavailable,
    NoCompletion,
    Provider,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    Tokens,
    Usage,
)
from palace.settings import DoesNotFit, SettingsReader
from stand_in import StandIn, Time, gone
from support import at_once

SCHEMA = {"type": "object", "properties": {"word": {"type": "string"}},
          "required": ["word"], "additionalProperties": False}

FIVE = (ProviderUnavailable, CallFailed, ModelUnavailable, ProviderLimited,
        RefusedByModel)

# What comes back with an answer or a failure and may be in no sentence.
SECRET = "Zelda came back"


class OverClaudeCode:
    """Claude Code's adapter, over a program that stands in its place."""

    def __init__(self, folder):
        self.time = Time()
        self.program = StandIn(folder / "stand-in")
        self.calls = folder / "calls"
        self.provider = ClaudeCode(str(self.program.path), None, {},
                                   self.calls, wait=self.time.wait)

    def answers(self, output, model="small"):
        """Have it answer every call with this output, on this model, having
        read 30 tokens and written 4, with half of the week used."""
        ends = (datetime.now(UTC) + timedelta(days=3)).timestamp()
        self.program.does(
            {"type": "system", "subtype": "init", "model": model},
            {"type": "rate_limit_event", "rate_limit_info": {
                "status": "allowed", "unifiedWindows": {
                    "seven_day": {"utilization": 0.5, "resetsAt": ends}}}},
            {"type": "result", "subtype": "success", "is_error": False,
             "num_turns": 2, "structured_output": output, "usage": {
                 "input_tokens": 10, "cache_read_input_tokens": 15,
                 "cache_creation_input_tokens": 5, "output_tokens": 4}})

    def ends_as(self, how):
        """Have it end every call as one of the five."""
        begun = {"type": "system", "subtype": "init", "model": "small"}
        result = {"type": "result", "subtype": "success", "is_error": True,
                  "result": SECRET}
        errors = {ModelUnavailable: "model_not_found",
                  ProviderLimited: "rate_limit"}
        if how is ProviderUnavailable:
            self.program.does(SECRET, code=1)
        elif how is CallFailed:
            self.program.does(begun, result, code=1)
        elif how is RefusedByModel:
            self.program.does(begun, {**result, "is_error": False})
        else:
            self.program.does(begun, {"type": "assistant", "message": {},
                                      "error": errors[how]}, result, code=1)

    def never_ends(self):
        self.program.does({"type": "system", "subtype": "init",
                           "model": "small"}, then="waits")

    def begun(self, count):
        """Wait until so many calls have reached it."""
        self.program.seen(count)

    def sent(self):
        """The prompt and the model of each call, in their order."""
        return [(each["input"], each["arguments"][
            each["arguments"].index("--model") + 1])
            for each in self.program.seen(self.program.starts())]

    # The model that is asked for where none is named.
    own_model = "default"

    def nothing_is_left(self):
        return all(gone(each["process"]) for each in
                   self.program.seen(self.program.starts())) and \
            not (self.calls.exists() and list(self.calls.iterdir()))


ADAPTERS = {"claude_code": OverClaudeCode}


@pytest.fixture(params=ADAPTERS)
def over(request, tmp_path):
    over = ADAPTERS[request.param](tmp_path)
    yield over
    over.provider.stop()


def _call(over, prompt="A question", model="small", deadline=60,
          schema=SCHEMA):
    return over.provider.complete("extract", prompt, schema, deadline, model)


def test_an_answer_comes_with_its_model_its_tokens_and_the_usage(over):
    over.answers({"word": "yes"})
    given = _call(over)
    assert given == Completion({"word": "yes"}, "small", Tokens(30, 4),
                               given.usage)
    assert isinstance(given.usage, Usage)
    assert (given.usage.window_seconds, given.usage.used) == (604_800, 0.5)
    left = given.usage.resets_at - datetime.now(UTC)
    assert timedelta(days=2) < left <= timedelta(days=3)
    assert over.nothing_is_left()


@pytest.mark.parametrize("model", ["", "  ", "\ud800", "a\udfffb", 5, None])
def test_a_models_name_that_nothing_can_store_is_taken_as_not_told(over,
                                                                   model):
    """The answer is as good as any."""
    over.answers({"word": "yes"}, model=model)
    given = _call(over)
    assert (given.output, given.model) == ({"word": "yes"}, None)


@pytest.mark.parametrize("how", FIVE, ids=lambda how: how.__name__)
def test_each_of_the_five_says_why_in_words_of_ours_alone(over, how):
    over.ends_as(how)
    with pytest.raises(NoCompletion) as raised:
        _call(over, prompt="Zelda was sent")
    assert type(raised.value) is how
    said = str(raised.value)
    assert said[0].isupper() and said.endswith(".")
    assert "Zelda" not in said
    # And nothing of either is on the way to it.
    assert "Zelda" not in repr(raised.value.__cause__)
    assert over.nothing_is_left()


def test_the_five_are_the_ways_in_which_a_call_gives_nothing():
    assert set(NoCompletion.__subclasses__()) == set(FIVE)


def test_the_prompt_reaches_the_model_as_it_is(over):
    over.answers({"word": "yes"})
    prompt = 2000 * ("\u6e2f \U0001f600 e\u0301 \u200f\r\n\t\x00\x1b\"\\' "
                     "{{x}} $HOME")
    _call(over, prompt=prompt)
    [(sent, _)] = over.sent()
    assert sent == prompt


def test_the_model_is_the_one_each_call_names(over):
    over.answers({"word": "yes"})
    for model in ("small", "large", None):
        _call(over, model=model)
    assert [model for _, model in over.sent()] == \
        ["small", "large", over.own_model]


def test_a_call_is_ended_at_its_deadline_and_says_that_it_was(over):
    """It has failed, and whoever called may know that there was too little
    time for what was asked."""
    over.never_ends()
    [ended, _] = at_once([
        lambda: _call(over, deadline=7),
        lambda: (over.begun(1), over.time.is_up())])
    assert type(ended) is DeadlinePassed and "deadline" in str(ended)
    assert isinstance(ended, CallFailed)
    assert over.time.asked[0] == 7
    assert over.nothing_is_left()


def test_calls_are_under_way_side_by_side(over):
    """Three are under way at once, and a stop ends all of them and returns
    once they are over."""
    over.never_ends()
    [*ended, left] = at_once([lambda: _call(over)] * 3 + [
        lambda: (over.begun(3), over.provider.stop(),
                 over.nothing_is_left())[-1]])
    assert left is True
    assert {type(each) for each in ended} == {CallFailed}
    assert all("stopping" in str(each) for each in ended)


def test_no_call_begins_after_a_stop(over):
    over.answers({"word": "yes"})
    _call(over)
    for _ in range(2):
        over.provider.stop()
        with pytest.raises(ProviderUnavailable, match="stopping"):
            _call(over)
    assert len(over.sent()) == 1


def test_a_failed_call_is_no_bar_to_the_next(over):
    for how in FIVE:
        over.ends_as(how)
        with pytest.raises(how):
            _call(over)
    over.answers({"word": "yes"})
    assert _call(over).output == {"word": "yes"}


def test_the_models_to_choose_are_names_that_the_settings_take(over,
                                                               tmp_path):
    """And to list them calls nothing."""
    settings = SettingsReader(tmp_path / "settings.json", {})
    for model in over.provider.models():
        assert model.label
        assert settings.change({"model": model.name}) == ["model"]
        assert settings.read().model == model.name
    with pytest.raises(DoesNotFit):
        settings.change({"model": "--a-flag"})
    assert over.sent() == []


def test_it_has_all_that_the_port_asks_for(over):
    """What a class takes from the port and does not give itself answers
    nothing."""
    assert isinstance(over.provider.label, str) and over.provider.label
    assert over.provider.ready() is True
    for name in ("ready", "models", "complete", "stop"):
        assert getattr(type(over.provider), name) is not \
            getattr(Provider, name)


def test_a_stop_with_no_call_under_way_returns_at_once(over):
    stopping = threading.Thread(target=over.provider.stop)
    stopping.start()
    stopping.join(20)
    assert not stopping.is_alive()
