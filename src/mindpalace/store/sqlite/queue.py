"""The port's operations of the task queue, the second of its two groups,
in SQLite's SQL. A task's input, output, reasons and usage are stored as
JSON text, and come back parsed.

A unit runs these through its own statements, _rows, _row, _inserted and
_changed, and guards each one: see SqliteUnit."""

from ...errors import WriteRefusedError
from ..port import Counts, TaskRow
from .schema import (
    a_limit,
    an_id,
    an_optional_reference,
    read_json,
    read_time,
    reason,
    stored_json,
    stored_texts,
    stored_time,
)

_TASK = ("SELECT id, kind, state, input, output, parent, consolidation, "
         "attempts, error, reasons, usage, created, started, finished "
         "FROM tasks")

# A consolidation's tasks counted, or no row when there is no such
# consolidation.
_COUNTS = """SELECT
    (SELECT count(*) FROM tasks
     WHERE consolidation = c.id AND state = 'done'),
    (SELECT count(*) FROM tasks
     WHERE consolidation = c.id AND state IN ('pending', 'running')),
    (SELECT min(id) FROM tasks
     WHERE consolidation = c.id AND state = 'failed')
    FROM consolidations AS c WHERE c.id = ?"""


class Queue:
    """The task queue's operations, for SqliteUnit."""

    def add_task(self, kind, input, created, parent=None,
                 consolidation=None):
        return self._inserted(
            "INSERT INTO tasks (kind, input, created, parent, consolidation) "
            "VALUES (?, ?, ?, ?, ?) RETURNING id",
            (kind, stored_json(input), stored_time(created),
             an_optional_reference(parent),
             an_optional_reference(consolidation)))

    def task(self, id):
        row = self._row(f"{_TASK} WHERE id = ?", (an_id(id),))
        return None if row is None else _task(row)

    def next_pending(self):
        row = self._row(f"{_TASK} WHERE state = 'pending' "
                        "ORDER BY consolidation IS NULL, id LIMIT 1")
        return None if row is None else _task(row)

    def save_task(self, id, *, state, attempts, output, error, reasons,
                  usage, started, finished):
        changed = self._changed(
            "UPDATE tasks SET state = ?, attempts = ?, output = ?, "
            "error = ?, reasons = ?, usage = ?, started = ?, finished = ? "
            "WHERE id = ?",
            (state, attempts, _optional(stored_json, output), error,
             _optional(stored_json, reasons), _optional(stored_json, usage),
             _optional(stored_time, started),
             _optional(stored_time, finished), an_id(id)))
        if not changed:
            raise WriteRefusedError(reason("tasks_exist"))

    def recover_running(self):
        return self._changed(
            "UPDATE tasks SET state = 'pending' WHERE state = 'running'")

    def list_tasks(self, limit, state=None):
        return tuple(_task(row) for row in self._rows(
            f"{_TASK} WHERE (:state IS NULL OR state = :state) "
            "ORDER BY id DESC LIMIT :limit",
            {"state": state, "limit": a_limit(limit)}))

    def tasks_in(self, states, kinds=None):
        return tuple(_task(row) for row in self._rows(
            f"{_TASK} WHERE state IN (SELECT value FROM json_each(:states)) "
            "AND (:kinds IS NULL "
            "     OR kind IN (SELECT value FROM json_each(:kinds))) "
            "ORDER BY id",
            {"states": stored_texts(states),
             "kinds": _optional(stored_texts, kinds)}))

    def task_ids(self, consolidation):
        return tuple(row[0] for row in self._rows(
            "SELECT id FROM tasks WHERE consolidation = ? ORDER BY id",
            (an_id(consolidation),)))

    def consolidation_counts(self, consolidation):
        row = self._row(_COUNTS, (an_id(consolidation),))
        return None if row is None else Counts(*row)


def _optional(form, value):
    return None if value is None else form(value)


def _task(row):
    (id, kind, state, input, output, parent, consolidation, attempts, error,
     reasons, usage, created, started, finished) = row
    return TaskRow(id=id, kind=kind, state=state, input=read_json(input),
                   output=read_json(output), parent=parent,
                   consolidation=consolidation, attempts=attempts,
                   error=error, reasons=read_json(reasons),
                   usage=read_json(usage), created=read_time(created),
                   started=read_time(started), finished=read_time(finished))
