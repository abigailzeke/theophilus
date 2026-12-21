"""Every check and every trigger of the schema, shown to refuse by SQL:
each case sets the database up, runs one statement that breaks one rule,
or for a pattern the episodes written with it and then the pattern, and
is refused with WriteRefusedError, whose reason is that rule's sentence
and name and nothing else, so it holds no value of the statement.
Beside them, the writes the rules allow, and the reasons of the
constraints SQLite words itself."""

import re

import pytest

from mindpalace.errors import WriteRefusedError
from mindpalace.store.sqlite import driver, schema

TIME = "2026-12-07T12:00:00.000+08:00"
DAY = "2026-12-07"
LATER = "2026-12-07T15:00:00.000+08:00"
YEAR_1 = "0001-01-01T02:00:00.000+00:00"

# The instants Monday 7 December 2026 and the two days after it start,
# when a day starts at four.
MONDAY = "2026-12-07T04:00:00.000+08:00"
TUESDAY = "2026-12-08T04:00:00.000+08:00"
WEDNESDAY = "2026-12-09T04:00:00.000+08:00"

# The time of the message every episode here is said in: after every range
# an episode here starts, but for the one that breaks that rule.
SAID_AT = "2027-12-31T12:00:00.000+08:00"

MESSAGE = ("INSERT INTO messages (session, time, sender, text) "
           f"VALUES ('s1', '{SAID_AT}', 'user', 'Quillback lanterns.')")
CONSOLIDATION = ("INSERT INTO consolidations (session, begun) "
                 f"VALUES ('s1', '{TIME}')")
TASK = ("INSERT INTO tasks (kind, input, created) "
        f"VALUES ('extract', '{{}}', '{TIME}')")
ENTITIES = ("INSERT INTO entities (id, name, name_key) VALUES "
            "(1, 'Ada Lovelace', 'ada lovelace'), (2, 'Theo', 'theo')")
RELATIONSHIP = "INSERT INTO relationships (entity_a, entity_b) VALUES (1, 2)"
SUMMARY = ("INSERT INTO summaries (kind, first_day, text, written, task) "
           f"VALUES ('day', '{DAY}', 'Ottoline sang.', '{TIME}', 1)")
CONTEXT = ("INSERT INTO contexts (session, position, name, part_group, "
           f"text, built) VALUES ('s1', 1, 'agent', 'stable', 'Text.', "
           f"'{TIME}')")


def episode(id, kind="happening", replaces="NULL", starts=TIME, ends=None,
            period="day", first_day=DAY, replaced_by="NULL"):
    """An episode said in message 1 and written by task 1: a moment at
    starts, or with ends, a range, which belongs to the period given."""
    return ("INSERT INTO episodes (id, starts, ends, period_kind, "
            "period_first_day, sentence, kind, message, replaces, "
            f"replaced_by, task) VALUES ({id}, '{starts}', "
            f"'{starts if ends is None else ends}', '{period}', "
            f"'{first_day}', 'Ada sang at Corinth.', '{kind}', 1, "
            f"{replaces}, {replaced_by}, 1)")


def event(id, replaces="NULL", starts=TIME, ends=None, period="day",
          first_day=DAY, text="Ada sang at Corinth.", replaced_by="NULL"):
    return ("INSERT INTO events (id, starts, ends, period_kind, "
            "period_first_day, text, replaces, replaced_by, task) VALUES "
            f"({id}, '{starts}', '{starts if ends is None else ends}', "
            f"'{period}', '{first_day}', '{text}', {replaces}, "
            f"{replaced_by}, 1)")


def ranged(row, table):
    """A case for each rule of a range and its period, for episodes or for
    events, each row built by row()."""
    return [
        (f"{table}_starts", row(1, starts="2026-12-07T12:00+08:00",
                                ends=TIME)),
        (f"{table}_ends", row(1, ends="soon")),
        (f"{table}_range", row(1, starts=TUESDAY, ends=MONDAY,
                               first_day="2026-12-08")),
        (f"{table}_period_kind", row(1, period="fortnight")),
        (f"{table}_period_first_day", row(1, first_day="2026-02-30")),
        (f"{table}_period_first_day", row(1, starts=YEAR_1,
                                          first_day="0000-12-31")),
        (f"{table}_period_start", row(
            1, starts="2026-12-08T12:00:00.000+08:00", period="week",
            first_day="2026-12-08")),
        (f"{table}_period_start", row(1, period="month",
                                      first_day="2026-12-14")),
        (f"{table}_period_start", row(1, period="year",
                                      first_day="2026-02-02")),
        (f"{table}_range_on_days", row(
            1, ends="2026-12-08T12:00:00.000+08:00")),
        (f"{table}_range_on_days", row(
            1, starts=MONDAY, ends="2026-12-08T04:00:00.001+08:00")),
        (f"{table}_period_finest", row(1, first_day="2026-12-06")),
        (f"{table}_period_finest", row(1, period="week",
                                       first_day="2026-12-14")),
        (f"{table}_period_finest", row(1, period="month",
                                       first_day="2026-11-02")),
        (f"{table}_period_finest", row(1, period="year",
                                       first_day="2027-01-04")),
        (f"{table}_period_finest", row(1, period="week",
                                       first_day="2026-12-07")),
        (f"{table}_period_finest", row(1, period="year",
                                       first_day="2026-01-05")),
        (f"{table}_period_finest", row(
            1, starts="2026-12-05T04:00:00.000+08:00", ends=MONDAY,
            first_day="2026-12-05")),
    ]


def task(columns, values):
    return (f"INSERT INTO tasks (kind, input, created, {columns}) "
            f"VALUES ('extract', '{{}}', '{TIME}', {values})")


def message(columns, values):
    return (f"INSERT INTO messages (session, time, sender, text, {columns}) "
            f"VALUES ('s1', '{TIME}', 'agent', 'Hello.', {values})")


def context(column, value):
    values = {"session": "'s1'", "position": "1", "name": "'agent'",
              "part_group": "'stable'", "text": "'Text.'",
              "built": f"'{TIME}'"} | {column: value}
    return (f"INSERT INTO contexts ({', '.join(values)}) "
            f"VALUES ({', '.join(values.values())})")


def summary(**columns):
    values = {"kind": "'day'", "first_day": f"'{DAY}'", "text": "'A day.'",
              "written": f"'{TIME}'", "task": "1"} | columns
    return (f"INSERT INTO summaries ({', '.join(values)}) "
            f"VALUES ({', '.join(values.values())})")


# The message and the task that every episode here names.
SAID = (MESSAGE, TASK)


