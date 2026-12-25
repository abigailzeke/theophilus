"""The edit of a text by its passages.

Each edit puts its new in the place of its old, a passage that is in the text
exactly once: two places that overlap are two. An empty new takes the passage
out. The edits are made in their order, each on what the one before it left,
and one that cannot be made refuses them all."""

from collections.abc import Iterable, Mapping, Sequence

from hudson.core.tool import Refused

_NONE_MADE = "None of the edits was made."


def edited(text: str, edits: Sequence[Mapping[str, str]]) -> str:
    """The text once all the edits, each an old and a new, were made. Raises
    Refused, which names the edit, for the first that cannot be."""
    return edited_at(text, enumerate(edits))


def edited_at(text: str, edits: Iterable[tuple[int, Mapping[str, str]]]
              ) -> str:
    """The same, of those edits among others that are the text's, each with
    its place among them all."""
    for place, edit in edits:
        old, start = edit["old"], text.find(edit["old"])
        if start < 0:
            raise Refused(f"edits[{place}].old is not in the text as the "
                          f"edits before it leave it. Read the text, and "
                          f"give a passage of it word for word. {_NONE_MADE}")
        if text.find(old, start + 1) >= 0:
            raise Refused(f"edits[{place}].old is in the text more than "
                          f"once. Give more of the words round it, so that "
                          f"it is there once. {_NONE_MADE}")
        text = text[:start] + edit["new"] + text[start + len(old):]
    return text
