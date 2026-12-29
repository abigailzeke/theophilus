"""The evaluation sets of the memory service: how well a model follows the
prompts of extract, decide, decide_event and the two updates of a profile, with
checks made in code. Run them as python -m evals.palace.

  sets                the five, each with its cases and how one is run
  cases               those of extract, each a few invented messages, and what
                      must be in the episodes that a model writes of them, and
                      what must not
  decide_cases        those of decide, and decide_event_cases those of
                      decide_event, each records written by hand, with by_hand
  update_entity_cases those of the update of a person's profile, and
                      update_relationship_cases of that of two people's, each
                      a profile written by hand with what is new to it or
                      otherwise since
  profile_checks      what the checks of these two ask
  runner              a case of extract through the service's own
                      consolidation, on a memory of its own
  direct              a case of any other by one call of its function
  sources             where the answers come from: a model, or a recording of
                      one

It imports nothing of the released memory, whose set is the package round
it."""
