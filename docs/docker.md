# Install with Docker

Theophilus runs in one container, with the agent inside it. The agent has no access to the machine's own files.

**Requirements:** macOS or Linux, Git, Docker with Compose v2, and a Claude subscription that includes Claude Code. Docker on Windows is untested.

## Install

1. Clone the repository. Run every later command from its root.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Build the image and start the container. The first build takes a few minutes. To change the port, the time zone or the accepted addresses, set them first, as [Configuration](#configuration) describes.

   ```sh
   docker compose -f deploy/docker/compose.yaml up -d --build
   ```

3. Sign in to Claude Code, once. The command prints a link. Open it in a browser, sign in with your Claude account, and paste the code shown into the terminal.

   ```sh
   docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
   ```

4. Open http://127.0.0.1:8642, or the same address with the port you set, and enter your name and the agent's. The names cannot be changed later.

If a message fails, check the sign-in: run the command of step 3 with `status` in place of `login`. It prints `"loggedIn": true` once Claude Code is signed in. To see the server's output:

```sh
docker compose -f deploy/docker/compose.yaml logs theophilus
```

The address in that output, `http://0.0.0.0:8642`, is the one the server listens on inside the container, and the server refuses a request made to it. Open the App at the address in step 4.

## Configuration

Set a variable in the shell before `up`, or as a line such as `THEOPHILUS_PORT=8650` in `deploy/docker/.env`, which Git ignores.

| Variable | Default | Description |
|---|---|---|
| `THEOPHILUS_PORT` | `8642` | The port the App is served on. |
| `TZ` | `Etc/UTC` | The time zone of the memory's days, for example `Europe/London`. |
| `THEOPHILUS_HOSTS` | none | Other addresses the server accepts, separated by commas, for [access from a phone](phone.md). Each is what the browser shows after `https://`: the host with its port, or the host alone on port 443. |

If another program is using port 8642, the container fails to start with `address already in use`. Set `THEOPHILUS_PORT` and run step 2 again.

Every clone of the repository uses the Compose project name `theophilus`, so a command run from a second clone on the same machine acts on the first one's container and data. To keep two copies apart, set another `THEOPHILUS_PORT` for the second, and add `-p` and another project name to each of its `docker compose` commands, as in `docker compose -p theophilus-2 -f deploy/docker/compose.yaml up -d --build`.

## Data

Data is kept in three named volumes. Docker lists each with the project name before it, as in `theophilus_theophilus-data`.

| Volume | Contents |
|---|---|
| `theophilus-data` | The memory and the conversation, each with its key, the settings and saved permissions, the dashboard's layout, the agent's questions, its photo, the latest weekly usage, and the log. |
| `theophilus-sign-in` | Claude Code's own files: its sign-in and the records of its runs. Theophilus stores no credentials itself, except the environment variables of the MCP servers you add, in its settings. |
| `theophilus-workspace` | The Workspace, the agent's folder. The files you send are under `uploads/`, and those the agent makes for you under `outputs/`. |

The memory and the conversation are encrypted. Everything else is not. The volumes are not backed up, and a memory without its key cannot be recovered.

## Stop

Stop the container, and keep the data. The same command with `up -d` in place of `down` starts it again.

```sh
docker compose -f deploy/docker/compose.yaml down
```

Unless it is stopped, Docker restarts the container whenever Docker starts.

## Update

An update keeps the data.

```sh
git pull
docker compose -f deploy/docker/compose.yaml up -d --build
```

- From a version before 0.3.0, the first start copies the conversation out of the memory into an encrypted file of its own, `conversation/conversation.db` in `theophilus-data`, and leaves the memory as it was.
- From version 0.1.5 or earlier, the first start also upgrades the memory, which those versions then cannot open. It keeps a copy of the memory as it was, encrypted with the same key, beside it: `memory/palace.db.version-4-copy`.
- An App left open in a browser shows the old screens until it is reloaded.

## Go back to version 0.2.5

Version 0.2.5 does not start once the settings hold `paced_bubbles`, which later versions add when "Pause between messages" is turned on or off. This command removes it, and keeps the rest. Run it last, and while the current version is still running: a container of 0.2.5 that does not start is restarted over and over, and no command reaches it.

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus python3 -c '
import json, os, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path(os.environ["THEOPHILUS_SETTINGS_DIR"], "settings.json")
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

An iPhone's home screen icon added on version 0.2.6 or later leaves the message box too high on 0.2.5. Remove the icon afterwards, and add it again.

## Uninstall

Sign out, and remove the container, the image and all three volumes. This deletes the memory, the conversation and the Workspace.

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

## Limitations

- The server and the agent share one account in the container, `theo`. The memory, the conversation, their keys, the settings and the log are within the agent's reach.
- The App has no authentication. The port is published on the machine's loopback address only, where any local program can reach it.
- A file opens by its path in the Workspace. Once moved or removed, it stays in the conversation by its name and no longer opens.
- A file that was uploaded and never sent is removed once it is more than 24 hours old. The files you sent stay under `uploads/`, as may one whose message was refused, and are yours to remove.
