"""python -m evals.palace: runs the evaluation sets of the memory service, or
some of them, or some of their cases.

    python -m evals.palace [NAME ...]
    python -m evals.palace --from DIR [NAME ...]
    python -m evals.palace --live PROVIDER [--model NAME] [--times N]
                           [--most N] [--save DIR] [NAME ...]
    python -m evals.palace --list

A NAME is that of a set, extract, decide or decide_event, or of a case.
Without --live it calls nothing, and checks the recordings of the repository,
or those in DIR. With it each case is asked of the model, one call or more,
which costs what the account's calls cost. It says of each check how often it
passed. A known limit is counted by itself. It exits with 0 when every other
check passed each time, with 1 when one did not, with 2 when it was given
wrong, and with 3 when a case did not come to its end."""

import argparse
import os
import sys
import tempfile
from pathlib import Path

from palace.outbound.claude_code import ClaudeCode

from . import runner, sources
from .sets import SETS, chosen

PASSED, DROPPED, GIVEN_WRONG, CUT_SHORT = range(4)

PROVIDERS = {"claude_code": lambda calls: ClaudeCode("claude", None,
                                                     os.environ, calls)}


def _parsed(arguments):
    parser = argparse.ArgumentParser(
        prog="python -m evals.palace",
        description="How well a model follows the prompts of the memory.")
    parser.add_argument("names", nargs="*", metavar="NAME",
                        help="the sets and the cases to run, all when none "
                             "is named: " + ", ".join(
                                 each.name for each in SETS))
    parser.add_argument("--list", action="store_true",
                        help="name the cases, and run none")
    parser.add_argument("--from", dest="recorded", metavar="DIR", type=Path,
                        default=sources.RECORDED,
                        help="the folder of the recordings to check")
    parser.add_argument("--live", metavar="PROVIDER", choices=PROVIDERS,
                        help="call this provider: " + ", ".join(PROVIDERS))
    parser.add_argument("--model", metavar="NAME",
                        help="the model, the provider's own when none is "
                             "named")
    parser.add_argument("--times", metavar="N", type=int, default=1,
                        help="how often to run each case")
    parser.add_argument("--most", metavar="N", type=int, default=sys.maxsize,
                        help="the most calls to make in all")
    parser.add_argument("--save", metavar="DIR", type=Path,
                        help="where to keep what each call gave")
    return parser.parse_args(arguments)


def main(arguments=None):
    options = _parsed(arguments)
    try:
        cases = chosen(options.names)
    except KeyError as unknown:
        print(f"There is no set and no case {unknown}. The sets are "
              f"{', '.join(each.name for each in SETS)}, and the cases "
              f"{', '.join(case.name for _, case in chosen([]))}.",
              file=sys.stderr)
        return GIVEN_WRONG
    if options.list:
        for each, case in cases:
            print(f"{each.name} {case.name}: {case.about}")
        return PASSED
    with tempfile.TemporaryDirectory() as folder:
        provider = PROVIDERS[options.live](Path(folder) / "calls") \
            if options.live else None
        left, ended = [options.most], []
        for each, case in cases:
            outcomes = []
            for time in range(1, (options.times if provider else 1) + 1):
                outcomes.append(_outcome(each.run, case, provider, options,
                                         left, time))
            ended.append(_told(case, outcomes))
    return max(ended)


def _outcome(run, case, provider, options, left, time):
    if provider is None:
        path = options.recorded / f"{case.name}.json"
        if not path.is_file():
            return runner.Outcome({}, f"{path} is not there")
        return run(case, sources.Replay(sources.answers_of(path)))
    recorder = sources.Recorder(provider, options.model, left)
    outcome = run(case, recorder)
    if options.save:
        name = case.name if options.times == 1 else f"{case.name}.{time}"
        sources.save(options.save / f"{name}.json", recorder.calls)
    for call in recorder.calls:
        print(f"  a call of {call.get('model') or options.model}: "
              f"{call['seconds']} s, "
              f"{call.get('tokens') or call.get('error')}", flush=True)
    return outcome


def _told(case, outcomes):
    """Print what came of a case, and return the exit code it asks for."""
    print(f"{case.name}: {case.about}")
    for outcome in outcomes:
        if outcome.failure:
            print(f"  did not end: {outcome.failure}")
        for reason in outcome.refused:
            print(f"  refused: {reason}")
    ran = [outcome.passed for outcome in outcomes if not outcome.failure]
    dropped = False
    for check in case.checks:
        passed = sum(each[check.name] for each in ran)
        dropped |= passed < len(ran) and not check.limit
        print(f"  {passed} of {len(ran)}  {check.name}"
              f"{' (known limit)' if check.limit else ''}"
              f"{'' if passed == len(ran) else ': ' + check.means}")
    if len(ran) < len(outcomes):
        return CUT_SHORT
    return DROPPED if dropped else PASSED


if __name__ == "__main__":
    sys.exit(main())
