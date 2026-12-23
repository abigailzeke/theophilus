"""The models as the composition root wires them, on the whole path: the
composition root on a temporary directory, a real memory, and the provider's
adapter replaying recordings of Claude Code through the fake runner of
test_claude_code.py. A role's choice, set over HTTP, reaches the next run of
that role with no restart; a user who never chooses gets the arguments of
before; a Settings file written before there were models to choose still reads,
and is not written again; and the read says what each role last ran on, as its
run's first event named it."""

import json

from first_words_support import WordsRefused
from log_support import eventually
from test_claude_code import FakeRunner, recorded, value
from test_composition import placed, request, started  # noqa: F401
from test_log_whole_path import named
from theophilus.adapters.outbound.claude_code import (
    CHOICES,
    CONNECTORS_ENV,
    RUNTIME_DEFAULT,
    SUBAGENT_MODEL,
    SUBAGENT_MODEL_FORCE,
)
from theophilus.user_settings import FILE_NAME

FIRST = "Remember the made-up word quillmoss. Reply in one sentence."
SECOND = "What was the made-up word? Answer in one short sentence."
PROMPT = "Give the colour of a ripe lemon, in one word."
SCHEMA = {"type": "object", "properties": {"colour": {"type": "string"}},
          "required": ["colour"]}

# The model the recordings' system/init event names.
RECORDED_MODEL = "claude-haiku-5-5"

CHOICES_SHOWN = [{"name": choice.name, "label": choice.label}
                 for choice in CHOICES]


def runs(*names):
    return WordsRefused(FakeRunner(*(recorded(name) for name in names)))


def model_of(args):
    return value(args, "--model") if "--model" in args else None


def settings_of(args):
    return json.loads(value(args, "--settings"))


def confirmed(theophilus):
    status, _ = request(theophilus, "PUT", "/api/names",
                        {"agent": "Lark", "user": "Ana Lima"})
    assert status == 200


def sent(theophilus, text, ident):
    status, stream = request(theophilus, "POST", "/api/messages",
                             {"id": ident, "text": text})
    assert status == 200
    return stream[-1]


def models(theophilus):
    status, data = request(theophilus, "GET", "/api/models")
    assert status == 200
    return data


def test_a_user_who_never_chooses_runs_on_the_default(tmp_path, started):
    runner = runs("message-resumed")
    memory_runner = FakeRunner(recorded("background"))
    theophilus = started(placed(tmp_path), runner=runner,
                         memory_runner=memory_runner)
    assert models(theophilus) == {"models": [
        {"role": role, "choices": CHOICES_SHOWN, "chosen": None,
         "default": None, "last_used": None}
        for role in ("conversation", "memory", "subagents")]}
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    [(args, _, _)] = runner.starts
    [(memory_args, _, _)] = memory_runner.starts
    for each in (args, memory_args):
        assert model_of(each) == RUNTIME_DEFAULT
        # A message's env holds the wait for the connectors alone (slice
        # 24), and a memory prompt has none.
        assert settings_of(each).get("env", CONNECTORS_ENV) == \
            CONNECTORS_ENV
        assert SUBAGENT_MODEL not in " ".join(each)
    assert not (tmp_path / "settings" / FILE_NAME).exists() or \
        "models" not in json.loads(
            (tmp_path / "settings" / FILE_NAME).read_text("utf-8"))


def test_a_settings_file_written_before_still_reads_and_is_not_rewritten(
        tmp_path, started):
    config = placed(tmp_path)
    config.settings_dir.mkdir(parents=True, mode=0o700)
    path = config.settings_dir / FILE_NAME
    path.write_text(json.dumps({
        "version": 1, "names": {"agent": "Lark", "user": "Ana Lima"},
        "mcp_servers": [], "grants": []}, indent=2) + "\n", "utf-8")
    path.chmod(0o600)
    before = path.read_bytes()
    runner = runs("message-resumed")
    theophilus = started(config, runner=runner)
    assert [role["chosen"] for role in models(theophilus)["models"]] == \
        [None, None, None]
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert model_of(runner.starts[0][0]) == RUNTIME_DEFAULT
    assert path.read_bytes() == before


