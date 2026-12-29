# Use the App

The App runs in a browser, on a computer or [a phone](phone.md). Everything below is the same with [Docker](docker.md) and [from source on macOS](macos.md).

## First start

Enter your name and the agent's. Neither can be changed later. The agent's photo is optional. To add, change or remove it later, select the agent at the top of the conversation.

## The conversation

There is one conversation, shared by every device you open the App on. The agent answers one message at a time.

<p>
<picture>
  <source media="(prefers-color-scheme: dark) and (min-width: 481px)" srcset="app/conversation-dark.webp">
  <source media="(prefers-color-scheme: dark)" srcset="app/conversation-phone-dark.webp">
  <source media="(max-width: 480px)" srcset="app/conversation-phone.webp">
  <img src="app/conversation.webp" alt="The conversation. Yesterday evening's messages are followed by a note that the memory was updated at 04:00, and by this morning's messages.">
</picture>
</p>

- **Stop a reply.** While the agent replies, Send becomes Stop. What was already written stays in the conversation, marked as stopped, and any changes the agent made remain. The agent is told with your next message.
- **Limits.** A reply is ended after an hour, or when Claude Code has written nothing for fifteen minutes. The time a permission request waits for you does not count towards the fifteen minutes.
- **Pause between messages.** A reply arrives one message at a time. Turn this off in Settings to have it arrive without pauses.

## Files

Attach files with the plus button, by pasting, or by dropping them on the conversation. A message takes up to ten. The agent is told to read each file before it answers.

| | Files you send | Files the agent presents |
|---|---|---|
| Types | Pictures, PDFs, and text in UTF-8, such as Markdown and CSV | JPEG, PNG and WebP pictures, PDFs, and text in UTF-8 |
| Size | At most 20 MiB each | At most 20 MiB each, and 8 MiB for a picture |
| Kept in | `uploads/` in the Workspace | The Workspace |

Any other type is refused. The App sends each picture as a JPEG of at most 2,576 pixels on its long edge, and refuses one the browser cannot open. The agent is told to write the files it makes under `outputs/`, and can show you any file of the Workspace that you did not send. It presents at most ten files with a reply.

The Files view, behind the folder button at the top, lists what is under `outputs/`, newest first. A picture opens full screen. Markdown and text of up to 64 KiB open in a reader. A PDF or a longer document opens in a new tab, or in the share sheet on a phone. Delete asks first, and then removes the file from the Workspace for good.

## The dashboard

The button beside the plus button opens the dashboard. It shows how many of the agent's questions wait for you.

| Panel | What it shows |
|---|---|
| Work queue | The agent's open questions, at most ten |
| Memory | When the memory was last updated, and when it next is |
| Context | How much of the model's context window the session uses |
| Usage | How much of your plan's weekly limit is used |
| Subagents | The subagents of the latest reply that started any, and how each stands |
| Recent files | The newest files under `outputs/` |
| Planner | What is planned for today, which [Hudson](hudson.md) keeps. It stands last until you move it |

Built-in tools, MCP servers and connectors have panels too, hidden until you show them. Each shows the tool's state and how many tools it offers.

**Arrange it.** Press Edit. Drag a panel to move it, or select it to move it a step at a time, to make it small, wide or tall, or to hide it. Hidden panels are listed under Not shown. Press Done to finish. A change shows at once, and is saved after that. While Hudson does not respond, saving each change can take up to two seconds, one after another, and Done shows a spinner meanwhile: keep the App open until it has gone.

<p>
<picture>
  <source media="(prefers-color-scheme: dark) and (min-width: 481px)" srcset="app/arranging-dark.webp">
  <source media="(prefers-color-scheme: dark)" srcset="app/arranging-phone-dark.webp">
  <source media="(max-width: 480px)" srcset="app/arranging-phone.webp">
  <img src="app/arranging.webp" alt="The dashboard while it is arranged. The planner's tile is picked and tall, and the controls under it move it, hide it or give it one of three sizes. In a wide window, the tile is also dragged to a new place.">
</picture>
</p>

**Answer a question.** Press the question. It is quoted in the message box, with a field for your answer and the agent's suggestion if it has one. One message can answer up to ten. An answer never counts as a permission. While the Work queue is hidden, the agent asks its new questions in the conversation.

