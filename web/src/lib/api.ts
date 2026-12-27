// The API server's routes, as typed calls.
//
// createApi(fetcher, request) returns the Api the App calls, and
// createLogApi(fetcher) the log's two reads. Every call is same-origin,
// with a relative URL and, where it has a body, a JSON body, but for a
// file's upload, whose body is the file's bytes, sent by an
// XMLHttpRequest from `request`, since only it tells how much of a body
// has gone. A read or a write resolves to a Result: the body of a 2xx, the
// server's Refusal, or Unreachable when no answer came. send(),
// firstWords() and notices() read server-sent events through
// lib/events.ts, and resolve to how the stream ended. A failed fetch or a
// body that is not JSON resolves to one of these; nothing throws.
//
// The types here are the server's wire shapes. Most bodies are passed on
// as they come. The models, the memory update times, the account's usage,
// the connections, the latest run's servers, the files under outputs/, the
// dashboard and the log are typed as unknown and shaped by their own
// modules, and a message's files by lib/files.ts.

import { readEventStream } from './events'
import { fileOf, type AttachedFile } from './files'
import { HALF_PAIR, pathOf } from './paths'

export interface Names {
  confirmed: boolean
  agent: string
  user: string | null
  // The version of the agent's photo, or null when there is none.
  photo: string | null
  // Whether a reply's bubbles are drawn one at a time (lib/pace.ts): the
  // user's choice, or on until there is one.
  paced_bubbles: boolean
}

// A message of the open session. `files`, as the store keeps it, is
// shaped by lib/files.ts, and left out when the message carries none.
export interface ServerMessage {
  id: string | null
  sender: 'user' | 'agent'
  text: string
  time: string
  files?: AttachedFile[]
  // Why its run was ended before it ended by itself, in the server's word:
  // on a reply, of the run it was kept of; on a message of the user's, of its
  // latest, where nothing was kept and it has no reply. Null, or left out by
  // a server from before it said so, for any other.
  ended?: string | null
}

export interface Messages {
  session: string | null
  // Newest first, as the server gives them.
  messages: ServerMessage[]
  // The context bar's numbers, from the open session's last reply. Each
  // is a whole number, or null if no reply has come since the server
  // started.
  context_tokens: number | null
  context_window: number | null
  // Whether the agent's first words are being written. If so, the App
  // streams them.
  first_words: boolean
  // Why the conversation as it is given lacks something that was recorded,
  // in the server's word, or null where it lacks nothing. The server adds it
  // as soon as it can. Left out by a server from before it said so.
  behind?: string | null
  // The first page of messages before the open session, or null when there
  // is none.
  earlier: EarlierPage | null
  // ID of the user message being answered, sent from any device, or null.
  answering: string | null
}

// An earlier message: session, sender, text and time. It is typed apart
// from ServerMessage, so it is never taken for one of the open session's.
export interface EarlierMessage {
  session: string
  sender: 'user' | 'agent'
  text: string
  time: string
  // The ID of a user message. Used only to match messages across pages.
  id?: string
  // Its files, shaped as a message's of the open session are, and why its
  // run was ended, as one's is.
  files?: AttachedFile[]
  ended?: string
}

// A session's state in the memory:
// - consolidation: in the memory's own words, or null before its wrap-up
//   has begun;
// - wrapped_up_at: when it was wrapped up;
// - wrapped_up_by: who requested it, or null when the memory recorded no
//   one.
export interface SessionState {
  consolidation: 'pending' | 'done' | 'failed' | null
  wrapped_up_at: string | null
  wrapped_up_by: 'user' | 'schedule' | null
}

// A page of earlier messages, newest first as the server sends them, with
// each session's state and the cursor of the next older page (null when no
// message is older).
export interface EarlierPage {
  messages: EarlierMessage[]
  sessions: Record<string, SessionState>
  before: string | null
}

// A grant as the settings file holds it: its tool, its subject under
// `family`, `path` or `host` depending on the tool, and its `id` once saved.
export interface Grant {
  id?: string
  tool: string
  family?: string
  path?: string
  host?: string
  [field: string]: unknown
}

export interface PermissionRequest {
  id: string
  tool: string
  input: unknown
  grants: Grant[]
  withdrawn_at: string
  seconds_left: number
  // True for a shell request from a run started with "Allow all shell
  // commands" on. Such a request offers no grant.
  run_under_setting: boolean
}

