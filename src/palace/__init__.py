"""Mind Palace as a service of its own: the long-term memory of one user and
one agent, which speaks the Model Context Protocol and nothing else.

  core/         the memory's functions, which know the ports alone
  ports/        the ports: the db's, the log's, the settings' and the model
                provider's
  inbound/      the MCP server, the one place that knows the protocol
  outbound/     the db port's adapter, over SQLite with SQLCipher, and the
                model provider port's, over Claude Code
  folder        the folder PALACE_DIR names, and its lock
  keys          the key files
  settings      the settings, from variables, settings.json and defaults
  service_log   the service's log of its own work
  whole_file    a small file written whole
  names         what the service is called, and its release
  composition   the composition root, and the commands
  __main__      the entry point, run by python -m palace

It shares no code with theophilus, whose conversation it records, and
neither imports the other. The library mindpalace, the memory of the
releases before this service, is no part of it."""
