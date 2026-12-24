"""The outbound adapters.

There is one behind each port except the Notices port, whose notice
board is theophilus.notices; what starts the provider's program for the
Provider port's; and a reader of a Claude Code configuration file's MCP
servers.

  mind_palace          the Memory port: Mind Palace
  claude_code          the Provider port: Claude Code
  child_process        starts each run of Claude Code as a child process
  key_file             the Secret store port: the Memory key's file
  sqlite_log           the Log port: the log database
  workspace_files      the Files port: the Workspace
  usage_file           the Usage store port: the usage's file
  claude_code_servers  the servers a Claude Code configuration file
                       offers to Connections
"""
