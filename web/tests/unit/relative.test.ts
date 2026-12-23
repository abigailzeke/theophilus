// A time by its distance from now: behind it and ahead of it, each unit at
// both sides of where it begins and ends, rounded down, and never by the
// day of the calendar or the device's time zone; short for the eye, and long
// for a screen reader, one of a unit said as one.

import { describe, expect, it } from 'vitest'
import { relativeTime, type Forms } from '../../src/lib/relative'

const NOW = new Date('2026-12-13T10:00:00+08:00')
const SECOND = 1000
const MINUTE = 60 * SECOND
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

// How far, how it reads behind, and how it reads ahead, each short and
// long.
type Read = [short: string, long: string]
const CASES: Array<[what: string, apart: number, behind: Read, ahead: Read]> = [
  ['a day past the other side of now', -DAY, ['just now', 'just now'], ['in 1m', 'in 1 minute']],
  ['a second past the other side of now', -SECOND, ['just now', 'just now'], ['in 1m', 'in 1 minute']],
  ['now', 0, ['just now', 'just now'], ['in 1m', 'in 1 minute']],
  ['a millisecond short of a minute', MINUTE - 1, ['just now', 'just now'], ['in 1m', 'in 1 minute']],
  ['a minute', MINUTE, ['1m ago', '1 minute ago'], ['in 1m', 'in 1 minute']],
  ['a millisecond short of two minutes', 2 * MINUTE - 1, ['1m ago', '1 minute ago'], ['in 1m', 'in 1 minute']],
  ['five minutes', 5 * MINUTE, ['5m ago', '5 minutes ago'], ['in 5m', 'in 5 minutes']],
  ['a millisecond short of an hour', HOUR - 1, ['59m ago', '59 minutes ago'], ['in 59m', 'in 59 minutes']],
  ['an hour', HOUR, ['1h ago', '1 hour ago'], ['in 1h', 'in 1 hour']],
  ['three hours and a half', 3.5 * HOUR, ['3h ago', '3 hours ago'], ['in 3h', 'in 3 hours']],
  ['six hours', 6 * HOUR, ['6h ago', '6 hours ago'], ['in 6h', 'in 6 hours']],
  ['a millisecond short of 24 hours', DAY - 1, ['23h ago', '23 hours ago'], ['in 23h', 'in 23 hours']],
  ['24 hours', DAY, ['1d ago', '1 day ago'], ['in 1d', 'in 1 day']],
  ['a millisecond short of seven days', 7 * DAY - 1, ['6d ago', '6 days ago'], ['in 6d', 'in 6 days']],
  ['seven days', 7 * DAY, ['1w ago', '1 week ago'], ['in 1w', 'in 1 week']],
  ['a millisecond short of 30 days', 30 * DAY - 1, ['4w ago', '4 weeks ago'], ['in 4w', 'in 4 weeks']],
  ['30 days', 30 * DAY, ['1mo ago', '1 month ago'], ['in 1mo', 'in 1 month']],
  ['a millisecond short of 365 days', 365 * DAY - 1, ['12mo ago', '12 months ago'], ['in 12mo', 'in 12 months']],
  ['365 days', 365 * DAY, ['1y ago', '1 year ago'], ['in 1y', 'in 1 year']],
  ['two years and a half', 912 * DAY, ['2y ago', '2 years ago'], ['in 2y', 'in 2 years']],
]

const read = ({ short, long }: Forms): Read => [short, long]

describe('a time by its distance from now', () => {
  it.each(CASES)('%s: behind and ahead', (_what, apart, behind, ahead) => {
    expect(read(relativeTime(new Date(NOW.getTime() - apart), NOW, 'behind'))).toEqual(behind)
    expect(read(relativeTime(new Date(NOW.getTime() + apart), NOW, 'ahead'))).toEqual(ahead)
  })
})
