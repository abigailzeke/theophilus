# Architecture

## Bird's-eye view

Theophilus is a self-hosted personal AI agent for one user. One Python process, the package `theophilus`, serves the App, runs the agent through Claude Code, decides its permission requests, and keeps its memory in Mind Palace, the package `mindpalace`, an in-process library over an encrypted SQLite database. Claude Code, the one provider, runs as a child process. The files that messages carry lie in the Workspace, behind the Files port, and the memory records each as an attachment of its message. The files the agent writes under `outputs/` are listed, served and deleted through the same port alone, with no attachment, no model and no memory.

A second package, `palace`, is the memory as a service of its own, with a process, a database and an MCP server. It is being built beside the memory that Theophilus uses, and nothing calls it yet.

The path of one message:

1. The App sends it to `POST /api/messages` on the API server. Its files go first, each by `POST /api/files`, which stores the file under `uploads/` in the Workspace and records it as an attachment that no message holds yet; the message names them by their IDs.
2. The Chat turn holds the turn lock, so one message is answered at a time, gets the session context by `build_context`, and records the message. Recording it attaches the files it names, in its own transaction; one it cannot name refuses the message as `unknown_file`, before anything is submitted.
3. The Claude Code adapter starts Claude Code in the Workspace, in the session's conversation, with the context, a fixed list of built-in tools, the Tool server and the user's MCP servers. Each file is a line after the message's words, with its path in the Workspace, its name, its type and its size, and the self-description tells the agent to read it with Claude Code's Read tool.
4. Each permission request goes through the Tool server's permission tool to Guardrails: allowed by a saved grant, put to the user in the App, or denied.
5. The reply streams to the App as server-sent events, and is recorded. A file the agent presents by `present_file` is recorded as an attachment of the turn and published to the file board, and the stream of the request that sent the message writes a `file` event for it. The reply is recorded with the files presented in its turn; the `reply` event carries none, and another device reads them with the recorded reply.
6. A wrap-up, at the hour a day starts or on the user's request, closes the session; the Worker then runs the memory's tasks through a second Claude Code provider, with no tools, and the memory checks each answer before writing it.

## Code map

- `src/theophilus/`: the orchestrator, as ports and adapters.
  - `use_cases/`: `chat_turn`, `first_words`, `naming`, `wrap_up`, `memory_task` and `forgetting`, on ports alone.
  - `ports/`: `Memory`, `Provider`, `Files`, `SecretStore`, `Log` and `Notices`.
  - `adapters/inbound/`: `ApiServer`, the HTTP server for the App; `Scheduler`, the timer for wrap-ups and rollups; `Worker`, which runs the memory's tasks.
  - `adapters/outbound/`: `MindPalaceMemory`, `ClaudeCodeProvider` with `ChildProcessRunner`, `WorkspaceFiles`, `KeyFileSecretStore`, `SqliteLog` and `ClaudeCodeServers`.
  - `composition.py`: the composition root, which wires every part; `__main__.py` calls it.
  - `guardrails.py`: `Guardrails`, which decides each permission request.
  - `tool_server.py`: `ToolServer`, the loopback MCP server for `search_memory`, `present_file` and the permission tool.
  - `file_types.py`: what a file may be, decided from its bytes, and the limits; `file_board.py`: `FileBoard`, which carries each presented file to the stream of its turn's reply; `outputs.py`: `Outputs`, the files under `outputs/` as the App lists them, a page at a time, and opens one, each found from its bytes, a read model over the Files port.
  - `dashboard.py`: `Dashboard`, which joins the dashboard's panels from `panel_definitions.py`, whose definitions are data in `panel_definitions.json`; `tool_registry.py`, every tool in one list, with its sources in `tool_sources.py`; `own_data.py`, the server's own data as panels show it; and `dashboard_file.py`, what the user has chosen to show and to hide. `panel_blocks.py`: the blocks a panel is made of, their limits, and their check.
  - `user_settings.py`: `UserSettings`, over `settings.json`: names, grants, MCP servers.
  - `recording.py`: the log's recording proxies and `Recorder`.
  - `notices.py` (`NoticeBoard`), `connections.py`, `agent_photo.py`, `conversation.py`, `first_words_runner.py`, `http_guard.py`, `whole_file.py` and `claude_code_tools.py`: smaller parts, each named for what it holds. `whole_file.py` is the one writer of the settings, the agent's photo and the dashboard's choices: each is replaced whole, by a new file moved over it.
