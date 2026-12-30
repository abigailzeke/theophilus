<p align="center">
<picture>
  <source media="(prefers-color-scheme: dark) and (min-width: 481px)" srcset="docs/app/header-dark.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/app/header-phone-dark.webp">
  <source media="(max-width: 480px)" srcset="docs/app/header-phone.webp">
  <img src="docs/app/header.webp" alt="Theophilus. A self-hosted personal AI agent that never forgets. In the App on a phone, the user does not know what to give Mum for her birthday, and the agent answers that in January she said that she misses painting.">
</picture>
</p>

<p align="center">
  <a href="https://github.com/abigailzeke/theophilus/releases/latest"><img src="https://img.shields.io/github/v/release/abigailzeke/theophilus?color=264e3e" alt="The latest release"></a>
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/license-PolyForm%20Shield%201.0.0-264e3e" alt="License: PolyForm Shield 1.0.0"></a>
</p>

<p align="center">
  <a href="#features">Features</a> · <a href="#quick-start">Quick start</a> · <a href="#how-it-works">How it works</a> · <a href="#security">Security</a> · <a href="#documentation">Documentation</a> · <a href="#roadmap">Roadmap</a>
</p>

Theophilus is a personal AI agent for one user. It runs on your own machine, on macOS or Linux, through Claude Code and your existing Claude subscription, with no API key. You talk to it in one continuous conversation in the browser, on a computer or a phone. Its persistent memory carries across sessions, so it knows you, your work and the people in your life.

<picture>
  <source media="(prefers-color-scheme: dark) and (min-width: 481px)" srcset="docs/app/dashboard-dark.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/app/dashboard-phone-dark.webp">
  <source media="(max-width: 480px)" srcset="docs/app/dashboard-phone.webp">
  <img src="docs/app/dashboard.webp" alt="The dashboard: three questions from the agent, today's six plans, the memory, the context and the latest file. In a wide window, also the week's usage, the subagents and two connected tools.">
</picture>

## Features

- **Persistent memory.** Mind Palace, the memory, consolidates each day into events, summaries, and profiles of you and of the people and things you discuss. Every session starts with that context, and the agent can search the rest by name, date or full text.
- **One continuous conversation.** There are no separate chats. It picks up where you left off, on any device, and you can stop a reply while it is being written.
- **Dashboard.** Panels show the memory, the context, your usage, the agent's subagents, its latest files and what is planned for today. Arrange, resize and hide them, and show one for each connected tool.
- **Questions that wait.** The agent leaves what can wait on the dashboard. Press a question to quote it in your message, and answer it there.
- **Life tools.** Hudson, a second service installed with Theophilus, keeps a planner and a scratch pad. Say what you mean to do on a day, and the agent saves it as a plan without being asked. Today's plans are on the dashboard.
- **Files.** Send pictures, PDFs and text files. What the agent makes for you appears in the conversation and in the Files view.
- **Tools and MCP servers.** The agent runs shell commands, searches the web, starts subagents, and uses the MCP servers you add and your Claude account's connectors.
- **Approval.** A tool call that needs permission waits for your answer. Allow it once, allow it always, or deny it.
- **Local storage.** The memory, the conversation and what Hudson keeps are encrypted SQLite databases on your machine.
- **Models and usage.** Choose the models, and see how much of your plan's weekly limit is used.
- **Activity log.** The App lists what the agent and its subagents did, with no message content.

<picture>
  <source media="(prefers-color-scheme: dark) and (min-width: 481px)" srcset="docs/app/answering-dark.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/app/answering-phone-dark.webp">
  <source media="(max-width: 480px)" srcset="docs/app/answering-phone.webp">
  <img src="docs/app/answering.webp" alt="A question from the dashboard, quoted in the message box, with the agent's suggestion taken as the answer. In a wide window, a reply is also being stopped while the next message is written.">
</picture>

<a id="installation"></a>

## Quick start

Theophilus needs a Claude subscription that includes Claude Code. Replies and memory updates count towards your plan's limits. It runs in Docker, where the agent works inside a container, or from source on macOS, where it works as your own user account. Both install [Hudson](docs/hudson.md), a second service, beside it.

### Docker

Requires macOS or Linux, Git, and Docker with Compose v2.

