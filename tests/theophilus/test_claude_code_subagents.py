"""The subagents of a message's run, as the Claude Code adapter reads them:
the agent may start them and waits for them, and none of them starts
another; the list of them is handed to on_subagents whole each time
anything of it changes, and whatever still works when the run ends is
stopped; and a run of more than one turn is told to start once, counted
whole, and said to be unfinished when it is.

The recordings are runs of Claude Code 2.1.357, scrubbed as
test_recordings.py checks, with thinking and the pieces of a tool's input
left out:

- message-subagent-one-level: one, asked to start one of its own, which had
  no tool to and did the work itself; the run of the adapter as it is.
- message-subagents: two started together, each waited for, the second
  starting one of its own, from before the adapter kept them from it.
- message-subagents-background: two in the background, as Claude Code
  starts them when it is not told to wait, so a run of three turns with
  three results. No run of the adapter's is of this form.
- message-subagents-stopped: one in the background, stopped by Claude Code
  at a limit set to five seconds, which then ends with exit code 0.
- message-subagent-cut: one waited for, cut off as the run was stopped at
  the adapter's limit, which prints no end of it.

Each is replayed through the fake runner of test_claude_code.py."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from fakes import FakeLog
from test_claude_code import (
    FakeRunner,
    changed,
    events,
    lines,
    provider,
    recorded,
)
from theophilus.adapters.outbound.claude_code import (
    OWN_WEB_FETCH,
    SUBAGENTS_ENV,
    TOOLS,
)
from theophilus.ports.provider import (
    DONE,
    FAILED,
    STOPPED,
    WORKING,
    CallFailed,
    Subagent,
    Submission,
    Unavailable,
)
from theophilus.recording import Recorder

RECORDED = ("message-subagent-one-level", "message-subagents",
            "message-subagents-background", "message-subagents-stopped",
            "message-subagent-cut")
MESSAGE = Submission("proof-session-9", "", "Start two subagents.")
AT = datetime(2026, 1, 1, tzinfo=timezone.utc)

ONE, TWO, NESTED = ("agent_recorded01", "agent_recorded02",
                    "agent_recorded03")
TITLES = {ONE: "Run sleep 4, answer one",
          TWO: "Spawn subagent that runs sleep 5, answer two",
          NESTED: "Run sleep and reply"}


class Ticking:
    """A clock that gives AT, then a second more at each reading."""

    def __init__(self):
        self.read = -1

    def __call__(self):
        self.read += 1
        return AT + timedelta(seconds=self.read)


class Heard:
    """What a run hands its callbacks."""

    def __init__(self):
        self.lists, self.sessions = [], []
        self.tools, self.servers, self.activities = [], [], []

    def subagents(self, session, subagents):
        self.sessions.append(session)
        self.lists.append(subagents)

    def facts(self, kind):
        return [dict(each.facts) for each in self.activities
                if each.kind == kind]


def run(recording, on_text=None, submission=MESSAGE, **settings):
    """Submits a message whose run replays recording. Returns the reply, or
    what the run raised, and what the callbacks heard."""
    heard = Heard()
    adapter = provider(FakeRunner(recording), **{
        "on_subagents": heard.subagents, "on_tools": heard.tools.append,
        "on_servers": heard.servers.append,
        "on_activity": heard.activities.append, "now": Ticking(),
        **settings})
    try:
        return adapter.submit(submission, on_text), heard
    except Exception as error:
        return error, heard


def told(*added):
    """message-subagents with its task events alone replaced by added."""
    recording = recorded("message-subagents")
    stream = [event for event in events(recording)
              if not str(event.get("subtype")).startswith("task_")]
    at = 1 + next(number for number, event in enumerate(stream)
                  if event.get("subtype") == "init")
    return {**recording, "stdout": lines(stream[:at] + list(added) +
                                         stream[at:])}


def task(subtype, ident="agent_x", **given):
    return {"type": "system", "subtype": subtype, "task_id": ident, **given}


def begun(ident="agent_x", **given):
    return task("task_started", ident, **{
        "task_type": "local_agent", "description": "Read the notes",
        **given})


def last(heard):
    return {each.id: each for each in heard.lists[-1]}


# ----------------------------------------- the agent may start them, and waits

def test_the_agent_may_start_subagents_and_is_told_to_wait_for_them():
    assert TOOLS[-1] == "Agent"
    assert SUBAGENTS_ENV == {"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
                             "CLAUDE_CODE_FORK_SUBAGENT": "0",
                             "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1"}
    assert OWN_WEB_FETCH == {"permissions": {"deny": ["Agent(web-fetch)"]}}


def test_the_recorded_run_was_given_what_the_adapter_gives():
    recording = recorded("message-subagent-one-level")
    runner = FakeRunner(recording)
    provider(runner, tool_server=None, permission_tool=None).submit(MESSAGE)
    [(args, _, _)] = runner.starts
    given, was = [json.loads(each[each.index("--settings") + 1])
                  for each in (args, recording["args"])]
    assert args[args.index("--tools") + 1] == recording["args"][
        recording["args"].index("--tools") + 1]
    # The recorded run's user had chosen the subagents' model.
    assert {**given, "env": None} == {**was, "env": None}
    assert given["env"].items() <= was["env"].items()


def test_a_subagent_asked_to_start_another_has_no_tool_to():
    recording = recorded("message-subagent-one-level")
    assert "start a subagent of its own" in recording["input"]
    assert [event["spawn_depth"] for event in events(recording)
            if event.get("subtype") == "task_started"] == [1]
    # Without the setting, one asked the same started it.
    assert [event["spawn_depth"] for event in events(recorded(
        "message-subagents")) if event.get("subtype") == "task_started"] == [
        1, 1, 2]
    reply, heard = run(recording)
    assert "it had no tool that starts a subagent" in reply.text
    [one] = heard.lists[-1]
    assert (one.state, one.step, one.parent) == (
        DONE, "Running Print kestrel", None)


def test_with_the_deny_rule_the_agent_has_its_own_webfetch():
    [rule] = OWN_WEB_FETCH["permissions"]["deny"]
    has = {name: "WebFetch" in event["tools"] for name in RECORDED
           for event in events(recorded(name))
           if event.get("subtype") == "init"}
    ruled = {name: rule in json.dumps(recorded(name)["args"])
             for name in RECORDED}
    assert has == ruled and set(has.values()) == {True, False}


def test_with_background_tasks_off_one_message_is_one_turn_and_one_reply():
    pieces = []
    reply, heard = run(recorded("message-subagents"), pieces.append)
    assert reply.text.startswith("Both subagents came back")
    assert "".join(pieces) == reply.text
    [ended] = heard.facts("run_ended")
    assert (ended["outcome"], ended["turns"], ended["subagents"],
            ended["unfinished"]) == ("ok", 3, 3, None)


# ---------------------------------------------- the list, whole, as it changes

def test_each_is_told_with_its_id_title_step_state_times_and_parent():
    _, heard = run(recorded("message-subagents"))
    assert last(heard) == {
        ONE: Subagent(ONE, TITLES[ONE], "Running Sleep for 4 seconds", DONE,
                      AT, AT + timedelta(seconds=3)),
        TWO: Subagent(TWO, TITLES[TWO], "Run sleep and reply", DONE,
                      AT + timedelta(seconds=1), AT + timedelta(seconds=5)),
        NESTED: Subagent(NESTED, TITLES[NESTED],
                         "Running Sleep for 5 seconds", DONE,
                         AT + timedelta(seconds=2), AT + timedelta(seconds=4),
                         parent=TWO)}
    assert set(heard.sessions) == {MESSAGE.session}


def test_the_whole_list_is_handed_over_at_each_change_and_at_no_other():
    _, heard = run(recorded("message-subagents"))
    assert [[(each.id, each.step is not None, each.state) for each in told]
            for told in heard.lists] == [
        [(ONE, False, WORKING)],
        [(ONE, False, WORKING), (TWO, False, WORKING)],
        [(ONE, True, WORKING), (TWO, False, WORKING)],
        [(ONE, True, WORKING), (TWO, True, WORKING)],
        [(ONE, True, WORKING), (TWO, True, WORKING),
         (NESTED, False, WORKING)],
        [(ONE, True, WORKING), (TWO, True, WORKING),
         (NESTED, True, WORKING)],
        [(ONE, True, DONE), (TWO, True, WORKING), (NESTED, True, WORKING)],
        [(ONE, True, DONE), (TWO, True, WORKING), (NESTED, True, DONE)],
        [(ONE, True, DONE), (TWO, True, DONE), (NESTED, True, DONE)]]
    # Nothing else of a subagent ever changes.
    for told in heard.lists:
        assert all(each.title == TITLES[each.id] for each in told)
        assert all((each.ended_at is None) is (each.state == WORKING)
                   for each in told)


def test_it_is_told_as_it_happens_before_the_reply():
    at = []
    run(recorded("message-subagents"), lambda piece: at.append("text"),
        on_subagents=lambda session, subagents: at.append("subagents"))
    assert at[:9] == ["subagents"] * 9 and set(at[9:]) == {"text"}


def test_a_shell_command_of_a_subagent_is_no_subagent():
    recording = recorded("message-subagents-background")
    shells = {event["task_id"] for event in events(recording)
              if event.get("subtype") == "task_started" and
              event["task_type"] == "local_bash"}
    assert len(shells) == 2
    _, heard = run(recording)
    assert [each.id for each in heard.lists[-1]] == [ONE, TWO]
    assert not shells & {each.id for told in heard.lists for each in told}


@pytest.mark.parametrize("given", [
    {"task_type": "local_bash"}, {"task_type": "local_workflow"},
    {"task_type": "remote_agent"}, {"task_type": None}, {"ambient": True}],
    ids=["a shell command", "a workflow", "a remote agent", "no type",
         "of claude code's own"])
def test_no_other_task_is_a_subagent(given):
    reply, heard = run(told(
        begun(**given), task("task_progress", description="Reading"),
        task("task_notification", status="completed")))
    assert reply.text and heard.lists == []


@pytest.mark.parametrize("event, state", [
    (task("task_notification", status="completed"), DONE),
    (task("task_notification", status="failed"), FAILED),
    (task("task_notification", status="stopped"), STOPPED),
    (task("task_updated", patch={"status": "completed"}), DONE),
    (task("task_updated", patch={"status": "failed"}), FAILED),
    (task("task_updated", patch={"status": "killed"}), STOPPED)])
def test_each_documented_end_is_an_end(event, state):
    _, heard = run(told(begun(), event))
    assert [(each.state, each.ended_at) for each in heard.lists[-1]] == [
        (state, AT + timedelta(seconds=1))]
    assert len(heard.lists) == 2


def test_the_first_end_told_stands_and_nothing_after_it_changes_it():
    _, heard = run(told(
        begun(), task("task_updated", patch={"status": "failed"}),
        task("task_notification", status="completed"),
        task("task_progress", description="Reading on")))
    assert len(heard.lists) == 2
    [ended] = heard.lists[-1]
    assert (ended.state, ended.step) == (FAILED, None)


def test_a_step_that_only_says_the_title_again_is_no_step():
    # As Claude Code 2.1.357 told a subagent's call of ToolSearch.
    _, heard = run(told(
        begun(), task("task_progress", description="Read the notes"),
        task("task_progress", description="Reading plan.md"),
        task("task_progress", description="Reading plan.md"),
        task("task_notification", status="completed")))
    assert [told[0].step for told in heard.lists] == [
        None, "Reading plan.md", "Reading plan.md"]


def test_one_that_works_again_is_the_same_subagent_working_anew():
    _, heard = run(told(
        begun(), task("task_notification", status="completed"), begun(),
        task("task_notification", status="completed")))
    assert [[(each.id, each.state) for each in told]
            for told in heard.lists] == [
        [("agent_x", WORKING)], [("agent_x", DONE)],
        [("agent_x", WORKING)], [("agent_x", DONE)]]


def test_a_parent_the_run_never_named_is_no_parent():
    _, heard = run(told(begun(parent_task_id="agent_unknown")))
    assert heard.lists[0][0].parent is None


MALFORMED = {
    "no id": {"type": "system", "subtype": "task_started",
              "task_type": "local_agent", "description": "x"},
    "an id a number": begun(7), "an id a list": begun(["x"]),
    "an id empty": begun(""),
    "progress of one never started": task("task_progress", description="x"),
    "an end of one never started": task("task_notification",
                                        status="stopped",
                                        reason="unfinished_at_resume"),
    "a patch of one never started": task("task_updated",
                                         patch={"status": "completed"}),
}


@pytest.mark.parametrize("event", MALFORMED.values(), ids=MALFORMED.keys())
def test_an_event_of_no_known_subagent_changes_nothing(event):
    reply, heard = run(told(event))
    assert reply.text.startswith("Both subagents came back")
    assert heard.lists == []


@pytest.mark.parametrize("event", [
    task("task_progress"), task("task_progress", description=""),
    task("task_progress", description=["x"]), task("task_updated"),
    task("task_updated", patch="completed"),
    task("task_updated", patch={"status": "running"}),
    task("task_updated", patch={"status": ["completed"]}),
    task("task_updated", patch={"is_backgrounded": True}),
    task("task_notification"), task("task_notification", status="paused"),
    task("task_notification", status={"x": 1}), task("task_other"),
    task(["task_updated"])])
def test_an_event_that_tells_nothing_known_changes_nothing(event):
    reply, heard = run(told(begun(), event))
    assert reply.text
    assert [[each.state for each in told] for told in heard.lists] == [
        [WORKING], [STOPPED]]


@pytest.mark.parametrize("description", [None, 7, ""])
def test_a_subagent_with_no_title_is_still_told(description):
    _, heard = run(told(begun(description=description)))
    assert heard.lists[0][0].title == ""


def test_what_on_subagents_raises_is_dropped_and_the_run_goes_on():
    def broken(session, subagents):
        raise RuntimeError("the holder failed")

    reply, _ = run(recorded("message-subagents"), on_subagents=broken)
    assert reply == run(recorded("message-subagents"))[0]
    assert reply == run(recorded("message-subagents"), on_subagents=None)[0]


def test_a_run_that_starts_none_hands_none():
    for name in ("message-resumed", "message-bash", "message-web"):
        assert run(recorded(name))[1].lists == [], name
    assert run(recorded("message-resumed"), submission=Submission(
        "proof-session-9", "", "Write.", tools=False))[1].lists == []


def test_each_run_starts_a_list_of_its_own():
    heard = Heard()
    adapter = provider(FakeRunner(recorded("message-subagents"),
                                  recorded("message-subagent-cut")),
                       on_subagents=heard.subagents)
    adapter.submit(MESSAGE)
    first = len(heard.lists)
    with pytest.raises(CallFailed):
        adapter.submit(MESSAGE)
    assert [each.title for each in heard.lists[first]] == [
        "Run sleep 41 in shell"]


# --------------------------------------------- whatever still works is stopped

def test_one_cut_off_with_its_run_is_stopped_since_no_event_ends_it():
    recording = recorded("message-subagent-cut")
    assert not [event for event in events(recording)
                if event.get("subtype") in ("task_updated",
                                            "task_notification")]
    error, heard = run(recording)
    assert isinstance(error, CallFailed) and error.exit_code == 143
    assert [[(each.state, each.step) for each in told]
            for told in heard.lists] == [
        [(WORKING, None)], [(WORKING, "Running Sleep for 41 seconds")],
        [(STOPPED, "Running Sleep for 41 seconds")]]
    assert heard.lists[-1][0].ended_at == AT + timedelta(seconds=1)
    [ended] = heard.facts("run_ended")
    assert (ended["outcome"], ended["subagents"], ended["unfinished"]) == \
        ("CallFailed", 1, True)


def test_those_at_work_are_stopped_together_when_the_reply_cannot_be_sent():
    def gone(piece):
        raise BrokenPipeError("the App has gone")

    error, heard = run(recorded("message-subagents-background"), gone)
    assert isinstance(error, BrokenPipeError)
    assert [each.state for each in heard.lists[-2]] == [WORKING, WORKING]
    assert [each.state for each in heard.lists[-1]] == [STOPPED, STOPPED]


def test_one_that_had_ended_keeps_its_end():
    _, heard = run(told(
        begun("agent_a"), begun("agent_b"),
        task("task_notification", "agent_a", status="failed")))
    assert [(each.id, each.state) for each in heard.lists[-1]] == [
        ("agent_a", FAILED), ("agent_b", STOPPED)]


# ------------------------------------------------------ a run of several turns

def test_a_run_of_three_turns_starts_once():
    recording = recorded("message-subagents-background")
    assert sum(event.get("subtype") == "init"
               for event in events(recording)) == 3
    _, heard = run(recording)
    assert (len(heard.tools), len(heard.servers),
            len(heard.facts("run_started"))) == (1, 1, 1)


def test_a_conversation_begun_anew_starts_once_too():
    heard = Heard()
    provider(FakeRunner(recorded("message-resume-not-found"),
                        recorded("message-subagents")),
             on_tools=heard.tools.append,
             on_activity=heard.activities.append).submit(MESSAGE)
    assert len(heard.tools) == 1
    [started] = heard.facts("run_started")
    assert started["resumed"] is False


def test_its_turns_and_time_are_counted_over_every_result():
    recording = recorded("message-subagents-background")
    results = [event for event in events(recording)
               if event["type"] == "result"]
    assert [result["num_turns"] for result in results] == [3, 1, 1]
    _, heard = run(recording)
    [ended] = heard.facts("run_ended")
    assert (ended["turns"], ended["duration_ms"]) == (5, 4900)
    assert (ended["subtype"], ended["denials"], ended["unfinished"]) == \
        ("success", 0, None)


@pytest.mark.parametrize("given, count", [
    ([["a"], ["b"], []], 2), ([["a"], ["a", "b"], ["a", "b"]], 2),
    ([[], [], []], 0), ([None, ["a"], None], 1), ([None, None, None], None)],
    ids=["each its own", "each those before it too", "none", "one alone",
         "no list"])
def test_a_denial_is_counted_once_however_many_results_list_it(given, count):
    denials = iter(given)

    def change(event):
        if event["type"] == "result":
            idents = next(denials)
            event["permission_denials"] = None if idents is None else [
                {"tool_name": "Bash", "tool_use_id": ident,
                 "tool_input": {}} for ident in idents]

    _, heard = run(changed("message-subagents-background", change))
    [ended] = heard.facts("run_ended")
    assert ended["denials"] == count


# ------------------------------------------------------- the tokens of a run

TOKENS = {"total_input_tokens": "inputTokens",
          "total_output_tokens": "outputTokens",
          "total_cache_read_tokens": "cacheReadInputTokens",
          "total_cache_write_tokens": "cacheCreationInputTokens"}


def tokens(ended):
    """The token counts a run's end tells."""
    return {name: count for name, count in ended.items()
            if name.endswith("_tokens") and count is not None}


