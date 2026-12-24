"""The evaluation set of the memory service: how well a model follows the
prompt of extract, with checks made in code. Run it as python -m evals.palace.

  cases    the cases, each a few invented messages, and what must be in the
           episodes that a model writes of them, and what must not
  runner   a case through the service's own consolidation, on a memory of its
           own
  sources  where the answers come from: a model, or a recording of one

It imports nothing of the released memory, whose set is the package round
it."""
