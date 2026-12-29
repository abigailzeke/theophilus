// A panel at a glance: what a small surface, as a tile of the board, says of
// it, drawn from this and from nothing else. It is words and facts, and
// never a class, an icon or a size, which are the drawing's.
//
// glanceOf() is made of what the panel is given with (lib/dashboard.ts) and
// knows none by its name, so that a tool the App has never heard of is said
// as every other is. What leads is the one thing worth a glance, by the
// first of these that is so:
// - the panel's tool is in a state that comes first: any but connected, or
//   connected where the panel holds nothing, or one line of text alone,
//   which is then its second line, as that nothing of the panel could be
//   loaded is under any state;
// - the panel holds a block, and the first of them leads: a list by the
//   field its panel names, or by its title where its first item has none of
//   that field; a meter by its share; a status by its text; pairs by the
//   first of them; questions by the first that waits for the user, as a
//   list by its title, or, where none does, by how many are answered; a day in
//   rows by what of it is under way or next at this minute (lib/schedule.ts), or
//   that all of it is done; and a line of text as itself;
// - it holds none, and says so, in words of its own where it has them, or that
//   it could not be read. A day that could not be read again, and has ended
//   since, is none: what it held is of no use now, and is there once the panel is
//   opened.
//
// Whether the panel could be read is said here and nowhere else, by two
// facts: `failure`, that the last read of it failed, and why; and `wasRead`,
// that it was ever read. Failed and read before, it could not be read again:
// what it held stays and leads, with its age. Failed and never read, it could
// not be loaded, which is among the words that lead, in the same few whatever
// the cause, so that the smallest surface has room for them. Why is `failure`,
// whole, and in the sentence, for the ear; and `cause` where it goes under
// those few, for a surface with the room for all of it. Not failed, there is
// nothing to say of it, read or not. Where how its tool stands is why, that
// state says so by itself, and it is no failure. Of a panel of a service why is
// said with that service's title, and there may be something to do about it,
// `advice`, for an opened panel to say. And what could not be read again is said
// to be under way no more, since that is a claim about now.
//
// Its ground is what its state is worth in colour: `wanting` for a tool that
// needs the user; `wrong` for a status that is wrong, that of a tool that
// failed among them; `well` for a status of the server's own that is good,
// where no later read of it failed; and `plain` for the rest: a connected
// tool, since that one is connected is no news, and a panel that could not
// be read, since that is said of it, and is no state of its own.
//
// How many things in it wait for the user is what its source counts, and is
// counted from no block here; and where that is more than its list holds, it
// is what says how many more there are.
//
// Its sentence is what a screen reader hears after the panel's title: how
// many things wait; the panel's own words, each isolated, and the joining
// words of W.dashboard; where the panel could not be filled, why, after
// them, so that what it showed before is not heard as what it holds now;
// and how old that is.

import { shareReading } from './context'
import { failsByState, hasGone, inTurn, moreAfter, onlyLine, stateFirst, type Block, type ListLead, type ReadPanel, type ScheduleBlock, type Scheduled, type Tone } from './dashboard'
import { momentParts, momentWords, type Moment, type MomentParts } from './moments'
import type { Kind, Mark } from './panel-mark'
import { relativeTime } from './relative'
import { beginsAs, changesOf, countsOf, endsAs, groupOf, isSameDay, isUnderWay, itemsOf, turnsAt } from './schedule'
import { dayKey } from './when'
import { W, conversationShut, endsSentence, isolated, sentenceFor } from './words'

// A second line: what is said of a time, as "Next update" or "Resets", and
// the time, in words, as it reads after those or by itself; or either alone.
interface SecondLine {
  note: string | null
  time: string | null
}

// What leads, by its kind. Of a list's first item, `by` is the field that
// is large, which the item always has, and the rest of it stands beside.
export type Lead =
  | { kind: 'item'; by: ListLead; title: string; note: string | null; detail: string | null; time: MomentParts | null; picture: string | null }
  | ({ kind: 'share'; label: string; value: number; filled: number; says: string } & SecondLine)
  | ({ kind: 'status'; tone: Tone; text: string } & SecondLine)
  | { kind: 'pair'; name: string; value: string | MomentParts }
  // Of a day: when it is, large, as "Now", "09:30" or "14 Apr", or null for one
  // whose title is large in its place; what stands under its title; and the two
  // of them and the title as they are heard.
  | { kind: 'turn'; when: string | null; title: string; note: string | null; heard: string }
  | { kind: 'line'; text: string }
  // `invites` is what the user can do then, by the panel's own words, or null
  // where it has none of its own.
  | { kind: 'nothing'; text: string; invites: string | null }