def result_of(name):
    return [event for event in events(recorded(name))
            if event["type"] == "result"][-1]


def test_what_claude_code_counts_since_the_last_result_is_the_run_alone():
    """The runs of one session, each resuming it after the one before.
    modelUsage is the session's whole count by the documentation, and what
    one run adds to it is what that run gives as counted since the last
    result."""
    before = dict.fromkeys(TOKENS.values(), 0)
    for name in ("slash-unmatched", "resumed", "slash-as-text",
                 "line-feed-slash", "slash-path", "slash-punctuation"):
        result = result_of(f"message-{name}")
        [whole], [since] = (
            result[key].values() for key in (
                "modelUsage", "model_usage_since_last_result"))
        assert {key: whole[key] - before[key] for key in before} == {
            key: since[key] for key in before}, name
        before = {key: whole[key] for key in before}


@pytest.mark.parametrize("name, counted", [
    # One, waited for: its tokens and the agent's.
    ("message-subagent-one-level", (8, 880, 25897, 9509)),
    ("message-subagents", (16, 1022, 57184, 14557)),
    # Three results, of which the first counts all that came before it.
    ("message-subagents-background", (20, 664, 62210, 25718)),
    # None: the agent's alone, and not the session's earlier runs'.
    ("message-slash-punctuation", (4, 80, 24189, 69))])