def attachment(**columns):
    """A sent attachment, f-1, unattached, with changes to its columns."""
    values = {"id": "'f-1'", "direction": "'sent'",
              "path": "'uploads/f-1.jpg'", "name": "'Quay.jpg'",
              "media_type": "'image/jpeg'", "bytes": "48213",
              "time": f"'{TIME}'"} | columns
    return (f"INSERT INTO attachments ({', '.join(values)}) "
            f"VALUES ({', '.join(values.values())})")


# The user's message 1 and the agent's message 2, a sent attachment and a
# presented one, each unattached.
REPLY = ("INSERT INTO messages (session, time, sender, text) "
         f"VALUES ('s1', '{TIME}', 'agent', 'Here.')")
ATTACHMENT = attachment()
PRESENTED = attachment(id="'p-1'", direction="'presented'", turn="'c-1'",
                       path="'outputs/notes.md'", name="'notes.md'",
                       media_type="'text/markdown'")

# The sent attachment attached to the user's message 1, at position 1.
ATTACHED = (MESSAGE, REPLY, ATTACHMENT,
            "UPDATE attachments SET message = 1, position = 1")

# A name of 256 characters.
LONG = "substr(hex(zeroblob(128)), 1, 256)"


def pattern(episodes=(1, 2), week="2026-12-07", text="'Ada sang twice.'",
            written=f"'{TIME}'", task="1", replaced_by="NULL"):
    """The statements that write pattern 1 of entity 1, as the adapter
    writes it: the episodes it rests on, and then the pattern."""
    resting = ", ".join(f"(1, {episode})" for episode in episodes)
    return ((f"INSERT INTO pattern_episodes VALUES {resting}",)
            if episodes else ()) + (
        "INSERT INTO patterns (id, entity, week, text, written, task, "
        f"replaced_by) VALUES (1, 1, '{week}', {text}, {written}, {task}, "
        f"{replaced_by})",)


# Two episodes on two days of the week of Monday 7 December, Ada and Theo,
# and three tasks.
TWO_DAYS = (*SAID, TASK, TASK, ENTITIES, episode(1), episode(
    2, starts="2026-12-08T12:00:00.000+08:00", first_day="2026-12-08"))

# A pattern written by task 1 on those two episodes.
PATTERN = (*TWO_DAYS, *pattern())

# A correction, 2, that replaced an episode, 1.
REPLACED = (*SAID, episode(1), episode(2, "correction", replaces="1"))

