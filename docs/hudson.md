# Hudson

Hudson is a suite of life tools for an agent, installed with Theophilus. It is a service of its own, with one encrypted file, and speaks MCP. Theophilus's agent uses it as you talk with it, and asks no permission for that. The dashboard shows what is planned for today, and follows as the agent changes it. Any other MCP client on the same machine can use it too, with its key. It keeps for you:

- **A scratch pad.** One page of plain text that an agent reads, and writes on at your word.
- **Collections.** Lists of items, each with fields and a status, and at most 5,000 items to a list. An agent saves an item as you speak of it and says that it did, finds and changes the items, and removes one only when you ask.
- **A planner,** the first collection, by which you plan a day by talking. A plan has a title, a start, an end and a note, of which only the title is needed, and is planned, done or dropped. A day's plans are given in their order, and after them those of earlier days that are still planned.

## Use from Claude Code

From source on macOS:

```sh
claude mcp add --transport http hudson http://127.0.0.1:8644/mcp --header "Authorization: Bearer $(cat "$HOME/Library/Application Support/Theophilus/Hudson/clients/agent.key")"
```

In Docker, Hudson's port is not published. Remove the `#` before `ports` under `hudson` in `deploy/docker/compose.yaml`, which publishes it on the host's loopback address only, run the command of [step 2](docker.md#install) again, then:

```sh
claude mcp add --transport http hudson http://127.0.0.1:8644/mcp --header "Authorization: Bearer $(docker compose -f deploy/docker/compose.yaml exec -T hudson cat /var/lib/hudson/clients/agent.key)"
```

## Back up and restore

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

New volumes, as on another machine, have a new key. To restore a copy into them, start the containers there once, by the command of [step 2](docker.md#install), then put the copy's key in place of the new one, by the key file's own name. The new key is set aside beside it, as `hudson.key.~1~`.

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
