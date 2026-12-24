"""The MCP server, written by hand on the standard library: the one part of
the service that knows the protocol.

  mcp_server     the HTTP server and its one endpoint
  mcp_messages   the protocol's messages, and the checks of a request
  mcp_check      the client of the command check
  tools          the tools, by the key each is listed to"""
