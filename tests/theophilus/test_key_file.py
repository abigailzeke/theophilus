"""The key file adapter, behind the Secret store port, and the making of a
new Memory key at installation. The key is 32 random bytes written as 64
hexadecimal digits, alone or followed by one line feed. The adapter
refuses, with a kind of the port's own error, a file that is missing, that
is not a regular file, on which anyone but its owner holds a permission,
or that does not hold exactly a key, and its refusals keep the key out of
their messages and their tracebacks' locals. A new key is the 64 digits
alone, its owner's alone, synced with its directory, and is never made
over a key's file or for a memory that already has a database. No call
leaves a file descriptor open."""

import os
import re
import secrets
import stat
import threading

import pytest

from theophilus.adapters.outbound.key_file import (
    ConversationKeyFileRefused,
    KeyExists,
    KeyFileRefused,
    KeyFileSecretStore,
    create_conversation_key,
    create_memory_key,
)
from theophilus.ports.secret_store import (
    ClientKey,
    ClientKeyUnavailable,
    ConversationKeyUnavailable,
    MemoryKey,
    MemoryKeyUnavailable,
    SecretStore,
)

KEY = "0123456789abcdef" * 4


def mode(path):
    return stat.S_IMODE(path.stat().st_mode)


def written(path, content, permissions=0o600):
    path.write_bytes(content)
    os.chmod(path, permissions)
    return path


def refused_with(path):
    """The refusal that reading the key at path raises. This frame, the
    first of its traceback, holds nothing of the file."""
    try:
        KeyFileSecretStore(path).read_memory_key()
    except KeyFileRefused as error:
        return error
    raise AssertionError("the key was read")


def refusal(path):
    return str(refused_with(path))


def broken(*given, **named):
    raise OSError(5, "Input/output error")


def held_in_locals(error, key):
    """Each local, by its frame's function and its name, of every frame of
    the error's traceback and of the errors it was raised from or during,
    whose value holds the key or a slice of it eight characters long or
    longer."""
    slices = {key[at:at + 8].lower() for at in range(len(key) - 7)}
    found, errors, seen = [], [error], set()
    while errors:
        error = errors.pop()
        if error is None or id(error) in seen:
            continue
        seen.add(id(error))
        errors += [error.__cause__, error.__context__]
        traceback = error.__traceback__
        while traceback is not None:
            frame = traceback.tb_frame
            for name, value in frame.f_locals.items():
                if isinstance(value, (bytes, bytearray)):
                    text = bytes(value).decode("latin-1")
                else:
                    text = value if isinstance(value, str) else repr(value)
                if any(piece in text.lower() for piece in slices):
                    found.append((frame.f_code.co_name, name))
            traceback = traceback.tb_next
    return found


def recorded_opens(monkeypatch):
    """The descriptors that os.open gives from now on, in a list."""
    opened = []
    real = os.open

    def recording(*given, **named):
        descriptor = real(*given, **named)
        opened.append(descriptor)
        return descriptor

    monkeypatch.setattr(os, "open", recording)
    return opened


def is_open(descriptor):
    try:
        os.fstat(descriptor)
    except OSError:
        return False
    return True


def test_the_adapter_is_a_secret_store(tmp_path):
    assert isinstance(KeyFileSecretStore(tmp_path / "memory.key"),
                      SecretStore)


def test_a_refusal_is_the_ports_own_error_and_a_key_that_exists_is_not(
        tmp_path):
    assert issubclass(KeyFileRefused, MemoryKeyUnavailable)
    with pytest.raises(MemoryKeyUnavailable):
        KeyFileSecretStore(tmp_path / "memory.key").read_memory_key()
    assert not issubclass(KeyExists, MemoryKeyUnavailable)


@pytest.mark.parametrize("end", [b"", b"\n"],
                         ids=["alone", "with a line feed"])
@pytest.mark.parametrize("key", [KEY, KEY.upper()],
                         ids=["lowercase", "capitals"])
@pytest.mark.parametrize("permissions", [0o600, 0o400, 0o700])
def test_the_key_is_read_as_written_without_its_line_feed(tmp_path, key,
                                                          end, permissions):
    path = written(tmp_path / "memory.key", key.encode() + end, permissions)
    assert KeyFileSecretStore(path).read_memory_key() == MemoryKey(key)


def test_the_key_is_read_afresh_at_each_read(tmp_path):
    path = written(tmp_path / "memory.key", KEY.encode())
    store = KeyFileSecretStore(path)
    assert store.read_memory_key() == MemoryKey(KEY)
    written(path, KEY[::-1].encode())
    assert store.read_memory_key() == MemoryKey(KEY[::-1])


