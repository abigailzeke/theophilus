# Install from source on macOS

Theophilus runs as your own user account, without a container. The agent can read and change anything your account can, limited only by the permissions you allow in the App. [Hudson](hudson.md), a second service, runs beside Theophilus.

**Requirements:** macOS 13 or later, Git, Python 3.11 to 3.15, Node.js 20.19 or later, or 22.12 or later, with npm, Claude Code on your login shell's `PATH`, and a Claude subscription that includes Claude Code. Optional: poppler, for the agent to read a PDF by page, installed with `brew install poppler`.

## Install

1. Clone the repository.

   ```sh
   git clone https://github.com/abigailzeke/theophilus.git
   cd theophilus
   ```

2. Run the installer, in Terminal on the Mac.

   ```sh
   python3 deploy/mac/install.py
   ```

   It asks for:

   - the Workspace, the agent's folder, `~/Theophilus` by default;
   - whether to keep the Mac awake while it is on power;
   - the addresses other devices use to open the App, for [access from a phone](phone.md);
   - which of macOS's consents to request: to control Safari, and to use your Desktop, Documents and Downloads folders.

   It then builds the App, signs Theophilus in to Claude Code in the browser, installs the program, and starts Theophilus and Hudson, each now and at each login. `--help` lists the options, and `--dry-run` lists every step and changes nothing.

3. Open the address the installer prints, port 8642 on the Mac, and enter your name and the agent's. The names cannot be changed later.

## Data

- `~/Library/Application Support/Theophilus`: `Memory`, `Conversation`, `Key` (the memory's key and the conversation's), `Settings` (with the dashboard's layout, the agent's questions and its photo), `Log`, `Provider` (Claude Code's own files, including its sign-in), `Hudson` (what Hudson keeps, with its key and its two clients'), `Program`, `Runs` and `modules.json`, which tells Theophilus of Hudson.
- `~/Library/Logs/Theophilus`: `theophilus.log`, the server's output, and `hudson.log`, Hudson's.
- `~/Library/LaunchAgents`: `local.theophilus.plist`, `local.theophilus.awake.plist` and `local.theophilus.hudson.plist`.
- `~/Theophilus`, or the folder you chose: the Workspace. The files you send are under `uploads/`, and those the agent makes for you under `outputs/`.

The memory, the conversation and what Hudson keeps are encrypted, each under its own key. Everything else is not. Theophilus makes no backup, and neither a memory without its key nor what Hudson keeps without its own can be recovered. A command [copies what Hudson keeps](hudson.md#back-up-and-restore).

## Stop

Stop Theophilus until the next login. The second command stops what keeps the Mac awake, and the third Hudson.

```sh
launchctl bootout gui/$(id -u)/local.theophilus
launchctl bootout gui/$(id -u)/local.theophilus.awake
launchctl bootout gui/$(id -u)/local.theophilus.hudson
```

To start them again, run the installer again.

## Update

Run `git pull`, then the installer again. It keeps the memory, the conversation, the settings, what Hudson keeps, the sign-in and the Workspace.

- From a version before 0.3.0, the first start copies the conversation out of the memory into an encrypted file of its own, `conversation.db` in `Conversation`, and leaves the memory as it was.
- From version 0.1.5 or earlier, the first start also upgrades the memory, which those versions then cannot open. It keeps a copy of the memory as it was, encrypted with the same key, beside it in `Memory`: `palace.db.version-4-copy`.
- After an update of the Python that runs Theophilus, run the installer with `--consents`, since macOS asks for its consents again.
- An App left open in a browser shows the old screens until it is reloaded.

## Go back to a version before 0.4.0

A version before 0.4.0 has no Hudson, and its installer neither stops nor removes it. Before going back to one, stop Hudson and remove its launch agent. What it keeps stays.

```sh
launchctl bootout gui/$(id -u)/local.theophilus.hudson
rm ~/Library/LaunchAgents/local.theophilus.hudson.plist
```

## Go back to version 0.2.5

Version 0.2.5 does not start once the settings hold `paced_bubbles`, which later versions add when "Pause between messages" is turned on or off. This command removes it, and keeps the rest. Run it, and then the installer of 0.2.5.

```sh
python3 -c '
import json, pathlib
known = ("version", "names", "mcp_servers", "grants", "every_shell_command", "models", "connectors")
file = pathlib.Path.home() / "Library/Application Support/Theophilus/Settings/settings.json"
settings = json.loads(file.read_bytes())
file.write_text(json.dumps({key: settings[key] for key in known if key in settings}, indent=2) + "\n")
'
```

An iPhone's home screen icon added on version 0.2.6 or later leaves the message box too high on 0.2.5. Remove the icon afterwards, and add it again.

## Uninstall

```sh
python3 deploy/mac/remove.py
```

The script removes the program and its login items. It asks before it deletes any data, what Hudson keeps among it, and before it signs out of Claude Code. It never removes the Workspace.

## Limitations

- The memory, the conversation, what Hudson keeps, their keys, the settings and the log are within the agent's reach.
- The App has no authentication. It is served on the Mac's loopback address only, where any local program can reach it.
- A file opens by its path in the Workspace. Once moved or removed, or when you change the Workspace at an update, it stays in the conversation by its name and no longer opens.
- A file that was uploaded and never sent is removed once it is more than 24 hours old. The files you sent stay under `uploads/`, as may one whose message was refused, and are yours to remove.
- On a Mac with an Intel processor, `cryptography`, a package that Theophilus and Hudson need, stays at 48.0.1, the last version with a build for one. Three security advisories are published against that version, on certificates and on PKCS #7. Neither Theophilus nor Hudson uses either.