- `src/mindpalace/`: the memory, which calls no model and no network.
  - `palace.py`: `MindPalace`, the facade: argument checks, one lock, one unit of work per operation.
  - `interface.py`, `errors.py`, `keys.py`: public types, errors, and `generate_key`.
  - `logic/`: the rules, with no SQL, such as `extract.py`, `rollups.py`, `context.py`, `retrieval.py` and `tasks.py`.
  - `prompts/`: one template per model step.
  - `store/port.py`: `Store` and `Unit`; `store/sqlite/`: `SqliteStore`, over `palace.db`, with SQLCipher and FTS5.
- `src/palace/`: the memory service, as ports and adapters, started by `python -m palace serve`. It records the messages of a conversation, and finds and reads them.
  - `core/`: what each tool does, on the ports alone: `memory.py`, with its limits, words, times, excerpts and cursors.
  - `ports/db.py`: the db port; `outbound/sqlite/`: its adapter, over `memory.db`, with SQLCipher and FTS5.
  - `inbound/`: the MCP server, written by hand, in the protocol's revision 2026-07-28 alone: `mcp_server.py`, the HTTP server and its one endpoint; `mcp_messages.py`, the protocol's messages and the checks of a request; `tools.py`, the tools, by the key each is listed to; and `mcp_check.py`, the client of `python -m palace check`.
  - `composition.py`: the composition root and the commands; `folder.py`, `keys.py`, `settings.py`, `service_log.py`, `whole_file.py` and `names.py`: smaller parts, each named for what it holds.
- `web/`: the App, in Vue and TypeScript, built by Vite into `src/theophilus/app_files/`.
  - `src/components/ReaderView.vue`, with `src/lib/reader.ts`: the reader, a view of the frame of its own, which draws a Markdown or text file of at most 64 KiB, Markdown by the renderer the replies use, in `src/lib/markdown.ts`.
  - `src/components/FilesView.vue` and `FileRow.vue`, with `src/lib/outputs.ts`: the Files view, a view of the frame of its own, which lists the files under `outputs/` and deletes one after asking, knowing of the App only the two calls of the API that read a page and delete a file; a file of it carries the address of its bytes, as a card's does, and opens by `src/lib/open.ts`'s `pressed()`, as a card of the conversation does.
- `deploy/mac/`: `install.py`, `remove.py`, their shared `deployment.py`, and `consents.py`, which asks macOS for privacy consents.
- `deploy/docker/`: `Dockerfile`, `compose.yaml` and `Dockerfile.dockerignore`.
- `evals/`: the evaluation set of the memory's prompts.
- `tests/`: `theophilus/`, `mindpalace/`, `palace/`, `evals/` and `deploy/`.

## Mind Palace

**What it stores.** Messages, in sessions between wrap-ups; episodes, each one thing that happened or was stated, tied to its message; entities and relationships; events, episodes that changed an entity or a relationship; patterns, what was told of an entity on two or more days of a week; profiles; summaries of days, weeks, months and years; tasks, one model call each; and attachments, each a file a message carries, by its path in the Workspace, its name, its type and its size. A message's attachments are rendered by their name and type wherever the message is, for extraction, in the context and as a search's row, and nothing reads a file's content.

**A wrap-up.**

