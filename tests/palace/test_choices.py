"""What the user chooses in the App, by read_settings and change_settings: the
memory's provider, its model and the hour a day starts; and what a call of a
model is made with. Each is called through the endpoint, over a settings file
of the test's own, and no provider is ever asked to complete anything."""

import json
import threading
import time
from dataclasses import replace

import pytest

from palace import settings, whole_file
from palace.core import limits
from palace.core.choices import Choices
from palace.core.failures import Failure
from palace.ports.db import DayStart
from palace.ports.provider import Model
from palace.settings import SettingsReader
from support import (
    AGENT_KEY,
    HOST_KEY,
    RUN,
    Client,
    at_once,
    record,
    state_of,
    told,
)

MODELS = [{"name": "fable", "label": "Fable"},
          {"name": "sonnet", "label": "Sonnet"},
          {"name": "opus", "label": "Opus"},
          {"name": "haiku", "label": "Haiku"}]


class Offered:
    """A provider that is only looked at. To call it fails the test."""

    def __init__(self, label, ready=True, models=()):
        self.label, self.is_ready, self.offers = label, ready, models

    def ready(self):
        return self.is_ready

    def models(self):
        return self.offers


@pytest.fixture
def held(settings_file):
    """What the settings file holds."""
    return lambda: json.loads(settings_file.read_text("utf-8"))


@pytest.fixture
def two(serve, memory, settings_file, monkeypatch, log):
    """A host of a service with two providers, the second not ready, and
    the variables that a test gives it."""
    monkeypatch.setitem(settings.PROVIDERS, "other",
                        settings.PROVIDERS["claude_code"])
    offered = {"claude_code": Offered("Claude Code", models=(
        Model("haiku", "Haiku"),)), "other": Offered("Other", ready=False)}

    def two(**variables):
        choices = Choices(SettingsReader(settings_file, variables), offered,
                          log, memory)
        host = Client(serve(memory, choices).port, HOST_KEY)
        host.choices, host.offered = choices, offered
        return host
    return two


def _values(answer):
    return {row["name"]: row["value"] for row in answer.held["settings"]}


def _refusal(answer):
    told = json.loads(answer.failure)
    assert told["message"].endswith(".")
    return told.pop("message"), told


def test_the_settings_are_given_with_the_providers_to_choose_from(host):
    assert host.call("read_settings").held == {
        "settings": [
            {"name": "provider", "value": "claude_code",
             "default": "claude_code", "set_by": "default",
             "changeable": True},
            {"name": "model", "value": None, "default": None,
             "set_by": "default", "changeable": True},
            {"name": "day_start_hour", "value": 4, "default": 4,
             "set_by": "default", "changeable": True}],
        "providers": [{"name": "claude_code", "label": "Claude Code",
                       "ready": True, "models": MODELS}]}


def test_a_provider_that_is_not_ready_and_lists_no_model_says_so(two):
    assert two().call("read_settings").held["providers"] == [
        {"name": "claude_code", "label": "Claude Code", "ready": True,
         "models": [{"name": "haiku", "label": "Haiku"}]},
        {"name": "other", "label": "Other", "ready": False, "models": []}]


def test_no_address_and_no_key_is_given(host, settings_file):
    settings_file.write_text(json.dumps({"providers": {"claude_code": {
        "address": "http://zelda"}}, "claude_program": "/zelda",
        "address": "127.0.0.5"}))
    answer = host.call("read_settings")
    assert answer.held and b"zelda" not in answer.body
    assert b"127.0.0.5" not in answer.body


def test_a_change_holds_at_the_next_read_and_is_in_the_log_by_its_names(
        host, held, log):
    answer = host.call("change_settings", changes={
        "model": "claude-haiku-5-5", "day_start_hour": 6})
    assert answer.held == host.call("read_settings").held
    assert _values(answer) == {"provider": "claude_code",
                               "model": "claude-haiku-5-5",
                               "day_start_hour": 6}
    assert [row["set_by"] for row in answer.held["settings"]] == \
        ["default", "file", "file"]
    assert held() == {"providers": {"claude_code": {
        "model": "claude-haiku-5-5"}}, "day_start_hour": 6}
    [(kind, facts)] = log.lines
    assert kind == "settings_changed"
    assert sorted(facts.pop("settings")) == ["day_start_hour", "model"]
    assert facts == {}


