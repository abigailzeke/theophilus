"""The ports the core reaches the outside through.

  db        the database, whose adapter is outbound/sqlite
  words     what a word is, which the core and that adapter hold alike
  names     when two names are one, which both hold alike too
  log       the service's log, which the module service_log is
  provider  a provider of models, whose adapter is outbound/claude_code
  settings  the settings, which the module settings reads and changes
  files     how the two that lie in a plain file say that it cannot be
            used"""
