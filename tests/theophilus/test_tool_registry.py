"""The tool registry (theophilus.tool_registry), over sources made here: it
joins what they tell by a tool's ID, each member from the first source
that knows it, in the order the sources first name each tool, and does
nothing else."""

import pytest

from theophilus.tool_registry import (
    ACCOUNT,
    CONNECTED,
    CONNECTION,
    FAILED,
    KINDS,
    NOT_SEEN,
    OWN,
    Entry,
    Tool,
    ToolRegistry,
    kind_and_name,
    tool_id,
)

SEARCH = Tool("search", "mcp__fares__search")
FARES = tool_id(CONNECTION, "fares")


def registry(*sources):
    """A registry over sources that each tell the entries given."""
    return ToolRegistry([lambda told=told: told for told in sources])


def test_a_tools_id_carries_its_kind():
    assert tool_id(ACCOUNT, "claude.ai Example Mail") == \
        "account:claude.ai Example Mail"


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("name", ["fares", "claude.ai Example: Mail", " "])
def test_an_id_is_taken_apart_as_it_was_put_together(kind, name):
    assert kind_and_name(tool_id(kind, name)) == (kind, name)


@pytest.mark.parametrize("id", ["", "memory", "account", "account:",
                                "elsewhere:fares", ":fares"])
def test_an_id_of_no_kind_or_no_name_is_no_tools(id):
    assert kind_and_name(id) is None


def test_with_no_source_it_holds_none():
    assert registry().read() == () and registry((), ()).read() == ()


def test_two_sources_that_know_one_tool_make_one_entry():
    listed = Entry(FARES, CONNECTION, "fares")
    ran = Entry(FARES, CONNECTION, None, CONNECTED, (SEARCH,))
    whole = Entry(FARES, CONNECTION, "fares", CONNECTED, (SEARCH,))
    assert registry((listed,), (ran,)).read() == (whole,)
    assert registry((ran,), (listed,)).read() == (whole,)


def test_the_first_source_that_knows_a_member_gives_it():
    table = Entry(tool_id(OWN, "theophilus"), OWN, "Theophilus",
                  tools=(Tool("search_memory", "a"),))
    ran = Entry(table.id, OWN, "Another", FAILED,
                (Tool("search_memory", "a"), Tool("approve", "b")))
    [entry] = registry((table,), (ran,)).read()
    assert (entry.title, entry.state, entry.tools) == \
        ("Theophilus", FAILED, table.tools)


def test_a_state_no_source_knows_is_not_seen_and_its_tools_stay_unknown():
    [entry] = registry((Entry(FARES, CONNECTION, "fares"),)).read()
    assert (entry.state, entry.tools) == (NOT_SEEN, None)


def test_tools_known_to_be_none_are_not_unknown():
    first = Entry(FARES, CONNECTION, "fares", CONNECTED, ())
    second = Entry(FARES, CONNECTION, tools=(SEARCH,))
    [entry] = registry((first,), (second,)).read()
    assert entry.tools == ()


def test_a_tool_no_source_titles_is_no_entry():
    ran = Entry(FARES, CONNECTION, None, CONNECTED, (SEARCH,))
    assert registry((ran,)).read() == ()


def test_the_order_is_the_sources_and_each_ones_own():
    one, two, three = (Entry(tool_id(CONNECTION, name), CONNECTION, name)
                       for name in ("one", "two", "three"))
    read = registry((two,), (three, two, one)).read()
    assert [entry.title for entry in read] == ["two", "three", "one"]


def test_the_sources_are_read_each_time():
    told = []
    made = ToolRegistry([lambda: list(told)])
    assert made.read() == ()
    told.append(Entry(FARES, CONNECTION, "fares"))
    assert [entry.id for entry in made.read()] == [FARES]
    told.clear()
    assert made.read() == ()


def test_what_a_source_raises_is_raised():
    def broken():
        raise OSError("the list cannot be read")
    with pytest.raises(OSError):
        ToolRegistry([broken]).read()
