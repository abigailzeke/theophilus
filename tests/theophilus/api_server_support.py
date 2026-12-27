"""Small fakes of the API server's parts, for a test that builds a server
and has no use for some of them. Each holds nothing and changes nothing:
no permission request waits, no photo is kept, no connection is listed,
the dashboard has no panel, no session's wrap-up has begun, and First
words records nothing."""

import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

from fakes import DAY_START, FakeLog
from theophilus.agent_photo import PhotoRefused
from theophilus.connections import ConnectionRefused
from theophilus.guardrails import UnknownGrant, UnknownRequest
from theophilus.notices import NoticeBoard
from theophilus.ports.provider import ROLES, ModelChoice
from theophilus.turn import Turn

# The next start of a day that next_day_start gives, whatever the hour.
NEXT_DAY_START = datetime(2026, 12, 14, DAY_START,
                          tzinfo=timezone(timedelta(hours=8)))

# The one choice of every role's model.
DEFAULT_ONLY = (ModelChoice(None, "Default"),)


class NoPermissions:
    """Guardrails with no request waiting and no grant saved."""

    def __init__(self) -> None:
        self._every_shell_command = False

    def waiting(self) -> tuple[()]:
        return ()

    def answer(self, ident: str, answer: str) -> None:
        raise UnknownRequest(ident)

    def watch(self, watcher: Any) -> Any:
        return lambda drain=None: True

    def grants(self) -> tuple[()]:
        return ()

    def remove_grant(self, ident: str) -> None:
        raise UnknownGrant(ident)

    def every_shell_command(self) -> bool:
        return self._every_shell_command

    def set_every_shell_command(self, on: bool) -> None:
        self._every_shell_command = on


class NoPhoto:
    """The agent's photo, with none kept, and none taken."""

    def read(self) -> SimpleNamespace:
        return SimpleNamespace(photo=None)

    def save(self, data: bytes) -> None:
        raise PhotoRefused("not_a_photo", "No photo is taken here.")

    def remove(self) -> bool:
        return False


class NoConnections:
    """Connections with no server listed, none offered, and the account's
    connectors off."""

    def servers(self) -> list[dict[str, Any]]:
        return []

    def connectors(self) -> dict[str, bool | None]:
        return {"on": False, "chosen": None, "deployment": False}

    def found(self) -> None:
        return None

    def add_program(self, name: Any, command: Any, args: Any,
                    env: Any) -> None:
        raise ConnectionRefused("name_form")

    def add_url(self, name: Any, url: Any) -> None:
        raise ConnectionRefused("name_form")

    def copy(self, name: Any) -> None:
        raise ConnectionRefused("not_offered")

    def remove(self, name: str) -> bool:
        return False

    def set_connectors(self, on: bool) -> None:
        pass


class NoDashboard:
    """The dashboard, with no panel."""

    def read(self) -> dict[str, Any]:
        return {"panels": []}

    def show(self, panel: str, shown: bool) -> bool:
        return False

    def resize(self, panel: str, size: str) -> bool:
        return False

    def arrange(self, order: list[str]) -> bool:
        return not order


def parts(**given: Any) -> dict[str, Any]:
    """Every part an ApiServer requires beside chat, naming, names,
    default_agent_name, open_session, read_messages and port, each a small
    fake; with given in place of any of them."""
    made: dict[str, Any] = {
        "new_session": lambda: None,
        "permissions": NoPermissions(),
        "turn": Turn(),
        "wrapping_up": lambda: False,
        "failed_consolidations": lambda: (),
        "retry_consolidation": lambda session: False,
        "consolidation_state": lambda session: None,
        "consolidation_begun": lambda session: None,
        "consolidation_requested_by": lambda session: None,
        "day_start_hour": lambda: DAY_START,
        "next_day_start": lambda hour: NEXT_DAY_START,
        "first_words": lambda *, on_text: None,
        "agent_photo": NoPhoto(),
        "model_choices": {role: lambda: DEFAULT_ONLY for role in ROLES},
        # No pause between a reply's messages, in every test and every
        # drive of a server made of these, but where that is what it holds.
        "paced_bubbles": lambda: False,
        "pace_bubbles": lambda on: None,
        "chosen_models": dict,
        "choose_model": lambda role, model: None,
        "model_defaults": {},
        "models_used": dict,
        "usage": lambda: None,
        "reports_usage": True,
        "mcp_servers": lambda: None,
        "subagents": lambda: (None, ()),
        "connections": NoConnections(),
        "dashboard": NoDashboard(),
        "seconds": time.monotonic,
        "log": FakeLog(),
        "last_reply": lambda session, messages: None,
        "notices": NoticeBoard(),
    }
    made.update(given)
    return made


def open_session_part(read: dict[str, Any]) -> dict[str, Any]:
    """Of a read of the messages, the members the open session's own
    messages make, without the earlier messages, the first words and the
    message being answered."""
    return {key: read[key] for key in ("session", "messages",
                                       "context_tokens", "context_window")}
