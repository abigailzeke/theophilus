"""The agent's photo: the class that keeps the picture the user gives the
agent, shown in the App's arch, and the readers that check a picture by
its own bytes.

The photo is one file of Theophilus's own, FILE_NAME in the directory it
is given, the Settings file's: apart from the Workspace and from the
memory, which knows nothing of it. It is written whole and atomically (a
new file beside it, synced, moved over it), readable by its owner only,
and replaced whole by the next. The agent is told nothing of it.

Only a small picture is kept, whoever sent it: the App prepares one, and
nothing the App says of it is trusted. A picture is a JPEG, a PNG or a
WebP by its first bytes, never by a name or a stated type. It holds at
most LIMIT bytes, and its width and height, read from its own header, are
each 1 to SIDE pixels. Its reader reads its structure whole, to its last
byte, with the standard library only: a JPEG's segments and scans to its
end; a PNG's chunks, each with its CRC, to IEND, its image data inflated
by zlib to exactly the length its header gives; a WebP's RIFF chunks to
the size its header gives. PhotoRefused is raised, and nothing written,
for a file cut short, one with anything after its end, one that begins as
one type and goes on as another, an animated picture, an SVG, an HTML
page, and any other file. A JPEG's and a WebP's pixels are not decoded;
a PNG's rows are inflated and counted, not unfiltered.

The photo read back is checked again in the same way whenever its file
has changed, and only then. So a file put in its place by anything else
is never served, and reading an unchanged file costs one look at its
directory entry. A thing in its place that is not a readable file (a
link, a folder, a FIFO, a file too large or one that cannot be opened),
or a file that is not a picture, reads as no photo, with the reason, and
never raises. Its version is a digest of its bytes, so a changed photo
gets a new one and an unchanged one keeps its own.

A save that is cut off can leave its new file half written beside the
photo; the next save removes it.

The check, picture_of, takes its limits as parameters, LIMIT and SIDE
unless given others, so that a picture a message carries is checked by
the same readers with limits of its own.

  JPEG  the frame of a baseline, extended or progressive picture, of 8
        bits, with 1 to 4 components, before its first scan; nothing
        after its EOI
  PNG   IHDR first, with a known depth and colour type; PLTE where the
        colour type needs it; IDAT, whose joined bodies are one zlib
        stream that inflates to exactly the rows the header gives,
        including the seven passes of an interlaced picture, with nothing
        after it; every critical chunk a known one; no animation; nothing
        after IEND
  WebP  a lossy picture (VP8 ), a lossless one (VP8L), or either inside
        the extended format (VP8X) at the canvas's size, with no
        animation"""

import contextlib
import fnmatch
import hashlib
import os
import stat
import tempfile
import threading
import zlib
from dataclasses import dataclass
from functools import partial
from pathlib import Path

# The photo's file, in the directory it is kept in.
FILE_NAME = "agent-photo"

# The most bytes a photo may hold (a megabyte), and the most pixels on
# either side.
LIMIT = 1024 * 1024
SIDE = 4096

# The three types, by the media type each is served with.
JPEG = "image/jpeg"
PNG = "image/png"
WEBP = "image/webp"

# Why a picture is refused, each a word the log keeps.
TOO_LARGE = "too_large"
NOT_A_PHOTO = "not_a_photo"
UNREADABLE = "unreadable"
TOO_MANY_PIXELS = "too_many_pixels"

# Why a thing in the photo's place is no photo, besides those: a link, not
# a regular file, or a file that cannot be read.
LINK = "link"
NOT_A_FILE = "not_a_file"
CANNOT_READ = "cannot_read"

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class PhotoRefused(ValueError):
    """A picture refused. reason is one of the four words above, and the
    message says why without naming a path."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


class _Broken(Exception):
    """A picture whose structure cannot be read whole."""


@dataclass(frozen=True)
class Picture:
    """What a picture's own bytes say of it: its type, as a media type, and
    its width and height in pixels."""
    type: str
    width: int
    height: int


@dataclass(frozen=True)
class Photo:
    """The photo kept: its bytes, what they say of it, and its version, a
    digest of the bytes."""
    data: bytes
    picture: Picture
    version: str

    @property
    def type(self) -> str:
        return self.picture.type


@dataclass(frozen=True)
class Reading:
    """What a reading of the photo found.

    photo is the photo, or None. checked is whether the file was read and
    checked, or the last result was returned again because the file is
    unchanged. reason, when a thing in its place is no photo, is one of
    the reasons above; a missing file has none."""
    photo: Photo | None
    checked: bool
    reason: str | None = None


def version_of(data: bytes) -> str:
    """Return a photo's version: the first 32 hex digits of its SHA-256."""
    return hashlib.sha256(data).hexdigest()[:32]


