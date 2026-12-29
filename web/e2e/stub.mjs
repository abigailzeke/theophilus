// A stub of the API server for the end-to-end test: it serves the built
// App with the contract's headers, and speaks the contract, the stream of a
// reply included. It listens on 127.0.0.1, on a port the system picks.
// What each sent message does is scripted by the test, one turn at a time.
//
// The stream is framed as the real server frames it
// (src/theophilus/adapters/inbound/api_server.py, _Events): HTTP/1.0,
// written on the socket itself, its headers at the first write and not
// before, so that the first byte waits for `recorded`, the event that says
// that the message is, for another event before it, or for a keep-alive
// comment after keepAlive quiet milliseconds; and the connection closed at
// its end. "Always allow" settles every other request waiting that the
// grants it saved cover, by "grant". A refusal of a name taken carries its
// field and Naming's sentence. Switches in state give a 421 on every route
// of the API, a 503 on the routes of the memory, and settings_unreadable on
// the routes of the grants.
//
// A reply is stopped by POST /api/messages/<id>/stop, by the server's rule
// (api_server.py, _stop_message): 202 with true for the message whose turn is
// open, from the moment its request is read until its reply has ended, and 200
// with false for any other, one that has ended and one it never heard of
// alike. The turn's script is told so, by `stopped`, and ends as it says: at
// once, later, or whole all the same. What each stop is answered may be
// scripted by the test too, as a read of the dashboard is.
//
// The log's two routes are the server's: the entries are kept oldest
// first, each with its ID, and read newest first by level, part, before
// and after; one message's are
// read oldest first. A switch gives 503 log_unavailable on both. Every
// reading of them is kept in logReads, with its query, and, of the list,
// how many entries it was given.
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
// What cannot be used: state.memoryDown refuses every route that reaches
// the memory and ends a message with an error event, both
// memory_unavailable, while the conversation, which has a record of its
// own, is given as ever. state.conversationShut, the reason of a record
// that cannot be opened, refuses every route that reads the conversation
// and ends a message, both conversation_unavailable with that reason.
// state.conversationBehind, why the record lacks something that was
// recorded, has the messages' read say so, whatever it then gives.
//
// The account's usage: GET /api/usage answers state.reportsUsage, whether
// the provider reports one, true by default, as with Claude Code, and left
// out of the answer while undefined, as by a server from before it said so;
// and state.usage, which a test sets as the server gives it, {window, used,
// resets_at}; none by default, as before any run; with `read_at`, when a run
// reported it, where the dashboard is to say how old it is, which the route
// itself never gives.
//
// The dashboard: GET /api/dashboard answers every panel, joined from the
// stub's own state (stub-dashboard.mjs). state.queue holds the open items of
// the work queue, each {number, revision, asks, question, suggestion, why,
// file, time, answered}, its file by its path under outputs/;
// state.subagents the subagents of the latest reply that started any, in the
// order they started, each {title, step, state, started_at, ended_at}, its
// step and when it ended null where there is none; state.panelsShown whether
// a panel is shown, and state.panelsSize its size, each by its ID, where that is
// not as it ships, and state.panelsOrder the IDs of the panels in the user's
// order; state.panelFailures a word for why a panel could not be filled, by its
// ID, and state.dashboardFailure one for why none of it can be read, by which
// every read is refused with a 500 until that is null again; state.asking more
// panels that ask, and state.listing more that list files, which no server has, and
// state.services the services that are installed with it, whose panels it has too.
// PUT /api/dashboard/<id> shows, hides or resizes a panel and
// PUT /api/dashboard puts them in an order, each by the server's own rule and
// with its refusals, and none is announced. What each read of it does may be
// scripted by the test, as a read of the files under outputs/ is, or refused by a
// word of the test's; and so may each change of it, whichever it is: held,
// refused by a word, or its connection dropped, with the change kept or not.
//
// What a message quotes: POST /api/messages takes quotes by the server's own
// rule (src/theophilus/quotes.py), and hears them once the message is recorded:
// a question quoted at the revision it has is answered, one of a thing that
// has changed, is gone or is of a panel that asks nothing is passed over, and
// one that was answered by a message which ended with no reply waits again.
// state.quoted is what was read of the last message that quoted anything, each
// {panel, number, revision}. Nothing of it is announced.
//
// A file a test serves itself: fixtures.files maps a path, its query
// aside, to the file's type and where it is on disk, {type, path}, and a
// GET of that path answers it, before any route of the API; under
// /api/files/<id>, a path of null is a file whose bytes are gone. The App's
// own fixtures give none.
//
// A message's files, as the baseline of 0.2.0 has them (its HTTP section):
// - POST /api/files takes a file's bytes as the raw body, its length
//   required, its name percent-encoded as UTF-8 in X-File-Name, and no
//   type of the request's: the type is the bytes' own. It answers 201 with
//   the file object, its direction "sent", and keeps the bytes on disk, in
//   a folder of the stub's own, served at /api/files/<id> as a test's
//   file is. It refuses bad_name 400, too_large 413, unsupported_type 415,
//   and unreadable and too_many_pixels 422, each as the server decides
//   them from the bytes. What each upload does is scripted by the test, one
//   upload at a time, as a turn is: a script may hold it, refuse it or
//   fail it; with none, its bytes decide. Every upload that reached the
//   stub is kept in `uploads`.
// - POST /api/messages takes {id, text}, with files, a list of one to ten
//   distinct IDs, and quotes where it has any, and refuses any other body as
//   malformed.
//   Then, in the order the baseline settles: wrapping_up while a wrap-up
//   holds the turn (state.wrappingUp), or where the turn's script refuses
//   so, and busy, as today; and only then, as the turn records her
//   message, since the memory decides both, message_refused for text of
//   white space alone with no files, and unknown_file for a file that is
//   neither unattached nor attached at the same place to the message of
//   this ID: each a 400 before the stream, or an error event once it has
//   begun. An ID her message holds already, with other words or other
//   files, is id_taken, an error event, as the server's turn refuses it.
//   Recording the message attaches its files, and keeps words of white
//   space alone, sent with files, as empty. later() lets a day pass: every
//   file not yet attached is forgotten, as the server forgets one after 24
//   hours, its bytes no longer served, and it gives how many it forgot.
//   lose() loses the record of a file a message holds, as no server can.
// - Every message of GET /api/messages and of its earlier pages carries
//   `files`, empty when it has none. A reply may be recorded with files,
//   and with no words.
// - A reply's stream carries a `file` event for each file the agent
//   presents as it writes the reply, the file object, its direction
//   "presented", as the server's stream does, when the turn's script
//   presents one where the agent wrote it: its object found from its bytes
//   and its ID of the server's form, as the server's present tool makes
//   one, and the file served as a presented one. The reply is recorded
//   with every file its turn presented, as the server records it; the
//   reply event carries no files.
// - GET /api/files/<id>, GET alone: a test's file or an upload, by its
//   path in the files the stub serves, with the headers fileHeaders()
//   gives, as the server serves a file, and its length; a 304 on a match of
//   a presented file's tag, read as the server reads If-None-Match, with the
//   same headers but its length. A test's file is named by its entry's
//   `name`, or the base name of its path. 404 not_found for an ID not of
//   the form the server gives one, as it stands in the path and never
//   percent-decoded, which is never looked up, or no such file, and 410
//   gone for one whose bytes are gone. What each read of a
//   file does may be scripted by the test, by the file's ID, one read at a
//   time, as an upload is: a script may hold it, fail it with a 500, drop
//   its connection with no answer, or send its headers and its first byte
//   and hold the rest until the test lets it go, saying whether the App cut
//   the body off first; with none, the file is answered.
// - Every answer of the routes of files carries what every answer of the
//   server does besides its own: its name, nosniff, and the end of its
//   connection, since the server speaks HTTP/1.0 (ANSWERED).
// - A request the stub's parser cannot read, a Content-Length that is not
//   a number among them, is refused 400 bad_request, as JSON, as the
//   server refuses a body's length.
//
// The files under outputs/, as GET /api/outputs lists them (api_server.py,
// _outputs; theophilus/outputs.py): state.outputs holds each, which a test
// sets, {path, at, changed}, its path under outputs/, where its bytes lie
// on disk, and when it was last changed, in milliseconds since 1970, and
// `unreadable`, for one listed as a file the server cannot read. The
// route gives them newest first, then by ID, fifty to a page, each by the
// ID the server gives one, the first 16 hexadecimal digits of the SHA-256
// of its path in the Workspace, its type found from its bytes as an
// upload's is, or the kind of refusal of a file that cannot be opened, and
// its cursor, its place in that order; with the cursor of the page's last
// file, ?before= which gives the page after. A file whose bytes are
// gone is left out. What each read of the list does may be scripted by the
// test, one read at a time: a script may hold it, fail it with a 500, or
// drop its connection with no answer. GET /api/outputs/<path>, its path one
// segment percent-encoded, serves a listed file as a presented one, refused
// as an upload is where its bytes are refused; and DELETE deletes it as the
// server does, its bytes removed from disk, so that a card that shares them
// is then gone, and answers {deleted}. Both answer 410 gone for none there,
// 400 not_a_file for a folder, a path some listed file lies under, and 400
// bad_request for a path not of the form. What each deletion does may be
// scripted as a read of the list is.

