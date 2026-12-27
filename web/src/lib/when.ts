// Formats a time as sessions are named: day and time, in this device's
// time zone unless `timeZone` is given, e.g. "Thursday 10 December at
// 21:40".

export function sessionWhen(iso: string, timeZone?: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const parts = new Intl.DateTimeFormat('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone,
  }).formatToParts(date)
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((each) => each.type === type)?.value ?? ''
  return `${part('weekday')} ${part('day')} ${part('month')} at ${part('hour')}:${part('minute')}`
}

// The server's time format: ISO 8601, a date and a time of day to at least
// the minute, with an offset or Z.
const ISO = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,9}))?)?(Z|[+-](\d{2}):(\d{2}))$/

// Parses a time from untrusted text, or returns null. Only ISO 8601 with an
// offset is accepted, and every field must be a valid calendar value, so
// nothing is guessed, least of all a time without an offset.
export function timeOf(text: string | null | undefined): Date | null {
  if (typeof text !== 'string') return null
  const found = ISO.exec(text)
  if (!found) return null
  const [, year, month, day, hour, minute, second = '00', fraction = '', zone, offsetHour = '00', offsetMinute = '00'] = found
  const days = new Date(Date.UTC(Number(year), Number(month), 0)).getUTCDate()
  if (Number(month) < 1 || Number(month) > 12 || Number(day) < 1 || Number(day) > days) return null
  if (Number(hour) > 23 || Number(minute) > 59 || Number(second) > 59 || Number(offsetHour) > 23 || Number(offsetMinute) > 59) return null
  const milliseconds = fraction ? `.${fraction.padEnd(3, '0').slice(0, 3)}` : ''
  const date = new Date(`${year}-${month}-${day}T${hour}:${minute}:${second}${milliseconds}${zone}`)
  return Number.isNaN(date.getTime()) ? null : date
}

// The same time whole, in nanoseconds since 1970, or null for what timeOf()
// does not take. No Date and no number of JavaScript's holds as much.
export function nanosecondOf(text: string | null | undefined): bigint | null {
  const date = timeOf(text)
  if (!date) return null
  const [, , , , , , , fraction = ''] = ISO.exec(text!)!
  return BigInt(date.getTime()) * 1_000_000n + BigInt(fraction.padEnd(9, '0').slice(3))
}

function partsOf(date: Date, options: Intl.DateTimeFormatOptions, timeZone?: string) {
  const found = new Intl.DateTimeFormat('en-GB', { ...options, timeZone }).formatToParts(date)
  return (type: Intl.DateTimeFormatPartTypes) => found.find((each) => each.type === type)?.value ?? ''
}

// A time of day, as "14:13:05", or without its seconds, "14:13".
export function clockTime(date: Date, timeZone?: string, seconds = true): string {
  const part = partsOf(date, { hour: '2-digit', minute: '2-digit', second: seconds ? '2-digit' : undefined, hourCycle: 'h23' }, timeZone)
  return seconds ? `${part('hour')}:${part('minute')}:${part('second')}` : `${part('hour')}:${part('minute')}`
}

// The day a time falls on, as a key that sorts: "2026-12-11".
export function dayKey(date: Date, timeZone?: string): string {
  const part = partsOf(date, { year: 'numeric', month: '2-digit', day: '2-digit' }, timeZone)
  return `${part('year')}-${part('month')}-${part('day')}`
}

// The day before a day's key, by the calendar.
function dayBefore(key: string): string {
  const [year, month, day] = key.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day - 1)).toISOString().slice(0, 10)
}

// A day as a log heading: "Today", "Yesterday", or "Wednesday 9 December",
// with the year when it is not this year.
export function dayLabel(date: Date, now: Date, words: { today: string; yesterday: string }, timeZone?: string): string {
  const key = dayKey(date, timeZone)
  const today = dayKey(now, timeZone)
  if (key === today) return words.today
  if (key === dayBefore(today)) return words.yesterday
  const part = partsOf(date, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }, timeZone)
  const year = key.slice(0, 4) === today.slice(0, 4) ? '' : ` ${part('year')}`
  return `${part('weekday')} ${part('day')} ${part('month')}${year}`
}

// A full time, to the millisecond: "Thursday 11 December 2026, 14:13:05.123".
export function exactWhen(date: Date, timeZone?: string): string {
  const part = partsOf(
    date,
    { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' },
    timeZone,
  )
  const milliseconds = String(date.getUTCMilliseconds()).padStart(3, '0')
  return `${part('weekday')} ${part('day')} ${part('month')} ${part('year')}, ${part('hour')}:${part('minute')}:${part('second')}.${milliseconds}`
}
