// Formats a time as its distance from now, behind it, "6h ago", or ahead
// of it, "in 3h": in the largest unit the distance fills, rounded down.

import { W } from './words'

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
export const DAY = 24 * HOUR

// The units, the largest first, each with its length and the name of its
// word in W.relative.units. A month is 30 days and a year is 365.
const LEAST = { length: MINUTE, name: 'minute' } as const
const UNITS = [
  { length: 365 * DAY, name: 'year' },
  { length: 30 * DAY, name: 'month' },
  { length: 7 * DAY, name: 'week' },
  { length: DAY, name: 'day' },
  { length: HOUR, name: 'hour' },
  LEAST,
] as const

// How far `at` is from `now`, in the direction the caller means it:
// - 'behind', for what has happened: "just now" under a minute, and for a
//   time ahead of the device's clock;
// - 'ahead', for what is due: never less than a minute.
export function relativeTime(at: Date, now: Date, direction: 'behind' | 'ahead'): string {
  const apart = direction === 'behind' ? now.getTime() - at.getTime() : at.getTime() - now.getTime()
  if (direction === 'behind' && apart < MINUTE) return W.relative.justNow
  const unit = UNITS.find(({ length }) => apart >= length) ?? LEAST
  return W.relative[direction](`${Math.max(1, Math.floor(apart / unit.length))}${W.relative.units[unit.name]}`)
}