1. `begin_consolidation` closes the session and cuts it into segments, at most 15,000 tokens by default.
2. For each segment, EXTRACT writes its episodes and new entities, with the end of the segment before as context only; SELECT picks the episode each correction the user stated supersedes; DECIDE joins episodes into events and names the profiles changed.
3. UPDATE rewrites each changed profile, one task each.

**Days and weeks.** Once a day has ended, DECIDE (day) reads it whole and adds events resting on two or more of its episodes, before the day's summary. Once a week has ended, PATTERN finds its patterns, before the week's summary. Months and years are summarised from finer summaries and their own rows. `request_rollup` queues only periods that have ended, hold something, and have no current summary.

**A session's context.** `build_context` builds seven parts in code: the agent's profile, the relationship of the agent and the user, the user's profile, the entity index, the summaries of the five days before yesterday, the rows of yesterday and today, and the recent messages, each within a limit in tokens. The first four are stable, so a prompt cache can reuse them. The context is stored at a session's first call and given back unchanged.

**A search.** `retrieve` reads by one key: `entity`, `date`, `words` (stemmed full-text search) or `of`, which opens a row given earlier one level finer, down to an episode's message. Rows come coarse before fine, at most 30 a page, never superseded. The agent has it as `search_memory`.

## Rules that hold everywhere

