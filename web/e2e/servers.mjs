// The two servers a drive of files runs its journeys against, each begun
// for one journey with a conversation of the journey's, and ended with it:
//
// - the stub (stub.mjs), the App's drive server, whose answers a journey
//   may script besides: an upload or a read held, refused or failed, a turn
//   of its own, and a file no record holds;
// - the real server (real_server.py), the API server of src/ over the
//   fake memory, with its Files port over a Workspace of its own and Claude
//   Code's stand-in, started as real.mjs starts it, by startReal(); and, for a
//   journey that asks for a service, that service beside it, a made-up module of
//   the server's own tests in a process of its own (module_support.py).
//
// A server is begun with { messages, earlier, files, takingIn, outputs,
// paced, updates, service }: the open session's messages, oldest first, and the
// earlier sessions' messages, newest first, each session wrapped up by the user and
// its update done, but, `takingIn`, the newest, wrapped up by the schedule
// and its update still running, as while the memory takes it in; each
// message as GET /api/messages gives one, its files as it gives them; and
// `files`, by each file's ID, the path its bytes lie at, or null for a file
// whose bytes are gone. A file's type, name and direction are its object's
// alone, and begin() refuses, before either server starts, a file of a
// message with no path given and a path given for a file no message holds;
// and `outputs`, the files under outputs/ in the Workspace, each {path, at,
// changed}, its path there, where its bytes lie, and when it was last
// changed, in milliseconds since 1970, and `unreadable` for one the server
// cannot read, which GET /api/outputs lists; and `paced`, the pause between
// a reply's messages turned on, as in Settings, which each server begins
// with off; and `updates`, how the memory's updates stand after those sessions
// told by the stub too, which else tells of none; and `service`, the one service
// that is installed with the server, of which there else is none, {id, title,
// panels, missed}: each panel as the service offers it, {id, title, icon, size,
// shown, rows, empty, days, fails}, its own words for what it is, with `{agent}`
// in `empty` where the agent's name is to stand; what it holds, its blocks by the
// day; and null, or why it cannot give that, {failure, reason, why} as the
// dashboard then says it; and `missed`, why the server has never reached it, or
// null. The names are NAMES, confirmed. Begun, with such a service's panels on
// the dashboard, each gives, alike:
// - url, the App's address;
// - later(), a day passing, after which every file no message has named is
//   forgotten, as the server forgets one after 24 hours, resolving to
//   { forgot }, how many it forgot;
// - held(), the turn held by a message being answered, and wrapping(), the
//   turn held by a wrap-up, each until the release it resolves to is
//   called; held() leaves each server's own words in the conversation,
//   "Hold the turn." and "Noted." on the stub, "Run the tests, please." and
//   its stand-in's answer on the real server;
// - unreachable(), Claude Code unreachable for the next message, so that
//   its reply fails, the message recorded, as Claude Code's failure fails
//   it;
// - presenting({ words, files, held, thinking }), the next message's reply
//   saying `words`, then presenting each of `files`, given by where its
//   bytes lie, in turn, as the agent presents a file it wrote under
//   outputs/, each sent in the reply's stream as a `file` event and
//   recorded with the reply; `held`, the reply then waits to be let land;
//   and `thinking`, it says nothing at all until it is let speak. It
//   resolves to presented(), the file objects of the files presented, once
//   every one is, as the reply's stream carries them, speak(), the reply
//   let speak, and land(), the reply let land. A stop ends it wherever it is
//   held, with what it has said and presented by then;
// - firstWordsHeld(), the agent's first words, begun once the App reads a
//   conversation of no message, saying nothing until the release it resolves
//   to is called. A message sent meanwhile waits for them on the real server,
//   and is refused as busy by the stub;
// - uploads(made), how many uploads of a file the server received, every
//   POST /api/files, refused or not, once it has counted the `made` that the
//   page was heard to make (exchanges().posted()), and reads(id), how many
//   times it read the bytes of the file of that ID, each as the server
//   itself can say it;
// - read(), the conversation, as GET /api/messages gives it;
// - outputsWritten(outputs), each file given written under outputs/, over
//   the one at its path where one is, as the agent writes it again;
// - outputGone(path), the file at that path under outputs/ removed, as the
//   agent or the user may remove one;
// - ran({ usage, servers }), what a run of the agent tells the server: the
//   account's usage, {window, used, resets_at, read_at}, the last when it was
//   read, or null; and the servers it named, each {name, status, source,
//   from, tools}, which the dashboard shows the tools of;
// - memoryLost(lost), the memory unavailable, or back;
// - queue({ asked, rewritten, answered, settled }), items of the work queue
//   that the agent asks, each {kind, question, recommendation, why, file}, its
//   file by its path under outputs/; those it puts in place of what an open one
//   asks, each such an item with that one's `number`; and those the user has
//   answered and the agent has settled, by their numbers; it resolves to the
//   numbers of the open ones;
// - subagents(given), the subagents of the latest reply that started any, the
//   whole list at each change, as the provider hands it over, in the order they
//   started, each {title, step, state, started_at, ended_at}, its step null
//   before it has told one, its state "working", "done", "failed" or "stopped",
//   and when it ended null while it works;
// - quoted(), what the server read of the quotes of the last message that had
//   any, each {panel, number, revision}, or null before one has;
// - connected(name) and disconnected(name), a server of that name put in the
//   user's own list, as another device's Settings puts it there, or taken out;
// - shows(id, shown), a panel shown or hidden, resizes(id, size), one given
//   another size, and arranges(order), the panels put in an order, by their
//   IDs, each as another device's dashboard does it;
// - offers(panels), the panels of the service as it has them from now on, each said
//   to have changed. What each holds is on the dashboard from then on; but the server
//   lists the panels as it begins to follow the service, so that another title or
//   another size, and one that is new or is gone, are there only once the service has
//   been stopped and has begun again, by serviceMissed(): until then one that is new
//   is nowhere, and one that is gone says that it failed. panelFails(id, fails), why
//   it cannot give one of them, or null, which it tells nobody of, as of a store that
//   is lost and found; and serviceMissed(reason), why the server is to miss the
//   service, or null: it is stopped, `no_answer`, its key is gone, `key_missing`, or
//   refused, `key_refused`, or it is started again as one that the server cannot
//   read, `not_understood`;
// - clock(moment), the day of the service's panels asked for by that moment, in
//   UTC, as noon.mjs puts the drive's own clock, which the stub goes by;
// - asking(), a message sent by another device that asks for a command to
//   be run, its permission request waiting; it resolves, once the request
//   is answered in the App, by the function it resolves to;
// - end().
// The stub's own handle, `stub`, is the stub's alone: a journey that
// scripts it runs on the stub alone, and says why (`stubAlone`). restart(), the
// server stopped and begun again at its address, knowing no more of the service
// than it kept, is the real server's alone, as is the stream of notices, by which an
// App hears of a change: a journey that needs either runs there alone, and says why
// (`realAlone`).
//
// Nothing that can stall waits without a deadline: each throws an error
// named for what did not come in time (AnswerStalled, AnswerBroken,
// TurnNotHeld, UploadsUncounted, FilesNotPresented, PanelsNotListed,
// CommandStalled, ServerNotStopped).
//
// runJourneys() runs a drive's journeys against each server that can make
// them happen; exchanges() hears, from the browser's side, what the App
// asked of the server and was answered, whichever server answered it; and
// exchanged() makes one exchange with a server on a socket of its own.

