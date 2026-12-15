# Mind Palace

Mind Palace is the long-term memory of Theophilus: an in-process Python library, the package `mindpalace`. It records every message of the conversation, consolidates each finished session, day and week into episodes, events, patterns and profiles, and serves them back as a session's context and as search.

It makes no model calls and no network calls. It prepares model work as tasks, and its caller, Theophilus, runs each through its provider, with no tools, and hands back the answer. The model proposes, and code decides what is written.

## Parts

| Part | What it owns |
|---|---|
| `palace.py` | the facade, `MindPalace`: checks every argument before anything is written, and runs each operation in one unit of work |
| `logic/` | the rules: consolidation, validation, rollups, the context and retrieval |
| `prompts/` | one text template per model step |
| `store/port.py` | the store's operations, with no SQL |
| `store/sqlite/` | the adapter: `palace.db`, encrypted with SQLCipher, with full-text search by FTS5 |

One lock serves the memory. A refused argument is a `TypeError` or a `ValueError`, raised before anything is written.

## Interface

| Use | Operations |
|---|---|
| Opening | `MindPalace(directory, key)`, then `close` |
| Names | `set_parties`, which writes the agent's and the user's entities and their relationship |
| Each message | `record_message` |
| Session start | `build_context` |
| Search | `retrieve` |
| Wrap-up | `begin_consolidation`; `consolidation`, `consolidation_of` and `consolidation_requested_by` |
| Tasks | `next_task`, then `complete_task`, `fail_task` or `release_task`; `recover_tasks`, `retry_task` and `tasks` |
| Summaries | `request_rollup`, for `day`, `week`, `month` or `year` |
| Reading back | `read_messages`, newest first |
| Settings | `settings`, `set_settings` |

## What it stores

| Kind | What it is |
|---|---|
| message | one utterance, immutable |
| session | the messages between two wrap-ups |
| episode | one thing that happened or was stated, with a reference to the message it was said in |
| entity | a person, place or thing |
| relationship | a pair of entities |
| event | one or more episodes that changed an entity or a relationship |
| pattern | what was told of an entity on two or more days of one week |
| profile | what is true of an entity or a relationship |
| rollup | the summary of a day, week, month or year |
| context | the parts a session starts from |
| task | one model call's work |

- **Messages.** A message is recorded once: given again with the same conversation ID, sender, text and job, it is not written twice; with the same ID and anything else, it is refused. A session whose consolidation has begun takes no more messages.
- **Episodes.** An episode is a bare sentence: "Alex Moreau has a stomach ache.", never "Alex Moreau said that he has a stomach ache." A saying the user reports stays a saying, with its speaker as subject. Certainty stays in the sentence: "Alex Moreau might move to Leeds."
- **The agent's words.** What the agent states is recorded as an episode with the agent as subject, and stays one: DECIDE, DECIDE (day) and PATTERN are never given it, so it joins no event, no pattern rests on it, and it changes no profile.
- **Entities.** An entity is unique by its name's key: names that differ only in case, Unicode compatibility form or white space are one. A renamed entity keeps its earlier names.
- **The record.** Messages, episodes and events are append-only. A later statement adds a new event and rewrites the profile; a correction adds a row that supersedes the wrong one, which stays, marked superseded. Profiles and rollups are projections, rewritten whole, with each earlier profile kept as history. Entities, relationships and tasks are never deleted.
- **Time.** A time is kept to the millisecond with its UTC offset. An episode's valid time is a range, usually a moment at its message; "yesterday" is that day, "last March" that month. A row belongs to the finest calendar period that contains its range, a day, a week from Monday, a month or a year, and to every period above it. A day starts at the hour the settings give.

## A wrap-up

A wrap-up names the session. Its messages are already stored.

1. `begin_consolidation` closes the session, records who requested it, and cuts the messages into segments: runs of whole messages of at most 15,000 tokens by default.
2. For each segment, in order, the task runner takes tasks by `next_task`, runs each prompt, and gives the answer to `complete_task`:
   - **EXTRACT** gives the segment's episodes and new entities. It is shown the last messages of the previous segment, 1,500 tokens by default, as context only, so a reference across the boundary resolves.
   - **SELECT**, for each correction the user stated, chooses the earlier episode it supersedes from candidates found in code by entity, words and time.
   - **DECIDE** joins episodes into events, supersedes the event that held a corrected episode, and names the profiles affected. A segment with no episode has none.
3. **UPDATE** rewrites each changed profile, one task each, queued together so that one failing leaves the others to run.

Entities found in one segment are in the entity index before the next is read. Each write that touches a summarised period marks that summary, and every summary above it, stale.

## Days and weeks