export interface Settled {
  id: string
  answer: 'allow' | 'always' | 'deny' | null
  by: 'user' | 'grant' | null
  withdrawn: string | null
}

export interface Answered {
  id: string
  answer: 'allow' | 'always' | 'deny'
  saved: Grant[]
}

export interface Grants {
  grants: Grant[]
  every_shell_command: boolean
}

export interface UnsavedSession {
  id: string
  wrapped_up_at: string
}

// The models, as GET and PUT /api/models return them. For each role:
// - choices: the models that may be chosen, "Default" first, with no name;
// - chosen: the user's choice, or null for "Default";
// - default: what "Default" means on this deployment, or null for the
//   provider's own default;
// - last_used: the model the role last ran on, or null if it has not run
//   since the server started.
export interface ModelChoice {
  name: string | null
  label: string
}

export interface ModelRole {
  role: string
  choices: ModelChoice[]
  chosen: string | null
  default: string | null
  last_used: string | null
}

// A server added in Settings: a local program, or one reached at a URL.
export type NewConnection = { name: string; command: string; args: string[]; env: Record<string, string> } | { name: string; url: string }

// A refusal: HTTP status, error code and message. A refusal of the names
// that is about one name also has `field`, "user" or "agent".
export type Refusal = { ok: false; kind: 'refused'; status: number; error: string; message: string; field?: string; reason?: string }
export type Unreachable = { ok: false; kind: 'unreachable' }
// `notice`, on reads that carry one, is the number of the last notice the
// server had announced when the read began. The data reflects every change
// up to that notice.
export type Result<T> = { ok: true; data: T; notice?: number } | Refusal | Unreachable

export type Answer = 'allow' | 'always' | 'deny'

// The answer to a stop, by the message's ID.
export interface Stopped {
  id: string
  stopping: boolean
}

// A thing of the dashboard's that a message quotes: its panel's ID, its number
// there, and the revision of it that the user was shown, left out for one that
// has none.
export interface Quote {
  panel: string
  number: number
  revision?: number
}

// How a sent message ended. One that failed or was refused for the
// conversation also has `reason`, why in the server's word. A reply that was
// ended before it was whole has `ended`, why in the server's word, and its
// text is what was kept of it.
export type Outcome =
  | { kind: 'reply'; text: string; contextTokens: number | null; contextWindow: number | null; ended?: string }
  | { kind: 'error'; error: string; message: string; reason?: string }
  | { kind: 'refused'; status: number; error: string; message: string; reason?: string }
  | { kind: 'unreachable' }
  | { kind: 'broken' }

// How a first-words stream ended: as a reply stream does, or `none` when no
// words were being written or nothing was recorded.
export type WordsOutcome = Outcome | { kind: 'none' }

export interface StreamHandlers {
  // Called on any bytes received: the response headers or any chunk,
  // keep-alive comments included.
  heard?: () => void
  // Called once, as the turn starts: the server has recorded the message,
  // and its reply is next. The server says so by `recorded`; one of a
  // version before that event, by the first event of the reply. A stream
  // that is open tells nothing of it, since a keep-alive may open it.
  started?: () => void
  // Called with each message of the turn as the server says that it is
  // recorded: who sent it, and its time, as the conversation's messages
  // give them. One of a version before it said so never does.
  recorded?: (sender: ServerMessage['sender'], time: string) => void
  text?: (piece: string) => void
  // Called with each file the agent presents in the turn, as it does,
  // shaped as the conversation's files are, its direction `presented`.
  file?: (file: AttachedFile) => void
  permission?: (request: PermissionRequest) => void
  settled?: (settled: Settled) => void
  // Called with the number of the last notice announced before this turn
  // began. Every notice of the turn is numbered above it.
  notice?: (number: number) => void
}

// Handlers for the notices stream. A notice carries a kind and an
// increasing number, never the content that changed.
export interface NoticeHandlers {
  heard?: () => void
  // Called once the stream is open, with the number of the last notice
  // announced before it opened.
  open?: (number: number) => void
  notice?: (number: number, kind: string) => void
}

