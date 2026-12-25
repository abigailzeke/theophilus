"""Claude Code's adapter: the program it starts and what that is given, what
it tells and which of the port's five an ending is, and that nothing of a call
is left once it is over. A program of the tests' own stands in its place."""

import json
import os
import shutil
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from palace.composition import _providers
from palace.folder import Folder
from palace.outbound.claude_code import ClaudeCode, child
from palace.outbound.claude_code.events import Told
from palace.ports.provider import (
    AnswerCutOff,
    CallFailed,
    DeadlinePassed,
    ModelUnavailable,
    ProviderLimited,
    ProviderUnavailable,
    RefusedByModel,
    RequestInvalid,
    Tokens,
    Usage,
)
from palace.settings import SettingsReader
from stand_in import StandIn, Time, alive, gone
from support import at_once

SCHEMA = {"type": "object", "properties": {"word": {"type": "string"}},
          "required": ["word"], "additionalProperties": False}

INIT = {"type": "system", "subtype": "init", "model": "claude-small-1"}
ANSWER = {"type": "result", "subtype": "success", "is_error": False,
          "num_turns": 2, "structured_output": {"word": "yes"},
          "usage": {"input_tokens": 2, "output_tokens": 3}}
FAILED = {"type": "result", "subtype": "success", "is_error": True,
          "num_turns": 1}

NOW = datetime(2026, 12, 25, 4, 30, tzinfo=UTC)

RECORDED = json.loads((Path(__file__).parent / "recordings" /
                       "claude-code-calls.json").read_text(encoding="utf-8"))


@pytest.fixture
def program(tmp_path):
    return StandIn(tmp_path / "stand-in").does(INIT, ANSWER)


@pytest.fixture
def held():
    return Time()


@pytest.fixture
def made(tmp_path, program, held):
    """Makes adapters over the program, and stops them at the end."""
    started = []

    def made(environ=None, config_dir=None, name=None, wait=held.wait):
        started.append(ClaudeCode(name or str(program.path), config_dir,
                                  environ or {}, tmp_path / "calls", wait))
        return started[-1]

    yield made
    for each in started:
        each.stop()


@pytest.fixture
def adapter(made):
    return made()


def _call(adapter, prompt="A question", model=None, deadline=60):
    return adapter.complete("extract", prompt, SCHEMA, deadline, model)


def _nothing_left(tmp_path):
    folder = tmp_path / "calls"
    return not folder.exists() or list(folder.iterdir()) == []


# What the program is started with.

def test_it_is_started_as_the_prompts_were_proved(adapter, program):
    _call(adapter, prompt="The prompt", model="haiku")
    [seen] = program.seen()
    assert seen["arguments"] == [
        "-p", "--output-format", "stream-json", "--verbose",
        "--setting-sources=", "--strict-mcp-config",
        "--disable-slash-commands", "--model", "haiku", "--tools", "",
        "--no-session-persistence", "--settings", json.dumps({
            "autoMemoryEnabled": False, "disableAllHooks": True,
            "disableClaudeAiConnectors": True}),
        "--system-prompt", "Answer the request exactly as it asks.",
        f"--json-schema={json.dumps(SCHEMA)}"]
    assert seen["input"] == "The prompt"


def test_the_prompt_is_in_no_argument_and_no_variable(adapter, program):
    """And one of 80,000 characters goes as any other does."""
    prompt = "The harbour \u6e2f \U0001f600 \x00\r\n\u2028" * 5_000
    assert len(prompt) > 80_000
    _call(adapter, prompt=prompt)
    [seen] = program.seen()
    assert seen["input"] == prompt
    assert "harbour" not in json.dumps([seen["arguments"], seen["environ"]])


@pytest.mark.parametrize("prompt", ["/help", "/help me", "/", "//", "/a/b"])
def test_a_prompt_is_never_a_command_of_the_programs(adapter, program,
                                                     prompt):
    _call(adapter, prompt=prompt)
    assert program.seen()[0]["input"] == f" {prompt}"


