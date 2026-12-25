"""The evaluation sets of the memory service: how well a model follows the
prompts of extract, decide and decide_event, with checks made in code. Run them
as python -m evals.palace.

  sets                the three, each with its cases and how one is run
  cases               those of extract, each a few invented messages, and what
                      must be in the episodes that a model writes of them, and
                      what must not
  decide_cases        those of decide, and decide_event_cases those of
                      decide_event, each records written by hand, with by_hand
  runner              a case of extract through the service's own
                      consolidation, on a memory of its own
  direct              a case of the other two by one call of its function
  sources             where the answers come from: a model, or a recording of
                      one

It imports nothing of the released memory, whose set is the package round
it."""
