"""The cases: each a JSON file in cases/, an invented conversation of one or
more sessions, whose messages may carry files by name and type, the
rollups to write after it, a later round of sessions and rollups when the
case needs a period summarised again, and the checks that must hold
afterwards. load() reads one and refuses it, with the
reason, when it is not well formed, so that a case is wrong before a model
is ever called."""

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

from . import checks

FOLDER = Path(__file__).parent / "cases"

FIELDS = {"name", "about", "agent", "user", "sessions", "checks"}
OPTIONAL = {"rollups", "now", "settings", "names", "questions", "later"}

# What a case's later round holds: its sessions, and the rollups to write
# after them, as of its own now, which is no earlier than the case's.
LATER = {"sessions"}
LATER_OPTIONAL = {"rollups", "now"}

# What a message holds, and may hold: the files sent with it, the user's,
# or presented with it, the agent's, each by the name and the type the
# prompts show of it.
MESSAGE = {"time", "from", "text"}
MESSAGE_OPTIONAL = {"files"}
FILE = {"name", "type"}

ROLLUPS = ("day", "week", "month", "year")

# The settings a case may give the memory before its first session.
SETTINGS = ("segment_tokens", "day_start_hour", "profile_tokens",
            "agent_profile_tokens", "user_profile_tokens",
            "parties_profile_tokens")

NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")

# A period as retrieval names it, which is how the snapshot gives a row's.
PERIOD = re.compile(r"(day|week|month|year):([0-9]+)", re.ASCII)
_PERIOD_FORMS = {8: "%Y%m%d", 6: "%Y%m", 4: "%Y"}


class CaseError(ValueError):
    """A case file that is not well formed."""


def names():
    """The name of every case in cases/, in order."""
    return sorted(path.stem for path in FOLDER.glob("*.json"))


def load(name_or_path):
    """A case by its name, or from a file, checked."""
    path = Path(name_or_path)
    if path.suffix != ".json":
        path = FOLDER / f"{name_or_path}.json"
    if not path.is_file():
        raise CaseError(f"no case is named {name_or_path!r}; the cases are "
                        f"{', '.join(names())}")
    try:
        case = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise CaseError(f"{path.name} is not JSON: {error}") from None
    check(case, path.stem)
    return case


def load_all(wanted=None):
    return [load(name) for name in (wanted or names())]


def time_of(text):
    """A message's time as the case gives it: ISO 8601 with its UTC
    offset."""
    moment = datetime.fromisoformat(text)
    if moment.utcoffset() is None:
        raise ValueError(f"{text} has no UTC offset")
    return moment


def now_of(case):
    """The memory's clock for the case: its "now", or a day after its last
    message."""
    if "now" in case:
        return time_of(case["now"])
    last = max(time_of(message["time"]) for session in case["sessions"]
               for message in session["messages"])
    return last + timedelta(days=1)


def check(case, stem):
    def fail(why):
        raise CaseError(f"case {stem}: {why}")

    if not isinstance(case, dict):
        fail("a case is a JSON object")
    missing = FIELDS - set(case)
    if missing:
        fail(f"it has no {', '.join(sorted(missing))}")
    unknown = set(case) - FIELDS - OPTIONAL
    if unknown:
        fail(f"it has fields no case has: {', '.join(sorted(unknown))}")
    if case["name"] != stem or not NAME.fullmatch(case["name"]):
        fail(f"its name must be its file's, in lower case and hyphens, not "
             f"{case['name']!r}")
    for key in ("about", "agent", "user"):
        if not isinstance(case[key], str) or not case[key].strip():
            fail(f"{key} must be text")
    last = _check_sessions(case["sessions"], fail)
    _check_rollups(case, fail, "a case")
    if "later" in case:
        later = case["later"]
        if not isinstance(later, dict) or LATER - set(later) or \
                set(later) - LATER - LATER_OPTIONAL:
            fail("later holds sessions, and may hold rollups and now")
        _check_sessions(later["sessions"], fail, seen={
            session["id"] for session in case["sessions"]}, last=last)
        _check_rollups(later, fail, "a later round")
        if "now" in later and time_of(later["now"]) < now_of(case):
            fail("a later round's now must not be earlier than the case's "
                 "own, which the memory's clock is at when the round begins")
    settings = case.get("settings", {})
    if not isinstance(settings, dict) or not set(settings) <= set(SETTINGS):
        fail(f"settings may name {', '.join(SETTINGS)}")
    if not isinstance(case.get("names", []), list):
        fail("names must be a list of names")
    if not isinstance(case.get("questions", []), list):
        fail("questions must be a list of text")
    _check_checks(case, fail)


