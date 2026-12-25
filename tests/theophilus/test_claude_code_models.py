"""The models in the Provider port's adapter for Claude Code: the choices it
offers, the model each role's run is given, read as the run starts, the
subagents' model, a model refused, and the model each role ran on, as its
run's own first event named it. Runs replay the recordings of Claude Code
2.1.341 through a fake runner, as test_claude_code.py's do; what a run is
given is read from its arguments."""

import json
from pathlib import Path

import pytest

from theophilus.adapters.outbound.claude_code import (
    CHOICES,
    CONNECTORS_ENV,
    RUNTIME_DEFAULT,
    SUBAGENT_MODEL,
    SUBAGENT_MODEL_FORCE,
    SUBAGENTS_ENV,
    ClaudeCodeProvider,
)
from theophilus.ports.provider import (
    CONVERSATION,
    MEMORY,
    ROLES,
    SUBAGENTS,
    ModelChoice,
    ModelUnavailable,
    Provider,
    Submission,
    Unavailable,
)

RECORDINGS = Path(__file__).resolve().parent / "recordings"

# A message's env block with the connectors on and no subagents' model.
MESSAGE_ENV = {**SUBAGENTS_ENV, **CONNECTORS_ENV}

# The model every recording's system/init event names.
RECORDED_MODEL = "claude-haiku-5-5"

MESSAGE = Submission("models-session", "The context.", "Hello there.")
WORDS = Submission("models-session", "The context.", "Write your first words.",
                   tools=False)
PROMPT = "Give the colour of a ripe lemon, in one word."
SCHEMA = {"type": "object", "properties": {"colour": {"type": "string"}},
          "required": ["colour"]}


def recorded(name):
    return json.loads((RECORDINGS / f"{name}.json").read_text("utf-8"))


def changed(name, change):
    recording = recorded(name)
    stream = [json.loads(line) for line in recording["stdout"]]
    for event in stream:
        change(event)
    return {**recording, "stdout": [json.dumps(event) for event in stream]}


def with_events(name, *added):
    """The recording name, with the events added before its result."""
    recording = recorded(name)
    stream = [json.loads(line) for line in recording["stdout"]]
    at = next(number for number, event in enumerate(stream)
              if event.get("type") == "result")
    stream[at:at] = list(added)
    return {**recording, "stdout": [json.dumps(event) for event in stream]}


def refused_model(name="message-resumed"):
    """The recording name, with its assistant messages refused for their
    model, as the API refuses a model that does not exist or that the
    account cannot use."""
    def change(event):
        if event["type"] == "assistant":
            event["error"] = "model_not_found"
        if event["type"] == "result":
            event["is_error"] = True
    return changed(name, change)


class Run:
    def __init__(self, recording):
        self.recording = recording

    def output(self):
        yield from self.recording["stdout"]

    def wait(self):
        return self.recording["code"]

    def errors(self):
        return self.recording["stderr"] or ""

    def stop(self, gently=False):
        pass


class Runner:
    """Replays recordings, one for each start, and keeps each start's
    arguments. on_start, when given, is called as each run starts."""

    def __init__(self, *recordings, on_start=None):
        self.recordings = list(recordings)
        self.on_start = on_start
        self.starts = []

    def start(self, args, input, cwd):
        self.starts.append(list(args))
        if self.on_start is not None:
            self.on_start()
        return Run(self.recordings[len(self.starts) - 1])


def model_of(args):
    """The model a run was given by --model, or None."""
    return args[args.index("--model") + 1] if "--model" in args else None


def settings_of(args):
    return json.loads(args[args.index("--settings") + 1])


def each_run(*recordings, **given):
    runner = Runner(*recordings)
    return runner, ClaudeCodeProvider(runner, **given)


# The choices.


def test_the_choices_are_default_and_claude_codes_own_aliases():
    provider = ClaudeCodeProvider(Runner())
    assert isinstance(provider, Provider)
    assert provider.models() == CHOICES
    assert CHOICES[0] == ModelChoice(None, "Default")
    assert [choice.name for choice in CHOICES[1:]] == \
        ["fable", "sonnet", "opus", "haiku"]
    assert all(choice.label for choice in CHOICES)


