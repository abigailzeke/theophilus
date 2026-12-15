"""The checks of a case, made in code on what the memory holds after a run,
with no model as a judge.

A snapshot is read from the memory once, after the case's last task, and
every check is a function of it. A check on wording is a regular
expression, matched without regard to case unless the check says
otherwise. Each check names where it looks:

    episodes        each live episode's sentence
    events          each live event's text
    profiles        each statement of every profile
    profile:NAME    each statement of one profile, an
                    entity's by its name, or a
                    relationship's as "A & B", the
                    two names in alphabetical order
    index_lines     each entity's and relationship's
                    index line
    summaries       each sentence of every summary
    summaries:KIND  each sentence of the summaries of
                    one kind: day, week, month, year
    patterns        each live pattern's text

The kinds of check, and what each needs besides "id", "kind" and
"means", are in KINDS."""

import json
import re
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

KINDS = {
    "found": ("in", "pattern"),
    "absent": ("in", "pattern"),
    "event": ("episode",),
    "no_event": ("episode",),
    "separate": ("a", "b"),
    "time": ("episode",),
    "kind": ("episode", "is"),
    "count": ("of",),
    "limit": ("in", "measure", "max"),
    "concerns": ("episode", "entity"),
    "pronouns": ("in",),
}

# Fields a kind may also take.
OPTIONAL = {
    "found": ("case",),
    "absent": ("case",),
    "event": ("profile", "text"),
    "time": ("when", "at_message", "said_in"),
    "count": ("pattern", "where", "min", "max"),
    "concerns": ("not",),
}

TARGETS = ("episodes", "events", "profiles", "index_lines", "summaries",
           "patterns")

COUNTED = ("episodes", "events", "entities", "relationships", "summaries",
           "patterns", "tasks")

# The kinds of task of a day's pass and of a week's pattern step, whose
# inputs name their period as its summary's does, by the word each is
# named with.
STEPS = {"decide_day": "decide", "pattern": "pattern"}

MEASURES = ("characters", "words", "sentences")

SUMMARY_KINDS = ("day", "week", "month", "year")

# A time check's "when", as EXTRACT writes one: a date to the day, the
# month or the year, and a day with a time of day to the minute.
A_DATE = re.compile(r"[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?", re.ASCII)
A_CLOCK = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}",
                     re.ASCII)

# A pronoun that stands for a person. "It", "this" and "there" are left
# out: they stand for too much else to be checked by pattern.
PRONOUNS = re.compile(
    r"\b(he|she|they|him|her|them|his|hers|their|theirs|himself|herself|"
    r"themselves)\b", re.IGNORECASE)

