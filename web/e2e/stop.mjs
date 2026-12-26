// Stopping a reply, against each server of servers.mjs, the stub and then the
// real server.
//
// 1. What each server says of a message that is stopped in the middle: the
//    answer to the press, the stream's last event, and the conversation as it
//    is read afterwards, the same on both, but for times and IDs.
// 2. The same of one that is stopped while it waits for the agent's first
//    words, on the real server: its stream ends at once, and it is recorded
//    after them, as stopped, with no reply.

import { QUIET, quiet } from './drive.mjs'
import { FIRST_WORDS, SERVERS, runJourneys } from './servers.mjs'

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const same = (one, other) => JSON.stringify(one) === JSON.stringify(other)

const asJson = (url, route, body) => fetch(`${url}${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

// A message sent with no App: each event of its stream as it comes, and what
// waits until one of them is so, or until the stream has ended.
async function sent(url, id, text) {
  const events = []
  let heard = () => {}
  let isOver = false
  const answer = await asJson(url, '/api/messages', { id, text })
  const reading = (async () => {
    let left = ''
    for await (const chunk of answer.body.pipeThrough(new TextDecoderStream())) {
      const [...whole] = `${left}${chunk}`.split('\n\n')
      left = whole.pop()
      for (const each of whole) {
        const [, event, data] = /^event: (\S+)\ndata: (.*)$/s.exec(each) ?? []
        if (event) events.push({ event, ...JSON.parse(data) })
      }
      heard()
    }
    isOver = true
    heard()
  })()
  const until = async (found) => {
    for (const started = Date.now(); !found(); ) {
      if (Date.now() - started > 10000) throw new Error(`the stream of ${id} did not come so far within 10 s: ${JSON.stringify(events)}`)
      await Promise.race([new Promise((resolve) => (heard = resolve)), new Promise((resolve) => setTimeout(resolve, 200))])
    }
  }
  return { events, until, ended: () => until(() => isOver).then(() => reading) }
}
const stop = async (url, id, body = {}) => {
  const answer = await asJson(url, `/api/messages/${id}/stop`, body)
  return [answer.status, await answer.json()]
}
// The conversation as it is read, less its times and IDs, the oldest first.
const said = async (served) => (await served.read()).messages.map(({ sender, text, files, ended }) => ({ sender, text, files, ended })).reverse()

// 1. A message stopped in the middle, as each server says it.
async function asEachServerSaysIt(server) {
  const served = await server.begin()
  try {
    const WORDS = 'The dome is free on Friday, and'
    await served.presenting({ words: WORDS, held: true })
    const message = await sent(served.url, 'm1', 'And Friday?')
    const words = () => message.events.filter(({ event }) => event === 'text').map(({ text }) => text).join('')
    await message.until(() => words() === WORDS)
    const answers = [await stop(served.url, 'm1', { now: true }), await stop(served.url, 'm1')]
    record(`${server.name}: the press is answered 202, that the message is being stopped, and a body that is not {} is refused`, same(answers.map(([status, { error, id, stopping }]) => [status, error ?? { id, stopping }]), [[400, 'bad_request'], [202, { id: 'm1', stopping: true }]]), JSON.stringify(answers))
    await message.ended()
    record(`${server.name}: the stream's last event is the reply, what was said by then, as stopped`, same(message.events.at(-1), { event: 'reply', text: WORDS, context_tokens: null, context_window: null, ended: 'stopped' }), JSON.stringify(message.events.at(-1)))
    const read = await said(served)
    record(`${server.name}: the conversation has what was said as the reply, as stopped`, same(read, [{ sender: 'user', text: 'And Friday?', files: [], ended: null }, { sender: 'agent', text: WORDS, files: [], ended: 'stopped' }]), JSON.stringify(read))
    const later = [await stop(served.url, 'm1'), await stop(served.url, 'never')]
    record(`${server.name}: of one that has ended, and of one it never heard of, it says that there is nothing to stop`, same(later, [[200, { id: 'm1', stopping: false }], [200, { id: 'never', stopping: false }]]), JSON.stringify(later))
    await served.presenting({ words: WORDS, thinking: true })
    const unsaid = await sent(served.url, 'm2', 'And Saturday?')
    await unsaid.until(() => unsaid.events.length > 0)
    await stop(served.url, 'm2')
    await unsaid.ended()
    const [last] = (await said(served)).slice(-1)
    record(`${server.name}: of one that is stopped before its first word nothing is kept, and the message says so`, same([unsaid.events.at(-1), last], [{ event: 'reply', text: '', context_tokens: null, context_window: null, ended: 'stopped' }, { sender: 'user', text: 'And Saturday?', files: [], ended: 'stopped' }]), JSON.stringify([unsaid.events.at(-1), last]))
  } finally {
    await served.end()
  }
}

// 2. A message stopped while it waits for the agent's first words.
async function behindTheFirstWords(server) {
  const served = await server.begin()
  try {
    const release = await served.firstWordsHeld()
    const begun = (await served.read()).first_words
    const message = await sent(served.url, 'm1', 'Good evening.')
    const answer = await stop(served.url, 'm1')
    await message.ended()
    const before = await said(served)
    await release()
    for (const started = Date.now(); (await served.read()).first_words && Date.now() - started < 10000; ) await new Promise((resolve) => setTimeout(resolve, 25))
    const after = await said(served)
    record(`${server.name}: a message stopped behind the agent's first words ends at once, and stands after them once they are said, as stopped, with no reply`,
      same([begun, answer, message.events, before, after], [
        true,
        [202, { id: 'm1', stopping: true }],
        [{ event: 'reply', text: '', context_tokens: null, context_window: null, ended: 'stopped' }],
        [],
        [{ sender: 'agent', text: FIRST_WORDS, files: [], ended: null }, { sender: 'user', text: 'Good evening.', files: [], ended: 'stopped' }],
      ]), JSON.stringify({ begun, answer, events: message.events, before, after }))
  } finally {
    await served.end()
  }
}

const JOURNEYS = [
  { run: asEachServerSaysIt, once: true },
  { run: behindTheFirstWords, once: true, realAlone: 'the stub refuses a message that comes while the first words are written' },
]

try {
  await runJourneys(JOURNEYS, [], record)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record('the run goes on to its end', false, String(error?.stack ?? error))
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