@pytest.mark.parametrize("changes", [
    {"model": "haiku"}, {"day_start_hour": 5, "provider": "claude_code"},
    {"model": None, "day_start_hour": None}, {}])
def test_a_call_sent_twice_does_the_same_and_changes_nothing_again(
        host, settings_file, log, changes):
    settings_file.write_text(json.dumps({
        "day_start_hour": 7, "providers": {"claude_code": {
            "model": "opus"}}}))
    first = host.call("change_settings", changes=changes).held
    after, lines = state_of(settings_file), list(log.lines)
    assert len(lines) == bool(changes)
    assert host.call("change_settings", changes=changes).held == first
    assert state_of(settings_file) == after and log.lines == lines


def test_null_is_a_settings_default(host, settings_file, held):
    settings_file.write_text(json.dumps({
        "provider": "claude_code", "day_start_hour": 7, "port": 9000,
        "providers": {"claude_code": {"model": "opus"}}}))
    answer = host.call("change_settings", changes={
        "provider": None, "model": None, "day_start_hour": None})
    assert _values(answer) == {"provider": "claude_code", "model": None,
                               "day_start_hour": 4}
    assert {row["set_by"] for row in answer.held["settings"]} == {"default"}
    assert held() == {"port": 9000, "providers": {"claude_code": {}}}


# What is refused, each beside its neighbour that is not.

@pytest.mark.parametrize("changes, kind, word", [
    ({"port": 9000}, "setting_fixed", "port is set on the machine"),
    ({"address": "::1"}, "setting_fixed", "address"),
    ({"hosts": None}, "setting_fixed", "hosts"),
    ({"providers": {}}, "setting_fixed", "providers"),
    ({"claude_program": "/a"}, "setting_fixed", "claude_program"),
    ({"claude_config_dir": "/a"}, "setting_fixed", "claude_config_dir"),
    ({"segment_tokens": 2000}, "setting_fixed", "segment_tokens"),
    *(({name: 2000}, "setting_fixed", name) for name in (
        "agent_profile_tokens", "user_profile_tokens",
        "parties_profile_tokens", "profile_tokens")),
    ({"zelda": 5}, "unknown_name", "provider, model, day_start_hour"),
    ({"": 5}, "unknown_name", "no setting"),
    ({"dir": "/a"}, "unknown_name", "no setting"),
    ({"claude_code": {}}, "unknown_name", "no setting"),
    ({"provider": "zelda"}, "invalid_argument", "provider is not"),
    ({"provider": 5}, "invalid_argument", "provider is not"),
    ({"provider": ["zelda"]}, "invalid_argument", "provider is not"),
    ({"model": "--zelda"}, "invalid_argument", "model is not"),
    ({"model": "zelda zelda"}, "invalid_argument", "model is not"),
    ({"model": ""}, "invalid_argument", "model is not"),
    ({"model": "z" * 201}, "invalid_argument", "model is not"),
    ({"model": 5}, "invalid_argument", "model is not"),
    ({"day_start_hour": 24}, "invalid_argument", "day_start_hour is not"),
    ({"day_start_hour": -1}, "invalid_argument", "day_start_hour is not"),
    ({"day_start_hour": "5"}, "invalid_argument", "day_start_hour is not"),
    ({"day_start_hour": 5.0}, "invalid_argument", "day_start_hour is not"),
    ({"day_start_hour": False}, "invalid_argument", "day_start_hour is not"),
    ({"model": "\ud800"}, "invalid_argument", "changes.model")])
def test_each_refusal_has_its_kind_and_changes_nothing(
        host, settings_file, log, changes, kind, word):
    """Beside a change that would be made, whichever comes first."""
    settings_file.write_text('{ "day_start_hour":7 }')
    before = state_of(settings_file)
    for given in (changes, {**changes, "model": "haiku"}
                  if "model" not in changes else changes,
                  {"provider": "claude_code", **changes}):
        said, told = _refusal(host.call("change_settings", changes=given))
        assert told == {"kind": kind} and word in said
        assert "zelda" not in said
    assert settings_file.read_text() == '{ "day_start_hour":7 }'
    assert state_of(settings_file) == before and log.lines == []