# Where one sentence ends and the next begins.
_SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)]*\s+(?=[\"'“‘(]?[A-Z0-9])")

# How much of a text a failure quotes.
QUOTED = 240


@dataclass
class Unit:
    """One piece of text a check looks at, with where it came from."""

    text: str
    where: str
    row: dict = field(default_factory=dict)


@dataclass
class Result:
    id: str
    kind: str
    passed: bool
    means: str
    detail: list = field(default_factory=list)


def sentences(text):
    """A text cut into sentences, at a full stop, question mark or
    exclamation mark followed by a space and a capital or a digit."""
    return [part.strip() for part in _SENTENCE_END.split(text.strip())
            if part.strip()]


def compiled(pattern, case=False):
    return re.compile(pattern, 0 if case else re.IGNORECASE)


def patterns_of(check):
    """A check's pattern, or its list of patterns, all of which must match
    one unit, compiled."""
    listed = check["pattern"]
    if isinstance(listed, str):
        listed = [listed]
    return [compiled(pattern, check.get("case", False)) for pattern in listed]


def quoted(text):
    text = " ".join(text.split())
    return text if len(text) <= QUOTED else text[:QUOTED - 1] + "…"


# What the checks look at.

def units(snapshot, targets):
    """The units of text of each target named."""
    found = []
    for target in targets:
        base, _, qualifier = target.partition(":")
        if base == "episodes":
            found += [Unit(episode["sentence"], _episode_where(episode),
                           episode) for episode in snapshot["episodes"]]
        elif base == "events":
            found += [Unit(event["text"], f"event {event['id']}", event)
                      for event in snapshot["events"]]
        elif base == "profiles" or base == "profile":
            for owner in snapshot["profiles"]:
                if qualifier and owner["owner"].casefold() != \
                        qualifier.casefold():
                    continue
                found += [Unit(line, f"profile of {owner['owner']}", owner)
                          for line in owner["lines"]]
        elif base == "index_lines":
            found += [Unit(owner["index_line"],
                           f"index line of {owner['owner']}", owner)
                      for owner in snapshot["profiles"]
                      if owner["index_line"].strip()]
        elif base == "summaries":
            for summary in snapshot["summaries"]:
                if qualifier and summary["kind"] != qualifier:
                    continue
                where = f"{summary['kind']} summary {summary['first_day']}"
                found += [Unit(sentence, where, summary)
                          for sentence in sentences(summary["text"])]
        elif base == "patterns":
            found += [Unit(pattern["text"], f"pattern {pattern['id']} of "
                           f"{pattern['entity']}, week {pattern['week']}",
                           pattern) for pattern in snapshot["patterns"]]
        else:
            raise ValueError(f"no target is named {target!r}")
    return found


def _episode_where(episode):
    return (f"episode {episode['id']}, {episode['kind']}, "
            f"{when_of(episode)}")


def when_of(row):
    """An episode's or an event's range as a line gives it: a moment by
    its time, a day by its date, and any other by its first and last
    days."""
    first, last = row["days"]
    if is_moment(row):
        return f"at {row['start']}"
    return first if first == last else f"{first} to {last}"


def is_moment(row):
    """Whether an episode's or an event's range is a moment: it starts and
    ends at one time. The memory writes both ends on one clock, so the two
    stored times are then one text."""
    return row["start"] == row["end"]


def shown(unit):
    return f"[{unit.where}] {quoted(unit.text)}"


def matching_episodes(snapshot, pattern):
    regex = compiled(pattern)
    return [episode for episode in snapshot["episodes"]
            if regex.search(episode["sentence"])]


def _episode_line(episode):
    return f"[{_episode_where(episode)}] {quoted(episode['sentence'])}"


def _none_matched(what, pattern):
    return [f"no {what} matches /{pattern}/"]


# The kinds.

def found(check, snapshot):
    regexes = patterns_of(check)
    searched = units(snapshot, check["in"])
    hits = [unit for unit in searched
            if all(regex.search(unit.text) for regex in regexes)]
    if hits:
        return True, [shown(hits[0])]
    detail = [f"nothing in {', '.join(check['in'])} matches "
              + " and ".join(f"/{regex.pattern}/" for regex in regexes)]
    detail += [shown(unit) for unit in searched[:6]]
    if len(searched) > 6:
        detail.append(f"… and {len(searched) - 6} more")
    if not searched:
        detail.append(f"{', '.join(check['in'])} hold nothing")
    return False, detail


def absent(check, snapshot):
    regexes = patterns_of(check)
    hits = [unit for unit in units(snapshot, check["in"])
            if all(regex.search(unit.text) for regex in regexes)]
    return not hits, [shown(unit) for unit in hits]


def event(check, snapshot):
    """An episode that matches joined an event, which changed the profile
    named, when one is named, and whose text matches the pattern of
    "text", when one is given: the event the check means, and not any
    other the episode might have joined."""
    episodes = matching_episodes(snapshot, check["episode"])
    if not episodes:
        return False, _none_matched("episode", check["episode"])
    events = {item["id"]: item for item in snapshot["events"]}
    owner = check.get("profile")
    text = compiled(check["text"]) if "text" in check else None
    detail = []
    for episode in episodes:
        joined = events.get(episode["event"])
        if joined is None:
            detail.append(f"joined no event: {_episode_line(episode)}")
            continue
        if owner is not None and not any(
                changed.casefold() == owner.casefold()
                for changed in joined["changes"]):
            detail.append(f"event {joined['id']} changed "
                          f"{', '.join(joined['changes'])}, not {owner}: "
                          f"{quoted(joined['text'])}")
            continue
        if text is not None and not text.search(joined["text"]):
            detail.append(f"event {joined['id']} does not match "
                          f"/{text.pattern}/: {quoted(joined['text'])}")
            continue
        return True, [f"event {joined['id']}: {quoted(joined['text'])}"]
    return False, detail


def no_event(check, snapshot):
    """No episode that matches joined an event, and no event's text
    matches."""
    events = {item["id"]: item for item in snapshot["events"]}
    detail = []
    for episode in matching_episodes(snapshot, check["episode"]):
        if episode["event"] is not None:
            joined = events.get(episode["event"])
            text = quoted(joined["text"]) if joined else "a superseded event"
            detail.append(f"joined event {episode['event']}: "
                          f"{_episode_line(episode)} -> {text}")
    regex = compiled(check["episode"])
    detail += [f"[event {item['id']}] {quoted(item['text'])}"
               for item in snapshot["events"] if regex.search(item["text"])]
    return not detail, detail


def separate(check, snapshot):
    """No one episode, and no one event, holds both: the things stay
    two."""
    a, b = compiled(check["a"]), compiled(check["b"])
    detail = [f"one episode holds both: {_episode_line(episode)}"
              for episode in snapshot["episodes"]
              if a.search(episode["sentence"]) and
              b.search(episode["sentence"])]
    episodes = {episode["id"]: episode for episode in snapshot["episodes"]}
    for item in snapshot["events"]:
        joined = [episodes[id]["sentence"] for id in item["episodes"]
                  if id in episodes]
        if any(a.search(text) for text in joined) and \
                any(b.search(text) for text in joined):
            detail.append(f"event {item['id']} joins both: "
                          f"{quoted(item['text'])}")
    return not detail, detail


def time(check, snapshot):
    """Every episode that matches has the range that "when" gives, or is
    a moment at the time of the message that holds the words of
    "at_message"; and names the message that holds the words of
    "said_in". "when" is written as EXTRACT writes one: a date to the day,
    the month or the year, for the whole of it; a pair of such dates,
    "from" and "to", for the days from the first of one to the last of the
    other; or a day with a time of day, for a moment at that time."""
    episodes = matching_episodes(snapshot, check["episode"])
    if not episodes:
        return False, _none_matched("episode", check["episode"])
    messages = {}
    for key in ("at_message", "said_in"):
        if key in check:
            found_messages = _holding(snapshot, check[key])
            if len(found_messages) != 1:
                return False, [f"{len(found_messages)} messages hold "
                               f"{check[key]!r}; the check needs one"]
            messages[key] = found_messages[0]
    detail = []
    for episode in episodes:
        wrong = []
        if "when" in check:
            wrong += _not_when(episode, check["when"])
        if "at_message" in messages:
            message = messages["at_message"]
            if not is_moment(episode) or \
                    episode["start"] != message["time"]:
                wrong.append(f"not a moment at message {message['id']}, "
                             f"{message['time']}")
        if "said_in" in messages and \
                episode["message"] != messages["said_in"]["id"]:
            wrong.append(f"said in message {episode['message']}, not in "
                         f"message {messages['said_in']['id']}")
        if wrong:
            detail.append(f"{'; '.join(wrong)}: {_episode_line(episode)}")
    if detail:
        return False, detail
    return True, [_episode_line(episodes[0])]


def _holding(snapshot, words):
    """The messages whose text holds the words, whatever their case."""
    return [item for item in snapshot["messages"]
            if words.casefold() in item["text"].casefold()]


def _not_when(episode, when):
    """Why an episode's range is not the one a check's "when" gives, or
    nothing."""
    if isinstance(when, str) and A_CLOCK.fullmatch(when):
        if not is_moment(episode) or episode["start"][:16] != when:
            return [f"not a moment at {when}"]
        return []
    first, last = days_of_when(when)
    if is_moment(episode) or \
            episode["days"] != [first.isoformat(), last.isoformat()]:
        return [f"not the days from {first} to {last}"]
    return []


def days_of_when(when):
    """The first and last days of a check's "when": of a date's day, month
    or year, or from the first day of a pair's "from" to the last of its
    "to". A value of another form, and a date that does not exist, are a
    ValueError."""
    if isinstance(when, dict):
        if set(when) != {"from", "to"}:
            raise ValueError("when, as a pair, has from and to alone")
        first, last = days_of_when(when["from"])[0], \
            days_of_when(when["to"])[1]
        if first > last:
            raise ValueError("when runs from a date to an earlier one")
        return first, last
    if not isinstance(when, str) or not A_DATE.fullmatch(when):
        raise ValueError("when is a date, YYYY-MM-DD, YYYY-MM or YYYY, a "
                         "pair of such dates, from and to, or a day with a "
                         "time of day, YYYY-MM-DDTHH:MM")
    parts = [int(part) for part in when.split("-")]
    try:
        first = date(*parts, *[1] * (3 - len(parts)))
    except ValueError:
        raise ValueError(f"when names {when}, a date that does not "
                         "exist") from None
    if len(parts) == 3:
        return first, first
    if len(parts) == 2:
        return first, first.replace(
            day=monthrange(first.year, first.month)[1])
    return first, first.replace(month=12, day=31)


def kind(check, snapshot):
    episodes = matching_episodes(snapshot, check["episode"])
    if not episodes:
        return False, _none_matched("episode", check["episode"])
    detail = [f"kind {episode['kind']}: {_episode_line(episode)}"
              for episode in episodes if episode["kind"] != check["is"]]
    return not detail, detail or [_episode_line(episodes[0])]


def count(check, snapshot):
    rows = counted_rows(snapshot, check["of"])
    if "where" in check:
        rows = [row for row in rows
                if all(row.get(key) == value
                       for key, value in check["where"].items())]
    if "pattern" in check:
        regex = compiled(check["pattern"])
        rows = [row for row in rows if regex.search(row["text"])]
    number = len(rows)
    low, high = check.get("min"), check.get("max")
    passed = (low is None or number >= low) and \
        (high is None or number <= high)
    wanted = (f"{low}" if low == high else
              f"at least {low}" if high is None else
              f"at most {high}" if low is None else f"{low} to {high}")
    detail = [f"{number} {check['of']}, wanted {wanted}"]
    if not passed:
        detail += [f"[{check['of']}] {quoted(row['text'])}"
                   for row in rows[:8]]
    return passed, detail


def counted_rows(snapshot, of):
    """The rows a count counts, each with the text a pattern is matched
    against and the fields "where" can name."""
    if of == "episodes":
        return [dict(episode, text=episode["sentence"])
                for episode in snapshot["episodes"]]
    if of == "events":
        return list(snapshot["events"])
    if of == "entities":
        return [dict(owner, text=owner["owner"])
                for owner in snapshot["profiles"]
                if owner["type"] == "entity"]
    if of == "relationships":
        return [dict(owner, text=owner["owner"])
                for owner in snapshot["profiles"]
                if owner["type"] == "relationship"]
    if of == "summaries":
        return list(snapshot["summaries"])
    if of == "patterns":
        return list(snapshot["patterns"])
    if of == "tasks":
        return [dict(task, text=task["name"]) for task in snapshot["tasks"]]
    raise ValueError(f"nothing named {of!r} is counted")


def limit(check, snapshot):
    measure = {"characters": len,
               "words": lambda text: len(text.split()),
               "sentences": lambda text: len(sentences(text))}[
        check["measure"]]
    over = [unit for unit in units(snapshot, check["in"])
            if measure(unit.text) > check["max"]]
    return not over, [f"{measure(unit.text)} {check['measure']}: "
                      f"{shown(unit)}" for unit in over]


def concerns(check, snapshot):
    """Every episode that matches concerns an entity named as given, and
    none named as "not" gives."""
    episodes = matching_episodes(snapshot, check["episode"])
    if not episodes:
        return False, _none_matched("episode", check["episode"])
    wanted = re.compile(check["entity"], re.IGNORECASE)
    unwanted = re.compile(check["not"], re.IGNORECASE) \
        if "not" in check else None
    detail = []
    for episode in episodes:
        names = episode["entities"]
        if not any(wanted.fullmatch(name) for name in names):
            detail.append(f"concerns {', '.join(names)}, not "
                          f"{check['entity']}: {_episode_line(episode)}")
        if unwanted and any(unwanted.fullmatch(name) for name in names):
            detail.append(f"concerns {check['not']}: "
                          f"{_episode_line(episode)}")
    return not detail, detail or [_episode_line(episodes[0])]


def pronouns(check, snapshot):
    """A pronoun only for a name in the same sentence: in every sentence
    that holds a pronoun for a person, a name the memory or the case knows
    comes before the first pronoun."""
    names = known_names(snapshot)
    detail = []
    for unit in units(snapshot, check["in"]):
        for sentence in sentences(unit.text):
            pronoun = PRONOUNS.search(sentence)
            if pronoun is None:
                continue
            before = sentence[:pronoun.start()]
            if not any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", before)
                       for name in names):
                detail.append(f"{pronoun.group()!r} with no name before it: "
                              f"[{unit.where}] {quoted(sentence)}")
    return not detail, detail


