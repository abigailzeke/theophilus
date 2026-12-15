# The evaluation set

Mind Palace validates in code only what code can decide: structure, IDs, times and limits. Whether a model follows the prompts of EXTRACT, SELECT, DECIDE, DECIDE (day), PATTERN, UPDATE and the rollups is measured by the evaluation set in `evals/`: invented conversations, run through the memory as a wrap-up runs them, with checks made in code on what the memory then holds. No model judges another.

Each case runs in a fresh memory in a temporary folder, on the case's clock: its sessions are recorded and consolidated, its rollups requested, and the checks made on what the memory holds.

The set's own tests, in `tests/evals/`, replay recorded outputs and call no model. They run as a root of their own: `pytest tests/evals`.

## Running it

From the repository's root:

```sh
python -m evals --list
python -m evals --replay evals/recorded
python -m evals --live MODULE:NAME
```

| Flag | What it does |
|---|---|
| `--list` | lists the cases |
| `--replay PATH` | replays recorded outputs, from a folder of recordings named for their cases or from one file, and calls nothing; `evals/recorded/` holds hand-written outputs |
| `--live MODULE:NAME` | calls a model through a provider, once for each task |
| `--save DIR` | writes each case's outputs as a recording, for `--replay` |
| `--report FILE` | writes the report to a file as well, as JSON when the name ends in `.json` |
| `--show` | adds what each case's memory held at the end, and a line for each call |

Cases named after the flags run alone; with none, every case runs. Without `--replay` or `--live`, it runs nothing, and says how many calls a run makes.

| Exit | When |
|---|---|
| 0 | every check passed |
| 1 | a check failed |
| 2 | the run was refused: a mistake in the command or the files |
| 3 | the provider could not make a call, which ends the run |

The report gives each case's checks, calls, refused attempts and time. With outputs like the recorded ones, a whole run is 117 model calls, reading about 436,000 tokens, estimated at four characters a token, plus what the model writes.

## The provider

A provider is a callable, named on the command line as `MODULE:NAME`. It is given a task's prompt and JSON Schema, and returns `{"text": ..., "usage": ...}`, or a coroutine of it. The set ships none.

- The text goes to `complete_task` unread. A call that raises, returns no text, or, as a coroutine, runs past 600 seconds, goes to `fail_task`, and counts an attempt.
- A provider that cannot make the call raises `evals.sources.Unavailable`: the task is released with no attempt counted, and the run ends with exit 3.

A replay is refused, with exit 2, for a case whose recording is missing. A recording that ends too soon stops its case.

## Adding a case

1. Write `evals/cases/NAME.json`, with `name`; `about`, what the case shows; `agent` and `user`; `sessions`, each an `id` and its `messages`, each with `time` (ISO 8601 with its offset), `from` (`user` or `agent`) and `text`; and `checks`. A case with `rollups` (`day`, `week`, `month`, `year`) gives `now`, after the periods have ended; `later` holds a second round.
2. Give each check an `id`, a `kind`, its fields, and `means`: what a failure would mean. A pattern is a regular expression, matched without regard to case unless `"case": true`.

| Kind | Takes | Passes when |
|---|---|---|
| `found` | `in`, `pattern` | a unit matches every pattern |
| `absent` | `in`, `pattern` | no unit matches them all |
| `event` | `episode` | a matching episode joined an event |
| `no_event` | `episode` | no matching episode joined an event |
| `separate` | `a`, `b` | no one episode or event holds both |
| `time` | `episode` | every matching episode has the valid time given |
| `kind` | `episode`, `is` | every matching episode is a happening, or a correction |
| `count` | `of` | the rows counted are within `min` and `max` |
| `limit` | `in`, `measure`, `max` | no unit exceeds the measure |
| `concerns` | `episode`, `entity` | every matching episode concerns that entity |
| `pronouns` | `in` | every sentence with a pronoun for a person has a name before it |

3. Write `evals/recorded/NAME.json` by hand: for each task, by its name, such as `s1 extract 1`, `s1 decide 1` or `rollup day:20270111`, a list with one output for each attempt. `evals/sources.py` gives the names and the format.
4. Run `python -m evals --replay evals/recorded NAME`. `tests/evals/test_evals_cases.py` replays every case with its recording.