def test_nothing_of_a_session_round_the_service_is_passed_on(tmp_path,
                                                             program):
    """By the composition root, which reads the environment, and the adapter,
    which is given it. What the program needs of it is passed."""
    ours = {"PALACE_DIR": "x", "PALACE_CLAUDE_PROGRAM": str(program.path),
            "PALACE_MODEL": "x"}
    theirs = {"CLAUDECODE": "1", "CLAUDE_CONFIG_DIR": "/elsewhere",
              "CLAUDE_CODE_OAUTH_TOKEN": "x", "ANTHROPIC_API_KEY": "x",
              "ANTHROPIC_MODEL": "x", "AI_AGENT": "x"}
    kept = {"PATH": os.defpath, "HOME": str(tmp_path), "LANG": "en_GB.UTF-8",
            "HTTPS_PROXY": "http://127.0.0.1:9", "AI_AGENTS": "x",
            "MY_CLAUDE": "x", "TMPDIR": str(tmp_path)}
    environ = {**ours, **theirs, **kept}
    adapter = _providers(Folder(tmp_path), environ, SettingsReader(
        tmp_path / "settings.json", environ).read())["claude_code"]
    _call(adapter)
    [seen] = program.seen()
    # What the shell and the system add by themselves is none of ours.
    given = {name: value for name, value in seen["environ"].items()
             if name not in ("PWD", "SHLVL", "_", "LC_CTYPE", "OLDPWD",
                             "__CF_USER_TEXT_ENCODING")}
    assert given == {**kept, "DISABLE_AUTOUPDATER": "1"}


def test_the_folder_of_its_sign_in_is_passed_when_it_is_set(made, program):
    _call(made({"CLAUDE_CONFIG_DIR": "/elsewhere"}, config_dir="/sign-in"))
    assert program.seen()[0]["environ"]["CLAUDE_CONFIG_DIR"] == "/sign-in"


def test_it_is_found_on_the_path_it_is_given(made, program):
    adapter = made({"PATH": f"/nowhere:{program.folder}"}, name="claude")
    assert _call(adapter).output == {"word": "yes"}


def test_each_call_has_an_empty_folder_that_goes_with_it(adapter, program,
                                                         tmp_path):
    program.does(INIT, ANSWER, litter=True)
    for _ in range(2):
        _call(adapter)
    first, second = program.seen(2)
    assert first["folder"] != second["folder"]
    for seen in (first, second):
        assert os.path.dirname(seen["folder"]) == \
            os.path.realpath(tmp_path / "calls")
        assert seen["inside"] == ["inside"]
    assert _nothing_left(tmp_path)


def test_what_a_killed_service_left_is_cleared_at_the_next_start(tmp_path,
                                                                 made):
    left = tmp_path / "calls" / "tmpabc"
    left.mkdir(parents=True)
    (left / "file").touch()
    made()
    assert _nothing_left(tmp_path)


def test_its_models_are_its_aliases_and_to_list_them_starts_nothing(
        adapter, program):
    assert [(model.name, model.label) for model in adapter.models()] == [
        ("fable", "Fable"), ("sonnet", "Sonnet"), ("opus", "Opus"),
        ("haiku", "Haiku")]
    assert adapter.label == "Claude Code" and adapter.ready() is True
    assert program.starts() == 0


# What real runs of the program printed.

@pytest.fixture
def recorded(adapter, program):
    """Makes a call that is answered as the real one of this name was."""
    def recorded(name, **changed):
        kept = RECORDED[name]
        program.does(*kept["lines"], **{"code": kept["code"], **changed})
        return _call(adapter)
    return recorded


def test_a_real_answer_is_read(recorded):
    given = recorded("answered")
    assert given.output == {"colour": "Yellow", "legs": 8}
    assert (given.model, given.tokens) == ("claude-haiku-5-5",
                                           Tokens(1162, 77))


def test_a_real_answer_names_the_model_that_was_the_providers_own(recorded):
    assert recorded("own_model").model == "claude-fable-5-2"


