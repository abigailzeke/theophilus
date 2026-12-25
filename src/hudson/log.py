"""What the service says of its own work, on standard error: one JSON object a
line, {"time", "kind", "facts"}, with its time in UTC.

It holds nothing of what is kept, no argument and no key, which its callers
see to by the facts they give. What a library logs may hold any of them, and
so is written without its words: its level, the place that logged it, and
where an error is told of, the error's class and the place that raised it."""

import json
import logging
import sys
import threading
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any


class Log:
    def __init__(self) -> None:
        self._guard = threading.Lock()

    def add(self, kind: str, **facts: Any) -> None:
        """Write a line. Never raises: the log does not stop the work that it
        tells of."""
        line = json.dumps(
            {"time": datetime.now(UTC).isoformat(timespec="milliseconds"),
             "kind": kind, "facts": facts}, ensure_ascii=True)
        with self._guard, suppress(OSError, ValueError):
            sys.stderr.write(line + "\n")
            sys.stderr.flush()

    def take_the_libraries(self) -> None:
        """Take what every library of the process logs from now on, warnings
        and errors alone."""
        logging.captureWarnings(True)
        logging.basicConfig(handlers=[_Libraries(self)],
                            level=logging.WARNING, force=True)


class _Libraries(logging.Handler):
    def __init__(self, log: Log) -> None:
        super().__init__()
        self._log = log

    def emit(self, record: logging.LogRecord) -> None:
        facts = {"level": record.levelname.lower(),
                 "place": f"{record.name}:{record.lineno}"}
        if record.exc_info and record.exc_info[0]:
            facts["error"] = record.exc_info[0].__name__
            trace = record.exc_info[2]
            while trace is not None and trace.tb_next is not None:
                trace = trace.tb_next
            if trace is not None:
                facts["raised"] = (f"{trace.tb_frame.f_globals['__name__']}:"
                                   f"{trace.tb_lineno}")
        self._log.add("library", **facts)