export type Ground = 'well' | 'wanting' | 'wrong' | 'plain'

// What follows the lead: words, and when they are, or the name of what they
// say.
interface Following {
  title: string
  time: MomentParts | null
  name: string | null
}

export interface Glance {
  title: string
  mark: Mark
  // The panel's own icon, for its mark's place, or null.
  icon: string | null
  // Where the panel's tool comes from, or null; what kind of thing leads is
  // `lead.kind`.
  kind: Kind | null
  lead: Lead
  // What follows the lead, in order: the list's items after the first, or
  // the questions that wait after it; or, where the first block is neither,
  // what the second holds, where that is a list or pairs.
  after: Following[]
  // How many more there are after the item or the question that leads, or how
  // many more of a day are left; or 0 where none of them leads.
  more: number
  // How many rows of its first block a wide tile shows, as many as the panel
  // asks for and that block has, or, of a day, whose rows are of a height of
  // their own, as many as it asks for; or null where it shows its lead: the panel
  // asks for none, that block has none, or the state of its tool comes first.
  rows: number | null
  // How many things in it wait for the user, or null.
  count: number | null
  // The time that its blocks are of, where that is not now: as the server
  // gives it, or, once they could not be read again, when they were read. It
  // is theirs alone, whatever leads: a state that comes first has none.
  asOf: Date | null
  // How old what leads is, by that time, in short, as "20m ago"; or null
  // where it is of now, or is a tool's state.
  age: string | null
  ground: Ground
  // Whether the panel says no more than one line of the server's own, as "No
  // files yet.", with nothing in it waiting, which is no news.
  quiet: boolean
  // Why the last read of the panel failed, in words, or null where it did
  // not, or where how its tool stands is why.
  failure: string | null
  // The same, where what leads says that the panel could not be read, and
  // there are words for why beside those; or null. It is one sentence or a
  // few, for a surface to have whole or not at all.
  cause: string | null
  // What to do about it, or null: and whether that is so at once, since asking
  // for the panel again gets the same, or only once that has been tried.
  advice: { says: string; atOnce: boolean } | null
  // Whether the panel was ever read.
  wasRead: boolean
  // Whether what leads is of a read before the last, which failed, so that
  // what is so now is not known. The state of a tool comes with the server's
  // answer, whatever became of its panel, and is old only where none came.
  old: boolean
  sentence: string
  // The sentence without the panel's own words, for a surface where those
  // are heard by themselves: how many things wait, how many of a day are left and
  // done, why it is not newer and how old it is; or "" where there is none of
  // these to say.
  standing: string
}

// That a panel could not be read, in the same few words whatever the cause:
// that it could not be loaded, or, where it was read before, refreshed.
const unread = ({ at }: ReadPanel): string => (at ? W.dashboard.notRefreshed : W.dashboard.notLoaded)

// Why a panel of a service could not be read, in words, or null where it is no
// such panel, or for a reason with no words here.
const OF_A_SERVICE = 'service_unavailable'
function ofItsService({ service, failure, reason }: ReadPanel): string | null {
  if (service === null || failure !== OF_A_SERVICE || reason === null) return null
  return Object.hasOwn(W.dashboard.serviceFor, reason) ? W.dashboard.serviceFor[reason](service) : null
}

// What to do about that: of data that the service cannot use, what it says of
// that itself; and nothing of a reason that has no words. Where it did not
// answer, it may the next time.
function adviceFor(panel: ReadPanel): Glance['advice'] {
  if (ofItsService(panel) === null) return null
  const says = panel.reason === 'store_unavailable' ? panel.why : W.dashboard.serviceAdvice
  return says === null ? null : { says, atOnce: panel.reason !== 'no_answer' }
}

// Why the last read of a panel failed, in words, or null where it did not, or
// where how its tool stands is why: of one that has gone, that it has; of one of
// a service, why that could not give it; of a conversation that cannot be read,
// those the conversation itself is shown with; and that it could not be read
// is all there is to say of a cause with no words here.
function failureOf(panel: ReadPanel): string | null {
  const { failure, reason } = panel
  if (failure === null || failsByState(panel)) return null
  if (hasGone(panel)) return W.dashboard.gone(panel.title)
  const why = ofItsService(panel)
  if (why !== null) return why
  if (failure === 'conversation_unavailable') return conversationShut(reason ?? '')
  return sentenceFor(failure, W.dashboard.notFilledFor, unread(panel))
}