def test_a_real_run_had_no_tool_and_no_server_of_the_users():
    """Which the flags alone see to, and no test with a stand-in can."""
    for name in ("answered", "own_model", "no_model"):
        begun = RECORDED[name]["lines"][0]
        assert begun["tools"] == ["StructuredOutput"]
        assert begun["mcp_servers"] == []
        assert all(plugin["source"].endswith("@builtin")
                   for plugin in begun["plugins"])


def test_a_model_that_is_not_there_is_told_so(recorded):
    with pytest.raises(ModelUnavailable):
        recorded("no_model")


def test_an_account_that_is_signed_out_is_limited_until_its_user_mends_it(
        recorded, adapter, program):
    """It is not tried again by itself, as a service with too much to do
    is."""
    with pytest.raises(ProviderLimited, match="signed out.*Sign in") as \
            raised:
        recorded("signed_out")
    assert raised.value.until is None
    program.does(*_refused("overloaded", 529), code=1)
    with pytest.raises(ProviderUnavailable, match="too much to do"):
        _call(adapter)


# Which of the five an ending is.

def _refused(error=None, status=None, limit=None):
    """What it prints of a request that was refused."""
    return [INIT, *([{"type": "rate_limit_event", "rate_limit_info": limit}]
                    if limit else []),
            {"type": "assistant", "message": {"model": "<synthetic>"},
             **({"error": error} if error else {})},
            {**FAILED, "api_error_status": status}]


ENDS = int((datetime.now(UTC) + timedelta(hours=3)).timestamp())
AT_ITS_LIMIT = {"status": "rejected", "resetsAt": ENDS,
                "rateLimitType": "five_hour"}


@pytest.mark.parametrize("events, code, kind, word", [
    # The account at its limit.
    (_refused("rate_limit", 429, AT_ITS_LIMIT), 1, ProviderLimited,
     "ends by itself"),
    (_refused(None, 429, AT_ITS_LIMIT), 1, ProviderLimited,
     "ends by itself"),
    (_refused("rate_limit"), 1, ProviderLimited, "did not say when"),
    (_refused(None, 429), 1, ProviderLimited, "did not say when"),
    # An account that its user has to mend.
    (_refused("authentication_failed"), 1, ProviderLimited, "signed out"),
    (_refused("authentication_failed", 401), 1, ProviderLimited,
     "signed out"),
    (_refused(None, 401), 1, ProviderLimited, "signed out"),
    (_refused("billing_error", 400), 1, ProviderLimited, "billing"),
    (_refused("account_on_hold"), 1, ProviderLimited, "on hold"),
    (_refused("oauth_org_not_allowed"), 1, ProviderLimited, "organisation"),
    (_refused("cloud_credential_error"), 1, ProviderLimited, "credentials"),
    (_refused(None, 403), 1, ProviderLimited, "not allowed"),
    # A provider that has too much to do, whose error may have another word.
    (_refused("overloaded", 529), 1, ProviderUnavailable, "too much to do"),
    (_refused("overloaded"), 1, ProviderUnavailable, "too much to do"),
    (_refused("server_error", 529), 1, ProviderUnavailable,
     "too much to do"),
    # A program that never got so far.
    ([], 0, ProviderUnavailable, "before it had started"),
    ([], 1, ProviderUnavailable, "exit code 1"),
    (["Zelda", "", "[]", "5", "null", "{", "[" * 200_000, '"type"'], 1,
     ProviderUnavailable, "before it had started"),
    ([{**FAILED, "startup_failure_reason": "resume_target_not_found"}], 1,
     ProviderUnavailable, "refused to start"),
    ([INIT, {**ANSWER, "num_turns": 0, "structured_output": None}], 0,
     ProviderUnavailable, "asked no model"),
    ([INIT, {"type": "assistant", "message": {"model": "<synthetic>"},
             "local_command_outcome": "x"}, FAILED], 0,
     ProviderUnavailable, "asked no model"),
    # A model that the account does not have.
    (_refused("model_not_found", 404), 1, ModelUnavailable,
     "does not have the model"),
    (_refused("model_not_found"), 1, ModelUnavailable, "model"),
    # A model that answered, and not as it was asked to.
    ([INIT, {**FAILED, "subtype": "error_max_structured_output_retries"}], 1,
     RefusedByModel, "in the form"),
    ([INIT, {**ANSWER, "structured_output": None, "result": "Zelda"}], 0,
     RefusedByModel, "in the form"),
    ([INIT, {**ANSWER, "structured_output": "Zelda"}], 0, RefusedByModel,
     "in the form"),
    ([INIT, {"type": "assistant", "message": {"stop_reason": "refusal"}},
      FAILED], 1, RefusedByModel, "declined"),
    ([INIT, {**FAILED, "stop_reason": "refusal"}], 1, RefusedByModel,
     "declined"),
    ([INIT, {**ANSWER, "structured_output": None,
             "stop_reason": "refusal"}], 0, RefusedByModel, "declined"),
    # Any other end without an answer.
    ([INIT], 0, CallFailed, "no result"), ([INIT], -9, CallFailed, "result"),
    ([INIT, FAILED], 1, CallFailed, "without an answer"),
    ([INIT, ANSWER], 1, CallFailed, "without an answer"),
    ([INIT, {**ANSWER, "is_error": True}], 0, CallFailed, "without"),
    (_refused("server_error", 500), 1, CallFailed, "without an answer"),
    # An answer that was cut off for its length, and a request that is
    # refused as it stands.
    (_refused("max_output_tokens"), 1, AnswerCutOff, "for its length"),
    ([INIT, {"type": "assistant", "message": {"stop_reason": "max_tokens"}},
      FAILED], 1, AnswerCutOff, "for its length"),
    ([*_refused("max_output_tokens")[:-1], {
        **FAILED, "subtype": "error_max_structured_output_retries"}], 1,
     AnswerCutOff, "for its length"),
    (_refused("invalid_request", 400), 1, RequestInvalid, "not valid"),
    (_refused("invalid_request"), 1, RequestInvalid, "not valid"),
    (_refused(None, 400), 1, RequestInvalid, "not valid"),
    (_refused("server_error", 400), 1, CallFailed, "without an answer"),
    ([INIT, {**FAILED, "subtype": "error_max_turns"}], 1, CallFailed,
     "without an answer"),
    ([INIT, {**FAILED, "subtype": "error_during_execution"}], 1, CallFailed,
     "without an answer")])
