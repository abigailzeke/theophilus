"""The memory's functions, with no protocol and no SQL: what each tool of
the MCP server does, and the command restore. They know the ports alone.

  memory      the function of each tool that rests on the database
  matches     what a search finds, over every kind of record
  moments     a moment as the agent gives it and is given it
  episodes    how an episode is written, and as the agent is given it
  parties     the user and the agent, made and named by their messages
  people      whom a name or an ID stands for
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
  segments       how the messages of a run are cut into what one call reads
  known          the people and the names that are given beside them
  lines          how a record stands in a prompt
  quoting        stored text in a prompt, where it passes for nothing else
  templates      the prompts, in the folder prompts
  answers        what is wrong with an answer of extract
  reasons        how the next attempt is told of it"""
