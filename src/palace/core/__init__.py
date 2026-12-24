"""The memory's functions, with no protocol and no SQL: what each tool of
the MCP server does. They know the ports alone.

  memory      record_message, search_text and read_message
  failures    the failures a function ends in, each of a kind
  limits      the limits, in one place
  json_text   JSON as every answer is written, by which a result is measured
  schemas     a value held to a JSON Schema
  times       a time as it is given and returned
  ids         the ID of a record
  words       the words of a search
  excerpts    the part of a text round the words found in it
  cursors     the cursor of a page"""