def test_each_ending_is_one_of_the_five(events, code, kind, word):
    told = Told()
    for event in events:
        told.line((event if isinstance(event, str) else
                   json.dumps(event)).encode() + b"\n")
    with pytest.raises(kind) as raised:
        told.completion(code)
    assert type(raised.value) is kind and word in str(raised.value)
    assert "Zelda" not in str(raised.value)
    if kind is ProviderLimited:
        assert raised.value.until == (
            datetime.fromtimestamp(ENDS, UTC) if "by itself" in word
            else None)


@pytest.mark.parametrize("error", ["max_output_tokens", "invalid_request"])
def test_an_answer_that_comes_after_all_is_as_good_as_any(error):
    """The program may ask again by itself, and what it then gives holds."""
    told = Told()
    for event in (*_refused(error)[:-1], ANSWER):
        told.line(json.dumps(event).encode() + b"\n")
    assert told.completion(0).output == ANSWER["structured_output"]
    # And what comes to nothing after a message with no error is not that.
    told = Told()
    for event in (*_refused(error)[:-1], {"type": "assistant", "message": {}},
                  FAILED):
        told.line(json.dumps(event).encode() + b"\n")
    with pytest.raises(CallFailed) as raised:
        told.completion(1)
    assert type(raised.value) is CallFailed


@pytest.mark.parametrize("limit", [
    {"status": "allowed", "resetsAt": ENDS},
    {"status": "allowed_warning", "resetsAt": ENDS, "unifiedWindows": {
        "five_hour": {"status": "rejected", "resetsAt": ENDS}}},
    {"status": "rejected"}, {"status": "rejected", "resetsAt": "soon"},
    {"status": "rejected", "resetsAt": True},
    {"status": "rejected", "resetsAt": 1e300}, {"resetsAt": ENDS}])