// How a notices stream ended: `ended` (by itself or by abort),
// `unreachable`, or `refused`.
export type NoticesOutcome = { kind: 'ended' } | { kind: 'unreachable' } | { kind: 'refused'; status: number; error: string }

export interface Api {
  names(): Promise<Result<Names>>
  confirmNames(user: string, agent: string): Promise<Result<Names>>
  messages(): Promise<Result<Messages>>
  // The page of earlier messages that the cursor `before` names.
  earlier(before: string): Promise<Result<EarlierPage>>
  // Sends a message, with the IDs of the files it carries, none or one to
  // ten, and what it quotes, as many, and reads its reply.
  send(id: string, text: string, files: readonly string[], handlers: StreamHandlers, signal?: AbortSignal, quotes?: readonly Quote[]): Promise<Outcome>
  // Asks for the reply to a message to be stopped. `stopping` is whether the
  // server is answering the message, and so stops it; how the reply ended is
  // told as every reply's end is. One with no answer within STOP_WAIT is
  // unreachable.
  stop(id: string): Promise<Result<Stopped>>
  // Uploads a file's bytes under its name, telling `progress` how many of
  // them have gone, and resolves to the server's object for it.
  upload(file: Blob, name: string, progress: (sent: number, total: number) => void, signal?: AbortSignal): Promise<Result<AttachedFile>>
  firstWords(handlers: StreamHandlers, signal?: AbortSignal): Promise<WordsOutcome>
  newSession(): Promise<Result<{ wrapped_up: string | null }>>
  // Also returns the agent's photo version, or null.
  permissions(): Promise<Result<{ permissions: PermissionRequest[]; photo: string | null }>>
  answer(id: string, answer: Answer): Promise<Result<Answered>>
  grants(): Promise<Result<Grants>>
  removeGrant(id: string): Promise<Result<{ removed: string }>>
  everyShellCommand(on: boolean): Promise<Result<{ every_shell_command: boolean }>>
  pacedBubbles(on: boolean): Promise<Result<{ paced_bubbles: boolean }>>
  unsavedSessions(): Promise<Result<{ sessions: UnsavedSession[] }>>
  retryUnsaved(id: string): Promise<Result<{ id: string }>>
  // models() reads every role's models. setModel() sets one role's choice:
  // a model name, or null for "Default". Both return untrusted JSON, shaped
  // by lib/models.ts.
  models(): Promise<Result<unknown>>
  setModel(role: string, model: string | null): Promise<Result<unknown>>
  // When the memory was last updated, the hour a day starts, and the next
  // start of a day. Untrusted JSON, shaped by lib/top.ts.
  memory(): Promise<Result<unknown>>
  // Whether the provider reports the account's usage, and how much of its
  // window is spent, as it last reported it, or none. Untrusted JSON,
  // shaped by lib/store.ts.
  usage(): Promise<Result<unknown>>
  // The connections: the user's own servers, the account's connectors and
  // the servers found in Claude Code. Untrusted JSON, shaped by
  // lib/connections.ts. Each change returns the connections as they now
  // stand. A program is added with its command, arguments and environment
  // variables; a URL server with its URL.
  connections(): Promise<Result<unknown>>
  addConnection(server: NewConnection): Promise<Result<unknown>>
  removeConnection(name: string): Promise<Result<unknown>>
  copyConnection(name: string): Promise<Result<unknown>>
  accountConnectors(on: boolean): Promise<Result<unknown>>
  // The MCP servers the agent's latest run reported, each with its tools.
  mcpServers(): Promise<Result<unknown>>
  // A page of the files under outputs/ in the Workspace, newest first: the
  // first, or the one after the cursor `before`. Untrusted JSON, shaped by
  // lib/outputs.ts.
  outputs(before?: string): Promise<Result<unknown>>
  // Deletes the file at a path under outputs/ for good: its parts joined by
  // "/", sent as one percent-encoded segment.
  deleteOutput(path: string): Promise<Result<unknown>>
  // The dashboard's panels, shown and hidden, each with what it holds now; one
  // panel shown or hidden, or given a size, by its ID, one of the two at a time;
  // and the panels put in an order, by their IDs. The last two return them as
  // they then stand. Untrusted JSON, shaped by lib/dashboard.ts.
  dashboard(): Promise<Result<unknown>>
  changePanel(id: string, change: { shown: boolean } | { size: string }): Promise<Result<unknown>>
  arrangePanels(order: readonly string[]): Promise<Result<unknown>>
  // Holds the notices stream open until it ends or `signal` aborts it.
  notices(handlers: NoticeHandlers, signal?: AbortSignal): Promise<NoticesOutcome>
}