def known_names(snapshot):
    """Every name and other name of an entity, each part of a name too,
    and the names the case gives."""
    names = set(snapshot.get("names", ()))
    for owner in snapshot["profiles"]:
        if owner["type"] == "entity":
            names.add(owner["owner"])
            names.update(owner["aliases"])
            names.update(part for part in owner["owner"].split()
                         if part[:1].isupper())
    return sorted((name for name in names if name.strip()), key=len,
                  reverse=True)


CHECKS = {
    "found": found, "absent": absent, "event": event, "no_event": no_event,
    "separate": separate, "time": time, "kind": kind, "count": count,
    "limit": limit, "concerns": concerns, "pronouns": pronouns,
}


def apply(check, snapshot):
    """One check made on a snapshot: its result, with the text that failed
    it, or what passed it."""
    passed, detail = CHECKS[check["kind"]](check, snapshot)
    return Result(check["id"], check["kind"], passed, check["means"],
                  detail)


def completed(snapshot, stopped=None, unused=()):
    """The check every case makes first: every task done, none failed and
    none left, the run not stopped, and no recorded output left that no
    task asked for. A run that stopped never asked for what came after the
    stop, so its unused outputs say nothing of the recording's length."""
    detail = []
    if stopped:
        detail.append(f"the run stopped: {stopped}")
    elif unused:
        detail.append(f"the recording runs too long: no task asked for "
                      f"{'; '.join(unused)}")
    for task in snapshot["tasks"]:
        if task["state"] != "done":
            line = (f"{task['name']} is {task['state']} after "
                    f"{task['attempts']} attempt"
                    f"{'' if task['attempts'] == 1 else 's'}")
            if task["error"]:
                line += f": {task['error']}"
            detail.append(line)
            # Why the model's last output was refused, as the next
            # attempt's prompt gives it: the words are the case's, invented.
            detail += [f"  refused: {reason}" for reason in task["reasons"]]
    return Result("completed", "completed", not detail,
                  "a task's output was refused twice, or the run stopped, "
                  "so what follows the task was never written; or the "
                  "recording holds outputs that no task of the case asked "
                  "for, so it is not the case's", detail)


