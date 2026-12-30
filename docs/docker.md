# Install with Docker

Theophilus runs in one container, with the agent inside it, and [Hudson](hudson.md), a second service, in another. The agent has no access to the machine's own files.

**Requirements:** macOS or Linux, Git, Docker with Compose v2, and a Claude subscription that includes Claude Code. Docker on Windows is untested.

## Install

1. Clone the repository. Run every later command from its root.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Build the image and start the containers, Theophilus's and Hudson's. The first build takes a few minutes. To change the port, the time zone or the accepted addresses, set them first, as [Configuration](#configuration) describes.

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

Set a variable in the shell before `up`, or as a line such as `TZ=Europe/London` in `deploy/docker/.env`, which Git ignores.

| Variable | Default | Description |
|---|---|---|
| `THEOPHILUS_PORT` | `8642` | The port the App is served on. |
| `TZ` | `Etc/UTC` | Your own time zone, for example `Europe/London`, by which the memory counts days, and the agent knows what time it is and writes the time of a plan. |
| `THEOPHILUS_HOSTS` | none | Other addresses the server accepts, separated by commas, for [access from a phone](phone.md). Each is what the browser shows after `https://`: the host with its port, or the host alone on port 443. |

If another program is using port 8642, Theophilus's container fails to start with `address already in use`. Set `THEOPHILUS_PORT` and run step 2 again.

Every clone of the repository uses the Compose project name `theophilus`, so a command run from a second clone on the same machine acts on the first one's containers and data. To keep two copies apart, set another `THEOPHILUS_PORT` for the second, and add `-p` and another project name to each of its `docker compose` commands, as in `docker compose -p theophilus-2 -f deploy/docker/compose.yaml up -d --build`.

## Data

Data is kept in five named volumes. Docker lists each with the project name before it, as in `theophilus_theophilus-data`.

| Volume | Contents |
|---|---|
| `theophilus-data` | The memory and the conversation, each with its key, the settings and saved permissions, the dashboard's layout, the agent's questions, its photo, the latest weekly usage, and the log. |
| `theophilus-sign-in` | Claude Code's own files: its sign-in and the records of its runs. Theophilus stores no credentials itself, except the environment variables of the MCP servers you add, in its settings. |
| `theophilus-workspace` | The Workspace, the agent's folder. The files you send are under `uploads/`, and those the agent makes for you under `outputs/`. |
| `hudson-data` | What Hudson keeps, in one file, with its key. Hudson's container alone has it. |
| `hudson-clients` | The keys of Hudson's two clients, the agent's and Theophilus's own. Theophilus's container can read both. |

The memory, the conversation and what Hudson keeps are encrypted, each under its own key. Everything else is not. The volumes are not backed up, and neither a memory without its key nor what Hudson keeps without its own can be recovered. A command [copies what Hudson keeps](hudson.md#back-up-and-restore).

## Stop

Stop the containers, and keep the data. The same command with `up -d` in place of `down` starts them again.

```sh
docker compose -f deploy/docker/compose.yaml down
```

Unless they are stopped, Docker restarts the containers whenever Docker starts.

## Update

An update keeps the data.

```sh
git pull
docker compose -f deploy/docker/compose.yaml up -d --build
```

- From a version before 0.3.0, the first start copies the conversation out of the memory into an encrypted file of its own, `conversation/conversation.db` in `theophilus-data`, and leaves the memory as it was.
- From version 0.1.5 or earlier, the first start also upgrades the memory, which those versions then cannot open. It keeps a copy of the memory as it was, encrypted with the same key, beside it: `memory/palace.db.version-4-copy`.
- An App left open in a browser shows the old screens until it is reloaded.

## Go back to a version before 0.4.0

A version before 0.4.0 has no Hudson. To go back to one, add `--remove-orphans` to the command of step 2. It removes Hudson's container, which would otherwise keep running, and keeps its volumes.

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

Sign out, and remove the containers, the images and all five volumes. This deletes the memory, the conversation, what Hudson keeps and the Workspace.

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

## Limitations

- The server and the agent share one account in the container, `theo`. The memory, the conversation, their keys, the settings and the log are within the agent's reach. Hudson's file and the key it is encrypted under are not, but the agent can read the keys of Hudson's two clients, its own and Theophilus's, and with its own can read and change what Hudson keeps.
- The App has no authentication. The port is published on the machine's loopback address only, where any local program can reach it.
- A file opens by its path in the Workspace. Once moved or removed, it stays in the conversation by its name and no longer opens.
- A file that was uploaded and never sent is removed once it is more than 24 hours old. The files you sent stay under `uploads/`, as may one whose message was refused, and are yours to remove.
