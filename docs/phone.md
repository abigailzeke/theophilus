# Open the App from a phone

Theophilus serves the App on the machine's loopback address only. A phone, or any other device, reaches it over a private network that ends on the machine. These steps use Tailscale, installed and signed in on both devices.

If you set another port with `THEOPHILUS_PORT`, use it in place of 8642 in the commands and the address below.

> [!WARNING]
> The App has no authentication. Every device that can reach the served address can read the conversation and direct the agent.

1. Serve the App's port within your tailnet, over HTTPS. Tailscale asks you to enable HTTPS for the tailnet if it is off.

   ```sh
   tailscale serve --bg --https=8642 http://127.0.0.1:8642
   ```

   `tailscale serve status` shows the address, for example `https://computer.example.ts.net:8642`.

2. Give Theophilus that address, without `https://`. It refuses a request for any address it was not given.

   In Docker:

   ```sh
   echo 'THEOPHILUS_HOSTS=computer.example.ts.net:8642' >> deploy/docker/.env
   docker compose -f deploy/docker/compose.yaml up -d
   ```

   If `deploy/docker/.env` already has a `THEOPHILUS_HOSTS` line, add the address to that line after a comma, in place of the first command: only the last such line is read.

   From source on macOS:

   ```sh
   python3 deploy/mac/install.py --hosts computer.example.ts.net:8642
   ```

3. Open the address on the phone, with Tailscale connected.

To stop serving the port, run `tailscale serve --https=8642 off`.

## On an iPhone's home screen

Opened from the home screen, the App fills the screen, without the browser's bars. In Safari, open the App's address, tap Share, and choose Add to Home Screen. On iOS 27, Share is inside the page's menu, and Add to Home Screen is under View More. Other versions may have them elsewhere.

An icon added before version 0.2.6 keeps the App's old top, which ends below the clock, until you remove the icon and add it again. Removing an icon deletes nothing of the conversation, which the server keeps. An icon added again follows the phone's appearance, light or dark, until you choose another in Settings.
