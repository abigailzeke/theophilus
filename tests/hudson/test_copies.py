"""The two commands for a copy, backup and restore, as a user runs them."""

import errno
import os
import re
import subprocess
import sys
import threading
from contextlib import closing
from pathlib import Path

import pytest

from hudson import composition, passing
from hudson.outbound.sqlite import (
    SqliteStore,
    copied,
    driver,
    proved,
    put_in_place,
)
from hudson.ports.store import (
    DISK_FULL,
    IN_USE,
    KEY_OR_FILE,
    NEWER_VERSION,
    REASONS,
    StoreUnavailable,
)
from support import EDIT, READ, STORE_KEY, Clock, as_it_lies, drawn, until


@pytest.fixture
def kept(service):
    """The service with a page on it, stopped."""
    agent = service.start().agent
    agent.call(EDIT, {"add": "the page as it was"})
    service.end()
    return service


@pytest.fixture
def copies(tmp_path):
    folder = tmp_path / "copies"
    folder.mkdir()
    return folder


def backed_up(service, copies):
    done = service.run("backup", copies)
    assert done.returncode == 0 and done.stdout == b"", done.stderr
    [copy] = copies.iterdir()
    return copy, done.stderr.decode()


def page(service):
    """The page as the service has it once it is started, and stopped."""
    text = service.start().agent.call(READ)["text"]
    assert service.end() == 0
    return text


def lies(folder):
    """Every file of a folder, byte for byte, but for the lock."""
    return {each.relative_to(folder).as_posix(): each.read_bytes()
            for each in folder.rglob("*")
            if each.is_file() and each.name != "lock"}


def test_a_copy_is_taken_and_put_back(kept, copies):
    copy, said = backed_up(kept, copies)
    assert re.fullmatch(r"hudson-\d{4}-\d\d-\d\dT\d{6}Z\.db", copy.name)
    assert copy.stat().st_mode & 0o777 == 0o600
    assert str(copy) in said
    assert str(kept.folder / "keys" / "hudson.key") in said
    kept.start().agent.call(EDIT, {"whole": {"text": "new", "revision": 1}})
    kept.end()
    was = kept.store.read_bytes()

    done = kept.run("restore", copy)
    assert done.returncode == 0, done.stderr
    assert page(kept) == "the page as it was"
    [aside] = kept.folder.glob("hudson.replaced-*.db")
    assert str(aside) in done.stderr.decode()
    assert aside.read_bytes() == was
    assert copy.exists()


def test_a_copy_goes_out_and_comes_back_through_the_streams(kept):
    done = kept.run("backup", "-")
    assert done.returncode == 0
    assert str(kept.folder / "keys" / "hudson.key").encode() in done.stderr
    assert sorted(lies(kept.folder)) == [
        "clients/agent.key", "clients/host.key", "hudson.db",
        "keys/hudson.key"]
    kept.start().agent.call(EDIT, {"add": "more"})
    kept.end()
    back = kept.run("restore", "-", given=done.stdout)
    assert back.returncode == 0 and back.stdout == b""
    assert page(kept) == "the page as it was"


def test_a_copy_taken_while_writes_go_on_is_of_one_moment(service, copies,
                                                          tmp_path):
    """Each write turns the whole page, on many pages of the file, so that a
    copy of two moments would be of no page that there was."""
    agent = service.start().agent
    agent.call(EDIT, {"add": "零" * 20_000})
    ended = threading.Event()

    async def write(client):
        number = 1
        while not ended.is_set():
            await client.call_tool(EDIT, {"whole": {
                "text": "零一二三四五六七八九"[number % 10] * 20_000,
                "revision": number}})
            number += 1
    writer = threading.Thread(target=agent.ask, args=(write,))
    writer.start()
    try:
        taken = [service.run("backup", "-") for _ in range(6)]
    finally:
        ended.set()
        writer.join()
    revisions = []
    for number, done in enumerate(taken):
        assert done.returncode == 0, done.stderr
        copy = tmp_path / f"{number}.db"
        copy.write_bytes(done.stdout)
        proved(copy, service.store_key)
        with closing(SqliteStore(copy, lambda: service.store_key,
                                 Clock())) as store:
            with store.part("scratch-pad").reading() as reading:
                record = reading.record(1)
        assert record.held["text"] == \
            "零一二三四五六七八九"[(record.revision - 1) % 10] * 20_000
        revisions.append(record.revision)
    assert revisions == sorted(revisions) and len(set(revisions)) > 1
    assert service.lines("operation")
    assert {each["ended"] for each in service.lines("operation")} == {"done"}


