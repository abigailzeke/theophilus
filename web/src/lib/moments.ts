// A moment the server gives, in the words of a line that says when: its
// day by the calendar from now, and its time of day, as "Today at 18:30",
// "Tomorrow at 04:00" or "Sunday 18 April at 09:00". A date alone is a
// whole day, which is that day wherever the device is, and is said without
// a time.

import { clockTime, dayLabel, timeOf } from './when'

// `whole` is true of a date alone, whose `date` is that day's start here.
export interface Moment {
  date: Date
  whole: boolean
}

const DAY_ALONE = /^(\d{4})-(\d{2})-(\d{2})$/

// Parses a moment from untrusted JSON: a time as timeOf() reads one, with
// its offset, or a date of the calendar alone; or null.
export function momentOf(given: unknown): Moment | null {
  if (typeof given !== 'string') return null
  const time = timeOf(given)
  if (time) return { date: time, whole: false }
  const found = DAY_ALONE.exec(given)
  if (!found) return null
  const [year, month, day] = found.slice(1).map(Number)
  const date = new Date(year, month - 1, day)
  return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day ? { date, whole: true } : null
}

export interface MomentWords {
  today: string
  yesterday: string
  tomorrow: string
  at: (day: string, time: string) => string
}

// A moment in words, by `now`. Its day is tomorrow when now is yesterday,
// as seen from it.
export function momentWords({ date, whole }: Moment, now: Date, words: MomentWords): string {
  const day = dayLabel(now, date, words) === words.yesterday ? words.tomorrow : dayLabel(date, now, words)
  return whole ? day : words.at(day, clockTime(date, undefined, false))
}