def test_a_missing_file_is_refused_at_its_read(tmp_path):
    path = tmp_path / "memory.key"
    store = KeyFileSecretStore(path)
    refused = str(refused_with(path))
    assert str(path) in refused
    assert "no Memory key's file" in refused
    with pytest.raises(KeyFileRefused):
        store.read_memory_key()


@pytest.mark.parametrize("permissions", [
    0o640, 0o604, 0o644, 0o440, 0o404, 0o620, 0o602, 0o610, 0o601, 0o670,
    0o607,
], ids=oct)
def test_a_file_on_which_anyone_but_its_owner_holds_a_permission_is_refused(
        tmp_path, permissions):
    path = written(tmp_path / "memory.key", KEY.encode(), permissions)
    refused = refusal(path)
    assert str(path) in refused
    assert "other than its owner" in refused
    assert KEY not in refused


def test_a_file_its_owner_cannot_open_is_refused(tmp_path):
    path = written(tmp_path / "memory.key", KEY.encode(), 0o000)
    refused = refusal(path)
    assert str(path) in refused
    assert "cannot be opened" in refused


def test_a_directory_in_the_files_place_is_refused(tmp_path):
    path = tmp_path / "memory.key"
    path.mkdir(mode=0o700)
    assert "not a regular file" in refusal(path)


def test_a_fifo_in_the_files_place_is_refused_without_waiting(tmp_path):
    path = tmp_path / "memory.key"
    os.mkfifo(path, 0o600)
    refusals = []
    reader = threading.Thread(
        target=lambda: refusals.append(refusal(path)), daemon=True)
    reader.start()
    reader.join(2)
    try:
        assert not reader.is_alive(), "the read waited on the FIFO"
    finally:
        if reader.is_alive():
            # A writer's open lets the reader's waiting open return.
            os.close(os.open(path, os.O_WRONLY | os.O_NONBLOCK))
            reader.join(2)
    assert len(refusals) == 1 and "not a regular file" in refusals[0]


CONTENTS = {
    "empty": lambda key: b"",
    "63 digits": lambda key: key[:-1].encode(),
    "65 digits": lambda key: (key + "0").encode(),
    "128 digits": lambda key: (key * 2).encode(),
    "two line feeds after the key": lambda key: (key + "\n\n").encode(),
    "a carriage return and a line feed": lambda key: (key + "\r\n").encode(),
    "a carriage return": lambda key: (key + "\r").encode(),
    "a space after the key": lambda key: (key + " ").encode(),
    "a line feed and more": lambda key: (key + "\nx").encode(),
    "a line feed before the key": lambda key: ("\n" + key).encode(),
    "a space before the key": lambda key: (" " + key).encode(),
    "a letter that is not a digit": lambda key: (key[:-1] + "g").encode(),
    "a byte order mark": lambda key: "﻿".encode() + key.encode(),
    "the 32 bytes themselves": lambda key: bytes.fromhex(key),
    "digits of another script": lambda key: ("٠" * 64).encode(),
}


@pytest.mark.parametrize("content", CONTENTS.values(), ids=CONTENTS.keys())
def test_a_file_that_does_not_hold_exactly_a_key_is_refused(tmp_path,
                                                            content):
    key = secrets.token_hex(32)
    path = written(tmp_path / "memory.key", content(key))
    error = refused_with(path)
    assert str(path) in str(error)
    assert "64 hexadecimal digits" in str(error)
    assert held_in_locals(error, key) == []
    assert all(key[at:at + 8] not in str(error)
               for at in range(len(key) - 7))


def test_the_walk_of_a_tracebacks_locals_finds_a_key_held_there():
    key = secrets.token_hex(32)

    def holding(content):
        raise ValueError("refused")

    def caught(text):
        try:
            holding((" " + text).encode())
        except ValueError as error:
            return error

    assert held_in_locals(caught(key[:20]), key) == [("caught", "text"),
                                                     ("holding", "content")]


@pytest.mark.parametrize("failing", ["fstat", "read"])
def test_a_read_that_fails_is_refused_and_leaves_no_descriptor_open(
        tmp_path, monkeypatch, failing):
    path = written(tmp_path / "memory.key", KEY.encode())
    opened = recorded_opens(monkeypatch)
    monkeypatch.setattr(os, failing, broken)
    with pytest.raises(KeyFileRefused, match="cannot be read"):
        KeyFileSecretStore(path).read_memory_key()
    monkeypatch.undo()
    assert opened
    assert not any(is_open(descriptor) for descriptor in opened)


