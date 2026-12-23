// Formats a time as its distance from now, behind it, "6h ago", or ahead
// of it, "in 3h": in the largest unit the distance fills, rounded down. It
// is said twice, short for the eye, and long, "6 hours ago", for a screen
// reader, which may spell the short one out (components/TwoForms.ts).

import { W } from './words'

// The same words short, as they are drawn, and long, as they are heard.
export interface Forms {
  short: string
  long: string
}

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
export const DAY = 24 * HOUR

// The units, the largest first, each with its length and the name of its
// word in W.relative.units, which is the browser's own name for the unit.
// A month is 30 days and a year is 365.
const LEAST = { length: MINUTE, name: 'minute' } as const
const UNITS = [
  { length: 365 * DAY, name: 'year' },
  { length: 30 * DAY, name: 'month' },
  { length: 7 * DAY, name: 'week' },
  { length: DAY, name: 'day' },
  { length: HOUR, name: 'hour' },
  LEAST,
] as const

const LONG = new Intl.RelativeTimeFormat('en-GB', { style: 'long', numeric: 'always' })

// How far `at` is from `now`, in the direction the caller means it:
// - 'behind', for what has happened: "just now" under a minute, and for a
//   time ahead of the device's clock;
// - 'ahead', for what is due: never less than a minute.
export function relativeTime(at: Date, now: Date, direction: 'behind' | 'ahead'): Forms {
  const apart = direction === 'behind' ? now.getTime() - at.getTime() : at.getTime() - now.getTime()
  if (direction === 'behind' && apart < MINUTE) return { short: W.relative.justNow, long: W.relative.justNow }
  const unit = UNITS.find(({ length }) => apart >= length) ?? LEAST
  const count = Math.max(1, Math.floor(apart / unit.length))
  return {
    short: W.relative[direction](`${count}${W.relative.units[unit.name]}`),
    long: LONG.format(direction === 'behind' ? -count : count, unit.name),
  }
}
