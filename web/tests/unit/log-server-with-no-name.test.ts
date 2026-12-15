// A server of the MCP server list left out of a run, said in the Log by
// the reason the server gives: an entry with no name has no server's name
// in its entry, and a reason the App has no words for is never read from
// a member every object has.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'

function entry(fields: Record<string, LogValue>): LogEntry {
  return {
    id: 1,
    time: '2026-12-15T00:40:05.123+08:00',
    level: 'warning',
    component: 'provider',
    name: 'server_skipped',
    message_id: null,
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

const says = (fields: Record<string, LogValue>) => plain(sentenceOf(entry(fields)))

describe('a server left out for having no name', () => {
  it('says so without a name, when the entry keeps none', () => {
    expect(says({ reason: 'no_name' })).toBe('Left out an MCP server: its name is missing or invalid.')
  })
  it('shows the blank name the entry keeps', () => {
    expect(says({ server: ' \t', reason: 'no_name' })).toBe('Left out the MCP server  \t: its name is missing or invalid.')
  })
})

describe('a server left out for a reason the App has no words for', () => {
  it('names it alone, for any reason that is no word of its table', () => {
    for (const reason of ['constructor', 'toString', '__proto__', 'hasOwnProperty', 'renamed']) {
      expect(says({ server: 'fares', reason })).toBe('Left out the MCP server fares.')
    }
  })
  it('says neither name nor reason when the entry keeps neither', () => {
    expect(says({})).toBe('Left out an MCP server.')
  })
})