// What a screen reader is told of a day that is open, as one reading of its panel
// takes another's place, or "" where there is nothing: what changed in it, one
// thing by its name, with when it now is where that is news, and several by how
// many. A panel that holds nothing is of the day that it was read on, one with
// nothing in it. A new day is no change of the one before.
export function changeSaid(before: ReadPanel, panel: ReadPanel): string {
  const [was, is] = [before, panel].map(({ at, blocks: [first] }) => (at === null || (first && first.kind !== 'schedule') ? null : { block: first ?? null, on: first?.day.date ?? at }))
  if (!was || !is || !isSameDay(was.on, is.on)) return ''
  const changes = changesOf(was.block, is.block)
  if (changes.length !== 1) return changes.length ? closed(W.dashboard.changesCount(changes.length)) : ''
  const [{ item, how }] = changes
  const when = how === 'added' || how === 'changed' ? whenHeard(is.block!, item) : null
  return closed(W.dashboard.changes[how](when === null ? isolated(item.title) : placed(isolated(item.title), when)))
}

// Whether a block is of a day that has ended by this device's clock.
const hasEnded = (block: Block | undefined, now: Date): boolean => block?.kind === 'schedule' && dayKey(block.day.date) < dayKey(now)

export function glanceOf(panel: ReadPanel, now: Date): Glance {
  const { title, mark, icon, kind, count, empty } = panel
  const line = onlyLine(panel)
  const state = stateFirst(panel)
  const wasRead = panel.at !== null
  const failure = failureOf(panel)
  const isLost = failure !== null && !wasRead
  const old = state ? panel.unanswered : failure !== null && wasRead
  // A connected tool's one line stands under its state.
  const held = panel.failure !== null && hasEnded(panel.blocks[0], now) ? [] : panel.blocks
  const [first, second]: (Block | undefined)[] = state ? [{ ...state, note: state.tone === 'good' ? line : null }] : held
  const led: Lead = first ? leadOf(first, panel.lead, now, panel.failure !== null) : { kind: 'nothing', ...(failure === null ? { text: empty?.says ?? W.dashboard.nothing, invites: empty?.invites ?? null } : { text: unread(panel), invites: null }) }
  // So does that nothing could be loaded, under any state, for the eye: only
  // why is heard after it, as every failure is.
  const lead: Lead = state && isLost && led.kind === 'status' ? { ...led, note: unread(panel) } : led
  const isUnread = failure !== null && (state ? isLost : !first)
  const cause = isUnread && failure !== unread(panel) ? failure : null
  const after = afterOf(first, now) ?? footOf(second, now)
  const day = first?.kind === 'schedule' ? first : null
  const more = lead.kind === 'item' ? moreAfter(1, 1 + after.length, count) : day && turnsAt(day, now).length ? countsOf(day).left - 1 : 0
  const has = first?.kind === 'list' || first?.kind === 'questions' ? first.items.length : day ? Infinity : 0
  const rows = panel.rows !== null && has ? Math.min(panel.rows, has) : null
  const asOf = panel.asOf ?? (panel.failure !== null && panel.blocks.length ? panel.at : null)
  const aged = asOf && !state ? relativeTime(asOf, now, 'behind') : null
  const quiet = count === null && !isLost && panel.tool === null && line !== null

  const waits = count === null ? null : closed(W.dashboard.forYou(count))
  // Of a panel that holds nothing, why it could not be read is all there is to
  // hear.
  const said = first || failure === null ? sentenceOf(led, after, more, SAY_WHEN.has(panel.lead), isNext(first)) : null
  const since = aged && closed(W.dashboard.asOf(aged.long))
  const tally = day && closed(tallyOf(day))
  return { title, mark, icon, kind, lead, after, more, rows, count, asOf, age: aged?.short ?? null, ground: groundOf(panel, lead, old), quiet, failure, cause, advice: adviceFor(panel), wasRead, old, sentence: joined(waits, said, failure, since), standing: joined(waits, tally, failure, since) }
}

// How old what a panel shows is, in full, as "As of today at 06:10", for a
// surface with the room for it.
export const asOfWords = (time: Date, now: Date): string => W.dashboard.asOf(momentWords({ date: time, whole: false }, now, { ...spoken, at: W.dashboard.at }))

// Whether the second item of a list comes after the first in time, so that
// it is what is next, and not only what follows in the list. One with no
// time never does.
function isNext(block: Block | undefined): boolean {
  const [one, other] = block?.kind === 'list' ? block.items : []
  return Boolean(one?.time && other?.time && other.time.date > one.time.date)
}

