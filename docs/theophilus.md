# Theophilus

Theophilus is the orchestrator of a self-hosted personal AI agent for one user. It is one Python process that serves the App, runs the agent through Claude Code, decides the agent's permission requests, and keeps the agent's long-term memory in Mind Palace, which [mind-palace.md](mind-palace.md) describes.

| Term | Meaning |
|---|---|
| Model | the remote API that writes replies and requests tool calls |
| Claude Code | the agent harness, and the one provider: it sends prompts to the Model and calls the tools the Model requests |
| agent | the party the user talks to, under the name the user confirms |
| App | the web page Theophilus serves, built from `web/`, and a PWA on a phone |

## Structure

The package `theophilus` is built as ports and adapters. The use cases depend on the ports alone, no adapter imports another, and the composition root, `composition.py`, wires them. `python -m theophilus` runs it.

### Inbound adapters

| Adapter | What it does |
|---|---|
| API server | The HTTP server the App talks to, one thread per request. It answers in JSON or server-sent events, and serves the App's built files from the same origin. |
| Scheduler | A timer. At start and at each start of a day, it wraps up a session left open across it, then requests the memory's rollups. |
| Worker | A thread that runs the memory's tasks one at a time until none is pending, then sleeps until woken. |

### Use cases

| Function | What it does |
|---|---|
| Chat turn | Answers a message: requests the session context, records the message, submits it to the Provider port, streams the reply and records it. |
| First words | Has the agent write the conversation's first message, once both names are confirmed and the memory holds no message. |
| Naming | Gives the two confirmed names to the memory by `set_parties`, then saves them. Once both are confirmed, the API server refuses any other names. |
| Wrap-up | Closes a session by `begin_consolidation`, with who requested it: `user` or `schedule`. |
| Memory task | Takes a task from the memory, submits its prompt to the Provider port, and records the answer. |

### Ports

| Port | Adapter behind it |
|---|---|
| Memory | `adapters/outbound/mind_palace.py`: Mind Palace, opened at first use with the Memory key |
| Provider | `adapters/outbound/claude_code.py`: Claude Code, as two instances, one for the conversation and one for the memory's tasks |
| Secret store | `adapters/outbound/key_file.py`: the Memory key's file |
| Log | `adapters/outbound/sqlite_log.py`: the Log database |
| Notices | `notices.py`: tells every open App that something it reads has changed |

Beside them are Guardrails (`guardrails.py`), User settings (`user_settings.py`), which reads and writes the Settings file, the Tool server (`tool_server.py`), the agent's photo (`agent_photo.py`), the App's Connections settings (`connections.py`), and the log's recording (`recording.py`).

### Files

| File | Where it is |
|---|---|
| Settings file | `settings.json` in `THEOPHILUS_SETTINGS_DIR`: the names, the grants, the MCP server list, the models chosen and the switches the App sets |
| Agent's photo | `agent-photo`, beside the Settings file |
| Memory database | `palace.db` in `THEOPHILUS_MEMORY_DIR`, encrypted with SQLCipher |
| Memory key | the file `THEOPHILUS_MEMORY_KEY_FILE` names |
| Log database | `log.db` in `THEOPHILUS_LOG_DIR`, not encrypted |
| Workspace | the folder `THEOPHILUS_WORKSPACE` names, where the agent works |

Every directory Theophilus makes, and each of these files, is readable by its owner alone. A Memory key file that grants the group or others any permission is refused.

## A message

1. The App sends the message to `POST /api/messages`, with an ID of its own.
2. The Chat turn holds the turn, one lock, until the reply is recorded, so one message is answered at a time.
3. It requests the session context, which opens with `use_cases/self_description.txt`, and records the message in the open session, or a new one.
4. The Provider port starts Claude Code in the Workspace, with the context, the tools, the Tool server and the user's MCP servers.
5. Each permission request Claude Code makes goes through the Tool server's permission tool to Guardrails.
6. The reply streams to the App as server-sent events, and is recorded.

A message sent again with the same ID is recorded once. A message sent while a session is being wrapped up is refused, and the App sends it again.

## The memory's work

- **Wrap-up.** The Scheduler wraps a session up at the hour a day starts, 04:00 by default, which is the memory's own setting; the user does with "Update now". Neither closes a session while a message of it is being answered.
- **Tasks.** The Worker runs each task of the memory through the Provider port, stopped after 300 seconds. While the provider cannot make a call, it waits 5 seconds, then twice as long each time, up to 5 minutes.
- **Rollups.** The Scheduler requests the due summaries of the day, week, month and year at start, and at the start of a day when it wrapped nothing up. The Worker requests them each time it empties the queue.
- **Unsaved sessions.** A session whose consolidation failed is listed in the App, and retried when the user presses Retry.

