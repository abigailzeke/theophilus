import { describe, expect, it } from 'vitest'
import { contextShare } from '../../src/lib/context'
import { sessionWhen } from '../../src/lib/when'

describe('what the context bar measures', () => {
  it('is the share of the context window the conversation holds', () => {
    expect(contextShare({ tokens: 182000, window: 1000000 })).toBeCloseTo(0.182)
    expect(contextShare({ tokens: 2000000, window: 1000000 })).toBe(1)
  })

  it('is nothing when the reply did not give both numbers', () => {
    expect(contextShare({ tokens: null, window: 1000000 })).toBeNull()
    expect(contextShare({ tokens: 10, window: null })).toBeNull()
    expect(contextShare({ tokens: 10, window: 0 })).toBeNull()
  })
})

describe('a session named by its day and time', () => {
  it('says the day and the time in the time zone it is shown in', () => {
    expect(sessionWhen('2026-12-10T21:40:03+08:00', 'Europe/London')).toBe('Thursday 10 December at 13:40')
    expect(sessionWhen('2026-12-10T21:40:03+08:00', 'Asia/Singapore')).toBe('Thursday 10 December at 21:40')
    expect(sessionWhen('not a time')).toBe('not a time')
  })
})