def test_what_is_kept_of_a_write_is_in_no_copy(service, copies, tmp_path):
    """Though its call is still known, since nothing would clear it there. A
    call that comes again after the copy is put back is a new one."""
    agent = service.start().agent
    agent.call(EDIT, {"add": "314159"}, call="toolu_1")
    with closing(driver.connect(service.store, service.store_key)) as store:
        [[asked]] = store.execute("SELECT asked FROM answers").fetchall()
    copy, _ = backed_up(service, copies)
    gone_out = tmp_path / "gone out.db"
    gone_out.write_bytes(service.run("backup", "-").stdout)

    lies = as_it_lies(service.store, service.store_key)
    assert len(asked) == 32 and asked in lies and b"toolu_1" in lies
    for each in copy, gone_out:
        lies = as_it_lies(each, service.store_key)
        assert asked not in lies and b"toolu_1" not in lies
        assert b"314159" in lies
    assert "already" in agent.call(EDIT, {"add": "314159"}, call="toolu_1")

    service.end()
    assert service.run("restore", copy).returncode == 0
    agent = service.start().agent
    assert agent.call(EDIT, {"add": "314159"}, call="toolu_1") == {
        "revision": 2, "room": 19_987}


def test_what_is_kept_of_a_write_is_in_no_store_that_is_set_aside(service,
                                                                  copies):
    """Though its call was still known when the store was, and whatever else
    the store holds is there."""
    agent = service.start().agent
    copy, _ = backed_up(service, copies)
    agent.call(EDIT, {"add": "314159"}, call="toolu_1")
    with closing(driver.connect(service.store, service.store_key)) as store:
        [[asked]] = store.execute("SELECT asked FROM answers").fetchall()
    service.end()
    assert service.run("restore", copy).returncode == 0
    [aside] = service.folder.glob("hudson.replaced-*")
    lies = as_it_lies(aside, service.store_key)
    assert asked not in lies and b"toolu_1" not in lies
    assert b"314159" in lies
    proved(aside, service.store_key)


def test_a_copy_is_in_no_place_of_another_file(store, path, tmp_path):
    to = tmp_path / "a copy.db"
    to.write_bytes(b"somebody's")
    with pytest.raises(FileExistsError):
        copied(path, STORE_KEY, to)
    assert to.read_bytes() == b"somebody's"


# A backup that is killed.

@pytest.fixture
def going_out(kept):
    """Starts a backup to standard output, of a store larger than a pipe
    holds, and gives it once it writes and waits to be read."""
    with closing(SqliteStore(kept.store, lambda: kept.store_key,
                             Clock())) as store:
        with store.part("another").writing() as writing:
            writing.put(1, {"text": "x" * 500_000})
    started = []

    def start():
        process = subprocess.Popen(
            [sys.executable, "-m", "hudson", "backup", "-"],
            env=kept.environ, stdout=subprocess.PIPE, bufsize=0,
            stderr=subprocess.DEVNULL)
        started.append(process)
        return process, process.stdout.read(1)
    yield start
    for process in started:
        process.kill()
        process.wait()
        process.stdout.close()


def hidden(folder):
    return [each.name for each in folder.iterdir()
            if each.name.startswith(".")]


@pytest.mark.parametrize("then", [
    lambda service: service.start(), lambda service: service.run("backup", "-")
    ], ids=["the next start", "the next backup"])