def _check_rollups(round, fail, what):
    """A round's rollups, each a kind of period, and its now, which it
    gives when it has rollups."""
    rollups = round.get("rollups", [])
    if not isinstance(rollups, list) or not set(rollups) <= set(ROLLUPS):
        fail(f"rollups must be a list of {', '.join(ROLLUPS)}")
    if rollups and "now" not in round:
        fail(f"{what} with rollups gives now, after the periods it rolls up "
             "have ended")
    if "now" in round:
        try:
            time_of(round["now"])
        except (TypeError, ValueError) as error:
            fail(f"now: {error}")


def _check_sessions(sessions, fail, seen=frozenset(), last=None):
    """A round's sessions, each with an id no other session has and its
    messages, which never go back in time, from those of the round before.
    Gives the time of the last message."""
    if not isinstance(sessions, list) or not sessions:
        fail("sessions must be a list of at least one session")
    seen = set(seen)
    for session in sessions:
        if not isinstance(session, dict) or set(session) != {"id",
                                                             "messages"}:
            fail("a session has an id and messages, and nothing else")
        if not isinstance(session["id"], str) or session["id"] in seen \
                or not NAME.fullmatch(session["id"]):
            fail(f"session ids must be distinct, in lower case: "
                 f"{session['id']!r}")
        seen.add(session["id"])
        if not isinstance(session["messages"], list) or \
                not session["messages"]:
            fail(f"session {session['id']} has no messages")
        answered = False
        for message in session["messages"]:
            if not isinstance(message, dict) or \
                    not MESSAGE <= set(message) or \
                    set(message) - MESSAGE - MESSAGE_OPTIONAL:
                fail(f"a message of {session['id']} has a time, from and "
                     "text, may have files, and nothing else")
            if message["from"] not in ("user", "agent"):
                fail(f"a message is from user or agent, not "
                     f"{message['from']!r}")
            if "files" in message:
                _check_files(message["files"], fail, session["id"])
                if message["from"] == "agent" and not answered:
                    fail(f"a file the agent presents in {session['id']} "
                         "answers a message of the user's before it")
            answered = answered or message["from"] == "user"
            if not isinstance(message["text"], str) or \
                    not (message["text"].strip() or "files" in message):
                fail(f"a message of {session['id']} has no text, and no "
                     "files")
            try:
                moment = time_of(message["time"])
            except (TypeError, ValueError) as error:
                fail(f"a message of {session['id']}: {error}")
            if last is not None and moment < last:
                fail(f"the messages of {session['id']} must not go back in "
                     "time")
            last = moment
    return last


def _check_files(files, fail, session):
    """A message's files: at least one, each a name and a type, each text,
    and nothing else. The memory checks the rest of a name as it records
    the file."""
    if not isinstance(files, list) or not files:
        fail(f"a message of {session} that has files has a list of at least "
             "one")
    for file in files:
        if not isinstance(file, dict) or set(file) != FILE or not all(
                isinstance(file[key], str) and file[key].strip()
                for key in FILE):
            fail(f"a file of a message of {session} has a name and a type, "
                 "each text, and nothing else")


def _check_checks(case, fail):
    listed = case["checks"]
    if not isinstance(listed, list) or not listed:
        fail("checks must be a list of at least one check")
    seen = {"completed"}
    for item in listed:
        if not isinstance(item, dict):
            fail("a check is a JSON object")
        ident = item.get("id")
        if not isinstance(ident, str) or ident in seen or \
                not NAME.fullmatch(ident):
            fail(f"check ids must be distinct, in lower case and hyphens, "
                 f"and not 'completed': {ident!r}")
        seen.add(ident)
        kind = item.get("kind")
        if kind not in checks.KINDS:
            fail(f"check {ident} has the kind {kind!r}; the kinds are "
                 f"{', '.join(checks.KINDS)}")
        if not isinstance(item.get("means"), str) or not item["means"]:
            fail(f"check {ident} must say what a failure means")
        required = set(checks.KINDS[kind])
        allowed = required | set(checks.OPTIONAL.get(kind, ())) | {
            "id", "kind", "means"}
        if required - set(item):
            fail(f"check {ident} needs {', '.join(sorted(required - set(item)))}")
        if set(item) - allowed:
            fail(f"check {ident} has fields its kind does not take: "
                 f"{', '.join(sorted(set(item) - allowed))}")
        try:
            _check_fields(item)
        except (TypeError, ValueError, re.error) as error:
            fail(f"check {ident}: {error}")


