"""Search, for every adapter: a source's rows that hold any of the words,
each word matched stemmed and with its accents folded; replaced episodes
and events left out; each source ranked on its own, a row holding more of
the words before one holding fewer, equal scores sharing a rank, each
lower score the rank after, and a tie given by id; ids below a bound; and
no word, no row."""

from datetime import date, datetime, timedelta, timezone

import pytest

from mindpalace.store.port import Match, Owner

SGT = timezone(timedelta(hours=8))
NOON = datetime(2026, 12, 7, 12, 0, tzinfo=SGT)
DAY = date(2026, 12, 7)

# Rows that hold none of the words searched for, so that no word is held
# by most of a source's rows.
FILLER = ("Moss slept late.", "The kettle boiled twice.",
          "Rain fell on Leith.", "Theo read a letter.",
          "Snow closed the pass.", "Bees left the hive.",
          "Ines painted a door.", "Marek fixed the clock.")


@pytest.fixture
def task(store):
    with store.write() as unit:
        return unit.add_task("extract", {}, NOON)


def episodes(store, task, *sentences, kind="happening"):
    """An episode of each sentence, each said in a message that holds
    it."""
    with store.write() as unit:
        return [unit.add_episode(
            NOON, NOON, ("day", DAY), sentence, kind,
            unit.add_message("s", NOON, "user", sentence, None, None), task,
            ()) for sentence in sentences]


def events(store, task, *texts):
    with store.write() as unit:
        return [unit.add_event(NOON, NOON, ("day", DAY), text, task)
                for text in texts]


def search(store, source, *words, before=None):
    with store.read() as unit:
        return unit.search(source, words, before)


def ids(matches):
    return [match.id for match in matches]


def test_a_word_matches_the_words_of_its_stem(store, task):
    runs, ran, running = episodes(store, task, "Ada runs the ferry.",
                                  "Ada ran home.", "Theo is running late.",
                                  *FILLER)[:3]
    assert ids(search(store, "episode", "run")) == [runs, running]
    assert ids(search(store, "episode", "runner")) == []
    assert ran not in ids(search(store, "episode", "running"))


def test_a_word_matches_with_its_accents_folded(store, task):
    accented, plain = episodes(store, task, "Ada drank at the café.",
                               "Theo opened a cafe.", *FILLER)[:2]
    assert set(ids(search(store, "episode", "cafe"))) == {accented, plain}
    assert set(ids(search(store, "episode", "café"))) == {accented, plain}
    assert set(ids(search(store, "episode", "CAFÉ"))) == {accented, plain}


def test_any_word_matches(store, task):
    harbour, lantern, neither = episodes(
        store, task, "Ada walked to the harbour.", "Theo lit a lantern.",
        "Moss baked bread.", *FILLER)[:3]
    found = ids(search(store, "episode", "harbour", "lantern", "quillback"))
    assert sorted(found) == [harbour, lantern]
    assert ids(search(store, "episode", "quillback")) == []


def test_a_replaced_episode_is_left_out(store, task):
    older, kept = episodes(store, task, "Ada sold the boat.",
                           "Theo sold the house.", *FILLER)[:2]
    [correction] = episodes(store, task, "Ada never sold the cart.",
                            kind="correction")
    with store.write() as unit:
        unit.replace_episode(correction, older)
    assert sorted(ids(search(store, "episode", "sold"))) == [kept, correction]


def test_a_replaced_event_is_left_out(store, task):
    older, kept = events(store, task, "Ada sold the boat.",
                         "Theo sold the house.", *FILLER)[:2]
    with store.write() as unit:
        replacing = unit.add_event(NOON, NOON, ("day", DAY),
                                   "Ada kept the boat and sold the cart.",
                                   task, older)
    assert sorted(ids(search(store, "event", "sold"))) == [kept, replacing]


def test_a_row_holding_more_of_the_words_is_ranked_before_one_holding_fewer(
        store, task):
    one, both = episodes(store, task, "harbour stone reef",
                         "harbour lantern reef", "quiet stone path",
                         "green hill path", *FILLER)[:2]
    assert search(store, "episode", "harbour", "lantern") == (
        Match(both, 1), Match(one, 2))


def test_equal_scores_share_a_rank_and_a_tie_is_given_by_id(store, task):
    # Rows that are the same score the same, however an adapter scores.
    first, second = episodes(store, task, "Ada sang a song.",
                             "Ada sang a song.", *FILLER)[:2]
    assert search(store, "episode", "sang") == (
        Match(first, 1), Match(second, 1))


