"""The use cases: the functions that do the work, depending on the ports
alone.

  chat_turn    the Chat turn: answers a message
  first_words  First words: writes the agent's first message
  naming       Naming: names the agent and the user
  wrap_up      Wrap-up: closes a session
  memory_task  the Memory task: runs a memory prompt
  forgetting   Forgetting: forgets the files no message named in time

Beside them, two read-only texts that ship with the package: the
self-description, self_description.txt, which every session's context
opens with, and the instruction for the agent's first words,
first_words.txt.
"""
