"""The operations of the suite's tools as the protocol has them, to the
agent: the SDK's low-level server, over any tools there are.

An operation's arguments are held to its schema before the tool has them, and
its answer to the other. A whole number is one only where it is written so:
10.0, which JSON Schema takes for one, fits neither. An answer is given as
structured content, with the same JSON as one block of text. What the model
can put right, an argument or what a tool refuses, is a result that says it is
an error, in one sentence. Whatever else ends a call is the protocol's own
error.

Each call runs in a thread of its own, and one that has begun is carried out
whether its caller waits for it or not."""

import json
from collections.abc import Callable, Iterable, Mapping
from typing import Any, NamedTuple, Protocol

from anyio import to_thread
from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match
from jsonschema.protocols import Validator
from jsonschema.validators import extend
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError
from mcp_types import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    CallToolResult,
    DiscoverResult,
    ListToolsResult,
    TextContent,
    ToolAnnotations,
)
from mcp_types import Tool as Listed

from hudson.core.tool import Operation, Refused, StoreUnavailable, Tool
from hudson.names import CODE, PRODUCT

# Where Claude Code gives its own ID of a call, the same one when it sends
# the call again. What is no text there, or an empty one, is no ID.
_CALL = "claudecode/toolUseId"

# Where the answer to server/discover has why the store cannot be used, by one
# word. The SDK sends no null, so that where it can be used nothing is there.
STORE = "io.github.abigailzeke/store"

INSTRUCTIONS = (
    f"{PRODUCT} keeps the user's own lists and pages. What it holds is what "
    f"the user last had written there, so read how a thing stands from it, "
    f"and not from what you remember of it. Each operation says when it is "
    f"to be used. When the user says in passing, without asking for it to be "
    f"kept, a thing that an operation says to save, save it then, by that "
    f"operation. Do not ask first, and tell them in a line what was saved. "
    f"Tell the user what you changed, and never that you did where an "
    f"operation refused.")


_Schema = extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine(
        "integer", lambda checker, given: type(given) is int))


class Log(Protocol):
    def add(self, kind: str, **facts: Any) -> None: ...


class _Served(NamedTuple):
    """An operation, what carries it out, and its two schemas."""

    operation: Operation
    call: Callable[..., Mapping[str, Any]]
    takes: Validator
    gives: Validator


def agent_server(tools: Iterable[Tool], release: str, log: Log,
                 unusable: Callable[[], str | None]) -> Server:
    """The server of the tools' operations. Each call is told to the log, by
    its operation's name and how it ended. unusable gives, at once, the one
    word of why the store cannot be used, or None where it can."""
    served = {operation.name: _Served(
        operation, tool.call, _Schema(operation.takes),
        _Schema(operation.gives))
        for tool in tools for operation in tool.operations()}

    async def listed(ctx: Any, params: Any) -> ListToolsResult:
        return ListToolsResult(tools=[_listed(each.operation)
                                      for each in served.values()])

    async def called(ctx: Any, params: Any) -> CallToolResult:
        if params.name not in served:
            raise MCPError(INVALID_PARAMS, "There is no such operation.")
        call = (ctx.meta or {}).get(_CALL)
        return await to_thread.run_sync(
            _carried_out, served[params.name], params.arguments or {},
            call if call and isinstance(call, str) else None, log)

    server = Server(CODE, version=release, title=PRODUCT,
                    instructions=INSTRUCTIONS, on_list_tools=listed,
                    on_call_tool=called)
    itself = server.get_request_handler("server/discover")

    async def discovered(ctx: Any, params: Any) -> DiscoverResult:
        told = await itself.handler(ctx, params)
        return told.model_copy(update={
            "meta": {**(told.meta or {}), STORE: unusable()}})

    server.add_request_handler("server/discover", itself.params_type,
                               discovered)
    return server


def _listed(operation: Operation) -> Listed:
    return Listed(
        name=operation.name, description=operation.description,
        input_schema=dict(operation.takes),
        output_schema=dict(operation.gives),
        annotations=ToolAnnotations(
            read_only_hint=not operation.changes,
            destructive_hint=operation.changes, open_world_hint=False))


def _carried_out(served: _Served, given: Mapping[str, Any], call: str | None,
                 log: Log) -> CallToolResult:
    name = served.operation.name
    try:
        _fit(served.takes, given)
        answer = served.call(name, given, call)
        served.gives.validate(answer)
    except Refused as refused:
        log.add("operation", name=name, ended="refused")
        return CallToolResult(content=[_text(str(refused))], is_error=True)
    except StoreUnavailable as error:
        log.add("operation", name=name, ended="unavailable",
                why=error.reason)
        raise MCPError(INTERNAL_ERROR, f"Nothing was read or changed, since "
                       f"{PRODUCT} cannot use its store: {error}.") from error
    except Exception:
        log.add("operation", name=name, ended="failed")
        raise
    log.add("operation", name=name, ended="done")
    return CallToolResult(
        content=[_text(json.dumps(answer, ensure_ascii=False))],
        structured_content=answer)


def _fit(schema: Validator, given: Mapping[str, Any]) -> None:
    """See that arguments fit their schema. Raises Refused, which says where
    they do not and by which rule, and nothing of what was given."""
    wrong = best_match(schema.iter_errors(given))
    if wrong is not None:
        where = wrong.json_path.removeprefix("$").removeprefix(".")
        raise Refused(
            f"{where or 'What was given'} does not fit the operation's "
            f"schema, by its rule {wrong.validator}: "
            f"{json.dumps(wrong.validator_value, ensure_ascii=False)}. "
            f"Nothing was changed. Call it again with arguments that fit.")


def _text(text: str) -> TextContent:
    return TextContent(type="text", text=text)
