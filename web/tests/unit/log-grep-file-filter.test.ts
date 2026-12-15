// A search of files, said in the Log by the files it takes: Grep's file
// filter, kept under glob, and Glob's pattern, kept under pattern. An entry
// kept before Grep's file filter had a field of its own holds it under
// pattern, and reads as one kept now.

import { describe, expect, it } from 'vitest'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'

function entry(component: string, name: string, fields: Record<string, LogValue>): LogEntry {
  return {
    id: 1,
    time: '2026-12-15T00:50:05.123+08:00',
    level: 'info',
    component,
    name,
    message_id: 'm-1',
    session: null,
    task: null,
    duration_ms: null,
    outcome: null,
    repeated: 1,
    last_time: null,
    fields: Object.entries(fields),
  }
}

const called = (fields: Record<string, LogValue>) => plain(sentenceOf(entry('agent', 'tool_called', { call: 'toolu_01', ...fields })))

describe('a search of files', () => {
  it('says Grep’s file filter, kept under glob', () => {
    expect(called({ tool: 'Grep', glob: '*.md', path: '/w/notes' })).toBe('Started to search files matching *.md in /w/notes.')
  })
  it('reads an entry kept before glob was a field in the same words', () => {
    expect(called({ tool: 'Grep', pattern: '*.md', path: '/w/notes' })).toBe('Started to search files matching *.md in /w/notes.')
  })
  it('says a Grep with no file filter by its path alone', () => {
    expect(called({ tool: 'Grep', path: '/w' })).toBe('Started to search files in /w.')
    expect(called({ tool: 'Grep' })).toBe('Started to search files.')
  })
  it('says Glob’s pattern as before', () => {
    expect(called({ tool: 'Glob', pattern: '**/*.md', path: '/w' })).toBe('Started to find files matching **/*.md in /w.')
  })
  it('says the same in a decision of Guardrails', () => {
    expect(plain(sentenceOf(entry('guardrails', 'decided', { answer: 'allow', tool: 'Grep', glob: '*.md', path: '/w' })))).toBe(
      'Allowed the agent to search files matching *.md in /w.',
    )
  })
})