import http from 'node:http'
import { mkdtemp, readFile, rm, stat, unlink, writeFile } from 'node:fs/promises'
import { createHash, randomBytes } from 'node:crypto'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { serverTime } from './log-entries.mjs'
import { dashboardOf, panelChanged, panelsArranged } from './stub-dashboard.mjs'

// When a file was last changed, given in milliseconds, as the server writes it to
// the second.
export const toSecond = (changed) => new Date(Math.floor(changed / 1000) * 1000).toISOString().replace('.000Z', '+00:00')

const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.webmanifest': 'application/manifest+json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.json': 'application/json',
}

// What every answer of the server carries besides its own
// (api_server.py, _Handler): its name, nosniff, and its connection's end,
// since the server speaks HTTP/1.0 and closes each connection once it has
// answered. The stub's routes of files answer so.
const ANSWERED = { Server: 'Theophilus', 'X-Content-Type-Options': 'nosniff', Connection: 'close' }

// The head of a stream of a reply or of the first words.
const STREAM_HEAD = [
  'HTTP/1.0 200 OK', 'Server: Theophilus', 'Content-Type: text/event-stream; charset=utf-8', 'Cache-Control: no-store', 'X-Accel-Buffering: no', '', '',
].join('\r\n')

// Each route, with the methods it takes, and the headers every answer it
// gives carries, where it has any.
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
  [/^\/api\/files$/, ['POST'], ANSWERED],
  [/^\/api\/files\/([^/]*)$/, ['GET'], ANSWERED],
  [/^\/api\/outputs$/, ['GET'], ANSWERED],
  [/^\/api\/outputs\/([^/]*)$/, ['GET', 'DELETE'], ANSWERED],
  [/^\/api\/dashboard$/, ['GET', 'PUT']],
  [/^\/api\/messages\/([^/]*)\/stop$/, ['POST']],
  [/^\/api\/dashboard\/([^/]*)$/, ['PUT']],
  [/^\/api\/paced-bubbles$/, ['PUT']],
]

// The most a file holds, and a picture; the most pixels on a picture's
// side; and the most files a message carries.
const FILE_MOST = 20 * 1024 * 1024
const PICTURE_MOST = 8 * 1024 * 1024
const SIDE_MOST = 4096
const FILES_MOST = 10
// The most things a message quotes.
const QUOTES_MOST = 10

// Each refusal of a file: its status, and what the server says of it.
const FILE_REFUSED = {
  bad_name: [400, "A file's name is 1 to 255 characters, with no control character, / or \\, percent-encoded as UTF-8."],
  too_large: [413, 'A file holds at most 20 MiB, and a picture at most 8 MiB.'],
  unsupported_type: [415, 'A file is a JPEG, a PNG or a WebP picture, a PDF, or text.'],
  unreadable: [422, 'This picture cannot be read whole as the type it begins as.'],
  too_many_pixels: [422, 'A picture is at most 4,096 pixels wide and 4,096 high.'],
}

// What the server says of each refusal of a message the memory decides.
const MESSAGE_REFUSED = {
  message_refused: "a message's text holds more than white space, or the message has files",
  unknown_file: 'A file this message names is not one the server holds for it: it was never received, has expired, or belongs to another message.',
  id_taken: "Another message holds this message's ID.",
}