// When a thing of a day is, as it is heard: its hour, the day it began on, or its
// group's title, or null for one with none of them.
function whenHeard(block: ScheduleBlock, item: Scheduled): string | null {
  const group = groupOf(block, item)
  return beginsAs(block, item)?.heard ?? (group && isolated(group))
}

// What is said of a day of which all that is here is done, in two parts: that all
// of it is, and how many those are; or, where the day has more, of which nothing is
// known, how many more, and how many are done. Null for any other.
function finishedOf(block: ScheduleBlock): { title: string; note: string } | null {
  if (itemsOf(block).some(({ done }) => !done)) return null
  const { left, done } = countsOf(block)
  return left ? { title: W.dashboard.moreOf.schedule(left), note: W.dashboard.itemsDone(done) } : { title: W.dashboard.allDone, note: W.dashboard.itemsCount(block.total) }
}

// How many of a day are left and done, or what is said once all that is here is. Of
// a day that has more than is here, of which nothing is known, it is how many more
// there are than those done, and never that they are left.
function tallyOf(block: ScheduleBlock): string {
  const finished = finishedOf(block)
  if (finished) return `${finished.title}, ${finished.note}`
  const { left, done } = countsOf(block)
  const { moreOf, itemsDone, leftCount, doneCount } = W.dashboard
  const [sayLeft, sayDone] = block.total > itemsOf(block).length ? [moreOf.schedule, itemsDone] : [leftCount, doneCount]
  return [sayLeft(left), done && sayDone(done)].filter(Boolean).join(', ')
}

const apart = (time: Moment | null, now: Date) => time && momentParts(time, now, W.dashboard)

// What follows the lead in the block it is of, or null for a block that is
// led by the whole of it.
function afterOf(block: Block | undefined, now: Date): Following[] | null {
  if (block?.kind === 'list') return block.items.slice(1).map(({ title, time }) => ({ title, time: apart(time, now), name: null }))
  if (block?.kind === 'questions') return block.items.filter(({ answered }) => !answered).slice(1).map(({ question }) => ({ title: question, time: null, name: null }))
  if (block?.kind === 'schedule') return turnsAt(block, now).slice(1).map((item) => ({ title: item.title, time: null, name: beginsAs(block, item)?.drawn ?? groupOf(block, item) }))
  return null
}

// What a second block holds, under the first: a list's items, each by its
// detail, or by when it is; and pairs, each value by its name.
function footOf(block: Block | undefined, now: Date): Following[] {
  if (block?.kind === 'list') return block.items.map(({ title, detail, time }) => ({ title, time: detail === null ? apart(time, now) : null, name: detail }))
  if (block?.kind === 'pairs') return block.pairs.map(({ name, value }) => ({ title: typeof value === 'string' ? value : timed(momentParts(value, now, W.dashboard)), time: null, name }))
  return []
}

// What leads a day, by the clock, but that nothing of an `old` one, which could
// not be read again, is said to be under way. One of which all that is here is
// done has no more to say than that, or, where the day has more, how many those
// are.
function turnOf(block: ScheduleBlock, now: Date, old: boolean): Lead {
  const finished = finishedOf(block)
  if (finished) return { kind: 'turn', when: null, ...finished, heard: tallyOf(block) }
  const [item] = turnsAt(block, now)
  const { title } = item
  const name = isolated(title)
  const ends = endsAs(block, item)
  if (!old && ends && isUnderWay(item, now)) return { kind: 'turn', when: W.dashboard.stands.now, title, note: W.dashboard.until(ends.drawn), heard: placed(name, spoken.nowUntil(ends.heard)) }
  const begins = beginsAs(block, item)
  if (begins) return { kind: 'turn', when: begins.drawn, title, note: null, heard: placed(name, begins.isHour ? spoken.atHour(begins.heard) : begins.heard) }
  const note = groupOf(block, item)
  return { kind: 'turn', when: null, title, note, heard: note === null ? name : placed(name, isolated(note)) }
}