- **Ports and adapters.** Use cases import only the standard library and ports; ports only the standard library and other ports. No adapter imports another. Only `composition.py` imports `theophilus.adapters`, and only `__main__.py` imports `composition.py`. Only the Memory adapter and the composition root import `mindpalace` (`tests/theophilus/test_boundaries.py`).
- **Mind Palace's layers.** `sqlcipher3` is imported in `store/sqlite/driver.py` alone, `logic/` loads no database driver, and no module imports `theophilus` or reads the environment (`tests/mindpalace/test_dependencies.py`).
- **The memory service stands alone.** `palace` shares no code with `theophilus` or `mindpalace`, and none of them imports another. In it the core imports only the standard library and the ports, `inbound/` alone knows the protocol, `outbound/sqlite/driver.py` alone imports `sqlcipher3`, and `composition.py` alone reads the environment (`tests/palace/test_boundaries.py`). It keeps everything in the folder `PALACE_DIR` names, readable by its owner alone: the memory, encrypted, its key, a key for each of its two clients, the settings, and a log that holds no content. The host's key is listed the tool that records a message, and the agent's key the tools that read. The schema refuses any change to a message and any deletion of one.
- **No account.** Nothing under `src/` names an operating-system account: no `pwd`, `grp` or `getpass`, no user or group ID, no `USER`, no home folder, no `sudo` (`tests/deploy/test_docker_tree.py`).
- **Permissions.** Claude Code runs with `--permission-prompt-tool`, so each request reaches Guardrails: allowed by a saved grant, put to the user during a message's turn, or denied. The exception is the user's switch for every shell command, under which Claude Code's own rule allows its shell tool. No run loads a Claude Code settings source or runs a hook. Before any grant, Guardrails allows the Tool server's search and `present_file`, and then a Write or an Edit whose path is absolute and normalised, whose input holds only its tool's known fields, and whose real path lies under the Workspace's real path followed by `/outputs/`, a turn running or not: a path through a link that leads out of it asks, and the decision is logged as `outputs`. The folder the self-description names is held to it (`tests/theophilus/test_self_description.py`). Its known limits are a link swapped in between the decision and the write, and a file under `outputs/` that is a hard link to one elsewhere, each of which needs rights that already reach every file the account can. Nothing in Theophilus makes `outputs/`: the agent's first Write there does. A Read inside the Workspace asks nothing, by Claude Code's own permission mode, and never reaches Guardrails.
- **The Tool server** has no authentication and the agent's shell can reach it, so it serves only the read-only search, the permission tool, and `present_file`, which shows the user a regular file already in the Workspace, during a message's turn alone, and refuses a link, a folder, anything outside and a sent file, by the folder's identity on disk and never by a path's spelling.
- **Files.** A file's type is decided from its bytes, never from its name or a header, by `file_types.py`: a JPEG, PNG or WebP picture of at most 8 MiB and 4,096 pixels a side, a PDF, or UTF-8 text with no NUL, labelled Markdown, CSV or plain text by its name. A file is at most 20 MiB, and a message carries at most ten, as a reply does. Through the Files port, a sent file is written as it arrives to `uploads/<yyyy-mm-dd>/<id>.<extension>` in the Workspace, readable and writable by its owner alone, and given its name once whole, never in place of another; a path names a file only when its own entry is a regular file, not a link, and its real path lies inside the Workspace's; and the only files ever removed are a sent one and, at the user's own act in the Files view, one under `outputs/`. A presented file stays where the agent wrote it. `GET /api/outputs` lists the files under `outputs/`, newest first, a page at a time, each with its type found from its bytes by the same rules, or why it cannot be opened, a file the server cannot read among them; `GET /api/outputs/<path>` serves one, as a presented file is served; and `DELETE /api/outputs/<path>` removes one for good, the user's own act, announced as the notice `outputs`. The three take a file by one rule: no name in its path under `outputs/` begins with a dot, its own entry is a regular file, not a link or a folder, and its real path lies under the Workspace's real path followed by `/outputs/`, as the allowance of a write there has it. Its known limits are a folder swapped for a link between that check and a removal, and a file under `outputs/` that is a hard link to one elsewhere, each of which needs rights that already reach every file the account can. What the bytes of a listed file are is read once for each version of it, by its path, its size and the time it was changed, a PDF's from its head and any other file's whole, and is kept in the process alone, for at most 1,000 files. `GET /api/files/<id>` serves an attachment's bytes as they lie, a picture under its own type and a text as `text/plain`, both in the photo's sandbox, and a PDF as itself, framed by nothing, and answers `410` once its path no longer names a regular file inside the Workspace. No file is encrypted.
- **Forgetting.** An attachment that no message has named within 24 hours of its recording is forgotten, at start and at each start of a day, and a sent one's file is removed only once its forgetting took. At start, the temporary files of a store cut off are also removed, and so is every file under `uploads/` older than 24 hours that no attachment names.
- **The usage is optional.** A provider may report the account's usage of its window: the window's length, the share spent and when it resets. The Claude Code adapter reports the week's, from the rate-limit event of every run, chat and memory alike; any other provider reports none, and the App then draws none. The latest is held in the process alone and never logged, so after a restart there is none until the next run, and none is served once its window has started again.
- **The dashboard.** `GET /api/dashboard` gives every panel, shown or hidden, and `PUT /api/dashboard/<id>` shows or hides one, announced as the notice `panels`. No model is called for either. A definition gives a panel its title, its source, the blocks it may hold and whether it is shown by default. Three are defined and shown by default: how the memory's update stands, the usage, and the newest files under `outputs/`. Every registered tool has a panel by the generic definition, hidden by default, with its state and how many tools it offers. The tool registry joins by ID what four sources tell it, each in the registry's own words: the Tool server's table without the permission tool, the user's MCP server list by its names alone, the servers the latest message's run named, and Claude Code's built-in tools; an entry holds nothing of how a server is reached. Each of the account's connectors is `disabled` while they are off. A panel that is shown is filled each time the dashboard is read, and nothing of it is kept. Its blocks are of five kinds and hold plain text alone, and code checks them against its definition and drops what does not fit. A panel that cannot be filled says so, and the others are given all the same; a settings file that cannot be read is the exception, and fails the whole answer, as it does every route that reads the settings. The user's choices are kept in `dashboard.json`, beside `settings.json`. A file that cannot be read counts as no choice made: the next choice replaces one that is broken, and is refused, with the file kept, for one the system cannot read or one of a newer version. Each part knows only the interfaces it joins (`tests/theophilus/test_dashboard_boundaries.py`).
- **Encryption.** `palace.db` is encrypted with SQLCipher. Its key is in the file `THEOPHILUS_MEMORY_KEY_FILE` names; a key file open to the group or others is refused. Mind Palace uses the key once, at opening, and keeps it nowhere. An existing memory is never given a new key.
- **The model proposes, code decides.** Code checks each answer's structure, that every ID it names was in its prompt, and bounds on times and lengths. A refused answer writes nothing, and the retry's prompt carries the reasons. Wording is measured by the evaluation set, never in code.
- **The record.** The schema holds it: messages are never changed; messages, entities, relationships, episodes, events, patterns and tasks are never deleted; a superseded episode or event stays; one task runs at a time. An attachment's own fields never change: it is written unattached and attached once, a sent one to the user's message and a presented one to the agent's, never to a message of a session whose consolidation has begun, and an attached one is never deleted.
- **Stored text stays text:** every tag a template uses is broken in it, and a line that would read as a heading is escaped.
- **The log holds no content:** no message, reply, memory or file text, no name, no key. A file the agent reads, writes or presents is kept by its path, as `file_presented` for one presented, a file deleted from the Files view by its path, as `output_deleted`, and a file received by its type, its size and its pixels. A panel of the dashboard is kept by its ID, as `dashboard.show` for one shown or hidden and `panel_filled` for one filled, and never by a word of it. Only `composition.py` imports `recording.py`.