def test_what_a_killed_backup_left_goes_at(kept, going_out, then):
    process, _ = going_out()
    process.kill()
    process.wait()
    assert len(hidden(kept.folder)) == 1
    then(kept)
    assert hidden(kept.folder) == []


def test_a_backup_that_is_at_work_is_cleared_by_nobody(kept, going_out,
                                                       tmp_path):
    """Though the service starts, and another copy is made, beside it."""
    process, first = going_out()
    at_work = hidden(kept.folder)
    kept.start()
    assert kept.run("backup", "-").returncode == 0
    assert hidden(kept.folder) == at_work and len(at_work) == 1
    copy = tmp_path / "copy.db"
    copy.write_bytes(first + process.stdout.readall())
    assert process.wait() == 0
    proved(copy, kept.store_key)
    assert hidden(kept.folder) == []


@pytest.mark.parametrize("step", ["copied", "settle"])
def test_a_backup_into_a_folder_that_is_killed_leaves_no_copy(kept, copies,
                                                              step):
    """What it left has no copy's name, and goes at the next into that
    folder, with whatever else is there let be."""
    (copies / "mine.db").write_bytes(b"somebody's")
    script = f"""if True:
        import os, signal, sys
        from pathlib import Path
        from hudson import composition

        def killed(*given):
            Path(given[-1] if {step == "copied"} else given[0]
                 ).write_bytes(b"half")
            os.kill(os.getpid(), signal.SIGKILL)
        composition.{step} = killed
        composition.main(["backup", sys.argv[1]])
        """
    done = subprocess.run([sys.executable, "-c", script, str(copies)],
                          env=kept.environ)
    assert done.returncode == -9
    assert len(hidden(copies)) == 1
    assert [each.name for each in copies.iterdir()
            if each.name not in hidden(copies)] == ["mine.db"]
    assert kept.run("backup", copies).returncode == 0
    assert hidden(copies) == []
    [copy] = copies.glob("hudson-*.db")
    proved(copy, kept.store_key)
    assert {each.name for each in copies.iterdir()} == {copy.name, "mine.db"}


@pytest.fixture
def coming_back(kept):
    """Starts a restore of a copy that has come only in part, and gives it
    once that part of it is written."""
    started = []

    def start():
        process = subprocess.Popen(
            [sys.executable, "-m", "hudson", "restore", "-"],
            env=kept.environ, stdin=subprocess.PIPE,
            stderr=subprocess.DEVNULL)
        started.append(process)
        process.stdin.write(b"half" * 100_000)
        process.stdin.flush()
        until(lambda: [each for name in hidden(kept.folder)
                       for each in [kept.folder / name,
                                    *(kept.folder / name).glob("*")]
                       if each.is_file() and each.stat().st_size])
        return process
    yield start
    for process in started:
        process.kill()
        process.communicate()


@pytest.mark.parametrize("then", [
    lambda service, copy: service.start(),
    lambda service, copy: service.run("backup", "-"),
    lambda service, copy: service.run("restore", copy)],
    ids=["the next start", "the next backup", "the next restore"])
def test_what_a_killed_restore_left_goes_at(kept, copies, coming_back, then):
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    process = coming_back()
    process.kill()
    process.wait()
    assert len(hidden(kept.folder)) == 1
    then(kept, copy)
    assert hidden(kept.folder) == []
    kept.end()
    assert set(before) <= set(lies(kept.folder))
    assert page(kept) == "the page as it was"


def test_a_restore_that_is_at_work_is_cleared_by_nobody(kept, coming_back):
    coming_back()
    at_work = hidden(kept.folder)
    assert kept.run("backup", "-").returncode == 0
    assert hidden(kept.folder) == at_work and len(at_work) == 1


def test_a_folder_that_no_lock_can_be_taken_on_takes_a_copy(tmp_path,
                                                            monkeypatch):
    """As one on another machine may be: nobody can tell there whether what
    lies in it is still at work, and so it is let be."""
    with passing.passing(tmp_path) as inside:
        def none(*_):
            raise OSError(errno.ENOTSUP, os.strerror(errno.ENOTSUP))
        monkeypatch.setattr(passing.fcntl, "flock", none)
        with passing.passing(tmp_path) as other:
            assert inside.is_dir() and other.is_dir() and inside != other
        assert [tmp_path / each for each in hidden(tmp_path)] == [inside]


