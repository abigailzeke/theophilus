"""The dashboard's own file (theophilus.dashboard_file): what the user has
chosen to show and to hide, in what order and in what size, kept beside the
settings, written whole; and each thing in its place that counts as no
choice made."""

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


# The order.

MAIL = "account:claude.ai Example Mail"


def held(kept):
    return json.loads(kept.path.read_text())


def test_an_order_is_read_back_by_another_start_beside_what_is_shown(
        kept, tmp_path):
    kept.show("usage", False)
    kept.arrange([MAIL, "usage"])
    kept.arrange(["usage", MAIL, "memory"])
    assert DashboardFile(tmp_path).read() == Chosen(
        {"usage": False}, order=("usage", MAIL, "memory"))
    assert held(kept) == {"version": 1, "shown": {"usage": False},
                          "order": ["usage", MAIL, "memory"]}


def test_an_order_chosen_first_makes_a_file_every_version_reads(kept):
    # Without its shown, the file would count as no choice made.
    kept.arrange(["files", "memory"])
    assert held(kept) == {"version": 1, "shown": {},
                          "order": ["files", "memory"]}
    assert kept.read() == Chosen({}, order=("files", "memory"))


def test_each_choice_keeps_the_other_and_what_it_does_not_know(kept):
    kept.path.write_text(json.dumps({
        "version": 1, "shown": {"usage": False}, "interval": 15}))
    kept.arrange(["files"])
    kept.show("memory", False)
    assert held(kept) == {
        "version": 1, "shown": {"usage": False, "memory": False},
        "interval": 15, "order": ["files"]}


@pytest.mark.parametrize("order", [
    None, "memory", {"memory": 1}, ["memory", "memory"], ["memory", 3],
    ["memory", None], [["memory"]], 7], ids=repr)
def test_an_order_of_another_shape_is_none_and_what_is_shown_holds(kept,
                                                                   order):
    kept.path.write_text(json.dumps({
        "version": 1, "shown": {"usage": False}, "order": order}))
    assert kept.read() == Chosen({"usage": False})
    kept.show("memory", False)
    assert held(kept) == {
        "version": 1, "shown": {"usage": False, "memory": False},
        "order": order}
    kept.arrange(["memory"])
    assert kept.read() == Chosen({"usage": False, "memory": False},
                                 order=("memory",))


def test_an_order_of_another_shape_is_told_once_and_by_every_process(
        tmp_path):
    told = []
    for start in range(1, 3):
        kept = DashboardFile(tmp_path, order_ignored=lambda: told.append(1))
        kept.arrange(["memory"])
        assert kept.read().order == ("memory",) and len(told) == start - 1
        kept.path.write_text('{"version": 1, "shown": {}, "order": null}')
        for _ in range(3):
            # It is no failed read: what is shown holds, with no reason.
            assert kept.read() == Chosen({}, None, ())
        assert len(told) == start


@pytest.mark.parametrize("text", [
    None, '{"version": 1, "shown": {}}', '{"version": 1, "order": 3}',
    '{"version": 1, "shown": {}, "order": []}',
    '{"version": 2, "shown": {}, "order": 3}'], ids=str)
def test_no_order_and_a_file_that_counts_as_none_are_no_order_ignored(
        tmp_path, text):
    told = []
    kept = DashboardFile(tmp_path, order_ignored=lambda: told.append(1))
    if text is not None:
        kept.path.write_text(text)
    assert kept.read().order == () and told == []


def test_an_order_takes_an_id_of_any_length_as_a_tool_may_have(kept):
    order = (f"account:claude.ai {'x' * 300}", "account:two\nlines")
    kept.arrange(order)
    assert kept.read().order == order


def test_a_broken_file_is_replaced_by_an_order_as_by_any_choice(kept):
    kept.path.write_text('{"version": 1, "order": ["memory"]}')
    assert kept.read() == Chosen({}, NOT_CHOICES)
    kept.arrange(["usage"])
    assert held(kept) == {"version": 1, "shown": {}, "order": ["usage"]}


def test_choices_of_every_kind_made_at_once_are_all_kept(kept):
    panels = [f"connection:server-{at}" for at in range(8)]
    makers = [threading.Thread(target=choose, args=given)
              for panel in panels for choose, given in (
                  (kept.show, (panel, True)), (kept.arrange, ([panel],)),
                  (kept.resize, (panel, "wide")))]
    assert len(makers) == 24
    for maker in makers:
        maker.start()
    for maker in makers:
        maker.join()
    chosen = kept.read()
    assert chosen.shown == dict.fromkeys(panels, True)
    assert chosen.size == dict.fromkeys(panels, "wide")
    assert len(chosen.order) == 1 and chosen.order[0] in panels


# The sizes.


def test_a_size_is_read_back_by_another_start_beside_the_other_two(
        kept, tmp_path):
    kept.show("usage", False)
    kept.arrange([MAIL, "usage"])
    kept.resize(MAIL, "tall")
    kept.resize("usage", "wide")
    kept.resize(MAIL, "small")
    assert DashboardFile(tmp_path).read() == Chosen(
        {"usage": False}, order=(MAIL, "usage"),
        size={MAIL: "small", "usage": "wide"})
    assert held(kept) == {"version": 1, "shown": {"usage": False},
                          "order": [MAIL, "usage"],
                          "size": {MAIL: "small", "usage": "wide"}}


def test_a_size_chosen_first_makes_a_file_every_version_reads(kept):
    kept.resize("files", "tall")
    assert held(kept) == {"version": 1, "shown": {},
                          "size": {"files": "tall"}}
    assert kept.read() == Chosen({}, size={"files": "tall"})


