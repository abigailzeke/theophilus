"""What a run asks of the database as it decides which episodes are one thing,
each asked of a memory that is made for it: where it stands and what it has
stored."""

from palace.ports.db import Aside, At, NewStep
from support import RUN, record


def _run(database):
    with database.reading(60, lambda: False) as unit:
        return unit.last_run()


def test_a_run_stands_at_one_of_the_calls_that_begin_at_a_message(memory,
                                                                  database):
    """From the failed run that it finishes, and by itself."""
    record(memory, "a")
    at = At("decide", 1, None, 2)
    with database.writing() as unit:
        number = unit.add_run(RUN)
        assert unit.last_run().at is None
        unit.begin_step(number, at, 1, "0.5.0", 3)
    assert _run(database).at == at
    with database.writing() as unit:
        unit.add_step(number, NewStep("decide", 1, 1, None, None, {}, 2))
        unit.end_run(number, RUN.started, None, 0)
    assert _run(database).at is None


def test_a_step_that_reads_no_message_sets_none_aside(memory, database):
    """A batch that no answer could be kept of is no message that could not
    be read."""
    record(memory, "a", "b")
    with database.writing() as unit:
        number = unit.add_run(RUN)
        unit.add_step(number, NewStep("decide", 1, 2, None, None, None))
    assert (_run(database).set_aside, _run(database).done) == (0, 1)
    with database.writing() as unit:
        unit.add_step(number, NewStep("extract", 2, 2, None, None, None))
        unit.put_aside(number, Aside(2, None, None, 1, "claude_code", None,
                                     False))
    assert (_run(database).set_aside, _run(database).done) == (1, 2)
