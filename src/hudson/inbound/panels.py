"""The panels of the suite's tools as the protocol has them, to the host,
which draws them: the SDK's low-level server, over any tools there are.

A panel is a resource. Its entry in the list of them says how it is drawn and
what it may hold, and a read of its address gives what it holds now, as one
text of JSON: its blocks. A panel that is read for a day has that day in its
address, and is listed as a template of those too, which is what an address is
matched by. No address is made anywhere else.

What cannot be answered is the protocol's error, and holds nothing of what was
asked. A store that cannot be used is told by the reason's sentence, for the
user to read, with its one word beside it.

Each reading runs in a thread of its own. The log is told of one that failed,
by the panel's ID and how it ended, and of no other."""

import base64
import json
from collections.abc import Awaitable, Callable, Iterable
from datetime import date
from typing import Any, NamedTuple

from anyio import to_thread
from mcp.server.lowlevel import Server
from mcp.shared.exceptions import MCPError
from mcp.shared.uri_template import UriTemplate
from mcp_types import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    Annotations,
    Icon,
    ListResourcesResult,
    ListResourceTemplatesResult,
    ReadResourceResult,
    Resource,
    ResourceTemplate,
    SubscriptionsListenResult,
    TextResourceContents,
)

from hudson.core.fields import day_of, is_date
from hudson.core.tool import Content, Panel, Refused, StoreUnavailable, Tool
from hudson.inbound.operations import STORE, Log
from hudson.names import CODE, PRODUCT

# The extension of the protocol that the panels are, and the revision of it
# that is spoken here.
EXTENSION = "io.github.abigailzeke/panels"
REVISION = "1"

# Where a resource has how it is drawn as a panel.
_PANEL = "io.github.abigailzeke/panel"

_JSON = "application/json"
_SVG = "image/svg+xml"


def address(panel: str) -> str:
    """The address of a panel, by its ID."""
    return f"{CODE}://panels/{panel}"


class _Served(NamedTuple):
    """A panel, what reads it, and the template of its addresses, which has
    no more than the one address where it is read for no day."""

    panel: Panel
    read: Callable[[str, date | None], Content]
    addresses: UriTemplate


def host_server(tools: Iterable[Tool], release: str, log: Log,
                listen: Callable[..., Awaitable[SubscriptionsListenResult]]
                ) -> Server:
    """The server of the tools' panels. listen serves a stream of their
    changes."""
    served = [_Served(panel, tool.read, UriTemplate.parse(
        address(panel.id) + ("{?day}" if panel.day else "")))
        for tool in tools for panel in tool.panels()]

    async def listed(ctx: Any, params: Any) -> ListResourcesResult:
        return ListResourcesResult(resources=[_listed(each)
                                              for each in served])

    async def of_a_day(ctx: Any, params: Any) -> ListResourceTemplatesResult:
        return ListResourceTemplatesResult(resource_templates=[
            ResourceTemplate(name=each.panel.id, title=each.panel.title,
                             uri_template=str(each.addresses),
                             mime_type=_JSON)
            for each in served if each.panel.day])

    async def read(ctx: Any, params: Any) -> ReadResourceResult:
        for each in served:
            asked = each.addresses.match(params.uri)
            if asked is not None:
                return ReadResourceResult(contents=[TextResourceContents(
                    uri=params.uri, mime_type=_JSON,
                    text=await to_thread.run_sync(
                        _held, each, asked.get("day"), log))])
        raise MCPError(INVALID_PARAMS, "There is no such resource.")

    server = Server(CODE, version=release, title=PRODUCT,
                    on_list_resources=listed,
                    on_list_resource_templates=of_a_day,
                    on_read_resource=read, on_subscriptions_listen=listen)
    server.extensions[EXTENSION] = {"revision": REVISION}
    return server


def _listed(served: _Served) -> Resource:
    panel = served.panel
    icon = base64.b64encode(panel.icon).decode("ascii")
    return Resource(
        uri=address(panel.id), name=panel.id, title=panel.title,
        mime_type=_JSON, annotations=Annotations(audience=["user"]),
        icons=[Icon(src=f"data:{_SVG};base64,{icon}", mime_type=_SVG)],
        _meta={_PANEL: {
            "size": panel.size, "shown": panel.shown, "rows": panel.rows,
            "blocks": {kind: list(has) for kind, has in panel.blocks.items()},
            **({"day": str(served.addresses)} if panel.day else {}),
            "empty": list(panel.empty)}})


def _held(served: _Served, day: str | None, log: Log) -> str:
    """What a panel holds, as JSON, of the day that its address has."""
    panel = served.panel
    try:
        content = served.read(panel.id, _day(day) if panel.day else None)
        return json.dumps({"blocks": content.blocks}, ensure_ascii=False)
    except Refused as refused:
        log.add("panel", id=panel.id, ended="refused")
        raise MCPError(INVALID_PARAMS, str(refused)) from refused
    except StoreUnavailable as error:
        log.add("panel", id=panel.id, ended="unavailable", why=error.reason)
        says = str(error)
        raise MCPError(INTERNAL_ERROR, f"{says[0].upper()}{says[1:]}.",
                       {STORE: error.reason}) from error
    except Exception:
        log.add("panel", id=panel.id, ended="failed")
        raise


def _day(given: str | None) -> date:
    """The day that an address has. Raises Refused, with nothing of it."""
    if given is None or not is_date(given):
        raise Refused("This panel is read for one day. Give day in its "
                      "address, as a date alone that there is, such as "
                      "2026-12-31.")
    return day_of(given)