// Response header carrying a notice number, on reads and on a message's
// stream.
export const NOTICE_HEADER = 'Theophilus-Notice'

export function noticeOf(response: Response): number | null {
  const given = response.headers?.get(NOTICE_HEADER)
  if (given === null || given === undefined || !/^[0-9]{1,16}$/.test(given.trim())) return null
  return Number(given.trim())
}

type Fetch = typeof fetch

// How long a request to stop a reply waits for its answer, in milliseconds,
// before it is given up as unreachable, so that the user can ask again. The
// server answers as it reads one, and waits for nothing: how long the reply then
// takes to end is no part of it. An answer that comes later is read by nobody.
export const STOP_WAIT = 15000

// Returned, without sending anything, for a call whose path could not be
// built: the same refusal the server gives a request it cannot read.
const UNWRITABLE: Refusal = Object.freeze({ ok: false, kind: 'refused', status: 400, error: 'bad_request', message: '' })

// Returned, without sending anything, for a file whose name cannot be
// written in a header: the refusal the server gives a name it cannot take.
const UNNAMED: Refusal = Object.freeze({ ok: false, kind: 'refused', status: 400, error: 'bad_name', message: '' })

export function createApi(fetcher: Fetch, request: () => XMLHttpRequest = () => new XMLHttpRequest()): Api {
  // `wait` is how long the answer may take, in milliseconds, or none for as long
  // as it takes.
  async function call<T>(method: string, path: string | null, body?: unknown, wait?: number): Promise<Result<T>> {
    if (path === null) return UNWRITABLE
    let response: Response
    try {
      response = await fetcher(path, {
        method,
        signal: wait === undefined ? undefined : AbortSignal.timeout(wait),
        cache: 'no-store',
        credentials: 'same-origin',
        headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
      })
    } catch {
      return { ok: false, kind: 'unreachable' }
    }
    return read<T>(response)
  }

  return {
    names: () => call('GET', '/api/names'),
    confirmNames: (user, agent) => call('PUT', '/api/names', { agent, user }),
    messages: () => call('GET', '/api/messages'),
    earlier: (before) => call('GET', pathOf`/api/messages?before=${before}`),
    send: (messageId, text, files, handlers, signal, quotes) => send(fetcher, messageId, text, files, handlers, signal, quotes),
    stop: (messageId) => call('POST', pathOf`/api/messages/${messageId}/stop`, {}, STOP_WAIT),
    upload: (file, name, progress, signal) => upload(request, file, name, progress, signal),
    firstWords: (handlers, signal) => firstWords(fetcher, handlers, signal),
    newSession: () => call('POST', '/api/new-session', {}),
    permissions: () => call('GET', '/api/permissions'),
    answer: (requestId, answer) => call('POST', pathOf`/api/permissions/${requestId}`, { answer }),
    grants: () => call('GET', '/api/grants'),
    removeGrant: (grantId) => call('DELETE', pathOf`/api/grants/${grantId}`),
    everyShellCommand: (on) => call('PUT', '/api/every-shell-command', { on }),
    pacedBubbles: (on) => call('PUT', '/api/paced-bubbles', { on }),
    unsavedSessions: () => call('GET', '/api/unsaved-sessions'),
    retryUnsaved: (sessionId) => call('POST', pathOf`/api/unsaved-sessions/${sessionId}/retry`, {}),
    models: () => call('GET', '/api/models'),
    setModel: (role, model) => call('PUT', '/api/models', { role, model }),
    memory: () => call('GET', '/api/memory'),
    usage: () => call('GET', '/api/usage'),
    connections: () => call('GET', '/api/connections'),
    addConnection: (server) => call('POST', '/api/connections', server),
    removeConnection: (name) => call('DELETE', pathOf`/api/connections/${name}`),
    copyConnection: (name) => call('POST', '/api/found-connections', { name }),
    accountConnectors: (on) => call('PUT', '/api/account-connectors', { on }),
    mcpServers: () => call('GET', '/api/mcp-servers'),
    outputs: (before) => call('GET', before === undefined ? '/api/outputs' : pathOf`/api/outputs?before=${before}`),
    deleteOutput: (path) => call('DELETE', pathOf`/api/outputs/${path}`),
    dashboard: () => call('GET', '/api/dashboard'),
    changePanel: (id, change) => call('PUT', pathOf`/api/dashboard/${id}`, change),
    arrangePanels: (order) => call('PUT', '/api/dashboard', { order }),
    notices: (handlers, signal) => notices(fetcher, handlers, signal),
  }
}