def test_the_choices_start_nothing():
    runner = Runner()
    ClaudeCodeProvider(runner).models()
    assert runner.starts == []


def test_the_roles_are_three():
    assert ROLES == ("conversation", "memory", "subagents")


# A user who never chose.


def three_runs(**given):
    """The arguments of a message's run, its first words' and a memory
    prompt's, from an adapter given given."""
    runner, provider = each_run(recorded("message-resumed"),
                                recorded("message-resumed"),
                                recorded("background"), **given)
    provider.submit(MESSAGE)
    provider.submit(WORDS)
    provider.background(PROMPT, SCHEMA)
    return runner.starts


def test_no_choice_and_no_deployment_model_passes_the_default_alias():
    """The choice "Default" means the provider's default in every run of
    the conversation and of the memory, by --model default, where no
    --model was passed before; nothing else changes."""
    named = three_runs(model="haiku")
    for given in ({}, {"chosen_models": dict},
                  {"chosen_models": lambda: {CONVERSATION: None}}):
        runs = three_runs(**given)
        for args, other in zip(runs, named):
            at = args.index("--model")
            assert args[at - 1] == "--disable-slash-commands"
            assert args[at + 1] == RUNTIME_DEFAULT == "default"
            assert args[:at + 1] + args[at + 2:] == \
                other[:at + 1] + other[at + 2:]
            # The env block holds how subagents are used and the wait for
            # the connectors, in a message's run, and no subagents' model.
            assert settings_of(args).get("env", MESSAGE_ENV) == MESSAGE_ENV


def test_no_choice_with_a_deployment_model_passes_what_was_passed_before():
    assert three_runs(model="haiku", chosen_models=dict) == \
        three_runs(model="haiku")
    assert all(model_of(args) == "haiku"
               for args in three_runs(model="haiku", chosen_models=dict))


def test_a_new_and_a_resumed_conversation_alike_are_given_the_default():
    """With no --model, a resumed conversation keeps the model it was
    saved on (model-config); so each start of a
    run left at "Default", the --resume and the --session-id after it,
    names the default."""
    runner, provider = each_run(recorded("message-resume-not-found"),
                                recorded("message-with-tool"),
                                recorded("message-resumed"),
                                chosen_models=dict)
    provider.submit(MESSAGE)
    provider.submit(MESSAGE)
    assert ["--resume" in args for args in runner.starts] == \
        [True, False, True]
    assert [model_of(args) for args in runner.starts] == \
        [RUNTIME_DEFAULT] * 3


# The model each role's run is given.


def test_a_message_and_the_first_words_run_on_the_conversations_choice():
    runner, provider = each_run(
        recorded("message-resumed"), recorded("message-resumed"),
        model="haiku",
        chosen_models=lambda: {CONVERSATION: "opus", MEMORY: "sonnet"})
    provider.submit(MESSAGE)
    provider.submit(WORDS)
    assert [model_of(args) for args in runner.starts] == ["opus", "opus"]


def test_a_memory_prompt_runs_on_the_memorys_choice():
    runner, provider = each_run(
        recorded("background"), model="haiku",
        chosen_models=lambda: {CONVERSATION: "opus", MEMORY: "sonnet"})
    provider.background(PROMPT, SCHEMA)
    [args] = runner.starts
    assert model_of(args) == "sonnet"


@pytest.mark.parametrize("chosen", [{}, {CONVERSATION: None},
                                    {MEMORY: "sonnet"}])
def test_a_role_left_at_default_runs_on_the_deployments_model(chosen):
    runner, provider = each_run(recorded("message-resumed"), model="haiku",
                                chosen_models=lambda: chosen)
    provider.submit(MESSAGE)
    [args] = runner.starts
    assert model_of(args) == "haiku"


def test_a_role_left_at_default_with_no_deployment_model_passes_default():
    runner, provider = each_run(recorded("message-resumed"),
                                recorded("background"),
                                chosen_models=lambda: {SUBAGENTS: "haiku"})
    provider.submit(MESSAGE)
    provider.background(PROMPT, SCHEMA)
    assert [model_of(args) for args in runner.starts] == \
        [RUNTIME_DEFAULT, RUNTIME_DEFAULT]


# The subagents' model.


