"""A case of decide or of decide_event, run: records written by hand, put to
the function by the service's own code, and by no copy of it. That is its
prompt, one call, the check of the answer and what is kept of it, on which the
checks of the case are made.

An answer that is refused is not asked for again, and passes none of them."""

from palace.core import limits
from palace.core.answers import DECIDE, DECIDE_EVENT
from palace.ports.provider import NoCompletion, RefusedByModel

from .runner import Outcome


def run_decide(case, provider):
    """The checks are given what stands of the answer."""
    return _run(case, provider, "decide", DECIDE, case.asked.stands)


def run_decide_event(case, provider):
    """The checks are given what the event of each join states."""
    return _run(case, provider, "decide_event", DECIDE_EVENT,
                case.asked.stated)


def _run(case, provider, function, schema, kept):
    try:
        answer = provider.complete(function, case.asked.prompt(""), schema,
                                   limits.CALL, None).output
        wrong = [each.text for each in case.asked.wrong_with(answer)]
    except RefusedByModel as error:
        wrong = [str(error)]
    except NoCompletion as error:
        return Outcome({}, str(error))
    if wrong:
        return Outcome(dict.fromkeys((check.name for check in case.checks),
                                     False), None, wrong)
    held = kept(answer)
    return Outcome({check.name: bool(check.holds(held))
                    for check in case.checks}, None)