def test_no_time_is_told_that_is_not_the_limits_own(limit):
    """The status of the account alone says that its requests are refused,
    and the end of a window that refuses nothing is not a limit's."""
    told = Told()
    for event in _refused("rate_limit", 429, limit):
        told.line(json.dumps(event).encode())
    with pytest.raises(ProviderLimited) as raised:
        told.completion(1)
    assert raised.value.until is None
    assert "did not say when" in str(raised.value)


def test_a_limit_is_the_one_told_last():
    told = Told()
    for limit in (AT_ITS_LIMIT, {"status": "allowed", "resetsAt": ENDS}):
        told.line(json.dumps({"type": "rate_limit_event",
                              "rate_limit_info": limit}).encode())
    for event in _refused("rate_limit"):
        told.line(json.dumps(event).encode())
    with pytest.raises(ProviderLimited, match="did not say when"):
        told.completion(1)


def test_a_request_refused_again_is_what_it_was_last():
    told = Told()
    for error in ("overloaded", "authentication_failed"):
        for event in _refused(error):
            told.line(json.dumps(event).encode())
    with pytest.raises(ProviderLimited, match="signed out"):
        told.completion(1)


def test_an_event_with_a_byte_that_is_no_text_is_read_all_the_same():
    told = Told()
    told.line(b'{"type": "system", "subtype": "init", "cwd": "/caf\xe9"}')
    with pytest.raises(CallFailed, match="no result"):
        told.completion(1)


def test_an_error_of_another_agents_message_is_not_the_calls():
    told = Told()
    for event in (INIT, {"type": "assistant", "error": "rate_limit",
                         "parent_tool_use_id": "x"}, ANSWER):
        told.line(json.dumps(event).encode())
    assert told.completion(0).output == {"word": "yes"}


@pytest.mark.parametrize("event", [
    {"type": "system", "subtype": "init", "model": 5}, {"type": []},
    {"type": "assistant", "message": "Zelda", "error": ["rate_limit"]},
    {"type": "assistant"}, {"type": "rate_limit_event"},
    {"type": "rate_limit_event", "rate_limit_info": []},
    {"type": "rate_limit_event", "rate_limit_info": {
        "status": {}, "unifiedWindows": {"seven_day": 5}}},
    {"type": "result", "usage": "Zelda", "api_error_status": "429",
     "subtype": []}])
def test_an_event_of_no_shape_it_knows_is_no_fault_of_the_services(event):
    told = Told()
    told.line(json.dumps(event).encode())
    told.line(b'{"type": "result", "result": "\xff\xfe')
    with pytest.raises((ProviderUnavailable, CallFailed)):
        told.completion(1)


# What an answer comes with.

def _answered(*events):
    told = Told(clock=NOW.timestamp)
    for event in (INIT, *events):
        told.line(json.dumps(event).encode())
    return told.completion(0)


def _windows(**windows):
    return {"type": "rate_limit_event", "rate_limit_info": {
        "status": "allowed", "unifiedWindows": windows}}


def _in(**time):
    return (NOW + timedelta(**time)).timestamp()


def test_the_tokens_read_are_those_that_were_cached_too():
    assert _answered({**ANSWER, "usage": {
        "input_tokens": 1, "cache_read_input_tokens": 20,
        "cache_creation_input_tokens": 300, "output_tokens": 4_000,
        "output_tokens_details": {"thinking_tokens": 3_000}}}).tokens == \
        Tokens(321, 4_000)


@pytest.mark.parametrize("usage", [
    None, {}, {"input_tokens": 1}, {"output_tokens": "4"},
    {"input_tokens": "1", "output_tokens": 4}])
def test_tokens_that_are_not_told_are_none(usage):
    answered = _answered({**ANSWER, "usage": usage})
    assert answered.tokens is None and answered.output == {"word": "yes"}