def test_what_is_made_takes_no_other_files_name(tmp_path):
    made, to = tmp_path / "made", tmp_path / "to"
    made.write_bytes(b"new")
    passing.settle(made, to)
    assert to.read_bytes() == b"new" and not made.exists()
    made.write_bytes(b"newer")
    with pytest.raises(FileExistsError):
        passing.settle(made, to)
    assert to.read_bytes() == b"new"
    to.unlink()
    made.unlink()
    with pytest.raises(FileNotFoundError):
        passing.settle(made, to)
    assert not to.exists()


def test_a_copy_that_fails_leaves_nothing(store, path, tmp_path):
    store.close()
    path.write_bytes(path.read_bytes()[:-4096])
    to = tmp_path / "copies"
    to.mkdir()
    with pytest.raises(StoreUnavailable):
        copied(path, STORE_KEY, to / "copy.db")
    assert list(to.iterdir()) == []


@pytest.mark.parametrize("to", ["nowhere", "a file"])
def test_a_folder_that_is_none_takes_no_copy(kept, tmp_path, to):
    (tmp_path / "a file").write_text("")
    done = kept.run("backup", tmp_path / to)
    assert done.returncode == 1 and to.encode() in done.stderr
    assert b"Traceback" not in done.stderr


def test_a_folder_that_takes_no_copy_is_named_and_none_inside_it(kept, copies):
    """The user has never seen the hidden one that a copy is made in."""
    copy, _ = backed_up(kept, copies)
    for folder, given in [(copies, ("backup", copies)),
                          (kept.folder, ("backup", "-")),
                          (kept.folder, ("restore", copy))]:
        folder.chmod(0o500)
        done = kept.run(*given)
        folder.chmod(0o700)
        assert done.returncode == 1 and done.stdout == b""
        assert done.stderr.decode() == f"{folder}: Permission denied.\n"


def test_what_the_system_refuses_in_the_hidden_folder_is_told_of_its_own(
        tmp_path, monkeypatch):
    """By the folder's name as it was given, and of no other file's error."""
    monkeypatch.chdir(tmp_path)
    copies = Path("copies")
    copies.mkdir()
    for lost, named in [
            (lambda inside: inside / "nowhere" / "copy.db", copies),
            (lambda inside: copies / "nowhere", copies / "nowhere")]:
        with pytest.raises(FileNotFoundError) as told:
            with passing.passing(copies) as inside:
                open(lost(inside))
        assert told.value.filename == str(named)


def test_a_disk_with_no_room_for_a_copy_is_told_as_that(store, path, tmp_path,
                                                        monkeypatch):
    def full(_):
        raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))
    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(StoreUnavailable) as told:
        copied(path, STORE_KEY, tmp_path / "copy.db")
    assert told.value.reason == DISK_FULL
    assert list(tmp_path.iterdir()) == [path]


def test_a_restore_while_the_service_runs_is_refused(kept, copies):
    copy, _ = backed_up(kept, copies)
    agent = kept.start().agent
    agent.call(EDIT, {"add": "more"})
    before = lies(kept.folder)
    for given in (copy, "-"):
        done = kept.run("restore", given, given=copy.read_bytes())
        assert done.returncode == 1
        assert b"running on this folder already" in done.stderr
        assert lies(kept.folder) == before
    assert agent.call(READ)["revision"] == 2


def damage(held):
    held = bytearray(held)
    # A page that no read of the scratch pad comes to.
    held[-2_000] ^= 0xFF
    return bytes(held)


@pytest.mark.parametrize("wrong", [
    damage, lambda held: held[:-4096], lambda held: held[:-1], lambda _: b"",
    lambda _: b"SQLite format 3\0" + bytes(4080), lambda _: None])