@pytest.mark.parametrize("changes", [
    {"provider": "claude_code"}, {"model": "z" * 200}, {"model": "zelda-1"},
    {"day_start_hour": 23}, {"day_start_hour": 0}])
def test_the_neighbour_of_each_that_does_not_fit_is_taken(host, changes):
    assert _values(host.call("change_settings", changes=changes)
                   ).items() >= changes.items()


@pytest.mark.parametrize("arguments, word", [
    ({}, "changes is missing"), ({"changes": None}, "changes is an object"),
    ({"changes": []}, "changes is an object"),
    ({"changes": {}, "model": "haiku"}, "The arguments are: changes")])
def test_changes_are_one_object(host, arguments, word):
    said, told = _refusal(host.call("change_settings", **arguments))
    assert told == {"kind": "invalid_argument"} and word in said


@pytest.mark.parametrize("name, text, value", [
    ("provider", "claude_code", "claude_code"), ("model", "opus", "opus"),
    ("day_start_hour", "9", 9)])
def test_one_that_a_variable_sets_is_fixed_and_the_others_are_not(
        two, held, name, text, value):
    host = two(**{f"PALACE_{name.upper()}": text})
    row = next(row for row in host.call("read_settings").held["settings"]
               if row["name"] == name)
    assert (row["value"], row["set_by"], row["changeable"]) == \
        (value, "variable", False)
    others = {"provider": "claude_code", "model": "haiku",
              "day_start_hour": 5}
    for wanted in (value, others[name], None):
        said, told = _refusal(host.call("change_settings", changes={
            **others, name: wanted}))
        assert told == {"kind": "setting_fixed"} and "variable" in said
    del others[name]
    answer = host.call("change_settings", changes=others)
    assert _values(answer) == {**others, name: value}


def test_a_variable_that_does_not_fit_fixes_nothing(two):
    host = two(PALACE_MODEL="a b", PALACE_DAY_START_HOUR="24")
    assert _values(host.call("change_settings", changes={
        "model": "haiku", "day_start_hour": 5})) == {
            "provider": "claude_code", "model": "haiku", "day_start_hour": 5}
    assert host.choices.chosen().model == "haiku"


def test_a_provider_that_is_not_ready_is_refused_until_it_is(two, held):
    host = two()
    said, told = _refusal(host.call("change_settings", changes={
        "model": "large", "provider": "other"}))
    assert told == {"kind": "invalid_argument"} and "ready" in said
    host.offered["other"].is_ready = True
    assert _values(host.call("change_settings", changes={
        "model": "large", "provider": "other"}))["model"] == "large"
    # Each has the model it last had.
    for provider, model in (("claude_code", None), ("other", "large")):
        assert _values(host.call("change_settings", changes={
            "provider": provider}))["model"] == model
    # And the default is held to the same.
    host.offered["claude_code"].is_ready = False
    assert _refusal(host.call("change_settings", changes={
        "provider": None}))[1] == {"kind": "invalid_argument"}


# The hour a day starts, of which the memory is asked at each call.

def _changed_to(host, hour):
    assert _values(host.call("change_settings", changes={
        "day_start_hour": hour}))["day_start_hour"] == hour


def _fixed(host, settings_file):
    """The hour as it is given, seen to be the one choice that cannot be
    changed."""
    before = settings_file.read_text()
    rows = host.call("read_settings").held["settings"]
    assert {row["name"]: row["changeable"] for row in rows} == {
        "provider": True, "model": True, "day_start_hour": False}
    for hour in (7, None):
        said, told = _refusal(host.call("change_settings", changes={
            "model": "haiku", "day_start_hour": hour}))
        assert told == {"kind": "setting_fixed"}
        assert "until the memory holds its first episode, and not while a " \
            "consolidation runs" in said
    assert settings_file.read_text() == before
    assert host.call("change_settings", changes={
        "model": "haiku"}).held["settings"] == [
        rows[0], {**rows[1], "value": "haiku", "set_by": "file"}, rows[2]]
    return rows[2]


def _run_ended(database):
    database._connection.execute(
        "UPDATE runs SET state = 'completed', ended_offset = 0, "
        "ended_at = '2026-12-07T12:00:00.000Z'")


