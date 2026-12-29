// A day in rows at a moment. The server gives what a day holds
// (lib/dashboard.ts), and here is what that means at a minute: what is under way
// and what is past, what leads and what follows it, the part of it that a place
// with room for so many lines shows, what stands where a thing's hour would, and
// what changed in it from one reading to the next.
// Whoever draws a day asks it of this, and nothing is drawn here.
//
// A thing has an hour where its time is no date alone. It is under way from
// that to its end, where that has an hour too, and only while it is not done:
// how long one with no end lasts, nobody knows. It is past once its end has
// come, or, with no end, once a later thing of the day has begun. One with no
// hour is never past by the clock. An end that is before its beginning is none.
//
// A thing may have begun on another day than the one it is listed on, or end on
// another, by this device's clock: that day then stands in its hour's place, so
// that no hour of another day is read as one of this. The midnight that a day ends
// with is an hour of it to a thing that ends then.

import type { ScheduleBlock, Scheduled } from './dashboard'
import type { Moment } from './moments'
import { clockTime, dayKey } from './when'

export const itemsOf = ({ groups }: ScheduleBlock): Scheduled[] => groups.flatMap(({ items }) => items)

// The title of the group that a thing is in, or null.
export const groupOf = ({ groups }: ScheduleBlock, item: Scheduled): string | null => groups.find(({ items }) => items.includes(item))?.title ?? null

export const isSameDay = (one: Date, other: Date): boolean => dayKey(one) === dayKey(other)

const hourOf = (time: Scheduled['time']): Date | null => (time !== null && !time.whole ? time.date : null)

// A thing's end, where that is not before its beginning: by the hour where both
// have one, and else by the day.
function endOf({ time, until }: Scheduled): Scheduled['until'] {
  if (time === null || until === null) return until
  const isBefore = time.whole || until.whole ? dayKey(until.date) < dayKey(time.date) : until.date < time.date
  return isBefore ? null : until
}

export function isUnderWay(item: Scheduled, at: Date): boolean {
  const [begins, ends] = [hourOf(item.time), hourOf(endOf(item))]
  return !item.done && begins !== null && ends !== null && begins <= at && at < ends
}

// Whether its time is past, whatever became of it.
export function isPast(block: ScheduleBlock, item: Scheduled, at: Date): boolean {
  const [begins, ends] = [hourOf(item.time), hourOf(endOf(item))]
  if (begins === null) return false
  if (ends !== null) return ends <= at
  return itemsOf(block).some(({ time }) => {
    const next = hourOf(time)
    return next !== null && next > begins && next <= at
  })
}

// What leads a day, and then what follows it, in order: the things that are
// neither done nor past, or, where each is one or the other, those that are not
// done; or none, once all are. The first of them leads, but where any is under way:
// of those the one that began last does, so that a long one hides none that is
// under way with it.
export function turnsAt(block: ScheduleBlock, at: Date): Scheduled[] {
  const undone = itemsOf(block).filter(({ done }) => !done)
  const ahead = undone.filter((item) => !isPast(block, item, at))
  const turns = ahead.length ? ahead : undone
  const begun = (item: Scheduled) => hourOf(item.time)!.getTime()
  const [last] = turns.filter((item) => isUnderWay(item, at)).sort((one, other) => begun(other) - begun(one))
  return last ? [last, ...turns.filter((item) => item !== last)] : turns
}

const doneAmong = (items: readonly Scheduled[]): number => items.filter(({ done }) => done).length

// How many of a day's things are left, and how many are done. Those done are
// counted among the things that are here, since of any other nothing is known.
export function countsOf(block: ScheduleBlock): { left: number; done: number } {
  const done = doneAmong(itemsOf(block))
  return { left: block.total - done, done }
}

// The part of a day for a place with room for `lines` things, or for one fewer
// over a line that counts the rest: all of it where that fits; and else what led
// it at `asked`, and then those whose time was not past, or, where every one's
// was, those from the first that is not done on, as many as fit; and, where they
// are too few, the last of the others. Each stands in its own place among them. So
// what leads is there however many lie over it, one that is done before its time is
// past is there still, and one that lies over the whole day keeps none of what
// comes after it away. And how many of the rest are left, and how many are done.
export function partOf(block: ScheduleBlock, lines: number, asked: Date): { shown: Scheduled[]; left: number; done: number } {
  const items = itemsOf(block)
  if (block.total === items.length && items.length <= lines) return { shown: items, left: 0, done: 0 }
  const most = Math.max(1, lines - 1)
  const due = items.filter((item) => !isPast(block, item, asked))
  const undone = items.findIndex(({ done }) => !done)
  const ahead = due.length || undone === -1 ? due : items.slice(undone)
  const inTurn = new Set([...turnsAt(block, asked).slice(0, 1), ...ahead, ...[...items].reverse()])
  const wanted = [...inTurn].slice(0, most)
  const shown = items.filter((item) => wanted.includes(item))
  const all = countsOf(block)
  const done = all.done - doneAmong(shown)
  return { shown, left: block.total - shown.length - done, done }
}

// What stands where an hour would: an hour, or a day; as it is drawn, as "14
// Apr", and as it is heard, as "14 April".
export interface When {
  drawn: string
  heard: string
  isHour: boolean
}
const dayIn = (month: 'short' | 'long', date: Date): string => new Intl.DateTimeFormat('en-GB', { day: 'numeric', month }).format(date)
export const dayAlone = (date: Date): When => ({ drawn: dayIn('short', date), heard: dayIn('long', date), isHour: false })

function whenOf(time: Moment, isOfTheDay: boolean): When | null {
  if (!isOfTheDay) return dayAlone(time.date)
  if (time.whole) return null
  const hour = clockTime(time.date, undefined, false)
  return { drawn: hour, heard: hour, isHour: true }
}
// The same of a thing's beginning and of its end, on the day of its block; or
// null where that is of the day itself and has no hour, or is not there. An end is
// of the day too where the last moment before it is.
export const beginsAs = ({ day }: ScheduleBlock, { time }: Scheduled): When | null => time && whenOf(time, isSameDay(time.date, day.date))
export function endsAs({ day }: ScheduleBlock, item: Scheduled): When | null {
  const until = endOf(item)
  if (until === null) return null
  const justBefore = new Date(until.date.getTime() - 1)
  return whenOf(until, isSameDay(until.date, day.date) || (!until.whole && isSameDay(justBefore, day.date)))
}

// What became of a thing of a day from one reading of it to the next.
export interface Change {
  item: Scheduled
  how: 'added' | 'changed' | 'done' | 'removed'
}
const isAsItWas = (before: ScheduleBlock, was: Scheduled, after: ScheduleBlock, item: Scheduled): boolean => JSON.stringify([was, groupOf(before, was)]) === JSON.stringify([item, groupOf(after, item)])

// Each thing of which anything became anything, by its number, from one reading
// of a day to another of the same day; or null for a reading with nothing in it.
export function changesOf(before: ScheduleBlock | null, after: ScheduleBlock | null): Change[] {
  const [had, has] = [before, after].map((block) => new Map((block ? itemsOf(block) : []).map((item) => [item.number, item])))
  const there = [...has.values()].flatMap((item): Change[] => {
    const was = had.get(item.number)
    if (!was) return [{ item, how: 'added' }]
    return isAsItWas(before!, was, after!, item) ? [] : [{ item, how: item.done && !was.done ? 'done' : 'changed' }]
  })
  return [...there, ...[...had.values()].filter(({ number }) => !has.has(number)).map((item): Change => ({ item, how: 'removed' }))]
}
