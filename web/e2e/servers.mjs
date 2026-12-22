// The two servers a drive of files runs its journeys against, each begun
// for one journey with a conversation of the journey's, and ended with it:
//
// - the stub (stub.mjs), the App's drive server, whose answers a journey
//   may script besides: an upload or a read held, refused or failed, a turn
//   of its own, and a file no record holds;
// - the real server (real_server.py), the API server of src/ over the
//   fake memory, with its Files port over a Workspace of its own and Claude
//   Code's stand-in, started as real.mjs starts it, by startReal().
//
// A server is begun with { messages, earlier, files }, as the stub's state
// takes them: the open session's messages, oldest first; the earlier
// sessions' messages, newest first, each session wrapped up by the user and
// its update done; and, by the path each file is served at, { type, path,
// direction, name }, where its bytes lie, a path where none do for a file
// whose bytes are gone. The names are NAMES, confirmed. Begun, each gives,
// alike:
// - url, the App's address;
// - later(), a day passing, after which every file no message has named is
//   forgotten, as the server forgets one after 24 hours;
// - held(), the turn held by a message being answered, until the release
//   it resolves to is called, which waits for that message's answer;
// - read(), the conversation, as GET /api/messages gives it;
// - end().
// The stub's own handle, `stub`, is the stub's alone: a journey that
// scripts it runs on the stub alone, and says why (`scripted`).
//
// runJourneys() runs a drive's journeys against each server that can make
// them happen, and exchanges() hears, from the browser's side, what the App
// asked of the server and was answered, whichever server answered it.

import { spawn } from 'node:child_process'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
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

const posted = (url, route, body) => fetch(`${url}${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const read = (url) => async () => (await fetch(`${url}/api/messages`)).json()

// Starts the real server, real_server.py, in a folder of its own, as every
// drive of it starts it: with PYTHON, and PYTHONPATH set here to the
// repository's src and tests/theophilus. It gives its address, what it has
// written to its standard error, each line, command(), which sends it one of
// its commands and resolves to its answer, and stop(), which closes its
// standard input, waits for it to end and removes its folder.
export async function startReal() {
  const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-real-'))
  const server = spawn(python(), [path.join(HERE, 'real_server.py'), folder], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter) },
  })
  const log = []
  readline.createInterface({ input: server.stderr }).on('line', (line) => log.push(line))
  const ended = new Promise((resolve) => server.once('exit', resolve))
  const lines = readline.createInterface({ input: server.stdout })[Symbol.asyncIterator]()
  const next = async () => {
    const line = await Promise.race([lines.next(), ended.then((code) => ({ done: true, code }))])
    if (line.done) throw new Error(`the server ended with ${line.code}: ${log.join('\n')}`)
    return JSON.parse(line.value)
  }
  const [host, port] = (await next()).address
  let commands = Promise.resolve()
  return {
    url: `http://${host}:${port}`,
    log,
    // One command at a time, each answered in turn.
    command: (given) => (commands = commands.then(() => {
      server.stdin.write(`${JSON.stringify(given)}\n`)
      return next()
    })),
    stop: async () => {
      server.stdin.end()
      await ended
      await rm(folder, { recursive: true, force: true })
    },
  }
}

export const stubServer = {
  name: 'the stub',
  scripted: true,
  // The folder its pictures go to, within a drive's own.
  pictures: '',
  async begin({ messages = [], earlier = [], files = {} } = {}) {
    const stub = createStub({ root: APP, fixtures: { ...fixtures, files } })
    stub.state.names = { confirmed: true, ...NAMES }
    stub.state.messages = structuredClone(messages)
    stub.state.earlier = structuredClone(earlier)
    stub.state.earlierSessions = Object.fromEntries(earlier.map((message) => [message.session, { consolidation: 'done', wrapped_up_at: null, wrapped_up_by: 'user' }]))
    const url = await stub.start()
    return {
      url,
      stub,
      later: async () => stub.later(),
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
        while (!stub.state.turn) await sleep(10)
        return async () => {
          release()
          await (await answer).text()
        }
      },
      read: read(url),
      end: () => stub.stop(),
    }
  },
}