def test_the_hour_can_change_until_the_first_episode_is_there(
        two, memory, database, settings_file):
    """From then on the one that the memory keeps is given, with what gave it
    then, whatever the file or a variable says."""
    record(memory, "harbour")
    host = two()
    _changed_to(host, 6)
    told(database, start=lambda: DayStart(6, "file"))
    _run_ended(database)
    kept = {"name": "day_start_hour", "value": 6, "default": 4,
            "set_by": "file", "changeable": False}
    assert _fixed(host, settings_file) == kept
    settings_file.write_text('{"day_start_hour": 9}')
    assert _fixed(host, settings_file) == kept
    assert _fixed(two(PALACE_DAY_START_HOUR="9"), settings_file) == kept


def test_the_hour_cannot_change_while_a_run_works(two, memory, database,
                                                  settings_file):
    """And can again after one that wrote no episode."""
    record(memory, "harbour")
    host = two()
    _changed_to(host, 5)
    with database.writing() as unit:
        unit.add_run(RUN)
    row = _fixed(host, settings_file)
    assert (row["value"], row["set_by"]) == (5, "file")
    _run_ended(database)
    _changed_to(host, 6)


def _begun(database, call):
    """The thread of a call, once it waits for its turn to write or has
    ended."""
    thread = threading.Thread(target=call, daemon=True)
    thread.start()
    until = time.monotonic() + 20
    while thread.is_alive() and not database._turns._writes:
        assert time.monotonic() < until
        time.sleep(0.001)
    return thread


def test_the_first_episode_keeps_an_hour_that_is_just_being_changed(
        host, memory, database, settings_file, monkeypatch):
    """One that is to be stored between the asking whether the hour may change
    and the writing of it waits for that, and asks for the hour then."""
    record(memory, "harbour")
    change, threads = SettingsReader.change, []

    def by_settings():
        hour = SettingsReader(settings_file, {}).read().setting(
            "day_start_hour")
        return DayStart(hour.value, hour.set_by)

    def changing(self, changes):
        threads.append(_begun(database, lambda: told(database,
                                                     start=by_settings)))
        return change(self, changes)

    monkeypatch.setattr(SettingsReader, "change", changing)
    _changed_to(host, 5)
    threads[0].join(20)
    with database.reading(60, lambda: False) as unit:
        assert unit.day_start() == DayStart(5, "file")
    monkeypatch.undo()
    assert _fixed(host, settings_file)["value"] == 5


def test_the_hour_is_not_changed_while_the_first_episode_is_being_stored(
        host, memory, database, settings_file):
    """The change waits for the episode, which has asked for the hour by
    then, and is refused."""
    record(memory, "harbour")
    threads, answers = [], []

    def by_settings():
        threads.append(_begun(database, lambda: answers.append(host.call(
            "change_settings", changes={"day_start_hour": 5}))))
        return DayStart(4, "default")

    told(database, start=by_settings)
    threads[0].join(20)
    [answer] = answers
    assert _refusal(answer)[1] == {"kind": "setting_fixed"}
    assert not settings_file.exists()


def test_a_memory_at_work_on_something_else_is_told_of_in_time(
        host, database, settings_file, monkeypatch):
    """The hour it may keep is a part of either answer, so that neither is
    given without it, and nothing is changed."""
    monkeypatch.setattr(limits, "READING", 0.1)
    with database.writing():
        for tool, given in (("read_settings", {}), (
                "change_settings", {"changes": {"model": "haiku"}})):
            said, told = _refusal(host.call(tool, **given))
            assert told == {"kind": "out_of_time"}
            assert "Nothing was changed. Ask again." in said
    assert not settings_file.exists()
    monkeypatch.undo()
    assert _values(host.call("change_settings", changes={
        "model": "haiku"}))["model"] == "haiku"


# A file that is damaged, and one that cannot be written.

@pytest.mark.parametrize("text, line, hour, model", [
    ('{"day_start_hour": 9,', 1, 7, "opus"), ("[]", 1, 7, "opus"),
    ('{"day_start_hour": 9,\n"hour": 5}', 2, 9, None),
    ('{"day_start_hour": 24}', 1, 7, None),
    ('{"providers": {"claude_code":\n{"model": 5}}}', 2, 4, "opus")])