def test_the_tokens_of_a_run_are_all_that_it_used(name, counted):
    _, heard = run(recorded(name))
    [ended] = heard.facts("run_ended")
    assert tokens(ended) == dict(zip(TOKENS, counted))


def test_the_tokens_of_every_result_and_every_model_are_added_up():
    given = iter([{"a": {"inputTokens": 1, "outputTokens": 20,
                         "cacheReadInputTokens": 300,
                         "cacheCreationInputTokens": 4000},
                   "b": {"inputTokens": 2, "outputTokens": True}},
                  {}, {"a": {"outputTokens": 5}, "c": None}])

    def change(event):
        if event["type"] == "result":
            event["model_usage_since_last_result"] = next(given)

    _, heard = run(changed("message-subagents-background", change))
    [ended] = heard.facts("run_ended")
    assert tokens(ended) == dict(zip(TOKENS, (3, 25, 300, 4000)))


COUNTED = {"a": {"inputTokens": 1, "outputTokens": 20}}


@pytest.mark.parametrize("given", [
    ["absent"] * 3, [None] * 3, [7] * 3, [{}] * 3,
    [{"a": {"tokensIn": 1, "tokensOut": 20}}, {}, {}],
    [{"a": {"outputTokens": "20"}, "b": None}, {}, {}],
    [COUNTED, "absent", COUNTED], ["absent", COUNTED, COUNTED],
    [COUNTED, {}, None]],
    ids=["no result has it", "null", "a number", "empty in each",
         "its counts named otherwise", "no count a number",
         "one result without it", "the first without it", "one null"])
