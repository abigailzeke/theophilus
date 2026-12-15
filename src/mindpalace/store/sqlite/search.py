"""Full-text search in SQLite's FTS5: the words a caller gives, quoted into
an expression, and the rows of one source ranked by BM25.

Each word is put inside double quotes, with every double quote it holds
doubled, so that FTS5 reads it as a string and nothing in it as its own
syntax: no operator, column filter, prefix, initial-token mark or
parenthesis. The index's tokenizer then divides the string as it divides
the text it indexes, so a word is matched whole, as a phrase of its parts,
stemmed and with its accents folded. A NUL would end FTS5's reading of the
expression, so it is given as a space, which the tokenizer reads as the
same divider between parts. The quoted words are joined by OR, so that any
of them matches.

Each source is ranked on its own, by BM25 over its own index: the best
score takes rank 1, each lower score the rank after the one above it, and
rows of equal score share a rank. The score itself never leaves the
adapter."""

from ..port import StatementError

# Each source by the table its rows are in, and whether a replaced row of
# it is left out.
_SOURCES = {
    "episode": ("episodes", True),
    "event": ("events", True),
    "entity": ("entities", False),
    "relationship": ("relationships", False),
}


def match_expression(words) -> str | None:
    """The FTS5 expression that matches a row holding any of the words, or
    None when there is no word. words are a collection of strings, and a
    string alone is not one. A word given twice is quoted once."""
    if isinstance(words, (str, bytes)):
        raise TypeError("words are a collection of strings")
    quoted = []
    for word in words:
        if not isinstance(word, str):
            raise TypeError("each word is a string")
        quoted.append(_quoted(word))
    if not quoted:
        return None
    return " OR ".join(dict.fromkeys(quoted))


def _quoted(word):
    """A word as an FTS5 string: inside double quotes, its own doubled."""
    return '"' + word.replace("\x00", " ").replace('"', '""') + '"'


def ranked_statement(source: str) -> str:
    """The statement that gives the ids and ranks of a source's rows that
    match :expression, with ids below :before when it is not NULL, by rank
    and then by id. The scores are taken before they are ranked, since FTS5
    gives a score only to the query that reads its index."""
    try:
        table, live = _SOURCES[source]
    except (KeyError, TypeError):
        raise StatementError("a source is an episode, an event, an entity "
                             "or a relationship") from None
    index = f"{table}_fts"
    replaced = f"AND {table}.replaced_by IS NULL" if live else ""
    return f"""WITH scored AS MATERIALIZED (
        SELECT {table}.id AS id, bm25({index}) AS score
        FROM {index} JOIN {table} ON {table}.id = {index}.rowid
        WHERE {index} MATCH :expression
          AND (:before IS NULL OR {table}.id < :before) {replaced})
    SELECT id, dense_rank() OVER (ORDER BY score) AS place
    FROM scored ORDER BY place, id"""