CASES = [
    # Messages.
    ("messages_session", (), message("session", "''").replace(
        "'s1', ", "", 1).replace("(session, time", "(time")),
    ("messages_time", (), "INSERT INTO messages (session, time, sender, "
     "text) VALUES ('s1', '2026-12-07 12:00', 'user', 'Hi.')"),
    ("messages_sender", (), "INSERT INTO messages (session, time, sender, "
     f"text) VALUES ('s1', '{TIME}', 'narrator', 'Hi.')"),
    ("messages_text", (), "INSERT INTO messages (session, time, sender, "
     f"text) VALUES ('s1', '{TIME}', 'user', '')"),
    ("messages_job", (), message("job", "''")),
    ("messages_job_agent", (), message("job", "'job-wren'").replace(
        "'agent'", "'user'")),
    ("messages_conversation_id", (), message("conversation_id", "''")),
    ("messages_conversation_id_once", (message("conversation_id", "'c-9'"),),
     message("conversation_id", "'c-9'")),
    ("messages_not_changed", (MESSAGE,), "UPDATE messages SET text = 'New.'"),
    ("messages_not_deleted", (MESSAGE,), "DELETE FROM messages"),
    ("messages_session_open", (MESSAGE, CONSOLIDATION), MESSAGE),
    # Consolidations.
    ("consolidations_begun", (MESSAGE,), "INSERT INTO consolidations "
     "(session, begun) VALUES ('s1', 'soon')"),
    ("consolidations_once", (MESSAGE, CONSOLIDATION), CONSOLIDATION),
    ("consolidations_need_a_message", (), CONSOLIDATION),
    ("consolidations_not_changed", (MESSAGE, CONSOLIDATION),
     f"UPDATE consolidations SET begun = '{LATER}'"),
    ("consolidations_not_deleted", (MESSAGE, CONSOLIDATION),
     "DELETE FROM consolidations"),
    ("consolidations_requested_by", (MESSAGE,), "INSERT INTO consolidations "
     f"(session, begun, requested_by) VALUES ('s1', '{TIME}', 'agent')"),
    # Tasks.
    ("tasks_kind", (), f"INSERT INTO tasks (kind, input, created) "
     f"VALUES ('', '{{}}', '{TIME}')"),
    ("tasks_state", (), task("state", "'waiting'")),
    ("tasks_input", (), "INSERT INTO tasks (kind, input, created) "
     f"VALUES ('extract', '{{Ottoline', '{TIME}')"),
    ("tasks_output", (), task("output", "'{Ottoline'")),
    ("tasks_attempts", (), task("attempts", "-1")),
    ("tasks_reasons", (), task("reasons", "'{\"why\": \"Ottoline\"}'")),
    ("tasks_usage", (), task("usage", "'[1, 2]'")),
    ("tasks_created", (), "INSERT INTO tasks (kind, input, created) "
     "VALUES ('extract', '{}', '2026-12-07')"),
    ("tasks_started", (), task("started", "'2026-02-30T12:00:00.000+08:00'")),
    ("tasks_finished", (), task("finished", "'2026-12-07T24:00:00.000Z'")),
    ("tasks_in_parents_consolidation", (MESSAGE, CONSOLIDATION,
                                        task("consolidation", "1")),
     task("parent", "1")),
    ("tasks_fixed", (TASK,), "UPDATE tasks SET kind = 'decide'"),
    ("tasks_not_deleted", (TASK,), "DELETE FROM tasks"),
    ("tasks_one_running", (task("state", "'running'"), TASK),
     "UPDATE tasks SET state = 'running' WHERE id = 2"),
    ("tasks_one_running", (task("state", "'running'"),),
     task("state", "'running'")),
    # Entities and relationships.
    ("entities_name", (), "INSERT INTO entities (name, name_key) "
     "VALUES (' \t\n', 'ottoline')"),
    ("entities_name_key", (), "INSERT INTO entities (name, name_key) "
     "VALUES ('Ottoline', 'Ottoline')"),
    ("entities_name_key_once", (ENTITIES,), "INSERT INTO entities "
     "(name, name_key) VALUES ('ADA LOVELACE', 'ada lovelace')"),
    ("entities_aliases", (), "INSERT INTO entities (name, name_key, aliases) "
     "VALUES ('Ada', 'ada', '\"Ottoline\"')"),
    ("entities_profile_time", (ENTITIES,),
     "UPDATE entities SET profile_time = 'yesterday'"),
    ("entities_not_deleted", (ENTITIES,), "DELETE FROM entities"),
    ("entities_fixed", (TASK, ENTITIES), "UPDATE entities SET task = 1"),
    ("relationships_pair_ordered", (ENTITIES,),
     "INSERT INTO relationships (entity_a, entity_b) VALUES (2, 1)"),
    ("relationships_pair_once", (ENTITIES, RELATIONSHIP), RELATIONSHIP),
    ("relationships_profile_time", (ENTITIES, RELATIONSHIP),
     "UPDATE relationships SET profile_time = 'yesterday'"),
    ("relationships_not_deleted", (ENTITIES, RELATIONSHIP),
     "DELETE FROM relationships"),
    ("relationships_fixed", (ENTITIES, RELATIONSHIP),
     "UPDATE relationships SET entity_a = 2, entity_b = 1"),
    # Settings.
    ("settings_one_row", (), "INSERT INTO settings (id) VALUES (2)"),
    ("settings_parties_differ", (ENTITIES,),
     "UPDATE settings SET agent_entity = 1, user_entity = 1"),
    ("settings_day_start_hour", (), "UPDATE settings SET day_start_hour = 24"),
    *((f"settings_{name}", (), f"UPDATE settings SET {name} = 0")
      for name in schema.SETTINGS_VALUES),
    ("settings_kept", (), "DELETE FROM settings"),
    ("settings_day_start_kept", (*SAID, episode(1)),
     "UPDATE settings SET day_start_hour = 5"),
    # Episodes.
    *((rule, SAID, statement) for rule, statement in ranged(
        episode, "episodes")),
    ("episodes_start_by_message", SAID, episode(
        1, starts="2028-01-03T12:00:00.000+08:00", first_day="2028-01-03")),
    ("episodes_sentence", SAID, episode(1).replace(
        "'Ada sang at Corinth.'", "'  '")),
    ("episodes_kind", SAID, episode(1, kind="rumour")),
    ("episodes_replaces_correction", (*SAID, episode(1)),
     episode(2, replaces="1")),
    ("episodes_new_not_replaced", (*SAID, episode(1)),
     episode(2, replaced_by="1")),
    ("episodes_not_deleted", (*SAID, episode(1)), "DELETE FROM episodes"),
    ("episodes_fixed", (*SAID, episode(1)),
     "UPDATE episodes SET sentence = 'Ada hummed.'"),
    ("episodes_fixed", (*SAID, MESSAGE, episode(1)),
     "UPDATE episodes SET message = 2"),
    ("episodes_fixed", (*SAID, episode(1)),
     f"UPDATE episodes SET starts = '{MONDAY}', ends = '{TUESDAY}'"),
    ("episodes_fixed", (*SAID, episode(1)),
     "UPDATE episodes SET period_kind = 'week'"),
    ("episodes_event_once", (*SAID, event(1), event(2), episode(1),
                             "UPDATE episodes SET event = 1"),
     "UPDATE episodes SET event = 2"),
    ("episodes_replaced_take_no_event", (*REPLACED, event(1)),
     "UPDATE episodes SET event = 1 WHERE id = 1"),
    ("episodes_event_live", (*SAID, event(1), event(2, replaces="1"),
                             episode(1)),
     "UPDATE episodes SET event = 1"),
    ("episodes_event_live", (*SAID, event(1), event(2, replaces="1")),
     "INSERT INTO episodes (id, starts, ends, period_kind, "
     "period_first_day, sentence, kind, message, event, task) VALUES "
     f"(1, '{TIME}', '{TIME}', 'day', '{DAY}', 'Ada sang at Corinth.', "
     "'happening', 1, 1, 1)"),
    ("episodes_replaces_once", (*REPLACED, episode(3)),
     "UPDATE episodes SET replaces = 3 WHERE id = 2"),
    ("episodes_replaced_take_no_replaces",
     (*SAID, episode(1), episode(2, "correction"),
      episode(3, "correction", replaces="2")),
     "UPDATE episodes SET replaces = 1 WHERE id = 2"),
    ("episodes_replaced_once", REPLACED,
     "UPDATE episodes SET replaced_by = 2 WHERE id = 1"),
    ("episodes_replaced_by_replacement", (*SAID, episode(1), episode(2)),
     "UPDATE episodes SET replaced_by = 2 WHERE id = 1"),
    ("episodes_replace_older", (*SAID, episode(1), episode(2, "correction")),
     "UPDATE episodes SET replaces = 2 WHERE id = 2"),
    ("episodes_replace_older", (*SAID, episode(5)),
     episode(3, "correction", replaces="5")),
    ("episode_entities_once", (*SAID, ENTITIES, episode(1),
                               "INSERT INTO episode_entities VALUES (1, 1)"),
     "INSERT INTO episode_entities VALUES (1, 1)"),
    ("episode_entities_live", (*REPLACED, ENTITIES),
     "INSERT INTO episode_entities VALUES (1, 1)"),
    ("episode_entities_not_changed",
     (*SAID, ENTITIES, episode(1),
      "INSERT INTO episode_entities VALUES (1, 1)"),
     "UPDATE episode_entities SET entity = 2"),
    ("episode_entities_not_deleted",
     (*SAID, ENTITIES, episode(1),
      "INSERT INTO episode_entities VALUES (1, 1)"),
     "DELETE FROM episode_entities"),
    # Events.
    *((rule, (TASK,), statement) for rule, statement in ranged(
        event, "events")),
    ("events_text", (TASK,), event(1, text="\t")),
    ("events_new_not_replaced", (TASK, event(1)), event(2, replaced_by="1")),
    ("events_not_deleted", (TASK, event(1)), "DELETE FROM events"),
    ("events_fixed", (TASK, event(1)),
     "UPDATE events SET text = 'Ada hummed.'"),
    ("events_fixed", (TASK, event(1)),
     f"UPDATE events SET ends = '{LATER}'"),
    ("events_fixed", (TASK, event(1)),
     "UPDATE events SET period_first_day = '2026-12-08'"),
    ("events_fixed", (TASK, event(1), event(2)),
     "UPDATE events SET replaces = 1 WHERE id = 2"),
    ("events_replaced_once", (TASK, event(1), event(2, replaces="1")),
     "UPDATE events SET replaced_by = 2 WHERE id = 1"),
    ("events_replaced_by_replacement", (TASK, event(1), event(2)),
     "UPDATE events SET replaced_by = 2 WHERE id = 1"),
    ("events_replace_older", (TASK, event(5)), event(3, replaces="5")),
    ("event_changes_one_owner", (TASK, event(1)),
     "INSERT INTO event_changes (event) VALUES (1)"),
    ("event_changes_one_owner", (TASK, ENTITIES, RELATIONSHIP, event(1)),
     "INSERT INTO event_changes (event, entity, relationship) "
     "VALUES (1, 1, 1)"),
    ("event_changes_entity_once",
     (TASK, ENTITIES, event(1),
      "INSERT INTO event_changes (event, entity) VALUES (1, 1)"),
     "INSERT INTO event_changes (event, entity) VALUES (1, 1)"),
    ("event_changes_relationship_once",
     (TASK, ENTITIES, RELATIONSHIP, event(1),
      "INSERT INTO event_changes (event, relationship) VALUES (1, 1)"),
     "INSERT INTO event_changes (event, relationship) VALUES (1, 1)"),
    ("event_changes_live", (TASK, ENTITIES, event(1), event(2, replaces="1")),
     "INSERT INTO event_changes (event, entity) VALUES (1, 1)"),
    ("event_changes_not_changed",
     (TASK, ENTITIES, event(1),
      "INSERT INTO event_changes (event, entity) VALUES (1, 1)"),
     "UPDATE event_changes SET entity = 2"),
    ("event_changes_not_deleted",
     (TASK, ENTITIES, event(1),
      "INSERT INTO event_changes (event, entity) VALUES (1, 1)"),
     "DELETE FROM event_changes"),
    # Patterns.
    ("patterns_week", TWO_DAYS, pattern(week="2026-12-08")),
    ("patterns_week", TWO_DAYS, pattern(week="2026-12-35")),
    ("patterns_text", TWO_DAYS, pattern(text="' \t'")),
    ("patterns_written", TWO_DAYS, pattern(written="'2026-12-07'")),
    ("patterns_replaced_later", (*TWO_DAYS, *pattern(task="2")),
     "UPDATE patterns SET replaced_by = 1"),
    ("patterns_replaced_later", PATTERN,
     "UPDATE patterns SET replaced_by = 1"),
    ("patterns_new_not_replaced", TWO_DAYS, pattern(replaced_by="2")),
    ("patterns_in_its_week",
     (*TWO_DAYS, episode(3, starts="2026-12-14T12:00:00.000+08:00",
                         first_day="2026-12-14")),
     pattern(episodes=(1, 2, 3))),
    ("patterns_in_its_week",
     (*TWO_DAYS, episode(3, starts="2026-12-07T03:00:00.000+08:00",
                         first_day="2026-12-06")),
     pattern(episodes=(3, 2))),
    ("patterns_two_days", TWO_DAYS, pattern(episodes=(1,))),
    ("patterns_two_days", TWO_DAYS, pattern(episodes=())),
    ("patterns_two_days", (*TWO_DAYS, episode(3, starts=LATER)),
     pattern(episodes=(1, 3))),
    ("patterns_not_deleted", PATTERN, "DELETE FROM patterns"),
    ("patterns_fixed", PATTERN, "UPDATE patterns SET text = 'Ada hummed.'"),
    ("patterns_fixed", PATTERN, "UPDATE patterns SET week = '2026-11-30'"),
    ("patterns_fixed", PATTERN, "UPDATE patterns SET entity = 2"),
    ("patterns_fixed", PATTERN, "UPDATE patterns SET task = 2"),
    ("patterns_fixed", PATTERN, f"UPDATE patterns SET written = '{LATER}'"),
    ("patterns_replaced_once",
     (*PATTERN, "UPDATE patterns SET replaced_by = 2"),
     "UPDATE patterns SET replaced_by = 3"),
    ("patterns_replaced_once",
     (*PATTERN, "UPDATE patterns SET replaced_by = 2"),
     "UPDATE patterns SET replaced_by = NULL"),
    ("pattern_episodes_once", TWO_DAYS, pattern(episodes=(1, 2, 1))),
    ("pattern_episodes_with_pattern",
     (*PATTERN, episode(3, starts="2026-12-09T12:00:00.000+08:00",
                        first_day="2026-12-09")),
     "INSERT INTO pattern_episodes VALUES (1, 3)"),
    ("pattern_episodes_live",
     (*REPLACED, ENTITIES, episode(
         3, starts="2026-12-08T12:00:00.000+08:00", first_day="2026-12-08")),
     pattern(episodes=(1, 3))),
    ("pattern_episodes_not_changed", PATTERN,
     "UPDATE pattern_episodes SET episode = 3"),
    ("pattern_episodes_not_deleted", PATTERN, "DELETE FROM pattern_episodes"),
    # Profiles' history.
    ("profile_history_one_owner", (TASK, event(1)),
     "INSERT INTO profile_history (time, text, event) "
     f"VALUES ('{TIME}', 'Ottoline.', 1)"),
    ("profile_history_time", (TASK, ENTITIES, event(1)),
     "INSERT INTO profile_history (entity, time, text, event) "
     "VALUES (1, 'then', 'Ottoline.', 1)"),
    # Summaries.
    ("summaries_kind", (TASK,), summary(kind="'fortnight'")),
    ("summaries_first_day", (TASK,), summary(first_day="'2026-02-30'")),
    ("summaries_period_start", (TASK,),
     summary(kind="'week'", first_day="'2026-12-08'")),
    ("summaries_period_start", (TASK,),
     summary(kind="'month'", first_day="'2026-12-14'")),
    ("summaries_period_start", (TASK,),
     summary(kind="'year'", first_day="'2026-02-02'")),
    ("summaries_stale", (TASK,), summary(stale="2")),
    ("summaries_written", (TASK,), summary(written="'later'")),
    ("summaries_one_per_period", (TASK, SUMMARY), SUMMARY),
    # Contexts.
    ("contexts_session", (), context("session", "''")),
    ("contexts_position", (), context("position", "8")),
    ("contexts_name", (), context("name", "''")),
    ("contexts_group", (), context("part_group", "'loose'")),
    ("contexts_text", (), context("text", "''")),
    ("contexts_built", (), context("built", "'now'")),
    ("contexts_part_once", (CONTEXT,), CONTEXT),
    ("contexts_not_changed", (CONTEXT,), "UPDATE contexts SET text = 'New.'"),
    ("contexts_not_deleted", (CONTEXT,), "DELETE FROM contexts"),
    # Attachments.
    ("attachments_id", (), attachment(id="''")),
    ("attachments_id", (), attachment(id="substr(hex(zeroblob(101)), 2)")),
    ("attachments_direction", (), attachment(direction="'lost'")),
    ("attachments_turn", (), attachment(turn="'c-1'")),
    ("attachments_turn", (), attachment(direction="'presented'")),
    ("attachments_turn", (), attachment(direction="'presented'",
                                        turn="''")),
    ("attachments_path", (), attachment(path="''")),
    ("attachments_path", (), attachment(path="'f' || char(0) || '.jpg'")),
    ("attachments_name", (), attachment(name="''")),
    ("attachments_name", (), attachment(name=LONG)),
    ("attachments_name", (), attachment(name="'quay/dusk.jpg'")),
    ("attachments_name", (), attachment(name="'quay\\dusk.jpg'")),
    ("attachments_name", (), attachment(name="'quay' || char(9) || '.jpg'")),
    ("attachments_name", (), attachment(name="'quay' || char(127)")),
    ("attachments_name", (), attachment(name="'quay' || char(159)")),
    ("attachments_name", (), attachment(name="'quay' || char(0) || '/'")),
    ("attachments_media_type", (), attachment(media_type="''")),
    ("attachments_media_type", (), attachment(media_type=LONG)),
    ("attachments_media_type", (),
     attachment(media_type="'image/jpeg' || char(13)")),
    ("attachments_media_type", (),
     attachment(media_type="'image' || char(0)")),
    ("attachments_bytes", (), attachment(bytes="-1")),
    ("attachments_pixels", (), attachment(width="1600")),
    ("attachments_pixels", (), attachment(height="1200")),
    ("attachments_pixels", (), attachment(width="0", height="1200")),
    ("attachments_pixels", (), attachment(width="1600", height="-1")),
    ("attachments_time", (), attachment(time="'2026-12-07'")),
    ("attachments_position", (MESSAGE, ATTACHMENT),
     "UPDATE attachments SET position = 1"),
    ("attachments_position", (MESSAGE, ATTACHMENT),
     "UPDATE attachments SET message = 1"),
    ("attachments_position", (MESSAGE, ATTACHMENT),
     "UPDATE attachments SET message = 1, position = 0"),
    ("attachments_position_once", (*ATTACHED, attachment(id="'f-2'")),
     "UPDATE attachments SET message = 1, position = 1 WHERE id = 'f-2'"),
    ("attachments_attached_once", (MESSAGE,),
     attachment(message="1", position="1")),
    ("attachments_attached_once", ATTACHED,
     "UPDATE attachments SET message = 2, position = 1"),
    ("attachments_attached_once", ATTACHED,
     "UPDATE attachments SET position = 2"),
    ("attachments_attached_once", ATTACHED,
     "UPDATE attachments SET message = NULL, position = NULL"),
    ("attachments_fixed", (ATTACHMENT,),
     "UPDATE attachments SET name = 'Harbour.jpg'"),
    ("attachments_fixed", ATTACHED,
     "UPDATE attachments SET path = 'uploads/elsewhere.jpg'"),
    ("attachments_fixed", ATTACHED, "UPDATE attachments SET id = 'f-2'"),
    ("attachments_not_deleted", ATTACHED, "DELETE FROM attachments"),
    ("attachments_not_deleted", ATTACHED,
     ATTACHMENT.replace("INSERT", "INSERT OR REPLACE", 1)),
    ("attachments_sender", (MESSAGE, REPLY, ATTACHMENT),
     "UPDATE attachments SET message = 2, position = 1"),
    ("attachments_sender", (MESSAGE, PRESENTED),
     "UPDATE attachments SET message = 1, position = 1"),
    ("attachments_session_open", (MESSAGE, CONSOLIDATION, ATTACHMENT),
     "UPDATE attachments SET message = 1, position = 1"),
    ("ids_once", (TASK,), "INSERT INTO tasks (id, kind, input, created) "
     f"VALUES (1, 'decide', '{{}}', '{TIME}')"),
    ("ids_once", (ATTACHMENT,), attachment(name="'Harbour.jpg'")),
]


