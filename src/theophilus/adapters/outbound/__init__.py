"""The outbound adapters.

There is one behind each port except the Notices port, whose notice
board is theophilus.notices, and a reader of a Claude Code configuration
file's MCP servers.

  mind_palace          the Memory port: Mind Palace
  sqlite_conversation  the Conversation port: the record's file
  claude_code          the Provider port: Claude Code
  key_file             the Secret store port: the two keys' files
  sqlite_log           the Log port: the log database
  workspace_files      the Files port: the Workspace
  usage_file           the Usage store port: the usage's file
  claude_code_servers  the servers a Claude Code configuration file
                       offers to Connections
"""