Set `TZ` to your own time zone first, as [Configuration](docs/docker.md#configuration) describes. The planner's day and the times of plans go by it, and it is UTC until you do.

```sh
git clone https://github.com/abigailzeke/theophilus.git
cd theophilus
docker compose -f deploy/docker/compose.yaml up -d --build
docker compose -f deploy/docker/compose.yaml exec theophilus claude auth login
```

The first build takes a few minutes. The last command prints a link. Open it, sign in, and paste the code shown into the terminal. Then open http://127.0.0.1:8642, and enter your name and the agent's, which cannot be changed later.

[Install with Docker](docs/docker.md) covers the configuration, the data, updating and uninstalling.

### From source on macOS

Requires macOS 13+, Git, Python 3.11 to 3.15, Node.js 20.19+ or 22.12+ with npm, and Claude Code.

```sh
git clone https://github.com/abigailzeke/theophilus.git
cd theophilus
python3 deploy/mac/install.py
```

The installer asks a few questions, builds the App, signs in to Claude Code in the browser, and starts Theophilus and Hudson, now and at each login. Then open the address it prints.

[Install from source on macOS](docs/macos.md) covers the same for a Mac.

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
    <img src="docs/how-it-works.svg" alt="How a message is answered, in ten numbered steps. The App sends it to Theophilus, one process that holds the API server, the Chat turn, the Dashboard, Mind Palace, the conversation's record, the Scheduler, the Tool server and Guardrails. Theophilus starts Claude Code, the agent harness, which calls the model. The steps are listed below." width="520">
  </picture>
</p>

1. The App sends the message to the API server, which hands it to the Chat turn.
2. The Chat turn builds the session's context from Mind Palace, the memory.
3. The Chat turn records the message in Mind Palace, and then in the conversation's record, which the App shows.
4. The Chat turn starts Claude Code, the agent harness, with the context and the message.
5. Claude Code calls the model, on your Claude subscription.
6. When the model asks for it, Claude Code searches the memory through the Tool server.
7. When a tool needs permission, Guardrails allows it by a rule of its own or by a saved grant, asks you in the App, through the API server, or denies it.
8. The API server streams the reply to the App as it is written, and you can stop it there.
9. The Chat turn records the reply in the same two places, or what had arrived of it when it was stopped.
10. Once a day, or when you ask, a wrap-up turns the session into episodes, events and profiles, by tasks that Claude Code runs.

Steps 5 to 7 repeat, with step 8 beside them, until the reply is whole. Each day, week, month and year is summarised once it has ended. A part with a dashed edge is outside this journey: the subagents that Claude Code can start; the Workspace, the folder it works in; the MCP servers you add and the web, which it reaches through its tools; and the Dashboard. Hudson stands beside these. Claude Code reads and changes what it keeps, over MCP, and the Dashboard reads today's plans from it.

[ARCHITECTURE.md](ARCHITECTURE.md) describes the components and the code. [Use the App](docs/app.md#how-it-works) has a second figure, of how a question waits on the dashboard.

## Security

- **What leaves your machine.** Your messages, the session's context and what the agent reads go to Anthropic, through Claude Code. The websites, MCP servers and connectors it uses receive what it sends them. Theophilus has no telemetry of its own. Claude Code sends usage metrics and error reports of its own, which Theophilus does not turn off.
- **No authentication.** The App is served on the loopback address only. Any program on the machine, and any device you serve the port to, can open it.
- **The agent's reach.** In Docker, the agent can reach what is in the container, and the network. From source, it can read and change anything your user account can. Either way the memory, the conversation, their keys and the settings are within its reach, and it can read and change what Hudson keeps.
- **What it does without asking.** The agent reads files in the Workspace, its own folder, writes under `outputs/` there, searches the memory, shows you files, leaves you questions, and reads, adds, changes and removes what Hudson keeps. By Claude Code's own rules it also runs some read-only shell commands there, such as `ls`, and opens some documentation sites. A setting, off at first, lets it run other shell commands too. Whatever else Claude Code's own rules allow, it may also do without asking.
- **Encryption.** The memory, the conversation and what Hudson keeps are encrypted, each with its own key. The Workspace, the agent's questions, the settings, the log and Claude Code's own records of the conversation are not.
- **No backup.** Theophilus makes none. Neither a memory without its key nor what Hudson keeps without its own can be recovered. A command [copies what Hudson keeps](docs/hudson.md#back-up-and-restore).

## Documentation

| Page | What it covers |
|---|---|
| [Install with Docker](docs/docker.md) | Configuration, data, updating, going back to an earlier version, uninstalling |
| [Install from source on macOS](docs/macos.md) | The installer, data, updating, going back to an earlier version, uninstalling |
| [Open the App from a phone](docs/phone.md) | A private network with Tailscale, and an iPhone's home screen |
| [Use the App](docs/app.md) | The conversation, files, the dashboard, permissions, connections, the memory, settings and the log |
| [Hudson](docs/hudson.md) | The scratch pad, collections and the planner, use from Claude Code, backing up and restoring |
| [Architecture](ARCHITECTURE.md) | The components, the code, its rules and its tests |
| [Releases](https://github.com/abigailzeke/theophilus/releases) | What changed in each version |

## Roadmap

In development, in order:

1. **Life tools.** A finance tool in Hudson, beside the scratch pad and the planner.
2. **Memory.** Mind Palace as a separate service, over the Model Context Protocol (MCP).
3. **Voice.** Dictation in the App first.

Planned: model providers by API key, scheduled tasks and notifications, incognito chat, and a hardened Docker deployment.

## License

[PolyForm Shield 1.0.0](LICENSE.md). Theophilus may be used, modified and distributed for any purpose except providing a product that competes with it.
