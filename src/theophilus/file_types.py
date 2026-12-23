"""What a file a message carries may be: the limits, a file's name, and its
type, decided from its own bytes, never from its name or a header; and the
one object the App reads a file as, file_object.

  a picture  a JPEG, a PNG or a WebP, by its first bytes, read into memory
             for its check, at most PICTURE_BYTES, and read whole by the
             agent's photo's readers, each side at most PICTURE_SIDE
             pixels
  a PDF      it begins with %PDF-
  text       valid UTF-8 with no NUL, checked as it arrives. Its media type
             alone is labelled from its name: text/markdown for .md and
             .markdown, text/csv for .csv, in any case, and text/plain
             otherwise

Anything else is refused, as is a file over MOST_BYTES. A message carries
at most MOST_FILES files. A name is 1 to NAME_LENGTH characters, counted
as code points, with no control character, C0, DEL or C1, no "/" or "\\",
and nothing UTF-8 cannot write. Each refusal has its kind, a word the App
and the log read."""

import codecs
from dataclasses import dataclass
from typing import Any, BinaryIO

from theophilus import agent_photo
from theophilus.agent_photo import (
    HEAD,
    JPEG,
    PNG,
    WEBP,
    PhotoRefused,
    picture_of,
    picture_type,
)

# A mebibyte. The most bytes a file holds, and a picture, which is read
# into memory for its check; the most pixels on a picture's side; the most
# files a message carries; and the most characters of a file's name.
MIB = 1024 * 1024
MOST_BYTES = 20 * MIB
PICTURE_BYTES = 8 * MIB
PICTURE_SIDE = 4096
MOST_FILES = 10
NAME_LENGTH = 255

# The media types a file is kept as, beside the pictures'.
PDF = "application/pdf"
MARKDOWN = "text/markdown"
CSV = "text/csv"
TEXT = "text/plain"

# The extension a file of each type is stored with.
EXTENSIONS = {JPEG: "jpg", PNG: "png", WEBP: "webp", PDF: "pdf",
              MARKDOWN: "md", CSV: "csv", TEXT: "txt"}

# A text's label, by its name's ending, in any case; TEXT for any other.
LABELS = ((".md", MARKDOWN), (".markdown", MARKDOWN), (".csv", CSV))

# Why a file is refused, each a word the App and the log read.
BAD_NAME = "bad_name"
TOO_LARGE = "too_large"
UNSUPPORTED_TYPE = "unsupported_type"
UNREADABLE = "unreadable"
TOO_MANY_PIXELS = "too_many_pixels"

# Each refusal of a picture's check, as the kind a file's refusal is.
_PICTURE_REFUSED = {agent_photo.TOO_LARGE: TOO_LARGE,
                    agent_photo.NOT_A_PHOTO: UNSUPPORTED_TYPE,
                    agent_photo.UNREADABLE: UNREADABLE,
                    agent_photo.TOO_MANY_PIXELS: TOO_MANY_PIXELS}

_PDF_SIGNATURE = b"%PDF-"


class FileRefused(ValueError):
    """A file refused: kind is one of the words above."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True)
class Found:
    """What a file's bytes were found to be: its media type, its size in
    bytes, and a picture's width and height, None for any other file."""
    media_type: str
    bytes: int
    width: int | None = None
    height: int | None = None


def file_object(*, id: str, name: str, media_type: str | None, bytes: int,
                width: int | None, height: int | None,
                direction: str) -> dict[str, Any]:
    """The one object the App reads a file as, everywhere: width and height
    None unless it is a picture, direction "sent" or "presented", and
    media_type None only for a file listed that cannot be opened."""
    return {"id": id, "name": name, "media_type": media_type, "bytes": bytes,
            "width": width, "height": height, "direction": direction}


def is_name(name: object) -> bool:
    """Whether name may be a file's: 1 to NAME_LENGTH code points that
    UTF-8 can write, with no control character and no "/" or "\\"."""
    return isinstance(name, str) and 1 <= len(name) <= NAME_LENGTH and \
        not any(_control(character) or character in "/\\"
                for character in name) and is_utf8(name)


