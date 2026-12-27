// A message's marks in the conversation: the day heading above it where a
// later day begins, and its time under it once it has settled. settled()
// decides the latter: a message being sent, refused or waiting, and a
// reply being written, show no time; one whose run was ended with nothing kept
// of it was none of these, and keeps the time that the server recorded it with.
// lib/timeline.ts assigns the marks.

import type { Entry } from './conversation'

export interface DayMark {
  label: string
  time: string
}

export interface Marks {
  // The day heading above this message, or null.
  day: DayMark | null
  // This message's time, shown under it, or null.
  stamp: string | null
}

type Message = Extract<Entry, { type: 'user' | 'agent' }>

export function settled(entry: Message): boolean {
  if (entry.type === 'agent') return !entry.streaming
  if (entry.ended !== undefined && entry.pending?.recordedAt?.user) return true
  return entry.status === null || entry.status === 'answered' || entry.status === 'streaming'
}
