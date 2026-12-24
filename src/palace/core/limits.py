"""The memory's limits. A token is four characters, rounded up, and a
character is one Unicode code point."""

TOKEN = 4

# A message, in characters.
KEY = 200
NAME = 200
TEXT = 1_000_000
ATTACHMENTS = 10
ATTACHMENT_NAME = 255
MEDIA_TYPE = 100

# The words of a search, in characters, and the parts that punctuation
# divides one word into.
WORDS = 1_000
WORD_PARTS = 8

# The instructions, and a find and a replace of an edit of them, in
# characters, and the edits of one call. A longer find is in no text of
# theirs, and a longer replace leaves none.
INSTRUCTIONS = 2_000 * TOKEN
EDITS = 20

# The moments there may be, and the longest what and note of one, in
# characters.
MOMENTS = 30
MOMENT = 300

# How long a tool may read the database, and how long it may then look for
# the words in what it found, in seconds.
READING = 3.0

# A tool's result, as its JSON is written, in characters.
RESULT = 8_000 * TOKEN

# The rows of a page.
PAGE = 30

# The entries of the service's log that one call gives.
LOG_ENTRIES = 200

# The part of a record's text that a match gives, and a part of a message,
# in characters.
MATCH = 200 * TOKEN
PART = 6_000 * TOKEN

# What a message's text is cut at in a page of an episode's, in characters.
QUOTED = 2_000 * TOKEN

# The people that a list is asked to be about, and the names that are given in
# the place of one that nobody holds.
ABOUT = 5
NEAREST = 5
