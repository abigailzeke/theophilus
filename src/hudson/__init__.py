"""Hudson as a service of its own: a suite of the user's life tools, which
keeps its own data in one encrypted file and speaks the Model Context
Protocol and nothing else. Its first tool is a scratch pad.

  core/         the tools, which know the ports alone
  ports/        the store's port
  inbound/      the MCP server, over the protocol's own SDK: the operations,
                the gate that knows a request by its key, the HTTP endpoint,
                the deadline of a request, and the client of the command
                check
  outbound/     the store port's adapter, over SQLite with SQLCipher
  folder        the folder HUDSON_DIR names, and its lock
  keys          the key files
  whole_file    a small file written whole
  passing       a folder for a copy that is being made, and what a killed one
                left
  log           what the service says of its own work, on standard error
  names         what the service is called, and its release
  composition   the composition root, and the commands
  __main__      the entry point, run by python -m hudson

A tool is one of the suite's, and an operation is a tool in the protocol's
sense, which the agent calls. It shares no code with theophilus, or with
palace or mindpalace, which are the memory: none of them imports it, and it
imports none of them."""
