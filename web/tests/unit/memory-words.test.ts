// No word the user can see says save, saved or saving of the memory: it
// says "update", "updated" and "updating". Every line of the App's words is read, each function of a name
// or a time called with one, and every sentence of the Log, for each entry
// it knows under every outcome and with the facts its sentences read. A
// save of something else, such as the names, a permission, the photo or a
// model, keeps its words: a sentence is flagged only when it says save of
// the memory or of a session.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { W } from '../../src/lib/words'

const SAVE = /\bsav(e|ed|es|ing)\b/i
const MEMORY = /\b(memory|memories|session|sessions)\b/i

// Sentences: a full stop, a question mark or an ellipsis ends one.
export function saysSaveOfMemory(text: string): string[] {
  return text
    .split(/(?<=[.!?…])\s*/)
    .map((sentence) => sentence.trim())
    .filter((sentence) => SAVE.test(sentence) && MEMORY.test(sentence))
}

// The lines excepted from the sweep, each by the member that holds it, and
// each of which must still say save of the memory, so that its exception
// goes the moment it is no longer needed.
const EXCEPTED: string[] = []

// The Log, which records what the system did: the only words that may say
// that a session ended or began.
const SAYS_SESSIONS = ['log']
// A session said to end or begin.
const SESSION_ENDS = /\b(new|next|fresh|another) session\b|\bsessions? (has |have |is |was )?(ended|ends|ending|began|begins|beginning|started|starts|closed|closes)\b|\b(end|start|begin|close) (a|the|this) session\b/i

// Every line of a block of words, a function called with a name, a time and
// a count where it takes them, and the pieces of a line that goes around a
// name joined with one.
function lines(value: unknown, where: string): Array<[string, string]> {
  if (typeof value === 'string') return [[where, value]]
  if (typeof value === 'function') {
    const found: Array<[string, string]> = []
    for (const given of [['Rowan', 'Ines'], ['Sunday 13 December at 04:00', 'Sunday 13 December at 04:00'], [3, 7]]) {
      try {
        found.push(...lines((value as (...args: unknown[]) => unknown)(...given), where))
      } catch {
        // A function of something else, such as the Log's sentences, read
        // below.
      }
    }
    return found
  }
  if (Array.isArray(value)) {
    if (value.every((piece) => typeof piece === 'string')) return [[where, value.join('Rowan')]]
    if (value.every((piece) => piece && typeof piece === 'object' && ('text' in piece || 'subject' in piece || 'mark' in piece))) return [[where, plain(value)]]
    return value.flatMap((each, at) => lines(each, `${where}[${at}]`))
  }
  if (value && typeof value === 'object') return Object.entries(value).flatMap(([key, each]) => lines(each, where ? `${where}.${key}` : key))
  return []
}