def test_each_lower_score_takes_the_rank_after_the_one_above_it(store, task):
    # Two rows that hold both words, then two that hold one: the second
    # pair takes rank 2, with no rank left out after the first pair.
    both, one = (episodes(store, task, text, text)
                 for text in ("harbour lantern reef", "harbour stone reef"))
    episodes(store, task, "quiet stone path", "green hill path", *FILLER)
    assert search(store, "episode", "harbour", "lantern") == (
        Match(both[0], 1), Match(both[1], 1), Match(one[0], 2),
        Match(one[1], 2))


def test_each_source_is_ranked_on_its_own(store, task):
    [episode] = episodes(store, task, "Ada lit the lantern.")
    [event] = events(store, task, "Theo bought a lantern.")
    with store.write() as unit:
        entity = unit.add_entity("Lantern Hall", "lantern hall", (), "", None)
    assert search(store, "episode", "lantern") == (Match(episode, 1),)
    assert search(store, "event", "lantern") == (Match(event, 1),)
    assert search(store, "entity", "lantern") == (Match(entity, 1),)
    assert search(store, "relationship", "lantern") == ()


def test_an_entity_is_found_by_its_name_other_names_index_line_and_profile(
        store, task):
    with store.write() as unit:
        ottoline = unit.add_entity("Ottoline Brack", "ottoline brack",
                                   ["Otty", "O. Brack"], "A potter in Leith.",
                                   task)
        unit.add_entity("Moss", "moss", (), "The cat.", None)
        event = unit.add_event(NOON, NOON, ("day", DAY), "Otty fired a kiln.",
                               task)
        unit.write_profile(Owner("entity", ottoline), "Throws porcelain.",
                           "A potter in Leith.", NOON, event, task)
    for word in ("ottoline", "otty", "brack", "potter", "porcelain"):
        assert ids(search(store, "entity", word)) == [ottoline], word


def test_a_relationship_is_found_by_its_index_line_and_profile(store, task):
    with store.write() as unit:
        ada = unit.add_entity("Ada", "ada", (), "", None)
        theo = unit.add_entity("Theo", "theo", (), "", None)
        moss = unit.add_entity("Moss", "moss", (), "", None)
        pair = unit.add_relationship(ada, theo, task)
        unit.add_relationship(ada, moss, None)
        event = unit.add_event(NOON, NOON, ("day", DAY), "They sailed.", task)
        unit.write_profile(Owner("relationship", pair),
                           "They crew a ketch together.",
                           "Sailing partners on the Firth.", NOON, event,
                           task)
    for word in ("sailing", "firth", "ketch", "crew"):
        assert ids(search(store, "relationship", word)) == [pair], word


def test_an_owner_is_found_by_its_current_profile_alone(store, task):
    with store.write() as unit:
        ada = unit.add_entity("Ada", "ada", (), "", None)
        event = unit.add_event(NOON, NOON, ("day", DAY), "Ada moved.", task)
        unit.write_profile(Owner("entity", ada), "Lives in Lyon.",
                           "A glassblower.", NOON, event, task)
        unit.write_profile(Owner("entity", ada), "Lives in Porto.",
                           "A tiler.", NOON, event, task)
    assert ids(search(store, "entity", "porto")) == [ada]
    assert ids(search(store, "entity", "tiler")) == [ada]
    assert ids(search(store, "entity", "lyon")) == []
    assert ids(search(store, "entity", "glassblower")) == []


def test_with_a_bound_only_ids_below_it_are_found(store, task):
    rows = episodes(store, task, "Ada lit a lantern.", "Theo lit a lantern.",
                    "Moss saw a lantern.")
    assert sorted(ids(search(store, "episode", "lantern",
                             before=rows[2]))) == rows[:2]
    assert ids(search(store, "episode", "lantern", before=rows[0])) == []
    assert sorted(ids(search(store, "episode", "lantern",
                             before=2**70))) == rows


def test_no_word_finds_no_row(store, task):
    episodes(store, task, "Ada lit a lantern.")
    for source in ("episode", "event", "entity", "relationship"):
        assert search(store, source) == ()


def test_an_empty_record_finds_nothing(store):
    for source in ("episode", "event", "entity", "relationship"):
        assert search(store, source, "lantern") == ()
