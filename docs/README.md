# Documentation

| Document | Describes |
|---|---|
| [theophilus.md](theophilus.md) | Theophilus: its components, ports, tools, permissions, logging and the two deployments |
| [mind-palace.md](mind-palace.md) | Mind Palace, the long-term memory: what it stores, the wrap-up, the session context and the search |
| [evaluation.md](evaluation.md) | The evaluation set of Mind Palace's prompts, and how to run it |
| [../deploy/docker/README.md](../deploy/docker/README.md) | The Docker deployment: start, settings, stop, update and remove |

## Repository layout

| Path | Holds |
|---|---|
| `src/theophilus/` | the `theophilus` package: ports, use cases, inbound and outbound adapters, Guardrails, User settings, the Tool server and the composition root |
| `src/mindpalace/` | Mind Palace: its facade, logic, prompts and store |
| `web/` | the App's source, built into the `theophilus` package |
| `deploy/docker/` | the single-container Docker deployment |
| `deploy/mac/` | the install, update and removal on a Mac |
| `evals/` | the evaluation set: its cases, recorded outputs and runner |
| `tests/` | the tests, in four sets that each run on their own: `tests/theophilus`, `tests/mindpalace`, `tests/deploy` and `tests/evals` |