def test_where_not_every_result_counts_so_the_agents_own_is_told_as_its_own(
        given):
    givens = iter(given)

    def change(event):
        if event["type"] == "result":
            event["model_usage_since_last_result"] = since = next(givens)
            if since == "absent":
                del event["model_usage_since_last_result"]

    _, heard = run(changed("message-subagents-background", change))
    [ended] = heard.facts("run_ended")
    assert tokens(ended) == {
        "input_tokens": 12, "output_tokens": 374 + 77 + 43,
        "cache_read_tokens": 11542 + 12683 + 13231,
        "cache_write_tokens": 12683 + 548 + 587}


def test_a_count_no_model_gives_is_no_zero():
    def change(event):
        if event["type"] == "result":
            event["model_usage_since_last_result"] = COUNTED

    _, heard = run(changed("message-subagent-one-level", change))
    [ended] = heard.facts("run_ended")
    assert tokens(ended) == {"total_input_tokens": 1,
                             "total_output_tokens": 20}


def test_a_run_that_used_nothing_reads_zero_by_the_agents_own_count():
    log = FakeLog()
    error, _ = run(recorded("message-slash-command"),
                   on_activity=Recorder(log).activity)
    assert isinstance(error, Unavailable)
    [ended] = log.named("provider", "run_ended")
    assert tokens(ended.fields) == dict.fromkeys(
        ("input_tokens", "output_tokens", "cache_read_tokens",
         "cache_write_tokens"), 0)