import { spawn } from 'node:child_process'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import net from 'node:net'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import { python } from './python.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const APP = path.join(ROOT, 'src', 'theophilus', 'app_files')
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// The names a server's conversation is begun with, confirmed.
export const NAMES = { agent: 'Rowan', user: 'Ines' }

// The agent's first words, as the real server's stand-in says them.
export const FIRST_WORDS = 'Good evening. I keep what you tell me, so each day we begin where we left off.'

// Where a journey is: its server, and the size and the theme of its mode.
export const whereOf = (server, mode) => `${server.name}, ${mode.size}, ${mode.theme}`

// A file object, as the server gives one.
export const fileObject = (id, name, type, bytes, sides = null, direction = 'presented') => ({ id, name, media_type: type, bytes, width: sides?.[0] ?? null, height: sides?.[1] ?? null, direction })

// An error named for what did not come in time, or came broken: each kind
// is a class of its own, and its name is its class's.
class Late extends Error {
  constructor(message) {
    super(message)
    this.name = new.target.name
  }
}
// An answer that did not come, or did not end, in time.
export class AnswerStalled extends Late {}
// A connection broken before its answer was whole.
export class AnswerBroken extends Late {}
// A turn that was not held in time.
export class TurnNotHeld extends Late {}
// Uploads the page made that the server had not counted in time.
export class UploadsUncounted extends Late {}
// Files a reply was to present that were not presented in time.
export class FilesNotPresented extends Late {}
// Panels of a service that the real server had not listed in time.
export class PanelsNotListed extends Late {}
// A command of the real server's or of its service's that was not answered in
// time, or the start of either.
export class CommandStalled extends Late {}
// One of the two that did not stop in time, and was killed.
export class ServerNotStopped extends Late {}

