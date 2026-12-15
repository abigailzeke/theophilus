# Theophilus in Docker

Theophilus is a self-hosted personal AI agent for one user, with a memory of its own. This folder runs it in one Docker container, opened in a browser on the same computer, with Claude Code as its provider, signed in to the user's own Claude subscription.

It needs git, Docker with Compose v2, and a Claude subscription that includes Claude Code. Every command below runs from the root of a clone of the repository:

```sh
git clone https://github.com/abigailzeke/theophilus.git
cd theophilus
```

## Start

1. Build the image and start the container. The first build downloads the base images and packages, and takes a few minutes.

   ```sh
   docker compose -f deploy/docker/compose.yaml up -d --build
   ```

2. Sign in to Claude Code, once. The command prints a link: open it in a browser, sign in with the Claude account, and paste the code the page shows into the terminal. The sign-in is kept in the `theophilus-sign-in` volume, across restarts and rebuilds.

   ```sh
   docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
   ```

   `claude auth status` in place of `claude auth login` shows whether it is signed in. Until it is, a message sent in the App gets no reply, only the line "The provider could not take the message, and nothing reached the Model."

3. Open http://127.0.0.1:8642 and give the two names the App asks for, the user's and the agent's. Neither can be changed later.

What Theophilus prints is shown by:

```sh
docker compose -f deploy/docker/compose.yaml logs theophilus
```

## Settings

The port is 8642 unless `THEOPHILUS_PORT` names another, and the memory's days follow `TZ`, UTC unless it names a zone such as `Europe/London`. Either is set in the shell before `up`, or as a line such as `THEOPHILUS_PORT=8650` in `deploy/docker/.env`, which git ignores. The App is then at that port.

If another program holds the port, the start fails with `address already in use`: set `THEOPHILUS_PORT` and run the command of step 1 again.

## From a phone

The App opens from another device over a private network that ends on this computer. With Tailscale, installed and signed in on both devices:

1. On this computer, serve the port inside the tailnet over HTTPS, at the port Theophilus is on. Tailscale asks to turn HTTPS on for the tailnet if it is off.

   ```sh
   tailscale serve --bg --https=8642 http://127.0.0.1:8642
   ```

   `tailscale serve status` shows the address, such as `https://computer.example.ts.net:8642`.

2. Give Theophilus that address, without `https://`, in `deploy/docker/.env`, and start the container again. The server refuses a request that names an address it was not given.

   ```sh
   echo 'THEOPHILUS_HOSTS=computer.example.ts.net:8642' >> deploy/docker/.env
   docker compose -f deploy/docker/compose.yaml up -d
   ```

3. On the phone, with Tailscale on, open the address.

`tailscale serve --https=8642 off` stops serving it.

## Stop and update

```sh
docker compose -f deploy/docker/compose.yaml down
```

This stops and removes the container and keeps its volumes, with the memory, the settings and the sign-in; `up -d` starts it again. Until it is stopped, Docker starts the container again whenever Docker starts.

To update, run `git pull`, then the command of step 1 again. The volumes are kept.

## Remove

```sh
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth logout
docker compose -f deploy/docker/compose.yaml down --volumes --rmi local
```

The first command, run while the container runs, signs Claude Code out. The second removes the container, its network, the image and the three volumes: `theophilus-data`, with the memory, its key, the settings and the log; `theophilus-sign-in`; and `theophilus-workspace`, the agent's files. A memory removed with its key cannot be recovered.

## Limits

- The server and the agent run as one account, `theo`, so the memory's database, its key, the settings and the log are files within the agent's reach.
- The App has no authentication. The port is published on this computer's loopback address alone, where every program on this computer reaches it.
- Nothing backs the volumes up, and removing them removes the memory.