// Reads a response as JSON: its body on a 2xx, or the server's refusal. A
// body that is not JSON, as from a proxy in between, becomes a refusal
// with error `unreadable`.
async function read<T>(response: Response): Promise<Result<T>> {
  let body: unknown
  try {
    body = await response.json()
  } catch {
    return { ok: false, kind: 'refused', status: response.status, error: 'unreadable', message: '' }
  }
  if (response.ok) {
    const notice = noticeOf(response)
    return notice === null ? { ok: true, data: body as T } : { ok: true, data: body as T, notice }
  }
  return refusal(response.status, body)
}

function refusal(status: number, body: unknown): Refusal {
  const shaped = body !== null && typeof body === 'object' ? (body as Record<string, unknown>) : {}
  return {
    ok: false,
    kind: 'refused',
    status,
    error: typeof shaped.error === 'string' ? shaped.error : 'unreadable',
    message: typeof shaped.message === 'string' ? shaped.message : '',
    ...(typeof shaped.field === 'string' ? { field: shaped.field } : {}),
    ...reasonOf(shaped),
  }
}

// The reason an answer carries, where it carries one.
function reasonOf(shaped: { reason?: unknown }): { reason?: string } {
  return typeof shaped.reason === 'string' ? { reason: shaped.reason } : {}
}

// Sends a message and reads the reply stream: `recorded` for the message
// and then for its reply, `text` pieces and permission events, then one
// `reply` or `error`. A stream that ends before either is `broken`. The body
// is {id, text}, with `files` only when the message carries any, and `quotes`
// only when it quotes something.
export async function send(fetcher: Fetch, id: string, text: string, files: readonly string[], handlers: StreamHandlers, signal?: AbortSignal, quotes: readonly Quote[] = []): Promise<Outcome> {
  const outcome = await streamed(
    fetcher,
    '/api/messages',
    {
      signal,
      method: 'POST',
      cache: 'no-store',
      credentials: 'same-origin',
      headers: { Accept: 'text/event-stream', 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, text, ...(files.length ? { files } : {}), ...(quotes.length ? { quotes } : {}) }),
    },
    handlers,
    false,
  )
  return outcome as Outcome
}

// An upload that hears nothing for this many milliseconds, no more of its
// body gone and no answer begun, is stopped as unreachable, as a reply's
// stream silent for STREAM_SILENCE is (lib/store.ts).
export const UPLOAD_SILENCE = 45000

// The kind the App gives an answer to an upload that is not the server's:
// no JSON, a 2xx with no file object, or a refusal with no kind. The server
// never sends it, so such an answer is never taken for a refusal of the
// file's bytes, and may be retried.
export const BAD_RESPONSE = 'bad_response'

// Uploads a file to POST /api/files: its bytes as the body, its name
// percent-encoded as UTF-8 in X-File-Name, and no type of its own, since
// the server decides a file's type from its bytes alone. The browser sends
// the body's length. `progress` is told each time more of the body has
// gone. The 201's file object is shaped. A name holding half of a
// surrogate pair, which no header can carry, is refused here, as the
// server refuses a name it cannot read; a request that fails, falls silent
// for UPLOAD_SILENCE or is stopped by `signal` is unreachable.
export function upload(request: () => XMLHttpRequest, file: Blob, name: string, progress: (sent: number, total: number) => void, signal?: AbortSignal): Promise<Result<AttachedFile>> {
  if (HALF_PAIR.test(name)) return Promise.resolve(UNNAMED)
  return new Promise((resolve) => {
    const xhr = request()
    let silence: ReturnType<typeof setTimeout> | undefined
    const heard = () => {
      clearTimeout(silence)
      silence = setTimeout(() => xhr.abort(), UPLOAD_SILENCE)
    }
    const done = (result: Result<AttachedFile>) => {
      clearTimeout(silence)
      resolve(result)
    }
    const unreachable = () => done({ ok: false, kind: 'unreachable' })
    xhr.open('POST', '/api/files')
    xhr.setRequestHeader('Accept', 'application/json')
    xhr.setRequestHeader('Content-Type', 'application/octet-stream')
    xhr.setRequestHeader('X-File-Name', encodeURIComponent(name))
    xhr.upload.onprogress = (event) => {
      heard()
      if (event.lengthComputable) progress(event.loaded, event.total)
    }
    xhr.onprogress = heard
    xhr.onload = () => done(uploaded(xhr.status, xhr.responseText))
    xhr.onerror = unreachable
    xhr.ontimeout = unreachable
    xhr.onabort = unreachable
    signal?.addEventListener('abort', () => xhr.abort(), { once: true })
    xhr.send(file)
    heard()
  })
}

