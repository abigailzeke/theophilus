"""retrieve by words: any word matches, stemmed and with its accents folded,
each word quoted, so that nothing the index would read as its own syntax is
read as more than words; a word written with marks or joiners inside it is
one word. The four indexes, entities, relationships, events and episodes,
are each ranked on their own, and a page is shared among them one row to
each in turn, entities first, then given source by source. The indexes
are kept in step with every write, and encrypted with the rest."""

import pytest
from retrieval_support import (  # noqa: F401
    NEIGHBOURS_TEXT,
    change,
    counts,
    crowd,
    ids,
    meet,
    page_through,
    profile,
    read,
    world,
)

from mindpalace.logic.update import written_out


def test_words_find_entities_then_relationships_then_events_then_episodes(
        world):
    assert ids(world.palace.retrieve(words="Marta bakery")) == [
        "entity:3", "relationship:2",
        # Each source in its own rank: the row that holds both words
        # first.
        f"event:{world.bakery_event}", f"event:{world.met_event}",
        f"episode:{world.bakery}", f"episode:{world.met}"]


def test_an_entity_or_a_relationship_found_by_words_comes_whole(world):
    entity, relationship = world.palace.retrieve(words="Orchard Mill")[:2]
    # The profile shows what the row was found by.
    assert entity.id == "entity:3" and entity.text.endswith(
        "- Marta Kovač runs the bakery on Mill Lane.\n\n## State\n\nNothing "
        "recorded.\n\n## Essence\n\nNothing recorded.")
    assert relationship.text == (
        "Jonah Price [2] and Marta Kovač [3] — Neighbours on Orchard Row."
        f"\n\n{NEIGHBOURS_TEXT}")


def test_each_source_is_ranked_on_its_own(world):
    [best], _ = crowd(world.palace, ["Jonah Price sang about the bakery, the "
                                     "bakery and the bakery."])
    found = world.palace.retrieve(words="bakery")
    assert [row.id for row in found if row.kind == "episode"] == [
        f"episode:{best}", f"episode:{world.bakery}"]
    # The entity ranks first in its own source, though the episode holds
    # the word more often.
    assert found[0].id == "entity:3"


def test_rows_of_equal_rank_come_by_id(palace):
    found, _ = crowd(palace, ["Jonah Price saw a heron.",
                              "Jonah Price saw a robin.",
                              "Jonah Price saw a finch."])
    assert ids(palace.retrieve(words="saw")) == [
        f"episode:{id}" for id in sorted(found)]


WORDS = [
    # Stemmed, and with accents folded.
    ("running", ["entity:3", "event:2", "episode:5"]),
    ("Bakeries", ["entity:3", "event:2", "episode:5"]),
    ("Kovač", ["entity:3", "relationship:2", "event:2", "event:1",
               "episode:4", "episode:5"]),
    # Any word: one the memory does not hold takes nothing away.
    ("zebra Orchard", ["relationship:2"]),
    # An entity by its name, its other name and its index line, and a
    # relationship by its index line.
    ("Quill", ["entity:1"]),
    ("market", ["entity:4"]),
    ("home", ["relationship:3"]),
    ("lunch", ["episode:1"]),
    # Never part of a word, a word said only in a message, or a word that
    # stems otherwise.
    ("Fen", []), ("bak", []), ("Kov", []), ("evening", []), ("bread", []),
    ("baker", []),
]


def test_words_that_the_search_must_and_must_not_match(world):
    for words, found in WORDS:
        assert ids(world.palace.retrieve(words=words)) == found, words
    # An accent folded finds what the accent written finds.
    assert ids(world.palace.retrieve(words="KOVAC")) == ids(
        world.palace.retrieve(words="Kovač"))


SYNTAX = ["NOT Leeds", "Leeds*", '"Leeds', 'Leeds"', "sentence:Leeds",
          "{sentence}: Leeds", "NEAR(Leeds)", "Leeds OR", "AND Leeds",
          "-Leeds", "+Leeds", "^Leeds", "(Leeds", "Leeds)", "((( Leeds",
          "Leeds + York", "Leeds AND NOT York", "rank:Leeds",
          "episodes_fts:Leeds", "Leeds\x00", "'Leeds'",
          "Leeds;DROP TABLE episodes", "L*eeds Leeds", "Leeds\x00\"OR",
          '"" Leeds ""']


def test_the_indexs_own_syntax_is_read_as_words(palace):
    [leeds], _ = crowd(palace, ["Jonah Price drove to Leeds."])
    for words in SYNTAX:
        assert ids(palace.retrieve(words=words)) == [f"episode:{leeds}"], \
            words