def test_a_messages_run_gives_the_subagents_their_choice():
    runner, provider = each_run(
        recorded("message-resumed"),
        chosen_models=lambda: {SUBAGENTS: "haiku", CONVERSATION: "opus"})
    provider.submit(MESSAGE)
    [args] = runner.starts
    settings = settings_of(args)
    assert settings["env"] == {**MESSAGE_ENV, SUBAGENT_MODEL: "haiku",
                               SUBAGENT_MODEL_FORCE: "1"}
    # The run's other settings are as they were.
    assert settings["autoMemoryEnabled"] is False
    assert settings["disableAllHooks"] is True


def test_no_subagent_choice_gives_the_subagents_nothing():
    runner, provider = each_run(recorded("message-resumed"), model="haiku",
                                chosen_models=lambda: {CONVERSATION: "opus"})
    provider.submit(MESSAGE)
    [args] = runner.starts
    assert settings_of(args)["env"] == MESSAGE_ENV
    assert SUBAGENT_MODEL not in json.dumps(args)


def test_runs_that_start_no_subagent_are_given_no_subagents_model():
    runner, provider = each_run(recorded("message-resumed"),
                                recorded("background"),
                                chosen_models=lambda: {SUBAGENTS: "haiku"})
    provider.submit(WORDS)
    provider.background(PROMPT, SCHEMA)
    assert all("env" not in settings_of(args) for args in runner.starts)


# Read as each run starts.


def test_the_choice_is_read_as_each_run_starts():
    chosen = iter([{CONVERSATION: "opus"}, {CONVERSATION: "sonnet"},
                   {MEMORY: "haiku"}, {}])
    runner, provider = each_run(recorded("message-resumed"),
                                recorded("message-resumed"),
                                recorded("background"),
                                recorded("background"),
                                chosen_models=lambda: next(chosen))
    provider.submit(MESSAGE)
    provider.submit(MESSAGE)
    provider.background(PROMPT, SCHEMA)
    provider.background(PROMPT, SCHEMA)
    assert [model_of(args) for args in runner.starts] == \
        ["opus", "sonnet", "haiku", RUNTIME_DEFAULT]


def test_a_change_during_a_run_does_not_change_it():
    choice = {CONVERSATION: "opus"}
    reads = []

    def chosen():
        reads.append(dict(choice))
        return dict(choice)

    def change():
        choice[CONVERSATION] = "sonnet"

    # The conversation is not found and is begun anew: two starts of one
    # run, both on the model the run read as it started.
    runner = Runner(recorded("message-resume-not-found"),
                    recorded("message-with-tool"), on_start=change)
    ClaudeCodeProvider(runner, chosen_models=chosen).submit(MESSAGE)
    assert len(reads) == 1
    assert [model_of(args) for args in runner.starts] == ["opus", "opus"]
    assert "--session-id" in runner.starts[1]


def test_a_reading_that_raises_starts_nothing():
    def unreadable():
        raise OSError("the settings cannot be read")

    runner, provider = each_run(recorded("message-resumed"),
                                chosen_models=unreadable)
    with pytest.raises(OSError):
        provider.submit(MESSAGE)
    with pytest.raises(Unavailable):
        provider.background(PROMPT, SCHEMA)
    assert runner.starts == []


def test_a_memory_prompts_reading_that_raises_is_a_call_never_made():
    """A choice that cannot be read is Unavailable in
    the memory's runs, so that its task is let go and not failed."""
    cause = OSError("the settings cannot be read")

    def unreadable():
        raise cause

    _, provider = each_run(chosen_models=unreadable)
    with pytest.raises(Unavailable) as raised:
        provider.background(PROMPT, SCHEMA)
    assert type(raised.value) is Unavailable
    assert raised.value.reason == "settings_unreadable"
    assert raised.value.__cause__ is cause
    assert "cannot be read" not in str(raised.value)


# A model refused.


def test_a_model_refused_fails_the_run_with_a_sentence_that_names_it():
    runner, provider = each_run(refused_model(),
                                chosen_models=lambda: {CONVERSATION: "opus"})
    with pytest.raises(ModelUnavailable) as raised:
        provider.submit(MESSAGE)
    assert isinstance(raised.value, Unavailable)
    assert str(raised.value) == "The model opus is not available."
    assert raised.value.model == "opus"
    assert raised.value.reason == "model_unavailable"