def _ids():
    seen = {}
    for rule, _, _ in CASES:
        seen[rule] = seen.get(rule, 0) + 1
        yield rule if seen[rule] == 1 else f"{rule}-{seen[rule]}"


def run(store, *statements):
    """Runs the statements in one unit that writes; a tuple among them is
    its statements in turn."""
    with store.write() as unit:
        for statement in statements:
            for one in (statement if isinstance(statement, tuple)
                        else (statement,)):
                with driver.translated():
                    unit._rows(one)


def rows(store):
    """Every row of every table the record, the profiles and the patterns
    keep."""
    tables = ("messages", "consolidations", "tasks", "entities",
              "relationships", "settings", "episodes", "episode_entities",
              "events", "event_changes", "profile_history", "patterns",
              "pattern_episodes", "summaries", "contexts", "attachments")
    return {table: store.inspect(f"SELECT * FROM {table}")
            for table in tables}


@pytest.mark.parametrize("rule, setup, statement", CASES, ids=list(_ids()))
def test_each_rule_refuses_the_write_that_breaks_it(store, rule, setup,
                                                    statement):
    run(store, *setup)
    before = rows(store)
    with pytest.raises(WriteRefusedError) as refused:
        run(store, statement)
    assert str(refused.value) == f"{schema.RULES[rule]} ({rule})"
    assert rows(store) == before