@pytest.mark.parametrize("word, other", [
    # A vowel sign or a virama inside a Devanagari or a Thai word, and a
    # zero-width non-joiner inside a Persian one, are not letters, but are
    # no end of the word.
    ("हिन्दी", "ह"), ("किताब", "क"), ("สวัสดี", "สว"), ("می‌خواهم", "می"),
    ("café", "e")])
def test_a_word_written_with_marks_inside_it_is_one_word(palace, word, other):
    [holds, part], _ = crowd(palace, [f"Jonah Price wrote {word} on a card.",
                                      f"Jonah Price wrote {other} on a tag."])
    assert ids(palace.retrieve(words=word)) == [f"episode:{holds}"]
    assert f"episode:{part}" in ids(palace.retrieve(words=other))


def test_words_in_other_scripts(palace):
    found, _ = crowd(palace, [
        "Jonah Price learned the word καλημέρα.",
        "Jonah Price wrote 東京 on a postcard.",
        "Jonah Price read a sign that said Добро пожаловать.",
        "Jonah Price saw the word مرحبا on a shop sign."])
    greek, japanese, russian, arabic = found
    assert ids(palace.retrieve(words="καλημέρα")) == [f"episode:{greek}"]
    assert ids(palace.retrieve(words="ΚΑΛΗΜΈΡΑ")) == [f"episode:{greek}"]
    assert ids(palace.retrieve(words="東京")) == [f"episode:{japanese}"]
    assert ids(palace.retrieve(words="ДОБРО")) == [f"episode:{russian}"]
    assert ids(palace.retrieve(words="مرحبا")) == [f"episode:{arabic}"]
    # Found, or refused as holding no word, and never an error of the
    # store.
    for words in ("𝔍𝔬𝔫𝔞𝔥", "🍎", "👩🏽‍💻 Leeds", "Ω≈ç√∫", "ﷺ", "ᚠᛇᚻ",
                  "‮Leeds", "___", "_"):
        try:
            assert isinstance(palace.retrieve(words=words), list), words
        except ValueError as refused:
            assert str(refused).startswith("words holds no word"), words


def test_the_rows_are_shared_so_no_source_crowds_out_the_others(palace):
    crowd(palace, [f"Jonah Price lit lantern {n}." for n in range(40)],
          events=True)
    meet(palace, [(f"Lantern {n}", [], "A shop sign by the canal.")
                  for n in range(3)])
    pages = [[row for row in page if row.kind != "more"]
             for page in page_through(palace, {"words": "lantern"})]
    # One row to each source in turn: the three entities, no relationship,
    # then the events and the episodes share the rest, 29 rows and a more
    # row a page, and the last page whole.
    assert [counts(page) for page in pages] == [
        {"entity": 3, "event": 13, "episode": 13},
        {"event": 15, "episode": 14}, {"event": 12, "episode": 13}]
    order = ["entity", "relationship", "event", "episode"]
    for page in pages:
        kinds = [row.kind for row in page]
        assert kinds == sorted(kinds, key=order.index)
    every = read([pages[0], pages[1], pages[2]])
    assert len(every) == len(set(every)) == 83


def test_the_indexes_follow_every_write(world):
    palace = world.palace
    assert "entity:3" in ids(palace.retrieve(words="Mill"))
    assert palace.retrieve(words="bread") == []
    # Marta Kovač's profile is rewritten whole, through the door.
    rewritten = profile(facts=["Marta Kovač sells bread at the Saturday "
                               "market."],
                        index_line="Jonah Price's neighbour, a baker.")
    event = change(palace, "Marta Kovač", "Marta Kovač started selling "
                   "bread at the Saturday market.", rewritten)
    found = palace.retrieve(words="bread")
    assert ids(found)[:2] == ["entity:3", f"event:{event}"]
    assert found[0].text.endswith(written_out(rewritten, False))
    # The words of the profile it replaced find the entity no longer; its
    # other name still does.
    assert "entity:3" not in ids(palace.retrieve(words="Mill"))
    assert "entity:3" in ids(palace.retrieve(words="Marta"))


def test_the_indexes_are_encrypted_with_the_rest(palace, directory):
    crowd(palace, ["Jonah Price saw a quokka on the quayside."], events=True)
    assert len(palace.retrieve(words="quokka")) == 2
    for path in directory.iterdir():
        content = path.read_bytes()
        for word in ("quokka", "QUOKKA", "quayside"):
            assert word.encode() not in content, path.name
            assert word.encode("utf-16-le") not in content, path.name