// A name as RFC 5987 writes it in filename*=UTF-8'': percent-encoded as
// UTF-8, with ' ( ) * escaped as well, which encodeURIComponent leaves.
export function rfc5987(name) {
  return encodeURIComponent(name).replace(/['()*]/g, (char) => `%${char.charCodeAt(0).toString(16).toUpperCase()}`)
}

// How a file is served, as the server serves it (api_server.py, SERVED_AS):
// by its media type, the type it is served as and its policy. A picture
// goes as itself and every text as text/plain in UTF-8, each under the
// agent photo's sandbox; a PDF as itself, framed by nothing and not
// sandboxed, since a sandbox can stop a browser's viewer; and any other
// type as bytes, sandboxed.
const PHOTO_POLICY = "default-src 'none'; sandbox; frame-ancestors 'none'"
const PDF_POLICY = "frame-ancestors 'none'"
const SERVED_AS = {
  'image/jpeg': ['image/jpeg', PHOTO_POLICY],
  'image/png': ['image/png', PHOTO_POLICY],
  'image/webp': ['image/webp', PHOTO_POLICY],
  'application/pdf': ['application/pdf', PDF_POLICY],
}
const servedAs = (type) => SERVED_AS[type] ?? (type.startsWith('text/') ? ['text/plain; charset=utf-8', PHOTO_POLICY] : ['application/octet-stream', PHOTO_POLICY])

// The headers of a file's answer, a 200's and a 304's alike, as the server
// gives them (_send_file): its type and its policy; the agent photo's
// headers, nosniff, same-origin and no referrer; its name inline, by RFC
// 5987; and how long it is kept, a sent file for a year, and a presented
// one, given its tag, revalidated by it. A 200 carries its length besides.
function fileHeaders(file, tag = null) {
  const [type, policy] = servedAs(file.type)
  return {
    'Content-Type': type,
    'Content-Security-Policy': policy,
    'X-Content-Type-Options': 'nosniff',
    'Cross-Origin-Resource-Policy': 'same-origin',
    'Referrer-Policy': 'no-referrer',
    'Content-Disposition': `inline; filename*=UTF-8''${rfc5987(file.name ?? path.basename(file.path))}`,
    ...(tag === null ? { 'Cache-Control': 'private, max-age=31536000, immutable' } : { 'Cache-Control': 'private, no-cache', ETag: tag }),
  }
}

// Whether an If-None-Match holds a tag, weak or strong, or is "*", as the
// server reads it (_tag_held).
function tagHeld(given, tag) {
  const parts = given.split(',').map((part) => part.trim())
  return parts.includes('*') || parts.some((part) => (part.startsWith('W/') ? part.slice(2) : part) === tag)
}

// A file's ID, of the form the server gives one: 16 hexadecimal digits,
// and a new one, made at random as the server makes one; and the ID of a
// file under outputs/, by its path there, as the server gives it
// (outputs.py, output_id).
export const FILE_ID = /^[0-9a-f]{16}$/
const fileId = () => randomBytes(8).toString('hex')
export const outputId = (where) => createHash('sha256').update(`outputs/${where}`, 'utf8').digest('hex').slice(0, 16)
// Whether a path under outputs/ is one the server lists, serves and deletes
// (ports/files.py, is_output).
const isOutput = (where) => where !== null && !where.includes('\0') && where.split('/').every((part) => part && !part.startsWith('.'))
// Its cursor: when it was changed, in nanoseconds, and its ID (cursor_of).
const cursorOf = ({ path, changed }) => `${BigInt(changed) * 1000000n}.${outputId(path)}`

// A file's name from X-File-Name, or null when it is not one: missing,
// not percent-encoded UTF-8, empty, over 255 characters, or holding a
// control character, / or \.
export function nameOf(header) {
  if (typeof header !== 'string') return null
  let name
  try {
    name = decodeURIComponent(header)
  } catch {
    return null
  }
  const length = [...name].length
  if (length < 1 || length > 255 || /[\p{Cc}/\\]/u.test(name)) return null
  return name
}

// A picture's width and height from its bytes, by its type, or null when
// they cannot be read whole: a PNG from its header to its end, a JPEG from
// its frame to its end, a WebP by its RIFF's length.
function sidesOf(type, data) {
  if (type === 'image/png') {
    if (data.length < 24 || data.toString('latin1', 12, 16) !== 'IHDR' || data.toString('latin1', data.length - 8, data.length - 4) !== 'IEND') return null
    return { width: data.readUInt32BE(16), height: data.readUInt32BE(20) }
  }
  if (type === 'image/jpeg') {
    if (data[data.length - 2] !== 0xff || data[data.length - 1] !== 0xd9) return null
    for (let at = 2; at + 9 < data.length; ) {
      if (data[at] !== 0xff) return null
      const marker = data[at + 1]
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) return { height: data.readUInt16BE(at + 5), width: data.readUInt16BE(at + 7) }
      at += 2 + data.readUInt16BE(at + 2)
    }
    return null
  }
  if (data.readUInt32LE(4) + 8 !== data.length || data.length < 30) return null
  const chunk = data.toString('latin1', 12, 16)
  if (chunk === 'VP8 ') return { width: data.readUInt16LE(26) & 0x3fff, height: data.readUInt16LE(28) & 0x3fff }
  if (chunk === 'VP8L') {
    const bits = data.readUInt32LE(21)
    return { width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 }
  }
  if (chunk === 'VP8X') return { width: data.readUIntLE(24, 3) + 1, height: data.readUIntLE(27, 3) + 1 }
  return null
}

// What the server keeps a file's bytes as: its media type, and a
// picture's sides; or the refusal of them.
export function typeOf(data, name) {
  const picture =
    data.length >= 3 && data[0] === 0xff && data[1] === 0xd8 && data[2] === 0xff
      ? 'image/jpeg'
      : data.length >= 8 && data.toString('latin1', 0, 8) === '\x89PNG\r\n\x1a\n'
        ? 'image/png'
        : data.length >= 12 && data.toString('latin1', 0, 4) === 'RIFF' && data.toString('latin1', 8, 12) === 'WEBP'
          ? 'image/webp'
          : null
  if (picture) {
    if (data.length > PICTURE_MOST) return { refused: 'too_large' }
    const sides = sidesOf(picture, data)
    if (!sides || !sides.width || !sides.height) return { refused: 'unreadable' }
    if (sides.width > SIDE_MOST || sides.height > SIDE_MOST) return { refused: 'too_many_pixels' }
    return { type: picture, ...sides }
  }
  if (data.toString('latin1', 0, 5) === '%PDF-') return { type: 'application/pdf', width: null, height: null }
  try {
    new TextDecoder('utf-8', { fatal: true }).decode(data)
  } catch {
    return { refused: 'unsupported_type' }
  }
  if (data.includes(0)) return { refused: 'unsupported_type' }
  const kind = /\.(md|markdown)$/i.test(name) ? 'text/markdown' : /\.csv$/i.test(name) ? 'text/csv' : 'text/plain'
  return { type: kind, width: null, height: null }
}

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

// A route's ID, percent-decoded, or as it is where it is not
// percent-encoded UTF-8, as the server takes it.
function idOf(segment) {
  try {
    return decodeURIComponent(segment)
  } catch {
    return segment
  }
}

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
    // Whether the App pauses between a reply's messages: off here, unlike a
    // new install, so that no drive waits for a message unless the pause is
    // what it holds and it turns it on. And how long a change of it takes,
    // in milliseconds, and a refusal of it, {status, error, message}, or
    // null.
    paced: { on: false, delay: 0, refused: null },
    // Waiting requests, by ID, in the order they began to wait.
    waiting: new Map(),
    settled: new Map(),
    unsaved: [],
    turn: null,
    newSessionDelay: 0,
    afterNewSession: null,
    // Whether a wrap-up holds the turn, as the Scheduler's does: a message
    // is then refused wrapping_up.
    wrappingUp: false,
    // The real server's KEEP_ALIVE, in milliseconds.
    keepAlive: 15000,
    // The names the memory holds for another, by field.
    taken: {},
    refuseApiHost: false,
    memoryDown: false,
    conversationShut: null,
    conversationBehind: null,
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
    // Whether the provider reports the account's usage, and that usage, or
    // null for none.
    reportsUsage: true,
    usage: null,
    // The files under outputs/, each {path, at, changed}.
    outputs: [],
    // The open items of the work queue; the subagents of the latest reply
    // that started any; the panels that are shown or hidden other than as they
    // ship, those given another size, and the order they were put in; and those
    // that cannot be filled.
    queue: [],
    subagents: [],
    // More panels that ask, each {id, title, items}, its items as the queue's;
    // and what was read of the last message that quoted anything, or null.
    asking: [],
    quoted: null,
    // More panels that list files, each {id, title, files}, each file by its
    // path under outputs/ and when it was changed, {path, changed}, with a note
    // and a detail where it has them.
    listing: [],
    // The services installed with the server, each with the panels it offers.
    services: [],
    panelsShown: {},
    panelsSize: {},
    panelsOrder: [],
    panelFailures: {},
    dashboardFailure: null,
  }
  // The files the stub serves, by path: the test's, and each upload's.
  const served = new Map(Object.entries(fixtures.files ?? {}))
  // Each file uploaded, by its ID: its object, and the message it is
  // attached to, and where, once it is.
  const held = new Map()
  // Every upload that reached the stub, in order: its name, its bytes and
  // how it was answered.
  const uploads = []
  // The scripts of the next uploads, each run once, in order.
  const uploadScripts = []
  // The scripts of the next reads of a file, by its path, each run once,
  // in order; and of the next reads of the files under outputs/.
  const readScripts = new Map()
  const listScripts = []
  const deleteScripts = []
  // The scripts of the next reads of the dashboard, of the next changes of it,
  // and of the next stops.
  const dashboardScripts = []
  const changeScripts = []
  const stopScripts = []
  // The folder the uploads are kept in, made at the first.
  let folder = null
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
  // What the conversation's record, or the memory, is refused with while it
  // cannot be used, or null.
  function unusable(part) {
    if (part === 'CONVERSATION') return state.conversationShut === null ? null : { error: 'conversation_unavailable', message: 'The conversation cannot be opened.', reason: state.conversationShut }
    return state.memoryDown ? { error: 'memory_unavailable', message: 'The memory is unavailable.' } : null
  }

  function listed(request) {
    return { ...request.shown, seconds_left: Math.max(0, Math.floor((request.deadline - Date.now()) / 1000)) }
  }

  // Records a message with its files, objects, attaching each of the
  // stub's own to it in its place, unless it holds its ID already. Returns
  // the message as it holds it.
  function record(sender, text, id, files = []) {
    if (state.session === null) state.session = hex()
    const known = id === null ? undefined : state.messages.find((message) => message.id === id)
    if (known) return known
    const message = { id, sender, text, time: new Date().toISOString(), files }
    state.messages.push(message)
    files.forEach((file, position) => {
      const upload = held.get(file.id)
      if (upload && id !== null) Object.assign(upload, { message: id, position })
    })
    return message
  }

  // A message as the server gives it: with its files, none where it has
  // none, and how it was ended, null where it was not.
  const withFiles = (message) => ({ ...message, files: message.files ?? [], ended: message.ended ?? null })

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
        socket.write(STREAM_HEAD)
      }
      socket.write(chunk)
    }
    // A comment whenever keepAlive milliseconds pass with nothing written,
    // from the start, before the first byte as after.
    const beat = setInterval(() => {
      if (Date.now() - last >= state.keepAlive) write(': keep-alive\n\n')
    }, Math.min(250, state.keepAlive))
    // The files the agent has presented in this turn, in order.
    const presented = []
    let stop = () => {}
    const turn = {
      id: body.id,
      // Resolves once the turn is asked to stop, by stop().
      stopped: new Promise((resolve) => (stop = resolve)),
      stop,
      isOpen: () => !ended,
      text: body.text,
      files: body.files ?? [],
      // Her message, its words of white space alone, sent with files,
      // recorded as empty, which the stream then says by `recorded`; or
      // refused, as the memory refuses it, before the stream as a 400 and
      // after its first byte as an error event, the turn then ended.
      // Returns whether it was recorded.
      record: () => {
        if (ended) return false
        const down = unusable('CONVERSATION') ?? unusable('MEMORY')
        if (down) {
          turn.event('error', down)
          turn.end()
          return false
        }
        const kind = !body.text.trim() && !body.files ? 'message_refused' : (body.files ?? []).some((file, position) => !nameable(file, body.id, position)) ? 'unknown_file' : null
        if (kind) {
          const told = MESSAGE_REFUSED[kind]
          if (started) {
            turn.event('error', { error: kind, message: told })
            turn.end()
          } else turn.refuse(400, kind, told)
          return false
        }
        const words = body.files && !body.text.trim() ? '' : body.text
        const holding = state.messages.find((message) => message.sender === 'user' && message.id === body.id)
        if (holding && (holding.text.trim() !== words.trim() || JSON.stringify((holding.files ?? []).map((file) => file.id)) !== JSON.stringify(body.files ?? []))) {
          turn.event('error', { error: 'id_taken', message: MESSAGE_REFUSED.id_taken })
          turn.end()
          return false
        }
        turn.recorded(record('user', words, body.id, (body.files ?? []).map((id) => held.get(id).object)))
        hear(body)
        return true
      },
      // Says that a message of the turn is recorded: whose, and its time.
      recorded({ sender, time }) {
        turn.event('recorded', { sender, time })
      },
      event(name, data) {
        write(`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`)
      },
      piece(text) {
        turn.event('text', { text })
      },
      // A file the agent presents as the reply is written, where it wrote
      // it: its object found from its bytes, as the server's present tool
      // finds one, its name its base name and its ID of the server's form,
      // served as a presented file, and sent as a `file` event. The reply
      // is recorded with it. Resolves to its object.
      async present(where) {
        const data = await readFile(where)
        const name = path.basename(where)
        const found = typeOf(data, name)
        if (found.refused) throw new Error(`${name} is not presented, as the server refuses it: ${found.refused}`)
        const object = { id: fileId(), name, media_type: found.type, bytes: data.length, width: found.width, height: found.height, direction: 'presented' }
        served.set(`/api/files/${object.id}`, { type: found.type, path: where, direction: 'presented', name })
        presented.push(object)
        turn.event('file', object)
        return object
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
      // The reply, recorded with every file its turn presented, as the
      // server records one, which the reply event does not carry. `cause` is
      // why it was ended before it was whole, where it was: it stays on what
      // was kept, or on the user's message until that has a reply.
      reply(text, tokens = null, window = null, cause = null) {
        if (ended) return
        for (const id of [...state.waiting.keys()]) settle(id, { withdrawn: 'turn_ended' })
        const kept = text.trim() || presented.length ? record('agent', text, null, [...presented]) : null
        const asked = state.messages.find((message) => message.id === body.id)
        if (kept) kept.ended = cause
        if (asked) asked.ended = kept ? null : cause
        if (kept) turn.recorded(kept)
        if (cause === null || tokens !== null) state.context = { tokens, window }
        turn.event('reply', { text, context_tokens: tokens, context_window: window, ended: cause })
        turn.end()
      },
      // The error the reply ends with, said as the server says it.
      error(kind, message = fixtures.told[kind] ?? '') {
        if (ended) return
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

  // The items of each panel that asks, by the panel's ID.
  const asking = () => new Map([['queue', state.queue], ...state.asking.map(({ id, items }) => [id, items])])
  // Whether quotes, a message's member for them, is of its form: one to ten
  // things, no two of one panel and number, each with its revision where its
  // panel's things have one.
  function quotesShaped(quotes) {
    const isNumber = (value) => Number.isInteger(value) && value >= 1
    const isQuote = (quote) =>
      quote !== null && typeof quote === 'object' && !Array.isArray(quote) && Object.keys(quote).every((key) => ['panel', 'number', 'revision'].includes(key)) &&
      typeof quote.panel === 'string' && isNumber(quote.number) && (Object.hasOwn(quote, 'revision') ? isNumber(quote.revision) : !asking().has(quote.panel))
    return Array.isArray(quotes) && quotes.length >= 1 && quotes.length <= QUOTES_MOST && quotes.every(isQuote) && new Set(quotes.map(({ panel, number }) => JSON.stringify([panel, number]))).size === quotes.length
  }
  // Hears what a message quotes, once it is recorded.
  function hear({ id, quotes = [] }) {
    waitAgain()
    if (quotes.length) state.quoted = structuredClone(quotes)
    for (const { panel, number, revision } of quotes) {
      const item = asking().get(panel)?.find((each) => each.number === number)
      if (item && item.revision === revision && !item.answered) Object.assign(item, { answered: true, answeredBy: id })
    }
  }
  // Has each item wait again whose answer's message has no reply.
  function waitAgain() {
    for (const item of [...asking().values()].flat()) {
      const at = item.answeredBy === undefined ? -1 : state.messages.findIndex(({ id }) => id === item.answeredBy)
      if (at >= 0 && state.messages[at + 1]?.sender !== 'agent') Object.assign(item, { answered: false, answeredBy: undefined })
    }
  }

  // Whether a message's body is of its shape: {id, text}, each a string, and
  // with them, where it has any, files, a list of one to ten distinct strings,
  // and quotes.
  function shaped(body) {
    if (!body || typeof body !== 'object' || Array.isArray(body) || typeof body.id !== 'string' || typeof body.text !== 'string') return false
    if (!Object.keys(body).every((key) => ['id', 'text', 'files', 'quotes'].includes(key))) return false
    if (Object.hasOwn(body, 'quotes') && !quotesShaped(body.quotes)) return false
    if (!Object.hasOwn(body, 'files')) return true
    const { files } = body
    return Array.isArray(files) && files.length >= 1 && files.length <= FILES_MOST && files.every((id) => typeof id === 'string') && new Set(files).size === files.length
  }

  // Whether a file can be named by the message of `id` at `position`:
  // unattached, or attached there to that message already, as a resend.
  function nameable(file, id, position) {
    const upload = held.get(file)
    return upload !== undefined && (upload.message === null || (upload.message === id && upload.position === position))
  }

  async function sendMessage(req, res, body) {
    if (!shaped(body)) {
      return refuse(res, 400, 'bad_request', `The body is a JSON object with exactly id and text, each a string, and files if it has any, a list of 1 to ${FILES_MOST} distinct file IDs, and quotes if it has any.`)
    }
    if (state.wrappingUp) return refuse(res, 409, 'wrapping_up', fixtures.told.wrapping_up)
    if (state.turn || state.writing) return refuse(res, 409, 'busy', fixtures.told.busy)
    const script = turns.shift() ?? defaultTurn
    const turn = turnFor(req, res, body)
    state.turn = turn
    try {
      await script(turn, stub)
    } finally {
      if (state.turn === turn) state.turn = null
      waitAgain()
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
    socket.write(STREAM_HEAD)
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

  // An upload: its body read by its length, then its script, the test's
  // or the bytes' own, which answers it.
  async function uploadFile(req, res) {
    const length = req.headers['content-length']
    if (length === undefined || req.headers['transfer-encoding'] !== undefined) return refuse(res, 411, 'length_required', 'The file is sent with its length.')
    if (!/^[0-9]+$/.test(length)) return refuse(res, 400, 'bad_request', "The body's length is not a number.")
    if (Number(length) > FILE_MOST) return refuse(res, ...refused('too_large'))
    const name = nameOf(req.headers['x-file-name'])
    const chunks = []
    for await (const chunk of req) chunks.push(chunk)
    const data = Buffer.concat(chunks)
    const upload = { name, bytes: data.length, answered: null }
    uploads.push(upload)
    const script = uploadScripts.shift() ?? ((given) => given.answer())
    const given = {
      name,
      data,
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      // Answers as the server would, from the bytes.
      answer: async () => {
        if (name === null) return given.refuse('bad_name')
        const found = typeOf(data, name)
        return found.refused ? given.refuse(found.refused) : given.accept(found)
      },
      accept: async ({ type, width, height }) => {
        const object = { id: fileId(), name, media_type: type, bytes: data.length, width, height, direction: 'sent' }
        folder ??= mkdtemp(path.join(tmpdir(), 'theophilus-stub-files-'))
        const where = path.join(await folder, object.id)
        await writeFile(where, data)
        served.set(`/api/files/${object.id}`, { type, path: where, direction: 'sent', name })
        held.set(object.id, { object, message: null, position: null })
        upload.answered = object.id
        json(res, 201, object)
      },
      refuse: (kind) => {
        upload.answered = kind
        refuse(res, ...refused(kind))
      },
      fail: () => {
        upload.answered = 'failed'
        refuse(res, 500, 'failed', 'Something went wrong.')
      },
    }
    await script(given, stub)
  }
  const refused = (kind) => [FILE_REFUSED[kind][0], kind, FILE_REFUSED[kind][1]]

  // GET /api/files/<id>: a file's bytes, with the route's headers, or what
  // the read's script does. Its ID is tested as it stands in the path.
  async function fileBytes(req, res, pathname, id) {
    if (!FILE_ID.test(id)) return refuse(res, 404, 'not_found', 'No file has that ID.')
    const script = readScripts.get(pathname)?.shift()
    if (!script) return fileAnswer(req, res, pathname)
    await script({
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      answer: () => fileAnswer(req, res, pathname),
      fail: () => refuse(res, 500, 'failed', 'Something went wrong.'),
      drop: () => req.socket.destroy(),
      // The headers and the first byte, the rest held until release(); cut
      // resolves to whether the App closed the answer before its end.
      hold: () => {
        let release = () => {}
        const until = new Promise((resolve) => (release = resolve))
        let said = () => {}
        const cut = new Promise((resolve) => (said = resolve))
        const answered = fileAnswer(req, res, pathname, { until, cut: said })
        return { release, cut, answered }
      },
    }, stub)
  }
  // Ends an answer of `data`, or, `held`, sends its first byte, waits until
  // it is let go, and says whether the App closed it first.
  async function ending(res, data, held) {
    if (!held) return res.end(data)
    res.on('close', () => held.cut(!res.writableFinished))
    res.write(data.subarray(0, 1))
    await held.until
    if (!res.destroyed) res.end(data.subarray(1))
  }
  async function fileAnswer(req, res, pathname, held = null) {
    const file = served.get(pathname)
    if (!file) return refuse(res, 404, 'not_found', 'No file has that ID.')
    return fileSent(req, res, file, held)
  }
  // The answer of a file's bytes, with the headers of its direction.
  async function fileSent(req, res, file, held = null) {
    let data
    let at
    try {
      data = await readFile(file.path)
      at = (await stat(file.path, { bigint: true })).mtimeNs
    } catch {
      return refuse(res, 410, 'gone', 'This file is no longer kept.')
    }
    const tag = (file.direction ?? 'sent') === 'sent' ? null : `"${data.length}-${at}"`
    const headers = fileHeaders(file, tag)
    const asked = req.headers['if-none-match']
    if (tag !== null && asked !== undefined && tagHeld(asked, tag)) {
      res.writeHead(304, headers)
      return res.end()
    }
    res.writeHead(200, { ...headers, 'Content-Length': data.length })
    return ending(res, data, held)
  }

  // A file under outputs/, as the server lists one: its object, with its
  // folder, when it changed and its refusal, and the file the stub serves;
  // or null where its bytes are gone.
  async function shownOutput({ path: where, at, changed, unreadable }) {
    const name = where.split('/').pop()
    const id = outputId(where)
    let data
    try {
      data = await readFile(at)
    } catch {
      return null
    }
    const named = [...name].length <= 255 && !/[\p{Cc}/\\]/u.test(name)
    const found = !named ? { refused: 'bad_name' } : data.length > FILE_MOST ? { refused: 'too_large' } : unreadable ? { refused: 'not_read' } : typeOf(data, name)
    const shown = {
      id,
      name,
      media_type: found.type ?? null,
      bytes: data.length,
      width: found.width ?? null,
      height: found.height ?? null,
      direction: 'presented',
      folder: where.split('/').slice(0, -1).join('/'),
      changed: toSecond(changed),
      cursor: cursorOf({ path: where, changed }),
      refused: found.refused ?? null,
    }
    return { shown, refused: found.refused ?? null, exactly: shown.changed.replace('+', `.${String((changed % 1000) * 1000000).padStart(9, '0')}+`), file: found.refused ? null : { type: found.type, path: at, direction: 'presented', name } }
  }
  // GET /api/outputs, a page at a time, or what the read's script does.
  async function outputsAnswer(res, search) {
    const cursors = new URLSearchParams(search).getAll('before')
    const told = 'This page of files is not one the server gave.'
    const cursor = cursors.length === 1 ? /^(-?[0-9]{1,20})\.([0-9a-f]{16})$/.exec(cursors[0]) : null
    if (cursors.length > 1 || (cursors.length === 1 && !cursor)) return refuse(res, 400, 'bad_request', told)
    const order = (each) => [-BigInt(each.changed) * 1000000n, outputId(each.path)]
    const after = (each) => {
      if (!cursor) return true
      const [time, id] = order(each)
      const [since, from] = [-BigInt(cursor[1]), cursor[2]]
      return time > since || (time === since && id > from)
    }
    const listed = state.outputs.filter((each) => isOutput(each.path) && after(each)).sort((a, b) => {
      const [x, y] = [order(a), order(b)]
      return x[0] < y[0] ? -1 : x[0] > y[0] ? 1 : x[1] < y[1] ? -1 : x[1] > y[1] ? 1 : 0
    })
    const page = listed.slice(0, 50)
    const files = (await Promise.all(page.map(shownOutput))).filter(Boolean).map((each) => each.shown)
    return json(res, 200, { files, before: listed.length > 50 ? cursorOf(page.at(-1)) : null })
  }
  async function outputsRead(req, res) {
    const search = new URL(req.url, 'http://stub').search
    const script = listScripts.shift()
    if (!script) return outputsAnswer(res, search)
    await script({
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      answer: () => outputsAnswer(res, search),
      fail: () => refuse(res, 500, 'failed', 'Something went wrong.'),
      drop: () => req.socket.destroy(),
    }, stub)
  }

  // The place in state.outputs of the file a route's segment names, or -1,
  // the request refused, where it names none.
  function outputAt(res, raw) {
    let where = null
    try {
      where = decodeURIComponent(raw)
    } catch {
      where = null
    }
    if (!isOutput(where)) {
      refuse(res, 400, 'bad_request', 'This is not the path of a file under outputs/: one segment, percent-encoded as UTF-8, its parts joined by /, none of them empty or beginning with a dot.')
      return -1
    }
    const at = state.outputs.findIndex((each) => each.path === where)
    if (at >= 0) return at
    if (state.outputs.some((each) => each.path.startsWith(`${where}/`))) refuse(res, 400, 'not_a_file', 'Only a file under outputs/ is served or deleted, never a folder or a link.')
    else outputGone(res)
    return at
  }
  const outputGone = (res) => refuse(res, 410, 'gone', 'This file is no longer there.')
  // GET /api/outputs/<path>: a listed file's bytes, as a presented one's.
  async function outputBytes(req, res, raw) {
    const at = outputAt(res, raw)
    if (at < 0) return
    const output = await shownOutput(state.outputs[at])
    if (!output) return outputGone(res)
    if (output.refused === 'not_read') return refuse(res, 500, 'not_read', 'The server cannot read this file.')
    if (output.refused) return refuse(res, ...refused(output.refused))
    return fileSent(req, res, output.file)
  }
  // DELETE /api/outputs/<path>, or what the deletion's script does.
  async function outputDeleted(res, raw) {
    const at = outputAt(res, raw)
    if (at < 0) return
    const [output] = state.outputs.splice(at, 1)
    await unlink(output.at).catch(() => {})
    return json(res, 200, { deleted: output.path })
  }
  async function outputDelete(req, res, raw) {
    const script = deleteScripts.shift()
    if (!script) return outputDeleted(res, raw)
    await script({
      wait: (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds)),
      answer: () => outputDeleted(res, raw),
      fail: () => refuse(res, 500, 'not_removed', 'The file could not be removed.'),
      drop: () => req.socket.destroy(),
    }, stub)
  }

  // The dashboard, as a read and a change of it are answered.
  async function dashboardAnswer(res) {
    const found = async (where) => {
      const output = state.outputs.find((each) => each.path === where)
      return output ? shownOutput(output) : null
    }
    return json(res, 200, await dashboardOf(state, found))
  }
  // GET /api/dashboard, or what the read's script does.
  async function dashboardRead(req, res) {
    const answer = () => (state.dashboardFailure === null ? dashboardAnswer(res) : refuse(res, 500, state.dashboardFailure, 'Refused by the test.'))
    const script = dashboardScripts.shift()
    if (!script) return answer()
    await script({
      answer,
      refuse: (status, kind) => refuse(res, status, kind, 'Refused by the test.'),
      drop: () => req.socket.destroy(),
    }, stub)
  }

  // PUT /api/dashboard/<id> or PUT /api/dashboard, or what the change's script
  // does: keep() keeps the change, and says nothing of it.
  async function dashboardChanged(req, res, keep) {
    const answer = () => {
      const refusal = keep()
      return refusal ? refuse(res, ...refusal) : dashboardAnswer(res)
    }
    const script = changeScripts.shift()
    if (!script) return answer()
    await script({
      answer,
      keep,
      refuse: (status, kind) => refuse(res, status, kind, 'Refused by the test.'),
      drop: () => req.socket.destroy(),
    }, stub)
  }

  // POST /api/messages/<id>/stop, or what the stop's script does.
  async function stopMessage(req, res, id, body) {
    const answer = () => {
      if (!body || typeof body !== 'object' || Array.isArray(body) || Object.keys(body).length !== 0) return refuse(res, 400, 'bad_request', 'The body is an empty JSON object, {}.')
      const stopping = state.turn?.id === id && state.turn.isOpen()
      if (stopping) state.turn.stop()
      return json(res, stopping ? 202 : 200, { id, stopping })
    }
    const script = stopScripts.shift()
    if (!script) return answer()
    await script({
      answer,
      refuse: (status, kind) => refuse(res, status, kind, 'Refused by the test.'),
      drop: () => req.socket.destroy(),
    }, stub)
  }

  // The page of earlier messages from the one at from, newest first, with
  // where each of its sessions stands.
  function earlierPage(from) {
    const messages = state.earlier.slice(from, from + 30).map(withFiles)
    const sessions = {}
    for (const message of messages) sessions[message.session] = { consolidation: null, wrapped_up_at: null, wrapped_up_by: null, ...state.earlierSessions[message.session] }
    return { messages, sessions, before: from + 30 < state.earlier.length ? `p${from + 30}` : null }
  }

  async function defaultTurn(turn) {
    turn.record()
    turn.piece('Noted. ')
    turn.reply('Noted. That is all.', 1000, 1000000)
  }

  // The routes that read the conversation, those that reach the memory, and
  // those that read the settings. How the memory's update stands is told of
  // the conversation first, and then by the memory.
  const CONVERSATION = new Set(['GET /api/messages', 'GET /api/memory'])
  const MEMORY = new Set(['GET /api/memory', 'POST /api/new-session', 'GET /api/unsaved-sessions', 'POST /api/unsaved-sessions/<id>/retry'])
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
    const reading = { path: pathname, given: 0, query: { level: query.get('level'), components: query.getAll('component'), before: query.get('before'), after: query.get('after'), limit: query.get('limit') } }
    logReads.push(reading)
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
    reading.given = page.length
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
    const down = (CONVERSATION.has(named) ? unusable('CONVERSATION') : null) ?? (MEMORY.has(named) ? unusable('MEMORY') : null)
    if (down) return json(res, 503, down)
    if (state.settingsUnreadable && SETTINGS.has(named)) return refuse(res, 500, 'settings_unreadable', 'The settings file cannot be read.')
    const route = ROUTES.find(([pattern]) => pattern.test(pathname))
    if (!route) return refuse(res, 404, 'not_found', 'There is no such route.')
    const [pattern, methods, answered = {}] = route
    for (const [name, value] of Object.entries(answered)) res.setHeader(name, value)
    if (!methods.includes(req.method)) {
      return refuse(res, 405, 'method_not_allowed', `This route takes ${methods.join(' and ')} alone.`, { Allow: methods.join(', ') })
    }
    const raw = pathname.match(pattern)[1] ?? ''
    const id = idOf(raw)
    const key = `${req.method} ${pattern.source}`
    switch (key) {
      case `GET ${ROUTES[0][0].source}`:
        return json(res, 200, { photo: null, paced_bubbles: state.paced.on, ...state.names })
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
        return json(res, 200, { photo: null, paced_bubbles: state.paced.on, ...state.names })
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
          messages: [...state.messages].reverse().map(withFiles),
          context_tokens: state.context.tokens,
          context_window: state.context.window,
          earlier: earlierPage(0),
          first_words: state.writing !== null,
          behind: state.conversationBehind,
          answering: state.turn?.id ?? null,
        })
      }
      case `GET ${ROUTES[10][0].source}`:
        return watchFirstWords(req, res)
      case `POST ${ROUTES[1][0].source}`:
        return sendMessage(req, res, body)
      case `POST ${ROUTES[21][0].source}`:
        return stopMessage(req, res, id, body)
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
      case `PUT ${ROUTES.at(-1)[0].source}`: {
        const { delay, refused } = state.paced
        if (delay) await new Promise((resolve) => setTimeout(resolve, delay))
        if (refused) return refuse(res, refused.status, refused.error, refused.message)
        if (!body || typeof body.on !== 'boolean' || Object.keys(body).length !== 1) {
          return refuse(res, 400, 'bad_request', 'The body is a JSON object with exactly on, which is true or false.')
        }
        state.paced.on = body.on
        return json(res, 200, { paced_bubbles: state.paced.on })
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
        return json(res, 200, { reports_usage: state.reportsUsage, usage: state.usage && { ...state.usage, read_at: undefined } })
      case `POST ${ROUTES[16][0].source}`:
        return uploadFile(req, res)
      case `GET ${ROUTES[17][0].source}`:
        return fileBytes(req, res, pathname, raw)
      case `GET ${ROUTES[18][0].source}`:
        return outputsRead(req, res)
      case `GET ${ROUTES[19][0].source}`:
        return outputBytes(req, res, raw)
      case `DELETE ${ROUTES[19][0].source}`:
        return outputDelete(req, res, raw)
      case `GET ${ROUTES[20][0].source}`:
        return dashboardRead(req, res)
      case `PUT ${ROUTES[20][0].source}`:
        return dashboardChanged(req, res, () => panelsArranged(state, body))
      case `PUT ${ROUTES[22][0].source}`:
        return dashboardChanged(req, res, () => panelChanged(state, id, body))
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

  async function serve(req, res, { type, path: where }) {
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
    // An upload's body is the file's bytes, read by its own route.
    const upload = req.method === 'POST' && pathname === '/api/files'
    if (['PUT', 'POST'].includes(req.method) && !upload) {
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
      const given = served.get(pathname)
      if (given && (req.method === 'GET' || req.method === 'HEAD') && !pathname.startsWith('/api/files/')) await serve(req, res, given)
      else if (pathname.startsWith('/api/')) await api(req, res, pathname, body)
      else await file(req, res, pathname)
    } catch (error) {
      if (!res.headersSent) refuse(res, 500, 'failed', 'Something went wrong.')
      throw error
    }
  })
  // A request the parser cannot read, a length that is not a number among
  // them, which Node refuses before any handler: 400 bad_request, as the
  // server's refusals are written, a length in the server's words.
  server.on('clientError', (error, socket) => {
    if (!socket.writable) return socket.destroy()
    const message = error.code === 'HPE_INVALID_CONTENT_LENGTH' ? "The body's length is not a number." : 'The request cannot be read.'
    const data = JSON.stringify({ error: 'bad_request', message })
    const headers = { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data), 'Cache-Control': 'no-store', ...ANSWERED }
    socket.end(`HTTP/1.1 400 Bad Request\r\n${Object.entries(headers).map(([name, value]) => `${name}: ${value}\r\n`).join('')}\r\n${data}`)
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
    // Every upload that reached the stub, and the next upload's script.
    uploads,
    upload(script) {
      uploadScripts.push(script)
    },
    // The next read of the files under outputs/'s script, and the next
    // deletion's.
    readOutputs(script) {
      listScripts.push(script)
    },
    deleteOutput(script) {
      deleteScripts.push(script)
    },
    // The next read of the dashboard's script.
    readDashboard(script) {
      dashboardScripts.push(script)
    },
    // The next change of the dashboard's script.
    changeDashboard(script) {
      changeScripts.push(script)
    },
    // The next stop's script.
    stopping(script) {
      stopScripts.push(script)
    },
    // The next read of the file of this ID's script.
    read(id, script) {
      const at = `/api/files/${id}`
      if (!readScripts.has(at)) readScripts.set(at, [])
      readScripts.get(at).push(script)
    },
    // A day passes: every file not yet attached is forgotten, as the server
    // forgets one after 24 hours, so that a message naming it is refused
    // and its bytes are not served; gives how many it forgot.
    later() {
      let forgot = 0
      for (const [id, upload] of held) {
        if (upload.message !== null) continue
        held.delete(id)
        served.delete(`/api/files/${id}`)
        forgot += 1
      }
      return forgot
    },
    // Loses the record of a file a message holds, as no server loses one, so
    // that a read of it is 404.
    lose(id) {
      served.delete(`/api/files/${id}`)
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
      }).then(async () => (folder ? rm(await folder, { recursive: true, force: true }) : undefined)),
  }
  return stub
}