def test_the_usage_is_the_weeks_among_several_windows():
    week = {"utilization": 0.37, "resetsAt": _in(days=2)}
    assert _answered(_windows(
        five_hour={"utilization": 0.9, "resetsAt": _in(hours=1)},
        seven_day=week,
        seven_day_overage_included={"utilization": 0.1,
                                    "resetsAt": _in(days=3)}),
        ANSWER).usage == Usage(604_800, 0.37, NOW + timedelta(days=2))
    assert _answered(_windows(five_hour=week), ANSWER).usage is None
    # A later event with no week in it takes nothing away.
    assert _answered(_windows(seven_day=week), _windows(),
                     ANSWER).usage.used == 0.37


@pytest.mark.parametrize("used", [0, 0.99, 1, 1.01, 7])
def test_a_weeks_use_is_kept_as_it_is_told_beyond_the_whole_of_it_too(used):
    """Which is how an account that may go past its limit is told of, by the
    program's own text."""
    assert _answered(_windows(seven_day={
        "utilization": used, "resetsAt": _in(days=1)}), ANSWER).usage == \
        Usage(604_800, used, NOW + timedelta(days=1))


@pytest.mark.parametrize("used, ends, told", [
    (0, _in(seconds=1), True), (1, _in(days=7, minutes=5), True),
    (-0.1, _in(days=1), False), (float("inf"), _in(days=1), False),
    (float("nan"), _in(days=1), False), (10 ** 400, _in(days=1), False),
    (True, _in(days=1), False), ("0.5", _in(days=1), False),
    (0.5, _in(), False), (0.5, _in(days=7, minutes=6), False),
    (0.5, None, False), (0.5, True, False), (0.5, 10 ** 400, False)])
def test_a_reading_that_no_week_can_have_is_none(used, ends, told):
    usage = _answered(_windows(seven_day={
        "utilization": used, "resetsAt": ends}), ANSWER).usage
    assert (usage is not None) is told


# A program that cannot be started.

@pytest.mark.parametrize("wrong", ["absent", "on no path", "a folder",
                                   "not executable", "no program"])
def test_a_program_that_cannot_be_started_is_unavailable(made, tmp_path,
                                                         wrong):
    path = tmp_path / "wrong"
    if wrong == "a folder":
        path.mkdir()
    elif wrong != "absent":
        path.write_bytes(b"\x00\x01")
        path.chmod(0o755 if wrong == "no program" else 0o644)
    adapter = made({"PATH": str(tmp_path)}, name="claude"
                   if wrong == "on no path" else str(path))
    with pytest.raises(ProviderUnavailable, match="cannot be started") as \
            raised:
        _call(adapter)
    assert str(path) not in str(raised.value)
    assert _nothing_left(tmp_path)


def test_a_folder_that_cannot_be_made_is_unavailable(adapter, program,
                                                     tmp_path):
    (tmp_path / "calls").touch()
    with pytest.raises(ProviderUnavailable, match="folder to run in"):
        _call(adapter)
    assert program.starts() == 0


# The end of a call.

def _ended(adapter, program, held, count=1):
    """What a call raises whose time is up once the program is under way."""
    ended, _ = at_once([lambda: _call(adapter, deadline=3), lambda: (
        program.seen(count), held.is_up())])
    return ended


@pytest.mark.parametrize("then", ["waits", "floods", "pours"])
def test_the_deadline_holds_while_it_prints_and_while_it_is_silent(
        adapter, program, held, tmp_path, then):
    program.does(INIT, then=then)
    ended = _ended(adapter, program, held)
    assert type(ended) is DeadlinePassed and "deadline" in str(ended)
    assert held.asked == [3, child.GRACE]
    [seen] = program.seen()
    assert gone(seen["process"]) and _nothing_left(tmp_path)


def test_an_answer_that_was_printed_is_none_when_it_does_not_end(
        adapter, program, held):
    program.does(INIT, ANSWER, then="waits")
    assert type(_ended(adapter, program, held)) is DeadlinePassed


class _Asked(Time):
    """The deadline alone is up: whatever is waited for after it comes by
    itself or the test ends there."""

    def wait(self, event, seconds):
        if self.asked:
            self.asked.append(seconds)
            return event.wait(30)
        return super().wait(event, seconds)