## Tools

| Source | Tools of a message's run |
|---|---|
| Claude Code's built-in tools | `Read`, `Write`, `Edit`, `Glob`, `Grep`, `Bash`, `WebSearch`, `WebFetch` and `ToolSearch`, and no others |
| Tool server | `search_memory`, the read-only memory search, backed by Mind Palace's `retrieve` |
| External MCP servers | the user's MCP server list and, while "Account connectors" is on, the connectors of the user's Claude account |

The Tool server speaks MCP over the Streamable HTTP transport, on the loopback address, at a port the system picks. It has no authentication, and the agent's shell can reach it, so it serves only the search tool and the permission tool, which gives a request of the agent's own no more than Claude Code's would get.

A server of the list whose name would take the place of the Tool server's or a connector's, or holds `__`, is left out of the run, and logged.

## Claude Code

The adapter starts Claude Code as Anthropic distributes it, as a child process. Each run inherits `CLAUDE_CONFIG_DIR`, which each deployment sets to a configuration directory, with its sign-in, of Theophilus's own.

| Run | How it runs |
|---|---|
| A message | in the session's conversation, by `--resume`, or `--session-id` when there is none, with the tools above, the permission tool by `--permission-prompt-tool`, and the session context by `--append-system-prompt-file` |
| The first words | as a message, with no tool, no MCP server and no connector |
| A memory task | one process per call, with no tools, no saved conversation, an empty working directory, and the answer held to the task's JSON Schema |

- No run loads a settings source, runs a hook or keeps Claude Code's own memory. No message's run compacts its conversation.
- A run's MCP servers and session context are written to files in `THEOPHILUS_RUN_DIR`, readable by their owner alone, and removed when the run ends. Without that folder, both are passed as arguments.
- While the connectors are on, a run waits for them to connect. While they are off, `--strict-mcp-config` holds it to the servers it is given.
- The user chooses in the App a model for the conversation, the memory and the subagents: `Default`, `fable`, `sonnet`, `opus` or `haiku`. Each run reads the choice as it starts.

## Permissions

Guardrails decides each permission request Claude Code sends, in this order:

1. A tool of the Tool server: the search tool is allowed, any other denied.
2. A shell request in a run started while the setting that allows every shell command is on: put to the user with "Allow" and "Deny" alone.
3. A request the saved grants cover: allowed.
4. While a message's turn runs and fewer than 8 requests wait: put to the user, on every open App, and the first answer settles it.
5. Otherwise: denied.

A grant is made from the request's tool and input, never wider than what the App shows, and matched by equality:

| Tool | A grant covers |
|---|---|
| `Bash` | a family: every command whose program is the one named |
| `Write`, `Edit` or `Read` | the file at one path |
| `WebFetch` | one host |
| `WebSearch` | the tool |
| a tool of an External MCP server | the tool, with any input |

A family covers plain commands of granted families joined by `&&`, `||`, `;`, `|` or a line feed. A substitution, a redirection, a subshell, a program that runs another, such as `sudo`, `env` or a shell, or a program that is neither a plain name nor an absolute path, is covered by none.

"Allow" allows one request, "Always allow" saves the grants shown and allows it, and "Deny" refuses it. A request left unanswered is denied when its turn ends, or after the turn's limit of 600 seconds. The App lists the saved grants, each with a control that removes it.

The setting that allows every shell command is off until the user turns it on. While it is on, a run is started with Claude Code's own rule that allows its shell tool, so the agent runs shell commands without asking, but for those Claude Code's own checks still hold back.

Guardrails decides which tool calls run, not what a program the agent started does. What else stands between the agent and the user's files is the deployment's.

## Logging

Every call across a port, every request to either server, every firing of the Scheduler, every task of the Worker, every decision of Guardrails, every read and save of the settings and the photo, the start and the stop are logged, and so is what the agent does in a message's run: each call to the Model, each tool call and each result.

- An entry holds its time, part, name, level (`debug`, `info`, `warning` or `error`), duration, outcome and a few named fields.
- No entry holds the text of a message, a reply, the memory or a file, a name or a key. A shell command has its secrets, long quotations and here-documents replaced by marks, and is cut at 2,000 characters; a fetched page is kept by its host.
- Recording never waits for the log or fails what it records. The log keeps 30 days of entries, which the App lists by part and level, and by message from that message's "View log".