def _check_fields(item):
    for key in ("pattern", "episode", "text", "a", "b", "entity", "not"):
        if key in item:
            for pattern in (item[key] if isinstance(item[key], list)
                            else [item[key]]):
                if not isinstance(pattern, str) or not pattern:
                    raise ValueError(f"{key} must be a pattern")
                re.compile(pattern)
    if "in" in item:
        if not isinstance(item["in"], list) or not item["in"]:
            raise ValueError("in must be a list of targets")
        for target in item["in"]:
            base, _, qualifier = target.partition(":")
            if base == "profile" and qualifier:
                continue
            if base not in checks.TARGETS or (
                    qualifier and (base != "summaries" or
                                   qualifier not in checks.SUMMARY_KINDS)):
                raise ValueError(f"no target is named {target!r}")
    if item["kind"] == "count":
        if item["of"] not in checks.COUNTED:
            raise ValueError(f"of must be one of {', '.join(checks.COUNTED)}")
        if "min" not in item and "max" not in item:
            raise ValueError("a count gives min, max or both")
        if not isinstance(item.get("where", {}), dict):
            raise ValueError("where must be an object of fields and values")
        if "period" in item.get("where", {}):
            _check_period(item["of"], item["where"]["period"])
    for key in ("min", "max"):
        if key in item and (not isinstance(item[key], int)
                            or isinstance(item[key], bool) or item[key] < 0):
            raise ValueError(f"{key} must be a whole number")
    if item["kind"] == "limit" and item["measure"] not in checks.MEASURES:
        raise ValueError(f"measure must be one of {', '.join(checks.MEASURES)}")
    if item["kind"] == "time":
        given = [key for key in ("when", "at_message", "said_in")
                 if key in item]
        if not given:
            raise ValueError("a time check gives when, at_message or "
                             "said_in")
        if "when" in item and "at_message" in item:
            raise ValueError("a time check gives when or at_message, and "
                             "not both")
        for key in ("at_message", "said_in"):
            if key in item and (not isinstance(item[key], str)
                                or not item[key].strip()):
                raise ValueError(f"{key} must be words of one message")
        when = item.get("when")
        if isinstance(when, str) and checks.A_CLOCK.fullmatch(when):
            try:
                datetime.strptime(when, "%Y-%m-%dT%H:%M")
            except ValueError:
                raise ValueError(f"when names {when}, a day or a time of "
                                 "day that does not exist") from None
        elif "when" in item:
            checks.days_of_when(when)
    if item["kind"] == "kind" and item["is"] not in ("happening",
                                                     "correction"):
        raise ValueError("is must be happening or correction")


def _check_period(of, value):
    """A count's where names a period only of the rows that carry one, the
    episodes and the events, and only as retrieval names it: day: or week:
    with eight digits, month: with six, year: with four, a date that
    exists, and a week by its Monday. A period in another form would count
    nothing, and a count of at most so many would pass without looking."""
    if of not in ("episodes", "events"):
        raise ValueError("where names period, which only episodes and "
                         "events carry")
    found = PERIOD.fullmatch(value) if isinstance(value, str) else None
    if not found or len(found[2]) != checks.PERIOD_DIGITS[found[1]]:
        raise ValueError(f"where names the period {value!r}; a period is "
                         "named as retrieval names it: day:20270308, "
                         "week:20270301, month:202703 or year:2027")
    kind, digits = found.groups()
    try:
        start = datetime.strptime(digits, _PERIOD_FORMS[len(digits)])
    except ValueError:
        raise ValueError(f"where names the period {value}, a date that does "
                         "not exist") from None
    if kind == "week" and start.weekday():
        raise ValueError(f"where names the period {value}, and a week is "
                         "named by its Monday")
