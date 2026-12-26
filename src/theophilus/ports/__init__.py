"""The ports: the interfaces through which Theophilus reaches what stands
behind them, each replaceable.

  memory        the Memory port: Mind Palace
  conversation  the Conversation port: the host's own record of the
                conversation, which the App shows
  provider      the Provider port: a provider
  secret_store  the Secret store port: the Memory key, the Conversation
                key, and the agent's key to each module
  module_server the Module server port: a module, a service installed with
                Theophilus
  log           the Log port: the log
  files         the Files port: the bytes of the files messages carry
  notices       the Notices port: every open App, told that something it
                reads has changed
  usage_store   the Usage store port: the account's latest usage
"""