# The most first bytes picture_type reads.
HEAD = 12


def picture_type(data: bytes) -> str | None:
    """Return the type a picture's first bytes say it is, JPEG, PNG or
    WebP, or None. At most its first HEAD bytes are read."""
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if data.startswith(_PNG_SIGNATURE):
        return PNG
    if len(data) >= HEAD and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return WEBP
    return None


def picture_of(data: bytes, limit: int = LIMIT, side: int = SIDE) -> Picture:
    """Return what data is, checked by its own bytes alone.

    Raises PhotoRefused for anything but a JPEG, a PNG or a WebP of at most
    limit bytes and side pixels on either side, read whole. The photo's
    own are LIMIT and SIDE."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("a picture is bytes")
    data = bytes(data)
    if len(data) > limit:
        raise PhotoRefused(TOO_LARGE, f"A photo holds at most {limit:,} "
                                      f"bytes.")
    kind = picture_type(data)
    if kind is None:
        raise PhotoRefused(NOT_A_PHOTO, "A photo is a JPEG, a PNG or a "
                                        "WebP.")
    reader = {JPEG: _jpeg, PNG: partial(_png, side=side), WEBP: _webp}[kind]
    try:
        width, height = reader(data)
    except _Broken:
        raise PhotoRefused(UNREADABLE, "This picture cannot be read whole "
                                       "as the type it begins as.") from None
    if width < 1 or height < 1:
        raise PhotoRefused(UNREADABLE, "This picture has no pixels.")
    if width > side or height > side:
        raise PhotoRefused(TOO_MANY_PIXELS, f"A photo is at most {side:,} "
                                            f"pixels wide and {side:,} "
                                            f"high.")
    return Picture(kind, width, height)


# The name prefix of a save's new file, until it is moved over the photo.
_PREFIX = f".{FILE_NAME}."
_SUFFIX = ".new"


class AgentPhoto:
    """The agent's photo, FILE_NAME in directory: read, saved whole over
    the one before, and removed.

    Saves and removals run one at a time. A reading's result is kept with
    the directory entry it was found for, and returned again while that
    entry is unchanged."""

    def __init__(self, directory: Path) -> None:
        self.path = Path(directory) / FILE_NAME
        self._lock = threading.Lock()
        # The directory entry the last reading was for, and what it found;
        # None until there is one. A save or a removal changes the entry, so
        # the next reading reads the file again.
        self._known: tuple[object, Photo | None, str | None] | None = None

    def read(self) -> Reading:
        """Return the photo, or None when there is none.

        The file is read and checked again only when its directory entry has
        changed since the last reading: its device, inode, mode, size and
        last change times. No photo, each with its reason: a missing file,
        a link, not a regular file, a file over LIMIT bytes, one that cannot
        be read, and one picture_of refuses. Never raises for what is in
        the photo's place."""
        entry = self._entry()
        with self._lock:
            known = self._known
        if known is not None and known[0] == entry:
            return Reading(known[1], False, known[2])
        entry, photo, reason = self._check(entry)
        with self._lock:
            self._known = (entry, photo, reason)
        return Reading(photo, True, reason)

    def _entry(self) -> object:
        """Return the file's directory entry, as a reading tells it apart
        from another: None when it is missing, and the error number when
        its folder cannot be searched."""
        try:
            return _entry_of(os.stat(self.path, follow_symlinks=False))
        except FileNotFoundError:
            return None
        except OSError as error:
            return ("error", error.errno)

    def _check(self, entry: object
               ) -> tuple[object, Photo | None, str | None]:
        """Read the file and check it. Returns the entry of the file read,
        the photo or None, and the reason for none."""
        if entry is None:
            return None, None, None
        if not isinstance(entry, tuple) or entry[0] == "error":
            return entry, None, CANNOT_READ
        mode, size = entry[2], entry[3]
        if stat.S_ISLNK(mode):
            return entry, None, LINK
        if not stat.S_ISREG(mode):
            return entry, None, NOT_A_FILE
        if size > LIMIT:
            return entry, None, TOO_LARGE
        try:
            descriptor = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW |
                                 os.O_CLOEXEC | os.O_NONBLOCK)
        except FileNotFoundError:
            return None, None, None
        except OSError:
            return entry, None, CANNOT_READ
        try:
            found = os.fstat(descriptor)
            entry = _entry_of(found)
            if not stat.S_ISREG(found.st_mode):
                return entry, None, NOT_A_FILE
            if found.st_size > LIMIT:
                return entry, None, TOO_LARGE
            data = b""
            while len(data) <= LIMIT:
                piece = os.read(descriptor, LIMIT + 1 - len(data))
                if not piece:
                    break
                data += piece
        except OSError:
            return entry, None, CANNOT_READ
        finally:
            os.close(descriptor)
        try:
            picture = picture_of(data)
        except PhotoRefused as refused:
            return entry, None, refused.reason
        return entry, Photo(data, picture, version_of(data)), None

    def save(self, data: bytes) -> Photo:
        """Keep data as the photo, over the one before, once picture_of
        accepts it.

        Raises PhotoRefused, writing nothing, when it does not. First
        removes whatever a cut-off save left half written."""
        picture = picture_of(data)
        data = bytes(data)
        with self._lock:
            directory = self.path.parent
            _remove_leftovers(directory)
            descriptor, temporary = tempfile.mkstemp(
                prefix=_PREFIX, suffix=_SUFFIX, dir=directory)
            try:
                os.fchmod(descriptor, 0o600)
                with os.fdopen(descriptor, "wb") as file:
                    file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
                os.replace(temporary, self.path)
            except BaseException:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(temporary)
                raise
            _sync_directory(directory)
        return Photo(data, picture, version_of(data))

    def remove(self) -> bool:
        """Remove the photo. Returns whether there was a file to remove."""
        with self._lock:
            try:
                os.unlink(self.path)
            except FileNotFoundError:
                return False
            _sync_directory(self.path.parent)
        return True


