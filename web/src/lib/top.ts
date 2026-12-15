// The conversation's facts, from what the server returned:
// - the conversation's model, labelled as in Settings, shown in
//   MessageComposer;
// - the memory line at the top: when the memory was last updated, counted
//   against this device's clock, and when it next is.
// The memory is updated when a session is wrapped up: at the hour a day
// starts, or on "Update now".

import type { ModelRole } from './api'
import { clockTime, dayLabel, timeOf } from './when'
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

const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

// How long ago `at` was, against `now`. "just now" under a minute, and for
// a time ahead of the device's clock; then minutes under an hour, hours
// under two days, and then the day.
export function agoWords(at: Date, now: Date, timeZone?: string): string {
  const since = now.getTime() - at.getTime()
  if (since < MINUTE) return W.top.justNow
  if (since < HOUR) return W.top.minutesAgo(Math.floor(since / MINUTE))
  if (since < 2 * DAY) return W.top.hoursAgo(Math.floor(since / HOUR))
  return W.top.onDay(dayLabel(at, now, { today: W.log.today, yesterday: W.log.yesterday }, timeZone))
}

// When the next update is due, by this device's clock: the server's next
// start of a day. If that has passed while the page was open, it moves on
// a day at a time. Without one, the server's hour as a time of day.
export function nextWords(memory: MemoryUpdates, now: Date, timeZone?: string): string {
  const given = timeOf(memory.next)
  if (!given) return `${String(memory.hour).padStart(2, '0')}:00`
  let next = given.getTime()
  if (next <= now.getTime()) next += Math.ceil((now.getTime() - next + 1) / DAY) * DAY
  return clockTime(new Date(next), timeZone, false)
}

// The memory line's parts. `lead` and `ago` describe the last update, and
// `ago` is drawn in the ink colour. `next` says when the next update is
// due. `asks` is true when `next` asks for an update instead.
export interface MemoryLine {
  lead: string
  ago: string | null
  next: string
  asks: boolean
}

// Builds the memory line from the latest update's state:
// - running, per the read or on this device (`working`): says so, with
//   when the next is due, and never asks for an update;
// - otherwise, from half the context (`half`): asks for an update in
//   place of when the next is due;
// - done: counts from the latest successful update;
// - failed: says so; the conversation's own line offers Retry.
export function memoryLine(memory: MemoryUpdates, now: Date, given: { working?: boolean; half?: boolean; timeZone?: string } = {}): MemoryLine {
  const { working = false, half = false, timeZone } = given
  const next = nextWords(memory, now, timeZone)
  if (working || memory.latest === 'pending') return { lead: W.top.updating, ago: null, next: W.top.next(next), asks: false }
  const ask = half ? W.top.halfFull : null
  if (memory.latest === null) return { lead: W.top.notYet, ago: null, next: ask ?? W.top.first(next), asks: half }
  if (memory.latest === 'failed') return { lead: W.top.failed, ago: null, next: ask ?? W.top.next(next), asks: half }
  const at = timeOf(memory.updatedAt)
  return { lead: W.top.updated, ago: at ? agoWords(at, now, timeZone) : null, next: ask ?? W.top.next(next), asks: half }
}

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
  if (role.chosen === null) return role.default !== null ? W.settings.modelsDefaultIs(role.default) : W.settings.modelsDefault
  return role.choices.find((choice) => choice.name === role.chosen)?.label ?? role.chosen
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
