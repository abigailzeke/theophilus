"""The memory's limits. A token is four characters, rounded up, and a
character is one Unicode code point."""

from typing import NamedTuple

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

# What follows is in tokens, by tokens, each line's rounded up by itself.

# A prompt, whole: its own words; the reasons for which the answer before was
# refused; and of extract, the messages of a segment as they stand in it,
# those before them, and the people and the earlier mentions together.
PROMPT = 20_000
OWN_WORDS = 3_000
REASONS = 1_000
SEGMENT_AS_IT_STANDS = 8_500
BEFORE = 1_500
KNOWN = 6_000

# Of decide, beside a batch of episodes and the instructions, which are given
# whole: the people and their relationships together; the moments; and what is
# kept free of the episodes of the day for the candidates, with the most that
# these are given.
PEOPLE = 2_000
MOMENTS_GIVEN = 1_000
CANDIDATES_LEAST = 2_000
CANDIDATES_MOST = 8_000

# Of decide_event, the joins of one call.
JOINS = 16_000

# Of an update of a profile, the most that the profile's own limit may be, by
# its line and its parts; the records that it takes in; and what the people
# are called, with who they are. Where more of a profile is broken than stands
# in the most that it may be, the records have what is left.
PROFILE = 7_000
RECORDS = 8_000
NAMED = 1_000

# How many of the profiles that have nothing to take in, and that something has
# changed under, one run makes again.
MADE_AGAIN = 20

# An answer, as its JSON is written.
ANSWER = 13_500

# How long a run may read the database at once, its wait for its turn counted,
# and how long it waits before it asks again for a turn that did not come, or
# for a memory that another process holds, in seconds.
RUN_READING = 30.0
RUN_AGAIN = 1.0

# The messages that a run reads at once to cut them into segments, and the
# episodes to put them into batches.
RUN_MESSAGES = 100
RUN_EPISODES = 100

# How long a call of a model may take, in seconds, how long to wait after each
# that failed before it is made again, and how often an output that is refused
# is asked for in all.
CALL = 300.0
CALL_AGAIN = (10.0, 60.0, 300.0)
ATTEMPTS = 3

# How often a step may end the service, or fail by a fault of the service's
# own, before nothing but its user's hand begins it again.
FAULTS = 3

# How many messages in a row, each asked about by itself, or how many profiles,
# come to no answer before a run takes it that the provider does not give one,
# or, where it has had one or nothing new was among them, asks no more about
# what was set aside before it.
UNANSWERED = 3

# The messages set aside that a run may have whatever it takes in, and of how
# many of its messages one more may be one; and the same of the batches that
# nothing could be kept of, and of the profiles. Of the episodes, of the joins,
# or of what the profiles are to be told, that are asked about again, a run
# asks about no more once AGAIN of them were refused once more, however many
# there are.
ASIDE = 3
ASIDE_IN = 20
AGAIN = 30

# An episode's text, the line that says who a person is, and the one that says
# what a thing is, in characters; and the names of an episode, its people's and
# its mentions' together.
EPISODE = 500
LINE = 200
WHAT = 100
NAMES = 12

# An event's text, in characters.
EVENT = 1_000

# The episodes that decide is asked about at once, and how many records are
# looked for that may tell of the same as one of them: by its words, and by a
# name.
BATCH = 30
BY_WORDS = 4
BY_NAME = 3

# How often a batch whose answers are refused is cut in two, or what one update
# of a profile is told, where it is asked about for the first time; and for how
# many of what stands beside a batch, each of which is why that is not taken, a
# run looks before it leaves the batch to the next.
CUTS = 2
BESIDE = 3

# The episodes of an event that decide_event is given all of, those that join
# it now among them, and how many of a larger one's it is given beside these;
# and by how many of those that a profile took in it is told how an event was.
EVENT_EPISODES = 20
NEWEST_EPISODES = 10

# What is given of the first line of a message that is cut, in characters, and
# how many other names a person's line gives, which are all that a party keeps.
FIRST_LINE = 200
OTHER_NAMES = 10

# What a profile's line and its parts may take of a result, in characters, as
# its JSON is written, so that its names and all else of its row have room
# beside them.
PROFILE_WRITTEN = RESULT - 3_000


class ProfileTokens(NamedTuple):
    """The most tokens of a profile, of its line and its parts together, by
    whose it is: the agent's, the user's, that of the relationship of the two,
    and that of anybody else or of any other two. They are settings."""

    agent: int
    user: int
    parties: int
    other: int


def tokens(text: str) -> int:
    return -(-len(text) // TOKEN)
