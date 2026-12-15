// The times shown across the whole conversation: the earlier messages,
// each session note, and the open session's messages, in drawn order.
// - A day heading appears where a later day begins, over a message or a
//   session note, with the time of what it heads.
// - A time appears under every settled message, as runs.ts decides, and
//   under every session note.

import { entryTime, type Entry } from './conversation'
import { settled, type Marks } from './runs'
import { clockTime, dayKey, dayLabel, timeOf } from './when'
import { W } from './words'

// A session note, where the memory was updated: its key, and its time, or
// null when the server gave none.
export interface Plaque {
  key: string
  time: string | null
}

export type Timed = { entry: Entry } | { plaque: Plaque }

// Each message's and session note's marks, by key. An item without a
// readable time gets no marks.
export function marksAcross(items: Timed[], now: Date, timeZone?: string): Map<string, Marks> {
  const words = { today: W.log.today, yesterday: W.log.yesterday }
  const marks = new Map<string, Marks>()
  let lastDay: string | null = null
  for (const item of items) {
    if ('entry' in item && item.entry.type === 'note') continue
    const key = 'entry' in item ? item.entry.key : item.plaque.key
    const date = timeOf('entry' in item ? entryTime(item.entry) : item.plaque.time)
    if (!date) {
      marks.set(key, { day: null, stamp: null })
      continue
    }
    const day = dayKey(date, timeZone)
    const later = lastDay === null || day > lastDay
    const label = later ? { label: dayLabel(date, now, words, timeZone), time: clockTime(date, timeZone, false) } : null
    if (later) lastDay = day
    const shown = 'plaque' in item || (item.entry.type !== 'note' && settled(item.entry))
    marks.set(key, { day: label, stamp: shown ? clockTime(date, timeZone, false) : null })
  }
  return marks
}