export const realServer = {
  name: 'the real server',
  scripted: false,
  pictures: 'real',
  async begin({ messages = [], earlier = [], files = {} } = {}) {
    const server = await startReal()
    try {
      await server.command({ conversation: { names: NAMES, messages, earlier, files } })
    } catch (error) {
      await server.stop()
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
        const answer = posted(url, '/api/messages', { id: 'held', text: 'Run the tests, please.' })
        let waiting
        while (!(waiting = (await (await fetch(`${url}/api/permissions`)).json()).permissions[0])) await sleep(25)
        return async () => {
          await posted(url, `/api/permissions/${waiting.id}`, { answer: 'deny' })
          await (await answer).text()
        }
      },
      read: read(url),
      end: () => server.stop(),
    }
  },
}

// The servers, in the order a drive runs them.
export const SERVERS = [stubServer, realServer]

// Runs each of a drive's journeys against each server that can make it
// happen, server by server: a journey `once` once, given the server and
// `given`, and every other at each of `modes` whose size it takes, every
// size unless it names its `sizes`, given the server, the mode and
// `given`. A journey `scripted` needs the stub's script, and runs on the
// stub alone: its reason, why the real server cannot make it happen, is
// said once, first.
export async function runJourneys(journeys, modes, ...given) {
  for (const journey of journeys.filter((each) => each.scripted)) console.log(`on the stub alone: ${journey.run.name}, since ${journey.scripted}`)
  for (const server of SERVERS) {
    const taken = journeys.filter((journey) => server.scripted || !journey.scripted)
    for (const journey of taken.filter((each) => each.once)) await journey.run(server, ...given)
    for (const mode of modes) {
      for (const journey of taken.filter((each) => !each.once && (each.sizes ?? [mode.size]).includes(mode.size))) await journey.run(server, mode, ...given)
    }
  }
}

// What `page` asked of the server about files and was answered, as the
// browser heard it, from its next document on: each upload that was
// answered, its name and its answer, the file's ID or the refusal's kind,
// in the order they were answered, heard in the page as the App's own
// request hears it; the body of each message sent; and each read of a
// file's bytes, by the file's ID. Called before the page opens the App.
export async function exchanges(page) {
  const sent = []
  const reads = []
  page.on('request', (request) => {
    const { pathname } = new URL(request.url())
    if (request.method() === 'POST' && pathname === '/api/messages') sent.push(JSON.parse(request.postData()))
    else if (request.method() === 'GET' && pathname.startsWith('/api/files/')) reads.push(decodeURIComponent(pathname.slice('/api/files/'.length)))
  })
  await page.evaluateOnNewDocument(() => {
    window.__uploads = []
    const { open, setRequestHeader, send } = XMLHttpRequest.prototype
    Object.assign(XMLHttpRequest.prototype, {
      open(method, url, ...rest) {
        this.__upload = method === 'POST' && new URL(url, location.href).pathname === '/api/files'
        return open.call(this, method, url, ...rest)
      },
      setRequestHeader(name, value) {
        if (this.__upload && name.toLowerCase() === 'x-file-name') this.__name = decodeURIComponent(value)
        return setRequestHeader.call(this, name, value)
      },
      send(body) {
        if (this.__upload) {
          this.addEventListener('load', () => {
            let given = null
            try {
              given = JSON.parse(this.responseText)
            } catch {
              // Not the server's answer: heard as none.
            }
            window.__uploads.push({ name: this.__name, answered: given?.id ?? given?.error ?? null })
          })
        }
        return send.call(this, body)
      },
    })
  })
  return {
    uploads: () => page.evaluate(() => window.__uploads),
    sent: () => sent,
    reads: (id) => reads.filter((each) => each === id).length,
  }
}