def test_a_copy_that_is_not_whole_is_refused_with_nothing_changed(
        kept, copies, wrong):
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    held = wrong(copy.read_bytes())
    copy.unlink() if held is None else copy.write_bytes(held)
    done = kept.run("restore", copy)
    assert done.returncode == 1 and b"Traceback" not in done.stderr
    assert done.stderr.count(b"\n") == 1
    assert lies(kept.folder) == before
    assert page(kept) == "the page as it was"


def test_a_copy_under_another_key_is_refused(kept, copies):
    copy, _ = backed_up(kept, copies)
    key = kept.folder / "keys" / "hudson.key"
    was = key.read_text()
    key.write_text("d4" * 32)
    before = lies(kept.folder)
    done = kept.run("restore", copy)
    assert done.returncode == 1 and b"its key does not open" in done.stderr
    key.unlink()
    done = kept.run("restore", copy)
    assert done.returncode == 1 and b"the key file is missing" in done.stderr
    assert not key.exists()
    key.write_text(was)
    key.chmod(0o600)
    assert {**before, "keys/hudson.key": was.encode()} == lies(kept.folder)


def test_a_newer_copy_and_another_programs_file_are_refused(store, path):
    store.close()
    for pragma, reason in (("user_version = 2", NEWER_VERSION),
                           ("application_id = 7", KEY_OR_FILE)):
        with closing(driver.connect(path, STORE_KEY)) as connection:
            connection.execute(f"PRAGMA {pragma}")
        before = path.read_bytes()
        with pytest.raises(StoreUnavailable) as told:
            proved(path, STORE_KEY)
        assert told.value.reason == reason
        assert path.read_bytes() == before
        with closing(driver.connect(path, STORE_KEY)) as connection:
            connection.execute("PRAGMA user_version = 1")


@pytest.mark.parametrize("opens", [True, False])
def test_the_file_and_its_journal_are_set_aside_together(kept, copies, opens):
    """As a kill in the middle of a write leaves the two: the journal is that
    file's, and would be played into the copy. A file that opens has had it
    played by then, and one that does not goes with it, just as they are."""
    copy, _ = backed_up(kept, copies)
    script = """if True:
        import os, sys
        from pathlib import Path
        from hudson.outbound.sqlite import driver
        connection = driver.connect(Path(sys.argv[1]), sys.argv[2])
        connection.execute("PRAGMA cache_size = 1")
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("UPDATE records SET held = json_object("
                           "'text', hex(randomblob(9000)))")
        connection.execute("INSERT INTO answers SELECT 't', value, "
                           "randomblob(6000), '{}', '' "
                           "FROM json_each('[1,2,3,4,5,6,7,8,9]')")
        os._exit(0)
        """
    subprocess.run([sys.executable, "-c", script, str(kept.store),
                    kept.store_key], env=kept.environ, check=True)
    journal = kept.folder / "hudson.db-journal"
    pair = kept.store.read_bytes(), journal.read_bytes()
    assert any(pair[1])

    if not opens:
        kept.store.chmod(0)
    assert kept.run("restore", copy).returncode == 0
    assert not journal.exists()
    [aside] = kept.folder.glob("hudson.replaced-*.db")
    beside = aside.with_name(f"{aside.name}-journal")
    if opens:
        assert not beside.exists()
    else:
        aside.chmod(0o600)
        assert (aside.read_bytes(), beside.read_bytes()) == pair
    assert page(kept) == "the page as it was"
    # The two still belong together: what the kill cut off is taken back.
    with closing(SqliteStore(aside, lambda: kept.store_key,
                             Clock())) as store:
        with store.part("scratch-pad").reading() as reading:
            assert reading.record(1).held["text"] == "the page as it was"


@pytest.mark.parametrize("wrong", [
    lambda held: held[:-4096], lambda _: b"", lambda _: os.urandom(9_000)])