def test_a_roles_choice_reaches_its_next_run_with_no_restart(tmp_path,
                                                             started):
    runner = runs("message-resumed", "message-resumed", "message-resumed")
    memory_runner = FakeRunner(recorded("background"), recorded("background"))
    theophilus = started(placed(tmp_path), runner=runner,
                         memory_runner=memory_runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    status, data = request(theophilus, "PUT", "/api/models",
                           {"role": "conversation", "model": "opus"})
    assert status == 200
    assert data["models"][0]["chosen"] == "opus"
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "subagents", "model": "haiku"})[0] == 200
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "memory", "model": "sonnet"})[0] == 200
    assert sent(theophilus, SECOND, "m-2")[0] == "reply"
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "conversation", "model": None})[0] == 200
    assert sent(theophilus, SECOND, "m-3")[0] == "reply"
    first, second, third = (args for args, _, _ in runner.starts)
    assert model_of(first) == RUNTIME_DEFAULT
    assert settings_of(first)["env"] == CONNECTORS_ENV
    assert model_of(second) == "opus"
    assert settings_of(second)["env"] == {**CONNECTORS_ENV,
                                          SUBAGENT_MODEL: "haiku",
                                          SUBAGENT_MODEL_FORCE: "1"}
    assert model_of(third) == RUNTIME_DEFAULT
    [(memory_args, _, _)] = memory_runner.starts
    assert model_of(memory_args) == "sonnet"
    saved = json.loads((tmp_path / "settings" / FILE_NAME).read_text())
    assert saved["models"] == {"memory": "sonnet", "subagents": "haiku"}


def test_the_read_says_what_each_role_last_ran_on(tmp_path, started):
    theophilus = started(placed(tmp_path), runner=runs("message-resumed"),
                         memory_runner=FakeRunner(recorded("background")))
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    used = [role["last_used"] for role in models(theophilus)["models"]]
    assert used == [RECORDED_MODEL, None, None]
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    used = [role["last_used"] for role in models(theophilus)["models"]]
    assert used == [RECORDED_MODEL, RECORDED_MODEL, None]


def test_the_deployments_model_stands_for_a_role_left_at_default(
        tmp_path, started):
    runner = runs("message-resumed", "message-resumed")
    memory_runner = FakeRunner(recorded("background"))
    theophilus = started(placed(tmp_path, THEOPHILUS_MODEL="haiku"),
                         runner=runner, memory_runner=memory_runner)
    confirmed(theophilus)
    assert sent(theophilus, FIRST, "m-1")[0] == "reply"
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "conversation", "model": "opus"})[0] == 200
    assert sent(theophilus, SECOND, "m-2")[0] == "reply"
    theophilus.memory_provider.background(PROMPT, SCHEMA)
    first, second = (args for args, _, _ in runner.starts)
    assert (model_of(first), model_of(second)) == ("haiku", "opus")
    assert settings_of(first)["env"] == CONNECTORS_ENV and \
        settings_of(second)["env"] == CONNECTORS_ENV
    assert model_of(memory_runner.starts[0][0]) == "haiku"
    assert [(role["role"], role["default"])
            for role in models(theophilus)["models"]] == [
        ("conversation", "haiku"), ("memory", "haiku"), ("subagents", None)]


def test_a_choice_set_is_logged_as_the_other_settings_are(tmp_path,
                                                          started):
    theophilus = started(placed(tmp_path), runner=runs())
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "subagents", "model": "haiku"})[0] == 200
    assert request(theophilus, "PUT", "/api/models",
                   {"role": "subagents", "model": None})[0] == 200
    def set_twice():
        found = [entry for entry in named(theophilus, "user_settings",
                                          "user_settings.set_model")
                 if entry.fields.get("caller") == "api_server"]
        return found if len(found) >= 2 else None
    # Each request is answered before its entry is written, so the wait is
    # for both entries, and a wait that ran out fails on what was found.
    entries = eventually(set_twice) or named(
        theophilus, "user_settings", "user_settings.set_model")
    assert [(entry.level, entry.fields.get("field"),
             entry.fields.get("model")) for entry in entries] == [
        ("info", "subagents", "haiku"), ("info", "subagents", None)]
    choices = eventually(lambda: [
        entry for entry in named(theophilus, "api_server", "provider.models")
    ] or None)
    assert choices and all(entry.level == "debug" for entry in choices)
