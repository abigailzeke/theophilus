// A moment the server gives (lib/moments.ts): a time with its offset or a
// date alone, and nothing else; and its words, by the calendar here, from
// now.

import { describe, expect, it } from 'vitest'
import { momentOf, momentWords } from '../../src/lib/moments'
import { W } from '../../src/lib/words'

const at = (text: string) => momentOf(text)!
// A time of this device's, as the server might give it.
const here = (day: number, hour: number, minute = 0) => new Date(2026, 11, day, hour, minute).toISOString()
const now = new Date(2026, 11, 23, 22, 30)
const words = (text: string, from = now) => momentWords(at(text), from, W.dashboard)

describe('a moment', () => {
  it('is a time with its offset, or a date of the calendar alone', () => {
    expect(momentOf('2026-12-24T04:00:00+08:00')).toEqual({ date: new Date('2026-12-23T20:00:00Z'), whole: false })
    expect(momentOf('2026-12-24')).toEqual({ date: new Date(2026, 11, 24), whole: true })
    for (const none of ['2026-12-24T04:00:00', '2026-02-30', '2026-13-01', '0026-01-01', '24 December', '', null, undefined, 7, {}]) expect(momentOf(none)).toBeNull()
  })

  it('is said by its day from now and its time of day', () => {
    expect(words(here(23, 18, 30))).toBe('Today at 18:30')
    expect(words(here(22, 9, 5))).toBe('Yesterday at 09:05')
    expect(words(here(24, 4))).toBe('Tomorrow at 04:00')
    expect(words(here(26, 9))).toBe('Saturday 26 December at 09:00')
    expect(words(here(1, 0))).toBe('Tuesday 1 December at 00:00')
    expect(momentWords(at(new Date(2027, 0, 4, 9).toISOString()), now, W.dashboard)).toBe('Monday 4 January 2027 at 09:00')
  })

  it('is said by its day alone where it is a whole day', () => {
    expect(words('2026-12-23')).toBe('Today')
    expect(words('2026-12-24')).toBe('Tomorrow')
    expect(words('2026-12-25')).toBe('Friday 25 December')
  })

  it('is tomorrow across the end of a month and of a year', () => {
    expect(momentWords(at('2027-01-01'), new Date(2026, 11, 31, 12), W.dashboard)).toBe('Tomorrow')
    expect(momentWords(at('2027-03-01'), new Date(2027, 1, 28, 23, 59), W.dashboard)).toBe('Tomorrow')
  })
})
