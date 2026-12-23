// @ts-nocheck: run by Node, reading files, which the App's types do not cover.
//
// What went wrong, as the log says it: in words, for every class of failure
// the server has, and never by the class's name, in an entry's sentence or
// in what an opened entry shows.

import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { createApp, h } from 'vue'
import { afterEach, describe, expect, it } from 'vitest'
import LogEntryRow from '../../src/components/LogEntryRow.vue'
import { plain } from '../../src/lib/grants'
import { sentenceOf } from '../../src/lib/log'
import { W } from '../../src/lib/words'
import { settle } from './fake'

const SERVER = path.resolve(__dirname, '../../../src/theophilus')
const sources = readdirSync(SERVER, { recursive: true, encoding: 'utf8' })
  .filter((file) => file.endsWith('.py'))
  .map((file) => readFileSync(path.join(SERVER, file), 'utf8'))

// Every class of failure the server's own code has: each made of Python's
// Exception, or of one that is. One whose name begins with an underscore
// never leaves its module.
const PYTHONS = ['Exception', 'ValueError', 'TypeError', 'RuntimeError', 'LookupError', 'OSError']
const failures = new Set()
const classes = sources.flatMap((source) => [...source.matchAll(/^class (\w+)\(([\w, ]+)\):/gm)].map(([, name, bases]) => ({ name, bases: bases.split(', ') })))
for (let before = -1; before !== failures.size; ) {
  before = failures.size
  for (const { name, bases } of classes) if (bases.some((base) => PYTHONS.includes(base) || failures.has(base))) failures.add(name)
}
const OWN = [...failures].filter((name) => !name.startsWith('_'))
// Python's own, which the system or a fault raises; what a class with no
// plain name is recorded as; and some the App has no words of its own for.
const SYSTEMS = ['OSError', 'PermissionError', 'FileNotFoundError', 'FileExistsError', 'TimeoutError', 'BrokenPipeError', 'ConnectionResetError']
const FAULTS = ['KeyError', 'ValueError', 'OperationalError', 'IncompleteRead', '_Odd', 'error', 'gaierror']

function entry(component, name, fields = {}, outcome = null) {
  return { id: 1, time: '2026-12-11T14:13:05.123+08:00', level: 'error', component, name, message_id: null, session: null, task: null, duration_ms: null, outcome, repeated: 1, last_time: null, fields: Object.entries(fields) }
}
const says = (component, name, fields = {}, outcome = null) => plain(sentenceOf(entry(component, name, fields, outcome)))

afterEach(() => {
  document.body.innerHTML = ''
})

describe('what went wrong, in the log', () => {
  it('has words of its own for each class of failure the server has, and for the system’s', () => {
    expect(OWN.length).toBeGreaterThan(35)
    expect(OWN).toEqual(expect.arrayContaining(['TimedOut', 'KeyFileRefused', 'TakenName', 'NothingSaid', 'NotFlushed']))
    const words = [...OWN, ...SYSTEMS].map((name) => [name, W.log.failureWords(name)])
    expect(words.filter(([, said]) => said === null || said === 'an unexpected error').map(([name]) => name)).toEqual([])
    // Each follows a colon, and ends no sentence.
    expect(words.filter(([, said]) => !/^[a-z].*[^.]$/.test(said ?? '') && !said?.startsWith('Theophilus'))).toEqual([])
  })

  it('says any other class as an unexpected error, and a word that is none as it is', () => {
    expect(FAULTS.map((name) => W.log.failureWords(name))).toEqual(FAULTS.map(() => 'an unexpected error'))
    expect(['refused', 'odd', '', '<b>', 'constructor', 'toString'].map((name) => W.log.failureWords(name))).toEqual([null, null, null, null, null, null])
  })

  it('names no class in the sentence of any entry, whatever failed', () => {
    const entries = [
      ...Object.entries(W.log.sentences.byPart).flatMap(([part, names]) => Object.keys(names).map((name) => [part, name])),
      ...Object.keys(W.log.sentences.calls).flatMap((name) => [['api_server', name], ['user_settings', name]]),
    ]
    expect(entries.length).toBeGreaterThan(150)
    for (const [part, name] of entries) {
      for (const failed of [...OWN, ...SYSTEMS, ...FAULTS.slice(0, 4)]) {
        for (const fields of [{}, { caller: 'api_server' }]) {
          const said = says(part, name, { ...fields, error: failed }, failed)
          expect(said.includes(failed), `${part} ${name}: ${said}`).toBe(false)
          expect(said).toMatch(/^[A-Z0-9].*\.$/)
        }
      }
    }
  })

  it('says why a reply, and the agent’s first message, came to nothing', () => {
    const reply = (outcome) => says('chat_turn', 'ended', {}, outcome)
    expect(reply('NoNames')).toBe('Stopped replying to your message: the names are not confirmed yet.')
    expect(reply('CallFailed')).toBe('Stopped replying to your message: the agent stopped with an error.')
    expect(reply('Unavailable')).toBe('Stopped replying to your message: the agent is unavailable.')
    expect(reply('TimedOut')).toBe('Stopped replying to your message: the agent reached the time limit.')
    expect(reply('KeyError')).toBe('Stopped replying to your message: an unexpected error.')
    const first = (outcome) => says('first_words', 'ended', {}, outcome)
    expect(first('TimedOut')).toBe('The agent’s first message failed: the agent reached the time limit.')
    expect(first('NothingSaid')).toBe('The agent’s first message failed: the agent wrote nothing.')
    expect(first('NamesChanged')).toBe('The agent’s first message failed: a name was changed while it was being written.')
  })

  it('says why a part failed by itself', () => {
    expect(says('scheduler', 'forgetting_failed', { error: 'OSError' })).toBe('Could not remove the files that no message carries: the system reported an error.')
    expect(says('scheduler', 'rollup_failed', { period: 'day', error: 'MemoryUnavailable' })).toMatch(/: the memory is unavailable\.$/)
    expect(says('api_server', 'request_failed', { error: 'BrokenPipeError' })).toBe('Could not handle a request: the connection was closed.')
    expect(says('theophilus', 'start_refused', { error: 'OSError', errno: 'EADDRINUSE' }, 'OSError')).toBe('Theophilus did not start: the system reported an error, EADDRINUSE.')
    expect(says('theophilus', 'start_refused', { error: 'StartRefused' }, 'StartRefused')).toBe('Theophilus did not start: another Theophilus is using its memory, or its memory key is missing.')
  })

  it('shows none in an opened entry either, as its outcome or as its error', async () => {
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp({ render: () => h('ol', [h(LogEntryRow, { entry: entry('first_words', 'ended', { error: 'OSError', reason: 'not_started' }, 'NothingSaid') })]) })
    app.mount(root)
    await settle()
    root.querySelector('[data-testid=entry-head]').click()
    await settle()
    const shown = Object.fromEntries([...root.querySelectorAll('[data-testid=entry-fields] dt')].map((term) => [term.textContent?.trim(), term.nextElementSibling?.textContent?.trim()]))
    expect([shown.Outcome, shown.error, shown.reason]).toEqual(['the agent wrote nothing', 'the system reported an error', 'not_started'])
    app.unmount()
  })
})