def test_a_new_key_is_64_lowercase_hexadecimal_digits_for_its_owner(
        tmp_path):
    path = tmp_path / "memory.key"
    create_memory_key(path, database=tmp_path / "memory" / "palace.db")
    content = path.read_bytes()
    assert re.fullmatch(rb"[0-9a-f]{64}", content)
    assert mode(path) == 0o600
    assert KeyFileSecretStore(path).read_memory_key() == \
        MemoryKey(content.decode())


@pytest.mark.parametrize("umask", [0o000, 0o777])
def test_a_new_key_is_its_owners_alone_whatever_the_umask(tmp_path, umask):
    path = tmp_path / "memory.key"
    old = os.umask(umask)
    try:
        create_memory_key(path, database=tmp_path / "palace.db")
    finally:
        os.umask(old)
    assert mode(path) == 0o600
    KeyFileSecretStore(path).read_memory_key()


def test_a_new_key_is_synced_and_then_its_directory(tmp_path, monkeypatch):
    synced = []
    real = os.fsync

    def recording(descriptor):
        synced.append(os.fstat(descriptor).st_ino)
        real(descriptor)

    monkeypatch.setattr(os, "fsync", recording)
    path = tmp_path / "memory.key"
    create_memory_key(path, database=tmp_path / "palace.db")
    monkeypatch.undo()
    assert synced == [path.stat().st_ino, tmp_path.stat().st_ino]


def test_each_new_key_is_new(tmp_path):
    paths = [tmp_path / "first.key", tmp_path / "second.key"]
    for path in paths:
        create_memory_key(path, database=tmp_path / "palace.db")
    assert paths[0].read_bytes() != paths[1].read_bytes()


def test_no_key_is_made_over_a_key_file(tmp_path):
    path = written(tmp_path / "memory.key", KEY.encode())
    with pytest.raises(KeyExists) as raised:
        create_memory_key(path, database=tmp_path / "palace.db")
    assert str(path) in str(raised.value)
    assert path.read_bytes() == KEY.encode()


def test_no_key_is_made_through_a_link_in_the_files_place(tmp_path):
    path = tmp_path / "memory.key"
    path.symlink_to(tmp_path / "elsewhere.key")
    with pytest.raises(KeyExists):
        create_memory_key(path, database=tmp_path / "palace.db")
    assert not (tmp_path / "elsewhere.key").exists()


def test_no_key_is_made_for_a_memory_that_has_a_database(tmp_path):
    database = tmp_path / "memory" / "palace.db"
    database.parent.mkdir()
    database.write_bytes(b"")
    path = tmp_path / "memory.key"
    with pytest.raises(KeyExists) as raised:
        create_memory_key(path, database=database)
    assert str(database) in str(raised.value)
    assert not path.exists()


def test_no_key_is_made_beside_a_dangling_link_at_the_database_path(
        tmp_path):
    database = tmp_path / "palace.db"
    database.symlink_to(tmp_path / "nowhere.db")
    path = tmp_path / "memory.key"
    with pytest.raises(KeyExists):
        create_memory_key(path, database=database)
    assert not path.exists()


@pytest.mark.parametrize("failing", ["fchmod", "write", "fsync"])
def test_a_key_whose_making_fails_leaves_no_file_and_no_descriptor_open(
        tmp_path, monkeypatch, failing):
    path = tmp_path / "memory.key"
    opened = recorded_opens(monkeypatch)
    monkeypatch.setattr(os, failing, broken)
    with pytest.raises(OSError):
        create_memory_key(path, database=tmp_path / "palace.db")
    monkeypatch.undo()
    assert opened
    assert not any(is_open(descriptor) for descriptor in opened)
    assert not path.exists()
    create_memory_key(path, database=tmp_path / "palace.db")
    KeyFileSecretStore(path).read_memory_key()


def test_a_new_key_opens_a_memory_and_no_second_is_made_for_it(tmp_path):
    from mindpalace import MindPalace
    from mindpalace.store.sqlite import DATABASE

    directory = tmp_path / "memory"
    path = tmp_path / "memory.key"
    create_memory_key(path, database=directory / DATABASE)
    key = KeyFileSecretStore(path).read_memory_key()
    with MindPalace(directory, key.value):
        pass
    path.unlink()
    with pytest.raises(KeyExists):
        create_memory_key(path, database=directory / DATABASE)
    assert not path.exists()


# The Conversation key, the second key, made, kept and refused by the
# first one's rules.


def conversation_refused(path):
    try:
        KeyFileSecretStore(path.with_name("memory.key"),
                           path).read_conversation_key()
    except ConversationKeyFileRefused as error:
        assert isinstance(error, ConversationKeyUnavailable)
        return error
    raise AssertionError("the key was read")


