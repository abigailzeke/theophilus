"""python -m evals: runs the evaluation set, or some of its cases.

    python -m evals --list
    python -m evals --replay evals/recorded
    python -m evals --live MODULE:NAME [--save DIR] [CASE ...]

Without --replay or --live it refuses, since the only other source of text
is a model, and every call costs. It exits 0 when every check passed, 1
when one failed, 2 when it was refused, and 3 when the provider could not
make a call, which ends the run."""

import argparse
import sys
import time
from pathlib import Path

from . import cases, report, runner, sources

# The exit code of a run the provider could not serve: not a failed check,
# and not a mistake in the command or the files.
UNAVAILABLE = 3

REFUSAL = """\
This would call a model: one call for each task of each case, {calls} or
more for the cases chosen. Nothing was run.

Give --live MODULE:NAME to call the model through a provider of the host's,
or --replay PATH to replay recorded outputs, which calls nothing.
"""


def parse(arguments):
    parser = argparse.ArgumentParser(
        prog="python -m evals",
        description="Measures how well a model follows the memory's prompts, "
                    "with checks made in code.")
    parser.add_argument("cases", nargs="*", metavar="CASE",
                        help="the cases to run, by name; all when none")
    parser.add_argument("--list", action="store_true",
                        help="list the cases and stop")
    chosen = parser.add_mutually_exclusive_group()
    chosen.add_argument("--replay", metavar="PATH",
                        help="replay recorded outputs: a folder of "
                             "recordings named for their cases, or one file")
    chosen.add_argument("--live", metavar="MODULE:NAME",
                        help="call the model through the provider named, "
                             "once for each task: a callable given a "
                             "task's prompt and schema")
    parser.add_argument("--save", metavar="DIR",
                        help="save each case's outputs as a recording in DIR")
    parser.add_argument("--report", metavar="FILE",
                        help="write the report to FILE too, as JSON when it "
                             "ends in .json")
    parser.add_argument("--show", action="store_true",
                        help="print what each case's memory held at the end")
    return parser.parse_args(arguments)


def recorded_calls(case):
    """The calls the case's hand-written recording makes, a floor for a
    live run."""
    path = Path(__file__).parent / "recorded" / f"{case['name']}.json"
    if not path.is_file():
        return None
    outputs = sources.read_recording(path)["outputs"]
    return sum(len(entries) for entries in outputs.values())


def main(arguments=None):
    options = parse(sys.argv[1:] if arguments is None else arguments)
    try:
        chosen = cases.load_all(options.cases or None)
    except cases.CaseError as error:
        print(error, file=sys.stderr)
        return 2
    if options.list:
        for case in chosen:
            calls = recorded_calls(case)
            count = len(case["sessions"]) + len(
                case.get("later", {}).get("sessions", []))
            print(f"{case['name']}: {case['about']} "
                  f"({count} session{'' if count == 1 else 's'}, "
                  f"{len(case['checks']) + 1} checks, "
                  f"{'?' if calls is None else calls} calls recorded)")
            for question in case.get("questions", []):
                print(f"  open question: {question}")
        return 0
    if not options.replay and not options.live:
        floor = sum(recorded_calls(case) or 1 for case in chosen)
        print(REFUSAL.format(calls=floor), file=sys.stderr, end="")
        return 2
    try:
        source, describe = _source(options, chosen)
    except (sources.RecordingError, sources.ProviderError) as error:
        print(error, file=sys.stderr)
        return 2
    started = time.monotonic()
    results = []
    for case in chosen:
        try:
            result = runner.run_case(case, source)
        except sources.RecordingError as error:
            print(error, file=sys.stderr)
            return 2
        except cases.CaseError as error:
            # A case the memory refuses to set up: the cases before it are
            # kept and reported.
            print(error, file=sys.stderr)
            _report(results, options, describe, started)
            return 2
        if source.unavailable:
            # Not a measure of the prompts: the case is left out, and the
            # cases before it are reported.
            print(f"the provider {options.live} was unavailable at case "
                  f"{case['name']}, {source.unavailable}; the run ends "
                  "there, and the cases before it are reported",
                  file=sys.stderr)
            _report(results, options, describe, started)
            return UNAVAILABLE
        results.append(result)
        if options.save:
            result.recording.save(options.save)
    _report(results, options, describe, started)
    return 0 if all(result.ok for result in results) else 1


def _report(results, options, describe, started):
    """The report of the cases run, to the terminal and, on request, to a
    file; nothing when no case was run."""
    if not results:
        return
    seconds = time.monotonic() - started
    written = report.text(results, describe, seconds)
    if options.show:
        written += "".join("\n" + report.memory(result) for result in results)
    print(written, end="")
    if options.report:
        path = Path(options.report)
        path.write_text(report.as_json(results, describe, seconds)
                        if path.suffix == ".json" else written,
                        encoding="utf-8")


def _source(options, chosen):
    """The source the options name, and how the report describes it. A
    folder replayed whole may hold no recording that no case has."""
    if options.live:
        source = sources.Live(sources.provider_named(options.live),
                              options.live)
        return source, source.describe
    source = sources.Replay(options.replay)
    if not options.cases:
        strays = source.strays({case["name"] for case in chosen})
        if strays:
            raise sources.RecordingError(
                f"{options.replay} holds a recording of no case: "
                f"{', '.join(strays)}; the cases are "
                f"{', '.join(cases.names())}")
    return source, f"replayed from {options.replay}"


if __name__ == "__main__":
    sys.exit(main())
