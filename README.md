# Theophilus

**A self-hosted personal AI agent that never forgets.**

Theophilus is a personal AI agent for one user. It runs on your own machine, through Claude Code and your existing Claude subscription, with no API key. You talk to it in one continuous conversation, and its persistent memory carries across sessions, so it knows you, your work and the people in your life.

<p align="center"><img src="docs/theophilus.png" alt="Theophilus, a self-hosted personal AI agent that never forgets: the App on the desktop and on a phone, where the agent answers a question about the Uffizi from what the user said the evening before" width="100%"></p>

## Features

- **Persistent memory.** Mind Palace, the memory, records every conversation, and consolidates each day into events, summaries, and profiles of you and of the people and things you discuss. Every session starts with that context, and the agent can search past conversations by name, date or full text.
- **One continuous conversation.** There are no separate chats. The App runs in a browser, on a computer or a phone, and picks up where you left off.
- **Files.** Send up to ten pictures, PDFs or text files with a message, each at most 20 MiB. Those the agent makes appear in the conversation and the Files view.
- **Tools and MCP servers.** The agent runs shell commands, works with files, searches the web, and uses the MCP servers you add and your Claude account's connectors. It can start subagents for parts of a task, under the same permissions, and a reply waits for all of them.
- **Approval.** A tool call that needs permission waits for your answer in the App. Allow it once, or always until you remove the saved permission. Reading in the Workspace, the agent's folder, and writing under its `outputs/` need none.
- **Local memory.** The memory and the conversation are encrypted SQLite databases on your machine, each with its own key. Your correction supersedes the earlier record.
- **Models and usage.** Choose the models, and see how much of your plan's weekly limit is used.
- **Activity log.** The App lists what the agent and its subagents did. The log holds file paths, but no message content.

## How it works

<p align="center"><img src="docs/how-it-works.svg" alt="How Theophilus works: the App, the API server, the Chat turn, Guardrails, the Tool server, Mind Palace, the Scheduler and Worker, Claude Code and the Model, with one message numbered through them in ten steps" width="560"></p>

1. The App sends your message to the API server.
2. The Chat turn builds the context from Mind Palace.
3. It records the message.
4. It starts Claude Code, the agent harness, with the context.
5. Claude Code calls the model.
6. If the model asks, Claude Code searches the memory through the Tool server.
7. If a tool call needs permission, Guardrails allows it by a saved permission, asks you, or denies it.
8. The API server streams the reply to the App.
9. The Chat turn records the reply.
10. A wrap-up, daily or by Update now, consolidates the session into the memory.

## Installation

