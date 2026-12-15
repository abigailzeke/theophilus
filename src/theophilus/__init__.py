"""Theophilus, the orchestrator of a self-hosted personal AI agent for one
user, as docs/theophilus.md designs it.

  ports/              the Memory, Provider, Secret store, Log and Notices
                      ports
  use_cases/          the Chat turn, First words, Naming, Wrap-up and
                      Memory task functions
  adapters/
    inbound/          the API server, the Scheduler and the Worker
    outbound/         Mind Palace, Claude Code, the key file and the SQLite
                      log, each behind its port, and the reader of Claude
                      Code's configuration file
  agent_photo         the agent's photo
  claude_code_tools   Claude Code's tool names and its rule for a server's
                      name
  composition         the composition root
  connections         the settings screen's Connections group
  conversation        the conversation read back
  first_words_runner  the runner of First words
  guardrails          Guardrails
  http_guard          the request checks both HTTP servers share
  notices             the notice board, behind the Notices port
  recording           the recording of the log's entries
  tool_server         the Tool server
  user_settings       User settings
  __main__            the entry point, run by python -m theophilus
"""

__version__ = "0.1.0"