def test_a_file_that_is_damaged_is_set_aside_as_it_lies(kept, copies, wrong):
    copy, _ = backed_up(kept, copies)
    lies = wrong(kept.store.read_bytes())
    kept.store.write_bytes(lies)
    assert kept.run("restore", copy).returncode == 0
    [aside] = kept.folder.glob("hudson.replaced-*")
    assert aside.read_bytes() == lies
    assert page(kept) == "the page as it was"


def test_a_file_that_another_process_holds_is_not_set_aside(kept, copies):
    """What is kept of its writes cannot be cleared meanwhile."""
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    with closing(driver.connect(kept.store, kept.store_key)) as held:
        held.execute("BEGIN IMMEDIATE")
        done = kept.run("restore", copy)
    assert done.returncode == 1
    assert done.stderr.decode() == (
        "Nothing was done, since a file of Hudson's store cannot be used: "
        "another process holds its file. Try again once that has let go of "
        "it.\n")
    assert lies(kept.folder) == before
    assert kept.run("restore", copy).returncode == 0


@pytest.mark.parametrize("reason", REASONS)
def test_a_store_that_cannot_be_cleared_is_set_aside_but_where_it_soon_can(
        kept, copies, monkeypatch, capfd, reason):
    """Once a disk has room, or another process has let go."""
    def refused(*_):
        raise StoreUnavailable(reason)
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    monkeypatch.setattr(composition, "cleared", refused)
    done = composition.main(("restore", str(copy)), kept.environ)
    if reason in (DISK_FULL, IN_USE):
        assert done == 1 and lies(kept.folder) == before
        assert f"Nothing was done, since a file of Hudson's store cannot be " \
               f"used: {REASONS[reason]}.\n" == capfd.readouterr().err
    else:
        assert done == 0
        assert len(list(kept.folder.glob("hudson.replaced-*"))) == 1


def test_a_restore_that_was_cut_off_can_be_made_again(tmp_path):
    """Its journal is left where the file is gone already."""
    path, new = tmp_path / "hudson.db", tmp_path / "new"
    journal = tmp_path / "hudson.db-journal"
    journal.write_bytes(b"the old one's")
    new.write_bytes(b"new")
    assert put_in_place(new, path, tmp_path / "aside.db")
    assert path.read_bytes() == b"new" and not journal.exists()
    assert (tmp_path / "aside.db-journal").read_bytes() == b"the old one's"
    path.unlink()
    new.write_bytes(b"new")
    assert not put_in_place(new, path, tmp_path / "aside2.db")


@pytest.mark.parametrize("name", ["aside.db", "aside.db-journal"])
def test_what_was_set_aside_before_is_never_written_over(tmp_path, name):
    """As by two restores in one second."""
    path, new = tmp_path / "hudson.db", tmp_path / "new"
    before = {path: b"now", new: b"new", tmp_path / name: b"before"}
    for each, held in before.items():
        each.write_bytes(held)
    with pytest.raises(FileExistsError):
        put_in_place(new, path, tmp_path / "aside.db")
    assert {each: each.read_bytes() for each in tmp_path.iterdir()} == before


def test_a_lost_file_is_put_back_from_a_copy(kept, copies):
    copy, _ = backed_up(kept, copies)
    kept.store.unlink()
    done = kept.run("restore", copy)
    assert done.returncode == 0 and b"until now" not in done.stderr
    assert page(kept) == "the page as it was"


@pytest.mark.parametrize("command", ["backup", "restore"])
def test_a_copy_of_nothing_is_none(service, tmp_path, command):
    """Neither command makes a folder, a key or a store."""
    done = service.run(command, tmp_path)
    assert done.returncode == 1 and b"Traceback" not in done.stderr
    assert not service.folder.exists()
    service.folder.mkdir(mode=0o700)
    done = service.run(command, tmp_path)
    assert done.returncode == 1 and b"the key file is missing" in done.stderr
    assert {each.name for each in service.folder.iterdir()} <= {"lock"}


