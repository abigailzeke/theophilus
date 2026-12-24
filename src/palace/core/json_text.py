"""JSON as the service writes every answer: with no white space, and with no
character escaped that JSON does not require. A result is measured on this
form, which is the one the client gives the model."""

import json
from typing import Any


def written(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False)


def size(value: Any) -> int:
    """The characters of a value as it is written."""
    return len(written(value))