def test_a_memory_prompts_model_refused_is_named_too():
    runner, provider = each_run(refused_model("background-signed-out"),
                                chosen_models=lambda: {MEMORY: "sonnet"})
    with pytest.raises(ModelUnavailable, match="^The model sonnet is not "
                                               "available.$"):
        provider.background(PROMPT, SCHEMA)


def test_a_default_model_refused_is_named_as_the_run_named_it():
    runner, provider = each_run(refused_model())
    with pytest.raises(ModelUnavailable) as raised:
        provider.submit(MESSAGE)
    assert raised.value.model == RECORDED_MODEL


# The model each role ran on.


def told(*recordings, **given):
    ran = []
    runner, provider = each_run(*recordings,
                                on_model=lambda role, model:
                                ran.append((role, model)), **given)
    return ran, provider


def test_each_role_is_told_the_model_its_run_named_first():
    ran, provider = told(recorded("message-resumed"),
                         recorded("message-resumed"),
                         recorded("background"))
    assert ran == []
    provider.submit(MESSAGE)
    provider.submit(WORDS)
    provider.background(PROMPT, SCHEMA)
    assert ran == [(CONVERSATION, RECORDED_MODEL),
                   (CONVERSATION, RECORDED_MODEL),
                   (MEMORY, RECORDED_MODEL)]


def test_the_model_told_is_the_runs_own_and_not_the_name_it_was_given():
    def renamed(event):
        if event.get("type") == "system" and event.get("subtype") == "init":
            event["model"] = "claude-opus-5-5"

    ran, provider = told(changed("message-resumed", renamed),
                         chosen_models=lambda: {CONVERSATION: "opus"})
    provider.submit(MESSAGE)
    assert ran == [(CONVERSATION, "claude-opus-5-5")]


def test_a_run_that_failed_otherwise_still_ran_on_its_model():
    def failed(event):
        if event["type"] == "assistant":
            event["error"] = "server_error"
    ran, provider = told(changed("background-signed-out", failed))
    with pytest.raises(Exception):
        provider.background(PROMPT, SCHEMA)
    assert ran == [(MEMORY, RECORDED_MODEL)]


def test_a_model_refused_is_not_told_as_run_on():
    ran, provider = told(refused_model(), refused_model("background"))
    with pytest.raises(ModelUnavailable):
        provider.submit(MESSAGE)
    with pytest.raises(ModelUnavailable):
        provider.background(PROMPT, SCHEMA)
    assert ran == []


def subagent_message(parent, model):
    return {"type": "assistant", "parent_tool_use_id": parent,
            "session_id": "x", "message": {
                "model": model, "id": "m", "type": "message",
                "role": "assistant", "content": [
                    {"type": "tool_use", "id": f"{parent}-call",
                     "name": "WebFetch", "input": {}}]}}


def test_the_subagents_are_told_the_model_their_last_subagent_named():
    ran, provider = told(with_events(
        "message-resumed",
        {"type": "user", "parent_tool_use_id": "toolu_first",
         "message": {"role": "user", "content": "The subagent's prompt."}},
        subagent_message("toolu_first", "claude-haiku-5-5"),
        subagent_message("toolu_first", "claude-sonnet-5-5"),
        subagent_message("toolu_second", "<synthetic>"),
        subagent_message("toolu_second", "claude-opus-5-5")))
    provider.submit(MESSAGE)
    assert ran == [(CONVERSATION, RECORDED_MODEL),
                   (SUBAGENTS, "claude-opus-5-5")]


def test_a_run_with_no_subagent_tells_the_subagents_nothing():
    ran, provider = told(recorded("message-resumed"))
    provider.submit(MESSAGE)
    assert [role for role, _ in ran] == [CONVERSATION]


def test_what_the_teller_raises_is_dropped():
    def raising(role, model):
        raise RuntimeError("a teller that fails")

    runner, provider = each_run(recorded("message-resumed"),
                                recorded("background"), on_model=raising)
    assert provider.submit(MESSAGE).text
    assert provider.background(PROMPT, SCHEMA).text
