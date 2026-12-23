// A time by its distance from now: behind it and ahead of it, each unit at
// both sides of where it begins and ends, rounded down, and never by the
// day of the calendar or the device's time zone.

import { describe, expect, it } from 'vitest'
import { relativeTime } from '../../src/lib/relative'

const NOW = new Date('2026-12-13T10:00:00+08:00')
const SECOND = 1000
const MINUTE = 60 * SECOND
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

// How far, how it reads behind, and how it reads ahead.
const CASES: Array<[what: string, apart: number, behind: string, ahead: string]> = [
  ['a day past the other side of now', -DAY, 'just now', 'in 1m'],
  ['a second past the other side of now', -SECOND, 'just now', 'in 1m'],
  ['now', 0, 'just now', 'in 1m'],
  ['a millisecond short of a minute', MINUTE - 1, 'just now', 'in 1m'],
  ['a minute', MINUTE, '1m ago', 'in 1m'],
  ['a millisecond short of two minutes', 2 * MINUTE - 1, '1m ago', 'in 1m'],
  ['five minutes', 5 * MINUTE, '5m ago', 'in 5m'],
  ['a millisecond short of an hour', HOUR - 1, '59m ago', 'in 59m'],
  ['an hour', HOUR, '1h ago', 'in 1h'],
  ['three hours and a half', 3.5 * HOUR, '3h ago', 'in 3h'],
  ['six hours', 6 * HOUR, '6h ago', 'in 6h'],
  ['a millisecond short of 24 hours', DAY - 1, '23h ago', 'in 23h'],
  ['24 hours', DAY, '1d ago', 'in 1d'],
  ['a millisecond short of seven days', 7 * DAY - 1, '6d ago', 'in 6d'],
  ['seven days', 7 * DAY, '1w ago', 'in 1w'],
  ['a millisecond short of 30 days', 30 * DAY - 1, '4w ago', 'in 4w'],
  ['30 days', 30 * DAY, '1mo ago', 'in 1mo'],
  ['a millisecond short of 365 days', 365 * DAY - 1, '12mo ago', 'in 12mo'],
  ['365 days', 365 * DAY, '1y ago', 'in 1y'],
  ['two years and a half', 912 * DAY, '2y ago', 'in 2y'],
]

describe('a time by its distance from now', () => {
  it.each(CASES)('%s: behind and ahead', (_what, apart, behind, ahead) => {
    expect(relativeTime(new Date(NOW.getTime() - apart), NOW, 'behind')).toBe(behind)
    expect(relativeTime(new Date(NOW.getTime() + apart), NOW, 'ahead')).toBe(ahead)
  })
})