def _entry_of(found: os.stat_result) -> tuple[int, int, int, int, int, int]:
    """Return a file's entry, as a reading tells it apart from another."""
    return (found.st_dev, found.st_ino, found.st_mode, found.st_size,
            found.st_mtime_ns, found.st_ctime_ns)


def _remove_leftovers(directory: Path) -> None:
    """Remove the new files that cut-off saves left in directory: each a
    file or a link named as a save names its own. A folder so named is
    left."""
    for name in os.listdir(directory):
        if fnmatch.fnmatchcase(name, f"{_PREFIX}*{_SUFFIX}"):
            with contextlib.suppress(OSError):
                if not os.path.isdir(directory / name) or \
                        os.path.islink(directory / name):
                    os.unlink(directory / name)


def _sync_directory(directory: Path) -> None:
    """Flush the directory's entries, as just changed, to disk."""
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


# The readers. Each takes the whole file, returns its width and height, and
# raises _Broken for a structure it cannot read whole.


def _u16(data: bytes, at: int) -> int:
    return int.from_bytes(data[at:at + 2], "big")


def _u32(data: bytes, at: int) -> int:
    return int.from_bytes(data[at:at + 4], "big")


def _le(data: bytes, at: int, size: int) -> int:
    return int.from_bytes(data[at:at + size], "little")


# The JPEG markers with a length that a picture a browser shows may hold:
# the frames of a baseline, extended and progressive picture, the Huffman
# tables, a scan, the quantisation tables, the restart interval, the
# application segments and a comment.
_FRAMES = frozenset({0xC0, 0xC1, 0xC2})
_SEGMENTS = _FRAMES | {0xC4, 0xDA, 0xDB, 0xDD, 0xFE} | set(range(0xE0, 0xF0))
_SCAN = 0xDA
_END = 0xD9