// How long a deadline waits, in milliseconds: an answer's silence and its
// whole, a turn's holding, a command's answer, and a server's stopping.
const SILENCE = 5000
const WHOLE = 20000
const HOLDING = 15000
const COMMAND = 30000
const STOPPING = 5000

// What `promise` resolves to, or `late`, thrown once `ms` milliseconds pass.
async function within(promise, ms, late) {
  let timer
  try {
    return await Promise.race([promise, new Promise((_, reject) => (timer = setTimeout(() => reject(late()), ms)))])
  } finally {
    clearTimeout(timer)
  }
}

// Polls `found` until it gives something, or throws a Kind, TurnNotHeld
// unless given, after HOLDING milliseconds, saying `what`.
async function awaited(found, what, Kind = TurnNotHeld) {
  for (const started = Date.now(); Date.now() - started < HOLDING; await sleep(25)) {
    const given = await found()
    if (given) return given
  }
  throw new Kind(`${what} within ${HOLDING} ms`)
}

// The file objects `found()` gives once they are as many as the files
// `given`, the files presented, within HOLDING milliseconds; fewer throw
// FilesNotPresented, saying of `whom`.
const presentedOf = (found, given, whom) =>
  awaited(async () => {
    const files = await found()
    return files?.length === given.length ? files : null
  }, `${whom} presented not every one of ${given.length} files`, FilesNotPresented)

// How many uploads a server counted, `count()`, once it has counted at
// least the `made` the page made, within HOLDING milliseconds; a shortfall
// throws UploadsUncounted.
async function counted(count, made) {
  for (const started = Date.now(); ; await sleep(25)) {
    const given = await count()
    if (given >= made) return given
    if (Date.now() - started >= HOLDING) throw new UploadsUncounted(`the server counted ${given} uploads of the ${made} the page made, within ${HOLDING} ms`)
  }
}

const asJson = (method) => (url, route, body) => fetch(`${url}${route}`, { method, headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body) })
const posted = asJson('POST')
// The same, of what is to be done and not refused.
const done = (method) => async (...given) => {
  const answer = await asJson(method)(...given)
  if (!answer.ok) throw new Error(`${method} ${given[1]}: ${answer.status} ${await answer.text()}`)
}
const read = (url) => async () => (await fetch(`${url}/api/messages`)).json()

// The files of a conversation, as begin() takes them, held to its rule:
// every file of every message has its path, null where its bytes are gone,
// and every path given is of a file a message holds. Gives each file by its
// ID with where its bytes lie.
function filesOf({ messages, earlier, files }) {
  const held = new Map([...messages, ...earlier].flatMap((message) => message.files ?? []).map((file) => [file.id, file]))
  const unknown = Object.keys(files).filter((id) => !held.has(id))
  if (unknown.length) throw new Error(`a path is given for a file no message holds: ${unknown.join(', ')}`)
  const pathless = [...held.keys()].filter((id) => !Object.hasOwn(files, id) || (files[id] !== null && typeof files[id] !== 'string'))
  if (pathless.length) throw new Error(`a message holds a file with no path given, or null for one whose bytes are gone: ${pathless.join(', ')}`)
  return [...held.values()].map((file) => ({ file, at: files[file.id] }))
}