# Reading the memory: through the door's operations where one gives what
# is read, and otherwise through the adapter's read-only inspection.

def all_messages(palace):
    """Every message of the memory, oldest first, read through
    read_messages a page at a time."""
    listed, before = [], None
    while True:
        page = palace.read_messages(before=before, limit=1000)
        listed += page
        if len(page) < 1000 or page[-1].conversation_id is None:
            return listed[::-1]
        before = page[-1].conversation_id


def stored_time(moment):
    """An aware datetime as the memory stores a time: to the millisecond,
    with its UTC offset."""
    return moment.isoformat(timespec="milliseconds")


def days_of(start, end, hour):
    """The first and last of the days a range falls in, as dates in ISO
    form: from two stored times and the hour a day starts. A range holds
    its start and not its end, and a moment falls in one day."""
    def day(text, back=timedelta()):
        local = datetime.fromisoformat(text).replace(tzinfo=None)
        return (local - timedelta(hours=hour) - back).date().isoformat()

    if start == end:
        return [day(start), day(start)]
    return [day(start), day(end, timedelta(milliseconds=1))]


# The digits of a period's date in its ID, by its kind.
PERIOD_DIGITS = {"day": 8, "week": 8, "month": 6, "year": 4}


def period_id(kind, first_day):
    """A period as retrieval names it, such as "day:20270308",
    "week:20270301", "month:202703" or "year:2027": from its kind and the
    first day its summary is kept under, as the memory stores it. A
    month's first Monday falls in that month, and a year's in its January,
    so the date's digits name the month and the year too."""
    return f"{kind}:{first_day.replace('-', '')[:PERIOD_DIGITS[kind]]}"


