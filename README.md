# Theophilus

**A self-hosted personal AI agent that never forgets.**

Theophilus is a personal AI agent for one user, and it runs on the user's own machine. The user talks to it in one continuous conversation, and it keeps a long-term memory of everything said, so the agent always knows the user, their work and the people in their life. It runs either in Docker or from source on macOS.

Theophilus currently works with Claude Code, on the user's existing Claude subscription. Support for other model providers through their APIs is planned.

<p align="center"><img src="docs/theophilus.png" alt="Theophilus, a self-hosted personal AI agent that never forgets: the App on the desktop and on a phone, where the agent answers a question about the Uffizi from what the user said the evening before" width="100%"></p>

## Features

- **It remembers, so the user never explains twice.** Mind Palace, the memory component, records every conversation. Each day it consolidates what was said into events, profiles of the people and things discussed, and summaries of days and weeks. The agent starts every session with that context and can search the rest on demand.
- **One continuous conversation.** There are no separate chats to start, name or find again. The user and the agent share a single ongoing conversation that picks up where it left off, across days and devices.
- **The user sends it files.** Pictures, PDFs and text files in UTF-8, such as Markdown and CSV, go with a message from the App, at most ten to a message and each at most 20 MiB. Any other type is refused. The App sends each picture as a JPEG of at most 2,576 pixels on its long edge, and refuses one the browser cannot open. The agent reads each file before it answers.
- **It hands over what it makes.** The agent writes files for the user under `outputs/` in the Workspace, its folder, and presents them in the conversation, at most ten to a reply. In the App, a picture opens full screen, Markdown and text of up to 64 KiB open in a reader, and a PDF or a longer document opens in a new tab, or in the share sheet on a phone. The App's Files view lists the files under `outputs/`, newest first, opens those of a supported type in the same way, and deletes a file permanently after confirmation.
- **The agent has a photo.** The user adds, changes or removes it at the first start, or later by selecting the agent at the top of the conversation.
- **The memory belongs to the user.** It is stored on the user's machine in an encrypted SQLite database. When the user corrects the agent, the memory replaces the earlier record with the correction.
- **The user controls what the agent does.** Every action that needs permission is checked against the grants the user has saved, or shown in the App for approval. A grant can be given once or always, and revoked at any time. Reading a file in the Workspace needs no permission, by Claude Code's own rule, and neither does a Write or an Edit that names, by its absolute path, a file whose real path lies under `outputs/` in the Workspace. Nor does anything that the agent does in [Hudson](#hudson), which is installed with Theophilus: it reads, adds, changes and removes there without asking. It changes something there only while it answers a message, and a subagent can only read there.
- **It works with the tools the user already has.** The agent uses Claude Code's built-in tools, Hudson's, any MCP server the user adds, and the connectors of the user's Claude account. It can start subagents for parts of a task, under the same permissions but for changes in Hudson, which are the agent's alone, and a reply waits for all of them. The agent reads web pages itself, and Claude Code's page-reading subagent is turned off.
- **It runs on an existing Claude subscription.** Theophilus uses Claude Code as its provider, so no API key is required.
- **It is available on desktop and phone.** The App runs in a browser, and can be opened from a phone over a private network.
- **Its activity is visible.** A log in the App shows what the agent and its subagents did, in plain sentences, and stores no message content.

## How it works

<p align="center"><img src="docs/how-it-works.svg" alt="How Theophilus works: the App, the API server, the Chat turn, Guardrails, the Tool server, Mind Palace, the Scheduler and Worker, Claude Code and the Model, with one message numbered through them in ten steps" width="560"></p>

1. The App sends a message to the API server.
2. The Chat turn builds the session's context from Mind Palace.
3. The Chat turn records the message.
4. The Chat turn starts Claude Code, the provider, with the context.
5. Claude Code calls the model.
6. When the model requests it, Claude Code searches the memory through the Tool server.
7. When a tool requires permission, Guardrails allows it by a rule of its own or by a saved grant, asks the user in the App, or denies it.
8. The API server streams the reply to the App.
9. The Chat turn records the reply.
10. A wrap-up, run daily or at the user's request, consolidates the session into episodes, events and profiles, followed by summaries of days and weeks.