// The answer to an upload: the file object of a 2xx, or the refusal by its
// kind; anything else is BAD_RESPONSE.
function uploaded(status: number, text: string): Result<AttachedFile> {
  const bad = { ok: false, kind: 'refused', status, error: BAD_RESPONSE, message: '' } as const
  let body: unknown
  try {
    body = JSON.parse(text)
  } catch {
    return bad
  }
  if (status >= 200 && status <= 299) {
    const file = fileOf(body)
    return file ? { ok: true, data: file } : bad
  }
  const shaped = body !== null && typeof body === 'object' ? (body as Record<string, unknown>) : {}
  return typeof shaped.error === 'string' ? refusal(status, body) : bad
}

// Streams the agent's first words: `text` pieces, then one `reply`,
// `error`, or `none` when no words were being written. A stream that ends
// before any of them is `broken`.
export async function firstWords(fetcher: Fetch, handlers: StreamHandlers, signal?: AbortSignal): Promise<WordsOutcome> {
  return streamed(
    fetcher,
    '/api/first-words',
    { signal, method: 'GET', cache: 'no-store', credentials: 'same-origin', headers: { Accept: 'text/event-stream' } },
    handlers,
    true,
  )
}

// The events a message's stream carries only once the message is recorded.
const AFTER_RECORDING = new Set(['recorded', 'text', 'file', 'permission', 'permission_settled', 'reply'])

// Reads a reply or first-words event stream to its end. Only a first-words
// stream (`words`) may end with `none`.
async function streamed(fetcher: Fetch, path: string, init: RequestInit, handlers: StreamHandlers, words: boolean): Promise<WordsOutcome> {
  let response: Response
  try {
    response = await fetcher(path, init)
  } catch {
    return { kind: 'unreachable' }
  }
  const type = (response.headers.get('Content-Type') ?? '').split(';')[0].trim().toLowerCase()
  if (!response.ok || type !== 'text/event-stream' || response.body === null) {
    const result = await read<unknown>(response)
    if (result.ok) return { kind: 'refused', status: response.status, error: 'unreadable', message: '' }
    if (result.kind === 'unreachable') return { kind: 'unreachable' }
    return { kind: 'refused', status: result.status, error: result.error, message: result.message, ...reasonOf(result) }
  }
  handlers.heard?.()
  const turn = noticeOf(response)
  if (turn !== null) handlers.notice?.(turn)
  let started = false
  let outcome: WordsOutcome | null = null
  await readEventStream(response.body, (event) => {
    let data: unknown
    try {
      data = JSON.parse(event.data)
    } catch {
      return false
    }
    const shaped = data !== null && typeof data === 'object' ? (data as Record<string, unknown>) : null
    if (shaped === null) return false
    if (!started && AFTER_RECORDING.has(event.event)) {
      started = true
      handlers.started?.()
    }
    switch (event.event) {
      case 'recorded':
        if ((shaped.sender === 'user' || shaped.sender === 'agent') && typeof shaped.time === 'string') handlers.recorded?.(shaped.sender, shaped.time)
        return false
      case 'text':
        if (typeof shaped.text === 'string') handlers.text?.(shaped.text)
        return false
      case 'file': {
        const file = fileOf(shaped)
        if (file?.direction === 'presented') handlers.file?.(file)
        return false
      }
      case 'permission':
        if (typeof shaped.id === 'string') handlers.permission?.(shaped as unknown as PermissionRequest)
        return false
      case 'permission_settled':
        if (typeof shaped.id === 'string') handlers.settled?.(shaped as unknown as Settled)
        return false
      case 'reply':
        outcome = {
          kind: 'reply',
          text: typeof shaped.text === 'string' ? shaped.text : '',
          contextTokens: count(shaped.context_tokens),
          contextWindow: count(shaped.context_window),
          ...(typeof shaped.ended === 'string' ? { ended: shaped.ended } : {}),
        }
        return true
      case 'error':
        outcome = {
          kind: 'error',
          error: typeof shaped.error === 'string' ? shaped.error : 'failed',
          message: typeof shaped.message === 'string' ? shaped.message : '',
          ...reasonOf(shaped),
        }
        return true
      case 'none':
        if (!words) return false
        outcome = { kind: 'none' }
        return true
      default:
        return false
    }
  }, () => handlers.heard?.())
  return outcome ?? { kind: 'broken' }
}