def is_utf8(text: str) -> bool:
    """Whether UTF-8 can write text. A name on disk that is not UTF-8 is
    read with half of a surrogate pair for each byte that is none, and no
    address and no header can carry it."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def label(name: str) -> str:
    """A text's media type, from its name."""
    folded = name.casefold()
    return next((kind for ending, kind in LABELS if folded.endswith(ending)),
                TEXT)


class Checking:
    """A file's type, decided from its bytes as they arrive.

    It is given the file's name and its first bytes, at least HEAD of
    them, or all of them when the file is shorter. Those decide what the
    file must be, a picture of one of the three types, a PDF or text, and
    so its extension. feed is then given every piece of the file in order,
    the first bytes again among them, and end is called after the last.
    Each raises FileRefused as soon as the bytes are refused; once end has
    returned, found is what they are."""

    def __init__(self, name: str, head: bytes) -> None:
        self.name = name
        self.found: Found | None = None
        self._size = 0
        picture = picture_type(head[:HEAD])
        if picture is not None:
            self.media_type = picture
            self._picture: bytearray | None = bytearray()
        else:
            self._picture = None
            self.media_type = PDF if head.startswith(_PDF_SIGNATURE) \
                else label(name)
        self._text = codecs.getincrementaldecoder("utf-8")("strict") \
            if self.media_type in (MARKDOWN, CSV, TEXT) else None
        self.extension = EXTENSIONS[self.media_type]

    def feed(self, piece: bytes) -> None:
        """Take the next piece of the file."""
        self._size += len(piece)
        if self._size > MOST_BYTES:
            raise FileRefused(TOO_LARGE)
        if self._picture is not None:
            if self._size > PICTURE_BYTES:
                raise FileRefused(TOO_LARGE)
            self._picture += piece
        elif self._text is not None:
            if b"\x00" in piece:
                raise FileRefused(UNSUPPORTED_TYPE)
            try:
                self._text.decode(piece)
            except UnicodeDecodeError:
                raise FileRefused(UNSUPPORTED_TYPE) from None

    def end(self) -> Found:
        """Check the file whole, once its last piece is fed, and return what
        it is."""
        width = height = None
        if self._picture is not None:
            try:
                picture = picture_of(bytes(self._picture), PICTURE_BYTES,
                                     PICTURE_SIDE)
            except PhotoRefused as refused:
                raise FileRefused(_PICTURE_REFUSED[refused.reason]) from None
            finally:
                self._picture = bytearray()
            width, height = picture.width, picture.height
        elif self._text is not None:
            try:
                self._text.decode(b"", final=True)
            except UnicodeDecodeError:
                raise FileRefused(UNSUPPORTED_TYPE) from None
        self.found = Found(self.media_type, self._size, width, height)
        return self.found


def begins_as_picture(stream: BinaryIO) -> bool:
    """Whether a file begins as a picture, by the first HEAD bytes of its
    stream, or all of a shorter one: one that does not is none, by
    Checking's own rule, and one that does may still be refused."""
    return picture_type(stream.read(HEAD)) is not None


def found_in(name: str, stream: BinaryIO, size: int, piece: int) -> Found:
    """What a file of that name and size is, the size at most MOST_BYTES,
    decided by Checking from its bytes, read from stream at most piece bytes
    at a time, piece at least HEAD: a PDF's from the first piece alone,
    which holds its signature, and any other file's to its end. Raises
    FileRefused as soon as they are refused."""
    first = stream.read(piece)
    checking = Checking(name, first)
    if checking.media_type == PDF:
        return Found(PDF, size)
    checking.feed(first)
    while more := stream.read(piece):
        checking.feed(more)
    return checking.end()


def _control(character: str) -> bool:
    """Whether a character is a control character: C0, DEL or C1."""
    return ord(character) < 0x20 or 0x7F <= ord(character) <= 0x9F