def _jpeg(data: bytes) -> tuple[int, int]:
    """Return a JPEG's width and height, from its frame, once every segment
    and scan has been read to its EOI, which ends the file."""
    size = len(data)
    at = 2
    frame: tuple[int, int] | None = None
    scans = 0
    while True:
        if at >= size or data[at] != 0xFF:
            raise _Broken("a marker was expected")
        while at < size and data[at] == 0xFF:
            at += 1
        if at >= size:
            raise _Broken("cut short")
        code = data[at]
        at += 1
        if code == _END:
            if at != size:
                raise _Broken("something follows the end")
            break
        if code not in _SEGMENTS:
            raise _Broken("a marker a photo does not hold")
        if at + 2 > size:
            raise _Broken("cut short")
        length = _u16(data, at)
        end = at + length
        if length < 2 or end > size:
            raise _Broken("a segment that does not fit")
        body = data[at + 2:end]
        if code in _FRAMES:
            if frame is not None or len(body) < 6:
                raise _Broken("a second frame, or a frame cut short")
            components = body[5]
            if body[0] != 8 or not 1 <= components <= 4 or \
                    len(body) != 6 + 3 * components:
                raise _Broken("a frame of another shape")
            frame = (_u16(body, 3), _u16(body, 1))
        at = end
        if code == _SCAN:
            if frame is None or not body or \
                    len(body) != 4 + 2 * body[0] or not 1 <= body[0] <= 4:
                raise _Broken("a scan before its frame, or of another shape")
            scans += 1
            # The entropy-coded data, up to the next marker that is neither
            # a zero stuffed after 0xFF nor a restart.
            while True:
                found = data.find(b"\xff", at)
                if found < 0 or found + 1 >= size:
                    raise _Broken("cut short")
                following = data[found + 1]
                if following == 0x00 or 0xD0 <= following <= 0xD7:
                    at = found + 2
                    continue
                at = found
                break
    if frame is None or not scans:
        raise _Broken("no frame, or no scan")
    return frame


# The bit depths each PNG colour type may have, and its channels.
_PNG_DEPTHS = {0: {1, 2, 4, 8, 16}, 2: {8, 16}, 3: {1, 2, 4, 8},
               4: {8, 16}, 6: {8, 16}}
_PNG_CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}

# The seven passes of an interlaced PNG: each pass's first column and row,
# and its step across and down.
_ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
          (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))

# The chunks of an animated PNG.
_PNG_ANIMATION = frozenset({b"acTL", b"fcTL", b"fdAT"})

# Bytes of image data inflated at a time: the most of it held at once.
_INFLATE_STEP = 64 * 1024


def _png(data: bytes, side: int = SIDE) -> tuple[int, int]:
    """Return a PNG's width and height, from IHDR, once every chunk, each
    with its CRC, has been read to IEND, which ends the file. Its image
    data is inflated only when neither side is over side."""
    size = len(data)
    at = len(_PNG_SIGNATURE)
    header: tuple[int, int, int, int, int] | None = None
    palette = ended = False
    image: list[bytes] = []
    while at < size:
        if at + 8 > size:
            raise _Broken("cut short")
        length = _u32(data, at)
        kind = data[at + 4:at + 8]
        end = at + 12 + length
        if length > 2 ** 31 - 1 or end > size:
            raise _Broken("a chunk that does not fit")
        if not kind.isalpha() or not kind.isascii():
            raise _Broken("a chunk with no name")
        body = data[at + 8:at + 8 + length]
        if zlib.crc32(kind + body) != _u32(data, end - 4):
            raise _Broken("a chunk whose CRC does not match")
        if header is None:
            if kind != b"IHDR" or length != 13:
                raise _Broken("no IHDR first")
            width, height = _u32(body, 0), _u32(body, 4)
            depth, colour, compression, filtering, interlace = body[8:13]
            if colour not in _PNG_DEPTHS or depth not in _PNG_DEPTHS[colour] \
                    or compression or filtering or interlace not in (0, 1) \
                    or not 1 <= width <= 2 ** 31 - 1 \
                    or not 1 <= height <= 2 ** 31 - 1:
                raise _Broken("a header of another shape")
            header = (width, height, colour, depth, interlace)
        elif kind == b"IHDR":
            raise _Broken("a second IHDR")
        elif kind == b"PLTE":
            palette = True
        elif kind == b"IDAT":
            image.append(body)
        elif kind in _PNG_ANIMATION:
            raise _Broken("an animated picture")
        elif kind == b"IEND":
            if length:
                raise _Broken("an IEND that holds something")
            at = end
            ended = True
            break
        elif kind[:1].isupper():
            raise _Broken("a critical chunk that is not known")
        at = end
    if not ended or at != size:
        raise _Broken("cut short, or something follows the end")
    if header is None or not image or (header[2] == 3 and not palette):
        raise _Broken("no image data, or no palette where one is needed")
    width, height, colour, depth, interlace = header
    # A picture too large is refused for its size, before inflating it.
    if width <= side and height <= side:
        _inflates_to(b"".join(image),
                     _png_rows(width, height, colour, depth, interlace))
    return width, height