def named_rules():
    """Every rule the schema's statements name: each constraint's name,
    each trigger's RAISE, and each unique constraint's rule."""
    text = "\n".join(schema.STATEMENTS)
    return (set(re.findall(r"CONSTRAINT (\w+)", text))
            | set(re.findall(r"RAISE\(ABORT, '(\w+)'\)", text))
            | set(schema.UNIQUES.values()))


def test_every_rule_the_schema_names_has_a_sentence_and_a_case():
    assert named_rules() == set(schema.RULES)
    assert {rule for rule, _, _ in CASES} == set(schema.RULES)


def test_every_unique_constraint_has_its_rule(store):
    found = set()
    tables = [name for (name,) in store.inspect(
        "SELECT name FROM sqlite_master WHERE type = 'table' "
        "AND name NOT LIKE '%fts%'")]
    for table in tables:
        # A table's own id, which no index of its own keeps.
        if ("id", 1) in {(column, key) for _, column, _, _, _, key in
                         store.inspect(f"PRAGMA table_info({table})")}:
            found.add(f"{table}.id")
        for _, index, unique, _, _ in store.inspect(
                f"PRAGMA index_list({table})"):
            if unique:
                columns = [column for _, _, column in store.inspect(
                    f"PRAGMA index_info({index})")]
                found.add(", ".join(f"{table}.{c}" for c in columns))
    assert found == set(schema.UNIQUES)


def test_every_trigger_refuses_by_a_rule_or_keeps_an_index_in_step(store):
    triggers = dict(store.inspect(
        "SELECT name, sql FROM sqlite_master WHERE type = 'trigger'"))
    for name, sql in triggers.items():
        assert "RAISE(ABORT" in sql or name.startswith(
            ("episodes_fts", "events_fts", "entities_fts",
             "relationships_fts")), name


# The writes the rules allow.


def test_a_correction_marks_the_episode_it_replaces_when_written_or_after(
        store):
    run(store, *SAID, episode(1), episode(2), episode(3, "correction"),
        episode(4, "correction", replaces="2"),
        "UPDATE episodes SET replaces = 1 WHERE id = 3")
    assert store.inspect("SELECT id, replaces, replaced_by FROM episodes") \
        == [(1, None, 3), (2, None, 4), (3, 1, None), (4, 2, None)]