function entry(component: string, name: string, fields: Record<string, LogValue>, outcome: string | null): LogEntry {
  return {
    id: 1,
    time: '2026-12-13T04:00:05.123+08:00',
    level: 'info',
    component,
    name,
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

// The facts the Log's sentences read, each in the values that change what
// they say.
const FACT_SETS: Array<Record<string, LogValue>> = [
  {},
  { wrapped: true, result: 'done', retried: true, present: true, open: true, created: true, ran: true, caller: 'api_server', count: 2, sender: 'user', flag: true },
  { wrapped: true, result: 'pending', retried: false, present: false, open: false, created: false, ran: false, caller: 'scheduler' },
  { wrapped: false, result: 'failed', caller: 'worker' },
  { wrapped: true, result: 'failed', caller: 'chat_turn' },
]
// A failure that says nothing of the memory, so that what is flagged is the
// entry's own sentence.
const OUTCOMES = [null, 'ok', 'OSError']

function logSentences(): Array<[string, string]> {
  const byPart = W.log.sentences.byPart as Record<string, Record<string, unknown>>
  const calls = Object.keys(W.log.sentences.calls)
  const found: Array<[string, string]> = []
  const parts = Object.keys(byPart)
  for (const part of parts) {
    for (const name of [...Object.keys(byPart[part]), ...calls]) {
      for (const facts of FACT_SETS) {
        for (const outcome of OUTCOMES) found.push([`${part} ${name}`, plain(sentenceOf(entry(part, name, facts, outcome)))])
      }
    }
  }
  // The calls of the parts whose calls are entries of their own.
  for (const part of ['user_settings', 'agent_photo', 'memory']) {
    for (const name of calls) {
      for (const facts of FACT_SETS) {
        for (const outcome of OUTCOMES) found.push([`${part} ${name}`, plain(sentenceOf(entry(part, name, facts, outcome)))])
      }
    }
  }
  return found
}

const { log, ...rest } = W
const { sentences: _sentences, ...logWords } = log
const blocks = Object.entries({ ...rest, log: logWords })

describe('the words of the memory', () => {
  it('never say save of the memory or of a session, in any of the App’s lines', () => {
    const flagged = blocks
      .flatMap(([name, value]) => lines(value, name))
      .filter(([where]) => !EXCEPTED.includes(where))
      .flatMap(([where, line]) => saysSaveOfMemory(line).map((sentence) => `${where}: ${sentence}`))
    expect(flagged).toEqual([])
  })

  it('never say save of the memory or of a session in the Log, for any entry it knows', () => {
    const said = logSentences()
    expect(said.length).toBeGreaterThan(1000)
    const flagged = [...new Set(said.flatMap(([where, sentence]) => saysSaveOfMemory(sentence).map((each) => `${where}: ${each}`)))]
    expect(flagged).toEqual([])
  })

  it('keeps an exception only while the line it excepts still needs it', () => {
    const all = blocks.flatMap(([name, value]) => lines(value, name))
    const still = EXCEPTED.filter((member) => all.some(([where, line]) => where === member && saysSaveOfMemory(line).length > 0))
    // When this fails, an excepted line no longer says save: take it out of
    // EXCEPTED.
    expect(still).toEqual(EXCEPTED)
  })

  it('flags a save of the memory, and leaves a save of something else', () => {
    expect(saysSaveOfMemory('The session above is saved in Rowan’s memory.')).toHaveLength(1)
    expect(saysSaveOfMemory('Started saving the session to memory.')).toHaveLength(1)
    expect(saysSaveOfMemory('Saved permissions')).toEqual([])
    expect(saysSaveOfMemory('Could not save the names. The memory is unavailable.')).toEqual([])
    expect(saysSaveOfMemory('Saving…Memory updates')).toEqual([])
  })
})

describe('one long session', () => {
  // To the user it is one long session. Nothing in the
  // conversation or in Settings says that a session ended or began; the
  // Log may, since it records what the system did.
  it('is all the App says: no line outside the Log says a session ended or began', () => {
    const flagged = blocks
      .filter(([name]) => !SAYS_SESSIONS.includes(name))
      .flatMap(([name, value]) => lines(value, name))
      .filter(([, line]) => SESSION_ENDS.test(line))
      .map(([where, line]) => `${where}: ${line}`)
    expect(flagged).toEqual([])
  })

  it('knows a session said to end or begin when it sees one', () => {
    for (const line of ['This message is sent again shortly, in the new session.', 'Start a new session after it finishes.', 'Session ended Sunday.', 'Updates memory and starts a new session.', 'The session has ended.']) {
      expect(SESSION_ENDS.test(line), line).toBe(true)
    }
    for (const line of ['How full this session’s context is.', 'Showing the newest 1,000 messages of this session.', 'Session', 'Updating memory. This message is sent again shortly.']) {
      expect(SESSION_ENDS.test(line), line).toBe(false)
    }
  })
})

describe('the Log’s sentences of a session’s memory update', () => {
  const says = (component: string, name: string, fields: Record<string, LogValue> = {}, outcome: string | null = 'ok') => plain(sentenceOf(entry(component, name, fields, outcome)))

  it('say update where they said save', () => {
    expect(says('wrap_up', 'memory.begin_consolidation')).toBe('Started updating memory from the session.')
    expect(says('wrap_up', 'memory.begin_consolidation', {}, 'MemoryUnavailable')).toBe('Starting to update memory from the session failed: the memory is unavailable.')
    expect(says('api_server', 'memory.failed_consolidations', { count: 2 })).toBe('Read the sessions whose memory update failed: 2.')
    expect(says('api_server', 'memory.failed_consolidations', {}, null)).toBe('Reading the sessions whose memory update failed, outcome unknown.')
    expect(says('api_server', 'memory.consolidation_state', { wrapped: false })).toBe('Checked the memory update of a session: the session was not closed.')
    expect(says('api_server', 'memory.consolidation_state', { wrapped: true, result: 'done' })).toBe('Checked the memory update of a session: done.')
    expect(says('api_server', 'memory.consolidation_state', { wrapped: true, result: 'pending' })).toBe('Checked the memory update of a session: in progress.')
    expect(says('api_server', 'memory.consolidation_state', { wrapped: true, result: 'failed' })).toBe('Checked the memory update of a session: failed.')
    expect(says('api_server', 'memory.consolidation_state', { wrapped: true })).toBe('Checked the memory update of a session.')
    expect(says('api_server', 'memory.retry_consolidation', { retried: true })).toBe('Retried the memory update of a session.')
    expect(says('api_server', 'memory.retry_consolidation', { retried: false })).toBe('Found no such session to retry.')
    expect(says('api_server', 'memory.retry_consolidation')).toBe('Asked to retry the memory update of a session.')
    expect(says('api_server', 'memory.retry_consolidation', {}, 'MemoryUnavailable')).toBe('Retrying the memory update of a session failed: the memory is unavailable.')
  })

  it('say who closed a session without the name of a control', () => {
    expect(says('wrap_up', 'ran', { caller: 'api_server' })).toBe('Closed the session at your request.')
    expect(says('wrap_up', 'ran', { caller: 'scheduler' })).toBe('Closed the session on schedule.')
  })
})

describe('the App’s words of a session’s end', () => {
  // New session's words in Settings went with it: the control that took its
  // place, at the top of the conversation, and its question say the same,
  // in their own blocks.
  it('say updating while it happens', () => {
    expect(W.top.updateNow).toBe('Update now')
    expect(W.top.updating).toBe('Updating memory…')
    expect(W.update.says('').join('')).toBe('Everything so far goes into the memory, and context usage resets.')
    expect(W.failure.wrapping_up).toBe('Updating memory. This message is sent again shortly.')
  })
})
