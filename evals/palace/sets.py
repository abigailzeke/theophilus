"""The sets, one for each function of the consolidation that is built, each
with its cases and with how one of them is run. A set is called by the name of
its function."""

from collections import namedtuple

from . import (
    cases,
    decide_cases,
    decide_event_cases,
    direct,
    runner,
    update_entity_cases,
    update_relationship_cases,
)

Set = namedtuple("Set", "name cases run")

SETS = (Set("extract", cases.CASES, runner.run),
        Set("decide", decide_cases.CASES, direct.run_decide),
        Set("decide_event", decide_event_cases.CASES,
            direct.run_decide_event),
        Set("update_entity_profile", update_entity_cases.CASES,
            direct.run_update),
        Set("update_relationship_profile", update_relationship_cases.CASES,
            direct.run_update))


def chosen(names):
    """The cases of these names, each with its set, or all for none. A set's
    name is that of all its cases. Raises KeyError."""
    every = [(each, case) for each in SETS for case in each.cases]
    held = {case.name: [(each, case)] for each, case in every} | {
        each.name: [(each, case) for case in each.cases] for each in SETS}
    return [one for name in names for one in held[name]] if names else every