def test_an_attachment_is_attached_once_to_its_senders_message_or_removed(
        store):
    run(store, MESSAGE, REPLY, ATTACHMENT, PRESENTED,
        attachment(id="'f-2'", width="1600", height="1200"),
        attachment(id="'f-3'", name="'Ünïcode — 255 at most.jpg'"),
        "UPDATE attachments SET message = 1, position = 1 WHERE id = 'f-2'",
        "UPDATE attachments SET message = 1, position = 2 WHERE id = 'f-1'",
        "UPDATE attachments SET message = 2, position = 1 WHERE id = 'p-1'",
        "DELETE FROM attachments WHERE id = 'f-3'")
    assert store.inspect("SELECT id, message, position FROM attachments "
                         "ORDER BY message, position") == [
        ("f-2", 1, 1), ("f-1", 1, 2), ("p-1", 2, 1)]


def test_an_event_that_replaces_another_marks_it_replaced(store):
    run(store, TASK, event(1), event(2, replaces="1"))
    assert store.inspect("SELECT id, replaces, replaced_by FROM events") == \
        [(1, None, 2), (2, 1, None)]


def test_an_episodes_event_and_entities_are_added_to_a_live_episode(store):
    run(store, *SAID, ENTITIES, event(1), episode(1),
        "UPDATE episodes SET event = 1",
        "INSERT INTO episode_entities VALUES (1, 1), (1, 2)",
        "INSERT INTO event_changes (event, entity) VALUES (1, 1)")
    assert store.inspect("SELECT event FROM episodes") == [(1,)]


@pytest.mark.parametrize("starts, ends, period, first_day", [
    (MONDAY, TUESDAY, "day", "2026-12-07"),
    ("2026-12-05T04:00:00.000-05:00", "2026-12-07T04:00:00.000-05:00",
     "week", "2026-11-30"),
    (MONDAY, WEDNESDAY, "week", "2026-12-07"),
    ("2026-12-01T04:00:00.000+00:00", "2027-01-01T04:00:00.000+00:00",
     "month", "2026-12-07"),
    ("2026-03-10T04:00:00.000+00:00", "2026-03-21T04:00:00.000+00:00",
     "month", "2026-03-02"),
    ("2026-01-01T04:00:00.000+00:00", "2027-01-01T04:00:00.000+00:00",
     "year", "2026-01-05"),
    ("2026-12-24T04:00:00.000+00:00", "2027-01-04T04:00:00.000+00:00",
     "year", "2026-01-05"),
], ids=["day", "weekend", "two-days", "month", "days-of-a-month", "year",
        "across-a-year"])
def test_a_range_on_the_starts_of_days_is_taken_with_its_period(
        store, starts, ends, period, first_day):
    run(store, *SAID,
        episode(1, starts=starts, ends=ends, period=period,
                first_day=first_day),
        event(1, starts=starts, ends=ends, period=period,
              first_day=first_day))
    for table in ("episodes", "events"):
        assert store.inspect(
            f"SELECT starts, ends, period_kind, period_first_day "
            f"FROM {table}") == [(starts, ends, period, first_day)]


@pytest.mark.parametrize("starts, ends", [
    (MONDAY, "2026-12-08T04:30:00.000+08:00"),
    ("2026-12-07T03:59:59.999+08:00", TUESDAY),
    (TIME, LATER),
    (MONDAY, "2026-12-08T05:00:00.000+08:00"),
], ids=["end", "start", "both", "an-hour-late"])
def test_a_range_off_the_start_of_a_day_at_either_end_is_refused(
        store, starts, ends):
    run(store, *SAID)
    with pytest.raises(WriteRefusedError, match="episodes_range_on_days"):
        run(store, episode(1, starts=starts, ends=ends))
    with pytest.raises(WriteRefusedError, match="events_range_on_days"):
        run(store, event(1, starts=starts, ends=ends))


def test_a_moment_is_one_instant_whatever_offsets_write_it(store):
    # Noon in Singapore is four in the morning in London: one instant, so
    # a moment, which lies on the start of no day and need not.
    run(store, *SAID,
        episode(1, starts=TIME, ends="2026-12-07T04:00:00.000+00:00"),
        event(1, starts="2026-12-07T04:00:00.000+00:00", ends=TIME,
              first_day="2026-12-07"))
    assert store.inspect("SELECT start_instant = end_instant FROM episodes "
                         "UNION ALL SELECT start_instant = end_instant "
                         "FROM events") == [(1,), (1,)]


def test_a_time_before_the_hour_a_day_starts_belongs_to_the_day_before(
        store):
    run(store, *SAID, episode(1, starts="2026-12-08T02:30:00.000+08:00",
                              first_day="2026-12-07"),
        event(1, starts="2026-12-08T03:59:59.999+08:00",
              first_day="2026-12-07"))
    with pytest.raises(WriteRefusedError, match="episodes_period_finest"):
        run(store, episode(2, starts=TUESDAY, first_day="2026-12-07"))


def days(first, last):
    """The range of the days from first to last, each an ISO date, a day
    starting at four in Singapore."""
    return f"{first}T04:00:00.000+08:00", f"{last}T04:00:00.000+08:00"


@pytest.mark.parametrize("starts, ends, period, first_day, taken", [
    # A moment belongs to its day, and to no coarser period that holds it.
    ("2026-12-14T03:00:00.000+08:00", None, "day", "2026-12-13", True),
    ("2026-12-13T12:00:00.000+08:00", None, "week", "2026-12-07", False),
    ("2026-12-31T12:00:00.000+08:00", None, "month", "2026-12-07", False),
    # A week from Monday to Sunday holds the days that share its Monday.
    (*days("2026-12-07", "2026-12-14"), "week", "2026-12-07", True),
    (*days("2026-12-05", "2026-12-07"), "week", "2026-11-30", True),
    (*days("2026-12-05", "2026-12-07"), "day", "2026-12-05", False),
    (*days("2026-12-05", "2026-12-07"), "month", "2026-12-07", False),
    (*days("2026-12-05", "2026-12-07"), "month", "2026-11-02", False),
    # The calendar's month holds days of two weeks in it, and its year
    # days of two months, or those of no one year, from the first.
    (*days("2026-12-13", "2026-12-15"), "month", "2026-12-07", True),
    (*days("2026-12-13", "2026-12-15"), "week", "2026-12-07", False),
    (*days("2026-12-01", "2027-01-01"), "month", "2026-12-07", True),
    (*days("2026-12-01", "2027-01-01"), "year", "2026-01-05", False),
    (*days("2026-11-29", "2026-12-03"), "year", "2026-01-05", True),
    (*days("2026-11-29", "2026-12-03"), "month", "2026-11-02", False),
    (*days("2026-12-24", "2027-01-04"), "year", "2026-01-05", True),
    (*days("2026-12-24", "2027-01-04"), "year", "2027-01-04", False),
])
def test_a_period_is_the_finest_that_contains_the_days_of_the_range(
        store, starts, ends, period, first_day, taken):
    run(store, *SAID)
    for row, rule in ((episode, "episodes_period_finest"),
                      (event, "events_period_finest")):
        statement = row(1, starts=starts, ends=ends, period=period,
                        first_day=first_day)
        if taken:
            run(store, statement)
        else:
            with pytest.raises(WriteRefusedError, match=rf"\({rule}\)$"):
                run(store, statement)