Install with [Docker](#option-1-docker), which keeps the agent in a container, or [from source on macOS](#option-2-from-source-on-macos). Both require a Claude subscription that includes Claude Code.

## Option 1: Docker

**Requirements:** macOS or Linux, Git, and Docker with Compose v2. Windows is untested.

1. Clone the repository. Run every later command from its root.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Build and start the container. The first build takes a few minutes.

   ```sh
   docker compose -f deploy/docker/compose.yaml up -d --build
   ```

3. Sign in to Claude Code, once. Open the link it prints, and paste the code shown into the terminal.

   ```sh
   docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
   ```

4. Open http://127.0.0.1:8642, and enter your name and the agent's, which cannot be changed later.

If a message fails, check the sign-in: run step 3 with `status` in place of `login`. See the server's output with `docker compose -f deploy/docker/compose.yaml logs theophilus`.

### Configuration

Set a variable in the shell before `up`, or as a line in `deploy/docker/.env`.

- `THEOPHILUS_PORT`: the App's port, `8642` by default.
- `TZ`: the time zone of the memory's days, `Etc/UTC` by default.
- `THEOPHILUS_HOSTS`: other addresses the server accepts, for [access from a phone](#access-from-a-phone), separated by commas.

Every clone uses the Compose project name `theophilus`, and so the same data. A second copy needs another port, and `-p theophilus-2` after each `docker compose`.

### Data

Three named volumes, listed by Docker as `theophilus_theophilus-data` and so on:

- `theophilus-data`: the memory and the conversation, each with its key, the settings, the work queue, the agent's photo and the log.
- `theophilus-sign-in`: Claude Code's sign-in and the records of its runs.
- `theophilus-workspace`: the Workspace, with the files you send under `uploads/`.

### Stop, update and uninstall

Stop, and keep the data. The same command with `up -d` starts it again.

```sh
docker compose -f deploy/docker/compose.yaml down
```

Update, and keep the data:

```sh
git pull
docker compose -f deploy/docker/compose.yaml up -d --build
```

An update from 0.1.5 or earlier upgrades the memory, which those versions then cannot open, and keeps an encrypted copy of the old one beside it. An update from 0.2.7 or earlier copies the conversation out of the memory into a file of its own, and leaves the memory as it was.

Uninstall, and delete the data:

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

<details>
<summary>Go back to version 0.2.5</summary>

Version 0.2.5 does not start once the settings hold `paced_bubbles`, added when "Pause between messages" is changed. Run this last, while this version is still running:

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus python3 -c '
import json, os, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path(os.environ["THEOPHILUS_SETTINGS_DIR"], "settings.json")
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

</details>

## Option 2: From source on macOS

The agent can read and change anything your user account can, limited only by the permissions you allow in the App.

**Requirements:** macOS 13+, Git, Python 3.11+, Node.js 20.19+ or 22.12+ with npm, and Claude Code on your login shell's `PATH`. Optional: `brew install poppler`, to read PDFs by page.

1. Clone the repository.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Run the installer in Terminal. It asks a few questions, builds the App, signs in to Claude Code in the browser, and starts Theophilus, now and at each login. `--dry-run` lists every step and changes nothing.

   ```sh
   python3 deploy/mac/install.py
   ```

3. Open the address it prints, and enter your name and the agent's, which cannot be changed later.

### Data

- `~/Library/Application Support/Theophilus`: what the first two volumes hold in Docker.
- `~/Library/Logs/Theophilus/theophilus.log`: the server's output.
- `~/Theophilus`, or the folder you chose: the Workspace.

### Stop, update and uninstall

Stop until the next login. The second command stops what keeps the Mac awake.

```sh
launchctl bootout gui/$(id -u)/local.theophilus
launchctl bootout gui/$(id -u)/local.theophilus.awake
```

To start again, or to update after `git pull`, run the installer again. It keeps the data, and upgrades the memory and copies the conversation as in Docker. After an update of Python, add `--consents`.

Uninstall. The script asks before it deletes any data, and never removes the Workspace.

```sh
python3 deploy/mac/remove.py
```

<details>
<summary>Go back to version 0.2.5</summary>

To remove `paced_bubbles`, as in Docker, run this before the installer of 0.2.5:

```sh
python3 -c '
import json, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path.home() / "Library/Application Support/Theophilus/Settings/settings.json"
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

</details>

## Access from a phone

The App is served on the loopback address only. Another device reaches it over a private network, such as Tailscale.

1. Serve the port within your tailnet. `tailscale serve status` shows the address.

   ```sh
   tailscale serve --bg --https=8642 http://127.0.0.1:8642
   ```

2. Give Theophilus that address, without `https://`: it refuses any other. In Docker:

   ```sh
   echo 'THEOPHILUS_HOSTS=computer.example.ts.net:8642' >> deploy/docker/.env
   docker compose -f deploy/docker/compose.yaml up -d
   ```

   From source:

   ```sh
   python3 deploy/mac/install.py --hosts computer.example.ts.net:8642
   ```

3. Open the address on the phone. On an iPhone, Add to Home Screen in Safari opens it full screen.

`tailscale serve --https=8642 off` stops serving the port.

## Security and limitations

- **What leaves your machine.** Your messages, the session's context and what the agent reads go to Anthropic, through Claude Code.
- **No authentication.** Any program on the machine, and any device you serve the port to, can open the App.
- **One account.** The agent shares the server's, so the memory, the conversation, their keys and the settings are within its reach.
- **Encryption.** Only the memory and the conversation are encrypted. The Workspace, the log, Claude Code's records of the conversation, and the work queue, which holds what the agent asks you and what came of it, are not.
- **No backup.** A memory without its key cannot be recovered.
- **Claude Code.** Its background shell commands are turned off, and so is its subagent that reads web pages: the agent reads them itself. A command that reaches its timeout is stopped.
- **Files.** A file moved out of the Workspace no longer opens in the conversation. In `uploads/`, a file that you never sent is removed once it is more than 24 hours old, at a start or as a day starts, and at each start so is what is left of an upload that was cut off. The files that you sent stay, and so may one whose message was refused or cut off and never sent again. They are yours to remove.

## Roadmap

In development, in order:

1. **Dashboard.** A panel in the App for each connected tool you select, and a work queue, where what the agent asks waits until you have time to answer.
2. **Life tools.** A scratch pad and a planner first, as a separate service.
3. **Memory.** Mind Palace as a separate service, over the Model Context Protocol (MCP).
4. **Voice.** Dictation in the App first, then replies read aloud.

Planned: model providers by API key, scheduled tasks and notifications, incognito chat, and a hardened Docker deployment.

## Architecture

[ARCHITECTURE.md](ARCHITECTURE.md) describes the components and the code.

## License

[PolyForm Shield 1.0.0](LICENSE.md). Theophilus may be used, modified and distributed for any purpose except providing a product that competes with it.
