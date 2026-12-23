// The conversation's facts, from what the server returned:
// - the conversation's model, labelled as in Settings, shown in
//   MessageComposer;
// - the memory line at the top: when the memory was last updated and when
//   it next is, each counted against this device's clock.
// The memory is updated when a session is wrapped up: at the hour a day
// starts, or on "Update now".

import type { ModelRole } from './api'
import { defaultLabel, modelLabel } from './models'
import { DAY, relativeTime, type Forms } from './relative'
import { timeOf } from './when'
import { W } from './words'

// The memory's updates, from GET /api/memory:
// - latest: the latest update's state, or null before any;
// - updatedAt: when the latest successful update finished, or null before
//   any or when unknown;
// - hour: the hour a day starts, in the server's time zone;
// - next: the next start of a day, or null when the server does not say.
export interface MemoryUpdates {
  latest: 'pending' | 'done' | 'failed' | null
  updatedAt: string | null
  hour: number
  next: string | null
}

const STANDINGS = new Set(['pending', 'done', 'failed'])

// Shapes MemoryUpdates from untrusted JSON. Returns null if the answer is
// malformed. A time that does not parse becomes null.
export function memoryOf(given: unknown): MemoryUpdates | null {
  if (given === null || typeof given !== 'object' || Array.isArray(given)) return null
  const read = given as Record<string, unknown>
  const hour = read.day_start_hour
  const latest = read.latest
  if (!(latest === null || (typeof latest === 'string' && STANDINGS.has(latest)))) return null
  if (typeof hour !== 'number' || !Number.isInteger(hour) || hour < 0 || hour > 23) return null
  const at = (value: unknown) => (typeof value === 'string' && timeOf(value) ? value : null)
  return { latest: latest as MemoryUpdates['latest'], updatedAt: at(read.updated_at), hour, next: at(read.next_update_at) }
}

// When the next update is due, by this device's clock: the server's next
// start of a day. If that has passed while the page was open, it moves on
// a day at a time. Without one, the server's hour as a time of day.
export function nextWords(memory: MemoryUpdates, now: Date): Forms {
  const given = timeOf(memory.next)
  if (!given) return alike(W.top.atHour(`${String(memory.hour).padStart(2, '0')}:00`))
  let next = given.getTime()
  if (next <= now.getTime()) next += Math.ceil((now.getTime() - next + 1) / DAY) * DAY
  return relativeTime(new Date(next), now, 'ahead')
}

// The memory line's two halves, each short and long: how the memory
// stands, and what is said after it, when there is anything. The first
// stands alone where there is no room for both. `named`: the first names
// the memory to the eye too, by its long form, wherever that has room.
export interface MemoryLine {
  first: Forms
  second: Forms | null
  named?: true
}

// Builds the memory line from the latest update's state:
// - running, per the read or on this device (`working`): says so alone;
// - failed: says so, with when the next is due; the conversation's own line
//   offers Retry;
// - from half the context (`half`): says that an update is due, with when
//   the last was;
// - none yet: says so, with when the first is due;
// - done: counts from the latest successful update, with when the next is
//   due.
export function memoryLine(memory: MemoryUpdates, now: Date, given: { working?: boolean; half?: boolean } = {}): MemoryLine {
  const { working = false, half = false } = given
  if (working || memory.latest === 'pending') return UPDATING
  const when = nextWords(memory, now)
  if (memory.latest === 'failed') return { first: W.top.failed, second: said(W.top.next, when), named: true }
  const at = timeOf(memory.updatedAt)
  const ago = at ? relativeTime(at, now, 'behind') : null
  if (half) return { first: W.top.due, second: ago && said(W.top.last, ago), named: true }
  if (memory.latest === null) return { first: W.top.notYet, second: said(W.top.first, when) }
  return { first: ago ? said(W.top.updatedWhen, ago) : W.top.updated, second: said(W.top.next, when) }
}

// Words that are drawn as they are heard.
const alike = (words: string): Forms => ({ short: words, long: words })

// The line while an update runs.
export const UPDATING: MemoryLine = { first: alike(W.top.running), second: null }

// A sentence with a time in it, each in its short form and in its long.
const said = (say: { short: (when: string) => string; long: (when: string) => string }, when: Forms): Forms => ({ short: say.short(when.short), long: say.long(when.long) })

// Whether an update is running, per the read or on this device. While it
// is, "Update now" is not drawn.
export function updating(memory: MemoryUpdates | null, wrapping: boolean): boolean {
  return wrapping || memory?.latest === 'pending'
}

// The conversation's model, labelled as in Settings' Models group: the
// choice's label, or the name from the settings file when it is not a
// choice. "Default" includes this deployment's default model when the
// server reports it. Returns null when there is no conversation row.
export function conversationModel(roles: ModelRole[]): string | null {
  const role = roles.find((each) => each.role === 'conversation')
  if (!role) return null
  if (role.chosen === null) return defaultLabel(role)
  return modelLabel(role.chosen, role)
}

// Whether "Update now" is held: while a reply is being written on any
// device, while the memory is being updated, or while the open session has
// no messages to update from.
export function updateHeld(state: {
  wrapping: boolean
  streaming: boolean
  answering: string | null
  server: readonly unknown[]
  pending: readonly unknown[]
}): boolean {
  return state.wrapping || state.streaming || state.answering !== null || (!state.server.length && !state.pending.length)
}