### How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="how-the-dashboard-works-dark.svg">
    <img src="how-the-dashboard-works.svg" alt="How a question waits on the dashboard, in eight numbered steps, one under the other. Claude Code, the agent harness, adds it to the work queue, where it waits for you, and the App shows it on a panel of the dashboard. Your answer goes back to Claude Code as a message that quotes it. The steps are listed below." width="520">
  </picture>
</p>

1. While it replies to a message, the agent can add a question to the work queue, through the Tool server.
2. The App loads the dashboard's panels, when it opens and each time the server says that something on them has changed.
3. The Dashboard reads the question from the work queue, with no call to the model.
4. When you press the question, the App quotes it in the message box.
5. The App sends your answer as a message that quotes the question.
6. The Chat turn marks the question as answered in the work queue.
7. The Chat turn starts Claude Code, the agent harness, with the message, as with any other.
8. The agent settles the question, with what came of it, and it leaves the dashboard.

You choose which panels are shown, in what order and at what size, and the Dashboard keeps that in `dashboard.json`. Every other panel is read from its own source in the same way.

## Permissions

A tool call that needs permission opens a request, with the command, the file or the address in full.

- **Allow** allows it once.
- **Always allow** also saves the permission it shows: a program's commands, one file, one website, web search, or one tool of an MCP server. It is not offered for every request.
- **Deny** refuses it. A request that nobody answers is refused when its time runs out.

Settings lists the saved permissions. Remove one and the agent asks again.

Reading a file in the Workspace needs no permission, by Claude Code's own rule. Neither does writing one under `outputs/` there, nor using Theophilus's own tools, which search the memory, present a file and keep the Work queue. Nor does anything that the agent does in [Hudson](hudson.md): it reads, adds, changes and removes there without asking. It changes something there only while it answers a message, and a subagent can only read there. By Claude Code's own rules the agent also runs some read-only shell commands in the Workspace, such as `ls`, and opens some documentation sites, both without asking. Subagents ask as the agent does.

> [!WARNING]
> "Allow all shell commands", in Settings, lets the agent run shell commands without asking. A command can read, change or send any data the agent's account can reach, and content the agent reads, such as a web page, can instruct it to run one. Claude Code's own checks still ask before a few destructive commands, and do not catch every case.

## Tools and connections

The agent has Claude Code's tools for the shell, files, web search and web pages, and [Hudson](hudson.md)'s, and starts subagents for parts of a task. A reply waits for all of them. Background shell commands are turned off, and a command that reaches its timeout is stopped.

In Settings, under Connections:

- **Add a connection** adds an MCP server, by its program or its URL. Each of its tools asks before each use, until you choose Always allow. Theophilus cannot sign in to a server that needs a sign-in of its own.
- **Found in your Claude Code** offers the servers your own Claude Code has, from source on macOS only. Adding one copies its environment variables.
- **Account connectors** lets the agent use the connectors of your Claude account, such as Gmail. It is on unless you turn it off.

## The memory

Theophilus records every message. At 04:00 each day, in the machine's time zone or the container's, it closes the session and consolidates it into events, summaries of days, weeks, months and years, and profiles of you, the agent, and the people and things you discuss. Update now, at the top of the conversation, does the same at once. Either way the context starts again from what the memory holds.

A session starts with the profiles, the summaries of the last days and the latest messages. The agent can search the rest by name, date or full text, down to the message itself.

When you correct the agent, the correction supersedes the earlier record, which is kept but no longer used. If an update fails, the conversation says so and offers Retry.

## Settings

| Section | What it holds |
|---|---|
| Agent | The pause between messages, the models for replies, memory updates and subagents, and the connections |
| Session | How full the context is, and your plan's weekly usage |
| You | The appearance, light or dark, and the saved permissions |
| Log | What the agent, its subagents and Theophilus did |

The weekly usage comes from Claude Code, and is read when the agent replies or the memory updates. Fable may be billed to usage credits, depending on your plan.

## The log

The log keeps 30 days. It holds no message, reply, memory or file text, and no names. It does hold the path of each file the agent reads, writes, edits or presents and of each file you delete in the Files view, the address's host for a web page, and each shell command, which can hold short texts, with what looks like a secret masked. It is not encrypted.