@pytest.mark.parametrize("row, rule", [
    (episode(1, starts=YEAR_1, first_day="0000-12-31"),
     "episodes_period_first_day"),
    (event(1, starts=YEAR_1, first_day="0000-12-31"),
     "events_period_first_day"),
], ids=["episode", "event"])
def test_a_day_that_follows_from_a_time_is_still_a_date_from_the_year_1(
        store, row, rule):
    # Before the hour a day starts on the first day of the year 1, the day
    # that holds the time is in the year 0, which no reader takes.
    run(store, *SAID)
    with pytest.raises(WriteRefusedError, match=rf"\({rule}\)$"):
        run(store, row)


def test_the_days_follow_the_hour_set_before_anything_holds_a_day(store):
    run(store, "UPDATE settings SET day_start_hour = 0", *SAID,
        episode(1, starts="2026-12-08T02:30:00.000+08:00",
                first_day="2026-12-08"),
        episode(2, starts="2026-12-08T00:00:00.000+08:00",
                ends="2026-12-09T00:00:00.000+08:00", first_day="2026-12-08"))
    with pytest.raises(WriteRefusedError, match="episodes_range_on_days"):
        run(store, episode(3, starts=TUESDAY, ends=WEDNESDAY,
                           first_day="2026-12-08"))


@pytest.mark.parametrize("setup", [
    (TASK, event(1)), (TASK, SUMMARY),
    (TASK, "UPDATE tasks SET state = 'running'")],
    ids=["event", "summary", "running-task"])
def test_the_hour_a_day_starts_is_kept_once_a_day_is_held_or_a_task_runs(
        store, setup):
    run(store, *setup)
    with pytest.raises(WriteRefusedError, match="settings_day_start_kept"):
        run(store, "UPDATE settings SET day_start_hour = 0")
    run(store, "UPDATE settings SET day_start_hour = 4")


def test_the_hour_changes_while_tasks_wait_and_nothing_holds_a_day(store):
    run(store, TASK, "UPDATE tasks SET state = 'done'", TASK,
        "UPDATE settings SET day_start_hour = 6")
    assert store.inspect("SELECT day_start_hour FROM settings") == [(6,)]


@pytest.mark.parametrize("statement, rule", [
    ("INSERT INTO messages (session, time, sender, text) VALUES "
     "('s1', '0000-06-01T12:00:00.000+00:00', 'user', 'Hi.')",
     "messages_time"),
    (summary(first_day="'0000-01-03'"), "summaries_first_day"),
], ids=["time", "date"])
def test_a_time_or_a_date_in_the_year_0_which_no_reader_takes_is_refused(
        store, statement, rule):
    run(store, TASK)
    with pytest.raises(WriteRefusedError, match=rf"\({rule}\)$"):
        run(store, statement)


@pytest.mark.parametrize("name_key", [" ada", "ada ", "", "ada\t"])
def test_an_untrimmed_or_empty_key_is_refused(store, name_key):
    with pytest.raises(WriteRefusedError, match=r"\(entities_name_key\)"):
        run(store, "INSERT INTO entities (name, name_key) "
                   f"VALUES ('Ada', '{name_key}')")


def test_a_key_may_hold_letters_beyond_ascii_in_any_case(store):
    # The database checks ASCII alone; a folded key is logic's.
    run(store, "INSERT INTO entities (name, name_key) "
               "VALUES ('Élodie', 'Élodie')")


def test_a_replacement_from_a_row_replaced_already_is_refused(store):
    run(store, *REPLACED, episode(3, "correction"))
    with pytest.raises(WriteRefusedError, match="episodes_replaced_once"):
        run(store, "UPDATE episodes SET replaces = 1 WHERE id = 3")
    run(store, event(1), event(2, replaces="1"))
    with pytest.raises(WriteRefusedError, match="events_replaced_once"):
        run(store, event(3, replaces="1"))


def test_a_replacing_row_inserted_by_replace_is_refused_as_a_deletion(store):
    run(store, MESSAGE)
    with pytest.raises(WriteRefusedError, match="messages_not_deleted"):
        run(store, "INSERT OR REPLACE INTO messages (id, session, time, "
                   f"sender, text) VALUES (1, 's1', '{TIME}', 'user', 'X.')")


def test_a_pattern_is_taken_after_its_episodes_and_marked_once(store):
    run(store, *PATTERN)
    run(store, "UPDATE patterns SET replaced_by = 3")
    assert store.inspect("SELECT id, entity, week, task, replaced_by "
                         "FROM patterns") == [(1, 1, "2026-12-07", 1, 3)]
    assert store.inspect("SELECT pattern, episode FROM pattern_episodes") \
        == [(1, 1), (1, 2)]


def test_episodes_written_for_a_pattern_that_never_comes_are_refused(store):
    # The reference to the pattern is checked as the unit commits.
    run(store, *TWO_DAYS)
    before = rows(store)
    with pytest.raises(WriteRefusedError) as refused:
        run(store, "INSERT INTO pattern_episodes VALUES (1, 1), (1, 2)")
    assert str(refused.value) == \
        "every reference names a row that exists (references_exist)"
    assert rows(store) == before


def test_a_pattern_whose_id_is_not_given_finds_no_episode_and_is_refused(
        store):
    run(store, *TWO_DAYS)
    with pytest.raises(WriteRefusedError, match=r"\(patterns_two_days\)$"):
        run(store, "INSERT INTO pattern_episodes VALUES (1, 1), (1, 2)",
            "INSERT INTO patterns (entity, week, text, written, task) "
            f"VALUES (1, '2026-12-07', 'Ada sang twice.', '{TIME}', 1)")


def test_a_pattern_rewritten_by_replace_is_refused_as_a_deletion(store):
    run(store, *PATTERN)
    before = rows(store)
    with pytest.raises(WriteRefusedError,
                       match=r"\(patterns_not_deleted\)$"):
        run(store, "INSERT OR REPLACE INTO patterns (id, entity, week, "
                   "text, written, task) VALUES (1, 2, '2026-12-07', "
                   f"'Theo sang.', '{TIME}', 1)")
    # A row of its episodes written again is refused before it could
    # delete the one it conflicts with: the pattern takes no episode now.
    with pytest.raises(WriteRefusedError,
                       match=r"\(pattern_episodes_with_pattern\)$"):
        run(store, "INSERT OR REPLACE INTO pattern_episodes VALUES (1, 1)")
    assert rows(store) == before