Standard error holds the servers' listening lines, a refused start, beginning `theophilus: did not start:`, the log's own failures, and the stop.

## Network

- The API server listens on `THEOPHILUS_ADDRESS` at `THEOPHILUS_PORT`, and has no authentication of its own.
- Both servers answer a request only when its `Host` is a loopback name with the server's port, or one of `THEOPHILUS_HOSTS`. The API server refuses a write whose `Origin` is not among those names, and the Tool server any request with an `Origin`.
- The App's files go with a Content-Security-Policy that allows nothing inline and nothing from another origin.

## Configuration

| Variable | Meaning | Default |
|---|---|---|
| `THEOPHILUS_SETTINGS_DIR` | the Settings file's directory | required |
| `THEOPHILUS_MEMORY_DIR` | the memory's directory | required |
| `THEOPHILUS_MEMORY_KEY_FILE` | the Memory key's file | required |
| `THEOPHILUS_WORKSPACE` | the Workspace | required |
| `THEOPHILUS_ADDRESS` | the API server's address | `127.0.0.1` |
| `THEOPHILUS_PORT` | its port | `8642` |
| `THEOPHILUS_HOSTS` | other names a `Host` may carry, comma-separated | none |
| `THEOPHILUS_PROVIDER_COMMAND` | Claude Code's program | `claude` |
| `THEOPHILUS_MODEL` | the model of a role left at `Default` | Claude Code's |
| `THEOPHILUS_CONNECTORS` | `on` or `off` until the user chooses | `on` |
| `THEOPHILUS_OFFER_SERVERS_FROM` | a Claude Code configuration file whose MCP servers the App offers to copy | none |
| `THEOPHILUS_LOG_DIR` | the log's directory | the Settings file's |
| `THEOPHILUS_RUN_DIR` | the folder of a run's files | none |

At start, Theophilus makes the Memory key when neither it nor a memory exists, and refuses to start when a memory exists without its key. It locks `theophilus.lock` in the memory's directory, so a second process on the same memory is refused. On `SIGINT` or `SIGTERM` it stops taking requests, denies every waiting permission request, stops the run in flight, closes the memory, and closes the log last.

## Deployments

### A Mac

`deploy/mac/install.py` installs Theophilus as the user's own account. The agent can read and change whatever that account can, and the permissions in the App are the only control on it.

- The install checks Python 3.11 or later, macOS 13 or later and Claude Code on the login shell's `PATH`. It asks for the Workspace, whether to keep the Mac awake on power, the addresses for `THEOPHILUS_HOSTS`, and, at the first install, four macOS consents.
- It builds the App when needed, runs Claude Code's sign-in with Theophilus's own configuration directory, installs the wheel into a virtual environment in `~/Library/Application Support/Theophilus/Program`, and checks that the API server answers.
- The launch agent `local.theophilus` starts Theophilus at each login, and again after it exits with a failure. It carries the login shell's `PATH` and `LANG`, read at each install, and names `~/.claude.json` by `THEOPHILUS_OFFER_SERVERS_FROM`. `local.theophilus.awake` runs `caffeinate -s` when the Mac is kept awake.
- Run again, the install updates Theophilus and keeps its data; an update that fails puts the earlier program back. `deploy/mac/remove.py` removes the program and the launch agents, and the data and the sign-in only on the user's yes. Neither touches the Workspace.

### Docker

`deploy/docker` runs Theophilus in one container, as [the readme](../README.md#install-with-docker) describes.

- The image holds the App, built from its lockfile, the wheel, Node with npm and npx for MCP servers that run as local programs, and Claude Code at a pinned version from Anthropic's signed apt repository, whose signing key is checked against a fixed fingerprint.
- The server and Claude Code run as one account, `theo`, so the memory, its key, the settings and the log are within the agent's reach.
- The server listens on `0.0.0.0` in the container, and `compose.yaml` publishes its port on the machine's loopback address alone.
- Three named volumes hold the data: `theophilus-data` at `/var/lib/theophilus`, with the settings, the memory, its key, the log and the run folder; `theophilus-sign-in` at `/home/theo/.claude`, Claude Code's configuration directory; and `theophilus-workspace` at `/workspace`.
- The container drops every capability, sets `no-new-privileges`, limits itself to 512 processes, restarts unless stopped, and is given 130 seconds to stop.