def test_each_of_the_three_choices_keeps_the_others(kept):
    kept.path.write_text(json.dumps({
        "version": 1, "shown": {"usage": False}, "order": ["usage"],
        "size": {"usage": "wide"}, "interval": 15}))
    first = held(kept)
    kept.show("files", True)
    kept.arrange(["files"])
    kept.resize("files", "tall")
    assert held(kept) == {
        **first, "shown": {"usage": False, "files": True},
        "order": ["files"], "size": {"usage": "wide", "files": "tall"}}


@pytest.mark.parametrize("earlier", [
    {"version": 1, "shown": {"usage": False}},
    {"version": 1, "shown": {"usage": False}, "order": ["files", "usage"]}],
    ids=["shown alone", "shown and an order"])
def test_a_file_of_an_earlier_shape_is_of_no_size_and_takes_one(kept,
                                                                earlier):
    kept.path.write_text(json.dumps(earlier))
    chosen = Chosen({"usage": False}, order=tuple(earlier.get("order", ())))
    assert kept.read() == chosen and chosen.size == {}
    kept.resize("usage", "wide")
    assert held(kept) == {**earlier, "size": {"usage": "wide"}}
    assert kept.read() == Chosen(chosen.shown, order=chosen.order,
                                 size={"usage": "wide"})


@pytest.mark.parametrize("size", [
    None, "wide", ["wide"], 7, True, {"usage": 2}, {"usage": None},
    {"usage": "wide", "files": ["tall"]}], ids=repr)
def test_sizes_of_another_shape_are_none_told_once_and_the_rest_holds(
        tmp_path, size):
    told = []
    kept = DashboardFile(tmp_path, size_ignored=lambda: told.append(1))
    first = {"version": 1, "shown": {"usage": False}, "order": ["usage"],
             "size": size}
    kept.path.write_text(json.dumps(first))
    for _ in range(3):
        # It is no failed read: the other two hold, with no reason.
        assert kept.read() == Chosen({"usage": False}, None, ("usage",), {})
    # Any other choice leaves it as it is.
    kept.show("memory", False)
    kept.arrange(["memory"])
    assert held(kept) == {**first, "shown": {"usage": False, "memory": False},
                          "order": ["memory"]}
    assert kept.read().size == {} and told == [1]
    # The next size takes its place.
    kept.resize("memory", "tall")
    assert held(kept)["size"] == {"memory": "tall"}
    assert kept.read().size == {"memory": "tall"}


def test_an_order_and_sizes_of_another_shape_are_told_apart(tmp_path):
    told = []
    for text in ('"order": 3', '"size": 3', '"order": 3, "size": 3'):
        kept = DashboardFile(tmp_path, lambda: told.append("order"),
                             lambda: told.append("size"))
        kept.path.write_text(f'{{"version": 1, "shown": {{}}, {text}}}')
        kept.read()
        kept.read()
    assert told == ["order", "size", "order", "size"]


@pytest.mark.parametrize("text", [
    None, '{"version": 1, "shown": {}}', '{"version": 1, "size": 3}',
    '{"version": 1, "shown": {}, "size": {}}',
    '{"version": 2, "shown": {}, "size": 3}'], ids=str)
def test_no_size_and_a_file_that_counts_as_none_are_no_size_ignored(
        tmp_path, text):
    told = []
    kept = DashboardFile(tmp_path, size_ignored=lambda: told.append(1))
    if text is not None:
        kept.path.write_text(text)
    assert kept.read().size == {} and told == []


def test_a_word_that_is_no_size_here_is_kept_as_it_is(kept):
    # As a later version's: this file knows no size by name.
    sizes = {MAIL: "enormous", "account:two\nlines": "", "usage": "wide"}
    kept.path.write_text(json.dumps({"version": 1, "shown": {},
                                     "size": sizes}))
    assert kept.read() == Chosen({}, size=sizes)
    kept.show("usage", False)
    kept.resize("usage", "tall")
    assert held(kept)["size"] == {**sizes, "usage": "tall"}


def test_a_broken_file_is_replaced_by_a_size_as_by_any_choice(kept):
    kept.path.write_text('{"version": 1, "size": {"memory": "wide"}}')
    assert kept.read() == Chosen({}, NOT_CHOICES)
    kept.resize("usage", "tall")
    assert held(kept) == {"version": 1, "shown": {},
                          "size": {"usage": "tall"}}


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
    with pytest.raises(OSError, match="Too many open files"):
        kept.arrange(["files"])
    with pytest.raises(OSError, match="Too many open files"):
        kept.resize("files", "wide")
    monkeypatch.undo()
    assert kept.read() == Chosen({"memory": False, "usage": False})


@pytest.mark.parametrize("text", [
    b'{"version": 2, "shown": {"memory": false}, "interval": 15}',
    b'{"version": 3, "panels": ["of another shape"]}'],
    ids=["one member more", "another shape"])
def test_a_file_of_a_newer_version_is_no_choice_here_and_is_kept(kept, text):
    kept.path.write_bytes(text)
    assert kept.read() == Chosen({}, NEWER_VERSION)
    for choose in (lambda: kept.show("memory", True),
                   lambda: kept.arrange(["memory"]),
                   lambda: kept.resize("memory", "wide")):
        with pytest.raises(ChoiceRefused) as refused:
            choose()
        assert refused.value.reason == NEWER_VERSION
    assert kept.path.read_bytes() == text
    assert os.listdir(kept.path.parent) == [FILE_NAME]