def test_the_two_keys_are_read_each_from_its_own_file(tmp_path):
    store = KeyFileSecretStore(written(tmp_path / "memory.key", b"ab" * 32),
                               written(tmp_path / "other.key", b"cd" * 32))
    assert store.read_memory_key().value == "ab" * 32
    assert store.read_conversation_key().value == "cd" * 32
    assert "cd" * 32 not in repr(store.read_conversation_key())


def test_a_conversation_key_that_is_missing_says_so(tmp_path):
    assert conversation_refused(tmp_path / "conversation.key").reason == \
        "key_missing"
    with pytest.raises(ConversationKeyUnavailable) as raised:
        KeyFileSecretStore(tmp_path / "memory.key").read_conversation_key()
    assert raised.value.reason == "key_missing"


@pytest.mark.parametrize("content", CONTENTS.values(), ids=CONTENTS.keys())
def test_a_file_that_holds_no_conversation_key_is_refused(tmp_path, content):
    key = secrets.token_hex(32)
    path = written(tmp_path / "conversation.key", content(key))
    error = conversation_refused(path)
    assert error.reason == "key_refused" and key not in str(error)
    assert "Conversation key" in str(error) and str(path) in str(error)


def test_a_conversation_key_open_to_others_is_refused(tmp_path):
    path = written(tmp_path / "conversation.key", KEY.encode(), 0o640)
    error = conversation_refused(path)
    assert error.reason == "key_refused" and KEY not in str(error)


def test_a_new_conversation_key_is_its_owners_and_made_once(tmp_path):
    path, database = tmp_path / "conversation.key", tmp_path / "record.db"
    create_conversation_key(path, database=database)
    assert mode(path) == 0o600
    held = path.read_text()
    assert re.fullmatch("[0-9a-f]{64}", held)
    with pytest.raises(KeyExists):
        create_conversation_key(path, database=database)
    path.unlink()
    database.write_bytes(b"")
    with pytest.raises(KeyExists, match="conversation record"):
        create_conversation_key(path, database=database)
    assert not path.exists()


# The keys of a module's two clients, each by what reads it: the agent's, and
# Theophilus's own.
CLIENTS = {"read_client_key": "clients", "read_host_key": "hosts"}


@pytest.fixture(params=CLIENTS)
def client(tmp_path, request):
    """Writes the file of one of a module's clients' keys, and gives what
    reads it, by the module's ID, with that ID."""
    def make(content=KEY.encode(), permissions=0o600):
        path = written(tmp_path / "client.key", content, permissions)
        store = KeyFileSecretStore(tmp_path / "memory.key", **{
            CLIENTS[request.param]: {"lamp": path}})
        return getattr(store, request.param), "lamp"
    return make


def test_a_clients_key_is_read_from_its_own_file_afresh_at_each_read(
        tmp_path, client):
    read, id = client(f"{KEY}\n".encode())
    assert read(id) == ClientKey(KEY)
    other = secrets.token_hex(32)
    written(tmp_path / "client.key", other.encode())
    assert read(id) == ClientKey(other)
    assert other not in repr(read(id))


def test_the_keys_of_a_modules_two_clients_are_not_each_others(tmp_path):
    theirs, ours = secrets.token_hex(32), secrets.token_hex(32)
    store = KeyFileSecretStore(
        tmp_path / "memory.key",
        clients={"lamp": written(tmp_path / "agent.key", theirs.encode())},
        hosts={"lamp": written(tmp_path / "host.key", ours.encode())})
    assert store.read_client_key("lamp") == ClientKey(theirs)
    assert store.read_host_key("lamp") == ClientKey(ours)


def client_refused(read, id):
    """The refusal of a client's key. This frame, the first of its
    traceback, holds nothing of the file."""
    try:
        read(id)
    except ClientKeyUnavailable as error:
        return error
    raise AssertionError("the key was read")


@pytest.mark.parametrize("content", CONTENTS.values(), ids=CONTENTS.keys())
def test_a_file_that_holds_no_clients_key_is_refused(client, content):
    key = secrets.token_hex(32)
    error = client_refused(*client(content(key)))
    assert error.reason == "key_refused" and key not in str(error)
    assert held_in_locals(error, key) == []


@pytest.mark.parametrize("permissions", [0o640, 0o604, 0o620, 0o601])
def test_a_clients_key_open_to_others_is_refused(client, permissions):
    error = client_refused(*client(KEY.encode(), permissions))
    assert error.reason == "key_refused" and KEY not in str(error)


def test_a_clients_key_that_is_missing_says_so(tmp_path, client):
    read, id = client()
    (tmp_path / "client.key").unlink()
    assert client_refused(read, id).reason == "key_missing"
    assert client_refused(read, "another").reason == "key_missing"