def test_the_log_names_the_total_as_the_total():
    log = FakeLog()
    run(recorded("message-subagents"), on_activity=Recorder(log).activity)
    [ended] = log.named("provider", "run_ended")
    assert tokens(ended.fields) == dict(zip(
        TOKENS, (16, 1022, 57184, 14557)))
    # A cut run gives no result, so no count of either kind.
    log = FakeLog()
    run(recorded("message-subagent-cut"), on_activity=Recorder(log).activity)
    [ended] = log.named("provider", "run_ended")
    assert tokens(ended.fields) == {}


# ---------------------------------------- a run that ends with work unfinished

def test_a_run_whose_work_claude_code_stopped_is_said_to_be_unfinished():
    recording = recorded("message-subagents-stopped")
    assert recording["code"] == 0
    reply, heard = run(recording)
    assert reply.text == "Started."
    assert [each.state for each in heard.lists[-1]] == [STOPPED]
    [ended] = heard.facts("run_ended")
    assert (ended["outcome"], ended["unfinished"]) == ("ok", True)


def test_so_is_one_whose_other_background_work_was_stopped():
    # The same line, of a shell command the agent itself left running.
    recording = {**recorded("message-resumed"), "stderr":
                 recorded("message-subagents-stopped")["stderr"]}
    _, heard = run(recording)
    [ended] = heard.facts("run_ended")
    assert (ended["subagents"], ended["unfinished"]) == (None, True)
    _, heard = run({**recording, "stderr": "Another line.\n"})
    assert heard.facts("run_ended")[0]["unfinished"] is None


