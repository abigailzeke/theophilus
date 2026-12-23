"""The dashboard's own file (theophilus.dashboard_file): what the user has
chosen to show and to hide, kept beside the settings, written whole; and
each thing in its place that counts as no choice made."""

import json
import os
import stat
import threading

import pytest

from theophilus.dashboard import ChoiceRefused
from theophilus.dashboard_file import (
    CANNOT_READ,
    FILE_NAME,
    LIMIT,
    NEWER_VERSION,
    NOT_CHOICES,
    Chosen,
    DashboardFile,
)
from theophilus.whole_file import NOT_A_FILE, TOO_LARGE


@pytest.fixture
def kept(tmp_path):
    return DashboardFile(tmp_path)


def test_a_missing_file_is_no_choice_made_and_no_fault(kept):
    assert kept.read() == Chosen({}, None)
    assert not kept.path.exists()


def test_what_is_chosen_is_read_back_by_another_start(kept, tmp_path):
    kept.show("memory", False)
    kept.show("account:claude.ai Example Mail", True)
    kept.show("memory", True)
    assert DashboardFile(tmp_path).read() == Chosen(
        {"memory": True, "account:claude.ai Example Mail": True})
    assert json.loads((tmp_path / FILE_NAME).read_text()) == {
        "version": 1, "shown": {"memory": True,
                                "account:claude.ai Example Mail": True}}


def test_the_file_is_its_owners_alone_and_nothing_is_left_beside_it(
        kept, tmp_path):
    kept.show("memory", False)
    assert stat.S_IMODE(os.stat(kept.path).st_mode) == 0o600
    assert os.listdir(tmp_path) == [FILE_NAME]


def test_what_a_write_cut_off_left_is_replaced_by_the_next(kept, tmp_path):
    (tmp_path / f".{FILE_NAME}.new").write_text('{"version": 1, "sho')
    assert kept.read() == Chosen()
    kept.show("memory", False)
    assert os.listdir(tmp_path) == [FILE_NAME]
    assert kept.read().shown == {"memory": False}


def test_a_write_that_fails_leaves_the_file_as_it_was(kept, tmp_path,
                                                      monkeypatch):
    kept.show("memory", False)

    def full(*given):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    with pytest.raises(OSError):
        kept.show("memory", True)
    monkeypatch.undo()
    assert kept.read().shown == {"memory": False}
    assert os.listdir(tmp_path) == [FILE_NAME]


def test_a_folder_that_cannot_be_flushed_after_it_fails_no_write(
        kept, monkeypatch):
    flushed = os.fsync

    def fails_for_a_folder(descriptor):
        if stat.S_ISDIR(os.fstat(descriptor).st_mode):
            raise OSError(5, "Input/output error")
        flushed(descriptor)
    monkeypatch.setattr(os, "fsync", fails_for_a_folder)
    kept.show("memory", False)
    assert kept.read().shown == {"memory": False}


def test_choices_made_at_once_are_all_kept(kept):
    panels = [f"connection:server-{at}" for at in range(24)]
    makers = [threading.Thread(target=kept.show, args=(panel, True))
              for panel in panels]
    for maker in makers:
        maker.start()
    for maker in makers:
        maker.join()
    assert kept.read().shown == dict.fromkeys(panels, True)


def test_a_member_this_version_does_not_know_is_kept_by_a_write(kept):
    kept.path.write_text(json.dumps({"version": 1, "shown": {"usage": False},
                                     "interval": 15}))
    kept.show("memory", False)
    assert json.loads(kept.path.read_text()) == {
        "version": 1, "shown": {"usage": False, "memory": False},
        "interval": 15}


@pytest.mark.parametrize("text", [
    b"", b"{", b"[]", b"null", b"\xff\xfe", b"[" * 200_000,
    b'{"shown": {}}', b'{"version": 0, "shown": {}}', b'{"version": 1}',
    b'{"version": "2", "shown": {}}', b'{"version": true}',
    b'{"version": 1, "shown": []}', b'{"version": 1, "shown": {"a": 1}}',
    b'{"version": 1, "shown": {"a": null}}'],
    ids=lambda text: text[:40].decode("latin-1"))
def test_a_file_that_holds_no_choices_counts_as_none_and_is_written_over(
        kept, text):
    kept.path.write_bytes(text)
    assert kept.read() == Chosen({}, NOT_CHOICES)
    assert kept.path.read_bytes() == text
    kept.show("memory", False)
    assert kept.read() == Chosen({"memory": False})


def test_a_file_too_large_counts_as_none(kept):
    kept.path.write_bytes(b" " * (LIMIT + 1))
    assert kept.read() == Chosen({}, TOO_LARGE)


def test_a_link_is_not_followed_and_is_replaced(kept, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.write_text('{"version": 1, "shown": {"memory": false}}')
    kept.path.symlink_to(elsewhere)
    assert kept.read() == Chosen({}, NOT_A_FILE)
    kept.show("usage", False)
    assert kept.read().shown == {"usage": False}
    assert not kept.path.is_symlink()
    assert "memory" in elsewhere.read_text()


@pytest.mark.parametrize("make", [os.mkdir, os.mkfifo],
                         ids=["folder", "fifo"])
def test_a_thing_that_is_no_file_counts_as_none_and_holds_nobody(kept, make):
    make(kept.path)
    assert kept.read() == Chosen({}, NOT_A_FILE)


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads every file")
def test_a_file_that_cannot_be_opened_counts_as_none(kept):
    kept.show("memory", False)
    os.chmod(kept.path, 0)
    assert kept.read() == Chosen({}, CANNOT_READ)


# A file that is whole and cannot be read here is never written over.


def test_a_read_that_fails_once_erases_no_choice(kept, monkeypatch):
    kept.show("memory", False)
    kept.show("usage", False)
    opening = os.open

    def too_many(path, flags, *given, **named):
        if path == kept.path:
            raise OSError(24, "Too many open files")
        return opening(path, flags, *given, **named)
    monkeypatch.setattr(os, "open", too_many)
    assert kept.read() == Chosen({}, CANNOT_READ)
    with pytest.raises(OSError, match="Too many open files"):
        kept.show("files", False)
    monkeypatch.undo()
    assert kept.read() == Chosen({"memory": False, "usage": False})


@pytest.mark.parametrize("text", [
    b'{"version": 2, "shown": {"memory": false}, "interval": 15}',
    b'{"version": 3, "panels": ["of another shape"]}'],
    ids=["one member more", "another shape"])
def test_a_file_of_a_newer_version_is_no_choice_here_and_is_kept(kept, text):
    kept.path.write_bytes(text)
    assert kept.read() == Chosen({}, NEWER_VERSION)
    with pytest.raises(ChoiceRefused) as refused:
        kept.show("memory", True)
    assert refused.value.reason == NEWER_VERSION
    assert kept.path.read_bytes() == text
    assert os.listdir(kept.path.parent) == [FILE_NAME]