// Starts a program of Python's that takes commands, each a line of JSON on its
// standard input, and is `name` in what is said of it: in a folder of its own,
// which is its first argument, before those `given`; with PYTHON, and PYTHONPATH
// set here to the repository's src and tests/theophilus. It gives what the
// program says once it has started, what it has written to its standard error, each
// line, command(), which sends it one of its commands and resolves to its answer
// within COMMAND milliseconds, and stop(), which closes its standard input and
// waits STOPPING milliseconds for it to end; where it has not, kills it by its PID
// and throws ServerNotStopped; and either way removes its folder.
async function startProgram(name, file, ...given) {
  const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-real-'))
  const server = spawn(python(), [file, folder, ...given], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter) },
  })
  const log = []
  readline.createInterface({ input: server.stderr }).on('line', (line) => log.push(line))
  const ended = new Promise((resolve) => server.once('exit', resolve))
  const lines = readline.createInterface({ input: server.stdout })[Symbol.asyncIterator]()
  const next = async (what) => {
    const line = await within(Promise.race([lines.next(), ended.then((code) => ({ done: true, code }))]), COMMAND, () => new CommandStalled(`${name} did not answer ${what} within ${COMMAND} ms`))
    if (line.done) throw new Error(`${name} ended with ${line.code}: ${log.join('\n')}`)
    return JSON.parse(line.value)
  }
  const stop = async () => {
    server.stdin.end()
    try {
      await within(ended, STOPPING, () => new ServerNotStopped(`${name}, PID ${server.pid}, did not stop within ${STOPPING} ms, and was killed`))
    } catch (error) {
      try {
        process.kill(server.pid, 'SIGKILL')
      } catch {
        // It ended as it was killed.
      }
      await ended
      throw error
    } finally {
      await rm(folder, { recursive: true, force: true })
    }
  }
  let started
  try {
    started = await next('its start')
  } catch (error) {
    await stop().catch(() => {})
    throw error
  }
  let commands = Promise.resolve()
  return {
    started,
    log,
    // One command at a time, each answered in turn.
    command: (given) => {
      const answered = commands.then(() => {
        server.stdin.write(`${JSON.stringify(given)}\n`)
        return next(`the command ${Object.keys(given)[0]}`)
      })
      commands = answered.catch(() => {})
      return answered
    },
    stop,
  }
}

// Starts the real server, real_server.py, as every drive of it starts it, with
// the modules of the list at the path `modules`, or with none; and gives its
// address beside what every program has.
export async function startReal(modules = null) {
  const { started, ...server } = await startProgram('the real server', path.join(HERE, 'real_server.py'), ...(modules ? [modules] : []))
  return { url: `http://${started.address[0]}:${started.address[1]}`, ...server }
}

// Starts a service that is to be installed with the real server, as a journey
// gives it, and gives the path of the list of modules that has it beside what every
// program has.
async function startService({ id, title, panels, missed = null }) {
  const { started, ...service } = await startProgram('the service', path.join(ROOT, 'tests', 'theophilus', 'module_support.py'), id, title)
  try {
    await service.command({ panels })
    if (missed) await service.command({ missed })
  } catch (error) {
    await service.stop().catch(() => {})
    throw error
  }
  return { list: started.list, ...service }
}

// How the memory's updates stand after `earlier`, sessions that were each
// wrapped up as the server was begun, as the real server tells it: a time to
// the second, and the next start of a day at the hour given.
function updatesAfter(earlier, takingIn, hour) {
  const secondsOf = (date) => date.toISOString().replace(/\.\d{3}Z$/, '+00:00')
  const next = new Date()
  next.setHours(hour, 0, 0, 0)
  if (next <= new Date()) next.setDate(next.getDate() + 1)
  const done = new Set(earlier.map(({ session }) => session)).size - (takingIn ? 1 : 0)
  return { latest: takingIn ? 'pending' : earlier.length ? 'done' : null, updated_at: done > 0 ? secondsOf(new Date()) : null, next_update_at: secondsOf(next) }
}

