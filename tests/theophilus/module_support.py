"""Modules made up for a test: every ID, title, name and word is drawn at
random, so that no code can know one."""

import os


def drawn(letter="m"):
    """A word that nothing else has."""
    return f"{letter}{os.urandom(5).hex()}"


def entry_of(**members):
    """A module as modules.json lists one."""
    return {"id": drawn(), "title": f"The {drawn()}",
            "address": f"http://127.0.0.1:1/{drawn()}",
            "clients": f"/nowhere/{drawn()}", **members}
