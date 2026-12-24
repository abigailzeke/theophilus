"""The prompts of the memory's calls of a model: a template for each function,
in a text file named for it, in the folder prompts beside this module. In one,
{{name}} is a place where an input goes, and <name> opens a part that holds
some."""

import re
from pathlib import Path

_FOLDER = Path(__file__).parent / "prompts"

_PLACE = re.compile(r"\{\{(\w+)\}\}")


def _read(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


# The tags of every template, by their names, none of which may stand in what
# is put in one.
TAGS = tuple(sorted({tag for path in _FOLDER.glob("*.md")
                     for tag in re.findall(r"<(\w+)>", _read(path))}))


class Template:
    """The template of a function."""

    def __init__(self, function: str) -> None:
        self._text = _read(_FOLDER / f"{function}.md")

    def filled(self, **inputs: str) -> str:
        """The prompt, with each input in its place. All are put in at once,
        so that nothing which an input holds is taken for a place."""
        return _PLACE.sub(lambda place: inputs[place[1]], self._text)
