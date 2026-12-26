// The end-to-end test of the dashboard, v0.3.0, against each server of
// servers.mjs, the stub and then the real server, whose dashboard is the
// server's own. Every name, every question and every file is made up for the
// purpose.
//
// 1. The stub's dashboard held to the real server's, over the same
//    conversation, files, queue and run, but for the times.
//
// The real server is started with PYTHON, as servers.mjs says. Run:
// node e2e/dashboard.mjs.

import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { runJourneys } from './servers.mjs'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-dashboard-e2e-'))

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

// Six files the agent made, the newest first, one more than a panel holds, each
// by its path under outputs/, how many hours ago it was made, and its bytes.
const HOUR = 3600000
const NOW = Date.now()
const DOT = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')
await writeFile(path.join(scratch, 'words'), 'Made for the purpose.\n')
await writeFile(path.join(scratch, 'picture'), DOT)
const FILES = [['oltrarno-map.png', 1, 'picture'], ['florence-itinerary.md', 2, 'words'], ['Florence/trip-budget.csv', 27, 'words'], ['packing-list.md', 28, 'words'], ['ideas.txt', 50, 'words'], ['old-ideas.txt', 60, 'words']]
const made = () => FILES.map(([where, hours, bytes]) => ({ path: where, at: path.join(scratch, bytes), changed: NOW - hours * HOUR }))

// The open session's messages, and one of the session before it, which the
// memory has taken in.
const said = () => ({
  messages: [{ id: 'm1', sender: 'user', text: 'Put the whole plan in one file, please.', time: new Date(NOW - 80 * 60000).toISOString() }],
  earlier: [{ session: 's0', id: 'e1', sender: 'user', text: 'We land on Monday.', time: new Date(NOW - 26 * HOUR).toISOString() }],
})

// What a run of the agent tells the server: a share of the week spent, read
// two hours ago, and the servers it had, one of the user's own among them.
const TRAINS = 'trains'
const secondsOf = (time) => new Date(time).toISOString().replace(/\.\d+Z$/, '+00:00')
const run = () => ({
  usage: { window: 604800, used: 0.24, resets_at: secondsOf(NOW + 72 * HOUR), read_at: new Date(NOW - 2 * HOUR).toISOString() },
  servers: [
    { name: 'theophilus', status: 'connected', source: 'dynamic', from: 'tool_server', tools: ['search_memory', 'present_file'] },
    { name: TRAINS, status: 'failed', source: 'dynamic', from: 'server_list', tools: [] },
    { name: 'claude.ai Example Mail', status: 'connected', source: 'claudeai', from: 'account', tools: ['search_threads', 'get_thread'] },
    { name: 'claude.ai Example Board', status: 'needs-auth', source: 'claudeai', from: 'account', tools: [] },
  ],
})

// What the agent asks: one of each kind.
const ASKED = [
  { kind: 'answer', question: 'Which night suits dinner?', recommendation: 'Tuesday at 20:00', why: 'Wednesday is the night before your early train.' },
  { kind: 'review', question: 'Is this map ready to print?', recommendation: 'Yes, print it', why: 'All four stops are on it.', file: 'oltrarno-map.png' },
  { kind: 'comment', question: 'What is missing from the packing list?', why: 'The suitcase closes tonight.', file: 'packing-list.md' },
]

const answered = async (url, id, text) => (await fetch(`${url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, text }) })).text()

// The stub's answers held to the real server's: just started; once a run has
// reported and a reply is there; as the queue's items are asked, answered and
// settled; as panels are shown and hidden; and as the memory is lost and back.
const ANSWERS = []
const TIME = /^\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)$/
async function alike(server) {
  const served = await server.begin({ ...said(), outputs: made(), updates: true })
  const answers = {}
  const read = async () => (await (await fetch(`${served.url}/api/dashboard`)).json()).panels
  try {
    answers.started = await read()
    await served.connected(TRAINS)
    await served.ran(run())
    await served.presenting({ words: 'Noted.' })
    await answered(served.url, 'm2', 'Thank you.')
    // The numbers that the real server's stand-in gives with its first reply.
    if (server.scripted) served.stub.state.context = { tokens: 183000, window: 1000000 }
    answers.ran = await read()
    for (const change of [{ asked: ASKED }, { answered: [2] }, { settled: [1] }, { answered: [3] }, { settled: [2, 3] }]) answers[JSON.stringify(change)] = [await served.queue(change), await read()]
    await served.shows(`connection:${TRAINS}`, true)
    await served.shows('account:claude.ai Example Mail', true)
    await served.shows('usage', false)
    answers.shown = await read()
    await served.memoryLost(true)
    answers.lost = await read()
    await served.memoryLost(false)
    answers.back = await read()
    await served.disconnected(TRAINS)
    answers.gone = await read()
  } finally {
    await served.end()
  }
  ANSWERS.push(JSON.stringify(answers, (_, value) => (typeof value === 'string' && TIME.test(value) ? 'a time' : value), 1).split('\n'))
  if (ANSWERS.length < 2) return
  const [stub, real] = ANSWERS
  const at = real.findIndex((line, index) => line !== stub[index])
  record('the stub\'s dashboard is the real server\'s, but for the times: just started, after a run and a reply, as items of the queue are asked, answered and settled, as panels are shown and hidden, with the memory lost and back, and once a server is taken out of the user\'s list', at < 0 && real.length === stub.length && real.length > 1000, `from line ${at}: ${stub.slice(at - 6, at + 6).join('')} | ${real.slice(at - 6, at + 6).join('')}`)
}

const JOURNEYS = [{ run: alike, once: true }]

try {
  await runJourneys(JOURNEYS, [], record)
} catch (error) {
  record('the run goes on to its end', false, String(error?.stack ?? error))
} finally {
  await rm(scratch, { recursive: true, force: true })
}
const failed = results.filter(({ ok }) => !ok).length
console.log(`${results.length - failed} passed, ${failed} failed`)
process.exit(failed ? 1 : 0)
