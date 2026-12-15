# Theophilus

Theophilus is a self-hosted personal AI agent for one user. It serves a web App, runs the agent through Claude Code signed in to the user's own Claude subscription, decides each of the agent's permission requests from the user's saved grants or asks the user, and keeps a long-term memory, Mind Palace, in an encrypted SQLite database. It runs in one Docker container, or on a Mac as the user's own account.

## Requirements

- A Claude subscription that includes Claude Code.
- **With Docker:** git, and Docker with Compose v2.
- **On a Mac:** macOS 13 or later; Python 3.11 or later; Claude Code on the login shell's `PATH`; Node 20.19, or 22.12 or later, with npm, to build the App, which a fresh clone does not hold; and the network during the install.

## Install with Docker

1. Clone the repository. Later commands run from its root.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Build the image and start the container. The first build takes a few minutes. If another program holds port 8642, the start fails with `address already in use`: set `THEOPHILUS_PORT` as [deploy/docker/README.md](deploy/docker/README.md) describes, and run the command again.

   ```sh
   docker compose -f deploy/docker/compose.yaml up -d --build
   ```

3. Sign in to Claude Code, once. The command prints a link: open it in a browser, sign in with the Claude account, and paste the code the page shows into the terminal. Until then, a message gets only the line "The provider could not take the message, and nothing reached the Model."

   ```sh
   docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
   ```

4. Open http://127.0.0.1:8642 and give the two names the App asks for, the user's and the agent's. Neither can be changed later.

`docker compose -f deploy/docker/compose.yaml logs theophilus` shows what Theophilus prints. The port and the time zone are set as [Settings](deploy/docker/README.md#settings) describes.

### From a phone

The App opens from a phone over Tailscale, in three steps: [From a phone](deploy/docker/README.md#from-a-phone).

## Install on a Mac

The agent runs as the user's own account and can read and change anything that account can. The permissions given in the App are the only control on it. In Terminal on the Mac itself, from a clone of the repository:

```sh
python3 deploy/mac/install.py
```

It asks for the Workspace, the agent's folder (`~/Theophilus` by default); whether to keep the Mac awake on power; the addresses other devices use to open the App, such as the Mac's Tailscale name; and the macOS consents to ask for. It builds the App, signs Theophilus in to Claude Code in the browser with a sign-in of its own, installs the program, starts it through a launch agent that also starts it at each login, and ends with the App's address, http://127.0.0.1:8642. `--help` lists the flags, and `--dry-run` lists each step and changes nothing.

## Where things are kept

In Docker, in three named volumes: `theophilus-data`, with the settings, the grants, the agent's photo, the memory, its key and the log; `theophilus-sign-in`, with Claude Code's sign-in and records of its runs; and `theophilus-workspace`, the Workspace.

On a Mac:

- `~/Library/Application Support/Theophilus`: `Settings`, `Memory`, `Key`, `Log`, `Provider` (Claude Code's sign-in), `Program` and `Runs`.
- `~/Library/Logs/Theophilus/theophilus.log`: what Theophilus prints.
- `~/Library/LaunchAgents`: `local.theophilus.plist` and `local.theophilus.awake.plist`.
- `~/Theophilus`, or the folder chosen: the Workspace.

A memory removed with its key cannot be recovered.

## Stop, update and remove

In Docker, stop the container and keep the volumes:

```sh
docker compose -f deploy/docker/compose.yaml down
```

`up -d` in place of `down` starts it again. To update, run `git pull`, then the command of step 2. To remove the sign-in, the container, the image and every volume:

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

On a Mac, stop Theophilus and the launch agent that keeps the Mac awake. Both start again at the next login.

```sh
launchctl bootout gui/$(id -u)/local.theophilus
launchctl bootout gui/$(id -u)/local.theophilus.awake
```

Run the install again to start Theophilus, or, from a newer copy, to update it. It keeps the memory, settings and sign-in. After the Python that runs Theophilus is updated, run it with `--consents`. To remove Theophilus:

```sh
python3 deploy/mac/remove.py
```

It removes the program, the launch agents and `Runs`, and asks before it removes the data or signs Theophilus out of Claude Code. The Workspace is never removed.

## Documents

Design documents: [docs/README.md](docs/README.md).

## License

[PolyForm Shield 1.0.0](LICENSE.md). Theophilus may be used, changed and shared for any purpose except providing a product that competes with it.