// Holds the notices stream open: one `open` event, then `notice` events,
// each with its number, until the stream ends or `signal` aborts it.
// Malformed events are skipped.
export async function notices(fetcher: Fetch, handlers: NoticeHandlers, signal?: AbortSignal): Promise<NoticesOutcome> {
  let response: Response
  try {
    response = await fetcher('/api/notices', { signal, method: 'GET', cache: 'no-store', credentials: 'same-origin', headers: { Accept: 'text/event-stream' } })
  } catch {
    return { kind: 'unreachable' }
  }
  const type = (response.headers.get('Content-Type') ?? '').split(';')[0].trim().toLowerCase()
  if (!response.ok || type !== 'text/event-stream' || response.body === null) {
    const result = await read<unknown>(response)
    if (result.ok) return { kind: 'refused', status: response.status, error: 'unreadable' }
    if (result.kind === 'unreachable') return { kind: 'unreachable' }
    return { kind: 'refused', status: result.status, error: result.error }
  }
  handlers.heard?.()
  await readEventStream(
    response.body,
    (event) => {
      let data: unknown
      try {
        data = JSON.parse(event.data)
      } catch {
        return false
      }
      const shaped = data !== null && typeof data === 'object' ? (data as Record<string, unknown>) : null
      const number = shaped?.notice
      if (typeof number !== 'number' || !Number.isSafeInteger(number) || number < 0) return false
      if (event.event === 'open') handlers.open?.(number)
      else if (event.event === 'notice' && typeof shaped?.kind === 'string') handlers.notice?.(number, shaped.kind)
      return false
    },
    () => handlers.heard?.(),
  )
  return { kind: 'ended' }
}

export function count(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null
}

// The log's two routes. Their bodies are passed on as they come and shaped
// by lib/log.ts, since any string in a log entry may be hostile.

export type Level = 'debug' | 'info' | 'warning' | 'error'

export interface LogQuery {
  // The lowest level shown.
  level: Level
  // The components to show; all of them when empty.
  components: readonly string[]
  // `before`: the page older than this entry. `after`: the entries newer
  // than it.
  before?: number
  after?: number
}

export interface LogApi {
  read(query: LogQuery): Promise<Result<unknown>>
  readMessage(id: string): Promise<Result<unknown>>
}

export function logQuery(query: LogQuery): string {
  const params = new URLSearchParams()
  params.set('level', query.level)
  for (const component of query.components) params.append('component', component)
  if (query.before !== undefined) params.set('before', String(query.before))
  if (query.after !== undefined) params.set('after', String(query.after))
  return `/api/log?${params.toString()}`
}

export function createLogApi(fetcher: Fetch): LogApi {
  async function get(path: string | null): Promise<Result<unknown>> {
    if (path === null) return UNWRITABLE
    let response: Response
    try {
      response = await fetcher(path, { method: 'GET', cache: 'no-store', credentials: 'same-origin', headers: { Accept: 'application/json' } })
    } catch {
      return { ok: false, kind: 'unreachable' }
    }
    return read<unknown>(response)
  }
  return {
    read: (query) => get(logQuery(query)),
    readMessage: (id) => get(pathOf`/api/log/messages/${id}`),
  }
}