def failing(event):
    """A subagent of a recorded run, told to have failed where it was done."""
    if event.get("subtype") == "task_updated":
        event["patch"]["status"] = "failed"
    if event.get("subtype") == "task_notification":
        event["status"] = "failed"


def test_a_run_whose_subagents_failed_tells_how_many():
    _, heard = run(changed("message-subagents", failing))
    assert [each.state for each in heard.lists[-1]] == [FAILED] * 3
    [ended] = heard.facts("run_ended")
    assert (ended["outcome"], ended["subagents"], ended["subagents_failed"],
            ended["unfinished"]) == ("ok", 3, 3, None)
    for name in ("message-subagents", "message-subagents-stopped",
                 "message-resumed"):
        [ended] = run(recorded(name))[1].facts("run_ended")
        assert ended["subagents_failed"] is None, name


# --------------------------------------------------------------------- the log

def test_a_run_that_ended_well_with_a_failed_subagent_is_a_warning():
    log = FakeLog()
    reply, _ = run(changed("message-subagent-one-level", failing),
                   on_activity=Recorder(log).activity)
    assert reply.text
    [ended] = log.named("provider", "run_ended")
    assert (ended.level, ended.outcome, ended.fields["subagents"],
            ended.fields["subagents_failed"]) == ("warning", "ok", 1, 1)
    assert "unfinished" not in ended.fields


