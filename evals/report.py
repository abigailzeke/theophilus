"""The report of a run: a table of the cases, each check passed or failed,
the text that failed a check, the model calls made and the tokens they
used where the provider gives them, and the time taken. As text for the
terminal, or as JSON."""

import json

from .checks import when_of

# The usage keys a provider gives for what a call read and what it wrote.
INPUT = ("input_tokens", "cache_creation_input_tokens",
         "cache_read_input_tokens")
OUTPUT = ("output_tokens",)


def tokens(usage, keys):
    if not usage:
        return None
    found = [usage[key] for key in keys
             if isinstance(usage.get(key), (int, float))
             and not isinstance(usage.get(key), bool)]
    return sum(found) if found else None


def _number(value):
    return "-" if value is None else f"{value:,}"


def tokens_in(result):
    """The tokens a case's calls read, as the provider gives them, or,
    where it gives none, an estimate from the prompts' length at four
    characters a token, marked with ~."""
    given = tokens(result.usage, INPUT)
    if given is not None:
        return f"{given:,}"
    if result.prompt_characters:
        return f"~{-(-result.prompt_characters // 4):,}"
    return "-"


def _sum(values):
    known = [value for value in values if value is not None]
    return sum(known) if known else None


def _total_in(results):
    given = [tokens(result.usage, INPUT) for result in results]
    if all(value is not None for value in given) and given:
        return f"{sum(given):,}"
    characters = sum(result.prompt_characters for result, value in
                     zip(results, given) if value is None)
    known = sum(value for value in given if value is not None)
    if not characters:
        return _number(known or None)
    return f"~{known + -(-characters // 4):,}"


def text(results, source, seconds):
    lines = [f"Evaluation of the memory's prompts: {len(results)} "
             f"case{'' if len(results) == 1 else 's'}, {source}", ""]
    width = max([len(result.name) for result in results] + [5])
    header = (f"{'case':<{width}}  {'checks':>9}  {'calls':>5}  "
              f"{'refused':>7}  {'tokens in':>10}  {'tokens out':>10}  "
              f"{'seconds':>8}")
    lines += [header, "-" * len(header)]
    for result in results:
        lines.append(
            f"{result.name:<{width}}  "
            f"{f'{result.passed}/{result.total}':>9}  {result.calls:>5}  "
            f"{result.refused:>7}  "
            f"{tokens_in(result):>10}  "
            f"{_number(tokens(result.usage, OUTPUT)):>10}  "
            f"{result.seconds:>8.1f}")
    lines.append("-" * len(header))
    estimated = any(tokens(result.usage, INPUT) is None
                    and result.prompt_characters for result in results)
    passed = sum(result.passed for result in results)
    total = sum(result.total for result in results)
    lines.append(
        f"{'all':<{width}}  {f'{passed}/{total}':>9}  "
        f"{sum(result.calls for result in results):>5}  "
        f"{sum(result.refused for result in results):>7}  "
        f"{_total_in(results):>10}  "
        f"{_number(_sum(tokens(r.usage, OUTPUT) for r in results)):>10}  "
        f"{seconds:>8.1f}")
    if estimated:
        lines.append("~ estimated from the prompts' length, at four "
                     "characters a token")
    for result in results:
        lines += ["", f"{result.name}: {result.about}"]
        if result.stopped:
            lines.append(f"  stopped: {result.stopped}")
        if result.unused:
            lines.append(f"  recorded outputs no task asked for: "
                         f"{', '.join(result.unused)}")
        for name, attempt, reasons in result.refusals:
            lines.append(f"  refused: {name}, attempt {attempt}")
            lines += [f"        {reason}" for reason in reasons]
        for check in result.results:
            lines.append(f"  {'pass' if check.passed else 'FAIL'}  "
                         f"{check.id} ({check.kind})")
            if not check.passed:
                lines.append(f"        means: {check.means}")
                lines += [f"        {line}" for line in check.detail]
    return "\n".join(lines) + "\n"


def memory(result):
    """What a case's memory held at the end, for reading by eye."""
    snapshot = result.snapshot
    if snapshot is None:
        return f"{result.name}: nothing was read\n"
    lines = [f"{result.name}: what the memory holds", "  episodes:"]
    lines += [f"    {episode['id']} {episode['kind']}, {when_of(episode)}, "
              f"of {episode['period']}, said in message "
              f"{episode['message']}, event {episode['event']}, concerns "
              f"{', '.join(episode['entities'])}: {episode['sentence']}"
              for episode in snapshot["episodes"]] or ["    none"]
    lines.append("  events:")
    lines += [f"    {event['id']} {when_of(event)}, of {event['period']}, "
              f"changes {', '.join(event['changes'])}: {event['text']}"
              for event in snapshot["events"]] or ["    none"]
    lines.append("  profiles:")
    for owner in snapshot["profiles"]:
        if owner["profile"].strip():
            lines.append(f"    {owner['owner']} ({owner['index_line']})")
            lines += [f"      {line}" for line in owner["profile"].splitlines()
                      if line.strip()]
    lines.append("  summaries:")
    lines += [f"    {summary['kind']} {summary['first_day']}: "
              f"{summary['text']}" for summary in snapshot["summaries"]]
    lines.append("  patterns:")
    lines += [f"    {pattern['id']} of {pattern['entity']}, week "
              f"{pattern['week']}, on episodes "
              f"{', '.join(map(str, pattern['episodes']))}: {pattern['text']}"
              for pattern in snapshot["patterns"]] or ["    none"]
    lines.append("  tasks:")
    lines += [f"    {task['name']}: {task['state']}, {task['attempts']} "
              f"attempt{'' if task['attempts'] == 1 else 's'}"
              + (f", {task['error']}" if task["error"] else "")
              + "".join(f"\n      refused: {reason}"
                        for reason in task["reasons"])
              for task in snapshot["tasks"]]
    if result.log:
        lines.append("  task runner:")
        lines += [f"    {line}" for line in result.log]
    return "\n".join(lines) + "\n"


def as_json(results, source, seconds):
    return json.dumps({
        "source": source,
        "seconds": round(seconds, 3),
        "passed": sum(result.passed for result in results),
        "total": sum(result.total for result in results),
        "calls": sum(result.calls for result in results),
        "cases": [{
            "name": result.name,
            "about": result.about,
            "passed": result.passed,
            "total": result.total,
            "calls": result.calls,
            "refused": result.refused,
            "tokens_in": tokens(result.usage, INPUT),
            "prompt_characters": result.prompt_characters,
            "tokens_out": tokens(result.usage, OUTPUT),
            "usage": result.usage,
            "seconds": round(result.seconds, 3),
            "stopped": result.stopped,
            "unused": result.unused,
            "refusals": [{"task": name, "attempt": attempt,
                          "reasons": reasons}
                         for name, attempt, reasons in result.refusals],
            "checks": [{"id": check.id, "kind": check.kind,
                        "passed": check.passed, "means": check.means,
                        "detail": check.detail}
                       for check in result.results],
            "memory": result.snapshot,
        } for result in results],
    }, ensure_ascii=False, indent=2) + "\n"