def test_a_damaged_file_is_told_by_its_line_and_what_runs_is_given(
        two, settings_file, log, text, line, hour, model):
    settings_file.write_text(json.dumps({"day_start_hour": 7, "providers": {
        "claude_code": {"model": "opus"}}}))
    host = two()
    # Something has read the settings before the slip, as the service has.
    begun = host.choices.chosen()
    settings_file.write_text(text)
    before = state_of(settings_file)
    assert _values(host.call("read_settings")) == {
        "provider": "claude_code", "model": model, "day_start_hour": hour}
    for changes in ({"model": "haiku"}, {"day_start_hour": 5}, {}):
        said, told = _refusal(host.call("change_settings", changes=changes))
        assert told == {"kind": "settings_unreadable"}
        assert f"Line {line} " in said
    assert state_of(settings_file) == before and log.lines == []
    # No call of a model begins, and one that has goes on with its own.
    with pytest.raises(Failure) as raised:
        host.choices.chosen()
    assert raised.value.kind == "settings_unreadable"
    assert f"Line {line} " in raised.value.message
    assert (begun.provider, begun.model) == (host.offered["claude_code"],
                                             "opus")
    settings_file.write_text("{}")
    assert host.choices.chosen().model is None
    assert host.call("change_settings", changes={"model": "haiku"}).held


def test_a_file_that_cannot_be_read_has_no_line(two, settings_file):
    settings_file.mkdir()
    said, told = _refusal(two().call("change_settings", changes={
        "model": "haiku"}))
    assert told == {"kind": "settings_unreadable"}
    assert "It cannot be read." in said and "Line" not in said


@pytest.mark.parametrize("number, reason", [
    (28, "disk_full"), (13, "no_access"), (5, "failed")])
def test_a_file_that_cannot_be_written_is_storage_unavailable(
        host, settings_file, monkeypatch, log, number, reason):
    settings_file.write_text("{}")

    def fails(descriptor):
        raise OSError(number, "It fails")

    monkeypatch.setattr(whole_file.os, "fsync", fails)
    said, told = _refusal(host.call("change_settings", changes={
        "model": "haiku"}))
    assert told == {"kind": "storage_unavailable", "reason": reason}
    assert "cannot be written (It fails)" in said
    assert settings_file.read_text() == "{}" and log.lines == []


# What a call of a model is made with.

def test_what_is_chosen_is_the_provider_and_its_model(two, settings_file):
    host = two()
    host.offered["other"].is_ready = True
    assert host.choices.chosen().model is None
    first = host.call("change_settings", changes={"model": "haiku"})
    assert first.held
    begun = host.choices.chosen()
    host.call("change_settings", changes={"provider": "other",
                                          "model": "large"})
    chosen = host.choices.chosen()
    assert (chosen.provider, chosen.model) == (host.offered["other"],
                                               "large")
    # What began with another keeps it.
    assert (begun.provider, begun.model) == (host.offered["claude_code"],
                                             "haiku")


@pytest.mark.parametrize("model", [None, "haiku"])
def test_a_run_is_recorded_with_what_was_chosen_as_it_began(
        two, memory, database, model):
    """The provider by its name, and no name of a model where the provider's
    own was, whatever that is."""
    record(memory, "harbour")
    host = two()
    assert host.call("change_settings", changes={"model": model}).held
    chosen = host.choices.chosen()
    with database.writing() as unit:
        unit.add_run(replace(RUN, provider=chosen.name, model=chosen.model))
    assert database._connection.execute(
        "SELECT provider, model FROM runs").fetchall() == [
        ("claude_code", model)]


def test_two_changes_at_once_are_both_made(host, held, log):
    made = at_once([
        lambda: host.call("change_settings", changes={"model": "haiku"}),
        lambda: host.call("change_settings", changes={"day_start_hour": 5})])
    assert all(answer.held for answer in made)
    assert held() == {"day_start_hour": 5, "providers": {"claude_code": {
        "model": "haiku"}}}
    assert sorted(facts["settings"] for _, facts in log.lines) == \
        [["day_start_hour"], ["model"]]


def test_neither_tool_is_the_agents(server, host):
    agent = Client(server.port, AGENT_KEY)
    for tool, given in (("read_settings", {}),
                        ("change_settings", {"changes": {"model": "a"}})):
        assert agent.call(tool, **given).status == 403
    assert _values(host.call("read_settings"))["model"] is None
