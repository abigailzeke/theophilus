"""The outbound adapters.

There is one behind each port except the Notices port, whose notice
board is theophilus.notices; what starts and ends the provider's program
for the Provider port's; and a reader of a Claude Code configuration
file's MCP servers.

  mind_palace          the Memory port: Mind Palace
  sqlite_conversation  the Conversation port: the record's file
  claude_code          the Provider port: Claude Code
  child_process        starts each run of Claude Code as a child process
  run_keeper           the keeper of one run, which ends it: a program that
                       child_process starts, and that nothing imports
  key_file             the Secret store port: the keys' files
  mcp_modules          the Module server port: the MCP SDK's client, for one
                       module
  sqlite_log           the Log port: the log database
  workspace_files      the Files port: the Workspace
  usage_file           the Usage store port: the usage's file
  claude_code_servers  the servers a Claude Code configuration file
                       offers to Connections
"""