def test_it_is_asked_to_end_before_it_is_killed(made, program, tmp_path):
    """One that ends when it is asked is waited for, for so many seconds."""
    held = _Asked()
    program.does(INIT, then="waits")
    assert type(_ended(made(wait=held.wait), program, held)) is DeadlinePassed
    assert held.asked == [3, 2.0]
    [seen] = program.seen()
    assert gone(seen["process"]) and _nothing_left(tmp_path)
    assert program.asked() == [seen["process"]]


def test_one_that_passes_over_the_request_is_killed(adapter, program, held,
                                                    tmp_path):
    """And had been asked first."""
    program.does(INIT, then="waits", deaf=True)
    assert type(_ended(adapter, program, held)) is DeadlinePassed
    [seen] = program.seen()
    assert gone(seen["process"]) and _nothing_left(tmp_path)
    assert program.asked() == [seen["process"]]


@pytest.mark.parametrize("child_is", ["waits", "deaf"])
def test_what_it_started_is_gone_with_it_at_a_deadline(
        adapter, program, held, tmp_path, child_is):
    program.does(INIT, then="waits", child=child_is)
    assert type(_ended(adapter, program, held)) is DeadlinePassed
    [seen] = program.seen()
    assert gone(seen["process"]) and gone(seen["child"])
    assert _nothing_left(tmp_path)


@pytest.mark.parametrize("child_is", ["waits", "deaf"])
def test_what_it_started_neither_outlives_an_answer_nor_holds_it_up(
        adapter, program, held, tmp_path, child_is):
    """The child holds the output open, and the answer is there as soon as
    the program has ended."""
    program.does(INIT, ANSWER, child=child_is)
    assert _call(adapter).output == {"word": "yes"}
    [seen] = program.seen()
    assert gone(seen["child"]) and _nothing_left(tmp_path)
    assert held.asked == [60]


def test_what_was_printed_is_read_before_the_call_is_over(program, tmp_path):
    """However slowly it is taken."""
    program.does(*["a line"] * 5)
    woken, read = threading.Event(), []
    started = child.Child([str(program.path)], tmp_path, {}, "", lambda line: (
        time.sleep(0.1), read.append(line)), woken)
    assert woken.wait(30)
    started.end(threading.Event.wait)
    assert read == [b"a line\n"] * 5 and started.code == 0


def test_one_that_leaves_its_prompt_unread_holds_nothing_up(
        adapter, program, tmp_path, monkeypatch):
    """And is no fault of the thread's that writes it."""
    faults = []
    monkeypatch.setattr(threading, "excepthook", faults.append)
    program.does(INIT, ANSWER, unread=True)
    assert _call(adapter, prompt="a" * 2_000_000).output == {"word": "yes"}
    assert _nothing_left(tmp_path)
    for thread in threading.enumerate():
        if thread.name == "palace-child":
            thread.join(30)
    assert faults == []


def test_a_stop_ends_what_passes_over_its_request_too(adapter, program, held,
                                                      tmp_path):
    program.does(INIT, then="waits", deaf=True, child="deaf")

    def stop():
        [seen] = program.seen()
        held.is_up()
        adapter.stop()
        return seen, _nothing_left(tmp_path)

    ended, (seen, clear) = at_once([lambda: _call(adapter), stop])
    assert type(ended) is CallFailed and clear
    assert gone(seen["process"]) and gone(seen["child"])


def test_nothing_else_of_this_machine_is_ended(adapter, program):
    """The group that is ended is the program's own, and the test's process
    is in another."""
    program.does(INIT, ANSWER, child="deaf")
    _call(adapter)
    assert alive(os.getpid())


def test_its_own_clock_ends_a_call_by_itself(made, program, tmp_path):
    """With nothing of a test's in the way of time."""
    program.does(INIT, then="waits")
    adapter = ClaudeCode(str(program.path), None, {}, tmp_path / "calls")
    with pytest.raises(DeadlinePassed, match="deadline"):
        _call(adapter, deadline=0.3)
    shutil.rmtree(tmp_path / "calls")
    program.does(INIT, ANSWER)
    assert _call(adapter).output == {"word": "yes"}