def _png_rows(width: int, height: int, colour: int, depth: int,
              interlace: int) -> int:
    """Return how many bytes a PNG's image data inflates to, by its header.

    Each row is a filter byte and its pixels' bits, rounded up to a byte;
    an interlaced picture has the rows of each of its seven passes that has
    pixels."""
    bits = _PNG_CHANNELS[colour] * depth

    def rows(across: int, down: int) -> int:
        return 0 if not across or not down else \
            down * (1 + (across * bits + 7) // 8)

    if not interlace:
        return rows(width, height)
    return sum(rows(max(0, -(-(width - left) // step_across)),
                    max(0, -(-(height - top) // step_down)))
               for left, top, step_across, step_down in _ADAM7)


def _inflates_to(stream: bytes, size: int) -> None:
    """Raise _Broken unless stream is one zlib stream that inflates to
    exactly size bytes, with nothing after its end.

    It is inflated _INFLATE_STEP bytes at a time, each counted and
    discarded, and stops as soon as it passes size. So no stream holds
    more than a step at once, or makes more work than its header allows."""
    inflater = zlib.decompressobj()
    total = 0
    pending = stream
    try:
        while not inflater.eof:
            out = inflater.decompress(pending, _INFLATE_STEP)
            total += len(out)
            if total > size:
                raise _Broken("more image data than its header gives")
            pending = inflater.unconsumed_tail
            if not pending and len(out) < _INFLATE_STEP:
                break
    except zlib.error:
        raise _Broken("image data that is not a zlib stream") from None
    if not inflater.eof or inflater.unused_data or \
            inflater.unconsumed_tail or total != size:
        raise _Broken("image data that is not exactly its header's rows")


def _webp(data: bytes) -> tuple[int, int]:
    """Return a WebP's width and height, once its RIFF chunks have been
    read to the size its header gives, which is the file's own."""
    size = len(data)
    if _le(data, 4, 4) + 8 != size:
        raise _Broken("a size that is not the file's")
    at = 12
    chunks: list[tuple[bytes, bytes]] = []
    while at < size:
        if at + 8 > size:
            raise _Broken("cut short")
        kind = data[at:at + 4]
        length = _le(data, at + 4, 4)
        end = at + 8 + length + (length & 1)
        if end > size:
            raise _Broken("a chunk that does not fit")
        chunks.append((kind, data[at + 8:at + 8 + length]))
        at = end
    if not chunks:
        raise _Broken("no chunk")
    first, body = chunks[0]
    if first in (b"VP8 ", b"VP8L"):
        if len(chunks) != 1:
            raise _Broken("more than one chunk in the simple format")
        return _vp8(body) if first == b"VP8 " else _vp8l(body)
    if first != b"VP8X" or len(body) != 10:
        raise _Broken("no image chunk first")
    if body[0] & 0x02:
        raise _Broken("an animated picture")
    canvas = (_le(body, 4, 3) + 1, _le(body, 7, 3) + 1)
    kinds = [kind for kind, _ in chunks[1:]]
    if b"ANIM" in kinds or b"ANMF" in kinds:
        raise _Broken("an animated picture")
    images = [(kind, part) for kind, part in chunks[1:]
              if kind in (b"VP8 ", b"VP8L")]
    if len(images) != 1:
        raise _Broken("not exactly one image chunk")
    kind, part = images[0]
    inner = _vp8(part) if kind == b"VP8 " else _vp8l(part)
    if inner != canvas:
        raise _Broken("an image of another size than its canvas")
    return canvas


def _vp8(body: bytes) -> tuple[int, int]:
    """Return a lossy WebP's width and height, from its key frame header."""
    if len(body) < 10 or body[3:6] != b"\x9d\x01\x2a":
        raise _Broken("no key frame's start")
    tag = _le(body, 0, 3)
    if tag & 1 or (tag >> 1) & 7 > 3 or not (tag >> 4) & 1 or \
            tag >> 5 > len(body) - 10:
        raise _Broken("a frame tag of another shape")
    return _le(body, 6, 2) & 0x3FFF, _le(body, 8, 2) & 0x3FFF


def _vp8l(body: bytes) -> tuple[int, int]:
    """Return a lossless WebP's width and height, from its header."""
    if len(body) < 5 or body[0] != 0x2F:
        raise _Broken("no lossless signature")
    bits = _le(body, 1, 4)
    if bits >> 29:
        raise _Broken("a version that is not known")
    return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
