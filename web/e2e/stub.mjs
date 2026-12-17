// A stub of the API server for the end-to-end test: it serves the built
// App with the contract's headers, and speaks the contract, the stream of a
// reply included. It listens on 127.0.0.1, on a port the system picks.
// What each sent message does is scripted by the test, one turn at a time.
//
// The stream is framed as the real server frames it
// (src/theophilus/adapters/inbound/api_server.py, _Events): HTTP/1.0,
// written on the socket itself, its headers at the first write and not
// before, so that the first byte waits for the first event or for a
// keep-alive comment after keepAlive quiet milliseconds; and the
// connection closed at its end. "Always allow" settles every other request
// waiting that the grants it saved cover, by "grant". A refusal of a name
// taken carries its field and Naming's sentence. Switches in state give a
// 421 on every route of the API, a 503 on the routes of the memory, and
// settings_unreadable on the routes of the grants.
//
// The log's two routes are the server's: the entries are kept oldest
// first, each with its ID, and read newest first by level, part, before
// and after; one message's are
// read oldest first. A switch gives 503 log_unavailable on both. Every
// reading of them is kept in logReads, with its query.
//
// The agent's first words: when the test has scripted them,
// confirming the names or reading an empty conversation with the names
// confirmed starts them, once; GET /api/messages says "first_words" while
// they are written; and GET /api/first-words streams what was written so
// far as one "text", then each piece, then "reply" or "error", or "none"
// when none are being written. The reply records the agent's message with
// the ID "first_words". A message sent meanwhile is refused as busy, which
// the App never meets, since it holds Send while it watches them.
//
// The models' route: GET and PUT /api/models, each answering
// every role's choices, its choice, what "Default" means and the model it
// last ran on; a write takes a role and a choice's name, or null.
//
// The memory's route: GET /api/memory answers how the
// latest update stands, when the memory was last updated, the hour a day
// starts and the next start of a day, as the test sets them in
// state.memory; POST /api/new-session, which "Update now" calls, begins
// an update by the user, still working until the test says how it ended,
// as the server's wrap-up does.
//
// The connections' read and the latest run's servers: GET
// /api/connections and GET /api/mcp-servers, each answering what the state
// holds, none of the user's own servers and no run by default, so that
// Settings shows its Connections group as on a fresh install.
//
// The account's usage: GET /api/usage answers state.usage, which a test
// sets as the server gives it, {window, used, resets_at}; none by default,
// as before any run.
//
// A file a test serves itself: fixtures.files maps a path, its query
// aside, to the file's type and where it is on disk, {type, path}, and a
// GET of that path answers it, before any route of the API. The App's own
// fixtures give none.

import http from 'node:http'
import { readFile } from 'node:fs/promises'
import { randomBytes } from 'node:crypto'
import path from 'node:path'
import { serverTime } from './log-entries.mjs'

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.webmanifest': 'application/manifest+json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
}

const ROUTES = [
  [/^\/api\/names$/, ['GET', 'PUT']],
  [/^\/api\/messages$/, ['GET', 'POST']],
  [/^\/api\/new-session$/, ['POST']],
  [/^\/api\/permissions$/, ['GET']],
  [/^\/api\/permissions\/([^/]*)$/, ['POST']],
  [/^\/api\/grants$/, ['GET']],
  [/^\/api\/grants\/([^/]*)$/, ['DELETE']],
  [/^\/api\/every-shell-command$/, ['PUT']],
  [/^\/api\/unsaved-sessions$/, ['GET']],
  [/^\/api\/unsaved-sessions\/([^/]*)\/retry$/, ['POST']],
  [/^\/api\/first-words$/, ['GET']],
  [/^\/api\/models$/, ['GET', 'PUT']],
  [/^\/api\/memory$/, ['GET']],
  [/^\/api\/connections$/, ['GET']],
  [/^\/api\/mcp-servers$/, ['GET']],
  [/^\/api\/usage$/, ['GET']],
]