function leadOf(block: Block, by: ListLead, now: Date, old: boolean): Lead {
  switch (block.kind) {
    case 'text':
      return { kind: 'line', text: block.text }
    case 'questions': {
      const [{ question, answered }] = inTurn(block.items)
      return answered ? { kind: 'line', text: W.dashboard.answeredCount(block.items.length) } : { kind: 'item', by: 'title', title: question, note: null, detail: null, time: null, picture: null }
    }
    case 'list': {
      const [item] = block.items
      const lacks = (by === 'time' || by === 'picture') && item[by] === null
      return { kind: 'item', by: lacks ? 'title' : by, ...item, time: apart(item.time, now) }
    }
    case 'pairs': {
      const [{ name, value }] = block.pairs
      return { kind: 'pair', name, value: typeof value === 'string' ? value : momentParts(value, now, W.dashboard) }
    }
    case 'meter':
      return { kind: 'share', label: block.label, ...shareReading(block.share), ...secondOf(block.resetsAt && W.dashboard.resets, block.resetsAt, now) }
    case 'status':
      return { ...block, ...secondOf(block.note, block.time, now) }
    case 'schedule':
      return turnOf(block, now, old)
  }
}

function groundOf({ tool }: ReadPanel, lead: Lead, old: boolean): Ground {
  const tone = lead.kind === 'status' ? lead.tone : null
  if (tone === 'wanting' || tone === 'wrong') return tone
  return tone === 'good' && tool === null && !old ? 'well' : 'plain'
}

// The sentence. Whatever ends one by itself, as a question does, is given no
// stop, and what follows it begins a sentence of its own.
const { spoken } = W.dashboard
const closed = (words: string) => (endsSentence(words) ? words : `${words}.`)
const joined = (...sentences: (string | null)[]) => sentences.filter((each) => each !== null).join(' ')

// A time at a sentence's start, "Today at 18:30", and among other words,
// "today at 18:30".
const NAMED = new Map<string, string>([[W.dashboard.today, spoken.today], [W.dashboard.yesterday, spoken.yesterday], [W.dashboard.tomorrow, spoken.tomorrow]])
export const timed = ({ day, hour }: MomentParts): string => (hour === null ? day : W.dashboard.at(day, hour))
const within = ({ day, hour }: MomentParts): string => timed({ day: NAMED.get(day) ?? day, hour })

function dated(name: string, time: MomentParts | null): string {
  if (!time) return closed(name)
  return endsSentence(name) ? `${name} ${timed(time)}.` : `${spoken.dated(name, within(time))}.`
}

// A name and when it is, in words that begin a sentence of their own after a
// name that ends one.
const placed = (name: string, when: string): string => (endsSentence(name) ? `${name} ${when.charAt(0).toUpperCase()}${when.slice(1)}` : spoken.dated(name, when))

// A second line of a note and a time as they are given; and, for whoever says
// it in one, the whole of it, or "" where there is neither.
const secondOf = (note: string | null, time: Moment | null, now: Date): SecondLine => ({ note, time: time && (note === null ? timed : within)(momentParts(time, now, W.dashboard)) })
export const secondLine = ({ note, time }: SecondLine): string => [note && isolated(note), time].filter(Boolean).join(' ')

// The leads a panel may name whose sentence says the first item's time,
// whether or not that item has the field that leads. After a title that
// leads, a question say, it would be heard as the answer.
const SAY_WHEN: ReadonlySet<ListLead> = new Set<ListLead>(['time', 'picture'])

// `more` is how many there are after the first item, `when` whether its time
// is said, and `next` whether the one after it is what is next.
function sentenceOf(lead: Lead, after: readonly Following[], more: number, when: boolean, next: boolean): string {
  switch (lead.kind) {
    case 'nothing':
      return lead.invites === null ? lead.text : [lead.text, lead.invites].map((words) => closed(isolated(words))).join(' ')
    case 'turn':
      return joined(closed(lead.heard), more ? closed(spoken.more(more)) : null)
    case 'line':
      return closed(isolated(lead.text))
    case 'pair':
      return closed(spoken.of(isolated(lead.name), typeof lead.value === 'string' ? isolated(lead.value) : within(lead.value)))
    case 'share':
      return [spoken.of(isolated(lead.label), lead.says), secondLine(lead)].filter(Boolean).map(closed).join(' ')
    case 'status':
      return [isolated(lead.text), secondLine(lead)].filter(Boolean).map(closed).join(' ')
    case 'item': {
      const [name, [second]] = [isolated(lead.title), after]
      const wrote = lead.by === 'who' && lead.note !== null ? spoken.of(name, isolated(lead.note)) : name
      const said = when ? dated(name, lead.time) : closed(wrote)
      if (!second) return said
      if (lead.by !== 'time') return `${said} ${spoken.more(more)}.`
      const following = isolated(second.title)
      return `${said} ${dated(next ? spoken.next(following) : following, second.time)}`
    }
  }
}