- **A day.** Once a day has ended, before its summary is written, DECIDE (day) reads the whole day's events and the episodes that joined none. It makes further events that rest on at least two such episodes, and joins an episode to an existing event. It supersedes nothing. It queues the UPDATEs of the profiles it changed, then the day's summary.
- **A week.** Patterns are found only for a week. PATTERN reads the week's episodes and events, and writes patterns, each tied to its entity and resting on episodes of at least two days. It queues an UPDATE for each entity whose patterns changed, then the week's summary. A week summarised again finds its patterns again first, and supersedes the earlier ones.

## Rollups

`request_rollup` queues the summaries of one kind of period that are due, oldest first. A period is due when it has ended, holds something, and has no current summary.

| Period | Summarised from |
|---|---|
| Day | its rows |
| Week | its seven day summaries, its own rows and its patterns |
| Month | the summaries of the weeks that start in it, and its own rows |
| Year | the summaries of its months, and its own rows |

A request queues the finer periods a coarser one waits for first. One request queues at most 30 tasks by default, and never splits a period. A period whose task is pending, running, or failed on the request's day gets no second, so a request made twice is harmless; a task of a period that failed on an earlier day is made pending again.

## Tasks and validation

Tasks are rows in the memory's own database. `complete_task` validates the answer, writes the memory, marks the task done and queues the next task in one transaction.

| From | On | To |
|---|---|---|
| pending | `next_task` | running |
| running | a valid answer | done |
| running | a refused answer, or a failed call | pending |
| running | the second refused answer or failed call | failed |
| running | `release_task` or `recover_tasks` | pending |
| failed | `retry_task`, or a later day's rollup request for a rollup's task | pending |

- One task runs at a time: `next_task` gives none while a task is running.
- Validation checks what code can decide: structure, that every ID in the answer was in the prompt, and bounds on times and lengths. On a refused answer nothing is written, and the reasons are added to the prompt for the second attempt.
- Completed tasks are kept as lineage: which task wrote which rows, on which attempt, at what token cost.
- `recover_tasks`, called as the task runner starts, makes every running task pending again.

## Session context

`build_context` gives the parts a session starts from, built in code with no model call:

| Part | Content | Limit, in tokens |
|---|---|---|
| 1 | the agent's profile | 4,000 |
| 2 | the relationship of the agent and the user | 6,000 |
| 3 | the user's profile | 4,000 |
| 4 | the entity index | 2,000 |
| 5 | the day summaries of the five days before yesterday | 1,500 |
| 6 | the rows of yesterday and today | 6,000 |
| 7 | the recent messages, outside the session | 5,000 |

- The stable parts, 1 to 4, come first, so a provider's prompt cache can reuse them. Each stays the same, byte for byte, until what it is made from changes.
- The context is stored at the session's first call and given back unchanged at every later one.
- A profile is given whole. A list keeps its newest rows that fit, shown oldest first after a line that says earlier rows were left out. Over its limit, the entity index holds the entities most lately in the record, and always the agent and the user.

## Search

`retrieve` reads the memory by exactly one key, and gives rows coarse before fine. Theophilus serves it to the agent as its search tool, with the description and JSON Schema Mind Palace supplies.

| Key | Gives |
|---|---|
| `entity` | the entity, its profile and its relationships, then its events, newest first |
| `date` | a day: its summary, its events, then its episodes that joined no event; a month or a year: its summary, its own rows, then its weeks or months |
| `words` | the entities, relationships, events and episodes that hold any of the words |
| `of` | a row given earlier, one level finer: a week's own rows and days, or an episode's message, with its time, sender and text |

- A name is matched by its key, never stemmed. Words are matched stemmed, with accents folded, and each source is ranked on its own.
- A superseded row is never given.
- A page holds at most 30 rows. When more remain, it ends with a more row, whose ID, given as `before`, gives the next page.
- Retrieval only reads.

## Settings and security

The settings live in the memory's database: the hour a day starts, 4 by default; the segment and overlap sizes; the profiles' and the context's limits; and the rollup cap. Each limit is in tokens, estimated at four characters a token. The hour a day starts cannot change once an episode, an event or a summary exists, or while a task runs.

The Memory key is 32 random bytes written as 64 hexadecimal digits, which `generate_key` makes and the caller keeps. The memory uses it once, to open the database, and never stores, logs or shows it. The directory and the database are readable by their owner alone.

Stored text cannot pass for structure in a prompt or a context: every tag a template uses is broken in it, and a line that would read as a heading is escaped.

The database carries its schema version, now 4. One that an older version can be brought from by additions alone is upgraded in one transaction, after a copy of the file as it stood, such as `palace.db.version-3-copy`, is kept beside it. Any other version is refused, and left as it was.