def test_a_task_rewritten_by_replace_is_refused_as_a_deletion(store):
    # A replacement deletes the row it conflicts with and inserts another,
    # so no trigger of an update sees the task's fixed fields change, and
    # its child would be left outside its parent's consolidation.
    run(store, MESSAGE, CONSOLIDATION, task("consolidation", "1"),
        task("consolidation, parent", "1, 1"))
    before = store.inspect("SELECT * FROM tasks")
    with pytest.raises(WriteRefusedError, match=r"\(tasks_not_deleted\)$"):
        run(store, "INSERT OR REPLACE INTO tasks (id, kind, input, created) "
                   f"VALUES (1, 'decide', '[1]', '{TIME}')")
    assert store.inspect("SELECT * FROM tasks") == before


# Two tasks, three entities, the first two made by the first task and the
# third named by the host, and the relationship of the first two.
OWNERS = (TASK, TASK,
          "INSERT INTO entities (id, name, name_key, task) VALUES "
          "(1, 'Ada Lovelace', 'ada lovelace', 1), (2, 'Theo', 'theo', 1), "
          "(3, 'Moss', 'moss', NULL)",
          "INSERT INTO relationships (entity_a, entity_b, task) "
          "VALUES (1, 2, 1)")


@pytest.mark.parametrize("statement, rule", [
    ("DELETE FROM entities WHERE id = 3", "entities_not_deleted"),
    ("REPLACE INTO entities (id, name, name_key, task) "
     "VALUES (1, 'Ada', 'ada', 2)", "entities_not_deleted"),
    ("UPDATE OR REPLACE entities SET name_key = 'moss' WHERE id = 2",
     "entities_not_deleted"),
    ("INSERT INTO entities (id, name, name_key) VALUES (1, 'Ada', 'ada') "
     "ON CONFLICT (id) DO UPDATE SET task = 2", "entities_fixed"),
    ("INSERT INTO entities (name, name_key) VALUES ('Ada', 'ada lovelace') "
     "ON CONFLICT (name_key) DO UPDATE SET task = NULL", "entities_fixed"),
    ("UPDATE entities SET task = 2 WHERE id = 1", "entities_fixed"),
    ("UPDATE entities SET task = 1 WHERE id = 3", "entities_fixed"),
    ("UPDATE entities SET id = 9 WHERE id = 3", "entities_fixed"),
    ("DELETE FROM relationships", "relationships_not_deleted"),
    ("REPLACE INTO relationships (entity_a, entity_b, task) "
     "VALUES (1, 2, 2)", "relationships_not_deleted"),
    ("INSERT INTO relationships (entity_a, entity_b) VALUES (1, 2) "
     "ON CONFLICT (entity_a, entity_b) DO UPDATE SET task = 2",
     "relationships_fixed"),
    ("UPDATE relationships SET entity_b = 3", "relationships_fixed"),
    ("UPDATE relationships SET entity_a = 2, entity_b = 3",
     "relationships_fixed"),
    ("UPDATE relationships SET task = NULL", "relationships_fixed"),
    ("UPDATE relationships SET id = 9", "relationships_fixed"),
], ids=["entity-delete", "entity-replace", "entity-update-or-replace",
        "entity-upsert-id", "entity-upsert-key", "entity-task",
        "entity-task-given", "entity-id", "relationship-delete",
        "relationship-replace", "relationship-upsert", "relationship-pair",
        "relationship-both", "relationship-task", "relationship-id"])
def test_an_owner_is_never_deleted_and_its_task_and_pair_never_change(
        store, statement, rule):
    run(store, *OWNERS)
    before = rows(store)
    with pytest.raises(WriteRefusedError) as refused:
        run(store, statement)
    assert str(refused.value) == f"{schema.RULES[rule]} ({rule})"
    assert rows(store) == before


# The reasons of the constraints SQLite words itself.


@pytest.mark.parametrize("setup, statement", [
    ((TASK,), "INSERT INTO tasks (id, kind, input, created) "
              f"VALUES (1, 'decide', '{{}}', '{TIME}')"),
    ((MESSAGE,), "INSERT INTO messages (id, session, time, sender, text) "
                 f"VALUES (1, 's2', '{TIME}', 'user', 'Again.')"),
    ((ENTITIES,), "INSERT INTO entities (id, name, name_key) "
                  "VALUES (1, 'Moss', 'moss')"),
    ((TASK, SUMMARY), "INSERT INTO summaries (id, kind, first_day, text, "
                      f"written, task) VALUES (1, 'day', '2026-12-08', "
                      f"'Moss.', '{TIME}', 1)"),
], ids=["task", "message", "entity", "summary"])
def test_a_clash_of_ids_names_its_rule(store, setup, statement):
    run(store, *setup)
    with pytest.raises(WriteRefusedError) as refused:
        run(store, statement)
    assert str(refused.value) == \
        "a row's id is held by no other row of its table (ids_once)"



@pytest.mark.parametrize("statement, reason", [
    ("INSERT INTO messages (session, time, text) "
     f"VALUES ('s1', '{TIME}', 'Ottoline.')",
     "a row of messages gives its sender (messages_sender_given)"),
    ("INSERT INTO tasks (kind, input, created, attempts) "
     f"VALUES ('extract', '{{}}', '{TIME}', 'Ottoline')",
     "tasks.attempts holds a value of the type integer "
     "(tasks_attempts_type)"),
    ("INSERT INTO relationships (entity_a, entity_b) VALUES (8, 9)",
     "every reference names a row that exists (references_exist)"),
    ("INSERT INTO episodes (starts, ends, period_kind, period_first_day, "
     f"sentence, kind, task) VALUES ('{TIME}', '{TIME}', 'day', '{DAY}', "
     "'Ottoline sang.', 'happening', 1)",
     "a row of episodes gives its message (episodes_message_given)"),
    ("INSERT INTO events (starts, period_kind, period_first_day, text, task) "
     f"VALUES ('{TIME}', 'day', '{DAY}', 'Ottoline sang.', 1)",
     "a row of events gives its ends (events_ends_given)"),
    ("INSERT INTO settings (id) VALUES (1)",
     "the settings are one row, whose id is 1 (settings_one_row)"),
])
def test_sqlites_own_refusals_name_the_rule_and_hold_no_value(
        store, statement, reason):
    with pytest.raises(WriteRefusedError) as refused:
        run(store, statement)
    assert str(refused.value) == reason