@pytest.mark.parametrize("name, level, fields", [
    ("message-subagents", "info", {"subagents": 3, "turns": 3}),
    ("message-subagents-stopped", "warning",
     {"subagents": 1, "turns": 2, "unfinished": True}),
    ("message-subagent-cut", "error", {"subagents": 1, "unfinished": True}),
    ("message-resumed", "info", {"turns": 1})])
def test_the_log_says_how_many_there_were_and_whether_work_was_left(
        name, level, fields):
    log = FakeLog()
    run(recorded(name), on_activity=Recorder(log).activity)
    [ended] = log.named("provider", "run_ended")
    assert ended.level == level
    assert {key: ended.fields[key] for key in (
        "subagents", "subagents_failed", "turns", "unfinished")
        if key in ended.fields} == fields


def done(name):
    """What the log keeps of each call a recorded run made, in order."""
    log = FakeLog()
    run(recorded(name), on_activity=Recorder(log).activity)
    return [(entry.name, entry.level, dict(entry.fields))
            for entry in log.entries
            if entry.name in ("tool_called", "tool_returned")]


def test_what_a_subagent_does_is_logged_as_the_agents_own_is_with_its_id():
    agent = {"tool": "Agent", "call": "toolu_recorded01"}
    shell = {"tool": "Bash", "call": "toolu_recorded02", "subagent": ONE}
    ended = {"result": "ok", "decision": "config"}
    assert done("message-subagent-one-level") == [
        ("tool_called", "info", agent),
        ("tool_called", "info", {**shell, "command": "echo kestrel"}),
        ("tool_returned", "debug", {**shell, **ended}),
        ("tool_returned", "debug", {**agent, **ended})]