// The models' roles, and the choices of each, as the server gives them.
const MODEL_ROLES = ['conversation', 'memory', 'subagents']
const MODEL_CHOICES = [
  { name: null, label: 'Default' },
  { name: 'fable', label: 'Fable' },
  { name: 'sonnet', label: 'Sonnet' },
  { name: 'opus', label: 'Opus' },
  { name: 'haiku', label: 'Haiku' },
]

const hex = () => randomBytes(16).toString('hex')

// What the server tells of each refusal of an answer.
const ANSWER_REFUSED = {
  unknown_request: 'No permission request was given that ID.',
  already_answered: 'This permission request was answered already.',
  withdrawn: 'This permission request was withdrawn before it was answered.',
  not_offered: 'This permission request offers no Always allow.',
}

export function createStub({ root, fixtures }) {
  const state = {
    names: structuredClone(fixtures.names_unconfirmed),
    session: null,
    // The open session's messages, oldest first.
    messages: [],
    // The two numbers of the open session's last reply.
    context: { tokens: null, window: null },
    grants: structuredClone(fixtures.grants.grants),
    everyShell: false,
    // Waiting requests, by ID, in the order they began to wait.
    waiting: new Map(),
    settled: new Map(),
    unsaved: [],
    turn: null,
    newSessionDelay: 0,
    afterNewSession: null,
    // The real server's KEEP_ALIVE, in milliseconds.
    keepAlive: 15000,
    // The names the memory holds for another, by field.
    taken: {},
    refuseApiHost: false,
    memoryDown: false,
    settingsUnreadable: false,
    // The log: its entries, oldest first, each with its ID; how many could
    // not be kept; and whether it can be read.
    logEntries: [],
    logDropped: 0,
    logUnavailable: false,
    // The agent's first words being written: their pieces, their end once
    // it has come, and each watcher's writer; null when none are.
    writing: null,
    // How many times the first words were started.
    firstWordsStarts: 0,
    // The earlier messages, which a test sets: every one, newest
    // first, each {session, sender, text, time}, and where each of their
    // sessions stands, {consolidation, wrapped_up_at}. GET /api/messages
    // gives them thirty to a page, with a cursor of the stub's own for the
    // page before, and ?before= that page.
    earlier: [],
    earlierSessions: {},
    // The models: the name each role's user chose, what
    // "Default" means for each, and the model each last ran on, by role;
    // how long a write takes, in milliseconds; and a refusal of both
    // routes, {status, error, message}, or null.
    models: { chosen: {}, defaults: {}, used: {}, delay: 0, refused: null },
    // The memory's updates, as GET /api/memory gives them; and
    // the session last wrapped up, with when and by whom.
    memory: { latest: null, updated_at: null, day_start_hour: 4, next_update_at: null },
    wrappedUp: null,
    // The connections, and the servers of the latest run.
    connections: { servers: [], connectors: { on: true, chosen: null, deployment: true }, found: null },
    mcpServers: { servers: [], seen_at: null, connectors: null },
    // The account's usage, or null for none.
    usage: null,
  }
  const turns = []
  // The scripts of the agent's first words, each run once, in order.
  const words = []
  const log = []
  const logReads = []
  let nextEntry = 1
  let port = 0
  let origin = ''

  function json(res, status, body, headers = {}) {
    const data = Buffer.from(JSON.stringify(body))
    res.writeHead(status, { 'Content-Type': 'application/json', 'Content-Length': data.length, 'Cache-Control': 'no-store', ...headers })
    res.end(data)
  }
  const refuse = (res, status, error, message, headers) => json(res, status, { error, message }, headers)

  function listed(request) {
    return { ...request.shown, seconds_left: Math.max(0, Math.floor((request.deadline - Date.now()) / 1000)) }
  }

  function record(sender, text, id) {
    if (state.session === null) state.session = hex()
    if (id !== null && state.messages.some((message) => message.id === id)) return
    state.messages.push({ id, sender, text, time: new Date().toISOString() })
  }

  // Settles a waiting request, and puts its event on the stream.
  function settle(id, settled) {
    const request = state.waiting.get(id)
    if (!request) return false
    state.waiting.delete(id)
    state.settled.set(id, settled.withdrawn ? 'withdrawn' : 'answered')
    state.turn?.event('permission_settled', { id, answer: null, by: null, withdrawn: null, ...settled })
    request.resolve(settled)
    return true
  }

  function answer(id, given) {
    if (state.settled.get(id) === 'answered') return [409, 'already_answered']
    if (state.settled.get(id) === 'withdrawn') return [410, 'withdrawn']
    const request = state.waiting.get(id)
    if (!request) return [404, 'unknown_request']
    if (given === 'always' && request.shown.grants.length === 0) return [409, 'not_offered']
    const saved = given === 'always' ? request.shown.grants.map((grant) => ({ id: hex(), ...grant })) : []
    state.grants.push(...saved)
    settle(id, { answer: given, by: 'user' })
    // As Guardrails does: every other request then waiting that the grants
    // now saved cover is allowed at once, settled by the grant.
    const same = (a, b) => a.tool === b.tool && a.family === b.family && a.path === b.path && a.host === b.host
    for (const [other, waiting] of [...state.waiting]) {
      const offered = waiting.shown.grants
      if (offered.length && offered.every((grant) => state.grants.some((held) => same(held, grant)))) {
        settle(other, { answer: 'allow', by: 'grant' })
      }
    }
    return [200, { id, answer: given, saved }]
  }

  // One sent message's turn, as the script drives it.
  function turnFor(req, res, body) {
    let started = false
    let ended = false
    const socket = req.socket
    let last = Date.now()
    // Writes a chunk on the socket, the response's HTTP/1.0 headers first.
    const write = (chunk) => {
      if (ended || socket.destroyed) return
      last = Date.now()
      if (!started) {
        started = true
        socket.write('HTTP/1.0 200 OK\r\nServer: Theophilus\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-store\r\n\r\n')
      }
      socket.write(chunk)
    }
    // A comment whenever keepAlive milliseconds pass with nothing written,
    // from the start, before the first byte as after.
    const beat = setInterval(() => {
      if (Date.now() - last >= state.keepAlive) write(': keep-alive\n\n')
    }, Math.min(250, state.keepAlive))
    const turn = {
      id: body.id,
      text: body.text,
      record: () => record('user', body.text, body.id),
      event(name, data) {
        write(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`)
      },
      piece(text) {
        turn.event('text', { text })
      },
      permission(shown) {
        // As the server lists a request: of a run under the setting only
        // when the step says so.
        const request = { run_under_setting: false, ...shown, id: shown.id ?? hex() }
        const seconds = request.seconds_left ?? 570
        const entry = {
          shown: { ...request, withdrawn_at: new Date(Date.now() + seconds * 1000).toISOString(), seconds_left: seconds },
          deadline: Date.now() + seconds * 1000,
        }
        entry.done = new Promise((resolve) => (entry.resolve = resolve))
        state.waiting.set(request.id, entry)
        turn.event('permission', listed(entry))
        return entry.shown
      },
      settled: (id, settled) => settle(id, settled),
      answered: (id) => state.waiting.get(id)?.done ?? Promise.resolve(null),
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      reply(text, tokens = null, window = null) {
        for (const id of [...state.waiting.keys()]) settle(id, { withdrawn: 'turn_ended' })
        if (text.trim()) record('agent', text, null)
        state.context = { tokens, window }
        turn.event('reply', { text, context_tokens: tokens, context_window: window })
        turn.end()
      },
      error(kind, message = '') {
        for (const id of [...state.waiting.keys()]) settle(id, { withdrawn: 'turn_ended' })
        turn.event('error', { error: kind, message })
        turn.end()
      },
      refuse(status, kind, message = '') {
        clearInterval(beat)
        ended = true
        refuse(res, status, kind, message)
      },
      broken() {
        clearInterval(beat)
        ended = true
        socket.destroy()
      },
      end() {
        clearInterval(beat)
        if (ended) return
        ended = true
        // The stream ends when the connection closes, as with HTTP/1.0.
        if (started) socket.end()
        else res.end()
      },
    }
    return turn
  }

  async function sendMessage(req, res, body) {
    if (!body || typeof body.id !== 'string' || typeof body.text !== 'string' || Object.keys(body).length !== 2) {
      return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly id and text, each a string.')
    }
    if (state.turn || state.writing) return refuse(res, 409, 'busy', fixtures.told.busy)
    const script = turns.shift() ?? defaultTurn
    const turn = turnFor(req, res, body)
    state.turn = turn
    try {
      await script(turn, stub)
    } finally {
      if (state.turn === turn) state.turn = null
      turn.end()
    }
  }

  // The agent's first words, started when they are due and a script for
  // them is waiting: the names confirmed and no message at all.
  function startFirstWords() {
    if (state.writing || !words.length || !state.names.confirmed || state.messages.length) return
    const script = words.shift()
    const writing = { pieces: [], end: null, watchers: new Set() }
    state.writing = writing
    state.firstWordsStarts += 1
    const tell = (name, data) => {
      for (const watcher of writing.watchers) watcher(name, data)
    }
    const end = (name, data) => {
      if (writing.end) return
      writing.end = [name, data]
      if (state.writing === writing) state.writing = null
      tell(name, data)
    }
    const words_ = {
      piece(text) {
        writing.pieces.push(text)
        tell('text', { text })
      },
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      reply(text, tokens = null, window = null) {
        record('agent', text, 'first_words')
        state.context = { tokens, window }
        end('reply', { text, context_tokens: tokens, context_window: window })
      },
      error(kind, message = '') {
        end('error', { error: kind, message })
      },
    }
    Promise.resolve(script(words_, stub)).finally(() => end('none', {}))
  }

  // A watcher of the first words: what was written so far as one piece,
  // then each piece, then their end; or "none" when none are being written.
  function watchFirstWords(req, res) {
    const writing = state.writing
    const socket = req.socket
    socket.write('HTTP/1.0 200 OK\r\nServer: Theophilus\r\nContent-Type: text/event-stream; charset=utf-8\r\nCache-Control: no-store\r\n\r\n')
    const send = (name, data) => {
      if (!socket.destroyed) socket.write(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`)
    }
    if (!writing) {
      send('none', {})
      return socket.end()
    }
    if (writing.pieces.length) send('text', { text: writing.pieces.join('') })
    const watcher = (name, data) => {
      send(name, data)
      if (name !== 'text') {
        writing.watchers.delete(watcher)
        socket.end()
      }
    }
    writing.watchers.add(watcher)
  }

  // The page of earlier messages from the one at from, newest first, with
  // where each of its sessions stands.
  function earlierPage(from) {
    const messages = state.earlier.slice(from, from + 30)
    const sessions = {}
    for (const message of messages) sessions[message.session] = { consolidation: null, wrapped_up_at: null, wrapped_up_by: null, ...state.earlierSessions[message.session] }
    return { messages, sessions, before: from + 30 < state.earlier.length ? `p${from + 30}` : null }
  }

  async function defaultTurn(turn) {
    turn.record()
    turn.piece('Noted. ')
    turn.reply('Noted. That is all.', 1000, 1000000)
  }

  // The routes that reach the memory, and those that read the settings.
  const MEMORY = new Set(['GET /api/messages', 'POST /api/new-session', 'GET /api/unsaved-sessions', 'POST /api/unsaved-sessions/<id>/retry'])
  const SETTINGS = new Set(['GET /api/grants', 'DELETE /api/grants/<id>', 'PUT /api/every-shell-command', 'POST /api/permissions/<id>'])
  const routeOf = (method, pathname) =>
    `${method} ${pathname.replace(/^\/api\/(permissions|grants)\/[^/]+$/, '/api/$1/<id>').replace(/^\/api\/unsaved-sessions\/[^/]+\/retry$/, '/api/unsaved-sessions/<id>/retry')}`

  // The log's routes.
  const LEVELS = { debug: 10, info: 20, warning: 30, error: 40 }
  const PARTS = new Set(['theophilus', 'api_server', 'scheduler', 'worker', 'tool_server', 'chat_turn', 'first_words', 'naming', 'wrap_up', 'memory_task', 'guardrails', 'user_settings', 'agent_photo', 'memory', 'provider', 'agent', 'log'])
  const shown = ({ at, last_at, ...kept }) => ({
    id: kept.id,
    time: serverTime(at),
    level: kept.level,
    component: kept.component,
    name: kept.name,
    message_id: kept.message_id,
    session: kept.session,
    task: kept.task,
    duration_ms: kept.duration_ms,
    outcome: kept.outcome,
    repeated: kept.repeated,
    last_time: kept.last_time ?? (last_at ? serverTime(last_at) : null),
    fields: kept.fields,
  })
  const ID = /^[1-9][0-9]*$/

  function logRoute(req, res, pathname, search) {
    const message = /^\/api\/log\/messages\/([^/]+)$/.exec(pathname)
    if (pathname !== '/api/log' && !message) return refuse(res, 404, 'not_found', 'There is no such route.')
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      return refuse(res, 405, 'method_not_allowed', 'This route takes GET and HEAD alone.', { Allow: 'GET, HEAD' })
    }
    if (message) {
      let id
      try {
        id = decodeURIComponent(message[1])
      } catch {
        id = null
      }
      logReads.push({ path: pathname, id })
      if (id === null || [...id].length < 1 || [...id].length > 200 || id.includes('\0')) {
        return refuse(res, 400, 'bad_request', 'A message ID is 1 to 200 characters, with no NUL.')
      }
      if (state.logUnavailable) return refuse(res, 503, 'log_unavailable', 'The log cannot be read now.')
      const all = state.logEntries.filter((entry) => entry.message_id === id)
      // Its newest 1,000, oldest first.
      return json(res, 200, { id, entries: all.slice(-1000).map(shown), complete: all.length <= 1000 })
    }
    const query = new URLSearchParams(search)
    logReads.push({ path: pathname, query: { level: query.get('level'), components: query.getAll('component'), before: query.get('before'), after: query.get('after'), limit: query.get('limit') } })
    const level = query.get('level') ?? 'info'
    if (!Object.hasOwn(LEVELS, level)) return refuse(res, 400, 'bad_request', 'level is one of debug, info, warning and error.')
    const components = query.getAll('component')
    if (components.some((component) => !PARTS.has(component))) return refuse(res, 400, 'bad_request', 'component is one of the parts.')
    for (const name of ['before', 'after']) {
      if (query.has(name) && !ID.test(query.get(name))) return refuse(res, 400, 'bad_request', `${name} is an entry's ID.`)
    }
    const limit = query.has('limit') ? Number(query.get('limit')) : 100
    if (!Number.isInteger(limit) || limit < 1 || limit > 200) return refuse(res, 400, 'bad_request', 'limit is from 1 to 200.')
    if (state.logUnavailable) return refuse(res, 503, 'log_unavailable', 'The log cannot be read now.')
    const before = query.has('before') ? Number(query.get('before')) : Infinity
    const after = query.has('after') ? Number(query.get('after')) : 0
    const matching = state.logEntries
      .filter((entry) => LEVELS[entry.level] >= LEVELS[level])
      .filter((entry) => !components.length || components.includes(entry.component))
      .filter((entry) => entry.id < before && entry.id > after)
      .reverse()
    const page = matching.slice(0, limit)
    return json(res, 200, {
      entries: page.map(shown),
      before: matching.length > limit ? page[page.length - 1].id : null,
      dropped: state.logDropped,
      oldest_time: state.logEntries.length ? serverTime(state.logEntries[0].at) : null,
    })
  }

  // Keeps an entry, the newest, with the next ID: at is its time, in
  // milliseconds, now when not given, and its outcome "ok" when not given.
  function addEntry(given) {
    const kept = { at: Date.now(), message_id: null, session: null, task: null, duration_ms: null, outcome: 'ok', repeated: 1, last_time: null, fields: {}, ...given, id: nextEntry++ }
    state.logEntries.push(kept)
    return kept
  }

  // A damaged log begun again: the entries kept go, and the IDs begin
  // again from 1, with the log's own entry that says so.
  function resetLog() {
    state.logEntries = []
    nextEntry = 1
    return addEntry({ component: 'log', name: 'reset', level: 'error', fields: { reason: 'damaged' } })
  }

  async function api(req, res, pathname, body) {
    if (state.refuseApiHost) return refuse(res, 421, 'host_refused', 'This server does not answer to that host name.')
    if (pathname === '/api/log' || pathname.startsWith('/api/log/')) return logRoute(req, res, pathname, new URL(req.url, 'http://stub').search)
    const named = routeOf(req.method, pathname)
    if (state.memoryDown && MEMORY.has(named)) return refuse(res, 503, 'memory_unavailable', 'The memory is unavailable.')
    if (state.settingsUnreadable && SETTINGS.has(named)) return refuse(res, 500, 'settings_unreadable', 'The settings file cannot be read.')
    const route = ROUTES.find(([pattern]) => pattern.test(pathname))
    if (!route) return refuse(res, 404, 'not_found', 'There is no such route.')
    const [pattern, methods] = route
    if (!methods.includes(req.method)) {
      return refuse(res, 405, 'method_not_allowed', `This route takes ${methods.join(' and ')} alone.`, { Allow: methods.join(', ') })
    }
    const id = decodeURIComponent(pathname.match(pattern)[1] ?? '')
    const key = `${req.method} ${pattern.source}`
    switch (key) {
      case `GET ${ROUTES[0][0].source}`:
        return json(res, 200, { photo: null, ...state.names })
      case `PUT ${ROUTES[0][0].source}`: {
        if (!body || typeof body.user !== 'string' || typeof body.agent !== 'string') {
          return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly agent and user, each a string.')
        }
        // The names are for good once confirmed: any other
        // names are refused, and the same ones answered as before.
        if (state.names.confirmed && (state.names.agent !== body.agent.trim() || state.names.user !== body.user.trim())) {
          return refuse(res, 409, 'names_confirmed', 'The names are confirmed, and cannot be changed.')
        }
        if (!body.user.trim()) return json(res, 400, { error: 'names_refused', message: "the user's name is empty", field: 'user' })
        if (!body.agent.trim()) return json(res, 400, { error: 'names_refused', message: "the agent's name is empty", field: 'agent' })
        // Naming's own sentences, from src/theophilus/use_cases/naming.py.
        for (const field of ['agent', 'user']) {
          if (state.taken[field] && state.taken[field] === body[field].trim()) {
            return json(res, 409, {
              error: 'name_taken',
              message: `The ${field}'s name is already the name of someone or something else in the memory: choose another name for the ${field}.`,
              field,
            })
          }
        }
        state.names = { confirmed: true, agent: body.agent.trim(), user: body.user.trim() }
        startFirstWords()
        return json(res, 200, { photo: null, ...state.names })
      }
      case `GET ${ROUTES[1][0].source}`: {
        const cursor = new URL(req.url, 'http://stub').searchParams.get('before')
        if (cursor !== null) {
          const from = /^p([1-9][0-9]*)$/.exec(cursor)
          if (!from || Number(from[1]) >= state.earlier.length) return refuse(res, 400, 'bad_request', 'This page of earlier messages is not one the server gave.')
          return json(res, 200, earlierPage(Number(from[1])))
        }
        startFirstWords()
        return json(res, 200, {
          session: state.session,
          messages: [...state.messages].reverse(),
          context_tokens: state.context.tokens,
          context_window: state.context.window,
          earlier: earlierPage(0),
          first_words: state.writing !== null,
          answering: state.turn?.id ?? null,
        })
      }
      case `GET ${ROUTES[10][0].source}`:
        return watchFirstWords(req, res)
      case `POST ${ROUTES[1][0].source}`:
        return sendMessage(req, res, body)
      case `POST ${ROUTES[2][0].source}`: {
        if (state.turn) return refuse(res, 409, 'busy', 'A reply is in progress. Use Update now after it finishes.')
        if (state.newSessionDelay) await new Promise((resolve) => setTimeout(resolve, state.newSessionDelay))
        const closed = state.messages.length ? state.session : null
        if (closed) {
          const at = new Date().toISOString().replace(/\.\d+Z$/, 'Z')
          state.memory = { ...state.memory, latest: 'pending' }
          state.wrappedUp = { session: closed, at, by: 'user', messages: state.messages.map((message) => ({ ...message })) }
        }
        state.session = null
        state.messages = []
        state.context = { tokens: null, window: null }
        state.afterNewSession?.()
        return json(res, 200, { wrapped_up: closed })
      }
      case `GET ${ROUTES[3][0].source}`:
        return json(res, 200, { permissions: [...state.waiting.values()].map(listed), photo: state.names.photo ?? null })
      case `POST ${ROUTES[4][0].source}`: {
        if (!body || !['allow', 'always', 'deny'].includes(body.answer) || Object.keys(body).length !== 1) {
          return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly answer, which is allow, always or deny.')
        }
        const [status, result] = answer(id, body.answer)
        if (status === 200) return json(res, 200, result)
        return refuse(res, status, result, ANSWER_REFUSED[result])
      }
      case `GET ${ROUTES[5][0].source}`:
        return json(res, 200, { grants: state.grants, every_shell_command: state.everyShell })
      case `DELETE ${ROUTES[6][0].source}`: {
        const index = state.grants.findIndex((grant) => grant.id === id)
        if (index < 0) return refuse(res, 404, 'unknown_grant', 'No saved grant has that ID.')
        state.grants.splice(index, 1)
        return json(res, 200, { removed: id })
      }
      case `PUT ${ROUTES[7][0].source}`: {
        if (!body || typeof body.on !== 'boolean' || Object.keys(body).length !== 1) {
          return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly on, which is true or false.')
        }
        // As the server: the setting takes effect at the next message's
        // run, and settles no request waiting.
        state.everyShell = body.on
        return json(res, 200, { every_shell_command: state.everyShell })
      }
      case `GET ${ROUTES[8][0].source}`:
        return json(res, 200, { sessions: state.unsaved })
      case `GET ${ROUTES[12][0].source}`:
        return json(res, 200, state.memory)
      case `GET ${ROUTES[11][0].source}`:
      case `PUT ${ROUTES[11][0].source}`: {
        const models = state.models
        if (models.refused) return refuse(res, models.refused.status, models.refused.error, models.refused.message)
        if (req.method === 'PUT') {
          const shaped = body && typeof body === 'object' && Object.keys(body).length === 2 && MODEL_ROLES.includes(body.role) && (body.model === null || typeof body.model === 'string')
          if (!shaped) return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly role and model.')
          if (!MODEL_CHOICES.some((choice) => choice.name === body.model)) return refuse(res, 400, 'unknown_model', 'That model is not one of the choices for this role.')
          if (models.delay) await new Promise((resolve) => setTimeout(resolve, models.delay))
          if (body.model === null) delete models.chosen[body.role]
          else models.chosen[body.role] = body.model
        }
        return json(res, 200, {
          models: MODEL_ROLES.map((role) => ({
            role,
            choices: MODEL_CHOICES,
            chosen: models.chosen[role] ?? null,
            default: models.defaults[role] ?? null,
            last_used: models.used[role] ?? null,
          })),
        })
      }
      case `GET ${ROUTES[13][0].source}`:
        return json(res, 200, state.connections)
      case `GET ${ROUTES[14][0].source}`:
        return json(res, 200, state.mcpServers)
      case `GET ${ROUTES[15][0].source}`:
        return json(res, 200, { usage: state.usage })
      case `POST ${ROUTES[9][0].source}`: {
        if (!body || Object.keys(body).length !== 0) return refuse(res, 400, 'bad_request', 'The body is an empty JSON object, {}.')
        const index = state.unsaved.findIndex((session) => session.id === id)
        if (index < 0) return refuse(res, 404, 'unknown_session', 'No failed memory update has that ID now.')
        state.unsaved.splice(index, 1)
        return json(res, 200, { id })
      }
    }
    return refuse(res, 500, 'failed', 'Something went wrong.')
  }

  async function file(req, res, pathname) {
    if (req.method !== 'GET' && req.method !== 'HEAD') return refuse(res, 405, 'method_not_allowed', 'This route takes GET alone.', { Allow: 'GET' })
    const name = pathname === '/' ? 'index.html' : decodeURIComponent(pathname.slice(1))
    const full = path.resolve(root, name)
    if (!full.startsWith(path.resolve(root) + path.sep)) return refuse(res, 404, 'not_found', 'There is no such file.')
    let data
    try {
      data = await readFile(full)
    } catch {
      return refuse(res, 404, 'not_found', 'There is no such file.')
    }
    const headers = { 'Content-Type': TYPES[path.extname(full)] ?? 'application/octet-stream', 'Content-Length': data.length }
    if (name === 'index.html') {
      headers['Content-Security-Policy'] = fixtures.csp
      headers['Cache-Control'] = 'no-store'
    }
    res.writeHead(200, headers)
    res.end(req.method === 'HEAD' ? undefined : data)
  }

  async function served(req, res, { type, path: where }) {
    const data = await readFile(where)
    res.writeHead(200, { 'Content-Type': type, 'Content-Length': data.length, 'Cache-Control': 'no-store' })
    res.end(req.method === 'HEAD' ? undefined : data)
  }

  const server = http.createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://stub').pathname
    if (req.headers.host !== `127.0.0.1:${port}`) return refuse(res, 421, 'host_refused', 'This server does not answer to that host name.')
    if (['PUT', 'POST', 'DELETE'].includes(req.method) && req.headers.origin !== undefined && req.headers.origin !== origin) {
      return refuse(res, 403, 'origin_refused', 'A request from that origin is refused.')
    }
    let body = null
    if (['PUT', 'POST'].includes(req.method)) {
      const chunks = []
      for await (const chunk of req) chunks.push(chunk)
      if (chunks.length || pathname.startsWith('/api/')) {
        if ((req.headers['content-type'] ?? '').split(';')[0].trim() !== 'application/json') {
          return refuse(res, 415, 'unsupported_media_type', 'The body is sent as application/json.')
        }
        try {
          body = JSON.parse(Buffer.concat(chunks).toString('utf8'))
        } catch {
          return refuse(res, 400, 'not_json', 'The body is not JSON.')
        }
      }
    }
    log.push({ method: req.method, path: pathname, body })
    try {
      const given = fixtures.files?.[pathname]
      if (given && (req.method === 'GET' || req.method === 'HEAD')) await served(req, res, given)
      else if (pathname.startsWith('/api/')) await api(req, res, pathname, body)
      else await file(req, res, pathname)
    } catch (error) {
      if (!res.headersSent) refuse(res, 500, 'failed', 'Something went wrong.')
      throw error
    }
  })

  const stub = {
    state,
    log,
    logReads,
    addEntry,
    resetLog,
    // Keeps entries given oldest first, each with the next ID.
    keepEntries(list) {
      for (const each of list) addEntry(each)
    },
    get url() {
      return origin
    },
    // The next sent message's turn.
    script(turn) {
      turns.push(turn)
    },
    // The agent's first words, the next time they are due.
    firstWords(script) {
      words.push(script)
    },
    // An answer given on another device, as the server takes it.
    answer,
    start: () =>
      new Promise((resolve) => {
        server.listen(0, '127.0.0.1', () => {
          port = server.address().port
          origin = `http://127.0.0.1:${port}`
          resolve(origin)
        })
      }),
    stop: () =>
      new Promise((resolve) => {
        server.closeAllConnections()
        server.close(() => resolve())
      }),
  }
  return stub
}