## Installation

Theophilus is installed in one of two ways. Choose one.

| | Option 1: Docker | Option 2: From source on macOS |
|---|---|---|
| Runs on | macOS or Linux, in containers. Docker on Windows should work but has not been tested. | A Mac, directly on the system |
| The agent's access | Its container only, with no access to the host's files | The user's own account on the Mac |
| Requires | Git, and Docker with Compose v2 | macOS 13 or later, Git, Python, Node.js and Claude Code |

Both options require a Claude subscription that includes Claude Code, and both install [Hudson](#hudson), a second service, beside Theophilus.

## Option 1: Docker

**Requirements:** Git, and Docker with Compose v2.

1. Clone the repository. All later commands run from its root.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Build the image and start the containers, Theophilus's and Hudson's. The first build takes a few minutes. To change the port, the time zone or the accepted addresses, set them first, as [Configuration](#configuration) describes.

   ```sh
   docker compose -f deploy/docker/compose.yaml up -d --build
   ```

3. Sign in to Claude Code. This is required once. The command prints a link: open it in a browser, sign in with the Claude account, and paste the code shown into the terminal.

   ```sh
   docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
   ```

4. Open http://127.0.0.1:8642, or the same address with the port set in `THEOPHILUS_PORT`, and enter the user's name and the agent's name. The names cannot be changed later.

To check the sign-in, run the command of step 3 with `claude auth status` in place of `claude auth login`. It prints `"loggedIn": true` once Claude Code is signed in. Before sign-in, a message returns the error "The provider could not take the message, and nothing reached the Model." To view the server's output:

```sh
docker compose -f deploy/docker/compose.yaml logs theophilus
```

The address it prints, `http://0.0.0.0:8642`, is the one the server listens on inside the container, and the server rejects a request made to it. Open the App at the address in step 4.

### Configuration

Set a variable in the shell before `up`, or as a line such as `TZ=Europe/London` in `deploy/docker/.env`, which Git ignores.

| Variable | Default | Description |
|---|---|---|
| `THEOPHILUS_PORT` | `8642` | The port the App is served on. |
| `TZ` | `Etc/UTC` | The user's own time zone, for example `Europe/London`, by which the memory counts days and the agent writes the time of a plan. |
| `THEOPHILUS_HOSTS` | none | Additional addresses the server accepts, separated by commas. Each must be exactly what the browser shows after `https://`: the host with its port, or the host alone on port 443, which the browser does not show. Required for access from another device. |

If another program is using port 8642, Theophilus's container fails to start with `address already in use`. Set `THEOPHILUS_PORT` and run step 2 again.

Every clone of the repository uses the Compose project name `theophilus`, so a command run from a second clone on the same machine acts on the first one's containers and volumes. To keep two copies apart, set another `THEOPHILUS_PORT` for the second, and add `-p` and another project name to each of its `docker compose` commands, as in `docker compose -p theophilus-2 -f deploy/docker/compose.yaml up -d --build`.

### Access from a phone

The App can be opened from another device over a private network that terminates on the host. If `THEOPHILUS_PORT` is set, use its port in place of 8642 in the commands and the address below. With Tailscale installed and signed in on both devices:

1. On the host, serve the App's port within the tailnet over HTTPS. Tailscale prompts to enable HTTPS for the tailnet if it is disabled.

   ```sh
   tailscale serve --bg --https=8642 http://127.0.0.1:8642
   ```

   `tailscale serve status` shows the address, for example `https://computer.example.ts.net:8642`.

2. Add the address, without `https://`, to `deploy/docker/.env`, and restart the container. The server rejects requests for any address it has not been given. If the file already has a `THEOPHILUS_HOSTS` line, add the address to that line after a comma, in place of the first command: only the last such line is read.

   ```sh
   echo 'THEOPHILUS_HOSTS=computer.example.ts.net:8642' >> deploy/docker/.env
   docker compose -f deploy/docker/compose.yaml up -d
   ```

3. On the phone, with Tailscale connected, open the address. An iPhone can also open it [from its home screen](#on-an-iphones-home-screen).

To stop serving the port, run `tailscale serve --https=8642 off`.

### Data

Data is kept in five named volumes. Docker lists each with the project name before it, as in `theophilus_theophilus-data`.

| Volume | Contents |
|---|---|
| `theophilus-data` | Settings, grants, the agent's photo, the work queue, the latest weekly usage, the memory and the conversation, each with its key, and the log. |
| `theophilus-sign-in` | Claude Code's own files: its sign-in and the records of its runs. Theophilus stores no credentials itself. |
| `theophilus-workspace` | The Workspace, the agent's files. The files the user sends are kept in it under `uploads/`, and those the agent makes where it writes them. |
| `hudson-data` | What Hudson keeps, in one file, with its key. Hudson's container alone has it. |
| `hudson-clients` | The keys of Hudson's two clients, the agent's and Theophilus's own. Theophilus's container can read both. |

A memory deleted together with its key cannot be recovered, and neither can what Hudson keeps. The memory, the conversation and what Hudson keeps are encrypted, each under its own key. The files in the Workspace are not, and neither is the work queue, which holds what the agent asks the user and what came of it.

### Stop, update and uninstall

Stop the containers and keep the volumes:

```sh
docker compose -f deploy/docker/compose.yaml down
```

To start it again, run the same command with `up -d` in place of `down`. While the containers are not stopped, Docker restarts them whenever Docker starts. To update, run `git pull`, then step 2. An update keeps the volumes. From a version that kept the conversation in the memory alone, the first start copies it into a file of its own in `theophilus-data`, `conversation/conversation.db`, and leaves the memory as it was. From an earlier version, it upgrades the memory to schema version 5 at the first start, after keeping a copy of the memory as it was, encrypted with the same key, beside it in `theophilus-data`: `memory/palace.db.version-4-copy`, named for the schema version it held. An earlier version does not open a memory at version 5.

Version 0.2.5 does not start on a settings file with a key that it does not know, and version 0.2.6 adds one, `paced_bubbles`, once "Pause between messages" has been turned on or off in Settings. Before going back to 0.2.5, run this command. It removes from the file what 0.2.5 does not know, and keeps the rest. Run it last, and while this version is still running: a container of 0.2.5 that does not start is restarted over and over, and no command reaches it.

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus python3 -c '
import json, os, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path(os.environ["THEOPHILUS_SETTINGS_DIR"], "settings.json")
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

An icon added to an iPhone's home screen on version 0.2.6 leaves the message box too high on 0.2.5, by 62 points on an iPhone 17: remove it from the home screen afterwards, and add it again.

A version before 0.4.0 has no Hudson. To go back to one, add `--remove-orphans` to the command of step 2. It removes Hudson's container, which would otherwise keep running, and keeps its volumes.

To uninstall, sign out and remove the containers, the images and all five volumes:

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

### Limitations

- The server and the agent run as the same account, `theo`. The memory database, the conversation, their keys, the settings and the log are within the agent's reach. Hudson's file and the key it is encrypted under are not, but the agent can read the keys of Hudson's two clients, its own and Theophilus's, and with its own can read and change what Hudson keeps.
- The App has no authentication. The port is published on the host's loopback address only, where any local program can reach it.
- The volumes are not backed up. Removing them deletes the memory, the conversation and what Hudson keeps.
- Theophilus removes a file that was uploaded and never sent once it is more than 24 hours old, at a start or as a day starts, and at each start what is left of uploads that were cut off. It removes no other file under `uploads/` in the Workspace. The files that were sent stay. A file whose message was refused, or cut off as Theophilus stopped, and never sent again may stay too. They are yours to remove.
- A file is opened by its path in the Workspace. Once moved or removed, it stays in the conversation by its name and can no longer be opened.
- Background shell commands are turned off for the agent, and a command that reaches its timeout is stopped.
- The log is not encrypted, and keeps the path of each file the agent reads, writes or edits with Claude Code's file tools, of each file it presents, and of each file deleted from the Files view.

## Option 2: From source on macOS

The agent runs as the user's own account and has that account's access to the Mac. The permissions granted in the App are the only control on it.

**Requirements:** macOS 13 or later; Git; Python 3.11 to 3.15; Node.js 20.19 or later, or 22.12 or later, with npm; and Claude Code on the login shell's `PATH`. Optional: poppler on the login shell's `PATH`, for the agent to read a PDF by page, installed with `brew install poppler`.

1. Clone the repository.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Run the installer, in Terminal on the Mac.

   ```sh
   python3 deploy/mac/install.py
   ```

   The installer asks for the Workspace, the agent's folder (`~/Theophilus` by default); whether to keep the Mac awake while on power; the addresses other devices use to open the App, such as the Mac's Tailscale name; and the macOS privacy consents to request. It then builds the App, signs Theophilus in to Claude Code in the browser, installs the program, and starts Theophilus and Hudson, each through a launch agent, which also starts it at each login. `--help` lists the options, and `--dry-run` lists each step without making changes.

3. Open the App at the address the installer prints, port 8642 on the Mac, and enter the user's name and the agent's name. The names cannot be changed later.

### Data

- `~/Library/Application Support/Theophilus`: `Settings`, with the work queue, `Memory`, `Conversation`, `Key` (the memory's key and the conversation's), `Log`, `Provider` (Claude Code's own files, including its sign-in), `Hudson` (what Hudson keeps, with its key and its two clients'), `Program`, `Runs` and `modules.json`, which tells Theophilus of Hudson.
- `~/Library/Logs/Theophilus`: `theophilus.log`, the server's output, and `hudson.log`, Hudson's.
- `~/Library/LaunchAgents`: `local.theophilus.plist`, `local.theophilus.awake.plist` and `local.theophilus.hudson.plist`.
- `~/Theophilus`, or the folder chosen at install: the Workspace. The files the user sends are kept in it under `uploads/`, and those the agent makes where it writes them.

A memory deleted together with its key cannot be recovered, and neither can what Hudson keeps. The memory, the conversation and what Hudson keeps are encrypted, each under its own key. The files in the Workspace are not, and neither is the work queue, which holds what the agent asks the user and what came of it.

### Stop, update and uninstall

Stop Theophilus, the launch agent that keeps the Mac awake, and Hudson. All three start again at the next login.

```sh
launchctl bootout gui/$(id -u)/local.theophilus
launchctl bootout gui/$(id -u)/local.theophilus.awake
launchctl bootout gui/$(id -u)/local.theophilus.hudson
```

To start Theophilus again, or to update it from a newer copy of the repository, run the installer again. It keeps the memory, the conversation, the settings, what Hudson keeps and the sign-in. It leaves the Workspace and its files as they are. From a version that kept the conversation in the memory alone, the first start copies it into a file of its own, `conversation.db` in `Conversation`, and leaves the memory as it was. From an earlier version, the update upgrades the memory to schema version 5 at the first start, after keeping a copy of the memory as it was, encrypted with the same key, beside it in `Memory`: `palace.db.version-4-copy`, named for the schema version it held. An earlier version does not open a memory at version 5. After an update of the Python that runs Theophilus, run the installer with `--consents`.

Version 0.2.5 does not start on a settings file with a key that it does not know, and version 0.2.6 adds one, `paced_bubbles`, once "Pause between messages" has been turned on or off in Settings. Before going back to 0.2.5, run this command, and then the installer of 0.2.5. The command removes from the file what 0.2.5 does not know, and keeps the rest.

```sh
python3 -c '
import json, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path.home() / "Library/Application Support/Theophilus/Settings/settings.json"
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

An icon added to an iPhone's home screen on version 0.2.6 leaves the message box too high on 0.2.5, by 62 points on an iPhone 17: remove it from the home screen afterwards, and add it again.

A version before 0.4.0 has no Hudson, and its installer neither stops nor removes it. Before going back to one, stop Hudson and remove its launch agent. What it keeps stays.

```sh
launchctl bootout gui/$(id -u)/local.theophilus.hudson
rm ~/Library/LaunchAgents/local.theophilus.hudson.plist
```

To uninstall:

```sh
python3 deploy/mac/remove.py
```

It removes the program, the launch agents, `Runs` and `modules.json`, and asks for confirmation before removing the data, the memory, the conversation and what Hudson keeps among it, or signing out of Claude Code. The Workspace is never removed.

### Limitations

- Theophilus removes a file that was uploaded and never sent once it is more than 24 hours old, at a start or as a day starts, and at each start what is left of uploads that were cut off. It removes no other file under `uploads/` in the Workspace. The files that were sent stay. A file whose message was refused, or cut off as Theophilus stopped, and never sent again may stay too. They are yours to remove.
- A file is opened by its path in the Workspace. Once moved or removed, or when the Workspace is changed at an update, it stays in the conversation by its name and can no longer be opened.
- Background shell commands are turned off for the agent, and a command that reaches its timeout is stopped.
- The log is not encrypted, and keeps the path of each file the agent reads, writes or edits with Claude Code's file tools, of each file it presents, and of each file deleted from the Files view.
- On a Mac with an Intel processor, `cryptography`, a package that Theophilus and Hudson need, stays at 48.0.1, the last version with a build for one. Three security advisories are published against that version, on certificates and on PKCS #7. Neither Theophilus nor Hudson uses either.

## Hudson

Hudson is a suite of life tools for an agent. It is a service of its own, with one encrypted file, and speaks MCP. Theophilus's agent uses it as the user talks with it, and asks no permission for that. The App does not show yet what Hudson keeps. Any other MCP client on the same machine can use it too, with its key. It keeps for the user:

- **A scratch pad.** One page of plain text that an agent reads, and writes on at the user's word.
- **Collections.** Lists of items, each with fields and a status, and at most 5,000 items to a list. An agent saves an item as the user speaks of it and says that it did, finds and changes the items, and removes one only when the user asks.
- **A planner,** the first collection, by which the user plans a day by talking. A plan has a title, a start, an end and a note, of which only the title is needed, and is planned, done or dropped. A day's plans are given in their order, and after them those of earlier days that are still planned.

### Use from Claude Code

From source on macOS:

```sh
claude mcp add --transport http hudson http://127.0.0.1:8644/mcp --header "Authorization: Bearer $(cat "$HOME/Library/Application Support/Theophilus/Hudson/clients/agent.key")"
```

In Docker, Hudson's port is not published. Remove the `#` before `ports` under `hudson` in `deploy/docker/compose.yaml`, which publishes it on the host's loopback address only, run the command of step 2 again, then:

```sh
claude mcp add --transport http hudson http://127.0.0.1:8644/mcp --header "Authorization: Bearer $(docker compose -f deploy/docker/compose.yaml exec -T hudson cat /var/lib/hudson/clients/agent.key)"
```

### Back up and restore

`backup` copies what Hudson keeps while Hudson runs. The copy is encrypted and opens only with Hudson's key, which is not in it. Keep a copy of the key too, in another place. `restore` puts a copy in place of what Hudson keeps, which it sets aside in the same folder. It needs Hudson stopped, and refuses while Hudson runs. Where what Hudson kept cannot be read, as in new volumes, `restore` says that the numbers of items may be given again.

From source on macOS, back up into a folder, here `~/Documents`. The key is `~/Library/Application Support/Theophilus/Hudson/keys/hudson.key`.

```sh
export HUDSON_DIR="$HOME/Library/Application Support/Theophilus/Hudson"
"$HOME/Library/Application Support/Theophilus/Program/bin/python" -I -m hudson backup ~/Documents
```

To restore, run these commands one at a time, with the copy's own name. Hudson takes up to 15 seconds to stop: if `restore` says that the service is running, wait and run it again.

```sh
export HUDSON_DIR="$HOME/Library/Application Support/Theophilus/Hudson"
launchctl bootout gui/$(id -u)/local.theophilus.hudson
"$HOME/Library/Application Support/Theophilus/Program/bin/python" -I -m hudson restore ~/Documents/hudson-2026-12-26T090000Z.db
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.theophilus.hudson.plist
```

In Docker, back up into your home folder. Each copy is a file of its own, named for the time it was made. While Hudson is stopped, none is made.

```sh
copy="$HOME/hudson-$(date -u +%Y-%m-%dT%H%M%SZ).db"
docker compose -f deploy/docker/compose.yaml exec -T hudson /opt/theophilus/bin/python -I -m hudson backup - > "$copy" || rm "$copy"
```

The key stays the same for as long as Hudson's volumes do, so copy it once, into a file that only your account can read. Then move that file to another place than the copies, outside the clone of the repository.

```sh
docker compose -f deploy/docker/compose.yaml cp hudson:/var/lib/hudson/keys/hudson.key "$HOME/hudson-$(date -u +%Y-%m-%dT%H%M%SZ).key"
```

New volumes, as on another machine, have a new key. To restore a copy into them, start the containers there once, by the command of step 2, then put the copy's key in place of the new one, by the key file's own name. The new key is set aside beside it, as `hudson.key.~1~`.

```sh
docker compose -f deploy/docker/compose.yaml stop hudson
docker compose -f deploy/docker/compose.yaml run --rm -T hudson install -m 600 --backup=numbered /dev/stdin /var/lib/hudson/keys/hudson.key < ~/hudson-2026-12-26T090000Z.key
```

Then, or at once in the volumes the copy was made from, restore the copy, by its own name:

```sh
docker compose -f deploy/docker/compose.yaml stop hudson
docker compose -f deploy/docker/compose.yaml run --rm -T hudson /opt/theophilus/bin/python -I -m hudson restore - < ~/hudson-2026-12-26T090000Z.db
docker compose -f deploy/docker/compose.yaml start hudson
```

## On an iPhone's home screen

With either option, the App can be opened from an iPhone's home screen, where it fills the screen, without the browser's bars. In Safari, open the App's address, tap Share, and choose Add to Home Screen. On iOS 27, Share is inside the page's menu, and Add to Home Screen is under View More; other versions may have them elsewhere.

An icon keeps the top it was added with. One added before version 0.2.6 keeps the old top, which ends below the clock, until it is removed and added again. Removing an icon deletes nothing of the conversation, which the server keeps. An icon added again follows the phone's appearance, light or dark, until another is chosen in Settings.

## Coming soon

- **Dashboard.** A screen of the App with a panel for each connected tool the user selects, showing that tool's current data, and a work queue, where what the agent asks waits until the user has time to answer.
- **Voice.** Messages dictated by voice, and replies read aloud.
- **Memory.** A revised consolidation that keeps each profile current and concise.
- **API providers.** A model provider reached with an API key, as an alternative to Claude Code.
- **iPhone app.** The App in a native shell on iPhone.
- **Schedules and notifications.** Prompts that run at a set time, and messages the agent sends first.
- **Incognito chat.** A conversation that is not recorded in the memory.
- **Hardened Docker deployment.** The memory kept out of the agent's reach, device pairing for the App, and backup and restore of the memory.

## Architecture

[ARCHITECTURE.md](ARCHITECTURE.md) describes the components, the code layout and the rules the code follows.

## License

[PolyForm Shield 1.0.0](LICENSE.md). Theophilus may be used, modified and distributed for any purpose except providing a product that competes with it.