## Deployments

**A Mac.** `deploy/mac/install.py` installs Theophilus as the user's own account, under `~/Library/Application Support/Theophilus`, with the key in `Key/memory.key`, and starts it at login through the launch agent `local.theophilus`. The agent can do whatever that account can; the App's permissions are the only control. `deploy/mac/remove.py` removes it.

**Docker.** `deploy/docker/compose.yaml` runs one container, where the server and Claude Code share one account, `theo`, so the memory, its key, the settings and the log are within the agent's reach. The port is published on the loopback address alone, and three named volumes hold the data, the sign-in and the Workspace.

The steps are in [README.md](README.md).

## Tests and evaluation

The Python sets run with `src` on `PYTHONPATH`, or the package installed with its `dev` extra:

- `pytest tests/theophilus`: the orchestrator, with fakes and recordings of Claude Code. `*_container.py` tests run only when `THEOPHILUS_PROOF_CONTAINER` names a running container.
- `pytest tests/mindpalace`: the memory, each test on a database of its own.
- `pytest tests/palace`: the memory service, each test on a folder of its own, those of its process on a port of their own, with recordings of what Claude Code sends.
- `pytest tests/evals`: the evaluation set's own tests, on recordings.
- `pytest tests/deploy`: the Mac install and removal in a temporary home folder, and the Docker files read as text. Tests that install the wheel need `THEOPHILUS_WHEELHOUSE`, a folder of wheels for an offline pip.

The first four are roots of their own, by their `pytest.ini`. In `web/`, `npm test` runs the unit tests, and `npm run e2e` drives the built App in headless Chrome. The drives of files, of the reader and of the Files view, `web/e2e/files.mjs`, `web/e2e/reader.mjs` and `web/e2e/files-view.mjs`, run each journey against the two servers of `web/e2e/servers.mjs`: the stub, `stub.mjs`, and the real server, `real_server.py`, which runs the API server of `src/` with the Files port's adapter over a Workspace of its own, the fake memory and a stand-in for Claude Code. A journey that needs the stub's own script runs on the stub alone.

The evaluation set in `evals/` measures whether a model follows the memory's prompts: invented conversations in `evals/cases/` run through the memory, with checks in code, not a model, on what it then holds. From the repository's root, this replays the hand-written outputs in `evals/recorded/`, calling no model:

```sh
python -m evals --replay evals/recorded
```

`--list` lists the cases, and `--live MODULE:NAME` calls a model through a provider the caller names. It exits 0 when every check passed, 1 when one failed, 2 when the run was refused, and 3 when the provider could not make a call.