@pytest.mark.parametrize("command", ["backup", "restore"])
def test_neither_command_works_in_a_folder_that_others_can_reach(
        kept, copies, command):
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    kept.folder.chmod(0o755)
    done = kept.run(command, "-", given=copy.read_bytes())
    assert done.returncode == 1 and done.stdout == b""
    assert b"chmod 700" in done.stderr and done.stderr.count(b"\n") == 1
    assert kept.folder.stat().st_mode & 0o777 == 0o755
    assert lies(kept.folder) == before


SAVE, REMOVE = "save_to_collection", "remove_from_collection"
MAY_COME_AGAIN = b"may be given again"


def saved(service):
    """The number of a new item of the collection that ships."""
    return service.agent.call(SAVE, {
        "collection": "planner", "fields": {"title": "x"}})["number"]


def removed(service, number):
    service.agent.call(REMOVE, {"collection": "planner", "number": number})


def test_no_number_is_given_again_after_a_restart_or_a_restore(service,
                                                                copies):
    """Though every item since the copy is gone, and what was there when the
    copy was made was removed since too."""
    service.start()
    assert saved(service) == 1
    copy, _ = backed_up(service, copies)
    for number in 2, 3:
        assert saved(service) == number
    for number in 1, 2, 3:
        removed(service, number)
    service.end()
    service.start()
    assert saved(service) == 4
    removed(service, 4)
    service.end()
    done = service.run("restore", copy)
    assert done.returncode == 0 and MAY_COME_AGAIN not in done.stderr
    service.start()
    assert saved(service) == 5
    # And a copy of another time that had gone further is not brought back.
    copy = service.run("backup", "-").stdout
    service.end()
    service.store.unlink()
    assert service.run("restore", "-", given=copy).returncode == 0
    service.start()
    assert saved(service) == 6


@pytest.mark.parametrize("wrong", [
    lambda store: store.unlink(), lambda store: store.write_bytes(b""),
    lambda store: store.write_bytes(os.urandom(9_000)),
    lambda store: store.chmod(0)],
    ids=["missing", "empty", "noise", "not to be read"])
def test_a_restore_where_no_store_can_be_read_says_what_may_come_again(
        kept, copies, wrong):
    """Which is true of a store that is there and of none, as on a new
    machine."""
    copy, _ = backed_up(kept, copies)
    wrong(kept.store)
    done = kept.run("restore", copy)
    assert done.returncode == 0
    assert done.stderr.decode().endswith(
        "No store that could be read was here, so the numbers that were given "
        "since the copy was made may be given again.\n"
        "The copy is in the store's place. Start the service again.\n")
    assert page(kept) == "the page as it was"


def test_a_store_that_can_only_be_read_still_tells_its_numbers(service,
                                                              copies):
    """Though what is kept of its writes cannot be cleared."""
    service.start()
    copy, _ = backed_up(service, copies)
    assert saved(service) == 1
    service.end()
    service.store.chmod(0o400)
    done = service.run("restore", copy)
    assert done.returncode == 0 and MAY_COME_AGAIN not in done.stderr
    service.start()
    assert saved(service) == 2


@pytest.mark.parametrize("reason", REASONS)
def test_a_store_whose_numbers_cannot_be_read_waits_where_they_soon_can(
        kept, copies, monkeypatch, capfd, reason):
    def refused(*_):
        raise StoreUnavailable(reason)
    copy, _ = backed_up(kept, copies)
    before = lies(kept.folder)
    monkeypatch.setattr(composition, "last_numbers", refused)
    done = composition.main(("restore", str(copy)), kept.environ)
    waits = reason in (DISK_FULL, IN_USE)
    assert done == waits
    assert (lies(kept.folder) == before) == waits
    said = capfd.readouterr().err.encode()
    assert (MAY_COME_AGAIN in said) != waits


def test_a_long_page_is_the_same_after_a_copy(kept, copies):
    text = drawn(7, 19_000)
    kept.start().agent.call(EDIT, {"whole": {"text": text, "revision": 1}})
    copy, _ = backed_up(kept, copies)
    kept.end()
    assert kept.run("restore", copy).returncode == 0
    assert page(kept) == text