export const stubServer = {
  name: 'the stub',
  scripted: true,
  // The folder its pictures go to, within a drive's own.
  pictures: '',
  async begin({ messages = [], earlier = [], files = {}, takingIn = false, outputs = [], paced = false, updates = false, service = null } = {}) {
    const served = Object.fromEntries(filesOf({ messages, earlier, files }).map(({ file, at }) => [`/api/files/${file.id}`, { type: file.media_type, path: at, direction: file.direction, name: file.name }]))
    const stub = createStub({ root: APP, fixtures: { ...fixtures, files: served } })
    stub.state.names = { confirmed: true, ...NAMES }
    stub.state.paced.on = paced
    stub.state.messages = structuredClone(messages)
    stub.state.earlier = structuredClone(earlier)
    stub.state.earlierSessions = Object.fromEntries(earlier.map((message) => [message.session, { consolidation: 'done', wrapped_up_at: null, wrapped_up_by: 'user' }]))
    if (takingIn) stub.state.earlierSessions[earlier[0].session] = { consolidation: 'pending', wrapped_up_at: new Date().toISOString(), wrapped_up_by: 'schedule' }
    stub.state.outputs = structuredClone(outputs)
    // Whether the server follows the service: it lists the panels as it begins to,
    // and goes on while the service does, whatever its key is meanwhile.
    let isFollowed = !service?.missed
    if (service) stub.state.services = [{ missed: null, ...structuredClone(service), listed: isFollowed ? structuredClone(service.panels) : null }]
    if (updates) Object.assign(stub.state.memory, updatesAfter(earlier, takingIn, stub.state.memory.day_start_hour))
    const url = await stub.start()
    let lastAsked = 0
    return {
      url,
      stub,
      later: async () => ({ forgot: stub.later() }),
      // A turn of its own: her message recorded, and its reply held.
      held: async () => {
        let release
        const gate = new Promise((resolve) => (release = resolve))
        stub.script(async (turn) => {
          turn.record()
          await gate
          turn.reply('Noted.')
        })
        const answer = posted(url, '/api/messages', { id: 'held', text: 'Hold the turn.' })
        await awaited(() => stub.state.turn, 'the stub held no turn')
        return async () => {
          release()
          await within(answer.then((given) => given.text()), HOLDING, () => new TurnNotHeld(`the held message was not answered within ${HOLDING} ms`))
        }
      },
      // A wrap-up holding the turn, as the Scheduler's does.
      wrapping: async () => {
        stub.state.wrappingUp = true
        return async () => (stub.state.wrappingUp = false)
      },
      unreachable: async () => stub.script(async (turn) => {
        if (turn.record()) turn.error('provider_unavailable', fixtures.told.provider_unavailable)
      }),
      // A turn of its own: her message recorded, the words said, and each
      // file presented in turn, a moment apart.
      presenting: async ({ words = '', files: given = [], held = false, thinking = false }) => {
        let land = () => {}
        const landing = held ? new Promise((resolve) => (land = resolve)) : null
        let speak = () => {}
        const speaking = thinking ? new Promise((resolve) => (speak = resolve)) : null
        let presented = null
        stub.script(async (turn) => {
          if (!turn.record()) return
          let isStopped = false
          void turn.stopped.then(() => (isStopped = true))
          const heldBy = (gate) => gate && Promise.race([gate, turn.stopped])
          await heldBy(speaking)
          if (isStopped) return turn.reply('', null, null, 'stopped')
          if (words) turn.piece(words)
          const objects = []
          for (const where of given) {
            await turn.wait(60)
            objects.push(await turn.present(where))
          }
          presented = objects
          await heldBy(landing)
          if (isStopped) return turn.reply(words, null, null, 'stopped')
          turn.reply(words, 1200, 200000)
        })
        return {
          presented: () => presentedOf(() => presented, given, 'the stub'),
          speak: async () => speak(),
          land: async () => land(),
        }
      },
      firstWordsHeld: async () => {
        let release
        const gate = new Promise((resolve) => (release = resolve))
        stub.firstWords(async (words) => {
          await gate
          words.reply(FIRST_WORDS, 120000, 1000000)
        })
        return async () => release()
      },
      // Every POST /api/files it was sent, refused by its length or not, from
      // its log, which is written before any route is taken.
      uploads: (made) => counted(async () => stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/files').length, made),
      reads: async (id) => stub.log.filter((entry) => entry.method === 'GET' && entry.path === `/api/files/${id}`).length,
      read: read(url),
      outputsWritten: async (outputs) => {
        const written = new Set(outputs.map((each) => each.path))
        stub.state.outputs = [...stub.state.outputs.filter((each) => !written.has(each.path)), ...structuredClone(outputs)]
      },
      outputGone: async (where) => {
        stub.state.outputs = stub.state.outputs.filter((each) => each.path !== where)
      },
      ran: async ({ usage, servers }) => {
        stub.state.usage = usage
        stub.state.mcpServers = { servers, seen_at: new Date().toISOString(), connectors: true }
      },
      memoryLost: async (lost) => {
        stub.state.memoryDown = lost
      },
      queue: async ({ asked = [], rewritten = [], answered = [], settled = [] }) => {
        const { state } = stub
        const itemOf = ({ kind, question, recommendation = null, why = null, file = null }) => ({ asks: kind, question, suggestion: recommendation, why, file, answered: false })
        for (const each of asked) {
          lastAsked += 1
          state.queue = [...state.queue, { number: lastAsked, revision: 1, ...itemOf(each), time: new Date().toISOString() }]
        }
        state.queue = state.queue.map((item) => {
          const anew = rewritten.find(({ number }) => number === item.number)
          return anew ? { number: item.number, revision: item.revision + 1, ...itemOf(anew), time: item.time } : item
        })
        state.queue = state.queue.filter(({ number }) => !settled.includes(number)).map((item) => (answered.includes(item.number) ? { ...item, answered: true } : item))
        return state.queue.map(({ number }) => number)
      },
      subagents: async (given) => {
        stub.state.subagents = structuredClone(given)
      },
      quoted: async () => stub.state.quoted,
      connected: async (name) => {
        stub.state.connections.servers = [...stub.state.connections.servers, { name, command: '/opt/made-up/server', args: [], env: [] }]
      },
      disconnected: async (name) => {
        stub.state.connections.servers = stub.state.connections.servers.filter((server) => server.name !== name)
      },
      shows: async (id, shown) => {
        stub.state.panelsShown[id] = shown
      },
      resizes: async (id, size) => {
        stub.state.panelsSize[id] = size
      },
      arranges: async (order) => {
        stub.state.panelsOrder = [...order]
      },
      offers: async (panels) => {
        stub.state.services[0].panels = structuredClone(panels)
      },
      panelFails: async (id, fails) => {
        stub.state.services[0].panels.find((panel) => panel.id === id).fails = fails
      },
      serviceMissed: async (reason) => {
        const [service] = stub.state.services
        service.missed = reason
        isFollowed &&= reason !== 'no_answer' && reason !== 'not_understood'
        if (reason || isFollowed) return
        isFollowed = true
        service.listed = structuredClone(service.panels)
      },
      // The stub goes by the drive's own.
      clock: async () => {},
      asking: async () => {
        stub.script(async (turn) => {
          turn.record()
          const request = turn.permission({ tool: 'Bash', input: { command: 'npm test', description: 'Run the tests' }, grants: [], seconds_left: 570 })
          await turn.answered(request.id)
          turn.reply('Noted.')
        })
        const answer = posted(url, '/api/messages', { id: 'asking', text: 'Run the tests, please.' })
        await awaited(() => stub.state.waiting.size, 'the stub asked nothing')
        return async () => void (await within(answer.then((given) => given.text()), HOLDING, () => new TurnNotHeld(`the message was not answered within ${HOLDING} ms`)))
      },
      end: () => stub.stop(),
    }
  },
}

// A message of the ID given that has the real server's stand-in ask for a
// command to be run: its request, once it waits, and the function that
// resolves once the message is answered.
async function asked(url, id) {
  const answer = posted(url, '/api/messages', { id, text: 'Run the tests, please.' })
  const waiting = await awaited(async () => (await (await fetch(`${url}/api/permissions`)).json()).permissions[0], 'the real server\'s stand-in asked nothing')
  return { waiting, answered: async () => void (await within(answer.then((given) => given.text()), HOLDING, () => new TurnNotHeld(`the ${id} message was not answered within ${HOLDING} ms`))) }
}

export const realServer = {
  name: 'the real server',
  scripted: false,
  pictures: 'real',
  async begin({ messages = [], earlier = [], files = {}, takingIn = false, outputs = [], paced = false, service: given = null } = {}) {
    filesOf({ messages, earlier, files })
    const service = given && await startService(given)
    let server
    const end = async () => {
      try {
        await server?.stop()
      } finally {
        await service?.stop()
      }
    }
    try {
      server = await startReal(service?.list)
      const { kept } = await server.command({ conversation: { names: NAMES, messages, earlier, files, taking_in: takingIn } })
      if (kept !== messages.length + earlier.length) throw new Error(`the real server kept ${kept} messages of the ${messages.length + earlier.length} given`)
      const written = (await server.command({ outputs })).outputs
      if (written !== outputs.length) throw new Error(`the real server wrote ${written} files under outputs/ of the ${outputs.length} given`)
      if (paced) await server.command({ paced })
      if (given && !given.missed) {
        await awaited(async () => {
          const { panels } = await (await fetch(`${server.url}/api/dashboard`)).json()
          return given.panels.every((offered) => panels.some(({ id }) => id === `${given.id}.${offered.id}`))
        }, 'the panels of the service were not on the dashboard', PanelsNotListed)
      }
    } catch (error) {
      await end().catch(() => {})
      throw error
    }
    const { url } = server
    return {
      url,
      later: () => server.command({ later: {} }),
      // A message that asks for a command to be run, as Claude Code's
      // stand-in asks Guardrails, its turn held until the request is
      // answered: denied, at the release.
      held: async () => {
        const { waiting, answered } = await asked(url, 'held')
        return async () => {
          await posted(url, `/api/permissions/${waiting.id}`, { answer: 'deny' })
          await answered()
        }
      },
      asking: async () => (await asked(url, 'asking')).answered,
      wrapping: async () => {
        await server.command({ wrapping: true })
        return () => server.command({ wrapping: false })
      },
      unreachable: () => server.command({ unreachable: {} }),
      // Its stand-in told what to say and present, each file through the
      // Tool server's present tool.
      presenting: async ({ words = '', files: given = [], held = false, thinking = false }) => {
        await server.command({ presenting: { words, files: given, held, thinking } })
        return {
          presented: () => presentedOf(async () => (await server.command({ presented: {} })).files, given, 'the real server\'s stand-in'),
          speak: () => server.command({ speak: {} }),
          land: () => server.command({ land: {} }),
        }
      },
      firstWordsHeld: async () => {
        await server.command({ first_words: true })
        return () => server.command({ first_words: false })
      },
      // From its own log of requests, whose entry is written just after the
      // answer: asked again until it has counted the uploads the page made.
      uploads: (made) => counted(async () => (await server.command({ received: {} })).uploads, made),
      reads: async (id) => (await server.command({ reads: id })).reads,
      read: read(url),
      outputsWritten: (outputs) => server.command({ outputs }),
      outputGone: (where) => server.command({ output_gone: where }),
      ran: (given) => server.command({ ran: given }),
      memoryLost: (lost) => server.command({ memory_lost: lost }),
      queue: async (given) => (await server.command({ queue: given })).open,
      subagents: (given) => server.command({ subagents: given }),
      quoted: async () => (await server.command({ quoted: {} })).quoted,
      connected: (name) => done('POST')(url, '/api/connections', { name, command: '/opt/made-up/server', args: [], env: {} }),
      disconnected: (name) => done('DELETE')(url, `/api/connections/${encodeURIComponent(name)}`),
      shows: (id, shown) => done('PUT')(url, `/api/dashboard/${encodeURIComponent(id)}`, { shown }),
      resizes: (id, size) => done('PUT')(url, `/api/dashboard/${encodeURIComponent(id)}`, { size }),
      arranges: (order) => done('PUT')(url, '/api/dashboard', { order }),
      offers: (panels) => service.command({ panels }),
      panelFails: (id, fails) => service.command({ fails: { id, fails } }),
      serviceMissed: (missed) => service.command({ missed }),
      clock: (moment) => server.command({ clock: new Date(moment).toISOString() }),
      restart: () => server.command({ restart: {} }),
      end,
    }
  },
}

// The servers, in the order a drive runs them.
export const SERVERS = [stubServer, realServer]

// Runs each of a drive's journeys against each server that can make it
// happen, server by server: a journey `once` once, given the server and
// `given`, and every other at each of `modes` whose size it takes, every
// size unless it names its `sizes`, given the server, the mode and
// `given`. A journey that needs the stub's script says why the real server
// cannot make it happen (`stubAlone`), and runs on the stub alone, and one that
// the stub cannot make happen says why so (`realAlone`): each reason is said
// once, first. A journey that throws is a failure recorded
// by `record` under its name, and the journeys after it still run.
export async function runJourneys(journeys, modes, record, ...given) {
  for (const { run, stubAlone, realAlone } of journeys) if (stubAlone || realAlone) console.log(`on the ${stubAlone ? 'stub' : 'real server'} alone: ${run.name}, since ${stubAlone ?? realAlone}`)
  const run = async (where, journey, ...args) => {
    try {
      await journey.run(...args)
    } catch (error) {
      record(`${where}: the journey ${journey.run.name}`, false, String(error.stack ?? error).split('\n').slice(0, 3).join(' '))
    }
  }
  for (const server of SERVERS) {
    const taken = journeys.filter((journey) => !(server.scripted ? journey.realAlone : journey.stubAlone))
    for (const journey of taken.filter((each) => each.once)) await run(server.name, journey, server, ...given)
    for (const mode of modes) {
      for (const journey of taken.filter((each) => !each.once && (each.sizes ?? [mode.size]).includes(mode.size))) await run(whereOf(server, mode), journey, server, mode, ...given)
    }
  }
}

// What `page` asked of the server about files and was answered, as the
// browser heard it, from its next document on: each upload that was
// answered, its name, the bytes it sent and its answer, the file's ID or
// the refusal's kind, in the order they were answered, heard in the page as
// the App's own request hears it; how many uploads the page made, every
// POST /api/files it sent; and the body of each message sent. Called before
// the page opens the App. Nothing it hooks throws, into the App or into the
// browser's events: what it cannot read, it hears as null.
export async function exchanges(page) {
  const sent = []
  let posts = 0
  page.on('request', (request) => {
    if (request.method() !== 'POST') return
    const route = new URL(request.url()).pathname
    if (route === '/api/files') posts += 1
    if (route !== '/api/messages') return
    try {
      sent.push(JSON.parse(request.postData()))
    } catch {
      sent.push(null)
    }
  })
  await page.evaluateOnNewDocument(() => {
    window.__uploads = []
    const { open, setRequestHeader, send } = XMLHttpRequest.prototype
    const heard = (read) => {
      try {
        return read()
      } catch {
        return null
      }
    }
    Object.assign(XMLHttpRequest.prototype, {
      open(method, url, ...rest) {
        this.__upload = heard(() => method === 'POST' && new URL(url, location.href).pathname === '/api/files')
        return open.call(this, method, url, ...rest)
      },
      setRequestHeader(name, value) {
        if (this.__upload && heard(() => name.toLowerCase() === 'x-file-name')) this.__name = heard(() => decodeURIComponent(value))
        return setRequestHeader.call(this, name, value)
      },
      send(body) {
        if (this.__upload) {
          const bytes = heard(() => body.size)
          this.addEventListener('load', () => {
            const given = heard(() => JSON.parse(this.responseText))
            window.__uploads.push({ name: this.__name, bytes, answered: given?.id ?? given?.error ?? null })
          })
        }
        return send.call(this, body)
      },
    })
  })
  return {
    uploads: () => page.evaluate(() => window.__uploads),
    posted: () => posts,
    sent: () => sent,
  }
}

// One exchange with the server at `port`, on a socket of its own: the
// request's head, then its body where it has one. Where the answer's
// headers say the server ends the connection after it, HTTP/1.0's or a
// Connection of close, the answer is whole once it has, and its body is
// every byte after its head, so that a Content-Length that says otherwise
// shows; and where they say it keeps it, whole at its Content-Length, none
// for HEAD, a 304 or a 204. An answer whole by its Content-Length is whole
// whatever ends the connection after it, a reset among them. Gives its
// status, its version, its headers by their names in lower case, its body,
// and whether the server ended the connection. Throws AnswerStalled where SILENCE milliseconds pass with no
// byte, from the request's writing on, or WHOLE milliseconds pass in all,
// and AnswerBroken where the connection breaks before the answer is whole.
export function exchanged(port, head, body = null) {
  const [method, target] = head.split(' ')
  return new Promise((resolve, reject) => {
    const socket = net.connect(port, '127.0.0.1')
    const chunks = []
    let answer = null
    let ended = false
    let silence
    const stop = (error) => {
      clearTimeout(silence)
      clearTimeout(whole)
      socket.destroy()
      if (error) reject(error)
    }
    const stalled = (what) => () => stop(new AnswerStalled(`${method} ${target}: ${what}`))
    const whole = setTimeout(stalled(`no whole answer within ${WHOLE} ms`), WHOLE)
    const heard = () => {
      clearTimeout(silence)
      silence = setTimeout(stalled(`${SILENCE} ms without a byte`), SILENCE)
    }
    const settle = (reset = false) => {
      const raw = Buffer.concat(chunks)
      if (!answer) {
        const at = raw.indexOf('\r\n\r\n')
        if (at < 0) return false
        const [line, ...fields] = raw.subarray(0, at).toString('latin1').split('\r\n')
        const headers = Object.fromEntries(fields.map((field) => [field.slice(0, field.indexOf(':')).toLowerCase(), field.slice(field.indexOf(':') + 1).trim()]))
        const [version, status] = line.split(' ')
        const length = method === 'HEAD' || ['304', '204'].includes(status) ? 0 : headers['content-length'] === undefined ? null : Number(headers['content-length'])
        const closes = version === 'HTTP/1.0' ? headers.connection?.toLowerCase() !== 'keep-alive' : headers.connection?.toLowerCase() === 'close'
        answer = { at: at + 4, status: Number(status), version, headers, length, closes }
      }
      const got = raw.length - answer.at
      if (reset && (answer.length === null || got < answer.length)) return false
      if (!reset && (answer.closes || answer.length === null ? !ended : got < answer.length)) return false
      stop()
      resolve({ status: answer.status, version: answer.version, headers: answer.headers, body: raw.subarray(answer.at, answer.closes || answer.length === null ? raw.length : answer.at + answer.length), closed: ended })
      return true
    }
    socket.on('data', (chunk) => {
      chunks.push(chunk)
      heard()
      settle()
    })
    socket.on('end', () => {
      ended = true
      if (!settle()) stop(new AnswerBroken(`${method} ${target}: the connection ended before the answer was whole`))
    })
    socket.on('error', (error) => {
      ended = true
      if (!settle(true)) stop(new AnswerBroken(`${method} ${target}: ${error.code ?? error.message} before the answer was whole`))
    })
    heard()
    socket.write(head)
    if (body) socket.write(body)
  })
}