def test_each_of_several_at_work_is_told_from_the_others():
    called = [(fields["tool"], fields.get("command"), fields.get("subagent"))
              for name, _, fields in done("message-subagents")
              if name == "tool_called"]
    assert called == [("Agent", None, None), ("Agent", None, None),
                      ("Bash", "sleep 4", ONE), ("Agent", None, TWO)]


def test_the_command_a_run_that_was_cut_killed_is_logged_as_failed():
    assert [(name, fields["tool"], fields.get("subagent"),
             fields.get("result"))
            for name, _, fields in done("message-subagent-cut")] == [
        ("tool_called", "Agent", None, None),
        ("tool_called", "Bash", ONE, None),
        ("tool_returned", "Bash", ONE, "error")]


@pytest.mark.parametrize("ident", ["absent", None, "", 7])
def test_one_claude_code_gives_no_id_of_goes_by_the_call_that_began_it(ident):
    def older(event):
        if "agent_id" in event:
            event["agent_id"] = ident
        if ident == "absent":
            event.pop("agent_id", None)

    log = FakeLog()
    run(changed("message-subagent-one-level", older),
        on_activity=Recorder(log).activity)
    assert [entry.fields.get("subagent")
            for entry in log.named("agent", "tool_called")] == [
        None, "toolu_recorded01"]


@pytest.mark.parametrize("ident, parent", [
    (None, 7), ("", ["toolu_recorded01"]), (7, {"id": "toolu_recorded01"}),
    ("a" * 81, "toolu_recorded01"), ("the reader", "toolu_recorded01"),
    (None, "t" * 81)],
    ids=["neither text", "a list", "an object", "too long", "not a word",
         "the call's too long"])
def test_one_whose_id_cannot_be_kept_is_logged_as_unknown_never_as_the_agent(
        ident, parent):
    def odd(event):
        if event.get("parent_tool_use_id"):
            event["agent_id"], event["parent_tool_use_id"] = ident, parent

    log = FakeLog()
    reply, _ = run(changed("message-subagent-one-level", odd),
                   on_activity=Recorder(log).activity)
    assert reply.text and log.refused == []
    assert [(entry.name, entry.fields["tool"], entry.fields.get("subagent"))
            for entry in log.entries
            if entry.name in ("tool_called", "tool_returned")] == [
        ("tool_called", "Agent", None), ("tool_called", "Bash", "unknown"),
        ("tool_returned", "Bash", "unknown"),
        ("tool_returned", "Agent", None)]


def test_a_failed_call_of_a_subagents_is_a_warning_as_the_agents_own_is():
    def failed(event):
        if event["type"] == "user" and event.get("parent_tool_use_id"):
            for block in event["message"]["content"]:
                if block["type"] == "tool_result":
                    block["is_error"] = True

    log = FakeLog()
    run(changed("message-subagent-one-level", failed),
        on_activity=Recorder(log).activity)
    assert [(entry.level, entry.fields["result"], entry.fields.get("subagent"))
            for entry in log.named("agent", "tool_returned")] == [
        ("warning", "error", ONE), ("debug", "ok", None)]


@pytest.mark.parametrize("name", RECORDED)
def test_no_title_step_prompt_or_answer_of_a_subagents_is_logged(name):
    log = FakeLog()
    run(recorded(name), on_activity=Recorder(log).activity)
    kept = json.dumps([dict(entry.fields) for entry in log.entries])
    words = {event[key] for event in events(recorded(name))
             if str(event.get("subtype")).startswith("task_")
             for key in ("description", "prompt", "summary") if key in event}
    assert len(words) >= 3
    for each in words:
        assert json.dumps(each)[1:-1] not in kept, each
    assert not {"description", "prompt", "subagent_type"} & {
        field for entry in log.entries for field in entry.fields}


def test_a_subagents_words_are_no_part_of_the_reply():
    pieces = []

    def speaking(event):
        if event["type"] == "assistant" and event.get("parent_tool_use_id"):
            event["message"]["content"].append(
                {"type": "text", "text": "I print it now."})

    reply, _ = run(changed("message-subagent-one-level", speaking),
                   pieces.append)
    assert reply == run(recorded("message-subagent-one-level"))[0]
    assert "".join(pieces) == reply.text
