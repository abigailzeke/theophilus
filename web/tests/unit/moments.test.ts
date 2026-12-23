// A moment the server gives (lib/moments.ts): a time with its offset or a
// date alone, and nothing else; its words, by the calendar here, from now;
// and its day and its hour apart, in short.

import { describe, expect, it } from 'vitest'
import { momentOf, momentParts, momentWords } from '../../src/lib/moments'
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

describe('a moment’s day and hour, apart', () => {
  const parts = (text: string, from = now) => {
    const { day, hour } = momentParts(at(text), from, W.dashboard)
    return [day, hour]
  }

  it('is a day by its name where it is today or beside it, by its weekday within the next six, and by its date otherwise', () => {
    // Now is Wednesday 23 December, at 22:30.
    const days = [16, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31].map((day) => parts(here(day, 7, 10))[0])
    expect(days).toEqual(['16 December', '20 December', '21 December', 'Yesterday', 'Today', 'Tomorrow', 'Friday', 'Saturday', 'Sunday', 'Monday', 'Tuesday', '30 December', '31 December'])
  })

  it('has its hour beside it, and none for a whole day', () => {
    expect(parts(here(28, 7, 10))).toEqual(['Monday', '07:10'])
    expect(parts(here(23, 0))).toEqual(['Today', '00:00'])
    expect(parts('2026-12-28')).toEqual(['Monday', null])
    expect(parts('2026-04-18')).toEqual(['18 April', null])
  })

  it('counts days by the calendar and not by their hours, across the end of a year and a change of the clocks', () => {
    expect(parts(here(24, 0, 5), new Date(2026, 11, 23, 23, 55))).toEqual(['Tomorrow', '00:05'])
    expect(parts('2027-01-01', new Date(2026, 11, 31, 12))[0]).toBe('Tomorrow')
    expect(parts('2027-01-04', new Date(2026, 11, 31, 12))[0]).toBe('Monday')
    expect(parts('2027-01-07', new Date(2026, 11, 31, 12))[0]).toBe('7 January 2027')
    // Wherever this device is, each day of a year is one after the last.
    const from = new Date(2026, 0, 1, 12)
    const named = Array.from({ length: 364 }, (_, day) => momentParts({ date: new Date(2026, 0, 2 + day), whole: true }, new Date(from.getFullYear(), 0, 1 + day, 23, 59), W.dashboard).day)
    expect(new Set(named)).toEqual(new Set(['Tomorrow']))
  })
})
