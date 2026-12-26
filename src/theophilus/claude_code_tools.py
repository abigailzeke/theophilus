"""Claude Code's names for tools, and its rule for an MCP server's name.

The Claude Code adapter, Guardrails, the log's recording, User settings,
Connections, the tool registry's sources, the list of the modules, what the
agent is told of its ended replies and the composition root read tools by
these names. A second provider replaces this module."""

import re
from collections.abc import Collection

# The built-in tools, by Claude Code's names.
READ = "Read"
WRITE = "Write"
EDIT = "Edit"
GLOB = "Glob"
GREP = "Grep"
BASH = "Bash"
WEB_SEARCH = "WebSearch"
WEB_FETCH = "WebFetch"
TOOL_SEARCH = "ToolSearch"
AGENT = "Agent"

# The built-in tools whose input names one file by its path.
FILE_TOOLS = frozenset({READ, WRITE, EDIT})

# The fields of each built-in tool's input that Guardrails knows: those of
# the tool input types in code.claude.com/docs/en/agent-sdk/typescript
# (BashInput, FileWriteInput, FileEditInput, FileReadInput, WebFetchInput,
# WebSearchInput), but for Bash's dangerouslyDisableSandbox, taken only as
# false, so that no grant covers a command that asks to run outside a
# sandbox, and with WebSearch's mode, which Claude Code 2.1.341 sent and the
# reference does not list.
KNOWN_FIELDS = {
    BASH: frozenset({"command", "description", "timeout",
                     "run_in_background"}),
    WRITE: frozenset({"file_path", "content"}),
    EDIT: frozenset({"file_path", "old_string", "new_string",
                     "replace_all"}),
    READ: frozenset({"file_path", "offset", "limit", "pages",
                     "allow_large"}),
    WEB_FETCH: frozenset({"url", "prompt", "offset"}),
    WEB_SEARCH: frozenset({"query", "allowed_domains", "blocked_domains",
                           "mode"}),
}

# The field that holds a grant's subject, for each built-in tool a grant can
# name; None for a grant whose subject is the tool itself. A grant of an
# MCP server's tool names the tool alone.
SUBJECT_FIELDS = {BASH: "family", WRITE: "path", EDIT: "path",
                  READ: "path", WEB_FETCH: "host", WEB_SEARCH: None}

# The Tool server's name in a run's MCP configuration.
TOOL_SERVER = "theophilus"

# What begins the name of one of the account's connectors, such as
# "claude.ai Gmail".
CONNECTOR_PREFIX = "claude.ai"

# Claude Code names a tool of an MCP server mcp__<server>__<tool>, with
# every character of the server's name outside A-Z, a-z, 0-9, "_" and "-"
# made "_" (code.claude.com/docs/en/mcp), and of the tool's own name too, as
# a run of Claude Code 2.1.357 had it.
MCP_PREFIX = "mcp__"
SEPARATOR = "__"
NOT_IN_A_TOOL = re.compile(r"[^A-Za-z0-9_-]")

# A tool of an MCP server by its full name; and one whose server and tool
# are each of letters, digits, "_", "." and "-".
MCP_TOOL = re.compile(r"mcp__.+__.+", re.DOTALL)
PLAIN_MCP_TOOL = re.compile(r"mcp__[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+")

# Why a server of the user's may not have its name, as name_problem
# returns it.
NO_NAME = "no_name"
NAMED_LIKE_A_CONNECTOR = "named_like_a_connector"
NAMED_LIKE_THE_TOOL_SERVER = "named_like_the_tool_server"
NAMED_LIKE_A_MODULE = "named_like_a_module"
NAMED_WITH_TWO_UNDERSCORES = "named_with_two_underscores"


def tool_name_of(name: str) -> str:
    """Returns the name of a server, or that of a tool of one, as Claude Code
    writes it in the tool's full name: every character outside A-Z, a-z, 0-9,
    "_" and "-" made "_"."""
    return NOT_IN_A_TOOL.sub("_", name)


def tool_prefix(server: str) -> str:
    """Returns what begins the full name of each tool of server."""
    return f"{MCP_PREFIX}{tool_name_of(server)}{SEPARATOR}"


def one_server(name: str, other: str) -> bool:
    """Whether two servers' names are one: trimmed and in any case, as they
    are written or as tool_name_of folds them, since the tools of two whose
    folded names are one share their names."""
    return any(
        fold(name.strip()).casefold() == fold(other.strip()).casefold()
        for fold in (str, tool_name_of))


def name_problem(name: object, reserved: Collection[str] = ()) -> str | None:
    """Returns why a server of the user's may not be named name, or None.
    reserved holds the IDs of the modules, the services installed with
    Theophilus.

    A name that is not text, or is blank once trimmed, is no name. Any
    other name is compared trimmed and in any case, and also as
    tool_name_of folds it. A name that begins with CONNECTOR_PREFIX would
    take the place of the account's connector of that name, holding the
    run waiting for the connector it put aside, and its tools would take
    the connector's tools' names. A name that is TOOL_SERVER would take
    the Tool server's place in the run's MCP configuration, and one that is
    a module's ID that module's. A folded name
    that holds SEPARATOR makes tool names that do not say where the
    server's name ends: a run of Claude Code 2.1.337 kept one tool of two
    that shared a full name, of servers "q" and "q__w"."""
    if not isinstance(name, str) or not name.strip():
        return NO_NAME
    trimmed = name.strip().casefold()
    folded = tool_name_of(name.strip()).casefold()
    if trimmed.startswith(CONNECTOR_PREFIX.casefold()) or \
            folded.startswith(tool_name_of(CONNECTOR_PREFIX).casefold()):
        return NAMED_LIKE_A_CONNECTOR
    if one_server(name, TOOL_SERVER):
        return NAMED_LIKE_THE_TOOL_SERVER
    if any(one_server(name, id) for id in reserved):
        return NAMED_LIKE_A_MODULE
    if SEPARATOR in folded:
        return NAMED_WITH_TWO_UNDERSCORES
    return None
