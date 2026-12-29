"""Claude Code's names for tools, and its one rule for an MCP server's
name: the form's refusal of a name and the run's leaving a server out both
come from name_problem."""

import pytest

from theophilus.claude_code_tools import (
    NAMED_LIKE_A_CONNECTOR,
    NAMED_LIKE_A_MODULE,
    NAMED_LIKE_THE_TOOL_SERVER,
    NAMED_WITH_TWO_UNDERSCORES,
    NO_NAME,
    TOOL_SERVER,
    name_problem,
    tool_name_of,
    tool_prefix,
)
from theophilus.connections import NAME_PROBLEMS, TOLD, ConnectionRefused
from theophilus.connections import Connections
from theophilus.user_settings import UserSettings

REASONS = (NO_NAME, NAMED_LIKE_A_CONNECTOR, NAMED_LIKE_THE_TOOL_SERVER,
           NAMED_LIKE_A_MODULE, NAMED_WITH_TWO_UNDERSCORES)


def test_a_servers_tools_are_named_by_its_folded_name():
    assert tool_name_of("claude.ai Gmail") == "claude_ai_Gmail"
    assert tool_prefix("claude.ai Gmail") == "mcp__claude_ai_Gmail__"
    assert tool_prefix(TOOL_SERVER) == "mcp__theophilus__"


def test_connections_has_a_kind_for_every_reason():
    assert set(NAME_PROBLEMS) == set(REASONS)
    assert set(NAME_PROBLEMS.values()) <= set(TOLD)


@pytest.mark.parametrize("name", [
    "claude_ai_Gmail", "CLAUDE_AI", "claude ai Gmail", " claude_ai-mail ",
    "theophilus", "THEOPHILUS", "q__w", "a._b", "theophiluſ", "claude.aİx",
    "fares", "claude-ai", "theophilus2", "my claude.ai mirror", "_a_"])
def test_the_form_refuses_a_name_for_what_a_run_leaves_it_out_for(
        tmp_path, name):
    connections = Connections(UserSettings(tmp_path))
    reason = name_problem(name)
    try:
        connections.add_url(name, "https://x.example/mcp")
    except ConnectionRefused as refused:
        kind = refused.kind
    else:
        kind = None
    if reason is None:
        assert kind in (None, "name_form")
    else:
        assert kind == NAME_PROBLEMS[reason]


@pytest.mark.parametrize("name, reason", [
    # A character that case-folds onto the reserved words is caught by the
    # trimmed name, though its folded form is neither.
    ("theophiluſ", NAMED_LIKE_THE_TOOL_SERVER),
    ("claude.aİx", NAMED_LIKE_A_CONNECTOR),
])
def test_a_name_is_compared_trimmed_and_in_any_case_too(name, reason):
    assert name_problem(name) == reason


# The IDs of two modules, and each form in which a server of the user's could
# have the first one's name, or its tools' names.
MODULES = ("Lamp.Oil", "wick")
FORMS = ["Lamp.Oil", "lamp.oil", "LAMP.OIL", "  Lamp.Oil ", "Lamp_Oil",
         "lamp oil", "lamp/oil", "LAMP:OIL", "WICK", "wicK"]


@pytest.mark.parametrize("name", FORMS)
def test_a_modules_id_is_reserved_in_any_case_and_in_each_form_that_folds_to_it(
        name):
    assert name_problem(name, MODULES) == NAMED_LIKE_A_MODULE
    assert name_problem(name) is None


@pytest.mark.parametrize("name, reason", [
    ("lamp-oil", None), ("lampoil", None), ("wicks", None), ("", NO_NAME),
    ("theophilus", NAMED_LIKE_THE_TOOL_SERVER),
    ("claude.ai wick", NAMED_LIKE_A_CONNECTOR),
    ("wick__oil", NAMED_WITH_TWO_UNDERSCORES)])
def test_a_module_reserves_no_other_name_and_changes_no_other_reason(
        name, reason):
    assert name_problem(name, MODULES) == reason


@pytest.mark.parametrize("name", FORMS)
def test_the_form_refuses_a_modules_id_and_says_whose_it_is(tmp_path, name):
    connections = Connections(UserSettings(tmp_path), reserved=MODULES)
    with pytest.raises(ConnectionRefused) as refused:
        connections.add_url(name, "https://x.example/mcp")
    assert (refused.value.kind, refused.value.field) == ("name_module",
                                                         "name")
    assert name.strip() not in str(refused.value)
    assert connections.servers() == []
