"""The memory's functions, with no protocol and no SQL: what each tool of
the MCP server does, and the command restore. They know the ports alone.

  memory      the function of each tool that rests on the database
  matches     what a search finds, over every kind of record
  moments     a moment as the agent gives it and is given it
  episodes    how an episode is written, and as the agent is given it
  events      how an event is written, out of the episodes that are one thing,
              and as the agent is given it
  whose       whose profile a thing goes to, and what waits for one
  stale       what marks a profile as out of date
  requests    a request that waits to be kept in the instructions
  parties     the user and the agent, made and named by their messages
  people      whom a name or an ID stands for
  profiles    a profile as the agent asks for it and is given it
  references  how a stored text names somebody, and is given with the names
              of the day
  edits       the edits of a text
  texts       the text that the agent writes to be kept
  emoji       the emoji made with characters that show nothing
  versions    how a version is made, and an earlier one restored
  choices     what the user chooses: the provider, its model and the hour
  storage     a failure of the database, given as the memory's own
  log_entries the service's log, as a host reads it
  failures    the failures a function ends in, each of a kind
  limits      the limits, in one place
  json_text   JSON as every answer is written, by which a result is measured
  schemas     a value held to a JSON Schema
  times       a time as it is given and returned
  ids         the ID of a record
  words       the words of a search
  excerpts    the part of a text round the words found in it
  cursors     the cursor of a page

And the consolidation, in which a model turns the messages into records:

  consolidation  the runs: what a host asks for, their thread and their ends
  running        one run while it works, and what its functions are given
  access         the database as a run uses it, which waits for its turn
  extract        the first of its functions, which writes the episodes
  segments       how the messages of a run are cut into what one call reads,
                 which of them could not be read, what has been read by now,
                 and how much is not
  known          the people and the names that are given beside them
  decide         the second, which says which episodes are one thing, and
                 writes the events
  decided        what a run has decided about, and what is left to it
  batches        how new episodes are put into what one call decides about
  gathered       what the database is asked for a batch and for its joins
  deciding       what one call of decide is given, and the room of each part
  candidates     which earlier records are given beside a batch
  common_words   the words by which no earlier record is looked for
  standing       what is kept of an answer of decide
  joins          what one call of decide_event is given
  update         the third, which brings each profile up to date
  owed           what each profile has still to be told, since it is new to it
                 or has changed under it
  updating       what one call of an update is given of a profile, that of a
                 person or of two people, and what its answer makes of it
  passages       the edits of a profile, each of a passage of one part
  lines          how a record stands in a prompt
  quoting        stored text in a prompt, where it passes for nothing else
  templates      the prompts, in the folder prompts
  answers        what is wrong with an answer of each function
  reasons        how the next attempt is told of it"""