def snapshot(palace, names=()):
    """What the memory holds, read once, as plain values: live episodes,
    each with its range, the days it falls in, the period it belongs to
    and the message it was said in, and live events, every profile, every
    summary, the live patterns, each with its entity by name, its week and
    the episodes it rests on, the messages and the tasks."""
    query = palace._query
    hour = palace.settings()["day_start_hour"]
    entity_names = {id: name for id, name in
                    query("SELECT id, name FROM entities")}
    concerned = {}
    for episode, entity in query(
            "SELECT episode, entity FROM episode_entities "
            "ORDER BY episode, entity"):
        concerned.setdefault(episode, []).append(entity_names[entity])
    pairs = {id: owner_of_pair(entity_names[a], entity_names[b])
             for id, a, b in query(
                 "SELECT id, entity_a, entity_b FROM relationships")}
    changes = {}
    for event, entity, relationship in query(
            "SELECT event, entity, relationship FROM event_changes "
            "ORDER BY id"):
        changes.setdefault(event, []).append(
            entity_names[entity] if entity is not None
            else pairs[relationship])
    episodes = [
        {"id": id, "start": start, "end": end,
         "days": days_of(start, end, hour),
         "period": period_id(period, first_day), "sentence": sentence,
         "kind": kind, "message": message, "event": event,
         "entities": concerned.get(id, [])}
        for id, start, end, period, first_day, sentence, kind, message,
        event in query(
            "SELECT id, starts, ends, period_kind, period_first_day, "
            "sentence, kind, message, event FROM episodes "
            "WHERE replaced_by IS NULL "
            "ORDER BY start_instant, end_instant, id")]
    joined = {}
    for episode in episodes:
        if episode["event"] is not None:
            joined.setdefault(episode["event"], []).append(episode["id"])
    events = [
        {"id": id, "start": start, "end": end,
         "days": days_of(start, end, hour),
         "period": period_id(period, first_day), "text": text,
         "changes": changes.get(id, []), "episodes": joined.get(id, [])}
        for id, start, end, period, first_day, text in query(
            "SELECT id, starts, ends, period_kind, period_first_day, text "
            "FROM events WHERE replaced_by IS NULL "
            "ORDER BY start_instant, end_instant, id")]
    profiles = [
        _owner("entity", name, profile, line, aliases)
        for name, profile, line, aliases in query(
            "SELECT name, profile, index_line, aliases FROM entities "
            "ORDER BY id")]
    profiles += [
        _owner("relationship", pairs[id], profile, line, "[]")
        for id, profile, line in query(
            "SELECT id, profile, index_line FROM relationships ORDER BY id")]
    summaries = [
        {"kind": kind, "first_day": first_day, "text": text,
         "stale": bool(stale)}
        for kind, first_day, text, stale in query(
            "SELECT kind, first_day, text, stale FROM summaries "
            "ORDER BY first_day, kind")]
    rested = {}
    for pattern, episode in query(
            "SELECT pattern, episode FROM pattern_episodes "
            "ORDER BY pattern, episode"):
        rested.setdefault(pattern, []).append(episode)
    patterns = [
        {"id": id, "entity": entity_names[entity], "week": week,
         "text": text, "episodes": rested.get(id, [])}
        for id, entity, week, text in query(
            "SELECT id, entity, week, text FROM patterns "
            "WHERE replaced_by IS NULL ORDER BY week, id")]
    messages = [
        {"id": message.id, "session": message.session,
         "time": stored_time(message.time), "sender": message.sender,
         "text": message.text}
        for message in all_messages(palace)]
    reasons = {id: json.loads(listed) if listed else [] for id, listed in
               query("SELECT id, reasons FROM tasks")}
    tasks = [
        {"id": task["id"], "kind": task["kind"], "state": task["state"],
         "attempts": task["attempts"], "error": task["error"],
         "reasons": reasons[task["id"]],
         "name": task_name(palace, task["id"], task["kind"])}
        for task in sorted(palace.tasks(limit=1000),
                           key=lambda task: task["id"])]
    return {"episodes": episodes, "events": events, "profiles": profiles,
            "summaries": summaries, "patterns": patterns,
            "messages": messages, "tasks": tasks, "names": list(names)}


