// Two warnings, each said in a whole sentence
// of its own: a message's run slow to start, with how long and its MCP
// servers' states, so that a slow connector can be seen, and a server of
// the user's list left out for a name that is a connector's.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'

function entry(name: string, fields: Record<string, LogValue>): LogEntry {
  return {
    id: 1,
    time: '2026-12-13T14:13:05.123+08:00',
    level: 'warning',
    component: 'provider',
    name,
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

const says = (name: string, fields: Record<string, LogValue> = {}) => plain(sentenceOf(entry(name, fields)))

describe('a run slow to start', () => {
  it('says how long and each server as the run named it', () => {
    expect(says('slow_to_start', { waited_ms: 31437, servers_seen: 'theophilus:connected,claude.ai Example Mail:pending' })).toBe(
      'The agent took 31.4 seconds to start, waiting for its MCP servers. Their states: theophilus:connected,claude.ai Example Mail:pending.',
    )
  })
  it('says what it knows when a field is missing', () => {
    expect(says('slow_to_start')).toBe('The agent was slow to start, waiting for its MCP servers.')
  })
})

describe('a server left out', () => {
  it('names it and says why', () => {
    expect(says('server_skipped', { server: 'claude.ai Gmail', reason: 'named_like_a_connector' })).toBe(
      'Left out the MCP server claude.ai Gmail: a name that begins with “claude.ai” or “claude_ai” is reserved for the account’s connectors.',
    )
  })
  it('says of one with the name of a service installed with Theophilus whose name it is', () => {
    expect(says('server_skipped', { server: 'Lamp', reason: 'named_like_a_module' })).toBe('Left out the MCP server Lamp: this name belongs to a service installed with Theophilus.')
  })

  it('never hides it when it gives no reason', () => {
    expect(says('server_skipped', { server: 'x' })).toBe('Left out the MCP server x.')
  })
})
