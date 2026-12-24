"""Every case in which a file of the user's could be removed, on the whole
path: Theophilus on a temporary directory, with files sent before a copy of
its data was taken and since, and some never sent; then the memory or the
conversation's record gone, emptied, or an older one put back; and a start
two days later, when all of them are old. Only a file that was never sent
with a message is ever removed, and whatever file the App lists is served."""

import json
import shutil
from datetime import datetime, timedelta
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from clocks import running_from
from files_support import MARKDOWN
from test_composition import placed
from test_composition import started  # noqa: F401
from test_composition_conversation import (
    holding,
    key_of,
    opened_anew,
    record_of,
)
from test_composition_files import call, send, upload
from theophilus.adapters.outbound.key_file import KeyFileSecretStore
from theophilus.adapters.outbound.mind_palace import MindPalaceMemory
from theophilus.composition import StartRefused
from theophilus.ports.memory import MemoryUnavailable, Message, Parties
from theophilus.user_settings import UserSettings

AT = datetime(2026, 12, 9, 12, 0).astimezone()


def palace_of(config):
    return config.memory_dir / "palace.db"


@pytest.fixture
def begin(started):  # noqa: F811
    def begin(config, at):
        return started(config, clock=running_from(at), runner=holding())
    return begin


@pytest.fixture
def used(tmp_path, begin):
    """A Theophilus used on two days and stopped: its configuration; its
    files by when each was uploaded and sent; and a copy of its data from
    between the two."""
    config = placed(tmp_path / "theo")
    config.settings_dir.mkdir(parents=True)
    UserSettings(config.settings_dir).save_names(Parties("Wren", "Ilse"))
    first = begin(config, AT)
    files = {name: upload(first, MARKDOWN + name.encode(), f"{name}.md")["id"]
             for name in ("sent before", "sent after", "never sent")}
    sent(first, files["sent before"])
    first.stop()
    copy = tmp_path / "copy"
    shutil.copytree(tmp_path / "theo", copy)
    second = begin(config, AT + timedelta(hours=2))
    sent(second, files["sent after"])
    for name in ("sent since", "never sent since"):
        files[name] = upload(second, MARKDOWN + name.encode(),
                             f"{name}.md")["id"]
    sent(second, files["sent since"])
    second.stop()
    return SimpleNamespace(config=config, files=files, older=placed(copy))


def sent(theophilus, file):
    status, streamed = send(theophilus, {"id": f"m-{file}", "text": "Here.",
                                         "files": [file]})
    assert status == 200 and streamed[-1][0] == "reply", streamed


def lying(used):
    """Which of the files lie in the Workspace, whole."""
    found = {path.stem: path.read_bytes() for path
             in (used.config.workspace / "uploads").rglob("[!.]*.md")}
    for name, id in used.files.items():
        assert found.get(id) in (None, MARKDOWN + name.encode())
    return {name for name, id in used.files.items() if id in found}


def listed(theophilus):
    """The files of every message the App is shown."""
    page = json.loads(call(theophilus, "GET", "/api/messages")[2])
    found = page["messages"]
    page = page["earlier"]
    while True:
        found += page["messages"]
        if page["before"] is None:
            return {file["id"] for message in found
                    for file in message["files"]}
        page = json.loads(call(theophilus, "GET", "/api/messages?before=" +
                               quote(page["before"], safe=""))[2])


def nothing(used):
    """All is whole."""


def memory_missing(used):
    palace_of(used.config).unlink()


def memory_empty(used):
    palace_of(used.config).write_bytes(b"")


def memory_folder_gone(used):
    shutil.rmtree(used.config.memory_dir)


def both_missing(used):
    memory_missing(used)
    record_missing(used)


def both_empty(used):
    memory_empty(used)
    record_of(used.config).write_bytes(b"")


def all_but_the_workspace_gone(used):
    for folder in (used.config.memory_dir, key_of(used.config).parent,
                   used.config.settings_dir):
        shutil.rmtree(folder, ignore_errors=True)


def older_memory(used):
    shutil.copy(palace_of(used.older), palace_of(used.config))


def older_record(used):
    shutil.copy(record_of(used.older), record_of(used.config))


def both_older(used):
    older_memory(used)
    older_record(used)


def all_but_the_workspace_older(used):
    all_but_the_workspace_gone(used)
    for folder in ("memory_dir", "settings_dir"):
        shutil.copytree(getattr(used.older, folder),
                        getattr(used.config, folder), dirs_exist_ok=True)
    shutil.copytree(key_of(used.older).parent, key_of(used.config).parent,
                    dirs_exist_ok=True)


def record_missing(used):
    record_of(used.config).unlink()


def older_memory_and_no_record(used):
    older_memory(used)
    record_missing(used)


def record_shut(used):
    used.config.conversation_key.unlink()


NEVER_SENT = {"never sent", "never sent since"}
SENT = {"sent before", "sent after", "sent since"}


# Each case, with what is removed, and which of the files the App lists.
@pytest.mark.parametrize("case, removed, shown", [
    (nothing, NEVER_SENT, SENT),
    (memory_missing, set(), SENT),
    (memory_empty, set(), SENT),
    (memory_folder_gone, set(), SENT),
    (both_missing, set(), set()),
    (both_empty, set(), set()),
    (all_but_the_workspace_gone, set(), set()),
    (older_memory, set(), SENT),
    # The older ones know of one file never sent, and of none sent since.
    (both_older, {"never sent"}, {"sent before"}),
    (all_but_the_workspace_older, {"never sent"}, {"sent before"}),
    (older_memory_and_no_record, {"never sent"}, {"sent before"}),
    (older_record, NEVER_SENT, SENT),
    (record_missing, NEVER_SENT, SENT),
    (record_shut, set(), None),
], ids=lambda given: given.__name__ if callable(given) else "")
def test_no_file_that_was_sent_is_removed_and_each_one_listed_is_served(
        used, begin, case, removed, shown):
    case(used)
    theophilus = begin(used.config, AT + timedelta(days=2))
    # As a day starts, too, and not at the start alone.
    theophilus.scheduler._forgetting()
    assert set(used.files) - lying(used) == removed
    if shown is None:
        return
    # A record that was gone is filled anew, by this start.
    assert theophilus.record.filled()
    found = listed(theophilus)
    assert found == {used.files[name] for name in shown}
    for id in found:
        assert call(theophilus, "GET", f"/api/files/{id}")[0] == 200


@pytest.mark.parametrize("gone", [memory_missing, memory_folder_gone])
def test_a_start_that_is_refused_removes_no_file(used, begin, gone):
    gone(used)
    record_shut(used)
    with pytest.raises((StartRefused, MemoryUnavailable)):
        begin(used.config, AT + timedelta(days=2))
    assert lying(used) == set(used.files)


def test_no_file_is_removed_while_the_record_is_behind(used, begin):
    """It lacks a message, and may not be written: once it may be, and is
    level, what was never sent is forgotten at the next start of a day."""
    palace = MindPalaceMemory(used.config.memory_dir,
                              KeyFileSecretStore(key_of(used.config)))
    palace.record_message(Message("s-more", AT + timedelta(hours=3), "agent",
                                  "One more."))
    palace.close()
    record_of(used.config).chmod(0o400)
    theophilus = begin(used.config, AT + timedelta(days=2))
    theophilus.scheduler._forgetting()
    assert lying(used) == set(used.files)
    record_of(used.config).chmod(0o600)
    opened_anew(theophilus)
    theophilus._bring_level()
    theophilus.scheduler._forgetting()
    assert set(used.files) - lying(used) == NEVER_SENT
