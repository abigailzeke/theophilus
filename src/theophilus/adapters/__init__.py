"""The adapters (docs/theophilus.md, 4).

  inbound   the API server, the Scheduler and the Worker, through which
            work comes in; each calls the use cases
  outbound  one behind each port, implementing it

No adapter imports another."""