def _owner(type, owner, profile, index_line, aliases):
    return {"type": type, "owner": owner, "profile": profile,
            "index_line": index_line, "aliases": json.loads(aliases),
            "lines": [line[2:].strip() for line in profile.splitlines()
                      if line.startswith("- ") and line[2:].strip()]}


def owner_of_pair(first, second):
    """A relationship's name in a check and in a task's name: the two
    names in alphabetical order."""
    return " & ".join(sorted((first, second), key=str.casefold))


def task_name(palace, id, kind):
    """What a task is, by what it writes: "s1 extract 1", "s1 decide 1",
    "s1 update Ana Lima", "s1 update Ana Lima & Bo Reyes"; a day's pass,
    "decide day:20270111", and an UPDATE it queued, named for its day,
    "day:20270111 update Ana Lima"; a week's pattern step, "pattern
    week:20270111", and an UPDATE it queued, "week:20270111 update Ana
    Lima"; and "rollup week:20270111". Its input, its session
    and what queued it are read through the inspection, since no
    operation gives them."""
    query = palace._query
    [(input, session, queued_by)] = query(
        "SELECT tasks.input, consolidations.session, parents.input "
        "FROM tasks "
        "LEFT JOIN consolidations ON consolidations.id = tasks.consolidation "
        "LEFT JOIN tasks AS parents ON parents.id = tasks.parent "
        "WHERE tasks.id = ?", (id,))
    input = json.loads(input)
    if isinstance(input, dict) and "period" in input:
        return f"{STEPS.get(kind, 'rollup')} {input['period']}"
    prefix = f"{session} " if session else ""
    parent = json.loads(queued_by) if queued_by and not session else None
    if isinstance(parent, dict) and "period" in parent:
        prefix = f"{parent['period']} "
    if kind == "update" and isinstance(input, dict):
        if "entity" in input:
            [(name,)] = query("SELECT name FROM entities WHERE id = ?",
                              (input["entity"],))
            return f"{prefix}update {name}"
        [(first, second)] = query(
            "SELECT a.name, b.name FROM relationships "
            "JOIN entities AS a ON a.id = entity_a "
            "JOIN entities AS b ON b.id = entity_b "
            "WHERE relationships.id = ?", (input["relationship"],))
        return f"{prefix}update {owner_of_pair(first, second)}"
    if isinstance(input, dict) and "segment" in input:
        return f"{prefix}{kind} {input['segment']}"
    return f"{prefix}{kind} {json.dumps(input, sort_keys=True)}"


def task_session(palace, id):
    """The session of a task's consolidation, whose messages a marker of
    its output names, or None for a task of no consolidation: a rollup, a
    day's pass, a week's pattern step and an UPDATE either queued."""
    [(session,)] = palace._query(
        "SELECT consolidations.session FROM tasks "
        "LEFT JOIN consolidations ON consolidations.id = tasks.consolidation "
        "WHERE tasks.id = ?", (id,))
    return session
