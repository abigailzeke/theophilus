// A moment the server gives, in words, its day by the calendar from now.
// momentWords() says it as a line that says when, as "Today at 18:30",
// "Tomorrow at 04:00" or "Sunday 18 April at 09:00". momentParts() gives
// its day and its hour apart, in short, for a small surface that draws
// either by itself: "Today" and "18:30", "Monday" and "07:10", or
// "18 April" and "09:00". A date alone is a whole day, which is that day
// wherever the device is, and has no hour.

import { clockTime, dayKey, dayLabel, timeOf } from './when'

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

export interface DayWords {
  today: string
  yesterday: string
  tomorrow: string
}
export interface MomentWords extends DayWords {
  at: (day: string, time: string) => string
}

// A moment in words, by `now`. Its day is tomorrow when now is yesterday,
// as seen from it.
export function momentWords({ date, whole }: Moment, now: Date, words: MomentWords): string {
  const day = dayLabel(now, date, words) === words.yesterday ? words.tomorrow : dayLabel(date, now, words)
  return whole ? day : words.at(day, clockTime(date, undefined, false))
}

export interface MomentParts {
  day: string
  hour: string | null
}

// A day of the calendar here, as a number that grows by one from each day
// to the next, whatever the clocks do between them.
const dayNumber = (date: Date): number => Date.parse(`${dayKey(date)}T00:00Z`) / 86_400_000

// How many days ahead a day is still said by its weekday alone: past six,
// the same weekday comes round again.
const WEEKDAYS_AHEAD = 6

// A moment's day and hour apart, by `now`. A day neither named nor within
// the days ahead is its date, with the year when it is not this year.
export function momentParts({ date, whole }: Moment, now: Date, words: DayWords): MomentParts {
  const ahead = dayNumber(date) - dayNumber(now)
  const named = [words.yesterday, words.today, words.tomorrow][ahead + 1]
  const dated: Intl.DateTimeFormatOptions = ahead > 1 && ahead <= WEEKDAYS_AHEAD ? { weekday: 'long' } : { day: 'numeric', month: 'long', year: date.getFullYear() === now.getFullYear() ? undefined : 'numeric' }
  return { day: named ?? new Intl.DateTimeFormat('en-GB', dated).format(date), hour: whole ? null : clockTime(date, undefined, false) }
}
